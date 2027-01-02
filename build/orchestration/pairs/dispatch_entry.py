"""One portable dispatcher. A trial has its own journal immediately beside the reader."""
import os
from pathlib import Path
import sys

from factory import run
from factory.services.dispatch_installation import COMMAND
from factory.commands import dispatch  # noqa: F401  Register just the dispatch commands.


def main():
    top = Path(sys.argv[0]).absolute().parent
    if sys.argv[0] == str(COMMAND):
        os.environ.pop("ITL_DISPATCH_TRIAL", None)
    elif top.name.startswith("pair-message-"):
        os.environ["ITL_DISPATCH_TRIAL"] = str(top)
        os.environ["TMPDIR"] = str(top)
    else:
        print("Live dispatch is off.", file=sys.stderr)
        return 1
    if sys.argv[1:2] == ["settings"]:
        from factory.services.dispatch_settings import main as settings
        return settings(sys.argv[2:])
    if sys.argv[1:2] == ["compact"]:
        from factory.services.dispatch_compact import main as compact
        return compact(sys.argv[2:])
    if sys.argv[1:] == ["prompt"]:
        from factory.services.dispatch_prompt import hook
        return hook()
    if len(sys.argv) > 1 and sys.argv[1] in ("open", "close", "approve", "stop", "restart", "cancel", "continue", "lift", "queue"):
        from factory.services.dispatch_approval import operator
        return operator(sys.argv[1:])
    if len(sys.argv) > 1 and sys.argv[1] in ("assign", "queue-status"):
        from factory.services.dispatch_queue import desk_command
        return desk_command(sys.argv[1:])
    if not sys.argv[1:] or sys.argv[1] not in ("ready", "window", "park", "decisions", "resume", "list", "send", "group", "release", "holds", "show", "draft", "withdraw", "overview", "status", "inbox", "wait",
                                               "read", "ack", "relay", "relayed"):
        print("Use settings, compact, ready, window, park, decisions, resume, open, close, list, send, group, release, show, holds, lift, draft, withdraw, overview, approve, wait, relay, relayed, inbox, read, ack, status, cancel, continue, stop or restart. In the enrolled trial use queue, assign or queue-status.", file=sys.stderr)
        return 1
    return run.run(["dispatch", *sys.argv[1:]])
