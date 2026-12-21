"""Check collected decisions against a selected signed review and the runner source at each job."""
from collections import Counter
from pathlib import Path
import sys

from . import PORTABLE, ROOT, bundle, digest, encode, engine, files, implementation, proposal, rules

SCHEMA = "factory-runner-collection/v1"
# Normalized arguments, direct handling of a zero-duration string and Runner.finish.
CALLER = "e396d03134e209d0ddd68bcaf0cdba09cf445b9dcaf639e03d5de83d3a44aa00"
PREVIEW_CALLER = "d435b875dcb607e729846640b23d13b2d2613bc14ec0307dffe044e17cc34952"


def arguments(parser):
    parser.add_argument("review", type=Path, help="signed source, combined or repair review")
    parser.add_argument("--expect", required=True, help="trusted review file SHA-256")
    parser.add_argument("--attempt", type=int, required=True, help="reviewed attempt number")
    parser.add_argument("--collection", type=Path, required=PORTABLE, help="private collection from --save")
    parser.add_argument("--pin", required=PORTABLE, help="independently obtained collection digest")
    if not PORTABLE:
        parser.add_argument("--rev", help="exact local commit carrying the results")
        parser.add_argument("--repo", type=Path, help="local factory repository (default: this checkout)")
        parser.add_argument("--save", type=Path, help="write a new private collection for offline replay")
    parser.add_argument("--job", help="print one decision and its sources")
    parser.add_argument("--save-call", type=Path, help="save a conflicting rule call for check-call (default: first conflict)")
    parser.add_argument("--json", action="store_true", help="all checks and gaps")
    parser.add_argument("--html", type=Path, help="show the subsequent observations alongside a repair review")
    parser.add_argument("--require-all", action="store_true", help="also fail on other versions or missing evidence")


def _catalog(report):
    """Only arguments actually supported on reviewed jobs. Do not count probes as historical jobs."""
    seen = {}
    for row in report["rows"]:
        fact, after = row["evidence"], row["after"]
        if "timeout" in after:
            limit = after["timeout"]
            seen.setdefault(encode(implementation.budget_input(fact)), (row["id"], limit))
            for s, effect in zip(fact["steps"], row["steps"], strict=True):
                if not rules.calls_step(s["explicit"]):
                    continue  # The runner handled this ceiling before calling a rule.
                key = encode(("step", limit, s["explicit"]))
                seen.setdefault(key, (row["id"], effect["after"]))
        if type(after.get("warning")) is bool:
            seen.setdefault(encode(implementation.warning_input(fact)), (row["id"], after["warning"]))
    for row in report.get("repair", {}).get("rows", []):
        for check in row["checks"]:
            if check["matched"]:
                seen.setdefault(encode(check["call"]), (row["job"], check["actual"]))
    return seen


def _terms(report):
    if "paths" in report:
        from .question_scope import ExactRule
        return ExactRule(report["policy"], report["bands"]).terms
    if "warningPolicy" in report:
        from .combination import Joint
        return Joint(report["policy"], report["warningPolicy"], report["minimumEstimates"]).terms
    policy = report["policy"]
    engine.check_policy(policy, set())  # A named occurrence cannot be carried to a later job.

    def choose(fact, *, warning):
        return engine.DEFAULT if fact["purpose"] in policy["keep"] else policy

    return choose


def _duration(s):
    # fmt_seconds in the pinned caller, for the digest of its exact attention entry.
    if s < 60:
        return f"{s:.1f}s"
    if s < 3600:
        return f"{int(s // 60)}m{int(s % 60):02d}s"
    return f"{int(s // 3600)}h{int(s % 3600 // 60):02d}m"


def _decisions(fact, evidence, terms, seen, row):
    """Stop at a different request. A later ratio cannot repair an earlier disagreement."""
    checks = row["checks"]

    def compare(label, actual, expected, call=None):
        check = dict(decision=label, observed=actual, expected=expected)
        checks.append(check)
        if call is not None:
            check["call"] = call
            earlier = seen.get(encode(call))
            check["reviewJob"] = earlier[0] if earlier else None
            if earlier and encode(earlier[1]) != encode(actual):
                check["reviewAnswer"] = earlier[1]
                return False
            return implementation.agrees(call[0], expected, actual)
        if isinstance(expected, dict):
            return encode(actual) == encode(expected)
        return rules.same_limit(actual, expected)  # A fixed step bypasses the rule.

    if not evidence["completed"]:
        return "unknown", "runner preparation or interpretation incomplete"
    if not evidence["spec"] or not evidence["roles"] or not evidence["skippedClean"]:
        return "conflict", "inconsistent specification, runner roles or skipped step"
    if not all(engine.number(fact[k]) for k in ("estimate", "ceiling", "timeout")):
        return "unknown", "missing budget inputs"
    limit = fact["timeout"]
    budget = terms(fact, warning=False)
    target = engine.limit(fact, budget)
    if not compare("budget", limit, target, implementation.budget_input(fact)):
        return "conflict", "budget differs"
    if not rules.same_limit(limit, engine.limit(fact, engine.DEFAULT)) and not _allowed(budget, fact):
        return "conflict", "new budget change outside declared purposes"
    if not evidence["positions"] or evidence["skipped"] or not fact["steps"]:
        return "unknown", "unfinished or skipped steps"
    for s in fact["steps"]:
        override, index = s["explicit"], s["index"]
        if not engine.number(s["timeout"]):
            return "unknown", f"missing step {index} limit"
        # In this caller a nonempty duration string parsing to zero bypasses the
        # step rule. A raw numeric zero was projected as no override.
        call = ("step", limit, override) if rules.calls_step(override) else None
        target = rules.step_limit(limit, engine._resources(s))
        if not compare(f"step {index}", s["timeout"], target, call):
            return "conflict", f"step {index} limit differs"
        journal = s.get("journal")
        if not journal or journal["truncated"] or not engine.number(fact["stall"]):
            return "unknown", f"incomplete step {index} journal"
        decision = rules.replay(s["timeout"], fact["ceiling"], fact["stall"], journal)
        if not compare(f"stop {index}", {k: s[k] for k in decision}, decision):
            return "conflict", f"step {index} journal disagrees"
    if not evidence["ratioPresent"] or any(s["wall"] is None for s in fact["steps"]):
        return "unknown", "missing step clock or duration ratio"
    wall, estimate = sum(s["wall"] for s in fact["steps"]), fact["estimate"]
    ratio = round(wall / estimate, 2) if wall and estimate else None
    if encode(fact["ratio"]) != encode(ratio):
        return "conflict", "duration ratio differs from step clocks"
    if type(fact["warning"]) is not bool:
        return "unknown", "missing warning evidence"
    warning = terms(fact, warning=True)
    expected = rules.warn(ratio, warning["warning"])
    if not compare("warning", fact["warning"], expected, implementation.warning_input(fact)):
        return "conflict", "warning differs"
    message = f"took {_duration(wall)}, {ratio}× the estimate"
    if evidence["warnings"] != ([digest(message.encode())] if expected else []):
        return "conflict", "warning text or count differs"
    if expected != rules.warn(ratio) and not _allowed(warning, fact):
        return "conflict", "new warning change outside declared purposes"
    return "matched", None


def _allowed(policy, fact):
    return "all" in policy["allow"] or fact["purpose"] in policy["allow"]


def _check(fact, version, evidence, code, terms, seen, row):
    if fact.get("invalid"):
        return "conflict", fact["gap"]
    if fact.get("gap"):
        return "unknown", fact["gap"]
    if not version or not fact.get("runnerDigest"):
        return "unknown", "runner source unavailable"
    if version.get("legacy"):
        return "outside", "earlier runner without purpose rules"
    if (version["caller"] not in (CALLER, PREVIEW_CALLER)
            and version.get("contractSha256") != rules.CLOCK_CONTRACT):
        return "unknown", "unrecognized caller"
    if version["digest"] != fact["runnerDigest"]:
        return "conflict", "runner inventory differs from reported digest"
    if version["code"] != code:
        return "outside", "different rule files"
    if not evidence:
        return "unknown", "missing receipt detail"
    return _decisions(fact, evidence, terms, seen, row)


def _validate_detail(fact, detail):
    """An offline collection carries the same typed claims as audit_capture._fields."""
    flags = ("spec", "completed", "roles", "positions", "skippedClean", "ratioPresent")
    if (type(detail) is not dict or set(detail) != {*flags, "skipped", "warnings"}
            or any(type(detail[k]) is not bool for k in flags)
            or type(detail["skipped"]) is not int or detail["skipped"] < 0
            or type(detail["warnings"]) is not list):
        raise ValueError("invalid runner receipt detail")
    for pin in detail["warnings"]:
        bundle.unhex(pin)
    # Capture omits skipped steps. Checked positions increase strictly
    # from one, so gaps in that sequence must fit the reported skip count.
    steps = fact.get("steps", [])
    if detail["positions"] and steps and steps[-1]["index"] > len(steps) + detail["skipped"]:
        raise ValueError("worker step positions contradict the reported skip count")


def audit(collection, summary, report):
    history = collection["history"]
    # A pinned collection may arrive without a Git import. Check clocks,
    # shared samples and JSON decision types before counting a match.
    files.validate_history(history)
    ids = [f["id"] for f in history["jobs"]]
    if (collection["schema"] != SCHEMA or history["schema"] != files.HISTORY
            or not ids or ids != sorted(set(ids))):
        raise ValueError("expected an ordered runner collection")
    terms, seen = _terms(report), _catalog(report)
    code = report["impact"]["code"]
    rows = []
    for fact in history["jobs"]:
        key = fact["id"]
        version = collection["versions"].get(fact.get("runnerCommit"))
        row = dict(id=key, evidence=fact, version=version, detail=collection["evidence"].get(key), checks=[])
        if row["detail"] is not None:
            _validate_detail(fact, row["detail"])
        state, reason = _check(fact, version, row["detail"], code, terms, seen, row)
        rows.append(dict(row, state=state, reason=reason))
    states = Counter(r["state"] for r in rows)
    calls = [c for r in rows if r["state"] == "matched" for c in r["checks"] if "call" in c]
    counts = {k: states[k] for k in ("matched", "unknown", "outside", "conflict")}
    counts.update(total=len(rows), sourceGaps=history["sourceGaps"], calls=len(calls),
                  repeated=sum(c["reviewJob"] is not None for c in calls),
                  reasons=dict(Counter(r["reason"] for r in rows if r["reason"])),
                  firstConflict=next((r["id"] for r in rows if r["state"] == "conflict"), None))
    n = summary["selected"]
    # Retain the exact evidence of earlier audits, including the pins in saved repairs.
    callers = [CALLER, PREVIEW_CALLER] if any((r["version"] or {}).get("caller") == PREVIEW_CALLER for r in rows) else None
    contracts = {r["version"]["caller"] for r in rows
                 if (r["version"] or {}).get("contractSha256") == rules.CLOCK_CONTRACT}
    if contracts:
        callers = [CALLER, PREVIEW_CALLER, *sorted(contracts)]
    return dict(schema="factory-runner-audit/v1", revision=history["revision"], code=code, caller=CALLER,
                **({"recognizedCallers": callers} if callers else {}),
                reviewSha256=summary["transcriptSha256"], attempt=n,
                programSha256=summary["attempts"][n-1]["programSha256"],
                collectionSha256=digest(encode(collection)), summary=counts, rows=rows)


def _read(args):
    if args.collection:
        if not args.pin:
            raise ValueError("supply the collection digest with --pin")
        return files.read(args.collection, args.pin)[0]
    if args.pin:
        raise ValueError("--pin requires --collection")
    return None


def run(args, offline):
    local = getattr(args, "rev", None)
    if not local:
        if getattr(args, "save", None) or getattr(args, "repo", None) or not args.collection:
            raise ValueError("use --rev for a local import or supply --collection and --pin")
        sys.addaudithook(offline)
    views = {} if args.html else None
    review = proposal.verify(args.review.read_bytes(), expected=args.expect, selected=args.attempt, views=views)
    summary, report = review.summary, review.report
    if not summary["ok"]:
        raise ValueError("select a complete matching attempt")
    prior = None
    if "repair" in report:
        prior = review.plan["collection"]
    elif args.html:
        raise ValueError("use --html with a repair review")
    collection = _read(args)
    if local:
        from . import audit_capture
        if prior:
            old = audit_capture.at(args.repo or ROOT, prior["history"]["revision"])
            if encode(old) != encode(prior):
                raise ValueError("the original collection differs from local Git")
        actual = audit_capture.at(args.repo or ROOT, local)
        if collection is not None and encode(collection) != encode(actual):
            raise ValueError("the collection differs from local Git")
        collection = actual
        sys.addaudithook(offline)
    result = audit(collection, summary, report)
    pin = result["collectionSha256"]
    if args.collection and pin != args.pin:
        raise ValueError("collection digest differs from the canonical projection")
    counts = result["summary"]
    focus = args.job or counts["firstConflict"]
    row = next((r for r in result["rows"] if r["id"] == focus), None)
    if args.job and not row:
        raise ValueError("job outside this collection")
    conditions = []
    if args.require_all and counts["matched"] != counts["total"]:
        conditions.append(f"--require-all · {counts['total'] - counts['matched']:,} jobs did not match the selected runner")
    if args.job and row["state"] != "matched":
        conditions.append(f"--job {args.job} · {row['state']} · {row['reason']}")
    followup = None
    if prior:
        from . import repair
        followup = repair.followup(report["repair"], prior, result, local=bool(local))
        if args.require_all or args.job:
            followup.update(requireAll=args.require_all, selectedJob=args.job, unmet=conditions,
                            ok=followup["ok"] and not conditions)
    if args.html:
        from . import page
        html = page.render(report, review.evidence, proposal=summary, views=views, followup=followup)
        files.put(args.html, html.encode())
    if getattr(args, "save", None):
        files.save(args.save, collection)
    if args.save_call:
        from . import call_case
        call = call_case.freeze(result, row)
        print("Rule call SHA-256", files.save(args.save_call, call), file=sys.stderr)
    if args.job:
        if followup:
            row = dict(row, followup={k: followup[k] for k in ("ok", "requireAll", "selectedJob", "unmet")})
        sys.stdout.buffer.write(encode(row) + b"\n")
    elif args.json:
        sys.stdout.buffer.write(encode(dict(result, followup=followup) if followup else result) + b"\n")
    else:
        print("Local Git import" if local else "Pinned offline import", "·", result["revision"])
        print("Review", args.expect, "· attempt", args.attempt)
        print(f"{counts['matched']:,} of {counts['total']:,} jobs matched · "
              f"conflicts {counts['conflict']:,} · other versions {counts['outside']:,} · "
              f"{counts['unknown']:,} unknown · {counts['sourceGaps']:,} source gaps")
        print(f"Matched rule calls · {counts['repeated']:,} seen on reviewed jobs · "
              f"{counts['calls'] - counts['repeated']:,} checked against the declaration alone")
        for reason, count in counts["reasons"].items():
            print(f"  {count:,} · {reason}")
        if counts["firstConflict"]:
            print("First conflict ·", row["id"], "·", row["reason"])
            if row["checks"]:
                print("Last decision checked ·", encode(row["checks"][-1]).decode())
        if followup:
            repair.describe_followup(followup)
        for condition in conditions:
            print(condition)
        print("Collection SHA-256", pin)
        print("Audit SHA-256", digest(encode(result)))
        print("Reported runner source and local observations only. Worker execution is not independently certified.")
    failed = not counts["matched"] or counts["conflict"] or counts["sourceGaps"] or conditions
    return int(bool(failed or (followup and not followup["ok"])))
