"""The `sync.py langfuse` command."""
from __future__ import annotations

import traceback


def run(args: list[str], *, langfuse_send, langfuse_todo, log) -> int:
    if args == ["--pending"]:
        for sid in langfuse_todo():
            print(sid)
        return 0
    if args == ["--all"]:
        args = langfuse_todo()
    args = list(dict.fromkeys(args))  # a session named twice is sent once
    for i, arg in enumerate(args):
        sid, _, flag = arg.partition(":")
        try:
            langfuse_send(sid, True if flag == "live" else None)
        except OSError as e:
            log(f"langfuse export deferred for {sid}: {e}")
            log("to send the sessions not sent yet: python3 llm-dlc/tools/sync.py langfuse " + " ".join(args[i:]))
            return 1
        except Exception:
            log(traceback.format_exc())
    return 0
