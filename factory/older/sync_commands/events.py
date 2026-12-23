"""The `sync.py events` command."""
from __future__ import annotations

from sync_interfaces import Services

from pathlib import Path
import hashlib
import metrics
import re

import sys
import json


def run(services: Services, args: list[str]) -> int:
    to = None
    if "--to" in args:
        at = args.index("--to")
        to, args = (args[at + 1] if at + 1 < len(args) else None), args[:at] + args[at + 2:]
        if to is None:
            args = []
    if len(args) != 1 or not re.fullmatch(r"[A-Za-z0-9_-]+", args[0]):
        print("usage: sync.py events SESSION [--to FILE]", file=sys.stderr)
        return 2
    sid = args[0]
    m = services.traces.load_manifest(sid)
    if not m or not (m.get("log") or {}).get("sha256"):
        print(f"no manifest with a log for session {sid} in this checkout", file=sys.stderr)
        return 1

    try:
        data, _ = services.traces.trace_reader(bound=services).read(sid, m["log"]["sha256"], m["logs"], "events")
        doc = services.traces.whole_metrics(sid, m, services.traces.log_entries(data), services.state.Redactor())
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    text = metrics.events(doc)
    digest = hashlib.sha256(text.encode()).hexdigest()
    named = (json.loads(services.traces.metrics_path(sid).read_text()).get("events") or {}) if services.traces.metrics_path(sid).exists() else {}
    print(f"{sid}: {len(doc['calls']):,} model calls, {len(doc['tools']):,} tool calls, {len(text.encode()):,} bytes, sha256:{digest}")
    if not named:
        print("  metrics.json here names no such text (it still holds the tables, or the session has no file yet)")
    elif named.get("sha256") == digest:
        print("  the text metrics.json names")
    else:
        print(f"  NOT the text metrics.json names (sha256:{named.get('sha256')}): the file was rendered from another log "
              f"of the session, or under another price list or metrics.py; python3 llm-dlc/tools/sync.py sync {sid} renders it again")
    if to:
        Path(to).write_text(text)
        print(f"  written to {to}")
    return 0 if not named or named.get("sha256") == digest else 1
