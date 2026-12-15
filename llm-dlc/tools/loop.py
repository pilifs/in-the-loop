#!/usr/bin/env python3
"""Review the factory's time policy on a pinned cohort, without dispatching work."""
import argparse
import json
import re
from pathlib import Path
import subprocess
import sys
import time

from loop_review import digest, encode, engine, files


def parser():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = cli.add_subparsers(dest="command", required=True)
    capture = commands.add_parser("capture", help="import committed specifications and collector receipts")
    capture.add_argument("history", type=Path)
    capture.add_argument("--rev", help="commit or branch (defaults to the committed workspace parent)")
    for command, help_text in (("replay", "check recorded decisions against the live rules"),
                               ("diff", "compare a proposed rule with reproduced decisions"),
                               ("verify", "reproduce a saved review, optionally from Git")):
        p = commands.add_parser(command, help=help_text, allow_abbrev=False)
        if command == "verify":
            p.add_argument("history", type=Path, nargs="?", help="omit to rebuild from the receipt with --against-git")
        else:
            p.add_argument("history", type=Path)
        p.add_argument("--expect", metavar="SHA256", help="require a separately supplied history digest")
        p.add_argument("--json", action="store_true", help="print the full deterministic report")
        p.add_argument("--job", help="print a single job's decision and evidence as JSON")
        p.add_argument("--html", type=Path, help="write a standalone interactive review")
        if command == "verify":
            p.add_argument("receipt", type=Path)
            p.add_argument("--against-git", action="store_true", help="also rebuild the history from the recorded commit")
        else:
            p.add_argument("--save", type=Path, help="write a reproducible review receipt")
        if command == "diff":
            p.add_argument("--from-review", type=Path, help="verify and inherit an earlier proposal")
            p.add_argument("--multiplier", type=float, help="multiple of the duration estimate (default 4)")
            p.add_argument("--floor", type=float, help="minimum default timeout in seconds (default 300)")
            p.add_argument("--warning", type=float, help="warn above this ratio to estimate (default 2)")
            p.add_argument("--keep", action="append", choices=engine.PURPOSES,
                           help="retain baseline rules for this purpose (repeatable)")
            p.add_argument("--keep-job", dest="keepJobs", action="append", metavar="ID",
                           help="retain baseline at this decision (repeatable)")
            p.add_argument("--allow", action="append", choices=(*engine.PURPOSES, "all"),
                           help="declare intended changes by purpose (repeatable, default none)")
            p.add_argument("--check", action="store_true", help="also exit 1 for unexpected differences")
    return cli


def proposal(args, history, sha):
    parent = files.verify(args.from_review, history, sha) if args.from_review else None
    previous = parent["policy"] if parent else engine.DEFAULT
    result = {}
    for k, old in previous.items():
        new = getattr(args, k)
        if k in ("keep", "keepJobs"):
            result[k] = sorted(set(old + (new or [])))
        elif k == "allow":
            result[k] = sorted(set(new)) if new else old
        else:
            result[k] = old if new is None else new
    if result == previous:
        raise ValueError("specify a policy change or a new exception")
    report = engine.review(history, sha, result)
    return engine.fork(report, parent) if parent else report


def describe(report):
    s = report["summary"]
    print(f"History {report['historySha256']} at {report['revision']}")
    print(f"Baseline matched {s['plans']:,} job budgets, {s['warnings']:,} warning decisions and "
          f"{s['journals']:,} step progress journals. {s['linkedBriefs']:,} jobs linked to a brief.")
    print(f"Assessed {s['assessed']:,}/{s['total']:,} jobs · {s['preserved']:,} preserved · {s['intended']:,} intended · "
          f"{s['unexpected']:,} unexpected · {s['unknown']:,} unknown · {s['violations']:,} baseline violations")
    for reason, count in sorted(s["gaps"].items()):
        print(f"  {count:,} {reason}")
    if s["sourceGaps"]:
        print(f"  {s['sourceGaps']} source audit gaps")
    if branch := report.get("fork"):
        print(f"Fork restored {len(branch['restored']):,} decisions to baseline and covered "
              f"{len(branch['coveredCrossings']):,} previous crossings ({branch['coveredPasses']:,} passes). "
              f"{len(branch['introducedCrossings']):,} new crossings.")
    if s["first"]:
        first = next(row for row in report["rows"] if row["id"] == s["first"])
        print(f"First difference in job ID order · {first['id']} ({first['purpose']})")
        if first["open"]:
            print(f"  Stall threshold {first['before']['timeout']:g}s → {first['after']['timeout']:g}s")
        else:
            print(" ", first["reason"])
    if s["firstUnexpected"] and s["firstUnexpected"] != s["first"]:
        print("First unexpected difference ·", s["firstUnexpected"])
    if s["open"]:
        print(f"{s['changedSteps']:,}/{s['steps']:,} recorded step thresholds changed. "
              f"{s['crossings']:,} jobs newly crossed one, including {s['crossingPasses']:,} historical passes.")
        if s["firstCrossing"]:
            print("First crossing ·", s["firstCrossing"])
        print(f"{s['open']:,} changed requests have no supported outcome. "
              f"Original elapsed time totaled {s['historicalSeconds']/3600:,.2f} job hours ({s['missingWall']} unknown).")
        print("Crossing a threshold starts stall checks. Cancellation, retries, cost and queue effects remain unknown.")


def offline(event, args):
    # A regression tripwire for this interpreter. No worker, plugin, shell or model adapter is needed.
    if event.startswith(("subprocess.", "socket.", "os.exec", "os.spawn", "os.posix_spawn", "os.fork", "os.system")):
        raise RuntimeError(f"external action during offline replay: {event}")


def main():
    started = time.perf_counter()
    args = parser().parse_args()
    if args.command == "capture":
        from loop_review import capture
        history = capture.at(args.rev)
        sha = files.save(args.history, history)
        print(f"Captured {len(history['jobs']):,} jobs at {history['revision']} · SHA-256 {sha}")
        return 0
    if args.command == "verify" and args.against_git:
        from loop_review import capture
        revision = json.loads(args.receipt.read_bytes())["revision"]
        if not re.fullmatch("[0-9a-f]{40}", revision):
            raise ValueError("expected an exact source commit")
        history = capture.at(revision)
        sha = digest(encode(history))
        if args.history:
            files.load(args.history, sha)
        if args.expect and args.expect != sha:
            raise ValueError("source history differs from supplied pin")
        print("Rebuilt from the pinned Git tree.", file=sys.stderr)
        sys.addaudithook(offline)
    else:
        if not args.history:
            raise ValueError("supply a history or use --against-git")
        sys.addaudithook(offline)
        history, sha = files.load(args.history, args.expect)
    if args.command == "verify":
        report = files.verify(args.receipt, history, sha)
        print("Review reproduced.", file=sys.stderr)
    else:
        report = proposal(args, history, sha) if args.command == "diff" else engine.review(history, sha, engine.DEFAULT)
    if args.job:
        row = next((r for r in report["rows"] if r["id"] == args.job), None)
        if row is None:
            raise ValueError("job is outside the recorded cohort")
        print(json.dumps(row, indent=2, sort_keys=True))
    elif args.json:
        sys.stdout.buffer.write(encode(report) + b"\n")
    else:
        describe(report)
    if getattr(args, "save", None):
        files.put(args.save, encode(files.receipt(report)) + b"\n")
    if args.html:
        from loop_review import page
        files.put(args.html, page.render(report).encode())
    print(f"Read, verify and render · {(time.perf_counter()-started)*1000:.0f} ms", file=sys.stderr)
    s = report["summary"]
    return int(bool(s["violations"] or (getattr(args, "check", False) and s["unexpected"])))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except subprocess.CalledProcessError:
        sys.exit("loop: could not read the pinned Git tree")
    except (OSError, ValueError, RuntimeError, KeyError, IndexError, AttributeError, TypeError, OverflowError) as exc:
        sys.exit(f"loop: {exc}")
