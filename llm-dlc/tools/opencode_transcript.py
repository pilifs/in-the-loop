"""Private append-only transcript from verified OpenCode v2 message pages."""
from __future__ import annotations

import json
import os
from pathlib import Path

from factory.clients import transcript_rows as tr
from factory.clients.continuity import digest, require, sync_directory
from cache_files import sha256


def project(messages, session):
    """Split a mutable native shell message into a stable call and a later result."""
    rows, ids = [], set()

    def emit(kind, **fields):
        rows.append(tr.row(session, "opencode", item["id"], kind,
                           parent=rows[-1]["uuid"] if rows else None, **fields))

    for item in messages:
        require(item["id"] not in ids, "duplicate OpenCode transcript message")
        ids.add(item["id"])
        if tr.private(item):
            continue
        time = item.get("time", {})
        kind = item["type"]
        if kind in ("idle", "system"):
            continue
        if kind == "user":
            emit("user", content=item["text"], timestamp=time.get("created"))
        elif kind == "assistant":
            content = []
            completed = None
            for part in item["content"]:
                if tr.private(part) or part["type"] == "reasoning":
                    continue
                if part["type"] == "text":
                    content.append(dict(type="text", text=part["text"]))
                    continue
                require(part["type"] == "tool" and part["name"] == "shell", "unexpected OpenCode transcript part")
                state = part["state"]
                require(state["status"] in ("running", "completed"), "unknown OpenCode tool state")
                content.append(tr.tool(session, "opencode", part["id"], state["input"]["command"]))
                if state["status"] == "completed":
                    completed = tr.result(session, "opencode", part["id"], state["content"])
            if content:
                emit("assistant", content=content, timestamp=time.get("created"))
            if completed:
                emit("result", content=[completed], timestamp=time.get("completed"))
        elif kind == "compaction":
            require(item["status"] == "completed" and not item.get("native"), "unsupported OpenCode compaction")
            emit("compaction", summary=item["summary"], timestamp=time.get("created"))
        else:
            raise ValueError("unsupported OpenCode transcript message")
    return rows


def append(path: Path, session, checkpoint, messages, prior, *, active):
    """The caller has already checked identity, previous history, tool state and delivery."""
    count = checkpoint["count"]
    require(checkpoint["source"] == "messages" and count + int(active) == len(messages)
            and digest(messages[:count]) == checkpoint["sha256"], "unverified OpenCode transcript pages")
    if active:
        require(messages[-1]["id"] == checkpoint["assistant"], "unmatched running OpenCode message")
    rows = project(messages, session)
    raw = b"".join(json.dumps(r, sort_keys=True, separators=(",", ":")).encode() + b"\n" for r in rows)
    require(raw and path == path.resolve() and (not path.exists() or path.is_file()), "invalid OpenCode transcript path")
    old = path.read_bytes() if path.exists() else b""
    if prior:
        require(len(old) >= prior["bytes"] and sha256(old[:prior["bytes"]]) == prior["sha256"],
                "lost OpenCode transcript prefix")
    # After an interrupted append the uncheckpointed bytes must be exactly
    # the beginning of this same verified projection. Never truncate a source.
    require(raw.startswith(old), "changed OpenCode transcript prefix")
    if len(raw) > len(old):
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "ab") as out:
            out.write(raw[len(old):])
            out.flush()
            os.fsync(out.fileno())
        sync_directory(path.parent)
    return dict(bytes=len(raw), sha256=sha256(raw))


def read(raw, session):
    require(raw.endswith(b"\n"), "incomplete OpenCode transcript")
    rows = [json.loads(line) for line in raw[:-1].split(b"\n")]
    require(all(row["sessionId"] == session for row in rows)
            and len({r["uuid"] for r in rows}) == len(rows), "wrong OpenCode transcript")
    start = max((i for i, row in enumerate(rows) if row.get("subtype") == "compact_boundary"), default=0)
    return tr.View(tr.history(rows), rows[start:])
