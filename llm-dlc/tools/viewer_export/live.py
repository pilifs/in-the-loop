"""Independent live-lane publisher, leg tracker, nonblocking local channel, and text redaction."""

from __future__ import annotations

import dataclasses
import contextlib
import fcntl
import functools
import queue
import stat
import threading
import tempfile
import json
import os
import re
import socket
from pathlib import Path
from typing import Any, Callable, Sequence

from publication_guard import protected
from . import activity, ledger_reader
from . import outbox as _outbox
from . import readers
from . import store as _store
from . import wire

LIVE_TEXT_MAX = 600

# Allowlisted tool categories (never expose raw commands, file paths, or arbitrary tool parameters).
_TOOL_CATEGORY_MAP: dict[str, str] = {
    "read": "read",
    "read_file": "read",
    "view_file": "read",
    "view_file_outline": "read",
    "view_code_item": "read",
    "glob": "search",
    "grep": "search",
    "grep_search": "search",
    "find_by_name": "search",
    "list_dir": "search",
    "ripgrep": "search",
    "edit": "edit",
    "edit_file": "edit",
    "write": "edit",
    "write_file": "edit",
    "write_to_file": "edit",
    "apply_patch": "edit",
    "replace_file_content": "edit",
    "multi_replace_file_content": "edit",
    "notebookedit": "edit",
    "bash": "shell",
    "shell": "shell",
    "local_shell": "shell",
    "exec_command": "shell",
    "run_command": "shell",
    "webfetch": "web",
    "websearch": "web",
    "search_web": "web",
    "read_url_content": "web",
    "agent": "agent",
    "task": "agent",
    "invoke_subagent": "agent",
    "todowrite": "task",
    "update_steps": "task",
    "background-task": "task",
}

ALLOWLISTED_TOOL_CATEGORIES = frozenset(
    ("read", "search", "edit", "shell", "test", "proof", "git", "web", "agent", "task", "other")
)

_SUPPRESS_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"^\s*(?:#\s*AGENTS\.md|<system-reminder>|<environment_context>|<user_instructions>|Caveat:|<command-name>|<local-command)", re.IGNORECASE),
    re.compile(r"\b(?:CLAUDE\.md|GEMINI\.md|finding-ids\.key|finding-values\.json|antigravity-oauth-token|cloudflare-token|r2-credentials)\b"),
    re.compile(r"/(?:home|Users)/[A-Za-z0-9._-]+/"),
    re.compile(r"^\s*Traceback \(most recent call last\):", re.MULTILINE),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\[REDACTED:[a-z0-9-]+#[0-9a-f]+\]"),  # uncertain/redacted review finding marker -> suppress in live text
)


def allowlist_tool_category(raw_tool: str | None) -> str:
    """Map a client's raw tool name into the strict allowlisted public category."""
    if not raw_tool or not isinstance(raw_tool, str):
        return "other"
    norm = raw_tool.strip().lower()
    if norm in _TOOL_CATEGORY_MAP:
        return _TOOL_CATEGORY_MAP[norm]
    if norm in ALLOWLISTED_TOOL_CATEGORIES:
        return norm
    if "test" in norm:
        return "test"
    if "proof" in norm or "jbmc" in norm or "lean" in norm or "tlc" in norm:
        return "proof"
    if "git" in norm or "jj" in norm:
        return "git"
    if "read" in norm or "view" in norm:
        return "read"
    if "search" in norm or "grep" in norm or "find" in norm or "glob" in norm:
        return "search"
    if "edit" in norm or "write" in norm or "patch" in norm:
        return "edit"
    if "web" in norm or "fetch" in norm or "browser" in norm:
        return "web"
    return "other"


def _clip_one_line(text: str, limit: int = LIVE_TEXT_MAX) -> str:
    compact = re.sub(r"\s+", " ", text).strip()
    if len(compact) <= limit:
        return compact
    return compact[: limit - 1] + "…"


@functools.lru_cache(maxsize=1)
def _live_rules():
    """Apply factory rules conservatively without publishing any approved exception."""
    import redaction_rules
    return redaction_rules.Rules([], os.environ.get("USER", ""), (os.urandom(32).hex(), [], []))


def sanitize_enrolled_live_text(
    text: str,
    *,
    home_dir: str | None = None,
    factory_redactor: Any = None,
) -> tuple[str | None, bool]:
    """
    Apply factory redaction to a complete message BEFORE clipping, then suppress uncertain text.

    Returns (safe_clipped_text, suppressed_bool).
    """
    if not isinstance(text, str) or not text.strip():
        return "", False
    # Check raw operator instruction / private reasoning / host path patterns first.
    for pat in _SUPPRESS_PATTERNS[:5]:
        if pat.search(text):
            return None, True
    try:
        if factory_redactor is None:
            factory_redactor = _live_rules()
        redacted, _count = wire.redact_text(
            text, home=home_dir, factory_redactor=factory_redactor
        )
    except Exception:
        # Suppress uncertain text whenever redaction cannot complete cleanly.
        return None, True
    finally:
        if _live_rules.cache_info().currsize and factory_redactor is _live_rules():
            factory_redactor.marked.clear()

    # Reject if any secret or uncertain redaction marker remains after redaction.
    if wire.find_secrets_in_text(redacted):
        return None, True
    for pat in _SUPPRESS_PATTERNS:
        if pat.search(redacted):
            return None, True
    return _clip_one_line(redacted, LIVE_TEXT_MAX), False


def _append_fallback(path: Path, raw: bytes, limit: int) -> bool:
    """A writer racing a drain never waits for the relay or writes to a retired file."""
    try:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NONBLOCK | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            st = os.fstat(fd)
            if (stat.S_ISREG(st.st_mode) and os.path.samestat(st, path.lstat())
                    and st.st_size + len(raw) <= limit):
                return os.write(fd, raw) == len(raw)
        finally:
            os.close(fd)
    except OSError:
        pass
    return False


def _protected_relay():
    # The loop can run in a task directory outside the checkout that launched it.
    script = os.environ.get("ITL_PROGRESS_SCRIPT")
    return (protected(Path.cwd()) or protected(Path(__file__).resolve().parents[3])
            or bool(script and protected(Path(script).resolve().parent)))


def _packet(payload, enrolled=False):
    if _protected_relay():
        return activity.packet(payload)
    # Never persist the raw provider event. Sanitize complete text before either transport.
    event = {k: payload[k] for k in (
        "at", "streamId", "cause", "entry", "phase", "run", "session", "client", "step",
        "headless", "kind", "who", "is_error", "approvedTask",
    ) if k in payload}
    event["mirror"] = "itl-viewer-mirror/1"
    if event.get("kind") == "tool":
        event["tool"] = allowlist_tool_category(payload.get("tool") or payload.get("tool_name"))
    if enrolled and (event.get("kind") == "reply" or
                     (event.get("kind") == "input" and event.get("approvedTask") is True)):
        text, suppressed = sanitize_enrolled_live_text(payload.get("text") or "")
        if not suppressed and text:
            event["text"] = text
    wire.assert_no_secrets(event, label="live event")
    return (wire.canonical_json(event) + "\n").encode()


def _send_datagram(sock, path, raw):
    if path and len(raw) <= 65000:
        try:
            return sock.sendto(raw, str(path)) == len(raw)
        except OSError:
            pass
    return False


def send_live_event_nonblocking(payload, *, socket_path=None, spool_path=None,
                                max_spool_bytes=2 * 1024 * 1024) -> bool:
    try:
        raw = _packet(payload, os.environ.get("ITL_VIEWER_LIVE_TEXT") == "enrolled")
        if socket_path:
            with contextlib.suppress(OSError), socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sock:
                sock.setblocking(False)
                if _send_datagram(sock, socket_path, raw):
                    return True
        return bool(spool_path and _append_fallback(Path(spool_path), raw, max_spool_bytes))
    except (OSError, ValueError, TypeError, wire.ExportError):
        return False


class LoopMirror:
    """Keep fallback file I/O off the provider output reader. The queue is deliberately bounded."""

    def __init__(self):
        env = os.environ
        self.path = env.get("ITL_VIEWER_LIVE_SOCKET")
        self.spool = env.get("ITL_VIEWER_LIVE_SPOOL")
        self.limit = int(env.get("ITL_VIEWER_LIVE_MAX_SPOOL_BYTES") or 2097152)
        self.enrolled = env.get("ITL_VIEWER_LIVE_TEXT") == "enrolled"
        self.base = {
            "session": env.get("LOOP_TURN_SESSION"), "client": env.get("LOOP_TURN_CLIENT"),
            "step": env.get("ITL_VIEWER_LIVE_PHASE") or env.get("LOOP_TURN_KIND"),
            "run": env.get("ITL_VIEWER_LIVE_RUN") or os.path.basename(env.get("LOOP_CONDUCTOR", "")),
            "entry": env.get("ITL_VIEWER_LIVE_ENTRY"), "cause": env.get("ITL_VIEWER_LIVE_CAUSE"),
            "headless": True,
        }
        self.sock = None
        if self.path:
            with contextlib.suppress(OSError):
                self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
                self.sock.setblocking(False)
        self.pending = queue.Queue(maxsize=128)
        self.worker = None
        self.last_summary = None

    def _write(self):
        while (packet := self.pending.get()) is not None:
            if _protected_relay():
                packet = activity.packet(self.base)
            _append_fallback(Path(self.spool), packet, self.limit)

    def _emit(self, kind, who="agent", **fields):
        if _protected_relay():
            raw = activity.packet(self.base)
            if raw == self.last_summary:
                return
            self.last_summary = raw
        else:
            raw = _packet(dict(self.base, at=wire.utc_now_ms(), kind=kind, who=who, **fields), self.enrolled)
        if self.sock and _send_datagram(self.sock, self.path, raw):
            return
        if self.spool:
            if self.worker is None:
                self.worker = threading.Thread(target=self._write, daemon=True)
                self.worker.start()
            with contextlib.suppress(queue.Full):
                self.pending.put_nowait(raw)

    def accept(self, event):
        kind = event.get("type")
        if kind in ("assistant", "user"):
            blocks = (event.get("message") or {}).get("content") or []
            for block in blocks if isinstance(blocks, list) else []:
                if not isinstance(block, dict):
                    continue
                if kind == "user":
                    if block.get("type") == "tool_result" and block.get("is_error"):
                        self._emit("error")
                    continue
                who = "subagent" if event.get("parent_tool_use_id") else "agent"
                if block.get("type") == "tool_use":
                    self._emit("tool", who, tool=block.get("name"))
                elif block.get("type") == "text" and str(block.get("text") or "").strip():
                    self._emit("reply", who, text=block["text"])
        elif kind == "system" and event.get("subtype") == "compact_boundary":
            self._emit("compaction", "system")
        elif kind == "system" and event.get("subtype") == "task_notification":
            self._emit("tool", "system", tool="background-task")
        elif kind == "result":
            self._emit("lifecycle", is_error=bool(event.get("is_error")))

    def close(self):
        if self.sock:
            self.sock.close()
        if self.worker:
            with contextlib.suppress(queue.Full):
                self.pending.put_nowait(None)
            self.worker.join(timeout=0.02)


class LiveDgramReceiver:
    """Optional nonblocking Unix SOCK_DGRAM receiver for live agent-loop events."""

    def __init__(self, socket_path: Path) -> None:
        self.socket_path = Path(socket_path)
        self._sock: socket.socket | None = None

    def open(self) -> None:
        self.socket_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self.socket_path.exists():
            if not stat.S_ISSOCK(self.socket_path.lstat().st_mode):
                raise wire.ExportError("live socket location already holds another file")
            self.socket_path.unlink()
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        sock.bind(str(self.socket_path))
        sock.setblocking(False)
        self._sock = sock
        self._bound = self.socket_path.lstat()

    def drain(self, max_packets: int = 512) -> list[dict[str, Any]]:
        if self._sock is None:
            return []
        out: list[dict[str, Any]] = []
        for _ in range(max_packets):
            try:
                data = self._sock.recv(65536)
            except BlockingIOError:
                break
            except OSError:
                break
            for line in data.decode("utf-8", errors="replace").splitlines():
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                    if isinstance(obj, dict):
                        out.append(obj)
                except ValueError:
                    continue
        return out

    def close(self) -> None:
        if self._sock is not None:
            try:
                self._sock.close()
            finally:
                self._sock = None
            with contextlib.suppress(OSError):
                if os.path.samestat(self._bound, self.socket_path.lstat()):
                    self.socket_path.unlink()


@dataclasses.dataclass
class LiveCycleResult:
    status: str  # "emitted" | "noop" | "dry-run"
    batch_id: str | None = None
    seq_from: int | None = None
    seq_to: int | None = None
    active_legs: int = 0
    ingested_events: int = 0
    dropped_events_total: int = 0
    recovered_batches: list[str] = dataclasses.field(default_factory=list)
    notes: list[str] = dataclasses.field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "batchId": self.batch_id,
            "from": self.seq_from,
            "to": self.seq_to,
            "activeLegs": self.active_legs,
            "ingestedEvents": self.ingested_events,
            "droppedEventsTotal": self.dropped_events_total,
            "recoveredBatches": self.recovered_batches,
            "notes": self.notes,
        }


class LivePublisher:
    """
    Independent live-lane publisher.

    - Owns ONLY live.sqlite and R/ready/live/ (cannot touch records.sqlite!).
    - Joins ContinueRun and AgentLegStarted/AgentLegEnded by cause.
    - Persists an opaque 32-hex streamId per leg (supporting repeated sessions,
      simultaneous phases, and legs ending before their first manifest).
    - Cheap heartbeats: NO history traversal, NO git status, NO archive decompression.
    - Text mode disabled by default; enrolled mode applies factory redaction before clipping.
    """

    def __init__(
        self,
        *,
        repo_root: Path,
        outbox: _outbox.Outbox,
        live_store: _store.LiveStore,
        watcher_root: Path | None = None,
        spool_file: Path | None = None,
        dgram_receiver: LiveDgramReceiver | None = None,
        text_mode: str = "disabled",
        max_spool_bytes: int = 2 * 1024 * 1024,
        max_spool_age_seconds: int = 3600,
        allow_dev_only: bool = False,
        home_dir: str | None = None,
        factory_redactor: Any = None,
    ) -> None:
        if text_mode not in ("disabled", "enrolled"):
            raise wire.ValidationError(f"text_mode must be disabled|enrolled, got {text_mode!r}")
        self.repo_root = Path(repo_root).resolve()
        self.outbox = outbox
        self.store = live_store
        self.watcher_root = readers.resolve_watcher_root(self.repo_root, watcher_root)
        self.spool_file = Path(spool_file) if spool_file is not None else None
        self.dgram_receiver = dgram_receiver
        self.text_mode = text_mode
        self.max_spool_bytes = max_spool_bytes
        self.max_spool_age_seconds = max_spool_age_seconds
        self.allow_dev_only = allow_dev_only
        self.home_dir = home_dir
        self.factory_redactor = factory_redactor
        if self.text_mode == "enrolled" and self.factory_redactor is None:
            self.factory_redactor = _live_rules()
        self._continue_runs: dict[str, dict[str, Any]] = {}
        self.authority = ledger_reader.read_authority_snapshot(self.repo_root)
        self.ledger_path = self.authority.ledger_path

    def _read_watch_json(self, run_name: str) -> dict[str, Any]:
        for candidate in (
            self.watcher_root / "llm-dlc" / "loop-summaries" / f"single-{run_name}" / "watch.json",
            self.watcher_root / "llm-dlc" / "loop-summaries" / run_name / "watch.json",
        ):
            if candidate.is_file():
                try:
                    doc = json.loads(candidate.read_text("utf-8"))
                    if isinstance(doc, dict):
                        return doc
                except (OSError, ValueError):
                    pass
        return {}

    def _read_queue_lightweight(self) -> dict[str, Any] | None:
        """Cheap single-file read of queue.json (zero Git calls, zero archive decompression)."""
        q_path = self.watcher_root / "llm-dlc" / "loop-summaries" / "queue.json"
        if not q_path.is_file():
            return None
        try:
            import queue_state
            doc = json.loads(q_path.read_text("utf-8"))
            return queue_state.expand_reviews(doc) if isinstance(doc, dict) else None
        except (OSError, ValueError):
            return None

    def _sync_ledger_legs(
        self,
        *,
        now: str,
        dry_run: bool = False,
        scan_limit: int = 500,
    ) -> tuple[bool, list[str]]:
        """
        Scan ContinueRun, AgentLegStarted, and AgentLegEnded from read-only events.sqlite
        and join them by cause. Returns (roster_changed, notes).
        """
        notes: list[str] = []
        if not self.ledger_path or not self.ledger_path.exists():
            return False, notes

        stored_seq, _stored_eid = self.store.ledger_cursor()
        events, _anchor = ledger_reader.read_ledger_batch(
            self.ledger_path, after_seq=stored_seq, limit=scan_limit
        )
        if stored_seq and (not _anchor or _anchor["id"] != _stored_eid):
            raise wire.ExportError("live ledger position changed, reconcile before resuming")
        if not events:
            return False, notes

        roster_changed = False
        q_doc = self._read_queue_lightweight() or {}
        q_sessions = q_doc.get("sessions") if isinstance(q_doc.get("sessions"), dict) else {}

        for ev in events:
            kind = ev["kind"]
            payload = ev["payload"]

            if kind == "ContinueRun":
                cmd_id = str(payload.get("command") or "")
                inner = payload.get("payload") if isinstance(payload.get("payload"), dict) else {}
                if cmd_id:
                    if len(self._continue_runs) >= 1024:
                        self._continue_runs.pop(next(iter(self._continue_runs)))
                    self._continue_runs[cmd_id] = inner

            elif kind == "AgentLegStarted":
                cause = str(payload.get("cause") or payload.get("reservation") or "")
                if not cause:
                    continue
                run_name = str(payload.get("run") or "")
                cont = self._continue_runs.get(cause) or self._lookup_continue_run(
                    self.ledger_path, cause
                )
                entry_name = str(cont.get("entry") or run_name or "unknown")
                phase = str(cont.get("phase") or "domain")
                watch = self._read_watch_json(run_name) if run_name else {}
                if watch.get("launchIntent") not in (None, cause):
                    watch = {}
                if not dry_run:
                    for other in self.store.active_legs():
                        if (other["run_name"] == run_name and other["cause_id"].startswith("watcher:")):
                            self.store.end_leg(other["cause_id"], ended_at=now, status="superseded")
                session_id, started_at, time_source, client, model, effort = self._resolve_leg_metadata(
                    run_name=run_name,
                    entry_name=entry_name,
                    phase=phase,
                    watch=watch,
                    q_sessions=q_sessions,
                    fallback_at=now,
                )
                if not dry_run:
                    _leg, created = self.store.ensure_leg(
                        cause_id=cause,
                        run_name=run_name,
                        entry_name=entry_name,
                        phase=phase,
                        session_id=session_id,
                        client=client,
                        model=model,
                        effort=effort,
                        headless=bool(watch.get("headless", True)),
                        started_at=started_at,
                        time_source=time_source,
                        status="running",
                    )
                    if created:
                        roster_changed = True
                else:
                    roster_changed = True

            elif kind == "AgentLegEnded":
                cause = str(payload.get("cause") or "")
                if not cause:
                    continue
                run_name = str(payload.get("run") or "")
                if not dry_run:
                    # Handle leg ending even before its first manifest or if started was missed!
                    if self.store.get_leg_by_cause(cause) is None:
                        cont = self._continue_runs.get(cause) or self._lookup_continue_run(
                            self.ledger_path, cause
                        )
                        self.store.ensure_leg(
                            cause_id=cause,
                            run_name=run_name,
                            entry_name=str(cont.get("entry") or run_name or "unknown"),
                            phase=str(cont.get("phase") or "domain"),
                            session_id=None,
                            started_at=now,
                            time_source="observed",
                            status="running",
                        )
                    self.store.end_leg(
                        cause,
                        ended_at=now,
                        status=str(payload.get("outcome") or "ended"),
                    )
                roster_changed = True

        if not dry_run:
            self.store.set_ledger_cursor(
                ledger_seq=int(events[-1]["seq"]),
                ledger_event_id=str(events[-1]["id"]),
                writer_repository=self.authority.repository,
                writer_baseline=self.authority.baseline_oid,
                writer_journal=self.authority.journal_oid,
            )
        return roster_changed, notes

    def _lookup_continue_run(self, ledger_path: Path | None, command_id: str) -> dict[str, Any]:
        if ledger_path is None or not ledger_path.exists():
            return {}
        try:
            import writer_ledger  # noqa: E402

            with writer_ledger.Ledger(ledger_path, readonly=True) as ledger:
                cmd = ledger.command(command_id)
                if isinstance(cmd, dict) and isinstance(cmd.get("payload"), dict):
                    self._continue_runs[command_id] = cmd["payload"]
                    return cmd["payload"]
        except Exception:
            pass
        return {}

    def _resolve_leg_metadata(
        self,
        *,
        run_name: str,
        entry_name: str,
        phase: str,
        watch: dict[str, Any],
        q_sessions: dict[str, Any],
        fallback_at: str,
    ) -> tuple[str | None, str, str, str | None, str | None, str | None]:
        """Resolve session, controller vs observed timestamp, client, model, effort."""
        session_id: str | None = None
        started_at: str | None = None
        time_source = "observed"
        client: str | None = None
        model: str | None = None
        effort: str | None = None

        if isinstance(watch.get("session"), str) and watch["session"]:
            session_id = watch["session"]
        if isinstance(watch.get("startedAt"), str) and wire.is_iso_datetime(watch["startedAt"]):
            started_at = wire.format_protocol_ts(watch["startedAt"])
            time_source = "controller"
        elif isinstance(watch.get("started"), str) and wire.is_iso_datetime(watch["started"]):
            started_at = wire.format_protocol_ts(watch["started"])
            time_source = "controller"

        q_meta = watch.get("queue") if isinstance(watch.get("queue"), dict) else {}
        client = q_meta.get("client") or watch.get("client")
        model = q_meta.get("model") or watch.get("model")
        effort = q_meta.get("effort") or watch.get("effort")

        if started_at is None and isinstance(watch.get("loop"), dict) and wire.is_iso_datetime(watch["loop"].get("started") or ""):
            started_at = wire.format_protocol_ts(watch["loop"]["started"])
            time_source = "controller"

        # Cross-reference queue session table for worked entry/phase.
        best_started: str | None = None
        for sid, sdata in q_sessions.items():
            if not isinstance(sdata, dict):
                continue
            for w in sdata.get("worked") or []:
                if not isinstance(w, dict):
                    continue
                if phase == "final" and w.get("run") != run_name:
                    continue
                if w.get("entry") == entry_name and w.get("phase") == phase:
                    w_start = w.get("started")
                    if isinstance(w_start, str) and (best_started is None or w_start > best_started):
                        best_started = w_start
                        if session_id is None:
                            session_id = str(sid)
                        if client is None and sdata.get("client"):
                            client = str(sdata["client"])
        if started_at is None and best_started and wire.is_iso_datetime(best_started):
            started_at = wire.format_protocol_ts(best_started)
            time_source = "controller"

        return (
            session_id,
            started_at or fallback_at,
            time_source,
            str(client) if client else None,
            str(model) if model else None,
            str(effort) if effort else None,
        )

    def reconcile_watcher_legs(self, *, now: str, dry_run: bool = False) -> bool:
        """Reconcile active legs against watcher queue.json after restart (no Git traversal)."""
        q_doc = self._read_queue_lightweight()
        if not readers.valid_queue(q_doc):
            return False
        entries = list(q_doc["entries"])
        # A set-aside preparation may still be running or draining. Do not
        # synthesize ordinary phases from other set-aside entries.
        entries.extend(e for e in q_doc.get("deadLetter", []) if e["state"] == "queued" and e.get("preparation"))
        q_sessions = q_doc.get("sessions") if isinstance(q_doc.get("sessions"), dict) else {}
        active_queue: dict[tuple[str, str], str | None] = {}
        changed = False

        for e in entries:
            state = e.get("state")
            entry_name = str(e.get("name") or "")
            if not entry_name:
                continue
            prep = e.get("preparation") if isinstance(e.get("preparation"), dict) else {}
            early = ((state == "queued" and prep.get("state") == "running")
                     or (prep.get("draining") is True and prep.get("state") in ("cancelled", "stale")))
            if early:
                phase = "setup"
                run_name = str(prep.get("run") or "")
                if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,47}", run_name):
                    continue
            elif state in ("generate", "setup", "domain", "review", "final", "land"):
                phase = str(state)
                runs = e.get("runs") if isinstance(e.get("runs"), dict) else {}
                run_name = str(runs.get(phase) or entry_name)
            else:
                continue
            key = (entry_name, phase)
            active_queue[key] = run_name if early else None

            # A prior preparation can have used a different run for the same phase.
            existing_active = [
                leg
                for leg in self.store.active_legs()
                if (leg["entry_name"], leg["phase"]) == key and (not early or leg["run_name"] == run_name)
            ]
            if not existing_active:
                watch = self._read_watch_json(run_name)
                if early and (not watch or watch.get("name", run_name) != run_name):
                    continue
                if (watch.get("loop") or {}).get("ended"):
                    continue
                cause_id = watch.get("launchIntent") or f"watcher:{entry_name}:{phase}:{run_name}"
                if self.store.get_leg_by_cause(cause_id):
                    continue
                if not watch.get("launchIntent") and self.store.has_run(run_name):
                    continue
                sid, started_at, time_source, client, model, effort = self._resolve_leg_metadata(
                    run_name=run_name,
                    entry_name=entry_name,
                    phase=phase,
                    watch=watch,
                    # Never join an old attempt's shared session to this early run.
                    q_sessions={} if early else q_sessions,
                    fallback_at=now,
                )
                settings = readers._flatten_settings((prep if early else e).get("settings"))
                if phase == "final":
                    # Reconstruct the actual launch even if defaults have moved since the domain run.
                    ran = e.get("ranWith") if isinstance(e.get("ranWith"), dict) else {}
                    launch = ran.get("final") or ran.get("domain")
                    settings = readers._flatten_settings(launch.get("settings") if isinstance(launch, dict) else None)
                if early:
                    model = model or settings.get("setup")
                    client = client or settings.get("setupClient")
                    effort = effort or settings.get("setupEffort")
                    settings = {}  # domain defaults cannot stand in for setup
                if model is None:
                    model = settings.get(f"{phase}.model") or settings.get("model")
                if effort is None:
                    effort = settings.get(f"{phase}.effort") or settings.get("effort")
                if client is None:
                    client = settings.get(f"{phase}.client") or settings.get("client")
                if not dry_run:
                    _leg, created = self.store.ensure_leg(
                        cause_id=cause_id,
                        run_name=run_name,
                        entry_name=entry_name,
                        phase=phase,
                        session_id=sid,
                        client=client,
                        model=model,
                        effort=effort,
                        headless=bool(watch.get("headless", False)),
                        started_at=started_at,
                        time_source=time_source,
                        status="running",
                    )
                    if created:
                        changed = True
                else:
                    changed = True

        # End watcher-synthesized legs that are no longer running in queue.json.
        for leg in self.store.active_legs():
            if not leg["cause_id"].startswith(("watcher:", "local:")):
                continue
            watch = self._read_watch_json(leg["run_name"])
            key = (leg["entry_name"], leg["phase"])
            if (key not in active_queue or active_queue[key] not in (None, leg["run_name"])
                    or (watch.get("loop") or {}).get("ended")):
                if not dry_run:
                    self.store.end_leg(leg["cause_id"], ended_at=now, status="ended")
                changed = True
        return changed

    def _read_fallback(self):
        """Read complete records. Only a committed live transaction advances the durable cursor."""
        path = self.spool_file
        if path is None or not path.is_file() or path.is_symlink():
            return [], None
        with path.open("rb") as fh:
            st = os.fstat(fh.fileno())
            cursor = self.store.get_meta_json("fallback_cursor", {})
            identity = [st.st_dev, st.st_ino]
            offset = cursor.get("offset", 0) if identity == cursor.get("file") else 0
            if st.st_size < offset:
                offset = 0
            fh.seek(offset)
            raw = fh.read(max(self.max_spool_bytes, 65536))
        complete = raw[:raw.rfind(b"\n") + 1]
        events = []
        for line in complete.splitlines():
            try:
                obj = json.loads(line)
            except (UnicodeError, ValueError):
                continue
            if isinstance(obj, dict):
                events.append(obj)
        owned = (bool(events) and all(e.get("mirror") == "itl-viewer-mirror/1" for e in events)
                 and (offset == 0 or cursor.get("owned")))
        return events, {"file": identity, "offset": offset + len(complete),
                        "owned": owned or (not raw and bool(offset) and cursor.get("owned", False))}

    def _release_fallback(self, cursor):
        # Swap the fully consumed mirror for a fresh inode. A writer holding the old
        # file checks its identity under the same lock before appending.
        if not cursor or not cursor["owned"]:
            return
        path = self.spool_file
        try:
            with path.open("rb") as fh:
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                st = os.fstat(fh.fileno())
                if ([st.st_dev, st.st_ino] != cursor["file"] or st.st_size != cursor["offset"]
                        or not os.path.samestat(st, path.lstat())):
                    return
                with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
                    pass
                try:
                    os.replace(tmp.name, path)
                finally:
                    Path(tmp.name).unlink(missing_ok=True)
        except OSError:
            pass  # The next tick resumes at the durable cursor.

    def ingest_raw_event(
        self,
        raw: dict[str, Any],
        *,
        now: str | None = None,
        dry_run: bool = False,
    ) -> dict[str, Any] | None:
        """
        Normalize a raw mirrored agent event into a v2 log-event and enqueue it into
        the bounded live spool. Maintains per-leg 1-based display positions across drops.
        """
        if protected(self.repo_root):
            return None  # No stream, leg, message or display sequence for private activity.
        ts = now or wire.utc_now_ms()
        raw_at = raw.get("at")
        if isinstance(raw_at, str) and wire.is_iso_datetime(raw_at):
            ev_at = wire.format_protocol_ts(raw_at)
        else:
            ev_at = ts

        if raw.get("kind") not in ("tool", "error", "compaction", "reply", "input", "lifecycle"):
            return None
        # Resolve target leg by streamId, cause, or (run/entry/session).
        leg: dict[str, Any] | None = None
        if isinstance(raw.get("streamId"), str):
            leg = self.store.get_leg_by_stream(raw["streamId"])
        if leg is None and isinstance(raw.get("cause"), str) and raw["cause"]:
            leg = self.store.get_leg_by_cause(raw["cause"])
        if leg is None and not raw.get("cause"):
            # Older producers carry a conductor folder, sometimes with the single- prefix.
            run_name = raw.get("run") or raw.get("entry")
            matches = [row for row in self.store.active_legs() if
                       (run_name and run_name in (row["run_name"], "single-" + row["run_name"], row["entry_name"]))
                       or (not run_name and raw.get("session") and row["session_id"] == raw["session"])]
            if len(matches) == 1:
                leg = matches[0]
            elif len(matches) > 1:
                return None
        if leg is None:
            # Find or create a leg for this run/session combination.
            cause_id = str(
                raw.get("cause")
                or f"channel:{raw.get('run') or raw.get('entry') or 'adhoc'}:{raw.get('session') or 'unknown'}:{raw.get('phase') or raw.get('step') or 'domain'}"
            )
            if not dry_run:
                leg, _ = self.store.ensure_leg(
                    cause_id=cause_id,
                    run_name=str(raw.get("run") or raw.get("entry") or "adhoc"),
                    entry_name=str(raw.get("entry") or raw.get("run") or "adhoc"),
                    phase=str(raw.get("phase") or raw.get("step") or "domain"),
                    session_id=str(raw["session"]) if raw.get("session") else None,
                    client=str(raw["client"]) if raw.get("client") else None,
                    model=str(raw["model"]) if raw.get("model") else None,
                    effort=str(raw["effort"]) if raw.get("effort") else None,
                    headless=bool(raw.get("headless", True)),
                    started_at=ev_at,
                    time_source="observed",
                    status="running" if raw.get("cause") and not str(raw["cause"]).startswith("local:") else "observed",
                )
            else:
                stream_id = wire.sha256_hex(
                    f"itl-live-leg/1\0{self.store.epoch}\0{cause_id}".encode("utf-8")
                )[:32]
                leg = {
                    "stream_id": stream_id,
                    "session_id": raw.get("session") or "unknown",
                    "phase": raw.get("phase") or raw.get("step"),
                    "headless": bool(raw.get("headless", True)),
                    "next_display_seq": 1,
                }

        stream_id = str(leg["stream_id"])
        session_str = str(raw.get("session") or leg.get("session_id") or f"leg-{stream_id[:12]}")
        raw_kind = str(raw.get("kind") or "")
        who_raw = raw.get("who")
        who = str(who_raw) if isinstance(who_raw, str) and who_raw else "agent"
        if who not in ("user", "agent", "system") and not who.startswith("subagent"):
            who = "agent"

        step_val = raw.get("step") or raw.get("phase") or leg.get("phase")
        step = str(step_val) if step_val else None
        headless = bool(raw.get("headless", leg.get("headless", True)))

        kind: str
        tool_cat: str | None = None
        text_val: str = ""

        if raw_kind == "tool":
            kind = "tool"
            tool_cat = allowlist_tool_category(raw.get("tool") or raw.get("tool_name"))
            text_val = ""
        elif raw_kind == "error":
            kind = "error"
            tool_cat = allowlist_tool_category(raw.get("tool") or raw.get("tool_name")) if (raw.get("tool") or raw.get("tool_name")) else None
            text_val = "Tool error"
        elif raw_kind == "compaction":
            kind = "compaction"
            who = "system"
            text_val = "Context compacted"
        elif raw_kind == "reply":
            kind = "reply"
            if self.text_mode == "enrolled" and isinstance(raw.get("text"), str) and raw["text"].strip():
                safe_text, suppressed = sanitize_enrolled_live_text(
                    raw["text"],
                    home_dir=self.home_dir,
                    factory_redactor=self.factory_redactor,
                )
                if suppressed or safe_text is None:
                    text_val = "[suppressed]"
                else:
                    text_val = safe_text
            else:
                # Text disabled by default: lifecycle marker only, zero free-form model output.
                text_val = "Completed reply"
        elif raw_kind == "input":
            kind = "input"
            who = "user"
            if (
                self.text_mode == "enrolled"
                and raw.get("approvedTask") is True
                and isinstance(raw.get("text"), str)
                and raw["text"].strip()
            ):
                safe_text, suppressed = sanitize_enrolled_live_text(
                    raw["text"],
                    home_dir=self.home_dir,
                    factory_redactor=self.factory_redactor,
                )
                text_val = "[suppressed]" if (suppressed or safe_text is None) else safe_text
            else:
                text_val = "Task started"
        elif raw_kind == "lifecycle":
            # Map lifecycle status into error or reply lifecycle event.
            if raw.get("is_error"):
                kind = "error"
                text_val = "Turn ended with error"
            else:
                kind = "reply"
                text_val = "Turn completed"
        else:
            # Ignore unknown/private event types (e.g., private thinking/reasoning blocks).
            return None

        if dry_run:
            display_seq = int(leg.get("next_display_seq", 1))
        else:
            display_seq = self.store.allocate_display_seq(stream_id, dropped=False)

        ev_data: dict[str, Any] = {
            "streamId": stream_id,
            "session": session_str,
            "seq": display_seq,
            "at": ev_at,
            "kind": kind,
            "who": who,
            "text": text_val,
            "tool": tool_cat,
            "arg": None,  # Strict v2 narrowing: log-event.arg MUST be null!
            "step": step,
            "headless": headless,
        }
        ev_key = f"{stream_id}#{display_seq}"
        wire.validate_live_key("log-event", ev_key, ev_data)
        wire.validator().validate_element("log-event", ev_data, forbid_dev_only=not self.allow_dev_only)
        wire.assert_no_secrets(ev_data, label=f"log-event/{ev_key}")

        if not dry_run:
            self.store.enqueue_spool_event(
                event_type="log-event",
                event_key=ev_key,
                payload=ev_data,
                observed_at=ev_at,
                stream_id=stream_id,
                display_seq=display_seq,
                max_spool_bytes=self.max_spool_bytes,
                max_spool_age_seconds=self.max_spool_age_seconds,
            )
        return ev_data

    def build_live_state(
        self,
        *,
        as_of: str,
        recent_jobs: Sequence[str] = (),
    ) -> dict[str, Any]:
        """Build a cheap v2 live-state roster from live.sqlite legs and lightweight queue.json."""
        if protected(self.repo_root):
            return activity.state(as_of, [leg["phase"] for leg in self.store.active_legs()])
        q_doc = self._read_queue_lightweight() or {}
        entries = [e for e in (q_doc.get("entries") or []) if isinstance(e, dict)
                   and not (isinstance(e.get("intake"), dict) and e["intake"].get("pending"))]
        fam = q_doc.get("families") if isinstance(q_doc.get("families"), dict) else {}
        hold_raw = q_doc.get("hold") if isinstance(q_doc.get("hold"), dict) else None
        hold_out = (
            {"since": str(hold_raw["since"]), "reason": "held"}
            if hold_raw and hold_raw.get("since")
            else None
        )
        landings_raw = q_doc.get("landings") if isinstance(q_doc.get("landings"), dict) else {}

        running_out: list[dict[str, Any]] = []
        for leg in self.store.active_legs():
            item: dict[str, Any] = {
                "streamId": leg["stream_id"],
                "entry": leg["entry_name"],
                "phase": leg["phase"],
                "session": leg["session_id"],
                "client": leg["client"],
                "model": leg["model"],
                "effort": leg["effort"],
                "since": leg["started_at"],
                "headless": bool(leg["headless"]),
            }
            if self.allow_dev_only:
                item["run"] = leg["run_name"]
            running_out.append(item)

        queued_entries = [e for e in entries if e.get("state") == "queued"]
        active_fam = fam.get("active") if isinstance(fam.get("active"), str) else None
        queued_fams = {
            readers._family_of(e)
            for e in entries
            if readers._is_unfinished(e) and readers._family_of(e) != active_fam
        }

        state_obj: dict[str, Any] = {
            "asOf": as_of,
            "hold": hold_out,
            "turn": {
                "family": active_fam,
                "since": fam.get("since"),
            },
            "running": running_out,
            "queued": len(queued_entries),
            "queuedFamilies": len(queued_fams),
            "lastLanding": {
                "at": landings_raw.get("at"),
                "run": landings_raw.get("run"),
                "n": int(landings_raw.get("n") or 0),
            },
            "recentJobs": [str(j) for j in list(recent_jobs)[:5]],
        }
        redacted, _ = wire.redact_payload(state_obj, home=self.home_dir)
        return redacted

    def run_once(
        self,
        *,
        source_sha: str | None = None,
        emit_heartbeat: bool = True,
        extra_events: Sequence[dict[str, Any]] = (),
        recent_jobs: Sequence[str] = (),
        dry_run: bool = False,
        now: str | None = None,
        before_rename_hook: Callable[[Path], None] | None = None,
        after_rename_hook: Callable[[Path], None] | None = None,
    ) -> LiveCycleResult:
        """
        Execute one independent live-lane tick:
        1. Recover unmaterialized prepared live batches.
        2. Sync ContinueRun/AgentLegStarted/AgentLegEnded from read-only ledger.
        3. Reconcile against lightweight watcher queue.json.
        4. Drain nonblocking socket & spool file events.
        5. Enqueue live-state roster (first tick, leg transition, or heartbeat).
        6. Flush into one atomic 'live' batch (live-state and log-event ordered together!).
        """
        ts = now or wire.utc_now_ms()
        notes: list[str] = []
        recovered: list[str] = []
        # Recovery can make a retained batch public before we build this tick's heartbeat.
        if protected(self.repo_root) and self.outbox.repo_root != self.repo_root:
            raise wire.OutboxConflictError("outbox authority does not match the protected repository")
        if not dry_run:
            recovered = self.outbox.recover_pending(
                self.store,
                now=ts,
                before_rename_hook=before_rename_hook,
                after_rename_hook=after_rename_hook,
            )

        roster_changed, ledger_notes = self._sync_ledger_legs(now=ts, dry_run=dry_run)
        notes.extend(ledger_notes)
        if self.reconcile_watcher_legs(now=ts, dry_run=dry_run):
            roster_changed = True

        # Drain incoming normalized agent events from nonblocking local channels.
        incoming, cursor = self._read_fallback()
        if self.dgram_receiver is not None and not dry_run:
            incoming.extend(self.dgram_receiver.drain())
        incoming.extend(extra_events)

        if protected(self.repo_root):
            # A protected tick never replays old log events, even when a fallback
            # or SQLite spool was populated by an earlier, unrestricted relay.
            phases = [leg["phase"] for leg in self.store.active_legs()]
            if not phases:
                phases = list(activity.fresh_phases(incoming, ts, self.max_spool_age_seconds))
            data = activity.state(ts, phases)
            if dry_run:
                return LiveCycleResult(status="dry-run", notes=notes)
            at = wire.format_protocol_ts(data["asOf"])
            with self.store.transaction() as db:
                if cursor is not None:
                    self.store._set_meta_json(db, "fallback_cursor", cursor)
                batch = None
                if data != self.store.get_meta_json("neutral_heartbeat"):
                    batch = self.store.commit_live_items(
                        items=[wire.BatchItem(type="live-state", key="live", at=at, data=data)],
                        source_sha=None, source_at=at, now=ts)
                    self.store._set_meta_json(db, "neutral_heartbeat", data)
            self._release_fallback(cursor)
            if not batch:
                return LiveCycleResult(status="noop", recovered_batches=recovered, notes=notes)
            self.outbox.materialize_batch(
                batch, before_rename_hook=before_rename_hook, after_rename_hook=after_rename_hook)
            self.store.mark_batch_ready(batch.batch_id, at=ts)
            return LiveCycleResult(status="emitted", batch_id=batch.batch_id, seq_from=batch.seq_from,
                                   seq_to=batch.seq_to, recovered_batches=recovered, notes=notes)

        with (contextlib.nullcontext() if dry_run else self.store.transaction()) as db:
            ingested = 0
            for raw_ev in incoming:
                if self.ingest_raw_event(raw_ev, now=ts, dry_run=dry_run) is not None:
                    ingested += 1

            first_roster = self.store.get_meta("last_heartbeat_at") is None
            should_emit_roster = first_roster or roster_changed or emit_heartbeat or ingested > 0

            if dry_run:
                return LiveCycleResult(
                    status="dry-run",
                    active_legs=len(self.store.active_legs()),
                    ingested_events=ingested,
                    dropped_events_total=self.store.spool_stats()["droppedEventsTotal"],
                    notes=notes,
                )

            if should_emit_roster:
                live_state = self.build_live_state(as_of=ts, recent_jobs=recent_jobs)
                self.store.enqueue_spool_event(
                    event_type="live-state",
                    event_key="live",
                    payload=live_state,
                    observed_at=ts,
                    max_spool_bytes=self.max_spool_bytes,
                    max_spool_age_seconds=self.max_spool_age_seconds,
                )
                with self.store.transaction() as db:
                    self.store._set_meta(db, "last_heartbeat_at", ts)

            batch = self.store.flush_spool_batch(
                source_sha=source_sha,
                source_at=ts,
                allow_dev_only=self.allow_dev_only,
                now=ts,
            )
            if cursor is not None:
                self.store._set_meta_json(db, "fallback_cursor", cursor)
        self._release_fallback(cursor)
        if batch is None:
            return LiveCycleResult(
                status="noop",
                active_legs=len(self.store.active_legs()),
                ingested_events=ingested,
                dropped_events_total=self.store.spool_stats()["droppedEventsTotal"],
                recovered_batches=recovered,
                notes=notes,
            )

        self.outbox.materialize_batch(
            batch,
            before_rename_hook=before_rename_hook,
            after_rename_hook=after_rename_hook,
        )
        self.store.mark_batch_ready(batch.batch_id, at=ts)
        return LiveCycleResult(
            status="emitted",
            batch_id=batch.batch_id,
            seq_from=batch.seq_from,
            seq_to=batch.seq_to,
            active_legs=len(self.store.active_legs()),
            ingested_events=ingested,
            dropped_events_total=self.store.spool_stats()["droppedEventsTotal"],
            recovered_batches=recovered,
            notes=notes,
        )
