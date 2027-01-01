"""Start, resume, stop and recover a turn **with stand-ins only**. It has no way to a live client.

Every operation goes through the command that the loops use, `agent_client.py`, in an environment built here from nothing:
the stand-in of this checkout, a home and state folder of its own and the system's PATH. No setting turns that off. A live
client is a separate decision, and until then the loops start their turns as before.

These are ordinary functions. Nobody chooses between implementations of them, so they are in no plugin catalog. The
clients differ in what they can do, and ABILITIES says how. An operation that a client lacks is refused.

    verify               which instructions were checked, and by what kind of evidence
    start resume cancel  a new conversation, the next turn of exactly the bound one, a stop
    settle               what became of the last turn, if its host died. Gives a finished turn's answer and starts nothing
    inspect              absent, ready, unsettled or damaged, and the bound conversation
    compact              not agy, which compacts by itself and has no command for it
    recover              settle a turn whose end was missed and start nothing. The offline workers know how it ended.
                         Codex and agy only record the miss
    summarize            one closing result, the tools and the usage of a turn's stream
    history              all turns of a session with their tools, usage and gaps (engine/python/turns.md)

Every turn is in a ledger before it is handed over (turn_ledger.py). Nothing follows it until it is closed there.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable
from contextlib import ExitStack
from dataclasses import dataclass, field
import fcntl
from functools import wraps
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import threading

from engine.python import itl_plugins, itl_turns
from factory.clients import agent_client, harness_decision, harness_plugins, managed_worker, turn_ledger

ROOT = harness_plugins.ROOT
COMMAND = ROOT / "llm-dlc/tools/agent_client.py"
STANDINS = {"codex": "codex_standin.py", "agy": "agy_standin.py"}  # the offline workers bring their own, in a sandbox
_TURNS = frozenset(("verify", "start", "resume", "inspect", "settle", "compact", "recover"))
ABILITIES = {"claude": frozenset(("verify",)),  # the shell loop starts its turns
             "codex": _TURNS, "agy": _TURNS - {"compact"}, **dict.fromkeys(agent_client.OFFLINE_CLIENTS, _TURNS)}
EVIDENCE = {"codex": "rendered", "claude": "sources", "agy": "sources", "opencode": "sources", "pi": "sources"}
ENDINGS = {"answered": "success", "cancelled": "error_cancelled", "mismatched": "error_mismatched_thread"}
OUTCOMES = {"error_cancelled": "cancelled", "error_timeout": "cancelled", "error_mismatched_thread": "mismatched",
            agent_client.SIGN_IN_SUBTYPE: "signed-out"}
GRACE = 30  # seconds for a stopped turn to end its client and write its result


class HarnessError(RuntimeError):
    """The operation was refused here, and no client was started for it."""


def ability(operation):
    """An operation that only the clients with this ability take. Any other is refused before anything runs for it."""
    @wraps(operation)
    def checked(self, *args, **kwargs):
        if operation.__name__ not in ABILITIES[self.client]:
            raise HarnessError(f"{self.client} has no {operation.__name__}")
        return operation(self, *args, **kwargs)
    return checked


def _event(line: str) -> dict | None:
    """The event on a line of a stream, or None for anything else, such as a line that was cut off."""
    try:
        event = json.loads(line)
    except ValueError:
        return None
    return event if isinstance(event, dict) else None


def summarize(lines: Iterable[str]) -> dict:
    """How a turn ended, from its stream alone. Only one closing result at the very end settles it.

    `answered`, `failed`, `cancelled`, `mismatched` and `signed-out` are the client's word. `incomplete` is a stream that
    was cut off and `ambiguous` one that goes on after its result: neither says whether the work was done."""
    events, broken = [], 0
    for line in lines:
        if (event := _event(line)) is not None:
            events.append(event)
        elif line.strip():
            broken += 1
    results = [event for event in events if event.get("type") == "result"]
    started, finished = [], []
    for event in events:
        content = (event.get("message") or {}).get("content") if isinstance(event.get("message"), dict) else None
        for block in content if isinstance(content, list) else ():
            if isinstance(block, dict) and block.get("type") == "tool_use":
                started.append(block.get("id"))
            elif isinstance(block, dict) and block.get("type") == "tool_result":
                finished.append(block.get("tool_use_id"))
    # Codex's stream passes on no result of a tool (agent_client.translate), so none is known to have finished or not.
    silent = any(event.get("client") == "codex" for event in events)
    summary = dict(outcome="incomplete", thread=None, reply=None, usage=None, cost=None, unreadable=broken, results=len(results),
                   tools=dict(started=len(started), finished=None if silent else len(finished)),
                   compactions=sum(event.get("subtype") == "compact_boundary" for event in events),
                   bound=any(event.get("subtype") == "init" for event in events))
    if len(results) > 1 or results and events[-1] is not results[0]:
        return dict(summary, outcome="ambiguous")
    if not results:
        return summary
    result, = results
    good = result.get("subtype") == "success" and not result.get("is_error")
    return dict(summary, outcome="answered" if good else OUTCOMES.get(result.get("subtype"), "failed"),
                thread=result.get("thread_id"), reply=result.get("result"), usage=result.get("usage"),
                cost=result.get("turn_cost_usd"))


class Attempt:
    """One turn that was asked for. Its stream is read as it comes, so a caller can wait for an event and then stop it."""

    def __init__(self, argv: list[str], cwd: Path, env: dict, claim: int | None = None,
                 closed: Callable[[dict], None] = lambda summary: None):
        """The launcher inherits CLAIM, the session's lock (turn_ledger). CLOSED gets the summary before the caller does."""
        self._closed, self.held = closed, ExitStack()
        self.lines: list[str] = []
        self._more, self._ended = threading.Condition(), False
        self._errors = tempfile.TemporaryFile("w+")
        self.process = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                        stderr=self._errors, text=True, errors="replace", start_new_session=True,
                                        pass_fds=() if claim is None else (claim,))
        self._reader = threading.Thread(target=self._read, daemon=True)
        self._reader.start()

    def _read(self):
        try:
            for line in self.process.stdout:
                with self._more:
                    self.lines.append(line)
                    self._more.notify_all()
        finally:
            with self._more:  # said here, because this thread is still alive when a waiter wakes up
                self._ended = True
                self._more.notify_all()

    def saw(self, wanted: Callable[[dict], bool], timeout: float = GRACE) -> bool:
        """Wait until the stream has an event that WANTED accepts. False if it ended or the time ran out first."""
        def there():
            return any(wanted(event) for event in map(_event, self.lines) if event is not None)
        with self._more:
            self._more.wait_for(lambda: there() or self._ended, timeout)
            return there()

    def finish(self, timeout: float = 120) -> dict:
        """Wait for the end. A turn that does not end in time is stopped, and its client with it."""
        try:
            code = self.process.wait(timeout)
        except subprocess.TimeoutExpired:
            code = self._stop()
        self._reader.join(GRACE)
        self.process.stdout.close()
        self._errors.seek(0)
        said = self._errors.read().strip()
        self._errors.close()
        summary = dict(summarize(self.lines), exit=code, said=said)
        # The command exits 2 without a stream if it refused the request before it started anything.
        summary = dict(summary, outcome="refused") if code == 2 and not self.lines else summary
        try:
            self._closed(summary)
        finally:
            self.held.close()
        return summary

    def cancel(self) -> dict:
        """Ask the turn to stop and wait for what it says. It may have finished first, and then that is the answer."""
        self._stop()
        return self.finish()

    def _stop(self) -> int:
        self.process.terminate()
        try:
            return self.process.wait(GRACE)
        except subprocess.TimeoutExpired:
            os.killpg(self.process.pid, signal.SIGKILL)
            return self.process.wait()


@dataclass
class Rehearsal:
    """A disposable home for one client's stand-in. BASE must be outside the checkout. SCRIPT says how each turn goes."""
    client: str
    base: Path
    script: str = "ok"
    extra: dict = field(default_factory=dict)  # further settings of the stand-in itself
    catalog: itl_plugins.Catalog | None = None  # the one that turns are planned with, by default this checkout's

    def __post_init__(self):
        self.base = Path(self.base).resolve()
        if self.client not in agent_client.ADAPTERS:
            raise HarnessError(f"unknown client {self.client}")
        if self.base.is_relative_to(ROOT) or ROOT.is_relative_to(self.base):
            raise HarnessError("rehearse in a folder outside the checkout")
        if strange := sorted(name for name in self.extra if not name.startswith(("CODEX_STANDIN_", "AGY_STANDIN_"))):
            raise HarnessError(f"{', '.join(strange)} is no setting of a stand-in")
        self.work, self.state, self.home = (self.base / name for name in ("work", "state", "home"))
        for folder in (self.work, self.state, self.home):
            folder.mkdir(parents=True, exist_ok=True)
        self.log = self.base / "launches.jsonl"

    @property
    def env(self) -> dict:
        """Nothing is inherited: no account, no journal, no PATH with a real client and no other session's identity."""
        env = {"PATH": os.defpath, "HOME": str(self.home), "TMPDIR": str(self.base), "LANG": "C.UTF-8", "ITL_UNDER_TEST": "1",
               "XDG_CACHE_HOME": str(self.home / "cache"), "XDG_STATE_HOME": str(self.home / "state"),
               "CODEX_HOME": str(self.home / "codex"), "AGENT_CLIENT_STATE": str(self.state)}
        # Both are always set, also for the other clients: no name is ever left to be looked up.
        env |= {f"AGENT_CLIENT_{name.upper()}": str(Path(__file__).with_name(script)) for name, script in STANDINS.items()}
        for name in STANDINS:
            env |= {f"{name.upper()}_STANDIN_{key}": value for key, value in
                    (("STATE", str(self.base / f"{name}-standin")), ("LOG", str(self.log)), ("MODES", self.script))}
        return env | self.extra

    def _ask(self, *args, **env) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(COMMAND), *args, "--cwd", str(self.work)], cwd=self.work,
                              env=self.env | env, capture_output=True, text=True, timeout=120)

    def launches(self) -> int:
        """How many turns or compactions reached the client itself. An offline worker reports a text only once it was sent."""
        if self.client in STANDINS:
            calls = [json.loads(line).get("argv") for line in self.log.read_text().splitlines()] if self.log.exists() else []
            return sum(bool(argv) and argv[0] != "debug" for argv in calls)  # `debug` only renders the instructions
        return sum(event.get("subtype") == "init" for event in self._kept())

    def endings(self) -> int:
        """How many closing results the clients gave, counted in what they streamed and not in the ledger."""
        closing = dict(codex=("type", ("turn.completed", "turn.failed")), agy=("event", ("result",))).get(self.client, ("type", ("result",)))
        return sum(event.get(closing[0]) in closing[1] for event in self._kept())

    def _kept(self):
        return [event for path in self.state.glob("attempts/*/*.jsonl") for line in path.read_text(errors="replace").splitlines()
                if (event := _event(line)) is not None]

    @ability
    def verify(self, folder: Path | None = None) -> dict:
        """Check the instructions of FOLDER. `rendered` is what the client says it would give a model, `sources` only files."""
        ran = subprocess.run([sys.executable, str(COMMAND), "instructions", "--client", self.client, "--cwd", str(folder or self.work)],
                             cwd=self.work, env=self.env, capture_output=True, text=True, timeout=120)
        try:
            found = json.loads(ran.stdout)
        except ValueError:
            raise HarnessError(f"the instructions could not be checked: {ran.stderr.strip()}") from None
        return dict(evidence=EVIDENCE[self.client], complete=ran.returncode == 0 and not found["problems"],
                    problems=found["problems"], sources=[dict(path=row["path"], sha256=row["sha256"]) for row in found["sources"]])

    @ability
    def inspect(self, session: str) -> dict:
        """What the session is bound to. A file that is there and cannot be used is `damaged`, never `absent`. A turn
        without a recorded end makes it `unsettled`."""
        path, store = self.state / f"{session}.json", self.state / "offline" / session
        try:
            bound = json.loads(path.read_text())
        except (OSError, ValueError):
            bound = None
        if not isinstance(bound, dict) or not bound.get("thread"):
            status, first = "damaged" if os.path.lexists(path) or os.path.lexists(store) else "absent", None
            if status == "absent":
                try:
                    first = agent_client.read_first(self.state / "attempts" / session / "first-turn.json", session)
                except agent_client.Problem:
                    status = "damaged"
            if first:  # it has named no conversation yet, and only its own client can be settled
                status = "unsettled" if first["client"] == self.client else "damaged"
            return dict(status=status, client=first and first["client"], thread=None, attempts=first and first.get("attempts"))
        mine = bound.get("client") == self.client
        if bound.get("pending") is not None and not agent_client.marked(bound["pending"]):
            mine = False  # nobody can tell from this mark if a client is at work
        usable = mine and not bound.get("pending") and (
            self.client in STANDINS or managed_worker.ready(bound, self.state, self.work, session))
        status = "ready" if usable else "unsettled" if mine and (bound.get("pending") or bound.get("status") == "pending") else "damaged"
        return dict(status=status, client=bound.get("client"), thread=bound["thread"], attempts=bound.get("attempts"))

    def ledger(self, session: str) -> turn_ledger.Ledger:
        return turn_ledger.Ledger(self.base / "ledger", session)

    def _turn(self, session, prompt, model, effort, turn, thread=None) -> Attempt:
        """Write the turn down and hand it over. The session stays claimed until the launcher and this host let go of it."""
        decision = harness_decision.freeze(self.client, model, effort, catalog=self.catalog)
        if decision["plan"]["outcome"] != "proposed":
            raise HarnessError("; ".join(decision["plan"]["reasons"]))
        args = ["run", "--client", self.client, "--session", session, "--model", model, "--effort", effort, "--cwd", str(self.work)]
        env = self.env
        if self.client in agent_client.OFFLINE_CLIENTS:
            args += ["--offline-commands", self.script]
        if thread:
            args.append("--require-thread")
            env |= {"FEATURE_LOOP_REQUIRE_RESUME": thread}  # the command checks it again when it reads the binding
        ledger = self.ledger(session)
        with ExitStack() as held:
            try:
                claim = held.enter_context(ledger.claim(passed_on=True))
                held.callback(fcntl.flock, claim, fcntl.LOCK_UN)  # runs if no launcher was started, or once it has ended (Attempt.finish)
                self._expect(session, thread)
                intent = ledger.reserve(client=self.client, operation="resume" if thread else "fresh", thread=thread, prompt=prompt,
                                        decision=decision, state=self.state, turn=turn)
            except turn_ledger.LedgerError as exc:
                raise HarnessError(str(exc)) from None
            attempt = Attempt([sys.executable, str(COMMAND), *args, "--", prompt], self.work, env, claim,
                              lambda summary: self._ended(ledger, intent, summary))
            attempt.turn, attempt.held = intent["turn"], held.pop_all()
        return attempt

    def _expect(self, session, thread):
        found = self.inspect(session)
        if not thread and found["status"] != "absent":
            raise HarnessError(f"session {session} is {found['status']}: a new conversation would know nothing of the one it had")
        if thread and (found["status"] != "ready" or found["thread"] != thread or found["client"] != self.client):
            raise HarnessError(f"session {session} is {found['status']} with {found['client']} {found['thread']}, "
                               f"and not ready with {self.client} {thread}")

    def _ended(self, ledger, intent, summary):
        """Close a turn whose launcher has ended. What the launcher recorded decides, and its stream only names the ending."""
        facts = turn_ledger.evidence(self.state, ledger.session, intent)
        state, _ = turn_ledger.judge(facts)
        if state == "settled" and summary["outcome"] not in ("incomplete", "ambiguous"):
            turn_ledger.close(ledger, self.state, intent, facts, state, cwd=self.work,
                              subtype=ENDINGS.get(summary["outcome"], "error_during_execution"))
        elif state == "unsent":
            turn_ledger.close(ledger, self.state, intent, facts, state, cwd=self.work)

    @ability
    def settle(self, session: str) -> dict:
        """What became of the last turn of a session, from its records alone. Starts no client and sends nothing.

        A finished turn is closed here and `completion` has its answer. Asking again gives the same answer, with `again`.
        An `unsent` turn is closed as well, and only that one may be asked once more, as `turn`. A turn that is `running`,
        `uncertain` or `damaged` stays as it is and holds the session. `recover` can give up on an uncertain one."""
        ledger = self.ledger(session)
        try:
            with ledger.claim():
                intent = ledger.open()
                if not intent:
                    return self._answer(ledger, again=True)
                facts = turn_ledger.evidence(self.state, session, intent)
                state, reason = turn_ledger.judge(facts)
                if state == "uncertain" and self.client in agent_client.OFFLINE_CLIENTS:  # such a worker has proof of its own
                    ledger.add("reconcile", intent["id"])
                    if self._ask("reconcile", "--client", self.client, "--session", session).returncode == 0:
                        facts = turn_ledger.evidence(self.state, session, intent)
                        state, reason = turn_ledger.judge(facts)
                if state not in turn_ledger.CLOSED:
                    return dict(state=state, reason=reason, turn=intent["turn"], again=False, completion=None)
                turn_ledger.close(ledger, self.state, intent, facts, state, cwd=self.work)
                return self._answer(ledger, again=False)
        except turn_ledger.LedgerError as exc:
            held = "is in use" in str(exc)
            return dict(state="running" if held else "damaged", reason=str(exc), turn=None, again=False, completion=None)

    def _answer(self, ledger, again):
        last = ledger.last()
        if not last:
            return dict(state="absent", reason="no turn was asked for", turn=None, again=False, completion=None)
        return dict(state=last["state"], reason="closed in the ledger", turn=last["turn"], again=again, completion=last["answer"])

    def history(self, session: str) -> dict:
        """Every turn of a session by one reader: which attempt ran, its tools, and each token once (itl_turns.explain)."""
        return itl_turns.explain(turn_ledger.trace(self.state, session, self.ledger(session).rows()))

    @ability
    def start(self, session: str, prompt: str, model: str, effort: str, *, turn: str | None = None) -> Attempt:
        """The first turn of a new conversation. A session that has or had one is refused. TURN asks an unsent one again."""
        self._expect(session, None)
        return self._turn(session, prompt, model, effort, turn)

    @ability
    def resume(self, session: str, thread: str, prompt: str, model: str, effort: str, *, turn: str | None = None) -> Attempt:
        """The next turn of exactly THREAD, the conversation that the host recorded. Anything else is refused."""
        if not thread:
            raise HarnessError("a turn is resumed in the conversation that it names, and none was named")
        self._expect(session, thread)
        return self._turn(session, prompt, model, effort, turn, thread)

    def cancel(self, attempt: Attempt) -> dict:
        return attempt.cancel()

    @ability
    def compact(self, session: str, thread: str) -> dict:
        ledger = self.ledger(session)
        try:
            with ledger.claim():
                found = self.inspect(session)
                if found["status"] != "ready" or found["thread"] != thread:
                    raise HarnessError(f"session {session} is {found['status']} with {found['thread']}, and not ready with {thread}")
                if ledger.open():
                    raise HarnessError(f"the last turn of session {session} is not settled")
                ran = self._ask("compact", "--client", self.client, "--session", session, FEATURE_LOOP_REQUIRE_RESUME=thread)
        except turn_ledger.LedgerError as exc:
            raise HarnessError(str(exc)) from None
        return dict(summarize(ran.stdout.splitlines()), exit=ran.returncode, said=ran.stderr.strip())

    @ability
    def recover(self, session: str) -> dict:
        """Settle a turn whose end the host did not see. Starts no client. An offline worker's own records say how it
        ended. For Codex and agy the end is recorded as missed, once the turn's processes have ended. Then the turn is
        closed in the ledger as well and never sent again. If its end turns out to be known, `settle` has the answer."""
        ledger = self.ledger(session)
        try:
            with ledger.claim():
                if intent := ledger.open():
                    if turn_ledger.evidence(self.state, session, intent)["mark"] == turn_ledger.UNNAMED:
                        raise HarnessError(f"the host of turn {intent['turn']} died while it started the client, and nobody knows "
                                           "if that one runs. Look for it. Once you know that none does, use the launcher's "
                                           "`reconcile --no-client-runs` and settle again")
                    ledger.add("reconcile", intent["id"])
                ran = self._ask("reconcile", "--client", self.client, "--session", session)
                if ran.returncode:
                    raise HarnessError(ran.stderr.strip())
                if intent:
                    facts = turn_ledger.evidence(self.state, session, intent)
                    if turn_ledger.judge(facts)[0] == "missed":
                        turn_ledger.close(ledger, self.state, intent, facts, "missed", cwd=self.work)
        except turn_ledger.LedgerError as exc:
            raise HarnessError(str(exc)) from None
        found = json.loads(ran.stdout)
        return dict(status=found["status"], recovered=found["recovered"], thread=found.get("thread"))
