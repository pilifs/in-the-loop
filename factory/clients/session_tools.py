"""Read tool metadata from supplied root conversation records. No file discovery or live capture.

See session-restructure.md for the exact subset. The only matching IDs that leave these readers
are private handles in the namespace of engine/cli/src/events/hooks.rs.
"""
from __future__ import annotations

from collections.abc import Iterable
from hashlib import sha256

from engine.python.itl_sessions import Observation, Snapshot, command_outcome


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
    session = _session("claude", session_id)
    seen, gaps, hints = [], [], []
    number = 0
    for number, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            gaps.append((number, "invalid-record"))
            continue
        role, msg = row.get("type"), row.get("message")
        if role in _CLAUDE_METADATA or role in ("call-started", "derived-from", "fork-context-ref"):
            if row.get("sessionId") not in (None, session_id):
                gaps.append((number, "different-session"))
            elif role == "call-started":
                hints.append((number, _handle("call", session, row.get("toolUseId"))))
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
        turn = _handle("turn", session, row.get("promptId"))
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
                status = _claude_result(block, interrupted, number, gaps)
                seen.append(Observation(number, call, "finish", status=status, turn=turn, block=index))
    if hints:
        starts = {o.call for o in seen if o.phase == "start"}
        gaps.extend((row, "unmodeled-call") for row, call in hints if call not in starts)
        gaps.sort()
    return Snapshot("claude", session, number, tuple(seen), tuple(gaps))


def _result(item, command, number, gaps):
    """Preserve a valid command exit even if the accompanying status is unusable."""
    status = item.get("status")
    code = item.get("exit_code") if command else None
    if code is not None and (type(code) is not int or not -(1 << 63) <= code < 1 << 63):
        gaps.append((number, "invalid-result"))
        return None, None
    if code is not None:
        outcome = command_outcome(code, status)
        if status is not None and status != outcome:
            gaps.append((number, "invalid-result"))
            return None, code
        return outcome, code
    if status not in (None, "completed", "failed", "cancelled"):
        gaps.append((number, "invalid-result"))
        return None, None
    # A shell command can end without giving its exit status.
    return (None if command and status == "completed" else status), None


def _inherited(fields, session_id):
    source = fields.get("source")
    return ("subagent_history_start_ordinal" in fields or fields.get("forked_from_id") is not None
            or fields.get("parent_thread_id") is not None or fields.get("session_id") not in (None, session_id)
            or source == "subagent" or isinstance(source, dict) and "subagent" in source)


def _response_gap(payload):
    kind = payload.get("type")
    # An exec wrapper is accounted for by its individual effects. Never pair other calls by sequence.
    if kind == "custom_tool_call" and payload.get("name") == "exec":
        return None
    if kind in ("custom_tool_call", "function_call", "local_shell_call", "web_search_call", "mcp_tool_call"):
        return "unmodeled-call"
    if kind not in ("message", "reasoning", "function_call_output", "custom_tool_call_output", "local_shell_call_output"):
        return "unknown-record"
    return None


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
        if _inherited(row, session_id):
            gaps.append((number, "uncertain-history"))
            continue
        if row.get("thread_id", session_id) != session_id:
            gaps.append((number, "different-session"))
            continue
        if not isinstance(payload, dict):
            gaps.append((number, "uncertain-history" if number == 1 or kind == "session_meta" else "invalid-record"))
            continue
        # This reader cannot establish which records predate the fork. This applies to the whole
        # snapshot even when the evidence of inherited history comes after a completed command.
        if _inherited(payload, session_id):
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
        if kind == "response_item":
            if why := _response_gap(payload):
                gaps.append((number, why))
            continue
        if kind in ("turn_context", "token_usage_record", "compacted"):
            continue
        if kind != "event_msg":
            gaps.append((number, "unknown-record"))
            continue
        if payload.get("type") in ("task_started", "task_complete", "turn_aborted", "token_count",
                                  "item_started", "user_message", "agent_message", "agent_reasoning", "context_compacted"):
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


def codex_cut(session_id: str, rows: Iterable[dict]) -> Snapshot:
    """Read only named effects preserved by codex_rollout.claude_view in a sealed redacted cut.

    This format has already lost fork markers, the numeric exit and the original command status.
    A false is_error alone cannot distinguish success from a missing exit.
    """
    session = _session("codex", session_id)
    seen, gaps = [], []
    number = 0
    for number, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            gaps.append((number, "invalid-record"))
            continue
        if row.get("type") in ("codex", "system", "user"):
            continue
        if row.get("type") != "assistant":
            gaps.append((number, "unknown-record"))
            continue
        message = row.get("message")
        if not isinstance(message, dict) or not isinstance(message.get("content"), list):
            gaps.append((number, "invalid-record"))
            continue
        for index, block in enumerate(message["content"], 1):
            if not isinstance(block, dict):
                gaps.append((number, "invalid-record"))
                continue
            if block.get("type") == "text":
                continue
            if block.get("type") != "tool_use":
                gaps.append((number, "unknown-record"))
                continue
            if "codexResult" not in block:
                if block.get("name") != "exec":
                    gaps.append((number, "unmodeled-call"))
                continue
            ident = block.get("id")
            call = _handle("call", session, ident)
            if not call or ident.startswith("codex-item-"):  # generated fallback has no hook identity
                gaps.append((number, "missing-id"))
                continue
            result, name = block["codexResult"], block.get("name")
            if name not in ("Bash", "apply_patch") or not isinstance(result, dict):
                gaps.append((number, "invalid-record"))
                continue
            error = result.get("is_error")
            if type(error) is not bool:
                gaps.append((number, "invalid-result"))
            seen.append(Observation(number, call, "effect", "command_execution" if name == "Bash" else "file_change",
                                    status="failed" if error is True else None, block=index))
    return Snapshot("codex", session, number, tuple(seen), tuple(gaps))
