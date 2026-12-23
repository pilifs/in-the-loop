"""Who runs this command: a person at a terminal, or an agent's session. What only a person may do asks here and nowhere else."""
from __future__ import annotations

import os
from pathlib import Path
import sys

# Each client marks the commands it runs. The mark decides, because Codex and Antigravity may give a command a terminal.
MARKS = (("CLAUDECODE", "claude"), ("CLAUDE_CODE_SESSION_ID", "claude"), ("CODEX_THREAD_ID", "codex"), ("CODEX_SESSION_ID", "codex"),
         ("ANTIGRAVITY_AGENT", "agy"), ("ANTIGRAVITY_CONVERSATION_ID", "agy"))
SESSIONS = (("CLAUDE_CODE_SESSION_ID", "Claude Code session"), ("CODEX_THREAD_ID", "Codex thread"), ("ANTIGRAVITY_CONVERSATION_ID", "Agy conversation"))


def client() -> str | None:
    """The client whose session runs this command, or None outside any."""
    return next((name for mark, name in MARKS if os.environ.get(mark)), None)


def in_agent_session() -> bool:
    return client() is not None


def at_terminal() -> bool:
    return sys.stdin.isatty() and sys.stdout.isatty() and not in_agent_session()


def session() -> str:
    """The session that runs this command, by the ID its client gives it: its log is published under that ID."""
    return next((f"{name} {os.environ[mark]}" for mark, name in SESSIONS if os.environ.get(mark)), "a session")


# How each client names its session to the commands it runs. A Codex sub-agent has a thread of its own and counts for the
# session that started it, as in itl's hooks (engine/cli/src/events/hooks).
CLIENTS = {"agy": ["ANTIGRAVITY_CONVERSATION_ID"], "codex": ["CODEX_SESSION_ID", "CODEX_THREAD_ID"], "claude": ["CLAUDE_CODE_SESSION_ID"]}
SERVICE = "ITL_WRITER_SERVICE"  # set by a service for itself and its commands: its name, then the sessions it was started in


def _parents():
    """The names of the processes above this one, nearest first."""
    pid = os.getppid()
    while pid:
        try:
            head, _, rest = Path(f"/proc/{pid}/stat").read_text().rpartition(")")
            name = head.partition("(")[2]
            yield os.path.basename(os.readlink(f"/proc/{pid}/exe")) if name == "exe" else name  # agy's sandbox
            pid = int(rest.split()[1])
        except (OSError, ValueError, IndexError):
            return


def _sessions():
    return ",".join(os.environ.get(name, "") for names in CLIENTS.values() for name in names)


def serve(name):
    """This process and the commands it runs are a service from now on. An agent it starts gets a session of its own."""
    os.environ[SERVICE] = f"{name} {_sessions()}"


def actor():
    """Who asks, and how we know."""
    service, _, started_in = os.environ.get(SERVICE, "").partition(" ")
    if service and started_in == _sessions():
        return {"kind": "service", "id": service, "known": "process"}
    found = {client: said[0] for client, names in CLIENTS.items() if (said := [os.environ[n] for n in names if os.environ.get(n)])}
    if found:
        # An agent that another one started has the variables of both. The nearest one runs this command.
        nearest = next((name for name in _parents() if name in found), None) if len(found) > 1 else None
        client = nearest or next(iter(found))
        return {"kind": "agent", "client": client, "id": found[client], "known": "session"}
    # A service can have closed streams, or none. Only attribution may fall back to unknown.
    try:
        if at_terminal():
            return {"kind": "person", "known": "terminal"}
    except (AttributeError, OSError, ValueError):
        pass
    return {"kind": "unknown"}
