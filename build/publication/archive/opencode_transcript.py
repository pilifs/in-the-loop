"""Private append-only transcript from verified OpenCode v2 message pages."""
from __future__ import annotations

import json
import os
from pathlib import Path

from factory.clients import offline_usage, opencode_client, transcript_rows as tr
from factory.clients.continuity import digest, require, sync_directory
from cache_files import sha256


def assistant(item, session, emit, *, interrupted):
    """One message may grow new siblings after the first tool has started.
    Keep one model identity across fragments and charge the step only at completion.
    """
    time = item.get("time", {})
    error = tr.error_text(item) or tr.error_text(item.get("retry") or {})
    pieces, content, results = [], [], []
    for part in item["content"]:
        if tr.private(part) or part["type"] == "reasoning":
            continue
        if part["type"] == "text":
            content.append(dict(type="text", text=part["text"]))
            continue
        require(part["type"] == "tool" and part["name"] == "shell", "unexpected OpenCode transcript part")
        state = part["state"]
        status = state["status"]
        if status == "streaming":
            continue  # the command is still being written
        require(status in ("running", "completed", "failed", "error"), "unknown OpenCode tool state")
        command = state["input"].get("command", "" if status in ("failed", "error") else None)
        content.append(tr.tool(session, "opencode", part["id"], command))
        pieces.append(content)
        content = []
        if status == "running" and not interrupted:
            continue
        metadata = state.get("metadata") or {}
        failed = status != "completed" or (metadata.get("status") != "running"
                                            and not opencode_client.shell_succeeded(metadata))
        result = tr.result(session, "opencode", part["id"], state.get("content", []), failed)
        if type(metadata.get("exit")) is int:
            result["exit_code"] = metadata["exit"]
        if opencode_client.interrupted(state) or (status == "running" and interrupted):
            result["is_cancelled"] = True
        results.append((result, tr.error_text(state)))
    if not pieces:
        if content or error or "tokens" in item or item.get("finish") in ("error", "length"):
            row = emit("assistant", content=content, timestamp=time.get("created"))
            offline_usage.attach(row, "opencode", item, "assistant")
            if item.get("finish") in ("error", "length"):
                row["message"]["stop_reason"] = item["finish"]
            if error:
                row["error"] = error
        return
    first = emit("assistant", content=pieces[0], timestamp=time.get("created"))
    offline_usage.attach(first, "opencode", dict(model=item.get("model")), "assistant")
    if content:
        pieces.append(content)
    for index, piece in enumerate(pieces[1:], 1):
        fragment = emit("assistant", index=index, content=piece, timestamp=time.get("created"))
        fragment["message"]["id"] = first["uuid"]
    if len(pieces) == 1:
        # Preserve the original one-command representation, including earlier sealed prefixes.
        if results:
            result, detail = results[0]
            end = emit("result", content=[result], timestamp=time.get("completed"))
            error = "\n".join(s for s in (detail, error) if s)
        elif error or item.get("finish") == "error":
            end = emit("failure", timestamp=time.get("completed"))
        else:
            return
    else:
        # An earlier sibling may already have finished in a running snapshot.
        # Its contents and identity are stable before the step's usage is final.
        for result, detail in results:
            row = emit("result", index=result["tool_use_id"], content=[result], timestamp=time.get("created"))
            if detail:
                row["error"] = detail
        if not (item.get("finish") or error or interrupted):
            return
        end = emit("failure" if error else "usage", timestamp=time.get("completed"))
    offline_usage.attach(end, "opencode", item, "assistant", target=first["uuid"])
    if error:
        end["error"] = error


def project(messages, session, *, sealed=None):
    """Split a mutable native shell message into a stable call and a later result."""
    rows, starts = [], {}

    def emit(kind, *, index=None, **fields):
        source = item["id"] if index is None else [item["id"], index]
        row = tr.row(session, "opencode", source, kind,
                     parent=rows[-1]["uuid"] if rows else None, **fields)
        rows.append(row)
        return row

    for item in messages:
        require(item["id"] not in starts, "duplicate OpenCode transcript message")
        starts[item["id"]] = len(rows)
        if tr.private(item):
            continue
        time = item.get("time", {})
        kind = item["type"]
        if kind == "idle" and (item.get("outcome") in ("interrupted", "failed") or item.get("error")):
            emit("cancelled" if item.get("outcome") == "interrupted" else "failure", timestamp=time.get("created"))
            if error := tr.error_text(item):
                rows[-1]["error"] = error
            continue
        if kind in ("idle", "system", "synthetic"):
            continue  # a notice from the client to the model, no prompt and no reply
        if kind == "user":
            emit("user", content=item["text"], timestamp=time.get("created"))
        elif kind == "assistant":
            start = len(rows)
            interrupted = (messages[-1]["type"] == "idle" and messages[-1].get("outcome") == "interrupted"
                           and item is messages[-2])
            assistant(item, session, emit, interrupted=interrupted)
            if sealed and len(rows) > start + 1:
                # A result may have been observed before another sibling was even
                # announced. Preserve that order. append still compares every byte.
                rows[start:] = sorted(rows[start:], key=lambda row: sealed.get(row["uuid"], len(sealed)))
                for i in range(start + 1, len(rows)):
                    rows[i]["parentUuid"] = rows[i-1]["uuid"]
        elif kind == "compaction":
            if item["status"] == "failed":
                emit("failure", timestamp=time.get("created"))
                if error := tr.error_text(item):
                    rows[-1]["error"] = error
                offline_usage.attach(rows[-1], "opencode", item, "compaction")
                continue
            require(item["status"] == "completed" and not item.get("native"), "unsupported OpenCode compaction")
            keep = (item.get("metadata") or {}).get("keepID")
            require(keep is None or starts.get(keep, len(rows)) < len(rows), "invalid OpenCode retained range")
            emit("compaction", summary=item["summary"], timestamp=time.get("created"))
            offline_usage.attach(rows[-1], "opencode", item, "compaction")
            if keep is not None:
                # The model keeps the messages from this one on, as text beside the summary.
                rows[-1]["kept"] = rows[starts[keep]]["uuid"]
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
    require(path == path.resolve() and (not path.exists() or path.is_file()), "invalid OpenCode transcript path")
    old = path.read_bytes() if path.exists() else b""
    if prior:
        require(len(old) >= prior["bytes"] and sha256(old[:prior["bytes"]]) == prior["sha256"],
                "lost OpenCode transcript prefix")
    sealed = {json.loads(line)["uuid"]: i for i, line in enumerate(old[:prior["bytes"]].splitlines())} if prior else {}
    rows = project(messages, session, sealed=sealed)
    raw = b"".join(json.dumps(r, sort_keys=True, separators=(",", ":")).encode() + b"\n" for r in rows)
    require(raw, "empty OpenCode transcript")
    # After an interrupted append the uncheckpointed bytes must be exactly
    # the beginning of this same verified projection. Never truncate a source.
    if prior and not raw.startswith(old):
        # A session begun before usage or successful exit codes were
        # recorded retains the original bytes of its verified prefix.
        saved = old[:prior["bytes"]].splitlines()
        for row, line in zip(rows, saved):
            previous = json.loads(line)
            if "usageKind" not in previous:
                for key in ("usage", "usageKind", "usageModel", "usageFor"):
                    row.pop(key, None)
                row.get("message", {}).pop("usage", None)
            blocks = row.get("message", {}).get("content")
            if isinstance(blocks, list):
                for block, old_block in zip(blocks, previous.get("message", {}).get("content", [])):
                    if block.get("type") == "tool_result" and block.get("exit_code") == 0 and "exit_code" not in old_block:
                        block.pop("exit_code")
        raw = b"".join(json.dumps(r, sort_keys=True, separators=(",", ":")).encode() + b"\n" for r in rows)
    require(raw.startswith(old), "changed OpenCode transcript prefix")
    if len(raw) > len(old):
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "ab") as out:
            out.write(raw[len(old):])
            out.flush()
            os.fsync(out.fileno())
        sync_directory(path.parent)
    return dict(bytes=len(raw), sha256=sha256(raw), usageVersion=1)


def capture_rows(rows, session, cursor, recovered=None):
    """The adapter already split mutable steps. Check each new source record once."""
    seen = set(cursor.state.get("seen", ()))
    for item in rows:
        ref = digest(item["uuid"])
        require(item["sessionId"] == session and ref not in seen, "wrong OpenCode transcript")
        if "kept" in item:
            require(digest(item["kept"]) in seen, "invalid retained OpenCode prefix")
        seen.add(ref)
    cursor.state["seen"] = sorted(seen)
    return with_usage(rows, recovered)


def read(raw, session, recovered=None):
    require(raw.endswith(b"\n"), "incomplete OpenCode transcript")
    rows = [json.loads(line) for line in raw[:-1].split(b"\n")]
    require(all(row["sessionId"] == session for row in rows)
            and len({r["uuid"] for r in rows}) == len(rows), "wrong OpenCode transcript")
    with_usage(rows, recovered)
    last = max((i for i, row in enumerate(rows) if row.get("subtype") == "compact_boundary"), default=None)
    if last is None:
        return tr.View(tr.history(rows), rows)
    kept = next((i for i, row in enumerate(rows[:last]) if row["uuid"] == rows[last].get("kept")), last)
    return tr.View(tr.history(rows), [rows[last], *rows[kept:last], *rows[last + 1:]])


def with_usage(rows, recovered):
    """Old running prefixes receive no information from a future result or reply."""
    for row in rows:
        if "usageKind" in row or (row["type"] == "assistant" and row["message"]["id"] != row["uuid"]):
            continue
        match = (recovered or {}).get(row["uuid"])
        if match:
            row.update({k: match[k] for k in ("usage", "usageKind", "usageModel", "usageFor") if k in match})
            if row["type"] == "assistant":
                row["message"]["usage"] = match["message"]["usage"]
        elif row["type"] == "assistant" or row.get("subtype") == "compact_boundary":
            offline_usage.attach(row, "opencode", {}, "assistant" if row["type"] == "assistant" else "compaction")
    return rows


def recover_usage(store, record):
    """Before usageVersion, the verified binding pinned all message bytes but the JSONL omitted counts.

    Only trust an exact reconstruction of those messages from the pinned 2.6.7 store.
    Never consult the current database for a count missing from a newer recording.
    """
    import sqlite3
    from contextlib import closing

    if not record.get("transcript") or record["transcript"][0].get("usageVersion"):
        return {}
    path = store / "profile/data/opencode/opencode.db"
    checkpoint = record.get("checkpoint") or {}
    try:
        if not checkpoint.get("count") or path != path.resolve() or not path.is_file():
            return {}
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
            db.execute("pragma trusted_schema=off")
            sid = record["native"]["id"]
            messages = []
            for mid, kind, raw in db.execute(
                    "select id,type,data from session_message where session_id=? order by seq limit ?",
                    (sid, checkpoint["count"])):
                msg = dict(json.loads(raw), id=mid, type=kind)
                if kind == "assistant":
                    parts = db.execute("select data from session_part where session_id=? and message_id=? order by ordinal",
                                       (sid, mid))
                    msg["content"] = [json.loads(p) for p, in parts]
                messages.append(msg)
        if len(messages) != checkpoint["count"] or digest(messages) != checkpoint["sha256"]:
            return {}
        return {row["uuid"]: row for row in project(messages, record["trace"]) if "usageKind" in row}
    except (sqlite3.Error, OSError, ValueError, KeyError, TypeError, OverflowError):
        return {}
