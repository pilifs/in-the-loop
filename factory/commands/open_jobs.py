"""Wording for typed lifecycle reasons. Original runner messages can include arbitrary private text."""

from datetime import datetime, timezone

from ..run import Answer, DONE, LATER

REASON = {
    "uncommitted": "commit its job file to queue it",
    "invalid": "the job could not be read or validated",
    "unschedulable": "the runner cannot meet the job's requirements",
    "blocked": "a prerequisite failed or is unknown",
    "held": "the runner is holding admission",
    "waiting": "waiting for prerequisites",
    "deferred": "the runner deferred admission",
    "queued": "eligible for admission",
    "running": "claimed by the runner",
    "finished": "finished locally, awaiting collection",
    "recorded-elsewhere": "a receipt exists on another head",
    "superseded": "a later job passed",
    "brief-wait": "waiting for the required briefs to land",
    "invalid-brief": "invalid brief dependency",
    "claim-lost": "claim left by a stopped runner, eligible for retry",
    "claim-uncertain": "claim retained because the owner cannot be verified",
    "remote-claim": "claimed by another workspace's runner",
    "remote-finished": "finished in another workspace, awaiting its collector",
    "staging-unreadable": "a workspace's staged results cannot be read",
    "format-handover": "waiting for the runner to switch versions",
    "job-format": "the runner cannot read the job format",
    "operator-rehearsal": "operator rehearsal hold",
    "priority-hold": "held in the queue priorities",
    "runner-notice": "the local runner reported this decision",
    "remote-notice": "another workspace's runner reported this decision",
    "last-refusal": "the last runner refused the registered inputs",
    "drain": "the queue is draining",
    "setup-permit": "the early setup needs a current permit",
    "remote-runner": "waiting for another workspace's runner to claim it",
    "storage": "waiting for proof storage",
    "missing-job": "its job file is absent from the queue",
    "dependency-held": "a prerequisite is held",
    "dependency-blocked": "a prerequisite cannot run here",
    "source-permission": "a readiness request needs source permission",
}
# These say that a job has prerequisites. While holds apply, the text says no more than that it can't start.
OF_PREREQUISITES = frozenset(("blocked", "waiting", "dependency-held", "dependency-blocked", "source-permission"))
FIRST = ("failed", "unknown", "waiting", "satisfied")  # what stops a job comes before what doesn't
SHOWN = 3


def _time(at):
    return datetime.fromtimestamp(at, timezone.utc).isoformat(timespec="seconds")


def answer(data):
    runner = data.get("runner")
    lines = [f"Observed {_time(data['observed_at'])} · {data['state']} · {data['age_seconds']:g} s old"]
    if runner:
        state = "running elsewhere" if runner["away"] else "running" if runner["active"] else "stopped"
        lines.append(f"{data['open']} open · runner {state}" + (" · draining" if runner["drain"] else ""))
    if data["restricted"]:
        lines.append(f"Live holds apply · {data['withheld']} rows withheld on this page")
    for row in data["items"]:
        reason = "not ready to start" if data["restricted"] and row["reason"] in OF_PREREQUISITES else REASON[row["reason"]]
        if row["cancelled"]:
            reason += " after cancellation"
        details = [row["state"], reason]
        if row.get("closed_by"):
            details.append("closed by " + row["closed_by"])
        if row.get("result_head"):
            details.append("receipt on " + row["result_head"][:12])
        if row.get("origin"):
            details.append("from " + row["origin"][:12])
        if row.get("deadline"):
            details.append("collection window ends by " + _time(row["deadline"]))
        lines.append(f"  {row['job']}  " + " · ".join(details))
        known = row.get("dependencies", ())
        for dep in sorted(known, key=lambda dep: FIRST.index(dep["outcome"]))[:SHOWN]:
            target = dep["target"][:12] if dep["kind"] == "readiness" else dep["target"]
            lines.append(f"    {dep['kind']} {target} · {dep['outcome']}")
        if known and (left := row["needs"] - SHOWN) > 0:
            unread = row["needs"] - len(known)
            lines.append(f"    {left} more not shown" + (f", and the outcome of {unread} of them is not known here" if unread else ""))
    if data["attempts"]:
        lines.append(f"Retained attempts checked at {_time(data['attempts_at'])}")
    for attempt in data["attempts"]:
        lines.append(f"  recorded attempt {attempt.get('number', '?')} · {attempt['state']} {attempt.get('status') or ''}".rstrip())
    if data.get("attempts_truncated"):
        lines.append("Older attempts omitted. --limit 100 shows up to the latest 100.")
    if not data["items"] and not data["attempts"]:
        lines.append("No visible observation on this page.")
    if data["more"]:
        lines.append(f"More with the same options and --after {data['after']}")
    stale = data["state"] != "observed"
    return Answer(lines, data, next="store ingest --local" if stale else "", code=LATER if stale else DONE, whole=True)
