"""The `sync.py regenerate` command."""
from __future__ import annotations

from sync_interfaces import Services

import sys


def run(services: Services, args: list[str]) -> int:
    if args:
        print("usage: sync.py regenerate", file=sys.stderr)
        return 2
    return services.traces.regenerate_projections()
