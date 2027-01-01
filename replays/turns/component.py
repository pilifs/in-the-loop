"""How a turn of Codex or Antigravity ended and what it passed on, read from the events that the client printed.
For Antigravity also how each tool call ended, as the recording keeps it.

The events lie in the worktree that ran the turn and stay there. The run recorded the kind of result and its number of
steps, and Codex wrote its closing message to a file of its own."""
from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace

from factory.clients import agent_client
from factory.clients import agy_client
from factory.clients import tool_steps
import client_events

WATCH = [agent_client, agy_client, tool_steps, client_events]
KEEP = ("subtype",)  # a shortened turn still ends in the same way
OUTSIDE_GIT = True


def lines(path):
    with path.open(errors="replace") as file:  # as the client's output is read: a message may hold other line ends
        return [json.loads(line) for line in file]


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def history():
    listed = subprocess.run(["git", "-C", Path(__file__).parents[2], "worktree", "list", "--porcelain"], capture_output=True, text=True, check=True)
    folders = [Path(line[9:], "llm-dlc/loop-summaries") for line in listed.stdout.splitlines() if line.startswith("worktree ")]
    ended = defaultdict(list)
    summaries = (row for folder in folders for path in folder.glob("*/turns.jsonl") for row in lines(path))
    for n, row in enumerate(summaries):
        if row.get("client") in ("agy", "codex") and row.get("subtype") != "no_result":
            ended[row["session"]].append((datetime.fromisoformat(row["at"]).timestamp(), n, row))

    # A retry can leave two attempts next to a single accounting row. Check uniqueness in both directions
    # before opening any event streams. An attempt still being started may only have its .given.json.
    pairs, matches = [], Counter()
    for path in (p for folder in folders for p in sorted(folder.glob("agent-sessions/attempts/*/*.given.json"))):
        session = path.parent.name
        if session not in ended:
            continue
        turn = path.with_name(path.name.removesuffix(".given.json"))
        try:
            stamp = turn.with_suffix(".jsonl").stat().st_mtime
        except FileNotFoundError:
            continue
        rows = [(n, row) for at, n, row in ended[session] if abs(at - stamp) < 60]
        matches.update(n for n, _ in rows)
        if len(rows) == 1:
            pairs.append((turn, rows[0]))
    for turn, (n, row) in pairs:
        if matches[n] != 1 or not turn.with_suffix(".stderr").is_file():
            continue
        closing = turn.with_suffix(".last.md")
        recorded = {"subtype": row["subtype"], "steps": row["steps"]}
        if closing.is_file() and row["subtype"] == "success":
            recorded["text"] = digest(closing.read_text().strip())
        yield f"{turn.parent.name[:8]} {turn.name}", {
            "client": row["client"], "events": lines(turn.with_suffix(".jsonl")),
            "stderr": turn.with_suffix(".stderr").read_text(errors="replace")[-4000:]}, recorded


def answer(given):
    said, folder = [], Path("/work")
    turn = agent_client.Turn("session", folder, folder / "attempts/1.jsonl", given["client"])
    if given["client"] == "codex":
        for event in given["events"]:
            turn.hear(event)
            said += agent_client.translate(event, "session")
        final, tools = "", {}
    else:
        client = SimpleNamespace(**{**vars(agent_client), "emit": said.append, "bind": lambda *_, **__: None, "root_of": lambda cwd: cwd})
        _, final = agy_client._read_agy_stream(client, given["events"], turn.attempt, "session", folder, "model", "high", 1, None, None, turn,
                                               lambda *_: None)
        steps = (client_events.agy_step(event.get("step_update") or {}) for event in given["events"])
        tools = [step for step in steps if step and step[1] != "ACTIVE"]
        tools = {"tools": tools} if tools else {}
    subtype, text = turn.ending(1, final or (turn.last_text or "").strip(), given["stderr"])
    return {"subtype": subtype, "steps": turn.items, "text": digest(text), "usage": turn.usage, "totals": turn.totals, "commits": turn.commits, "said": said, **tools}


# Only protocol words used by the readers are public. A tool can use any string as a parameter name,
# and an arbitrary payload can itself contain fields called "status", "type" or "client".
TOOLS = {"run_command", "edit_file", "replace_file_content", "multi_replace_file_content", "write_file",
         "write_to_file", "read_file", "view_file"}
KINDS = {
    "tool_name": TOOLS, "name": TOOLS,
    "client": {"codex", "agy"},
    "type": {"thread.started", "turn.started", "turn.completed", "turn.failed", "error", "item.started",
             "item.completed", "agent_message", "command_execution", "file_change", "mcp_tool_call",
             "web_search", "collab_tool_call", "reasoning", "todo_list"},
    "event": {"init", "step_update", "result"},
    "step_type": {"agent_response", "tool", "checkpoint"},
    "state": {"ACTIVE", "DONE", "ERROR", "CANCELED"},
    "status": {"SUCCESS", "ERROR", "FAILED"},
}
NUMBERS = {"step_index", "exit_code", *agent_client.TOKEN_KEYS, *agy_client.AGY_TOKEN_KEYS}
FIELDS = set(KINDS) | NUMBERS | {
    "events", "stderr", "item", "changes", "path", "text", "id", "command", "tool", "query", "server",
    "message", "error", "usage", "init", "conversation_id", "step_update", "text_delta", "tool_info",
    "parameters", "output", "result", "response", "denied_actions", "action", "reason",
}
PARAMETERS = {"StartLine", "CommandLine", "command", "TargetFile", "Path", "file_path", "AbsolutePath"}


def agy_words(output):
    """What agy itself says above a command's output, without the file that it names."""
    said, known = [], (*agy_client.AGY_PREFACE, agy_client.AGY_NOT_RUN)
    for line in agy_client.agy_lines(output) if agy_client.agy_ended(output) else ():
        said.append(next((own for own in known if line.startswith(own)), line))
        if agy_client.agy_ended(line):
            break
    return said


def public(given):
    """Keep protocol structure and replace both user text and user-supplied field names with stand-ins."""
    names, keys = {}, {}
    traits = {"git commit": agent_client.PLAIN_COMMIT, "please run /login": agent_client.SIGN_IN_WORDS,
              "permission denied": agy_client._DENIAL_PAT}

    def stand_in(key, value, private=False):
        if isinstance(value, dict):
            fields = PARAMETERS if private else FIELDS
            return {k if k in fields else keys.setdefault(k, f"field {len(keys) + 1}"): stand_in(k, v, private or k == "parameters")
                    for k, v in value.items()}
        if isinstance(value, list):
            return [stand_in(key, v, private) for v in value]
        if type(value) in (int, float) and (private or key not in NUMBERS):
            return type(value)((value > 0) - (value < 0))
        if not isinstance(value, str) or not value:
            return value
        if not value.strip():
            return " "
        if not private and value in KINDS.get(key, ()):
            return value
        text = " ".join([names.setdefault(value, f"text {len(names) + 1}"), *(words for words, pattern in traits.items() if pattern.search(value))])
        return "\n".join([*(agy_words(value) if key == "output" and not private else ()), text])
    return stand_in("", given)
