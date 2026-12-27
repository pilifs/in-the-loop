"""Off by default. Reopen, fence and snapshot one disposable session owner. Only its own tests select it."""
from collections import Counter
from contextlib import closing
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import time

import capture_store
from capture_index import CaptureIndex
from factory.base.refs import JOURNAL, LINE, WriterError, encoded, key
from factory.services import dark_box, session_events as events, session_journal
from factory.services.session_capture import TABLES, Captures, require
from factory.services.session_redaction import Seal
from factory.services.session_sources import Providers

SCHEMA = 1
FORM = 1
FENCED = "a later owner holds this session"
# What the owner itself puts into the journal. Joins, permissions, effects and receipts have other writers.
OWNED = frozenset({"CutObserved", "CutGap", "CutSealed", "CutRevised", "CutBindingPrepared", "CutGitObserved"})
PROTECTED = ("custody.sqlite", "journal", "archive", "offline-segments", "locks")
MADE = ("custody.sqlite", "journal", "archive/trace-cuts", "offline-segments", "locks")
COPIED = ("archive", "offline-segments")
SERVICE = "service:session-rehearsal"
OWNER = """
    CREATE TABLE owner (one INTEGER PRIMARY KEY CHECK (one = 1), repo TEXT NOT NULL, workspace TEXT NOT NULL,
                        schema INTEGER NOT NULL, generation INTEGER NOT NULL, seq INTEGER NOT NULL, until REAL,
                        position TEXT NOT NULL);
"""


class Refused(events.Gap):
    """The state cannot be continued as it is. `codes` say why, without a path or a name."""

    def __init__(self, *codes, report=None):
        super().__init__(", ".join(codes))
        self.codes, self.report = codes, report


class Fenced(events.Conflict):
    """A later generation exists. Nothing this owner still holds may change custody."""


class Stale(Fenced):
    """This owner's own lease ran out. It stops by itself, whether or not anybody has taken over yet."""


class Paused(events.Gap):
    """Reopened or restored, and not established yet."""


class Held(events.Conflict):
    """A live process holds the current generation. Stop it, or take over on purpose."""


def position(prefix):
    """A small record of how far a journal reaches. Q171's continuation format can stand in for it."""
    return dict(form=FORM, repo=prefix.view.repo, seq=prefix.seq, digest=prefix.digest())


def extends(earlier, prefix):
    """Whether `prefix` continues the recorded position without a gap. Never trusts the head: a restore changes it."""
    rows = list(prefix.view.events.values())
    if (type(earlier) is not dict or earlier.get("form") != FORM or earlier.get("repo") != prefix.view.repo
            or type(earlier.get("seq")) is not int or not 0 <= earlier["seq"] <= len(rows)):
        return False
    start = session_journal.Prefix("", earlier["seq"], events.replay(prefix.view.repo, rows[:earlier["seq"]]))
    return start.digest() == earlier["digest"]


def _mask():
    mask = os.umask(0o077)
    os.umask(mask)
    return mask


def _private(top):
    """Owner-only, also the folders in between. A link could lead anywhere."""
    for start in (top, *(top / name for name in PROTECTED)):
        if not start.exists() and not start.is_symlink():
            continue
        for path in (start, *(start.rglob("*") if start.is_dir() and start != top else ())):
            info = path.lstat()
            if path.is_symlink() or info.st_uid != os.getuid() or info.st_mode & 0o077:
                raise Refused("unprotected-state")


def _file(path):
    """A new private file. Never over one that is there."""
    return os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)


def _digest(path):
    running = sha256()
    with open(path, "rb") as source:
        for block in iter(lambda: source.read(1 << 20), b""):
            running.update(block)
    return running.hexdigest()


def _connect(path, *, readonly=False):
    """Never creates a database. A missing one is a refusal, not a fresh start."""
    try:
        db = sqlite3.connect(f"{path.as_uri()}?mode={'ro' if readonly else 'rw'}", uri=True, check_same_thread=False,
                             timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("SELECT count(*) FROM sqlite_master").fetchone()
    except sqlite3.Error:
        raise Refused("missing-custody") from None
    return db


def _journal(root, repo, *, create, backup=None):
    """The disposable journal in a folder that outlives the process. Reopening never initializes one."""
    require(events._opaque(repo), "expected repository reference")
    env, folder, program = session_journal._environment(root), root / "repo", dark_box.program()

    def run(args, text, directory, timeout):
        done = subprocess.run(args, input=text, cwd=directory, timeout=timeout, capture_output=True, env=env)
        return done.returncode, done.stdout, done.stderr.decode(errors="replace")

    def itl(*args):
        return subprocess.run([program, "work", *args], cwd=folder, env=env, stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=20)

    if create or backup:
        (folder / ".itl/events").mkdir(parents=True)
        shutil.copyfile(events.KINDS, folder / ".itl/events" / events.KINDS.name)
        subprocess.run(["git", "init", "-q", "--template="], cwd=folder, env=env, stdin=subprocess.DEVNULL,
                       capture_output=True, check=True, timeout=5)
        steps = [("restore", str(backup), "--by", SERVICE)] if backup else [("init",), ("kinds", "update", "--by", SERVICE)]
        for step in steps:
            if itl(*step).returncode:
                raise Refused("journal-unavailable")
    elif not (folder / ".git").is_dir() or itl("status").returncode:
        raise Refused("missing-journal")
    client = dark_box.client()
    work = client.Work(folder, program=program, by=client.service("session-rehearsal"), code="session-v1", timeout=5,
                       run=run)
    return session_journal._Rehearsal(work, repo), itl


def _lease(top, generation, *, wait=False):
    """A lock a dead process cannot keep. It shows a live owner. The generation is the fence."""
    (top / "locks").mkdir(mode=0o700, exist_ok=True)
    lock = open(top / "locks" / f"owner-{int(generation)}.lock", "ab")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
    except BlockingIOError:
        lock.close()
        return None
    return lock


def _editions(db, view=None):
    """In order of first use: what the journal's cuts were sealed under, then what custody still holds."""
    seen = []
    said = [e["data"].get("decisions") for e in view.events.values() if e["kind"] in ("CutSealed", "CutRevised")] if view else []
    for edition in (*said, *(row[0] for row in db.execute("SELECT json_extract(seal,'$.decisions') FROM sealed ORDER BY rowid"))):
        if edition is not None and edition not in seen:
            seen.append(edition)
    return seen


def _history(db, policies, current, view=None):
    """The order of policy editions in journal and custody against the caller's independently kept one."""
    policies = list(policies)
    state = current()
    known = iter(policies)
    if (len(set(policies)) != len(policies) or not policies or state.policy.edition != policies[-1]
            or not all(edition in known for edition in _editions(db, view))):
        raise Refused("policy-history")


class Owner(Captures):
    """One generation of one owner. Paused after a reopening or a restore until `establish` has passed."""

    def __init__(self, top, journal, itl, current, db, generation, lease, policies, *, excluded=(), paused=True,
                 term=None, clock=time.time):
        self._db, self._itl, self._lease = db, itl, lease
        self.generation, self.policies, self.paused = generation, tuple(policies), paused
        self.term, self.clock = term, clock
        self._ahead = frozenset()
        self.until = db.execute("SELECT until FROM owner").fetchone()[0]
        self._fenced = set()
        super().__init__(top, journal, current, excluded=excluded)
        self._fence()

    def _custody(self, path):
        return self._db

    def _sources(self, root, excluded):
        return Providers(root, self.workspace, excluded=excluded, existing=root.is_dir())

    def _fence(self):
        """Every write of this connection checks the generation inside its own transaction."""
        for name, in self.db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name!='owner'").fetchall():
            if name in self._fenced or not name.isidentifier():
                continue
            for change in ("INSERT", "UPDATE", "DELETE"):
                self.db.execute(
                    f'CREATE TEMP TRIGGER "fence_{name}_{change}" BEFORE {change} ON main."{name}" BEGIN '
                    f"SELECT RAISE(ABORT, '{FENCED}') WHERE (SELECT generation FROM main.owner) IS NOT "
                    f"{int(self.generation)}; END")
            self._fenced.add(name)

    def held(self):
        row = self.db.execute("SELECT generation FROM owner").fetchone()
        return bool(row) and row[0] == self.generation

    def alive(self):
        """The generation and the lease. Also asked before a paused owner writes anything while it establishes."""
        if not self.held():
            raise Fenced(FENCED)
        if self.until is not None and self.clock() >= self.until:
            raise Stale("this owner's lease ran out")

    def guard(self):
        """Before any effect or any bytes leave. Q175's reader calls it at the start and before each block."""
        self.alive()
        if self.paused:
            raise Paused("paused until the reopened state is established")
        self._fence()

    def _state(self):
        self.guard()
        return super()._state()

    def _ours(self, call, *args, **options):
        try:
            return call(*args, **options)
        except sqlite3.IntegrityError as error:
            if FENCED in str(error):
                raise Fenced(FENCED) from None
            raise

    def renew(self):
        """Keep the lease while working. Its own committed step, never inside another transaction."""
        if self.term is None or self.db.in_transaction:
            return
        self.alive()
        until = self.clock() + self.term
        with self.db:
            self.db.execute("UPDATE owner SET until=? WHERE generation=?", (until, self.generation))
        if self.held():
            self.until = until

    def book(self, authority, services):
        """The only way to a commit adapter over this owner: its tables are fenced from the first write, and
        every request and admission asks the owner again right before Git is reached."""
        self.guard()
        book = _book()(self, _Guarded(authority, self), services)
        self._fence()
        return book

    def retry_originals(self):
        self.renew()
        self.guard()
        super().retry_originals()
        self.alive()                                       # the store swallows a failed write, also a fenced one

    def prompt(self, session):
        self.renew()
        self.guard()
        return self._ours(super().prompt, session)

    def _check_members(self, sessions, selected):
        if not self._ahead:
            return
        # Include the old associations even if a main or a child disappeared. A new
        # name or a missing alias cannot prove independence.
        for stream in self._ahead:
            row = self.db.execute("SELECT subject FROM names WHERE alias=?", (stream,)).fetchone()
            try:
                kind, name = json.loads(row[0]) if row else (None, None)
            except (TypeError, ValueError):
                raise Refused("unknown-stream") from None
            if kind != "stream" or not isinstance(name, str) or row[0] != encoded(("stream", name)):
                raise Refused("unknown-stream")
            source = self.db.execute("SELECT session FROM inputs WHERE name=?", (name,)).fetchone()
            if not source or not source[0]:
                raise Refused("unknown-stream")
            if source[0] in sessions or name in selected:
                raise Refused("stream-ahead")

    def capture_independent(self, producer):
        """Only the disabled recovery exercise. Keep the full producer, active and child selection."""
        with self.lock:
            self.guard()
            if (len(self._ahead) != 1 or not isinstance(producer, str) or not producer
                    or os.environ.get("ITL_UNDER_TEST") != "1"
                    or Path.home() != self.top / "home" or os.environ.get("ITL_HOOKS") != "off"):
                raise Refused("requires-independent-producer")
            self.renew()
            # The producer selection calls _check_members before the first capture. The ordinary
            # commit route still uses the stronger whole-census refusal in reconcile below.
            return self._ours(super().reconcile, producer=producer)

    def reconcile(self, **options):
        self.renew()
        if self._ahead:
            # The journal holds a later cut of this stream than custody does. A new cut would be refused there
            # and its events would keep every later flush from passing. So nothing is staged at all.
            for name in self.providers.list():
                row = self.db.execute("SELECT alias FROM names WHERE subject=?", (encoded(("stream", name)),)).fetchone()
                if row and row[0] in self._ahead:
                    raise Refused("stream-ahead")
        return self._ours(super().reconcile, **options)

    def flush(self):
        with self.lock:
            self.renew()
            self.guard()
            prefix = self._ours(super().flush)
            if prefix is not None:
                with self.db:
                    self.db.execute("UPDATE owner SET seq=?, position=? WHERE generation=? AND seq<=?",
                                    (prefix.seq, encoded(position(prefix)), self.generation, prefix.seq))
            return prefix

    def verify(self, cut, *, materialize=False):
        if materialize:
            self.guard()
        return super().verify(cut, materialize=materialize)

    def close(self):
        self.db.close()
        if self._lease:
            self._lease.close()

    def _rebuild(self):
        """The running hash of each original, from the stored chain. Never saved, so never trusted from disk."""
        counts = Counter()
        self._prefixes.clear()
        for row in self.db.execute("SELECT name, size, digest FROM inputs").fetchall():
            first = at = self.db.execute("SELECT rowid,* FROM originals WHERE name=? AND digest=?",
                                         (row["name"], row["digest"])).fetchone()
            pieces = []
            while at:
                pieces.append(at["suffix"])
                if at["prior"] is None:
                    break
                at = self.db.execute("SELECT rowid,* FROM originals WHERE rowid=? AND name=? AND rowid<?",
                                     (at["prior"], row["name"], at["rowid"])).fetchone()
            running = sha256()
            for piece in reversed(pieces):
                running.update(piece)
            size = sum(map(len, pieces))
            counts["hashed"] += size
            if at and size == row["size"] and running.hexdigest() == row["digest"]:
                self._prefixes[row["name"]] = (running, size, first["rowid"])
                counts["rebuilt"] += 1
            else:
                counts["unverified"] += 1
        return counts

    def inspect(self):
        """Reads only: no table, journal entry, Git request or transfer comes of it. Opaque handles and counts."""
        with self.lock:
            if not self.held():
                raise Fenced(FENCED)
            tables = {r[0] for r in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            recorded = self.db.execute("SELECT seq FROM owner").fetchone()[0]
            prefix = self.journal.read()
            view, rows = prefix.view, self.db.execute("SELECT id, event, sent FROM outbox ORDER BY rowid").fetchall()
            said = {r["id"]: events.validate(json.loads(r["event"])) for r in rows}
            there = [r["id"] for r in rows if view.events.get(r["id"]) == said[r["id"]]]
            lost = [r["id"] for r in rows if r["sent"] and r["id"] not in there]
            conflicting = [r["id"] for r in rows if not r["sent"] and r["id"] in view.events and r["id"] not in there]
            order = [k for k in view.events if k in said]
            # An outcome of Git for an attempt custody prepared is its own earlier answer: it is taken back
            # under its original identity. A cut or a preparation custody never held cannot come from the journal.
            waiting = {r["id"]: r["revision"] for r in self.db.execute(
                "SELECT id, revision FROM attempts WHERE outcome IS NULL AND recorded IS NOT NULL")} if "attempts" in tables else {}
            after = [k for k, e in view.events.items() if e["kind"] in OWNED and k not in said]
            adopted = [k for k in after if view.events[k]["kind"] == "CutGitObserved"
                       and waiting.get(view.events[k]["data"]["attempt"]) == view.events[k]["data"]["revision"]]
            journal = dict(seq=prefix.seq, recorded=recorded, lost=lost, conflicting=conflicting,
                           acknowledged=[r["id"] for r in rows if not r["sent"] and r["id"] in there],
                           unsent=[r["id"] for r in rows if not r["sent"] and r["id"] not in view.events],
                           after=[k for k in after if k not in adopted], adopted=adopted,
                           reordered=order != [k for k in said if k in view.events])
            aliases = {r[0] for r in self.db.execute("SELECT alias FROM names")}
            cuts, before = dict(sealed=0, verified=0, missing=[], unnamed=[], damaged=[]), self.work["verified"]
            held = {r["cut"]: json.loads(r["seal"]) for r in self.db.execute("SELECT cut, seal FROM sealed")}
            # Every cut this custody put into the journal must still be here, as the journal has it.
            for name, event in said.items():
                if event["kind"] in ("CutSealed", "CutRevised") and name in view.events:
                    occurrence = view.cut(name)
                    if name not in held or any(occurrence.get(k) != v for k, v in held[name].items()):
                        cuts["missing"].append(name)
            for row in self.db.execute("SELECT cut, seal FROM sealed ORDER BY rowid").fetchall():
                if row["cut"] in cuts["missing"]:
                    continue
                seal = Seal(**json.loads(row["seal"]))
                cuts["sealed"] += 1
                if not {seal.session, seal.stream, seal.normalizer, seal.redaction} <= aliases:
                    cuts["unnamed"].append(row["cut"])
                try:
                    Captures.verify(self, row["cut"])
                    cuts["verified"] += 1
                except (events.Invalid, WriterError, OSError, sqlite3.Error, ValueError):
                    cuts["missing"].append(row["cut"])
            attempts = Counter()
            if "attempts" in tables:
                for row in self.db.execute("SELECT recorded, outcome, json_extract(intent,'$.private') FROM attempts"):
                    attempts[row[1] or ("unrequested" if row[0] is None else "private" if row[2] else "open")] += 1
            if "preparations" in tables:
                for row in self.db.execute("SELECT * FROM preparations").fetchall():
                    try:
                        detail = json.loads(row["details"])
                        whole = (key(detail) == row["identity"] and detail["revision"] == row["revision"]
                                 and all(pin["cut"] in held for pin in detail["pins"] + detail["retained"])
                                 and all(cut in held and held[cut]["digest"] == digest for _, digest, cut in detail["links"]))
                        if whole and detail["change"] not in aliases:
                            cuts["unnamed"].append(row["revision"])
                    except (ValueError, KeyError, TypeError):
                        whole = False
                    if not whole:
                        cuts["damaged"].append(row["revision"])   # a Git revision: no private name
            return dict(generation=self.generation, paused=self.paused, journal=journal, cuts=cuts,
                        owed=self.db.execute("SELECT count(*) FROM owed").fetchone()[0],
                        inputs=self.db.execute("SELECT count(*) FROM inputs").fetchone()[0],
                        attempts=dict(attempts), verifiedBytes=self.work["verified"] - before)

    def establish(self, *, accept_missing=(), accept_after=()):
        """Consistency, then effects. An operator names each loss that is accepted. Nothing is accepted by default."""
        with self.lock:
            report = self.inspect()
            journal, cuts, codes = report["journal"], report["cuts"], []
            if journal["lost"] or journal["recorded"] > journal["seq"] or journal["reordered"]:
                codes.append("journal-behind")           # truncated, or another journal: never refilled from here
            if journal["conflicting"]:
                codes.append("journal-conflict")
            if set(journal["after"]) - set(accept_after):
                codes.append("journal-ahead")            # acknowledged after the boundary this custody was cut at
            if set(cuts["missing"]) - set(accept_missing):
                codes.append("missing-cut")
            if cuts["unnamed"]:
                codes.append("missing-alias")
            if cuts["damaged"]:
                codes.append("damaged-preparation")
            view = self.journal.read().view
            _history(self.db, self.policies, self.current, view)
            if codes:
                raise Refused(*codes, report=report)
            lost = [view.events[k] for k in journal["after"]]
            ahead = frozenset(e["data"]["stream"] if "stream" in e["data"] else view.cut(e["id"])["stream"]
                              for e in lost if e["kind"] in ("CutObserved", "CutGap", "CutSealed", "CutRevised"))
            self.alive()                                  # the generation and the lease, before the first write
            self.renew()
            try:
                with self.db:
                    for name in journal["adopted"]:
                        event = view.events[name]
                        self.db.execute("INSERT INTO outbox(id,event,sent) VALUES(?,?,1)", (name, encoded(event)))
                        self.db.execute("UPDATE attempts SET outcome=? WHERE id=? AND outcome IS NULL",
                                        (event["data"]["outcome"], event["data"]["attempt"]))
                report["originals"] = dict(self._rebuild())
                self._ahead, self.paused = ahead, False
                self.flush()                              # a lost acknowledgment: the same events under the same IDs
                self.fault("established")
            except BaseException as error:
                # Established means all of it. An owner that stopped halfway is as paused as it was.
                self.paused = True
                self._prefixes.clear()
                if isinstance(error, sqlite3.IntegrityError) and FENCED in str(error):
                    raise Fenced(FENCED) from None
                raise
            report["paused"] = False
            return report

    def checkpoint(self, folder, *, authority=None, previous=None):
        """Declare a boundary under the fence, then copy while capture goes on. The name is kept by the caller.
        Every snapshot is whole. One that names a predecessor must continue it, and that is all the link says."""
        folder = _place(folder)
        self.guard()
        earlier = _manifest(*previous) if previous else None
        folder.mkdir(mode=0o700)
        with self.lock:
            self.guard()
            self.flush()
            require(not self.db.in_transaction, "unfinished custody transaction")
            prefix = self.journal.read()
            if earlier and (earlier["boundary"]["repo"] != self.repo or earlier["boundary"]["generation"] > self.generation
                            or not extends(earlier["boundary"]["journal"], prefix)):
                raise Refused("broken-chain")
            self.fault("before-boundary")
            os.close(_file(folder / "custody.sqlite"))
            with closing(sqlite3.connect(folder / "custody.sqlite")) as copy:
                self.db.backup(copy)
            boundary = dict(form=FORM, repo=self.repo, generation=self.generation, journal=position(prefix),
                            policy=_editions(self.db, prefix.view),
                            git=authority and {name: authority.ref(name) for name in (JOURNAL, LINE)})
        self.fault("after-boundary")                      # from here on appends are after the boundary
        (folder / "journal-backup").mkdir(mode=0o700)
        done = self._itl("backup", str(folder / "journal-backup"))
        if done.returncode:
            raise Refused("journal-unavailable")
        made = json.loads(done.stdout)
        taken = dict(path=str(Path(made["path"]).relative_to(folder)), head=made["head"], entries=made["entries"])
        for name in COPIED:
            if (self.top / name).is_dir():
                _copy(self.top / name, folder / name)
        if authority:
            authority.call("bundle", "create", "-q", str(folder / "git.bundle"), "--all")
            os.chmod(folder / "git.bundle", 0o600)
        self.fault("after-copy")
        _check(folder)
        files = sorted([str(p.relative_to(folder)), p.stat().st_size, _digest(p)] for p in folder.rglob("*") if p.is_file())
        manifest = dict(form=FORM, boundary=boundary, previous=previous[1] if previous else None, journal=taken, files=files)
        with open(_file(folder / "manifest.json"), "w") as out:
            out.write(encoded(manifest))
        return dict(name=key(manifest), files=len(files), written=sum(f[1] for f in files), boundary=boundary)


class _Guarded:
    """The Git writer, unchanged, with the owner asked again in front of the two calls that reach it."""

    def __init__(self, authority, owner):
        self._authority, self._owner = authority, owner

    def __getattr__(self, name):
        return getattr(self._authority, name)

    def request(self, *args, **options):
        self._owner.guard()
        return self._authority.request(*args, **options)

    def admit(self, *args, **options):
        # Inside the writer's own lock the adapter's fence asks `_state` once more, and `_state` asks the owner.
        self._owner.guard()
        return self._authority.admit(*args, **options)


def _book():
    """The commit adapter with the owner asked at every entry. Made late: its imports are the writer's."""
    from factory.services.session_commits import Commits

    def asked(name):
        def call(self, *args, **options):
            self.owner.renew()
            self.owner.guard()
            return self.owner._ours(getattr(Commits, name), self, *args, **options)
        return call

    return type("Book", (Commits,), {name: asked(name) for name in
                                     ("prepare", "request", "admit", "submit_prepared", "recover", "archive_source")})


def _copy(source, target):
    """One folder at a time. A stream is copied under its own lock, so it is whole and the others go on."""
    target.mkdir(mode=0o700)
    lock = None
    if (source / "capture.lock").is_file():
        lock = open(source / "capture.lock", "ab")
        if (source / "index.sqlite-journal").exists():
            # A writer of this stream was killed. Finish its rollback first, as every reader of the store does.
            fcntl.flock(lock, fcntl.LOCK_EX)
            CaptureIndex.recover_journal(source)
        fcntl.flock(lock, fcntl.LOCK_SH)
    try:
        for item in sorted(source.iterdir()):
            if item.is_symlink() or item.name == "tmp" or item.name.endswith(("-journal", "-wal", "-shm")):
                continue
            if item.is_dir():
                _copy(item, target / item.name)
            elif item.name.endswith(".lock"):
                os.close(_file(target / item.name))
            elif item.name.endswith((".sqlite", ".db")):
                os.close(_file(target / item.name))
                # A stream's index is read only, under its lock. Elsewhere SQLite rolls back what a killed writer left.
                with closing(sqlite3.connect(item.as_uri() + ("?mode=ro" if lock else ""), uri=True, timeout=5)) as old, \
                        closing(sqlite3.connect(target / item.name)) as new:
                    old.backup(new)
            else:
                with open(item, "rb") as old, open(_file(target / item.name), "wb") as new:
                    shutil.copyfileobj(old, new)
    finally:
        if lock:
            lock.close()


def _manifest(folder, name):
    """A manifest counts only under the name its keeper has. The copy cannot vouch for itself."""
    try:
        text = (Path(folder) / "manifest.json").read_text()
        doc = json.loads(text)
    except (OSError, ValueError):
        raise Refused("missing-snapshot") from None
    if (type(doc) is not dict or doc.get("form") != FORM or key(doc) != name or encoded(doc) != text
            or doc.keys() != {"form", "boundary", "previous", "journal", "files"}):
        raise Refused("wrong-snapshot")
    return doc


def _chain(chain):
    """Oldest first. Each snapshot names the one before it and does not go back behind it. The last is restored."""
    previous = earlier = None
    for folder, name in chain:
        doc = _manifest(folder, name)
        if earlier is not None and (doc["previous"] != previous
                                    or doc["boundary"]["repo"] != earlier["boundary"]["repo"]
                                    or doc["boundary"]["generation"] < earlier["boundary"]["generation"]
                                    or doc["boundary"]["journal"]["seq"] < earlier["boundary"]["journal"]["seq"]):
            raise Refused("broken-chain")
        previous, earlier, last = name, doc, Path(folder)
    require(earlier, "no snapshot")
    places = []
    for path, size, digest in earlier["files"]:
        part = Path(path)
        source = last / part
        if part.is_absolute() or ".." in part.parts:
            raise Refused("wrong-snapshot")
        if not source.is_file() or source.is_symlink() or source.stat().st_size != size or _digest(source) != digest:
            raise Refused("damaged-snapshot")
        places.append((path, source))
    return previous, earlier, places


def _check(folder):
    """Every sealed cut of the copied custody restores from the copied store, before the snapshot gets a name."""
    store = capture_store.CaptureStore(folder / "archive/trace-cuts")
    with closing(_connect(folder / "custody.sqlite", readonly=True)) as db:
        for row in db.execute("SELECT * FROM sealed"):
            seal = Seal(**json.loads(row["seal"]))
            try:
                restored = store.restore(row["session"], seal.digest, row["descriptor"], return_plain=False)
            except (WriterError, OSError, sqlite3.Error):
                restored = None
            if not restored or (restored[0]["sourceEnd"], restored[0]["bytes"]) != (seal.boundary, seal.length):
                raise Refused("inconsistent-snapshot")


def _place(top):
    """Git, ITL and SQLite make their files by the process's mask. So the mask is checked, not repaired after."""
    top = Path(top)
    if _mask() != 0o077 or top.resolve() != top:
        raise Refused("unprotected-process")
    return top


def create(top, repo, current, *, policies, excluded=(), term=None, clock=time.time):
    """Initial creation. Refuses a place that holds any protected state."""
    top = _place(top)
    top.mkdir(mode=0o700, exist_ok=True)
    if any((top / name).exists() for name in MADE):
        raise Refused("not-empty")
    _private(top)
    (top / "journal").mkdir(mode=0o700)
    journal, itl = _journal(top / "journal", repo, create=True)
    os.close(_file(top / "custody.sqlite"))
    db = _connect(top / "custody.sqlite")
    db.executescript(TABLES + OWNER)
    with db:
        db.execute("INSERT INTO owner VALUES(1,?,?,?,1,0,?,?)", (repo, str(top / "checkout"), SCHEMA,
                   None if term is None else clock() + term, encoded(position(journal.read()))))
    _history(db, policies, current)
    return Owner(top, journal, itl, current, db, 1, _lease(top, 1), policies, excluded=excluded, paused=False,
                 term=term, clock=clock)


def reopen(top, repo, current, *, policies, takeover=False, excluded=(), term=None, clock=time.time):
    """A fresh process on existing state. Creates no table, no journal and no generation of its own choosing."""
    top = _place(top)
    if not top.is_dir():
        raise Refused("missing-custody")
    _private(top)
    db, live, lease = _connect(top / "custody.sqlite"), None, None
    try:
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        row = db.execute("SELECT * FROM owner").fetchone() if "owner" in tables else None
        if not row or row["schema"] != SCHEMA or not {"names", "inputs", "originals", "owed", "sealed", "outbox"} <= tables:
            raise Refused("wrong-custody")
        if row["repo"] != repo or row["workspace"] != str(top / "checkout"):
            raise Refused("wrong-owner")
        journal, itl = _journal(top / "journal", repo, create=False)
        try:
            prefix = journal.read()
            recorded = json.loads(row["position"])
        except (events.Invalid, ValueError):
            raise Refused("wrong-journal") from None
        if prefix.seq < row["seq"]:
            raise Refused("journal-behind")
        if not extends(recorded, prefix):
            raise Refused("wrong-journal")                 # as long as custody saw it, but not the same events
        _history(db, policies, current, prefix.view)
        # One writer at a time takes the next generation. The loser sees the winner's lease.
        db.execute("BEGIN IMMEDIATE")
        generation, until = db.execute("SELECT generation, until FROM owner").fetchone()
        live = _lease(top, generation)
        # A dead holder's lock is free. A stuck one is passed when its lease has run out, or on purpose.
        if live is None and not takeover and not (until is not None and clock() >= until):
            raise Held("a live owner holds this session")
        lease = _lease(top, generation + 1)
        if lease is None:
            raise Held("another process is taking this session")
        db.execute("UPDATE owner SET generation=?, until=?",
                   (generation + 1, None if term is None else clock() + term))
        db.commit()
        if live:
            live.close()
    except BaseException:
        db.rollback()
        db.close()
        for lock in (live, lease):
            if lock:
                lock.close()
        raise
    return Owner(top, journal, itl, current, db, generation + 1, lease, policies, excluded=excluded, term=term,
                 clock=clock)


def restore(chain, top, repo, current, *, policies, excluded=(), term=None, clock=time.time):
    """Into an empty place, with nothing of a former process. The result is paused and has a new generation."""
    top = _place(top)
    name, last, places = _chain(chain)
    if last["boundary"]["repo"] != repo:
        raise Refused("wrong-owner")
    git = last["boundary"]["git"]
    if git and "git.bundle" not in [path for path, _ in places]:
        raise Refused("wrong-snapshot")                    # a boundary that names Git's refs comes with Git's objects
    top.mkdir(mode=0o700, exist_ok=True)
    if any((top / part).exists() for part in (*MADE, "restoring", *(("checkout",) if git else ()))):
        raise Refused("not-empty")
    _private(top)
    made = [top / part for part in (*PROTECTED, "restoring", "checkout") if not (top / part).exists()]
    try:
        return _restore(last, places, top, repo, current, policies=policies, excluded=excluded, term=term, clock=clock)
    except BaseException:
        # A restore that stops leaves the place as empty as it found it. Only what this call made is taken away.
        for path in made:
            shutil.rmtree(path) if path.is_dir() else path.unlink(missing_ok=True)
        raise


def _restore(last, places, top, repo, current, **options):
    staging = top / "restoring"
    for path, source in places:
        part = Path(path)
        target = (staging if part.parts[0] in ("journal-backup", "git.bundle") else top) / part
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with open(source, "rb") as old, open(_file(target), "wb") as new:
            shutil.copyfileobj(old, new)
    with closing(_connect(top / "custody.sqlite")) as db:
        row = db.execute("SELECT * FROM owner").fetchone()
        if not row or row["repo"] != repo or row["workspace"] != str(top / "checkout"):
            raise Refused("wrong-owner")                   # another place is a migration, which is not this facility
    (top / "journal").mkdir(mode=0o700)
    _journal(top / "journal", repo, create=False, backup=staging / last["journal"]["path"])
    git = last["boundary"]["git"]
    if git:
        (top / "checkout").mkdir(mode=0o700)
        env = session_journal._environment(top)

        def run(*command):
            return subprocess.run(["git", *command], cwd=top / "checkout", env=env, stdin=subprocess.DEVNULL,
                                  capture_output=True, text=True, timeout=30)

        if run("init", "-q", "--template=").returncode or run("fetch", "-q", str(staging / "git.bundle"), "+refs/*:refs/*").returncode:
            raise Refused("damaged-snapshot")
        # The bundle is taken after the boundary. It may be ahead of it, and never behind or beside it.
        for name, oid in git.items():
            if oid and run("merge-base", "--is-ancestor", oid, name).returncode:
                raise Refused("git-behind")
    shutil.rmtree(staging)
    owner = reopen(top, repo, current, **options)
    if not extends(last["boundary"]["journal"], owner.journal.read()):
        owner.close()
        raise Refused("journal-behind")
    return owner
