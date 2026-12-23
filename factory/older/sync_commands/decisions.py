"""The `sync.py decisions` command."""
from __future__ import annotations

from sync_interfaces import Services

import sys


def run(services: Services, args: list[str]) -> int:
    if args and (len(args) != 2 or args[0] != "--at"):
        print("usage: sync.py decisions [--at REV]", file=sys.stderr)
        return 2
    problems = services.decisions.decision_problems(args[1] if args else None)
    for line in problems or ["every decision in the allow list and the reviewed findings is published or recorded as a person's"]:
        print(line)
    return 1 if problems else 0
