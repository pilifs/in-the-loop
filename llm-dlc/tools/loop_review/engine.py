"""Two decisions on one recorded job. There is deliberately no execution adapter here."""
from collections import Counter
import math
import re

from . import digest, encode, rules

DEFAULT = dict(multiplier=rules.DEFAULT_MULTIPLIER, floor=rules.DEFAULT_FLOOR,
               warning=rules.DEFAULT_WARNING, keep=[], keepJobs=[], allow=[])
PURPOSES = ("legacy", "test", "build", "verify", "maintenance", "resolve")


def number(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def check_policy(policy, ids):
    if set(policy) != set(DEFAULT):
        raise ValueError("unknown or missing policy fields")
    for key in ("multiplier", "floor", "warning"):
        if not number(policy[key]) or policy[key] == 0:
            raise ValueError(f"{key} must be a positive finite number")
    for key, valid in (("keep", PURPOSES), ("allow", (*PURPOSES, "all")), ("keepJobs", ids)):
        values = policy[key]
        if not isinstance(values, list) or any(v not in valid for v in values) or values != sorted(set(values)):
            raise ValueError(f"unknown, repeated or unordered {key} selection")


def _resources(record):
    return {} if record["explicit"] is None else {"timeout": record["explicit"]}


def limit(fact, policy):
    return rules.job_limit(fact["estimate"], _resources(fact), fact["ceiling"],
                           multiplier=policy["multiplier"], floor=policy["floor"])


def request(fact, seconds):
    """Bind this exact occurrence, including its opaque execution context, to the effective limit."""
    return digest(encode(["run-job/v1", fact["id"], fact["contextSha256"], seconds]))


def baseline(fact):
    """Compare the rule to independently recorded outputs before consulting a proposal."""
    plan_gap = warning_gap = fact.get("gap")
    violations = [plan_gap] if fact.get("invalid") else []
    checked = 0
    if not plan_gap:
        if not re.fullmatch("[0-9a-f]{64}", fact["contextSha256"]):
            raise ValueError("missing request context")
        if not number(fact.get("ratio")) or type(fact.get("warning")) is not bool:
            warning_gap = "missing duration ratio or warning evidence"
        elif rules.warn(fact["ratio"]) != fact["warning"]:
            violations.append("duration warning differs from receipt")
        if not number(fact.get("ceiling")):
            plan_gap = "missing runner ceiling"
        elif not all(number(fact.get(k)) for k in ("estimate", "timeout")):
            plan_gap = "missing time estimate or timeout"
        else:
            expected = limit(fact, DEFAULT)
            if expected != fact["timeout"]:
                violations.append("job timeout differs from receipt")
            for step in fact["steps"]:
                if not number(step.get("timeout")):
                    plan_gap = "missing step timeout"
                    continue
                if rules.step_limit(expected, _resources(step)) != step["timeout"]:
                    violations.append(f"step {step['index']} timeout differs from receipt")
                trace = step.get("journal")
                if trace is None or trace["truncated"]:
                    continue
                progress = rules.replay(step["timeout"], fact["ceiling"], fact["stall"], trace)
                if any(value != step[key] for key, value in progress.items()):
                    violations.append(f"step {step['index']} stop decision differs from receipt")
                else:
                    checked += 1
    return plan_gap, warning_gap, violations, checked


def compare(fact, policy, original):
    plan_gap, warning_gap, violations, checked = original
    changes_plan = any(policy[k] != DEFAULT[k] for k in ("multiplier", "floor"))
    changes_warning = policy["warning"] != DEFAULT["warning"]
    gap = "baseline mismatch" if violations else None
    if changes_plan or not changes_warning:
        gap = gap or plan_gap
    if changes_warning and not changes_plan:
        gap = gap or warning_gap
    key, purpose = fact["id"], fact.get("purpose")
    row = dict(id=key, purpose=purpose, outcome="unknown", reason=gap, violations=violations, open=False,
               before={}, after={}, steps=[], evidence=fact, checkedJournals=checked,
               planGap=plan_gap, warningGap=warning_gap)
    if gap:
        return row

    kept = purpose in policy["keep"] or key in policy["keepJobs"]
    candidate = DEFAULT if kept else policy
    before, after = row["before"], row["after"]
    if not plan_gap:
        before["timeout"] = fact["timeout"]
        after["timeout"] = limit(fact, candidate)
        # Normalize numeric representation so 300 and 300.0 are the same request.
        row["recordedRequest"] = request(fact, float(before["timeout"]))
        row["candidateRequest"] = request(fact, float(after["timeout"]))
        row["open"] = row["recordedRequest"] != row["candidateRequest"]
        for step in fact["steps"]:
            old, new = step["timeout"], rules.step_limit(after["timeout"], _resources(step))
            wall = step["wall"]
            row["steps"].append(dict(index=step["index"], before=old, after=new, wall=wall,
                                     crossed=number(wall) and new < wall <= old))
    # A report-only edit can use the same observed ratio. A new worker request
    # has no response here, even when the observed run was very short.
    if not warning_gap:
        before["warning"] = fact["warning"]
        after["warning"] = None if row["open"] else rules.warn(fact["ratio"], candidate["warning"])
    if warning_gap and changes_warning and not row["open"]:
        row["reason"] = warning_gap
        return row
    if row["open"]:
        row["reason"] = "timeout request changed, worker outcome and duration warning open"
    elif before != after:
        row["reason"] = "duration warning added" if after["warning"] else "duration warning removed"
    if before == after:
        row["outcome"] = "preserved"
    else:
        allowed = "all" in policy["allow"] or purpose in policy["allow"]
        row["outcome"] = "intended" if allowed else "unexpected"
    return row


def review(history, sha, policy):
    facts = history["jobs"]
    ids = [f["id"] for f in facts]
    if not ids or ids != sorted(set(ids)):
        raise ValueError("empty, unordered or repeated job history")
    check_policy(policy, set(ids))
    baselines = [baseline(f) for f in facts]
    rows = [compare(f, policy, b) for f, b in zip(facts, baselines)]
    counts = Counter(row["outcome"] for row in rows)
    changed = [r for r in rows if r["outcome"] in ("intended", "unexpected")]
    surprises = [r for r in changed if r["outcome"] == "unexpected"]
    crossed = [r for r in rows if any(s["crossed"] for s in r["steps"])]
    pending = [r["evidence"] for r in rows if r["open"]]
    steps = [s for r in rows for s in r["steps"]]
    summary = {k: counts[k] for k in ("preserved", "intended", "unexpected", "unknown")}
    summary.update(total=len(rows), assessed=len(rows) - counts["unknown"],
                   violations=sum(bool(r["violations"]) for r in rows),
                   gaps=dict(Counter(r["reason"] for r in rows if r["outcome"] == "unknown")),
                   first=changed[0]["id"] if changed else None,
                   firstCrossing=crossed[0]["id"] if crossed else None,
                   firstUnexpected=surprises[0]["id"] if surprises else None,
                   crossings=len(crossed), crossingPasses=sum(r["evidence"]["status"] == "passed" for r in crossed),
                   steps=len(steps), changedSteps=sum(s["before"] != s["after"] for s in steps),
                   missingStepTimes=sum(not number(s["wall"]) for s in steps),
                   open=len(pending), historicalSeconds=round(sum(f["wall"] for f in pending if number(f["wall"])), 3),
                   missingWall=sum(not number(f["wall"]) for f in pending),
                   plans=sum(not gap and not errors for gap, _, errors, _ in baselines),
                   warnings=sum(not gap and not errors for _, gap, errors, _ in baselines),
                   journals=sum(r["checkedJournals"] for r in rows),
                   linkedBriefs=sum(bool(f.get("lineage")) for f in facts),
                   sourceGaps=history["sourceGaps"])
    return dict(schema="factory-time-review/v1", revision=history["revision"], historySha256=sha,
                policy=policy, summary=summary, rows=rows)


def fork(report, parent):
    """Bind the preceding proposal and compare both sets of decisions on the same cohort."""
    if parent["historySha256"] != report["historySha256"]:
        raise ValueError("fork needs the same input history")
    restored, covered, introduced = [], [], []
    for old, new in zip(parent["rows"], report["rows"], strict=True):
        if old["outcome"] in ("intended", "unexpected") and new["outcome"] == "preserved":
            restored.append(old["id"])
        was = any(s["crossed"] for s in old["steps"])
        now = any(s["crossed"] for s in new["steps"])
        if was and not now and "timeout" in new["after"]:
            covered.append(old["id"])
        if now and not was and "timeout" in old["after"]:
            introduced.append(old["id"])
    passes = {r["id"] for r in report["rows"] if r["evidence"].get("status") == "passed"}
    report["fork"] = dict(policy=parent["policy"], decisionsSha256=digest(encode(parent["rows"])),
                          restored=restored, coveredCrossings=covered, introducedCrossings=introduced,
                          coveredPasses=len(passes.intersection(covered)))
    return report
