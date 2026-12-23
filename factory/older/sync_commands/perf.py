"""The `sync.py perf` command."""
from __future__ import annotations

from sync_interfaces import Services

import json


def run(services: Services, args: list[str]) -> int:
    n = int(args[0]) if args and args[0].isdigit() else 5
    command = next((a for a in args if not a.isdigit()), None)
    try:
        records = [json.loads(line) for line in services.state.PERF_LOG.read_text().splitlines() if line.strip()]
    except (OSError, ValueError):
        records = []
    records = [r for r in records if command in (None, r["command"])][-n:]
    print("\n\n".join(services.state.format_perf(r) for r in records) or "no measurements yet")
    return 0
