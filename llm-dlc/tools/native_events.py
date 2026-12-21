"""Translate native lifecycle hooks into private application events and read one stream.

The hook itself is a declaration. No prompt supply, model use, managed leg or
job ownership follows from it. Only explicit IDs can connect two observations.
"""
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import secrets
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "engine/python"))
from itl_events import event, identity


_COMMON = dict(SessionStart="SessionStarted", PreToolUse="ToolStarted", PostToolUse="ToolFinished",
               Stop="TurnStopped")
_INTERACTIVE = dict(**_COMMON, UserPromptSubmit="PromptSubmitted", Interrupt="TurnInterrupted",
                    SubagentStart="SubagentStarted", SubagentStop="SubagentStopped",
                    PreCompact="CompactionStarted", PostCompact="CompactionFinished", SessionEnd="SessionEnded")
HOOKS = dict(codex=dict(**_INTERACTIVE, PreModelRequest="ModelStarted", PostModelRequest="ModelFinished"),
             claude=dict(**_INTERACTIVE, PostToolUseFailure="ToolFinished", StopFailure="TurnFailed"),
             agy=dict(**_COMMON, PreInvocation="ModelStarted", PostInvocation="ModelFinished"))
SOURCES = {"native/" + client: client for client in HOOKS}
_MODES = ("startup", "resume", "clear", "compact", "fork", "unknown")
_TOOL = {
    "Bash": "command_execution", "PowerShell": "command_execution", "run_command": "command_execution",
    "manage_task": "manage_task",
    "Read": "file_read", "read_file": "file_read", "view_file": "file_read",
    "Grep": "file_read", "Glob": "file_read", "Edit": "file_change", "Write": "file_change",
    "MultiEdit": "file_change", "NotebookEdit": "file_change", "apply_patch": "file_change",
    "edit_file": "file_change", "write_file": "file_change", "write_to_file": "file_change",
    "replace_file_content": "file_change", "multi_replace_file_content": "file_change",
    "WebSearch": "web_search", "call_mcp_tool": "mcp_tool_call",
}
_STATUSES = ("completed", "failed", "cancelled", "unknown")
_END = {"TurnInterrupted": "interrupted", "TurnStopped": "stopped", "TurnFailed": "failed"}


def _id(value):
    return isinstance(value, str) and re.fullmatch("[a-f0-9]{32}", value) is not None


def _handle(value):
    return isinstance(value, str) and 0 < len(value) <= 512 and value.isprintable() and bool(value.strip())


def _opaque(*parts):
    raw = json.dumps(parts, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(b"itl-native/v1\0" + raw).hexdigest()[:32]


def _status(client, hook, category, payload):
    # A post-hook can describe an unsuccessful command. Never parse output text.
    if hook == "PostToolUseFailure":
        return "cancelled" if payload.get("is_interrupt") is True else "failed"
    if client == "agy":
        error = payload.get("error")
        if isinstance(error, str):
            return "failed" if error else "completed"
    result = payload.get("tool_response")
    if client != "agy" and isinstance(result, dict):
        if category == "command_execution" and type(result.get("exit_code")) is int:
            return "failed" if result["exit_code"] else "completed"
        if category == "mcp_tool_call" and type(result.get("isError")) is bool:
            return "failed" if result["isError"] else "completed"
    return "unknown"


def _key(invocation, kind, data):
    return _opaque("event", invocation, kind, data)


def make_event(client, invocation, payload):
    """Return one appendable event, or None for an unrecognized or malformed hook.

    A stable observation deduplicates on identical delivery. A conflicting
    observation has its own key so a replay can withhold ambiguous links.
    Boundaries without a stable occurrence ID remain separate deliveries.
    """
    if not isinstance(client, str) or client not in HOOKS or not _id(invocation) or not isinstance(payload, dict):
        return None
    agy = client == "agy"
    name = payload.get("hookEventName" if agy else "hook_event_name")
    kind = HOOKS[client].get(name) if isinstance(name, str) else None
    if not kind:
        return None
    sid = payload.get("conversationId" if agy else "session_id")
    agent = None if agy else payload.get("agent_id")
    # Codex and Claude can share the parent's session ID with a subagent.
    if agent is not None and not _handle(agent):
        return None
    if kind.startswith("Subagent") and not agent:
        return None
    session = _opaque("session", client, invocation, sid, agent) if _handle(sid) else None
    tid = None if agy else payload.get("turn_id")
    if tid is not None and not _handle(tid):
        return None
    turn = _opaque("turn", session, tid) if session and tid else None
    data = dict(session=session, turn=turn)
    stable = turn
    if kind in ("SessionStarted", "SessionEnded"):
        stable = None
        if kind == "SessionStarted":
            mode = payload.get("source")
            data["mode"] = mode if mode in _MODES else "unknown"
    elif kind.startswith("Subagent"):
        stable = session
    elif kind.startswith("Compaction"):
        stable = None
        trigger = payload.get("trigger")
        data["trigger"] = trigger if trigger in ("auto", "manual") else "unknown"
    elif kind.startswith("Model"):
        # A turn can contain several attempts. A turn ID alone cannot
        # pair a retry with a start or deduplicate repeated outcomes.
        number = payload.get("invocationNum") if agy else None
        stable = session and type(number) is int and 0 <= number < 2**63
        data["modelCall"] = _opaque("model", session, number) if stable else None
        if client == "codex" and kind == "ModelFinished":
            status = payload.get("status")
            data["status"] = status if status in _STATUSES else "unknown"
    elif kind.startswith("Tool"):
        tool = payload.get("toolCall") if agy else payload
        if not isinstance(tool, dict):
            return None
        raw = tool.get("name" if agy else "tool_name")
        if not _handle(raw):
            return None
        category = _TOOL.get(raw, "mcp_tool_call" if raw.startswith("mcp_") else "other")
        handle = tool.get("id" if agy else "tool_use_id")
        stable = session and _handle(handle)
        data.update(tool=category, call=_opaque("tool", session, turn, handle) if stable else None)
        if kind == "ToolFinished":
            data["status"] = _status(client, name, category, payload)
    if not stable:
        data["delivery"] = secrets.token_hex(16)
    return event("native/" + client, _key(invocation, kind, data), kind, data, inputs=[invocation])


def _read(row, client):
    invocation, = row["inputs"]
    data, kind = row["data"], row["kind"]
    if (not _id(invocation) or not isinstance(data, dict) or kind not in HOOKS[client].values()
            or type(row["version"]) is not int or row["version"] != 1):
        raise ValueError
    session, turn = data["session"], data["turn"]
    keys = {"session", "turn"}
    if ((session is not None and not _id(session))
            or (turn is not None and (not session or not _id(turn) or client == "agy"))):
        raise ValueError
    stable = turn
    if kind in ("SessionStarted", "SessionEnded"):
        stable = None
        if kind == "SessionStarted":
            keys.add("mode")
            if data["mode"] not in _MODES:
                raise ValueError
    elif kind.startswith("Subagent"):
        stable = session
    elif kind.startswith("Compaction"):
        keys.add("trigger")
        stable = None
        if data["trigger"] not in ("auto", "manual", "unknown"):
            raise ValueError
    elif kind.startswith("Model"):
        keys.add("modelCall")
        stable = data["modelCall"]
        if client == "codex":
            if stable is not None:
                raise ValueError
            if kind == "ModelFinished":
                keys.add("status")
                if data["status"] not in _STATUSES:
                    raise ValueError
    elif kind.startswith("Tool"):
        keys.update(("tool", "call"))
        stable = data["call"]
        if data["tool"] not in _TOOL.values() and data["tool"] != "other":
            raise ValueError
        if kind == "ToolFinished":
            keys.add("status")
            if data["status"] not in _STATUSES:
                raise ValueError
    if stable is None:
        keys.add("delivery")
        if not _id(data["delivery"]):
            raise ValueError
    elif not _id(stable) or not session:
        raise ValueError
    if (data.keys() != keys or row["key"] != _key(invocation, kind, data)
            or row["id"] != identity(row["source"], row["key"])):
        raise ValueError
    return invocation, dict(event=row["id"], kind=kind, **data)


def _links(report):
    turns, calls = defaultdict(list), defaultdict(list)
    for item in report["events"]:
        kind = item["kind"]
        if item["turn"]:
            turns[item["turn"]].append(item)
        elif kind in _END or kind == "PromptSubmitted":
            report["gaps"].append(dict(event=item["event"], reason="turn unavailable"))
        if kind.startswith("Tool"):
            # A missing handle never pairs, even when there is only one candidate.
            calls[item["call"], item["event"] if item["call"] is None else None].append(item)
    for turn, items in turns.items():
        prompts = [i["event"] for i in items if i["kind"] == "PromptSubmitted"]
        ends = [i for i in items if i["kind"] in _END]
        state = "conflict" if len(ends) > 1 or len(prompts) > 1 else _END[ends[0]["kind"]] if ends else "open"
        terminal = ends[0]["event"] if len(ends) == 1 else None
        report["turns"].append(dict(turn=turn, state=state, prompt=prompts[0] if len(prompts) == 1 else None,
                                    stop=terminal if state == "stopped" else None,
                                    interruption=terminal if state == "interrupted" else None,
                                    failure=terminal if state == "failed" else None))
        if state == "conflict":
            report["gaps"].extend(dict(event=i["event"], reason="conflicting turn boundaries") for i in ends)
    for items in calls.values():
        first = items[0]
        starts = [i for i in items if i["kind"] == "ToolStarted"]
        ends = [i for i in items if i["kind"] == "ToolFinished"]
        conflict = len(starts) > 1 or len(ends) > 1 or len({(i["tool"], i["turn"]) for i in items}) > 1
        state = "conflict" if conflict else "unmatched" if not starts else "open" if not ends else "paired"
        report["tools"].append(dict(tool=first["tool"] if not conflict else None,
                                    call=first["call"], turn=first["turn"] if not conflict else None,
                                    state=state, start=starts[0]["event"] if starts and not conflict else None,
                                    finish=ends[0]["event"] if ends and not conflict else None,
                                    status=ends[0]["status"] if ends and not conflict else "unknown"))
        if state != "paired":
            report["gaps"].extend(dict(event=i["event"], reason="tool " + state) for i in items)


def project(rows, *, on_gap=None):
    """One report per client, ITL invocation and observed scope, in first-seen order.

    Keep unknown session IDs at process scope only. The event list retains
    all conflicting observations. Exclude the disputed links from summaries.
    """
    reports, seen = {}, set()
    for row in rows:
        client = SOURCES.get(row["source"])
        if not client:
            continue
        try:
            invocation, item = _read(row, client)
        except (KeyError, ValueError, TypeError):
            if on_gap is None:
                raise ValueError("invalid native observation") from None
            on_gap(row)
            continue
        if item["event"] in seen:
            continue
        seen.add(item["event"])
        scope = invocation, client, item["session"]
        if scope not in reports:
            reports[scope] = dict(client=client, invocation=invocation, session=item["session"],
                                  events=[], turns=[], tools=[], gaps=[])
        reports[scope]["events"].append(item)
    for report in reports.values():
        _links(report)
    return list(reports.values())
