"""The operational store. Only initialization and ingestion may change its contents."""

from .. import ROOT
from ..run import Answer, CHANGE, DONE, LATER, START, WRONG, command


def answer(data):
    state = data["state"]
    if "producer" not in data:
        then = {"missing": "store init", "initialized": "store ingest", "cursor-expired": "store status"}.get(state, "")
        code = DONE if state == "initialized" else WRONG if state == "bad-query" else LATER
        return Answer([f"Operational store · {state}"], data, next=then, code=code)
    position = data["position"]
    saved = position["seq"] if position else "unknown"
    head = data.get("head", {}).get("seq", "unknown")
    age = data["age_seconds"]
    freshness = "age unknown" if age is None else f"verified {age:g} s ago"
    if data["stale"]:
        freshness += ", stale"
    lines = [f"Writer · {state} · {saved} of {head} · {freshness} · {data['producer']['state']}"]
    if data["gap"]:
        lines.append(f"Coverage gap · {data['gap']}. Showing only the last safe position.")
    if data.get("reconciling"):
        lines.append("The writer ledger is catching up with the Git journal.")
    if data.get("follower_start") == "restart-required":
        lines.append("The follower needs a restart with the landed code and declaration.")
    if data.get("unavailable_sources"):
        lines.append("This version follows only the writer.")
    if counts := data["counts"]:
        lines.append(f"Recorded actions · {counts['open']} open, {counts['cleared']} cleared of {counts['observed']} observed")
    if data["restricted"]:
        lines.append(f"Live holds apply · {data.get('withheld', 'unknown number')} withheld in this answer")
    for row in data.get("items", []):
        if "kind" in row:
            detail = "observed" if row["kind"] == "JobActionObserved" else f"cleared by {row['id'][:12]}"
        else:
            detail = "open" if row["open"] else f"cleared by {row['clear'][:12]}"
        lines.append(f"  {row['seq']}  {row['job']}  {row['source']}  {row['reason']}  {row['observation'][:12]}  {detail}")
    if data.get("more"):
        lines.append(f"More with the same options and --after {data['after']}")
    elif "items" not in data:
        lines.append(f"Follow new actions with python3 factory store changes --after {data['changes_after']} --follow")
    elif "after" in data:
        lines.append(f"Read through {data['after']}")
    then = "store ingest" if data["producer"]["state"] == "stopped" and state in ("unread", "catching-up") else ""
    return Answer(lines, data, next=then, code=LATER if state in ("gap", "unverified", "unread") else DONE, whole=True)


@command("store", group=True)
@command("store status")
def status():
    """Check the local action history, its coverage and its follower. See store --help.

    Read only. Use --json for exact positions, source lag and the cursor for future changes."""
    from ..operational import query
    return answer(query.read(ROOT))


@command("store init", CHANGE)
def init():
    """Create the private operational database once, outside the checkout.

    Reads .itl/operational-store.toml. An existing store is always left in place."""
    from ..operational import database
    try:
        database.init(database.config(ROOT))
    except database.Error as error:
        return answer({"state": str(error)})
    return answer({"state": "initialized"})


@command("store ingest", START)
def ingest(*, follow=False):
    """Catch up to the writer ledger. Use --follow to keep ingesting from the integrated checkout.

    One foreground process owns ingestion at a time. Restart a follower when its code changes."""
    from ..operational import follow as stream
    return map(answer, stream.ingest(ROOT, follow=follow))


@command("store actions")
def actions(*, job=None, open=False, after="first", limit=25):
    """List recorded action occurrences, including the observation each clear resolved.

    Use --open for outstanding actions. Each page scans at most --limit rows (1 to 100).
    Repeat the same options with --after CURSOR to continue. Restart if membership changed."""
    from ..operational import query
    return answer(query.read(ROOT, "actions", job=job, open_only=open,
                             after=None if after == "first" else after, limit=limit))


@command("store changes")
def changes(*, after="first", limit=25, follow=False):
    """Read recorded observations and clears in order. Use --follow to keep reading.

    Start at the beginning or resume with --after CURSOR. Use changes_after from store status
    for future events only. --json gives one object per page of up to --limit rows (1 to 100)."""
    from ..operational import follow as stream
    return map(answer, stream.changes(ROOT, after=None if after == "first" else after, limit=limit, follow=follow))
