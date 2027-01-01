"""What was asked of an agent client, written down before it is asked, and what became of it.

One file for each session. A row says which turn is about to be handed over. It is on disk before anything starts, so a
host that dies at any later point leaves it behind. The session is then held until somebody has looked: `evidence` reads
what the launcher left, and `judge` says what that proves. Neither starts or changes anything.

    running        a process of it may still be at work. Wait
    unsent         proven: the client was never started, or its worker has proof. The same turn may be asked again
    settled        its end is on record. `close` keeps the answer. Take it once and go on
    missed         somebody settled it, and nobody can say what it did
    uncertain      it may have arrived, and no end is known. Hold it until somebody reconciles it
    damaged        a record can't be read. Hold it
"""
from __future__ import annotations

from collections.abc import Iterable
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import uuid

from engine.python import itl_turns
from factory.base import processes
from factory.clients import agent_client, turn_events
from factory.clients.continuity import FAILED

SCHEMA = "harness-ledger/v1"
DIRECT = ("codex", "agy")  # the launcher starts these itself. The offline workers keep proof of their own in a sandbox
CLOSED = ("unsent", "settled", "missed")
UNNAMED = "no client named"  # the launcher died between the start of the client and the note of its process

__all__ = ["CLOSED", "DIRECT", "SCHEMA", "UNNAMED", "Ledger", "LedgerError", "close", "evidence", "judge", "reply", "sha256", "trace", "turn"]


class LedgerError(RuntimeError):
    """The ledger can't be used, or a request goes against what it says. Nothing was started."""


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


class Ledger:
    """The rows of one session. Only the holder of its lock may add one."""

    def __init__(self, folder: Path, session: str):
        self.path, self.session = Path(folder) / f"{session}.jsonl", session

    @contextmanager
    def claim(self, *, passed_on=False):
        """Hold the session and yield the lock's descriptor, or raise LedgerError at once. A launcher that gets the
        descriptor holds the session as well, until it ends. So a free lock says that neither host nor launcher is left.

        Any process that another thread starts has a copy of the descriptor for a moment, and with it the lock. So the lock
        is given up outright at the end. With PASSED_ON it is only closed here, and the caller gives it up after its launcher."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.path.with_suffix(".lock"), os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o600)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise LedgerError(f"session {self.session} is in use") from None
            yield fd
        finally:
            if not passed_on:
                fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

    def rows(self) -> list[dict]:
        """Every whole row. A last one that was cut off never counted, since nothing starts before its row is whole."""
        try:
            *whole, _ = self.path.read_bytes().split(b"\n")
            rows = [json.loads(line) for line in whole]
            if all(isinstance(row, dict) and row.get("schema") == SCHEMA and row.get("row") in ("intent", "reconcile", "closed")
                   and isinstance(row.get("id"), str) for row in rows):
                return rows
        except FileNotFoundError:
            if not self.path.is_symlink():
                return []
        except (OSError, ValueError):
            pass
        raise LedgerError(f"the ledger of session {self.session} is damaged ({self.path})")

    def add(self, row: str, ident: str, **facts) -> dict:
        made = dict(schema=SCHEMA, row=row, id=ident, at=agent_client.now(), **facts)
        kept = self.rows()
        fd = os.open(self.path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "r+b") as out:
            out.seek(out.read().rfind(b"\n") + 1)
            out.truncate()  # what a dying host left of a row
            out.write(json.dumps(made).encode() + b"\n")
            out.flush()
            os.fsync(out.fileno())
        if not kept:
            folder = os.open(self.path.parent, os.O_RDONLY)
            try:
                os.fsync(folder)
            finally:
                os.close(folder)
        return made

    def open(self) -> dict | None:
        """The turn that was asked for and isn't closed."""
        rows = self.rows()
        closed = {row["id"] for row in rows if row["row"] == "closed"}
        return next((row for row in rows if row["row"] == "intent" and row["id"] not in closed), None)

    def last(self) -> dict | None:
        return next((row for row in reversed(self.rows()) if row["row"] == "closed"), None)

    def reserve(self, *, client: str, operation: str, thread: str | None, prompt: str, decision: dict,
                state: Path, turn: str | None = None) -> dict:
        """Write down a turn before it is handed over. A TURN that was asked before may come again only if it is proven
        that no earlier request of it was sent, and only as the same request in the same place."""
        if held := self.open():
            raise LedgerError(f"turn {held['turn']} of session {self.session} is not settled")
        rows = self.rows()
        states = {row["id"]: row["state"] for row in rows if row["row"] == "closed"}
        had = next((row["thread"] for row in reversed(rows) if row["row"] == "closed" and row["thread"]), thread)
        if thread != had:  # its binding is gone, or names another one. Nobody gave the conversation up
            raise LedgerError(f"session {self.session} had conversation {had}, and another one would know nothing of it")
        asked = dict(client=client, operation=operation, thread=thread, prompt=sha256(prompt))
        for row in rows:
            if turn and row["row"] == "intent" and row["turn"] == turn:
                if states[row["id"]] != "unsent":
                    raise LedgerError(f"turn {turn} was sent or may have been, and is never sent again")
                if any(row[key] != asked[key] for key in asked) or row["decision"]["call"]["request"] != decision["call"]["request"]:
                    raise LedgerError(f"turn {turn} was another request")
        bound = _json(state / f"{self.session}.json") or {}
        return self.add("intent", uuid.uuid4().hex, turn=turn or uuid.uuid4().hex, **asked, decision=decision,
                        attempts=int(bound.get("attempts") or 0), known=[path.name for path in _files(state, self.session)])


def _files(state: Path, session: str) -> list[Path]:
    """Everything that the launcher has written about the attempts of a session."""
    return sorted(path for path in (state / "attempts" / session).glob("*") if path.name != "first-turn.json")


def _json(path: Path):
    """The object in a file, None if there is no file, or False if it can't be used."""
    try:
        found = json.loads(path.read_text())
        return found if isinstance(found, dict) else False
    except FileNotFoundError:
        return False if path.is_symlink() else None
    except (OSError, ValueError):
        return False


def evidence(state: Path, session: str, intent: dict, *, held: bool = False) -> dict:
    """What the launcher's files say about INTENT, as plain facts. HELD: somebody has the session's lock."""
    facts = dict(client=intent["client"], held=held, damaged=None, attempt=None, handed=False, mark=None, end=None)
    files = [path for path in _files(state, session) if path.name not in intent["known"]]
    new = [path for path in files if path.name.endswith(".given.json")]
    bound, first = _json(state / f"{session}.json"), _json(state / "attempts" / session / "first-turn.json")
    if bound is False or first is False or len(new) > 1:
        return dict(facts, damaged="two attempts since" if len(new) > 1 else "binding" if bound is False else "first turn")
    store = intent["client"] not in DIRECT and not bound and os.path.lexists(state / "offline" / session)
    if not new:  # the launcher writes this file before anything else of a turn. So nothing else may be there either
        traces = files or first or store or (bound or {}).get("pending") or (bound or {}).get("attempts", 0) > intent["attempts"]
        return dict(facts, damaged="the request record is gone") if traces else facts
    given, attempt = _json(new[0]), str(new[0]).removesuffix(".given.json") + ".jsonl"
    plan = intent["decision"]["plan"]["effective"]
    if not given or ((given.get("prompt") or {}).get("sha256"), given.get("model"), given.get("effort"), given.get("resumed")) != (
            intent["prompt"], plan["model"], plan["effort"], intent["thread"]):
        return dict(facts, damaged="another request")
    facts["attempt"] = Path(attempt).name
    mine = next((row for row in (bound, first) if row and row.get("attempt") == attempt), None)
    if mine and (mine.get("client") != intent["client"] or intent["thread"] and mine.get("thread") != intent["thread"]):
        return dict(facts, damaged="the binding of another conversation")
    if intent["thread"] and not bound:
        return dict(facts, damaged="the binding is gone")
    if intent["client"] not in DIRECT:
        sent = any(event.get("subtype") == "init" for event in _lines(state, session, facts["attempt"]))
        if not mine and (sent or store):
            return dict(facts, damaged="the binding is gone")  # the worker binds a turn before it keeps or sends anything
        return _worker(facts, bound, mine, intent)
    pending = mine and mine.get("pending")
    # The launcher marks a turn before it starts the client. It opens one file for the client's errors just before the start
    # and one for what the client says just after. From the mark on, a file that is missing proves nothing: it can be lost.
    facts["handed"] = Path(attempt).exists() or bool(pending)
    last = (mine or {}).get("last") or {}
    if not pending and (last.get("missed") == attempt or Path(attempt).with_name(f"{Path(attempt).stem}.missed.json").exists()):
        return dict(facts, end="missed")
    if not facts["handed"] and (mine or Path(attempt).with_suffix(".stderr").exists()):
        return dict(facts, damaged="no stream was kept. Its client could not be started, or the stream is gone")
    if pending and not agent_client.marked(pending):
        return dict(facts, damaged="the mark of an open turn")
    if pending:
        noted = [who for who in (pending["host"], pending.get("client")) if isinstance(who, dict)]
        facts["mark"] = "alive" if not all(map(processes.gone, noted)) else UNNAMED if agent_client.unnoted(pending) else "gone"
    elif mine:
        facts["end"] = dict(exit=last.get("exit"), good=last.get("result") is True) if last.get("ended") else None
    elif facts["handed"] and not bound:
        if agent_client.named(attempt, intent["client"]):
            return dict(facts, damaged="the binding is gone")
        facts["end"] = dict(exit=None, good=False)  # a first turn whose client named no conversation. Its mark goes with its end
    return facts


def _worker(facts, bound, mine, intent):
    """An offline worker binds a turn before it allows the sending, and takes that back only with proof that nothing was sent."""
    if mine:
        facts["handed"] = True
        if mine.get("status") == "pending":
            facts["mark"] = "gone"  # the lock says whether the launcher lives, and its client can't outlive it
        elif mine.get("status") == "ready":
            facts["end"] = dict(exit=None, good=mine.get("phase") not in FAILED, stopped=mine.get("phase") == "cancelled")
        else:
            facts["damaged"] = "binding"
    elif (bound or {}).get("attempts", 0) > intent["attempts"] or (bound or {}).get("status") == "pending":
        facts["damaged"] = "another turn has followed"
    return facts


def judge(facts: dict) -> tuple[str, str]:
    """(state, reason) from the facts alone. What isn't proven is never called unsent or settled."""
    if facts["held"]:
        return "running", "its host or its launcher is still there"
    if facts["damaged"]:
        return "damaged", facts["damaged"]
    if facts["mark"] == "alive":
        return "running", "a process of it may still be at work"
    if facts["end"] == "missed":
        return "missed", "its end was recorded as missed"
    if facts["end"]:
        return "settled", "its end is on record"
    if not facts["handed"] and not facts["mark"]:
        return "unsent", "no client was started for it"
    return "uncertain", ("its client was being started, and nobody knows if it runs" if facts["mark"] == UNNAMED
                         else "it may have arrived, and no end is on record")


def _subtype(end: dict) -> str:
    """The launcher's name for an end that only its binding has."""
    if end["good"]:
        return "success"
    code = end["exit"]
    return "error_cancelled" if end.get("stopped") or code is not None and (code < 0 or code >= 128) else "error_during_execution"


def turn(state: Path, intent: dict, number: int, facts: dict, how: str | None, *, session: str, subtype: str | None = None,
         more: Iterable[dict] = ()) -> turn_events.Trace:
    """The agent turn events of one INTENT, from the stream that the launcher kept and MORE of it. HOW is its state once it
    is closed, and SUBTYPE the launcher's name for its end."""
    effective = intent["decision"]["plan"]["effective"]
    given = dict(started=intent["at"], prompt=dict(sha256=intent["prompt"]), resumed=intent["thread"], model=effective["model"], effort=effective["effort"])
    made = turn_events.Trace(intent["client"], session=session, number=number, attempt=intent["id"], turn=intent["turn"], given=given,
                             evidence=[dict(what="decision", sha256=intent["decision"]["sha256"])])
    if how == "unsent":
        made.not_started()
    elif how or facts["handed"]:
        made.launched()
        for event in (*_lines(state, session, facts["attempt"]), *more):
            made.hear(event)
        if how == "missed":
            made.missed()
        elif how:
            made.settle(facts["end"]["exit"], "error_mismatched_thread" if made.strange else subtype)
    return made


def trace(state: Path, session: str, rows: list[dict]) -> list[dict]:
    """The agent turn events of a session (itl_turns.explain). Those of a closed turn are in the ledger and stay as they were."""
    closed = {row["id"]: row for row in rows if row["row"] == "closed"}
    made = []
    for number, intent in enumerate((row for row in rows if row["row"] == "intent"), 1):
        if intent["id"] in closed:
            made += closed[intent["id"]]["trace"]
        else:
            made += turn(state, intent, number, evidence(state, session, intent), None, session=session).rows
    return made


def close(ledger: Ledger, state: Path, intent: dict, facts: dict, how: str, *, cwd: Path, subtype: str | None = None) -> dict:
    """Close INTENT with everything that its records say now, so that a later change of a file changes no answer."""
    session, rows, more = ledger.session, ledger.rows(), []
    number = sum(row["row"] == "intent" for row in rows)
    if how == "settled":
        subtype = subtype or _subtype(facts["end"])
        if intent["client"] not in DIRECT and not any(event.get("type") == "result" for event in _lines(state, session, facts["attempt"])):
            more = _worker_end(intent["client"], state, session, cwd, subtype)
    made = turn(state, intent, number, facts, how, session=session, subtype=subtype, more=more)
    answer = None
    if how == "settled":
        found = itl_turns.explain([*trace(state, session, [row for row in rows if row["id"] != intent["id"]]), *made.rows])["attempts"][-1]
        answer = dict(outcome=found["outcome"], thread=found["conversation"], tools=found["tools"], used=found["used"], cost=found["cost"],
                      reply=reply(state, session, intent["client"], facts["attempt"], more))
    return ledger.add("closed", intent["id"], state=how, turn=intent["turn"], attempt=facts["attempt"], thread=made.conversation or intent["thread"],
                      answer=answer, trace=made.rows)


def _worker_end(client, state, session, cwd, subtype):
    """What the launcher had still to pass on at the end, from the worker's own verified record. Nothing if that one has a gap.

    It writes the results of the tools, the closing words and the result one after the other, and for a turn that did not
    succeed the result alone. So each of them may be there already."""
    from factory.clients import offline_transcript
    try:
        bound = json.loads((state / f"{session}.json").read_text())
        store, record, cut, validate = offline_transcript.verified(client, session, cwd, state, None)
        if cut["attempt"] != bound["attemptId"]:
            return []
        history = offline_transcript.replay(store, record)[1].history
        validate()
        amounts = offline_transcript.result_fields(client, session, cwd, state, bound["attemptId"])
        said = [block["text"] for row in history if row.get("type") == "assistant" and isinstance(row["message"]["content"], list)
                for block in row["message"]["content"] if block.get("type") == "text"]
        kept = [(event["type"], block) for event in _lines(state, session, Path(bound["attempt"]).name) if event.get("type") in ("assistant", "user")
                for block in event["message"]["content"]]
        calls = [block["id"] for _, block in kept if block.get("type") == "tool_use"]
        ends = [dict(type="tool_result", tool_use_id=calls[result.get("call", position) - 1], is_error=result["status"] != "completed")
                for position, result in enumerate(amounts.get("tool_results", ()), 1)]
    except (agent_client.Problem, OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
        return []
    about, good = dict(client=client, thread_id=bound["thread"]), subtype == "success"
    words = said[-1] if good and said else None
    more = []
    if good and not any(kind == "user" for kind, _ in kept):
        more.append(dict(about, type="user", message=dict(content=ends)))
    if words is not None and not any(block.get("type") == "text" for _, block in kept):
        more.append(dict(about, type="assistant", message=dict(content=[dict(type="text", text=words)])))
    return [*more, dict(about, type="result", subtype=subtype, is_error=not good, result=words, **amounts)]


def _lines(state, session, name):
    if not name:
        return []
    try:
        text = (state / "attempts" / session / name).read_text(errors="replace")
    except OSError:
        return []
    found = []
    for line in text.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict):
            found.append(event)
    return found


def reply(state: Path, session: str, client: str, name: str, more: Iterable[dict] = ()) -> str | None:
    """The agent's closing words, as the launcher would have passed them on."""
    if client == "codex":
        try:
            if said := (state / "attempts" / session / name).with_suffix(".last.md").read_text().strip():
                return said
        except OSError:
            pass
    said = None
    for event in (*_lines(state, session, name), *more):
        if client == "codex" and event.get("type") == "item.completed" and (event.get("item") or {}).get("type") == "agent_message":
            said = event["item"].get("text") or said
        elif client == "agy" and event.get("event") == "result":
            said = (event.get("result") or {}).get("response") or said
        elif client not in DIRECT and event.get("type") == "result":
            said = event.get("result")
    return said.strip() if isinstance(said, str) else None
