"""The `sync.py perf` command."""
from __future__ import annotations

import json


def run(sync, args: list[str]) -> int:
    """The last N command records (default 5), or those of one command: `perf [N] [COMMAND]`."""
    n = int(args[0]) if args and args[0].isdigit() else 5
    command = next((a for a in args if not a.isdigit()), None)
    try:
        records = [json.loads(line) for line in sync.PERF_LOG.read_text().splitlines() if line.strip()]
    except (OSError, ValueError):
        records = []
    records = [r for r in records if command in (None, r["command"])][-n:]
    print("\n\n".join(sync.format_perf(r) for r in records) or "no measurements yet")
    return 0
