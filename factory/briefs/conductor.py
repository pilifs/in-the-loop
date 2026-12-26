"""How a run's loop and the session that watches it talk: the loop's questions and the watcher's verdicts.

A run has no acceptance criteria of its own, so a session outside it, the conductor (the run's watcher), judges
what a rule can't. feature-loop.sh is given a conductor directory (LOOP_CONDUCTOR, the run's directory:
llm-dlc/loop-summaries/single-NAME, which single_run.py sets). It appends each question to DIR/events.jsonl and
waits for a verdict until the question's deadline. The conductor never talks to the loop's session. A stop is the one
thing that reaches it during a turn, and what the agent then reads is fixed here (STOPPING), never a watcher's words.

The loop asks two questions, each an event with the answers it takes, and each with a default when no verdict
comes before its deadline, so a conductor that has gone away never stops the work:

    run         a cycle has ended, with a commit or without: `continue` with another cycle, which takes the run's
                continue message as it stands then, or `stop` the run here. Without a verdict a cycle that committed
                is followed by another and one that did not ends the run, and three in a row without one end it.
    compaction  the session compacted itself during a turn, which can happen many times in one cycle
                (compaction_watch.py): `continue` (the default) lets the turn run to the next compaction, `stop`
                stops the run as `single_run.py stop` does. The turn goes on while the conductor judges.

An event of type `withdrawn` takes a question back: the turn ended by itself before a verdict came.

    conductor.py decide DIR N VERDICT --reason TEXT
        answer event N with one of the answers it takes. The reason goes into the run's record beside the event,
        for the person who reads it later.

A watcher does not call this itself: it has single_run.py's `wait`, `answer`, `cycles` and `stop`.

A verdict given in time is also a decision, and goes into the decision record beside the verdict's own file:
llm-dlc/decisions/NAME.jsonl (decisions.py), NAME the run directory's name. There the user reviews it afterwards with the rest
(`decisions.py list`, `review accept`, `review overturn --note`). The verdict's file stays what the loop reads, and
a record that can't be written never holds a verdict back. `decide --confidence medium` flags the decision for the
user's review; a verdict the conductor is not at least that sure of is not one to give: ask the user.

The loop's side, for feature-loop.sh:

    conductor.py ask DIR TYPE --answers A,B --wait SECONDS [KEY=VALUE ...]
        append the question, wait for its verdict, and print `VERDICT<TAB>REASON`, or `none` after the deadline
    conductor.py note DIR TYPE [KEY=VALUE ...]
        append an event that asks nothing: where the loop is, for whoever watches. After each cycle a `decided` event says
        whether the run goes on and on whose word: the watcher's, a stop that was asked for, or the loop's own rule
    conductor.py commands DIR --leg N [--ack ID REMAINING]
        print the lines the watcher sent. A loop claims one batch for its leg,
        then acknowledges the batch after applying the ordered lines.
    conductor.py stop-hook DIR
        print the settings for one turn of Claude Code: a hook that looks after each tool call whether a stop was left
    conductor.py give-stop DIR
        what that hook runs then: it gives STOPPING to the run's own agent, once a cycle

To judge: read what the session did since the cycle began or the last compaction (the transcript the event names,
the commits and the working copy's diff, the test runs and jobs), and whether the same failure or file keeps
coming back. Lean towards `continue` while the work is moving, and a stop costs a person's attention.

The protocol is not tied to those two questions: a question is any event that needs a verdict and names its
answers, and one may name an `item` (an example's number), which its decision then cites. Until 2026-11-27 the
proof loop over examples asked two more that way (`cycle`, `example`) and a brief's streams two (`blocked`,
`merge`); both workflows are retired (llm-dlc/retired.md), and a decision record written then still holds their
answers.

Standard library only.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager, suppress
import fcntl
import hashlib
import json
import math
import os
import re
import shlex
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from factory.base import decided, person

REPO = Path(__file__).resolve().parents[2]


EVENTS = "events.jsonl"
COMMANDS = "commands"
STOP, GIVEN = "stop", "stop.given"  # a stop left for the agent, and the claim of the call that told it
# finished and waiting answered the proof loop's questions, and rerun, leave and merged those of a brief's streams
# (both retired: llm-dlc/retired.md). They stay, so that the verdicts in a run directory written then are still
# read; no question asked now takes them.
VERDICTS = ("continue", "stop", "finished", "waiting", "rerun", "leave", "merged")
DEFAULT_ANSWERS = ("continue", "stop")  # an event that names none: a compaction


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def read_events(directory: Path) -> list[dict]:
    try:
        lines = (directory / EVENTS).read_text().splitlines()
    except FileNotFoundError:
        return []
    events = []
    for line in lines:
        try:
            e = json.loads(line)
        except ValueError:
            continue  # a line still being written
        if isinstance(e, dict):
            events.append(e)
    return events


def append_event(directory: Path, **event) -> dict:
    """Add an event, numbered after the last, in one write (O_APPEND: the loop's reader and the loop itself both
    write here), under a lock: two loops that share a directory and end at once each ask, and without it both
    took the number 1 and each other's verdict (two streams of one run, 2026-11-17). Returns it."""
    directory.mkdir(parents=True, exist_ok=True)
    with open(directory / f"{EVENTS}.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        event = {"n": len(read_events(directory)) + 1, "time": now(), **event}
        with open(directory / EVENTS, "a+b") as f:
            # A failed note may have left a fragment. Keep it separate from the next question.
            prefix = b""
            if f.tell():
                f.seek(-1, os.SEEK_END)
                if f.read(1) != b"\n":
                    prefix = b"\n"
            f.write(prefix + json.dumps(event).encode() + b"\n")
    return event


def verdict_path(directory: Path, n: int) -> Path:
    return directory / f"verdict-{n}.json"


def read_verdict(directory: Path, n: int, before: float = math.inf) -> dict | None:
    """The verdict on event N, if one was given BEFORE that time."""
    path = verdict_path(directory, n)
    try:
        v, given = json.loads(path.read_text()), path.stat().st_mtime
    except (FileNotFoundError, ValueError):
        return None
    return v if isinstance(v, dict) and v.get("verdict") in VERDICTS and given < before else None


def assessment_path(directory: Path, n: int) -> Path:
    return directory / f"assessment-{n}.json"


def keep_assessment(directory: Path, n: int, assessment: dict) -> None:
    """The picture of the cycle that the watcher is given with question N, as a file. The verdict names its digest."""
    with decided.recording(_rows(directory), "runs/go-on", directory.name):
        path = assessment_path(directory, n)
        draft = tempfile.NamedTemporaryFile("w", dir=directory, delete=False)
        try:
            with draft:
                draft.write(json.dumps(assessment, indent=1) + "\n")
            os.replace(draft.name, path)
        finally:
            with suppress(OSError):
                os.unlink(draft.name)


def _rows(directory: Path) -> Path:
    """The folder of the saved decisions, for a run directory CHECKOUT/llm-dlc/loop-summaries/NAME or one in any other place."""
    with suppress(OSError, RuntimeError, ValueError):
        folder = directory.resolve()
        if folder.parent.name == "loop-summaries" and len(folder.parents) > 2:
            return decided.folder(folder.parents[2])
        return folder.parent
    return directory.parent


def pending(directory: Path) -> dict | None:
    """The first event the conductor has to act on: one asking for a verdict that has none and whose deadline has
    not passed, or the loop's end if nobody has been told of it."""
    events = read_events(directory)
    # An interrupt can end the leg with a verdict still outstanding.
    for e in reversed(events):
        if e.get("type") == "ended":
            return None if (directory / "ended.seen").exists() else e
    withdrawn = {e.get("event") for e in events if e.get("type") == "withdrawn"}
    for e in events:
        if (e.get("needsVerdict") and e["n"] not in withdrawn and e.get("deadline", 0) > time.time()
                and read_verdict(directory, e["n"]) is None and e.get("deadline", 0) > time.time()):  # it can close during the look
            return e
    return None


def answers(event: dict) -> tuple[str, ...]:
    return tuple(event.get("answers") or DEFAULT_ANSWERS)


# What each question's answers mean and how one is taken back, for the decision record (decisions.py). All of
# them are cheap to take back: a loop's verdict costs a cycle or a restart, never work that is committed.
QUESTIONS = {
    "compaction": ("The session compacted during its turn{of}: does the turn go on?", {
        "continue": ("let the turn run to the next compaction", "the session goes on, and spends tokens if it is stuck",
                     "answer stop at the next compaction"),
        "stop": ("stop the run", "the agent commits what is tested, writes down the rest and ends its turn; where it can't be told, the turn is "
                 "ended and what it has not committed stays in the working copy",
                 "start the run again (single_run.py start NAME): the session continues where it was")}),
    "run": ("A cycle of a single-agent run has ended: does the agent get another?", {
        "continue": ("another cycle, with the run's continue message", "a further cycle's time and tokens",
                     "answer stop after the next cycle, or stop the run (single_run.py stop)"),
        "stop": ("end the run here", "the session keeps what it did and nothing further is started",
                 "start the run again (single_run.py start NAME): it continues the same session")}),
}


def decision_record(directory: Path) -> tuple[str, Path] | None:
    """The decision record a run directory's verdicts go to, and where it is kept: for DIR =
    CHECKOUT/llm-dlc/loop-summaries/NAME, the record NAME under CHECKOUT/llm-dlc/decisions. None for a directory
    anywhere else, which has no checkout to keep a record in."""
    d = directory.resolve()
    if d.parent.name != "loop-summaries" or d.parent.parent.name != "llm-dlc" or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", d.name):
        return None
    return d.name, d.parents[2] / "llm-dlc" / "decisions"


def record_decision(directory: Path, event: dict, verdict: str, reason: str, confidence: str) -> str | None:
    """Add a verdict to the run's decision record. Returns the decision's id, or None when there is no record to add
    it to; raises what decisions.py raises when it refuses the line."""
    where = decision_record(directory)
    if where is None:
        return None
    import decisions
    name, root = where
    item = event.get("item")
    question, options = QUESTIONS.get(event.get("type"), ("The loop asks: {type}{of}", {}))
    known = {a: options.get(a, (a, "as the loop's question defines it", "ask the loop again")) for a in answers(event)}
    events = read_events(directory)
    patch = {
        "state": "decided",
        "asked": {"by": directory.resolve().name, "at": event["time"],
                  "question": question.format(of=f" on example {item}" if item else "", after=f", after {item}" if item else "",
                                              type=event.get("type"))},
        "context": {"files": sorted(str(p.relative_to(root.parents[1]))
                                    for p in (root.parents[1] / "examples").glob(f"{item}-*") if p.is_dir())} if item else {},
        "options": [{"id": a, "summary": text[0], "consequences": text[1]} for a, text in known.items()],
        "decision": {"option": verdict, "by": "conductor", "rationale": reason,
                     "confidence": {"level": confidence,
                                    "basis": f"the loop's event {event['n']} ({directory.name}/{EVENTS}), the example's state and the verification queue"},
                     "recovery": {"class": "cheap", "undo": known[verdict][2]}},
    }
    current, stamp = decisions.fold(decisions.read(name, root)), decisions.now()
    line = decisions.conductor_line(name, patch, current, events[0]["time"] if events else None, stamp, [])
    decisions.write(name, root, [line])
    return line["id"]


def numbered(directory: Path, n: int) -> dict | None:
    """Event N of the leg under way. The next leg numbers its events from 1 again."""
    return next((e for e in read_events(directory) if e.get("n") == n), None)


def cmd_decide(directory: Path, n: int, verdict: str, reason: str, confidence: str = "high", asked=None, first=None) -> int:
    """Answer event N. The first answer counts, and only for the very question that was read. ASKED is that question if a
    watcher was given it, and then it must still be open too. FIRST is what goes with the answer, under the lock that every
    answer and the end of a question take."""
    event = asked or numbered(directory, n)
    if event is None or not event.get("needsVerdict"):
        print(f"event {n} asks for no verdict", file=sys.stderr)
        return 2
    if verdict not in answers(event):
        print(f"event {n} ({event.get('type')}) takes {' or '.join(answers(event))}, not {verdict}", file=sys.stderr)
        return 2
    if verdict == "stop" and event.get("takesStop") and first is None:
        print("answer this one with the command that `single_run.py wait NAME` prints, which also leaves the stop for the agent", file=sys.stderr)
        return 2
    key = _rows(directory), "runs/go-on", directory.name
    by, digest = {"kind": "unknown"}, None
    with decided.recording(*key):
        by = person.actor()
        path = assessment_path(directory, n)
        if not path.is_symlink() and path.is_file():  # a question that no `wait` has shown has no assessment
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
    with command_lock(directory):
        if (given := read_verdict(directory, n)) is not None:
            print(f"event {n} already has its verdict: {given['verdict']}", file=sys.stderr)
            return 2
        at = time.time()
        late = event.get("deadline", 0) <= at
        if (pending(directory) if asked else numbered(directory, n)) != event:
            print(f"event {n} is no longer open, so nothing was sent to the run", file=sys.stderr)
            return 2
        if first:
            first()
        tmp = verdict_path(directory, n).with_suffix(".tmp")
        tmp.write_text(json.dumps({"verdict": verdict, "reason": " ".join(reason.split()), "time": now(), "by": by, "assessment": digest}) + "\n")
        os.utime(tmp, (at, at))  # whether it was in time, for a look after the deadline
        os.replace(tmp, verdict_path(directory, n))
    with decided.recording(*key):
        decided.save(*key, {"event": event, "assessment": digest}, {"verdict": verdict, "late": late}, by=by)
    print(f"event {n}: {verdict}" + (" (after its deadline: the loop was no longer waiting for it)" if late else ""))
    if not late:  # a verdict the loop no longer waited for decided nothing
        try:
            recorded = record_decision(directory, event, verdict, " ".join(reason.split()) or "no reason given", confidence)
            if recorded:
                print(f"recorded as {recorded}")
        except (Exception, SystemExit) as e:  # the verdict stands whatever the record says
            print(f"the verdict stands, but it is not in the decision record: {type(e).__name__}: {e}", file=sys.stderr)
    return 0


def fields(pairs: list[str]) -> dict:
    """KEY=VALUE arguments as an event's fields. The cycle is a number, an item such as 007 stays text."""
    out = {}
    for pair in pairs:
        key, _, value = pair.partition("=")
        out[key] = int(value) if key == "cycle" and value.isdigit() else value
    return out


def cmd_ask(directory: Path, kind: str, takes: list[str], wait: float, pairs: list[str]) -> int:
    event = append_event(directory, type=kind, needsVerdict=True, answers=takes, deadline=time.time() + wait,
                         **fields(pairs))
    while True:
        left = event["deadline"] - time.time()
        with command_lock(directory):  # as every answer: the look after the deadline finds each that came in time
            v = read_verdict(directory, event["n"], event["deadline"])
        if v is not None and v["verdict"] in takes:
            print(f"{v['verdict']}\t{v.get('reason', '')}")
            return 0
        if left <= 0:
            print("none")
            return 0
        time.sleep(min(1, left))


@contextmanager
def command_lock(directory: Path):
    """Lock a stable file, never the queue itself, which a reader removes."""
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / "commands.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def allows_more(line: str) -> bool:
    """Whether LINE allows another cycle: a count above zero, or no limit. Only such a line takes back a stop, the one left
    for the agent (`publish_locked`) and the one on record (`single_run.queue_command`)."""
    return re.fullmatch(r"inf|\+|[+=]?0*[1-9]\d*", "".join(line.split())) is not None


def publish_locked(directory: Path, line: str):
    """Append under command_lock, including the close that flushes the line.

    `stop` is also left for the agent of the cycle under way, or of the one that is just starting, until a later line
    allows another cycle."""
    cleaned = " ".join(line.split())
    if not cleaned:
        return
    with open(directory / COMMANDS, "a") as f:
        f.write(cleaned + "\n")
    if cleaned == "stop":
        (directory / STOP).touch()
    elif allows_more(cleaned):
        (directory / STOP).unlink(missing_ok=True)


def cmd_commands(directory: Path, leg: int, ack=None) -> int:
    """Retain the exact batch until the loop confirms its new cycle count.

    A lost reply leaves the outcome unknown. Never send the lines a
    second time: an increment in the batch may already have taken effect.
    """
    with command_lock(directory):
        path = directory / COMMANDS
        watch = directory / "watch.json"
        if watch.exists() or leg:
            try:
                current = len(json.loads(watch.read_text()).get("legs") or [])
            except FileNotFoundError:
                sys.exit("commands belong to a different run leg")
            if current != leg:
                sys.exit("commands belong to a different run leg")
        prefix = f"commands.{leg}."
        if ack is not None:
            token, left = ack
            if not token.isdecimal() or not (left == "inf" or left.isdecimal()):
                sys.exit("invalid command acknowledgement")
            pending = directory / f"{prefix}{token}.pending"
            try:
                pending.rename(directory / f"{prefix}{token}.applied-{left}")
            except FileNotFoundError:
                sys.exit("command batch has no pending receipt")
            return 0
        if any(directory.glob(prefix + "*.pending")):
            sys.exit("an earlier command batch has no acknowledgement, check the loop before continuing")
        try:
            lines = path.read_text()
        except FileNotFoundError:
            return 0
        token = time.time_ns()
        path.rename(directory / f"{prefix}{token}.pending")
    sys.stdout.write(f"{token}\n{lines}")
    return 0


# -- a stop that reaches the agent during its turn

STOPPING = ("The user's watcher has stopped this run (`single_run.py stop`), and this hook tells you so during your turn. It "
            "replaces the rest of your task: this turn is the last. Start nothing new. Commit what is finished and tested, as "
            "CLAUDE.md describes. Write down what is not finished or not tested, and which folder it is in: in the run's "
            "results page, if it has one, and in your closing message. End the commands you still have running in the "
            "background, because the turn stays open until they end. Then end your turn. After it the loop asks you for a "
            "summary of the run.")


def stop_hook(tool: Path, directory: Path) -> dict:
    """The settings one turn's client is given beside the project's. After each tool call its shell looks for a stop and
    starts nothing without one. Only the loop's own turns get this hook, so no other session ever looks."""
    directory = directory.resolve()
    give = shlex.join(["python3", str(tool.resolve()), "give-stop", str(directory)])
    command = f"if [ -e {shlex.quote(str(directory / STOP))} ]; then {give}; fi"
    # A call that fails has an event of its own.
    return {"hooks": {event: [{"hooks": [{"type": "command", "command": command, "timeout": 30}]}]
                      for event in ("PostToolUse", "PostToolUseFailure")}}


def give_stop(directory: Path, call: dict) -> dict | None:
    """What the hook answers after CALL. The claim stays until the loop ends the cycle, so of all calls and all stops
    in one cycle one is answered. A subagent's call leaves the stop for the agent it works for, which alone can end the
    turn.

    It's given as the hook's objection. As `additionalContext`, Haiku 5.5 took it for a part of the tool's output in 5 of 28
    trials and went on. It followed the objection in all 21 (2026-12-25, Claude Code 2.1.358)."""
    if call.get("agent_id"):
        return None
    answer = {"decision": "block", "reason": STOPPING}
    try:
        os.link(directory / STOP, directory / GIVEN)
    except FileNotFoundError:
        return None  # taken back meanwhile
    except FileExistsError:
        answer = None
    (directory / STOP).unlink(missing_ok=True)
    return answer


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description="How a run's loop and the session that watches it talk.")
    sub = p.add_subparsers(dest="command", required=True)
    d = sub.add_parser("decide", help="answer an event")
    d.add_argument("directory", type=Path)
    d.add_argument("n", type=int)
    d.add_argument("verdict", choices=VERDICTS)
    d.add_argument("--reason", required=True)
    d.add_argument("--confidence", choices=("high", "medium"), default="high",
                   help="medium flags the decision for the user's review")
    a = sub.add_parser("ask", help="the loop's side: ask a question and wait for its verdict")
    a.add_argument("directory", type=Path)
    a.add_argument("type")
    a.add_argument("--answers", required=True)
    a.add_argument("--wait", type=float, required=True)
    a.add_argument("fields", nargs="*", metavar="KEY=VALUE")
    n = sub.add_parser("note", help="the loop's side: an event that asks nothing")
    n.add_argument("directory", type=Path)
    n.add_argument("type")
    n.add_argument("fields", nargs="*", metavar="KEY=VALUE")
    t = sub.add_parser("commands", help="the loop's side: take the queued command lines")
    t.add_argument("directory", type=Path)
    t.add_argument("--leg", type=int, required=True)
    t.add_argument("--ack", nargs=2, metavar=("ID", "REMAINING"))
    for name, does in (("stop-hook", "the loop's side: print the settings that let a stop reach a turn"),
                       ("give-stop", "that hook's side: tell the agent of a stop, once")):
        h = sub.add_parser(name, help=does)
        h.add_argument("directory", type=Path)
    args = p.parse_args(argv)
    if args.command == "decide":
        return cmd_decide(args.directory, args.n, args.verdict, args.reason, args.confidence)
    if args.command == "ask":
        return cmd_ask(args.directory, args.type, args.answers.split(","), args.wait, args.fields)
    if args.command == "note":
        append_event(args.directory, type=args.type, **fields(args.fields))
        return 0
    if args.command == "stop-hook":
        print(json.dumps(stop_hook(Path(sys.argv[0]), args.directory)))
        return 0
    if args.command == "give-stop":
        if answer := give_stop(args.directory, json.load(sys.stdin)):
            print(json.dumps(answer), flush=True)
            with suppress(OSError):  # a hook that fails says nothing to the agent
                append_event(args.directory, type="stop-given")
        return 0
    return cmd_commands(args.directory, args.leg, args.ack)
