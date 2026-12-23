"""How a turn of Codex or Antigravity ended and what it passed on, read from the events that the client printed.

The events lie in the worktree that ran the turn and stay there. The run recorded the kind of result and its number of
steps, and Codex wrote its closing message to a file of its own."""
from collections import defaultdict
from datetime import datetime
import hashlib
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace

import agent_client
import agy_client

WATCH = [agent_client, agy_client]


def lines(path):
    with path.open(errors="replace") as file:  # as the client's output is read: a message may hold other line ends
        return [json.loads(line) for line in file]


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def history():
    listed = subprocess.run(["git", "-C", Path(__file__).parents[2], "worktree", "list", "--porcelain"], capture_output=True, text=True, check=True)
    folders = [Path(line[9:], "llm-dlc/loop-summaries") for line in listed.stdout.splitlines() if line.startswith("worktree ")]
    ended = defaultdict(list)
    for row in (row for folder in folders for path in folder.glob("*/turns.jsonl") for row in lines(path)):
        if row["client"] != "claude" and row["subtype"] != "no_result":
            ended[row["session"]].append((datetime.fromisoformat(row["at"]).timestamp(), row))
    for path in (p for folder in folders for p in sorted(folder.glob("agent-sessions/attempts/*/*.given.json"))):
        turn = path.with_name(path.name.replace(".given.json", ""))
        rows = [row for at, row in ended[path.parent.name] if abs(at - turn.with_suffix(".jsonl").stat().st_mtime) < 60]
        if len(rows) == 1:
            row, closing = rows[0], turn.with_suffix(".last.md")
            recorded = {"subtype": row["subtype"], "steps": row["steps"]}
            if closing.is_file() and row["subtype"] == "success":
                recorded["text"] = digest(closing.read_text().strip())
            yield f"{path.parent.name[:8]} {turn.name}", {
                "client": row["client"], "events": lines(turn.with_suffix(".jsonl")),
                "stderr": turn.with_suffix(".stderr").read_text(errors="replace")[-4000:]}, recorded


def answer(given):
    said, folder = [], Path("/work")
    turn = agent_client.Turn("session", folder, folder / "attempts/1.jsonl", given["client"])
    if given["client"] == "codex":
        for event in given["events"]:
            turn.hear(event)
            said += agent_client.translate(event, "session")
        final = ""
    else:
        client = SimpleNamespace(**{**vars(agent_client), "emit": said.append, "bind": lambda *_, **__: None, "root_of": lambda cwd: cwd})
        _, final = agy_client._read_agy_stream(client, given["events"], turn.attempt, "session", folder, "model", "high", 1, None, None, turn,
                                               lambda *_: None)
    subtype, text = turn.ending(1, final or (turn.last_text or "").strip(), given["stderr"])
    return {"subtype": subtype, "steps": turn.items, "text": digest(text), "usage": turn.usage, "totals": turn.totals, "commits": turn.commits, "said": said}


def public(given):
    """The same turn with a stand-in for everything that was said, run or named in it."""
    names = {}

    def stand_in(key, value):
        if isinstance(value, dict):
            return {k: stand_in(k, v) for k, v in value.items()}
        if isinstance(value, list):
            return [stand_in(key, v) for v in value]
        if not isinstance(value, str) or not value.strip() or key in ("type", "event", "step_type", "state", "status", "client"):
            return value
        traits = {"git commit": agent_client.PLAIN_COMMIT, "please run /login": agent_client.SIGN_IN_WORDS, "permission denied": agy_client._DENIAL_PAT}
        return " ".join([names.setdefault(value, f"text {len(names) + 1}"), *(words for words, pattern in traits.items() if pattern.search(value))])
    return stand_in("", given)
