"""The `sync.py langfuse` command."""
from __future__ import annotations

from sync_interfaces import Services

import traceback


def run(services: Services, args: list[str]) -> int:
    if args == ["--pending"]:
        for sid in services.traces.langfuse_todo():
            print(sid)
        return 0
    if args == ["--all"]:
        args = services.traces.langfuse_todo()
    args = list(dict.fromkeys(args))  # a session named twice is sent once
    for i, arg in enumerate(args):
        sid, _, flag = arg.partition(":")
        try:
            services.traces.langfuse_send(sid, True if flag == "live" else None)
        except OSError as e:
            services.state.log(f"langfuse export deferred for {sid}: {e}")
            services.state.log("to send the sessions not sent yet: python3 llm-dlc/tools/sync.py langfuse " + " ".join(args[i:]))
            return 1
        except Exception:
            services.state.log(traceback.format_exc())
    return 0
