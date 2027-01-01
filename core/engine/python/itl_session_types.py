"""Shared tool metadata for private session readers. No input content or native identifiers."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from itertools import pairwise
import re

TOOLS = ("command_execution", "file_read", "file_change", "file_search", "web_search", "web_fetch",
         "agent_call", "tool_search", "background_dispatch", "mcp_tool_call", "manage_task", "tool")
OUTCOMES = ("completed", "failed", "cancelled", None)
NATIVE_GAPS = ("invalid-record", "unknown-record", "missing-id", "different-session",
               "uncertain-history", "invalid-result", "unmodeled-call")


def is_handle(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{32}", value) is not None


def command_outcome(code: int, status: str | None) -> str:
    """A nonzero exit is compatible with explicit cancellation. It cannot establish cancellation alone."""
    if code == 0:
        return "completed"
    return "cancelled" if status == "cancelled" else "failed"


@dataclass(frozen=True)
class Observation:
    """One named tool start, result or completed effect. Positions start at one within the supplied snapshot."""
    row: int
    call: str                     # the handle used for this operation in the hook keys
    phase: str                    # an effect can be known without seeing the outer model call
    tool: str | None = None
    status: str | None = None
    exit: int | None = None
    block: int | None = None
    turn: str | None = None
    response: str | None = None

    def __post_init__(self):
        if type(self.row) is not int or self.row < 1 or (
                self.block is not None and (type(self.block) is not int or self.block < 1)):
            raise ValueError("invalid native position")
        if not is_handle(self.call) or any(not is_handle(v) for v in (self.turn, self.response) if v is not None):
            raise ValueError("invalid native handle")
        if self.phase not in ("start", "finish", "effect") or (
                self.tool not in TOOLS and not (self.phase == "finish" and self.tool is None)):
            raise ValueError("invalid native operation")
        if self.status not in OUTCOMES or self.phase == "start" and self.status is not None:
            raise ValueError("invalid native outcome")
        if self.exit is not None and (type(self.exit) is not int or not -(1 << 63) <= self.exit < 1 << 63
                                      or self.tool != "command_execution" or self.phase == "start"
                                      or self.status not in (None, command_outcome(self.exit, self.status))):
            raise ValueError("invalid command exit")


@dataclass(frozen=True)
class Snapshot:
    """One input, in record order. Unknown rows remain locatable without copying their contents."""
    client: str
    session: str
    rows: int
    observations: tuple[Observation, ...]
    gaps: tuple[tuple[int, str], ...]

    def __post_init__(self):
        if (not isinstance(self.client, str) or not re.fullmatch("[a-z][a-z0-9-]{0,31}", self.client)
                or not is_handle(self.session) or type(self.rows) is not int or self.rows < 0
                or type(self.observations) is not tuple or type(self.gaps) is not tuple
                or any(type(item) is not Observation or item.row > self.rows for item in self.observations)
                or any((a.row, a.block or 0) > (b.row, b.block or 0) for a, b in pairwise(self.observations))
                or any(type(gap) is not tuple or len(gap) != 2 or type(gap[0]) is not int
                       or not 1 <= gap[0] <= self.rows or gap[1] not in NATIVE_GAPS for gap in self.gaps)):
            raise ValueError("invalid native tool snapshot")


def native_handle(*parts):
    if any(not isinstance(part, str) or not part or "\0" in part for part in parts):
        return None
    try:
        return sha256("\0".join(("itl-hook/v1", *parts)).encode()).hexdigest()[:32]
    except UnicodeError:
        return None


def session_handle(client, name):
    handle = native_handle("session", client, name)
    if not handle:
        raise ValueError("expected a native session ID")
    return handle
