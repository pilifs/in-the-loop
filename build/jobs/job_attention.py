"""Operational reasons derived from job facts. These projections never decide admission or dispatch."""
import hashlib


def hooks(previous, collected, runs, at):
    """Fold hook outcomes. An intervening collect which doesn't run the hook cannot clear it."""
    current = dict((previous or {}).get("hookIncidents") or {})
    if previous and "hookIncidents" not in previous:
        current = hooks(None, previous.get("collected") or [], previous.get("hooks") or [], previous.get("at"))
    for row in runs:
        key = hashlib.sha256(row["command"].encode()).hexdigest()
        prior = current.get(key, {})
        if row.get("exitCode"):
            prior = prior if prior and not prior.get("clearedAt") else {}
            current[key] = {"openedAt": prior.get("openedAt") or at,
                            "jobs": sorted(set(prior.get("jobs", [])) | set(collected))}
        elif prior and not prior.get("clearedAt"):
            current[key] = {**prior, "clearedAt": at}
    return current


def passed_successors(jobs):
    """Walk backwards from passing results. Cycles and multiple successors each settle once."""
    parents, frontier = {}, []
    for row in jobs:
        if row.get("supersedes"):
            parents.setdefault(row["id"], set()).add(row["supersedes"])
        for child in row.get("supersededBy") or []:
            parents.setdefault(child, set()).add(row["id"])
        if (row.get("result") or {}).get("status") == "passed":
            frontier.append((row["id"], row["id"]))
    cleared = {}
    for child, passing in frontier:
        for parent in sorted(parents.get(child, ())):
            if parent != passing and parent not in cleared:
                cleared[parent] = passing
                frontier.append((parent, passing))
    return cleared


def from_receipt(receipt):
    return {"id": receipt["id"], "state": "collected", "result": receipt,
            "supersedes": ((receipt.get("job") or {}).get("spec") or {}).get("supersedes")}


def reasons(row, cleared=None, incidents=None):
    job, state, receipt = row["id"], row.get("state"), row.get("result") or {}
    found = []

    def add(kind, level, source, observed=None, **identity):
        entry = {"job": job, "reason": kind, "level": level, "source": source, "observedAt": observed, **identity}
        if entry not in found:
            found.append(entry)

    when = receipt.get("finishedAt")
    if receipt.get("problem") or state == "unknown":
        add("observation-unavailable", "action", "receipt" if receipt else "queue", when)
    elif receipt.get("status"):
        if later := (cleared or {}).get(job):
            add("passed-successor", "cleared", "receipt", when, successor=later)
        else:
            if receipt["status"] != "passed":
                add("job-" + receipt["status"], "action", "receipt", when)
            if (receipt.get("collected") or {}).get("conflicts"):
                add("outputs-unapplied", "action", "collector", when)
            for note in receipt.get("attention") or []:
                if ("was held back" in note and "CPU quota" in note) or "the estimate" in note:
                    add("resource-estimate", "info", "receipt", when)
                elif "not applied" in note:
                    add("outputs-unapplied", "action", "collector", when)
                elif receipt["status"] == "passed":
                    kind = "unresolved-receipt-note"
                    if note.startswith("this resolution fetched from"):
                        kind = "dependency-source-review"
                    elif "no verdict" in note:
                        kind = "verifier-no-verdict"
                    elif "kernel killed" in note or "running out of memory" in note:
                        kind = "memory-pressure"
                    elif "was not produced" in note:
                        kind = "declared-output-missing"
                    add(kind, "action", "receipt", when)
            if not found:
                add("job-passed", "info", "receipt", when)
    elif state == "superseded":
        add("passed-successor", "cleared", "queue", successor=row.get("closedBy") or (cleared or {}).get(job))
    elif state == "recorded-elsewhere":
        add("receipt-on-other-head", "info", "queue", commit=receipt.get("commit"))
    elif state in ("invalid", "unschedulable", "blocked", "uncommitted"):
        add("job-" + state, "action", "queue", row.get("submittedAt"))
    elif state == "collected":
        add("observation-unavailable", "action", "receipt", when)
    else:
        claim = row.get("claim") or {}
        add("job-" + (state or "unknown"), "wait", "queue", claim.get("at") or row.get("submittedAt"))
    for key, incident in (incidents or {}).items():
        if job in incident["jobs"]:
            level = "cleared" if incident.get("clearedAt") else "action"
            add("collection-hook", level, "collector", incident.get("clearedAt") or incident["openedAt"],
                hook=key, occurrence=incident["openedAt"])
    return found


def annotate(jobs, last_collect=None):
    cleared = passed_successors(jobs)
    incidents = hooks(last_collect, [], [], None)
    for row in jobs:
        row["operationalReasons"] = reasons(row, cleared, incidents)
