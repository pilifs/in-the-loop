"""The `sync.py push` command."""
from __future__ import annotations

import sys


def run(args: list[str], *, journaled, publish, tests_gate, uncommitted_work, without_skip_tests) -> int:
    if work := uncommitted_work():
        print("uncommitted work in @; commit it first with `sync.py commit`:\n  " + "\n  ".join(work), file=sys.stderr)
        return 1
    args, skipped = without_skip_tests(args)
    if not tests_gate(skipped):
        return 1
    with journaled("publish", stage="sync") as step:
        return publish(args, step)
