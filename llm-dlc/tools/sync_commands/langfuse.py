"""The `sync.py langfuse` command."""
from __future__ import annotations


def run(sync, args: list[str]) -> int:
    """Send these sessions' finished turns to Langfuse by hand, redacted as the Stop hook does them:
    for sessions whose hook ran while Langfuse was down or failed (langfuse_send). Commit and sync never contact
    Langfuse. The first failure stops it, and only sent turns are recorded, so a rerun resumes.
    --pending lists the sessions that may have turns to send; --all sends for all of them."""
    if args == ["--pending"]:
        for sid in sync.langfuse_todo():
            print(sid)
        return 0
    if args == ["--all"]:
        args = sync.langfuse_todo()
    args = list(dict.fromkeys(args))  # a session named twice is sent once
    for i, arg in enumerate(args):
        sid, _, flag = arg.partition(":")
        try:
            sync.langfuse_send(sid, True if flag == "live" else None)
        except OSError as e:
            sync.log(f"langfuse export deferred for {sid}: {e}")
            sync.log("to send the sessions not sent yet: python3 llm-dlc/tools/sync.py langfuse " + " ".join(args[i:]))
            return 1
        except Exception:
            sync.log(sync.traceback.format_exc())
    return 0
