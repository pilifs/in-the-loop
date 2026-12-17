"""Keep the measured requests behind a question review in the checkout's runner test."""
import json
import sys

from . import ROOT, digest, encode, files, impact, path_graph, paths, question_scope, scope_minimum, stall_fit


def reference(scope):
    if scope["historySha256"] != impact.HISTORY or scope["evidenceSha256"] not in (
            paths.REFERENCE, paths.ROUND_REFERENCE, *paths.FINITE_BASE):
        raise ValueError("a checkout regression needs the reference worker history and dependencies")
    if scope["branch"] is not None:
        raise ValueError("review the budget alone before drafting a runner patch for a phase fork")


def freeze(report, required):
    """Retain all linked jobs and every edit, even if an unrelated receipt has identical inputs."""
    graph = report["paths"]
    scope = graph["scope"]["proposal"]
    reference(scope)
    if not report["summary"]["open"] or scope["target"] != scope["preview"]["blocked"]:
        raise ValueError("a question regression needs an exact selection with changed requests")
    questions, nodes = graph["questions"], graph["nodes"]
    ordered = path_graph.order(nodes)
    users = question_scope.consumers(nodes, ordered, questions, nodes)
    protection = {}
    if minimum := graph["scope"].get("minimum"):
        if not minimum["exact"] or scope_minimum.failed(graph["choices"]["rule"]):
            raise ValueError("the rule misses a required worker target")
        _, ancestors = path_graph.required(nodes, ordered, [dict(needs=minimum["passes"])])
        protected = sorted(k[4:] for k in ancestors if k.startswith("job/"))
        required.update(protected)
        protection = dict(protected=protected, windows=[k[4:] for k in minimum["failures"]])
    changes = {}
    linked = 0
    for row in report["rows"]:
        key = row["id"]
        indices = users["job/" + key]
        if indices:
            if row["planGap"]:
                raise ValueError(f"missing original request on a linked job · {key}")
            required.add(key)
            linked += 1
        if row["open"]:
            required.add(key)
            changes[key] = dict(questions=indices, requestSha256=row["candidateRequest"])
    targets = [{k: questions[i][k] for k in ("case", "id", "reviewSha256")} for i in scope["target"]]
    return dict(proposal=scope, estimates=report["bands"], targets=targets, changed=changes,
                upstreamJobs=linked, linkedQuestions=len(questions), totalQuestions=graph["questionsTotal"],
                pathsSha256=digest(encode(graph)), **protection)


def _selection(case):
    data = case["scope"]
    scope = data["proposal"]
    if (digest(encode(data)) != case["scopeSha256"] or digest(encode(scope)) != case["intentSha256"]
            or scope["historySha256"] != case["historySha256"]
            or scope["selected"] != "rule" or dict(scope["intent"]["policy"], keepJobs=[]) != case["policy"]):
        raise ValueError("question regression differs from its declaration")
    reference(scope)
    return scope


def replay(case, history, sha, answer):
    """The graph is frozen. Only an identical set of requests can support its reviewed explanation."""
    scope = _selection(case)
    rule = question_scope.ExactRule(case["policy"], case["scope"]["estimates"])
    report, _ = impact.fit(history, sha, scope, rule)(answer)
    check_requests(case["scope"], report["rows"])
    if scope["schema"] == scope_minimum.SCHEMA:
        _, failed, exposed, _ = stall_fit.clocks(report)
        known = {r["id"] for r in report["rows"] if not r["open"] and not r["planGap"]}
        if (not scope["exact"] or digest(rule.source()) != scope["draftSha256"] or exposed
                or not known.issuperset(case["scope"]["protected"])
                or not set(failed).issuperset(case["scope"]["windows"])):
            raise ValueError("reviewed estimate guards, protected inputs or required stall windows differ")
    return report


def check_requests(data, rows):
    """Report lost question inputs first, even if many unrelated edits disappeared too."""
    scope, expected = data["proposal"], data["changed"]
    actual = {r["id"]: r["candidateRequest"] for r in rows if r["open"]}
    targets = dict(zip(scope["target"], data["targets"], strict=True))
    for key, edit in sorted(expected.items(), key=lambda pair: not pair[1]["questions"]):
        if actual.get(key) != edit["requestSha256"]:
            affected = [targets[i]["id"] for i in edit["questions"]]
            detail = " · linked to " + ", ".join(affected) if affected else ""
            raise ValueError(f"{key} · reviewed request differs{detail}")
    if extra := actual.keys() - expected.keys():
        raise ValueError(f"{min(extra)} · new changed request outside the reviewed set")
    reached = sorted({i for key in actual for i in expected[key]["questions"]})
    if reached != scope["target"] or dict(blocked=reached, jobs=len(actual)) != scope["preview"]:
        raise ValueError("worker requests do not reproduce the reviewed question set")


def checkout(args):
    """Rebuild both the explanation and the receipt selection without relying on a saved exchange."""
    from argparse import Namespace
    from pathlib import Path
    from . import proposal, review_patch, rules, runner_case

    raw = (ROOT / review_patch.CASE).read_bytes()
    case = json.loads(raw)
    if digest(raw) == review_patch.BASE_CASE:
        if args.share:
            raise ValueError("the original runner has no question selection to share")
        scope, pin = None, paths.ROUND_REFERENCE
    elif case.get("baseSchema", case["schema"]) == runner_case.SCOPED:
        scope = _selection(case)
        pin = scope["evidenceSha256"]
    else:
        raise ValueError("expected the original case or a question regression from draft-patch")
    job_path, inputs = paths._cached(impact.REVISION, impact.HISTORY, pin)
    data = files.read(inputs, pin)[0]
    if scope is None:
        (history, sha), inbox = impact._example()
        full, packet = impact.evaluate(args, history, sha, None, extra=inbox)
        report = paths.compare(history, sha, data, pin, None, None, "original", source=full)
    else:
        history, sha = files.load(job_path, impact.HISTORY)
        study = paths.Scope(history, sha, data, pin, scope["intent"], None)
        target, rule = study.select(scope, implementing=True)
        source, packet = impact.evaluate(args, history, sha, scope, fitted=rule)
        if source["summary"]["violations"]:
            raise ValueError("time rule violates recorded limits")
        report = study.implemented(target, source)
        full = dict(source, paths=report)
    actual = digest(encode(full))
    # A checked-out draft can retain a newer journal than the original
    # signed program. Reproduce the old program and full selection too.
    # Always publish the local packet and its own identity, never relabel it.
    verified, rounds = full, packet["rounds"]
    mismatch = actual != case["reportSha256"]
    if mismatch and full["impact"]["code"]["rules"] == proposal.CHECKED_RULES:
        original = Namespace(**vars(args))
        original.timeout_policy = Path(rules.time_v1.__file__)
        if scope is None:
            prior, prior_packet = impact.evaluate(original, history, sha, None, extra=inbox)
        else:
            prior, prior_packet = impact.evaluate(original, history, sha, scope, fitted=rule)
            prior = dict(prior, paths=study.implemented(target, prior))
        historical = prior_packet["rounds"]
        if (digest(encode(prior)) == case["reportSha256"] and len(rounds) == len(historical) == 3
                and all(review_patch.same_response(a, b) for a, b in zip(historical, rounds))):
            verified, rounds, mismatch = prior, historical, False
            print(f"Checked local report {actual} against original report {case['reportSha256']}", file=sys.stderr)
    if mismatch:
        message = f"Checkout comparison differs · expected {case['reportSha256']} · got {actual}"
        if args.share:
            raise ValueError(f"{message} · use --html to inspect the difference before sharing")
        print(message, file=sys.stderr)
    else:
        rebuilt = runner_case.freeze(verified, rounds)
        if review_patch._case_bytes(rebuilt) != raw:
            raise ValueError("the checked-in regression differs from the full receipt selection")
        print(f"Reproduced the full review and {len(case['jobs'])} local receipts · case SHA-256 {digest(raw)}",
              file=sys.stderr)
    return history, data, report, packet, mismatch
