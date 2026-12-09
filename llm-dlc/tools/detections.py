#!/usr/bin/env python3
"""What scanning content found, kept apart from what anyone decided about it.

One store for this machine, in the state folder, read by every workspace and every command that scans. An entry is
the result of one scan, and is found again by exactly what that result depends on:

    digest    what was scanned: the SHA-256 of a log's content, the git id of a blob
    scope     the exposure it was scanned for (TRACE_LOG, a checkpoint's git blobs): each opens the bytes its own
              way, and one exposure class can be scanned again without the others
    scanner   the rules, the code that applies them and the Python that ran them
    literals  the version of this machine's protected literals

So the same bytes are scanned once under one set of rules, whichever workspace, checkpoint or release asks, and a
change of the rules or of the literals finds none of the earlier results: nothing has to be told that they are
stale. An entry holds finding ids, masked values and counts, never a value, and nothing of who waived what. Whether
a finding still stands is worked out from the decisions as they are when someone asks (`open_ids`), so an approval
or a withdrawn approval changes the answer for the content that holds that finding and makes no other scan cold.
Until 2026-12-02 a checkpoint kept verdicts under a key that included every decision, and one approval emptied it.

The literal set's version is a keyed hash under a key that stays in the state folder: the version says that two
scans read the same literals and nothing of what they are, so it may stand in a record others read. The store
itself is this machine's (mode 0600); what is published of a detection is its scanner version and counts.

Each row carries a check of its own content (`mac`, an HMAC under the key in the state folder, over the digest, the
scope, the scanner, the literals, the size, the session and what was found). A row whose check does not hold is no
result: the content is scanned again and the row replaced. That catches a row cut short, changed by another tool
or an earlier version of this one, or edited by a process that does not hold the key. It is not a boundary against
a process of the same user that reads the key: every agent on this machine runs as one user, and what a forger
would have to change as well is the scan itself, which a full audit (`LLM_TRACES_FULL=1`) repeats.

Run: python3 llm-dlc/tools/detections.py status | forget [--scope SCOPE]
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import sqlite3
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import policy_client
import repo_context
import redactor

TRACE_LOG = "trace-log"        # a redacted log, published at the CDN by a promotion
NAME = "detections.sqlite"
KEY = "detections.key"
KEPT_DAYS = 30                 # an entry under rules or literals no longer in use is dropped after this long


def utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _read_sources() -> tuple[bytes, ...] | None:
    try:
        return tuple(source.read_bytes() for source in redactor.FINGERPRINTED)
    except OSError:
        return None


# The rules and the code that applies them, as this process took them in: read when this module is imported, which
# is when the rules are. A command scans by these to its end, whatever the files hold by then (another session in
# the same working copy adds a rule, a jj operation updates the checkout while a commit's check runs for minutes),
# so its results are kept under these and no others. Until 2026-12-02 the files were read again each time a cache
# was opened, and a scan by the old rules was then filed as one by the new.
LOADED = (*redactor.LOADED_SCANNER, Path(__file__).read_bytes())
EXECUTION = redactor.LOADED_CODE + redactor.cache_files.loaded_code(sys._getframe().f_code)


def rules_changed() -> bool:
    """Whether the rules or the redactor on disk are no longer the ones this process loaded."""
    return LOADED is None or _read_sources() != LOADED


def loaded_fingerprint(redact) -> str:
    """Redactor.fingerprint for the rules this process loaded: the same value for as long as the files are what
    they were when it began, and still that value once they have changed under it."""
    if LOADED is None:
        raise OSError("the redaction rules could not be read when this process began")
    h = hashlib.sha256(f"{redactor.CACHE_VERSION}\0{sys.version}\0".encode())
    h.update(EXECUTION)
    for data in LOADED:
        h.update(data + b"\0")
    h.update(json.dumps(redact.inputs, ensure_ascii=False).encode())
    return h.hexdigest()


def host_key(folder: Path) -> bytes:
    """The key the literal set's version is hashed under: random, made once, readable by this user alone. A file
    that holds no key (empty, cut short, not hex) is replaced: what was kept under it is not found again, and is
    scanned again. A file that is there and could not be read just now is left as it is and the error is the
    caller's: the store is then off for this command, and nothing kept under the key is lost to a slip."""
    path = Path(folder) / KEY
    try:
        key = bytes.fromhex(path.read_text().strip())
        if len(key) >= 16:
            return key
    except (FileNotFoundError, ValueError):
        pass
    key = os.urandom(32)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        redactor.atomic_write(path, key.hex() + "\n", private=True)
        return bytes.fromhex(path.read_text().strip())  # what is there now: another command may have written first
    except (OSError, ValueError):
        return key  # nowhere to keep it: this process's results are found by this process only


def versions(redact, folder: Path) -> tuple[str, str]:
    """(scanner, literals) for a redactor: what its scan of some bytes depends on, in two parts. Together they are
    what Redactor.fingerprint covers. A stand-in with no literals of its own is its fingerprint and nothing else."""
    inputs = getattr(redact, "inputs", None)
    if inputs is None:
        return redact.fingerprint(), ""
    if LOADED is None:
        raise OSError("the redaction rules could not be read when this process began")
    h = hashlib.sha256(f"{redactor.CACHE_VERSION}\0{sys.version}\0".encode())
    h.update(EXECUTION)
    for data in LOADED:  # the rules this process scans by, not what the files hold now
        h.update(data + b"\0")
    literals = hmac.new(host_key(folder), json.dumps(inputs, ensure_ascii=False).encode(), hashlib.sha256).hexdigest()
    return h.hexdigest(), literals


class Detections:
    """The store. `trusted=False` (a full audit) reads nothing from it and still writes what it scans."""

    def __init__(self, path: Path | None, scanner: str, literals: str, trusted: bool = True, key: bytes = b"") -> None:
        self.path, self.scanner, self.literals, self.trusted, self.key = path, scanner, literals, trusted, key
        self.rejected = 0  # rows whose check did not hold: each was treated as not scanned
        self.hits = self.misses = self.written = self.failed = 0
        self._lock = threading.Lock()
        self._ready, self._broken = False, path is None

    @classmethod
    def beside(cls, redact, folder: Path, trusted: bool = True) -> "Detections":
        """The machine's store, in `folder` (the state folder), for this redactor's rules and literals."""
        folder = Path(folder)
        try:
            scanner, literals = versions(redact, folder)
            key = host_key(folder)
        except OSError:
            return cls(None, "", "")
        return cls(folder / NAME, scanner, literals, trusted, key)

    def _mac(self, digest: str, scope: str, size, session, found: str) -> str:
        """The check a row carries: over everything that says what was scanned, how, and what was found."""
        row = json.dumps([digest, scope, self.scanner, self.literals, size, session, found], separators=(",", ":"), ensure_ascii=False)
        return hmac.new(self.key, row.encode(), hashlib.sha256).hexdigest()

    def _sound(self, digest: str, scope: str, size, session, found: str, mac) -> bool:
        if isinstance(mac, str) and hmac.compare_digest(mac, self._mac(digest, scope, size, session, found)):
            return True
        self.rejected += 1
        return False

    def _connect(self) -> sqlite3.Connection | None:
        """A connection for one question, closed when it is answered: a command that scans holds no file open
        between two of them, and leaves none behind. The table is made, and what is long out of use dropped, by the
        first. A store that cannot be opened is a cache that is not there: every lookup misses, every scan is
        done, and nothing is said."""
        if self._broken:
            return None
        try:
            if not self._ready:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                if not self.path.exists():
                    os.close(os.open(self.path, os.O_CREAT | os.O_WRONLY, 0o600))
            db = sqlite3.connect(self.path, timeout=30, isolation_level=None)
            try:
                if not self._ready:
                    for attempt in range(100):
                        try:
                            db.execute("PRAGMA journal_mode=WAL")
                            break
                        except sqlite3.OperationalError as e:
                            # Several commands making the store at once: the mode is set under a lock sqlite does
                            # not wait for, and a command that met it used to do without the store for its whole run.
                            if "locked" not in str(e) or attempt == 99:
                                raise
                            time.sleep(0.05)
                    db.execute("""CREATE TABLE IF NOT EXISTS detections(
                        digest TEXT NOT NULL, scope TEXT NOT NULL, scanner TEXT NOT NULL, literals TEXT NOT NULL,
                        bytes INTEGER, session TEXT, found TEXT NOT NULL, at TEXT NOT NULL,
                        PRIMARY KEY (digest, scope, scanner, literals)) WITHOUT ROWID""")
                    db.execute("CREATE INDEX IF NOT EXISTS detections_by_session ON detections(session, scope) WHERE session IS NOT NULL")
                    if "mac" not in {row[1] for row in db.execute("PRAGMA table_info(detections)")}:
                        try:  # a store from before 2026-12-03: its rows carry no check, and none of them is a result
                            db.execute("ALTER TABLE detections ADD COLUMN mac TEXT")
                        except sqlite3.OperationalError as e:
                            if "duplicate column" not in str(e):  # another command added it meanwhile
                                raise
                    old = (datetime.now(timezone.utc) - timedelta(days=KEPT_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
                    db.execute("DELETE FROM detections WHERE at<? AND NOT (scanner=? AND literals=?)", (old, self.scanner, self.literals))
                    self._ready = True
                db.execute("PRAGMA synchronous=NORMAL")
            except BaseException:
                db.close()
                raise
            return db
        except (OSError, sqlite3.Error):
            self._broken = True
            return None

    def _run(self, sql: str, values: tuple = (), many: list | None = None) -> list:
        with self._lock:
            db = self._connect()
            if db is None:
                self.failed += 1
                return []
            try:
                if many is not None:
                    db.execute("BEGIN IMMEDIATE")
                    db.executemany(sql, many)
                    db.execute("COMMIT")
                    return []
                return db.execute(sql, values).fetchall()
            except sqlite3.Error:
                self.failed += 1
                return []
            finally:
                db.close()

    def get(self, digest: str, scope: str, size: int | None = None) -> dict | None:
        """What a scan of these bytes found under the rules and literals in use, or None when they were not scanned
        under them. `size`, when given, must be the size the entry was made from."""
        return self.many([digest], scope, {digest: size} if size is not None else None).get(digest)

    def many(self, digests: list[str], scope: str, sizes: dict[str, int] | None = None) -> dict[str, dict]:
        out: dict[str, dict] = {}
        if not self.trusted:
            return out
        digests = list(dict.fromkeys(digests))
        for at in range(0, len(digests), 500):
            page = digests[at:at + 500]
            rows = self._run(f"SELECT digest, bytes, session, found, mac FROM detections WHERE scope=? AND scanner=? AND literals=? "
                             f"AND digest IN ({','.join('?' * len(page))})", (scope, self.scanner, self.literals, *page))
            for digest, size, session, found, mac in rows:
                if not self._sound(digest, scope, size, session, found, mac):
                    continue  # not what a scan here wrote: no result, and the content is read again
                if sizes is not None and sizes.get(digest) is not None and sizes[digest] != size:
                    continue
                try:
                    kept = json.loads(found)
                except ValueError:
                    continue
                if isinstance(kept, dict):  # a row that holds anything else was not scanned: it is read again and replaced
                    out[digest] = {"session": session, "bytes": size, **kept}
        self.hits += len(out)
        self.misses += len(digests) - len(out)
        return out

    def known(self, digests: list[str], scope: str) -> set[str]:
        """Which of these the store holds a result for under the rules and literals in use, asked without counting a
        hit or a miss: a question about the store, not a lookup for a scan."""
        out: set[str] = set()
        digests = list(dict.fromkeys(digests))
        for at in range(0, len(digests), 500):
            page = digests[at:at + 500]
            out |= {digest for digest, size, session, found, mac in self._run(
                f"SELECT digest, bytes, session, found, mac FROM detections WHERE scope=? AND scanner=? AND literals=? "
                f"AND digest IN ({','.join('?' * len(page))})", (scope, self.scanner, self.literals, *page))
                if self._sound(digest, scope, size, session, found, mac)}
        return out

    def of_session(self, session: str, scope: str) -> dict[str, dict]:
        """Every result kept for one session's logs: what a longer log of the session is scanned on from."""
        if not self.trusted:
            return {}
        out = {}
        for digest, size, found, mac in self._run("SELECT digest, bytes, found, mac FROM detections WHERE session=? AND scope=? AND scanner=? "
                                                  "AND literals=?", (session, scope, self.scanner, self.literals)):
            if not self._sound(digest, scope, size, session, found, mac):
                continue
            try:
                kept = json.loads(found)
            except ValueError:
                continue
            if isinstance(kept, dict):
                out[digest] = {"session": session, "bytes": size, **kept}
        return out

    def put(self, digest: str, scope: str, found: dict, size: int | None = None, session: str | None = None) -> None:
        self.put_many([(digest, found, size, session)], scope)

    def put_many(self, rows: list[tuple], scope: str) -> None:
        """Keep results: (digest, found, size, session) each. `found` is what the scope's reader keeps, with finding
        ids, masked values and counts in it and never a value."""
        now, kept = utc(), []
        for digest, found, size, session in rows:
            text = json.dumps(found, separators=(",", ":"))
            kept.append((digest, scope, self.scanner, self.literals, size, session, text, now, self._mac(digest, scope, size, session, text)))
        self._run("INSERT OR REPLACE INTO detections(digest, scope, scanner, literals, bytes, session, found, at, mac) VALUES(?,?,?,?,?,?,?,?,?)",
                  many=kept)
        self.written += len(rows)

    def forget(self, scope: str | None = None) -> int | None:
        """Drop every result of one exposure class, or of all of them when it is not known which a change touched:
        each is then scanned again when it is next asked for. A class is named whole (`git-blob/4/536870912`) or by
        its name alone (`git-blob`, whatever policy and limit it was read under). None when the store could not be
        opened or changed: nothing is known to have been dropped."""
        failed = self.failed
        before = self.count()
        if scope is None:
            self._run("DELETE FROM detections")
        else:
            self._run("DELETE FROM detections WHERE scope=? OR substr(scope, 1, ?)=?", (scope, len(scope) + 1, scope + "/"))
        after = self.count()
        return None if self.failed != failed else before - after

    def count(self, current: bool = False) -> int:
        rows = self._run("SELECT COUNT(*) FROM detections" + (" WHERE scanner=? AND literals=?" if current else ""),
                         (self.scanner, self.literals) if current else ())
        return rows[0][0] if rows else 0

    def status(self) -> dict:
        by_scope = {scope: {"entries": n, "under the rules in use": mine} for scope, n, mine in self._run(
            "SELECT scope, COUNT(*), SUM(scanner=? AND literals=?) FROM detections GROUP BY scope ORDER BY scope", (self.scanner, self.literals))}
        return {"store": str(self.path), "scanner": self.scanner[:16], "literals": self.literals[:16], "scopes": by_scope}


def open_ids(found_ids: dict[str, dict], reviewed, never_reviewed=redactor.NEVER_REVIEWED) -> dict[str, dict]:
    """The findings of a detection that no decision in force waives: kind -> {finding id: what the entry keeps}.
    `reviewed` is the decisions as they are now (finding ids), which no entry holds."""
    out: dict[str, dict] = {}
    for kind, ids in found_ids.items():
        kept = {fid: row for fid, row in ids.items() if kind in never_reviewed or fid not in reviewed}
        if kept:
            out[kind] = kept
    return out


def main(argv: list[str], *, redact: redactor.Redactor | None = None, state: Path | None = None) -> int:
    if redact is None:
        return policy_client.command("detections", argv)
    store = Detections.beside(redact, state or repo_context.STATE)
    if argv[:1] == ["status"] and len(argv) == 1:
        print(json.dumps(store.status(), indent=1))
        return 0
    if argv[:1] == ["forget"] and (len(argv) == 1 or (len(argv) == 3 and argv[1] == "--scope")):
        scope = argv[2] if len(argv) == 3 else None
        dropped = store.forget(scope)
        if dropped is None:
            print(f"the store ({store.path}) could not be opened or changed: nothing is known to have been dropped", file=sys.stderr)
            return 1
        if not dropped and scope is not None:
            print(f"nothing is kept under {scope!r}, and nothing was dropped. The classes kept: "
                  f"{', '.join(store.status()['scopes']) or 'none'}", file=sys.stderr)
            return 1
        print(f"dropped {dropped:,} result(s): each is scanned again when it is next asked for")
        return 0
    print(__doc__.strip().splitlines()[-1], file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
