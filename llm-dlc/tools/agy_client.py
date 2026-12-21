"""Antigravity CLI (agy) headless client helpers for agent_client.py:
`agy -p` stream-json execution, `agy acp` compaction and forking, sandbox settings, and instructions parity.

Imported at module top level by `agent_client.py` (wrapped in try/except ImportError so standalone copies
of `agent_client.py` used by Claude/Codex tests keep working). Receives `ac` (`agent_client` module)
explicitly so imports stay strictly one-way (`agent_client -> agy_client -> agy_transcript`).

Standard library only.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import select
import signal
import subprocess
import sys
import time
from pathlib import Path

AGY_INSTRUCTIONS = "GEMINI.md"
AGY_DOC_BUDGET = 24_000  # Antigravity's per-file rule cap (24,000 bytes, truncated on line boundaries)
AGY_TOKEN_KEYS = ("input_tokens", "cache_read_tokens", "output_tokens", "thinking_tokens")
AGY_EFFORT_SUFFIX = re.compile(r"^(?P<base>.+)-(?P<effort>low|medium|high|xhigh|max)$")
AGY_WORKER_AGENT = "in-the-loop-worker"
_DENIAL_PAT = re.compile(
    r"auto-denied|headless mode cannot prompt|permission check failed|permission denied|denied by pre-tool hook",
    re.I,
)
_AGY_EFFORT_ORDER = ("low", "medium", "high", "xhigh", "max")
# Highest reasoning effort each model exposes in `agy models` (verified on CLI 1.5.25).
AGY_MAX_EFFORT = {
    "gemini-4-carbon": "high",
    "gemini-4-neon": "xhigh",
    "gemini-4-hydrogen": "xhigh",
    "claude-opus-5-5": "high",
    "claude-sonnet-5-5": "high",
}


def agy_effort(model: str, effort: str) -> str:
    """Clamp EFFORT to the highest level MODEL supports in `agy models` (e.g. max/xhigh -> high on Carbon)."""
    m = AGY_EFFORT_SUFFIX.match(model)
    base = m.group("base") if m else model
    cap = AGY_MAX_EFFORT.get(base)
    if cap and effort in _AGY_EFFORT_ORDER and _AGY_EFFORT_ORDER.index(effort) > _AGY_EFFORT_ORDER.index(cap):
        return cap
    return effort


def agy_turn_tokens(reported: dict, before: dict | None) -> tuple[dict, dict]:
    """(this turn's tokens, the conversation's running totals) from agy's `result.usage`, which is cumulative
    across turns (verified against agy 1.5.25). Falls back to reported if a counter fell."""
    total = {k: int(reported.get(k) or 0) for k in AGY_TOKEN_KEYS}
    rise = {k: total[k] - int((before or {}).get(k) or 0) for k in AGY_TOKEN_KEYS}
    return (rise if all(v >= 0 for v in rise.values()) else total), total


def agy_usage_of(u: dict) -> dict:
    """Antigravity token counts under the keys the loops read from Claude Code. Unlike Codex, agy's
    `input_tokens` already excludes `cache_read_tokens`."""
    return {
        "input_tokens": int(u.get("input_tokens") or 0),
        "cache_read_input_tokens": int(u.get("cache_read_tokens") or 0),
        "cache_creation_input_tokens": int(u.get("cache_write_tokens") or 0),
        "output_tokens": int(u.get("output_tokens") or 0),
        "reasoning_output_tokens": int(u.get("thinking_tokens") or 0),
    }


def agy_model_args(model: str, effort: str) -> list[str]:
    """Build `--model` and `--effort` flags for `agy -p` without conflicting suffixes."""
    m = AGY_EFFORT_SUFFIX.match(model)
    if m:
        return ["--model", m.group("base"), "--effort", effort]
    return ["--model", model, "--effort", effort]


def agy_model_slug(model: str | None, effort: str | None) -> str | None:
    """Combined modelId for `agy acp`'s `session/set_model` (e.g. `gemini-4-neon-high`)."""
    if not model:
        return None
    if AGY_EFFORT_SUFFIX.match(model) or not effort:
        return model
    return f"{model}-{effort}"


def _jj_backing_dirs(root: Path) -> list[Path]:
    """For a sibling jj workspace, return the shared backing `.jj/repo` and colocated `.git` paths so sandboxed
    `jj` and `sync.py commit` can write to the shared repository store."""
    repo_ptr = root / ".jj" / "repo"
    out: list[Path] = []
    if repo_ptr.is_file():
        try:
            target = (repo_ptr.parent / repo_ptr.read_text().strip()).resolve()
            if target.is_dir():
                out.append(target)
                main_git = target.parents[1] / ".git"
                if main_git.is_dir():
                    out.append(main_git)
        except OSError:
            pass
    return out


def guard_problem(root: Path) -> str | None:
    """Check the pre-tool command this workspace declares before granting a guarded turn."""
    import shutil
    config = root / ".agents/hooks.json"
    try:
        rules = json.loads(config.read_bytes())["llm-dlc-guard"]["PreToolUse"]
        tools = set()
        expected = 'python3 "$(jj workspace root 2>/dev/null || git rev-parse --show-toplevel 2>/dev/null || pwd)/llm-dlc/tools/agy_guard.py"'
        for rule in rules:
            if any(h.get("command") == expected and h.get("type") == "command" for h in rule["hooks"]):
                tools.update(rule["matcher"].split("|"))
        if not {"read_file", "view_file", "run_command"} <= tools or not (root / "llm-dlc/tools/agy_guard.py").is_file():
            return "agy pre-tool guard path or guarded tool declaration is unavailable"
        if not shutil.which("python3"):
            return "agy pre-tool guard interpreter python3 is unavailable"
    except (OSError, ValueError, KeyError, TypeError):
        return "agy pre-tool guard configuration is unavailable"
    return None


def agy_unconstrained(sandbox: str) -> bool:
    """Whether an agy run uses unconstrained mode (`--dangerously-skip-permissions`, no terminal sandbox).
    Default `auto` matches Claude Code's unsandboxed `--permission-mode auto` on this VM while keeping
    `permissions.deny`, `.agents/hooks.json` (`agy_guard.py`), and tool-side `person_at_terminal()` active.
    Explicit `workspace-write` and `read-only` stay sandboxed."""
    return sandbox in ("auto", "danger-full-access")


def agy_settings(cwd: Path, session: str | None, sandbox: str, *, root_of, trace_state: Path, tmp_of,
                 extra_write_dirs: list[Path] | tuple[Path, ...] = ()) -> dict:
    """Session-only `--settings` JSON for `agy -p`: defaults (`auto` / `danger-full-access`) run unconstrained
    like Claude Code on this VM while keeping credential and person-only deny rules + PreToolUse guard active;
    explicit `workspace-write` and `read-only` stay sandboxed."""
    root = root_of(cwd)
    if (root / AGY_INSTRUCTIONS).exists() or (root / ".agents/hooks.json").exists():
        if problem := guard_problem(root):
            raise ValueError(problem)
    home = Path.home()
    allow: list[str] = []
    for tool_dir in (home / "tools", home / ".cargo", home / ".rustup", home / ".sdkman"):
        if tool_dir.exists():
            allow.append(f"read_file({tool_dir})")
    if sandbox != "read-only":
        write_dirs = [home / ".config" / "jj", trace_state, Path("/srv/in-the-loop"), *_jj_backing_dirs(root),
                      *extra_write_dirs]
        if session:
            write_dirs.append(tmp_of(session))
        for d in dict.fromkeys(write_dirs):
            allow.append(f"write_file({d})")
        # Let sync.py (commit/check/sync/allow propose) and jobs/pipeline.py (submit/status/wait) run outside the
        # terminal sandbox so sync.py sees the host's full Redactor() literals (redact.txt, ~/.gitconfig) and stays
        # cache-compatible with Claude Code / Codex, without mounting any secret files inside the agent's sandbox.
        # Antigravity CLI uses `command(...)` permission rules (deprecated `unsandboxed(...)` rules are ignored).
        for cmd in (
            "python3 llm-dlc/tools/sync.py commit",
            "python3 llm-dlc/tools/sync.py check",
            "python3 llm-dlc/tools/sync.py sync",
            "python3 llm-dlc/tools/sync.py allow propose",
            "python3 jobs/pipeline.py submit",
            "python3 jobs/pipeline.py status",
            "python3 jobs/pipeline.py wait",
        ):
            allow.append(f"command({cmd})")
    deny = [
        f"read_file({trace_state / ('finding-' + 'values.json')})",
        f"write_file({root / 'llm-dlc' / 'allowlist.json'})",
        f"write_file({root / 'llm-dlc' / 'reviewed-findings.json'})",
        f"read_file({home}/.config/in-the-loop/r2-originals-*)",
        f"read_file({home / '.config' / 'in-the-loop' / 'delegation-key'})",
        f"read_file({home / '.config' / 'llm-traces' / '*'})",
        f"read_file({home / '.gemini' / 'antigravity-cli' / 'antigravity-oauth-token'})",
        f"read_file({home / '.claude.json'})",
        "command(python3 llm-dlc/tools/sync.py allow approve)",
        "command(python3 llm-dlc/tools/sync.py allow add)",
        "command(python3 llm-dlc/tools/sync.py allow vouch)",
        "command(python3 llm-dlc/tools/sync.py review accept)",
        "command(python3 llm-dlc/tools/sync.py delegate on)",
    ]
    unconstrained = agy_unconstrained(sandbox)
    return {
        "enableTerminalSandbox": not unconstrained,
        "toolPermission": "always-proceed" if unconstrained else "proceed-in-sandbox",
        "permissions": {"allow": allow, "deny": deny},
    }


def agy_argv(model: str, effort: str, conv_id: str | None, cwd: Path, session: str | None, sandbox: str,
             prompt: str, *, root_of, trace_state: Path, tmp_of,
             extra_write_dirs: list[Path] | tuple[Path, ...] = ()) -> list[str]:
    unconstrained = agy_unconstrained(sandbox)
    mode = "plan" if sandbox == "read-only" else ("accept-edits" if unconstrained else "auto")
    root = root_of(cwd)
    argv = [
        os.environ.get("AGENT_CLIENT_AGY") or "agy",
        "-p", prompt,
        *agy_model_args(model, agy_effort(model, effort)),
        "--output-format", "stream-json",
        "--mode", mode,
    ]
    if (root / ".agents" / "agents" / f"{AGY_WORKER_AGENT}.md").is_file():
        argv += ["--agent", AGY_WORKER_AGENT]
    if unconstrained:
        argv.append("--dangerously-skip-permissions")
    else:
        argv.append("--sandbox")
    settings = agy_settings(cwd, session, sandbox, root_of=root_of, trace_state=trace_state, tmp_of=tmp_of,
                            extra_write_dirs=extra_write_dirs)
    argv += ["--settings", json.dumps(settings, separators=(",", ":"))]
    if conv_id:
        argv += ["--conversation", conv_id]
    return argv


def _agy_tool_norm(name: str, params: dict) -> tuple[str, dict]:
    inp = dict(params) if isinstance(params, dict) else {}
    if name == "run_command":
        return "Bash", {**inp, "command": inp.get("CommandLine") or inp.get("command") or ""}
    if name in ("edit_file", "replace_file_content", "multi_replace_file_content"):
        return "Edit", {**inp, "file_path": inp.get("Path") or inp.get("TargetFile") or inp.get("file_path") or ""}
    if name in ("write_file", "write_to_file"):
        return "Write", {**inp, "file_path": inp.get("Path") or inp.get("TargetFile") or inp.get("file_path") or ""}
    if name in ("read_file", "view_file"):
        return "Read", {**inp, "file_path": inp.get("Path") or inp.get("AbsolutePath") or inp.get("file_path") or ""}
    return name, inp


def after_turn_agy(ac, cwd: Path, conv_id: str, model: str, committed: list[str], log: Path) -> None:
    """Idempotent post-turn hook fallback for agy runs (commit-trace and Langfuse export)."""
    tool, transcript = ac.root_of(cwd) / "llm-dlc" / "tools" / "sync.py", ac.agy_log_of(conv_id)
    if os.environ.get("AGENT_CLIENT_HOOKS") == "off" or not tool.is_file() or transcript is None:
        return
    env, _ = ac.child_env()
    env["ANTIGRAVITY_AGENT"] = "1"
    env["ANTIGRAVITY_CONVERSATION_ID"] = conv_id
    base = {"conversationId": conv_id, "transcriptPath": str(transcript), "cwd": str(cwd), "modelName": model}
    runs = [("hook-commit", {**base, "hookEventName": "PostToolUse",
                             "toolCall": {"name": "run_command", "args": {"CommandLine": c}}})
            for c in committed[-1:]]
    runs.append(("hook", {**base, "hookEventName": "Stop"}))
    for name, payload in runs:
        try:
            r = subprocess.run([sys.executable, str(tool), name], input=json.dumps(payload), cwd=cwd, env=env,
                               capture_output=True, text=True, timeout=120)
            said = f"status {r.returncode}\n{r.stdout}{r.stderr}" if r.returncode or (r.stderr or "").strip() else ""
        except (OSError, subprocess.TimeoutExpired) as e:
            said = f"{e}\n"
        if said:
            with open(log, "a") as out:
                out.write(f"{ac.now()} sync.py {name}: {said}")


def _denial_detail(norm_name: str, norm_inp: dict, text: str) -> str:
    target = " ".join(str(norm_inp.get("command") or norm_inp.get("file_path") or "").split())[:120]
    first = next((ln.strip() for ln in text.splitlines() if _DENIAL_PAT.search(ln)), "") or text
    first = " ".join(first.split())[:300]
    return f"{norm_name} ({target}): {first}" if target else f"{norm_name}: {first}"


def _emit_client_report(ac, session: str, detail: str) -> None:
    ac.emit({"type": "assistant", "session_id": session,
             "message": {"role": "assistant", "content": [{"type": "text", "text": f"(the client reports: {detail})"}]}})


def _handle_step_update(ac, su: dict, session: str, turn, text_buf: dict[int, list[str]],
                        started_tools: set[int], committed: list[str], denied: list[str]) -> None:
    idx, stype, state = su.get("step_index"), su.get("step_type"), su.get("state")
    if stype == "agent_response":
        delta = su.get("text_delta") or ""
        if delta and idx is not None:
            text_buf.setdefault(idx, []).append(delta)
        if state == "DONE":
            turn.items += 1
            assembled = "".join(text_buf.pop(idx, [])).strip() if idx is not None else delta.strip()
            if assembled:
                turn.last_text = assembled
                ac.emit({"type": "assistant", "session_id": session,
                         "message": {"role": "assistant", "content": [{"type": "text", "text": assembled}]}})
    elif stype == "tool":
        tinfo = su.get("tool_info") or {}
        norm_name, norm_inp = _agy_tool_norm(su.get("tool_name") or tinfo.get("name") or "tool", tinfo.get("parameters") or {})
        call_id = f"agy-step-{idx}"
        terminal = state in ("DONE", "ERROR", "CANCELED")
        if state == "ACTIVE" or (terminal and idx not in started_tools):
            if idx is not None:
                started_tools.add(idx)
            ac.emit({"type": "assistant", "session_id": session,
                     "message": {"role": "assistant", "content": [
                         {"type": "tool_use", "id": call_id, "name": norm_name, "input": norm_inp}]}})
        if terminal:
            turn.items += 1
            out_text, err_obj = tinfo.get("output") or "", tinfo.get("error")
            err_msg = (err_obj.get("message") if isinstance(err_obj, dict) else str(err_obj or "")).strip() if err_obj else ""
            is_err = bool(err_obj) or state != "DONE"
            if err_msg:
                out_text = f"{out_text}\n{err_msg}".strip()
            if not is_err and norm_name == "Bash" and ac.PLAIN_COMMIT.search(norm_inp.get("command") or ""):
                if "Command exited with code 0." in out_text or "Command exited with code" not in out_text:
                    committed.append(norm_inp["command"])
            ac.emit({"type": "user", "session_id": session,
                     "message": {"role": "user", "content": [
                         {"type": "tool_result", "tool_use_id": call_id, "content": out_text, "is_error": is_err}]}})
            if is_err and _DENIAL_PAT.search(out_text):
                detail = _denial_detail(norm_name, norm_inp, err_msg or out_text)
                denied.append(detail)
                _emit_client_report(ac, session, detail)
    elif stype == "checkpoint" and state == "DONE":
        u = su.get("usage") or {}
        ac.emit({"type": "system", "subtype": "compact_boundary", "session_id": session,
                 "compact_metadata": {"trigger": "auto", "reported_input_tokens": u.get("input_tokens")}})


def _bind_conv(ac, conv: str, session: str, cwd: Path, model: str, effort: str, n: int,
               attempt: Path, before: dict | None, parent: dict | None, turn) -> str | None:
    turn.thread = conv
    if before and before.get("thread") != turn.thread:
        return (f"the client resumed conversation {turn.thread}, and session {session} is bound to "
                f"{before.get('thread')}: the turn was ended and the binding left as it was")
    ac.bind(session, cwd, client="agy", thread=turn.thread, folder=str(cwd), workspace=str(ac.root_of(cwd)),
            model=model, effort=effort, attempts=n, attempt=str(attempt),
            **({"started": ac.now()} if not before else {}), **({"parent": parent} if parent else {}))
    return None


def _read_agy_stream(ac, child, attempt: Path, session: str, cwd: Path, model: str, effort: str, n: int,
                     before: dict | None, parent: dict | None, turn, observe) -> tuple[str | None, str, list[str], dict | None]:
    mismatch, final_response, tokens_total = None, "", None
    text_buf: dict[int, list[str]] = {}
    started_tools: set[int] = set()
    committed: list[str] = []
    denied: list[str] = []
    with open(attempt, "w") as raw:
        for line in child.stdout:
            raw.write(line)
            raw.flush()
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            if not isinstance(ev, dict):
                continue
            kind = ev.get("event")
            if kind == "init":
                conv = ev.get("conversation_id") or ((ev.get("init") or {}).get("conversation_id"))
                if conv:
                    mismatch = _bind_conv(ac, conv, session, cwd, model, effort, n, attempt, before, parent, turn)
                    if mismatch:
                        child.terminate()
                        break
                    if isinstance(ev.get("init"), dict) and ev["init"].get("conversation_id"):
                        observe("check_conversation", ev["init"]["conversation_id"], "init")
                    observe("binding", turn.thread)
                    ac.emit({"type": "system", "subtype": "init", "session_id": session, "client": "agy",
                             "thread_id": turn.thread, "model": model, "cwd": str(cwd)})
            elif kind == "step_update":
                step = ev.get("step_update") or {}
                # The display can synthesize a tool use for a terminal update.
                # Observe the provider step before display translation.
                observe("step", step, ev.get("conversation_id"))
                _handle_step_update(ac, step, session, turn, text_buf, started_tools, committed, denied)
            elif kind == "result":
                res = ev.get("result") or {}
                bind_result = not turn.thread and res.get("conversation_id")
                if bind_result:
                    mismatch = _bind_conv(ac, res["conversation_id"], session, cwd, model, effort, n, attempt, before, parent, turn)
                    if mismatch:
                        break
                # Check both positions before observing a late binding. An
                # envelope ID alone cannot establish the client's binding.
                if ev.get("conversation_id"):
                    observe("check_conversation", ev["conversation_id"], "result")
                if bind_result:
                    observe("binding", turn.thread, "result")
                elif res.get("conversation_id"):
                    observe("check_conversation", res["conversation_id"], "result")
                own, tokens_total = agy_turn_tokens(res.get("usage") or {}, (before or {}).get("tokens"))
                turn.usage = agy_usage_of(own)
                turn.ended = True
                final_response = (res.get("response") or "").strip()
                denied_actions = res.get("denied_actions")
                if isinstance(denied_actions, list) and denied_actions:
                    for item in denied_actions:
                        if isinstance(item, dict):
                            summary = " ".join(str(item.get("reason") or item.get("message") or item.get("action")
                                                   or item.get("tool") or json.dumps(item)).split())[:300]
                        else:
                            summary = " ".join(str(item).split())[:300]
                        if summary and not any(summary in d for d in denied):
                            denied.append(summary)
                            _emit_client_report(ac, session, summary)
                if res.get("status") != "SUCCESS" or res.get("error"):
                    turn.error = str(res.get("error") or res.get("status") or "agy turn failed")[:2000]
                elif denied and not final_response and not (turn.last_text or "").strip():
                    turn.error = f"tool permission denied: {denied[-1]}"[:2000]
    return mismatch, final_response, committed, tokens_total


def _finish_agy_turn(ac, turn, attempt: Path, model: str, final: str, mismatch: str | None,
                     cancelled: list[int], code: int, observe) -> int:
    def deliver(subtype, text):
        ac.emit(turn.result(subtype, text, model))
        observe("finished", code, subtype)

    if mismatch:
        deliver("error_mismatched_thread", mismatch)
        print(f"agent_client.py: {mismatch}", file=sys.stderr)
        return 1
    if cancelled:
        deliver("error_cancelled", final or "the turn was cancelled before it ended")
        return 128 + cancelled[0]
    if turn.error:
        subtype = ac.SIGN_IN_SUBTYPE if ac.sign_in_words(turn.error) else "error_during_execution"
        deliver(subtype, turn.error)
        print(f"agent_client.py: the turn failed: {turn.error} (attempt: {attempt})", file=sys.stderr)
        return code or 1
    if not turn.ended:
        try:
            ending = [ln for ln in attempt.with_suffix(".stderr").read_text(errors="replace")[-4000:].splitlines() if ln.strip()]
            said = None if turn.last_text else ac.sign_in_words("\n".join(ending[-8:]))
        except OSError:
            said = None
        if said:
            deliver(ac.SIGN_IN_SUBTYPE, said)
            print(f"agent_client.py: the client is not signed in: {said} (attempt: {attempt})", file=sys.stderr)
            return code or 1
        why = f"the client exited with status {code} and no result: its events and stderr are in {attempt.parent}"
        deliver("error_no_result", why)
        print(f"agent_client.py: {why}", file=sys.stderr)
        return code or 1
    deliver("success", final)
    return 0


def cmd_run_agy(ac, session: str, model: str, effort: str, cwd: Path, sandbox: str, prompt: str,
                compact_at: int | None = None, *, require_thread: bool = False) -> int:
    model = ac.resolve("agy", model)
    if effort not in ac.EFFORTS or effort in ac.CODEX_ONLY_EFFORTS:
        raise ac.Problem(f"{effort!r} is not an agy effort ({', '.join(e for e in ac.EFFORTS if e not in ac.CODEX_ONLY_EFFORTS)})")
    effort = agy_effort(model, effort)
    if not prompt.strip():
        raise ac.Problem("a turn needs a text")
    before = ac.resume_binding(session, cwd)
    if require_thread and not (before or {}).get("thread"):
        raise ac.Problem(f"the parent session {session} has no bound conversation to resume")
    if before and before.get("client") != "agy":
        raise ac.Problem(f"session {session} is bound to {before.get('client')}: a session keeps its client")
    n = int((before or {}).get("attempts") or 0) + 1
    attempt = ac.attempt_path(session, cwd, n)
    turn = ac.Turn(session, cwd, attempt, client="agy", resumed=(before or {}).get("thread"))
    env, parent = ac.child_env(session)
    if compact_at:
        env["AGY_CLI_AUTO_COMPACT_OVERRIDE"] = str(compact_at)

    def command(journal):
        extra = ac.cargo_writable_dirs()
        if journal is not None:
            extra.append(journal)
        return agy_argv(model, effort, (before or {}).get("thread"), cwd, session, sandbox, prompt,
                        root_of=ac.root_of, trace_state=ac.TRACE_STATE, tmp_of=ac.tmp_of, extra_write_dirs=extra)

    given = {"prompt": {"sha256": hashlib.sha256(prompt.encode()).hexdigest(), "chars": len(prompt)},
             "client": "agy", "model": model, "effort": effort,
             **({"compactAt": compact_at} if compact_at else {}),
             "resumed": (before or {}).get("thread"), "started": ac.now()}
    attempt.with_suffix(".given.json").write_text(json.dumps(given, indent=1) + "\n")
    argv, observe = ac.observed_launch(env, turn, n, given, sandbox, command)
    try:
        child = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                 stderr=open(attempt.with_suffix(".stderr"), "w"), text=True)
    except OSError as e:
        observe("failed")
        raise ac.Problem(f"could not start {argv[0]}: {e.strerror}")
    cancelled: list[int] = []

    def stop(signum, _frame):
        cancelled.append(signum)
        try:
            child.terminate()
        except OSError:
            pass

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    observe("supplied")
    mismatch, final_response, committed, tokens_total = _read_agy_stream(
        ac, child, attempt, session, cwd, model, effort, n, before, parent, turn, observe)
    code = child.wait()
    if turn.ended and not turn.error and not final_response and not (turn.last_text or "").strip():
        try:
            stderr_lines = attempt.with_suffix(".stderr").read_text(errors="replace")[-4000:].splitlines()
        except OSError:
            stderr_lines = []
        if denial := next((" ".join(ln.split())[:300] for ln in stderr_lines if _DENIAL_PAT.search(ln)), ""):
            _emit_client_report(ac, session, denial)
            turn.error = f"tool permission denied: {denial}"[:2000]
    if before or turn.thread:
        ac.bind(session, cwd, attempts=n, attempt=str(attempt),
                last={"ended": ac.now(), "exit": code, "result": turn.ended and not turn.error},
                **({"tokens": tokens_total} if tokens_total else {}))
    if turn.thread and not mismatch and not cancelled:
        after_turn_agy(ac, cwd, turn.thread, model, committed, attempt.with_suffix(".hooks.log"))
    return _finish_agy_turn(ac, turn, attempt, model, final_response or (turn.last_text or "").strip(),
                            mismatch, cancelled, code, observe)


class AgyAcpServer:
    """One JSON-RPC 2.0 connection to `agy acp`, for operations `agy -p` does not expose directly:
    compacting a conversation (`/compact`) and forking one without sending a prompt (`session/fork`)."""

    def __init__(self, ac, cwd: Path, raw: Path, timeout: float):
        env, _ = ac.child_env()
        try:
            self.server = subprocess.Popen(
                [os.environ.get("AGENT_CLIENT_AGY") or "agy", "acp", "--sandbox"],
                cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=open(raw.with_suffix(".stderr"), "w"),
            )
        except OSError as e:
            raise ac.Problem(f"could not start agy acp: {e.strerror}")
        self.raw = open(raw, "w")
        self.until = time.monotonic() + timeout
        self.pending = b""
        self._next_id = 0
        self.rejected_permissions: list[str] = []

    def _id(self) -> int:
        self._next_id += 1
        return self._next_id

    def send(self, message: dict) -> None:
        self.server.stdin.write((json.dumps(message) + "\n").encode())
        self.server.stdin.flush()

    def _reject_permission(self, message: dict) -> None:
        params = message.get("params") if isinstance(message.get("params"), dict) else {}
        tool = params.get("toolCall") if isinstance(params.get("toolCall"), dict) else {}
        label = tool.get("title") or tool.get("kind") or tool.get("toolCallId") or "tool call"
        options = params.get("options") if isinstance(params.get("options"), list) else []
        reject_id = next((o.get("optionId") for o in options
                          if isinstance(o, dict) and o.get("optionId") and o.get("kind") == "reject_once"), None)
        if not reject_id:
            reject_id = next((o.get("optionId") for o in options
                              if isinstance(o, dict) and o.get("optionId") and str(o.get("kind") or "").startswith("reject")), None)
        outcome = {"outcome": "selected", "optionId": reject_id} if reject_id else {"outcome": "cancelled"}
        self.send({"jsonrpc": "2.0", "id": message["id"], "result": {"outcome": outcome}})
        summary = " ".join(str(label).split())[:160]
        self.rejected_permissions.append(summary)
        print(f"agent_client.py: agy acp rejected permission request: {summary}", file=sys.stderr, flush=True)

    def read_for(self, req_id: int) -> dict | None:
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
            if isinstance(message, dict) and "method" in message and "id" in message:
                if message.get("method") == "session/request_permission":
                    self._reject_permission(message)
                else:
                    self.send({"jsonrpc": "2.0", "id": message["id"],
                               "error": {"code": -32601, "message": f"unsupported headless request: {message.get('method')}"}})
                continue
            if isinstance(message, dict) and message.get("id") == req_id and "method" not in message:
                return message
        return None

    def ask(self, method: str, params: dict) -> dict | None:
        rid = self._id()
        self.send({"jsonrpc": "2.0", "id": rid, "method": method, "params": params})
        return self.read_for(rid)

    def connect(self) -> str | None:
        m = self.ask("initialize", {
            "protocolVersion": 1, "clientCapabilities": {},
            "clientInfo": {"name": "in-the-loop", "version": "1"},
        })
        if not m or "error" in m:
            return f"agy acp did not start a connection ({(m or {}).get('error') or 'no answer'})"
        return None

    def compact(self, conv_id: str) -> str | None:
        before = len(self.rejected_permissions)
        m = self.ask("session/prompt", {"sessionId": conv_id, "prompt": [{"type": "text", "text": "/compact"}]})
        rejected = self.rejected_permissions[before:]
        if rejected:
            return f"compaction requested tool permission and was rejected ({'; '.join(rejected[:3])})"
        if not m or "error" in m:
            return f"the compaction was not confirmed ({(m or {}).get('error') or 'no answer in time'})"
        stop = (m.get("result") or {}).get("stopReason")
        if stop and stop != "end_turn":
            return f"the compaction ended with stopReason={stop}"
        return None

    def close(self) -> None:
        self.raw.close()
        try:
            self.server.stdin.close()
            self.server.terminate()
            self.server.wait(10)
        except (OSError, subprocess.TimeoutExpired):
            self.server.kill()


def _agy_log_state(ac, conv_id: str) -> tuple[int, int, int] | None:
    path = ac.agy_log_of(conv_id)
    try:
        st = path.stat() if path else None
    except OSError:
        st = None
    return (st.st_size, st.st_mtime_ns, st.st_ino) if st else None


def cmd_compact_agy(ac, session: str, cwd: Path, timeout: float) -> int:
    bound = ac.resume_binding(session, cwd)
    if not bound or bound.get("client") != "agy":
        raise ac.Problem(f"session {session} has no agy conversation here to compact")
    conv_id = bound["thread"]
    turn = ac.Turn(session, cwd, ac.attempt_path(session, cwd, int(bound.get("attempts") or 0)).with_suffix(".compact.jsonl"),
                   client="agy", resumed=conv_id, compact=True)
    turn.thread = conv_id
    server = AgyAcpServer(ac, cwd, turn.attempt, timeout)
    try:
        problem = server.connect()
        if not problem:
            m = server.ask("session/load", {"sessionId": conv_id, "cwd": str(cwd), "mcpServers": []})
            if not m or "error" in m:
                problem = f"conversation {conv_id} could not be loaded ({(m or {}).get('error') or 'no answer'})"
        if not problem and (slug := agy_model_slug(bound.get("model"), bound.get("effort"))):
            server.ask("session/set_model", {"sessionId": conv_id, "modelId": slug})
        if not problem:
            problem = server.compact(conv_id)
    finally:
        server.close()
    ac.emit({"type": "system", "subtype": "init", "session_id": session, "client": "agy", "thread_id": conv_id})
    if problem:
        ac.emit(turn.result("error_during_execution", problem))
        print(f"agent_client.py: {problem} (see {turn.attempt})", file=sys.stderr)
        return 1
    ac.bind(session, cwd, compacted=ac.now())
    ac.emit({"type": "system", "subtype": "compact_boundary", "session_id": session, "compact_metadata": {"trigger": "manual"}})
    ac.emit(turn.result("success", "compacted"))
    return 0


def _fork_via_acp(ac, server: AgyAcpServer, parent: str, session: str, of: str, of_cwd: Path, cwd: Path,
                  model: str | None, effort: str | None, source: dict, compact: bool) -> tuple[str | None, str | None, str | None, object | None]:
    problem = failed = conv_id = compact_log = None
    try:
        problem = server.connect()
        m = None if problem else server.ask("session/fork", {"sessionId": parent, "cwd": str(cwd), "mcpServers": []})
    except OSError as e:
        problem, m = f"agy acp was gone before it answered ({e.strerror or e})", None
    if not problem:
        answered = (m or {}).get("result") or {}
        if not m or "error" in m:
            problem = f"conversation {parent} could not be forked ({(m or {}).get('error') or 'no answer'})"
        elif not answered.get("sessionId"):
            problem = f"agy acp's answer to the fork of {parent} names no new sessionId"
        elif answered["sessionId"] == parent:
            problem = f"agy acp answered the fork of {parent} with that same conversation"
    if problem:
        return problem, "fork", None, None
    conv_id = answered["sessionId"]
    ac.bind(session, cwd, client="agy", thread=conv_id, folder=str(cwd), workspace=str(ac.root_of(cwd)), attempts=0,
            started=ac.now(), forkOf={"session": of, "thread": parent, "folder": str(of_cwd), "at": ac.now()},
            **({"model": model} if model else {}), **({"effort": effort} if effort else {}))
    if slug := agy_model_slug(model or source.get("model"), effort or source.get("effort")):
        try:
            server.ask("session/set_model", {"sessionId": conv_id, "modelId": slug})
        except OSError:
            pass
    if compact:
        compact_log = ac.TurnLog("agy", conv_id, compact=True)
        try:
            problem = server.compact(conv_id)
        except OSError as e:
            problem = f"agy acp was gone before the compaction ended ({e.strerror or e})"
        failed = "compaction" if problem else None
    return problem, failed, conv_id, compact_log


def _emit_fork_outcome(ac, session: str, of: str, parent: str, conv_id: str | None, model: str | None,
                       cwd: Path, attempt: Path, began: float, compact: bool, failed: str | None,
                       problem: str | None, parent_state: str, wrote: str | None, cost: float | None, basis: str) -> int:
    def result(subtype: str, text: str) -> dict:
        return {"type": "result", "subtype": subtype, "is_error": subtype != "success",
                "result": text + (f"; {wrote}" if wrote else ""),
                "session_id": session, "num_turns": 0, "duration_ms": int((time.monotonic() - began) * 1000),
                "total_cost_usd": cost, "turn_cost_usd": cost, "usage": None, "client": "agy", "thread_id": conv_id,
                "attempt": str(attempt), **({"model": model} if model else {}),
                "fork": {"of": of, "ofThread": parent, "thread": conv_id, "compacted": bool(compact and not failed) if conv_id else None,
                         "failed": failed, "parentLog": parent_state, "cost": basis}}

    ac.emit({"type": "system", "subtype": "init", "session_id": session, "client": "agy", "thread_id": conv_id, "fork_of": of})
    if wrote:
        print(f"agent_client.py: {wrote}", file=sys.stderr)
    if failed == "fork":
        ac.emit(result("error_during_execution", problem))
        print(f"agent_client.py: the fork of session {of} failed: {problem} (see {attempt})", file=sys.stderr)
        return 1
    if failed:
        msg = f"the fork stands (conversation {conv_id}), and its compaction did not end well: {problem}"
        ac.emit(result("error_during_execution", msg))
        print(f"agent_client.py: {msg} (see {attempt})", file=sys.stderr)
        return ac.FORK_NOT_COMPACTED
    if not compact:
        ac.emit(result("success", "forked"))
        return 0
    ac.bind(session, cwd, compacted=ac.now())
    ac.emit({"type": "system", "subtype": "compact_boundary", "session_id": session, "compact_metadata": {"trigger": "manual"}})
    ac.emit(result("success", "forked and compacted"))
    return 0


def cmd_fork_agy(ac, session: str, of: str, of_cwd: Path, cwd: Path, compact: bool, timeout: float,
                 model: str | None = None, effort: str | None = None) -> int:
    if of == session:
        raise ac.Problem(f"session {session} cannot start as a fork of itself")
    source = ac.binding(of, of_cwd)
    if not source:
        raise ac.Problem(f"session {of} has no agy conversation in {of_cwd} to fork ({ac.state_dir(of_cwd) / (of + '.json')} is not there)")
    if source.get("client") != "agy":
        raise ac.Problem(f"session {of} is bound to {source.get('client')}: a fork is made on the parent's own client")
    if ac.binding(session, cwd):
        raise ac.Problem(f"session {session} has a conversation already ({ac.binding(session, cwd)['thread']})")
    if effort is not None and (effort not in ac.EFFORTS or effort in ac.CODEX_ONLY_EFFORTS):
        raise ac.Problem(f"{effort!r} is not an agy effort")
    model = ac.resolve("agy", model) if model else None
    if model and effort:
        effort = agy_effort(model, effort)
    parent = source["thread"]
    attempt = ac.attempt_path(session, cwd, 0).with_suffix(".fork.jsonl")
    began = time.monotonic()
    parent_log = _agy_log_state(ac, parent)
    server = AgyAcpServer(ac, cwd, attempt, timeout)
    try:
        problem, failed, conv_id, compact_log = _fork_via_acp(ac, server, parent, session, of, of_cwd, cwd, model, effort, source, compact)
    finally:
        server.close()
    after = _agy_log_state(ac, parent)
    parent_state = "not found" if parent_log is None and after is None else "unchanged" if after == parent_log else "changed"
    wrote = (f"the fork wrote to the log of the session it copied (session {of}, conversation {parent})") if parent_state == "changed" else None
    cost = compact_log.measure(conv_id)[0] if (compact_log and not failed and conv_id) else None
    basis = ("no model was called: the copy was not compacted" if not compact_log
             else "unknown: the compaction did not end well" if failed
             else "the calls in the copy's log since its compaction was asked" if cost is not None
             else "unknown: the copy's compaction calls could not be priced")
    return _emit_fork_outcome(ac, session, of, parent, conv_id, model, cwd, attempt, began, compact, failed, problem, parent_state, wrote, cost, basis)


def instructions_agy(ac, cwd: Path) -> dict:
    """Verify Antigravity (agy) workspace instructions, skills links, and .agents/hooks.json."""
    root = ac.root_of(cwd)
    source = root / AGY_INSTRUCTIONS
    out = {"client": "agy", "root": str(root), "sources": [], "problems": [],
           "environment": {"removed": [*ac.PARENT_MARKERS, *(f"{p}*" for p in ac.PARENT_PREFIXES),
                                       *ac.RUN_NAMES, *(f"{p}*" for p in ac.RUN_PREFIXES)],
                           "TMPDIR": str(ac.tmp_of("SESSION"))}}
    if not source.is_file():
        out["problems"].append(f"{source} is not there")
        return out
    text = source.read_bytes()
    decoded = text.decode(errors="replace")
    out["sources"].append({"path": str(source), "bytes": len(text), "sha256": hashlib.sha256(text).hexdigest()})
    if len(text) > AGY_DOC_BUDGET:
        out["problems"].append(f"{AGY_INSTRUCTIONS} is {len(text)} bytes, over Antigravity's per-file cap of {AGY_DOC_BUDGET}")
    if (root / ac.INSTRUCTIONS).is_file() and ac.INSTRUCTIONS not in decoded:
        out["problems"].append(f"{AGY_INSTRUCTIONS} does not reference {ac.INSTRUCTIONS}")
    for name in ac.NOTES:
        if (root / name).is_file():
            data = (root / name).read_bytes()
            out["sources"].append({"path": str(root / name), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
            if name not in decoded:
                out["problems"].append(f"{name} is there and {AGY_INSTRUCTIONS} does not name it")
    out["skills"] = ac.skills(root, "", out["problems"], out["sources"])
    hooks_path = root / ".agents" / "hooks.json"
    if not hooks_path.is_file():
        out["problems"].append(f"{hooks_path} is not there")
    else:
        try:
            hooks_doc = json.loads(hooks_path.read_text())
            out["sources"].append({"path": str(hooks_path), "bytes": hooks_path.stat().st_size,
                                   "sha256": hashlib.sha256(hooks_path.read_bytes()).hexdigest()})
            if not isinstance(hooks_doc, dict) or not hooks_doc:
                out["problems"].append(f"{hooks_path} must be a non-empty JSON object of named hooks")
            elif problem := guard_problem(root):
                out["problems"].append(problem)
        except (OSError, ValueError) as e:
            out["problems"].append(f"{hooks_path} is not valid JSON: {e}")
    skills_cfg = root / ".agents" / "skills.json"
    if (root / ".claude" / "skills" / "orchestrate-run").is_dir():
        if not skills_cfg.is_file():
            out["problems"].append(f"{skills_cfg} is not there (needed to exclude orchestrate-run for agy, VF-045)")
        else:
            try:
                sc = json.loads(skills_cfg.read_text())
                out["sources"].append({"path": str(skills_cfg), "bytes": skills_cfg.stat().st_size,
                                       "sha256": hashlib.sha256(skills_cfg.read_bytes()).hexdigest()})
                if "orchestrate-run" not in (sc.get("exclude") or []):
                    out["problems"].append(f"{skills_cfg} does not exclude orchestrate-run (VF-045)")
            except (OSError, ValueError) as e:
                out["problems"].append(f"{skills_cfg} is not valid JSON: {e}")
    return out
