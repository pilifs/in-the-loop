"""An explicit, offline review. No journal discovery, workspace move, campaign execution or write."""
import argparse
import json
from pathlib import Path
import sys

from factory.rules.pair_dispatch import decode
from .audit import ABSENT, BAD, ERRORS, GOOD, KEPT, earlier, run


def main(argv=None):
    p = argparse.ArgumentParser(description="Compare LAB's reported facts with separately pinned disposable sources.")
    p.add_argument("--claim", type=Path, help="LAB report or retained trace. Defaults to the selected trace.")
    source = p.add_mutually_exclusive_group()
    source.add_argument("--kept", choices=sorted(KEPT), help="Compare an earlier pinned recording and its original extracted claims.")
    source.add_argument("--archive", type=Path, help="Offline capture to verify against the independent pin.")
    p.add_argument("--pin", help="Expected SHA-256 of the canonical archive, from independent custody.")
    p.add_argument("--code", type=Path, help="Disposable copy of the reviewed code repository under TMPDIR.")
    p.add_argument("--repository", type=Path, help="Disposable copy of the run repository under TMPDIR.")
    p.add_argument("--full", action="store_true", help="Include fact outcomes in report order, without private content.")
    args = p.parse_args(argv)
    if not (args.claim or args.kept or args.archive) or bool(args.archive) != bool(args.pin):
        p.error("choose --kept NAME, --archive FILE --pin SHA, or --claim FILE alone for an unverified claim")
    try:
        if args.kept:
            archive, items = earlier(args.kept)
            pin, claim = KEPT[args.kept], dict(archive, facts=items)
        else:
            archive, pin = decode(args.archive.read_bytes()) if args.archive else {}, args.pin
            claim = archive.get("record", archive)
        if args.claim:
            claim = decode(args.claim.read_bytes())
        result = run(claim, archive, pin, full=args.full, code=args.code, repository=args.repository)
    except (OSError, *ERRORS):
        result = dict(schema="factory.campaign-evidence/v1", judge=dict(verdict="unavailable"),
                      independent=ABSENT, gaps=["unreadable-input"])
    print(json.dumps(result, sort_keys=True))
    return {GOOD: 0, ABSENT: 3, BAD: 1}[result["independent"]]


if __name__ == "__main__":
    sys.exit(main())
