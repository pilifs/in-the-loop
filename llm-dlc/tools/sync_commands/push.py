"""The `sync.py push` command."""
from __future__ import annotations

from sync_interfaces import Services

import sys


def run(services: Services, args: list[str]) -> int:
    if work := services.repo.uncommitted_work():
        print("uncommitted work in @; commit it first with `sync.py commit`:\n  " + "\n  ".join(work), file=sys.stderr)
        return 1
    args, skipped = services.operations.without_skip_tests(args)
    if not services.operations.tests_gate(skipped):
        return 1
    with services.state.journaled("publish", stage="sync") as step:
        return services.traces.publish(args, step)
