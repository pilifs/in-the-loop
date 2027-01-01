"""Two Claude hooks. Submission also sees timers, so it can never issue a message."""
from __future__ import annotations

import json
import os
import re
import sys

from engine.python import itl_work as itl
from factory.base.problem import Problem
from factory.rules.pair_dispatch import decode, require
from factory.services import dispatch_groups as groups
from factory.services.dispatch_approval import executable
from factory.services.dispatch_delivery import Deliveries
from factory.services.dispatch_installation import connect
from factory.services.dispatch_permission import endorse
from factory.services.dispatch_list import NUMBER as LIST

DISPLAY = rf"(?:{groups.NUMBER}|{LIST}|today|blanket|B{groups.NUMBER})"
from factory.services.dispatch_routes import offer
from factory.services.pair_dispatch import roster, still_current


def recognize(record):
    if not isinstance(record, dict) or record.get("hook_event_name") != "UserPromptSubmit":
        return None
    prompt = record.get("prompt")
    if not isinstance(prompt, str) or len(prompt) > 512:
        return None
    if prompt in ("dispatch-close", "/dispatch-close"):
        return "close", ""
    if match := re.fullmatch(rf"dispatch-show ({DISPLAY})", prompt):
        return "show", match[1]
    word = prompt.removeprefix("dispatch-approve ")
    if word != prompt and groups.SELECTOR.fullmatch(word):
        return "approve", word
    return None


def check_sender(d, session, word):
    group, _ = groups.frozen(d, word.split("-")[0])
    origin = group["origin"]
    entries, _ = roster(d.work, [origin["name"]])
    by, _, caller = entries[0]
    still_current(by, origin)
    require(caller == itl.agent("claude", session) and by["role"] == "actions", f"only the window of {origin['name']} can approve")


def answer(d, session, command):
    action, word = command
    if action == "show" and (word == "blanket" or word.startswith("B")):
        from factory.services.dispatch_blanket_audit import report
        return "\n".join(report(Deliveries(d), itl.agent("claude", session), word))
    if action == "show" and word == "today":
        from factory.services.dispatch_history import today
        return "\n".join(today(d, itl.agent("claude", session)))
    if action == "close" or (action == "show" and word.startswith("L")):
        from factory.services import dispatch_list as lists, dispatch_permission as permission
        from factory.services.pair_dispatch import guards
        _, who, snapshot = permission.origin(d)
        require(who == itl.agent("claude", session), "only the actions window can use this command")
        if action == "close":
            permission.close_both(d, guards(snapshot))
            return "Chat, standing and blanket permissions closed. Nothing sent."
        lines = lists.describe(d, lists.frozen(d, word), full=False)
        lines.append(f"Full frozen pages in your terminal · {executable(d)} show {word}")
        return "\n".join(lines)
    check_sender(d, session, word)
    if action == "show":
        return "\n".join(groups.listing(d, word))
    return f"Nothing sent. Type /dispatch-approve {word} or use your terminal.\n{executable(d)} approve {word}"


def expansion(record):
    if not isinstance(record, dict) or record.get("hook_event_name") != "UserPromptExpansion":
        return None
    name = record.get("command_name")
    if record.get("expansion_type") != "slash_command" or name not in ("dispatch-approve", "dispatch-show"):
        return None
    word = record.get("command_args")
    action = name.removeprefix("dispatch-")
    require(isinstance(word, str) and len(word) <= 480, "invalid command arguments")
    if action == "show":
        require(re.fullmatch(DISPLAY, word), "use /dispatch-show GROUP")
    else:
        require(groups.SELECTOR.fullmatch(word), "use /dispatch-approve GROUP-all or GROUP-N,M")
    require(record.get("command_source") in ("projectSettings", "userSettings")
            and record.get("prompt") == f"/{name} {word}"
            and record.get("prompt_id") and isinstance(record["prompt_id"], str)
            and record.get("session_id") and record["session_id"] == os.environ.get("CLAUDE_CODE_SESSION_ID")
            and re.fullmatch(r"claude-code_[\w.-]+_harness", os.environ.get("AI_AGENT", ""))
            and os.environ.get("CLAUDE_PROJECT_DIR")
            and os.environ.get("CLAUDE_CODE_SESSION_ATTENDED") == "1"
            and os.environ.get("CLAUDE_CODE_ENTRYPOINT") == "cli",
            f"only the Claude command hook in an attended window can handle this. Nothing sent. "
            f"Use /usr/local/lib/itl-pairs/dispatch {action} {word}")
    return word


def approve(d, session, word, request):
    check_sender(d, session, word)
    desk = Deliveries(d)
    docs, prior, raw = groups.prepare(d, word)
    if not docs:
        groups.recover(desk, prior, chat_only=True)
        return {"decision": "block", "reason": "\n".join(["Nothing new to approve.", *groups.receipts(desk, prior, concise=True)])}
    try:
        payload, signature = endorse(d, raw, session, request)
    except Problem as exc:
        return {"decision": "block", "reason": f"{exc}. Nothing sent.\n{executable(d)} approve {word}"}
    batches = groups.release(d, word, payload, signature)
    from factory.services.dispatch_wait import needs_watch, watch_line
    lines, instructions, watch = [], [], False
    for number, batch in batches:
        lines.extend(t for t in offer(desk, batch) if not t.startswith("Paste for "))
        rows = desk.status(batch)
        watch |= needs_watch(rows)
        if any(row["route"] == "relay" and row["state"] == "waiting" and row["availability"] == "open"
               for row in rows):
            instructions.append(f"{executable(d)} relay {batch}")
    if watch:
        instructions.append("Keep one background wait running. Restart when requested. " + watch_line(d))
    lines.extend(groups.receipts(desk, prior + batches, concise=True))
    result = "\n".join(lines)
    if not instructions:
        return {"decision": "block", "reason": result}
    note = ("Run any landing wait below in the background. Pass on only neutral notices from relay commands.\n"
            + "\n".join(instructions))
    return dict(systemMessage=result, hookSpecificOutput=dict(hookEventName="UserPromptExpansion",
                                                              additionalContext=note, suppressOriginalPrompt=True))


def hook():
    """Emit only a direct answer or relay directions. Never store the input prompt."""
    try:
        record = decode(sys.stdin.buffer.read(1024 * 1024))
    except Problem:
        return 0
    try:
        command = recognize(record)
        word = expansion(record)
        if word and record["command_name"] == "dispatch-show":
            result = dict(decision="block", reason=answer(connect(), record["session_id"], ("show", word)))
        elif word:
            result = approve(connect(), record["session_id"], word, record["prompt_id"])
        elif command:
            response = answer(connect(), record["session_id"], command)
            if command[0] == "close":
                result = dict(systemMessage=response, hookSpecificOutput=dict(
                    hookEventName="UserPromptSubmit",
                    additionalContext=response + " Confirm this in one sentence. Do not schedule any work."))
            else:
                result = dict(decision="block", reason=response)
        else:
            return 0
    except Problem as exc:
        result = dict(decision="block", reason=str(exc) + ". Check the group before continuing.")
    except (itl.WorkError, OSError, TypeError, KeyError, ValueError):
        result = dict(decision="block", reason="Dispatcher unavailable. Check the group before continuing.")
    print(json.dumps(result, ensure_ascii=False))
    return 0
