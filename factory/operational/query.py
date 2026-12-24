"""Short, direct snapshots. Close SQLite before resolving holds, probing coverage or waiting."""

from __future__ import annotations

import re
import time

from factory.base.refs import key
from . import database, disclosure, project, revision, source

MAX_PAGE = 100
TOTAL_LIMIT = 512  # Bound policy work even if the underlying inventory grows.


def _cursor(scope, seq):
    return f"{seq}.{key([scope, seq])}"


def _start(scope, after, last):
    if after is None:
        return 0
    if isinstance(after, str) and re.fullmatch(r"[0-9]{1,19}\.[a-f0-9]{64}", after):
        seq = int(after.partition(".")[0])
        if seq <= last and _cursor(scope, seq) == after:
            return seq
    raise database.Error("cursor-expired")


def _page(db, repo, table, start, limit, job, open_only):
    # Fixed expressions match the indexes in database.init. Avoid LIKE, even for a trusted repository ID.
    args = [f"{repo}:{start:019}", repo + ";"]
    where = "key > ? AND key < ?"
    if job or open_only:
        where += " AND json_extract(doc,'$.repository')=?"
        args.append(repo)
    if job:
        where += " AND json_extract(doc,'$.job')=?"
        args.append(job)
    if open_only:
        where += " AND json_extract(doc,'$.open')=1"
    assert table in ("actions", "changes")
    rows = db.execute(f"SELECT key,doc FROM {table} WHERE {where} ORDER BY key LIMIT ?", (*args, limit + 1))
    items = []
    for name, raw in rows:
        item = project.decode(table, raw, repo)
        if name != f"{repo}:{item['seq']:019}":
            raise database.Error("bad-document")
        items.append(item)
    return items[:limit], len(items) > limit


def _snapshot(db, repo, policy, result, question, after, job, open_only, limit):
    db.execute("BEGIN")
    instance = database.instance(db)
    position = project.get(db, "positions", repo)
    counts = project.get(db, "counts", repo)
    gap = project.get(db, "gaps", repo)
    if position:
        origin = project.get(db, "repositories", repo)
        if (not origin or origin["baseline"] != position["baseline"] or not project.get(db, "sources", repo)
                or not counts or counts["last"] > position["seq"]):
            raise database.Error("inconsistent-position")
    elif counts:
        raise database.Error("inconsistent-position")
    result.update(instance=instance, repository=repo, gap=gap and gap["reason"])
    if gap:
        result.update(gap_since=gap["since"], gap_through=gap["until"] and gap["until"]["seq"])
    items, totals = [], None
    last = counts["last"] if counts else 0
    latest = db.execute("SELECT key FROM changes WHERE key>? AND key<? ORDER BY key DESC LIMIT 1",
                        (repo + ":", repo + ";")).fetchone()
    if (latest[0] if latest else None) != (f"{repo}:{last:019}" if last else None):
        raise database.Error("inconsistent-position")
    # Under a hold, landing a changed case or receipt can also change visibility.
    scope = [instance, repo, "writer", policy.stamp]
    result["changes_after"] = _cursor([*scope, "changes"], last)
    if question != "status":
        scope = [*scope, question]
        if question == "actions":
            scope.extend([last, job, open_only])
        start = _start(scope, after, last)
        items, more = _page(db, repo, question, start, limit, job, open_only)
        if items and items[-1]["seq"] > last:
            raise database.Error("inconsistent-position")
        result.update(more=more, after=_cursor(scope, items[-1]["seq"] if items else start))
    if counts and policy.restricted and question == "status" and counts["observed"] <= TOTAL_LIMIT:
        totals, extra = _page(db, repo, "actions", 0, TOTAL_LIMIT, None, False)
        if extra or len(totals) != counts["observed"]:
            raise database.Error("bad-counts")
    db.execute("COMMIT")
    return position, counts, items, totals


def _visible(result, policy, items, totals, counts):
    policy.prepare((row["job"], row["line"]) for row in [*items, *(totals or [])])
    allowed = lambda row: policy.visible(row["job"], row["line"])
    if "after" in result:
        result["items"] = [{k: v for k, v in row.items() if k not in ("type", "version", "line", "repository")}
                           for row in items if allowed(row)]
        result["withheld"] = len(items) - len(result["items"])
    result["counts"] = None
    if counts and not policy.restricted:
        result["counts"] = {k: counts[k] for k in ("open", "observed", "cleared")}
    elif totals is not None:
        visible = [row for row in totals if allowed(row)]
        opened = sum(row["open"] for row in visible)
        result["counts"] = dict(open=opened, observed=len(visible), cleared=len(visible) - opened)
        result["withheld"] = len(totals) - len(visible)


def _coverage(result, root, position, cfg, restricted):
    now = time.time()
    result["position"] = None
    if position:
        result["position"] = {k: position[k] for k in project.POSITION[1:] if not restricted or k not in ("id", "digest")}
        result["applied"] = position["applied"]
    head, state = None, "unverified"
    try:
        head = source.pin(root, position)
        if head["repository"] != result["repository"]:
            raise source.Gap("repository-changed")
        result["head"] = {k: head[k] for k in ("seq", "journal", "line", "tip", "tip_line")}
        result["reconciling"] = head["journal"] != head["tip"]
        state = "current"
        if not position:
            state = "unread"
        elif head["seq"] != position["seq"] or head["journal"] != position["journal"] or result["reconciling"]:
            state = "catching-up"
    except source.Gap:
        result["gap"] = result["gap"] or "source-diverged"
    except source.Unavailable:
        pass
    if result["gap"]:
        state = "gap"
    verified = now if state == "current" else position and position["applied"]
    age = round(time.time() - verified, 3) if verified is not None else None
    result.update(state=state, last_verified=verified, age_seconds=age, stale=age is None or age < 0 or age > cfg.max_age_seconds,
                  producer=database.owner(cfg))
    if result["producer"]["state"] == "following" and state == "catching-up" and result["stale"]:
        result["producer"]["behind"] = True


def read(root, question="status", *, job=None, open_only=False, after=None, limit=25):
    """Return one guarded page. A changes cursor names the last scanned reference, including hidden ones."""
    try:
        if (question not in ("status", "actions", "changes") or type(limit) is not int or not 1 <= limit <= MAX_PAGE
                or job is not None and not project._match(project.JOB, job)
                or question != "actions" and (job is not None or open_only)):
            raise database.Error("bad-query")
        cfg = database.config(root)
        policy = disclosure.read(root)
        result = dict(format=database.FORMAT, location=database.LOCATION, sources=list(cfg.sources),
                      unavailable_sources=sorted(set(cfg.sources) - {"writer"}), max_age_seconds=cfg.max_age_seconds,
                      restricted=policy.restricted)
        with database.reader(cfg) as db:
            repo = source.repository(root)
            position, counts, items, totals = _snapshot(db, repo, policy, result, question, after, job, open_only, limit)
        _coverage(result, root, position, cfg, policy.restricted)
        if question == "status" and "head" in result:
            result["follower_start"] = revision.readiness(root, result["head"]["tip_line"])
        _visible(result, policy, items, totals, counts)
        if disclosure.read(root).stamp != policy.stamp:
            return {"state": "policy-changed"}
        return result
    except database.Error as exc:
        return {"state": str(exc)}
    except disclosure.Unavailable:
        return {"state": "policy-unavailable"}
    except (source.Unavailable, source.Gap):
        return {"state": "source-unavailable"}
