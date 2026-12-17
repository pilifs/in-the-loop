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
    if "Missing" in decision:
        request = decision["Missing"]
        i = request["poll"]
        when = observed["preview"]["polls"][i]
        return dict(row, state="open", samples=request["samples"], missingPoll=i + 1, missingAt=when,
                    reason=f"No measurement for poll {i + 1} at {when} s")
    if "Measured" in decision:
        result = decision["Measured"]
        i = result["stop"]
        if i is not None:
            row["at"] = observed["preview"]["polls"][i]
            row["stopPoll"] = i + 1
        outcome = result["change"]
        reason = {"Same": _REASONS["Same"], "Stop": "Proposed rule requested a different stop",
                  "Later": "Proposed rule was still running at the live stop"}[outcome]
        row.update(state=outcome.lower(), samples=result["samples"], matched=True, reason=reason)
        return row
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


def reference(report):
    """Independent per-poll oracle for portable reads and sweep audits."""
    if not any("polls" in s.get("preview", {}) for row in report["rows"] for s in row["evidence"].get("steps", [])):
        return progress.compare(report)
    rows = []
    expected = report["summary"]["changedSteps"]
    counts = dict(changedSteps=expected, matched=0, equivalent=0, firstOpen=None, firstStop=None,
                  **dict.fromkeys(progress.STATES, 0))
    for row in report["rows"]:
        if not row["steps"]:
            continue
        fact = row["evidence"]
        blocked = None
        steps = []
        for change, step in zip(row["steps"], fact["steps"], strict=True):
            if change["before"] == change["after"]:
                continue
            preview = step.get("preview", {})
            if preview.get("polls") is not None:
                decision = rules.trial(step, change["after"], fact["ceiling"], fact["stall"])
                item = _render(decision, change, step, fact["stall"], steps)
            else:
                if "polls" in preview:
                    step = dict(step, preview={k: v for k, v in preview.items() if k != "polls"})
                item = progress._classify(change, step, fact)
            if blocked is not None:
                item = _render(dict(Blocked=blocked), change, step, fact.get("stall"), steps)
            state = item["state"]
            if state in ("stop", "open", "later"):
                blocked = len(steps)
            if state in ("stop", "open") and counts["first" + state.title()] is None:
                counts["first" + state.title()] = len(rows)
            counts[state] += 1
            counts["matched"] += item["matched"]
            counts["equivalent"] += item.get("equivalent", False)
            steps.append(item)
        if steps:
            rows.append(dict(id=row["id"], steps=steps))
    return dict(schema="factory-stall-progress/v1", reviewSha256=digest(encode(files.receipt(report))),
                summary=summary(counts, [row["id"] for row in rows], expected), rows=rows)


def describe(data):
    decisions = [(row["id"], step) for row in data["rows"] for step in row["steps"] if "samples" in step]
    if not decisions:
        return progress.describe(data)
    s = data["summary"]
    print(f"Stall decisions on {s['changedSteps']:,} changed steps · {s['same']:,} same · "
          f"{s['stop']:,} earlier stops · {s['later']:,} still running at a live stop · "
          f"{s['short']:,} too short · {s['open']:,} unresolved · {s['blocked']:,} dependent")
    print(f"Replayed {len(decisions):,} complete clocks · {sum(step['samples'] for _, step in decisions):,} samples reused")
    for key, item in decisions:
        if "missingPoll" in item:
            print(f"First missing measurement · {key} · step {item['index']} · {item['reason']}")
            break
    for key, label in (("firstStop", "First earlier stop"), ("firstOpen", "First unresolved")):
        if s[key]:
            print(label, "·", s[key])
    print("No signals sent by the preview. A changed worker outcome remains open.")
    print("Progress SHA-256", digest(encode(data)))


def compare(report):
    """Accept the complete reviewed parent, including a signed or forked proposal."""
    if not native.library():
        return reference(report)
    sources, batches = [], []
    for row in report["rows"]:
        if not row["steps"] or not row["open"]:
            continue
        fact = row["evidence"]
        window = fact.get("stall")
        if engine.number(window) and not timing.representable(window):
            return reference(report)
        visited, entries = [], []
        for change, step in zip(row["steps"], fact["steps"], strict=True):
            before, after, wall = change["before"], change["after"], change["wall"]
            if before == after:
                continue
            if any(n is not None and not timing.representable(n) for n in (before, after, wall, fact["ceiling"])):
                return reference(report)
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
