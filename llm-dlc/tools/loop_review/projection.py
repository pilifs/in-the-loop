"""The timing fields needed to rerun a policy, with one opaque handle per occurrence."""
import re

from . import engine, rules

STATUSES = ("passed", "failed", "error", "timeout", "out-of-memory", "cancelled")
JOB_TIMES = ("estimate", "explicit", "timeout", "ceiling", "stall", "wall", "ratio")
STEP_TIMES = ("timeout", "explicit", "wall")


def check_result(fact):
    """A job without a receipt contributes neither a status nor a measured duration."""
    gap, status, wall = fact.get("gap"), fact.get("status"), fact.get("wall")
    if gap is not None:
        if not isinstance(gap, str) or not gap or status is not None or wall is not None:
            raise ValueError("invalid worker evidence gap")
    elif status not in STATUSES or wall is not None and not engine.number(wall):
        raise ValueError("invalid worker status or duration")


def alias(index):
    # Fixed width preserves the order checked by engine.review.
    if type(index) is not int or not 1 <= index <= 999999:
        raise ValueError("expected a one-based job position of at most six digits")
    return f"job-{index:06d}"


def remap(policy, ids):
    """Keep both intent and exceptions while replacing the names in a policy."""
    engine.check_policy(policy, ids)
    keep = [ids[key] for key in policy["keepJobs"]]
    if any(not isinstance(k, str) or not re.fullmatch(r"job-[0-9]{6}", k) or k == "job-000000" for k in keep):
        raise ValueError("expected ordinal job aliases")
    mapped = dict(policy, keepJobs=sorted(keep))
    engine.check_policy(mapped, set(ids.values()))
    return mapped


def _check_times(row, fields):
    for key in fields:
        value = row.get(key)
        if value is not None and not engine.number(value):
            raise ValueError(f"invalid time observation for {key}")


def checked_steps(fact):
    """Validate normalized observations before any rule can coerce a value.

    Capture has already parsed durations. Keep absent measurements and
    exact integer or float representations for the pinned reader.
    """
    check_result(fact)
    if ("invalid" in fact and (type(fact["invalid"]) is not bool or not fact.get("gap"))
            or fact.get("warning") is not None and type(fact["warning"]) is not bool):
        raise ValueError("invalid worker evidence flag")
    _check_times(fact, JOB_TIMES)
    for step in rules.ordered_steps(fact.get("steps", [])):
        _check_times(step, STEP_TIMES)
        yield step


def _steps(fact):
    for step in checked_steps(fact):
        out = dict(index=step["index"], **{k: step[k] for k in STEP_TIMES})
        if step.get("journal") is not None:
            out.update(rules.recording(step))
        if "preview" in step:
            out["preview"] = rules.preview(out, step["preview"], fact["ceiling"], fact["stall"])
        yield out


def project(fact, index, commitment):
    """Rebuild from allowed fields only. Reproject to check an opening or a received row."""
    if not isinstance(commitment, str) or not re.fullmatch("[0-9a-f]{64}", commitment):
        raise ValueError("invalid job commitment")
    out = dict(id=alias(index), withheld=True, commitment=commitment, contextSha256=commitment)
    if "purpose" in fact:
        if fact["purpose"] not in engine.PURPOSES:
            raise ValueError("unknown purpose")
        out["purpose"] = fact["purpose"]
    if "gap" in fact:
        check_result(fact)
        if not isinstance(fact["gap"], str) or not fact["gap"] or type(fact.get("invalid", False)) is not bool:
            raise ValueError("invalid evidence gap")
        if fact.get("invalid"):
            return dict(out, invalid=True, gap="invalid time evidence")
        return dict(out, gap="missing receipt" if fact["gap"] == "missing receipt" else "missing evidence")
    if ("purpose" not in out or "steps" not in fact
            or not isinstance(fact["contextSha256"], str) or not re.fullmatch("[0-9a-f]{64}", fact["contextSha256"])):
        raise ValueError("invalid recorded job")
    out.update({k: fact[k] for k in JOB_TIMES})
    steps = list(_steps(fact))
    rules.check_recordings((s, fact["ceiling"], fact["stall"]) for s in steps)
    return dict(out, status=fact["status"], warning=fact["warning"], steps=steps)
