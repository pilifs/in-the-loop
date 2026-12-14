"""Independent live-lane publisher, leg tracker, nonblocking local channel, and text redaction."""

from __future__ import annotations

import dataclasses
import json
import os
import re
import socket
from pathlib import Path
from typing import Any, Callable, Sequence

from . import ledger_reader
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
        redacted, _count = wire.redact_text(
            text, home=home_dir, factory_redactor=factory_redactor
        )
    except Exception:
        # Suppress uncertain text whenever redaction cannot complete cleanly.
        return None, True

    # Reject if any secret or uncertain redaction marker remains after redaction.
    if wire.find_secrets_in_text(redacted):
        return None, True
    for pat in _SUPPRESS_PATTERNS:
        if pat.search(redacted):
            return None, True
    return _clip_one_line(redacted, LIVE_TEXT_MAX), False


def send_live_event_nonblocking(
    payload: dict[str, Any],
    *,
    socket_path: str | Path | None = None,
    spool_path: str | Path | None = None,
    max_spool_bytes: int = 2 * 1024 * 1024,
) -> bool:
    """
    Best-effort nonblocking mirror helper for agent loops.
    A missing, slow, or full relay can NEVER stall or raise into the caller.
    """
    sent = False
    raw = (wire.canonical_json(payload) + "\n").encode("utf-8")

    if socket_path:
        try:
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
            try:
                sock.setblocking(False)
                sock.sendto(raw[:65000], str(socket_path))
                sent = True
            finally:
                sock.close()
        except OSError:
            pass

    if spool_path:
        try:
            sp = Path(spool_path)
            sp.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(str(sp), os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NONBLOCK, 0o600)
            try:
                st = os.fstat(fd)
                if st.st_size + len(raw) <= max_spool_bytes:
                    os.write(fd, raw)
                    sent = True
            finally:
                os.close(fd)
        except OSError:
            pass

    return sent


class LiveDgramReceiver:
    """Optional nonblocking Unix SOCK_DGRAM receiver for live agent-loop events."""

    def __init__(self, socket_path: Path) -> None:
        self.socket_path = Path(socket_path)
        self._sock: socket.socket | None = None

    def open(self) -> None:
        self.socket_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self.socket_path.exists():
            try:
                self.socket_path.unlink()
            except OSError:
                pass
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        sock.bind(str(self.socket_path))
        sock.setblocking(False)
        self._sock = sock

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
        if self.socket_path.exists():
            try:
                self.socket_path.unlink()
            except OSError:
                pass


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
        self._spool_offset = 0
        self._spool_inode: int | None = None
        self._continue_runs: dict[str, dict[str, Any]] = {}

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
            doc = json.loads(q_path.read_text("utf-8"))
            return doc if isinstance(doc, dict) else None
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
        auth = ledger_reader.read_authority_snapshot(self.repo_root)
        if not auth.configured or auth.ledger_path is None:
            return False, notes

        stored_seq, _stored_eid = self.store.ledger_cursor()
        events, _anchor = ledger_reader.read_ledger_batch(
            auth.ledger_path, after_seq=stored_seq, limit=scan_limit
        )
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
                    self._continue_runs[cmd_id] = inner

            elif kind == "AgentLegStarted":
                cause = str(payload.get("cause") or payload.get("reservation") or "")
                if not cause:
                    continue
                run_name = str(payload.get("run") or "")
                cont = self._continue_runs.get(cause) or self._lookup_continue_run(
                    auth.ledger_path, cause
                )
                entry_name = str(cont.get("entry") or run_name or "unknown")
                phase = str(cont.get("phase") or "domain")
                watch = self._read_watch_json(run_name) if run_name else {}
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
                            auth.ledger_path, cause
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
                writer_repository=auth.repository,
                writer_baseline=auth.baseline_oid,
                writer_journal=auth.journal_oid,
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

        # Cross-reference queue session table for worked entry/phase.
        best_started: str | None = None
        for sid, sdata in q_sessions.items():
            if not isinstance(sdata, dict):
                continue
            for w in sdata.get("worked") or []:
                if not isinstance(w, dict):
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
        if q_doc is None:
            return False
        entries = [e for e in (q_doc.get("entries") or []) if isinstance(e, dict)]
        q_sessions = q_doc.get("sessions") if isinstance(q_doc.get("sessions"), dict) else {}
        active_queue_keys: set[tuple[str, str]] = set()
        changed = False

        for e in entries:
            state = e.get("state")
            if state not in ("generate", "setup", "domain", "review", "land"):
                continue
            entry_name = str(e.get("name") or "")
            if not entry_name:
                continue
            phase = str(state)
            active_queue_keys.add((entry_name, phase))
            runs = e.get("runs") if isinstance(e.get("runs"), dict) else {}
            run_name = str(runs.get(phase) or entry_name)

            # Check if an active ledger leg already covers this (entry, phase).
            existing_active = [
                leg
                for leg in self.store.active_legs()
                if leg["entry_name"] == entry_name and leg["phase"] == phase
            ]
            if not existing_active:
                cause_id = f"watcher:{entry_name}:{phase}:{run_name}"
                watch = self._read_watch_json(run_name)
                sid, started_at, time_source, client, model, effort = self._resolve_leg_metadata(
                    run_name=run_name,
                    entry_name=entry_name,
                    phase=phase,
                    watch=watch,
                    q_sessions=q_sessions,
                    fallback_at=now,
                )
                settings = readers._flatten_settings(e.get("settings"))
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
            if leg["cause_id"].startswith("watcher:") and (leg["entry_name"], leg["phase"]) not in active_queue_keys:
                if not dry_run:
                    self.store.end_leg(leg["cause_id"], ended_at=now, status="ended")
                changed = True
        return changed

    def _drain_spool_file(self) -> list[dict[str, Any]]:
        if self.spool_file is None or not self.spool_file.is_file():
            return []
        try:
            st = self.spool_file.stat()
        except OSError:
            return []
        if self._spool_inode != st.st_ino or st.st_size < self._spool_offset:
            self._spool_inode = st.st_ino
            self._spool_offset = 0
        if st.st_size == self._spool_offset:
            return []
        with self.spool_file.open("rb") as fh:
            fh.seek(self._spool_offset)
            chunk = fh.read()
        last_nl = chunk.rfind(b"\n")
        if last_nl == -1:
            return []
        complete = chunk[: last_nl + 1]
        self._spool_offset += len(complete)
        events: list[dict[str, Any]] = []
        for line in complete.decode("utf-8", errors="replace").split("\n")[:-1]:
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
                if isinstance(obj, dict):
                    events.append(obj)
            except ValueError:
                continue
        return events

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
        ts = now or wire.utc_now_ms()
        raw_at = raw.get("at")
        if isinstance(raw_at, str) and wire.is_iso_datetime(raw_at):
            ev_at = wire.format_protocol_ts(raw_at)
        else:
            ev_at = ts

        # Resolve target leg by streamId, cause, or (run/entry/session).
        leg: dict[str, Any] | None = None
        if isinstance(raw.get("streamId"), str):
            leg = self.store.get_leg_by_stream(raw["streamId"])
        if leg is None and isinstance(raw.get("cause"), str) and raw["cause"]:
            leg = self.store.get_leg_by_cause(raw["cause"])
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
                    time_source="controller" if raw.get("at") else "observed",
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
        q_doc = self._read_queue_lightweight() or {}
        entries = [e for e in (q_doc.get("entries") or []) if isinstance(e, dict)]
        fam = q_doc.get("families") if isinstance(q_doc.get("families"), dict) else {}
        hold_raw = q_doc.get("hold") if isinstance(q_doc.get("hold"), dict) else None
        hold_out = (
            {"since": str(hold_raw["since"]), "reason": str(hold_raw.get("reason") or "")}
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
        if not dry_run:
            recovered = self.outbox.recover_pending(
                self.store,
                before_rename_hook=before_rename_hook,
                after_rename_hook=after_rename_hook,
            )

        roster_changed, ledger_notes = self._sync_ledger_legs(now=ts, dry_run=dry_run)
        notes.extend(ledger_notes)
        if self.reconcile_watcher_legs(now=ts, dry_run=dry_run):
            roster_changed = True

        # Drain incoming normalized agent events from nonblocking local channels.
        incoming: list[dict[str, Any]] = list(extra_events)
        if self.dgram_receiver is not None:
            incoming.extend(self.dgram_receiver.drain())
        incoming.extend(self._drain_spool_file())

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
