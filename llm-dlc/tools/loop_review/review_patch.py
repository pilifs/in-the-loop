"""Draft a local runner edit and its matching receipt regression from a verified source review."""
import json
from pathlib import Path

from . import ROOT, bundle, digest, encode, engine, exchange, files, impact, implementation, proposal, rules

CASE = "llm-dlc/tools/loop_review/examples/runner-case.json"
# Version 1 source goes with this complete 535-receipt case.
BASE_CASE = "aa857958163b633917aa0832720e89c7c47b1083d127ed9b8bb7986b25d7a7ec"


def arguments(parser):
    parser.add_argument("file", type=Path, help="signed source review")
    parser.add_argument("--expect", required=True, help="independently recorded review file SHA-256")
    parser.add_argument("--attempt", type=int, help="select an edit (required for multiple attempts)")
    parser.add_argument("--runner-time", type=Path, help="trusted local runner_time.py instead of generating it from the policy")
    parser.add_argument("--timeout-policy", type=Path, help="trusted local timeout_policy.py instead of the original")
    parser.add_argument("--repo", type=Path, help="local Git repository holding a repair's worker receipts (default: this checkout)")
    parser.add_argument("--out", type=Path, required=True, help="write a new patch for inspection, without changing the checkout")


def _inputs(raw, args):
    review = proposal.verify(raw, expected=args.expect, selected=args.attempt)
    summary = review.summary
    if args.attempt is None and len(summary["attempts"]) != 1:
        raise ValueError("select one reviewed edit with --attempt")
    if not summary["ok"]:
        raise ValueError("draft only from a complete review and a matching attempt")
    item = summary["attempts"][summary["selected"] - 1]
    return review, item


def _rules(item, override=None):
    if override:
        return override.read_bytes()
    if item["code"]["rules"] == proposal.CHECKED_RULES:
        return proposal.local_rules()
    return proposal._source(rules)


def _local(plan, item, args):
    # The incoming source is data only. Generate a local implementation from
    # validated policy fields or use the two explicitly trusted local files.
    intent = plan["intent"]
    if intent and intent["policy"]["keepJobs"]:
        raise ValueError("use a policy without occurrence-specific exceptions for a regression case")
    runner = args.runner_time
    if not runner and not intent:
        raise ValueError("supply --runner-time to reproduce an edit without a declared policy")
    sources = dict(choices=runner.read_bytes() if runner else implementation.draft(intent),
                   rules=_rules(item, args.timeout_policy))
    return sources


def _reproduce(sources, item):
    built, program = proposal.build({key: data.decode() for key, data in sources.items()})
    if built["programSha256"] != item["programSha256"]:
        raise ValueError("local sources differ from the witnessed edit. Supply the exact trusted source files")

    def answer(q):
        event = exchange.response(program, item, q)
        if event["status"] != "returned":
            raise ValueError(f"local reproduction {event['status']}")
        return event["answers"]

    return answer


def _restore(plan, evidence, reference):
    package, intent = plan["package"], plan["intent"]
    if package["history"]["originalSha256"] != impact.HISTORY:
        raise ValueError("the checkout regression needs the complete reference history")
    (original, sha), inbox = reference
    promotion = None
    if evidence["promotion"]:
        from . import published
        promotion = published.attest(original, evidence["promotion"]["commit"])
    reviewed = files.reproduce(intent or package["body"]["review"], package["history"],
                               package["body"]["review"]["historySha256"])
    restored = bundle.reconcile(package, evidence, reviewed, original, inbox, promotion)
    return original, sha, files.receipt(restored) if intent else None, inbox


def _changes(before, after):
    lines = []
    for path in before:
        if before[path] == after[path]:
            continue
        lines.append(f"diff --git a/{path} b/{path}\n")
        lines.extend(proposal.diff(path, before[path], after[path]))
    if not lines:
        raise ValueError("the checkout already contains this change")
    return "".join(lines).encode()


def _case_bytes(case):
    return (json.dumps(case, indent=2, sort_keys=True) + "\n").encode()


def _parent_case(before, report, rounds):
    """Regenerate the exact parent format, including cases made before crossing evidence."""
    from . import runner_case

    legacy = json.loads(before[CASE])["schema"] == runner_case.SCHEMA
    return _case_bytes(runner_case.freeze(report, rounds, legacy=legacy))


def _combined(plan, shared, item, before, baseline):
    """Reconcile both independent imports. Only replace a parent we can regenerate in full."""
    from .combination import Joint

    pair = shared["combination"]
    base = "original" if baseline else None
    reference = impact._example()
    for kind, parent in pair["parents"].items():
        link = plan["parents"][kind]
        registration = json.loads(link["review"].partition("\n")[0])["body"]["event"]
        _, evidence = bundle.inspect(registration["package"], publisher=parent["publisher"])
        inputs = _restore(registration, evidence, reference)
        if base:
            continue
        # A hand-written parent can include work outside the reviewed declarations.
        # Require an exact match to the local template, the signed program and the original case.
        generated = implementation.edit(proposal.BASE.encode(), parent["policy"])
        if before["jobs/runner_time.py"] != generated:
            continue
        candidate = proposal._attempt(parent["attempt"], registration["candidates"][parent["attempt"] - 1])
        sources = dict(choices=generated, rules=_rules(candidate))
        report, rounds = impact.compare(*inputs, _reproduce(sources, candidate))
        if before[CASE] != _parent_case(before, report, rounds):
            raise ValueError(f"the checkout case differs from the reviewed {kind} parent")
        base = kind
    if not base:
        raise ValueError("start from version 1 or one of the two generated parents with its exact regression")
    joint = Joint(shared["policy"], shared["warningPolicy"], shared["minimumEstimates"])
    sources = {k: v.encode() for k, v in joint.sources(_rules(item).decode()).items()}
    (history, sha), inbox = reference
    report, rounds = joint.apply(history, sha, inbox, _reproduce(sources, item))
    provenance = f"Checkout base {base}\n" + "".join(
        f"{kind.title()} review SHA-256 {parent['sha256']} attempt {parent['attempt']}\n"
        for kind, parent in pair["parents"].items())
    return sources, report, rounds, provenance


def _repair(plan, evidence, shared, item, before, baseline, args):
    """Check the later collection in Git and the earlier checkout case before replacing either rule."""
    from . import audit_capture, repair

    result = shared["repair"]
    collection = audit_capture.at(args.repo or ROOT, result["revision"])
    bundle._check(collection, plan["collection"], "local Git collection")
    parent = repair.original(plan)
    inputs = _restore(parent, evidence, impact._example())
    number = result["attempt"]
    candidate = parent["candidates"][number - 1]
    base = "original"
    if not baseline:
        current = {k: before["jobs/" + name] for k, name in proposal.NAMES.items()}
        original = proposal._attempt(number, candidate)
        parent_rules = current["rules"]
        if (digest(parent_rules) == proposal.CHECKED_RULES
                and original["code"]["rules"] == digest(proposal._source(rules))):
            parent_rules = proposal._source(rules)
        witnessed = dict(current, rules=parent_rules)
        report, replies = impact.compare(*inputs, _reproduce(witnessed, original))
        if before[CASE] != _parent_case(before, report, replies):
            raise ValueError("the checkout regression differs from the audited parent")
        if witnessed != current:
            restored, _ = _retain_journal(current["rules"], witnessed, json.loads(before[CASE]), replies)
            if restored != current:
                raise ValueError("local parent differs from the audited edit")
        base = "audited parent"
    # Build from version 1 even when the current checkout contains the erroneous rule.
    generated = proposal.BASE.encode()
    if not args.runner_time and parent["intent"] and shared["policy"] != engine.DEFAULT:
        generated = implementation.edit(generated, shared["policy"])
    sources = dict(choices=args.runner_time.read_bytes() if args.runner_time else generated,
                   rules=_rules(item, args.timeout_policy))
    after = {k: v.decode() for k, v in sources.items()}
    report, rounds = repair.compare_edit(impact.prepare(*inputs), repair.regression(result),
                                         candidate["sources"], after, _reproduce(sources, item))
    bundle._check(report["repair"], result, "reproduced repair")
    provenance = (f"Checkout base {base}\nParent review SHA-256 {result['reviewSha256']} attempt {number}\n"
                  f"Worker collection SHA-256 {result['collectionSha256']} at {result['revision']}\n")
    return sources, report, rounds, provenance


def _scoped(review, item, args):
    """Pin both private projections to the checkout before reproducing the witnessed source."""
    from . import question_scope, scope_case

    shared = review.report
    scope = shared["paths"]["scope"]["proposal"]
    scope_case.reference(scope)
    rule = question_scope.ExactRule(shared["policy"], shared["bands"])
    sources = dict(choices=args.runner_time.read_bytes() if args.runner_time else rule.source(),
                   rules=_rules(item, args.timeout_policy))
    _, compare = review.cases[item["number"] - 1]
    report, rounds = compare(_reproduce(sources, item))
    if digest(encode(report)) != item["reportSha256"]:
        raise ValueError("local responses or affected questions differ from the witnessed review")
    provenance = (f"Question page SHA-256 {review.evidence['pageSha256']}\n"
                  f"Scope SHA-256 {review.evidence['scopeSha256']}\n"
                  f"Dependency report SHA-256 {item['pathsSha256']}\n")
    return sources, report, rounds, provenance


def same_response(original, checked):
    """Allow exactly the reviewed journal revision in one otherwise byte-identical answer."""
    if original["code"]["rules"] != digest(proposal._source(rules)):
        return False
    code = dict(original["code"], rules=proposal.CHECKED_RULES)
    return encode(checked) == encode(dict(original, code=code))


def _retain_journal(current, sources, case, rounds):
    """Check an older edit on the local observation revision before carrying it forward."""
    from . import runner_case

    if sources["rules"] == current or not impact.check_scope(current.decode()):
        return sources, ""
    if digest(current) != proposal.CHECKED_RULES or sources["rules"] != proposal._source(rules):
        if not impact.check_scope(sources["rules"].decode()):
            raise ValueError("review this policy edit again with the checked journal implementation")
        return sources, ""
    draft = dict(sources, rules=current)
    built, program = proposal.build({k: v.decode() for k, v in draft.items()})
    code = {k: digest(v) for k, v in draft.items()}
    pending = iter(rounds)

    def answer(questions):
        old = next(pending, None)
        result = exchange.response(program, {"code": code}, questions)
        if (old is None or result["status"] != "returned"
                or not same_response(old, result["answers"])):
            raise ValueError("retaining the checked journal changed a reviewed response")
        return result["answers"]

    runner_case.replay(case, answer)
    if next(pending, None) is not None:
        raise ValueError("incomplete comparison on the checked journal")
    return draft, (f"Locally rechecked program SHA-256 {built['programSha256']}\n"
                   f"Retained timeout_policy.py SHA-256 {code['rules']}\n")


def run(args):
    from . import runner_case

    review, item = _inputs(args.file.read_bytes(), args)
    plan, evidence, shared = review.plan, review.evidence, review.report
    count = len(review.summary["attempts"])
    before = {"jobs/" + name: (ROOT / "jobs" / name).read_bytes() for name in proposal.NAMES.values()}
    before[CASE] = (ROOT / CASE).read_bytes()
    if args.repo and "repair" not in shared:
        raise ValueError("--repo is only for checking a repair's worker collection")
    original_rules = proposal.default_rules(before["jobs/timeout_policy.py"])
    if not original_rules and "repair" not in shared:
        raise ValueError("start from the original timeout_policy.py")
    baseline = original_rules and before["jobs/runner_time.py"] == proposal.BASE.encode() and digest(before[CASE]) == BASE_CASE
    if "repair" in shared:
        sources, report, rounds, provenance = _repair(plan, evidence, shared, item, before, baseline, args)
    elif "combination" in shared:
        if args.runner_time or args.timeout_policy:
            raise ValueError("combined patches use both generated rules and take no source overrides")
        sources, report, rounds, provenance = _combined(plan, shared, item, before, baseline)
    else:
        if not baseline:
            raise ValueError("start from the original time rules and reference regression case")
        if "paths" in shared:
            sources, report, rounds, provenance = _scoped(review, item, args)
        else:
            sources = _local(plan, item, args)
            report, rounds = impact.compare(*_restore(plan, evidence, impact._example()), _reproduce(sources, item))
            provenance = ""
    if report["impact"]["answersSha256"] != shared["impact"]["answersSha256"]:
        raise ValueError("local responses differ from the selected witnessed answers")
    bundle.check_decisions(report, shared, numbered="paths" not in shared)
    case = runner_case.freeze(report, rounds)
    sources, retained = _retain_journal(before["jobs/timeout_policy.py"], sources, case, rounds)
    after = {"jobs/" + name: sources[key] for key, name in proposal.NAMES.items()}
    after[CASE] = _case_bytes(case)
    label = "Witnessed" if "paths" in shared else "Numbered"
    original = "" if "paths" in shared else f"Original report SHA-256 {case['reportSha256']}\n"
    preamble = (f"Source review SHA-256 {args.expect}\n{provenance}{retained}"
                f"Attempt {item['number']} of {count}\n"
                f"{label} report SHA-256 {item['reportSha256']}\n"
                f"{original}Regression case SHA-256 {digest(after[CASE])}\n\n")
    patch = preamble.encode() + _changes(before, after)
    files.put(args.out, patch)
    print(f"Reproduced attempt {item['number']} · {label.lower()} report {item['reportSha256']}")
    extra = f" and {len(case['repair']['rows']):,} later receipts" if "repair" in case else ""
    print(f"Original identities · {case['reportSha256']} · {len(case['jobs']):,} historical receipts{extra} cover all three rounds")
    if "scope" in case:
        data = case["scope"]
        print(f"Retained {data['upstreamJobs']} jobs behind {data['linkedQuestions']} linked questions · "
              f"{len(data['changed'])} changed requests reach exactly {len(data['targets'])} targets")
    impact._describe(report, replay=False)
    print("Private patch for inspection · SHA-256", digest(patch))
    return 0
