"""The `sync.py events` command."""
from __future__ import annotations

import sys
import json


def run(sync, args: list[str]) -> int:
    """`sync.py events SESSION [--to FILE]`: the row for each model call and each tool call of a session, which its
    metrics.json names by digest and does not hold. Built from the session's current log, its manifest and the
    price list, as the file was: the log is read from this workspace, or from its public URL when it is not stored
    here, and is checked against its name either way. Says whether the text is the one the file names (it is at the
    revision that rendered the file; a later price list or metrics.py can give another). Changes nothing in the
    checkout."""
    to = None
    if "--to" in args:
        at = args.index("--to")
        to, args = (args[at + 1] if at + 1 < len(args) else None), args[:at] + args[at + 2:]
        if to is None:
            args = []
    if len(args) != 1:
        print("usage: sync.py events SESSION [--to FILE]", file=sys.stderr)
        return 2
    sid = args[0]
    m = sync.load_manifest(sid)
    if not m or not (m.get("log") or {}).get("sha256"):
        print(f"no manifest with a log for session {sid} in this checkout", file=sys.stderr)
        return 1

    def log_of(sha: str) -> bytes | None:
        if (data := sync.load_log(sid, sha)) is None:
            url = ((m.get("logs") or {}).get(sha) or {}).get("url")
            if not url:
                print(f"log {sha[:12]} is not stored in this workspace and has no public URL yet "
                      f"(python3 llm-dlc/tools/sync.py adopt-logs takes it from the workspace that stores it)", file=sys.stderr)
                return None
            try:
                data = sync.fetch_log(url)
            except (OSError, EOFError, sync.gzip.BadGzipFile) as e:
                print(f"log {sha[:12]} could not be read from {url}: {e}", file=sys.stderr)
                return None
        if sync.hashlib.sha256(data).hexdigest() != sha:
            print(f"log {sha[:12]} is not the content its name says", file=sys.stderr)
            return None
        return data

    logs = [log_of(m["log"]["sha256"])] + [log_of(s["log"]["sha256"]) for s in m.get("subagents", [])]
    if any(data is None for data in logs):
        return 1
    subagents = [(s["agent"], sync.log_entries(data)) for s, data in zip(m.get("subagents", []), logs[1:])]
    doc = sync.whole_metrics(sid, m, sync.log_entries(logs[0]), sync.Redactor(), subagents)
    text = sync.metrics.events(doc)
    digest = sync.hashlib.sha256(text.encode()).hexdigest()
    named = (json.loads(sync.metrics_path(sid).read_text()).get("events") or {}) if sync.metrics_path(sid).exists() else {}
    print(f"{sid}: {len(doc['calls']):,} model calls, {len(doc['tools']):,} tool calls, {len(text.encode()):,} bytes, sha256:{digest}")
    if not named:
        print("  metrics.json here names no such text (it still holds the tables, or the session has no file yet)")
    elif named.get("sha256") == digest:
        print("  the text metrics.json names")
    else:
        print(f"  NOT the text metrics.json names (sha256:{named.get('sha256')}): the file was rendered from another log "
              f"of the session, or under another price list or metrics.py; python3 llm-dlc/tools/sync.py sync {sid} renders it again")
    if to:
        sync.Path(to).write_text(text)
        print(f"  written to {to}")
    return 0 if not named or named.get("sha256") == digest else 1
