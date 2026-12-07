"""The `sync.py decisions` command."""
from __future__ import annotations

import sys


def run(sync, args: list[str]) -> int:
    """`sync.py decisions [--at REV]`: the decisions no person is recorded as having taken, in this working copy or
    in a commit. Status 1 when there is one: landing.py's `land` asks it of a workspace's line before merging."""
    if args and (len(args) != 2 or args[0] != "--at"):
        print("usage: sync.py decisions [--at REV]", file=sys.stderr)
        return 2
    problems = sync.decision_problems(args[1] if args else None)
    for line in problems or ["every decision in the allow list and the reviewed findings is published or recorded as a person's"]:
        print(line)
    return 1 if problems else 0
