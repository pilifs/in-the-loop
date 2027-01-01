"""The operational store and the separate operator control for its private pairs reader."""

from .. import ROOT
from .run import Answer, CHANGE, DONE, LATER, NO, START, WRONG, command


def _record_lines(record):
    def describe(label, row):
        if not row:
            return label + " absent"
        parts = [label, row["state"]]
        if row["state"] == "valid":
            parts.extend(filter(None, (row.get("purpose"), row.get("status"), row.get("fulfillment"))))
        if row["blob"]:
            parts.append(row["blob"][:12])
        if row["layouts"]:
            parts.append("+".join(row["layouts"]))
        return " ".join(parts)

    lines = [record["job"], describe("Job", record["specification"]), describe("Receipt", record["receipt"])]
    for pair in record.get("history", ()):
        details = [describe(name, pair[name]) for name in ("specification", "receipt") if name in pair]
        lines.append(f"  {pair['seq']}  " + " · ".join(details))
    if record.get("more"):
        lines.append(f"More history with --after {record['after']}")
    return lines


def answer(data):
    response = _answer(data)
    info = data.get("local") or data
    if info.get("warning") == "repeated-discards":
        response.lines.insert(0, f"Warning · inputs changed during {info['discarded']} consecutive local readings. "
                                 "The follower could not save a new observation.")
    return response


def _answer(data):
    state = data["state"]
    if "observed_at" in data:
        from . import open_jobs
        return open_jobs.answer(data)
    if state in ("agrees", "different"):
        outcome = "agrees" if state == "agrees" else "differs"
        if data.get("briefing"):
            lines = [f"Factory briefing {outcome} at position {data['through']}.",
                     f"Preview {data['candidate_ms']:g} ms. Jobs {data['candidate_jobs_ms']:g} ms "
                     f"with the store, {data['reference_jobs_ms']:g} ms live."]
        elif "compared_at" in data:
            lines = [f"The local observation {outcome} at the same inputs and clock."]
        elif "compared" in data:
            lines = [f"Stored history {outcome} at writer position {data['compared']}."]
        else:
            lines = [f"Comparison · {state} · live holds apply"]
        if data.get("differences"):
            lines.append("Differences in " + ", ".join(data["differences"]))
        return Answer(lines, data, code=DONE if state == "agrees" else NO)
    if state == "rebuilt":
        return Answer([f"Rebuilt through writer position {data['through']}." if "through" in data else "Rebuilt."],
                      data, next="store status")
    if "producer" not in data:
        then = {"missing": "store init", "initialized": "store ingest", "cursor-expired": "store status",
                "local-unread": "store ingest --local", "inputs-changed": "store ingest --local",
                "inputs-moved": "store ingest --local", "rebuild-required": "store rebuild", "unread": "store ingest"}.get(state, "")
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
        lines.append("This version supports the writer, local observations, briefing and pairs.")
    if report := data.get("briefing"):
        lines.append(f"Briefing · {report['state']} · activity through {report['through'] or 'unknown'}")
        if "briefs" in report:
            lines.append(f"  {report['briefs']} briefs and {report['runs']} runs · "
                         f"{report['brief_events']} brief and {report['run_events']} run events")
    if data.get("catalog") == "rebuild-required":
        lines.append("Use store rebuild to include canonical jobs and receipts.")
    if observed := data.get("local"):
        age = f" · {observed['age_seconds']:g} s old" if "age_seconds" in observed else ""
        lines.append(f"Local jobs · {observed['state']}{age} · store open")
    if stats := data.get("catalog_counts"):
        lines.append(f"Canonical records · {stats['jobs']} jobs, {stats['results']} receipts, {stats['dependencies']} dependencies")
        lines.append(f"{stats['missing_jobs']} receipts without jobs, {stats['mismatches']} mismatches, "
                     f"{stats['conflicts']} conflicts, {stats['invalid']} invalid records")
    if "record" in data:
        lines.extend(_record_lines(data["record"]))
        return Answer(lines, data, code=LATER if state in ("gap", "unverified") else DONE, whole=True)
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
    """Check recorded actions, canonical jobs, receipts and coverage. See store --help.

    Read only. Use --json for exact positions, source lag and the cursor for future changes."""
    from factory.operational import query
    return answer(query.read(ROOT))


@command("store init", CHANGE)
def init():
    """Create the private operational database once, outside the checkout.

    Reads .itl/operational-store.toml. An existing store is always left in place."""
    from factory.operational import database
    try:
        database.init(database.config(ROOT))
    except database.Error as error:
        return answer({"state": str(error)})
    return answer({"state": "initialized"})


@command("store ingest", START)
def ingest(*, follow=False, local=False, briefing=False, pairs=False):
    """Catch up to the writer ledger. Use --follow to keep ingesting from the integrated checkout.

    --local also observes this checkout's queue, attempts, claims and runner. Use store open to read it.
    --briefing includes --local plus briefs and runs. Use store compare --briefing to check the preview.
    --pairs also observes the pairs desk every 15 seconds while following, with a separate private permit.
    If a one-shot says pairs-reading, repeat it or start the follower to finish the history.
    The follower spaces out full local readings and warns after three consecutive discarded readings.
    One foreground process owns ingestion at a time. Restart a follower when its code changes."""
    from factory.operational import follow as stream
    return map(answer, stream.ingest(ROOT, follow=follow, local=local, briefing=briefing, pairs=pairs))


@command("store now")
def preview():
    """Preview the current Factory briefing using verified store inputs and live checks.

    Requires store ingest --briefing. Returns 3 for an unusable observation or a disclosure hold.
    The ordinary factory now remains live."""
    from factory.operational import briefing
    result = briefing.read(ROOT)
    if isinstance(result, Answer):
        return result
    return Answer([f"Briefing unavailable · {result['state']}"], result, code=LATER)


@command("store pairs")
def pairs():
    """Check the status, validity and two source pins of the permitted pairs board.

    Use --json for the complete guarded answer. No reading starts ingestion.
    Still reading means the follower needs another attempt to finish. The JSON remains unavailable.
    A refusal or unavailable observation returns 3 and carries no private diagnostic."""
    import json
    from factory.operational import pairs_read
    status, payload = pairs_read.read(ROOT)
    data = json.loads(payload)
    lines = ["Pairs · still reading" if status is pairs_read.READING[0] else f"Pairs · {data['state']}"]
    if status == 200:
        lines += [f"Scope {data['scope']} · epoch {data['epoch']} · version {data['version']}",
                  f"Checked {data['checkedAtMs']} · expires {data['expiresAtMs']} (UTC milliseconds)",
                  f"workPin {data['workPin']} · writerPin {data['writerPin'] or 'unknown'}"]
    return Answer(lines, data, code=DONE if status == 200 else LATER)


@command("store pairs-access", CHANGE)
def pairs_access(action, *, scope=None, audience=None, kept="strict"):
    """Deny access or authorize a fresh observation for one pairs viewer scope.

    Use deny to switch off. To allow, supply --scope with 32 lower-case hex characters
    and --audience fixture (isolated rehearsal) or loopback (operator terminal only).
    --kept strict blocks permanent holds. Use independent only with explicit approval
    to treat the board as separate from kept cases. Pending and unknown decisions always block."""
    from factory.operational import database, pairs_policy
    try:
        pairs_policy.configure(ROOT, database.config(ROOT), action, scope=scope, audience=audience, kept=kept)
    except Exception:
        return Answer(["Pairs access change failed."], {"state": "unchanged"}, code=NO)
    state = "disabled" if action == "deny" else "needs-refresh"
    return Answer([f"Pairs access · {state}"], {"state": state})


@command("store serve-pairs", START)
def serve_pairs(*, socket):
    """Serve GET /v2/pairs on a private Unix socket in the foreground.

    Give --socket an absolute path in a dedicated 0700 directory outside the checkout and store.
    A request never starts ingestion. Stop with Ctrl-C or SIGTERM. No other operation is supported."""
    from pathlib import Path
    import signal
    from threading import Event
    from factory.operational import database, pairs_read
    from factory.services import pairs_provider

    stop = Event()
    try:
        path = Path(socket)
        if (path.is_relative_to(database.config(ROOT).path.parent) or path.is_relative_to(ROOT) or
                any((folder / ".git").exists() or (folder / ".jj").exists() for folder in path.parents)):
            raise ValueError
        previous = {}
        try:
            for sig in (signal.SIGINT, signal.SIGTERM):
                previous[sig] = signal.signal(sig, lambda *_: stop.set())
            totals = pairs_provider.serve(path, lambda: pairs_read.read(ROOT), stop)
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)
    except (ValueError, OSError, RuntimeError, database.Error):
        return Answer(["Pairs socket unavailable."], {"state": "unavailable"}, code=NO)
    return Answer(["Pairs provider stopped.", " ".join(f"{k}={v}" for k, v in totals.items())],
                  {"state": "stopped", "outcomes": totals})


@command("store open")
def open_jobs(job=None, *, state=None, after=None, limit=25):
    """Show this checkout's last observed open jobs and reasons, or one job and its attempts.

    Populate with store ingest --local. Use --state STATE for an open state or give JOB to include
    a superseded job and retained attempts. Continue with --after CURSOR, 1 to 100 rows per page.
    This is a dated observation. Use store compare --local to check the same inputs and clock."""
    from factory.operational import open_jobs as observed
    return answer(observed.read(ROOT, job=job, state=state, after=after, limit=limit))


@command("store actions")
def actions(*, job=None, open=False, after="first", limit=25):
    """List recorded action occurrences, including the observation each clear resolved.

    Use --open for outstanding actions. Each page scans at most --limit rows (1 to 100).
    Repeat the same options with --after CURSOR to continue. Restart if membership changed."""
    from factory.operational import query
    return answer(query.read(ROOT, "actions", job=job, open_only=open,
                             after=None if after == "first" else after, limit=limit))


@command("store result")
def result(job, *, history=False, after="first", limit=25, follow=False):
    """Show a job and its canonical receipt at the saved position.

    --json includes exact blob and specification identities. --history includes admissions, moves,
    replacements and removals. Continue with --after CURSOR and --history (1 to 100 per page).
    --follow includes history and waits for further admissions. Resume with record.after from --json.
    A missing receipt says nothing about attempts or work in private checkouts."""
    from factory.operational import query
    if follow:
        from factory.operational import follow as stream
        return map(answer, stream.changes(ROOT, job=job, after=None if after == "first" else after,
                                          limit=limit, follow=True))
    return answer(query.read(ROOT, "result", job=job, history=history,
                             after=None if after == "first" else after, limit=limit))


@command("store compare")
def compare(*, local=False, briefing=False, pairs=False):
    """Compare saved history with a fresh replay and a Git tree at the same position.

    Reads the full retained history into temporary memory. --local compares the last local observation
    against Factory at the same inputs and clock instead. --briefing compares the preview's text,
    warning order and JSON to the live providers. --pairs compares the permitted board's open editor
    rounds with pairs updates at matching source pins. It returns counts only. Comparisons never
    advance the store."""
    if pairs:
        if briefing or local:
            return answer({"state": "bad-query"})
        from factory.operational import pairs_compare
        result = pairs_compare.read(ROOT)
        state = result["state"]
        lines = [f"Pairs comparison · {state}"]
        if "matched" in result:
            lines.append(f"Open editor rounds · {result['matched']} matched, {result['missing']} missing, "
                         f"{result['extra']} extra, {result['different']} differ. Support only · {result['support_only']}")
            if result["checks"]:
                lines.append(f"Check {result['checks']} round(s) with python3 factory pairs updates.")
        return Answer(lines, result, code=DONE if state == "agrees" else LATER)
    if briefing:
        if local:
            return answer({"state": "bad-query"})
        from factory.operational import briefing as report
        return answer(report.read(ROOT, compare=True))
    if local:
        from factory.operational import local as observations
        return answer(observations.compare(ROOT))
    from factory.operational import maintenance
    return answer(maintenance.run(ROOT))


@command("store rebuild", CHANGE)
def rebuild():
    """Replay this repository and atomically replace its verified views.

    Stop the follower first. Upgrades an action-only store. Existing readers finish their snapshots.
    All cursors on this database expire after a successful rebuild."""
    from factory.operational import maintenance
    return answer(maintenance.run(ROOT, rebuild=True))


@command("store changes")
def changes(*, after="first", limit=25, follow=False):
    """Read recorded observations and clears in order. Use --follow to keep reading.

    Start at the beginning or resume with --after CURSOR. Use changes_after from store status
    for future events only. --json gives one object per page of up to --limit rows (1 to 100)."""
    from factory.operational import follow as stream
    return map(answer, stream.changes(ROOT, after=None if after == "first" else after, limit=limit, follow=follow))
