#!/usr/bin/env python3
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
    fork               the client's total, less the total of the session it was forked from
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

    python3 llm-dlc/tools/session_costs.py run RUN_DIRECTORY [--json]     a run's turns and what they add up to
    python3 llm-dlc/tools/session_costs.py log LOOP_LOG [--client claude|codex] [--json]
                                                                          the `turn done` lines of a loop.log, each
                                                                          with the meaning its figure has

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
import sys
import time
from pathlib import Path

SCHEMA = "turn-cost/v1"
EPSILON = 0.00005  # half a hundredth of a cent: two totals closer than this are the same total
SESSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")
UNKNOWN = ("no-earlier-total", "no-cost", "no-result")
SAID = {"new-session": "", "ledger": "", "client-turn": "",
        "cost-state": "counted from the session's last recorded cost state",
        "fork": "counted from the total of the session it was forked from",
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


def before(root: str | Path, session: str | None, client: str | None = None, *, fork_of: str | None = None,
           fresh: bool = False) -> dict:
    """What is on record of a session's total as a turn begins, for `account` to count the turn from: taken before
    the client writes anything, so that nothing of the turn itself is in it."""
    client = client or "claude"
    seen = {"session": session, "client": client, "fresh": bool(fresh)}
    if client != "claude" or not session:
        return seen
    source = fork_of or session
    path = transcript(root, source)
    try:
        size = path.stat().st_size
    except OSError:
        size = 0
    seen["transcriptBytes"] = size
    state = last_cost_state(path, limit=size) if size else None
    if state is not None:
        seen["stateUsd"] = state
    if fork_of:
        seen["forkOf"] = fork_of
        parent = client_total(rows_of(ledger_path(root, fork_of)))
        if parent is not None:
            seen["parentUsd"] = parent
    elif not size and not rows_of(ledger_path(root, session)):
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
    means = "turn" if own_given or client == "codex" else "session-total"
    earlier = session_total(rows)
    row = {"session": session, "client": client, "turnUsd": None, "sessionUsd": earlier, "reportedUsd": reported,
           "reportedMeans": means if reported is not None else None}
    if reported is None:
        return {**row, "basis": "no-result" if event.get("subtype") == "no_result" else "no-cost"}
    if means == "turn":
        return {**row, "turnUsd": round(reported, 6), "sessionUsd": round((earlier or 0.0) + reported, 6), "basis": "client-turn"}
    row["clientTotalUsd"] = round(reported, 6)
    counted = client_total(rows)
    state, parent = number(seen.get("stateUsd")), number(seen.get("parentUsd"))
    is_fresh = bool(fresh or seen.get("fresh")) and not seen.get("forkOf")
    if state is None and counted is None and parent is None and not is_fresh and not seen and session:
        # Nobody looked as the turn began (the watcher reading a turn's file after the display failed): the transcript
        # as it is now, less the state the turn itself left.
        state = last_cost_state(transcript(root, session), below=reported)
    known = [(counted, "ledger"), (state, "cost-state"), (parent, "fork")]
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
        self.handle = open(self.path, "a+")
        fcntl.flock(self.handle, fcntl.LOCK_EX)
        return self.handle

    def __exit__(self, *exc):
        fcntl.flock(self.handle, fcntl.LOCK_UN)
        self.handle.close()


def append(path: Path, row: dict) -> dict:
    """Add a row to a file of rows unless one with its key is there; the row the file then holds."""
    with locked(path) as handle:
        for old in rows_of(path):
            if old.get("key") == row["key"]:
                return old
        handle.write(json.dumps(row, sort_keys=True) + "\n")
        handle.flush()
    return row


def account(root: str | Path, event: dict, *, run_dir: str | Path | None = None, seen: dict | None = None,
            fresh: bool = False, client: str | None = None, kind: str | None = None, cycle=None) -> dict:
    """Record what one turn cost, from its result event: in the session's ledger, and in the run's own file when the
    turn is a run's. The same event gives the same row however often it is given."""
    key = key_of(event, kind, cycle)
    session = event.get("session_id") or (seen or {}).get("session")
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    extra = {"schema": SCHEMA, "key": key, "at": stamp,
             **({"run": Path(run_dir).name} if run_dir else {}), **({"kind": kind} if kind else {}),
             **({"cycle": str(cycle)} if cycle not in (None, "") else {}),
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
                handle.write(json.dumps(row, sort_keys=True) + "\n")
                handle.flush()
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


def results_of(path: str | Path | None) -> list[dict]:
    """Every result event of a turn's stream, in order (a turn's file can hold more than one)."""
    try:
        lines = Path(path or "").read_text().splitlines()
    except OSError:
        return []
    found = []
    for line in lines:
        if '"result"' not in line:
            continue
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict) and event.get("type") == "result":
            found.append(event)
    return found


def cents(usd: float) -> int:
    return math.ceil(round(100 * usd, 6))


def spent(run_dir: str | Path) -> dict | None:
    """What a run's turns have reported so far: None when it has recorded no turn at all."""
    rows = rows_of(journal_path(run_dir))
    if not rows:
        return None
    known = [r["turnUsd"] for r in rows if r.get("turnUsd") is not None]
    usd = round(sum(known), 6)
    sessions = {}
    for r in rows:
        if r.get("session") and r.get("sessionUsd") is not None:
            sessions[r["session"]] = r["sessionUsd"]
    return {"turns": len(rows), "unknownTurns": len(rows) - len(known), "usd": usd, "cents": cents(usd), "sessions": sessions}


def money(value: float) -> str:
    return f"${value:.2f}"


def said(row: dict) -> str:
    """A row as the loop's `turn done` line gives it: the turn's own cost first, the session's total beside it."""
    turn, total, why = row.get("turnUsd"), row.get("sessionUsd"), SAID.get(row.get("basis") or "", "")
    if turn is not None:
        return f"{money(turn)} this turn, session {money(total)}" + (f" ({why})" if why else "")
    if total is not None:
        return f"this turn's cost unknown, session {money(total)}" + (f" ({why})" if why else "")
    return "cost unknown" + (f" ({why})" if why else "")


# The lines of a loop.log. New: "$1.25 this turn, session $40.00"; old: one figure, whose meaning is the client's.
NEW_LINE = re.compile(r"turn done: .*?, (?:\$(?P<turn>\d+(?:\.\d+)?) this turn|this turn's cost unknown), session \$(?P<session>\d+(?:\.\d+)?)")
OLD_LINE = re.compile(r"turn done: .*, \$(?P<figure>\d+(?:\.\d+)?)\s*$")
NO_COST = re.compile(r"turn done: .*\bcost unknown")
OLD_MEANS = {"claude": "session-total", "codex": "turn"}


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
    args = parser.parse_args(argv)
    if args.command == "run":
        rows, total = rows_of(journal_path(args.directory)), spent(args.directory)
        if args.json:
            print(json.dumps({"turns": rows, "spent": total}, indent=1))
            return 0
        for r in rows:
            print(f"{r.get('at')}  {(r.get('kind') or 'turn') + (' ' + r['cycle'] if r.get('cycle') else ''):<12} {r.get('client'):<7} {said(r)}")
        print("no turn of this run is on record" if total is None else
              f"{total['turns']} turn(s), {money(total['usd'])} for the ones whose cost is known"
              + (f", {total['unknownTurns']} of unknown cost" if total["unknownTurns"] else ""))
        return 0
    path = Path(args.file)
    client, source = args.client, "given"
    if client is None:
        try:
            watch = json.loads((path.parent / "watch.json").read_text())
            client, source = watch.get("client") or "claude", f"read from {path.parent / 'watch.json'}"
            if not args.new_session and not watch.get("continued") and not watch.get("fork"):
                args.new_session = True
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


if __name__ == "__main__":
    sys.exit(main())
