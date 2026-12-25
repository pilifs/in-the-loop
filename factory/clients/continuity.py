"""Private, fail-closed bindings for the offline OpenCode and Pi trials.

A fresh launch is explicit. Losing a file or a reply can never be a reason to
create a conversation. Keep these records outside the legacy thread lookup
until the clients have qualified for dispatch.
"""
from __future__ import annotations

import fcntl
import json
import os
import re
import tempfile
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from factory.base.problem import Problem
from cache_files import sha256


def require(condition, reason):
    if not condition:
        raise Problem(reason)


FAILED = ("failed", "cancelled")


class ClientFailure(Problem):
    """Only client-owned diagnostics can classify a failed request. Keep the raw payload private."""
    def __init__(self, subtype, message):
        self.subtype = subtype
        super().__init__(message)


# The kinds OpenCode 2.6.7 declares (core/src/session/to-session-error.ts). Every "-limit" is a quota or a budget.
QUOTA = re.compile(r"provider\.(quota|[a-z-]+-limit)")


def failed_request(error):
    status = error.get("status") if isinstance(error, dict) else None
    kind = error.get("type") if isinstance(error, dict) else None
    kind = kind if isinstance(kind, str) and re.fullmatch(r"[a-z][a-z.-]{0,60}", kind) else ""
    text = (error.get("message") if isinstance(error, dict) else error) or ""
    text = text.lower() if isinstance(text, str) else ""
    if status == 429 or QUOTA.fullmatch(kind) or any(k in text for k in ("quota", "rate limit", "too many requests")):
        raise ClientFailure("error_quota", "provider quota or rate limit reached")
    if status == 401 or kind == "provider.auth" or any(k in text for k in (
            "401 unauthorized", "not logged in", "authentication required", "invalid api key", "no api key", "token expired")):
        raise ClientFailure("error_authentication", "client authentication required")
    known = [kind] if kind else []
    if type(status) is int and 100 <= status <= 599:
        known.append(f"HTTP {status}")
    raise ClientFailure("error_provider", "provider request failed" + (f" ({', '.join(known)})" if known else ""))


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode())


def sync_directory(path):
    directory = os.open(path, os.O_DIRECTORY | os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def persist(path, document):
    """Make the new bytes durable before replacing the last good binding."""
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=".pending-")
    try:
        with os.fdopen(fd, "w") as saved:
            json.dump(document, saved)
            saved.write("\n")
            saved.flush()
            os.fsync(saved.fileno())
        os.replace(temp, path)
        sync_directory(path.parent)
    finally:
        Path(temp).unlink(missing_ok=True)


@dataclass(frozen=True)
class ToolResult:
    call: str
    status: str
    exit_code: int | None = None


@dataclass(frozen=True)
class Observation:
    """Only facts about one attempt. Never move a checkpoint on a partial observation."""
    call: str | None = None
    finished: bool = False
    reply: str | None = None
    compacted: bool = False
    command: str | None = None
    results: tuple[ToolResult, ...] = ()
    running: tuple[tuple[str, str], ...] = ()


class Binding:
    def __init__(self, path, record):
        self.path = path
        self.record = record
        self.before = None  # the record that an unsent request can go back to

    def save(self, **changes):
        updated = dict(self.record, **changes)
        persist(self.path, updated)
        self.record = updated

    def identify(self, native, checkpoint):
        require(self.record["state"] == "creating" and native, "unexpected session creation")
        self.save(state="ready", native=native, checkpoint=checkpoint)

    def begin(self, operation, text="", *, attempt=None):
        require(self.record["state"] == "ready", "unresolved delivery")
        require(operation in ("prompt", "compact"), "unknown operation")
        pending = dict(operation=operation, attempt=attempt or str(uuid.uuid4()), promptSha256=sha256(text.encode()))
        if self.record["client"] == "opencode":
            pending["message"] = "msg_" + uuid.uuid4().hex
        self.before = self.record
        self.save(state="pending", pending=pending)
        return pending

    def withdraw(self):
        """Only while nothing was sent. The same bytes as before tell the host that this request never began."""
        if self.before:
            persist(self.path, self.before)
            self.record = self.before

    def finish(self, checkpoint, result):
        require(self.record["state"] == "pending", "no pending delivery")
        pending = self.record["pending"]
        require(checkpoint and checkpoint != self.record["checkpoint"], "no new history")
        require(not result.call or result.finished, "unfinished tool")
        if pending["operation"] == "compact":
            require(result.compacted, "no confirmed compaction")
        else:
            require(result.reply and result.reply.strip(), "no confirmed reply")
        self.save(state="ready", checkpoint=checkpoint, last=pending, pending=None)

    def finish_failure(self, checkpoint, phase):
        """Only after the client confirmed a terminal failure of the bound request."""
        require(self.record["state"] == "pending" and phase in FAILED, "no failed delivery")
        pending = self.record["pending"]
        require(checkpoint and (checkpoint != self.record["checkpoint"] or pending["operation"] == "compact"),
                "no new prompt history")
        self.save(state="ready", checkpoint=checkpoint, last=dict(pending, phase=phase), pending=None)


@contextmanager
def locked(folder: Path, trace: str, *, client, cwd, profile, build, fresh=False, recover=None, policy=1):
    """Hold across preflight, transport and reconciliation. A pending intent survives a crash."""
    try:
        require(str(uuid.UUID(trace)) == trace, "expected a canonical loop UUID")
    except ValueError:
        raise Problem("invalid loop UUID") from None
    require(client in ("pi", "opencode"), "unknown fixture client")
    require(not fresh or recover is None, "cannot create during recovery")
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = folder / (trace + ".json")
    selection = dict(schema="itl-continuity/v1", session=trace, trace=trace, client=client,
                     cwd=str(cwd.resolve(strict=True)), profile=str(profile.resolve(strict=True)),
                     build=build, provider="fixture", model="local", agent="default",
                     billing="offline", policy=policy)
    with path.with_suffix(".lock").open("a") as guard:
        try:
            fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Problem("binding already in use") from None
        if fresh:
            require(not path.exists(), "binding already exists")
            sync_directory(folder.parent)
            binding = Binding(path, selection)
            binding.save(state="creating")
        else:
            try:
                record = json.loads(path.read_bytes())
            except (OSError, ValueError):
                raise Problem("missing or invalid binding") from None
            require(isinstance(record, dict) and selection.items() <= record.items(), "changed session selection")
            if recover is None:
                require(record.get("state") == "ready" and record.get("native") and record.get("checkpoint")
                        and not record.get("pending"), "session needs reconciliation")
            else:
                require(recover and record.get("state") == "pending" and record.get("native")
                        and (record.get("pending") or {}).get("attempt") == recover, "wrong pending attempt")
            binding = Binding(path, record)
        yield binding
