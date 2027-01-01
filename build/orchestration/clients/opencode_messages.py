"""Verify OpenCode's public message pages, including a tool that is still running.

The foreground server can retain messages without persisting the experimental
event log. A message changes in place until its step finishes. Hash the settled
prefix and identify the open tool separately, then check both at settlement.
"""
from __future__ import annotations

import time
from urllib.parse import urlencode

from factory.clients import opencode_client as oc
from factory.clients.continuity import ClientFailure, Observation, ToolResult, digest, failed_request, require
from cache_files import sha256


def pages(read, path, *, deadline=None):
    """Read the whole unfiltered session, oldest first. A cursor includes its direction."""
    messages, cursors = [], set()
    query = {"order": "asc"}
    while True:
        if deadline is not None and time.monotonic() >= deadline:
            raise ClientFailure("error_timeout", "OpenCode message pages did not settle")
        page = read(path + "?" + urlencode(query), page=True)
        rows = page.get("data")
        require(isinstance(rows, list) and isinstance(page.get("cursor"), dict), "invalid OpenCode message page")
        messages.extend(rows)
        cursor = page["cursor"].get("next")
        if cursor is None:
            return messages
        require(rows and isinstance(cursor, str) and cursor and cursor not in cursors and len(cursors) < 63,
                "incomplete OpenCode message pagination")
        cursors.add(cursor)
        query = {"cursor": cursor}


def settled(read, path, *, deadline=None):
    """Read until no message was added since the read before.

    The server offers another page after every page that has a row. A message
    can finish between the two requests. The early page then shows it open and
    the late one already holds the idle marker that follows it. Messages are
    added in order, each after the one before has finished. Once all of them
    were there before a read began, none is older than those after it.
    """
    if deadline is None:
        deadline = time.monotonic() + 30
    rows = pages(read, path, deadline=deadline)
    while time.monotonic() < deadline:
        known = [row["id"] for row in rows]
        rows = pages(read, path, deadline=deadline)
        current = [row["id"] for row in rows]
        require(current[:len(known)] == known, "OpenCode message history changed during pagination")
        if current == known:
            return rows
    raise ClientFailure("error_timeout", "OpenCode message pages did not settle")


def prefix(rows):
    return dict(source="messages", count=len(rows), sha256=digest(rows))


def seal(rows, info):
    return dict(prefix(rows), idle=info["time"].get("idle"), busy=info["time"].get("busy"))


def stopped_after_summary(message, idle):
    return bool(idle and idle.get("outcome") == "interrupted" and not idle.get("error")
                and message["type"] == "compaction" and message["status"] == "completed"
                and not message.get("error") and message["summary"].strip())


def verify(native, info, messages, inbox, previous=None, *, after_failure=False, after_compact=False):
    """At every dispatch, require the exact previous checkpoint and an empty inbox."""
    require(oc.identity(info, native["directory"]) == native, "changed OpenCode identity")
    require(not inbox and isinstance(inbox, list), "OpenCode has pending input")
    checkpoint = seal(messages, info)
    if previous is None:
        require(not messages and not info["time"].get("busy") and not checkpoint["idle"],
                "OpenCode session already in use")
    else:
        require(previous == checkpoint and messages and messages[-1]["type"] == "idle",
                "unexpected OpenCode activity")
        late = after_compact and len(messages) >= 2 and stopped_after_summary(messages[-2], messages[-1])
        terminal(info, messages[-1], None, allow_failure=after_failure or late)
    return checkpoint


def terminal(info, idle, previous, *, allow_failure=False):
    """The idle message closes one execution. A prior outcome remains visible during the next one."""
    times = info["time"]
    end = times.get("idle")
    start = times.get("busy")
    allowed = ("succeeded", "failed", "interrupted") if allow_failure else ("succeeded",)
    require(idle.get("outcome") == info.get("outcome") and idle.get("outcome") in allowed
            and (allow_failure or not idle.get("error"))
            and end is not None and start is not None and start <= end and idle["time"]["created"] == end
            and (previous is None or previous < start), "unmatched OpenCode execution outcome")


def tool_cut(rows, assistant, tool):
    # Shell metadata, output, timing of completion and the step finish
    # change as work proceeds. The command and call identity cannot.
    return dict(prefix(rows), assistant=assistant["id"], agent=assistant["agent"], model=assistant["model"],
                call=tool["id"], name=tool["name"], inputSha256=digest(tool["state"]["input"]))


def step_cut(rows, step, tools, busy):
    """Bind the calls already visible. New siblings may follow while the model is streaming."""
    marker = tool_cut(rows, step, tools[0])
    marker["busy"] = busy
    if len(tools) > 1:
        marker["siblings"] = [digest([t["id"], t["name"], t["state"]["input"]]) for t in tools[1:]]
    return marker


def shell_result(tool):
    """A background or lost process cannot prove a final result."""
    state = tool["state"]
    metadata = state.get("metadata") or {}
    if state["status"] in ("failed", "error"):
        return ToolResult(tool["id"], "cancelled" if oc.interrupted(state) else "failed")
    code = metadata.get("exit")
    signal = metadata.get("signal")
    if (state["status"] == "completed" and metadata.get("status") == "completed"
            and (type(code) is int or (code is None and isinstance(signal, str) and signal))):
        return ToolResult(tool["id"], "completed" if code == 0 else "failed", code)


def notice(row):
    """OpenCode tells the model that the date or another instruction changed. It does so before it delivers a prompt."""
    return row["type"] == "system" and (row.get("metadata") or {}).get("notice") == "instructions"


# OpenCode answers a cut or an empty reply itself and asks the model again, at most twice in a row.
# Then the execution fails (core/src/session/runner/llm.ts, 2.6.7). Any other synthetic message is unowned.
CONTINUED = {
    "length": "Your last response hit the output token limit (stop reason: length). Do not apologize, recap, or repeat "
              "yourself. Break the remaining work into smaller pieces.",
    "empty": "Your previous response had no visible output. Continue and produce a visible response.",
}
NO_REPLY = ("empty-response", "output-limit")


def observe(native, previous, pending, *, info, messages, inbox, cut=None, on_failure=None, managed=False):
    """Return a checkpoint and the evidence available now for one trial operation.

    A pending inbox item, streaming input, completed shell or completed step
    cannot by itself advance a binding. A running shell can supply a cut.
    """
    require(oc.identity(info, native["directory"]) == native, "changed OpenCode identity")
    count = previous["count"]
    require(previous.get("source") == "messages" and count <= len(messages)
            and previous["sha256"] == digest(messages[:count]), "changed OpenCode message prefix")
    ids = [row["id"] for row in messages]
    require(all(isinstance(i, str) and i.startswith("msg_") for i in ids) and len(ids) == len(set(ids)),
            "duplicate or invalid OpenCode message ID")
    while count < len(messages) and notice(messages[count]):
        count += 1
    added = messages[count:]
    mid = pending["message"]
    compact = pending["operation"] == "compact"
    require(isinstance(inbox, list) and len(inbox) <= 1 and all(
        row["id"] == mid and row["sessionID"] == native["id"]
        and row["type"] == ("compaction" if compact else "user") for row in inbox), "unexpected OpenCode inbox")
    if not added:
        require(not cut, "lost OpenCode tool cut")
        return None, Observation()
    require(not inbox, "OpenCode input is both queued and delivered")
    delivered, *steps = added
    require(delivered["id"] == mid, "wrong OpenCode delivery")
    idle = steps.pop() if steps and steps[-1]["type"] == "idle" else None
    cancelled = idle and idle.get("outcome") == "interrupted"
    error = idle and idle.get("error")
    failed = idle and (idle.get("outcome") != "succeeded" or error)
    unresolved_shell = False
    if idle:
        terminal(info, idle, previous["idle"], allow_failure=True)

    def reject():
        if idle and on_failure:
            on_failure(seal(messages, info), "cancelled" if cancelled else "failed",
                       resumable=not unresolved_shell and (not compact or delivered["status"] == "failed"))
        if cancelled:
            raise ClientFailure("error_cancelled", "OpenCode execution interrupted")
        if isinstance(error, dict) and error.get("type") in NO_REPLY:
            raise ClientFailure("error_no_result", "OpenCode got no complete reply")
        if error:
            failed_request(error)
        raise ClientFailure("error_no_result", "failed OpenCode execution")

    if compact:
        require(delivered["type"] == "compaction" and delivered["reason"] == "manual" and not steps
                and delivered["status"] in ("running", "completed", "failed") and not cut
                and ("model" not in delivered or oc.fixture_model(delivered["model"])), "unexpected OpenCode compaction")
        if (failed and not (managed and stopped_after_summary(delivered, idle))) or delivered["status"] == "failed":
            if not idle and on_failure:
                return None, Observation()
            error = error or delivered.get("error")
            reject()
        if not idle:
            return None, Observation()
        require(delivered["status"] == "completed" and delivered["summary"].strip()
                and ("model" not in delivered or oc.fixture_model(delivered["model"])), "incomplete OpenCode compaction")
        return seal(messages, info), Observation(compacted=True)

    require(delivered["type"] == "user" and sha256(delivered["text"].encode()) == pending["promptSha256"]
            and not any(delivered.get(k) for k in ("agents", "skills", "files")), "wrong OpenCode prompt")
    call = command = reply = None
    finished = False
    checked_cut = cut is None
    calls = set()
    results = []
    execution = failed, error
    unfinished = None  # why the step before gave no complete reply
    carried = ""  # the beginning of a reply that the output limit cut
    for index, step in enumerate(steps):
        if notice(step):
            continue
        if step["type"] == "synthetic":
            require(managed and unfinished in CONTINUED and step.get("text") == CONTINUED[unfinished],
                    "unowned OpenCode step")
            unfinished = None
            failed, error = execution
            continue
        require(step["type"] == "assistant" and reply is None and unfinished not in CONTINUED, "unowned OpenCode step")
        require(oc.fixture_model(step["model"]), "OpenCode changed step model")
        if managed:
            # The client tried a failed step again by itself. How the last one ended decides.
            failed, error = execution
        unfinished = None
        # "error", "length", "content-filter" and "unknown" also end a step, but never a complete reply.
        if step.get("error") or step.get("retry") or step.get("finish") not in (None, "stop", "tool-calls"):
            error = error or step.get("error") or (step.get("retry") or {}).get("error")
            failed = True
        require(not native["agent"] or step["agent"] == native["agent"], "OpenCode changed agent")
        content = step["content"]
        tools = [part for part in content if part["type"] == "tool"]
        require(all(part["type"] in ("text", "reasoning", "tool") for part in content),
                "unknown OpenCode content")
        text = "".join(part["text"] for part in content if part["type"] == "text")
        if not tools and not step.get("error"):
            if step.get("finish") == "length":
                unfinished, carried = "length", carried + text
            elif step.get("finish") == "stop" and not text.strip():
                unfinished, failed = "empty", True
        if tools:
            carried = ""  # what followed the cut led to a command, the reply comes later
            require((managed or len(tools) == 1) and all(t["name"] == "shell" for t in tools), "unexpected OpenCode tool")
            # The last parts may still be getting their arguments while an earlier shell is waiting.
            # The chat protocol completes all calls of a message only at its end (ai/src/protocols/utils/tool-stream.ts).
            while tools and tools[-1]["state"]["status"] == "streaming":
                require(not idle and step is steps[-1] and not step.get("finish"), "incomplete OpenCode tool")
                tools.pop()
            if not tools:
                require(checked_cut, "lost OpenCode tool cut")
                return None, Observation()
            busy = info["time"].get("busy")
            require(busy is not None and (previous["idle"] is None or busy > previous["idle"]),
                    "no new OpenCode execution for the tool")
            prefix_rows = messages[:count+1+index]
            if cut and len(prefix_rows) == cut["count"]:
                width = 1 + len(cut.get("siblings", ()))
                require(step_cut(prefix_rows, step, tools[:width], busy) == cut, "changed OpenCode tool cut")
                checked_cut = True
            running = []
            for tool in tools:
                state = tool["state"]
                status = state["status"]
                require(status in ("running", "completed", "failed", "error"), "failed OpenCode shell")
                call, command = tool["id"], state["input"].get("command")
                require(isinstance(call, str) and call and call not in calls, "duplicate OpenCode tool")
                calls.add(call)
                if status == "running":
                    running.append((call, command))
                    continue
                if managed and (outcome := shell_result(tool)):
                    results.append(outcome)
                elif status == "completed" and oc.shell_succeeded(state.get("metadata")):
                    pass
                else:
                    unresolved_shell = True
                    failed = True
            if running and not (failed and (idle or step.get("error"))):
                require(checked_cut and not idle and step is steps[-1] and not step.get("finish"),
                        "unfinished or changed OpenCode shell")
                marker = step_cut(prefix_rows, step, tools, busy)
                return marker, Observation(call=call, command=command, results=tuple(results), running=tuple(running))
            finished = not running
        if failed:
            continue
        finish = step.get("finish")
        if not finish and not idle and step is steps[-1]:
            break
        require(step["time"].get("completed") is not None and finish == ("tool-calls" if tools else "stop"),
                "incomplete OpenCode reply")
        if not tools:
            reply = carried + text
    require(checked_cut, "lost OpenCode tool cut")
    if failed or unresolved_shell:
        if not idle and on_failure:
            return None, Observation()
        reject()
    if not idle:
        return None, Observation(call, finished, command=command, results=tuple(results))
    if not reply:
        # The idle marker also closes a delivery for which no assistant
        # step was produced. It cannot supply a successful answer.
        reject()
    return seal(messages, info), Observation(call, finished, reply, command=command, results=tuple(results))
