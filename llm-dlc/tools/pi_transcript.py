"""Replay a verified Pi v3 prefix. The selected context and the chronological history are separate."""
from __future__ import annotations

from factory.clients import pi_client, transcript_rows as tr
from factory.clients.continuity import digest, require


def checkpoint(record, checked, live):
    """Reuse the exact persisted bytes that agreed with get_entries, never the latest file by name."""
    native = record["native"]
    verified, _ = pi_client.history(native, record["cwd"], record["checkpoint"], live=live)
    require(verified == checked, "changed Pi transcript checkpoint")
    return {k: verified[k] for k in ("bytes", "sha256", "leaf")}


def selected(entries, branch):
    """Pi keeps the last compaction and its retained tail, then applies the last edit per target."""
    index = {row["id"]: row for row in entries}
    path = [index[key] for key in branch]
    last = next((i for i in reversed(range(len(path))) if path[i]["type"] == "compaction"), None)
    if last is None:
        return path
    cut = path[last]
    first = cut["firstKeptEntryId"]
    require(first in branch[:last + 1], "invalid Pi retained range")
    kept = [e for e in path[branch.index(first):last]
            if e["type"] != "message" or e["message"]["role"] != "system"]
    return [cut, *kept, *path[last + 1:]]


def convert(entry, session, parent):
    kind = entry["type"]
    fields = dict(parent=parent, timestamp=entry.get("timestamp"))
    if kind in ("compaction", "branch_summary"):
        return tr.row(session, "pi", entry["id"], kind, summary=entry["summary"], **fields)
    require(kind != "custom_message", "unsupported Pi transcript message")  # an extension's text for the model
    if kind != "message" or tr.private(entry):
        return None
    message = entry["message"]
    role = message["role"]
    if role == "system" or tr.private(message):
        return None
    content = message.get("content")
    if role == "toolResult":
        role = "result"
        blocks = [tr.result(session, "pi", message["toolCallId"], content, message["isError"])]
    elif role == "assistant":
        blocks = []
        for part in content:
            if tr.private(part):
                continue
            if part["type"] == "text":
                blocks.append(dict(type="text", text=part["text"]))
            elif part["type"] == "toolCall":
                require(part["name"] == "bash", "unexpected Pi transcript tool")
                blocks.append(tr.tool(session, "pi", part["id"], part["arguments"]["command"]))
        if not blocks and not tr.error_text(message):
            return None
    else:
        require(role == "user", "unexpected Pi transcript role")
        blocks = tr.text(content)
    row = tr.row(session, "pi", entry["id"], role, content=blocks, **fields)
    if error := tr.error_text(message):
        row["error"] = error
    return row


def read(raw, record, leaf, *, capture=None):
    entries, parents = pi_client.parse(raw, record["native"], record["cwd"])
    branch = pi_client.lineage(parents, leaf)
    trace = record["trace"]
    history, previous = [], {None: None}
    if capture is not None:
        capture.append(None)  # native session header
    for entry in entries:
        parent = previous[entry["parentId"]]
        row = convert(entry, trace, parent)
        if capture is not None:
            capture.append(row)  # one slot per native record, even for private or omitted entries
        if row:
            history.append(row)
        previous[entry["id"]] = row["uuid"] if row else parent

    path = selected(entries, branch)
    edits = {e["targetId"]: e["replacement"] for e in path if e["type"] == "context_edit"}
    context = []
    for place, entry in enumerate(path):
        if entry["type"] == "compaction" and place:
            continue  # an older one inside the retained range. Pi uses only the newest summary.
        system = entry.get("systemMessage") if entry["type"] == "compaction" else entry.get("message")
        if system and system.get("role") == "system":
            # Track system prompt and tool changes without copying instructions into a trace.
            context.append(dict(type="system", subtype="configuration", sha256=digest(system)))
        if entry["type"] == "message" and entry["id"] in edits:
            replacement = edits[entry["id"]]
            if replacement is None:
                continue
            content = replacement["content"]
            if isinstance(content, str) and entry["message"]["role"] != "user":
                content = [dict(type="text", text=content)]
            entry = dict(entry, message=dict(entry["message"], content=content))
        row = convert(entry, trace, previous[entry["parentId"]])
        if row:
            context.append(row)
    return tr.View(tr.history(history), context)
