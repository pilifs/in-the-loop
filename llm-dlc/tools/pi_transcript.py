"""Replay a verified Pi v3 prefix. The selected context and the chronological history are separate."""
from __future__ import annotations

from factory.clients import offline_usage, pi_client, transcript_rows as tr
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
        row = tr.row(session, "pi", entry["id"], kind, summary=entry["summary"], **fields)
        return offline_usage.attach(row, "pi", entry, kind)
    if kind == "usage":
        row = tr.row(session, "pi", entry["id"], kind, **fields)
        return offline_usage.attach(row, "pi", entry, kind)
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
        if pi_client.tool_status(message) == "cancelled":
            blocks[0]["is_cancelled"] = True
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
        if not blocks and not tr.error_text(message) and "usage" not in message and not message.get("stopReason"):
            return None
    else:
        require(role == "user", "unexpected Pi transcript role")
        blocks = tr.text(content)
    row = tr.row(session, "pi", entry["id"], role, content=blocks, **fields)
    if role == "assistant" and message.get("stopReason") in ("error", "aborted", "length"):
        row["message"]["stop_reason"] = message["stopReason"]
    if role == "assistant" or (role == "result" and "usage" in message):
        offline_usage.attach(row, "pi", message, "assistant" if role == "assistant" else "tool")
    if error := tr.error_text(message):
        row["error"] = error
    return row


def capture_edit(entry, links, cursor, trace, previous):
    """An edit is a private event on its own line. Do not rewrite the earlier message or count another turn."""
    ref = digest(entry["targetId"])
    require(ref in links, "unknown Pi edit target")
    _, _, at = links[ref]
    target = cursor.read(at)
    require(target["id"] == entry["targetId"] and target["type"] == "message"
            and target["message"]["role"] in ("user", "assistant", "toolResult"), "invalid Pi edit target")
    if tr.private(entry) or tr.private(target) or tr.private(target["message"]):
        return None
    role = target["message"]["role"]
    target_uuid = tr.key(trace, "pi", target["id"], "result" if role == "toolResult" else role)
    replacement = edited(target, entry["replacement"])
    new = convert(replacement, trace, None) if replacement else None
    return dict(type="system", subtype="context_edit", targetUuid=target_uuid, sessionId=trace,
                uuid=tr.key(trace, "pi", entry["id"], "context_edit"), parentUuid=previous,
                replacement=new["message"]["content"] if new else None)


def edited(entry, replacement):
    if replacement is None:
        return None
    content = replacement["content"]
    if isinstance(content, str) and entry["message"]["role"] != "user":
        content = [dict(type="text", text=content)]
    return dict(entry, message=dict(entry["message"], content=content))


def capture_rows(rows, record, leaf, cursor):
    """Convert only the appended entries. No private entry IDs or message bodies go in parser state."""
    slots = []
    if not cursor.start:
        pi_client.check_header(rows[0], record["native"], record["cwd"])
        rows = rows[1:]
        slots.append(None)
    # Native IDs are arbitrary strings. Keep their digests and the closest
    # visible ancestor's derived trace UUID across private and skipped rows.
    links = dict(cursor.state.get("links", {}))
    for i, entry in enumerate(rows, start=len(slots)):
        name, parent = pi_client.entry_link(entry, links, encode=digest)
        previous = links[parent][1] if parent is not None else None
        row = convert(entry, record["trace"], previous)
        if entry["type"] == "context_edit":
            slots.append(capture_edit(entry, links, cursor, record["trace"], previous))
        else:
            slots.append(row)
        links[name] = [parent, row["uuid"] if row else previous, cursor.reference(i)]
        if entry["type"] == "compaction":
            kept = digest(entry["firstKeptEntryId"])
            ancestor = name
            while ancestor is not None and ancestor != kept:
                ancestor = links[ancestor][0]
            require(ancestor == kept, "invalid Pi retained range")
    require(digest(leaf) in links, "unknown Pi leaf")
    cursor.state["links"] = links
    return slots


def read(raw, record, leaf):
    entries, parents = pi_client.parse(raw, record["native"], record["cwd"])
    branch = pi_client.lineage(parents, leaf)
    trace = record["trace"]
    history, previous = [], {None: None}
    for entry in entries:
        parent = previous[entry["parentId"]]
        row = convert(entry, trace, parent)
        if row:
            history.append(row)
        previous[entry["id"]] = row["uuid"] if row else parent

    path = selected(entries, branch)
    edits = {e["targetId"]: e["replacement"] for e in path if e["type"] == "context_edit"}
    context = []
    for place, entry in enumerate(path):
        if entry["type"] == "usage":
            continue  # accounting only, never a new message in the context
        if entry["type"] == "compaction" and place:
            continue  # an older one inside the retained range. Pi uses only the newest summary.
        system = entry.get("systemMessage") if entry["type"] == "compaction" else entry.get("message")
        if system and system.get("role") == "system":
            # Track system prompt and tool changes without copying instructions into a trace.
            context.append(dict(type="system", subtype="configuration", sha256=digest(system)))
        if entry["type"] == "message" and entry["id"] in edits:
            entry = edited(entry, edits[entry["id"]])
            if entry is None:
                continue
        row = convert(entry, trace, previous[entry["parentId"]])
        if row:
            context.append(row)
    return tr.View(tr.history(history), context)
