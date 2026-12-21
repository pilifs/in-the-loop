#!/usr/bin/env python3
"""The client boundary for Codex and Antigravity CLI (agy) loop turns.

The loops build one instruction and decide everything around it (feature-loop.sh, single_run.py); which client carries a turn is decided here and nowhere else. Claude Code's turns are started by
the loops as they always were, with the arguments they always had. A Codex turn is started by this file, which
prints **the same stream the loops already read**: Claude Code's stream-json events (`system`/`init`, `assistant`
with text and tool_use blocks, `system`/`compact_boundary`, and one closing `result`), so what displays progress,
watches for a compaction, reads a turn's report and counts its cost needs no second reader. Diagnostics go to
stderr, never into that stream.

    agent_client.py run --client codex --session ID --model MODEL --effort LEVEL [--cwd DIR] [--compact-at TOKENS] PROMPT
        one turn. The first turn of a session starts a Codex thread; every later one resumes that exact
        thread. Prints the stream, exits 0 when the turn ended with a result.
    agent_client.py compact --client codex --session ID [--cwd DIR]
        compact the session's thread now (the loops do this between cycles). A `/compact` sent as a turn's text
        is only text to Codex, so this asks its app server (`thread/compact/start`) and waits for the end.
    agent_client.py fork --client codex --session NEW --of PARENT --of-cwd FOLDER [--cwd DIR] [--model MODEL]
                         [--effort LEVEL] [--compact] [--timeout S]
        start the session NEW as a copy of the session PARENT, whose binding is in FOLDER: the app server's
        `thread/fork` of PARENT's thread, which sends no text, and with --compact the compaction of the copy in the
        same connection, so that the copy is compacted before its first text. With --model and --effort the copy
        is made with the run's model and effort and the settings every turn is given (the checkout's CLAUDE.md as
        its instructions): without them the app server makes it under the machine's defaults, whatever PARENT ran
        on. PARENT's thread and binding are only read, and the result says whether the log of PARENT's thread is
        as it was (`fork.parentLog`), and what the compaction cost or why that is not known (`fork.cost`). Exits 0
        when forked (and compacted when asked), 1 when the fork failed, FORK_NOT_COMPACTED (3) when the fork
        stands and its compaction did not end well or was cut off, and 2, as every command here, when it is
        refused before the client is asked: PARENT has no binding there or is not Codex's, or NEW has a thread
        already.
    agent_client.py exists --client codex --session ID [--cwd DIR]     exit 0 when the session has a thread
    agent_client.py binding --session ID [--cwd DIR]                   the session's binding, as JSON
    agent_client.py resolve --client CLIENT MODEL                      the model that client runs for MODEL
    agent_client.py plan --client CLIENT --model MODEL --effort LEVEL  client, model and effort as resolved, JSON
    agent_client.py instructions --client codex [--cwd DIR]            whether the client is given this
                                                                      checkout's own instructions (below)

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
A session that began as a fork of another (`fork`) is bound before its first turn, with `forkOf`: the session, the
thread and the folder it was copied from, and when. The binding of the session it was copied from is never written.

**Identity at the boundary.** A Codex started from a Claude Code session would inherit that session's variables
(CLAUDE_CODE_SESSION_ID, CLAUDECODE), and its commits and jobs would be credited to the watcher. They are
removed from the child's environment here; who started the loop is kept in the binding instead (`parent`).

**Instructions.** Codex is pointed at the checkout's own CLAUDE.md (`project_doc_fallback_filenames`), on the
command line as well as in `.codex/config.toml`, because a fresh sibling workspace is not a project Codex
trusts and its config file would be skipped. `instructions` renders what the model would be given
(`codex debug prompt-input`, no model is called) and checks it privately: that CLAUDE.md's first and last lines
are in it, that no AGENTS.md or AGENTS.override.md shadows it, and that it fits the byte budget. It prints the
sources' paths and digests and pass or fail, never the text.

Standard library only by default. FEATURE_LOOP_TURN_RECEIPTS=1 opts Codex turns into local signed
observations (cryptography, loop_review/turns.md). With itl run --events the Codex and agy adapters
record the selected context digest, dispatch, binding, tool outcomes and result in the worktree
journal (client_events.py). A missing observer never prevents a turn.
"""
from __future__ import annotations

import argparse
from contextlib import ExitStack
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

try:
    import agy_transcript
except ImportError:
    agy_transcript = None
try:
    import agy_client
except ImportError:
    agy_client = None

CLIENTS = ("claude", "codex", "agy")
# The operator's equivalences (2026-11-18; Astra 6.3 for Fable since 2026-12-12, the user): what Codex runs for a role
# a brief names by its Claude model. Opus 5.6 took over the Opus role on 2026-12-21 (the user); 5.5 stays for the runs
# and queue entries that already name it.
MODELS = {"claude-fable-5-2": "gpt-6.3-astra", "claude-opus-5-6": "gpt-6.2-sol", "claude-opus-5-5": "gpt-6.2-sol"}
# Antigravity (agy) model equivalences for roles named by their Claude model.
AGY_MODELS = {"claude-fable-5-2": "gemini-4-carbon", "claude-opus-5-6": "gemini-4-neon", "claude-opus-5-5": "gemini-4-neon"}
EFFORTS = ("low", "medium", "high", "xhigh", "max", "ultra")
# Codex's alone: "maximum reasoning with automatic task delegation" (its model catalog, 2026-11-25). The brief author
# runs at it (single_run.py generate); Claude Code and agy have no such level.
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


def settings_object(settings) -> dict:
    """Settings written as the command line takes them (KEY=VALUE, the value in TOML: CODEX_CONFIG, effort_setting)
    as the app server takes them in a request's `config`: each key with the value itself. One list says what a
    session is given, whichever door it is started through."""
    import tomllib
    out = {}
    for setting in settings:
        key, _, value = setting.partition("=")
        out[key.strip()] = tomllib.loads(f"value = {value}")["value"]
    return out


# A parent session's identity, which a child of another client must not carry (see the docstring).
PARENT_MARKERS = ("CLAUDECODE", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_ENTRYPOINT",
                  "CODEX_THREAD_ID", "CODEX_SESSION_ID",
                  "ANTIGRAVITY_AGENT", "ANTIGRAVITY_AGENTAPI_EXE", "ANTIGRAVITY_APP_DATA_DIR",
                  "ANTIGRAVITY_CONVERSATION_ID", "ANTIGRAVITY_CSRF_TOKEN", "ANTIGRAVITY_LS_ADDRESS",
                  "ANTIGRAVITY_LS_VERSION", "ANTIGRAVITY_PROJECT_ID", "ANTIGRAVITY_SOURCE_METADATA",
                  "ANTIGRAVITY_TRAJECTORY_ID")
PARENT_PREFIXES = ("ANTIGRAVITY_",)


class Problem(Exception):
    pass


def resolve(client: str, model: str) -> str:
    """The model CLIENT runs for MODEL, a brief's name for a role's model."""
    if client not in CLIENTS:
        raise Problem(f"{client!r} is not a client this knows ({', '.join(CLIENTS)})")
    if client == "claude":
        if not model.startswith("claude-"):
            raise Problem(f"{model} is not a Claude model: a loop run by Claude Code names one (claude-...)")
        return model
    if client == "agy":
        if model in AGY_MODELS:
            return AGY_MODELS[model]
        if model.startswith(("gemini-", "claude-")):
            return model
        raise Problem(f"no agy model stands for {model}: the equivalences cover {', '.join(AGY_MODELS)}. Name an agy "
                      f"model outright (gemini-... or claude-...), or run the role with its own client")
    if model in MODELS:
        return MODELS[model]
    if model.startswith("gpt-"):
        return model
    raise Problem(f"no Codex model stands for {model}: the equivalences cover {', '.join(MODELS)}. Name a Codex model "
                  f"for this role outright (gpt-...), or run the role with Claude Code")


def plan(client: str, model: str, effort: str) -> dict:
    if effort not in EFFORTS:
        raise Problem(f"{effort!r} is not an effort ({', '.join(EFFORTS)})")
    if effort in CODEX_ONLY_EFFORTS and client != "codex":
        raise Problem(f"{effort!r} is an effort of Codex's alone: {client} has {', '.join(e for e in EFFORTS if e not in CODEX_ONLY_EFFORTS)}")
    resolved = resolve(client, model)
    eff = agy_effort(resolved, effort) if client == "agy" else effort
    return {"client": client, "model": resolved, "effort": eff, **({"for": model} if resolved != model else {})}


def root_of(cwd: Path) -> Path:
    try:
        r = subprocess.run(["jj", "--ignore-working-copy", "workspace", "root"], cwd=cwd, capture_output=True, text=True)
        return Path(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else cwd
    except OSError:
        return cwd


def state_dir(cwd: Path) -> Path:
    return Path(os.environ.get("AGENT_CLIENT_STATE") or root_of(cwd) / "llm-dlc" / "loop-summaries" / "agent-sessions")


def binding(session: str, cwd: Path) -> dict | None:
    try:
        data = json.loads((state_dir(cwd) / f"{session}.json").read_text())
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and data.get("thread") else None


def resume_binding(session: str, cwd: Path) -> dict | None:
    """Use the exact binding checked here for the client invocation, even after loop startup."""
    bound = binding(session, cwd)
    expected = os.environ.get("FEATURE_LOOP_REQUIRE_RESUME")
    if expected and (bound or {}).get("thread") != expected:
        raise Problem("the original domain conversation is no longer bound for final review")
    return bound


def bind(session: str, cwd: Path, **fields) -> dict:
    """Write the binding whole, at once: a reader sees the old one or the new one."""
    path = state_dir(cwd) / f"{session}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {**(binding(session, cwd) or {}), **fields, "session": session, "updated": now()}
    tmp = path.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data, indent=1) + "\n")
    os.replace(tmp, path)
    return data


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# A run's own variables: the watcher's, the loop's and the conductor's. A worker that inherits them takes its own
# commands for the run's (a `sync.py commit` that thinks it is the watcher's, a nested loop that records under the
# run's name). Claude Code's workers get the same from feature-loop.sh and, in a stream's workspace, from
# .claude/settings.local.json, which Codex does not read.
RUN_PREFIXES = ("RUN_STREAMS_", "FEATURE_LOOP_", "LOOP_WATCH_", "PROVE_LOOP_")
RUN_NAMES = ("LOOP_CONDUCTOR", "AGENT_CLIENT_ITL_JOURNAL_WRITE")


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
    for key in [k for k in env if k in PARENT_MARKERS or k.startswith(PARENT_PREFIXES) or k in RUN_NAMES or k.startswith(RUN_PREFIXES)]:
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
        if callable(signal.getsignal(signal.SIGTERM)):  # a turn is running (compacting and forking set no handler)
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
    """One attempt at a turn: the child, what it said, and how it ended."""

    def __init__(self, session: str, cwd: Path, attempt: Path, client: str = "codex", *,
                 resumed: str | None = None, compact: bool = False):
        self.session, self.cwd, self.attempt, self.client = session, cwd, attempt, client
        self.thread = self.last_text = self.error = None
        self.usage: dict | None = None
        self.items = 0
        self.ended = False  # a terminal event came
        self.started = time.monotonic()
        self.log = TurnLog(client, resumed, compact=compact)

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
        lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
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
            import tool_time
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
    pricing = json.loads((pricing_file or Path(__file__).resolve().parents[1] / "pricing.json").read_text())
    calls = metrics.read_transcript(view, None, lambda text: text)["calls"]
    total = 0.0
    for call in calls:
        usd, _ = metrics.costs(call, pricing)
        if usd is None:
            return None
        total += usd
    return round(total, 6) if calls else None


def priced_turn(path: Path | None, since: str, pricing_file: Path | None = None) -> float | None:
    """Estimate a time range in an isolated log, as used by the ephemeral fork question reader.
    Timestamps need not distinguish adjacent turns of a shared log. Use TurnLog for live dispatch."""
    if path is None:
        return None
    try:
        here = Path(__file__).resolve().parent
        if str(here) not in sys.path:
            sys.path.insert(0, str(here))
        import codex_rollout
        raw_entries = []
        with open(path, errors="replace") as f:
            for line in f:
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                if isinstance(entry, dict):
                    raw_entries.append(entry)
        if codex_rollout.looks_like_rollout(raw_entries):
            filtered = [e for e in raw_entries if str(e.get("timestamp") or "") >= since
                        or e.get("type") in ("session_meta", "turn_context")]
            view = codex_rollout.claude_view(filtered)
        elif agy_transcript is not None and agy_transcript.looks_like_agy(raw_entries):
            filtered = [e for e in raw_entries if str(e.get("created_at") or "") >= since]
            view = agy_transcript.claude_view(filtered)
        else:
            return None
        return _price(view, pricing_file)
    except Exception:
        return None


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
    next sync does), and at the turn's end `sync.py hook` (finished turns to Langfuse, where that is set up). Both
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
    if effort not in EFFORTS:
        raise Problem(f"{effort!r} is not an effort ({', '.join(EFFORTS)})")
    if not prompt.strip():
        raise Problem("a turn needs a text")
    before = resume_binding(session, cwd)
    if require_thread and not (before or {}).get("thread"):
        raise Problem(f"the parent session {session} has no bound thread to resume")
    if before and before.get("client") != "codex":
        raise Problem(f"session {session} is bound to {before.get('client')}: a session keeps its client")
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
             "started": now()}
    attempt.with_suffix(".given.json").write_text(json.dumps(given, indent=1) + "\n")
    env, parent = child_env(session)
    argv, observe = observed_launch(env, turn, n, given, sandbox, command)
    stack = ExitStack()
    try:
        observer = None
        if os.environ.get("FEATURE_LOOP_TURN_RECEIPTS") == "1":
            try:
                from loop_review import turn_capture
                observer = turn_capture.Observer(stack, turn, n, before or {}, argv, model, effort, Path(__file__))
            except Exception:
                # An optional observation must never change dispatch, retry or result handling.
                print("agent_client.py: turn receipt unavailable, proceeding without observation", file=sys.stderr)
        return _dispatch_codex(turn, n, before, argv, model, effort, observer, env, parent, observe)
    finally:
        try:
            stack.close()
        except OSError:
            print("agent_client.py: could not flush turn receipt", file=sys.stderr)


def event_observer(env, turn, n, given, argv):
    """Shared opt-in observation. Client dispatch and outcome handling stay independent."""
    recording = None
    try:
        if env.get("ITL_EVENT_CLI") and env.get("ITL_EVENT_INVOCATION"):
            here = str(Path(__file__).resolve().parent)
            if here not in sys.path:
                sys.path.insert(0, here)
            from client_events import Recording
            if turn.client == "agy":
                if argv[1] != "-p":
                    raise ValueError("expected agy prompt argument")
                prompt = argv[2]
            else:
                prompt = argv[-1]
            if hashlib.sha256(prompt.encode()).hexdigest() != given["prompt"]["sha256"]:
                raise ValueError("selected prompt differs from the argument supplied to the client")
            recording = Recording(env, turn.cwd, turn.session, n, given)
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
                getattr(recording, method)(*args)
            except Exception:
                recording = None
                print("agent_client.py: ITL observation interrupted, continuing client", file=sys.stderr)

    return observe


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
    return argv, observe


def _dispatch_codex(turn, n, before, argv, model, effort, observer, env, parent, observe):
    session, cwd, attempt = turn.session, turn.cwd, turn.attempt
    last = attempt.with_suffix(".last.md")
    committed: list[str] = []  # the commands of this turn that made a commit without sync.py
    compactions = Compactions((before or {}).get("thread"))
    tokens: dict | None = None  # the thread's totals, once the turn has ended
    try:
        child = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                 stderr=open(attempt.with_suffix(".stderr"), "w"), text=True)
    except OSError as e:
        observe("failed")
        raise Problem(f"could not start {argv[0]}: {e.strerror}")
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
    got_over = False  # whether the turn completed after an `error` event: an error it went on from
    with open(attempt, "w") as raw:
        for line in child.stdout:
            raw.write(line)
            raw.flush()
            try:
                event = json.loads(line)
            except ValueError:
                event = None
            if observer:
                try:
                    observer.see(line, event)
                except Exception:
                    # Keep the signed start incomplete. A partial stream cannot attest to a reply.
                    observer = None
                    print("agent_client.py: turn observation interrupted, continuing client", file=sys.stderr)
            if not isinstance(event, dict):
                continue
            kind = event.get("type")
            if kind == "thread.started":
                turn.thread = event.get("thread_id")
                if before and before.get("thread") != turn.thread:
                    mismatch = (f"the client resumed thread {turn.thread}, and session {session} is bound to "
                                f"{before.get('thread')}: the turn was ended and the binding left as it was")
                    child.terminate()
                    break
                bind(session, cwd, client="codex", thread=turn.thread, folder=str(cwd), workspace=str(root_of(cwd)),
                     model=model, effort=effort, attempts=n, attempt=str(attempt),
                     **({"started": now()} if not before else {}), **({"parent": parent} if parent else {}))
                if turn.thread:
                    observe("binding", turn.thread)
                emit({"type": "system", "subtype": "init", "session_id": session, "client": "codex",
                      "thread_id": turn.thread, "model": model, "cwd": str(cwd)})
                continue
            if kind in ("item.started", "item.completed"):
                item = event.get("item") or {}
                observe("item", kind, item)
                turn.items += kind == "item.completed"
                if kind == "item.completed" and item.get("type") == "agent_message" and (item.get("text") or "").strip():
                    turn.last_text = item["text"]
                if (kind == "item.completed" and item.get("type") == "command_execution" and item.get("exit_code") == 0
                        and PLAIN_COMMIT.search(item.get("command") or "")):
                    committed.append(item["command"])
            elif kind == "turn.completed":
                own, tokens = turn_tokens(event.get("usage") or {}, (before or {}).get("tokens"))
                turn.usage = usage_of(own)
                turn.ended = True
                got_over = bool(turn.error)  # an `error` event the turn went on from (a retry) and then completed
            elif kind in ("turn.failed", "error"):
                got_over = False
                err = event.get("error") if isinstance(event.get("error"), dict) else event
                turn.error = str(err.get("message") or err)[:2000]
                turn.ended = turn.ended or kind == "turn.failed"
            compactions.thread = compactions.thread or turn.thread
            for out in compactions.new(session) + translate(event, session):
                emit(out)
    code = child.wait()
    for out in compactions.new(session):
        emit(out)
    if before or turn.thread:
        bind(session, cwd, attempts=n, attempt=str(attempt), last={"ended": now(), "exit": code, "result": turn.ended and not turn.error},
             **({"tokens": tokens} if tokens else {}))
    if turn.thread and not mismatch and not cancelled:
        after_turn(cwd, turn.thread, model, committed, attempt.with_suffix(".hooks.log"))
    try:
        final = last.read_text().strip()
    except OSError:
        final = ""
    final = final or (turn.last_text or "").strip()

    def deliver(result):
        emit(result)
        if observer:
            observer.close(code, result)
        observe("finished", code, result["subtype"])

    if mismatch:
        deliver(turn.result("error_mismatched_thread", mismatch, model))
        print(f"agent_client.py: {mismatch}", file=sys.stderr)
        return 1
    if cancelled:
        deliver(turn.result("error_cancelled", final or "the turn was cancelled before it ended", model))
        return 128 + cancelled[0]
    if turn.error:
        # A login that has run out is a result of its own kind: the loop stops for a person to sign in (SIGN_IN_WORDS).
        # Not for an error the turn got over: "401 Unauthorized; retrying 1/5", then the closing message and
        # `turn.completed`, is a turn that had a login.
        deliver(turn.result(SIGN_IN_SUBTYPE if sign_in_words(turn.error) and not got_over else "error_during_execution", turn.error, model))
        print(f"agent_client.py: the turn failed: {turn.error} (attempt: {attempt})", file=sys.stderr)
        return code or 1
    if not turn.ended:
        try:
            # A client that is not logged in starts no turn, and says why on its standard error alone: among its last
            # lines, and with no message of the agent in the attempt. A turn that worked for an hour and was then
            # killed has a log that a tool's or an MCP server's own "401 Unauthorized" may be anywhere in.
            ending = [line for line in attempt.with_suffix(".stderr").read_text(errors="replace")[-4000:].splitlines() if line.strip()]
            said = None if turn.last_text else sign_in_words("\n".join(ending[-8:]))
        except OSError:
            said = None
        if said:
            deliver(turn.result(SIGN_IN_SUBTYPE, said, model))
            print(f"agent_client.py: the client is not signed in: {said} (attempt: {attempt})", file=sys.stderr)
            return code or 1
        why = f"the client exited with status {code} and no result: its events and stderr are in {attempt.parent}"
        deliver(turn.result("error_no_result", why, model))
        print(f"agent_client.py: {why}", file=sys.stderr)
        return code or 1
    deliver(turn.result("success", final, model))
    return 0


# -- compaction and forking, through the app server

class AppServer:
    """One connection to Codex's app server, for what `exec` has no command for: compacting a thread now, and forking
    one without sending it a text. Every line the server writes is kept in RAW as it came, and its standard error
    beside it. TIMEOUT is for the whole dialogue. The requests keep the ids 1 (the connection), 2 (the thread: resumed
    or forked) and 3 (the compaction), and an error answered to one of them ends the wait for whatever was read for."""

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
        """Compact THREAD, which this connection has resumed or forked, and wait for the end. What went wrong, or None."""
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


def cmd_compact(session: str, cwd: Path, timeout: float) -> int:
    bound = resume_binding(session, cwd)
    if not bound or bound.get("client") != "codex":
        raise Problem(f"session {session} has no Codex thread here to compact")
    thread = bound["thread"]
    turn = Turn(session, cwd, attempt_path(session, cwd, int(bound.get("attempts") or 0)).with_suffix(".compact.jsonl"),
                resumed=thread, compact=True)
    turn.thread = thread
    server = AppServer(cwd, turn.attempt, timeout)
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
    emit({"type": "system", "subtype": "init", "session_id": session, "client": "codex", "thread_id": thread})
    if problem:
        emit(turn.result("error_during_execution", problem))
        print(f"agent_client.py: {problem} (see {turn.attempt})", file=sys.stderr)
        return 1
    bind(session, cwd, compacted=now())
    emit({"type": "system", "subtype": "compact_boundary", "session_id": session, "compact_metadata": {"trigger": "manual"}})
    emit(turn.result("success", "compacted"))
    return 0


FORK_NOT_COMPACTED = 3  # `fork --compact`: the fork stands, bound, and its compaction did not end well


def log_state(thread: str) -> tuple[int, int, int] | None:
    """The log of a thread as it stands, without a byte of it read: its size, its time and which file it is. None when
    there is none."""
    path = rollout_of(thread)
    try:
        found = path.stat() if path else None
    except OSError:
        found = None
    return (found.st_size, found.st_mtime_ns, found.st_ino) if found else None


def refers_to_history(path: Path | None) -> bool:
    """Whether a forked thread's log holds its history by reference: its first line, the thread's own description,
    names a `history_base` (the thread it was forked from and how far into that thread's log its history goes), as
    CLI 0.174 writes a fork (probed 2026-12-06 on made-up threads: the fork's log held lines of its own and no line
    of the thread it was forked from). A log without one may hold a copy of that thread's calls."""
    if path is None:
        return False
    try:
        with open(path, errors="replace") as f:
            first = json.loads(f.readline())
    except (OSError, ValueError):
        return False
    return isinstance(first, dict) and first.get("type") == "session_meta" and bool((first.get("payload") or {}).get("history_base"))


def cmd_fork(session: str, of: str, of_cwd: Path, cwd: Path, compact: bool, timeout: float, model: str | None = None,
             effort: str | None = None) -> int:
    """Start SESSION, in CWD, as a copy of the session OF, whose binding is in OF_CWD, and with COMPACT compact the
    copy before anything is sent to it. `codex exec fork` always sends a text, so the copy is made by the app server's
    `thread/fork`, which sends none, and compacted in the same connection. OF's thread is forked by its id and its
    binding is only read: nothing of the session a family's cases start from is written by a case (the user,
    2026-12-06). A fork that succeeded is bound and stays bound when its compaction fails or is cut off: the copy is
    there, and the run's own record says what it is still owed (single_run.py, forkOwes).

    MODEL and EFFORT are the run's: the request carries them, with the settings every turn is given (CODEX_CONFIG), so
    that the copy and its compaction run as the run's turns will. Without them the app server makes the copy under the
    machine's defaults, whatever OF's thread ran on (probed 2026-12-06, CLI 0.174: a thread kept on Astra at xhigh came
    back from a plain fork on the config's default model with no effort and no instructions).

    The log of OF's thread is looked at before and after, by its size, time and file alone: a fork is not known to
    write it, and a thread kept by an older client might be converted by one. The result says which
    (`fork.parentLog`), and a log that changed is said in plain words. It fails nothing: the copy stands."""
    if of == session:
        raise Problem(f"session {session} cannot start as a fork of itself")
    source = binding(of, of_cwd)
    if not source:
        raise Problem(f"session {of} has no Codex thread in {of_cwd} to fork ({state_dir(of_cwd) / (of + '.json')} is not there, or "
                      f"names no thread)")
    if source.get("client") != "codex":
        raise Problem(f"session {of} is bound to {source.get('client')}: a fork is made on the parent's own client")
    if binding(session, cwd):
        raise Problem(f"session {session} has a thread already ({binding(session, cwd)['thread']}): a fork starts a session that "
                      f"has none, and one that exists is continued")
    if effort is not None and effort not in EFFORTS:
        raise Problem(f"{effort!r} is not an effort ({', '.join(EFFORTS)})")
    model = resolve("codex", model) if model else None
    parent = source["thread"]
    asked = {"threadId": parent, "cwd": str(cwd), "excludeTurns": True, **({"model": model} if model else {}),
             **({"config": settings_object((effort_setting(effort), *CODEX_CONFIG))} if effort else {})}
    attempt = attempt_path(session, cwd, 0).with_suffix(".fork.jsonl")
    began = time.monotonic()
    parent_log = log_state(parent)
    server = AppServer(cwd, attempt, timeout)
    problem = failed = thread = compact_log = None
    try:
        try:
            problem = server.connect()
            m = None if problem else server.ask("thread/fork", asked)
        except OSError as e:
            problem, m = f"the app server was gone before it answered ({e.strerror or e})", None
        if not problem:
            answered = ((m or {}).get("result") or {}).get("thread") or {}
            if not m or "error" in m:
                problem = f"thread {parent} could not be forked ({(m or {}).get('error') or 'no answer'})"
            elif not answered.get("id"):
                problem = f"the app server's answer to the fork of thread {parent} names no new thread"
            elif answered["id"] == parent:
                problem = (f"the app server answered the fork of thread {parent} with that same thread: nothing was copied, and a "
                           f"turn of session {session} would be written into session {of}")
            elif answered.get("forkedFromId") and answered["forkedFromId"] != parent:
                problem = (f"the app server forked thread {answered['forkedFromId']}, and session {of} is bound to {parent}: the "
                           f"new thread {answered['id']} is not a copy of it")
        if problem:
            failed = "fork"
        else:
            thread = answered["id"]
            bind(session, cwd, client="codex", thread=thread, folder=str(cwd), workspace=str(root_of(cwd)), attempts=0,
                 started=now(), forkOf={"session": of, "thread": parent, "folder": str(of_cwd), "at": now()},
                 **({"model": model} if model else {}), **({"effort": effort} if effort else {}))
            if compact:
                compact_log = TurnLog("codex", thread, compact=True)
                try:
                    problem = server.compact(thread)
                except OSError as e:
                    # The fork stands and is bound: a server that went away between its answer and the compaction (a
                    # broken pipe at the next request) is a compaction that did not end well, not a fork that failed.
                    problem = f"the app server was gone before the compaction was asked or ended ({e.strerror or e})"
                failed = "compaction" if problem else None
    finally:
        server.close()
    # Whether the fork wrote the log of the thread it copied: nothing here asks it to, and nothing is failed for it.
    after = log_state(parent)
    parent_state = "not found" if parent_log is None and after is None else "unchanged" if after == parent_log else "changed"
    wrote = (f"the fork wrote to the log of the session it copied (session {of}, thread {parent}): its size, its time or the "
             f"file itself is not what it was before the fork") if parent_state == "changed" else None
    # Only count calls appended after the fork was bound. Keep the existing guard
    # against forks that might copy parent calls into their log during compaction.
    cost, basis = None, "no model was called: the copy was not compacted"
    if compact_log and not failed:
        log = rollout_of(thread)
        if log is None:
            basis = "unknown: the copy has no log to count its compaction's calls from"
        elif not refers_to_history(log):
            basis = ("unknown: the copy's log names no history_base, so it may hold the calls of the thread it was forked from, "
                     "and they are not this compaction's")
        else:
            cost, _ = compact_log.measure(thread)
            basis = ("the calls in the copy's log since its compaction was asked: the log refers to the history it was forked "
                     "from (history_base) and holds none of that thread's calls" if cost is not None
                     else "unknown: the copy's log holds no call since its compaction was asked that could be priced")
    elif compact_log:
        basis = "unknown: the compaction did not end well"

    def result(subtype: str, text: str) -> dict:
        return {"type": "result", "subtype": subtype, "is_error": subtype != "success", "result": text + (f"; {wrote}" if wrote else ""),
                "session_id": session, "num_turns": 0, "duration_ms": int((time.monotonic() - began) * 1000),
                "total_cost_usd": cost, "turn_cost_usd": cost, "usage": None, "client": "codex", "thread_id": thread,
                "attempt": str(attempt), **({"model": model} if model else {}),
                "fork": {"of": of, "ofThread": parent, "thread": thread, "compacted": bool(compact and not failed) if thread else None,
                         "failed": failed, "parentLog": parent_state, "cost": basis,
                         **({"asked": {k: asked[k] for k in ("model", "config") if k in asked}} if thread else {})}}

    emit({"type": "system", "subtype": "init", "session_id": session, "client": "codex", "thread_id": thread, "fork_of": of})
    if wrote:
        print(f"agent_client.py: {wrote}", file=sys.stderr)
    if failed == "fork":
        emit(result("error_during_execution", problem))
        print(f"agent_client.py: the fork of session {of} failed: {problem} (see {attempt})", file=sys.stderr)
        return 1
    if failed:
        problem = f"the fork stands (thread {thread}), and its compaction did not end well: {problem}"
        emit(result("error_during_execution", problem))
        print(f"agent_client.py: {problem} (see {attempt})", file=sys.stderr)
        return FORK_NOT_COMPACTED
    if not compact:
        emit(result("success", "forked"))
        return 0
    bind(session, cwd, compacted=now())
    emit({"type": "system", "subtype": "compact_boundary", "session_id": session, "compact_metadata": {"trigger": "manual"}})
    emit(result("success", "forked and compacted"))
    return 0


# -- whether the client is given this checkout's instructions

def instructions(cwd: Path) -> dict:
    root = root_of(cwd)
    source = root / INSTRUCTIONS
    out = {"client": "codex", "root": str(root), "sources": [], "problems": [],
           "environment": {"removed": [*PARENT_MARKERS, *RUN_NAMES, *(f"{p}*" for p in RUN_PREFIXES)],
                           "TMPDIR": str(tmp_of("SESSION"))}}
    if not source.is_file():
        out["problems"].append(f"{source} is not there")
        return out
    text = source.read_bytes()
    out["sources"].append({"path": str(source), "bytes": len(text), "sha256": hashlib.sha256(text).hexdigest()})
    for name in NOTES:  # what the instructions send a session to read: the same file for both clients
        if (root / name).is_file():
            data = (root / name).read_bytes()
            out["sources"].append({"path": str(root / name), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
            if name not in text.decode(errors="replace"):
                out["problems"].append(f"{name} is there and {INSTRUCTIONS} does not name it: no session is sent to read it")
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
    rendered = r.stdout
    try:  # the text as the model would see it, whatever the JSON escaping
        rendered = "\n".join(_strings(json.loads(r.stdout)))
    except ValueError:
        pass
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


def skills(root: Path, rendered: str, problems: list[str], sources: list[dict]) -> dict:
    """The checkout's skills as Codex finds them: each `.claude/skills/NAME` is the one source, reached through a
    relative link at `.agents/skills/NAME`, and a skill only the user may start (`disable-model-invocation: true`)
    has the same word for Codex beside it (`agents/openai.yaml`, `allow_implicit_invocation: false`), so a work
    turn cannot pick up publishing or review authority by choosing the skill itself. Where the client's prompt
    lists skills, each is checked against it."""
    out = {}
    listing = "/SKILL.md" in rendered
    folder = root / ".claude" / "skills"
    for skill in sorted(folder.iterdir()) if folder.is_dir() else []:
        body = skill / "SKILL.md"
        if not body.is_file():
            continue
        data = body.read_bytes()
        sources.append({"path": str(body), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
        head = data.decode(errors="replace").split("\n---", 1)[0]
        user_only = re.search(r"^disable-model-invocation:\s*true\s*$", head, re.M) is not None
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
    if agy_client is not None:
        return agy_client.agy_effort(model, effort)
    order = ("low", "medium", "high", "xhigh", "max")
    cap = AGY_MAX_EFFORT.get(model)
    return cap if cap and effort in order and order.index(effort) > order.index(cap) else effort


def agy_turn_tokens(reported: dict, before: dict | None) -> tuple[dict, dict]:
    return _need_agy_client().agy_turn_tokens(reported, before)


def agy_usage_of(u: dict) -> dict:
    return _need_agy_client().agy_usage_of(u)


def agy_model_args(model: str, effort: str) -> list[str]:
    return _need_agy_client().agy_model_args(model, effort)


def agy_model_slug(model: str | None, effort: str | None) -> str | None:
    return _need_agy_client().agy_model_slug(model, effort)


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


def cmd_compact_agy(session: str, cwd: Path, timeout: float) -> int:
    return _need_agy_client().cmd_compact_agy(sys.modules[__name__], session, cwd, timeout)


def cmd_fork_agy(session: str, of: str, of_cwd: Path, cwd: Path, compact: bool, timeout: float, model: str | None = None, effort: str | None = None) -> int:
    return _need_agy_client().cmd_fork_agy(sys.modules[__name__], session, of, of_cwd, cwd, compact, timeout, model, effort)


def _strings(value) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for v in value.values() for s in _strings(v)]
    if isinstance(value, list):
        return [s for v in value for s in _strings(v)]
    return []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)

    def common(p, session=True, client=True):
        if client:
            p.add_argument("--client", choices=CLIENTS, required=True)
        if session:
            p.add_argument("--session", required=True)
        p.add_argument("--cwd", default=".")

    r = sub.add_parser("run")
    common(r)
    r.add_argument("--model", required=True)
    r.add_argument("--effort", required=True)
    r.add_argument("--sandbox", default=os.environ.get("AGENT_CLIENT_SANDBOX") or "auto",
                   help="auto (the default: Codex workspace-write with auto_review; agy unconstrained with deny rules and PreToolUse guard), or a "
                        "sandbox named outright: read-only, workspace-write, danger-full-access")
    r.add_argument("--require-thread", action="store_true", help="refuse to start a new thread or conversation on this turn")
    r.add_argument("--no-subagents", action="store_true", help="disable native Codex agent spawning for this turn")
    r.add_argument("--compact-at", help="the tokens at which the thread compacts itself (600k), over the machine's own setting")
    r.add_argument("prompt", help="the turn's text; - reads it from stdin")
    c = sub.add_parser("compact")
    common(c)
    c.add_argument("--timeout", type=float, default=900)
    f = sub.add_parser("fork", help="start a session as a copy of another, on that session's own client")
    common(f)
    f.add_argument("--of", required=True, help="the session to copy")
    f.add_argument("--of-cwd", required=True, help="the folder whose record binds that session to its thread")
    f.add_argument("--model", help="the run's model: the copy is made with it, not with the machine's default")
    f.add_argument("--effort", help="the run's effort, given with the settings every turn is given")
    f.add_argument("--compact", action="store_true", help="compact the copy before anything is sent to it")
    f.add_argument("--timeout", type=float, default=900)
    common(sub.add_parser("exists"))
    common(sub.add_parser("binding"), client=False)
    common(sub.add_parser("thread"), client=False)
    common(sub.add_parser("instructions"), session=False)
    v = sub.add_parser("resolve")
    v.add_argument("--client", choices=CLIENTS, required=True)
    v.add_argument("model")
    p = sub.add_parser("plan")
    p.add_argument("--client", choices=CLIENTS, required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--effort", required=True)
    g = sub.add_parser("sign-in", help="exit 0, with the client's words, when a turn's stream ended for want of a login")
    g.add_argument("stream", type=Path)
    a = ap.parse_args(argv)
    try:
        if a.command == "sign-in":  # the loops ask after each turn, of either client: the stream is in one format
            said = turn_sign_in(a.stream)
            if said:
                print(said)
            return 0 if said else 1
        if a.command == "resolve":
            print(resolve(a.client, a.model))
            return 0
        if a.command == "plan":
            print(json.dumps(plan(a.client, a.model, a.effort)))
            return 0
        cwd = Path(a.cwd).resolve()
        if a.command == "thread":  # the Codex thread or agy conversation a loop's session is bound to, for the loop's record
            bound = binding(a.session, cwd) or {}
            if not bound.get("thread"):
                return 1
            print(bound["thread"])
            return 0
        if a.command == "binding":
            print(json.dumps(binding(a.session, cwd), indent=1))
            return 0
        if a.command == "instructions":
            out = instructions_agy(cwd) if a.client == "agy" else instructions(cwd)
            print(json.dumps(out, indent=1))
            return 1 if out["problems"] else 0
        if not SESSION.fullmatch(a.session):
            raise Problem(f"not a session id: {a.session}")
        if a.client not in ("codex", "agy"):
            raise Problem("Claude Code's turns are started by the loops themselves, as they always were: this runs Codex's and agy's")
        if a.command == "exists":
            bound = binding(a.session, cwd)
            return 0 if bound and bound.get("client") == a.client else 1
        if a.command == "compact":
            if os.environ.get("ITL_EVENT_LOOP_MARKER"):
                try:
                    sys.path.insert(0, str(Path(__file__).resolve().parent))
                    import loop_events
                    loop_events.manual(cwd, a.session, a.client)
                except Exception:
                    print("ITL compact launch unavailable, continuing client", file=sys.stderr)
                finally:
                    for key in list(os.environ):
                        if key.startswith("ITL_EVENT_"):
                            del os.environ[key]
            return cmd_compact_agy(a.session, cwd, a.timeout) if a.client == "agy" else cmd_compact(a.session, cwd, a.timeout)
        if a.command == "fork":
            if not SESSION.fullmatch(a.of):
                raise Problem(f"not a session id: {a.of}")
            fn = cmd_fork_agy if a.client == "agy" else cmd_fork
            return fn(a.session, a.of, Path(a.of_cwd).resolve(), cwd, a.compact, a.timeout, a.model, a.effort)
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


if __name__ == "__main__":
    sys.exit(main())
