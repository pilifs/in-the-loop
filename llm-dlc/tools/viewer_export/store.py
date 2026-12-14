"""Transactional per-lane SQLite state stores with single-active-sequencer locking."""

from __future__ import annotations

import contextlib
import dataclasses
import fcntl
import json
import os
import sqlite3
from pathlib import Path
from typing import Any, Iterator, Sequence

from . import wire

STORE_SCHEMA_VERSION = 1


def _connect(path: Path, *, readonly: bool = False) -> sqlite3.Connection:
    if readonly:
        if not path.exists():
            raise FileNotFoundError(str(path))
        conn = sqlite3.connect(
            f"file:{path}?mode=ro",
            uri=True,
            timeout=10,
            isolation_level=None,
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only=ON")
        return conn
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    conn = sqlite3.connect(path, timeout=30, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=FULL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def ensure_state_root_safe(state_root: Path, repo_root: Path | None = None) -> Path:
    """Verify the state root sits outside the repository checkout and writer backup tree."""
    resolved = Path(state_root).expanduser().resolve()
    if repo_root is not None:
        repo_res = Path(repo_root).expanduser().resolve()
        try:
            resolved.relative_to(repo_res)
            raise wire.ValidationError(
                f"state root {resolved} must be outside repository {repo_res}"
            )
        except ValueError:
            pass
        if "itl-writer-v1" in resolved.parts:
            raise wire.ValidationError(
                f"state root {resolved} must be outside the writer backup tree"
            )
    return resolved


class _LaneLock:
    """Non-blocking exclusive flock ensuring at most one active sequencer per lane."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._fd: int | None = None

    def acquire(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd = os.open(str(self.path), os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            os.close(fd)
            raise wire.LaneLockError(
                f"another active sequencer already holds {self.path}"
            ) from exc
        except Exception:
            os.close(fd)
            raise
        os.ftruncate(fd, 0)
        os.write(fd, f"{os.getpid()}\n".encode("ascii"))
        self._fd = fd

    def release(self) -> None:
        if self._fd is not None:
            try:
                fcntl.flock(self._fd, fcntl.LOCK_UN)
            finally:
                os.close(self._fd)
                self._fd = None


@dataclasses.dataclass(frozen=True)
class StoredBatch:
    batch_id: str
    lane: str
    kind: str
    epoch: str
    previous: str | None
    seq_from: int
    seq_to: int
    source_sha: str | None
    source_at: str
    coverage: dict[str, str] | None
    manifest_bytes: bytes
    state: str
    created_at: str
    materialized_at: str | None
    reclaimed_at: str | None
    segments: tuple[wire.PreparedSegment, ...]
    owner: str
    blocked: bool


class _BaseLaneStore:
    lane: str = ""

    def __init__(
        self,
        state_root: Path,
        environment: str,
        epoch: str,
        *,
        readonly: bool = False,
        repo_root: Path | None = None,
    ) -> None:
        wire.validate_slug(environment, label="environment")
        wire.validate_epoch(epoch)
        self.state_root = ensure_state_root_safe(state_root, repo_root)
        self.environment = environment
        self.epoch = epoch
        self.readonly = readonly
        self.dir = self.state_root / environment / epoch
        self.owner = wire.sha256_hex(str(self.dir).encode())
        self.db_path = self.dir / f"{self.lane}.sqlite"
        self._lock = _LaneLock(self.dir / f"{self.lane}.lock")
        self.db: sqlite3.Connection | None = None

    def open(self) -> None:
        if self.db is not None:
            return
        if not self.readonly:
            self._lock.acquire()
        try:
            self.db = _connect(self.db_path, readonly=self.readonly)
            if not self.readonly:
                self._init_schema()
        except Exception:
            self.close()
            raise

    def close(self) -> None:
        if self.db is not None:
            try:
                self.db.close()
            finally:
                self.db = None
        self._lock.release()

    def __enter__(self) -> Any:
        self.open()
        return self

    def __exit__(self, *_args: Any) -> None:
        self.close()

    def _init_schema(self) -> None:
        raise NotImplementedError

    @contextlib.contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        if self.readonly:
            raise wire.ExportError(f"{self.lane} store opened read-only")
        assert self.db is not None
        if self.db.in_transaction:
            # Operations on the same lane join the enclosing unit of work.
            yield self.db
            return
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield self.db
            self.db.execute("COMMIT")
        except BaseException:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            raise

    def get_meta(self, key: str, default: str | None = None) -> str | None:
        assert self.db is not None
        row = self.db.execute("SELECT v FROM meta WHERE k=?", (key,)).fetchone()
        return row["v"] if row is not None else default

    def get_meta_json(self, key: str, default: Any = None) -> Any:
        raw = self.get_meta(key)
        return json.loads(raw) if raw is not None else default

    def _set_meta(self, db: sqlite3.Connection, key: str, value: str | None) -> None:
        if value is None:
            db.execute("DELETE FROM meta WHERE k=?", (key,))
        else:
            db.execute(
                "INSERT INTO meta(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v",
                (key, value),
            )

    def _set_meta_json(self, db: sqlite3.Connection, key: str, value: Any) -> None:
        self._set_meta(db, key, None if value is None else wire.canonical_json(value))

    def _persist_batch(
        self,
        db: sqlite3.Connection,
        batch: wire.PreparedBatch,
        *,
        created_at: str,
    ) -> None:
        db.execute(
            """
            INSERT INTO batches(
                batch_id, kind, previous_batch_id, seq_from, seq_to,
                source_sha, source_at, coverage_json, manifest_bytes,
                state, created_at, materialized_at, reclaimed_at
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                batch.batch_id,
                batch.kind,
                batch.previous,
                batch.seq_from,
                batch.seq_to,
                batch.source["sha"],
                batch.source["at"],
                None if batch.coverage is None else wire.canonical_json(batch.coverage),
                batch.manifest_bytes,
                "prepared",
                created_at,
                None,
                None,
            ),
        )
        for idx, seg in enumerate(batch.segments):
            db.execute(
                """
                INSERT INTO batch_segments(
                    batch_id, idx, rel_path, seg_type, seq_from, seq_to,
                    row_count, byte_count, sha256, content_bytes
                ) VALUES(?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    batch.batch_id,
                    idx,
                    seg.path,
                    seg.type,
                    seg.seq_from,
                    seg.seq_to,
                    seg.count,
                    seg.bytes,
                    seg.sha256,
                    seg.content,
                ),
            )

    def _row_to_batch(self, row: sqlite3.Row, *, load_segments: bool = True) -> StoredBatch:
        assert self.db is not None
        segs: list[wire.PreparedSegment] = []
        if load_segments:
            seg_rows = self.db.execute(
                """
                SELECT rel_path, seg_type, seq_from, seq_to, row_count, byte_count, sha256, content_bytes
                FROM batch_segments WHERE batch_id=? ORDER BY idx
                """,
                (row["batch_id"],),
            ).fetchall()
            for sr in seg_rows:
                segs.append(
                    wire.PreparedSegment(
                        path=sr["rel_path"],
                        type=sr["seg_type"],
                        seq_from=sr["seq_from"],
                        seq_to=sr["seq_to"],
                        count=sr["row_count"],
                        bytes=sr["byte_count"],
                        sha256=sr["sha256"],
                        content=bytes(sr["content_bytes"]) if sr["content_bytes"] is not None else b"",
                    )
                )
        return StoredBatch(
            batch_id=row["batch_id"],
            lane=self.lane,
            kind=row["kind"],
            epoch=self.epoch,
            previous=row["previous_batch_id"],
            seq_from=row["seq_from"],
            seq_to=row["seq_to"],
            source_sha=row["source_sha"],
            source_at=row["source_at"],
            coverage=json.loads(row["coverage_json"]) if row["coverage_json"] else None,
            manifest_bytes=bytes(row["manifest_bytes"]),
            state=row["state"],
            created_at=row["created_at"],
            materialized_at=row["materialized_at"],
            reclaimed_at=row["reclaimed_at"],
            segments=tuple(segs),
            owner=self.owner,
            blocked=bool(load_segments and self.lane == "records" and self.publication_blocked()),
        )

    def get_batch(self, batch_id: str, *, load_segments: bool = True) -> StoredBatch | None:
        assert self.db is not None
        row = self.db.execute("SELECT * FROM batches WHERE batch_id=?", (batch_id,)).fetchone()
        return self._row_to_batch(row, load_segments=load_segments) if row is not None else None

    def list_batches(
        self, *, states: Sequence[str] | None = None, load_segments: bool = False
    ) -> list[StoredBatch]:
        assert self.db is not None
        if states:
            placeholders = ",".join("?" for _ in states)
            rows = self.db.execute(
                f"SELECT * FROM batches WHERE state IN ({placeholders}) ORDER BY seq_from",
                tuple(states),
            ).fetchall()
        else:
            rows = self.db.execute("SELECT * FROM batches ORDER BY seq_from").fetchall()
        return [self._row_to_batch(r, load_segments=load_segments) for r in rows]

    def mark_batch_ready(self, batch_id: str, *, at: str | None = None) -> None:
        ts = at or wire.utc_now_ms()
        with self.transaction() as db:
            db.execute(
                "UPDATE batches SET state='ready', materialized_at=? WHERE batch_id=? AND state='prepared'",
                (ts, batch_id),
            )

    def mark_batch_reclaimed(self, batch_id: str, *, at: str | None = None) -> None:
        ts = at or wire.utc_now_ms()
        with self.transaction() as db:
            db.execute(
                "UPDATE batches SET state='reclaimed', reclaimed_at=? WHERE batch_id=? AND state='ready'",
                (ts, batch_id),
            )
            db.execute(
                "UPDATE batch_segments SET content_bytes=X'' WHERE batch_id=?",
                (batch_id,),
            )

    def record_receipt(
        self,
        *,
        destination: str,
        batch_id: str,
        through_seq: int,
        status: str,
        accepted_at: str,
        raw_bytes: bytes,
        recorded_at: str | None = None,
    ) -> bool:
        """Persist an accepted receipt. Returns True if newly recorded, False if identical."""
        digest = wire.sha256_hex(raw_bytes)
        raw_text = raw_bytes.decode("utf-8")
        ts = recorded_at or wire.utc_now_ms()
        with self.transaction() as db:
            existing = db.execute(
                "SELECT receipt_sha256, through_seq, status FROM receipts WHERE destination=? AND batch_id=?",
                (destination, batch_id),
            ).fetchone()
            if existing is not None:
                if (
                    existing["receipt_sha256"] != digest
                    or existing["through_seq"] != through_seq
                    or existing["status"] != status
                ):
                    raise wire.ReceiptError(
                        f"conflicting receipt for {destination}/{self.lane}/{batch_id}"
                    )
                return False
            db.execute(
                """
                INSERT INTO receipts(
                    destination, batch_id, through_seq, status, accepted_at,
                    receipt_sha256, raw_json, recorded_at
                ) VALUES(?,?,?,?,?,?,?,?)
                """,
                (destination, batch_id, through_seq, status, accepted_at, digest, raw_text, ts),
            )
            if self.lane == "records":
                pending = self.get_meta_json("pending_coverage", None)
                if (pending and pending.get("batchId") == batch_id
                        and set(self.destinations()) <= self.receipts_for_batch(batch_id).keys()):
                    self._set_meta(db, "pending_coverage", None)
            return True

    def receipts_for_batch(self, batch_id: str) -> dict[str, dict[str, Any]]:
        assert self.db is not None
        rows = self.db.execute(
            "SELECT * FROM receipts WHERE batch_id=? ORDER BY destination",
            (batch_id,),
        ).fetchall()
        return {r["destination"]: dict(r) for r in rows}

    def receipt_summary(self, destinations: Sequence[str]) -> dict[str, dict[str, Any]]:
        assert self.db is not None
        summary: dict[str, dict[str, Any]] = {}
        for dest in sorted(set(destinations)):
            row = self.db.execute(
                """
                SELECT COUNT(*) AS count, MAX(through_seq) AS through, MAX(accepted_at) AS last_accepted
                FROM receipts WHERE destination=?
                """,
                (dest,),
            ).fetchone()
            summary[dest] = {
                "batches": int(row["count"] or 0),
                "through": int(row["through"]) if row["through"] is not None else 0,
                "lastAcceptedAt": row["last_accepted"],
            }
        return summary

    def sequence_bounds(self) -> tuple[int | None, int | None]:
        assert self.db is not None
        row = self.db.execute(
            "SELECT MIN(seq_from) AS first_seq, MAX(seq_to) AS last_seq FROM batches"
        ).fetchone()
        return (
            int(row["first_seq"]) if row["first_seq"] is not None else None,
            int(row["last_seq"]) if row["last_seq"] is not None else None,
        )

    def pending_bytes(self) -> int:
        assert self.db is not None
        row = self.db.execute(
            """
            SELECT COALESCE(SUM(bs.byte_count), 0) AS seg_bytes,
                   COALESCE(SUM(LENGTH(b.manifest_bytes)), 0) AS man_bytes
            FROM batches b
            LEFT JOIN batch_segments bs ON bs.batch_id = b.batch_id
            WHERE b.state IN ('prepared', 'ready')
            """
        ).fetchone()
        # Avoid double-counting manifest_bytes across multiple segments:
        man_row = self.db.execute(
            "SELECT COALESCE(SUM(LENGTH(manifest_bytes)), 0) AS m FROM batches WHERE state IN ('prepared', 'ready')"
        ).fetchone()
        return int(row["seg_bytes"] or 0) + int(man_row["m"] or 0)


# ---- Records Lane Store -----------------------------------------------------


@dataclasses.dataclass(frozen=True)
class IndexedRecord:
    type: str
    key: str
    data: dict[str, Any]
    logical_hash: str
    origin: str  # "seed" | "incremental"
    source_sha: str | None
    observed_at: str
    updated_seq: int


class RecordsStore(_BaseLaneStore):
    """Transactional local state store exclusively for the records lane."""

    lane = "records"

    def _init_schema(self) -> None:
        assert self.db is not None
        self.db.executescript(
            """
            CREATE TABLE IF NOT EXISTS meta(
                k TEXT PRIMARY KEY,
                v TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS records(
                type TEXT NOT NULL,
                key TEXT NOT NULL,
                data_json TEXT NOT NULL,
                logical_hash TEXT NOT NULL,
                origin TEXT NOT NULL,
                source_sha TEXT,
                observed_at TEXT NOT NULL,
                updated_seq INTEGER NOT NULL,
                PRIMARY KEY(type, key)
            );
            CREATE INDEX IF NOT EXISTS records_by_type ON records(type);
            CREATE TABLE IF NOT EXISTS dirty(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kind TEXT NOT NULL,
                target TEXT NOT NULL,
                detail_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(kind, target)
            );
            CREATE TABLE IF NOT EXISTS batches(
                batch_id TEXT PRIMARY KEY,
                kind TEXT NOT NULL,
                previous_batch_id TEXT,
                seq_from INTEGER NOT NULL,
                seq_to INTEGER NOT NULL,
                source_sha TEXT,
                source_at TEXT NOT NULL,
                coverage_json TEXT,
                manifest_bytes BLOB NOT NULL,
                state TEXT NOT NULL,
                created_at TEXT NOT NULL,
                materialized_at TEXT,
                reclaimed_at TEXT
            );
            CREATE TABLE IF NOT EXISTS batch_segments(
                batch_id TEXT NOT NULL REFERENCES batches(batch_id),
                idx INTEGER NOT NULL,
                rel_path TEXT NOT NULL,
                seg_type TEXT NOT NULL,
                seq_from INTEGER NOT NULL,
                seq_to INTEGER NOT NULL,
                row_count INTEGER NOT NULL,
                byte_count INTEGER NOT NULL,
                sha256 TEXT NOT NULL,
                content_bytes BLOB NOT NULL,
                PRIMARY KEY(batch_id, idx)
            );
            CREATE TABLE IF NOT EXISTS receipts(
                destination TEXT NOT NULL,
                batch_id TEXT NOT NULL REFERENCES batches(batch_id),
                through_seq INTEGER NOT NULL,
                status TEXT NOT NULL,
                accepted_at TEXT NOT NULL,
                receipt_sha256 TEXT NOT NULL,
                raw_json TEXT NOT NULL,
                recorded_at TEXT NOT NULL,
                PRIMARY KEY(destination, batch_id)
            );
            CREATE TABLE IF NOT EXISTS trace_destinations(
                destination TEXT PRIMARY KEY, session_id TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS destinations_by_session ON trace_destinations(session_id);
            CREATE TABLE IF NOT EXISTS session_usage(
                session_id TEXT NOT NULL,
                bucket_key TEXT NOT NULL,
                api_calls REAL NOT NULL,
                tool_calls REAL NOT NULL,
                input_tokens REAL NOT NULL,
                output_tokens REAL NOT NULL,
                cache_read REAL NOT NULL,
                cache_write REAL NOT NULL,
                exact INTEGER NOT NULL,
                PRIMARY KEY(session_id, bucket_key)
            );
            CREATE INDEX IF NOT EXISTS session_usage_bucket ON session_usage(bucket_key);
            CREATE TABLE IF NOT EXISTS file_cursors(
                path TEXT PRIMARY KEY,
                inode INTEGER NOT NULL,
                size INTEGER NOT NULL,
                offset INTEGER NOT NULL,
                state_json TEXT NOT NULL
            );
            """
        )

    def is_initialized(self) -> bool:
        return self.get_meta("seed_id") is not None

    def next_seq(self) -> int:
        raw = self.get_meta("next_seq")
        return int(raw) if raw is not None else 1

    def last_batch_id(self) -> str | None:
        return self.get_meta("last_batch_id")

    def coverage(self) -> dict[str, str]:
        return self.get_meta_json("coverage_json", wire.default_coverage("unavailable"))

    def destinations(self) -> list[str]:
        return list(self.get_meta_json("destinations_json", []))

    def set_destinations(self, destinations: Sequence[str]) -> None:
        clean = sorted(set(wire.validate_slug(d, label="destination") for d in destinations))
        with self.transaction() as db:
            self._set_meta_json(db, "destinations_json", clean)

    def paused_reason(self) -> str | None:
        return self.get_meta("paused_reason")

    def set_paused(self, reason: str | None) -> None:
        with self.transaction() as db:
            self._set_meta(db, "paused_reason", reason)

    def publication_blocked(self) -> bool:
        decision = self.get_meta_json("coverage_decision", None)
        if decision and (decision["expires"] <= wire.utc_now_ms() or set(self.destinations()) != {"dev"}):
            return True
        return bool(self.shadow_mode() or self.paused_reason() or self.get_meta("needs_reanchor") == "1")

    def shadow_mode(self) -> bool:
        return self.get_meta("shadow_mode", "0") == "1"

    def set_shadow_mode(self, enabled: bool) -> None:
        with self.transaction() as db:
            self._set_meta(db, "shadow_mode", "1" if enabled else "0")

    def baseline_identity(self) -> dict[str, Any] | None:
        repo = self.get_meta("writer_repository")
        base = self.get_meta("writer_baseline")
        journal = self.get_meta("writer_journal")
        if repo is None and base is None and journal is None:
            return None
        return {
            "repository": repo,
            "baseline": base,
            "journal": journal,
        }

    def ledger_cursor(self) -> tuple[int, str | None]:
        seq = int(self.get_meta("ledger_seq", "0") or "0")
        ev = self.get_meta("ledger_event_id")
        return seq, ev

    def source_pin(self) -> dict[str, str | None]:
        return {
            "sha": self.get_meta("source_pin_sha"),
            "at": self.get_meta("source_pin_at"),
        }

    def adopt_seed(
        self,
        seed: wire.SeedData,
        *,
        destinations: Sequence[str] = (),
        accept_incomplete: bool = False,
        allow_dev_only: bool = False,
        now: str | None = None,
    ) -> tuple[StoredBatch, bool]:
        """
        Adopt C's verified private seed in one SQLite transaction.

        Returns (snapshot_batch, newly_adopted).
        - Same seed_id and epoch on retry -> no-op (returns existing snapshot batch, False).
        - Different seed_id in an initialized epoch -> raises OutboxConflictError.
        """
        if seed.epoch != self.epoch:
            raise wire.OutboxConflictError(
                f"seed epoch {seed.epoch} does not match store epoch {self.epoch}"
            )
        clean_dests = sorted(set(wire.validate_slug(d, label="destination") for d in destinations))
        ts = now or wire.utc_now_ms()

        with self.transaction() as db:
            existing_seed_id = self.get_meta("seed_id")
            if existing_seed_id is not None:
                if existing_seed_id != seed.seed_id:
                    raise wire.OutboxConflictError(
                        f"epoch {self.epoch} is already initialized with seed {existing_seed_id}, "
                        f"cannot adopt different seed {seed.seed_id}"
                    )
                if accept_incomplete:
                    self._set_meta(db, "shadow_mode", "0")
                if clean_dests:
                    merged = sorted(set(self.destinations()) | set(clean_dests))
                    self._set_meta_json(db, "destinations_json", merged)
                snap_id = self.get_meta("snapshot_batch_id")
                assert snap_id is not None
                row = db.execute("SELECT * FROM batches WHERE batch_id=?", (snap_id,)).fetchone()
                assert row is not None
                return self._row_to_batch(row, load_segments=row["state"] != "reclaimed"), False

            items = [
                wire.BatchItem(
                    type=r.type,
                    key=r.key,
                    at=seed.source["at"],
                    data=r.data,
                )
                for r in seed.rows
            ]
            prepared = wire.prepare_batch(
                epoch=self.epoch,
                lane="records",
                kind="snapshot",
                source=seed.source,
                coverage=seed.coverage,
                previous=None,
                start_seq=1,
                items=items,
                forbid_dev_only=not allow_dev_only,
            )

            self._set_meta(db, "schema_version", str(STORE_SCHEMA_VERSION))
            self._set_meta(db, "stream", wire.STREAM)
            self._set_meta(db, "schema", wire.SCHEMA)
            self._set_meta(db, "epoch", self.epoch)
            self._set_meta(db, "environment", self.environment)
            self._set_meta(db, "seed_id", seed.seed_id)
            self._set_meta(db, "seed_source_sha", seed.source["sha"])
            self._set_meta(db, "seed_source_at", seed.source["at"])
            self._set_meta(db, "source_pin_sha", seed.source["sha"])
            self._set_meta(db, "source_pin_at", seed.source["at"])
            self._set_meta_json(db, "coverage_json", seed.coverage)
            self._set_meta_json(db, "destinations_json", clean_dests)
            self._set_meta(
                db,
                "shadow_mode",
                "1" if (seed.incomplete and not accept_incomplete) else "0",
            )
            if seed.resume is not None:
                self._set_meta(db, "writer_repository", seed.resume["repository"])
                self._set_meta(db, "writer_baseline", seed.resume["baseline"])
                self._set_meta(db, "writer_journal", seed.resume["journal"])
                self._set_meta(db, "ledger_seq", str(seed.resume["eventSeq"]))
                self._set_meta(db, "ledger_event_id", seed.resume["eventId"])
                self._set_meta(db, "needs_reanchor", "0")
            else:
                self._set_meta(db, "ledger_seq", "0")
                self._set_meta(db, "ledger_event_id", None)
                self._set_meta(db, "needs_reanchor", "1")
                self._set_meta(
                    db,
                    "paused_reason",
                    "seed has resume=null (offline inspection only); re-anchor and reconcile before continuous publication",
                )

            for idx, r in enumerate(seed.rows, start=1):
                db.execute(
                    """
                    INSERT INTO records(type, key, data_json, logical_hash, origin, source_sha, observed_at, updated_seq)
                    VALUES(?,?,?,?,?,?,?,?)
                    """,
                    (
                        r.type,
                        r.key,
                        wire.canonical_json(r.data),
                        r.logical_hash,
                        "seed",
                        seed.source["sha"],
                        seed.source["at"],
                        idx,
                    ),
                )

            self._persist_batch(db, prepared, created_at=ts)
            self._set_meta(db, "snapshot_batch_id", prepared.batch_id)
            self._set_meta(db, "last_batch_id", prepared.batch_id)
            self._set_meta(db, "next_seq", str(prepared.seq_to + 1))

            # Queue initial runtime reconciliation work so work in progress at the cut survives.
            db.execute(
                """
                INSERT OR IGNORE INTO dirty(kind, target, detail_json, created_at)
                VALUES('runtime', 'initial-cut', '{}', ?)
                """,
                (ts,),
            )

        stored = self.get_batch(prepared.batch_id, load_segments=True)
        assert stored is not None
        return stored, True

    # ---- Indexed record queries ---------------------------------------------

    def get_record(self, row_type: str, key: str) -> IndexedRecord | None:
        assert self.db is not None
        row = self.db.execute(
            "SELECT * FROM records WHERE type=? AND key=?", (row_type, key)
        ).fetchone()
        if row is None:
            return None
        return IndexedRecord(
            type=row["type"],
            key=row["key"],
            data=json.loads(row["data_json"]),
            logical_hash=row["logical_hash"],
            origin=row["origin"],
            source_sha=row["source_sha"],
            observed_at=row["observed_at"],
            updated_seq=row["updated_seq"],
        )

    def list_records(self, row_type: str | None = None) -> list[IndexedRecord]:
        assert self.db is not None
        if row_type is not None:
            rows = self.db.execute(
                "SELECT * FROM records WHERE type=? ORDER BY key", (row_type,)
            ).fetchall()
        else:
            rows = self.db.execute("SELECT * FROM records ORDER BY type, key").fetchall()
        return [
            IndexedRecord(
                type=r["type"],
                key=r["key"],
                data=json.loads(r["data_json"]),
                logical_hash=r["logical_hash"],
                origin=r["origin"],
                source_sha=r["source_sha"],
                observed_at=r["observed_at"],
                updated_seq=r["updated_seq"],
            )
            for r in rows
        ]

    def record_counts(self) -> dict[str, int]:
        assert self.db is not None
        rows = self.db.execute("SELECT type, COUNT(*) AS n FROM records GROUP BY type").fetchall()
        return {r["type"]: int(r["n"]) for r in rows}

    # ---- Durable dirty work & cursor progression ----------------------------

    def record_scan_progress(
        self,
        *,
        ledger_seq: int,
        ledger_event_id: str | None,
        writer_journal: str | None = None,
        dirty_items: Sequence[tuple[str, str, dict[str, Any]]] = (),
        now: str | None = None,
    ) -> None:
        """Persist scanned ledger position + event ID together with durable invalidations."""
        ts = now or wire.utc_now_ms()
        with self.transaction() as db:
            self._set_meta(db, "ledger_seq", str(ledger_seq))
            self._set_meta(db, "ledger_event_id", ledger_event_id)
            if writer_journal is not None:
                self._set_meta(db, "writer_journal", writer_journal)
            for kind, target, detail in dirty_items:
                db.execute(
                    """
                    INSERT INTO dirty(kind, target, detail_json, created_at)
                    VALUES(?,?,?,?)
                    ON CONFLICT(kind, target) DO UPDATE SET
                        detail_json=excluded.detail_json,
                        created_at=excluded.created_at
                    """,
                    (kind, target, wire.canonical_json(detail), ts),
                )

    def list_dirty(self) -> list[dict[str, Any]]:
        assert self.db is not None
        rows = self.db.execute("SELECT * FROM dirty ORDER BY id").fetchall()
        return [
            {
                "id": int(r["id"]),
                "kind": r["kind"],
                "target": r["target"],
                "detail": json.loads(r["detail_json"]),
                "createdAt": r["created_at"],
            }
            for r in rows
        ]

    def clear_dirty(self, dirty_ids: Sequence[int]) -> None:
        if not dirty_ids:
            return
        with self.transaction() as db:
            placeholders = ",".join("?" for _ in dirty_ids)
            db.execute(f"DELETE FROM dirty WHERE id IN ({placeholders})", tuple(dirty_ids))

    def reanchor(
        self,
        *,
        repository: str,
        baseline: str,
        journal: str,
        ledger_seq: int,
        ledger_event_id: str | None,
        clear_pause: bool = True,
    ) -> None:
        with self.transaction() as db:
            self._set_meta(db, "writer_repository", repository)
            self._set_meta(db, "writer_baseline", baseline)
            self._set_meta(db, "writer_journal", journal)
            self._set_meta(db, "ledger_seq", str(ledger_seq))
            self._set_meta(db, "ledger_event_id", ledger_event_id)
            self._set_meta(db, "needs_reanchor", "0")
            if clear_pause:
                self._set_meta(db, "paused_reason", None)

    # ---- Incremental change application & batch preparation -----------------

    def apply_changes(
        self,
        *,
        source: dict[str, Any],
        coverage: dict[str, str],
        upserts: Sequence[tuple[str, str, dict[str, Any], str]] = (),
        complete_types: Sequence[str] = (),
        allow_seed_prune_types: Sequence[str] = (),
        explicit_deletions: Sequence[tuple[str, str, str]] = (),
        clear_dirty_ids: Sequence[int] = (),
        update_source_pin: bool = False,
        allow_dev_only: bool = False,
        now: str | None = None,
    ) -> StoredBatch | None:
        """
        Diff incoming records against persisted logical hashes in ONE transaction,
        emit a 'changes' batch only for actually changed/deleted keys, and persist
        recovery bytes + cursor/progress together.

        Invariants enforced:
        - Asserts one unique value per (type, key) before diffing (no arbitrary last value).
        - Zero events emitted on unchanged replay (compares logical_hash).
        - Never infers deletions from incomplete coverage or partial row sets.
        - Preserves origin='seed' rows unless explicitly deleted or type is in allow_seed_prune_types.
        - Checks oversize rows BEFORE allocating sequence numbers.
        """
        if not self.is_initialized():
            raise wire.ExportError("records store is not initialized; run init --seed first")
        validated_source = wire.validate_source(source, allow_null_sha=False)
        validated_coverage = wire.validate_coverage(coverage)
        ts = now or wire.utc_now_ms()

        complete_set = set(complete_types)
        prune_seed_set = set(allow_seed_prune_types)
        for t in complete_set:
            if t not in wire.RECORD_TYPE_SET:
                raise wire.ValidationError(f"unknown complete_type: {t!r}")
            if validated_coverage[t] != "complete":
                raise wire.ValidationError(
                    f"cannot diff {t!r} as complete inventory while coverage[{t!r}]={validated_coverage[t]!r}"
                )

        # Enforce uniqueness across all incoming upserts and deletions BEFORE diffing.
        wire.assert_unique_keys((t, k) for t, k, _d, _at in upserts)
        wire.assert_unique_keys((t, k) for t, k, _at in explicit_deletions)
        upsert_keys = {(t, k) for t, k, _d, _at in upserts}
        for t, k, _at in explicit_deletions:
            if (t, k) in upsert_keys:
                raise wire.CollisionError(f"key {t}/{k} present in both upserts and deletions")
            if validated_coverage[t] != "complete":
                raise wire.ValidationError(
                    f"cannot emit deletion for {t}/{k} while coverage[{t!r}]={validated_coverage[t]!r}"
                )

        with self.transaction() as db:
            # Only a complete inventory needs every key of a type. A targeted session
            # correction should not read unrelated history.
            existing: dict[tuple[str, str], tuple[str, str]] = {}
            for kind in complete_set:
                for row in db.execute("SELECT key,logical_hash,origin FROM records WHERE type=?", (kind,)):
                    existing[(kind, row["key"])] = (row["logical_hash"], row["origin"])
            targeted = upsert_keys | {(t, k) for t, k, _at in explicit_deletions}
            for kind, key in targeted:
                if kind not in complete_set:
                    previous = db.execute("SELECT logical_hash,origin FROM records WHERE type=? AND key=?",
                                          (kind, key)).fetchone()
                    if previous:
                        existing[(kind, key)] = (previous["logical_hash"], previous["origin"])

            batch_items: list[wire.BatchItem] = []
            record_writes: list[tuple[str, str, dict[str, Any], str, str]] = []
            record_deletes: list[tuple[str, str]] = []

            for row_type, key, data, item_at in upserts:
                wire.validate_record_key(row_type, key, data)
                lh = wire.logical_hash(data)
                prev = existing.get((row_type, key))
                if prev is not None and prev[0] == lh:
                    continue
                batch_items.append(
                    wire.BatchItem(type=row_type, key=key, at=item_at, data=data)
                )
                record_writes.append((row_type, key, data, lh, item_at))

            # Complete-inventory deletions (never on partial/unavailable types; preserve seed unless allowed).
            for row_type in sorted(complete_set):
                for (et, ek), (_eh, origin) in sorted(existing.items()):
                    if et != row_type:
                        continue
                    if (et, ek) in upsert_keys:
                        continue
                    if origin == "seed" and row_type not in prune_seed_set:
                        continue
                    batch_items.append(
                        wire.BatchItem(
                            type=et, key=ek, at=validated_source["at"], deleted=True
                        )
                    )
                    record_deletes.append((et, ek))

            # Explicit targeted deletions.
            deleted_set = set(record_deletes)
            for row_type, key, del_at in explicit_deletions:
                if (row_type, key) not in existing or (row_type, key) in deleted_set:
                    continue
                batch_items.append(
                    wire.BatchItem(type=row_type, key=key, at=del_at, deleted=True)
                )
                record_deletes.append((row_type, key))
                deleted_set.add((row_type, key))

            if clear_dirty_ids:
                placeholders = ",".join("?" for _ in clear_dirty_ids)
                db.execute(f"DELETE FROM dirty WHERE id IN ({placeholders})", tuple(clear_dirty_ids))

            if self.coverage() != validated_coverage:
                self._set_meta_json(db, "pending_coverage", dict(coverage=validated_coverage, since=ts,
                                                               watermark=self.next_seq()-1))
            self._set_meta_json(db, "coverage_json", validated_coverage)
            if update_source_pin:
                self._set_meta(db, "source_pin_sha", validated_source["sha"])
                self._set_meta(db, "source_pin_at", validated_source["at"])

            if not batch_items:
                return None

            start_seq = self.next_seq()
            prev_batch_id = self.last_batch_id()
            # Prepare and validate (including oversize check) BEFORE mutating records/next_seq.
            prepared = wire.prepare_batch(
                epoch=self.epoch,
                lane="records",
                kind="changes",
                source=validated_source,
                coverage=validated_coverage,
                previous=prev_batch_id,
                start_seq=start_seq,
                items=batch_items,
                forbid_dev_only=not allow_dev_only,
            )

            if pending := self.get_meta_json("pending_coverage", None):
                if not pending.get("batchId"):
                    self._set_meta_json(db, "pending_coverage", dict(pending, batchId=prepared.batch_id))
            # Map each (type, key) to its allocated sequence number.
            ordered_items = sorted(batch_items, key=lambda it: wire.utf8_row_sort_key(it.type, it.key))
            seq_by_key = {(it.type, it.key): start_seq + i for i, it in enumerate(ordered_items)}

            for row_type, key, data, lh, item_at in record_writes:
                db.execute(
                    """
                    INSERT INTO records(type, key, data_json, logical_hash, origin, source_sha, observed_at, updated_seq)
                    VALUES(?,?,?,?,?,?,?,?)
                    ON CONFLICT(type, key) DO UPDATE SET
                        data_json=excluded.data_json,
                        logical_hash=excluded.logical_hash,
                        origin='incremental',
                        source_sha=excluded.source_sha,
                        observed_at=excluded.observed_at,
                        updated_seq=excluded.updated_seq
                    """,
                    (
                        row_type,
                        key,
                        wire.canonical_json(data),
                        lh,
                        "incremental",
                        validated_source["sha"],
                        item_at,
                        seq_by_key[(row_type, key)],
                    ),
                )

            for row_type, key in record_deletes:
                db.execute("DELETE FROM records WHERE type=? AND key=?", (row_type, key))

            self._persist_batch(db, prepared, created_at=ts)
            self._set_meta(db, "last_batch_id", prepared.batch_id)
            self._set_meta(db, "next_seq", str(prepared.seq_to + 1))

        stored = self.get_batch(prepared.batch_id, load_segments=True)
        assert stored is not None
        return stored

    # ---- Usage-day session contribution index & file cursors ----------------

    def replace_destinations(self, entries: dict[str, list[str]], *, reset=False):
        with self.transaction() as db:
            if reset:
                db.execute("DELETE FROM trace_destinations")
            for sid, names in entries.items():
                db.execute("DELETE FROM trace_destinations WHERE session_id=?", (sid,))
                db.executemany("INSERT INTO trace_destinations VALUES (?,?)", ((n, sid) for n in set(names)))

    def sessions_for_destinations(self, names):
        assert self.db is not None
        return {row[0] for name in names for row in self.db.execute(
            "SELECT session_id FROM trace_destinations WHERE destination=?", (name,))}

    def replace_session_usage(
        self, session_id: str, buckets: Sequence[dict[str, Any]]
    ) -> set[str]:
        """Update a session's usage-day contributions and return all affected bucket keys (old + new)."""
        affected: set[str] = set()
        with self.transaction() as db:
            old_rows = db.execute(
                "SELECT bucket_key FROM session_usage WHERE session_id=?",
                (session_id,),
            ).fetchall()
            for r in old_rows:
                affected.add(r["bucket_key"])
            db.execute("DELETE FROM session_usage WHERE session_id=?", (session_id,))
            for b in buckets:
                bk = b["bucket_key"]
                affected.add(bk)
                db.execute(
                    """
                    INSERT INTO session_usage(
                        session_id, bucket_key, api_calls, tool_calls,
                        input_tokens, output_tokens, cache_read, cache_write, exact
                    ) VALUES(?,?,?,?,?,?,?,?,?)
                    """,
                    (
                        session_id,
                        bk,
                        float(b["apiCalls"]),
                        float(b["toolCalls"]),
                        float(b["input"]),
                        float(b["output"]),
                        float(b["cacheRead"]),
                        float(b["cacheWrite"]),
                        1 if b["exact"] else 0,
                    ),
                )
        return affected

    def aggregate_usage_buckets(self, bucket_keys: Sequence[str]) -> dict[str, dict[str, Any] | None]:
        """Aggregate usage-day payloads for the given bucket keys (None when a bucket is now empty)."""
        assert self.db is not None
        out: dict[str, dict[str, Any] | None] = {}
        for bk in sorted(set(bucket_keys)):
            row = self.db.execute(
                """
                SELECT COUNT(*) AS n,
                       SUM(api_calls) AS api_calls,
                       SUM(tool_calls) AS tool_calls,
                       SUM(input_tokens) AS input_tokens,
                       SUM(output_tokens) AS output_tokens,
                       SUM(cache_read) AS cache_read,
                       SUM(cache_write) AS cache_write,
                       MIN(exact) AS exact
                FROM session_usage WHERE bucket_key=?
                """,
                (bk,),
            ).fetchone()
            if not row or int(row["n"] or 0) == 0:
                out[bk] = None
                continue
            date, model, effort = bk.split("|", 2)
            out[bk] = {
                "date": date,
                "model": model,
                "effort": effort,
                "apiCalls": int(round(float(row["api_calls"] or 0.0))),
                "toolCalls": int(round(float(row["tool_calls"] or 0.0))),
                "tokens": {
                    "input": int(round(float(row["input_tokens"] or 0.0))),
                    "output": int(round(float(row["output_tokens"] or 0.0))),
                    "cacheRead": int(round(float(row["cache_read"] or 0.0))),
                    "cacheWrite": int(round(float(row["cache_write"] or 0.0))),
                },
                "exact": bool(row["exact"]),
            }
        return out

    def get_file_cursor(self, path: str) -> dict[str, Any] | None:
        assert self.db is not None
        row = self.db.execute("SELECT * FROM file_cursors WHERE path=?", (path,)).fetchone()
        if row is None:
            return None
        return {
            "path": row["path"],
            "inode": int(row["inode"]),
            "size": int(row["size"]),
            "offset": int(row["offset"]),
            "state": json.loads(row["state_json"]),
        }

    def set_file_cursor(
        self, path: str, *, inode: int, size: int, offset: int, state: dict[str, Any]
    ) -> None:
        with self.transaction() as db:
            db.execute(
                """
                INSERT INTO file_cursors(path, inode, size, offset, state_json)
                VALUES(?,?,?,?,?)
                ON CONFLICT(path) DO UPDATE SET
                    inode=excluded.inode,
                    size=excluded.size,
                    offset=excluded.offset,
                    state_json=excluded.state_json
                """,
                (path, inode, size, offset, wire.canonical_json(state)),
            )


# ---- Live Lane Store --------------------------------------------------------


class LiveStore(_BaseLaneStore):
    """Independent transactional SQLite state store exclusively for the live lane."""

    lane = "live"

    def _init_schema(self) -> None:
        assert self.db is not None
        self.db.executescript(
            """
            CREATE TABLE IF NOT EXISTS meta(
                k TEXT PRIMARY KEY,
                v TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS legs(
                cause_id TEXT PRIMARY KEY,
                stream_id TEXT UNIQUE NOT NULL,
                run_name TEXT NOT NULL,
                entry_name TEXT NOT NULL,
                phase TEXT NOT NULL,
                session_id TEXT,
                client TEXT,
                model TEXT,
                effort TEXT,
                headless INTEGER NOT NULL,
                started_at TEXT NOT NULL,
                time_source TEXT NOT NULL,
                ended_at TEXT,
                status TEXT NOT NULL,
                next_display_seq INTEGER NOT NULL,
                dropped_events INTEGER NOT NULL DEFAULT 0
            );
            CREATE INDEX IF NOT EXISTS legs_status ON legs(status);
            CREATE INDEX IF NOT EXISTS legs_session ON legs(session_id);
            CREATE TABLE IF NOT EXISTS live_spool(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_type TEXT NOT NULL,
                event_key TEXT NOT NULL,
                stream_id TEXT,
                display_seq INTEGER,
                observed_at TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                byte_len INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS batches(
                batch_id TEXT PRIMARY KEY,
                kind TEXT NOT NULL,
                previous_batch_id TEXT,
                seq_from INTEGER NOT NULL,
                seq_to INTEGER NOT NULL,
                source_sha TEXT,
                source_at TEXT NOT NULL,
                coverage_json TEXT,
                manifest_bytes BLOB NOT NULL,
                state TEXT NOT NULL,
                created_at TEXT NOT NULL,
                materialized_at TEXT,
                reclaimed_at TEXT
            );
            CREATE TABLE IF NOT EXISTS batch_segments(
                batch_id TEXT NOT NULL REFERENCES batches(batch_id),
                idx INTEGER NOT NULL,
                rel_path TEXT NOT NULL,
                seg_type TEXT NOT NULL,
                seq_from INTEGER NOT NULL,
                seq_to INTEGER NOT NULL,
                row_count INTEGER NOT NULL,
                byte_count INTEGER NOT NULL,
                sha256 TEXT NOT NULL,
                content_bytes BLOB NOT NULL,
                PRIMARY KEY(batch_id, idx)
            );
            CREATE TABLE IF NOT EXISTS receipts(
                destination TEXT NOT NULL,
                batch_id TEXT NOT NULL REFERENCES batches(batch_id),
                through_seq INTEGER NOT NULL,
                status TEXT NOT NULL,
                accepted_at TEXT NOT NULL,
                receipt_sha256 TEXT NOT NULL,
                raw_json TEXT NOT NULL,
                recorded_at TEXT NOT NULL,
                PRIMARY KEY(destination, batch_id)
            );
            """
        )
        with self.transaction() as db:
            if self.get_meta("schema_version") is None:
                self._set_meta(db, "schema_version", str(STORE_SCHEMA_VERSION))
                self._set_meta(db, "stream", wire.STREAM)
                self._set_meta(db, "schema", wire.SCHEMA)
                self._set_meta(db, "epoch", self.epoch)
                self._set_meta(db, "environment", self.environment)
                self._set_meta(db, "next_seq", "1")
                self._set_meta(db, "ledger_seq", "0")
                self._set_meta(db, "dropped_events_total", "0")
                self._set_meta(db, "dropped_batches_total", "0")
                self._set_meta(db, "text_mode", "disabled")

    def next_seq(self) -> int:
        return int(self.get_meta("next_seq", "1") or "1")

    def ledger_cursor(self) -> tuple[int, str | None]:
        return int(self.get_meta("ledger_seq", "0") or "0"), self.get_meta("ledger_event_id")

    def set_ledger_cursor(
        self,
        *,
        ledger_seq: int,
        ledger_event_id: str | None,
        writer_repository: str | None = None,
        writer_baseline: str | None = None,
        writer_journal: str | None = None,
    ) -> None:
        with self.transaction() as db:
            self._set_meta(db, "ledger_seq", str(ledger_seq))
            self._set_meta(db, "ledger_event_id", ledger_event_id)
            if writer_repository is not None:
                self._set_meta(db, "writer_repository", writer_repository)
            if writer_baseline is not None:
                self._set_meta(db, "writer_baseline", writer_baseline)
            if writer_journal is not None:
                self._set_meta(db, "writer_journal", writer_journal)

    def ensure_leg(
        self,
        *,
        cause_id: str,
        run_name: str,
        entry_name: str,
        phase: str,
        session_id: str | None = None,
        client: str | None = None,
        model: str | None = None,
        effort: str | None = None,
        headless: bool = False,
        started_at: str | None = None,
        time_source: str = "observed",
        status: str = "running",
    ) -> tuple[dict[str, Any], bool]:
        """Create or update a leg with a stable opaque 32-hex streamId. Returns (leg, created)."""
        ts = started_at or wire.utc_now_ms()
        # Deterministic opaque 32-hex ID scoped to (epoch, cause_id) so restarts preserve identity
        # without ever leaking internal cause/run names.
        stream_id = wire.sha256_hex(f"itl-live-leg/1\0{self.epoch}\0{cause_id}".encode("utf-8"))[:32]
        with self.transaction() as db:
            existing = db.execute("SELECT * FROM legs WHERE cause_id=?", (cause_id,)).fetchone()
            if existing is not None:
                db.execute(
                    """
                    UPDATE legs SET
                        entry_name=COALESCE(NULLIF(?, ''), entry_name),
                        phase=COALESCE(NULLIF(?, ''), phase),
                        session_id=COALESCE(?, session_id),
                        client=COALESCE(?, client),
                        model=COALESCE(?, model),
                        effort=COALESCE(?, effort),
                        headless=?
                    WHERE cause_id=?
                    """,
                    (
                        entry_name,
                        phase,
                        session_id,
                        client,
                        model,
                        effort,
                        1 if headless else 0,
                        cause_id,
                    ),
                )
                row = db.execute("SELECT * FROM legs WHERE cause_id=?", (cause_id,)).fetchone()
                return dict(row), False
            db.execute(
                """
                INSERT INTO legs(
                    cause_id, stream_id, run_name, entry_name, phase, session_id,
                    client, model, effort, headless, started_at, time_source,
                    ended_at, status, next_display_seq, dropped_events
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,1,0)
                """,
                (
                    cause_id,
                    stream_id,
                    run_name,
                    entry_name,
                    phase,
                    session_id,
                    client,
                    model,
                    effort,
                    1 if headless else 0,
                    ts,
                    time_source,
                    None,
                    status,
                ),
            )
            row = db.execute("SELECT * FROM legs WHERE cause_id=?", (cause_id,)).fetchone()
            return dict(row), True

    def end_leg(self, cause_id: str, *, ended_at: str | None = None, status: str = "ended") -> dict[str, Any] | None:
        ts = ended_at or wire.utc_now_ms()
        with self.transaction() as db:
            existing = db.execute("SELECT * FROM legs WHERE cause_id=?", (cause_id,)).fetchone()
            if existing is None:
                return None
            db.execute(
                "UPDATE legs SET status=?, ended_at=COALESCE(ended_at, ?) WHERE cause_id=?",
                (status, ts, cause_id),
            )
            row = db.execute("SELECT * FROM legs WHERE cause_id=?", (cause_id,)).fetchone()
            return dict(row) if row is not None else None

    def get_leg_by_cause(self, cause_id: str) -> dict[str, Any] | None:
        assert self.db is not None
        row = self.db.execute("SELECT * FROM legs WHERE cause_id=?", (cause_id,)).fetchone()
        return dict(row) if row is not None else None

    def get_leg_by_stream(self, stream_id: str) -> dict[str, Any] | None:
        assert self.db is not None
        row = self.db.execute("SELECT * FROM legs WHERE stream_id=?", (stream_id,)).fetchone()
        return dict(row) if row is not None else None

    def has_run(self, name: str) -> bool:
        return self.db.execute("SELECT 1 FROM legs WHERE run_name=? LIMIT 1", (name,)).fetchone() is not None

    def active_legs(self) -> list[dict[str, Any]]:
        assert self.db is not None
        rows = self.db.execute(
            "SELECT * FROM legs WHERE status='running' ORDER BY started_at, stream_id"
        ).fetchall()
        return [dict(r) for r in rows]

    def all_legs(self) -> list[dict[str, Any]]:
        assert self.db is not None
        rows = self.db.execute("SELECT * FROM legs ORDER BY started_at, stream_id").fetchall()
        return [dict(r) for r in rows]

    def allocate_display_seq(self, stream_id: str, *, dropped: bool = False) -> int:
        """Reserve the next per-leg 1-based display position; increments drop counts when dropped."""
        with self.transaction() as db:
            row = db.execute(
                "SELECT next_display_seq, dropped_events FROM legs WHERE stream_id=?",
                (stream_id,),
            ).fetchone()
            if row is None:
                raise wire.ValidationError(f"unknown live leg streamId={stream_id}")
            pos = int(row["next_display_seq"])
            if dropped:
                db.execute(
                    "UPDATE legs SET next_display_seq=?, dropped_events=dropped_events+1 WHERE stream_id=?",
                    (pos + 1, stream_id),
                )
                total = int(self.get_meta("dropped_events_total", "0") or "0") + 1
                self._set_meta(db, "dropped_events_total", str(total))
            else:
                db.execute(
                    "UPDATE legs SET next_display_seq=? WHERE stream_id=?",
                    (pos + 1, stream_id),
                )
            return pos

    def enqueue_spool_event(
        self,
        *,
        event_type: str,
        event_key: str,
        payload: dict[str, Any],
        observed_at: str,
        stream_id: str | None = None,
        display_seq: int | None = None,
        max_spool_bytes: int = 2 * 1024 * 1024,
        max_spool_age_seconds: int = 3600,
    ) -> int:
        """Append to the bounded live spool; evict oldest events when exceeding byte/time bounds."""
        encoded = wire.canonical_json(payload)
        byte_len = len(encoded.encode("utf-8"))
        cutoff_dt = wire.parse_iso_datetime(observed_at)
        with self.transaction() as db:
            # Time eviction first.
            if max_spool_age_seconds > 0:
                rows = db.execute("SELECT id, stream_id, observed_at FROM live_spool ORDER BY id").fetchall()
                evict_ids: list[int] = []
                for r in rows:
                    age = (cutoff_dt - wire.parse_iso_datetime(r["observed_at"])).total_seconds()
                    if age > max_spool_age_seconds:
                        evict_ids.append(int(r["id"]))
                        self._count_drop(db, r["stream_id"])
                if evict_ids:
                    placeholders = ",".join("?" for _ in evict_ids)
                    db.execute(f"DELETE FROM live_spool WHERE id IN ({placeholders})", tuple(evict_ids))

            # Byte bound eviction: drop oldest rows (prefer log-event over latest live-state).
            cur_bytes = int(
                db.execute("SELECT COALESCE(SUM(byte_len), 0) AS b FROM live_spool").fetchone()["b"] or 0
            )
            while cur_bytes + byte_len > max_spool_bytes:
                victim = db.execute(
                    "SELECT id, stream_id, byte_len FROM live_spool ORDER BY (event_type='live-state'), id LIMIT 1"
                ).fetchone()
                if victim is None:
                    break
                db.execute("DELETE FROM live_spool WHERE id=?", (victim["id"],))
                cur_bytes -= int(victim["byte_len"])
                self._count_drop(db, victim["stream_id"])

            if byte_len > max_spool_bytes:
                self._count_drop(db, stream_id)
                return 0

            cur = db.execute(
                """
                INSERT INTO live_spool(event_type, event_key, stream_id, display_seq, observed_at, payload_json, byte_len)
                VALUES(?,?,?,?,?,?,?)
                """,
                (event_type, event_key, stream_id, display_seq, observed_at, encoded, byte_len),
            )
            return int(cur.lastrowid or 0)

    def _count_drop(self, db: sqlite3.Connection, stream_id: str | None) -> None:
        total = int(self.get_meta("dropped_events_total", "0") or "0") + 1
        self._set_meta(db, "dropped_events_total", str(total))
        if stream_id:
            db.execute(
                "UPDATE legs SET dropped_events=dropped_events+1 WHERE stream_id=?",
                (stream_id,),
            )

    def spool_stats(self) -> dict[str, Any]:
        assert self.db is not None
        row = self.db.execute(
            "SELECT COUNT(*) AS n, COALESCE(SUM(byte_len), 0) AS b, MIN(observed_at) AS oldest FROM live_spool"
        ).fetchone()
        return {
            "queuedEvents": int(row["n"] or 0),
            "spoolBytes": int(row["b"] or 0),
            "oldestAt": row["oldest"],
            "droppedEventsTotal": int(self.get_meta("dropped_events_total", "0") or "0"),
            "droppedBatchesTotal": int(self.get_meta("dropped_batches_total", "0") or "0"),
        }

    def flush_spool_batch(
        self,
        *,
        source_sha: str | None,
        source_at: str,
        max_rows: int = 2000,
        skip_seq_gap: int = 0,
        allow_dev_only: bool = False,
        now: str | None = None,
    ) -> StoredBatch | None:
        """Drain queued live spool items into one immutable 'live' batch transactionally."""
        ts = now or wire.utc_now_ms()
        with self.transaction() as db:
            rows = db.execute(
                "SELECT * FROM live_spool ORDER BY id LIMIT ?",
                (max_rows,),
            ).fetchall()
            if not rows:
                return None
            items = [
                wire.BatchItem(
                    type=r["event_type"],
                    key=r["event_key"],
                    at=r["observed_at"],
                    data=json.loads(r["payload_json"]),
                )
                for r in rows
            ]
            start_seq = self.next_seq() + max(0, int(skip_seq_gap))
            prepared = wire.prepare_batch(
                epoch=self.epoch,
                lane="live",
                kind="live",
                source={"sha": source_sha, "at": source_at},
                coverage=None,
                previous=None,
                start_seq=start_seq,
                items=items,
                forbid_dev_only=not allow_dev_only,
            )
            self._persist_batch(db, prepared, created_at=ts)
            self._set_meta(db, "next_seq", str(prepared.seq_to + 1))
            ids = [int(r["id"]) for r in rows]
            placeholders = ",".join("?" for _ in ids)
            db.execute(f"DELETE FROM live_spool WHERE id IN ({placeholders})", tuple(ids))

        stored = self.get_batch(prepared.batch_id, load_segments=True)
        assert stored is not None
        return stored

    def commit_live_items(
        self,
        *,
        items: Sequence[wire.BatchItem],
        source_sha: str | None,
        source_at: str,
        skip_seq_gap: int = 0,
        allow_dev_only: bool = False,
        now: str | None = None,
    ) -> StoredBatch | None:
        """Directly sequence and persist a live batch (ordering live-state and log-event together)."""
        if not items:
            return None
        ts = now or wire.utc_now_ms()
        with self.transaction() as db:
            start_seq = self.next_seq() + max(0, int(skip_seq_gap))
            prepared = wire.prepare_batch(
                epoch=self.epoch,
                lane="live",
                kind="live",
                source={"sha": source_sha, "at": source_at},
                coverage=None,
                previous=None,
                start_seq=start_seq,
                items=items,
                forbid_dev_only=not allow_dev_only,
            )
            self._persist_batch(db, prepared, created_at=ts)
            self._set_meta(db, "next_seq", str(prepared.seq_to + 1))

        stored = self.get_batch(prepared.batch_id, load_segments=True)
        assert stored is not None
        return stored

    def increment_dropped_batches(self, count: int = 1) -> None:
        with self.transaction() as db:
            cur = int(self.get_meta("dropped_batches_total", "0") or "0") + count
            self._set_meta(db, "dropped_batches_total", str(cur))
