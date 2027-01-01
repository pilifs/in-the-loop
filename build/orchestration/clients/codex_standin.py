#!/usr/bin/env python3
"""A stand-in for the `codex` client, for the tests of agent_client.py and of the loops that use it: it speaks
what Codex CLI 0.169 spoke on 2026-11-18 (`exec --json` events, `exec resume`, the app server's
`thread/compact/start`, `debug prompt-input`), and calls no model.
Tests point AGENT_CLIENT_CODEX at this file.

    CODEX_STANDIN_STATE   a folder for its threads and its call count
    CODEX_STANDIN_LOG     a file that gets one JSON line per call: argv, cwd, and the parent identity it was given;
                          and, in the order they came, one line per request the app server was sent, with `method`
                          and `thread` in place of `argv`, so that a test reads what was asked first (a compaction, the
                          first text)
    CODEX_STANDIN_MODES   what each `exec` call does, in order, comma-separated (the last again when used up):
                          ok        an answer and a command
                          commit    writes work.txt and commits it with jj, then answers
                          idle      answers and changes nothing
                          fail      the turn fails as a quota error does (turn.failed)
                          late-signed-out  commits and gives its closing message, and then fails because the login
                                    has run out (turn.failed, a 401)
                          not-logged-in  no turn starts: the client says on standard error that it is not logged in
                          late-error  commits and gives its closing message as `commit` does, and then the client
                                    fails (turn.failed: the model is at capacity)
                          cut-short commits, starts another command, and then the client fails with no closing message
                          truncated broken lines, then the stream ends with no result
                          hang      starts a turn and waits to be stopped
                          silent    takes the text and waits to be stopped before it names a thread
                          mismatch  on a resume, reports another thread than the one asked for
                          compacts  the thread compacts itself in the middle of the turn (with CODEX_HOME: a line in its log)
    CODEX_STANDIN_COMPACT `fail` makes the app server refuse a compaction; `fail-once` the first one it is asked for
                          in this state folder, and no later one; `signed-out-once` refuses the first one because the
                          login has run out; `hang` leaves `hanging` in the state folder and waits to be stopped
    CODEX_HOME            with it, a thread's log is started there as Codex names one (sessions/Y/M/D/rollout-*-THREAD.jsonl)
    CODEX_STANDIN_USAGE   "IN,OUT": with CODEX_HOME, each turn that ends well writes one model call of that many tokens
                          into the thread's log, under the model the turn was given, as Codex records a call's usage:
                          the turn then has a price (agent_client.priced_turn)
    CODEX_STANDIN_COMPACT_USAGE  "IN,OUT": with CODEX_HOME, each compaction the app server makes writes one model call of
                          that many tokens into the thread's log: the compaction then has a price
    CODEX_STANDIN_PROMPT  a file whose text `debug prompt-input` renders (the folder's CLAUDE.md without one)
"""
import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

VALUE_FLAGS = {"-m", "-c", "-o", "-C", "-s", "--model", "--config", "--sandbox", "--cd", "--output-last-message",
               "--thread", "--message"}
# A made-up form of what a client whose login has run out answers a turn with (agent_client.py, SIGN_IN_WORDS).
SIGNED_OUT = ("unexpected status 401 Unauthorized: Your access token could not be refreshed because your refresh token "
              "has expired. Please log out and sign in again.")
state = Path(os.environ.get("CODEX_STANDIN_STATE") or ".")
state.mkdir(parents=True, exist_ok=True)


def say(event):
    print(json.dumps(event), flush=True)


def log(argv):
    if os.environ.get("CODEX_STANDIN_LOG"):
        with open(os.environ["CODEX_STANDIN_LOG"], "a") as f:
            f.write(json.dumps({"argv": argv, "cwd": os.getcwd(),
                                "identity": sorted(k for k in os.environ if k in ("CLAUDECODE", "CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID")),
                                "tmp": os.environ.get("TMPDIR"),
                                "run": sorted(k for k in os.environ if k.startswith(("RUN_STREAMS_", "FEATURE_LOOP_", "LOOP_WATCH_", "PROVE_LOOP_"))
                                              or k == "LOOP_CONDUCTOR")}) + "\n")


def log_method(method, thread, **more):
    """One request the app server was sent, in the same file and order as the calls."""
    if os.environ.get("CODEX_STANDIN_LOG"):
        with open(os.environ["CODEX_STANDIN_LOG"], "a") as f:
            f.write(json.dumps({"method": method, "thread": thread, "cwd": os.getcwd(), **more}) + "\n")


def log_of(thread):
    """Where a thread's log is kept, with CODEX_HOME; None without."""
    if not os.environ.get("CODEX_HOME"):
        return None
    day = Path(os.environ["CODEX_HOME"]) / "sessions" / "2026" / "01" / "01"
    day.mkdir(parents=True, exist_ok=True)
    return day / f"rollout-2026-01-01T00-00-00-{thread}.jsonl"


def parse(argv):
    """(options with their values, flags, positionals) of an `exec` call."""
    options, flags, rest, i = {}, [], [], 0
    while i < len(argv):
        a = argv[i]
        if a in VALUE_FLAGS:
            options.setdefault(a, []).append(argv[i + 1])
            i += 2
        elif a.startswith("-"):
            flags.append(a)
            i += 1
        else:
            rest.append(a)
            i += 1
    return options, flags, rest


def next_mode():
    modes = (os.environ.get("CODEX_STANDIN_MODES") or "ok").split(",")
    counter = state / "calls"
    n = int(counter.read_text()) if counter.exists() else 0
    counter.write_text(str(n + 1))
    return modes[min(n, len(modes) - 1)]


def run_exec(argv):
    options, flags, rest = parse(argv)
    resume = bool(rest) and rest[0] == "resume"
    rest = rest[1:] if resume else rest
    mode = next_mode()
    if mode == "not-logged-in":  # no turn starts at all, and the reason is on standard error alone
        print("Not logged in. Run `codex login` to sign in.", file=sys.stderr)
        return 1
    if mode == "silent":
        time.sleep(600)
        return 1
    if resume:
        thread, prompt = rest[0], rest[1]
        if not (state / f"thread-{thread}").exists():
            print(f"no session {thread}", file=sys.stderr)
            return 1
        if mode == "mismatch":
            thread = str(uuid.uuid4())
    else:
        thread, prompt = str(uuid.uuid4()), rest[0]
    turns = state / f"thread-{thread}"
    n = (int(turns.read_text()) if turns.exists() else 0) + 1
    turns.write_text(str(n))
    if os.environ.get("CODEX_HOME"):  # the log Codex keeps of a thread, as far as a hook's payload needs one
        day = Path(os.environ["CODEX_HOME"]) / "sessions" / "2026" / "01" / "01"
        day.mkdir(parents=True, exist_ok=True)
        rollout = day / f"rollout-2026-01-01T00-00-00-{thread}.jsonl"
        if not rollout.exists():
            with open(rollout, "a") as f:
                f.write(json.dumps({"timestamp": "2026-01-01T00:00:00.000Z", "type": "session_meta",
                                    "payload": {"id": thread, "cwd": os.getcwd(), "cli_version": "stand-in"}}) + "\n")
    say({"type": "thread.started", "thread_id": thread})
    say({"type": "turn.started"})
    if mode == "hang":
        time.sleep(600)
        return 1
    if mode == "truncated":
        print('{"type": "item.completed", "item": {"id": "item_0", "type": "agent_me', flush=True)
        print("not an event at all", flush=True)
        return 0
    if mode == "fail":
        say({"type": "error", "message": "You've hit your usage limit. Try again later."})
        say({"type": "turn.failed", "error": {"message": "You've hit your usage limit. Try again later."}})
        return 1
    say({"type": "item.completed", "item": {"id": "item_0", "type": "agent_message", "text": f"Starting turn {n}."}})
    if mode == "compacts" and os.environ.get("CODEX_HOME"):
        # as Codex does it: nothing in the stream, and a line in the thread's log
        with open(rollout, "a") as f:
            f.write(json.dumps({"timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.999Z", time.gmtime()), "type": "compacted", "payload": {
                "window_number": n, "latest_token_usage_record": {"usage": {"input_tokens": 123000, "total_tokens": 123456}}}}) + "\n")
    command = "jj commit" if mode in ("commit", "late-error", "late-signed-out", "cut-short") else "true"
    say({"type": "item.started", "item": {"id": "item_1", "type": "command_execution", "command": f"/bin/bash -lc '{command}'",
                                           "aggregated_output": "", "exit_code": None, "status": "in_progress"}})
    if mode in ("commit", "late-error", "late-signed-out", "cut-short"):
        Path("work.txt").write_text(f"turn {n} of thread {thread}\n")
        subprocess.run(["jj", "--quiet", "describe", "-m", f"Made-up work by the stand-in, turn {n}"], check=True)
        subprocess.run(["jj", "--quiet", "new"], check=True)
        say({"type": "item.completed", "item": {"id": "item_p", "type": "file_change", "changes": [{"path": "work.txt", "kind": "add"}], "status": "completed"}})
    say({"type": "item.completed", "item": {"id": "item_1", "type": "command_execution", "command": f"/bin/bash -lc '{command}'",
                                             "aggregated_output": "", "exit_code": 0, "status": "completed"}})
    if mode == "cut-short":  # the client fails while the agent still has a call out: no closing message
        say({"type": "item.started", "item": {"id": "item_3", "type": "command_execution", "command": "/bin/bash -lc 'true'",
                                               "aggregated_output": "", "exit_code": None, "status": "in_progress"}})
        say({"type": "error", "message": "Selected model is at capacity. Please try a different model."})
        say({"type": "turn.failed", "error": {"message": "Selected model is at capacity. Please try a different model."}})
        return 1
    final = f"the stand-in's report of turn {n} ({mode}); it was told: {prompt[:200]}"
    say({"type": "item.completed", "item": {"id": "item_2", "type": "agent_message", "text": final}})
    for path in options.get("-o", []):
        Path(path).write_text(final + "\n")
    if mode == "late-signed-out":  # the work and its closing message are there, and then the login has run out
        say({"type": "error", "message": SIGNED_OUT})
        say({"type": "turn.failed", "error": {"message": SIGNED_OUT}})
        return 1
    if mode == "late-error":  # as on 2026-12-03: the work and its closing summary are there, and then the client fails
        say({"type": "item.completed", "item": {"id": "item_e", "type": "error", "message": "Selected model is at capacity."}})
        say({"type": "error", "message": "Selected model is at capacity. Please try a different model."})
        say({"type": "turn.failed", "error": {"message": "Selected model is at capacity. Please try a different model."}})
        return 1
    if os.environ.get("CODEX_STANDIN_USAGE") and os.environ.get("CODEX_HOME"):
        # One model call of this turn, as the thread's log records it: the model, then the call's own usage.
        read, written = (int(x) for x in os.environ["CODEX_STANDIN_USAGE"].split(","))
        stamp = time.strftime("%Y-%m-%dT%H:%M:%S.999Z", time.gmtime())
        with open(rollout, "a") as f:
            tid = f"turn-{n}"
            for kind, payload in (("event_msg", {"type": "task_started", "turn_id": tid}),
                                  ("turn_context", {"turn_id": tid, "model": (options.get("-m") or ["stand-in"])[-1]}),
                                  ("token_usage_record", {"response_id": f"standin-{thread}-{n}",
                                                          "usage": {"input_tokens": read, "output_tokens": written}}),
                                  ("event_msg", {"type": "task_complete", "turn_id": tid})):
                f.write(json.dumps({"timestamp": stamp, "type": kind, "payload": payload}) + "\n")
        usage = {"input_tokens": read * n, "output_tokens": written * n}
    else:
        usage = {"input_tokens": 1000 * n, "cached_input_tokens": 600 * n, "cache_write_input_tokens": 0,
                 "output_tokens": 40 * n, "reasoning_output_tokens": 7 * n}
    say({"type": "turn.completed", "usage": usage})  # thread totals, as Codex gives
    return 0


def app_server():
    for line in sys.stdin:
        try:
            m = json.loads(line)
        except ValueError:
            continue
        method, mid, params = m.get("method"), m.get("id"), m.get("params") or {}
        log_method(method, params.get("threadId"))
        if method == "initialize":
            say({"id": mid, "result": {"userAgent": "stand-in"}})
        elif method == "thread/resume":
            thread = m["params"]["threadId"]
            if not (state / f"thread-{thread}").exists():
                say({"id": mid, "error": {"code": -32600, "message": f"no thread {thread}"}})
            else:
                say({"id": mid, "result": {"thread": {"id": thread}}})
        elif method == "thread/compact/start":
            thread = m["params"]["threadId"]
            refused = state / "compaction-refused"
            if os.environ.get("CODEX_STANDIN_COMPACT") == "fail" or (os.environ.get("CODEX_STANDIN_COMPACT") == "fail-once" and not refused.exists()):
                refused.write_text(thread + "\n")
                say({"id": mid, "error": {"code": -32000, "message": "compaction is not available"}})
                continue
            if os.environ.get("CODEX_STANDIN_COMPACT") == "signed-out-once" and not (state / "signed-out").exists():
                (state / "signed-out").write_text(thread + "\n")
                say({"id": mid, "error": {"code": -32000, "message": SIGNED_OUT}})
                continue
            if os.environ.get("CODEX_STANDIN_COMPACT") == "hang":  # a compaction that is cut off from outside
                (state / "hanging").write_text(thread + "\n")
                time.sleep(600)
                return 1
            say({"id": mid, "result": {}})
            say({"method": "item/started", "params": {"item": {"type": "contextCompaction", "id": "c1"}, "threadId": thread}})
            with open(state / "compacted", "a") as f:
                f.write(thread + "\n")
            if os.environ.get("CODEX_STANDIN_COMPACT_USAGE") and log_of(thread):
                # The compaction's own model call, as the thread's log records one: the model, then the call's usage.
                read, written = (int(x) for x in os.environ["CODEX_STANDIN_COMPACT_USAGE"].split(","))
                stamp = time.strftime("%Y-%m-%dT%H:%M:%S.999Z", time.gmtime())
                model = state / f"thread-{thread}.model"
                with open(log_of(thread), "a") as f:
                    f.write(json.dumps({"timestamp": stamp, "type": "turn_context", "payload": {"model": model.read_text() if model.exists() else "stand-in"}}) + "\n")
                    f.write(json.dumps({"timestamp": stamp, "type": "token_usage_record", "payload": {
                        "response_id": f"standin-compaction-{thread}-{f.tell()}", "usage": {"input_tokens": read, "output_tokens": written}}}) + "\n")
                    f.write(json.dumps({"timestamp": stamp, "type": "compacted", "payload": {}}) + "\n")
            say({"method": "item/completed", "params": {"item": {"type": "contextCompaction", "id": "c1"}, "threadId": thread}})
            say({"method": "turn/completed", "params": {"threadId": thread, "turn": {"status": "completed", "error": None}}})
    return 0


def prompt_input():
    source = os.environ.get("CODEX_STANDIN_PROMPT")
    try:
        text = Path(source).read_text() if source else Path("CLAUDE.md").read_text()
    except OSError:
        text = ""
    print(json.dumps([{"type": "message", "role": "developer", "content": [{"type": "input_text", "text": "base instructions"}]},
                      {"type": "message", "role": "user", "content": [{"type": "input_text", "text": text}]}]))
    return 0


def main():
    argv = sys.argv[1:]
    log(argv)
    if argv[:1] == ["exec"]:
        return run_exec(argv[1:])
    if argv[:1] == ["app-server"]:
        return app_server()
    if argv[:2] == ["debug", "prompt-input"]:
        return prompt_input()
    print(f"the stand-in knows no `codex {' '.join(argv[:2])}`", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
