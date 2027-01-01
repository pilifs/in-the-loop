"""The loop client boundary, with isolated fixture workers for OpenCode and Pi.

The loops build one instruction and decide everything around it (feature-loop.sh, single_run.py); which client carries a turn is decided here and nowhere else. Claude Code's turns are started by
the loops as they always were, with the arguments they always had. A Codex turn is started by this file, which
prints **the same stream the loops already read**: Claude Code's stream-json events (`system`/`init`, `assistant`
with text and tool_use blocks, `system`/`compact_boundary`, and one closing `result`), so what displays progress,
watches for a compaction, reads a turn's report and counts its cost needs no second reader. Diagnostics go to
stderr, never into that stream.

    agent_client.py run --client codex --session ID --model MODEL --effort LEVEL [--cwd DIR] [--compact-at TOKENS] PROMPT
        one turn. The first turn of a session starts a Codex thread; every later one resumes that exact
        thread. Prints the stream, exits 0 when the turn ended with a result.
    agent_client.py run --client pi --session ID --model fixture/local --effort low PROMPT
        a fixed offline instruction check. Also accepts opencode. Repeat --archive FILE on every
        run and compact to select a pinned stock client. The default client is scripted.
    agent_client.py compact --client codex --session ID [--cwd DIR]
        compact the session's thread now (the loops do this between cycles). A `/compact` sent as a turn's text
        is only text to Codex, so this asks its app server (`thread/compact/start`) and waits for the end.
    agent_client.py exists --client codex --session ID [--cwd DIR]     exit 0 when the session has a thread
                                                                      1 when it has none, 2 when it is held or damaged
    agent_client.py binding --session ID [--cwd DIR]                   the session's binding, as JSON
    agent_client.py reconcile --client CLIENT --session ID [--cwd DIR] settle a turn whose end was missed, start nothing.
                                                                      --no-client-runs after a look for a lost client
    agent_client.py resolve --client CLIENT MODEL                      the model that client runs for MODEL
    agent_client.py plan --client CLIENT --model MODEL --effort LEVEL  client, model and effort as resolved, JSON
    agent_client.py instructions --client codex [--cwd DIR]            whether the client is given this
                                                                      checkout's own instructions (below)
    agent_client.py instructions --client claude [--cwd DIR]           checkout sources only, no prompt rendering
    agent_client.py instructions --client agy [--cwd DIR]              Antigravity and shared sources only

**Models.** A brief names a role's model once, by its Claude name, and the operator's equivalences say what
Codex runs for it (MODELS): Fable 5.2 is Astra 6.2, Opus 5.6 is Sol 6.2. A Codex model named outright is taken
as it is. Any other model has no equivalent and is refused before a turn is spent (`resolve` says so), which is
how a role nobody mapped shows up. The effort is always passed on: the machine's own Codex default may be another
(it is `max` on the authors' VM), and a role that asks for `high` gets `high`.

**Session identity.** A loop names its session by a UUID it chose before the first turn; Codex names its thread
itself. The binding of the one to the other is a file of the workspace the loop runs in,
`llm-dlc/loop-summaries/agent-sessions/SESSION.json` (gitignored, like every run record), written whole and at
once when Codex reports the thread (`thread.started`): client, thread, folder, model, effort, the attempt, and
the session that started the loop when there was one. A resumed turn names that thread, and a turn whose client
reports another thread is ended as an error and changes nothing. Each attempt keeps Codex's own events as they
came, its stderr and its last message under `agent-sessions/attempts/SESSION/`, named by number, time and
process, so two workers starting in the same second do not share a file and a turn that died leaves what it said.

A binding file that is there and cannot be used is an error, never "no session": the next turn would start a new thread
that knows nothing of the old one. A turn is marked in the binding as `pending` before its client starts, with the two
processes that carry it, until its end is recorded. If the mark is still there later, this process was killed. The next
turn is refused while either process may still run, since two clients must not work in one thread. After that the end is
recorded as missed and the thread goes on. The next turn's `init` event names the attempt (`after_missed_end`).
Until the client's process is noted, the mark says `starting` in its place. If this process is killed by then, a client may
run that nobody can name. The session is held until the machine was started again or a person has looked for that client.
A compaction of Codex is marked in the same way, with the file that it writes under `compaction`. If its end was missed, the
last turn keeps the end that it had.
Looking at a session and taking it is one step under a lock (`claim`). Of two commands that start in the same moment one wins,
and the other starts nothing.

The first turn of a session has no binding to mark until its client names the thread. It leaves `first-turn.json` in the
session's folder of attempts instead. If its host is killed before the thread is bound, nobody knows whether the client
got the text. Such a session is held until `reconcile` has looked at what the client said: it binds the thread if one was
named, and otherwise frees the session for a new start.


**Identity at the boundary.** A Codex started from a Claude Code session would inherit that session's variables
(CLAUDE_CODE_SESSION_ID, CLAUDECODE), and its commits and jobs would be credited to the watcher. They are
removed from the child's environment here; who started the loop is kept in the binding instead (`parent`).

**Instructions.** Codex is pointed at the checkout's own CLAUDE.md (`project_doc_fallback_filenames`), on the
command line as well as in `.codex/config.toml`, because a fresh sibling workspace is not a project Codex
trusts and its config file would be skipped. `instructions` renders what the model would be given
(`codex debug prompt-input`, no model is called) and checks it privately: that CLAUDE.md's first and last lines
are in it, that no AGENTS.md or AGENTS.override.md shadows it, and that it fits the byte budget. It also reports
whether the complete project text occurs in one rendered value. It prints paths, digests and results, never the text.

Standard library only. With itl run --events the Codex and agy adapters record the selected context digest,
dispatch, binding, tool outcomes and result in the worktree journal (client_events.py). A missing observer
never prevents a turn.
"""
from __future__ import annotations

import argparse
import contextlib
import fcntl
import hashlib
import json
import os
import re
import select
import signal
import stat
import subprocess
import sys
import time
import tomllib
from pathlib import Path

from factory.base import processes
from factory.base.problem import Problem
from factory.clients import harness_rule

try:
    import agy_transcript
except ImportError:
    agy_transcript = None
try:
    from factory.clients import agy_client
except ImportError:
    agy_client = None

ROOT = Path(__file__).resolve().parents[2]
CLIENTS = ("claude", "codex", "agy")  # clients admitted to the queue and single_run
OFFLINE_CLIENTS = ("opencode", "pi")
ADAPTERS = CLIENTS + OFFLINE_CLIENTS
# The operator's equivalences (2026-11-18; Astra 6.3 for Fable since 2026-12-12, the user): what Codex runs for a role
# a brief names by its Claude model. Opus 5.6 took over the Opus role on 2026-12-21 (the user); 5.5 stays for the runs
# and queue entries that already name it.
MODELS = {"claude-fable-5-2": "gpt-6.3-astra", "claude-opus-5-6": "gpt-6.2-sol", "claude-opus-5-5": "gpt-6.2-sol"}
# Antigravity (agy) model equivalences for roles named by their Claude model.
AGY_MODELS = {"claude-fable-5-2": "gemini-4-carbon", "claude-opus-5-6": "gemini-4-neon", "claude-opus-5-5": "gemini-4-neon"}
EFFORTS = ("low", "medium", "high", "xhigh", "max", "ultra")
# Codex's alone: "maximum reasoning with automatic task delegation" (its model catalog, 2026-11-25). Claude Code and
# agy have no such level.
CODEX_ONLY_EFFORTS = ("ultra",)
SESSION = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
INSTRUCTIONS = "CLAUDE.md"
AGY_INSTRUCTIONS = agy_client.AGY_INSTRUCTIONS if agy_client else "GEMINI.md"
AGY_DOC_BUDGET = agy_client.AGY_DOC_BUDGET if agy_client else 24_000
AGY_WORKER_AGENT = agy_client.AGY_WORKER_AGENT if agy_client else "in-the-loop-worker"
AGY_MAX_EFFORT = agy_client.AGY_MAX_EFFORT if agy_client else {
    "gemini-4-carbon": "high", "gemini-4-neon": "xhigh", "gemini-4-hydrogen": "xhigh",
    "claude-opus-5-5": "high", "claude-sonnet-5-5": "high",
}
NOTES = ("llm-dlc/operating-notes.md",)
SHADOWS = ("AGENTS.override.md", "AGENTS.md")  # Codex reads these before any fallback name
DOC_BUDGET = 32 * 1024  # Codex's default project_doc_max_bytes
# The trace tools' state (locks, journals, caches), as sync.py's STATE names it.
TRACE_STATE = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")) / "llm-traces"
# ChatGPT apps that reach a Codex session from the account (its `codex_apps` tools) and that no work here has a use
# for, turned off by the user on 2026-11-19: Pets, Hotline, Safety Settings and Sites. GitHub, ChatGPT Space,
# Codex Document Control and Plugin Management stay. The ids are the connectors' own, as Codex's tool cache names
# them; a turned-off app's tools are left out of the turn (`codex debug prompt-input`, CLI 0.170).
CODEX_APPS_OFF = ("connector_openai_chatgpt_pets", "connector_openai_hotline", "connector_openai_safety_settings",
                  "connector_20205bf7d4e99a89d7154bb849718324")  # the last is Sites
# What every Codex turn is started with, whatever the machine's own config says.
CODEX_CONFIG = (f'project_doc_fallback_filenames=["{INSTRUCTIONS}"]',
                *(f"apps.{app}.enabled=false" for app in CODEX_APPS_OFF))


def effort_setting(effort: str) -> str:
    """The effort as every Codex turn is given it: a setting on the command line, KEY=VALUE with the value in TOML."""
    return f'model_reasoning_effort="{effort}"'


# A parent session's identity, which a child of another client must not carry (see the docstring).
PARENT_MARKERS = ("CLAUDECODE", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_ENTRYPOINT",
                  "CODEX_THREAD_ID", "CODEX_SESSION_ID", "OPENCODE",
                  "ANTIGRAVITY_AGENT", "ANTIGRAVITY_AGENTAPI_EXE", "ANTIGRAVITY_APP_DATA_DIR",
                  "ANTIGRAVITY_CONVERSATION_ID", "ANTIGRAVITY_CSRF_TOKEN", "ANTIGRAVITY_LS_ADDRESS",
                  "ANTIGRAVITY_LS_VERSION", "ANTIGRAVITY_PROJECT_ID", "ANTIGRAVITY_SOURCE_METADATA",
                  "ANTIGRAVITY_TRAJECTORY_ID")
PARENT_PREFIXES = ("ANTIGRAVITY_", "OPENCODE_", "PI_SESSION_")


def ask(client: str, **request) -> dict | None:
    """What CLIENT runs for a request by the one rule (harness_rule.decide), or None if it refuses. The words are ours."""
    from factory.clients import harness_policy  # it reads the tables of this file
    return harness_policy.ask(client, **request)["effective"]


def resolve(client: str, model: str) -> str:
    """The model CLIENT runs for MODEL, a brief's name for a role's model."""
    if client in OFFLINE_CLIENTS:
        from factory.clients import managed_worker
        return managed_worker.resolve(client, model)
    if client not in CLIENTS:
        raise Problem(f"{client!r} is not a client this knows ({', '.join(CLIENTS)})")
    if found := ask(client, model=model):
        return found["model"]
    if client == "claude":
        raise Problem(f"{model} is not a Claude model: a loop run by Claude Code names one (claude-...)")
    if client == "agy":
        raise Problem(f"no agy model stands for {model}: the equivalences cover {', '.join(AGY_MODELS)}. Name an agy "
                      f"model outright (gemini-... or claude-...), or run the role with its own client")
    raise Problem(f"no Codex model stands for {model}: the equivalences cover {', '.join(MODELS)}. Name a Codex model "
                  f"for this role outright (gpt-...), or run the role with Claude Code")


def plan(client: str, model: str, effort: str) -> dict:
    if client in OFFLINE_CLIENTS:
        from factory.clients import managed_worker
        return managed_worker.plan(client, model, effort)
    if not ask(client if client in CLIENTS else "claude", effort=effort):  # said before a word about an unknown client
        if effort in CODEX_ONLY_EFFORTS:
            raise Problem(f"{effort!r} is an effort of Codex's alone: {client} has {', '.join(e for e in EFFORTS if e not in CODEX_ONLY_EFFORTS)}")
        raise Problem(f"{effort!r} is not an effort ({', '.join(EFFORTS)})")
    resolved = resolve(client, model)
    return {"client": client, "model": resolved, "effort": agy_effort(resolved, effort) if client == "agy" else effort, **({"for": model} if resolved != model else {})}


def root_of(cwd: Path) -> Path:
    try:
        r = subprocess.run(["jj", "--ignore-working-copy", "workspace", "root"], cwd=cwd, capture_output=True, text=True)
        return Path(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else cwd
    except OSError:
        return cwd


def state_dir(cwd: Path) -> Path:
    return Path(os.environ.get("AGENT_CLIENT_STATE") or root_of(cwd) / "llm-dlc" / "loop-summaries" / "agent-sessions")


def binding(session: str, cwd: Path) -> dict | None:
    """What the session is bound to, or None if it never was. A file that is there and cannot be used raises Problem."""
    folder = state_dir(cwd)
    path = folder / f"{session}.json"
    try:
        data, there = json.loads(path.read_text()), True
    except FileNotFoundError:
        data, there = None, path.is_symlink()
    except (OSError, ValueError):
        data, there = None, True
    if isinstance(data, dict) and data.get("thread") and (data.get("pending") is None or marked(data["pending"])):
        return data  # a mark that names no process hides whether a client is at work
    if SESSION.fullmatch(session) and (folder / "offline" / session).is_dir():
        raise Problem("missing or invalid offline binding")
    if there:
        raise Problem(f"the binding of session {session} is damaged ({path}). A turn could start a new conversation "
                      "or a second client. "
                      "Restore the file, or go on in a new session")
    return None


def resume_binding(session: str, cwd: Path) -> dict | None:
    """Use the exact binding checked here for the client invocation, even after loop startup."""
    bound = binding(session, cwd)
    expected = os.environ.get("FEATURE_LOOP_REQUIRE_RESUME")
    if expected and (bound or {}).get("thread") != expected:
        raise Problem("the original domain conversation is no longer bound for final review")
    return bound


def _write(path: Path, data: dict) -> None:
    """Whole and at once: a reader sees the old file or the new one."""
    tmp = path.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data, indent=1) + "\n")
    os.replace(tmp, path)


def bind(session: str, cwd: Path, **fields) -> dict:
    """Write the binding whole, at once: a reader sees the old one or the new one."""
    path = state_dir(cwd) / f"{session}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        kept = binding(session, cwd) or {}
    except Problem:  # damaged during the turn. Without a thread among FIELDS it stays unusable
        kept = {}
    data = {**kept, **fields, "session": session, "updated": now()}
    if not data.get("pending"):
        data.pop("pending", None)
    _write(path, data)
    if data.get("thread"):  # from here on the binding says that a turn is open
        first_turn(session, cwd).unlink(missing_ok=True)
    return data


@contextlib.contextmanager
def alone(session: str, cwd: Path):
    """One command at a time, for a look at a session's records and the write that rests on it. Held for a moment only."""
    path = state_dir(cwd) / f"{session}.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            yield
        finally:  # said outright, because a client that is being started elsewhere in this process may have a copy for a moment
            fcntl.flock(lock, fcntl.LOCK_UN)


def overtaken(session: str) -> Problem:
    return Problem(f"another command has used session {session} since this one looked at it. Nothing was started here")


def claim(session: str, cwd: Path, seen: dict, *, look=binding, **fields) -> dict:
    """Write FIELDS into a binding that is still as this command has SEEN it. Otherwise another one was faster. LOOK is the
    function that it was seen with. `claims` counts up and is never taken back, so a session that was used in between looks
    different even if the other command has finished in the same second."""
    with alone(session, cwd):
        if look(session, cwd) != seen:
            raise overtaken(session)
        return bind(session, cwd, claims=seen.get("claims", 0) + 1, **fields)


def claim_first(session: str, cwd: Path, record: dict) -> None:
    """Put the RECORD of a first turn there, unless another one is or was there since this command looked."""
    first = first_turn(session, cwd)
    draft = first.with_suffix(f".{os.getpid()}.draft")
    draft.write_text(json.dumps(record, indent=1) + "\n")
    try:
        with alone(session, cwd):
            if resume_binding(session, cwd):
                raise overtaken(session)
            os.link(draft, first)
            if resume_binding(session, cwd):  # the other one has just named its conversation, and its own record went with that
                first.unlink(missing_ok=True)
                raise overtaken(session)
    except FileExistsError:
        raise Problem(f"another first turn of session {session} has just started. Nothing was started here") from None
    finally:
        draft.unlink()


def first_turn(session: str, cwd: Path) -> Path:
    return state_dir(cwd) / "attempts" / session / "first-turn.json"


STARTING = "starting"  # in place of the client's process, from just before its start until the process is noted


def marked(pending) -> bool:
    """Whether PENDING says who carries an open turn. The host is there from the start, its client a moment later. Until
    2027-01-01 a mark had None where it now has STARTING. That of a compaction names its file under `compaction`."""
    def process(who):
        return isinstance(who, dict) and type(who.get("pid")) is int
    return isinstance(pending, dict) and process(pending.get("host")) and (
        pending.get("client") in (None, STARTING) or process(pending["client"])) and isinstance(pending.get("compaction"), str | None)


def unnoted(pending: dict) -> bool:
    """Whether a client may run for an open turn that nobody noted. Only a restart of the machine proves that none is left."""
    return pending.get("client") in (None, STARTING) and not processes.restarted(pending["host"])


def in_sight(attempt: str | None) -> int | None:
    """A process that was started for ATTEMPT, by its error output or the file for its last message. None proves nothing: a
    client can hide the one and may not be given the other."""
    if not attempt:
        return None
    errors, last = os.path.realpath(Path(attempt).with_suffix(".stderr")), os.fsencode(Path(attempt).with_suffix(".last.md"))
    for entry in Path("/proc").glob("[0-9]*"):
        try:
            if last in (entry / "cmdline").read_bytes().split(b"\0") or os.readlink(entry / "fd/2") == errors:
                return int(entry.name)
        except OSError:  # it has ended, or is none of ours to look at
            continue
    return None


def unnamed(session: str, cwd: Path) -> dict | None:
    """The first turn of a session whose client has not named its thread yet, or None."""
    return read_first(first_turn(session, cwd), session)


def read_first(path: Path, session: str) -> dict | None:
    try:
        data = json.loads(path.read_text())
    except FileNotFoundError:
        if not path.is_symlink():
            return None
        data = None  # a dead link was put there by somebody
    except (OSError, ValueError):
        data = None
    if (isinstance(data, dict) and marked(data.get("pending")) and isinstance(data.get("client"), str) and data["client"]
            and isinstance(data.get("attempt"), str | None)):
        return data
    raise Problem(f"the record of the first turn of session {session} is damaged ({path}). A client may be at work in it. "
                  "Go on in a new session")


def named(attempt: str | Path, client: str) -> str | None:
    """The thread or conversation that the client named in the events it had sent."""
    try:
        lines = Path(attempt).read_text(errors="replace").splitlines()
    except OSError:
        return None
    for line in lines:
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict):
            continue
        if client == "codex":
            found = event.get("thread_id") if event.get("type") == "thread.started" else None
        else:
            inner = event.get(event.get("event")) if event.get("event") in ("init", "result") else None
            found = event.get("event") == "init" and event.get("conversation_id") or isinstance(inner, dict) and inner.get("conversation_id")
        if found:
            return found
    return None


def ended(session: str, turn: dict, *, no_client: bool = False) -> None:
    """Refuse as long as the host or the client of an open TURN may still be running. NO_CLIENT is a person's word that a
    client which nobody noted isn't running. It doesn't count against a process that is noted or in sight."""
    compaction = turn["pending"].get("compaction")
    what, attempt = (f"a compaction of session {session}", compaction) if compaction else (f"turn {turn.get('attempts')} of session {session}", turn.get("attempt"))
    for role in ("host", "client"):
        who = turn["pending"].get(role)
        if isinstance(who, dict) and not processes.gone(who):
            raise Problem(f"{what} may still be running: its {role}, process "
                          f"{who.get('pid')}, has not ended or cannot be seen from here. Nothing was started")
    if unnoted(turn["pending"]) and ((found := in_sight(attempt)) or not no_client):
        raise Problem(f"{what} lost its host while the client was being started, and nobody "
                      f"noted whether that client runs. {f'Process {found} was started for it' if found else 'None is in sight, which proves nothing'}. "
                      f"Look at {attempt} and for a client that still works. Only when you know that none runs, use "
                      f"`agent_client.py reconcile --client {turn.get('client')} --session {session} --no-client-runs`. Nothing was started")


def settled(session: str, cwd: Path, bound: dict | None, *, no_client: bool = False) -> dict | None:
    """BOUND as the next operation may use it. Starts nothing. A turn that is still marked as pending lost its host, so
    nobody saw its end, and that is recorded here. Refused as long as its host or its client may still be running. A first
    turn that was lost before its thread was bound is refused after that as well, until `reconcile`."""
    if not bound:
        if first := unnamed(session, cwd):
            ended(session, first)
            raise Problem(f"the first turn of session {session} lost its host before its thread was known, and its client may "
                          f"have worked on the text. Look at {first.get('attempt')}, then run `agent_client.py reconcile "
                          f"--client {first['client']} --session {session}`. Nothing was started")
        return None
    if bound.get("pending") is None:
        return bound
    ended(session, bound, no_client=no_client)
    if compaction := bound["pending"].get("compaction"):  # the last turn has its own end, and that one stays
        print(f"agent_client.py: the end of a compaction of session {session} was missed, because its host was killed. What it left "
              f"is in {compaction}", file=sys.stderr)
        return claim(session, cwd, bound, pending=None)
    print(f"agent_client.py: the end of turn {bound.get('attempts')} of session {session} was missed, because its host was "
          f"killed. What it left is in {bound.get('attempt')}", file=sys.stderr)
    return claim(session, cwd, bound, pending=None, last={"ended": None, "exit": None, "result": None, "missed": bound.get("attempt")})


def after_missed(before: dict | None) -> dict:
    """What a turn says of the one before it if nobody saw that one end."""
    missed = ((before or {}).get("last") or {}).get("missed")
    return {"after_missed_end": missed} if missed else {}


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# A run's own variables: the watcher's, the loop's and the conductor's. A worker that inherits them takes its own
# commands for the run's (a `sync.py commit` that thinks it is the watcher's, a nested loop that records under the
# run's name). Claude Code's workers get the same from feature-loop.sh and, in a stream's workspace, from
# .claude/settings.local.json, which Codex does not read.
RUN_PREFIXES = ("RUN_STREAMS_", "FEATURE_LOOP_", "LOOP_WATCH_", "PROVE_LOOP_")
RUN_NAMES = ("LOOP_CONDUCTOR", "AGENT_CLIENT_ITL_JOURNAL_WRITE", "ITL_AGENT_TURNS")


def tmp_of(session: str | None) -> Path:
    """A session's own folder for temporary files, on disk: /tmp here is memory with a quota per user, which
    test leftovers have filled, and Claude Code gives each of its sessions a scratch folder that Codex does not.
    Not inside the checkout, where a test's leftovers would be the working copy's."""
    base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "in-the-loop" / "agent-tmp"
    return base / (session or "none")


def child_env(session: str | None = None) -> tuple[dict, dict | None]:
    """The child's environment without the parent session's identity or a run's variables, with a folder of
    its own for temporary files; and that identity, for the binding."""
    env = dict(os.environ)
    parent = None
    if env.get("ANTIGRAVITY_CONVERSATION_ID"):
        parent = {"client": "agy", "conversation": env["ANTIGRAVITY_CONVERSATION_ID"]}
    elif env.get("CLAUDE_CODE_SESSION_ID"):
        parent = {"client": "claude", "session": env["CLAUDE_CODE_SESSION_ID"]}
    elif env.get("CODEX_THREAD_ID"):
        parent = {"client": "codex", "thread": env["CODEX_THREAD_ID"]}
    for key in [k for k in env if k in PARENT_MARKERS or k.startswith(PARENT_PREFIXES)
                or k in RUN_NAMES or k.startswith(RUN_PREFIXES)]:
        del env[key]
    if session:
        tmp = tmp_of(session)
        tmp.mkdir(parents=True, exist_ok=True)
        env["TMPDIR"] = str(tmp)
    return env, parent


def emit(event: dict) -> None:
    """Print one event of the turn's stream. When nobody reads it any more, the loop that started the turn is gone:
    the turn then ends as that loop's own stop would end it, so that its record says how it ended. Until 2026-12-21
    the broken pipe ended this process first, and the turn stayed open in the journal."""
    try:
        print(json.dumps(event), flush=True)
    except BrokenPipeError:
        # Python flushes stdout once more as it exits, and a failure there replaces the turn's own status with 120.
        with open(os.devnull, "wb") as sink:
            os.dup2(sink.fileno(), sys.stdout.fileno())
        if callable(signal.getsignal(signal.SIGTERM)):  # a turn is running (compacting sets no handler)
            signal.raise_signal(signal.SIGTERM)


def usage_of(u: dict) -> dict:
    """Token counts of Codex's (a turn's own: see turn_tokens), under the keys the loops read from Claude Code:
    OpenAI's input count includes the cached tokens, Claude's does not."""
    cached = int(u.get("cached_input_tokens") or 0)
    return {"input_tokens": max(0, int(u.get("input_tokens") or 0) - cached), "cache_read_input_tokens": cached,
            "cache_creation_input_tokens": int(u.get("cache_write_input_tokens") or 0),
            "output_tokens": int(u.get("output_tokens") or 0),
            "reasoning_output_tokens": int(u.get("reasoning_output_tokens") or 0)}


TOKEN_KEYS = ("input_tokens", "cached_input_tokens", "cache_write_input_tokens", "output_tokens", "reasoning_output_tokens")


def turn_tokens(reported: dict, before: dict | None) -> tuple[dict, dict]:
    """(this turn's tokens, the thread's totals) from what Codex reports when a turn ends, which is **the thread's
    running total**, not the turn's (seen on CLI 0.169, 2026-11-18: five turns of one thread reported 371k, 434k,
    555k, 995k and 1081k input tokens). The turn's own are the rise since the totals the binding kept; a count
    that fell (another counter, a fork) is taken as the turn's."""
    total = {k: int(reported.get(k) or 0) for k in TOKEN_KEYS}
    rise = {k: total[k] - int((before or {}).get(k) or 0) for k in TOKEN_KEYS}
    return (rise if all(v >= 0 for v in rise.values()) else total), total


def translate(event: dict, session: str) -> list[dict]:
    """One of Codex's `exec --json` events as the stream-json events the loops read (none for most)."""
    kind, item = event.get("type"), event.get("item") or {}
    what = item.get("type") or ""

    def says(block: dict) -> dict:
        return {"type": "assistant", "session_id": session, "message": {"role": "assistant", "content": [block]}}

    if kind == "item.completed" and what == "agent_message" and (item.get("text") or "").strip():
        return [says({"type": "text", "text": item["text"]})]
    if kind == "item.started" and what == "command_execution":
        return [says({"type": "tool_use", "id": item.get("id"), "name": "Bash", "input": {"command": item.get("command") or ""}})]
    if kind == "item.completed" and what == "file_change":
        paths = [c.get("path") for c in item.get("changes") or [] if isinstance(c, dict) and c.get("path")]
        return [says({"type": "tool_use", "id": item.get("id"), "name": "apply_patch",
                      "input": {"file_path": ", ".join(paths), "files": paths}})]
    if kind == "item.started" and what in ("mcp_tool_call", "web_search", "collab_tool_call"):
        detail = item.get("tool") or item.get("query") or item.get("server") or ""
        return [says({"type": "tool_use", "id": item.get("id"), "name": what, "input": {"description": str(detail)}})]
    if kind == "item.completed" and what == "error" and item.get("message"):
        return [says({"type": "text", "text": f"(the client reports: {item['message']})"})]
    return []


class Turn:
    """One attempt at a turn: what the client said, and how it ended."""

    def __init__(self, session: str, cwd: Path, attempt: Path, client: str = "codex", *,
                 resumed: str | None = None, compact: bool = False):
        self.session, self.cwd, self.attempt, self.client = session, cwd, attempt, client
        self.stderr = attempt.with_suffix(".stderr")  # what the client writes there
        self.thread = self.last_text = self.error = None
        self.usage: dict | None = None
        self.totals: dict | None = None  # the thread's token counts, once the turn has ended
        self.items = 0
        self.ended = False  # a terminal event came
        self.got_over = False  # the turn completed after an `error` event: an error it went on from
        self.commits: list[str] = []  # the commands that made a commit without sync.py
        self.pending: dict | None = None  # the processes that carry it, from its launch on
        self.observed: str | None = None  # the name of this attempt in the worktree journal
        self.tell = lambda *_: None  # its agent turn events, if the operator wants them (turn_teller)
        self.started = time.monotonic()
        self.log = TurnLog(client, resumed, compact=compact)

    def hear(self, event: dict, before: dict | None = None) -> None:
        """Take in one of Codex's `exec --json` events. BEFORE holds the token counts the thread had reported."""
        kind, item = event.get("type"), event.get("item") or {}
        if kind == "item.completed":
            self.items += 1
            if item.get("type") == "agent_message" and (item.get("text") or "").strip():
                self.last_text = item["text"]
            if item.get("type") == "command_execution" and item.get("exit_code") == 0 and PLAIN_COMMIT.search(item.get("command") or ""):
                self.commits.append(item["command"])
        elif kind == "turn.completed":
            own, self.totals = turn_tokens(event.get("usage") or {}, before)
            self.usage = usage_of(own)
            self.ended = True
            self.got_over = bool(self.error)
        elif kind in ("turn.failed", "error"):
            self.got_over = False
            err = event.get("error") if isinstance(event.get("error"), dict) else event
            self.error = str(err.get("message") or err)[:2000]
            self.ended = self.ended or kind == "turn.failed"

    def ending(self, code: int, final: str, stderr: str = "", *, mismatch: str | None = None, cancelled: bool = False) -> tuple[str, str]:
        """How the turn ended, as its result's subtype and text. FINAL is the agent's closing message."""
        if mismatch:
            return "error_mismatched_thread", mismatch
        if cancelled:
            return "error_cancelled", final or "the turn was cancelled before it ended"
        if self.error:
            # A login that has run out is a result of its own kind: the loop stops for a person to sign in
            # (SIGN_IN_WORDS). Not for an error the turn got over: "401 Unauthorized; retrying 1/5", then the closing
            # message and `turn.completed`, is a turn that had a login.
            return SIGN_IN_SUBTYPE if sign_in_words(self.error) and not self.got_over else "error_during_execution", self.error
        if self.ended:
            return "success", final
        # A client that is not logged in starts no turn, and says why on its standard error alone: among its last
        # lines, and with no message of the agent in the attempt. A turn that worked for an hour and was then
        # killed has a log that a tool's or an MCP server's own "401 Unauthorized" may be anywhere in.
        last = [line for line in stderr[-4000:].splitlines() if line.strip()][-8:]
        if not self.last_text and (said := sign_in_words("\n".join(last))):
            return SIGN_IN_SUBTYPE, said
        return "error_no_result", f"the client exited with status {code} and no result: its events and stderr are in {self.attempt.parent}"

    def result(self, subtype: str, text: str, model: str | None = None) -> dict:
        # Codex and agy report tokens, not dollars: priced here from the session's log, call by call; unknown stays None.
        # The figure is **this turn's own cost**, and `turn_cost_usd` says so by its name. `total_cost_usd` holds the
        # same figure, as it has since 2026-11-27, though Claude Code means the session's running total by that
        # field: nothing may add either client's up from it. session_costs.py records every turn under one meaning.
        own, went = self.log.measure(self.thread, usage=self.usage)
        return {"type": "result", "subtype": subtype, "is_error": subtype != "success", "result": text,
                **({"split": went} if went else {}),
                "session_id": self.session, "num_turns": self.items, "duration_ms": int((time.monotonic() - self.started) * 1000),
                "total_cost_usd": own, "turn_cost_usd": own,
                "usage": self.usage, "client": self.client, "thread_id": self.thread, "attempt": str(self.attempt),
                **({"model": model} if model else {})}


# -- a login that has run out
#
# A client whose login no longer works can run no turn at all, of this loop or of any other session of that client,
# and nothing an agent or a watcher does mends it: a person signs in. On 2026-12-04 at 00:17Z Claude Code answered a
# finished cycle with "Failed to authenticate: this login reached its time limit and cannot be renewed", in a result
# whose subtype was `success` and whose `is_error` was true. The loop read it as an error after the turn's closing
# message, waited 900 s for a watcher that was logged out as well, and started a next cycle that failed the same
# way. These are the words each client is known to say it with: Claude Code in its result's text, Codex in the
# error of a turn that failed or on its standard error when it starts no turn at all.
SIGN_IN_WORDS = re.compile(
    r"failed to authenticate|authentication[_ ]error|authentication[_ ]failed|authentication required|invalid api key|please run /login|"
    r"claude auth login|not logged in|codex login|sign in again|log in again|401 unauthorized|"
    r"\b(?:status|code)(?: code)?:? 401\b|token_expired|"
    r"\b(?:oauth|access|refresh|id) token\b.{0,60}\b(?:expired|revoked|invalid|reused|already (?:been )?used)\b", re.I | re.S)
SIGN_IN_SUBTYPE = "error_authentication"
AGENTS_WORDS = ("error_cancelled",)  # results whose text is the agent's last message, not the client's account of the end
SIGN_IN_COMMANDS = {"claude": "claude auth login", "codex": "codex login", "agy": "agy"}


def sign_in_words(text: str | None) -> str | None:
    """The sentence of TEXT in which a client says its login no longer works, or None."""
    if not text or not (found := SIGN_IN_WORDS.search(text)):
        return None
    line = next(line for line in text.splitlines() if found.group(0).splitlines()[0] in line)
    return " ".join(line.split())[:300]


def turn_sign_in(path: Path | str) -> str | None:
    """Why the turn whose event stream is in a file ended for want of a login, in the client's words, or None. Only
    what the client says of itself counts: a result that is an error (its subtype, or `is_error` beside a subtype of
    `success`, as Claude Code reported it on 2026-12-04), or with no result at all, the client's own message in the
    stream. An agent that writes "run claude auth login" in its closing message has ended its turn well, and that
    is no sign of anything. Two more of the agent's words that are not the client's: the result of a turn that was
    cancelled, whose text is the agent's last message (run_codex), and, where there is no result, a message of the
    client that the model spoke after, since the client got over whatever it reported and the turn went on."""
    last, own = None, []
    try:
        lines = Path(path).read_text(encoding="utf-8", errors="replace").split("\n")  # a text may hold U+2028, which ends no event
    except OSError:
        return None
    for line in lines:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if not isinstance(e, dict):
            continue
        if e.get("type") == "result":
            last = e
        elif e.get("type") == "assistant":
            message = e.get("message") or {}
            content = message.get("content")
            texts = [b.get("text") or "" for b in content if isinstance(b, dict) and b.get("type") == "text"] if isinstance(content, list) else []
            # The client speaking, not the model: Claude Code's synthetic message of an API error, and Codex's
            # error items as `translate` passes them on.
            if message.get("model") == "<synthetic>" or e.get("isApiErrorMessage") or e.get("error") \
                    or (texts and all(t.startswith("(the client reports:") for t in texts)):
                own += texts
            elif content:
                own = []  # the model spoke since: what the client had reported did not end the turn
    if last is not None:
        if last.get("subtype") == SIGN_IN_SUBTYPE:
            return " ".join(str(last.get("result") or "the client's login no longer works").split())[:300]
        if last.get("subtype") in AGENTS_WORDS:
            return None
        if last.get("subtype") != "success" or last.get("is_error"):
            return sign_in_words(str(last.get("result") or ""))
        return None
    return next((said for said in map(sign_in_words, reversed(own)) if said), None)


def attempt_path(session: str, cwd: Path, n: int) -> Path:
    folder = state_dir(cwd) / "attempts" / session
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"{n:03d}-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}-{os.getpid()}.jsonl"


def tokens(value: str | int | None) -> int | None:
    """A count of tokens as a person writes it: 600000, 600k or 0.6M. None for none."""
    if value is None or str(value).strip() == "":
        return None
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*([kKmM]?)\s*", str(value))
    if not m:
        raise Problem(f"not a count of tokens: {value!r} (600000, 600k or 0.6M)")
    n = int(float(m[1]) * {"": 1, "k": 1000, "m": 1000000}[m[2].lower()])
    if n < 1000:
        raise Problem(f"a compaction point of {n} tokens leaves no room for a turn")
    return n


def _cargo_dir_root(raw: str, cargo_home: Path) -> Path | None:
    """Resolve a Cargo build-dir/target-dir setting (possibly templated with `{workspace-path-hash}` or
    `{cargo-cache-home}`) to its existing absolute root directory outside the workspace, or None."""
    text = str(raw).strip()
    if not text:
        return None
    if text.startswith("{cargo-cache-home}"):
        text = str(cargo_home) + text[len("{cargo-cache-home}"):]
    if "{" in text:
        before = text.split("{", 1)[0]
        text = before.rstrip("/") if before.endswith("/") else str(Path(before).parent)
    text = text.rstrip("/")
    if not text:
        return None
    path = Path(text).expanduser()
    if not path.is_absolute():
        return None
    resolved = path.resolve()
    if resolved in (Path("/"), Path.home().resolve()) or not resolved.is_dir():
        return None
    return resolved


def cargo_writable_dirs() -> list[Path]:
    """External Cargo build/target root directories configured via env or $CARGO_HOME/config.toml so sandboxed
    workers (Codex and Antigravity) can write build artifacts when they live outside the workspace."""
    cargo_home = Path(os.environ.get("CARGO_HOME") or Path.home() / ".cargo").expanduser()
    raws: list[str] = []
    for var in ("CARGO_BUILD_BUILD_DIR", "CARGO_TARGET_DIR"):
        if val := os.environ.get(var):
            raws.append(val)
    for name in ("config.toml", "config"):
        cfg = cargo_home / name
        if cfg.is_file():
            try:
                build = tomllib.loads(cfg.read_text(encoding="utf-8")).get("build")
            except (OSError, tomllib.TOMLDecodeError, AttributeError):
                build = None
            if isinstance(build, dict):
                for key in ("build-dir", "target-dir"):
                    if isinstance(build.get(key), str):
                        raws.append(build[key])
            break
    seen: dict[Path, None] = {}
    for raw in raws:
        if root := _cargo_dir_root(raw, cargo_home):
            seen[root] = None
    return list(seen)


def codex_argv(model: str, effort: str, last: Path, thread: str | None, cwd: Path, sandbox: str, prompt: str,
               compact_at: int | None = None, *, no_subagents: bool = False, journal: Path | None = None) -> list[str]:
    argv = [os.environ.get("AGENT_CLIENT_CODEX") or "codex", "exec", *(["resume"] if thread else []), "--json",
            "--skip-git-repo-check", "-m", model, "-c", effort_setting(effort)]
    # A run's own compaction point (single_run.py --compact-at), over the machine's config.toml: given with every
    # turn, since `exec resume` keeps no setting of the turn before.
    if compact_at:
        argv += ["-c", f"model_auto_compact_token_limit={compact_at}"]
    if no_subagents:
        argv += ["-c", "features.multi_agent=false", "-c", "features.multi_agent_v2=false"]
    for setting in CODEX_CONFIG:
        argv += ["-c", setting]
    # `auto` is the counterpart of the `--permission-mode auto` the loops give Claude Code: the workspace-write
    # sandbox, and a request to leave it (sync.py commit writes the repository's store, outside a sibling
    # workspace) goes to Codex's automatic review, since nobody is there to answer. These three settings are what
    # `--approve-for-me` sets, given as settings because **every turn needs them, a resumed one too**: `exec
    # resume` takes no sandbox flag and does not keep the thread's (the first live rehearsal's second cycle found
    # itself read-only with approvals off and could not commit, 2026-11-18, CLI 0.169). Tried the same day: with
    # the approval policy alone, and no reviewer, a headless turn cannot ask at all, and --add-dir does not open
    # the store. A sandbox named outright (read-only, for a role that must not write) is given as it is.
    # The network is open inside that sandbox, by the user's word (2026-11-19): a worker fetches sources and
    # dependencies as a Claude Code worker does. Without the setting a command in the sandbox resolves no host,
    # and each fetch waits on the automatic reviewer (probed that day, CLI 0.170: refused, then let through when
    # asked; with the setting, through at once).
    # The trace tools' own state folder is writable too: every locking sync.py command takes its lock there, so
    # without it even `sync.py adopt-logs`, which only copies logs into the workspace, had to leave the sandbox, and
    # the automatic reviewer refused it (2026-11-20). With it, adopt-logs runs in the sandbox (probed with `codex
    # sandbox`, CLI 0.170); a commit still asks, since it writes the repository's store.
    if sandbox == "auto":
        writable = list(dict.fromkeys([str(TRACE_STATE), "/srv/in-the-loop", *(str(d) for d in cargo_writable_dirs())]))
        if journal is not None:
            writable.append(str(journal))
        for setting in ('sandbox_mode="workspace-write"', 'approval_policy="on-request"', 'approvals_reviewer="auto_review"',
                        "sandbox_workspace_write.network_access=true",
                        f"sandbox_workspace_write.writable_roots={json.dumps(writable)}"):
            argv += ["-c", setting]
    else:
        argv += ["-c", f'sandbox_mode="{sandbox}"']
        if sandbox == "workspace-write" and journal is not None:
            argv += ["-c", f"sandbox_workspace_write.writable_roots={json.dumps([str(journal)])}"]
    # A rehearsal's own settings, one to a line (a low model_auto_compact_token_limit, to see a compaction without
    # filling a window): given last, so they stand over the ones above. Not for a run that is to be relied on.
    for setting in (os.environ.get("AGENT_CLIENT_CODEX_SETTINGS") or "").splitlines():
        if setting.strip():
            argv += ["-c", setting.strip()]
    argv += ["-o", str(last)]
    # A resumed thread keeps its folder: `resume` takes none.
    if thread:
        return argv + [thread, prompt]
    return argv + ["-C", str(cwd), prompt]


PLAIN_COMMIT = re.compile(r"\b(?:jj\s+(?:commit|ci|new)|git\s+commit)\b")  # as sync.py's hook-commit reads a command


def rollout_of(thread: str) -> Path | None:
    """The file Codex keeps a thread's log in."""
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    found = sorted((home / "sessions").glob(f"*/*/*/rollout-*{thread}.jsonl"))
    return found[-1] if found else None


def agy_log_of(conversation: str | None) -> Path | None:
    """The file Antigravity (agy) keeps a conversation's log in."""
    if not conversation:
        return None
    if agy_transcript is not None:
        return agy_transcript.transcript_for(conversation)
    base = Path(os.environ.get("AGY_HOME") or (Path.home() / ".gemini" / "antigravity-cli")) / "brain" / conversation / ".system_generated" / "logs"
    for name in ("transcript_full.jsonl", "transcript.jsonl"):
        p = base / name
        if p.is_file():
            return p
    return None


class TurnLog:
    """Price only the records appended by this dispatch. Adjacent turns can share a timestamp.
    Keep no log bytes across the call. A missing or changed prefix leaves attribution unknown."""

    def __init__(self, client: str, thread: str | None, *, compact: bool = False):
        self.client, self.thread, self.compact = client, thread, compact
        self.find = agy_log_of if client == "agy" else rollout_of
        self.started = time.time()
        self.prefix = None
        if thread:
            try:
                path = self.find(thread)
                if path:
                    with path.open("rb") as f:
                        st = os.fstat(f.fileno())
                        digest = hashlib.file_digest(f, "sha256").digest()
                        self.prefix = path, st.st_dev, st.st_ino, st.st_size, digest
            except Exception:  # Never prevent dispatch because accounting is unavailable.
                pass

    def _view(self, thread: str, usage):
        path = self.find(thread)
        if not path or (self.thread and (self.thread != thread or self.prefix is None)):
            return None
        with path.open("rb") as f:
            st = os.fstat(f.fileno())
            if self.prefix:
                original, device, inode, length, expected = self.prefix
                if (path, st.st_dev, st.st_ino) != (original, device, inode) or st.st_size < length:
                    return None
            else:
                length = 0  # the first turn of a newly allocated conversation
            digest, offset = hashlib.sha256(), 0
            prior, turns, context = set(), set(), None
            while offset < length:
                line = f.readline()
                if not line or not line.endswith(b"\n"):
                    return None
                digest.update(line)
                row = json.loads(line)
                if self.client == "agy":
                    if row["type"] == "PLANNER_RESPONSE" or (row["type"] == "USER_INPUT" and row.get("source") == "USER_EXPLICIT"):
                        prior.add(row["step_index"])
                else:
                    data = row.get("payload") or {}
                    if not offset and (row["type"] != "session_meta" or data.get("id") != thread):
                        return None
                    if row["type"] == "token_usage_record":
                        prior.add(data.get("response_id"))
                    if row["type"] == "turn_context" and data.get("model"):
                        context = row
                    if row["type"] in ("turn_context", "event_msg") and data.get("turn_id"):
                        turns.add(data["turn_id"])
                offset += len(line)
            if self.prefix and (offset != length or digest.digest() != expected):
                return None
            rows = []
            for line in f:
                if not line.endswith(b"\n"):
                    return None
                rows.append(json.loads(line))
            if not rows or f.tell() != st.st_size:
                return None
        # A delayed response, a copied call or two dispatches in the same suffix
        # must not be charged to the current turn. The model may precede the cut.
        if self.client == "agy":
            return self._agy_view(rows, prior, usage)
        return self._codex_view(thread, rows, prior, turns, context, usage)

    def _agy_view(self, rows, prior, usage):
        # Prompt and model positions belong to this conversation. Checkpoints
        # and tool results can have separate numbering in older recordings.
        last = max(prior, default=-1)
        prompted = False
        fresh = hits = output = 0
        missing_hits = False
        for row in rows:
            prompt = row["type"] == "USER_INPUT" and row.get("source") == "USER_EXPLICIT"
            if not prompt and row["type"] != "PLANNER_RESPONSE":
                continue
            step = row["step_index"]
            if type(step) is not int or step <= last:
                return None
            last = step
            if prompt:
                if self.compact or prompted:
                    return None
                prompted = True
                continue
            if (not self.compact and not prompted) or not _known_usage(row, "agy"):
                return None
            fresh += row["input_tokens"]
            hits += row.get("cache_read_tokens") or 0
            missing_hits |= row.get("cache_read_tokens") is None
            output += row["output_tokens"]
        # agy reports fresh input separately. A missing cache count can
        # stand for zero only if the known calls account for the hits.
        if usage and (fresh > usage["input_tokens"] or output > usage["output_tokens"]
                      or hits > usage["cache_read_input_tokens"]
                      or (missing_hits and hits != usage["cache_read_input_tokens"])):
            return None
        if self.compact and not any(row["type"] == "CHECKPOINT" for row in rows):
            return None
        return agy_transcript.claude_view(rows)

    def _codex_view(self, thread, rows, prior, turns, context, usage):
        import codex_rollout
        current, started, ended = None, self.compact, False
        has_task = any(row["type"] == "event_msg" and isinstance(row.get("payload"), dict)
                       and row["payload"].get("type") == "task_started" for row in rows)
        opened = False
        fresh = hits = writes = output = 0
        missing_hits = missing_writes = False
        for i, row in enumerate(rows):
            kind, data = row["type"], row.get("payload") or {}
            if kind == "session_meta" and (i or self.thread or data.get("id") != thread or data.get("forked_from_id")):
                return None
            if kind in ("turn_context", "event_msg", "token_usage_record") and (turn := data.get("turn_id")):
                if turn in turns or (current and current != turn):
                    return None
                current = turn
            if kind == "event_msg" and data.get("type") == "task_started":
                if opened or ended:
                    return None
                opened = started = True
            if kind == "turn_context" and not has_task:
                started = True
            if kind == "event_msg" and data.get("type") in ("task_complete", "turn_aborted"):
                ended = True
            if kind == "token_usage_record":
                response = data.get("response_id")
                counts = data.get("usage")
                if (not started or ended or not isinstance(response, str) or not response
                        or response in prior or not _known_usage(counts, "codex")):
                    return None
                prior.add(response)
                missing_hits |= counts.get("cached_input_tokens") is None
                missing_writes |= counts.get("cache_write_input_tokens") is None
                hit = counts.get("cached_input_tokens") or 0
                write = counts.get("cache_write_input_tokens") or 0
                hits += hit
                writes += write
                fresh += counts["input_tokens"] - hit - write
                output += counts["output_tokens"]
        # A final complete JSON line need not end the task. A manual compaction
        # can instead have only its compacted marker, without a task envelope.
        if opened and not ended and not self.compact:
            return None
        # Ordinary usage records need not carry a turn ID. An extra late call
        # can push them beyond the client's token delta. This bound can include
        # a compaction since the last dispatch, so equality is not guaranteed.
        if usage:
            # usage_of subtracts cache hits but keeps writes in input_tokens.
            # A missing cache count cannot justify billing hits at the fresh rate.
            created = usage.get("cache_creation_input_tokens", 0)
            if (fresh > usage["input_tokens"] - created or hits > usage["cache_read_input_tokens"]
                    or writes > created or output > usage["output_tokens"]
                    or (missing_hits and hits != usage["cache_read_input_tokens"])
                    or (missing_writes and writes != created)):
                return None
        if self.compact and not any(row["type"] == "compacted" for row in rows):
            return None
        if not self.thread and not codex_rollout.looks_like_rollout(rows):
            return None
        if context:
            rows.insert(0, context)
        return codex_rollout.claude_view(rows)

    def measure(self, thread: str | None, pricing_file: Path | None = None, *,
                usage: dict | None = None) -> tuple[float | None, dict | None]:
        if not thread:
            return None, None
        ended = time.time()
        try:
            view = self._view(thread, usage)
            if not view:
                return None, None
        except Exception:  # A partial or unreadable log cannot fail the command.
            return None, None
        try:
            from factory.briefs import tool_time
            split = tool_time.turn_split(view, self.started, ended)
        except Exception:
            split = None
        try:
            # The adapter represents an unfinished model response with no usage.
            incomplete = any(e["type"] == "assistant" and not e["message"].get("usage") for e in view)
            cost = None if incomplete else _price(view, pricing_file)
        except Exception:
            cost = None
        return cost, split


def _known_usage(row, client):
    if not isinstance(row, dict):
        return False
    # Codex counts cache hits and writes within its input total. agy counts them separately.
    cache = ("cached_input_tokens", "cache_write_input_tokens") if client == "codex" else ("cache_read_tokens", "cache_write_tokens")
    for name in ("input_tokens", "output_tokens", *cache):
        count = row.get(name)
        if count is None and name in cache:
            continue  # Both provider adapters read absent and null cache counters as zero.
        if type(count) is not int or count < 0:
            return False
    return client == "agy" or sum(row.get(k) or 0 for k in cache) <= row["input_tokens"]


def _price(view, pricing_file=None):
    import metrics
    pricing = json.loads((pricing_file or ROOT / "llm-dlc/pricing.json").read_text())
    calls = metrics.read_transcript(view, None, lambda text: text)["calls"]
    total = 0.0
    for call in calls:
        usd, _ = metrics.costs(call, pricing)
        if usd is None:
            return None
        total += usd
    return round(total, 6) if calls else None


class Compactions:
    """The compactions Codex makes by itself in the middle of a turn. `exec --json` prints nothing for one (probed
    2026-11-19, CLI 0.170: five in one turn, and the stream held only the turn's items), but the thread's log gets
    a `compacted` line each time, with the size of the context it replaced. So the log is read as the turn goes:
    what was appended since the turn began, at each event of the stream and once more at its end. The loops read
    the boundary as they read Claude Code's (a moonshot's compaction with no commit is put to its watcher)."""

    def __init__(self, thread: str | None):
        self.thread, self.path, self.offset = thread, None, 0
        self.since = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())  # a resumed thread's log holds earlier ones
        self.find()
        if self.path is not None:
            self.offset = self.path.stat().st_size

    def find(self) -> None:
        if self.path is None and self.thread:
            self.path = rollout_of(self.thread)

    def new(self, session: str) -> list[dict]:
        self.find()
        if self.path is None:
            return []
        try:
            with open(self.path, "rb") as f:
                f.seek(self.offset)
                data = f.read()
        except OSError:
            return []
        whole = data[:data.rfind(b"\n") + 1]  # a line still being written is read next time
        self.offset += len(whole)
        out = []
        for line in whole.splitlines():
            if b'"compacted"' not in line:
                continue
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if entry.get("type") != "compacted" or str(entry.get("timestamp") or "") < self.since:
                continue
            usage = (((entry.get("payload") or {}).get("latest_token_usage_record") or {}).get("usage") or {})
            out.append({"type": "system", "subtype": "compact_boundary", "session_id": session,
                        "compact_metadata": {"trigger": "auto", "pre_tokens": usage.get("total_tokens")}})
        return out


def after_turn(cwd: Path, thread: str, model: str, committed: list[str], log: Path) -> None:
    """What this checkout's hooks do for a session, done here for a turn this ran. The hooks are Claude Code's in
    .claude/settings.json and Codex's in .codex/hooks.json, but Codex loads a project's hooks only where a person
    has trusted the project and reviewed each hook, which a fresh sibling workspace is not, and the way round that
    (--dangerously-bypass-hook-trust) would also run whatever other hooks nobody reviewed. So the two commands are
    run from here with the payload Codex's hooks give: after a commit made without sync.py, `sync.py hook-commit`
    (it gives the commit its session's trace when the commit is still the working copy's parent; otherwise the
    next sync does), and at the turn's end `sync.py hook` (the session's log can be captured). Both
    do nothing twice, so a checkout whose own hooks ran as well is none the worse. A failure is written beside
    the attempt and stops nothing: no trace depends on a hook."""
    tool, transcript = root_of(cwd) / "llm-dlc" / "tools" / "sync.py", rollout_of(thread)
    if os.environ.get("AGENT_CLIENT_HOOKS") == "off" or not tool.is_file() or transcript is None:
        return
    env, _ = child_env()
    env["CODEX_THREAD_ID"] = thread  # the session these commands are run for, as Codex names it to its own
    base = {"session_id": thread, "transcript_path": str(transcript), "cwd": str(cwd), "model": model}
    runs = [("hook-commit", {**base, "hook_event_name": "PostToolUse", "tool_name": "Bash", "tool_input": {"command": c}})
            for c in committed[-1:]]
    runs.append(("hook", {**base, "hook_event_name": "Stop"}))
    for name, payload in runs:
        try:
            r = subprocess.run([sys.executable, str(tool), name], input=json.dumps(payload), cwd=cwd, env=env,
                               capture_output=True, text=True, timeout=120)
            said = f"status {r.returncode}\n{r.stdout}{r.stderr}" if r.returncode or r.stdout.strip() or r.stderr.strip() else ""
        except (OSError, subprocess.TimeoutExpired) as e:
            said = f"{e}\n"
        if said:  # a hook that ran and had nothing to say leaves no file
            with open(log, "a") as out:
                out.write(f"{now()} sync.py {name}: {said}")


def cmd_run(session: str, model: str, effort: str, cwd: Path, sandbox: str, prompt: str, compact_at: int | None = None,
            *, no_subagents: bool = False, require_thread: bool = False) -> int:
    model = resolve("codex", model)
    if not ask("codex", effort=effort):
        raise Problem(f"{effort!r} is not an effort ({', '.join(EFFORTS)})")
    if not prompt.strip():
        raise Problem("a turn needs a text")
    before = resume_binding(session, cwd)
    if require_thread and not (before or {}).get("thread"):
        raise Problem(f"the parent session {session} has no bound thread to resume")
    if before and before.get("client") != "codex":
        raise Problem(f"session {session} is bound to {before.get('client')}: a session keeps its client")
    before = settled(session, cwd, before)
    n = int((before or {}).get("attempts") or 0) + 1
    attempt = attempt_path(session, cwd, n)
    last = attempt.with_suffix(".last.md")
    turn = Turn(session, cwd, attempt, resumed=(before or {}).get("thread"))

    def command(journal):
        return codex_argv(model, effort, last, (before or {}).get("thread"), cwd, sandbox, prompt, compact_at,
                          no_subagents=no_subagents, journal=journal)

    # What this attempt was given, by digest: two clients sent the same task show the same one (the loop logs its
    # own for a Claude Code turn), and the text itself stays in the client's own log.
    given = {"prompt": {"sha256": hashlib.sha256(prompt.encode()).hexdigest(), "chars": len(prompt)}, "model": model,
             "effort": effort, **({"compactAt": compact_at} if compact_at else {}), "resumed": (before or {}).get("thread"),
             "started": now(), **after_missed(before)}
    attempt.with_suffix(".given.json").write_text(json.dumps(given, indent=1) + "\n")
    env, parent = child_env(session)
    argv, observe = observed_launch(env, turn, n, given, sandbox, command)
    return _dispatch_codex(turn, n, before, argv, model, effort, env, parent, observe)


def event_observer(env, turn, n, given, argv, *, prompt=None):
    """Shared opt-in observation. Client dispatch and outcome handling stay independent."""
    recording = None
    try:
        if env.get("ITL_EVENT_CLI") and env.get("ITL_EVENT_INVOCATION"):
            here = str(ROOT / "llm-dlc/tools")
            if here not in sys.path:
                sys.path.insert(0, here)
            from client_events import Recording
            if turn.client in OFFLINE_CLIENTS:
                if not isinstance(prompt, str) or given.get("client") != turn.client:
                    raise ValueError("missing offline prompt selection")
            elif turn.client == "agy":
                if argv[1] != "-p":
                    raise ValueError("expected agy prompt argument")
                prompt = argv[2]
            else:
                prompt = argv[-1]
            if hashlib.sha256(prompt.encode()).hexdigest() != given["prompt"]["sha256"]:
                raise ValueError("selected prompt differs from the argument supplied to the client")
            recording = Recording(env, turn.cwd, turn.session, n, given)
            turn.observed = recording.attempt
    except Exception:
        # Without a confirmed selection a nested client's jobs must not
        # inherit the enclosing turn's selection as their submitter.
        env.pop("ITL_EVENT_INPUT", None)
        print("agent_client.py: ITL selection unavailable, continuing client", file=sys.stderr)
    finally:
        env.pop("ITL_EVENT_LEG", None)
        for key in list(env):
            if key.startswith("ITL_EVENT_LOOP_"):
                del env[key]

    def observe(method, *args):
        nonlocal recording
        if recording:
            try:
                return getattr(recording, method)(*args)
            except Exception:
                recording = None
                print("agent_client.py: ITL observation interrupted, continuing client", file=sys.stderr)

    return observe


def turn_teller(turn, n: int, given: dict):
    """What to tell the events of this turn to, as any reader of ITL understands them (turn_recording.py). Off for every
    client that the operator didn't name in ITL_AGENT_TURNS. The client itself never gets that variable."""
    if turn.client not in os.environ.get("ITL_AGENT_TURNS", "").split(","):
        return lambda *_: None
    from factory.clients import turn_recording
    if not turn_recording.wanted(turn.client):
        return turn_recording.silent
    return turn_recording.start(turn.client, turn.session, n, given, cwd=turn.cwd, state=state_dir(turn.cwd), stream=turn.attempt,
                                attempt=getattr(turn, "observed", None), log=ThreadLog if turn.client == "codex" else None)


class ThreadLog:
    """Which compactions in Codex's own log belong to a turn that nobody followed to its end."""

    @staticmethod
    def end(thread: str | None) -> dict | None:
        """Where the log of a thread ends now. A new thread has none yet. None if the one of an earlier thread isn't there."""
        if not thread:
            return {"path": None, "size": 0}
        path = rollout_of(thread)
        return path and {"path": str(path), "size": path.stat().st_size}

    @staticmethod
    def count(thread: str, place: dict) -> int | None:
        log = Compactions(None)
        log.thread, log.since, log.offset = thread, "", place["size"]
        log.find()
        return None if log.path is None or place["path"] not in (None, str(log.path)) else len(log.new(""))


def _managed_journal(cwd: Path, cli: str, env: dict) -> Path:
    """Ask the pinned recorder for this worktree's already initialized private directory."""
    root = cwd.resolve(strict=True)
    git = (root / ".git").lstat()
    if not (stat.S_ISREG(git.st_mode) or stat.S_ISDIR(git.st_mode)):
        raise ValueError("expected a Git worktree root")
    state = Path(env.get("XDG_STATE_HOME") or Path(env["HOME"]) / ".local/state")
    base = state / "itl"
    result = subprocess.run([cli, "path"], cwd=root, env=env, stdin=subprocess.DEVNULL,
                            capture_output=True, text=True, check=True, timeout=5)
    path = Path(result.stdout.removesuffix("\n"))
    # Cross-check the recorder against engine/local's worktree identity, including linked checkouts.
    scope = os.fsencode(root) + git.st_dev.to_bytes(8, "little") + git.st_ino.to_bytes(8, "little")
    # agy interprets permission patterns. Accept literal, canonical paths only.
    if (path != base / hashlib.sha256(scope).hexdigest()
            or not re.fullmatch(r"/[A-Za-z0-9_./-]+", str(path))
            or path.resolve(strict=True) != path or path.is_relative_to(root)):
        raise ValueError("unexpected journal path")
    for directory in (base, path):
        info = directory.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o700:
            raise ValueError("expected a private journal")
    return path


def observed_launch(env, turn, n, given, sandbox, command):
    """Finalize the sandbox before the optional turn receipt hashes the command."""
    argv = command(None)
    leg = env.get("ITL_EVENT_LEG")
    observe = event_observer(env, turn, n, given, argv)
    # Temporary Java pilot exception. An ordinary recording opts into no extra permissions.
    pin = os.environ.get("AGENT_CLIENT_ITL_JOURNAL_WRITE")
    writable = sandbox == "workspace-write" or (turn.client == "codex" and sandbox == "auto")
    journal = None
    if pin and writable and leg:
        try:
            if (not os.path.isabs(pin) or pin != env.get("ITL_EVENT_CLI")
                    or not all(env.get(k) for k in ("ITL_EVENT_INPUT", "ITL_EVENT_INVOCATION", "ITL_EVENT_START"))):
                raise ValueError("unconfirmed event selection")
            directory = _managed_journal(turn.cwd, pin, env)
            argv = command(directory)
            journal = directory
        except (KeyError, OSError, RuntimeError, ValueError, subprocess.SubprocessError):
            print("agent_client.py: ITL journal access unavailable, keeping original sandbox", file=sys.stderr)
    observe("policy", turn.client, argv, sandbox, bool(pin), journal)
    turn.tell = turn_teller(turn, n, given)
    return argv, observe


def finish(turn: Turn, model: str, code: int, final: str, *, mismatch: str | None, cancelled: list[int], observe) -> int:
    """Report how a turn of any client ended. Returns this process's own status."""
    stderr = ""
    # Standard error only explains a missing result before the first message.
    if not (mismatch or cancelled or turn.error or turn.ended or turn.last_text):
        try:
            stderr = turn.stderr.read_text(errors="replace")
        except OSError:
            pass
    subtype, text = turn.ending(code, final, stderr, mismatch=mismatch, cancelled=bool(cancelled))
    result = turn.result(subtype, text, model)
    emit(result)
    observe("finished", code, subtype)
    turn.tell("ended", code, subtype, result["turn_cost_usd"], bool(cancelled))
    if subtype == "success":
        return 0
    if cancelled and not mismatch:
        return 128 + cancelled[0]
    what = "" if mismatch else "the turn failed: " if turn.error else "the client is not signed in: " if subtype == SIGN_IN_SUBTYPE else ""
    print(f"agent_client.py: {what}{text}" + (f" (attempt: {turn.attempt})" if what else ""), file=sys.stderr)
    return 1 if mismatch else code or 1


def launch(turn: Turn, n: int, before: dict | None, argv: list[str], env: dict, observe, about: dict) -> subprocess.Popen:
    """Start the client of a turn. The turn is marked first, so that a host killed at any later point leaves the mark: in
    the binding, or for a session without one in the record of its first turn. ABOUT is what that one's binding will say."""
    first = first_turn(turn.session, turn.cwd)

    def mark(**fields):
        bind(turn.session, turn.cwd, **fields) if before else _write(first, record)

    turn.pending = {"host": processes.identity(), "client": STARTING}
    record = {"client": turn.client, "folder": str(turn.cwd), "workspace": str(root_of(turn.cwd)), **about, "attempts": n,
              "attempt": str(turn.attempt), "started": now(), "pending": turn.pending}
    try:
        if before:
            claim(turn.session, turn.cwd, before, look=resume_binding, attempts=n, attempt=str(turn.attempt), pending=turn.pending)
        else:
            claim_first(turn.session, turn.cwd, record)
    except Problem:
        turn.tell("not_started")
        raise
    try:
        child = subprocess.Popen(argv, cwd=turn.cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                 stderr=open(turn.stderr, "w"), text=True)
    except (OSError, ValueError) as e:  # a text that can't be an argument is a ValueError. Neither leaves a client
        mark(pending=None) if before else first.unlink()
        observe("failed")
        turn.tell("not_started")
        raise Problem(f"could not start {argv[0]}: {getattr(e, 'strerror', None) or e}")
    turn.pending["client"] = processes.identity(child.pid)
    mark(pending=turn.pending)
    turn.tell("launched")
    return child


def close(turn: Turn, n: int, before: dict | None, code: int) -> None:
    """Record the end of a turn, which its host has seen. A client that ended without naming a thread leaves none behind."""
    if before or turn.thread:
        bind(turn.session, turn.cwd, attempts=n, attempt=str(turn.attempt), pending=None,
             last={"ended": now(), "exit": code, "result": turn.ended and not turn.error},
             **({"tokens": turn.totals} if turn.totals else {}))
    else:
        first_turn(turn.session, turn.cwd).unlink(missing_ok=True)


def _dispatch_codex(turn, n, before, argv, model, effort, env, parent, observe):
    session, cwd, attempt = turn.session, turn.cwd, turn.attempt
    last = attempt.with_suffix(".last.md")
    compactions = Compactions((before or {}).get("thread"))
    child = launch(turn, n, before, argv, env, observe, {"model": model, "effort": effort, **({"parent": parent} if parent else {})})
    cancelled = []

    def stop(signum, _frame):
        cancelled.append(signum)
        try:
            child.terminate()
        except OSError:
            pass

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    observe("supplied")
    mismatch = None
    with open(attempt, "w") as raw:
        for line in child.stdout:
            raw.write(line)
            raw.flush()
            try:
                event = json.loads(line)
            except ValueError:
                event = None
            if not isinstance(event, dict):
                continue
            turn.tell("hear", event)
            kind = event.get("type")
            if kind == "thread.started":
                turn.thread = event.get("thread_id")
                if before and before.get("thread") != turn.thread:
                    mismatch = (f"the client resumed thread {turn.thread}, and session {session} is bound to "
                                f"{before.get('thread')}: the turn was ended and the binding left as it was")
                    child.terminate()
                    break
                bind(session, cwd, client="codex", thread=turn.thread, folder=str(cwd), workspace=str(root_of(cwd)),
                     model=model, effort=effort, attempts=n, attempt=str(attempt), pending=turn.pending,
                     **({"started": now()} if not before else {}), **({"parent": parent} if parent else {}))
                if turn.thread:
                    observe("binding", turn.thread)
                emit({"type": "system", "subtype": "init", "session_id": session, "client": "codex",
                      "thread_id": turn.thread, "model": model, "cwd": str(cwd), **after_missed(before)})
                continue
            if kind in ("item.started", "item.completed"):
                observe("item", kind, event.get("item") or {})
            turn.hear(event, (before or {}).get("tokens"))
            compactions.thread = compactions.thread or turn.thread
            for out in compactions.new(session):
                emit(out)
                turn.tell("compacted", "auto")
            for out in translate(event, session):
                emit(out)
    code = child.wait()
    for out in compactions.new(session):
        emit(out)
        turn.tell("compacted", "auto")
    if turn.thread and compactions.path is None:
        turn.tell("unseen")  # without its log nobody knows if it compacted
    close(turn, n, before, code)
    if turn.thread and not mismatch and not cancelled:
        after_turn(cwd, turn.thread, model, turn.commits, attempt.with_suffix(".hooks.log"))
    try:
        final = last.read_text().strip()
    except OSError:
        final = ""
    return finish(turn, model, code, final or (turn.last_text or "").strip(), mismatch=mismatch, cancelled=cancelled,
                  observe=observe)


# -- compaction, through the app server

class AppServer:
    """One connection to Codex's app server, for what `exec` has no command for: compacting a thread now. Every line the
    server writes is kept in RAW as it came, and its standard error beside it. TIMEOUT is for the whole dialogue. The
    requests keep the ids 1 (the connection), 2 (the thread, resumed) and 3 (the compaction), and an error answered to
    one of them ends the wait for whatever was read for."""

    def __init__(self, cwd: Path, raw: Path, timeout: float):
        env, _ = child_env()
        try:
            self.server = subprocess.Popen([os.environ.get("AGENT_CLIENT_CODEX") or "codex", "app-server"], cwd=cwd, env=env,
                                           stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                           stderr=open(raw.with_suffix(".stderr"), "w"))
        except OSError as e:
            raise Problem(f"could not start the app server: {e.strerror}")
        self.raw = open(raw, "w")
        self.until = time.monotonic() + timeout
        self.pending = b""  # what was read past the last whole line: select() sees the pipe, not a reader's buffer

    def send(self, message: dict) -> None:
        self.server.stdin.write((json.dumps(message) + "\n").encode())
        self.server.stdin.flush()

    def read(self, match) -> dict | None:
        fd = self.server.stdout.fileno()
        while time.monotonic() < self.until:
            if b"\n" not in self.pending:
                ready, _, _ = select.select([fd], [], [], 1)
                if not ready:
                    if self.server.poll() is not None:
                        return None
                    continue
                chunk = os.read(fd, 65536)
                if not chunk:
                    return None
                self.pending += chunk
                continue
            data, _, self.pending = self.pending.partition(b"\n")
            line = data.decode(errors="replace")
            self.raw.write(line + "\n")
            self.raw.flush()
            try:
                message = json.loads(line)
            except ValueError:
                continue
            if isinstance(message, dict) and (match(message) or "error" in message and message.get("id") in (1, 2, 3)):
                return message
        return None

    def connect(self) -> str | None:
        """Start the connection. What went wrong, or None."""
        self.send({"id": 1, "method": "initialize", "params": {"clientInfo": {"name": "in-the-loop", "title": "in-the-loop loop runner", "version": "1"}}})
        if not (m := self.read(lambda m: m.get("id") == 1)) or "error" in m:
            return f"the app server did not start a connection ({(m or {}).get('error') or 'no answer'})"
        self.send({"method": "initialized"})
        return None

    def ask(self, method: str, params: dict) -> dict | None:
        """The answer to the connection's one request about its thread (id 2), or None when none came in time."""
        self.send({"id": 2, "method": method, "params": params})
        return self.read(lambda m: m.get("id") == 2)

    def compact(self, thread: str) -> str | None:
        """Compact THREAD, which this connection has resumed, and wait for the end. What went wrong, or None."""
        self.send({"id": 3, "method": "thread/compact/start", "params": {"threadId": thread}})
        done = lambda m: (m.get("method") == "item/completed" and ((m.get("params") or {}).get("item") or {}).get("type") == "contextCompaction") \
            or m.get("method") == "thread/compacted" \
            or (m.get("method") == "turn/completed" and ((m.get("params") or {}).get("turn") or {}).get("status") != "completed")
        m = self.read(done)
        if not m or "error" in m:
            return f"the compaction was not confirmed ({(m or {}).get('error') or 'no answer in time'})"
        if m.get("method") == "turn/completed":
            return f"the compaction's turn ended {m['params']['turn'].get('status')}: {m['params']['turn'].get('error')}"
        self.read(lambda m: m.get("method") == "turn/completed")  # let it settle before the server goes
        return None

    def close(self) -> None:
        self.raw.close()
        try:
            self.server.stdin.close()
            self.server.terminate()
            self.server.wait(10)
        except (OSError, subprocess.TimeoutExpired):
            self.server.kill()
            with contextlib.suppress(subprocess.TimeoutExpired):
                self.server.wait(10)


def cmd_compact(session: str, cwd: Path, timeout: float) -> int:
    bound = resume_binding(session, cwd)
    if not bound or bound.get("client") != "codex":
        raise Problem(f"session {session} has no Codex thread here to compact")
    bound = settled(session, cwd, bound)
    thread = bound["thread"]
    turn = Turn(session, cwd, attempt_path(session, cwd, int(bound.get("attempts") or 0)).with_suffix(".compact.jsonl"),
                resumed=thread, compact=True)
    turn.thread = thread
    # Marked like a turn (launch): from just before the server starts until it has certainly ended.
    pending = {"host": processes.identity(), "client": STARTING, "compaction": str(turn.attempt)}
    claim(session, cwd, bound, look=resume_binding, pending=pending)
    try:
        server = AppServer(cwd, turn.attempt, timeout)
    except Problem:
        bind(session, cwd, pending=None)
        raise
    bind(session, cwd, pending={**pending, "client": processes.identity(server.server.pid)})

    def stop(signum, _frame):
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        sys.exit(128 + signum)  # through the end below, so that neither the server nor its mark stays behind

    signal.signal(signal.SIGTERM, stop)
    problem = "the compaction was interrupted"
    try:
        problem = server.connect()
        if not problem:
            m = server.ask("thread/resume", {"threadId": thread, "cwd": str(cwd), "excludeTurns": True})
            if not m or "error" in m:
                problem = f"thread {thread} could not be resumed ({(m or {}).get('error') or 'no answer'})"
        if not problem:
            problem = server.compact(thread)
    finally:
        server.close()
        # In one write, because the next command may start as soon as the mark has gone.
        bind(session, cwd, **({} if problem else {"compacted": now()}), **({"pending": None} if server.server.poll() is not None else {}))
    emit({"type": "system", "subtype": "init", "session_id": session, "client": "codex", "thread_id": thread})
    if problem:
        emit(turn.result("error_during_execution", problem))
        print(f"agent_client.py: {problem} (see {turn.attempt})", file=sys.stderr)
        return 1
    emit({"type": "system", "subtype": "compact_boundary", "session_id": session, "compact_metadata": {"trigger": "manual"}})
    emit(turn.result("success", "compacted"))
    return 0


def cmd_reconcile(client: str, session: str, cwd: Path, *, no_client: bool = False) -> int:
    """Settle a turn of Codex or agy whose end was missed, without starting the client. What it did stays unknown."""
    bound = binding(session, cwd)
    if not bound and (first := unnamed(session, cwd)) and first["client"] == client:
        ended(session, first, no_client=no_client)
        path, attempt = first_turn(session, cwd), first.get("attempt")
        thread = named(attempt, client) if attempt else None
        with alone(session, cwd):
            if binding(session, cwd) or unnamed(session, cwd) != first:
                raise overtaken(session)
            if thread:
                bind(session, cwd, **{**first, "thread": thread, "pending": None},
                     last={"ended": None, "exit": None, "result": None, "missed": attempt})
            else:
                os.replace(path, path.with_name(f"{Path(attempt or 'unknown').stem}.missed.json"))
        print(f"agent_client.py: the end of the first turn of session {session} was missed, because its host was killed. "
              + (f"Its thread is {thread}" if thread else "Its client named no thread, so a new turn starts one")
              + f". What it left is in {attempt}", file=sys.stderr)
        print(json.dumps({"client": client, "session": session, "thread": thread, "status": "ready" if thread else "absent",
                          "recovered": True}))
        return 0
    if not bound or bound.get("client") != client:
        raise Problem(f"session {session} has no {client} conversation here to settle")
    missed = bool(bound.get("pending"))
    bound = settled(session, cwd, bound, no_client=no_client)
    print(json.dumps({"client": client, "session": session, "thread": bound["thread"], "status": "ready", "recovered": missed}))
    return 0


# -- whether the client is given this checkout's instructions

def _project_instructions(root: Path, out: dict, *, entry: dict[str, bytes] | None = None) -> bytes | None:
    """Check the shared procedure and each client's references to the same operating notes."""
    def read(name):
        path = root / name
        try:
            data = path.read_bytes() if path.is_file() else None
        except OSError:
            data = None
        if data is not None:
            out["sources"].append(dict(path=str(path), bytes=len(data), sha256=hashlib.sha256(data).hexdigest()))
            if not data.strip():
                out["problems"].append(f"{name} is empty")
        return data

    references = dict(entry or {})
    text = read(INSTRUCTIONS)
    if text is None:
        out["problems"].append(f"{root / INSTRUCTIONS} is missing or unreadable")
    else:
        references[INSTRUCTIONS] = text
    for name in NOTES:
        data = read(name)
        for source, body in references.items():
            if name.encode() in body:
                if data is None:
                    out["problems"].append(f"{source} names a missing or unreadable {name}")
            elif data is not None:
                out["problems"].append(f"{name} is there and {source} does not name it: no session is sent to read it")
    return text


def instructions_claude(cwd: Path) -> dict:
    """Inspect the checkout only. The loops launch Claude Code separately and this adapter cannot observe its prompt."""
    root = root_of(cwd)
    out = dict(client="claude", root=str(root), verification="sources-only", sources=[], problems=[])
    try:
        text = _project_instructions(root, out)
        if text is None:
            return out
        out["skills"] = {skill.name: dict(userOnly=user_only) for skill, user_only in _skill_sources(root, out["sources"])}
        settings = root / ".claude/settings.json"
        if settings.is_file():
            data = settings.read_bytes()
            out["sources"].append(dict(path=str(settings), bytes=len(data), sha256=hashlib.sha256(data).hexdigest()))
            try:
                if not isinstance(json.loads(data), dict):
                    out["problems"].append("expected a JSON object in .claude/settings.json")
            except (ValueError, RecursionError):
                out["problems"].append("invalid JSON in .claude/settings.json")
        elif os.path.lexists(settings):
            out["problems"].append("cannot read .claude/settings.json")
    except OSError:
        out["problems"].append("cannot read a Claude Code instruction source")
    return out


def instructions(cwd: Path) -> dict:
    root = root_of(cwd)
    out = {"client": "codex", "root": str(root), "sources": [], "problems": [],
           "environment": {"removed": [*PARENT_MARKERS, *(f"{p}*" for p in PARENT_PREFIXES),
                                       *RUN_NAMES, *(f"{p}*" for p in RUN_PREFIXES)],
                           "TMPDIR": str(tmp_of("SESSION"))}}
    text = _project_instructions(root, out)
    if text is None:
        return out
    folder = cwd
    while True:
        for name in SHADOWS:
            if (folder / name).exists():
                out["problems"].append(f"{folder / name} shadows {INSTRUCTIONS}: Codex reads it first")
        if folder == root or folder == folder.parent:
            break
        folder = folder.parent
    if len(text) > DOC_BUDGET:
        out["problems"].append(f"{INSTRUCTIONS} is {len(text)} bytes, over Codex's budget of {DOC_BUDGET}: its end would be cut")
    env, _ = child_env()
    argv = [os.environ.get("AGENT_CLIENT_CODEX") or "codex", "debug", "prompt-input"]
    for setting in CODEX_CONFIG:
        argv += ["-c", setting]
    try:
        r = subprocess.run(argv + ["parity check"], cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as e:
        out["problems"].append(f"the client's prompt could not be rendered ({e})")
        return out
    try:  # the text as the model would see it, whatever the JSON escaping
        parts = _strings(json.loads(r.stdout))
    except ValueError:
        parts = [r.stdout]
    # The two markers can survive a change of edition. Never join different
    # messages to supply evidence of one complete copy of the project rules.
    try:
        project = text.decode().replace("\r\n", "\n").strip("\n")
    except UnicodeDecodeError:
        project = ""
    out["projectTextMatches"] = r.returncode == 0 and bool(project.strip()) and any(
        "\n" + project + "\n" in "\n" + part.replace("\r\n", "\n") + "\n" for part in parts)
    rendered = "\n".join(parts)
    out["skills"] = skills(root, rendered, out["problems"], out["sources"])
    lines = [line.strip() for line in text.decode(errors="replace").splitlines() if len(line.strip()) >= 40]
    markers = {"first": lines[0], "last": lines[-1]} if lines else {}
    out["delivered"] = {name: marker in rendered for name, marker in markers.items()}
    if r.returncode != 0:
        out["problems"].append(f"the client's prompt could not be rendered (status {r.returncode})")
    elif not all(out["delivered"].values()) or not markers:
        missing = [name for name, found in out["delivered"].items() if not found]
        out["problems"].append(f"the client's prompt does not hold {INSTRUCTIONS}'s {' and '.join(missing) or 'text'} line: it is skipped or cut")
    return out


def _skill_sources(root: Path, sources: list[dict]):
    folder = root / ".claude" / "skills"
    for skill in sorted(folder.iterdir()) if folder.is_dir() else []:
        body = skill / "SKILL.md"
        if not body.is_file():
            continue
        data = body.read_bytes()
        sources.append({"path": str(body), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
        head = data.decode(errors="replace").split("\n---", 1)[0]
        user_only = re.search(r"^disable-model-invocation:\s*true\s*$", head, re.M) is not None
        yield skill, user_only


def skills(root: Path, rendered: str, problems: list[str], sources: list[dict]) -> dict:
    """The checkout's skills as Codex finds them: each `.claude/skills/NAME` is the one source, reached through a
    relative link at `.agents/skills/NAME`, and a skill only the user may start (`disable-model-invocation: true`)
    has the same word for Codex beside it (`agents/openai.yaml`, `allow_implicit_invocation: false`), so a work
    turn cannot pick up publishing or review authority by choosing the skill itself. Where the client's prompt
    lists skills, each is checked against it."""
    out = {}
    listing = "/SKILL.md" in rendered
    for skill, user_only in _skill_sources(root, sources):
        link = root / ".agents" / "skills" / skill.name
        linked = link.is_symlink() and not os.path.isabs(os.readlink(link)) and link.resolve() == skill.resolve()
        try:
            yaml = (skill / "agents" / "openai.yaml").read_text()
        except OSError:
            yaml = ""
        policy = re.search(r"^\s*allow_implicit_invocation:\s*false\s*$", yaml, re.M) is not None
        # A skill may be the user's alone to start in Codex while Claude Code keeps model invocation, when it says so
        # (`# person-only-for-codex: WHY`): the run skills, which Codex work turns picked up by themselves (VF-045),
        # while a Claude Code watcher reloads the skill it was started with.
        codex_only = policy and not user_only and re.search(r"^#\s*person-only-for-codex:\s*\S", yaml, re.M) is not None
        listed = f"/{skill.name}/SKILL.md" in rendered if listing else None
        out[skill.name] = {"linked": linked, "userOnly": user_only, **({"codexUserOnly": True} if codex_only else {}),
                           **({"listed": listed} if listing else {})}
        if not linked:
            problems.append(f"the skill {skill.name} has no relative link at .agents/skills/{skill.name}: Codex does not find it")
        if user_only != policy and not codex_only:
            problems.append(f"the skill {skill.name} is {'for the user alone to start' if user_only else 'one a session may start'} "
                            f"in SKILL.md, and its agents/openai.yaml says otherwise: the two clients would differ")
        if listing and linked and listed == (user_only or codex_only):
            problems.append(f"the skill {skill.name} is {'offered to' if listed else 'not offered to'} Codex's work turns, "
                            f"against what its SKILL.md and agents/openai.yaml say")
    return out


# -- Antigravity CLI (agy) delegation wrappers (implementation in agy_client.py)

def _need_agy_client():
    if agy_client is None:
        raise Problem("agy_client.py is not available beside agent_client.py")
    return agy_client


def agy_effort(model: str, effort: str) -> str:
    return (agy_client.agy_effort if agy_client else lambda *asked: harness_rule.lowered(*asked, AGY_MAX_EFFORT))(model, effort)


def agy_turn_tokens(reported: dict, before: dict | None) -> tuple[dict, dict]:
    return _need_agy_client().agy_turn_tokens(reported, before)


def agy_usage_of(u: dict) -> dict:
    return _need_agy_client().agy_usage_of(u)


def agy_model_args(model: str, effort: str) -> list[str]:
    return _need_agy_client().agy_model_args(model, effort)


def agy_settings(cwd: Path, session: str | None, sandbox: str) -> dict:
    return _need_agy_client().agy_settings(cwd, session, sandbox, root_of=root_of, trace_state=TRACE_STATE, tmp_of=tmp_of,
                                           extra_write_dirs=cargo_writable_dirs())


def agy_argv(model: str, effort: str, conv_id: str | None, cwd: Path, session: str | None, sandbox: str, prompt: str) -> list[str]:
    return _need_agy_client().agy_argv(model, effort, conv_id, cwd, session, sandbox, prompt, root_of=root_of,
                                       trace_state=TRACE_STATE, tmp_of=tmp_of, extra_write_dirs=cargo_writable_dirs())


def instructions_agy(cwd: Path) -> dict:
    return _need_agy_client().instructions_agy(sys.modules[__name__], cwd)


def cmd_run_agy(session: str, model: str, effort: str, cwd: Path, sandbox: str, prompt: str,
                compact_at: int | None = None, *, require_thread: bool = False) -> int:
    return _need_agy_client().cmd_run_agy(sys.modules[__name__], session, model, effort, cwd, sandbox, prompt, compact_at,
                                          require_thread=require_thread)


def _strings(value) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for v in value.values() for s in _strings(v)]
    if isinstance(value, list):
        return [s for v in value for s in _strings(v)]
    return []


def codex_ready(root: Path) -> list[str]:
    """What stands in the way of a Codex worker here: no client, or one that is not given this checkout's CLAUDE.md."""
    import shutil
    if not shutil.which(os.environ.get("AGENT_CLIENT_CODEX") or "codex"):
        return ["the agent is Codex's, and there is no `codex` on the PATH"]
    return [f"Codex would not be given this checkout's instructions: {p}" for p in instructions(root)["problems"]]


def agy_ready(root: Path) -> list[str]:
    """Check Antigravity, its shared instructions, hooks and skills before a worker starts."""
    import shutil
    if not shutil.which(os.environ.get("AGENT_CLIENT_AGY") or "agy"):
        return ["the agent is agy's, and there is no `agy` on the PATH"]
    return [f"agy workspace setup is incomplete: {p}" for p in instructions_agy(root)["problems"]]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)

    def common(p, session=True, client=True):
        if client:
            p.add_argument("--client", choices=ADAPTERS, required=True,
                           help="OpenCode and Pi support only the isolated fixture/local model at low effort")
        if session:
            p.add_argument("--session", required=True)
        p.add_argument("--cwd", default=".")

    r = sub.add_parser("run")
    common(r)
    r.add_argument("--model", required=True)
    r.add_argument("--effort", required=True)
    r.add_argument("--sandbox", default=os.environ.get("AGENT_CLIENT_SANDBOX") or "auto",
                   help="auto selects Codex workspace-write with auto_review, agy unconstrained with deny rules "
                        "and PreToolUse guard, or read-only for OpenCode and Pi. Explicit modes are read-only, "
                        "workspace-write and danger-full-access. Offline workspace-write grants only a temporary work/ directory.")
    r.add_argument("--require-thread", action="store_true", help="refuse to start a new thread or conversation on this turn")
    r.add_argument("--no-subagents", action="store_true", help="disable Codex agent spawning (always off for offline clients)")
    r.add_argument("--offline-commands", help="fixed inspections, e.g. ok+fail,ok (+ shares a model message, "
                   "comma starts the next, default ok, cancel is scripted only)")
    r.add_argument("--compact-at", help="the tokens at which the thread compacts itself (600k), over the machine's own setting")
    r.add_argument("prompt", help="the turn's text; - reads it from stdin")
    c = sub.add_parser("compact")
    common(c)
    for command in (r, c):
        command.add_argument("--archive", type=Path, help="pinned Linux x64 OpenCode or Pi archive for offline use only "
                             "(defaults to the scripted worker, repeat the selection on resume)")
    c.add_argument("--timeout", type=float, default=900)
    recover = sub.add_parser("reconcile", help="settle a turn whose end was missed, without starting a client: from an offline "
                              "worker's verified completion, or for Codex and agy as missed once its processes have ended")
    common(recover, client=False)
    recover.add_argument("--client", choices=("codex", "agy", *OFFLINE_CLIENTS), required=True)
    recover.add_argument("--no-client-runs", action="store_true", help="only for codex and agy, after you looked: no client of a turn runs "
                         "whose host was killed while it started one. Refused if a process of it is known or in sight")
    transcript = sub.add_parser("transcript", help="verify a private offline transcript and show turn and session usage, costs and digests")
    common(transcript, client=False)
    transcript.add_argument("--client", choices=OFFLINE_CLIENTS, required=True)
    transcript.add_argument("--cut", type=int, help="one-based saved checkpoint number, default latest")
    transcript.add_argument("--stream", action="store_true", help="emit verified turn metadata for itl events import with --checkpoints")
    transcript.add_argument("--last-turn", action="store_true", help="with --stream, only the turn of the chosen checkpoint")
    common(sub.add_parser("exists"))
    common(sub.add_parser("binding"), client=False)
    common(sub.add_parser("thread"), client=False)
    ins = sub.add_parser("instructions", help="check checkout instructions for the named client",
                         description="Check instruction sources. Codex reports projectTextMatches for the complete "
                                     "CLAUDE.md in a local prompt, separately from its marker checks. Claude Code and "
                                     "Antigravity inspect files only. No check establishes a running session's context.")
    common(ins, session=False)
    v = sub.add_parser("resolve")
    v.add_argument("--client", choices=ADAPTERS, required=True)
    v.add_argument("model")
    p = sub.add_parser("plan")
    p.add_argument("--client", choices=ADAPTERS, required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--effort", required=True)
    for command in (p, r, c, ins):
        command.add_argument("--skill", action="append", default=[], metavar="NAME",
                             help="offline only, opt in to brief, briefs or run-status. Repeat each name on every turn and compact")
    for command in (p, c):
        command.add_argument("--sandbox", choices=("auto", "read-only", "workspace-write"),
                             help="offline only, repeat the run's mode. Workspace writes stay in a disposable work/ directory")
    g = sub.add_parser("sign-in", help="exit 0, with the client's words, when a turn's stream ended for want of a login")
    g.add_argument("stream", type=Path)
    a = ap.parse_args(argv)
    try:
        if getattr(a, "client", None) not in OFFLINE_CLIENTS:
            if getattr(a, "skill", None) or (a.command in ("compact", "plan") and a.sandbox is not None):
                raise Problem("these resource settings are only for offline clients")
        elif a.command in ("compact", "plan"):
            a.sandbox = a.sandbox or os.environ.get("AGENT_CLIENT_SANDBOX") or "auto"  # as for run
        if a.command == "sign-in":  # the loops ask after each turn, of either client: the stream is in one format
            said = turn_sign_in(a.stream)
            if said:
                print(said)
            return 0 if said else 1
        if a.command == "resolve":
            print(resolve(a.client, a.model))
            return 0
        if a.command == "plan":
            if a.client in OFFLINE_CLIENTS:
                from factory.clients import managed_worker
                answer = managed_worker.plan(a.client, a.model, a.effort, skills=a.skill, sandbox=a.sandbox)
            else:
                answer = plan(a.client, a.model, a.effort)
            print(json.dumps(answer))
            return 0
        cwd = Path(a.cwd).resolve()
        if getattr(a, "client", None) in OFFLINE_CLIENTS:
            from factory.clients import managed_worker
            if a.command == "instructions":
                out = managed_worker.instructions(a.client, cwd, a.skill)
                print(json.dumps(out, indent=1))
                return 1 if out["problems"] else 0
            if not SESSION.fullmatch(a.session):
                raise Problem("expected a loop session UUID")
            if a.command == "reconcile":
                if a.no_client_runs:
                    raise Problem("--no-client-runs is only for codex and agy. An offline worker has records of its own")
                print(json.dumps(managed_worker.reconcile(a.client, a.session, cwd, state_dir(cwd), now)))
                return 0
            if a.command == "transcript":
                from factory.clients.offline_transcript import describe, event_stream
                inputs = a.client, a.session, cwd, state_dir(cwd), a.cut
                if a.last_turn and not a.stream:
                    raise Problem("--last-turn needs --stream")
                if a.stream:
                    sys.stdout.write(event_stream(*inputs, last_turn=a.last_turn))
                else:
                    print(json.dumps(describe(*inputs)))
                return 0
            if a.command == "exists":
                bound = binding(a.session, cwd) or {}
                return 0 if (bound.get("client") == a.client
                             and managed_worker.ready(bound, state_dir(cwd), cwd, a.session)) else 1
            prompt = "" if a.command == "compact" else sys.stdin.read() if a.prompt == "-" else a.prompt
            return managed_worker.run(a, cwd, state_dir(cwd), prompt, emit=emit, observer=event_observer, teller=turn_teller,
                                      resume=resume_binding, attempt_path=attempt_path, now=now)
        if getattr(a, "archive", None):
            raise Problem("--archive is only for offline clients")
        if getattr(a, "offline_commands", None) is not None:
            raise Problem("--offline-commands is only for offline clients")
        if a.command == "thread":  # the Codex thread or agy conversation a loop's session is bound to, for the loop's record
            bound = binding(a.session, cwd) or {}
            if bound.get("client") in OFFLINE_CLIENTS:
                from factory.clients import managed_worker
                if not managed_worker.ready(bound, state_dir(cwd), cwd, a.session):
                    return 1
            if not bound.get("thread"):
                return 1
            print(bound["thread"])
            return 0
        if a.command == "binding":
            print(json.dumps(binding(a.session, cwd), indent=1))
            return 0
        if a.command == "instructions":
            check = {"claude": instructions_claude, "codex": instructions, "agy": instructions_agy}
            out = check[a.client](cwd)
            print(json.dumps(out, indent=1))
            return 1 if out["problems"] else 0
        if not SESSION.fullmatch(a.session):
            raise Problem(f"not a session id: {a.session}")
        if a.client not in ("codex", "agy"):
            raise Problem("Claude Code's turns are started by the loops themselves, as they always were: this runs Codex's and agy's")
        if a.command == "exists":
            bound = binding(a.session, cwd)
            if not bound:
                settled(a.session, cwd, None)  # a first turn that was lost is no missing session
            return 0 if bound and bound.get("client") == a.client else 1
        if a.command == "reconcile":
            return cmd_reconcile(a.client, a.session, cwd, no_client=a.no_client_runs)
        if a.command == "compact":
            if a.client == "agy":
                raise Problem("agy compacts a conversation by itself during a turn and has no command for it")
            if os.environ.get("ITL_EVENT_LOOP_MARKER"):
                try:
                    sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
                    import loop_events
                    loop_events.manual(cwd, a.session, a.client)
                except Exception:
                    print("ITL compact launch unavailable, continuing client", file=sys.stderr)
                finally:
                    for key in list(os.environ):
                        if key.startswith("ITL_EVENT_"):
                            del os.environ[key]
            return cmd_compact(a.session, cwd, a.timeout)
        prompt = sys.stdin.read() if a.prompt == "-" else a.prompt
        if a.no_subagents and a.client != "codex":
            raise Problem("--no-subagents is a Codex run option")
        if a.client == "agy":
            return cmd_run_agy(a.session, a.model, a.effort, cwd, a.sandbox, prompt, tokens(a.compact_at),
                               require_thread=a.require_thread)
        return cmd_run(a.session, a.model, a.effort, cwd, a.sandbox, prompt, tokens(a.compact_at),
                       no_subagents=a.no_subagents, require_thread=a.require_thread)
    except Problem as e:
        print(f"agent_client.py: {e}", file=sys.stderr)
        return 2

