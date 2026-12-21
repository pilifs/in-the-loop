"""Plan a Pelican production locally, or explicitly run live low-effort model calls."""
from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path
import secrets
import shutil
import subprocess
import time
from uuid import uuid4

import art
import meter
from packet import prepare, dump, pin
import production
from providers import PROFILES
import replay

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
CREDITS = """Original writing and scene direction by the recorded agents.
Original cut-paper vector illustrations by the Pelican Swarm Benchmark renderer.
Set in DejaVu Serif. No photographs reproduced.
Prompt credit: Simon Willison, https://simonwillison.net/2024/Oct/25/pelicans-on-a-bicycle/
Community gallery: https://pelicanbenchmark.com/
"""


def freeze(directory, run, studio, agents, final, draft, lineage):
    out = directory / "submission"
    out.mkdir()
    book = final.value
    art.render(out, book, run["vehicle"])
    (out / "alternate.svg").write_text(art.svg(book["alternate"], run["vehicle"], book["title"]))
    dump(out / "book.json", book)
    if draft:
        dump(out / "draft.json", draft.value)
    (out / "credits.md").write_text(CREDITS)
    if run["research"]:
        shutil.copyfile(directory.parent / "pilot-0.1/packet/SOURCES.md", out / "sources.md")
    files = {p.name: pin(p) for p in sorted(out.iterdir())}
    events = studio.events
    for event in events:
        for suffix, field in [(".in", "input_sha256"), (".out", "output_sha256")]:
            if pin(directory / "calls" / (event["id"] + suffix)) != event[field]:
                raise ValueError("call record changed")
    costs = [e["usage"]["usd"] for e in events if e["usage"].get("usd") is not None]
    manifest = dict(schema="pelican/v1", run=run["id"], inputs=run["inputs"], files=files,
                    contract_sha256=pin(directory / "contract.json"),
                    events_sha256=pin(directory / "events.jsonl"), evidence_sha256=pin(directory / "evidence.json"),
                    final_event=final.id, contributors=[vars(a) for a in agents], winning_line=lineage,
                    outside_winning_line=len(agents)-len(lineage), calls=len(events),
                    retries=sum(e["attempt"] > 1 for e in events), credits_used=len(events),
                    known_usd=sum(costs) if costs else None, usd_coverage=len(costs),
                    images_generated=0, evidence_bytes=sum(e["evidence_bytes"] for e in events))
    dump(out / "manifest.json", manifest)
    run["manifest_sha256"] = pin(out / "manifest.json")


def execute(args, agents, run):
    directory = args.output.resolve()
    if directory.is_relative_to(REPO):
        raise ValueError("place private productions outside the checkout")
    directory.mkdir(mode=0o700)
    run.update(id=uuid4().hex, status="running", started=time.time())
    dump(directory / "run.json", run)
    try:
        with meter.Meter(directory) as resources:
            until = time.monotonic() + args.deadline
            binary = shutil.which(args.itl)
            if not binary:
                raise ValueError("supply an itl binary")
            run["versions"] = {cli: subprocess.check_output([cli, "--version"], text=True, timeout=10,
                                                           cwd=directory).strip() for cli in sorted({a.cli for a in agents})}
            run["sources"] = {name: pin(HERE / name) for name in
                              ("press.py", "art.py", "production.py", "providers.py", "packet.py", "replay.py",
                               "viewer.html", "meter.py", "issue.py")}
            run["sources"]["itl"] = pin(Path(binary))
            card, evidence = prepare(args.kit, directory, run)
            dump(directory / "contract.json", {**run, "roster": [vars(a) for a in agents]})
            studio = production.Studio(directory, run, card, evidence, resources, until)
            freeze(directory, run, studio, agents, *studio.publish(agents))
            if time.monotonic() > until:
                raise RuntimeError("production deadline exceeded")
            dump(directory / "run.json", run)
            replay.build(directory, binary)
            run["status"] = "complete"
    except BaseException as error:
        run.update(status="failed", failure=type(error).__name__)
        raise
    finally:
        dump(directory / "run.json", run)
        if (directory / "resources.json").exists():
            (directory / "report.md").write_text(meter.report([directory]))
    print(directory / "viewer.html")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "run"])
    parser.add_argument("--kit", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--itl", default="itl")
    parser.add_argument("--vehicle", choices=art.VEHICLES, default="bicycle")
    parser.add_argument("--profile", choices=PROFILES, default="mixed")
    parser.add_argument("--workflow", choices=("solo", "portfolio", "swarm"), default="swarm")
    parser.add_argument("--size", type=int, choices=production.SIZES, default=10)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--deadline", type=int, default=300)
    parser.add_argument("--credits", type=int, help="maximum CLI invocations, including retries")
    parser.add_argument("--workshop", type=int, default=0, metavar="ROUNDS",
                        help="swarm peer reviews and at most this many follow-up rounds per team")
    parser.add_argument("--seed", type=int, help="workshop assignment seed, drawn when omitted")
    parser.add_argument("--no-research", dest="research", action="store_false")
    args = parser.parse_args()
    agents = production.roster(args.profile, args.workflow, args.size)
    minimum = max(2, len(agents))
    if args.workshop < 0 or (args.workshop and args.workflow != "swarm") or (args.seed is not None and not args.workshop):
        parser.error("workshop needs a swarm, positive round count and optional seed")
    if args.workshop:
        _, _, chairs, artists = production.SIZES[args.size]
        minimum += 2 * artists + 2 * args.workshop * chairs
    credits = args.credits if args.credits is not None else minimum + max(2, minimum // 10)
    if not 1 <= args.workers <= 64 or min(args.start, args.deadline) <= 0 or credits < minimum:
        parser.error(f"need 1–64 workers, positive start and deadline, at least {minimum} credits")
    run = dict(profile=args.profile, workflow=args.workflow, agents=len(agents), workers=args.workers,
               vehicle=args.vehicle, start=args.start, credits=credits, deadline=args.deadline,
               research=args.research, effort="low", models=Counter(a.model for a in agents),
               roles=Counter(a.role for a in agents))
    if args.workshop:
        run.update(workshop=args.workshop, seed=args.seed if args.seed is not None else secrets.randbits(52))
    print(json.dumps(run), flush=True)
    if args.action == "run":
        if not args.kit or not args.output:
            parser.error("run requires --kit and --output")
        try:
            execute(args, agents, run)
        except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as error:
            parser.error(str(error))


if __name__ == "__main__":
    main()
