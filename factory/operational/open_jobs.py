"""Read a checkout's observed lifecycle decisions without reopening the queue or walking its files."""

from __future__ import annotations

import time

from factory.operational import attempt_history, database, disclosure, local, local_views as views, project, query, source

MAX_NEEDS = 100


def _shown(row):
    return {k: value for k, value in row.items() if k not in ("version", "type", "scope", "order", "explanation")}


def _page(db, scope, job, state, start, limit):
    args = [scope]
    where = "json_extract(doc,'$.scope')=?"
    if job:
        where += " AND json_extract(doc,'$.job')=?"
        args.append(job)
    elif state:
        where += " AND json_extract(doc,'$.state')=?"
        args.append(state)
    else:
        where = "json_extract(doc,'$.state')!='superseded'"
        args = []
    args.extend([f"{scope}:{start:019}", scope + ";", limit + 1])
    rows = db.execute(f"SELECT key, doc FROM jobs_by_state WHERE {where} AND key>=? AND key<? ORDER BY key LIMIT ?", args)
    page = []
    for name, raw in rows:
        row = views.decode("jobs_by_state", scope, raw)
        suffix = f"{row['order']:019}"
        if name != scope + ":" + suffix or (job and row["job"] != job):
            raise database.Error("invalid-local-observation")
        data = _shown(row)
        if row["claimed"]:
            claim = views.get(db, "claims", scope, suffix)
            if not claim:
                raise database.Error("inconsistent-claim")
            data["claim"] = _shown(claim)
        if row["needs"]:
            links = db.execute("SELECT doc FROM job_needs WHERE key>=? AND key<? ORDER BY key LIMIT ?",
                               (name + ":", name + ";", MAX_NEEDS))
            data["dependencies"] = [_shown(views.decode("job_needs", scope, doc)) for doc, in links]
            if len(data["dependencies"]) != min(MAX_NEEDS, row["needs"]):
                raise database.Error("inconsistent-prerequisites")
        page.append((row["order"] + 1, data))
    return page[:limit], len(page) > limit


def _snapshot(db, scope, repo, policy, job, state, limit, after):
    saved = local.header(db, scope)
    if not saved:
        raise database.Error("local-unread")
    anchor = local._anchor(db, repo)
    if not local._bound(saved, anchor):
        raise database.Error("inputs-changed")
    context = [scope, saved["instance"], saved["fingerprint"], saved["observed"], job, state, policy.stamp]
    start = query._start(context, after, 2**63 - 1)
    pairs, more = _page(db, scope, job, state, start, limit)
    history = {}
    if job and not after:
        prefix = scope + ":" + job
        total = db.execute("SELECT count(*) FROM attempts WHERE key>=? AND key<?",
                           (prefix + ":", prefix + ";")).fetchone()[0]
        history = dict(attempts_at=saved["observed"] if pairs else saved["full_scan"],
                       attempts_truncated=total > limit)
    attempts = attempt_history.read(db, scope, job, limit=limit) if history else []
    runner = views.get(db, "runner_observations", scope)
    if not runner:
        raise database.Error("invalid-local-observation")
    db.execute("COMMIT")
    return saved, dict(items=[row for _, row in pairs], attempts=attempts, runner=_shown(runner), **history,
                       after=query._cursor(context, pairs[-1][0] if pairs else start), more=more)


def _restrict(policy, data, saved, job):
    """For local-only inputs require positive evidence of association before emitting details."""
    rows = data["items"]
    pins = {(row["job"], rev) for row in rows for rev in (row["origin"], row["result_head"]) if rev}
    if job:
        pins.add((job, saved["line"]))
        pins.update((job, r["source_commit"]) for r in data["attempts"] if r.get("source_commit"))
    policy.prepare(pins)
    if job and (any(not policy.visible(*pair) for pair in pins)
                or any(not policy.matches(job, r.get("source_commit"), r.get("spec_sha256"))
                       for r in data["attempts"])):
        raise database.Error("withheld")
    data.pop("attempts_truncated", None)
    visible = []
    for row in rows:
        if (row["state"] == "finished" or row["cancelled"] or not row["origin"]
                or not policy.visible(row["job"], row["origin"])
                or row["result_head"] and not policy.visible(row["job"], row["result_head"])):
            if job:
                raise database.Error("withheld")
            continue
        # A prerequisite or superseding job can independently belong to a held case.
        for field in ("closed_by", "supersedes", "dependencies", "needs", "deadline"):
            row.pop(field, None)
        visible.append(row)
    data.update(items=visible, withheld=len(rows) - len(visible))
    del data["runner"]


def read(root, *, job=None, state=None, after=None, limit=25):
    """A read is always dated. Use local.compare to verify the inputs against a fresh live observation."""
    if (type(limit) is not int or not 1 <= limit <= query.MAX_PAGE or state is not None and state not in views.OPEN
            or job is not None and (state is not None or not project._match(project.JOB, job))):
        return {"state": "bad-query"}
    note = {}
    try:
        with local.checked():
            cfg = database.config(root)
            policy = disclosure.read(root)
            with database.reader(cfg) as db:
                repo = source.repository(root)
                scope = local.scope_of(root, repo)
                db.execute("BEGIN")
                note = local.warning(local.discards(db, scope))
                saved, result = _snapshot(db, scope, repo, policy, job, state, limit, after)
            if policy.restricted:
                _restrict(policy, result, saved, job)
            else:
                result.update(open=saved["total"], queue_heads=saved["heads"], side_heads=saved["sides"],
                              next_deadline=saved["deadline"])
            result["restricted"] = policy.restricted
            if disclosure.read(root).stamp != policy.stamp:
                return {"state": "policy-changed"}
            return {**result, **note, **local._coverage(saved, cfg.max_age_seconds, now=time.time())}
    except database.Error as exc:
        return {"state": str(exc), **note}
    except disclosure.Unavailable:
        return {"state": "policy-unavailable"}
    except (source.Unavailable, source.Gap):
        return {"state": "source-unavailable"}
