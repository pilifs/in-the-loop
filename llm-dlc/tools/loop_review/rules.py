"""Normalize recorded time inputs and send complete measurement streams to the engine.

The raw rule source remains the contract for candidate programs and v1 receipts.
Only callers interpreting a captured step use the normalized override here.
"""
import math

from . import native, time_v1
from .time_v1 import (DEFAULT_FLOOR, DEFAULT_MULTIPLIER, DEFAULT_WARNING, JOURNAL,
                      StepProgress, job_limit, parse_seconds, warn)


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


def _shared_types(traces):
    # The v1 reader compares the exact JSON type at each shared clock.
    # Preserve that distinction before converting recorded seconds to f64.
    times, samples = {}, {}
    for _, rows, last in traces:
        if last is not None and times.setdefault(last, repr(last)) != repr(last):
            raise ValueError("inconsistent shared poll representation")
        for when, cpu, _ in rows:
            if (times.setdefault(when, repr(when)) != repr(when)
                    or samples.setdefault(when, repr(cpu)) != repr(cpu)):
                raise ValueError("inconsistent shared sample representation")


def _portable(ceiling, stall, arms):
    if len(arms) == 1:
        (limit, journal), = arms
        return [time_v1.replay(limit, ceiling, stall, journal)]
    # Independent reference for differential checks of the union of all
    # observed polls. Missing CPU is a reading. Missing measurement is a gap.
    polls, readings = set(), {}
    first = arms[0][1]["lastPoll"]
    for _, journal in arms:
        last = journal["lastPoll"]
        if last is not None:
            if first is None or last > first:
                raise ValueError("preview outlived its live stream")
            polls.add(last)
        for elapsed, cpu, size in journal["samples"]:
            if readings.setdefault(elapsed, (cpu, size)) != (cpu, size):
                raise ValueError("conflicting timeout samples")
            polls.add(elapsed)
    results = []
    ordered = sorted(polls)
    for limit, journal in arms:
        policy = StepProgress(limit, ceiling, stall)
        stop = None
        for elapsed in ordered:
            stop = policy.poll(elapsed)
            if stop == "sample":
                if elapsed not in readings:
                    raise ValueError("missing timeout sample")
                stop = policy.observe(*readings[elapsed])
            if stop:
                break
        if policy.truncated or policy.last_poll != journal["lastPoll"] or policy.samples != journal["samples"]:
            raise ValueError("inconsistent shared timeout journals")
        results.append(dict(stoppedFor=stop, overranTimeout=policy.overran))
    return results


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


def check_recordings(records):
    """Replay standalone traces before deciding which policies can use them.

    Each record supplies a validated step, ceiling and window. A complete
    preview already checked the live arm on the union of both clocks.
    """
    pending = []
    for step, ceiling, window in records:
        trace = step.get("journal")
        if trace is None or trace["truncated"]:
            continue
        if "preview" in step and not step["preview"]["journal"]["truncated"]:
            continue
        pending.append((ceiling, window, [(step["timeout"], trace)]))
        # Limit temporary bridge storage even for a very long job.
        if len(pending) == 128:
            replay_many(pending)
            pending = []
    if pending:
        replay_many(pending)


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
    live, shadow = replay_many([(ceiling, window, arms)])[0]
    last, wall = step["journal"]["lastPoll"], step["wall"]
    if last is not None and wall is not None and last > wall + .001:
        raise ValueError("poll outside recorded step")
    for arm, result in ((step, live), (observed, shadow)):
        if (arm.get("overranTimeout") is not result["overranTimeout"]
                or "stoppedFor" not in arm or arm["stoppedFor"] != result["stoppedFor"]):
            raise ValueError("stall journals disagree on shared polls")
    return dict(timeout=limit, journal=_copy(trace), **shadow)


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
        if (original is None or set(preview) != {"journal", "timeout", "stoppedFor", "overranTimeout"}
                or any(set(t) != {"schema", "truncated", "lastPoll", "samples"} for t in (live, preview["journal"]))):
            raise ValueError("invalid shared journals")
        _shared_types(traces)
    return window, original, (preview["timeout"], shadow)
