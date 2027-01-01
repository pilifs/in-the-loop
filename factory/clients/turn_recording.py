"""Records the agent turn events of a real launch (engine/python/turns.md), beside what the launcher records already.

It is off. `ITL_AGENT_TURNS` names the clients to record, as in `codex,agy`, and nothing here sets it. The events go to the
journal that the launch is observed in (ITL_EVENT_CLI), so a launch without one records nothing.

    tell = start(client, session, number, given, cwd=..., state=..., attempt=..., stream=...)
    tell("launched"); tell("hear", event); tell("compacted", "auto"); tell("ended", code, subtype, usd)

Nothing that goes wrong here reaches the client or the launcher's own output. Until the end of an attempt is recorded, a
note about it lies in the state folder. If the host is killed or the journal fails, the next turn of the session finds the
note and records the rest from the stream that the launcher kept. What cannot be found again is marked as missing.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sys
import uuid

from engine.python import itl_events
from factory.base import processes
from factory.clients.turn_events import Trace, itl_turns

SWITCH = "ITL_AGENT_TURNS"
TIMEOUT = 5  # seconds for each call of the journal, as for the other observations (factory_launch.py)
GROUP = 128  # events that may wait for a call
LOOKUP = 256
TRIES = 3  # how many launches try to record the rest of an earlier attempt before its note goes


def silent(*_) -> None:
    """What a launch without a recording tells its events to."""


def wanted(client: str, env=None) -> bool:
    env = os.environ if env is None else env
    return client in env.get(SWITCH, "").split(",") and os.path.isabs(env.get("ITL_EVENT_CLI") or "")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _note(path: Path, data: dict) -> None:
    draft = path.with_suffix(f".{os.getpid()}.draft")
    draft.write_text(json.dumps(data))
    os.replace(draft, path)


def _warn() -> None:
    print("agent turn events unavailable, continuing client", file=sys.stderr)


class Recorder:
    """The events of one attempt on their way to the journal. Call it with the name of what happened."""

    def __init__(self, history, trace: Trace, path: Path, note: dict):
        self.history, self.trace, self.path, self.note = history, trace, path, note
        self.sent, self.broken, self.over = 0, False, False

    def __call__(self, what: str, *args) -> None:
        if self.over:
            return
        try:
            if what in ("ended", "not_started"):
                self.over = True
                self.note["end"] = dict(zip(("code", "subtype", "usd", "stopped"), args)) if args else {"started": False}
                _note(self.path, self.note)  # first, so that the end is known if the journal fails now
            if self.broken:
                return
            getattr(self, "_" + what)(*args)
            if len(self.trace.rows) - self.sent >= GROUP:
                self.flush()
        except Exception:
            self.broken = True
            _warn()

    def flush(self) -> None:
        self.history.append_batches(self.trace.rows[self.sent:])
        self.sent = len(self.trace.rows)

    def _launched(self) -> None:
        self.trace.launched()
        self.flush()

    def _hear(self, event: dict) -> None:
        bound = self.trace.conversation
        self.trace.hear(event)
        if self.trace.conversation != bound:
            self.flush()

    def _compacted(self, trigger: str) -> None:
        self.trace.add("ContextCompacted", trigger=trigger)
        self.flush()

    def _unseen(self) -> None:
        self.trace.lost()

    def _not_started(self) -> None:
        self._ended()

    def _ended(self, *_) -> None:
        _close(self.trace, self.note["end"])
        self.flush()
        self.path.unlink()


def _close(trace: Trace, end: dict | None) -> None:
    if end is None:
        trace.missed()
    elif not end.get("started", True):
        trace.not_started()
    else:
        if end.get("stopped"):
            trace.add("CancelRequested")
        if end.get("usd") is not None and not trace.unanswered:
            trace.cost(end["usd"])
        trace.settle(end["code"], end.get("subtype") or trace.said(end["code"]))


def start(client: str, session: str, number: int, given: dict, *, cwd: Path, state: Path, stream: Path | None = None,
          attempt: str | None = None, log=None) -> Callable[..., None]:
    """Reserve an attempt before its client is started, and return what to tell its events to. STREAM is the file in which
    the launcher keeps what the client says. LOG reads the compactions that a client keeps in a log of its own: `log.end`
    says where the log of a conversation ends now, and `log.count` how many follow that place, or None if nobody can know."""
    try:
        history = itl_events.Events(cwd, os.environ["ITL_EVENT_CLI"], timeout=TIMEOUT)
        if not re.fullmatch(r"[0-9A-Za-z-]+", session):
            raise ValueError("no name for a folder")
        folder = state / "turn-events" / session
        folder.mkdir(parents=True, exist_ok=True)
        _settle_others(history, client, folder, stream, log)
        attempt = attempt or uuid.uuid4().hex
        trace = Trace(client, session=session, number=number, attempt=attempt, given=given, clock=_now, log=log is not None)
        path = folder / f"{attempt}.json"
        note = {"client": client, "attempt": attempt, "number": number, "stream": str(stream) if stream else None, "host": processes.identity()}
        note["reserved"] = trace.rows[0]
        if log:
            note["log"] = log.end(given.get("resumed"))
        _note(path, note)
        recorder = Recorder(history, trace, path, note)
        recorder.flush()
        return recorder
    except Exception:
        _warn()
        return silent


def settle(history, client: str, attempt: str, code: int, lines: list[str] | None, *, state: Path,
           cost: Callable[[str, int], float | None]) -> None:
    """Record an attempt whose client the loop ran itself: everything after its reservation. LINES is the stream, if it is
    certainly the one of this attempt. Otherwise nobody knows how it ended. COST says what this turn of a session cost."""
    try:
        for path in (state / "turn-events").glob(f"*/{attempt}.json"):
            note = json.loads(path.read_text())
            end = None if lines is None else {"code": code, "usd": cost(path.parent.name, note["number"])}
            # The stream is gone with the next turn. So keep its events, which hold no words of it, until the journal has them.
            note["rows"] = [note["reserved"], *_rest([note["reserved"]], lines, end)]
            _note(path, note)
            history.append_batches(note["rows"])
            path.unlink()
    except Exception:
        _warn()


def _place(path: Path) -> tuple[int, str]:
    """The order of the files that a session's turns and compactions leave (agent_client.attempt_path)."""
    number, _, rest = path.name.partition(".")[0].partition("-")
    return int(number) if number.isdigit() else -1, rest


def _last(stream: Path, now: Path | None) -> bool:
    """Whether nothing was launched for the session between the attempt of this STREAM and the one that starts NOW."""
    return not any(_place(other) > _place(stream) for other in stream.parent.iterdir() if now is None or _place(other) != _place(now))


def _settle_others(history, client, folder, now, log) -> None:
    """Record the end of every earlier attempt of this session that still has a note. One whose host may run is left alone."""
    for path in sorted(folder.glob("*.json")):
        note = json.loads(path.read_text())
        if note["client"] != client or not (note.get("end") or "rows" in note or processes.gone(note["host"])):
            continue
        try:
            lines = Path(note["stream"]).read_text(errors="replace").split("\n")
        except (OSError, TypeError):
            lines = None
        try:
            compactions = None
            if log:  # what follows in the log belongs to this attempt only if nothing else was launched since
                known = note.get("log") is not None and _last(Path(note["stream"]), now)
                compactions = lambda thread: log.count(thread, note["log"]) if known else None  # noqa: E731
            if "rows" in note:
                history.append_batches(note["rows"])  # what is there already stays as it is
            else:
                complete(history, client, note["attempt"], lines, note.get("end"), compactions)
        except Exception:
            note["tries"] = note.get("tries", 0) + 1
            if note["tries"] < TRIES:
                _note(path, note)
                return  # the journal may be down, and then the others would wait for it as well
        path.unlink()


def _recorded(history, client, attempt) -> tuple[list[dict], bool]:
    """The events of an attempt that the journal has, up to the first one that it lacks, and whether its end is there."""
    kept, source = [], itl_turns.SOURCE + client
    while True:
        wanted_ids = [itl_turns.identity(source, f"{attempt}/{len(kept) + n}") for n in range(LOOKUP)]
        found = history.lookup(wanted_ids)
        for ident in wanted_ids:
            if ident not in found:
                return kept, any(row["kind"] == "TurnSettled" for row in [*kept, *found.values()])
            kept.append(found[ident])


def _same(made, kept) -> bool:
    return all(made[name] == kept[name] for name in ("kind", "data", "inputs"))


def complete(history, client: str, attempt: str, lines: Iterable[str] | None, end: dict | None, compactions=None) -> None:
    """Record what the journal lacks of an attempt whose reservation it has. LINES is the client's stream, or None if nobody
    kept it, and END what the launcher saw, or None if nobody saw one. Once the end is there, nothing is added.
    COMPACTIONS counts those of the attempt in the client's own log, or says None if nobody can."""
    kept, settled = _recorded(history, client, attempt)
    if kept and not settled:
        history.append_batches(_rest(kept, lines, end, compactions))


def _rest(kept: list[dict], lines, end, compactions=None) -> list[dict]:
    """The events that are missing after those that were KEPT, up to the end of the attempt."""
    log = compactions is not None
    trace = Trace.again(kept[0])
    events = heard(lines or ())

    def noticed():  # these came from the client's log, so its stream doesn't have them
        while log and trace.next < len(kept) and kept[trace.next]["kind"] == "ContextCompacted":
            trace.add("ContextCompacted", trigger=kept[trace.next]["data"]["trigger"])

    refused = end is not None and not end.get("started", True)
    started = len(kept) > 1 or bool(events) or end is not None and not refused
    try:
        if started:
            trace.launched()
            noticed()
        for event in events:
            trace.hear(event)
            noticed()
        whole = (lines is not None or refused) and len(trace.rows) >= len(kept) and all(map(_same, trace.rows, kept))
    except (TypeError, ValueError, AttributeError, KeyError):  # an event that no reader of ours can take
        whole = False
    if not whole:
        trace = Trace.again(kept[0], after=len(kept))
        trace.conversation = next((row["data"]["conversation"] for row in kept if row["kind"] == "ConversationBound"), None)
        if started and len(kept) == 1:
            trace.launched()
        trace.lost()
    if log and trace.conversation:
        seen = sum(row["kind"] == "ContextCompacted" for row in kept)
        there = compactions(trace.conversation)
        if there is None:
            trace.lost()
        for _ in range(seen, there or 0):
            trace.add("ContextCompacted", trigger="auto")
    _close(trace, end)
    return trace.rows[len(kept):] if whole else trace.rows


def heard(lines: Iterable[str]) -> list[dict]:
    """The events of a kept stream. A line that can't be read is passed over, as the launcher does."""
    events = []
    for line in lines:
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict):
            events.append(event)
    return events
