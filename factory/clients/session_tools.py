"""Factory's normalized Codex cut and the original import route for Core's two native readers."""
from __future__ import annotations

from collections.abc import Iterable

from core.engine.python.itl_session_types import Observation, Snapshot, native_handle, session_handle
from core.engine.python.itl_sessions import claude, codex

__all__ = ["claude", "codex", "codex_cut"]


def codex_cut(session_id: str, rows: Iterable[dict]) -> Snapshot:
    """Read only named effects preserved by codex_rollout.claude_view in a sealed redacted cut.

    This format has already lost fork markers, the numeric exit and the original command status.
    A false is_error alone cannot distinguish success from a missing exit.
    """
    session = session_handle("codex", session_id)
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
            call = native_handle("call", session, ident)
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
