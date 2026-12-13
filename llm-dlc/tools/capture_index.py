"""Per-stream redacted storage. One SQLite commit seals a batch of immutable segments and their indexes."""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3

import artifacts
from commit_writer import WriterError, key

BATCH_BYTES = 1024 * 1024
BATCH_ROWS = 1024


class CaptureIndex:
    """The stream lock serializes writers. Readers see only committed batches.

    Store each digest as an immutable SQLite blob. The database's pages pack short
    records together and the primary keys support lookup without scanning a pack.
    A cut's head identifies the chain of complete observations, including duplicates.
    """

    def __init__(self, directory: Path, *, readonly=False):
        path = directory / "index.sqlite"
        self.db = None
        self.pending = self.size = self.batches = 0
        if readonly:
            if path.is_file():
                self.db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=30)
            return
        self.db = sqlite3.connect(path, timeout=30)
        self.directory = directory
        self.db.execute("PRAGMA synchronous=EXTRA")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS segments(
                sha TEXT PRIMARY KEY, data BLOB NOT NULL);
            CREATE TABLE IF NOT EXISTS records(
                id TEXT PRIMARY KEY, metadata TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS observations(
                head TEXT PRIMARY KEY, previous TEXT, start INTEGER, end INTEGER,
                sha TEXT, bytes INTEGER, safe REAL, sealed REAL);
        """)

    @staticmethod
    def recover_journal(directory: Path) -> None:
        """Roll back an orphaned rollback journal left by an interrupted writer before a read-only open."""
        path = directory / "index.sqlite"
        if not path.is_file() or not (directory / "index.sqlite-journal").exists():
            return
        with contextlib.closing(sqlite3.connect(path, timeout=30)) as db:
            db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone()

    def close(self):
        if self.db is not None:
            self.db.close()

    def record(self, identity):
        row = self.db.execute("SELECT metadata FROM records WHERE id=?", (identity,)).fetchone()
        return json.loads(row[0]) if row else None

    def all_records(self):
        return {row[0]: json.loads(row[1]) for row in self.db.execute("SELECT id, metadata FROM records")}

    def all_observation_heads(self):
        return {row[0] for row in self.db.execute("SELECT head FROM observations")}

    def read(self, sha):
        if self.db is None:
            return None
        row = self.db.execute("SELECT data FROM segments WHERE sha=?", (sha,)).fetchone()
        if not row:
            return None
        if hashlib.sha256(row[0]).hexdigest() != sha:
            raise WriterError("altered segment " + sha)
        return row[0]

    def remember(self, identity, metadata, sha, data):
        if not self.size or len(data) >= BATCH_BYTES:
            self.check_space(self.size + len(data))
        cur = self.db.execute("INSERT OR IGNORE INTO segments VALUES (?,?)", (sha, data))
        if cur.rowcount == 0 and self.read(sha) != data:
            raise WriterError("segment readback differs from the normalized record")
        self.db.execute("INSERT OR REPLACE INTO records VALUES (?,?)", (identity, json.dumps(metadata)))
        self.size += len(data)
        self.pending += 1

    def check_space(self, size):
        if shutil.disk_usage(self.directory).free - size < int(os.environ.get("ITL_ORIGINALS_RESERVE", artifacts.RESERVE)):
            raise WriterError("local segment custody lacks headroom. The producer retains its source")

    def observe(self, head, item, safe, sealed):
        cur = self.db.execute(
            "INSERT OR IGNORE INTO observations VALUES (?,?,?,?,?,?,?,?)",
            (
                head,
                item["predecessor"],
                item["sourceStart"],
                item["sourceEnd"],
                item["sha256"],
                item["bytes"],
                safe,
                sealed,
            ),
        )
        if cur.rowcount:
            self.pending += 1

    def flush(self, *, final=False):
        if not self.pending or not (final or self.pending >= BATCH_ROWS or self.size >= BATCH_BYTES):
            return
        self.check_space(self.size)
        self.db.commit()
        self.batches += 1
        self.pending = self.size = 0

    def expand(self, cut):
        """Reconstruct the original v1 descriptor so its existing identity verifies unchanged."""
        if not isinstance(cut, dict):
            raise WriterError("missing capture cut descriptor")
        if "segments" in cut:
            return cut
        if self.db is None:
            raise WriterError("missing capture index for " + str(cut.get("stream", "")))
        count = cut.get("segmentCount")
        if not isinstance(count, int) or isinstance(count, bool) or count < 0:
            raise WriterError("invalid capture segment count")
        common = {name: cut[name] for name in ("stream", "generation", "scanner", "normalizer")}
        parts = []
        head = cut["head"]
        rows = {}
        if head is not None and count > 0:
            rows = {
                row[0]: row[1:]
                for row in self.db.execute(
                    """WITH RECURSIVE chain(h, n) AS (
                        SELECT ?, 0
                        UNION ALL
                        SELECT o.previous, c.n + 1
                        FROM chain c JOIN observations o ON o.head = c.h
                        WHERE o.previous IS NOT NULL AND c.n < ?
                    )
                    SELECT o.head, o.previous, o.start, o.end, o.sha, o.bytes
                    FROM chain c JOIN observations o ON o.head = c.h""",
                    (head, count),
                )
            }
        while head is not None:
            row = rows.get(head)
            if not row or len(parts) >= count:
                raise WriterError("missing or cyclic capture observation " + head)
            previous, start, end, sha, size = row
            item = {**common, "sequence": count - 1 - len(parts), "predecessor": previous,
                    "sourceStart": start, "sourceEnd": end, "sha256": sha, "bytes": size}
            if key(item) != head:
                raise WriterError("altered capture observation " + head)
            parts.append(item)
            head = previous
        if len(parts) != count:
            raise WriterError("incomplete capture observation chain")
        return {k: v for k, v in cut.items() if k != "segmentCount"} | {"segments": parts[::-1]}
