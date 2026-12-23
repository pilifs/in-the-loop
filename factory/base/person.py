"""Who runs this command: a person at a terminal, or an agent's session. What only a person may do asks here and nowhere else."""
from __future__ import annotations

import os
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
