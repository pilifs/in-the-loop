"""Bind v1 time evidence to the Rust budget index. Keep engine.py as the
pinned source-only reader and independent receipt oracle.
"""
from collections import Counter
from json.encoder import encode_basestring_ascii
import json
import math
import re
import struct

from . import digest, engine, native, rules

_GROUPS = {purpose: i for i, purpose in enumerate(engine.PURPOSES)}
_CONTEXT = re.compile("[0-9a-f]{64}")
_EMPTY = (None, None, (), 0)


def representable(value):
    if type(value) is int:
        return 0 <= value <= 2**53
    return type(value) is float and math.isfinite(value) and math.copysign(1, value) > 0


def terms(policy):
    return policy["multiplier"], policy["floor"]


def _terms(policy):
    return terms(policy), policy["warning"]


def _mask(purposes):
    if "all" in purposes:
        return (1 << (len(engine.PURPOSES) + 1)) - 1
    return sum(1 << engine.PURPOSES.index(purpose) for purpose in purposes)


def trial(policy, positions):
    return (_terms(policy), _mask(policy["keep"]), _mask(policy["allow"]), [positions[k] for k in policy["keepJobs"]])


def _link(fact, link):
    from inbox_policy import flagged

    if not fact.get("status"):
        return False
    flags = [flagged(fact["status"], link["otherAttention"] + warning, link["conflicts"])
             for warning in (0, 1)]
    return flags[0] != flags[1]


def _inputs(facts, inbox):
    """Project in occurrence order. Keep the reason for every withheld arm."""
    rows, coverage, clocks = [], [], []
    for i, fact in enumerate(facts):
        # A raw import can encode an empty marker literally. Its
        # JSON type is part of the v1 receipt even when it signals no gap.
        if (fact.get("gap") is not None and not fact["gap"]) or not isinstance(fact["id"], str):
            return None
        group = _GROUPS.get(fact.get("purpose"), len(_GROUPS))
        request = signal = None
        base = _EMPTY
        if fact.get("gap"):
            base = engine.baseline(fact)
        else:
            if not _CONTEXT.fullmatch(fact["contextSha256"]):
                raise ValueError("missing request context")
            if (fact.get("invalid") or not representable(fact.get("ratio"))
                    or type(fact.get("warning")) is not bool or not representable(fact.get("ceiling"))
                    or not representable(fact.get("timeout")) or not representable(fact.get("estimate"))):
                # The original reader supplies the vocabulary and precedence
                # of legacy gaps. Never send an inexact number to the index.
                base = engine.baseline(fact)
            if not base[2] and not base[1]:
                if not representable(fact["ratio"]):
                    return None
                signal = fact["ratio"], fact["warning"]
            if not base[2] and not base[0]:
                estimate, explicit = fact["estimate"], fact["explicit"]
                ceiling, before = fact["ceiling"], fact["timeout"]
                if (base is not _EMPTY and not all(map(representable, (estimate, ceiling, before)))
                        or explicit is not None and not representable(explicit)
                        or type(estimate) is int and ceiling >= 2**53):
                    return None
                stages = []
                for step in fact["steps"]:
                    limit = step.get("timeout")
                    if limit is None:
                        # A missing stage can coexist with a usable signal
                        # or an earlier violation in the same occurrence.
                        base = engine.baseline(fact)
                        if base[2]:
                            signal = None
                        while clocks and clocks[-1][0] == i:
                            clocks.pop()
                        break
                    override, elapsed = step["explicit"], step["wall"]
                    if (not representable(limit) or override is not None and not representable(override)
                            or elapsed is not None and not representable(elapsed)):
                        return None
                    stages.append((override, limit, elapsed))
                    trace = step.get("journal")
                    if base is _EMPTY and trace is not None and not trace["truncated"]:
                        clocks.append((i, step))
                else:
                    request = estimate, explicit, ceiling, before, stages
        linked = None
        if request and "status" not in fact:
            return None
        if inbox and (link := inbox.get(fact["id"])):
            if signal is not None and not fact.get("status"):
                return None
            linked = _link(fact, link)
        rows.append((group, request, signal, fact.get("status") == "passed", linked))
        coverage.append(base)
    for start in range(0, len(clocks), 128):
        part = clocks[start:start + 128]
        results = rules.replay_many((facts[i]["ceiling"], facts[i]["stall"], [(s["timeout"], s["journal"])])
                                    for i, s in part)
        for (i, step), (result,) in zip(part, results, strict=True):
            if coverage[i][2]:
                continue
            if any(step[k] != v for k, v in result.items()):
                # Reopen the whole occurrence to preserve ordered diagnostics.
                coverage[i] = engine.baseline(facts[i])
                rows[i] = rows[i][0], None, None, rows[i][3], rows[i][4]
            else:
                coverage[i] = None, None, (), coverage[i][3] + 1
    return rows, coverage


def _unbudgeted(facts):
    for fact in facts:
        if fact.get("gap") or fact.get("estimate") is None or fact.get("timeout") is None:
            for step in fact.get("steps", []):
                if step.get("journal") is not None:
                    rules.validate_recording(step)
                    # A caller supplying facts directly may not have checked
                    # a preview. Always compare the independent live arm.
                    yield {k: v for k, v in step.items() if k != "preview"}, fact.get("ceiling"), fact.get("stall")


def _prepare(facts, inbox=None, *, progress=False):
    rules.check_recordings(_unbudgeted(facts), require_match=True)
    if not native.library() or (inputs := _inputs(facts, inbox)) is None:
        return None, None
    rows, coverage = inputs
    if progress:
        observed = []
        for row, fact in zip(rows, facts, strict=True):
            steps = []
            if row[1] is not None:
                window = fact.get("stall")
                if engine.number(window) and not representable(window):
                    return None, None
                window = window if engine.number(window) else None
                steps = [rules.progress_evidence(step, window) for step in fact["steps"]]
            observed.append((row, steps))
        index = native.Prepared({"ObservedPolicies": (_terms(engine.DEFAULT), observed)})
    else:
        index = native.Prepared({"Policies": (_terms(engine.DEFAULT), rows)})
    for i in index.query("Violations"):
        coverage[i] = engine.baseline(facts[i])
        if not coverage[i][2]:
            raise ValueError("budget index disagrees with the original receipt")
    return index, coverage


def baselines(facts):
    """Use the same baseline before a source review asks its first question."""
    try:
        _, coverage = _prepare(facts)
        return coverage if coverage is not None else [engine.baseline(f) for f in facts]
    except (KeyError, TypeError, AttributeError, OverflowError) as exc:
        raise ValueError("invalid baseline input") from exc


# bridge/src/budgets.rs sends one record per fact and one byte per
# visible stage. The original arrays give both sections their lengths.
_RECORD = struct.Struct("<B??BBd")
_OUTCOMES = ("unknown", "preserved", "intended", "unexpected")
_SIGNALS = (None, False, True)


def _typed(value, origin, fact, terms):
    # The Rust selector reports which operand won, including exact ties.
    # V1 parses every explicit duration as a float.
    if origin == 3:
        return terms["floor"]
    if origin == 4:
        return fact["ceiling"]
    if origin == 2 and type(terms["multiplier"]) is int and type(fact["estimate"]) is int:
        return int(value)
    return value


def _report(history, sha, policy, coverage, packet):
    facts = history["jobs"]
    start = packet.index(b"\n") + 1
    counts = json.loads(packet[:start])
    end = start + len(facts) * _RECORD.size
    decisions = _RECORD.iter_unpack(memoryview(packet)[start:end])
    parts = iter(memoryview(packet)[end:])
    gaps, walls, rows = Counter(), [], []
    signal_only = terms(policy) == terms(engine.DEFAULT) and policy["warning"] != engine.DEFAULT["warning"]
    plans = warnings = journals = violations = linked = missing = stages = 0
    for fact, base, d in zip(facts, coverage, decisions, strict=True):
        status, kept, opened, result, origin, value = d
        outcome, warning = _OUTCOMES[status], _SIGNALS[result]
        key = fact["id"]
        plan, signal, errors, checked = base
        before, after, steps = {}, {}, []
        row = dict(id=key, purpose=fact.get("purpose"), outcome=outcome, open=opened, violations=list(errors),
                   before=before, after=after, steps=steps, evidence=fact, checkedJournals=checked,
                   planGap=plan, warningGap=signal)
        if origin:
            old = before["timeout"] = fact["timeout"]
            new = after["timeout"] = _typed(value, origin, fact, engine.DEFAULT if kept else policy)
            # The ID uses a float even when the receipt requires an integer.
            # Only the escaped identifier and fixed-width context enter this prefix.
            prefix = f'["run-job/v1",{encode_basestring_ascii(key)},"{fact["contextSha256"]}",'
            recorded = row["recordedRequest"] = digest(f"{prefix}{float(old)}]".encode("ascii"))
            if opened != (old != new):
                raise ValueError("budget index disagrees with the worker request")
            row["candidateRequest"] = digest(f"{prefix}{float(new)}]".encode("ascii")) if opened else recorded
            for step in fact["steps"]:
                flags = next(parts, None)
                if flags is None:
                    raise ValueError("incomplete stage inventory")
                wall = step["wall"]
                stages += 1
                missing += wall is None
                steps.append(dict(index=step["index"], before=step["timeout"], wall=wall, crossed=bool(flags & 2),
                                  after=float(step["explicit"]) if flags & 1 else new))
        if not signal and not errors and (origin or outcome != "unknown"):
            before["warning"] = fact["warning"]
            after["warning"] = warning
        if outcome == "unknown":
            reason = "baseline mismatch" if errors else (signal if signal_only else plan or signal)
            gaps[reason] += 1
        elif opened:
            reason = "timeout request changed, worker outcome and duration warning open"
            if engine.number(fact["wall"]):
                walls.append(fact["wall"])
        elif outcome != "preserved":
            reason = "duration warning added" if warning else "duration warning removed"
        else:
            reason = None
        row["reason"] = reason
        rows.append(row)
        violations += bool(errors)
        plans += not plan and not errors
        warnings += not signal and not errors
        journals += checked
        linked += bool(fact.get("lineage"))
    if next(parts, None) is not None:
        raise ValueError("unexpected stage decision")
    for key in ("first", "firstUnexpected", "firstCrossing"):
        if counts[key] is not None:
            counts[key] = facts[counts[key]]["id"]
    del counts["linkedChanges"], counts["linkedOpen"]
    counts.update(total=len(rows), assessed=len(rows) - counts["unknown"], violations=violations, gaps=dict(gaps),
                  steps=stages, missingStepTimes=missing, historicalSeconds=round(sum(walls), 3),
                  missingWall=counts["open"] - len(walls), plans=plans, warnings=warnings, journals=journals,
                  linkedBriefs=linked, sourceGaps=history["sourceGaps"])
    return dict(schema="factory-time-review/v1", revision=history["revision"], historySha256=sha,
                policy=policy, summary=counts, rows=rows)


class Review:
    """Borrow one immutable, validated history across independent proposals."""

    def __init__(self, history, sha, *, delivery=False, progress=False):
        self.history, self.sha = history, sha
        facts = history["jobs"]
        self.positions = {f["id"]: i for i, f in enumerate(facts)}
        if not facts or len(self.positions) != len(facts) or list(self.positions) != sorted(self.positions):
            raise ValueError("empty, unordered or repeated job history")
        inbox = history.get("inbox", {}) if delivery else None
        self.index, self.coverage = _prepare(facts, inbox, progress=progress)

    def review(self, policy):
        engine.check_policy(policy, self.positions)
        if self.index is None or not all(map(representable, (*terms(policy), policy["warning"]))):
            return engine.review(self.history, self.sha, policy)
        raw = self.index.query({"Decisions": trial(policy, self.positions)}, binary=True)
        return _report(self.history, self.sha, policy, self.coverage, raw)


def review(history, sha, policy):
    return Review(history, sha).review(policy)
