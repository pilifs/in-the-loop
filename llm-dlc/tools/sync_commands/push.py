"""The `sync.py push` command."""
from __future__ import annotations

import sys


def run(sync, args: list[str]) -> int:
    """Publish everything and leave the repo clean. Whatever the trace tools have to say goes into
    one last commit, which needs no follow-up: nothing is written after the push."""
    if work := sync.uncommitted_work():
        print("uncommitted work in @; commit it first with `sync.py commit`:\n  " + "\n  ".join(work), file=sys.stderr)
        return 1
    args, skipped = sync.without_skip_tests(args)
    if not sync.tests_gate(skipped):
        return 1
    with sync.journaled("publish", stage="sync") as step:
        return sync.publish(args, step)
