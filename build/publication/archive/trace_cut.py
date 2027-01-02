"""Completed public provider records for a commit cut. Unfinished or private input stays at its source."""
from __future__ import annotations

import hashlib
import json
import re

import agy_transcript
import codex_rollout
from factory.base.refs import WriterError

ISO_TIMESTAMP_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?(?:Z|[+-]\d{2}:\d{2})$")
TYPE_IDENT_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")

# Reviewed Claude Code internal/wire/telemetry/UI record types that carry no public conversation and drop cleanly.
CLAUDE_DROPPED = frozenset({
    "api-request",
    "api-request-blob",
    "api-request-route",
    "api-request-shape",
    "atis-latch",
    "cost-state",
    "data-flow-incomplete",
    "data-flow-records",
    "derived-from",
    "file-history-delta",
    "fork-context-ref",
    "mode",
    "permission-mode",
    "session-owner",
    "tools-used",
})

CLAUDE_METADATA = frozenset({
    "system",
    "progress",
    "queue-operation",
    "file-history-snapshot",
    "last-prompt",
    "ai-title",
    "summary",
    "custom-title",
    "attachment",
    "call-started",  # its `input` repeats the tool call that the assistant's message holds
    "continued-in",
})


def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def unknown_label(kind) -> str:
    """Safe display name for an unrecognized provider record type: never returns arbitrary text or record bodies."""
    if isinstance(kind, str) and TYPE_IDENT_RE.fullmatch(kind):
        return kind
    return f"<{type(kind).__name__}>"


def _note_unknown(unknown: dict[str, set[str]] | None, provider: str, kind) -> None:
    if unknown is not None:
        unknown.setdefault(provider, set()).add(unknown_label(kind))


def format_unknown_warnings(unknown: dict[str, set[str] | list[str]]) -> list[str]:
    return [
        f"trace_cut: skipped unreviewed {provider} record type(s): {', '.join(sorted(names))} "
        "(update trace_cut.py filter)"
        for provider, names in sorted(unknown.items())
        if names
    ]


def _timestamp(row: dict) -> str | None:
    if "timestamp" not in row or row["timestamp"] is None:
        return None
    ts = row["timestamp"]
    if isinstance(ts, str) and ISO_TIMESTAMP_RE.fullmatch(ts):
        return ts
    raise WriterError("invalid provider metadata timestamp shape")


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


class ReplayRequired(Exception):
    """New input might change the rendering of an earlier record."""


class Cursor:
    """A checkpoint at a provider-safe boundary. Save coordinates, never unredacted provider values.

    Rehydrate context from the already verified source in memory. Record numbers count nonblank
    JSON records, including ones dropped by the public filter. End offsets count every byte.
    """

    def __init__(self, raw, offsets, state=None):
        self.raw, self.offsets = raw, offsets
        self.state = dict(state or {})
        self.start = self.state.get("records", 0)
        self.valid = True
        self._recalled = {}

    def reference(self, i):
        return [self.start + i, self.offsets[i]]

    def read(self, ref):
        _, end = ref
        if end not in self._recalled:
            self._recalled[end] = json.loads(self.raw[self.raw.rfind(b"\n", 0, end - 1) + 1:end])
        return self._recalled[end]

    def checkpoint(self, safe):
        if self.valid and self.start + safe:
            return {**self.state, "records": self.start + safe}
        return None

    def responses(self, records):
        # A repeated ID can change usage on *earlier* assistant rows. An explicit ID in the
        # synthetic namespace can also alias an interrupted turn or a command without a response.
        prior = set(self.state.get("responses", ()))
        fresh = set()
        for row in records:
            if row.get("type") != "token_usage_record":
                continue
            payload = row.get("payload") or {}
            rid = payload.get("response_id")
            if not rid:
                continue
            if not isinstance(rid, str) or rid.startswith("codex-response-"):
                if self.start:
                    raise ReplayRequired
                self.valid = False
                continue
            identity = hashlib.sha256(rid.encode()).hexdigest()
            if identity in prior:
                raise ReplayRequired
            fresh.add(identity)
        self.state["responses"] = sorted(prior | fresh)


def normalize(records, *, unknown: dict[str, set[str]] | None = None, cursor=None):
    """One slot per input record. Codex output that can still acquire a response ID is deferred.
    Unrecognized Claude Code and Antigravity record types drop cleanly (None) and record their sanitized
    type name in UNKNOWN when supplied so callers can warn without exposing record bodies."""
    if not records:
        return [], 0
    provider = cursor.state.get("provider") if cursor else None
    if not provider:
        provider = ("codex" if codex_rollout.looks_like_rollout(records) else
                    "antigravity" if agy_transcript.looks_like_agy(records) else "claude")
        if cursor:
            cursor.state["provider"] = provider
    if provider == "codex":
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
                if cursor and (row.get("type") == "token_usage_record" or
                               (row.get("type") == "event_msg" and payload.get("type") in ("task_complete", "turn_aborted"))):
                    # A dropped completion may have closed a pending response in the outer reader
                    # only. In that case the inner reader can still assign its items a later ID.
                    cursor.valid = False
                safe.append({"type": "private-boundary", "timestamp": row.get("timestamp")})
            else:
                safe.append(row)
        if cursor:
            cursor.responses(safe)
        return list(map(visible, codex_rollout.claude_view(safe, cursor=cursor))), end
    if provider == "antigravity":
        dropped: set[int] = set()
        safe = []
        for i, row in enumerate(records):
            kind = row.get("type")
            if kind not in agy_transcript.AGY_STEP_TYPES:
                dropped.add(i)
                _note_unknown(unknown, "antigravity", kind)
                # Inert placeholder preserves 1-to-1 line alignment without disturbing pending tool calls.
                safe.append({"type": "SYSTEM_MESSAGE", "source": "SYSTEM"})
            elif private(row):
                safe.append({"type": "PRIVATE_BOUNDARY"})
            else:
                safe.append(row)
        viewed = agy_transcript.claude_view(safe, cursor=cursor)
        return [None if i in dropped else visible(item) for i, item in enumerate(viewed)], len(records)
    result = []
    for row in records:
        kind = row.get("type")
        if kind in ("user", "assistant"):
            message = row.get("message")
            if isinstance(message, dict):
                if private(row) or private(message) or message.get("role") not in ("user", "assistant"):
                    result.append(None)
                    continue
                ts = _timestamp(row)
                selected = {"type": kind}
                if ts is not None:
                    selected["timestamp"] = ts
                for field in ("uuid", "sessionId", "version", "requestId", "effort", "perTurnEffort"):
                    if field in row and isinstance(row[field], str):
                        selected[field] = row[field]
                if "parentUuid" in row and (row["parentUuid"] is None or isinstance(row["parentUuid"], str)):
                    selected["parentUuid"] = row["parentUuid"]
                if "isSidechain" in row and isinstance(row["isSidechain"], bool):
                    selected["isSidechain"] = row["isSidechain"]
                if "thinkingDurationMs" in row and _is_int(row["thinkingDurationMs"]):
                    selected["thinkingDurationMs"] = row["thinkingDurationMs"]
                selected["message"] = {
                    k: message[k]
                    for k in ("role", "id", "content", "model", "usage", "stop_reason")
                    if k in message
                }
                result.append(visible(selected))
            elif private(row):
                result.append(None)
            else:
                ts = _timestamp(row)
                result.append({"type": kind, **({"timestamp": ts} if ts is not None else {})})
        elif kind == "system":
            if private(row):
                result.append(None)
                continue
            ts = _timestamp(row)
            out = {"type": "system", **({"timestamp": ts} if ts is not None else {})}
            if row.get("subtype") == "compact_boundary":
                out["subtype"] = "compact_boundary"
                if "compactMetadata" in row and row["compactMetadata"] is not None:
                    meta = row["compactMetadata"]
                    if not isinstance(meta, dict):
                        raise WriterError("invalid provider compactMetadata shape")
                    clean_meta = {}
                    if "trigger" in meta and meta["trigger"] is not None:
                        if not isinstance(meta["trigger"], str):
                            raise WriterError("invalid provider compactMetadata trigger shape")
                        clean_meta["trigger"] = meta["trigger"]
                    for field in ("preTokens", "postTokens", "durationMs"):
                        if field in meta and meta[field] is not None:
                            if not _is_int(meta[field]):
                                raise WriterError(f"invalid provider compactMetadata {field} shape")
                            clean_meta[field] = meta[field]
                    out["compactMetadata"] = clean_meta
            result.append(out)
        elif kind == "ai-title":
            ts = _timestamp(row)
            out = {"type": "ai-title", **({"timestamp": ts} if ts is not None else {})}
            if "aiTitle" in row and row["aiTitle"] is not None:
                if not isinstance(row["aiTitle"], str):
                    raise WriterError("invalid provider ai-title shape")
                out["aiTitle"] = row["aiTitle"]
            result.append(out)
        elif kind in CLAUDE_METADATA:
            ts = _timestamp(row)
            result.append({"type": kind, **({"timestamp": ts} if ts is not None else {})})
        elif kind in CLAUDE_DROPPED:
            result.append(None)
        else:
            _note_unknown(unknown, "claude", kind)
            result.append(None)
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
    text = json.dumps(record, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n"
    try:
        text.encode()
    except UnicodeEncodeError:  # half a character, from a client that cut an emoji in two, has no bytes
        text = text.encode(errors="replace").decode()
    return text


def snapshot(source, session, stream, redact):
    records, _ = complete(source.read_bytes())
    normalized, _ = normalize(records)
    return b"".join(redact(serialize(row)) for row in normalized if row is not None)
