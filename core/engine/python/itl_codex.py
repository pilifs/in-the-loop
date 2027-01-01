"""Read Codex rollout command and patch effects from supplied root records."""
from __future__ import annotations

from collections.abc import Iterable

if __package__:
    from .itl_session_types import Observation, Snapshot, native_handle, session_handle, command_outcome
else:
    from itl_session_types import Observation, Snapshot, native_handle, session_handle, command_outcome


VERSION = "codex-tools/v2"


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
    return decode(session_id, rows)[0]


def decode(session_id, rows, previous=None, *, copied=0, parent=None, helper=False):
    """Extend a verified prefix. A late lineage marker can disqualify the entire prefix."""
    session = session_handle("codex", session_id)
    before = previous.snapshot if previous else Snapshot("codex", session, 0, (), ())
    seen, gaps, number = list(before.observations), list(before.gaps), before.rows
    for number, row in enumerate(rows, before.rows + 1):
        if number <= copied:
            continue
        first = number == copied + 1
        if not isinstance(row, dict):
            gaps.append((number, "uncertain-history" if first else "invalid-record"))
            continue
        payload, kind = row.get("payload"), row.get("type")
        if _inherited(row, session_id):
            gaps.append((number, "uncertain-history"))
            continue
        if row.get("thread_id", session_id) != session_id:
            gaps.append((number, "different-session"))
            continue
        if not isinstance(payload, dict):
            gaps.append((number, "uncertain-history" if first or kind == "session_meta" else "invalid-record"))
            continue
        # This reader cannot establish which records predate the fork. This applies to the whole
        # snapshot even when the evidence of inherited history comes after a completed command.
        if first and parent is not None:
            field = "parent_thread_id" if helper else "forked_from_id"
            if (kind != "session_meta" or native_handle("session", "codex", payload.get(field)) != parent
                    or helper and payload.get("source") != "subagent"):
                gaps.append((number, "uncertain-history"))
                continue
            # Consume just the evidence we verified. Another marker, including an
            # ordinal of unknown meaning, must still disqualify the whole stream.
            payload = payload.copy()
            del payload[field]
            if helper:
                del payload["source"]
        if _inherited(payload, session_id):
            gaps.append((number, "uncertain-history"))
            continue
        if first or kind == "session_meta":
            if (not first or kind != "session_meta" or payload.get("id") != session_id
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
        call = native_handle("call", session, item.get("id"))
        if not call:
            gaps.append((number, "missing-id"))
            continue
        command = item["type"] == "CommandExecution"
        status, code = _result(item, command, number, gaps)
        seen.append(Observation(number, call, "effect", "command_execution" if command else "file_change",
                                status, code, turn=native_handle("turn", session, payload.get("turn_id"))))
    # Never attribute an inherited prefix to the child. Ordinal semantics need their own evidence first.
    if any(why in ("different-session", "uncertain-history") for _, why in gaps):
        seen.clear()
    return Snapshot("codex", session, number, tuple(seen), tuple(gaps)), ()
