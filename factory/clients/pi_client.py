"""Pi v3 file and RPC evidence for one managed conversation. No implicit resume."""
from __future__ import annotations

import json
from pathlib import Path

from factory.base.problem import Problem
from factory.clients.continuity import ClientFailure, Observation, ToolResult, failed_request, require
from cache_files import sha256


def identity(state, directory):
    file = Path(state.get("sessionFile") or "")
    require(file.is_absolute() and file.parent == directory.resolve() and file == file.resolve()
            and isinstance(state.get("sessionId"), str) and state["sessionId"], "wrong Pi session")
    return dict(id=state["sessionId"], file=str(file))


def check_state(state, record):
    model = state.get("model") or {}
    require(model.get("provider") == record["provider"] and model.get("id") == record["model"]
            and state.get("thinkingLevel") == "off", "Pi changed model or thinking level")
    require(state.get("isStreaming") is False and state.get("isCompacting") is False
            and state.get("pendingMessageCount") == 0, "Pi is not idle")


def read_session(native):
    path = Path(native["file"])
    require(path == path.resolve() and path.is_file(), "missing or moved Pi session")
    return path.read_bytes()


def history(native, cwd, previous=None, *, live=None):
    """Check bytes before launching --session. Check the RPC leaf separately before sending.

    Saved sessions have no reliable on-disk indicator of an in-memory branch
    selection. The last appended entry is a cursor, never a substitute for leafId.
    """
    raw = read_session(native)
    entries, parents = parse(raw, native, cwd)
    count = 0
    if previous:
        count = previous["count"]
        require(0 < count <= len(entries) and entries[count-1]["id"] == previous["cursor"]
                and sha256(raw[:previous["bytes"]]) == previous["sha256"], "changed Pi prefix")
    if live is None:
        if previous and len(entries) > count:
            require(entries[count]["parentId"] == previous["leaf"], "Pi changed branch before resume")
        require(previous and len(raw) == previous["bytes"], "unexpected Pi append before resume")
        return
    require(live.get("entries") == entries and live.get("leafId") in parents, "Pi disk and RPC disagree")
    branch = lineage(parents, live["leafId"])
    prior = previous["branch"] if previous else []
    added = entries[count:]
    require(branch == prior + [row["id"] for row in added], "Pi changed branch")
    checkpoint = dict(bytes=len(raw), sha256=sha256(raw), count=len(entries), cursor=entries[-1]["id"],
                      leaf=live["leafId"], branch=branch)
    return checkpoint, added


def parse(raw, native, cwd):
    """Validate one complete prefix, including the native header and all parent links."""
    require(raw.endswith(b"\n"), "empty or partial Pi session")
    try:
        header, *entries = [json.loads(line) for line in raw[:-1].split(b"\n")]
    except ValueError:
        raise Problem("malformed Pi session") from None
    check_header(header, native, cwd)
    parents = {}
    for entry in entries:
        name, parent = entry_link(entry, parents)
        parents[name] = parent
    return entries, parents


def check_header(header, native, cwd):
    require(isinstance(header, dict) and header.get("type") == "session" and header.get("version") == 3
            and header.get("id") == native["id"] and header.get("timestamp") and header.get("cwd") == str(cwd),
            "wrong Pi header")
    require(not header.get("parentSession"), "cannot separate copied Pi fork usage")


def entry_link(entry, parents, *, encode=lambda value: value):
    require(isinstance(entry, dict) and isinstance(entry.get("id"), str) and entry["id"]
            and "parentId" in entry, "broken Pi lineage")
    name = encode(entry["id"])
    parent = None if entry["parentId"] is None else encode(entry["parentId"])
    require(name not in parents and (parent is None or parent in parents), "broken Pi lineage")
    return name, parent


def lineage(parents, leaf):
    require(leaf in parents, "unknown Pi leaf")
    branch = []
    while leaf is not None:
        branch.append(leaf)
        leaf = parents[leaf]
    branch.reverse()
    return branch


def pi_failure(row):
    """Use a structured response when available. Pi can also supply just errorMessage."""
    error = row.get("error")
    detail = error if isinstance(error, dict) else {}
    for source in (detail, row):
        for key in ("status", "statusCode"):
            if type(source.get(key)) is int:
                failed_request(dict(status=source[key]))
    failed_request(detail.get("message") or row.get("errorMessage") or error)


def tool_status(message):
    if not message["isError"]:
        return "completed"
    # Pi ends the text with one notice (appendStatus in bash.ts), after any output so far.
    # A sibling that never began has only its own notice.
    content = message.get("content")
    if (isinstance(content, list) and len(content) == 1 and content[0].get("type") == "text"
            and isinstance(content[0].get("text"), str)):
        text = content[0]["text"]
        if text in ("Command aborted", "Operation aborted") or text.endswith("\n\nCommand aborted"):
            return "cancelled"
    return "failed"


def observe(entries, pending, events, *, on_failure=None, managed=False):
    """Reconcile a lost response only with *new* entries and the matching live boundary."""
    # Pi saves its system prompt, and any later change to it, ahead of the prompt that first uses it.
    messages = [e["message"] for e in entries if e["type"] == "message" and e["message"]["role"] != "system"]
    require(all(m["role"] in ("user", "assistant", "toolResult") for m in messages)
            and not any(e["type"] == "custom_message" for e in entries), "unexpected Pi input or shell")
    if pending["operation"] == "compact":
        summaries = [e for e in entries if e["type"] == "compaction" and e.get("summary")]
        require(len(summaries) == 1 and not any(e["type"] == "message" for e in entries),
                "missing or ambiguous Pi compaction")
        return Observation(compacted=True)
    require(not any(e["type"] == "compaction" for e in entries)
            and not any(e["type"] in ("compaction_start", "compaction_end") for e in events),
            "automatic Pi compaction during a prompt")
    prompts = [m for m in messages if m["role"] == "user"]
    require(len(prompts) == 1 and messages[0] == prompts[0], "ambiguous Pi delivery")
    content = prompts[0]["content"]
    if isinstance(content, list):
        require(len(content) == 1 and content[0].get("type") == "text", "unexpected Pi prompt")
        content = content[0]["text"]
    require(sha256(content.encode()) == pending["promptSha256"], "wrong Pi prompt")
    assistants = [m for m in messages if m["role"] == "assistant"]
    require(all(m.get("provider") == "fixture" and m.get("model") == "local"
                for m in assistants), "unexpected Pi assistant")
    starts = [e for e in events if e["type"] == "tool_execution_start"]
    settled = [e for e in events if e["type"] == "agent_settled"]
    abort = managed and len(settled) == 1 and settled[0].get("aborted") is True
    calls, results, waiting = {}, {}, set()
    call = command = None
    for msg in messages[1:]:
        if msg["role"] == "toolResult":
            key = msg["toolCallId"]
            require(key in waiting and key not in results
                    and type(msg.get("isError")) is bool, "unmatched Pi result")
            results[key] = tool_status(msg)
            waiting.remove(key)
            continue
        require(not waiting, "missing Pi result before the next step")
        tools = [c for c in msg["content"] if c["type"] == "toolCall"]
        require(managed or len(tools) <= 1, "unexpected Pi tool count")
        for tool in tools:
            call, command = tool["id"], tool["arguments"].get("command")
            require(isinstance(call, str) and call and call not in calls and tool["name"] == "bash",
                    "unmatched Pi tool")
            calls[call] = tool["arguments"]
            waiting.add(call)
    # Pi saves the complete assistant message first. The RPC reader can
    # observe a prefix of its starts, then ends in any order.
    require(len(starts) <= len(calls), "unexpected Pi tool count")
    running = []
    for index, (key, args) in enumerate(calls.items()):
        if index >= len(starts):
            require(managed and ((not settled and key in waiting) or (abort and results.get(key) == "cancelled")),
                    "missing Pi tool start")
            continue
        start = starts[index]
        require(start["toolCallId"] == key and start["toolName"] == "bash" and start["args"] == args,
                "unmatched Pi tool")
        if key in waiting:
            running.append((key, args.get("command")))
    begun, ended = set(), set()
    for event in events:
        if event["type"] == "tool_execution_start":
            begun.add(event["toolCallId"])
        if event["type"] == "tool_execution_end":
            key = event["toolCallId"]
            # An early end may precede the batch of persisted toolResult messages.
            require(key in begun and key not in ended and type(event["isError"]) is bool
                    and ((key in results and event["isError"] is (results[key] != "completed"))
                         or (managed and not settled and key in waiting)),
                    "conflicting Pi tool end")
            ended.add(key)
    failed = any(value != "completed" for value in results.values())
    if not settled:
        require(assistants and (managed or not failed), "failed Pi tool")
        return Observation(call, call in results, command=command, running=tuple(running))
    require(len(settled) == 1 and type(settled[0].get("aborted")) is bool, "ambiguous Pi settlement")
    if settled[0]["aborted"]:
        if on_failure:
            on_failure("cancelled")
        raise ClientFailure("error_cancelled", "Pi execution aborted")
    require(assistants, "unexpected Pi assistant")
    last = assistants[-1]
    ends = [e["message"] for e in events if e["type"] == "message_end" and e["message"]["role"] == "assistant"]
    if not managed and failed:
        if on_failure:
            on_failure("failed")
        raise ClientFailure("error_provider", "failed Pi tool")
    require(ends and ends[-1] == last == messages[-1], "Pi has no matching final reply")
    if last.get("stopReason") != "stop":
        cancelled = last.get("stopReason") == "aborted"
        if on_failure:
            on_failure("cancelled" if cancelled else "failed",
                       resumable=last.get("stopReason") in ("aborted", "error", "length"))
        if cancelled:
            raise ClientFailure("error_cancelled", "Pi execution aborted")
        if last.get("stopReason") == "error":
            pi_failure(last)
        raise ClientFailure("error_no_result", "Pi has no matching final reply")
    text = "".join(part["text"] for part in last["content"] if part["type"] == "text")
    if not text.strip():
        if on_failure:
            on_failure("failed")
        raise ClientFailure("error_no_result", "empty Pi reply")
    # Pi reports a boolean. The command's output is not a structured exit code.
    require(not waiting, "missing final Pi result")
    outcomes = tuple(ToolResult(key, results[key]) for key in calls)
    return Observation(call, call in results, text, command=command, results=outcomes if managed else ())
