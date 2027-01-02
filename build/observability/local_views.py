"""A typed projection of Factory's lifecycle decisions. Never store free-form job or runner text."""

from __future__ import annotations

import json

from factory.base.refs import OID, encoded, key
from factory.operational import catalog, database, project

# The inputs to a decision live in several places. A new observation replaces the whole cut.
# Store only fields with a known vocabulary or a checked shape, even for diagnostic rows.
STATES = ("uncommitted", "invalid", "unschedulable", "blocked", "held", "waiting", "deferred", "queued",
          "running", "finished", "recorded-elsewhere", "superseded")
OPEN = STATES[:-1]
SCOPE = r"[A-Za-z0-9._-]{1,128}:[a-f0-9]{64}"
VERSION = 1
OBSERVED = ("workspace_heads", "runner_observations", "jobs_by_state", "job_needs", "claims")


def _require(ok):
    if not ok:
        raise database.Error("invalid-local-observation")


def _valid(name, value):
    if name == "at":
        return project._when(value)
    if name in ("observed", "full_scan", "deadline"):
        return type(value) in (float, int) and project._when(value)
    if name == "timeout":
        return type(value) in (int, float) and 0 <= value < 2**63
    if name in ("order", "total", "needs", "heads", "sides", "early", "foreground", "observation", "pid"):
        return type(value) is int and 0 <= value < 2**63
    if name in ("alive", "away", "drain", "active", "stale", "after_briefs", "cancelled", "claimed"):
        return type(value) is bool
    if name in ("line", "origin", "source", "result_head", "head"):
        return project._match(OID, value)
    if name in ("job", "closed_by", "by", "supersedes"):
        return project._match(project.JOB, value)
    if name == "reason":
        from factory.operational.observe import REASONS
        return value in REASONS
    if name == "target":
        return project._match(project.JOB, value)
    if name == "scope":
        return project._match(SCOPE, value)
    if name == "instance":
        return project._match("[a-f0-9]{32}", value)
    enums = {"state": STATES, "status": catalog.STATUSES,
             "outcome": ("satisfied", "waiting", "failed", "unknown"),
             "lane": ("early", "normal", "held", "urgent"),
             "permits": ("absent", "unreadable", "present"),
             "kind": ("job", "readiness", "queue", "result")}
    if name in enums:
        return value in enums[name]
    return project._match(project.SHA, value)


FIELDS = {
    "workspaces": "instance observed full_scan stamp fingerprint line observation total heads sides deadline",
    "workspace_heads": "kind order head",
    "runner_observations": "active away pid stale drain permits early foreground",
    "jobs_by_state": ("order job state reason explanation origin source result_head status lane "
                      "after_briefs cancelled claimed closed_by supersedes needs timeout deadline"),
    "job_needs": "kind target outcome by",
    "claims": "pid at alive away",
}
OPTIONAL = {"deadline", "pid", "origin", "source", "result_head", "status", "lane", "closed_by", "supersedes",
            "timeout", "by", "at", "alive"}


def _validated(table, scope, row):
    _require(isinstance(row, dict) and row.keys() == set(FIELDS[table].split()) | {"scope", "type", "version"})
    _require(row["type"] == table and row["scope"] == scope and row["version"] == VERSION)
    for name, value in row.items():
        if name not in ("type", "version") and not (value is None and name in OPTIONAL):
            _require(_valid(name, value))
    if table == "job_needs":
        _require(row["kind"] in ("job", "readiness") and
                 (row["kind"] != "readiness" or project._match(project.SHA, row["target"])))
    return row


def decode(table, scope, raw):
    try:
        return _validated(table, scope, json.loads(raw))
    except (KeyError, TypeError, ValueError, RecursionError):
        raise database.Error("invalid-local-observation") from None


def document(table, scope, **fields):
    return encoded(_validated(table, scope, dict(type=table, version=VERSION, scope=scope, **fields)))


def get(db, table, scope, suffix=""):
    assert table in FIELDS
    row = db.execute(f"SELECT doc FROM {table} WHERE key=?", (scope + ":" + suffix,)).fetchone()
    return decode(table, scope, row[0]) if row else None


def _runner(view):
    runner, permits = view["runner"], view.get("permits")
    away = runner.get("elsewhere") or {}
    state = "absent" if permits is None else "unreadable" if "unreadable" in permits else "present"
    return dict(active=bool(runner["atWork"] or away.get("pid")), away=bool(away),
                pid=runner.get("pid") or away.get("pid"), stale=bool(runner.get("stale")),
                drain=bool(view.get("drain")), permits=state, early=len((permits or {}).get("early", ())),
                foreground=len((permits or {}).get("foreground", ())))


def _name(value):
    """A malformed job file can hold anything here. It is one row of the queue, never the end of the observation."""
    return value if project._match(project.JOB, value) else None


def job_name(value):
    return _name(value) or "unnamed-" + key(value)[:12]


def project_view(scope, cut, view):
    """Keep queue order (including repeated invalid IDs) and join each detail to its exact row."""
    if not view["snapshot"]["views"] or any(value != "available" for value in view["snapshot"]["views"].values()):
        raise database.Error("local-unavailable")
    rows = {table: {} for table in OBSERVED}
    jobs, deadlines = set(), []

    def put(table, suffix, **fields):
        rows[table][scope + ":" + suffix] = document(table, scope, **fields)

    put("runner_observations", "", **_runner(view))
    for i, head in enumerate(cut.heads):
        put("workspace_heads", f"q{i:08}", kind="queue", order=i, head=head)
    used = set()
    for i, row in enumerate(view["jobs"]):
        if row["state"] == "collected":
            continue
        suffix = f"{i:019}"
        job = job_name(row["id"])
        jobs.add(job)
        claim, result = row.get("claim"), row.get("result") or {}
        needs = row.get("needs") or []
        other = result.get("commit")
        if other:
            _require(other in cut.changes)
            used.add(other)
        deadline = row.get("window_ends_by")
        if deadline is not None:
            deadlines.append(deadline)
        put("jobs_by_state", suffix, order=i, job=job, state=row["state"], reason=row["reason_code"],
            explanation=key(row.get("why")), origin=row.get("origin"), source=row.get("source"),
            result_head=other, status=result.get("status"), lane=row.get("lane"),
            after_briefs=bool(row.get("after_briefs")), cancelled=bool(row.get("cancelled")),
            claimed=bool(claim), closed_by=_name(row.get("closedBy")), supersedes=_name(row.get("supersedes")),
            needs=len(needs), timeout=(row.get("plan") or {}).get("timeout"), deadline=deadline)
        if claim:
            at = claim.get("at")
            put("claims", suffix, pid=claim.get("pid"), at=at if project._when(at) else None,
                alive=claim.get("alive"), away=bool(claim.get("where")))
        for j, need in enumerate(needs):
            kind = "job" if "job" in need else "readiness"
            target = need.get(kind)
            valid = _name(target) if kind == "job" else project._match(project.SHA, target)
            put("job_needs", f"{suffix}:{j:08}", kind=kind,
                target=target if valid else ("unnamed-" + key(target)[:12] if kind == "job" else key(target)),
                outcome=need["state"] if valid else "unknown", by=_name(need.get("by")) if valid else None)
    for i, head in enumerate(sorted(used)):
        put("workspace_heads", f"r{i:08}", kind="result", order=i, head=head)
    return rows, jobs, min(deadlines, default=None)


def snapshot(db, scope):
    """Only this checkout. No other reader or observer shares a local cut."""
    return {table: dict(db.execute(f"SELECT key,doc FROM {table} WHERE key>=? AND key<?",
                                   (scope + ":", scope + ";"))) for table in OBSERVED}


def replace(db, before, after, *, tables=OBSERVED):
    """Only write changed documents. The caller commits the input fingerprint with the changes."""
    for table in tables:
        assert table in OBSERVED or table in database.BRIEFING_TABLES
        old, new = before[table], after[table]
        db.executemany(f"DELETE FROM {table} WHERE key=?", ((k,) for k in old.keys() - new.keys()))
        db.executemany(f"INSERT INTO {table} VALUES(?,?) ON CONFLICT(key) DO UPDATE SET doc=excluded.doc",
                       ((k, raw) for k, raw in new.items() if old.get(k) != raw))
