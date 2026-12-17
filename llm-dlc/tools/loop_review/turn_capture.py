"""Opt-in Codex wrapper observer. No transcript access, provider calls or signing keys on disk."""
from functools import lru_cache
import hashlib
import json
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


def _identity(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


@lru_cache(maxsize=8)
def _executable(path, identity):
    # Only stable successful reads enter this process-local cache. Reopen
    # the path for every lookup. Parent receipts always use a fresh digest.
    with _open(path) as source:
        return _stable_digest(source, identity)


def _open(path):
    return open(path, "rb", opener=lambda p, f: os.open(p, f | os.O_NONBLOCK | os.O_NOFOLLOW))


def _stable_digest(source, identity):
    if _identity(os.fstat(source.fileno())) != identity:
        raise OSError("changed observation input")
    result = hashlib.file_digest(source, "sha256").hexdigest()
    if _identity(os.fstat(source.fileno())) != identity:
        raise OSError("changed observation input")
    return result


def _hash_file(path, limit, *, executable=False):
    if not path:
        return None
    try:
        with _open(path) as source:
            info = os.fstat(source.fileno())
            if stat.S_ISREG(info.st_mode) and 0 < info.st_size <= limit:
                identity = _identity(info)
                return _executable(path, identity) if executable else _stable_digest(source, identity)
    except OSError:
        pass
    return None


def _parent(attempt, before):
    prior = Path(before.get("attempt") or "")
    if prior.parent == attempt.parent and re.fullmatch(r"[0-9]{3,}-[0-9]{8}T[0-9]{6}Z-[0-9]+\.jsonl", prior.name):
        return _hash_file(prior.with_suffix(".turn.loop"), 16 << 20)
    return None


def _launch():
    run, leg, kind, cycle = (os.environ.get("FEATURE_LOOP_TURN_" + k)
                             for k in ("RUN", "LEG", "KIND", "CYCLE"))
    if not run or leg == "0":
        return None
    key = identity("run", run)
    if (kind in ("cycle", "summary")
            and all(re.fullmatch(r"[1-9][0-9]{0,8}", s or "") for s in (leg, cycle))):
        return dict(run=key, kind=kind, leg=int(leg), cycle=int(cycle))
    # The run identity still joins sessions. Neither guessing a cycle nor
    # silently dropping that dependency would give a faithful comparison.
    print("agent_client.py: incomplete turn location, recording the run only", file=sys.stderr)
    return dict(run=key, kind="run")


class Recorder:
    """Send only commitments to a one-use stream. The signed projection stays private until close."""

    def __init__(self, resume):
        self.resume = resume
        self.table = native.Prepared({"Capture": resume}) if native.library() else None
        self.pending, self.sent, self.last = [], 0, None
        self.closed = False

    def _flush(self):
        if self.pending:
            count = self.table.query({"Capture": {"Append": [self.sent, self.pending]}})
            if count != self.sent + len(self.pending):
                raise ValueError("incomplete capture batch")
            self.sent = count
            self.pending.clear()

    @property
    def overflowed(self):
        return self.sent > protocol.LIMIT

    def push(self, signal):
        if self.closed:
            raise ValueError("turn already closed")
        if self.overflowed:
            return
        if self.table:
            self.pending.append(tuple(signal))
            if len(self.pending) >= 256:
                self._flush()
        elif len(self.pending) >= protocol.LIMIT:
            if self.last is not None:
                self.pending[self.last] = ["item"]
            self.pending[-1] = ["invalid"]
            self.sent = protocol.LIMIT + 1
        else:
            if signal[0] == "message":
                if self.last is not None:
                    self.pending[self.last] = ["item"]
                self.last = len(self.pending)
            self.pending.append(list(signal))

    def finish(self, result):
        """Return canonical event bytes plus the same assessment as offline replay."""
        if self.closed:
            raise ValueError("turn already closed")
        self.closed = True
        protocol.validate_result(result)
        if not self.table:
            checked = protocol.assess(dict(resume=self.resume), dict(result, events=self.pending))
            return encode(self.pending), checked
        self._flush()
        success = result["exit"] == 0 and result["success"]
        close = {"Finish": [self.sent, success, result["answer"]]}
        raw = self.table.query({"Capture": close}, binary=True)
        separator = raw.index(b"\n")
        decision = json.loads(raw[:separator])["Closed"]
        events = memoryview(raw)[separator + 1:]
        return events, protocol.closed(decision, min(self.sent, protocol.LIMIT), result["elapsedNs"])


class Observer:
    def __init__(self, stack, turn, number, before, argv, model, effort, adapter):
        self.attempt = turn.attempt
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
                            protocol=protocol_id, executable=_hash_file(executable, 256 << 20, executable=True),
                            invocation=digest(encode([str(turn.cwd), argv[:-1]])),
                            prompt=protocol.commit(self.signer, "prompt", prompt, argv[-1].encode()),
                            promptKey=digest(bytes.fromhex(prompt)))
        protocol.validate(self.request)
        self.recorder = Recorder(self.request["resume"])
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
            return ("thread", identity("thread", event["thread_id"]))
        if kind in STEPS:
            return (STEPS[kind],)
        if kind in ("item.started", "item.updated", "item.completed"):
            item = event["item"]
            what = item["type"]
            if what == "error":
                return ("error",)
            if what == "agent_message" and kind == "item.completed":
                if not item["text"].strip():
                    return ("invalid",)
                return ("message", self.message(item["text"]))
            if what in ("command_execution", "mcp_tool_call", "collab_tool_call", "web_search") and kind != "item.updated":
                if not item.get("id"):
                    return ("invalid",)
                return ("begin" if kind == "item.started" else "end", identity("tool", [what, item["id"]]))
            if what in ("agent_message", "reasoning", "todo_list", "context_compaction"):
                return ("item",)
            if what == "file_change" and kind == "item.completed":
                return ("item",)
        return ("invalid",)

    def see(self, line, event):
        try:
            self.stream.update(line.encode())
            if self.recorder.overflowed:
                return
            signal = self.project(event)
        except (TypeError, ValueError, AttributeError, KeyError, IndexError):
            signal = ["invalid"]
        # A recorder error must leave the signed start incomplete. It is
        # different from an invalid client event in a complete capture.
        self.recorder.push(signal)

    def close(self, code, result):
        try:
            success = result["subtype"] == "success" and not result["is_error"]
            end = dict(stream=self.stream.hexdigest(), exit=code, success=success,
                       answer=self.message(result["result"]) if success else None,
                       elapsedNs=time.monotonic_ns() - self.started)
            events, checked = self.recorder.finish(end)
            self.publish(dict(assessment=checked), result=files.object_bytes(end, events=events))
            if checked["reply"]:
                self.opening("reply", self.reply)
        except Exception:
            print("agent_client.py: incomplete turn evidence, keeping the original client result", file=sys.stderr)
