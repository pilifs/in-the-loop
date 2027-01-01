#!/usr/bin/env python3
"""Rebuild an advisory SQLite lookup from a *verified* shadow export on stdin.

The trusted caller supplies both the stream and its verified head. Never read
project lanes here. No query result authorizes a write or proves absence.
The CLI always creates a fresh generation in a dedicated private directory.
A warm consumer can open that generation once and advance it in transactions.
"""

from contextlib import closing, contextmanager
from dataclasses import dataclass
from hashlib import sha256
import json
from itertools import islice, zip_longest
import os
from pathlib import Path
import re
import secrets
import sqlite3
import stat
import sys
import tempfile


class RebuildRequired(ValueError):
    """Obtain a new verified export or replay from a proven ancestor."""


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(value, digits):
    require(isinstance(value, str) and len(value) == digits and re.fullmatch("[0-9a-f]+", value),
            "invalid identifier")
    return bytes.fromhex(value)


def integer(value):
    return type(value) is int and 0 <= value < (1 << 63)


@dataclass(frozen=True)
class Head:
    stream: str
    next: int
    sha256: str

    def __post_init__(self):
        require(isinstance(self.stream, str) and self.stream.isascii() and self.stream.isprintable()
                and 0 < len(self.stream) <= 512 and integer(self.next), "invalid stream or offset")
        digest(self.sha256, 64)


def objects(source):
    def unique(fields):
        data = dict(fields)
        require(len(data) == len(fields), "duplicate field")
        return data

    while raw := source.readline(4097):
        require(len(raw) <= 4096 and raw.endswith(b"\n"), "oversize or truncated export line")
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
        require(isinstance(data, dict), "expected object")
        yield data


# Keep the v1 export vocabulary in step with Observation::validate.
COMMON = {"SessionStarted", "ToolStarted", "ToolFinished", "TurnStopped",
          "EventLost", "SubagentStarted", "TurnInterrupted"}
CLAUDE_CODEX = COMMON | {"SessionEnded", "PromptSubmitted", "SubagentStopped",
                         "CompactionStarted", "CompactionFinished"}
KINDS = {"claude": CLAUDE_CODEX | {"TurnFailed"}, "codex": CLAUDE_CODEX,
         "agy": COMMON | {"TurnStarted", "TurnFailed"}}


def entries(rows, first, end):
    pos = first
    for row in rows:
        require(pos < end and isinstance(row, dict)
                and row.keys() == {"id", "session", "client", "kind", "at_ms"}
                and isinstance(row["client"], str) and isinstance(row["kind"], str)
                and row["kind"] in KINDS.get(row["client"], ()) and integer(row["at_ms"]),
                "unexpected observation")
        # One logical group per observation. pos is its zero-based offset.
        yield pos, digest(row["id"], 64), digest(row["session"], 32)
        pos += 1
    require(pos == end, "incomplete verified export")


SCHEMA = """
CREATE TABLE tip (singleton INTEGER PRIMARY KEY CHECK(singleton=1),
                  stream TEXT NOT NULL, n INTEGER NOT NULL, digest TEXT NOT NULL,
                  mappings BLOB NOT NULL);
CREATE TABLE by_delivery (delivery BLOB PRIMARY KEY, pos INTEGER NOT NULL CHECK(pos >= 0)) WITHOUT ROWID;
CREATE TABLE by_session (session BLOB NOT NULL, pos INTEGER NOT NULL CHECK(pos >= 0),
                         PRIMARY KEY(session, pos)) WITHOUT ROWID;
PRAGMA application_id=0x49544c53;
PRAGMA user_version=3;
"""


def match(db, expected):
    stored = db.execute("SELECT stream,n,digest,mappings FROM tip WHERE singleton=1").fetchone()
    if stored is None or stored[:3] != (expected.stream, expected.next, expected.sha256):
        raise RebuildRequired("projection does not match verified journal boundary")
    return stored[3]


def extend(previous, delivery, session):
    # Fixed-width keys in logical order. This detects accidental edits to
    # either map, but cannot authenticate the cache or replace journal replay.
    return sha256(previous + delivery + session).digest()


class _Index(sqlite3.Connection):
    def version(self):
        # Own writes and commits on other connections, respectively.
        return self.total_changes, self.execute("PRAGMA data_version").fetchone()


def _current(db, expected):
    mappings = match(db, expected)
    if db.checked != db.version():
        raise RebuildRequired("projection changed outside the verified consumer")
    return mappings


def _write(db, before, after, rows):
    with db:
        db.execute("BEGIN IMMEDIATE")
        mappings = _current(db, before) if before else bytes(32)
        # Two narrow clustered mappings. Avoid duplicating long keys in
        # secondary indexes. Bound memory during a full streaming rebuild.
        source = entries(rows, before.next if before else 0, after.next)
        try:
            while block := list(islice(source, 1024)):
                for _, delivery, session in block:
                    mappings = extend(mappings, delivery, session)
                db.executemany("INSERT INTO by_delivery VALUES(?,?)", ((d, p) for p, d, _ in block))
                db.executemany("INSERT INTO by_session VALUES(?,?)", ((s, p) for p, _, s in block))
            db.execute("INSERT OR REPLACE INTO tip VALUES(1,?,?,?,?)",
                       (after.stream, after.next, after.sha256, mappings))
        finally:
            # total_changes includes statements rolled back on a bad batch.
            db.checked = db.version()


def advance(db, before, after, rows):
    """Apply one bounded batch *after* journal confirmation. Pass verified heads."""
    require(before.stream == after.stream and before.sha256 != after.sha256
            and 0 < after.next - before.next <= 4096, "invalid projection batch")
    _write(db, before, after, rows)


def catch_up(db, before, source) -> Head:
    """Consume one successful, trusted export --after page. Repeat until unchanged."""
    rows = objects(source)
    header = next(rows, {})
    require(header.keys() == {"format", "stream", "after", "next", "sha256"}
            and header.pop("format") == "itl-shadow-page/v1", "unknown export page")
    base = header.pop("after")
    require(isinstance(base, dict) and base.keys() == {"next", "sha256"}, "invalid page base")
    if Head(header["stream"], **base) != before:
        raise RebuildRequired("export does not start at the expected boundary")
    after = Head(**header)
    if after == before:
        require(next(rows, None) is None, "unexpected rows at the journal tip")
        with db:
            db.execute("BEGIN")
            _current(db, before)
    else:
        advance(db, before, after, rows)
    return after


def private(directory):
    path = Path(directory).absolute()
    info = path.lstat()
    require(path.resolve(strict=True) == path and stat.S_ISDIR(info.st_mode)
            and info.st_uid == os.geteuid() and not info.st_mode & 0o077,
            "use an existing private, owned, non-symlink cache directory")
    return path


@contextmanager
def _database(path, *, fresh):
    # This boundary assumes a trusted private directory outside all worktrees.
    # Never interpret an arbitrary project path as the name of a database.
    for suffix in ("", "-wal", "-shm", "-journal"):
        try:
            info = Path(str(path) + suffix).lstat()
        except FileNotFoundError:
            if not suffix:
                raise RebuildRequired("missing projection") from None
            continue
        require(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
                and info.st_nlink == 1 and not info.st_mode & 0o077, "unsafe cache file")

    with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, factory=_Index)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        if not fresh and (db.execute("PRAGMA application_id").fetchone() != (0x49544C53,)
                          or db.execute("PRAGMA user_version").fetchone() != (3,)):
            raise RebuildRequired("unknown projection schema")
        require(db.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",), "WAL unavailable")
        db.execute("PRAGMA synchronous=NORMAL")
        require(db.execute("PRAGMA synchronous").fetchone() == (1,), "NORMAL unavailable")
        yield db


@contextmanager
def open_index(path, expected):
    """One warm owner. Recheck on startup, then do bounded work per advance.

    Discard on RebuildRequired or sqlite3.DatabaseError. A fresh export also
    replaces logically stale hints that a SQLite integrity check cannot see.
    """
    path = Path(path)
    path = private(path.parent) / path.name
    with _database(path, fresh=False) as db:
        with db:
            db.execute("BEGIN")
            stored = match(db, expected)
            if db.execute("PRAGMA quick_check(1)").fetchone() != ("ok",):
                raise RebuildRequired("damaged projection")
            mappings, count = bytes(32), 0
            for _, delivery, session in ordered(db):
                mappings = extend(mappings, delivery, session)
                count += 1
            if count != expected.next or stored != mappings:
                raise RebuildRequired("projection differs from the indexed observations")
            db.checked = db.version()
        yield db


def ordered(db):
    """Cold differential check only. Interactive lookups use primary keys."""
    ids = db.execute("SELECT pos, delivery FROM by_delivery ORDER BY pos")
    sessions = db.execute("SELECT pos, session FROM by_session ORDER BY pos")
    for pos, (delivery, session) in enumerate(zip_longest(ids, sessions)):
        if (delivery is None or session is None or delivery[0] != pos or session[0] != pos
                or not isinstance(delivery[1], bytes) or len(delivery[1]) != 32
                or not isinstance(session[1], bytes) or len(session[1]) != 16):
            raise RebuildRequired("invalid key or incomplete position coverage")
        yield pos, delivery[1], session[1]


def rebuild(directory, source):
    """Publish a new generation only after validating a complete verified export."""
    directory = private(directory)
    rows = objects(source)
    header = next(rows, {})
    require(header.keys() == {"format", "stream", "next", "sha256"}
            and header.pop("format") == "itl-shadow/v1", "unknown export")
    head = Head(**header)
    target = directory / f"shadow-{secrets.token_hex(12)}.sqlite3"
    with tempfile.TemporaryDirectory(dir=directory, prefix=".building-") as temporary:
        path = Path(temporary) / "lookup"
        path.touch(mode=0o600, exist_ok=False)
        with _database(path, fresh=True) as db:
            db.executescript(SCHEMA)
            _write(db, None, head, rows)
            require(db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone() == (0, 0, 0),
                    "incomplete projection checkpoint")
        with open_index(path, head):  # Read back both mappings before publication.
            pass
        os.link(path, target)  # A fresh name only. Never overwrite another generation.
    return target, head


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: projection.py PRIVATE_CACHE_DIRECTORY < verified-export.jsonl")
    try:
        path, head = rebuild(sys.argv[1], sys.stdin.buffer)
    except (ValueError, OSError, sqlite3.DatabaseError) as error:
        sys.exit(f"projection failed ({error})")
    print(json.dumps(dict(path=str(path), **vars(head))))
