"""Read tool metadata from supplied root conversation records. No file discovery or live capture.

See session-restructure.md for the exact subset. The only matching IDs that leave these readers
are private handles in the namespace of engine/cli/src/events/hooks.rs.
"""
from __future__ import annotations

from collections.abc import Iterable
from hashlib import sha256

from engine.python.itl_sessions import Observation, Snapshot


def _handle(*parts):
    if any(not isinstance(part, str) or not part or "\0" in part for part in parts):
        return None
    try:
        return sha256("\0".join(("itl-hook/v1", *parts)).encode()).hexdigest()[:32]
    except UnicodeError:
        return None


def _session(client, name):
    handle = _handle("session", client, name)
    if not handle:
        raise ValueError("expected a native session ID")
    return handle


# The categories used in the hook projection (engine/cli/src/events/claude.rs).
_CLAUDE = {
    "Bash": "command_execution", "Read": "file_read", "Grep": "file_search", "Glob": "file_search",
    "Edit": "file_change", "Write": "file_change", "MultiEdit": "file_change", "NotebookEdit": "file_change",
    "Agent": "agent_call", "Task": "agent_call", "WebSearch": "web_search", "WebFetch": "web_fetch",
    "ToolSearch": "tool_search",
}


def _category(block):
    name, given = block.get("name"), block.get("input", {})
    if not isinstance(name, str) or not name or not isinstance(given, dict):
        return None
    if name in ("Bash", "Task", "Agent") and given.get("run_in_background") is True:
        return "background_dispatch"
    if name.startswith("mcp__"):
        return "mcp_tool_call"
    return _CLAUDE.get(name, "tool")


def claude(session_id: str, rows: Iterable[dict]) -> Snapshot:
    """Named tool blocks in one Claude Code transcript. A result can follow other calls."""
    session = _session("claude", session_id)
    seen, gaps = [], []
    number = 0
    for number, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            gaps.append((number, "invalid-record"))
            continue
        role, msg = row.get("type"), row.get("message")
        if role in ("progress", "system", "ai-title"):
            if row.get("sessionId") not in (None, session_id):
                gaps.append((number, "different-session"))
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
        turn = _handle("turn", session, row.get("promptId"))
        for index, block in enumerate(content, 1):
            if not isinstance(block, dict):
                gaps.append((number, "invalid-record"))
                continue
            kind = block.get("type")
            if kind in ("text", "thinking", "redacted_thinking", "image"):
                continue
            opening = kind == "tool_use" and role == "assistant"
            if not opening and not (kind == "tool_result" and role == "user"):
                gaps.append((number, "unknown-record"))
                continue
            call = _handle("call", session, block.get("id" if opening else "tool_use_id"))
            if not call:
                gaps.append((number, "missing-id"))
            elif opening:
                tool = _category(block)
                if tool:
                    seen.append(Observation(number, call, "start", tool, turn=turn, block=index,
                                            response=_handle("response", session, msg.get("id"))))
                else:
                    gaps.append((number, "invalid-record"))
            else:
                error = block.get("is_error")
                status = "failed" if error is True else "completed" if error is False else None
                if "is_error" in block and status is None:
                    gaps.append((number, "invalid-result"))
                seen.append(Observation(number, call, "finish", status=status, turn=turn, block=index))
    return Snapshot("claude", session, number, tuple(seen), tuple(gaps))


def _result(item, command, number, gaps):
    """Preserve a valid command exit even if the accompanying status is unusable."""
    status = item.get("status")
    code = item.get("exit_code") if command else None
    if code is not None and (type(code) is not int or not -(1 << 63) <= code < 1 << 63):
        gaps.append((number, "invalid-result"))
        return None, None
    if code is not None:
        outcome = "completed" if code == 0 else "failed"
        if status is not None and status != outcome:
            gaps.append((number, "invalid-result"))
            return None, code
        return outcome, code
    if status not in (None, "completed", "failed", "cancelled"):
        gaps.append((number, "invalid-result"))
        return None, None
    # A shell command can end without giving its exit status.
    return (None if command and status == "completed" else status), None


def codex(session_id: str, rows: Iterable[dict]) -> Snapshot:
    """Completed commands and patches in a root Codex rollout. An outer exec can have several effects."""
    session = _session("codex", session_id)
    seen, gaps = [], []
    number = 0
    for number, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            gaps.append((number, "uncertain-history" if number == 1 else "invalid-record"))
            continue
        payload, kind = row.get("payload"), row.get("type")
        if "subagent_history_start_ordinal" in row or row.get("forked_from_id") is not None:
            gaps.append((number, "uncertain-history"))
            continue
        if not isinstance(payload, dict):
            gaps.append((number, "uncertain-history" if number == 1 or kind == "session_meta" else "invalid-record"))
            continue
        # This reader cannot establish which records predate the fork. This applies to the whole
        # snapshot even when the evidence of inherited history comes after a completed command.
        source = payload.get("source")
        if ("subagent_history_start_ordinal" in payload or payload.get("forked_from_id") is not None
                or payload.get("parent_thread_id") is not None
                or source == "subagent" or isinstance(source, dict) and "subagent" in source
                or payload.get("session_id") not in (None, session_id)):
            gaps.append((number, "uncertain-history"))
            continue
        if number == 1 or kind == "session_meta":
            if (number != 1 or kind != "session_meta" or payload.get("id") != session_id
                    or payload.get("thread_id", session_id) != session_id):
                gaps.append((number, "different-session"))
            continue
        if payload.get("thread_id", session_id) != session_id:
            gaps.append((number, "different-session"))
            continue
        if kind in ("turn_context", "token_usage_record", "compacted", "response_item"):
            continue
        if kind != "event_msg":
            gaps.append((number, "unknown-record"))
            continue
        if payload.get("type") in ("task_started", "task_complete", "turn_aborted", "token_count"):
            continue
        if payload.get("type") != "item_completed":
            gaps.append((number, "unknown-record"))
            continue
        item = payload.get("item")
        if not isinstance(item, dict):
            gaps.append((number, "invalid-record"))
            continue
        if item.get("type") in ("UserMessage", "AgentMessage", "Reasoning"):
            continue
        if item.get("type") not in ("CommandExecution", "FileChange"):
            gaps.append((number, "unknown-record"))
            continue
        call = _handle("call", session, item.get("id"))
        if not call:
            gaps.append((number, "missing-id"))
            continue
        command = item["type"] == "CommandExecution"
        status, code = _result(item, command, number, gaps)
        seen.append(Observation(number, call, "effect", "command_execution" if command else "file_change",
                                status, code, turn=_handle("turn", session, payload.get("turn_id"))))
    # Never attribute an inherited prefix to the child. Ordinal semantics need their own evidence first.
    if any(why in ("different-session", "uncertain-history") for _, why in gaps):
        seen.clear()
    return Snapshot("codex", session, number, tuple(seen), tuple(gaps))
