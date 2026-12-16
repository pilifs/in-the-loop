"""Map verified worker records and engine decisions to the original progress receipt."""
from . import digest, encode, engine, files, native, progress, rules, timing

_REASONS = {
    "NoPoll": "No timeout poll",
    "TooShort": "No room for an earlier stall stop on this clock",
    "Same": "Both rules agreed on stopping through the last poll",
    "Stop": "Preview requested a stall stop before the recorded end",
    "Later": "Preview was still running when the live rule stopped",
    "LaterThreshold": "Later threshold outside the earlier sampling comparison",
    "NoWindow": "Missing stall window",
    "NoClock": "Missing step clock and final poll",
    "Incomplete": "Incomplete progress journal",
    "EarlierPoll": "An earlier poll could have requested a sample",
    "SkippedSample": "The proposal skips the first preview sample",
    "NoPreview": "No preview samples for this threshold",
}


def summary(counts, names, expected):
    if (counts["changedSteps"] != expected or sum(counts[k] for k in progress.STATES) != expected
            or counts["matched"] != counts["same"] + counts["stop"] + counts["later"]
            or counts["equivalent"] > counts["matched"]):
        raise ValueError("incomplete stall comparison")
    for key in ("firstOpen", "firstStop"):
        if counts[key] is not None:
            counts[key] = names[counts[key]]
    if not counts["equivalent"]:
        del counts["equivalent"]
    return counts


def _render(decision, change, observed, window, steps):
    trace = observed.get("journal")
    last = trace["lastPoll"] if trace and not trace["truncated"] else None
    row = dict(index=change["index"], before=change["before"], after=change["after"], wall=change["wall"],
               stall=window, lastPoll=last, originalStop=observed.get("stoppedFor"), at=None, matched=False)
    if isinstance(decision, str):
        return dict(row, state="short", reason=_REASONS[decision])
    if "Open" in decision:
        return dict(row, state="open", reason=_REASONS[decision["Open"]])
    if "Blocked" in decision:
        blocker = steps[decision["Blocked"]]["index"]
        return dict(row, state="blocked", reason=f"Step {blocker} may change later work")
    outcome, equivalent = decision["Matched"]
    preview = observed["preview"]
    reason = _REASONS[outcome]
    row["matched"] = True
    if preview["stoppedFor"]:
        row["at"] = preview["journal"]["lastPoll"]
    if equivalent:
        row["equivalent"] = True
        samples = preview["journal"]["samples"]
        why = f"Same first sample at {samples[0][0]} s" if samples else "Neither threshold requested a sample"
        reason = f"{why}. {reason}"
    return dict(row, state=outcome.lower(), reason=reason)


def compare(report):
    """Accept the complete reviewed parent, including a signed or forked proposal."""
    if not native.library():
        return progress.compare(report)
    sources, batches = [], []
    for row in report["rows"]:
        if not row["steps"] or not row["open"]:
            continue
        fact = row["evidence"]
        window = fact.get("stall")
        if engine.number(window) and not timing.representable(window):
            return progress.compare(report)
        visited, entries = [], []
        for change, step in zip(row["steps"], fact["steps"], strict=True):
            before, after, wall = change["before"], change["after"], change["wall"]
            if before == after:
                continue
            if any(n is not None and not timing.representable(n) for n in (before, after, wall, fact["ceiling"])):
                return progress.compare(report)
            entries.append((before, after, wall, rules.progress_evidence(step, window if engine.number(window) else None)))
            visited.append((change, step))
        if entries:
            sources.append((row["id"], window, visited))
            batches.append((fact["ceiling"], entries))
    counts, replies = native.query({"Stalls": batches})
    expected = report["summary"]["changedSteps"]
    if len(replies) != expected:
        raise ValueError("unexpected stall decision count")
    decisions = iter(replies)
    rows = []
    for key, window, visited in sources:
        steps = []
        for change, step in visited:
            steps.append(_render(next(decisions), change, step, window, steps))
        rows.append(dict(id=key, steps=steps))
    return dict(schema="factory-stall-progress/v1", reviewSha256=digest(encode(files.receipt(report))),
                summary=summary(counts, [row["id"] for row in rows], expected), rows=rows)
