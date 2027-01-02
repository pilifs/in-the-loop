"""What a turn cost, with one meaning for every client.

A client says what a turn cost in the result event its turn ends with, and the two clients mean different things by
the same field (`total_cost_usd`): Claude Code gives **the session's running total**, which it carries over a resume
(session 2dca147d read $225, $409 and $514 at the ends of three runs, of which the third run's own share was about
$105), and the Codex binding (agent_client.py) gives **the turn's own cost**, priced from the thread's log. Until
2026-12-04 the loop printed that figure as it came, and whoever added the lines up counted a continued Claude session
many times over.

Every turn is now recorded once, here, as two figures that mean the same for every client:

    turnUsd      what this turn cost by itself (None when nobody can say)
    sessionUsd   the session's running total once the turn has ended

with `basis`, which says how the turn's own cost was found:

    new-session        the session's first turn: its total is the turn's
    ledger             the client's total, less the total this ledger last recorded for the session
    cost-state         the client's total, less the last cost state the session's transcript held when the turn began:
                       a session this ledger had not seen yet, or one that had turns outside any loop since
    counter-restarted  the client's total fell below the last one on record, so the client began a new count: the
                       total is the turn's
    client-turn        the client reported the turn's own cost (Codex)
    no-earlier-total   unknown: a session that was resumed, with no earlier total of it on record anywhere
    no-cost            unknown: the client reported no cost for this turn
    no-result          unknown: the turn ended with no result event (it was ended from outside, or its client died)

Two files hold the rows (`turn-cost/v1`, one JSON object a line), and neither is committed:

    llm-dlc/loop-summaries/agent-sessions/costs/SESSION.jsonl   every turn of one session, across the runs that
                                                                continued it: where the total before a turn comes from
    RUN_DIRECTORY/turns.jsonl                                   every turn of one run, whatever its session: what the
                                                                run cost is the sum of its `turnUsd`

`account` is the one writer. The loop's display calls it when a turn's result arrives (loop-common.sh), and the
watcher's assessment of a cycle calls it again for the same events (single_run.py): a row is found again by the key
of its event, so a turn is counted once whoever comes first.

A row also says where the turn's time went, when someone measured it (`split`, turn-split/v1: the turn's seconds
in tests, in waits on the job queue, and in the rest, which add up to the turn): the loop's display measures a
Claude Code turn as its events arrive (TurnClock), and the Codex binding reads a turn's calls off the thread's log
when the turn ends. `spent` adds the measured turns up, and says how many were not measured.

    python3 llm-dlc/tools/session_costs.py run RUN_DIRECTORY [--json]     a run's turns and what they add up to
    python3 llm-dlc/tools/session_costs.py log LOOP_LOG [--client claude|codex] [--json]
                                                                          the `turn done` lines of a loop.log, each
                                                                          with the meaning its figure has
    python3 llm-dlc/tools/session_costs.py closed STREAM                  exit 0 if the agent had closed the turn that a
                                                                          file of events holds, 1 if not

A `turn done` line written before 2026-12-04 carries one figure and no word of what it means. `log` says which
meaning each line has, from the client (given, or read from the run's watch.json beside the log), and gives the turns'
own costs: for Claude Code the rise from the line before, and nothing for the first line of a session it cannot see
the start of. With no client it adds nothing up and says so.

Standard library only: the loop's display imports this file from a checkout that may hold little else.
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import math
import mmap
import os
import re
import shlex
import sys
import time
from pathlib import Path

SCHEMA = "turn-cost/v1"
EPSILON = 0.00005  # half a hundredth of a cent: two totals closer than this are the same total
SESSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")
UNKNOWN = ("no-earlier-total", "no-cost", "no-result")
SAID = {"new-session": "", "ledger": "", "client-turn": "",
        "cost-state": "counted from the session's last recorded cost state",
        "counter-restarted": "the client began a new count",
        "no-earlier-total": "no earlier total of this session is on record",
        "no-cost": "the client reported none", "no-result": "the turn ended with no result"}


def state_dir(root: str | Path) -> Path:
    """Where the sessions' own records are kept, as agent_client.py keeps a Codex session's binding."""
    return Path(os.environ.get("AGENT_CLIENT_STATE") or Path(root) / "llm-dlc" / "loop-summaries" / "agent-sessions")


def ledger_path(root: str | Path, session: str) -> Path | None:
    return state_dir(root) / "costs" / f"{session}.jsonl" if isinstance(session, str) and SESSION.fullmatch(session) else None


def journal_path(run_dir: str | Path) -> Path:
    return Path(run_dir) / "turns.jsonl"


def transcript(root: str | Path, session: str) -> Path:
    """Where Claude Code keeps a session of this checkout (as feature-loop.sh's project_dir and run_common.transcript)."""
    projects = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    return projects / re.sub(r"[^A-Za-z0-9]", "-", os.path.abspath(root)) / f"{session}.jsonl"


def rows_of(path: Path | None) -> list[dict]:
    try:
        lines = path.read_text().splitlines() if path else []
    except OSError:
        return []
    rows = []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue  # a line cut off by a crash is no row
        if isinstance(row, dict) and row.get("schema") == SCHEMA:
            rows.append(row)
    return rows


def last_cost_state(path: Path, limit: int | None = None, below: float | None = None) -> float | None:
    """The total of the last cost state a Claude Code transcript holds in its first LIMIT bytes (all of it when none
    is given), and under BELOW when that is given. The client writes one (`"type":"cost-state"`, with
    `totalCostUSD`) when a session stops, and counts on from it when the session is resumed."""
    try:
        size = path.stat().st_size
        if not size:
            return None
        with open(path, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as m:
            end = min(size, limit) if limit is not None else size
            for _ in range(200):  # the states are few and rise: the last that fits is at most a few back
                at = max(m.rfind(b'"type":"cost-state"', 0, end), m.rfind(b'"type": "cost-state"', 0, end))
                if at < 0:
                    return None
                start = m.rfind(b"\n", 0, at) + 1
                stop = m.find(b"\n", at)
                stop = size if stop < 0 else stop
                end = start
                if limit is not None and stop > limit:
                    continue  # a line the turn itself was writing as it began
                try:
                    total = json.loads(m[start:stop]).get("totalCostUSD")
                except (ValueError, AttributeError):
                    continue
                if isinstance(total, (int, float)) and not isinstance(total, bool) and (below is None or total < below - EPSILON):
                    return float(total)
    except (OSError, ValueError):
        return None
    return None


def number(value) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) else None


def key_of(event: dict, kind: str | None = None, cycle=None) -> str:
    """One result event, whoever reads it: the loop's display as it arrives, the watcher from the turn's file. The
    whole event is the key, with the turn it ended, so two turns are one row only if they said the very same thing
    (a real client's events never do: each carries its own id, or its attempt's file)."""
    named = [event, kind or "", "" if cycle in (None, "") else str(cycle)]
    return hashlib.sha256(json.dumps(named, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()[:32]


def client_total(rows: list[dict]) -> float | None:
    """The client's own running count as the ledger last saw it (a client that reports the session's total)."""
    for row in reversed(rows):
        if row.get("clientTotalUsd") is not None:
            return row["clientTotalUsd"]
    return None


def session_total(rows: list[dict]) -> float | None:
    for row in reversed(rows):
        if row.get("sessionUsd") is not None:
            return row["sessionUsd"]
    return None


def before(root: str | Path, session: str | None, client: str | None = None, *, fresh: bool = False) -> dict:
    """What is on record of a session's total as a turn begins, for `account` to count the turn from: taken before
    the client writes anything, so that nothing of the turn itself is in it."""
    client = client or "claude"
    seen = {"session": session, "client": client, "fresh": bool(fresh)}
    if client != "claude" or not session:
        return seen
    path = transcript(root, session)
    try:
        size = path.stat().st_size
    except OSError:
        size = 0
    seen["transcriptBytes"] = size
    state = last_cost_state(path, limit=size) if size else None
    if state is not None:
        seen["stateUsd"] = state
    if not size and not rows_of(ledger_path(root, session)):
        seen["fresh"] = True  # no transcript and no row: the session begins with this turn
    return seen


def reckon(event: dict, rows: list[dict], *, root: str | Path = ".", client: str | None = None, seen: dict | None = None,
           fresh: bool = False) -> dict:
    """The two figures of one result event, given the session's rows so far. Nothing is written."""
    seen = seen or {}
    session = event.get("session_id") or seen.get("session")
    client = event.get("client") or client or seen.get("client") or "claude"
    own_given = "turn_cost_usd" in event
    reported = number(event.get("turn_cost_usd") if own_given else event.get("total_cost_usd"))
    means = "turn" if own_given or client in ("codex", "agy") else "session-total"
    earlier = session_total(rows)
    row = {"session": session, "client": client, "turnUsd": None, "sessionUsd": earlier, "reportedUsd": reported,
           "reportedMeans": means if reported is not None else None}
    if reported is None:
        return {**row, "basis": "no-result" if event.get("subtype") == "no_result" else "no-cost"}
    if means == "turn":
        return {**row, "turnUsd": round(reported, 6), "sessionUsd": round((earlier or 0.0) + reported, 6), "basis": "client-turn"}
    row["clientTotalUsd"] = round(reported, 6)
    counted = client_total(rows)
    state = number(seen.get("stateUsd"))
    is_fresh = bool(fresh or seen.get("fresh"))
    if state is None and counted is None and not is_fresh and not seen and session:
        # Nobody looked as the turn began (the watcher reading a turn's file after the display failed): the transcript
        # as it is now, less the state the turn itself left.
        state = last_cost_state(transcript(root, session), below=reported)
    known = [(counted, "ledger"), (state, "cost-state")]
    known = [(value, name) for value, name in known if value is not None]
    if not known:
        if is_fresh:
            return {**row, "turnUsd": round(reported, 6), "sessionUsd": round(reported, 6), "basis": "new-session"}
        return {**row, "sessionUsd": round(reported, 6), "basis": "no-earlier-total"}
    base, basis = max(known, key=lambda pair: pair[0])
    if counted is not None and base <= counted + EPSILON:
        base, basis = counted, "ledger"
    if reported + EPSILON < base:
        own, basis, outside = reported, "counter-restarted", 0.0
    else:
        own = max(0.0, reported - base)
        outside = base - counted if counted is not None and base > counted + EPSILON else 0.0
    total = (earlier if earlier is not None else base) + outside + own
    row.update(turnUsd=round(own, 6), sessionUsd=round(total, 6), basis=basis)
    if outside:
        row["outsideUsd"] = round(outside, 6)  # spent in the session since the ledger's last row, by no turn of a loop
    return row


class locked:
    """One writer at a time to a file of rows."""

    def __init__(self, path: Path):
        self.path = path

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.handle = open(self.path, "a+b")
        fcntl.flock(self.handle, fcntl.LOCK_EX)
        return self.handle

    def __exit__(self, *exc):
        fcntl.flock(self.handle, fcntl.LOCK_UN)
        self.handle.close()


def write_row(handle, row: dict) -> None:
    """Add a row to a locked file of rows. What a crash has cut off there stays as it is, and the row gets a line of its own."""
    line = json.dumps(row, sort_keys=True).encode() + b"\n"
    if handle.seek(0, os.SEEK_END):
        handle.seek(-1, os.SEEK_END)
        if handle.read(1) != b"\n":
            line = b"\n" + line
    handle.write(line)
    handle.flush()


def append(path: Path, row: dict) -> dict:
    """Add a row to a file of rows unless one with its key is there; the row the file then holds."""
    with locked(path) as handle:
        for old in rows_of(path):
            if old.get("key") == row["key"]:
                return old
        write_row(handle, row)
    return row


def account(root: str | Path, event: dict, *, run_dir: str | Path | None = None, seen: dict | None = None,
            fresh: bool = False, client: str | None = None, kind: str | None = None, cycle=None,
            split: dict | None = None) -> dict:
    """Record what one turn cost, from its result event: in the session's ledger, and in the run's own file when the
    turn is a run's. The same event gives the same row however often it is given. SPLIT: where the turn's time
    went (tests, waits on jobs, the rest), as whoever watched the turn measured it (TurnClock, below), unless the
    event carries one of its own (`split`, which the Codex binding reads off the thread's log); kept in the row. A
    row recorded by someone who did not watch the turn has none, which says "not measured"."""
    key = key_of(event, kind, cycle)
    session = event.get("session_id") or (seen or {}).get("session")
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    split = event.get("split") if isinstance(event.get("split"), dict) else split
    extra = {"schema": SCHEMA, "key": key, "at": stamp,
             **({"run": Path(run_dir).name} if run_dir else {}), **({"kind": kind} if kind else {}),
             **({"cycle": str(cycle)} if cycle not in (None, "") else {}),
             **({"split": split} if isinstance(split, dict) and split.get("schema") == SPLIT_SCHEMA else {}),
             **{name: event[field] for name, field in (("steps", "num_turns"), ("durationMs", "duration_ms"), ("subtype", "subtype"))
                if event.get(field) is not None}}
    ledger = ledger_path(root, session)
    if ledger is None:
        row = {**extra, **reckon(event, [], root=root, client=client, seen=seen or {"session": None}, fresh=fresh)}
    else:
        with locked(ledger) as handle:
            rows = rows_of(ledger)
            row = next((r for r in rows if r.get("key") == key), None)
            if row is None:
                row = {**extra, **reckon(event, rows, root=root, client=client, seen=seen, fresh=fresh)}
                write_row(handle, row)
    if run_dir:
        # The run's own copy says which run and which of its turns, whoever recorded the session's row first.
        append(journal_path(run_dir), {**row, **{k: extra[k] for k in ("run", "kind", "cycle") if k in extra}})
    return row


def missing(root: str | Path, session: str | None, client: str | None = None, *, run_dir: str | Path | None = None,
            kind: str | None = None, cycle=None) -> dict:
    """A turn that ended with no result event: what it cost is not known, and it is counted as a turn all the same."""
    event = {"session_id": session, "client": client or "claude", "subtype": "no_result",
             "uuid": f"no-result-{time.time_ns()}-{os.getpid()}"}
    return account(root, event, run_dir=run_dir, client=client, kind=kind, cycle=cycle, seen={"session": session, "client": client})


def turn_end(path: str | Path | None) -> tuple[list[dict], str | None]:
    """What a finished turn's stream says of its end, read once: every result event in order (there can be more than one), and the
    agent's closing message. There is one only if the turn had closed: the agent spoke last, and no call of its own was still out.
    The loop asks for it when a client reports an error (feature-loop.sh, turn_closed), and the watcher reports the same words.
    Neither if the file can't be read to its end."""
    results, closing, out, answered = [], None, set(), True
    try:
        # Only a line break ends an event, since a text may hold U+2028. A file that was cut off in the middle of a character
        # costs its last event alone.
        with open(path or "", encoding="utf-8", errors="replace", newline="\n") as stream:
            for line in stream:
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(event, dict):
                    continue
                if event.get("type") == "result":
                    results.append(event)
                if event.get("parent_tool_use_id"):
                    continue  # a child's messages belong to the call that started it
                if event.get("client") == "codex":
                    answered = False  # agent_client.translate passes on no answer to a call: the agent's next message stands for it
                if (blocks := own_blocks(event)) is not None:
                    said = []
                    for block in blocks:
                        if block.get("type") == "tool_use":
                            out.add(str(block.get("id")))
                        elif block.get("type") == "tool_result":
                            out.discard(str(block.get("tool_use_id")))
                        if (event["type"], block.get("type")) == ("assistant", "text") and isinstance(block.get("text"), str):
                            said.append(block["text"])
                        else:
                            said.clear()
                    closing = "\n".join(text for text in said if text.strip()).strip() or None
    except OSError:
        return [], None
    return results, None if out and answered else closing


def own_blocks(event: dict) -> list[dict] | None:
    """The blocks of a message between an agent and its tools. None for any other event, and for a message that the client wrote there
    about an error of its own. Claude Code marks that one, as agent_client.turn_sign_in reads it too, and our wrapper of the other
    clients marks the text."""
    message = event.get("message")
    if event.get("type") not in ("assistant", "user"):
        return None
    if event.get("isApiErrorMessage") or event.get("error") or isinstance(message, dict) and message.get("model") == "<synthetic>":
        return None
    content = message.get("content") if isinstance(message, dict) else None
    blocks = [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []
    agents = [b for b in blocks if not str(b.get("text")).startswith("(the client reports:")]
    return agents if agents or not blocks else None


def results_of(path: str | Path | None) -> list[dict]:
    """Every result event of a turn's stream, in order."""
    return turn_end(path)[0]


def cents(usd: float) -> int:
    return math.ceil(round(100 * usd, 6))


def spent(run_dir: str | Path) -> dict | None:
    """What a run's turns have reported so far: None when it has recorded no turn at all."""
    return total_of(rows_of(journal_path(run_dir)))


def total_of(rows: list[dict]) -> dict | None:
    """What these turns add up to. Whoever shows the turns too passes the same rows: a run can record a turn meanwhile."""
    if not rows:
        return None
    known = [r["turnUsd"] for r in rows if r.get("turnUsd") is not None]
    usd = round(sum(known), 6)
    sessions = {}
    for r in rows:
        if r.get("session") and r.get("sessionUsd") is not None:
            sessions[r["session"]] = r["sessionUsd"]
    total = {"turns": len(rows), "unknownTurns": len(rows) - len(known), "usd": usd, "cents": cents(usd), "sessions": sessions}
    time_went = split_total(rows)
    if time_went is not None:
        total["split"] = time_went
    return total


# ---------------------------------------------------------------------------------- where a turn's time went
#
# A turn's cost says nothing of where its time went. jsoup #2615's domain turn (2026-12-04) took 105 minutes and
# $43.33, and it took a reading of its session's log, call by call, to find that 14 minutes of it were its tests
# (one `test_costs.py run --changed` of 630 seconds) and 24 its wait for a runner. Each turn's row now says it:
#
#     split.turnSeconds      the turn, by the clock of whoever measured it
#     split.testsSeconds     a test command was running
#     split.jobWaitSeconds   the turn waited on the job queue: a wait, a look at it, a sleep between two looks
#     split.restSeconds      everything else: the model's own time and every other tool
#
# The three add up to the turn, and each moment is counted once: a moment in which a test runs is the tests', then
# a wait on jobs', whatever else ran beside it. A command started in the background counts only for the moments
# in which nothing ran in the foreground (`inBackground` says how much of each figure that is): the model's own
# time in such a moment cannot be told from waiting, and is counted as the wait.

SPLIT_SCHEMA = "turn-split/v1"
# A test run of this repository's, or of a project under test. An interpreter before a test file's or a test tool's
# name: reading `test_costs.py` or `default_run.py` with sed is not a test run. A build tool's test goal is a word of
# its own: `-Dmaven.test.skip=true package` runs none.
TESTS = re.compile(r"\btest_costs\.py\s+run\b|\bpython[\d.]*\s+(?:-\S+\s+)*\S*\b(?:default_run|validate_example)\.py\b|-integration\.sh\b"
                   r"|\bcargo\s+(?:\+\S+\s+)?(?:test|nextest)\b|\bpython[\d.]*\s+(?:-(?!m\b)\S+\s+)*\S*\btest_\w+\.py\b"
                   r"|\bpython[\d.]*\s+(?:-\S+\s+)*-m\s+(?:unittest|pytest)\b|\bpytest\b"
                   # a test file as the command itself, not as a word of one: `./test_x.py`, `timeout 60 ~/a/test_x.py`
                   r"|(?:^|[;&|(]|(?<!\\)\n)\s*(?:(?:\w+=\S*|time|timeout\s+\S+)\s+)*[.~/$][^\s;&|()'\"]*/test_\w+\.py\b"
                   r"|\b(?:mvn|mvnw|gradle|gradlew)\b[^|;&\n]*(?<![\w.=-])(?:test|verify|check)(?![\w.=-])")
# The job queue: a wait on it, a look at it, or a loop that sleeps until a result is there.
JOB_WAITS = re.compile(r"\bpipeline\.py\s+(?:wait|view|status|report)\b|\bsingle_run\.py\s+jobs\b"
                       r"|\b(?:until|while)\b[\s\S]*?\b(?:pipeline\.py|verification/results|verification/\.state|result\.json)\b[\s\S]*?\bsleep\b"
                       r"|\b(?:until|while)\b[\s\S]*?\bsleep\b[\s\S]*?\b(?:pipeline\.py|verification/results|verification/\.state|result\.json)\b")
# A call of `python3 factory` has the same purpose as the tools above. Match a command
# position so mentioning a command in a message doesn't count.
FACTORY_CALL = re.compile(r"(?:^|[;&|\n])\s*(?:[^\s;&|]*/)?python[\d.]*(?:[ \t]+-\S+)*[ \t]+"
                          r"(?:[^\s;&|]*/)?factory/?[ \t]+([^;&|\n]*)")
BARE_SLEEP = re.compile(r"\s*sleep\s+[\d.]+[smh]?\s*")
BACKGROUND_ID = re.compile(r"background with ID: (\w+)")
SPLIT_SOURCES = {"display": "the clock of the loop's display, as the turn's events arrived",
                 "log": "the times in the session's own log"}


def command_text(command) -> str:
    """A tool's command as text. It can come as a list of words: a program with its arguments, or a shell with its script last."""
    if isinstance(command, list) and all(isinstance(word, str) for word in command):
        a_shell = len(command) > 2 and re.search(r"(?:^|/)(?:ba|da|z)?sh$", command[0]) and re.fullmatch(r"-\w*c", command[-2])
        return command[-1] if a_shell else shlex.join(command)
    return command if isinstance(command, str) else ""


def call_kind(name: str | None, command: str | list | None) -> str:
    """What a tool call is for the split: `tests`, `jobs` (a wait on the job queue or a look at it), `sleep` (a bare
    sleep: a wait on whatever the turn last looked at, split_of decides) or `other`. A command that is both a test
    run and a look at the queue is a test run."""
    if name in ("sleep", "Sleep"):
        return "sleep"
    command = command_text(command)
    if name not in ("Bash", "Monitor", "exec", "shell", "local_shell_call", "run_command") and not command:
        return "other"
    if TESTS.search(command):
        return "tests"
    job_query = False
    if "factory" in command:
        for call in FACTORY_CALL.finditer(command):
            args = [word for word in call[1].split() if word not in ("--json", "--full")]
            if "--help" in args or "-h" in args:
                continue
            if args[:2] in (["test", "run"], ["change", "check"]):
                return "tests"
            if len(args) >= 2 and args[0] == "job" and args[1] in ("wait", "show", "list"):
                job_query = True
    if job_query or JOB_WAITS.search(command):
        return "jobs"
    return "sleep" if BARE_SLEEP.fullmatch(command) else "other"


def _union(spans: list[tuple[float, float]]) -> list[tuple[float, float]]:
    merged: list[tuple[float, float]] = []
    for start, end in sorted(s for s in spans if s[1] > s[0]):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def _minus(spans: list[tuple[float, float]], taken: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """SPANS (merged) less TAKEN (merged). Both are in order, so each is gone through once."""
    left, i = [], 0
    for start, end in spans:
        at = start
        while i < len(taken) and taken[i][0] < end:
            a, b = taken[i]
            if b > at:
                if a > at:
                    left.append((at, a))
                at = b
            if b > end:
                break  # it reaches past this span, perhaps into the next one
            i += 1
        if at < end:
            left.append((at, end))
    return left


def _length(spans: list[tuple[float, float]]) -> float:
    return sum(end - start for start, end in spans)


def split_of(calls: list[dict], start: float, end: float, source: str = "display") -> dict:
    """Where the time of a turn from START to END went, from its tool calls: each {"kind": call_kind's word,
    "start", "end" (None: still open when the turn ended), "background": bool}, all in seconds on one clock. The
    figures add up to the turn, and each moment is counted once (see above)."""
    end = max(end, start)
    spans = {"tests": [], "jobs": [], "tests-bg": [], "jobs-bg": [], "any": []}
    counts = {"tests": 0, "jobWaits": 0}
    last = None     # what the turn last ran or looked at, of the two: a bare sleep after it is a wait on that
    for call in sorted(calls, key=lambda c: c["start"]):
        kind = call.get("kind") or "other"
        if kind in ("tests", "jobs"):
            last = kind
            counts["tests" if kind == "tests" else "jobWaits"] += 1
        elif kind == "sleep":
            kind = last or "other"
        a, b = max(call["start"], start), min(end if call.get("end") is None else call["end"], end)
        if b <= a:
            continue
        if call.get("background"):
            if kind in ("tests", "jobs"):
                spans[kind + "-bg"].append((a, b))
        else:
            spans["any"].append((a, b))
            if kind in ("tests", "jobs"):
                spans[kind].append((a, b))
    front, tests = _union(spans["any"]), _union(spans["tests"])
    jobs = _minus(_union(spans["jobs"]), tests)
    tests_behind = _minus(_union(spans["tests-bg"]), front)
    jobs_behind = _minus(_minus(_union(spans["jobs-bg"]), front), tests_behind)
    turn = round(end - start, 1)
    in_tests, in_jobs = round(_length(tests) + _length(tests_behind), 1), round(_length(jobs) + _length(jobs_behind), 1)
    out = {"schema": SPLIT_SCHEMA, "turnSeconds": turn, "testsSeconds": in_tests, "jobWaitSeconds": in_jobs,
           "restSeconds": round(max(turn - in_tests - in_jobs, 0.0), 1), "calls": counts,
           "source": SPLIT_SOURCES.get(source, source)}
    behind = {"testsSeconds": round(_length(tests_behind), 1), "jobWaitSeconds": round(_length(jobs_behind), 1)}
    if any(behind.values()):
        out["inBackground"] = behind
    return out


class TurnClock:
    """Where a turn's time goes, measured by whoever reads the turn's events as they arrive (the loop's display):
    a tool call begins when its `tool_use` arrives and ends when its `tool_result` does. A command started in the
    background ends when its task's notification arrives, or with the turn. A subagent's calls are its own and are
    left out: the call that started the subagent is the turn's."""

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.began = clock()
        self.calls: dict[str, dict] = {}
        self.tasks: dict[str, dict] = {}    # a background command's call, by its task's id

    def see(self, event: dict) -> None:
        now, kind = self.clock(), event.get("type")
        if event.get("parent_tool_use_id"):
            return
        blocks = (event.get("message") or {}).get("content") if kind in ("assistant", "user") else None
        if kind == "assistant" and isinstance(blocks, list):
            for block in blocks:
                if isinstance(block, dict) and block.get("type") == "tool_use" and block.get("id") and block["id"] not in self.calls:
                    given = block.get("input") or {}
                    self.calls[block["id"]] = {"kind": call_kind(block.get("name"), given.get("command")), "start": now, "end": None,
                                               "background": bool(given.get("run_in_background"))}
        elif kind == "user" and isinstance(blocks, list):
            for block in blocks:
                call = self.calls.get(block.get("tool_use_id")) if isinstance(block, dict) and block.get("type") == "tool_result" else None
                if call is None or call["end"] is not None:
                    continue
                if call["background"] and not call.get("task"):
                    # Started, not finished: it runs on until its task says so. The result names the task.
                    content = block.get("content")
                    text = content if isinstance(content, str) else " ".join(
                        b.get("text", "") for b in content or [] if isinstance(b, dict))
                    found = BACKGROUND_ID.search(text or "")
                    call["task"] = found[1] if found else block["tool_use_id"]
                    self.tasks[call["task"]] = call
                else:
                    call["end"] = now
        elif kind == "system" and event.get("subtype") == "task_notification":
            named = event.get("task_id") or event.get("taskId") or event.get("id")
            call = self.tasks.pop(named, None) if named in self.tasks else None
            if call is None and self.tasks:   # a notification that names no task this clock knows: the oldest one open
                call = self.tasks.pop(next(iter(self.tasks)))
            if call is not None and call["end"] is None:
                call["end"] = now

    def split(self) -> dict:
        return split_of(list(self.calls.values()), self.began, self.clock(), "display")

    def restart(self) -> None:
        """Count from here. A client can give several results in one go, each a row of its own, and what the first row
        has counted is not the second's. A call still running goes on: `split_of` cuts it off at the new start."""
        self.began = self.clock()
        self.calls = {name: call for name, call in self.calls.items() if call["end"] is None}


def split_total(rows: list[dict]) -> dict | None:
    """What a run's turns add up to, of the ones that were measured: None when none was. `unmeasuredTurns` is how
    many rows carry no split, whose time is in none of the figures."""
    measured = [r["split"] for r in rows if isinstance(r.get("split"), dict) and r["split"].get("schema") == SPLIT_SCHEMA]
    if not measured:
        return None
    total = {key: round(sum(s.get(key) or 0 for s in measured), 1) for key in ("turnSeconds", "testsSeconds", "jobWaitSeconds", "restSeconds")}
    return {**total, "measuredTurns": len(measured), "unmeasuredTurns": len(rows) - len(measured)}


def split_said(split: dict | None) -> str:
    """A split in a line: `105.3 min: 14.3 in tests, 24.1 waiting on jobs, 66.9 the rest`."""
    if not split:
        return "where its time went was not measured"
    minutes = lambda key: f"{(split.get(key) or 0) / 60:.1f}"
    return (f"{minutes('turnSeconds')} min: {minutes('testsSeconds')} in tests, {minutes('jobWaitSeconds')} waiting on jobs, "
            f"{minutes('restSeconds')} the rest"
            + (f" ({split['unmeasuredTurns']} turn(s) not measured)" if split.get("unmeasuredTurns") else ""))


def money(value: float) -> str:
    return f"${value:.2f}"


def said(row: dict) -> str:
    """A row as the loop's `turn done` line gives it: the turn's own cost first, the session's total beside it."""
    turn, total, why = row.get("turnUsd"), row.get("sessionUsd"), SAID.get(row.get("basis") or "", "")
    if turn is not None:
        return f"{money(turn)} this turn, session {money(total)} cumulative" + (f" ({why})" if why else "")
    if total is not None:
        return f"this turn's cost unknown, session {money(total)} cumulative" + (f" ({why})" if why else "")
    return "cost unknown" + (f" ({why})" if why else "")


# The trailing cumulative label is optional. Old single figures depend on the client.
NEW_LINE = re.compile(r"turn done: .*?, (?:\$(?P<turn>\d+(?:\.\d+)?) this turn|this turn's cost unknown), session \$(?P<session>\d+(?:\.\d+)?)")
OLD_LINE = re.compile(r"turn done: .*, \$(?P<figure>\d+(?:\.\d+)?)\s*$")
NO_COST = re.compile(r"turn done: .*\bcost unknown")
OLD_MEANS = {"claude": "session-total", "codex": "turn", "agy": "turn"}


def read_line(text: str, client: str | None = None) -> dict | None:
    """One `turn done` line: {"turnUsd", "sessionUsd", "meaning"}, or None for any other line. An old line's one
    figure is `reportedUsd`, and `meaning` says what it is: the session's running total (claude), the turn's own cost
    (codex), or `unknown` when no client is given, which nothing may add up."""
    if "turn done: " not in text:
        return None
    if m := NEW_LINE.search(text):
        return {"turnUsd": float(m["turn"]) if m["turn"] else None, "sessionUsd": float(m["session"]), "meaning": "turn and session"}
    if m := OLD_LINE.search(text):
        figure, meaning = float(m["figure"]), OLD_MEANS.get(client or "", "unknown")
        return {"reportedUsd": figure, "meaning": meaning, "turnUsd": figure if meaning == "turn" else None,
                "sessionUsd": figure if meaning == "session-total" else None}
    if NO_COST.search(text):
        return {"turnUsd": None, "sessionUsd": None, "meaning": "no cost reported"}
    return None


def starts_session(watch: dict) -> bool:
    """A run that copied a session (retired.md#copies-of-sessions) inherited its running total too."""
    return not watch.get("continued") and not watch.get("fork")


def read_log(text: str, client: str | None = None, new_session: bool = False) -> dict:
    """The `turn done` lines of a loop.log as turns. An old Claude Code line gives the session's total, so its turn's
    own cost is the rise from the line before; the first line's is known only for a session that began with it."""
    turns, last = [], None
    for line in text.splitlines():
        row = read_line(line, client)
        if row is None:
            continue
        if row["meaning"] == "session-total":
            total = row["sessionUsd"]
            if last is not None:
                row["turnUsd"] = round(total - last, 6) if total + EPSILON >= last else total
            elif new_session:
                row["turnUsd"] = total
            last = total
        elif row.get("sessionUsd") is not None:
            last = row["sessionUsd"]
        turns.append({**row, "line": line.strip()[:200]})
    known = [t["turnUsd"] for t in turns if t.get("turnUsd") is not None]
    unsure = [t for t in turns if t["meaning"] == "unknown"]
    return {"turns": turns, "unknownTurns": len(turns) - len(known),
            "usd": None if unsure else round(sum(known), 6),
            **({"problem": f"{len(unsure)} line(s) carry one figure and no word of what it means, and no client was given: "
                           "nothing is added up (--client claude: the session's running total; --client codex: the turn's own cost)"}
               if unsure else {})}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="a run's turns and what they add up to")
    run.add_argument("directory")
    run.add_argument("--json", action="store_true")
    log = sub.add_parser("log", help="the `turn done` lines of a loop.log, each with the meaning its figure has")
    log.add_argument("file")
    log.add_argument("--client", choices=sorted(OLD_MEANS))
    log.add_argument("--new-session", action="store_true", help="the log's first turn began its session")
    log.add_argument("--json", action="store_true")
    sub.add_parser("closed", help="exit 0 if the agent had closed the turn of an event stream, 1 if not").add_argument("file")
    args = parser.parse_args(argv)
    if args.command == "closed":
        return 0 if turn_end(args.file)[1] else 1
    if args.command == "run":
        rows = rows_of(journal_path(args.directory))
        total = total_of(rows)
        if args.json:
            print(json.dumps({"turns": rows, "spent": total}, indent=1))
            return 0
        for r in rows:
            print(f"{r.get('at')}  {(r.get('kind') or 'turn') + (' ' + r['cycle'] if r.get('cycle') else ''):<12} {r.get('client'):<7} {said(r)}"
                  + (f"; {split_said(r['split'])}" if r.get("split") else ""))
        print("no turn of this run is on record" if total is None else
              f"{total['turns']} turn(s), {money(total['usd'])} for the ones whose cost is known"
              + (f", {total['unknownTurns']} of unknown cost" if total["unknownTurns"] else "")
              + (f"; {split_said(total['split'])}" if total.get("split") else "; where the turns' time went was not measured"))
        return 0
    path = Path(args.file)
    client, source = args.client, "given"
    if client is None:
        try:
            watch = json.loads((path.parent / "watch.json").read_text())
            client, source = watch.get("client") or "claude", f"read from {path.parent / 'watch.json'}"
            args.new_session = args.new_session or starts_session(watch)
        except (OSError, ValueError, AttributeError):
            client, source = None, None
    doc = read_log(path.read_text(errors="replace"), client, args.new_session)
    doc.update(client=client, clientFrom=source)
    if args.json:
        print(json.dumps(doc, indent=1))
        return 2 if doc.get("problem") else 0
    for t in doc["turns"]:
        own = money(t["turnUsd"]) if t.get("turnUsd") is not None else "unknown"
        print(f"{own:>10}  this turn; the line's figure is {t['meaning']}: {t['line']}")
    if doc.get("problem"):
        print(doc["problem"], file=sys.stderr)
        return 2
    print(f"{len(doc['turns'])} turn(s), {money(doc['usd'])} for the ones whose own cost is known"
          + (f", {doc['unknownTurns']} unknown" if doc["unknownTurns"] else "") + (f" (client {client}, {source})" if client else ""))
    return 0
