"""The timing fields needed to rerun a policy, with one opaque handle per occurrence."""
import re

from . import engine, rules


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


def _times(row, *fields):
    values = {key: row[key] for key in fields}
    if any(n is not None and not engine.number(n) for n in values.values()):
        raise ValueError("invalid time observation")
    return values


def _steps(fact):
    if not isinstance(fact["steps"], list):
        raise ValueError("invalid step list")
    previous = 0
    for step in fact["steps"]:
        index = step["index"]
        if type(index) is not int or index <= previous:
            raise ValueError("invalid step order")
        previous = index
        out = dict(index=index, **_times(step, "timeout", "explicit", "wall"))
        trace = step.get("journal")
        if trace is not None:
            if trace["truncated"] is True:
                out["journal"] = {"truncated": True}
            else:
                samples = trace["samples"]
                if (not isinstance(samples, list) or len(samples) > 512
                        or any(not isinstance(sample, list) or len(sample) != 3 for sample in samples)
                        or step["stoppedFor"] not in (None, "ceiling", "stalled")
                        or type(step["overranTimeout"]) is not bool):
                    raise ValueError("invalid progress journal")
                # The runner checks each sample's time, CPU and output size, including
                # whether a sample was requested. Keep no other journal fields.
                journal = dict(schema=trace["schema"], truncated=trace["truncated"],
                               samples=samples, **_times(trace, "lastPoll"))
                rules.replay(out["timeout"], fact["ceiling"], fact["stall"], journal)
                out.update(journal=journal, stoppedFor=step["stoppedFor"], overranTimeout=step["overranTimeout"])
        if "preview" in step:
            from . import progress
            out["preview"] = progress.project(out, step["preview"], fact["ceiling"], fact["stall"])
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
        if not isinstance(fact["gap"], str) or not fact["gap"] or type(fact.get("invalid", False)) is not bool:
            raise ValueError("invalid evidence gap")
        if fact.get("invalid"):
            return dict(out, invalid=True, gap="invalid time evidence")
        return dict(out, gap="missing receipt" if fact["gap"] == "missing receipt" else "missing evidence")
    if ("purpose" not in out or "invalid" in fact
            or fact["status"] not in ("passed", "failed", "error", "timeout", "out-of-memory", "cancelled")
            or (fact["warning"] is not None and type(fact["warning"]) is not bool)
            or not isinstance(fact["contextSha256"], str) or not re.fullmatch("[0-9a-f]{64}", fact["contextSha256"])):
        raise ValueError("invalid recorded job")
    out.update(_times(fact, "estimate", "explicit", "timeout", "ceiling", "stall", "wall", "ratio"))
    return dict(out, status=fact["status"], warning=fact["warning"], steps=list(_steps(fact)))
