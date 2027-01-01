"""Read Claude Code tool blocks from supplied root records."""
from __future__ import annotations

from collections.abc import Iterable

if __package__:
    from .itl_session_types import Observation, Snapshot, native_handle, session_handle
else:
    from itl_session_types import Observation, Snapshot, native_handle, session_handle


VERSION = "claude-tools/v2"

# The categories used in the hook projection (core/engine/cli/src/events/claude.rs).
_CLAUDE = {
    "Bash": "command_execution", "Read": "file_read", "Grep": "file_search", "Glob": "file_search",
    "Edit": "file_change", "Write": "file_change", "MultiEdit": "file_change", "NotebookEdit": "file_change",
    "Agent": "agent_call", "Task": "agent_call", "WebSearch": "web_search", "WebFetch": "web_fetch",
    "ToolSearch": "tool_search",
}

# Metadata seen by trace_cut.py. This is a tool projection, so loss and lineage hints still matter.
_CLAUDE_METADATA = (
    "progress", "system", "ai-title", "queue-operation", "file-history-snapshot", "file-history-delta",
    "last-prompt", "summary", "custom-title", "attachment", "continued-in", "cost-state", "api-request",
    "api-request-blob", "api-request-route", "api-request-shape", "atis-latch", "mode", "permission-mode",
    "session-owner", "tools-used", "data-flow-records",
)


def _category(block):
    name, given = block.get("name"), block.get("input", {})
    if not isinstance(name, str) or not name or not isinstance(given, dict):
        return None
    if name in ("Bash", "Task", "Agent") and given.get("run_in_background") is True:
        return "background_dispatch"
    if name.startswith("mcp__"):
        return "mcp_tool_call"
    return _CLAUDE.get(name, "tool")


def _claude_result(block, interrupted, number, gaps):
    error = block.get("is_error")
    if ("is_error" in block and type(error) is not bool) or type(interrupted) is not bool:
        gaps.append((number, "invalid-result"))
        return None
    if interrupted:
        return "cancelled"
    return "failed" if error is True else "completed" if error is False else None


def claude(session_id: str, rows: Iterable[dict]) -> Snapshot:
    """Named tool blocks in one Claude Code transcript. A result can follow other calls."""
    return decode(session_id, rows)[0]


def decode(session_id, rows, previous=None, *, copied=0, parent=None, agent=None):
    """Extend a verified prefix. A later tool block can resolve an earlier start hint."""
    session = session_handle("claude", session_id)
    before = previous.snapshot if previous else Snapshot("claude", session, 0, (), ())
    hints = list(previous._hints) if previous else []
    pending = {row for row, _ in hints}
    gaps = [(n, gap) for n, gap in before.gaps if n not in pending or gap != "unmodeled-call"]
    seen, number = list(before.observations), before.rows
    for number, row in enumerate(rows, before.rows + 1):
        if number <= copied:
            continue
        if not isinstance(row, dict):
            gaps.append((number, "uncertain-history" if parent and number == copied + 1 else "invalid-record"))
            continue
        role, msg = row.get("type"), row.get("message")
        if parent is not None and number == copied + 1:
            if (role != "derived-from" or row.get("sessionId") != session_id
                    or (row.get("isSidechain") is not None and row.get("isSidechain") is not False)
                    or row.get("agentId") is not None
                    or row.get("parent_tool_use_id") is not None
                    or native_handle("session", "claude", row.get("parentSessionId")) != parent):
                gaps.append((number, "uncertain-history"))
            continue
        if agent is not None:
            if (row.get("isSidechain") is not True or row.get("sessionId") != session_id
                    or native_handle("agent", session, row.get("agentId")) != agent
                    or row.get("parent_tool_use_id") is not None):
                gaps.append((number, "uncertain-history"))
                continue
            row = dict(row, isSidechain=False, agentId=None)
        if role in _CLAUDE_METADATA or role in ("call-started", "derived-from", "fork-context-ref"):
            if row.get("sessionId") not in (None, session_id):
                gaps.append((number, "different-session"))
            elif role == "call-started":
                hints.append((number, native_handle("call", session, row.get("toolUseId"))))
            elif role in ("derived-from", "fork-context-ref"):
                gaps.append((number, "uncertain-history"))
            continue
        if role not in ("assistant", "user"):
            gaps.append((number, "unknown-record"))
            continue
        if row.get("sessionId") != session_id:
            gaps.append((number, "different-session"))
            continue
        if ((row.get("isSidechain") is not None and row.get("isSidechain") is not False)
                or row.get("agentId") is not None or row.get("parent_tool_use_id") is not None):
            gaps.append((number, "uncertain-history"))
            continue
        if not isinstance(msg, dict) or msg.get("role", role) != role:
            gaps.append((number, "invalid-record"))
            continue
        content = msg.get("content")
        if isinstance(content, str):
            continue
        if not isinstance(content, list):
            gaps.append((number, "invalid-record"))
            continue
        turn = native_handle("turn", session, row.get("promptId"))
        # Only a single result can inherit a row-level interruption. A batch gives no such binding.
        result = row.get("toolUseResult")
        interrupted = result.get("interrupted", False) if isinstance(result, dict) else False
        if interrupted is not False and sum(isinstance(b, dict) and b.get("type") == "tool_result" for b in content) != 1:
            interrupted = None
        for index, block in enumerate(content, 1):
            if not isinstance(block, dict):
                gaps.append((number, "invalid-record"))
                continue
            kind = block.get("type")
            if kind in ("text", "thinking", "redacted_thinking", "image", "document"):
                continue
            opening = kind == "tool_use" and role == "assistant"
            if not opening and not (kind == "tool_result" and role == "user"):
                gaps.append((number, "unknown-record"))
                continue
            call = native_handle("call", session, block.get("id" if opening else "tool_use_id"))
            if not call:
                gaps.append((number, "missing-id"))
            elif opening:
                tool = _category(block)
                if tool:
                    seen.append(Observation(number, call, "start", tool, turn=turn, block=index,
                                            response=native_handle("response", session, msg.get("id"))))
                else:
                    gaps.append((number, "invalid-record"))
            else:
                status = _claude_result(block, interrupted, number, gaps)
                seen.append(Observation(number, call, "finish", status=status, turn=turn, block=index))
    if hints:
        starts = {o.call for o in seen if o.phase == "start"}
        hints = [(row, call) for row, call in hints if call not in starts]
        gaps.extend((row, "unmodeled-call") for row, _ in hints)
        gaps.sort(key=lambda gap: gap[0])
    return Snapshot("claude", session, number, tuple(seen), tuple(gaps)), tuple(hints)
