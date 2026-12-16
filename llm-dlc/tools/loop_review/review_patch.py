"""Draft a local runner edit and its matching receipt regression from a verified source review."""
import json
from pathlib import Path

from . import ROOT, bundle, digest, exchange, files, impact, implementation, proposal, rules

CASE = "llm-dlc/tools/loop_review/examples/runner-case.json"
# Version 1 source goes with this complete 535-receipt case.
BASE_CASE = "aa857958163b633917aa0832720e89c7c47b1083d127ed9b8bb7986b25d7a7ec"


def arguments(parser):
    parser.add_argument("file", type=Path, help="signed source review")
    parser.add_argument("--expect", required=True, help="independently recorded review file SHA-256")
    parser.add_argument("--attempt", type=int, help="select an edit (required for multiple attempts)")
    parser.add_argument("--runner-time", type=Path, help="trusted local runner_time.py instead of generating it from the policy")
    parser.add_argument("--timeout-policy", type=Path, help="trusted local timeout_policy.py instead of the original")
    parser.add_argument("--out", type=Path, required=True, help="write a new patch for inspection, without changing the checkout")


def _inputs(raw, args):
    summary, report, evidence = proposal.inspect(raw, expected=args.expect, selected=args.attempt)
    if args.attempt is None and len(summary["attempts"]) != 1:
        raise ValueError("select one reviewed edit with --attempt")
    if not summary["ok"]:
        raise ValueError("draft only from a complete review and a matching attempt")
    plan = json.loads(raw.partition(b"\n")[0])["body"]["event"]
    item = summary["attempts"][summary["selected"] - 1]
    return plan, evidence, item, report, len(summary["attempts"])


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
                   rules=args.timeout_policy.read_bytes() if args.timeout_policy else proposal._source(rules))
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


def _combined(plan, shared, item, before, baseline):
    """Reconcile both independent imports. Only replace a parent we can regenerate in full."""
    from . import runner_case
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
        sources = dict(choices=generated, rules=proposal._source(rules))
        candidate = proposal._attempt(parent["attempt"], registration["candidates"][parent["attempt"] - 1])
        report, rounds = impact.compare(*inputs, _reproduce(sources, candidate))
        if before[CASE] != _case_bytes(runner_case.freeze(report, rounds)):
            raise ValueError(f"the checkout case differs from the reviewed {kind} parent")
        base = kind
    if not base:
        raise ValueError("start from version 1 or one of the two generated parents with its exact regression")
    joint = Joint(shared["policy"], shared["warningPolicy"], shared["minimumEstimates"])
    sources = {k: v.encode() for k, v in joint.sources().items()}
    (history, sha), inbox = reference
    report, rounds = joint.apply(history, sha, inbox, _reproduce(sources, item))
    provenance = f"Checkout base {base}\n" + "".join(
        f"{kind.title()} review SHA-256 {parent['sha256']} attempt {parent['attempt']}\n"
        for kind, parent in pair["parents"].items())
    return sources, report, rounds, provenance


def run(args):
    from . import runner_case

    plan, evidence, item, shared, count = _inputs(args.file.read_bytes(), args)
    before = {"jobs/" + name: (ROOT / "jobs" / name).read_bytes() for name in proposal.NAMES.values()}
    before[CASE] = (ROOT / CASE).read_bytes()
    if before["jobs/timeout_policy.py"] != proposal._source(rules):
        raise ValueError("start from the original timeout_policy.py")
    baseline = before["jobs/runner_time.py"] == proposal.BASE.encode() and digest(before[CASE]) == BASE_CASE
    if "combination" in shared:
        if args.runner_time or args.timeout_policy:
            raise ValueError("combined patches use both generated rules and take no source overrides")
        sources, report, rounds, provenance = _combined(plan, shared, item, before, baseline)
    else:
        if not baseline:
            raise ValueError("start from the original time rules and reference regression case")
        sources = _local(plan, item, args)
        report, rounds = impact.compare(*_restore(plan, evidence, impact._example()), _reproduce(sources, item))
        provenance = ""
    if report["impact"]["answersSha256"] != shared["impact"]["answersSha256"]:
        raise ValueError("local responses differ from the selected witnessed answers")
    bundle._same_decisions(report, shared)
    case = runner_case.freeze(report, rounds)
    after = {"jobs/" + name: sources[key] for key, name in proposal.NAMES.items()}
    after[CASE] = _case_bytes(case)
    preamble = (f"Source review SHA-256 {args.expect}\n{provenance}"
                f"Attempt {item['number']} of {count}\n"
                f"Numbered report SHA-256 {item['reportSha256']}\n"
                f"Original report SHA-256 {case['reportSha256']}\n"
                f"Regression case SHA-256 {digest(after[CASE])}\n\n")
    patch = preamble.encode() + _changes(before, after)
    files.put(args.out, patch)
    print(f"Reproduced attempt {item['number']} · numbered report {item['reportSha256']}")
    print(f"Original identities · {case['reportSha256']} · {len(case['jobs']):,} receipts cover all three rounds")
    impact._describe(report, replay=False)
    print("Private patch for inspection · SHA-256", digest(patch))
    return 0
