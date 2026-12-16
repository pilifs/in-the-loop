"""Select real receipts covering the complete set of typed rule inputs in a source review."""
from collections import Counter
import json
import re

from . import ROOT, capture, digest, encode, engine, files, impact, implementation, rules, timing
import layout  # verification/layout.py, via the capture reader

SCHEMA = "factory-runner-case/v1"
COMBINED = "factory-combined-case/v1"
REPAIR = "factory-runner-repair-case/v1"
STALL = "factory-stall-case/v1"
SCOPED = "factory-question-case/v1"


def _inputs(row):
    fact, after = row["evidence"], row["after"]
    if "timeout" in after:
        yield encode(implementation.budget_input(fact))
        for step in fact["steps"]:
            if rules.calls_step(step["explicit"]):
                yield encode(("step", after["timeout"], step["explicit"]))
    if type(after.get("warning")) is bool:
        yield encode(implementation.warning_input(fact))


def _cover(rows, required=()):
    """Keep required interactions, then cover the remaining typed inputs, rarest first."""
    providers = {}
    for key, items in rows.items():
        for item in items:
            providers.setdefault(item, []).append(key)
    remaining, selected = set(providers), list(required)
    for key in required:
        remaining.difference_update(rows[key])
    for item in sorted(providers, key=lambda k: (len(providers[k]), k)):
        if item in remaining:
            key = min(providers[item], key=lambda k: (-len(rows[k] & remaining), k))
            selected.append(key)
            remaining.difference_update(rows[key])
    counts = Counter(call for key in selected for call in rows[key])
    kept = []
    for key in reversed(selected):
        if key not in required and all(counts[c] > 1 for c in rows[key]):
            counts.subtract(rows[key])
        else:
            kept.append(key)
    return sorted(kept), dict(Counter(json.loads(k)[0] for k in providers))


def _protected(report):
    """Keep the actual warning changes, even when other receipts cover all their inputs separately."""
    return [r["id"] for r in report["rows"] if not r["planGap"] and not r["open"]
            and type(r["after"].get("warning")) is bool and r["before"]["warning"] != r["after"]["warning"]]


def _stall_evidence(report):
    """Keep every job responsible for a boundary, including steps just inside the chosen threshold."""
    from . import window

    policy = report["policy"]
    if not (1 <= policy["multiplier"] < engine.DEFAULT["multiplier"] and policy["floor"] == engine.DEFAULT["floor"]):
        return None
    facts = [row["evidence"] for row in report["rows"]]
    history = dict(jobs=facts, revision=report["revision"], sourceGaps=report["summary"]["sourceGaps"])
    # A combined change may restore the old budget above a particular estimate.
    # Preserve that guard when identifying the jobs affected at one estimate.
    guards = report.get("minimumEstimates", {})
    exempt = [f["id"] for f in facts if f.get("purpose") in guards and f.get("estimate") is not None
              and f["estimate"] >= guards[f["purpose"]]]
    if "bands" in report:
        from .question_scope import ExactRule
        rule = ExactRule(policy, report["bands"])
        exempt = [f["id"] for f in facts if not f.get("gap") and rule.terms(f) is engine.DEFAULT]
    start = dict(engine.DEFAULT, multiplier=1.0, keep=policy["keep"], keepJobs=exempt, allow=policy["allow"])
    group = window.cohort(timing.review(history, report["historySha256"], start))
    if not group["jobs"]:
        return None
    crossings = {row["id"]: [s["index"] for s in row["steps"] if s["crossed"]] for row in report["rows"]
                 if any(s["crossed"] for s in row["steps"])}
    return dict(lower=group["lower"], upper=group["upper"], jobs=[j["id"] for j in group["jobs"]],
                observationsSha256=digest(encode(group["jobs"])), crossingSteps=crossings)


def _check_stalls(case, report):
    if case["schema"] != STALL:
        return
    expected = case["stall"]
    actual = _stall_evidence(report)
    if actual and encode(expected) == encode(actual):
        return
    if actual:
        left, right = expected["crossingSteps"], actual["crossingSteps"]
        for key in sorted(left.keys() | right.keys()):
            if left.get(key) != right.get(key):
                raise ValueError(f"{key} · expected steps {left.get(key, [])} to cross, observed {right.get(key, [])}")
    raise ValueError("stall boundaries or supporting observations differ from the reviewed case")


def freeze(report, rounds, *, legacy=False):
    policy, summary, source = report["policy"], report["summary"], report["impact"]
    if (summary["violations"] or summary["unexpected"] or source["controls"]
            or source["drift"] or policy["keepJobs"]):
        raise ValueError("save only a matching source review without named exceptions")
    rows = {r["id"]: r for r in report["rows"]}
    if any(r["evidence"].get("withheld") for r in rows.values()):
        raise ValueError("save a case with original job identities")
    protected = _protected(report) if "warningPolicy" in report else []
    stalls = None if legacy else _stall_evidence(report)
    required = set(protected)
    if stalls:
        required.update(stalls["jobs"])
    if "paths" in report:
        from . import scope_case
        scope = scope_case.freeze(report, required)
    selected, distinct = _cover({k: set(_inputs(r)) for k, r in rows.items()}, required)
    refs = []
    for k in selected:
        receipt, = [s for s in rows[k]["evidence"]["sources"] if s["path"].endswith("/result.json")]
        refs.append([k, receipt["sha256"]])
    case = dict(schema=SCHEMA, revision=report["revision"], historySha256=report["historySha256"],
                reportSha256=digest(encode(report)), intentSha256=source["intentSha256"], policy=policy,
                distinct=distinct, questionsSha256=source["questionsSha256"],
                receiptsSha256=digest(encode(refs)), jobs=selected)
    if "paths" in report:
        case.update(schema=SCOPED, scope=scope, scopeSha256=digest(encode(scope)))
    if "warningPolicy" in report:
        if not protected or not summary["open"]:
            raise ValueError("a combined case needs both reviewed effects")
        case.update(schema=COMBINED, warningPolicy=report["warningPolicy"],
                    minimumEstimates=report["minimumEstimates"], protectedWarnings=protected)
    if "repair" in report:
        from . import repair
        extra = repair.regression(report["repair"])
        case.update(schema=REPAIR, repair=extra, repairSha256=digest(encode(extra)))
    if stalls:
        case.update(schema=STALL, baseSchema=case["schema"], stall=stalls)
    # Reopen the selected bytes. Every round must accept the original answers,
    # even if a generated probe also supplied one of the historical arguments.
    replies = iter(rounds)
    reduced, _ = replay(case, lambda _: next(replies))
    if (reduced["impact"]["questionsSha256"] != case["questionsSha256"]
            or reduced["impact"]["drift"] or reduced["summary"]["violations"]):
        raise ValueError("selected receipts do not reproduce the comparison")
    return case


def replay(case, answer=implementation.answer):
    """Check immutable local receipts before recomputing the reduced comparison. No Git or job dispatch."""
    jobs = case["jobs"]
    kind = case["schema"]
    if kind == STALL:
        if not isinstance(case.get("stall"), dict):
            raise ValueError("missing reviewed stall evidence")
        kind = case["baseSchema"]
    elif "stall" in case or "baseSchema" in case:
        raise ValueError("unexpected stall evidence for an earlier case format")
    if kind not in (SCHEMA, COMBINED, REPAIR, SCOPED) or not jobs or jobs != sorted(set(jobs)):
        raise ValueError("expected a nonempty runner case in job order")
    engine.check_policy(case["policy"], set())
    if case["intentSha256"] is None and case["policy"] != engine.DEFAULT:
        raise ValueError("an intentional change needs a reviewed expectation")
    refs, facts, specs = [], [], {}
    for key in jobs:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.+-]{0,159}", key):
            raise ValueError("invalid job ID")
        folder = layout.find_result(ROOT, key)
        if not folder:
            raise ValueError(f"missing source receipt for {key}")
        raw = (folder / "result.json").read_bytes()
        refs.append([key, digest(raw)])
        result = json.loads(raw)
        spec = result["job"]["spec"]
        if result["id"] != key or spec["id"] != key:
            raise ValueError("receipt identity mismatch")
        specs[key] = spec
        facts.append(capture.project(spec, result, {}, []))
    if digest(encode(refs)) != case["receiptsSha256"]:
        raise ValueError("source receipts changed")
    history = dict(schema=files.HISTORY, revision=case["revision"], sourceGaps=0, jobs=facts)
    sha = digest(encode(history))
    if kind == SCOPED:
        from . import scope_case
        report = scope_case.replay(case, history, sha, answer)
        _check_stalls(case, report)
        return report, specs
    if kind == COMBINED:
        from .combination import Joint
        joint = Joint(case["policy"], case["warningPolicy"], case["minimumEstimates"])
        report, _ = joint.apply(history, sha, {}, answer)
        expected = case["protectedWarnings"]
        actual = _protected(report)
        if case["intentSha256"] != report["impact"]["intentSha256"] or not expected:
            raise ValueError("the combined case needs the reviewed policies and protected warnings")
        if actual != expected:
            first = min(set(expected).symmetric_difference(actual), default="warning order")
            raise ValueError(f"{first} · protected warning or supporting request differs from the review")
        _check_stalls(case, report)
        return report, specs
    # The declaration supplies a policy. The case covers a subset with its own digest.
    intent = files.receipt(files.review(history, sha, case["policy"])) if case["intentSha256"] else None
    extra = None
    if kind == REPAIR:
        from . import repair
        if digest(encode(case["repair"])) != case["repairSha256"]:
            raise ValueError("worker regression inputs changed")
        extra = repair.Replay(case["repair"])
    report, _ = impact.prepare(history, sha, intent, {})(answer, repair=extra)
    if extra and report["repair"]["failed"]:
        row = next(r for r in report["repair"]["rows"] if r["state"] in ("failed", "open"))
        check = next(c for c in row["checks"] if not c["matched"])
        raise ValueError(f"{row['job']} · {check['typedInput']} expected {check['expected']!r}, got {check['actual']!r}")
    _check_stalls(case, report)
    return report, specs
