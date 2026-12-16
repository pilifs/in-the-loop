"""Draft a local runner edit and its matching receipt regression from a verified source review."""
import json
from pathlib import Path

from . import ROOT, bundle, digest, exchange, files, impact, implementation, proposal, rules

CASE = "llm-dlc/tools/loop_review/examples/runner-case.json"
# The patch compares against the version 1 source and its complete 535-receipt case.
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
    return plan, evidence, item, report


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
    built, program = proposal.build({key: data.decode() for key, data in sources.items()})
    if built["programSha256"] != item["programSha256"]:
        raise ValueError("local sources differ from the witnessed edit. Supply the exact trusted source files")
    return sources, program


def _restore(plan, evidence):
    package, intent = plan["package"], plan["intent"]
    if package["history"]["originalSha256"] != impact.HISTORY:
        raise ValueError("the checkout regression needs the complete reference history")
    (original, sha), inbox = impact._example()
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


def run(args):
    from . import runner_case

    plan, evidence, item, shared = _inputs(args.file.read_bytes(), args)
    before = {"jobs/" + name: (ROOT / "jobs" / name).read_bytes() for name in proposal.NAMES.values()}
    before[CASE] = (ROOT / CASE).read_bytes()
    if (before["jobs/runner_time.py"] != proposal.BASE.encode() or before["jobs/timeout_policy.py"] != proposal._source(rules)
            or digest(before[CASE]) != BASE_CASE):
        raise ValueError("start from the original time rules and reference regression case")
    sources, program = _local(plan, item, args)
    inputs = _restore(plan, evidence)

    def answer(q):
        event = exchange.response(program, item, q)
        if event["status"] != "returned":
            raise ValueError(f"local reproduction {event['status']}")
        return event["answers"]

    report, rounds = impact.compare(*inputs, answer)
    if report["impact"]["answersSha256"] != shared["impact"]["answersSha256"]:
        raise ValueError("local responses differ from the selected witnessed answers")
    bundle._same_decisions(report, shared)
    case = runner_case.freeze(report, rounds)
    after = {"jobs/" + name: sources[key] for key, name in proposal.NAMES.items()}
    after[CASE] = (json.dumps(case, indent=2, sort_keys=True) + "\n").encode()
    preamble = (f"Source review SHA-256 {args.expect}\n"
                f"Attempt {item['number']} of {len(plan['candidates'])}\n"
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
