"""Keep the measured requests behind a question review in the checkout's runner test."""
import json
import sys

from . import ROOT, digest, encode, files, impact, path_graph, paths, question_scope


def reference(scope):
    if scope["historySha256"] != impact.HISTORY or scope["evidenceSha256"] not in (paths.REFERENCE, paths.ROUND_REFERENCE):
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
    users = question_scope.consumers(nodes, path_graph.order(nodes), questions, nodes)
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
                pathsSha256=digest(encode(graph)))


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
    from . import review_patch, runner_case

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
    if actual != case["reportSha256"]:
        message = f"Checkout comparison differs · expected {case['reportSha256']} · got {actual}"
        if args.share:
            raise ValueError(f"{message} · use --html to inspect the difference before sharing")
        print(message, file=sys.stderr)
    else:
        rebuilt = runner_case.freeze(full, packet["rounds"])
        if review_patch._case_bytes(rebuilt) != raw:
            raise ValueError("the checked-in regression differs from the full receipt selection")
        print(f"Reproduced the full review and {len(case['jobs'])} local receipts · case SHA-256 {digest(raw)}",
              file=sys.stderr)
    return history, data, report, packet, actual != case["reportSha256"]
