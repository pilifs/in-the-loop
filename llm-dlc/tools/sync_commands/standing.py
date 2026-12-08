"""The `sync.py standing` command."""
from __future__ import annotations

from sync_interfaces import Services

from datetime import datetime
from datetime import timezone
import os

import sys
import re
import json


def run(services: Services, args: list[str]) -> int:
    entries = services.traces.standing_sessions()
    if args[:1] == ["--end"] and len(args) == 2:
        sid = args[1]
        if entries.pop(sid, None) is None:
            print(f"{sid} is not a standing session", file=sys.stderr)
            return 1
    elif len(args) >= 2 and not args[0].startswith("-"):
        sid, role = args[0], " ".join(args[1:]).strip()
        if not re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", sid):
            print(f"not a session id: {sid}", file=sys.stderr)
            return 2
        was = entries.get(sid) or {}
        entries[sid] = {"role": role, "since": was.get("since") or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                        "recordedBy": os.environ.get("CLAUDE_CODE_SESSION_ID") or os.environ.get("CODEX_THREAD_ID")
                        or os.environ.get("ANTIGRAVITY_CONVERSATION_ID") or "a person, at their terminal"}
    elif args:
        print("usage: sync.py standing [SESSION ROLE... | --end SESSION]", file=sys.stderr)
        return 2
    if args:
        services.state.write_if_changed(services.state.STANDING, json.dumps({"schema": "standing-sessions/v1", "sessions": dict(sorted(entries.items()))},
                                              indent=2, ensure_ascii=False) + "\n")
        services.traces.write_index()
    for sid, e in sorted(entries.items(), key=lambda kv: kv[1]["since"]):
        print(f"{sid}  {e['role']}  (since {e['since']})")
    if not entries:
        print("no standing sessions")
    return 0
