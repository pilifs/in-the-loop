"""Identify stored gzip bytes. The loaded verifier has its own trust namespace."""
from __future__ import annotations
import gzip
import hashlib
import os
import re
import sys
from . import cache_files
from pathlib import Path
from typing import BinaryIO
from .cache_files import LocalCache, sha256
from .measure import perf

# A verifier edit must establish each compressed-to-plain relationship again. The payload
# digest returned by that check is still a valid key in the separate detection store.
BYTE_FORMAT = sha256(Path(__file__).read_bytes() + cache_files.LOADED_SOURCE + cache_files.LOADED_CODE
                     + cache_files.loaded_code(sys._getframe().f_code) + sys.version.encode())
SHA256_HEX = re.compile("[0-9a-f]{64}")
WORKSPACE_VERIFICATIONS = "workspace snapshot byte verifications"
WORKSPACE_INFLATED = "workspace bytes inflated for identification"


def gz_digest(path: Path | BinaryIO) -> tuple[str, int]:
    """(SHA-256, length) of what a .gz file decompresses to, read and hashed a piece at a time: a log of hundreds of
    megabytes is never whole in memory for the sake of its name. Raises what gzip raises for a file that is not one
    or breaks off (EOFError, gzip.BadGzipFile, zlib.error), and OSError for one that cannot be read."""
    h, n = hashlib.sha256(), 0
    with perf.phase("hash"), gzip.open(path, "rb") as f:
        perf.count(WORKSPACE_VERIFICATIONS)
        try:
            while piece := f.read(1 << 20):
                h.update(piece)
                n += len(piece)
        finally:
            perf.count(WORKSPACE_INFLATED, n)
    perf.count("logs hashed in pieces")
    return h.hexdigest(), n


def stat_key(path: Path, st: os.stat_result) -> str:
    """What a file is recognised by without reading it: path, device, inode, size, modification and change times.
    The change time is the system's own record of the last write or attribute change, which no `touch` sets: bytes
    rewritten in place and given their old time back are a new key. Until 2026-12-03 the key had no change time,
    and such a file kept the digest of what it held before."""
    return f"stat:{path}:{st.st_dev}:{st.st_ino}:{st.st_size}:{st.st_mtime_ns}:{st.st_ctime_ns}"


def decompress(gz: bytes) -> bytes:
    with perf.phase("decompress"):
        data = gzip.decompress(gz)
    perf.count("log loads")
    perf.count("log bytes decompressed", len(data))
    return data


class SnapshotBytes(LocalCache):
    """File identity -> compressed SHA-256 -> verified uncompressed SHA-256 and length."""

    NAME = "snapshot-bytes.json"

    def __init__(self, path: Path | None, trusted: bool) -> None:
        super().__init__(path, BYTE_FORMAT, trusted)
        self.verified: dict = {}  # only facts established by this invocation are merged back
        self.used: set[str] = set()

    @staticmethod
    def valid_record(stored: str, row) -> bool:
        return (SHA256_HEX.fullmatch(stored) is not None and isinstance(row, dict) and row.keys() == {"sha256", "bytes"}
                and isinstance(row.get("sha256"), str) and SHA256_HEX.fullmatch(row["sha256"]) is not None
                and type(row.get("bytes")) is int and row["bytes"] >= 0)

    def content(self, stored: str) -> dict | None:
        key = "gz:" + stored
        row = self.entries.get(key)
        if self.valid_record(stored, row):
            self.used.add(key)
            return row
        return None

    def by_identity(self, mark: str) -> tuple[str, dict] | None:
        stored = self.entries.get(mark)
        if isinstance(stored, str) and (row := self.content(stored)) is not None:
            self.used.add(mark)
            return stored, row
        return None

    def remember(self, mark: str, stored: str, actual: str, size: int) -> None:
        fresh = {mark: stored, "gz:" + stored: {"sha256": actual, "bytes": size}}
        self.entries.update(fresh)
        self.verified.update(fresh)
        self.used.update(fresh)

    @staticmethod
    def live(mark: str) -> bool:
        path, *fields = mark[len("stat:"):].rsplit(":", 5)
        if len(fields) != 5 or not path:
            return False
        try:
            file = Path(path)
            return stat_key(file, file.stat()) == mark
        except (FileNotFoundError, NotADirectoryError, ValueError):
            return False
        except OSError:
            return True  # an unavailable mount does not establish that a file disappeared

    def save_verified(self, *, replace: bool = False) -> set[str]:
        """Merge stable observations, keeping the byte and prefix dependencies of every live file."""
        def merge(disk):
            entries = self.verified if replace else disk | self.verified
            saved = {}
            for mark, stored in entries.items():
                if not mark.startswith("stat:") or not isinstance(stored, str):
                    continue
                key = "gz:" + stored
                row = entries.get(key)
                if self.valid_record(stored, row) and self.live(mark):
                    saved[mark], saved[key] = stored, row
            perf.count("check cache entries kept from other runs", len(saved.keys() - self.used))
            perf.count("check cache entries pruned at save", len(disk.keys() | entries.keys()) - len(saved))
            return saved

        saved = self.save_merged(merge)
        return {row["sha256"] for key, row in saved.items() if key.startswith("gz:")}


class SnapshotReader:
    """A byte reader backed by the current verifier's records."""

    changed_input = OSError

    @staticmethod
    def _check_read(path: Path, stream: BinaryIO, mark: str) -> None:
        if stat_key(path, os.fstat(stream.fileno())) != mark or stat_key(path, path.stat()) != mark:
            raise OSError(f"log {path.name} changed during byte verification")

    def snapshot(self, path: Path, by_stat: bool = True) -> tuple[str, int, bytes | None, bytes] | None:
        """Digest, length, optional inflated content and the exact gzip read. An upload always hashes that gzip."""
        try:
            with path.open("rb") as stream:
                mark = stat_key(path, os.fstat(stream.fileno()))
                gz = stream.read()
                self._check_read(path, stream, mark)
        except FileNotFoundError:
            return None
        if by_stat and (known := self.byte_cache.by_identity(mark)):
            perf.count("snapshots found by stat, not hashed")
            row = known[1]
            return row["sha256"], row["bytes"], None, gz
        perf.count(WORKSPACE_VERIFICATIONS)
        with perf.phase("hash gz"):
            stored = sha256(gz)
        data = None
        if (row := self.byte_cache.content(stored)) is not None:
            perf.count("snapshot cache hits")
            actual, size = row["sha256"], row["bytes"]
        else:
            data = decompress(gz)
            size = len(data)
            perf.count(WORKSPACE_INFLATED, size)
            with perf.phase("hash"):
                actual = sha256(data)
        self.byte_cache.remember(mark, stored, actual, size)
        return actual, size, data, gz

    def digest(self, path: Path, *, by_stat: bool = True) -> tuple[str, int] | None:
        """Identify a gzip without loading it whole. Both passes read the same open descriptor."""
        try:
            if by_stat and (known := self.byte_cache.by_identity(stat_key(path, path.stat()))):
                perf.count("snapshots found by stat, not hashed")
                row = known[1]
                return row["sha256"], row["bytes"]
            with path.open("rb") as stream:
                mark = stat_key(path, os.fstat(stream.fileno()))
                with perf.phase("hash gz"):
                    stored = hashlib.file_digest(stream, "sha256").hexdigest()
                if (row := self.byte_cache.content(stored)) is not None:
                    perf.count(WORKSPACE_VERIFICATIONS)
                    actual, size = row["sha256"], row["bytes"]
                else:
                    stream.seek(0)
                    actual, size = gz_digest(stream)
                self._check_read(path, stream, mark)
        except FileNotFoundError:
            return None
        self.byte_cache.remember(mark, stored, actual, size)
        return actual, size

    def for_check(self, path: Path):
        """On a stat hit, open the object only if scanning, metrics or a prefix needs its content."""
        try:
            mark = stat_key(path, path.stat())
        except FileNotFoundError:
            return None
        known = self.byte_cache.by_identity(mark)
        if known is None:
            result = self.snapshot(path)
            if result:
                perf.count("trace compressed bytes read", len(result[3]))
            return result
        stored, entry = known

        def read():
            gz = path.read_bytes()
            perf.count("trace compressed bytes read", len(gz))
            if sha256(gz) != stored:
                raise self.changed_input(f"log {path.name} changed during its check")
            return decompress(gz)
        return entry["sha256"], entry["bytes"], None, read
