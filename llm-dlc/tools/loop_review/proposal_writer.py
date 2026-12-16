"""Register trusted local time-rule edits and witness their effects in a private review file."""
from pathlib import Path

from . import ROOT, bundle, digest, encode, engine, exchange, files, impact, proposal, witness


def arguments(parser):
    parser.add_argument("package", type=Path, nargs="?", help="signed numbered import (default: seal the reference history)")
    parser.add_argument("--publisher", help="fingerprint of the supplied import's publisher")
    parser.add_argument("--private", type=Path, help="new private folder for the reference import and its openings")
    parser.add_argument("--intent", type=Path, help="review receipt for this history (default: preserve all decisions)")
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


def run(args):
    paths = args.candidate or [[ROOT / "jobs" / name for name in proposal.NAMES.values()]]
    if len(paths) > witness.MAX_ATTEMPTS:
        raise ValueError(f"register at most {witness.MAX_ATTEMPTS} candidates")
    candidates = []
    for pair in paths:
        sources = {k: p.read_bytes().decode("utf-8") for k, p in zip(proposal.NAMES, pair, strict=True)}
        candidate, _ = proposal.build(sources)
        candidates.append(candidate)
    package, intent = _inputs(args)
    plan = dict(package=package, intent=intent, candidates=candidates)
    print("Private review includes both source files per candidate. Job order and timings can identify work.")
    print("Import publisher", digest(bytes.fromhex(package["body"]["publisher"])))
    with exchange.journal(args.out, proposal.FRAME) as (pin, publish):
        publish(plan)
        print("Registered", len(paths), "attempts · witness fingerprint", pin, flush=True)

        def respond(program, attempt, q):
            event = exchange.response(program, attempt, q)
            publish(event)
            return event

        summary, report = proposal.evaluate(plan, publish, respond)
    for a in summary["attempts"]:
        print("Attempt", a["number"], "·", a["status"], "·", a.get("reportSha256", "no report"))
        print(" ", proposal.describe_attempt(a))
    if report:
        print("Viewing attempt", summary["selected"])
        impact._describe(report, replay=False)
    print("Review file SHA-256", digest(args.out.read_bytes()))
    return int(any(a["status"] != "returned" or a["violations"] for a in summary["attempts"])
               or args.check and not summary["ok"])
