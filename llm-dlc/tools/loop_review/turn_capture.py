"""Opt-in Codex wrapper observer. No transcript access, provider calls or signing keys on disk."""
import hashlib
import os
from pathlib import Path
import re
import secrets
import shutil
import stat
import sys
import time

from . import digest, encode, exchange, files, native, turn_protocol as protocol
from .turn_protocol import identity

STEPS = {"turn.started": "start", "turn.completed": "complete", "turn.failed": "failed", "error": "error"}


def _hash_file(path, limit):
    if not path:
        return None
    try:
        with open(path, "rb", opener=lambda p, f: os.open(p, f | os.O_NONBLOCK | os.O_NOFOLLOW)) as source:
            info = os.fstat(source.fileno())
            if stat.S_ISREG(info.st_mode) and 0 < info.st_size <= limit:
                return hashlib.file_digest(source, "sha256").hexdigest()
    except OSError:
        pass
    return None


def _parent(attempt, before):
    prior = Path(before.get("attempt") or "")
    if prior.parent == attempt.parent and re.fullmatch(r"[0-9]{3,}-[0-9]{8}T[0-9]{6}Z-[0-9]+\.jsonl", prior.name):
        return _hash_file(prior.with_suffix(".turn.loop"), 16 << 20)
    return None


def _launch():
    run = os.environ.get("FEATURE_LOOP_TURN_RUN")
    leg = os.environ.get("FEATURE_LOOP_TURN_LEG")
    if run and leg and leg != "0":
        return dict(run=identity("run", run), kind=os.environ["FEATURE_LOOP_TURN_KIND"],
                    leg=int(leg), cycle=int(os.environ["FEATURE_LOOP_TURN_CYCLE"]))


class Observer:
    def __init__(self, stack, turn, number, before, argv, model, effort, adapter):
        self.attempt = turn.attempt
        self.events = []
        self.last_message = None
        self.stream = hashlib.sha256(secrets.token_bytes(32))
        self.signer, self.publish = stack.enter_context(exchange.journal(self.attempt.with_suffix(".turn.loop"), protocol.FRAME))
        prompt, self.reply = secrets.token_hex(32), secrets.token_hex(32)
        search = os.pathsep.join(str(turn.cwd / entry) for entry in os.get_exec_path())
        program = shutil.which(argv[0], path=search)
        executable = Path(program).resolve() if program and Path(program).is_absolute() else None
        protocol_id = files.source_digest(protocol)
        if lib := native.library():
            protocol_id = digest(encode(["turn-engine/v1", protocol_id, files.source_digest(native),
                                         lib.itl_sources_v1().decode()]))
        self.request = dict(session=identity("session", turn.session), attempt=number,
                            parent=_parent(self.attempt, before), resume=identity("thread", before.get("thread")),
                            manualCompaction=identity("compaction", before.get("compacted")),
                            forkOf=identity("session", (before.get("forkOf") or {}).get("session")),
                            model=model, effort=effort, launch=_launch(),
                            adapter=digest(adapter.read_bytes()), observer=files.source_digest(sys.modules[__name__]),
                            protocol=protocol_id, executable=_hash_file(executable, 256 << 20),
                            invocation=digest(encode([str(turn.cwd), argv[:-1]])),
                            prompt=protocol.commit(self.signer, "prompt", prompt, argv[-1].encode()),
                            promptKey=digest(bytes.fromhex(prompt)))
        protocol.validate(self.request)
        self.opening("prompt", prompt)
        self.started = time.monotonic_ns()
        self.publish(dict(request=self.request, before=protocol.request_id(self.signer, self.request)))

    def opening(self, role, nonce):
        block = dict(schema=protocol.OPENING, signer=self.signer, role=role, nonce=nonce)
        files.put(self.attempt.with_suffix(f".{role}.open"), encode(block) + b"\n")

    def message(self, text):
        return protocol.commit(self.signer, "reply", self.reply, text.strip().encode()) if text.strip() else None

    def project(self, event):
        kind = event["type"]
        if kind == "thread.started" and event.get("thread_id"):
            return ["thread", identity("thread", event["thread_id"])]
        if kind in STEPS:
            return [STEPS[kind]]
        if kind in ("item.started", "item.updated", "item.completed"):
            item = event["item"]
            what = item["type"]
            if what == "error":
                return ["error"]
            if what == "agent_message" and kind == "item.completed":
                if not item["text"].strip():
                    return ["invalid"]
                # Only the final message may be opened. A reply opening must not
                # allow guesses at earlier messages, even in the same turn.
                if self.last_message is not None:
                    self.events[self.last_message] = ["item"]
                self.last_message = len(self.events)
                return ["message", self.message(item["text"])]
            if what in ("command_execution", "mcp_tool_call", "collab_tool_call", "web_search") and kind != "item.updated":
                if not item.get("id"):
                    return ["invalid"]
                return ["begin" if kind == "item.started" else "end", identity("tool", [what, item["id"]])]
            if what in ("agent_message", "reasoning", "todo_list", "context_compaction"):
                return ["item"]
            if what == "file_change" and kind == "item.completed":
                return ["item"]
        return ["invalid"]

    def see(self, line, event):
        try:
            self.stream.update(line.encode())
            if len(self.events) == protocol.LIMIT:
                self.events[-1] = ["invalid"]
            else:
                self.events.append(self.project(event))
        except (TypeError, ValueError, AttributeError, KeyError, IndexError):
            self.events.append(["invalid"])

    def close(self, code, result):
        try:
            success = result["subtype"] == "success" and not result["is_error"]
            end = dict(events=self.events, stream=self.stream.hexdigest(), exit=code, success=success,
                       answer=self.message(result["result"]) if success else None,
                       elapsedNs=time.monotonic_ns() - self.started)
            checked = protocol.assess(self.request, end)
            self.publish(dict(result=end, assessment=checked))
            if checked["reply"]:
                self.opening("reply", self.reply)
        except Exception:
            print("agent_client.py: incomplete turn evidence, keeping the original client result", file=sys.stderr)
