"""Select real receipts covering the complete set of typed rule inputs in a source review."""
from collections import Counter
import json
import re

from . import ROOT, capture, digest, encode, engine, files, impact, implementation
import layout  # verification/layout.py, via the capture reader

SCHEMA = "factory-runner-case/v1"
COMBINED = "factory-combined-case/v1"
REPAIR = "factory-runner-repair-case/v1"


def _inputs(row):
    fact, after = row["evidence"], row["after"]
    if "timeout" in after:
        yield encode(implementation.budget_input(fact))
        for step in fact["steps"]:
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


def freeze(report, rounds):
    policy, summary, source = report["policy"], report["summary"], report["impact"]
    if (summary["violations"] or summary["unexpected"] or source["controls"]
            or source["drift"] or policy["keepJobs"]):
        raise ValueError("save only a matching source review without named exceptions")
    rows = {r["id"]: r for r in report["rows"]}
    if any(r["evidence"].get("withheld") for r in rows.values()):
        raise ValueError("save a case with original job identities")
    protected = _protected(report) if "warningPolicy" in report else []
    selected, distinct = _cover({k: set(_inputs(r)) for k, r in rows.items()}, set(protected))
    refs = []
    for k in selected:
        receipt, = [s for s in rows[k]["evidence"]["sources"] if s["path"].endswith("/result.json")]
        refs.append([k, receipt["sha256"]])
    case = dict(schema=SCHEMA, revision=report["revision"], historySha256=report["historySha256"],
                reportSha256=digest(encode(report)), intentSha256=source["intentSha256"], policy=policy,
                distinct=distinct, questionsSha256=source["questionsSha256"],
                receiptsSha256=digest(encode(refs)), jobs=selected)
    if "warningPolicy" in report:
        if not protected or not summary["open"]:
            raise ValueError("a combined case needs both reviewed effects")
        case.update(schema=COMBINED, warningPolicy=report["warningPolicy"],
                    minimumEstimates=report["minimumEstimates"], protectedWarnings=protected)
    if "repair" in report:
        from . import repair
        extra = repair.regression(report["repair"])
        case.update(schema=REPAIR, repair=extra, repairSha256=digest(encode(extra)))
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
    if case["schema"] not in (SCHEMA, COMBINED, REPAIR) or not jobs or jobs != sorted(set(jobs)):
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
    if case["schema"] == COMBINED:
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
        return report, specs
    # The declaration supplies a policy. The case covers a subset with its own digest.
    intent = files.receipt(files.review(history, sha, case["policy"])) if case["intentSha256"] else None
    extra = None
    if case["schema"] == REPAIR:
        from . import repair
        if digest(encode(case["repair"])) != case["repairSha256"]:
            raise ValueError("worker regression inputs changed")
        extra = repair.Replay(case["repair"])
    report, _ = impact.prepare(history, sha, intent, {})(answer, repair=extra)
    if extra and report["repair"]["failed"]:
        row = next(r for r in report["repair"]["rows"] if r["state"] in ("failed", "open"))
        check = next(c for c in row["checks"] if not c["matched"])
        raise ValueError(f"{row['job']} · {check['typedInput']} expected {check['expected']!r}, got {check['actual']!r}")
    return report, specs
