"""Completed public provider records for a commit cut. Unfinished or private input stays at its source."""
from __future__ import annotations

import json

import agy_transcript
import codex_rollout
from commit_writer import WriterError


def private(value):
    return (value.get("channel") in ("analysis", "summary") or value.get("visibility") == "private"
            or value.get("role") in ("system", "developer") or value.get("isCompactSummary") or value.get("isMeta"))


def visible(value):
    if isinstance(value, list):
        return [item for part in value if (item := visible(part)) is not None]
    if not isinstance(value, dict):
        return value
    if private(value):
        return None
    if value.get("type") in ("thinking", "redacted_thinking", "reasoning", "reasoning_text",
                              "analysis", "summary_text", "compacted") or value.get("isCompactSummary"):
        return None
    return {k: clean for k, v in value.items()
            if k not in {"thinking", "analysis", "reasoning", "encrypted_content", "replacement_history",
                         "signature", "reasoning_content", "systemPrompt", "developer_instructions"}
            and (clean := visible(v)) is not None}


def normalize(records):
    """One slot per input record. Codex output that can still acquire a response ID is deferred."""
    if not records:
        return [], 0
    if codex_rollout.looks_like_rollout(records):
        end, pending = len(records), None
        for i, row in enumerate(records):
            payload = row.get("payload") or {}
            kind = payload.get("type")
            if row.get("type") == "response_item" and kind in codex_rollout.MODEL_ITEMS:
                if (kind != "message" or payload.get("role") == "assistant") and pending is None:
                    pending = i
            if row.get("type") == "token_usage_record" or (row.get("type") == "event_msg" and
                                                           kind in ("task_complete", "turn_aborted")):
                pending = None
        if pending is not None:
            end = pending
        # Filter private channels before removing the provider envelope, which contains the channel.
        safe = []
        for row in records[:end]:
            payload = row.get("payload") or {}
            if private(row) or private(payload) or payload.get("type") == "reasoning":
                safe.append({"type": "private-boundary", "timestamp": row.get("timestamp")})
            else:
                safe.append(row)
        return list(map(visible, codex_rollout.claude_view(safe))), end
    if agy_transcript.looks_like_agy(records):
        if any(row.get("type") not in agy_transcript.AGY_STEP_TYPES for row in records):
            raise WriterError("unreviewed Antigravity record shape requires a private format review")
        safe = [{"type": "PRIVATE_BOUNDARY"} if private(row) else row for row in records]
        return list(map(visible, agy_transcript.claude_view(safe))), len(records)
    known = {"user", "assistant", "system", "progress", "queue-operation", "file-history-snapshot",
             "last-prompt", "ai-title", "summary", "custom-title", "attachment"}
    result = []
    for row in records:
        kind = row.get("type")
        if kind not in known:
            raise WriterError("unreviewed provider record shape requires a private format review")
        if kind in ("user", "assistant") and isinstance(row.get("message"), dict):
            message = row["message"]
            if private(row) or private(message):
                result.append(None)
                continue
            selected = {k: row[k] for k in ("type", "timestamp", "uuid", "sessionId", "parentUuid") if k in row}
            selected["message"] = {k: message[k] for k in ("role", "id", "content", "model", "usage") if k in message}
            result.append(visible(selected) if message.get("role") in ("user", "assistant") else None)
        else:
            result.append({k: row[k] for k in ("type", "timestamp") if k in row})
    return result, len(records)


def complete(raw):
    rows, offsets, end = [], [], 0
    for line in raw.split(b"\n")[:-1]:
        end += len(line) + 1
        if not line.strip():
            continue
        try:
            row = json.loads(line.decode("utf-8"))
        except (UnicodeError, ValueError) as exc:
            raise WriterError("private provider input contains an incomplete or invalid record") from exc
        if not isinstance(row, dict):
            raise WriterError("private provider record has no supported envelope")
        rows.append(row)
        offsets.append(end)
    return rows, offsets


def serialize(record):
    return json.dumps(record, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n"


def snapshot(source, session, stream, redact):
    records, _ = complete(source.read_bytes())
    normalized, _ = normalize(records)
    return b"".join(redact(serialize(row)) for row in normalized if row is not None)
