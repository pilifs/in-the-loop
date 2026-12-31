"""Start, resume, stop and recover a turn through the plugin catalog, **with stand-ins only**. It has no way to a live client.

Every operation goes through the command that the loops use, `agent_client.py`, in an environment built here from nothing:
the stand-in of this checkout, a home and state folder of its own and the system's PATH. No setting turns that off. A live
client is a separate decision, and until then the loops start their turns as before.

What a client can do differs, so each ability is an interface of its own that its component.toml lists or leaves out.

    harness-instructions/v1  verify               which instructions were checked, and by what kind of evidence
    harness-execution/v1     start resume cancel  a new conversation, the next turn of exactly the bound one, a stop
    harness-session/v1       inspect              absent, ready, unsettled or damaged, and the bound conversation
    harness-compaction/v1    compact              not agy, which compacts by itself and has no command for it
    harness-recovery/v1      recover              settle a turn whose end was missed and start nothing. The offline
                                                  workers know how it ended. Codex and agy only record the miss
    harness-events/v1        summarize            one closing result, the tools and the usage of a turn's stream

A caller that asks for an ability the client lacks is refused by the catalog, before any code of the client is loaded.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from functools import partial
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import threading

from engine.python import itl_plugins
from factory.clients import agent_client, harness_plan, harness_plugins, managed_worker

ROOT = harness_plugins.ROOT
COMMAND = ROOT / "llm-dlc/tools/agent_client.py"
STANDINS = {"codex": "codex_standin.py", "agy": "agy_standin.py"}  # the offline workers bring their own, in a sandbox
SCRIPTED = (*STANDINS, *agent_client.OFFLINE_CLIENTS)
EVIDENCE = {"codex": "rendered", "claude": "sources", "agy": "sources", "opencode": "sources", "pi": "sources"}
OUTCOMES = {"error_cancelled": "cancelled", "error_timeout": "cancelled", "error_mismatched_thread": "mismatched",
            agent_client.SIGN_IN_SUBTYPE: "signed-out"}
GRACE = 30  # seconds for a stopped turn to end its client and write its result


class HarnessError(RuntimeError):
    """The operation was refused here, and no client was started for it."""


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

    def __init__(self, argv: list[str], cwd: Path, env: dict):
        self.lines: list[str] = []
        self._more, self._ended = threading.Condition(), False
        self._errors = tempfile.TemporaryFile("w+")
        self.process = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                        stderr=self._errors, text=True, errors="replace", start_new_session=True)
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
        return dict(summary, outcome="refused") if code == 2 and not self.lines else summary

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
        """How many turns or compactions reached the client itself."""
        if self.client in STANDINS:
            calls = [json.loads(line).get("argv") for line in self.log.read_text().splitlines()] if self.log.exists() else []
            return sum(bool(argv) and argv[0] != "debug" for argv in calls)  # `debug` only renders the instructions
        return len(list(self.state.rglob("*.given.json")))

    # harness-instructions/v1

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

    # harness-session/v1

    def inspect(self, session: str) -> dict:
        """What the session is bound to. A file that is there and cannot be used is `damaged`, never `absent`. A turn
        without a recorded end makes it `unsettled`."""
        path, store = self.state / f"{session}.json", self.state / "offline" / session
        try:
            bound = json.loads(path.read_text())
        except (OSError, ValueError):
            bound = None
        if not isinstance(bound, dict) or not bound.get("thread"):
            status = "damaged" if os.path.lexists(path) or os.path.lexists(store) else "absent"
            if status == "absent" and (self.state / "attempts" / session / "first-turn.json").exists():
                status = "unsettled"  # its first turn has named no conversation yet
            return dict(status=status, client=None, thread=None, attempts=None)
        mine = bound.get("client") == self.client
        usable = mine and not bound.get("pending") and (
            self.client in STANDINS or managed_worker.ready(bound, self.state, self.work, session))
        status = "ready" if usable else "unsettled" if mine and (bound.get("pending") or bound.get("status") == "pending") else "damaged"
        return dict(status=status, client=bound.get("client"), thread=bound["thread"], attempts=bound.get("attempts"))

    # harness-execution/v1

    def _turn(self, session, prompt, model, effort, thread=None, catalog=None) -> Attempt:
        plan = harness_plan.propose(self.client, model, effort, catalog=catalog)
        if plan["outcome"] != "proposed":
            raise HarnessError("; ".join(plan["reasons"]))
        args = ["run", "--client", self.client, "--session", session, "--model", model, "--effort", effort, "--cwd", str(self.work)]
        env = self.env
        if self.client in agent_client.OFFLINE_CLIENTS:
            args += ["--offline-commands", self.script]
        if thread:
            args.append("--require-thread")
            env |= {"FEATURE_LOOP_REQUIRE_RESUME": thread}  # the command checks it again when it reads the binding
        return Attempt([sys.executable, str(COMMAND), *args, "--", prompt], self.work, env)

    def start(self, session: str, prompt: str, model: str, effort: str, *, catalog=None) -> Attempt:
        """The first turn of a new conversation. A session that has or had one is refused."""
        found = self.inspect(session)
        if found["status"] != "absent":
            raise HarnessError(f"session {session} is {found['status']}: a new conversation would know nothing of the one it had")
        return self._turn(session, prompt, model, effort, catalog=catalog)

    def resume(self, session: str, thread: str, prompt: str, model: str, effort: str, *, catalog=None) -> Attempt:
        """The next turn of exactly THREAD, the conversation that the host recorded. Anything else is refused."""
        found = self.inspect(session)
        if not thread or found["status"] != "ready" or found["thread"] != thread or found["client"] != self.client:
            raise HarnessError(f"session {session} is {found['status']} with {found['client']} {found['thread']}, "
                               f"and not ready with {self.client} {thread}")
        return self._turn(session, prompt, model, effort, thread, catalog)

    def cancel(self, attempt: Attempt) -> dict:
        return attempt.cancel()

    # harness-compaction/v1 and harness-recovery/v1

    def compact(self, session: str, thread: str) -> dict:
        found = self.inspect(session)
        if found["status"] != "ready" or found["thread"] != thread:
            raise HarnessError(f"session {session} is {found['status']} with {found['thread']}, and not ready with {thread}")
        ran = self._ask("compact", "--client", self.client, "--session", session, FEATURE_LOOP_REQUIRE_RESUME=thread)
        return dict(summarize(ran.stdout.splitlines()), exit=ran.returncode, said=ran.stderr.strip())

    def recover(self, session: str) -> dict:
        """Settle a turn whose end the host did not see. Starts no client. An offline worker's own records say how it
        ended. For Codex and agy the end is recorded as missed, once the turn's processes have ended."""
        ran = self._ask("reconcile", "--client", self.client, "--session", session)
        if ran.returncode:
            raise HarnessError(ran.stderr.strip())
        found = json.loads(ran.stdout)
        return dict(status=found["status"], recovered=found["recovered"], thread=found.get("thread"))


def implementations(rehearsal: Rehearsal, catalog: itl_plugins.Catalog | None = None) -> dict:
    """The code behind each listed harness, bound to REHEARSAL and to the CATALOG it was chosen from, so that a turn is
    planned with the same entries. Loading it starts nothing."""
    def load():
        found = dict(plan=partial(harness_plan.propose, rehearsal.client, catalog=catalog), verify=rehearsal.verify)
        if rehearsal.client in SCRIPTED:
            found |= dict(start=partial(rehearsal.start, catalog=catalog), resume=partial(rehearsal.resume, catalog=catalog), cancel=rehearsal.cancel, inspect=rehearsal.inspect,
                          summarize=summarize, recover=rehearsal.recover)
        if rehearsal.client in SCRIPTED and rehearsal.client != "agy":
            found["compact"] = rehearsal.compact
        return found
    files = tuple(f"factory/clients/{name}.py" for name in ("harness_execution", "harness_plan", "agent_client"))
    return {harness_plugins.provider(rehearsal.client): itl_plugins.Implementation(load, files)}


def attach(rehearsal: Rehearsal, interface: str, catalog: itl_plugins.Catalog | None = None) -> itl_plugins.Selection:
    """The operations of INTERFACE for the rehearsed client, or PluginError if its manifest does not list them."""
    catalog = catalog or itl_plugins.load(ROOT)
    return catalog.attach(implementations(rehearsal, catalog), harness_plugins.provider(rehearsal.client),
                                                      interface=interface)
