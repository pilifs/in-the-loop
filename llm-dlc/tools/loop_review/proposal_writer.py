"""Register trusted local time-rule edits and witness their effects in a private review file."""
from pathlib import Path

from . import ROOT, bundle, digest, encode, engine, exchange, files, impact, proposal, witness


def arguments(parser):
    parser.add_argument("package", type=Path, nargs="?", help="signed numbered import (default: seal the reference history)")
    parser.add_argument("--publisher", help="fingerprint of the supplied import's publisher")
    parser.add_argument("--private", type=Path, help="new private folder for the reference import and its openings")
    parser.add_argument("--intent", type=Path, help="review receipt for this history (default: preserve all decisions)")
    parser.add_argument("--page", nargs=2, metavar=("FILE", "SHA256"),
                        help="review a private question proposal instead of a numbered import")
    parser.add_argument("--scope", type=Path, help="selection returned from this --page (default: original selection)")
    parser.add_argument("--include-draft", action="store_true",
                        help="include the locally generated estimate rule as the last candidate for --page")
    _edits(parser)


def _edits(parser):
    parser.add_argument("--candidate", type=Path, nargs=2, metavar=("RUNNER_TIME", "TIMEOUT_POLICY"), action="append",
                        help="include both trusted Python sources verbatim and run them (repeatable, default: checkout)")
    parser.add_argument("--out", type=Path, required=True, help="new private file containing history, sources and signed replies")
    parser.add_argument("--check", action="store_true", help="also require every edit to match the declaration")


def _inputs(args):
    intent = bundle.read(args.intent) if args.intent else None
    if args.package:
        if not args.publisher or args.private:
            raise ValueError("use --publisher with an existing package and --private only for a new import")
        package = bundle.read(args.package)
        report, _ = bundle.inspect(package, publisher=args.publisher)
        if intent is not None:
            files.reproduce(intent, package["history"], report["historySha256"])
        return package, intent
    if not args.private or args.publisher:
        raise ValueError("give --private a new folder for the reference import and private openings")
    if args.private.resolve() in args.out.resolve().parents:
        raise ValueError("keep --out separate from the private opening material")
    (history, sha), inbox = impact._example()
    report = files.reproduce(intent, history, sha) if intent is not None else files.review(history, sha, engine.DEFAULT)
    package, private = bundle.seal(history, report, inbox)
    args.private.mkdir(mode=0o700)
    files.put(args.private / "openings.json", encode(private) + b"\n")
    files.put(args.private / "import.loop", encode(package) + b"\n")
    return package, package["body"]["review"] if intent is not None else None


def combine_arguments(parser):
    for name in ("budget", "warning"):
        parser.add_argument("--" + name, required=True, nargs=3, metavar=("REVIEW", "SHA256", "ATTEMPT"),
                            help=f"signed {name} review, independent file pin and selected attempt")
    parser.add_argument("--out", type=Path, required=True, help="private review including both complete parent files")


def combine(args):
    from . import combination

    links = {}
    for name in ("budget", "warning"):
        path, sha, number = getattr(args, name)
        links[name] = dict(review=Path(path).read_bytes().decode("ascii"), sha256=sha, attempt=int(number))
    cases, evidence = combination.prepare(links, policy=proposal.local_rules().decode())
    print("Private review includes both complete parent files. Only locally generated rules will run.")
    print("Using the warning import · publisher", evidence["publisher"])
    return _record(args.out, combination.FRAME, combination.registration(links, cases), len(cases),
                   lambda publish, respond: proposal.attempts(cases, publish, respond), False)


def _candidates(args):
    paths = args.candidate or [[ROOT / "jobs" / name for name in proposal.NAMES.values()]]
    if len(paths) > witness.MAX_ATTEMPTS:
        raise ValueError(f"register at most {witness.MAX_ATTEMPTS} candidates")
    candidates = []
    for pair in paths:
        sources = {k: p.read_bytes().decode("utf-8") for k, p in zip(proposal.NAMES, pair, strict=True)}
        candidate, _ = proposal.build(sources)
        candidates.append(candidate)
    return candidates


def repair_arguments(parser):
    parser.add_argument("review", type=Path, help="original single signed source review")
    parser.add_argument("--expect", required=True, help="trusted parent review file SHA-256")
    parser.add_argument("--attempt", type=int, required=True, help="original attempt checked by the audit")
    parser.add_argument("--collection", type=Path, required=True, help="private import from audit-runner --save")
    parser.add_argument("--pin", required=True, help="trusted digest of the collection")
    _edits(parser)


def repair_run(args):
    from . import repair

    parent = dict(review=args.review.read_bytes().decode("ascii"), sha256=args.expect, attempt=args.attempt)
    collection, _ = files.read(args.collection, args.pin)
    plan = dict(parent=parent, collection=collection, pin=args.pin, candidates=_candidates(args))
    cases, _ = repair.prepare(plan)
    print("Private review includes the original journal, new job identities, receipt details and both local sources.")
    return _record(args.out, repair.FRAME, plan, len(cases),
                   lambda publish, respond: proposal.attempts(cases, publish, respond), args.check)


def run(args):
    if args.page:
        return _scoped(args)
    if args.scope or args.include_draft:
        raise ValueError("--scope and --include-draft require a private --page")
    candidates = _candidates(args)
    package, intent = _inputs(args)
    plan = dict(package=package, intent=intent, candidates=candidates)
    print("Private review includes both source files per candidate. Job order and timings can identify work.")
    print("Import publisher", digest(bytes.fromhex(package["body"]["publisher"])))
    return _record(args.out, proposal.FRAME, plan, len(candidates),
                   lambda publish, respond: proposal.evaluate(plan, publish, respond), args.check)


def _scoped(args):
    from . import scope_exchange, scope_review

    if args.package or args.private or args.intent or args.publisher:
        raise ValueError("a private proposal page already contains the original history and intent")
    _, page, _, _ = scope_exchange.read(*args.page)
    scope = bundle.read(args.scope) if args.scope else page["scope"]
    rule, compare = scope_review.bind(page, args.page[1], scope)
    candidates = _candidates(args) if args.candidate or not args.include_draft else []
    if args.include_draft:
        if not rule.bands or scope["target"] != scope["preview"]["blocked"] or not scope.get("exact", True):
            raise ValueError("the generated rule must change budgets and meet the question and worker targets")
        if len(candidates) >= witness.MAX_ATTEMPTS:
            raise ValueError("the generated draft counts towards the attempt limit")
        draft = dict(choices=rule.source().decode(), rules=proposal.local_rules().decode())
        candidates.append(proposal.build(draft)[0])
    plan = dict(page=page, pageSha256=args.page[1], scope=scope, candidates=candidates)
    cases = [(candidate, compare) for candidate in candidates]
    print("Private review includes the full unsigned page inputs, job identities and candidate sources.")
    print("Question scope SHA-256", digest(encode(scope)))
    return _record(args.out, scope_review.FRAME, plan, len(cases),
                   lambda publish, respond: proposal.attempts(cases, publish, respond), args.check)


def _record(path, schema, plan, count, evaluate, check):
    with exchange.journal(path, schema) as (pin, publish):
        publish(plan)
        print("Registered", count, "attempt ·" if count == 1 else "attempts ·", "witness fingerprint", pin, flush=True)

        def respond(program, attempt, q):
            event = exchange.response(program, attempt, q)
            publish(event)
            return event

        summary, report = evaluate(publish, respond)
    for a in summary["attempts"]:
        print("Attempt", a["number"], "·", a["status"], "·", a.get("reportSha256", "no report"))
        print(" ", proposal.describe_attempt(a))
    if report:
        print("Viewing attempt", summary["selected"])
        impact._describe(report, replay=False)
        if "combination" in report:
            from . import combination
            combination.describe(report)
        if "repair" in report:
            from . import repair
            repair.describe(report["repair"])
    print("Review file SHA-256", digest(path.read_bytes()))
    return int(any(a["status"] != "returned" or a["violations"] for a in summary["attempts"])
               or check and not summary["ok"])
