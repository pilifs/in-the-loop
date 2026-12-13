#!/usr/bin/env python3
"""A stand-in for the `agy` CLI, for testing agent_client.py and feature-loop.sh without calling a live model.
Speaks the exact wire protocol of Antigravity CLI 1.5.25:
  - `agy -p PROMPT ... --output-format stream-json [--conversation ID]`
  - `agy acp [--sandbox]` (JSON-RPC 2.0: initialize, session/load, session/set_model, session/prompt, session/fork)

Tests point AGENT_CLIENT_AGY at this file.

Environment variables:
  AGY_STANDIN_STATE     directory for conversation state and call counter
  AGY_STANDIN_LOG       JSONL file recording each invocation (argv, cwd, env identity/run vars, ACP requests)
  AGY_STANDIN_MODES     comma-separated per-turn modes:
                          ok | commit | idle | fail | signed-out | not-logged-in |
                          truncated | mismatch | compacts | hang | auto-denied | recovered-deny
  AGY_STANDIN_COMPACT   ok | fail | signed-out | permission-request
  AGY_STANDIN_FORK      ok | fail | same | writes-parent
  AGY_HOME              if set, writes realistic Antigravity transcript_full.jsonl files under AGY_HOME/brain/<id>/
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

SIGNED_OUT = "authentication required: your OAuth session has expired. Please run agy to sign in again."

VALUE_FLAGS = {"-p", "--print", "--prompt", "--model", "--effort", "--output-format", "--input-format",
               "--mode", "--settings", "--conversation", "-r", "--resume", "--add-dir", "--agent",
               "--print-timeout", "--json-schema", "--log-file", "--project"}

state = Path(os.environ.get("AGY_STANDIN_STATE") or ".")
state.mkdir(parents=True, exist_ok=True)


def say(obj: dict) -> None:
    print(json.dumps(obj), flush=True)


def log_record(record: dict) -> None:
    if path := os.environ.get("AGY_STANDIN_LOG"):
        with open(path, "a") as f:
            f.write(json.dumps(record) + "\n")


def log_call(argv: list[str]) -> None:
    log_record({
        "argv": argv,
        "cwd": os.getcwd(),
        "identity": sorted(k for k in os.environ if k.startswith("ANTIGRAVITY_")
                           or k in ("CLAUDECODE", "CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID")),
        "tmp": os.environ.get("TMPDIR"),
        "compact_override": os.environ.get("AGY_CLI_AUTO_COMPACT_OVERRIDE"),
        "run": sorted(k for k in os.environ if k.startswith(("RUN_STREAMS_", "FEATURE_LOOP_", "LOOP_WATCH_", "PROVE_LOOP_"))
                      or k == "LOOP_CONDUCTOR"),
    })


def transcript_path(conv_id: str) -> Path | None:
    if not os.environ.get("AGY_HOME"):
        return None
    logs = Path(os.environ["AGY_HOME"]) / "brain" / conv_id / ".system_generated" / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    return logs / "transcript_full.jsonl"


def append_transcript(conv_id: str, entries: list[dict]) -> None:
    path = transcript_path(conv_id)
    if path is None:
        return
    with open(path, "a") as f:
        for e in entries:
            f.write(json.dumps(e) + "\n")


def next_mode() -> str:
    modes = [m.strip() for m in (os.environ.get("AGY_STANDIN_MODES") or "ok").split(",") if m.strip()]
    counter = state / "calls"
    n = int(counter.read_text()) if counter.exists() else 0
    counter.write_text(str(n + 1))
    return modes[min(n, len(modes) - 1)]


def parse(argv: list[str]) -> tuple[dict[str, list[str]], list[str], list[str]]:
    options: dict[str, list[str]] = {}
    flags: list[str] = []
    rest: list[str] = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in VALUE_FLAGS and i + 1 < len(argv):
            options.setdefault(a, []).append(argv[i + 1])
            i += 2
        elif a.startswith("-"):
            flags.append(a)
            i += 1
        else:
            rest.append(a)
            i += 1
    return options, flags, rest


def run_acp() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        rid = msg.get("id")
        method = msg.get("method")
        params = msg.get("params") or {}
        log_record({"method": method, "params": params, "cwd": os.getcwd()})
        if method == "initialize":
            say({"jsonrpc": "2.0", "id": rid, "result": {
                "protocolVersion": 1,
                "agentCapabilities": {"loadSession": True, "sessionCapabilities": {"load": {}, "fork": {}, "resume": {}}},
            }})
        elif method == "session/load":
            sid = params.get("sessionId")
            if not (state / f"conv-{sid}.json").exists():
                say({"jsonrpc": "2.0", "id": rid, "error": {"code": -32002, "message": f"session {sid} not found"}})
            else:
                say({"jsonrpc": "2.0", "id": rid, "result": {"sessionId": sid, "models": {"currentModelId": "gemini-4-neon-high"}}})
        elif method == "session/set_model":
            say({"jsonrpc": "2.0", "id": rid, "result": {}})
        elif method == "session/fork":
            parent = params.get("sessionId")
            mode = os.environ.get("AGY_STANDIN_FORK") or "ok"
            if mode == "fail" or not (state / f"conv-{parent}.json").exists():
                say({"jsonrpc": "2.0", "id": rid, "error": {"code": -32000, "message": "fork refused"}})
                continue
            new_id = parent if mode == "same" else str(uuid.uuid4())
            if new_id != parent:
                (state / f"conv-{new_id}.json").write_text(json.dumps({"forked_from": parent, "turns": 0, "tokens": {}}))
            if mode == "writes-parent":
                append_transcript(parent, [{"step_index": 999, "source": "SYSTEM", "type": "SYSTEM_MESSAGE",
                                            "status": "DONE", "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                            "content": "parent mutated"}])
            say({"jsonrpc": "2.0", "id": rid, "result": {"sessionId": new_id}})
        elif method == "session/prompt":
            sid = params.get("sessionId")
            cmode = os.environ.get("AGY_STANDIN_COMPACT") or "ok"
            if cmode == "fail":
                say({"jsonrpc": "2.0", "id": rid, "error": {"code": -32000, "message": "compaction failed"}})
                continue
            if cmode == "signed-out":
                say({"jsonrpc": "2.0", "id": rid, "error": {"code": -32001, "message": SIGNED_OUT}})
                continue
            if cmode == "permission-request":
                # Use server request id=1 (colliding with client id space) to verify read_for checks method/id cleanly.
                say({"jsonrpc": "2.0", "id": 1, "method": "session/request_permission", "params": {
                    "sessionId": sid,
                    "toolCall": {"toolCallId": "call-edit-1", "title": "Edit llm-dlc/loops/17-one-session-per-brief-phase.md", "kind": "edit"},
                    "options": [
                        {"optionId": "allow-once", "name": "Allow once", "kind": "allow_once"},
                        {"optionId": "reject-once", "name": "Reject once", "kind": "reject_once"},
                    ],
                }})
                reply_line = sys.stdin.readline()
                reply = json.loads(reply_line) if reply_line.strip() else None
                log_record({"permission_reply": reply})
                say({"jsonrpc": "2.0", "id": rid, "result": {"stopReason": "end_turn"}})
                continue
            now_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            append_transcript(sid, [
                {"step_index": 100, "source": "SYSTEM", "type": "CHECKPOINT", "status": "DONE",
                 "created_at": now_iso, "input_tokens": 5000, "cache_read_tokens": 0, "output_tokens": 400,
                 "content": "# Resuming from a compaction\nSummary."},
            ])
            say({"jsonrpc": "2.0", "id": rid, "result": {
                "stopReason": "end_turn",
                "usage": {"inputTokens": 5000, "outputTokens": 400, "cachedReadTokens": 0, "thoughtTokens": 50, "totalTokens": 5400},
            }})
    return 0


def _emit_turn_steps(conv_id: str, mode: str, now_iso: str, meta: dict, conv_file: Path,
                     prompt: str, model: str, effort: str) -> None:
    if mode == "compacts":
        say({"event": "step_update", "step_update": {
            "conversation_id": conv_id, "step_index": 1, "state": "DONE", "step_type": "checkpoint",
            "duration_seconds": 0.5, "usage": {"input_tokens": 450000, "output_tokens": 500, "thinking_tokens": 0, "cache_read_tokens": 0, "total_tokens": 450500},
        }})
        append_transcript(conv_id, [{"step_index": 1, "source": "SYSTEM", "type": "CHECKPOINT", "status": "DONE",
                                     "created_at": now_iso, "input_tokens": 450000, "cache_read_tokens": 0, "output_tokens": 500,
                                     "content": "# Resuming from a compaction"}])

    if mode == "auto-denied":
        denied_cmd = 'python3 llm-dlc/tools/sync.py commit -m "Review notes"'
        err_msg = "a tool required the 'command' permission that headless mode cannot prompt for, so it was auto-denied"
        say({"event": "step_update", "step_update": {
            "conversation_id": conv_id, "step_index": 2, "state": "ACTIVE", "step_type": "tool", "tool_name": "run_command",
            "tool_info": {"name": "run_command", "parameters": {"CommandLine": denied_cmd}},
        }})
        say({"event": "step_update", "step_update": {
            "conversation_id": conv_id, "step_index": 2, "state": "ERROR", "step_type": "tool", "tool_name": "run_command",
            "duration_seconds": 0.1,
            "tool_info": {"name": "run_command", "parameters": {"CommandLine": denied_cmd},
                          "error": {"type": "TOOL_ERROR", "message": err_msg}},
        }})
        meta["turns"] += 1
        meta["tokens"]["input_tokens"] += 1200
        conv_file.write_text(json.dumps(meta))
        say({"event": "result", "result": {
            "conversation_id": conv_id, "status": "SUCCESS", "response": "",
            "duration_seconds": 0.2, "num_turns": meta["turns"],
            "usage": {**meta["tokens"], "total_tokens": meta["tokens"]["input_tokens"] + meta["tokens"]["output_tokens"]},
        }})
        return

    if mode == "recovered-deny":
        say({"event": "step_update", "step_update": {
            "conversation_id": conv_id, "step_index": 1, "state": "ACTIVE", "step_type": "tool", "tool_name": "run_command",
            "tool_info": {"name": "run_command", "parameters": {"CommandLine": "echo blocked-probe"}},
        }})
        say({"event": "step_update", "step_update": {
            "conversation_id": conv_id, "step_index": 1, "state": "ERROR", "step_type": "tool", "tool_name": "run_command",
            "duration_seconds": 0.1,
            "tool_info": {"name": "run_command", "parameters": {"CommandLine": "echo blocked-probe"},
                          "error": {"type": "TOOL_ERROR", "message": "tool call denied by pre-tool hook: blocked"}},
        }})

    cmd_text = "echo ok"
    cmd_out = "Command exited with code 0.\n\nCommand output:\nok\n"
    if mode == "commit":
        Path("work.txt").write_text(f"turn {meta['turns'] + 1}\n")
        cmd_text = 'jj commit -m "Stand-in agy work"'
        r = subprocess.run(["jj", "commit", "-m", "Stand-in agy work"], capture_output=True, text=True)
        cmd_out = f"Command exited with code {r.returncode}.\n\nCommand output:\n{r.stdout}{r.stderr}"

    if mode != "idle":
        say({"event": "step_update", "step_update": {
            "conversation_id": conv_id, "step_index": 2, "state": "ACTIVE", "step_type": "tool", "tool_name": "run_command",
            "tool_info": {"name": "run_command", "parameters": {"CommandLine": cmd_text}},
        }})
        say({"event": "step_update", "step_update": {
            "conversation_id": conv_id, "step_index": 2, "state": "DONE", "step_type": "tool", "tool_name": "run_command",
            "duration_seconds": 0.2,
            "tool_info": {"name": "run_command", "parameters": {"CommandLine": cmd_text}, "output": cmd_out},
        }})

    reply = f"Done ({mode})."
    say({"event": "step_update", "step_update": {
        "conversation_id": conv_id, "step_index": 3, "state": "ACTIVE", "step_type": "agent_response", "text_delta": reply,
    }})
    say({"event": "step_update", "step_update": {
        "conversation_id": conv_id, "step_index": 3, "state": "DONE", "step_type": "agent_response", "text_delta": "\n",
        "duration_seconds": 0.3,
        "usage": {"input_tokens": 1200, "cache_read_tokens": 800, "output_tokens": 40, "thinking_tokens": 10, "total_tokens": 1240},
    }})

    meta["turns"] += 1
    meta["tokens"]["input_tokens"] += 1200
    meta["tokens"]["cache_read_tokens"] += 800
    meta["tokens"]["output_tokens"] += 40
    meta["tokens"]["thinking_tokens"] += 10
    conv_file.write_text(json.dumps(meta))

    model_slug = f"{model}-{effort}" if not model.endswith(f"-{effort}") else model
    append_transcript(conv_id, [
        {"step_index": meta["turns"] * 10, "source": "USER_EXPLICIT", "type": "USER_INPUT", "status": "DONE",
         "created_at": now_iso, "content": f"<USER_REQUEST>\n{prompt}\n</USER_REQUEST>"},
        {"step_index": meta["turns"] * 10 + 1, "source": "MODEL", "type": "PLANNER_RESPONSE", "status": "DONE",
         "created_at": now_iso, "model": model_slug, "input_tokens": 1200, "cache_read_tokens": 800, "output_tokens": 40,
         "tool_calls": [] if mode == "idle" else [{"name": "run_command", "args": {"CommandLine": cmd_text}}],
         "content": reply},
        *([] if mode == "idle" else [
            {"step_index": meta["turns"] * 10 + 2, "source": "MODEL", "type": "GENERIC", "status": "DONE",
             "created_at": now_iso, "content": f"Created At: {now_iso}\nCompleted At: {now_iso}\n{cmd_out}"},
        ]),
    ])

    say({"event": "result", "result": {
        "conversation_id": conv_id, "status": "SUCCESS", "response": reply + "\n",
        "duration_seconds": 0.5, "num_turns": meta["turns"],
        "usage": {**meta["tokens"], "total_tokens": meta["tokens"]["input_tokens"] + meta["tokens"]["output_tokens"]},
    }})


def run_print(argv: list[str]) -> int:
    log_call(argv)
    options, _flags, _rest = parse(argv)
    mode = next_mode()
    if mode == "not-logged-in":
        print(SIGNED_OUT, file=sys.stderr)
        return 1
    asked_conv = (options.get("--conversation") or options.get("-r") or options.get("--resume") or [None])[0]
    model = (options.get("--model") or ["gemini-4-neon"])[0]
    effort = (options.get("--effort") or ["high"])[0]
    prompt = (options.get("-p") or options.get("--print") or options.get("--prompt") or [""])[0]

    conv_id = str(uuid.uuid4()) if (not asked_conv or mode == "mismatch") else asked_conv
    conv_file = state / f"conv-{conv_id}.json"
    meta = json.loads(conv_file.read_text()) if conv_file.exists() else {"turns": 0, "tokens": {
        "input_tokens": 0, "cache_read_tokens": 0, "output_tokens": 0, "thinking_tokens": 0,
    }}

    say({"event": "init", "conversation_id": conv_id,
         "init": {"model": model, "cwd": os.getcwd(), "tools": ["run_command", "edit_file", "read_file"],
                  "permission_mode": "proceed-in-sandbox"}})
    if mode == "hang":
        time.sleep(300)
        return 0
    if mode == "truncated":
        print("{broken json", flush=True)
        return 1

    now_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    say({"event": "step_update", "step_update": {"conversation_id": conv_id, "step_index": 0, "state": "DONE", "step_type": "user_input"}})

    if mode == "signed-out":
        say({"event": "result", "result": {
            "conversation_id": conv_id, "status": "ERROR", "response": "", "error": SIGNED_OUT,
            "duration_seconds": 0.1, "num_turns": meta["turns"], "usage": meta["tokens"],
        }})
        return 1
    if mode == "fail":
        say({"event": "result", "result": {
            "conversation_id": conv_id, "status": "ERROR", "response": "", "error": "model quota exhausted",
            "duration_seconds": 0.1, "num_turns": meta["turns"], "usage": meta["tokens"],
        }})
        return 1

    _emit_turn_steps(conv_id, mode, now_iso, meta, conv_file, prompt, model, effort)
    return 0


def main() -> int:
    argv = sys.argv[1:]
    if argv[:1] == ["acp"]:
        return run_acp()
    return run_print(argv)


if __name__ == "__main__":
    sys.exit(main())
