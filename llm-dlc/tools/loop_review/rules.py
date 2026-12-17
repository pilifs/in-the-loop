"""Normalize recorded time inputs and send complete measurement streams to the engine.

The raw rule source remains the contract for candidate programs and v1 receipts.
Only callers interpreting a captured step use the normalized override here.
"""
import math

from . import native, time_v1
from .time_v1 import (DEFAULT_FLOOR, DEFAULT_MULTIPLIER, DEFAULT_WARNING, JOURNAL,
                      StepProgress, job_limit, parse_seconds, warn)


# The same scoped program as local admission. Include workload sources
# and both gates. Keep the exact runner and policy identities separately.
CLOCK_CONTRACT = "c94cfc40d63debf536f3863896388af5da682d169645642b52689f941e382df0"


def effective(value):
    """The v1 worker commitment uses binary64. Refuse a lossy conversion."""
    if type(value) in (int, float) and value >= 0:
        try:
            number = float(value)
        except OverflowError:
            raise ValueError("worker limit exceeds binary64 range") from None
        if math.isfinite(number) and number == value:
            return number
    raise ValueError("worker limit cannot be represented exactly")


def same_limit(left, right):
    """Compare the worker's binary64 inputs, including the sign of zero."""
    a, b = effective(left), effective(right)
    return a == b and (a != 0 or math.copysign(1, a) == math.copysign(1, b))


def calls_step(override):
    # Capture discards raw numeric zero. A retained 0 comes from a nonempty
    # duration such as "0s", which the worker handles before invoking a rule.
    if override is None:
        return True
    if type(override) not in (int, float) or override < 0 or not math.isfinite(override):
        raise ValueError("invalid normalized step timeout")
    return override != 0


def step_limit(limit, spec):
    if not calls_step(spec.get("timeout")):
        return min(0.0, limit)
    return time_v1.step_limit(limit, spec)


def _seconds(value):
    if type(value) is int:
        return 0 <= value <= 2 ** 53
    return type(value) is float and math.isfinite(value) and value >= 0


def _trace(limit, journal):
    if (not _seconds(limit) or not isinstance(journal, dict) or journal.get("schema") != JOURNAL
            or journal.get("truncated") is not False or "lastPoll" not in journal
            or not isinstance(journal.get("samples"), list) or len(journal["samples"]) > 512):
        raise ValueError("unsupported or incomplete timeout journal")
    last = journal["lastPoll"]
    if last is not None and not _seconds(last):
        raise ValueError("unexpected final poll")
    for row in journal["samples"]:
        if (not isinstance(row, list) or len(row) != 3 or not _seconds(row[0])
                or row[1] is not None and not _seconds(row[1])
                or type(row[2]) is not int or not 0 <= row[2] < 2 ** 64):
            raise ValueError("unexpected timeout sample")
    return limit, journal["samples"], last


def _shared_types(traces, *, polls=None):
    # The v1 reader compares the exact JSON type at each shared clock.
    # Preserve that distinction before converting recorded seconds to f64.
    times, samples = {}, {}
    for _, rows, last in traces:
        if last is not None and times.setdefault(last, repr(last)) != repr(last):
            raise ValueError("inconsistent shared poll representation")
        occurrence = {}
        for when, cpu, _ in rows:
            key = (when, occurrence.get(when, 0)) if polls is not None else when
            if polls is not None:
                occurrence[when] = key[1] + 1
            if (times.setdefault(when, repr(when)) != repr(when)
                    or samples.setdefault(key, repr(cpu)) != repr(cpu)):
                raise ValueError("inconsistent shared sample representation")
    if polls is not None and any(t in times and times[t] != repr(t) for t in polls):
        raise ValueError("inconsistent shared poll representation")


def _portable(ceiling, stall, arms):
    if len(arms) == 1:
        (limit, journal), = arms
        return [time_v1.replay(limit, ceiling, stall, journal)]
    # Independent reference for differential checks of the union of all
    # observed polls. Missing CPU is a reading. Missing measurement is a gap.
    polls = set()
    for _, journal in arms:
        if journal["lastPoll"] is not None:
            polls.add(journal["lastPoll"])
        polls.update(row[0] for row in journal["samples"])
    return _measured(ceiling, stall, arms, sorted(polls))[0]


def replay_many(histories):
    """Each history supplies (ceiling, window, [(threshold, journal), ...]), live arm first."""
    checked, rows = [], []
    for ceiling, window, arms in histories:
        arms = list(arms)
        if not _seconds(ceiling) or not _seconds(window) or not arms:
            raise ValueError("invalid timeout history")
        traces = [_trace(*arm) for arm in arms]
        if len(traces) > 1:
            _shared_types(traces)
        rows.append((ceiling, window, traces))
        checked.append((ceiling, window, arms))
    if not native.library():
        return [_portable(*history) for history in checked]
    results = []
    replies = native.query({"Timeout": rows})
    for i, (result, (_, _, arms)) in enumerate(zip(replies, checked, strict=True)):
        if "Err" in result:
            raise ValueError(f"inconsistent timeout history {i + 1} · {result['Err']}")
        if len(result["Ok"]) != len(arms):
            raise ValueError("incomplete timeout replay")
        results.append([dict(stoppedFor=stop.lower() if stop else None, overranTimeout=overran)
                        for stop, overran in result["Ok"]])
    return results


def replay(timeout, ceiling, stall_window, journal):
    return replay_many([(ceiling, stall_window, [(timeout, journal)])])[0][0]


def ordered_steps(steps):
    """A receipt can omit skipped positions but cannot alias or reorder a recorded step."""
    if not isinstance(steps, list):
        raise ValueError("invalid step list")
    previous = 0
    for step in steps:
        if not isinstance(step, dict) or type(step.get("index")) is not int or step["index"] <= previous:
            raise ValueError("invalid step order")
        previous = step["index"]
        yield step


def validate_recording(step):
    """Validate the worker's claims before v1 can compare them by value.

    A well-typed disagreement about a decision is still a baseline violation.
    """
    trace = step["journal"]
    if not isinstance(trace, dict) or type(trace.get("truncated")) is not bool:
        raise ValueError("invalid timeout journal flag")
    if not trace["truncated"] or "overranTimeout" in step or "stoppedFor" in step:
        if (type(step.get("overranTimeout")) is not bool or "stoppedFor" not in step
                or step["stoppedFor"] not in (None, "ceiling", "stalled")):
            raise ValueError("invalid timeout decision fields")
    if trace["truncated"]:
        return

    _, samples, last = _trace(step.get("timeout"), trace)
    wall = step.get("wall")
    if wall is not None and (not _seconds(wall) or last is not None and last > wall + .001):
        raise ValueError("poll outside recorded step")
    if samples and (last is None or any(row[0] > last for row in samples)):
        raise ValueError("sample outside recorded polls")


def _copy(trace):
    # The projection can outlive the worker's mutable sample list.
    return dict(schema=JOURNAL, truncated=False, lastPoll=trace["lastPoll"],
                samples=[row.copy() for row in trace["samples"]])


def recording(step):
    """Keep only validated fields and detach the samples from the producer."""
    validate_recording(step)
    if step["journal"]["truncated"]:
        return dict(journal=dict(truncated=True))
    return dict(journal=_copy(step["journal"]), overranTimeout=step["overranTimeout"],
                stoppedFor=step["stoppedFor"])


def check_recordings(records, *, require_match=False):
    """Replay standalone traces before deciding which policies can use them.

    Each record supplies a validated step, ceiling and window. A complete
    preview already checked the live arm on the union of both clocks.
    """
    def flush():
        results = replay_many(pending)
        # Normally v1 reports disagreements as row-level violations. When
        # a budget is absent it never visits the steps. Refuse a contrary
        # receipt before a warning-only edit can select that occurrence.
        if require_match:
            for step, (result,) in zip(steps, results, strict=True):
                if any(step[key] != value for key, value in result.items()):
                    raise ValueError(f"baseline violation · step {step['index']} stop decision differs from receipt")

    pending, steps = [], []
    for step, ceiling, window in records:
        trace = step.get("journal")
        if trace is None or trace["truncated"]:
            continue
        if "preview" in step and not step["preview"]["journal"]["truncated"]:
            continue
        pending.append((ceiling, window, [(step["timeout"], trace)]))
        steps.append(step)
        # Limit temporary bridge storage even for a very long job.
        if len(pending) == 128:
            flush()
            pending, steps = [], []
    if pending:
        flush()


def _clock(polls, arms):
    """Check JSON types before binary64 conversion. A position may repeat a timestamp."""
    if not isinstance(polls, list) or len(polls) > 16_384 or not all(map(_seconds, polls)):
        raise ValueError("invalid poll clock")
    if any(set(journal) != {"schema", "samples", "lastPoll", "truncated"} for _, journal in arms):
        raise ValueError("invalid shared journals")
    traces = [_trace(*arm) for arm in arms]
    # At a repeated time either every running arm is due on every repeat
    # (zero window), or it can sample only at the first occurrence.
    _shared_types(traces, polls=polls)
    return traces


def _measured(ceiling, window, arms, polls):
    """Independent scalar reader for complete clocks, including repeated times."""
    readings, results = {}, []
    if any(a > b for a, b in zip(polls, polls[1:])):
        raise ValueError("out-of-order poll clock")
    for arm, (limit, trace) in enumerate(arms):
        policy = StepProgress(limit, ceiling, window)
        decision = None
        for i, t in enumerate(polls):
            decision = policy.poll(t)
            if decision == "sample":
                n = len(policy.samples)
                if n >= len(trace["samples"]) or trace["samples"][n][0] != t:
                    raise ValueError("missing timeout sample on recorded poll")
                _, cpu, size = trace["samples"][n]
                if readings.setdefault(i, (cpu, size)) != (cpu, size):
                    raise ValueError("conflicting timeout samples")
                decision = policy.observe(cpu, size)
            if decision:
                if not arm and i + 1 != len(polls):
                    raise ValueError("poll after live stop")
                break
        if policy.samples != trace["samples"] or policy.last_poll != trace["lastPoll"]:
            raise ValueError("inconsistent poll clock")
        results.append(dict(stoppedFor=decision, overranTimeout=policy.overran))
    return results, readings


def trial(step, after, ceiling, window):
    """Reference comparison on the unabridged clock, without a sampler."""
    shadow = step["preview"]
    arms = [(a["timeout"], a["journal"]) for a in (step, shadow)]
    polls = shadow["polls"]
    _clock(polls, arms)
    if not _seconds(window) or not _seconds(ceiling) or shadow["timeout"] >= step["timeout"]:
        raise ValueError("invalid stall preview")
    results, readings = _measured(ceiling, window, arms, polls)
    _check_arms(step, shadow, results)
    policy = StepProgress(after, ceiling, window)
    samples = 0
    for i, t in enumerate(polls):
        decision = policy.poll(t)
        if decision == "sample":
            if i not in readings:
                return dict(Missing=dict(samples=samples, poll=i))
            decision = policy.observe(*readings[i])
            samples += 1
        if decision:
            same = i + 1 == len(polls) and decision == step["stoppedFor"]
            return dict(Measured=dict(change="Same" if same else "Stop", samples=samples, stop=i))
    return dict(Measured=dict(change="Later" if step["stoppedFor"] else "Same", samples=samples, stop=None))


def _check_arms(step, observed, results):
    for arm, result in zip((step, observed), results, strict=True):
        if (arm.get("overranTimeout") is not result["overranTimeout"]
                or "stoppedFor" not in arm or arm["stoppedFor"] != result["stoppedFor"]):
            raise ValueError("stall journals disagree on shared polls")


def preview(step, observed, ceiling, window):
    """Check both streams on their common clock before projecting a preview."""
    if not isinstance(observed, dict) or not isinstance(step, dict):
        raise ValueError("invalid stall preview")
    arms = []
    for arm in (step, observed):
        trace = arm.get("journal")
        if not isinstance(trace, dict) or type(trace.get("truncated")) is not bool:
            raise ValueError("invalid stall journal")
        if not _seconds(arm.get("timeout")):
            raise ValueError("invalid stall threshold")
        arms.append((arm["timeout"], trace))
    limit, trace = arms[1]
    if limit >= step["timeout"] or not _seconds(ceiling) or not _seconds(window):
        raise ValueError("invalid stall preview")
    if trace["truncated"] or step["journal"]["truncated"]:
        return dict(timeout=limit, journal=dict(truncated=True))
    polls = observed.get("polls")
    if polls is None:
        results = replay_many([(ceiling, window, arms)])[0]
    else:
        traces = _clock(polls, arms)
        if native.library():
            reply = native.query({"Polls": (ceiling, window, traces, polls)})
            if "Err" in reply:
                raise ValueError("inconsistent poll clock · " + reply["Err"])
            results = [dict(stoppedFor=stop.lower() if stop else None, overranTimeout=overran)
                       for stop, overran in reply["Ok"]]
        else:
            results, _ = _measured(ceiling, window, arms, polls)
    last, wall = step["journal"]["lastPoll"], step["wall"]
    if last is not None and wall is not None and last > wall + .001:
        raise ValueError("poll outside recorded step")
    _check_arms(step, observed, results)
    projection = dict(timeout=limit, journal=_copy(trace), **results[1])
    if "polls" in observed:
        projection["polls"] = polls.copy() if polls is not None else None
    return projection


def progress_evidence(step, window):
    """Bind a validated step to the common-clock comparison without converting JSON truth values."""
    live = step.get("journal")
    preview = step.get("preview")
    if live is None and preview is None:
        return window, None, None
    traces = []

    def arm(source):
        trace = source["journal"]
        if trace.get("truncated") is True:
            return None
        info = _trace(source["timeout"], trace)
        traces.append(info)
        stop = source["stoppedFor"]
        overran = source["overranTimeout"]
        if type(overran) is not bool or stop not in (None, "ceiling", "stalled"):
            raise ValueError("invalid timeout decision fields")
        return info[1], info[2], stop.capitalize() if stop else None, overran

    original = arm(step)
    if preview is None:
        return window, original, None
    shadow = arm(preview)
    if shadow is None:
        if set(preview) != {"journal", "timeout"} or set(preview["journal"]) != {"truncated"}:
            raise ValueError("unexpected preview fields")
    else:
        if (original is None or set(preview) - {"polls"} != {"journal", "timeout", "stoppedFor", "overranTimeout"}
                or any(set(t) != {"schema", "truncated", "lastPoll", "samples"} for t in (live, preview["journal"]))):
            raise ValueError("invalid shared journals")
        polls = preview.get("polls")
        if polls is not None:
            _clock(polls, [(a["timeout"], a["journal"]) for a in (step, preview)])
            return window, original, (preview["timeout"], shadow), polls
        _shared_types(traces)
    return window, original, (preview["timeout"], shadow)
