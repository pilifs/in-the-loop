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
                        schema INTEGER NOT NULL, generation INTEGER NOT NULL, seq INTEGER NOT NULL, until REAL);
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


def _editions(db):
    seen = []
    for row in db.execute("SELECT json_extract(seal,'$.decisions') FROM sealed ORDER BY rowid"):
        if row[0] not in seen:
            seen.append(row[0])
    return seen


def _history(db, policies, current):
    """Custody's own order of policy editions against the caller's independently kept one."""
    policies = list(policies)
    state = current()
    known = iter(policies)
    if (len(set(policies)) != len(policies) or not policies or state.policy.edition != policies[-1]
            or not all(edition in known for edition in _editions(db))):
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

    def guard(self):
        """Before any effect or any bytes leave. Q175's reader calls it at the start and before each block."""
        if not self.held():
            raise Fenced(FENCED)
        if self.until is not None and self.clock() >= self.until:
            raise Stale("this owner's lease ran out")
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
        self.guard()
        until = self.clock() + self.term
        with self.db:
            self.db.execute("UPDATE owner SET until=? WHERE generation=?", (until, self.generation))
        if self.held():
            self.until = until

    def book(self, authority, services):
        """The only way to a commit adapter over this owner: its tables are fenced from the first write, and
        every request and admission asks the owner again right before Git is reached."""
        from factory.services.session_commits import Commits
        self.guard()
        book = Commits(self, _Guarded(authority, self), services)
        self._fence()
        return book

    def prompt(self, session):
        self.renew()
        self.guard()
        return self._ours(super().prompt, session)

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
                    self.db.execute("UPDATE owner SET seq=max(seq,?) WHERE generation=?", (prefix.seq, self.generation))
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
            cuts, before = dict(sealed=0, verified=0, missing=[], unnamed=[]), self.work["verified"]
            for row in self.db.execute("SELECT cut, seal FROM sealed ORDER BY rowid").fetchall():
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
                for row in self.db.execute("SELECT json_extract(details,'$.change') FROM preparations"):
                    if row[0] not in aliases:
                        cuts["unnamed"].append("preparation")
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
            _history(self.db, self.policies, self.current)
            if codes:
                raise Refused(*codes, report=report)
            report["originals"] = dict(self._rebuild())
            view = self.journal.read().view
            lost = [view.events[k] for k in journal["after"]]
            self._ahead = frozenset(e["data"]["stream"] if "stream" in e["data"] else view.cut(e["id"])["stream"]
                                    for e in lost if e["kind"] in ("CutObserved", "CutGap", "CutSealed", "CutRevised"))
            if journal["adopted"]:
                with self.db:
                    for name in journal["adopted"]:
                        event = view.events[name]
                        self.db.execute("INSERT INTO outbox(id,event,sent) VALUES(?,?,1)", (name, encoded(event)))
                        self.db.execute("UPDATE attempts SET outcome=? WHERE id=? AND outcome IS NULL",
                                        (event["data"]["outcome"], event["data"]["attempt"]))
            self.paused = False
            self.flush()                                  # a lost acknowledgment: the same events under the same IDs
            report["paused"] = False
            return report

    def checkpoint(self, folder, *, authority=None, previous=None):
        """Declare a boundary under the fence, then copy while capture goes on. The name is kept by the caller."""
        folder = _place(folder)
        self.guard()
        earlier = _manifest(*previous) if previous else None
        known = {path: (size, digest, holder or previous[1]) for path, size, digest, holder in earlier["files"]} if earlier else {}
        folder.mkdir(mode=0o700)
        with self.lock:
            self.guard()
            self.flush()
            require(not self.db.in_transaction, "unfinished custody transaction")
            prefix = self.journal.read()
            self.fault("before-boundary")
            os.close(_file(folder / "custody.sqlite"))
            with closing(sqlite3.connect(folder / "custody.sqlite")) as copy:
                self.db.backup(copy)
            boundary = dict(form=FORM, repo=self.repo, generation=self.generation, journal=position(prefix),
                            policy=_editions(self.db),
                            git=authority and {name: authority.ref(name) for name in (JOURNAL, LINE)})
        self.fault("after-boundary")                      # from here on appends are after the boundary
        (folder / "journal-backup").mkdir(mode=0o700)
        done = self._itl("backup", str(folder / "journal-backup"))
        if done.returncode:
            raise Refused("journal-unavailable")
        made = json.loads(done.stdout)
        taken = dict(path=str(Path(made["path"]).relative_to(folder)), head=made["head"], entries=made["entries"])
        counts, inherited = Counter(), {}
        for name in COPIED:
            if (self.top / name).is_dir():
                _copy(self.top / name, folder / name, name, known, inherited, counts)
        if authority:
            authority.call("bundle", "create", "-q", str(folder / "git.bundle"), "--all")
            os.chmod(folder / "git.bundle", 0o600)
        self.fault("after-copy")
        _check(folder, inherited, previous)
        files = sorted([str(p.relative_to(folder)), p.stat().st_size, _digest(p), None]
                       for p in folder.rglob("*") if p.is_file())
        files = sorted(files + [[path, size, digest, holder] for path, (size, digest, holder) in inherited.items()])
        manifest = dict(form=FORM, boundary=boundary, previous=previous[1] if previous else None, journal=taken, files=files)
        with open(_file(folder / "manifest.json"), "w") as out:
            out.write(encoded(manifest))
        return dict(name=key(manifest), files=len(files), written=sum(f[1] for f in files if f[3] is None),
                    inherited=sum(f[1] for f in files if f[3]), boundary=boundary)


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


def _copy(source, target, relative, known, inherited, counts):
    """One folder at a time. A stream is copied under its own shared lock, so it is whole and the others go on."""
    target.mkdir(mode=0o700)
    lock = None
    if (source / "capture.lock").is_file():
        lock = open(source / "capture.lock", "ab")
        fcntl.flock(lock, fcntl.LOCK_SH)
    try:
        for item in sorted(source.iterdir()):
            name = f"{relative}/{item.name}"
            if item.is_symlink() or item.name == "tmp" or item.name.endswith(("-journal", "-wal", "-shm")):
                continue
            if item.is_dir():
                _copy(item, target / item.name, name, known, inherited, counts)
            elif item.name.endswith(".lock"):
                os.close(_file(target / item.name))
            elif item.name.endswith((".sqlite", ".db")):
                os.close(_file(target / item.name))
                with closing(sqlite3.connect(item.as_uri() + "?mode=ro", uri=True)) as old, \
                        closing(sqlite3.connect(target / item.name)) as new:
                    old.backup(new)
            else:
                size, digest = item.stat().st_size, _digest(item)
                if known.get(name, ())[:2] == (size, digest):
                    inherited[name] = known[name]            # immutable and already held by an earlier snapshot
                    continue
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
    """Base first. Each increment names the one before it, and every file is where its manifest says."""
    found, previous = {}, None
    for folder, name in chain:
        doc = _manifest(folder, name)
        if doc["previous"] != previous:
            raise Refused("broken-chain")
        found[name], previous = (Path(folder), doc), name
    require(found, "no snapshot")
    folder, last = found[previous]
    places = []
    for path, size, digest, holder in last["files"]:
        part = Path(path)
        if part.is_absolute() or ".." in part.parts or (holder or previous) not in found:
            raise Refused("broken-chain")
        source = found[holder or previous][0] / part
        if not source.is_file() or source.is_symlink() or source.stat().st_size != size or _digest(source) != digest:
            raise Refused("damaged-snapshot")
        places.append((path, source))
    return previous, last, places


def _check(folder, inherited, previous):
    """Every sealed cut of the copied custody restores from the copied store, before the snapshot gets a name."""
    if inherited:
        return                                             # an increment is checked whole, through its chain, at restore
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
        db.execute("INSERT INTO owner VALUES(1,?,?,?,1,0,?)",
                   (repo, str(top / "checkout"), SCHEMA, None if term is None else clock() + term))
    _history(db, policies, current)
    return Owner(top, journal, itl, current, db, 1, _lease(top, 1), policies, excluded=excluded, paused=False,
                 term=term, clock=clock)


def reopen(top, repo, current, *, policies, takeover=False, excluded=(), term=None, clock=time.time):
    """A fresh process on existing state. Creates no table, no journal and no generation of its own choosing."""
    top = _place(top)
    if not top.is_dir():
        raise Refused("missing-custody")
    _private(top)
    db = _connect(top / "custody.sqlite")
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
        except events.Invalid:
            raise Refused("wrong-journal") from None
        if prefix.seq < row["seq"]:
            raise Refused("journal-behind")
        _history(db, policies, current)
        # One writer at a time takes the next generation. The loser sees the winner's lease.
        db.execute("BEGIN IMMEDIATE")
        generation, until = db.execute("SELECT generation, until FROM owner").fetchone()
        live = _lease(top, generation)
        # A dead holder's lock is free. A stuck one is passed when its lease has run out, or on purpose.
        if live is None and not takeover and not (until is not None and clock() >= until):
            raise Held("a live owner holds this session")
        lease = _lease(top, generation + 1)
        db.execute("UPDATE owner SET generation=?, until=?",
                   (generation + 1, None if term is None else clock() + term))
        db.commit()
        if live:
            live.close()
    except BaseException:
        db.rollback()
        db.close()
        raise
    return Owner(top, journal, itl, current, db, generation + 1, lease, policies, excluded=excluded, term=term,
                 clock=clock)


def restore(chain, top, repo, current, *, policies, excluded=(), term=None, clock=time.time):
    """Into an empty place, with nothing of a former process. The result is paused and has a new generation."""
    top = _place(top)
    name, last, places = _chain(chain)
    if last["boundary"]["repo"] != repo:
        raise Refused("wrong-owner")
    top.mkdir(mode=0o700, exist_ok=True)
    if any((top / part).exists() for part in (*MADE, "restoring")):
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
    bundle = staging / "git.bundle"
    if bundle.is_file() and not (top / "checkout").exists():
        (top / "checkout").mkdir(mode=0o700)
        env = session_journal._environment(top)
        for command in (["git", "init", "-q", "--template="], ["git", "fetch", "-q", str(bundle), "+refs/*:refs/*"]):
            subprocess.run(command, cwd=top / "checkout", env=env, stdin=subprocess.DEVNULL, capture_output=True,
                           check=True, timeout=30)
    shutil.rmtree(staging)
    owner = reopen(top, repo, current, **options)
    if not extends(last["boundary"]["journal"], owner.journal.read()):
        owner.close()
        raise Refused("journal-behind")
    return owner
