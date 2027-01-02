"""The private operational database. Only init creates one. Readers never own maintenance."""
from __future__ import annotations

import fcntl
import grp
import json
import os
import pwd
import re
import sqlite3
import stat
import tempfile
import time
import tomllib
import uuid
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

from factory.base.refs import encoded, key

APP_ID = 0x49544C4F  # ITLO
FORMAT = 1  # File identity and the shared action documents stay compatible.
WRITER = 2  # Advancing a position now requires projecting jobs and results too.
# At 4 KiB, most receipt documents force an overflow page in a WITHOUT ROWID table.
# Keep existing stores readable at their original page size, including during a v1 upgrade.
PAGE_BYTES = 8192
NAME = "operational"
LOCATION = "in-the-loop/operational.sqlite"
ACTION_TABLES = ("metadata", "repositories", "sources", "positions", "gaps",
                 "action_events", "actions", "last_by_blocker", "changes", "counts")
CATALOG_TABLES = ("jobs", "job_versions", "job_dependencies", "results", "result_versions", "catalog_counts")
TABLES = ACTION_TABLES + CATALOG_TABLES
# Local observations have their own scope and cut. They never advance a writer position.
LOCAL_TABLES = ("workspaces", "workspace_heads", "runner_observations", "jobs_by_state", "job_needs",
                "claims", "attempts", "attempt_events")
EVENT_TABLES = ("brief_events", "run_events", "activity_positions")
BRIEFING_TABLES = ("briefs", "runs", "job_origins", "result_owners", "briefing_cuts", "job_order")
PAIR_TABLES = ("pair_attempt", "pair_manifest", "pair_fragment")
LOCAL = {"ext2", "ext3", "ext4", "btrfs", "xfs", "zfs", "f2fs", "bcachefs", "overlay"}


class Error(Exception):
    """Only fixed codes may cross the disclosure boundary."""


@dataclass(frozen=True)
class Config:
    path: Path
    sources: tuple[str, ...]
    max_age_seconds: int

    @property
    def identity(self):
        return key([NAME, FORMAT, str(self.path)])


def config(root: Path) -> Config:
    try:
        path = root / ".itl/operational-store.toml"
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 8192:
            raise Error("bad-declaration")
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        sources, age = data["sources"], data["max_age_seconds"]
        if data["name"] != NAME or data["location"] != LOCATION or type(data["format"]) is not int:
            raise Error("bad-declaration")
        if data["format"] != FORMAT:
            raise Error("incompatible")
        if (type(age) is not int or not 1 <= age <= 2**31 - 1 or not isinstance(sources, list)
                or any(not isinstance(s, str) or not re.fullmatch("[a-z][a-z0-9_-]{0,63}", s) for s in sources)
                or len(set(sources)) != len(sources)):
            raise Error("bad-declaration")
    except (OSError, ValueError, KeyError) as exc:
        raise Error("bad-declaration") from exc
    path = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / LOCATION
    if not path.is_absolute() or ".." in path.parts or path.is_relative_to(root.resolve()):
        raise Error("unsafe-path")
    return Config(path, tuple(sources), age)


def _private_group(gid):
    # Some distributions create ~/.local/state with group write for the user's own group.
    uid = os.geteuid()
    try:
        user = pwd.getpwuid(uid)
        return (user.pw_gid == gid and set(grp.getgrgid(gid).gr_mem) <= {user.pw_name}
                and not any(p.pw_gid == gid and p.pw_uid != uid for p in pwd.getpwall()))
    except KeyError:
        return False


def _local(device):
    name = f"{os.major(device)}:{os.minor(device)}"
    with open("/proc/self/mountinfo", encoding="utf-8", errors="replace") as mounts:
        return any(line.split()[2] == name and line.partition(" - ")[2].split()[0] in LOCAL for line in mounts)


def _file(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_nlink != 1
            or stat.S_IMODE(info.st_mode) != 0o600):
        raise Error("unsafe-path")
    return info


def _check(path, *, create=False):
    if (path.anchor != "/" or ".." in path.parts or not path.is_relative_to("/")
            or path.parts[-2:] != Path(LOCATION).parts):
        raise Error("unsafe-path")
    groups = {}
    device = None
    for folder in reversed(path.parents):
        try:
            info = folder.lstat()
        except FileNotFoundError:
            if not create:
                raise Error("missing") from None
            folder.mkdir(mode=0o700, exist_ok=True)
            info = folder.lstat()
        if info.st_dev != device:
            device = info.st_dev
            if not _local(device):
                raise Error("unsafe-path")
        mode = info.st_mode
        if (not stat.S_ISDIR(mode) or info.st_uid not in (0, os.geteuid()) or mode & 0o002
                or (folder / ".git").exists() or (folder / ".jj").exists()):
            raise Error("unsafe-path")
        if mode & 0o020:
            if info.st_gid not in groups:
                groups[info.st_gid] = _private_group(info.st_gid)
            if not groups[info.st_gid]:
                raise Error("unsafe-path")
    if info.st_uid != os.geteuid() or stat.S_IMODE(mode) != 0o700:
        raise Error("unsafe-path")
    main = _file(path)
    for suffix in ("-wal", "-shm", "-journal", ".lock"):
        if _file(Path(str(path) + suffix)) and create:
            raise Error("exists")
    if create and main:
        raise Error("exists")
    if not create:
        if not main:
            raise Error("missing")
        if main.st_size == 0:
            raise Error("empty")


@contextmanager
def _errors():
    try:
        yield
    except sqlite3.Error as exc:
        code = getattr(exc, "sqlite_errorcode", 0) & 255
        if code in (sqlite3.SQLITE_LOCKED, sqlite3.SQLITE_BUSY):
            raise Error("busy") from exc
        if code in (sqlite3.SQLITE_IOERR, sqlite3.SQLITE_CANTOPEN, sqlite3.SQLITE_FULL, sqlite3.SQLITE_READONLY):
            raise Error("unavailable") from exc
        raise Error("corrupt") from exc
    except OSError as exc:
        raise Error("unavailable") from exc


@contextmanager
def _open(path, write=False):
    # Path.as_uri would load the whole of urllib.request, 15 ms of every command.
    uri = f"file://{quote(os.fsencode(path))}?mode=" + ("rw" if write else "ro")
    with closing(sqlite3.connect(uri, uri=True, isolation_level=None, timeout=1 if write else 0.1)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        if write:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("PRAGMA cache_size=-8192")
            db.execute("PRAGMA wal_autocheckpoint=1000")
            db.execute("PRAGMA journal_size_limit=8388608")
        else:
            db.execute("PRAGMA query_only=ON")
            db.execute("PRAGMA cache_size=-2048")
        yield db


def _create_tables(db, tables):
    for table in tables:
        db.execute(f"""CREATE TABLE {table}(
            key TEXT PRIMARY KEY, doc TEXT NOT NULL CHECK (
                length(CAST(doc AS BLOB)) <= 16384 AND json_valid(doc)
                AND json_extract(doc,'$.type') IS '{table}'
                AND json_type(doc,'$.version') IS 'integer' AND json_extract(doc,'$.version') IS 1
            )) STRICT, WITHOUT ROWID""")


def has_pairs(db):
    row = db.execute("SELECT doc FROM metadata WHERE key='pairs'").fetchone()
    if row and row[0] != encoded(dict(type="metadata", version=1, pairs=1)):
        raise Error("incompatible-pairs")
    return row is not None


def enable_pairs(db):
    if not has_pairs(db):
        with db:
            db.execute("BEGIN IMMEDIATE")
            _create_tables(db, PAIR_TABLES)
            db.execute("INSERT INTO metadata VALUES('pairs',?)", (encoded(dict(type="metadata", version=1, pairs=1)),))


def has_local(db):
    row = db.execute("SELECT doc FROM metadata WHERE key='local'").fetchone()
    if row and row[0] != encoded(dict(type="metadata", version=1, local=1)):
        raise Error("incompatible-local")
    return row is not None


def enable_local(db):
    """Only explicit local ingestion enables this optional source on an existing v2 database."""
    if has_local(db):
        return
    with db:
        db.execute("BEGIN IMMEDIATE")
        _create_tables(db, LOCAL_TABLES)
        db.execute("""CREATE INDEX local_job ON jobs_by_state(
                   json_extract(doc,'$.scope'),json_extract(doc,'$.job'),key)""")
        db.execute("""CREATE INDEX local_state ON jobs_by_state(
                   json_extract(doc,'$.scope'),json_extract(doc,'$.state'),key)""")
        db.execute("INSERT INTO metadata VALUES('local',?)", (encoded(dict(type="metadata", version=1, local=1)),))


def has_briefing(db):
    row = db.execute("SELECT doc FROM metadata WHERE key='briefing'").fetchone()
    if row and row[0] != encoded(dict(type="metadata", version=1, briefing=1)):
        raise Error("incompatible-briefing")
    return row is not None


def briefing_tables(db):
    """An older briefing has no order facts. Readers and rebuilds never create the missing table."""
    if db.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name='job_order'").fetchone():
        return BRIEFING_TABLES
    return tuple(table for table in BRIEFING_TABLES if table != "job_order")


def enable_briefing(db):
    if has_briefing(db):
        if "job_order" not in briefing_tables(db):
            with db:
                db.execute("BEGIN IMMEDIATE")
                _create_tables(db, ("job_order",))
        return
    with db:
        db.execute("BEGIN IMMEDIATE")
        _create_tables(db, EVENT_TABLES + BRIEFING_TABLES)
        db.execute("INSERT INTO metadata VALUES('briefing',?)", (encoded(dict(type="metadata", version=1, briefing=1)),))


def _initialize(db, identity):
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute(f"PRAGMA application_id={APP_ID}")
        db.execute(f"PRAGMA user_version={FORMAT}")
        _create_tables(db, TABLES)
        for field in ("job", "open"):
            db.execute(f"""CREATE INDEX actions_{field} ON actions(
                json_extract(doc,'$.repository'), json_extract(doc,'$.{field}'), key)""")
        doc = dict(type="metadata", version=1, writer=WRITER, identity=identity, instance=uuid.uuid4().hex)
        db.execute("INSERT INTO metadata VALUES('store', ?)", (encoded(doc),))


@contextmanager
def _whole(path):
    """Build beside PATH and rename the closed file. Being stopped halfway leaves nothing that a later init would refuse."""
    with tempfile.TemporaryDirectory(prefix=".new-", dir=path.parent) as folder:
        new = Path(folder) / path.name
        os.close(os.open(new, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600))
        yield new
        if os.listdir(folder) != [path.name]:  # a WAL left behind would hold part of the database
            raise Error("unavailable")
        held = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            fcntl.flock(held, fcntl.LOCK_EX)  # a rename replaces its target, so check again for another init's store
            _check(path, create=True)
            new.rename(path)
        finally:
            os.close(held)


def init(cfg: Config):
    with _errors():
        _check(cfg.path, create=True)
        with _whole(cfg.path) as new, _open(new, write=True) as db:
            db.execute(f"PRAGMA page_size={PAGE_BYTES}")
            if db.execute("PRAGMA journal_mode=WAL").fetchone()[0] != "wal":
                raise Error("unavailable")
            _initialize(db, cfg.identity)


@contextmanager
def scratch():
    """A private replay, capped at 128 MiB of database pages. Nothing survives close."""
    with _errors(), closing(sqlite3.connect(":memory:", isolation_level=None)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA temp_store=MEMORY")
        db.execute(f"PRAGMA page_size={PAGE_BYTES}")
        db.execute(f"PRAGMA max_page_count={(128 << 20) // PAGE_BYTES}")
        _initialize(db, "scratch")
        yield db


def _metadata(db):
    row = db.execute("SELECT doc FROM metadata WHERE key='store'").fetchone()
    if row and isinstance(row[0], str) and len(row[0]) <= 16384:
        try:
            data = json.loads(row[0])
            if (isinstance(data, dict) and data.get("type") == "metadata" and data.get("version") == 1
                    and type(data.get("writer")) is int and data["writer"] > 0
                    and isinstance(data.get("instance"), str) and re.fullmatch("[0-9a-f]{32}", data["instance"])):
                return data
        except (ValueError, RecursionError):
            pass
    raise Error("corrupt")


def instance(db) -> str:
    return _metadata(db)["instance"]


def version(db) -> int:
    """Minimum writer required to advance positions in this snapshot."""
    return _metadata(db)["writer"]


def renew(db) -> str:
    """Part of the caller's rebuild transaction. Readers see the new schema, rows and cursors together."""
    if not db.in_transaction:
        raise Error("rebuild-required")
    doc = _metadata(db)
    if doc["writer"] == 1:
        _create_tables(db, CATALOG_TABLES)
    elif doc["writer"] != WRITER:
        raise Error("incompatible")
    doc.update(writer=WRITER, instance=uuid.uuid4().hex)
    db.execute("UPDATE metadata SET doc=? WHERE key='store'", (encoded(doc),))
    return doc["instance"]


def _verify(db, cfg, *, write=False, rebuild=False):
    if db.execute("PRAGMA application_id").fetchone()[0] != APP_ID:
        raise Error("foreign")
    if db.execute("PRAGMA user_version").fetchone()[0] != FORMAT:
        raise Error("incompatible")
    if db.execute("PRAGMA journal_mode").fetchone()[0] != "wal":
        raise Error("corrupt")
    metadata = _metadata(db)
    if metadata.get("identity") != cfg.identity:
        raise Error("foreign")
    level = metadata["writer"]
    required = ACTION_TABLES if level == 1 else TABLES
    if set(required) - {row[0] for row in db.execute("SELECT name FROM sqlite_schema WHERE type='table'")}:
        raise Error("corrupt")
    if write and level != WRITER:
        if level != 1:
            raise Error("incompatible")
        if not rebuild:
            raise Error("rebuild-required")


@contextmanager
def reader(cfg: Config):
    with _errors():
        _check(cfg.path)
        with _open(cfg.path) as db:
            _verify(db, cfg)
            yield db


def _started(pid):
    return int(Path(f"/proc/{pid}/stat").read_bytes().rpartition(b")")[2].split()[19])


def _revision(value):
    return isinstance(value, str) and re.fullmatch(r"(?:[0-9a-f]{1,64}|local)", value)


def owner(cfg: Config) -> dict:
    """An old PID alone never proves a follower is running."""
    stopped = {"state": "stopped", "revision": None}
    unknown = {"state": "unknown", "revision": None}
    try:
        _check(cfg.path)
        path = Path(str(cfg.path) + ".lock")
        expected = _file(path)
        if not expected:
            return stopped
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as handle:
            try:
                fcntl.flock(handle, fcntl.LOCK_SH | fcntl.LOCK_NB)
                return stopped
            except BlockingIOError:
                pass
            record = json.loads(handle.read(1024))
            pid, revision, state = record["pid"], record["revision"], record["state"]
            fd = record["fd"]
            if (type(pid) is int and type(fd) is int and _started(pid) == record["started"]
                    and os.path.samestat(expected, os.stat(f"/proc/{pid}/fd/{fd}")) and _revision(revision)
                    and state in ("following", "ingesting")):
                return {"state": state, "revision": revision}
    except Error as exc:
        if str(exc) == "missing":
            return stopped
    except (OSError, ValueError, TypeError, KeyError, IndexError):
        pass
    return unknown


def checkpoint(db):
    busy, pages, written = db.execute("PRAGMA wal_checkpoint(PASSIVE)").fetchone()
    return {"busy": busy, "pages": pages, "written": written}


@contextmanager
def writer(cfg: Config, revision: str, follow: bool, *, rebuild=False):
    with _errors():
        _check(cfg.path)
        with _open(cfg.path) as db:
            _verify(db, cfg, write=True, rebuild=rebuild)
        fd = os.open(str(cfg.path) + ".lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "r+b") as handle:
            for left in reversed(range(20)):  # `owner` holds a shared lock for a moment while it looks. A real writer stays.
                try:
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if not left:
                        raise Error("busy") from None
                    time.sleep(0.01)
            pid = os.getpid()
            record = dict(pid=pid, fd=fd, started=_started(pid), revision=revision if _revision(revision) else "local",
                          state="following" if follow else "ingesting")
            handle.truncate(0)
            handle.write(encoded(record).encode())
            handle.flush()
            with _open(cfg.path, write=True) as db:
                _verify(db, cfg, write=True, rebuild=rebuild)
                yield db
