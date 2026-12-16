"""Check observed stall decisions and bound what an earlier threshold could do on recorded clocks."""
from collections import Counter

from . import digest, encode, engine, files, rules

STATES = ("short", "same", "open", "stop", "later", "blocked")


def _shared_polls(step, preview, ceiling, stall):
    """Replay the union of the two compressed journals.

    A sample requested by either policy is a known poll for BOTH policies until one stops.
    Neither replay in isolation would catch a disagreeing measurement or a missing first sample
    on a poll known only from the other journal.
    """
    samples = {}
    times = set()
    for arm in (step, preview):
        trace = arm["journal"]
        last = trace["lastPoll"]
        if last is not None:
            if not engine.number(last) or (step["wall"] is not None and last > step["wall"] + .001):
                raise ValueError("poll outside recorded step")
            times.add(last)
        if (trace["schema"] != rules.JOURNAL or trace["truncated"] is not False
                or not isinstance(trace["samples"], list) or len(trace["samples"]) > 512):
            raise ValueError("invalid stall journal")
        for elapsed, cpu, size in trace["samples"]:
            if (not engine.number(elapsed) or (cpu is not None and not engine.number(cpu))
                    or type(size) is not int or size < 0):
                raise ValueError("invalid stall sample")
            times.add(elapsed)
            samples[elapsed] = (cpu, size)

    polls = sorted(times)
    for arm in (step, preview):
        policy = rules.StepProgress(arm["timeout"], ceiling, stall)
        decision = None
        for elapsed in polls:
            decision = policy.poll(elapsed)
            if decision == "sample":
                if elapsed not in samples:
                    raise ValueError("missing measurement on a shared poll")
                decision = policy.observe(*samples[elapsed])
            if decision:
                break
        if (decision != arm["stoppedFor"] or policy.overran is not arm["overranTimeout"]
                or encode(policy.journal()) != encode(arm["journal"])):
            raise ValueError("stall journals disagree on shared polls")


def project(step, preview, ceiling, stall):
    """Allow only bounded observations, dropping both claims about an incomplete preview."""
    limit, trace = preview["timeout"], preview["journal"]
    if (not all(engine.number(n) for n in (limit, step["timeout"], ceiling, stall))
            or limit >= step["timeout"] or type(trace["truncated"]) is not bool):
        raise ValueError("invalid stall preview")
    if trace["truncated"] or step["journal"]["truncated"]:
        return dict(timeout=limit, journal=dict(truncated=True))
    result = dict(timeout=limit, journal={k: trace[k] for k in ("schema", "truncated", "lastPoll", "samples")},
                  stoppedFor=preview["stoppedFor"], overranTimeout=preview["overranTimeout"])
    _shared_polls(step, result, ceiling, stall)
    return result


def _classify(change, observed, fact):
    live = observed.get("journal")
    preview = observed.get("preview")
    limit, wall = change["after"], change["wall"]
    stall, ceiling = fact.get("stall"), fact["ceiling"]
    last = live.get("lastPoll") if live and not live["truncated"] else None
    row = dict(index=change["index"], before=change["before"], after=limit, wall=wall, stall=stall,
               lastPoll=last, originalStop=observed.get("stoppedFor"), at=None, matched=False)

    def result(state, reason):
        return dict(row, state=state, reason=reason)

    if limit > change["before"]:
        return result("open", "Later threshold outside the earlier sampling comparison")
    if not engine.number(stall):
        return result("open", "Missing stall window")
    if last is not None and (not engine.number(last) or (engine.number(wall) and last > wall + .001)):
        raise ValueError("poll outside recorded step")
    if preview is not None:
        checked = project(observed, preview, ceiling, stall)
        if encode(checked) != encode(preview):
            raise ValueError("unexpected preview fields")
        if preview["timeout"] == limit and not preview["journal"]["truncated"]:
            row["matched"] = True
            if preview["stoppedFor"]:
                row["at"] = preview["journal"]["lastPoll"]
                if row["at"] != last or preview["stoppedFor"] != row["originalStop"]:
                    return result("stop", "Preview requested a stall stop before the recorded end")
            elif row["originalStop"]:
                return result("later", "Preview was still running when the live rule stopped")
            return result("same", "Both rules agreed on stopping through the last poll")

    # The first possible sample is strictly after the limit. A second one can
    # stop for a stall only after at least one whole window. Allow a millisecond
    # for the runner's rounded step clock. An unchanged hard ceiling wins first.
    if live and not live["truncated"]:
        if last is None:
            return result("short", "No timeout poll")
        end = last
    elif engine.number(wall):
        end = wall + .001
    else:
        return result("open", "Missing step clock and final poll")
    end = min(end, ceiling)
    if end <= limit or end - limit < stall:
        return result("short", "No room for an earlier stall stop on this clock")
    if preview is not None:
        if preview["timeout"] != limit:
            return result("open", "Different preview threshold")
        return result("open", "Incomplete progress journal")
    return result("open", "No preview samples for this threshold")


def compare(report):
    rows = []
    counts = Counter()
    first = {}
    for row in report["rows"]:
        if not row["steps"]:
            continue
        fact = row["evidence"]
        steps = []
        blocked = None
        for change, observed in zip(row["steps"], fact["steps"], strict=True):
            if change["before"] == change["after"]:
                continue
            item = _classify(change, observed, fact)
            if blocked is not None:
                item.update(state="blocked", reason=f"Step {blocked} may change later work", at=None, matched=False)
            elif item["state"] in ("stop", "later", "open"):
                blocked = item["index"]
            state = item["state"]
            first.setdefault(state, row["id"])
            counts[state] += 1
            counts["matched"] += item["matched"]
            steps.append(item)
        if steps:
            rows.append(dict(id=row["id"], steps=steps))
    summary = dict(changedSteps=report["summary"]["changedSteps"], matched=counts["matched"],
                   firstStop=first.get("stop"), firstOpen=first.get("open"), **{k: counts[k] for k in STATES})
    if sum(summary[k] for k in STATES) != summary["changedSteps"]:
        raise ValueError("incomplete stall comparison")
    return dict(schema="factory-stall-progress/v1", reviewSha256=digest(encode(files.receipt(report))),
                summary=summary, rows=rows)


def describe(data):
    s = data["summary"]
    print(f"Stall decisions on recorded clocks · {s['changedSteps']:,} changed steps · "
          f"{s['short']:,} too short for an earlier stall stop · {s['open']:,} unresolved · {s['blocked']:,} dependent")
    print(f"  {s['matched']:,} matching previews · {s['same']:,} same stop decision · "
          f"{s['stop']:,} stopped earlier · {s['later']:,} still running at a live stop")
    for key, label in (("firstStop", "First earlier stop"), ("firstOpen", "First unresolved")):
        if s[key]:
            print(label, "·", s[key])
    print("No signals sent by the preview. A changed worker outcome remains open.")
    print("Progress SHA-256", digest(encode(data)))


def settings(report):
    """Produce an inactive TOML example. A job exception or undeclared scope cannot be carried forward."""
    policy, summary = report["policy"], report["summary"]
    selected = sorted(set(engine.PURPOSES) - set(policy["keep"]))
    if (policy["keepJobs"] or not selected or not summary["changedSteps"] or summary["violations"]
            or ("all" not in policy["allow"] and not set(selected) <= set(policy["allow"]))
            or policy["multiplier"] > rules.DEFAULT_MULTIPLIER or policy["floor"] > rules.DEFAULT_FLOOR):
        raise ValueError("preview needs a valid earlier rule with every changed purpose declared and no named exceptions")
    return (f'# Observer only · reviewed receipt SHA-256 {digest(encode(files.receipt(report)))}\n'
            '[runner.stall_preview]\n'
            f'multiplier = {policy["multiplier"]}\nfloor = {policy["floor"]}\n'
            f'purposes = {encode(selected).decode()}\n').encode()
