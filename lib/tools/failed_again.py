"""Follow Python failures between two named receipts. Only the receipt reader touches disk."""
from collections import Counter, defaultdict
from datetime import datetime
import math
import re

import guard_evidence
import run_evidence


FAILED = ("failed", "error")


def _name(value):
    return isinstance(value, str) and bool(value.strip()) and value.isprintable()


def _profile(row):
    profile = row.get("profile")
    tiers = ("unit", "tool", "timing", "proof")
    return {k: profile[k] for k in ("TEST_COST", "JVMCONTRACT_TEST_TIER")
            if isinstance(profile, dict) and profile.get(k) in tiers}


def _attempt(row):
    """Keep individual observations, including those made before an interruption."""
    cases = row.get("cases")
    names = defaultdict(list)
    bad = not isinstance(cases, list)
    for case in cases if not bad else ():
        if not isinstance(case, dict) or not _name(case.get("name")) or case.get("status") not in (*FAILED, "passed", "skipped"):
            bad = True
        else:
            names[case["name"]].append(case["status"])
    plan = row.get("planned")
    code = row.get("exit")
    if bad or row.get("complete") is not True or row.get("unexecuted") or row.get("fixtureErrors"):
        problem = "incomplete"
    elif not isinstance(plan, list) or not all(map(_name, plan)) or type(code) is not int:
        problem = "incomplete"
    elif (Counter(plan) != Counter(c["name"] for c in cases)
          or any(type(row.get(k)) is not int or row[k] != n for k, n in run_evidence.counts(cases).items())
          or any(len(states) > 1 for states in names.values())
          or row.get("case") is not None and (row["number"] != 2 or plan != [row["case"]])
          or code != int(bool(run_evidence.failure_names(row)))
          or row.get("failureKind") and (not code or row["failureKind"] not in ("assertion", "test-error"))):
        problem = "conflicting"
    else:
        problem = None
    return dict(cases=names, profile=_profile(row), problem=problem)


def _summaries(doc, targets, wanted, attempts, failures, unsupported, issues):
    """Summaries can identify missing attempts. They never supply a passing observation."""
    suites = doc.get("suites", [])
    if not isinstance(suites, list):
        issues.append("invalid suite summary")
        suites = []
    seen = set()
    for suite in suites:
        if not isinstance(suite, dict) or not _name(suite.get("target")):
            issues.append("unidentifiable suite")
            continue
        target = suite["target"]
        if not target.endswith(".py"):
            unsupported.add("non-Python targets")
            continue
        if wanted is not None and target not in wanted:
            continue
        targets.add(target)
        observed = {name for file, name in failures if file == target}
        first = suite.get("firstFailure")
        if first is not None:
            if isinstance(first, dict) and isinstance(first.get("names"), list) and all(map(_name, first["names"])):
                reported = set(first["names"])
                if reported != observed:
                    issues.append(f"{target} · first failure summary disagrees with attempts")
                    failures.update((target, name) for name in reported)
                    for row in attempts[target, 1]:
                        row["problem"] = "conflicting"
            else:
                issues.append(f"{target} · unidentifiable failure summary")
        state = suite.get("state")
        if target in seen or (state == "clean-pass" and observed) or (state != "clean-pass" and not observed):
            issues.append(f"{target} · conflicting or unidentified suite failure")
        seen.add(target)
        if not attempts[target, 1]:
            attempts[target, 1].append(dict(problem="unavailable"))
        if state == "verified-retry" and not attempts[target, 2]:
            attempts[target, 2].append(dict(problem="unavailable"))


def _read(run, wanted=None):
    """The first run supplies candidates. Only their targets need attempts from the second."""
    folder, doc = guard_evidence._receipt(run)
    issues, unsupported, failures = [], set(), set()
    meta = dict(id=run, issues=issues, unsupported=[])
    attempts = defaultdict(list)
    if not isinstance(doc, dict) or doc.get("schema") != "test-run/v1" or doc.get("id") != run:
        issues.append("receipt missing, unreadable or mismatched")
        return meta, attempts, failures

    def tree(key):
        value = doc.get(key)
        return value if isinstance(value, str) and re.fullmatch("[0-9a-f]{40,64}", value) else None

    start, end = tree("tree"), tree("endTree")
    meta.update(tree=start, endTree=end, verified=bool(start and end and doc.get("treeVerified") is True),
                started=doc.get("started") if _name(doc.get("started")) else None)
    elapsed = doc.get("elapsedSeconds")
    if type(elapsed) in (int, float) and 0 <= elapsed < math.inf:
        meta["elapsedSeconds"] = elapsed
    if not meta["verified"]:
        issues.append("unverified tree")
    if doc.get("workload", "ordinary") != "ordinary":
        unsupported.add("non-ordinary workload")
    if doc.get("result") not in ("clean-pass", "verified-retry", "failed/incomplete"):
        issues.append("unfinished run")
    if doc.get("replayEvidence") or doc.get("replaySummary"):
        unsupported.add("replays")
    selected = doc.get("selected")
    if not isinstance(selected, list) or not all(map(_name, selected)):
        issues.append("unknown selection")
        selected = None
    if doc.get("rustTargets") or any(not f.endswith(".py") for f in selected or ()):
        unsupported.add("non-Python targets")

    targets = set(f for f in selected or () if f.endswith(".py")) if wanted is None else set(wanted)
    refs = doc.get("attempts")
    if not isinstance(refs, list):
        issues.append("missing attempt list")
        refs = []
    for ref in refs:
        if not isinstance(ref, dict) or not _name(ref.get("target")):
            issues.append("unidentifiable attempt")
            continue
        target, number = ref["target"], ref.get("number")
        if not target.endswith(".py"):
            unsupported.add("non-Python targets")
            continue
        if wanted is not None and target not in wanted:
            continue
        targets.add(target)
        if type(number) is not int or number not in (1, 2):
            issues.append(f"{target} · invalid attempt number")
            attempts[target, 1].append(dict(problem="conflicting"))
            continue
        try:
            row = guard_evidence.read_attempt(folder, doc, ref)
            if row.get("build") is not False or type(row["number"]) is not int:
                raise ValueError
            attempt = _attempt(row)
        except (AttributeError, KeyError, TypeError, OSError, ValueError):
            attempt = dict(problem="unavailable")
        attempts[target, number].append(attempt)
        if number == 1:
            failures.update((target, name) for name, statuses in attempt.get("cases", {}).items()
                            if any(s in FAILED for s in statuses))

    _summaries(doc, targets, wanted, attempts, failures, unsupported, issues)
    selection = Counter(selected or ())
    for target in sorted(targets):
        first = attempts[target, 1]
        if not first:
            absent = selected is not None and not selection[target] and not attempts[target, 2]
            first.append(dict(problem="target left out" if absent and wanted is not None else "unavailable"))
        retry = attempts[target, 2]
        if retry and not first[0]["problem"]:
            expected = {name for name, states in first[0]["cases"].items() if states[0] in FAILED}
            if not expected or any(set(row.get("cases", {})) != expected for row in retry if not row["problem"]):
                issues.append(f"{target} · retry cases differ from first failures")
        for number in (1, 2):
            rows = attempts[target, number]
            for row in rows:
                if len(rows) > 1 or ("cases" in row and selection[target] != 1):
                    row["problem"] = "conflicting"
                if row["problem"] and row["problem"] != "target left out":
                    issues.append(f"{target} · attempt {number} {row['problem']}")
                if "cases" in row and "TEST_COST" not in row["profile"]:
                    issues.append(f"{target} · attempt {number} unknown profile")
    if wanted is None and not failures and doc.get("result") in ("verified-retry", "failed/incomplete"):
        issues.append("no identifiable Python failure for this result")
    if failures and doc.get("result") == "clean-pass":
        issues.append("clean result conflicts with first failures")
    if doc.get("result") == "verified-retry":
        for target, name in sorted(failures):
            if not any(r.get("cases", {}).get(name) == ["passed"] for r in attempts[target, 2]):
                issues.append(f"{target}::{name} · no matching retry for reported recovery")
    meta["unsupported"] = sorted(unsupported)
    return meta, attempts, failures


def _case(attempts, target, name):
    result = []
    for number in (1, 2):
        for row in attempts.get((target, number), ()):
            seen = row.get("cases", {}).get(name, [])
            if number == 2 and not seen and result and result[0]["status"] in ("passed", "skipped", "case absent"):
                continue  # A sibling's retry.
            status = row["problem"] or (seen[0] if seen else "case absent")
            part = dict(number=number, status=status, profile=row.get("profile", {}))
            if seen and row["problem"]:
                part["observed"] = seen
            result.append(part)
    return result or [dict(number=1, status="unavailable", profile={})]


def _order(before, after):
    try:
        a, b = (datetime.fromisoformat(r["started"]) for r in (before, after))
        if not a.tzinfo or not b.tzinfo or a == b:
            return "uncertain"
        if b < a:
            return "reversed"
        return "overlapping" if (b - a).total_seconds() < before["elapsedSeconds"] else "later"
    except (ValueError, KeyError, TypeError, OverflowError):
        return "uncertain"


def compare(original, later):
    for run in (original, later):
        guard_evidence._check_run(run)
    if original == later:
        raise ValueError("give two distinct run IDs")
    before, a, failures = _read(original)
    after, b, _ = _read(later, {target for target, name in failures})
    trees = "unverified"
    if before.get("verified") and after.get("verified"):
        trees = "same" if len({r[k] for r in (before, after) for k in ("tree", "endTree")}) == 1 else "different"
    rows = []
    for target, name in sorted(failures):
        old, new = _case(a, target, name), _case(b, target, name)
        tiers = [r["profile"] for r in old + new if r["status"] != "target left out"]
        profiles = "unverified" if not all("TEST_COST" in p for p in tiers) or new[0]["status"] == "target left out" else (
            "same" if all(p == tiers[0] for p in tiers) else "different")
        outcome = new[0]["status"]
        if len(new) > 1:
            if len(new) == 2 and outcome in FAILED and new[1]["status"] != "case absent":
                outcome = "retry-only" if new[1]["status"] == "passed" else new[1]["status"]
            else:
                outcome = "conflicting"
        rows.append(dict(target=target, name=name, original=old, later=new, outcome=outcome, profiles=profiles))
    return dict(original=before, later=after, chronology=_order(before, after), trees=trees, failures=rows)
