"""Explain ordinary review coverage from the desk's selected facts. Never inspect report prose."""
from factory.rules import pairs


def age(event, now_ms):
    at = event.get("at", 0)
    if not now_ms or not 0 < at <= now_ms:
        return ""
    minutes = (now_ms - at) // 60_000
    return f" ({minutes}m ago)" if minutes else " (less than 1m ago)"


def gap(person, target, since, earlier, now_ms):
    name = person["seat"]
    if not person["current"]:
        return f"Actions should verify the assignment and current report for {name}."
    report = person["progress"] or {}
    watch = person.get("watch") or {}
    state = report.get("state")
    later = report.get("seq", 0) > since
    when = "after handoff" if later else "before handoff"
    update = f"{name} reported {state} {when}{age(report, now_ms)}." if state else f"No report from {name}."
    if state == "reviewed":
        other = pairs.scope(person, "reviewed")
        if not other:
            why = "incomplete review evidence"
        elif other == target:
            why = "earlier review predates the current work"
        else:
            why = "different " + ", ".join(field for field, old, new in zip(
                ("phase", "base", "revision"), other, target) if old != new)
            if not later and other in earlier:
                why = "matches an earlier handoff · " + why
        update = f"{name} reported review{age(report, now_ms)} · {why}."
    if state == "blocked":
        return f"{update} Check the blocker and resume condition in {name}’s report."
    if watch.get("point") == "stop":
        return f"{update} {name} declared a stop{age(watch, now_ms)}. Actions should check whether a return is needed."
    if watch.get("point") == "start":
        return f"{update} {name} checked start{age(watch, now_ms)}."
    if state == "incomplete":
        return f"{update} Actions should check whether {name} needs a return."
    return update


def summary(row, now_ms=None):
    """The same short explanation on handoff, desk and updates. Without a clock it is stable for watches."""
    if row["closed"]:
        return ""
    people = row["seats"]
    workers = [p for p in people if p["role"] == "worker" and p["active"]]
    if len(workers) != 1 or any(p["role"] == "worker" and p["active"] is None for p in people):
        return "Actions should verify the worker assignment." if any(
            p["role"] == "worker" and p["active"] is not False for p in people) else ""
    worker, = workers
    name = worker["seat"]
    report = worker["progress"] or {}
    if not worker["current"]:
        return f"Actions should verify {name}’s assignment and report."
    if report.get("state") != "handoff":
        return f"No current handoff. {name} owns the next update."
    target = pairs.scope(worker, "handoff")
    if not target:
        return f"{name} should verify the handoff range and report."
    if row["baseReplaced"]:
        return f"{name} should refresh the handoff on the current base before review."
    if row["integration"]["state"] in pairs.INCLUDED:
        return "Inclusion recorded. Check each remaining assignment separately."
    reviewers = [p for p in people if p["role"] == "reviewer" and p["active"] is not False]
    if not reviewers:
        closed = ", ".join(p["seat"] for p in people if p["role"] == "reviewer")
        return ("Review outstanding." + (f" Closed review assignment · {closed}." if closed else "")
                + " Actions should verify the reviewer assignment.")
    matched = row["review"]["matches"]
    since = pairs.evidence_order(row["history"])[report["id"]]
    open_reviews = [p for p in reviewers if p["assignment"] not in matched]
    if not open_reviews:
        return "Matching review reported. Check verdicts separately."
    earlier = {(e.get("phase"), e.get("base"), e.get("revision")) for e in row["history"]
               if e["assignment"] == worker["assignment"] and e.get("state") == "handoff" and e["seq"] < since}
    names = ", ".join(p["seat"] for p in open_reviews if p["current"])
    need = f"Matching review due from {names}." if names else "Review outstanding."
    return " ".join([need, *(gap(p, target, since, earlier, now_ms) for p in open_reviews)])
