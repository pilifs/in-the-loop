"""Per-stream redacted storage. One SQLite commit seals a batch of immutable segments and their indexes."""
from __future__ import annotations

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
                self.db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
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

    def close(self):
        if self.db is not None:
            self.db.close()

    def record(self, identity):
        row = self.db.execute("SELECT metadata FROM records WHERE id=?", (identity,)).fetchone()
        return json.loads(row[0]) if row else None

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
        if not self.pending:
            self.check_space(len(data))
        self.db.execute("INSERT OR IGNORE INTO segments VALUES (?,?)", (sha, data))
        if self.read(sha) != data:
            raise WriterError("segment readback differs from the normalized record")
        self.db.execute("INSERT OR REPLACE INTO records VALUES (?,?)", (identity, json.dumps(metadata)))
        self.size += len(data)
        self.pending += 1

    def check_space(self, size):
        if shutil.disk_usage(self.directory).free - size < int(os.environ.get("ITL_ORIGINALS_RESERVE", artifacts.RESERVE)):
            raise WriterError("local segment custody lacks headroom. The producer retains its source")

    def observe(self, head, item, safe, sealed):
        if self.db.execute("SELECT 1 FROM observations WHERE head=?", (head,)).fetchone():
            return
        self.db.execute("INSERT INTO observations VALUES (?,?,?,?,?,?,?,?)", (
            head, item["predecessor"], item["sourceStart"], item["sourceEnd"], item["sha256"],
            item["bytes"], safe, sealed,
        ))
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
        if "segments" in cut:
            return cut
        if self.db is None:
            raise WriterError("missing capture index for " + cut["stream"])
        common = {name: cut[name] for name in ("stream", "generation", "scanner", "normalizer")}
        parts = []
        head = cut["head"]
        count = cut.pop("segmentCount")
        while head is not None:
            row = self.db.execute(
                "SELECT previous,start,end,sha,bytes FROM observations WHERE head=?", (head,)
            ).fetchone()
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
        return {**cut, "segments": parts[::-1]}
