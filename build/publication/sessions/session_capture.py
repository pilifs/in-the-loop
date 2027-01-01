"""Durable private custody for a disposable session-commit rehearsal. No registration or host discovery."""
from collections import Counter
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import secrets
import sqlite3
from threading import RLock
import time

import capture_store
import redactor
from factory.base.places import scratch
from factory.base.refs import key, encoded
from factory.services import session_events as events, session_journal, session_records as records
from factory.services.session_redaction import Seal, State
from factory.services.session_sources import Providers, stamp


def opaque():
    return secrets.token_hex(16)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def require(condition, why):
    if not condition:
        raise events.Gap(why)


class Scanner(redactor.Redactor):
    """The durable segment cache must distinguish every effective decision, including rollback."""

    def __init__(self, policy):
        policy.check()
        self.policy = policy
        self.work = records.Work()
        self.records = records.Records(policy, {}, self.work)
        super().__init__((policy.literals, policy.user), dict.fromkeys(policy.reviewed),
                         (policy.marker.hex(), policy.approved, policy.reviewed))

    def fingerprint(self):
        p = self.policy
        return key([super().fingerprint(), p.scope, p.edition, p.scanner.hex(), p.normalizer.hex(),
                    sorted(p.approved), sorted(p.reviewed), self.id_of("public-ip", "capture-marker-namespace")])

    def __call__(self, text):
        return self.records.render(text)


TABLES = """
            CREATE TABLE names (subject TEXT PRIMARY KEY, alias TEXT UNIQUE NOT NULL);
            CREATE TABLE active (session TEXT PRIMARY KEY, observed REAL NOT NULL);
            CREATE TABLE inputs (name TEXT PRIMARY KEY, session TEXT, role TEXT, size INTEGER, digest TEXT, cut TEXT);
            CREATE TABLE originals (name TEXT, size INTEGER, digest TEXT, prior INTEGER, suffix BLOB,
                                    PRIMARY KEY(name,digest));
            CREATE TABLE owed (name TEXT, size INTEGER, digest TEXT, PRIMARY KEY(name,digest));
            CREATE TABLE sealed (cut TEXT PRIMARY KEY, name TEXT, descriptor TEXT UNIQUE,
                                 session TEXT, stream TEXT, seal TEXT, scanner TEXT, generation INTEGER);
            CREATE TABLE outbox (id TEXT PRIMARY KEY, event TEXT NOT NULL, sent INTEGER DEFAULT 0);
"""


@dataclass(frozen=True, repr=False)
class Frozen:
    """Names stay private. Only authorized main sessions appear in the rehearsal's Git trailers."""
    name: str
    session: str
    role: str
    seal: Seal


class Captures:
    """A single owner, durable cuts and a recoverable outbox. Nothing here grants a transfer."""

    def __init__(self, top, journal, current, *, excluded=()):
        self.repo, self.journal = journal.repo, journal
        self.current = current
        self.top, self.workspace = top, top / "checkout"
        self.providers = self._sources(top / "producer", excluded)
        self.store = capture_store.CaptureStore(top / "archive/trace-cuts")
        self.checkpoints = capture_store.CaptureStore(top / "offline-segments")
        self.lock = RLock()
        self.work = Counter()
        self._prefixes = {}
        self.fault = lambda where: None
        self.db = self._custody(top / "custody.sqlite")

    def _sources(self, root, excluded):
        return Providers(root, self.workspace, excluded=excluded)

    def _custody(self, path):
        """Initial creation only. A [reopening owner](session_owner.py) supplies its own checked connection."""
        db = sqlite3.connect(path, check_same_thread=False)
        db.row_factory = sqlite3.Row
        db.executescript(TABLES)
        return db

    def guard(self):
        """Ask before an effect or before bytes leave. One owner inside one process has nobody to ask.
        A [reopened owner](session_owner.py) checks its generation, its lease and its pause here."""

    def alias(self, *subject):
        identity = encoded(subject)
        self.db.execute("INSERT OR IGNORE INTO names VALUES(?,?)", (identity, opaque()))
        return self.db.execute("SELECT alias FROM names WHERE subject=?", (identity,)).fetchone()[0]

    def record(self, row):
        self.db.execute("INSERT INTO outbox(id,event) VALUES(?,?)", (row["id"], encoded(row)))

    def flush(self):
        with self.lock:
            batch = [json.loads(row[0]) for row in self.db.execute("SELECT event FROM outbox WHERE sent=0 ORDER BY rowid")]
            if batch:
                self.fault("before-journal")
                prefix = self.journal.append(*batch)
                self.fault("after-journal")
                with self.db:
                    self.db.executemany("UPDATE outbox SET sent=1 WHERE id=?", [(e["id"],) for e in batch])
                return prefix

    def _raw(self, name, raw, *, extension=None):
        """Retain only the new bytes. A failed original never changes the result of sealing."""
        if extension is None:
            running, size, prior = sha256(raw), len(raw), None
            self.work["sourceHashed"] += size
        else:
            running, size, prior = extension
        digest = running.hexdigest()
        if self.db.execute("SELECT 1 FROM originals WHERE name=? AND digest=?", (name, digest)).fetchone():
            return digest
        noted = False
        try:
            with self.db:
                self.db.execute("INSERT OR IGNORE INTO owed VALUES(?,?,?)", (name, size, digest))
            noted = True
            self.fault("original")
            with self.db:
                row = self.db.execute("INSERT INTO originals VALUES(?,?,?,?,?)", (name, size, digest, prior, raw))
                self.db.execute("DELETE FROM owed WHERE name=? AND digest=?", (name, digest))
            self._prefixes[name] = (running, size, row.lastrowid)
            self.work["originalWritten"] += len(raw)
        except (OSError, sqlite3.Error):
            self.work["missed"] += 1
            if not noted:
                self.work["unnoted"] += 1
        return digest

    def _covered(self, name, digest):
        row = self.db.execute("SELECT rowid,* FROM originals WHERE name=? AND digest=?", (name, digest)).fetchone()
        pieces = []
        while row:
            pieces.append(row["suffix"])
            if row["prior"] is None:
                return sha256(b"".join(reversed(pieces))).hexdigest() == digest
            row = self.db.execute("SELECT rowid,* FROM originals WHERE rowid=? AND name=? AND rowid<?",
                                  (row["prior"], name, row["rowid"])).fetchone()
        return False

    def coverage(self):
        """A fresh census independent of hook activity and commit attribution."""
        with self.lock:
            found = self.providers.list()
            prior = {r["name"]: r for r in self.db.execute("SELECT * FROM inputs")}
            counts = Counter(missing=len(prior.keys() - found.keys()))
            for name, item in found.items():
                old = prior.get(name)
                raw = item.path.read_bytes()
                if not old:
                    counts["unseen"] += 1
                elif old["size"] > len(raw):
                    counts["truncated"] += 1
                elif sha256(raw).hexdigest() != old["digest"]:
                    counts["changed"] += 1
                elif not old["cut"] and not item.restricted:
                    counts["incomplete"] += 1
                elif not self._covered(name, old["digest"]):
                    counts["unverified"] += 1
                else:
                    counts["covered"] += 1
            counts["owed"] = self.db.execute("SELECT count(*) FROM owed").fetchone()[0]
            return +counts

    def retry_originals(self):
        """Retry only an exact missing version. Later bytes cannot discharge an older obligation."""
        with self.lock:
            owed = list(self.db.execute("SELECT * FROM owed"))
            if not owed:
                return
            found = self.providers.list()
            for row in owed:
                item = found.get(row["name"])
                if item:
                    try:
                        with item.path.open("rb") as src:
                            raw = src.read(row["size"])
                        if sha256(raw).hexdigest() == row["digest"]:
                            self._raw(row["name"], raw)
                    except OSError:
                        continue

    def _save(self, name, item, cut, state, scanner):
        """Map a native immutable descriptor to one journal occurrence, including after a cold start."""
        prior = self.db.execute("SELECT * FROM sealed WHERE descriptor=?", (state["cutId"],)).fetchone()
        if prior:
            return Seal(**json.loads(prior["seal"]))
        row = self.db.execute("SELECT * FROM sealed WHERE name=? ORDER BY rowid DESC LIMIT 1", (name,)).fetchone()
        old = row and Seal(**json.loads(row["seal"]))
        same = old and row["generation"] == cut["generation"]
        revise = same and old.boundary == cut["sourceEnd"]
        previous = (old.revises or old.cut) if old else None
        seal = Seal(self.repo, self.alias("session", item.session), self.alias("stream", name),
                    old.generation + int(not same) if old else 1,
                    old.source if revise else opaque(), cut["sourceEnd"], old.previous if revise else previous,
                    old.observation if revise else opaque(), opaque(), self.alias("normalizer", cut["normalizer"]),
                    self.alias("scanner", cut["scanner"]), scanner.policy.edition, cut["bytes"], cut["sha256"],
                    previous if revise else None)
        self.db.execute("INSERT INTO sealed VALUES(?,?,?,?,?,?,?,?)",
                        (seal.cut, name, state["cutId"], cut["session"], cut["stream"], encoded(asdict(seal)),
                         cut["scanner"], cut["generation"]))
        for row in seal.events(occurred=now(), actor={"kind": "unknown"}):
            self.record(row)
        return seal

    def _original(self, name, item, info, native):
        if native and self.db.execute("SELECT 1 FROM originals WHERE name=? AND digest=?",
                                      (name, native["sourceSha256"])).fetchone():
            return native["sourceSha256"]
        # The native store independently hashes the entire mutable source. Only that
        # fresh result can certify an extension of the last private, immutable prefix.
        if native and name in self._prefixes:
            running, end, prior = self._prefixes[name]
            if end < info[2] and self.db.execute(
                    "SELECT 1 FROM originals WHERE rowid=? AND name=? AND digest=?",
                    (prior, name, running.hexdigest())).fetchone():
                with item.path.open("rb") as src:
                    src.seek(end)
                    suffix = src.read()
                self.work.update(originalRead=len(suffix), sourceHashed=len(suffix))
                running = running.copy()
                running.update(suffix)
                if running.hexdigest() == native["sourceSha256"]:
                    return self._raw(name, suffix, extension=(running, info[2], prior))
        raw = item.path.read_bytes()
        self.work["originalRead"] += len(raw)
        require(stamp(item.path) == info, "producer changed during capture")
        digest = self._raw(name, raw)
        require(not native or native["sourceSha256"] == digest, "original differs from capture")
        return digest

    def _render(self, path, sid, stream, scanner, *, prefix=None):
        store = self.checkpoints if prefix else self.store
        cut, native, _ = store.capture(path, sid, stream, scanner, return_plain=False,
                                       full=records.audit_requested(False), prefix=prefix)
        count = native["sourceBytes"]
        self.work.update(sourceRead=count, sourceHashed=count, normalized=native["recordsNormalized"],
                         renderedHashed=native["bytesHashed"], reused=native["segmentsReused"])
        self.work["renderedWritten"] += sum(p["bytes"] for p in cut["segments"][native["segmentsReused"]:])
        return cut, native

    def _state(self):
        state = self.current()
        require(type(state) is State, "missing current capture authority")
        state.policy.check()
        return state

    def _allowed(self, seal, state):
        require(not {seal.digest, seal.cut} & state.withdrawn, "withdrawn capture")
        # A revision belongs to the same frozen input. If any rendition was published,
        # changing its bytes requires the independent non-restoration check from Q102.
        if state.withdrawn or state.published:
            family = self.db.execute("SELECT cut, seal FROM sealed WHERE json_extract(seal,'$.source')=?",
                                     (seal.source,))
            for row in family:
                digest = json.loads(row["seal"])["digest"]
                names = {row["cut"], digest}
                require(not names & state.withdrawn, "withdrawn rendition")
                require(digest == seal.digest or not names & state.published,
                        "published correction requires independent qualification")

    def lookup(self, cut):
        row = self.db.execute("SELECT seal FROM sealed WHERE cut=?", (cut,)).fetchone()
        require(row, "missing sealed occurrence")
        seal = Seal(**json.loads(row[0]))
        require(seal.cut == cut and seal.repo == self.repo, "different sealed occurrence")
        return seal

    def verify(self, cut, *, materialize=False):
        """Resolve only a pinned occurrence. A later head with identical bytes cannot fill a gap."""
        seal = self.lookup(cut)
        row = self.db.execute("SELECT * FROM sealed WHERE cut=?", (cut,)).fetchone()
        restored = self.store.restore(row["session"], seal.digest, row["descriptor"], return_plain=materialize)
        require(restored, "missing capture binding")
        info, body = restored
        require((info["sourceEnd"], info["bytes"], info["generation"], info["scanner"], info["stream"]) ==
                (seal.boundary, seal.length, row["generation"], row["scanner"], row["stream"]), "damaged capture")
        self.work["verified"] += info["bytes"]
        self.work["assembled"] += len(body)
        return body

    def authorize(self, cut, scanner):
        seal, state = self.lookup(cut), self._state()
        self._allowed(seal, state)
        fingerprint = self.db.execute("SELECT scanner FROM sealed WHERE cut=?", (cut,)).fetchone()[0]
        require(state.policy == scanner.policy and fingerprint == scanner.fingerprint(),
                "policy changed since capture")
        return seal

    def offline(self, prefix):
        """A validated Pi or OpenCode checkpoint stays private, with no activity or sibling discovery."""
        with self.lock:
            require(isinstance(prefix, capture_store.ProviderPrefix) and prefix.client in ("pi", "opencode")
                    and prefix.source.is_relative_to(self.providers.offline) and prefix.end > 0, "invalid checkpoint")
            stamp(prefix.source)
            scanner = Scanner(self._state().policy)
            cut, native = self._render(prefix.source, prefix.session, prefix.stream, scanner, prefix=prefix)
            require(cut["sourceEnd"] == prefix.end and cut["provider"] == prefix.descriptor(), "wrong boundary")
            restored = self.checkpoints.restore(prefix.session, cut["sha256"], native["cutId"], return_plain=False)
            require(restored and restored[0] == cut and self._state().policy == scanner.policy, "unverified checkpoint")
            return native["cutId"]

    def prompt(self, session):
        """A hook reports workspace activity. It supplies neither bytes nor maker evidence."""
        with self.lock, self.db:
            main = next((s for s in self.providers.list().values()
                         if s.session == session and s.role == "main"), None)
            require(main, "activity outside this workspace")
            self.db.execute("INSERT OR REPLACE INTO active VALUES(?,?)", (session, main.path.stat().st_mtime))

    def _check_members(self, sessions, selected):
        """A restored owner may still be missing bytes for a required stream."""

    def reconcile(self, *, producer=None, clock=None):
        """Independent census when no producer is given. At commit time freeze just the active sessions."""
        with self.lock:
            self.work.clear()
            started = time.monotonic()
            state = self._state()
            scanner = Scanner(state.policy)
            found = self.providers.list()
            if producer is not None:
                from factory.older.sync import LIVE_SECONDS
                cutoff = (time.time() if clock is None else clock) - LIVE_SECONDS
                recent = {r[0] for r in self.db.execute("SELECT session FROM active WHERE observed>=?", (cutoff,))}
                active = {s.session for s in found.values() if s.role == "main" and s.session in recent
                          and s.path.stat().st_mtime >= cutoff} | {producer}
                require(active <= {s.session for s in found.values() if s.role == "main"}, "missing producer")
                found = {k: s for k, s in found.items() if s.session in active}
                for old in self.db.execute("SELECT name, session FROM inputs WHERE role='child'"):
                    require(old["session"] not in active or old["name"] in found, "missing required child")
                self._check_members(recent | active, found)
            frozen = {k: stamp(s.path) for k, s in found.items()}
            known = {r["name"]: r for r in self.db.execute("SELECT * FROM inputs")}
            for name, item in found.items():
                old = known.get(name)
                require(not old or old["role"] == item.role, "provider changed role")
                require(not old or frozen[name][2] >= old["size"], "truncated provider source")
            staged = []
            for name, item in sorted(found.items()):
                cut = native = seal = None
                if not item.restricted:
                    with self.db:
                        stream = self.alias("stream", name)
                    cut, native = self._render(item.path, item.session, stream, scanner)
                digest = self._original(name, item, frozen[name], native)
                require(stamp(item.path) == frozen[name], "producer moved")
                old = known.get(name)
                if not item.restricted and (producer is not None or old and old["cut"]):
                    require(cut["sourceEnd"] and cut["segments"], "no complete provider record")
                staged.append((name, item, digest, cut, native))

            # Private source custody is independent. The complete batch of shared facts and
            # coverage positions must pass both fences before any of it can reach the outbox.
            results = []
            with self.db:
                for name, item, digest, cut, native in staged:
                    seal = None
                    if cut and cut["sourceEnd"] and cut["segments"]:
                        seal = self._save(name, item, cut, native, scanner)
                        self._allowed(seal, state)
                        results.append(Frozen(name, item.session, item.role, seal))
                    self.db.execute("INSERT OR REPLACE INTO inputs VALUES(?,?,?,?,?,?)",
                                    (name, item.session, item.role, frozen[name][2], digest, seal and seal.cut))
                    if item.session == producer and item.role == "main":
                        self.db.execute("INSERT OR REPLACE INTO active VALUES(?,?)", (producer, frozen[name][3] / 1e9))
                again = self.providers.list()
                if producer is not None:
                    again = {k: s for k, s in again.items() if s.session in active}
                require(found == again and all(stamp(s.path) == frozen[k] for k, s in again.items()),
                        "capture membership or input changed")
                require(self._state() == state, "authority moved during capture")
            self.work.update(scans=scanner.work.scanned, scannedBytes=scanner.work.scanned_bytes)
            self.flush()
            self.work["waitNs"] = int((time.monotonic() - started) * 1e9)
            return tuple(results)


@contextmanager
def rehearsal(current, *, excluded=()):
    """Create every mutable resource here. No argument selects an existing journal or production archive."""
    with scratch("session-commits-") as folder, session_journal.rehearsal(opaque()) as journal:
        owner = Captures(Path(folder), journal, current, excluded=excluded)
        with closing(owner.db):
            yield owner
