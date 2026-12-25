"""In-memory transcript rows for the isolated fixture. Nothing here publishes a session."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import uuid

from factory.clients.continuity import digest, require


@dataclass
class View:
    # History can be fed to trace_cut.normalize. Context is private and may include summaries.
    history: list
    context: list


def key(session, client, *parts):
    return str(uuid.uuid5(uuid.UUID(session), digest([client, *parts])))


def text(content):
    if isinstance(content, str):
        return content
    require(isinstance(content, list), "unexpected transcript content")
    return "".join(p["text"] for p in content if p.get("type") == "text" and not private(p))


def private(value):
    return (value.get("channel") in ("analysis", "summary") or value.get("visibility") == "private"
            or value.get("isMeta") or value.get("isCompactSummary"))


def error_text(value):
    """Keep the diagnostic text for private capture, never an entire provider error object."""
    error = value.get("errorMessage") or value.get("error")
    if isinstance(error, dict):
        error = None if private(error) else error.get("message")
    return error if isinstance(error, str) else None


def tool(session, client, call, command):
    require(isinstance(call, str) and call and isinstance(command, str), "missing tool input")
    return dict(type="tool_use", id=key(session, client, "tool", call), name="Bash", input=dict(command=command))


def result(session, client, call, content, failed=False):
    require(isinstance(call, str) and call, "missing tool identity")
    return dict(type="tool_result", tool_use_id=key(session, client, "tool", call),
                content=text(content), is_error=failed)


def row(session, client, source, kind, *, content=None, timestamp=None, summary=None, parent=None):
    """Select only conversation fields. Never copy a provider envelope, reasoning or profile metadata."""
    entry = dict(sessionId=session, uuid=key(session, client, source, kind), parentUuid=parent)
    if type(timestamp) in (int, float):
        timestamp = datetime.fromtimestamp(timestamp / 1000, timezone.utc).isoformat()
    if isinstance(timestamp, str):
        stamp = datetime.fromisoformat(timestamp)
        if stamp.tzinfo:
            entry["timestamp"] = stamp.isoformat()
    if kind in ("usage", "failure", "cancelled"):
        entry.update(type="system", subtype=kind)
    elif kind in ("compaction", "branch_summary"):
        require(isinstance(summary, str) and summary.strip(), "missing transcript summary")
        entry.update(type="system", subtype="compact_boundary" if kind == "compaction" else "branch_summary",
                     summary=summary)
    else:
        role = "user" if kind == "result" else kind
        require(role in ("user", "assistant"), "invalid transcript role")
        entry.update(type=role, message=dict(role=role, content=content))
        if role == "assistant":
            entry["message"].update(id=entry["uuid"], model="fixture/local")
    return entry


def history(rows):
    """Keep compaction boundaries but not the private replacement text in the trace view."""
    return [{k: v for k, v in r.items() if k not in ("summary", "kept", "error")} for r in rows]
