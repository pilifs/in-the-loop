"""Machine-local binding and reversible allocation journal for proof storage."""
from __future__ import annotations

import collections
import contextlib
import contextvars
import fcntl
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import sqlite3
import stat
import time
from urllib.parse import urlsplit

import immutable

AREAS = ("projects", "inputs", "work", "scratch", "staging", "recycle")
# A dot cannot start an allocation owner. This one private store moves with work.
EXPORT_BUNDLES = Path("work/.repository-bundles/v1")
GRACE = 14 * 86400  # the v1 default, also used by historical rehearsal jobs
HERE = Path(__file__).resolve().parent
CHECKOUT = HERE.parents[(HERE.parent / "__init__.py").is_file()]    # this file is in jobs/ or in the package build/jobs/


def grace_period():
    """Read when it is needed, so a runner of the code before a move reads it after the move too. It stays in jobs/."""
    return json.loads((CHECKOUT / "jobs/storage-policy.json").read_bytes())["graceDays"] * 86400


NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,199}\Z")
HEX = re.compile(r"[a-f0-9]{64}\Z")


class Held(ValueError):
    pass


def name(value):
    if not isinstance(value, str) or not NAME.fullmatch(value):
        raise Held("invalid storage name")
    return value


def project_id(url):
    value = urlsplit(url if "://" in url else "https://" + url)
    parts = value.path.strip("/").removesuffix(".git").split("/")
    if (value.scheme != "https" or value.username or value.password or value.port or value.query
            or value.fragment or len(parts) != 2):
        raise Held("a project needs an HTTPS forge, owner and repository")
    return "/".join(name(p.lower()) for p in (value.hostname or "", *parts))


def identity(path):
    st = path.lstat()
    if not stat.S_ISDIR(st.st_mode):
        raise Held("expected a directory")
    return [st.st_dev, st.st_ino]


@contextlib.contextmanager
def directory_lock(path, how=fcntl.LOCK_EX):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, how | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


def sync_dir(folder):
    fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def digest_file(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def mounts():
    def decode(path):
        return re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), path)
    return {Path(decode(line.split()[4])) for line in Path("/proc/self/mountinfo").read_text().splitlines()}


def check_folder(path):
    if not path.is_absolute() or path.resolve() != path:
        raise Held("storage path contains a link or is relative")
    if path == Path("/") or any(path.is_relative_to(x) for x in (Path("/tmp"), Path.home() / ".config")):
        raise Held("storage needs a dedicated disk directory")
    if any((p / ".git/HEAD").is_file() or (p / ".git").is_file() or (p / ".jj/working_copy").exists()
           for p in (path, *path.parents)):
        raise Held("storage is inside a checkout")


def members(folder, *, contents=False):
    """One filesystem, no traversal through links. Refuse a mount even if it shares st_dev."""
    mountpoints = mounts()
    if folder in mountpoints or folder.is_symlink():
        raise Held("allocation is a link or mount")
    device = folder.lstat().st_dev
    def walk(root):
        for path in sorted(root.iterdir()):
            rel = str(path.relative_to(folder))
            st = path.lstat()
            if st.st_dev != device or path in mountpoints:
                raise Held("nested mount")
            row = {"path": rel, "mode": stat.S_IMODE(st.st_mode)}
            if stat.S_ISREG(st.st_mode):
                row.update(type="file", bytes=st.st_size)
                if contents:
                    row["sha256"] = digest_file(path)
            elif stat.S_ISDIR(st.st_mode):
                row["type"] = "dir"
            elif stat.S_ISLNK(st.st_mode):
                target = os.readlink(path)
                if os.path.isabs(target) or not path.resolve().is_relative_to(folder):
                    raise Held("link leaves the allocation")
                row.update(type="link", target=target)
            else:
                raise Held("special file in allocation")
            yield st, row
            if row["type"] == "dir":
                yield from walk(path)
    yield from walk(folder)


def freeze(folder):
    """Normalize an input generation without changing an inode owned by another allocation."""
    for _, row in members(folder):
        path = folder / row["path"]
        if row["type"] == "dir":
            path.chmod(0o755)
        elif row["type"] == "file":
            mode = 0o555 if row["mode"] & 0o111 else 0o444
            if row["mode"] != mode:
                if path.stat().st_nlink > 1:
                    tmp = path.with_name(".private-" + secrets.token_hex(8))
                    shutil.copyfile(path, tmp)
                    os.replace(tmp, path)
                path.chmod(mode)


def measure(folder, *, contents=False):
    counts = collections.Counter()
    inodes = {}
    manifest = []
    for st, row in itertools.chain([(folder.lstat(), None)], members(folder, contents=contents)):
        inode = (st.st_dev, st.st_ino)
        counts[inode] += 1
        inodes[inode] = (st.st_blocks * 512, st.st_nlink if stat.S_ISREG(st.st_mode) else 1)
        if row is not None and contents:
            manifest.append(row)
    result = {"allocatedBytes": sum(n for n, _ in inodes.values()), "inodes": len(inodes),
              "exclusiveBytes": sum(n for k, (n, links) in inodes.items() if counts[k] >= links)}
    if contents:
        result["digest"] = immutable.digest(immutable.encoded(manifest))
        result["bytes"] = sum(r.get("bytes", 0) for r in manifest)
        result["files"] = sum(r["type"] == "file" for r in manifest)
    return result


DDL = """
CREATE TABLE allocations (
 id TEXT PRIMARY KEY, generation TEXT NOT NULL UNIQUE, kind TEXT NOT NULL, owner TEXT NOT NULL,
 purpose TEXT NOT NULL, related TEXT, access TEXT NOT NULL, rel TEXT NOT NULL, dev INTEGER, ino INTEGER,
 state TEXT NOT NULL, disposition TEXT, digest TEXT, deadline REAL, archive TEXT, reserved INTEGER NOT NULL,
 reserved_inodes INTEGER NOT NULL, freed INTEGER DEFAULT 0);
CREATE TABLE leases (token TEXT PRIMARY KEY, allocation TEXT NOT NULL, generation TEXT NOT NULL,
 holder TEXT NOT NULL, attempt TEXT);
CREATE TABLE events (seq INTEGER PRIMARY KEY, at REAL, action TEXT, subject TEXT, detail TEXT);
CREATE TABLE aliases (alias TEXT PRIMARY KEY, project TEXT NOT NULL);
CREATE TABLE refs (allocation TEXT, project TEXT, pr TEXT, job TEXT, assessment TEXT, task TEXT,
 parent TEXT, landed TEXT, UNIQUE(allocation, project, pr, job, assessment, task, parent, landed));
CREATE TABLE blobs (access TEXT, digest TEXT, mode INTEGER, allocation TEXT, member TEXT);
CREATE INDEX by_digest ON blobs(access,digest,mode);
CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


LOOKED = contextvars.ContextVar("storage-looked", default=None)


@contextlib.contextmanager
def one_look():
    """Within it the volume is checked once, and that answer holds. For a view, which asks about every receipt and
    changes nothing: each check starts a process, and a view with 165 open jobs made 606 of them. Whoever starts a job
    or writes checks every time."""
    token = LOOKED.set({})
    try:
        yield
    finally:
        LOOKED.reset(token)


class Router:
    def __init__(self, root, journal, *, mount=None, filesystem_uuid=None):
        self.root = Path(root).expanduser().absolute()
        self.control = Path(journal).expanduser().absolute()
        self.binding = self.control / "binding.json"
        self.dbfile = self.control / "inventory.sqlite"
        self.mount, self.filesystem_uuid = mount, filesystem_uuid

    @classmethod
    def from_runner(cls, runner):
        return cls(runner["data_root"], runner["storage_journal"], mount=runner.get("storage_mount"),
                   filesystem_uuid=runner.get("storage_uuid")) if runner.get("data_root") else None

    def check_mount(self):
        if self.mount or self.filesystem_uuid:
            import storage_copy
            storage_copy.require_mount(self.root, self.mount, self.filesystem_uuid)

    @contextlib.contextmanager
    def lock(self, initialize=False):
        if initialize:
            self.check_mount()
            check_folder(self.root)
            check_folder(self.control)
            if self.root.is_relative_to(self.control) or self.control.is_relative_to(self.root):
                raise Held("journal and volume require separate directories")
            self.control.mkdir(mode=0o700, parents=True, exist_ok=True)
        # A lost journal never creates its replacement at admission.
        with (self.control / "writer.lock").open("a" if initialize else "r") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            # Even a write nested in a view must check the current binding under the lock.
            token = LOOKED.set(None)
            try:
                yield
            finally:
                LOOKED.reset(token)

    def initialize(self):
        with self.lock(True):
            if self.binding.exists():
                self.verify()
                return
            if self.dbfile.exists():
                raise Held("journal already exists without its binding")
            self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
            if any(self.root.iterdir()):
                raise Held("initial binding needs an empty root")
            nonce = secrets.token_hex(16)
            immutable.publish(self.root / ".volume", nonce.encode())
            for area in AREAS:
                (self.root / area).mkdir(mode=0o700)
            with contextlib.closing(sqlite3.connect(self.dbfile)) as db:
                db.executescript(DDL)
                db.execute("INSERT INTO settings VALUES ('volume',?)", (nonce,))
                db.execute("INSERT INTO settings VALUES ('bound-root',?)", (json.dumps(identity(self.root)),))
                self.event(db, "bind", nonce)
                db.commit()
                self.backup(db)
            immutable.publish(self.binding, immutable.encoded({"volume": nonce, "identity": identity(self.root),
                              "areas": {a: identity(self.root / a) for a in AREAS}}))
            sync_dir(self.root)

    def verify(self, journal=True):
        looked = LOOKED.get()
        if looked is None:
            return self._verify(journal)
        key = (self.root, self.control, self.mount, self.filesystem_uuid, journal)
        if key not in looked:
            try:
                looked[key] = self._verify(journal), None
            except (OSError, Held) as why:
                looked[key] = None, why
        volume, why = looked[key]
        if why:
            # Each raise would otherwise retain the previous caller's frames.
            raise why.with_traceback(None)
        return volume

    def _verify(self, journal):
        self.check_mount()
        try:
            check_folder(self.control)
            binding = json.loads(self.binding.read_bytes())
            check_folder(self.root)
            if (identity(self.root) != binding["identity"] or (self.root / ".volume").is_symlink()
                    or (self.root / ".volume").read_text() != binding["volume"]):
                raise Held("configured storage volume was substituted")
            boundaries = mounts()
            for area in AREAS:
                part = self.root / area
                if identity(part) != binding["areas"][area] or part in boundaries:
                    raise Held("configured storage area was substituted")
            if journal and (not self.dbfile.is_file() or self.dbfile.is_symlink()):
                raise Held("storage journal unavailable; reconcile before use")
            if journal:
                with contextlib.closing(sqlite3.connect(self.dbfile.as_uri() + "?mode=ro", uri=True)) as db:
                    generation = db.execute("SELECT value FROM settings WHERE key='volume'").fetchone()
                    binding_id = db.execute("SELECT value FROM settings WHERE key='bound-root'").fetchone()
                    if generation != (binding["volume"],) or binding_id and json.loads(binding_id[0]) != binding["identity"]:
                        raise Held("journal and configured volume binding disagree")
        except (OSError, KeyError, sqlite3.Error, json.JSONDecodeError) as exc:
            raise Held("configured storage volume or journal is unavailable") from exc
        return binding["volume"]

    def wait_reason(self):
        try:
            self.verify()
        except (OSError, Held) as exc:
            return "proof storage: " + str(exc)
        return None

    @contextlib.contextmanager
    def reader(self):
        self.verify()
        with contextlib.closing(sqlite3.connect(self.dbfile.as_uri() + "?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            yield db

    @contextlib.contextmanager
    def writer(self, *, recover=True):
        with self.lock():
            volume = self.verify()
            with contextlib.closing(sqlite3.connect(self.dbfile.as_uri() + "?mode=rw", uri=True)) as db:
                db.row_factory = sqlite3.Row
                if db.execute("SELECT value FROM settings WHERE key='volume'").fetchone()[0] != volume:
                    raise Held("journal belongs to a different volume")
                if recover:
                    self.recover(db)
                with db:
                    yield db
                if db.total_changes or not (self.root / ".journal-copy").is_file():
                    self.backup(db)

    def bind_copy(self, previous, *, copy=False):
        """Verify a drained same-layout copy before updating its machine-only inode bindings."""
        import storage_copy
        old = Router(previous, self.control)
        self.check_mount()
        check_folder(self.root)
        with self.lock():
            binding = json.loads(self.binding.read_bytes())
            if self.root.exists() and identity(self.root) == binding["identity"]:
                self.verify()
                return
            old.verify(journal=False)
            if old.root == self.root or self.root.is_relative_to(old.root) or old.root.is_relative_to(self.root):
                raise Held("a verified copy must be independent of its source")
            with old.idle(old.root), storage_copy.stopped_writers(old), contextlib.closing(sqlite3.connect(self.dbfile.as_uri() + "?mode=rw", uri=True)) as db:
                db.row_factory = sqlite3.Row
                if db.execute("SELECT 1 FROM leases LIMIT 1").fetchone() or db.execute(
                        "SELECT 1 FROM allocations WHERE state NOT IN ('live','quarantined','purged')").fetchone():
                    raise Held("volume has holders or an unfinished transition")
                # Before hours of hashing and copying. A trim finished after its files were copied would leave the copy different.
                storage_copy.allocations(db, storage_copy.bound(db, old, self, binding))
                expected = storage_copy.inventory(old.root)
                if copy:
                    storage_copy.transfer(old.root, self.root, binding["volume"])
                if (self.root / ".volume").is_symlink() or (self.root / ".volume").read_text() != binding["volume"]:
                    raise Held("copy lacks the original volume identity")
                if (storage_copy.permissions(old.root) != storage_copy.permissions(self.root) or
                        storage_copy.permissions(old.root / ".volume") != storage_copy.permissions(self.root / ".volume")):
                    raise Held("copy permissions differ at the root or marker")
                actual = storage_copy.inventory(self.root)
                for area in AREAS:
                    if actual[area] != expected[area]:
                        raise Held(f"copied {area} differs from the bound volume")
                destination = {**binding, "identity": identity(self.root),
                               "areas": {area: identity(self.root / area) for area in AREAS}}
                exports = storage_copy.rebind_allocations(db, old, self, binding, destination, actual)
                db.commit()
                self.backup(db)
                next_binding = self.binding.with_name("copy-" + secrets.token_hex(8))
                immutable.publish(next_binding, immutable.encoded(destination))
                os.replace(next_binding, self.binding)
                sync_dir(self.control)
                return {"volume": binding["volume"], "previous": binding["identity"], "bound": destination["identity"],
                        "areas": actual, "trimmedExports": exports}

    def backup(self, db):
        # A second failure domain for the inventory file. This contains machine-private names and leases.
        target = self.root / ".journal-copy"
        stage = target.with_suffix(".partial-" + secrets.token_hex(5))
        try:
            with contextlib.closing(sqlite3.connect(stage)) as other:
                db.backup(other)
            os.chmod(stage, 0o600)
            os.replace(stage, target)
            sync_dir(self.root)
        finally:
            stage.unlink(missing_ok=True)

    def unknown(self, db):
        expected = set()
        for row in db.execute("SELECT * FROM allocations WHERE state!='purged'"):
            expected.add(self.bin(row) if row["state"] == "quarantined" else self.live(row))
        unknown = [str(p.relative_to(self.root)) for area in ("work", "scratch", "inputs", "staging")
                   for p in (self.root / area).glob("*/*") if p not in expected
                   and not (p == self.root / EXPORT_BUNDLES and p.resolve() == p and p.is_dir())
                   and not (area == "inputs" and p.name == "readiness")]
        unknown += [str(p.relative_to(self.root)) for p in (self.root / "recycle").iterdir() if p not in expected]
        return sorted(unknown)

    def reconcile(self, attempts):
        """Recover a lost sqlite inventory conservatively. Never infer that a missing lease ended."""
        with self.lock():
            volume = self.verify(journal=False)
            if self.dbfile.exists():
                self.verify()
                with contextlib.closing(sqlite3.connect(self.dbfile)) as db:
                    db.row_factory = sqlite3.Row
                    unknown = self.unknown(db)
                    if unknown:
                        db.execute("INSERT OR REPLACE INTO settings VALUES('unreconciled',?)", (json.dumps(unknown),))
                    else:
                        db.execute("DELETE FROM settings WHERE key='unreconciled'")
                    self.event(db, "inventory rescan", volume, str(len(unknown)))
                    db.commit()
                    self.backup(db)
                return {"unknown": unknown}
            backup = self.root / ".journal-copy"
            if not backup.is_file() or backup.is_symlink():
                raise Held("no verified inventory copy; allocations held")
            with contextlib.closing(sqlite3.connect(backup.as_uri() + "?mode=ro", uri=True)) as original:
                if original.execute("PRAGMA integrity_check").fetchone()[0] != "ok" or original.execute(
                        "SELECT value FROM settings WHERE key='volume'").fetchone() != (volume,):
                    raise Held("inventory copy belongs to another volume or failed integrity check")
                stage = self.control / ("reconcile-" + secrets.token_hex(6))
                with contextlib.closing(sqlite3.connect(stage)) as db:
                    original.backup(db)
                    db.row_factory = sqlite3.Row
                    for row in db.execute("SELECT * FROM allocations WHERE state!='purged'"):
                        if row["state"] in ("live", "quarantined"):
                            live, held = self.live(row), self.bin(row)
                            if not live.exists() and held.is_dir() and row["state"] == "live":
                                self.check_inode(row, held)
                                db.execute("UPDATE allocations SET state='quarantined',deadline=?,digest=? WHERE id=?",
                                           (time.time() + grace_period(), measure(held, contents=True)["digest"], row["id"]))
                            else:
                                self.check_inode(row, live if row["state"] == "live" else held)
                        # A crash could have preceded the final inventory copy. Old decisions never
                        # become permission to release after that uncertainty.
                    db.execute("UPDATE allocations SET disposition=NULL WHERE state!='purged'")
                    for lease in db.execute("SELECT token FROM leases").fetchall():
                        db.execute("UPDATE leases SET token=? WHERE token=?", (secrets.token_hex(24), lease["token"]))
                    for attempt in attempts:
                        if attempt.state() == "running" and (info := attempt.record.get("storage")):
                            active = self.get(db, info["id"], info["access"])
                            self.check_inode(active, self.live(active))
                            keys = {info["id"], *(need.get("readiness") for need in (attempt.record.get("spec") or {}).get("needs", []))}
                            for key in keys:
                                held = db.execute("SELECT generation FROM allocations WHERE id=? AND access=? AND state='live'",
                                                  (key, info["access"])).fetchone()
                                if held and not db.execute("SELECT 1 FROM leases WHERE allocation=? AND attempt=?", (key, attempt.id)).fetchone():
                                    db.execute("INSERT INTO leases VALUES(?,?,?,?,?)", (secrets.token_hex(24), key, held[0], attempt.job, attempt.id))
                    unknown = self.unknown(db)
                    if unknown:
                        db.execute("INSERT OR REPLACE INTO settings VALUES('unreconciled',?)", (json.dumps(sorted(unknown)),))
                    self.event(db, "reconcile", volume, f"{len(unknown)} unknown allocations; renewed owner review required")
                    db.commit()
                os.rename(stage, self.dbfile)
                sync_dir(self.control)

    @staticmethod
    def event(db, action, subject, detail=""):
        db.execute("INSERT INTO events(at,action,subject,detail) VALUES(?,?,?,?)", (time.time(), action, subject, detail))

    def confined(self, relative):
        path = self.root / relative
        if not path.is_relative_to(self.root) or path.resolve() != path:
            raise Held("allocation path no longer belongs to this volume")
        boundaries = mounts()
        if any(p in boundaries for p in path.parents if p.is_relative_to(self.root) and p != self.root):
            raise Held("allocation path crosses a mount")
        return path

    def live(self, row):
        return self.confined(row["rel"])

    def bin(self, row):
        return self.confined("recycle/" + name(row["generation"]))

    def declared_read(self, named, access, *, digest=None):
        """A declared source must not re-expose an enclosing volume, journal, or another case's data."""
        path = host_path(named).resolve()
        private = (self.control, Path.home() / ".config", Path.home() / ".local/state/llm-traces",
                   Path.home() / ".local/share/in-the-loop/originals")
        if self.root.is_relative_to(path) or any(path.is_relative_to(area) or area.is_relative_to(path) for area in private):
            raise Held("declared read would expose private machine state")
        if path.is_relative_to(self.root):
            parts = path.relative_to(self.root).parts
            mirror = len(parts) >= 5 and parts[0] == "projects" and parts[4] == "mirror.git"
            same_class = len(parts) >= 3 and parts[0] == "inputs" and parts[1] == access
            public_input = len(parts) >= 3 and parts[0] == "inputs" and parts[1] == "ordinary" and bool(digest)
            if not (mirror or same_class or public_input):
                raise Held("declared input belongs to another allocation or access scope")
        return path

    def check_inode(self, row, path):
        if identity(path) != [row["dev"], row["ino"]] or path in mounts():
            raise Held("allocation generation changed on disk")

    @staticmethod
    def get(db, allocation, access="ordinary"):
        row = db.execute("SELECT * FROM allocations WHERE id=? AND access=?", (allocation, access)).fetchone()
        if not row:
            raise Held("no accessible allocation")
        return row

    def recover(self, db):
        for row in db.execute("SELECT * FROM allocations WHERE state IN ('publishing','releasing','restoring','purging')").fetchall():
            src, dst = self.live(row), self.bin(row)
            state = row["state"]
            if state == "publishing":
                saved = db.execute("SELECT value FROM settings WHERE key=?", ("stage/" + row["id"],)).fetchone()
                if not saved:
                    raise Held("publication intent lacks staging")
                src, dst = self.confined(saved[0]), self.live(row)
            if state == "purging":
                # Purge may have unlinked only part of this generation. Its preconditions held when
                # it became inaccessible. Recheck custody via the caller on the next purge.
                continue
            if state == "restoring":
                src, dst = dst, src
            if src.exists():
                self.check_inode(row, src)
                if dst.exists():
                    raise Held("transition destination occupied; both generations held")
                os.rename(src, dst)
            self.check_inode(row, dst)
            sync_dir(src.parent)
            sync_dir(dst.parent)
            if state == "publishing":
                db.execute("DELETE FROM settings WHERE key=?", ("stage/" + row["id"],))
            self.event(db, state, row["id"])
            db.execute("UPDATE allocations SET state=? WHERE id=?", ("quarantined" if state == "releasing" else "live", row["id"]))
            db.commit()

    def allocate(self, kind, owner, purpose, related=None, *, allocation=None, reserved=0, inodes=0, access="ordinary"):
        if kind not in ("work", "scratch", "inputs", "staging") or not purpose.strip():
            raise Held("unknown allocation kind or empty purpose")
        owner, access = name(owner), name(access)
        with self.writer() as db:
            key = name(allocation or secrets.token_hex(16))
            generation = secrets.token_hex(16)
            relative = f"{kind}/{owner}/{key}"
            path = self.confined(relative)
            if db.execute("SELECT 1 FROM allocations WHERE id=?", (key,)).fetchone() or path.exists():
                raise Held("allocation already exists")
            path.mkdir(parents=True, mode=0o700)
            dev, ino = identity(path)
            db.execute("INSERT INTO allocations(id,generation,kind,owner,purpose,related,access,rel,dev,ino,state,reserved,reserved_inodes)"
                       " VALUES(?,?,?,?,?,?,?,?,?,?,'live',?,?)",
                       (key, generation, kind, owner, purpose, related, access, relative, dev, ino, reserved, inodes))
            self.event(db, "allocate", key, generation)
            sync_dir(path.parent)
            return {"id": key, "generation": generation, "path": str(path)}

    @contextlib.contextmanager
    def staging(self, owner, purpose, access="ordinary"):
        allocated = self.allocate("staging", owner, purpose, access=access)
        token = self.lease(allocated["id"], owner, os.environ.get("VERIFY_ATTEMPT_ID"), access)
        try:
            yield Path(allocated["path"])
        except BaseException:
            self.finish(token)
            raise
        else:
            self.finish(token, "published or verified handoff")
            path = Path(allocated["path"])
            with self.writer() as db:
                row = self.get(db, allocated["id"], access)
                self.check_inode(row, path)
                if not any(path.iterdir()) and not self.holds(db, row, None):
                    path.rmdir()
                    sync_dir(path.parent)
                    db.execute("UPDATE allocations SET state='purged' WHERE id=?", (row["id"],))
                    self.event(db, "retired empty stage", row["id"])

    @staticmethod
    @contextlib.contextmanager
    def idle(path):
        try:
            with directory_lock(path):
                yield
        except BlockingIOError as exc:
            raise Held("repository trim or restore in progress") from exc

    @contextlib.contextmanager
    def edit_export(self, attempt, generation, review=None):
        """Fence the allocation and its inventory, including against a volume switch.

        Acquire under the same journal lock as lease and release. The locks on the
        directories survive the short transaction and die with this process.
        """
        with contextlib.ExitStack() as locks:
            with self.lock(), self.reader() as db:
                if db.execute("SELECT 1 FROM settings WHERE key='unreconciled'").fetchone():
                    raise Held("storage inventory needs reconciliation")
                locks.enter_context(directory_lock(self.root, fcntl.LOCK_SH))
                row = db.execute("SELECT * FROM allocations WHERE id=? AND access='ordinary'", (attempt,)).fetchone()
                if not row or row["kind"] != "work" or row["generation"] != generation:
                    raise Held("work allocation changed")
                item = db.execute("SELECT value FROM settings WHERE key=?", ("review/" + attempt,)).fetchone()
                if review and (not item or item[0] != review):
                    raise Held("review allocation changed")
                rows = [row]
                if item:
                    scratch = self.get(db, item[0])
                    if scratch["kind"] != "scratch" or scratch["owner"] != row["owner"]:
                        raise Held("scratch allocation changed")
                    if review or scratch["state"] == "live":
                        rows.append(scratch)
                for entry in rows:
                    if entry["state"] != "live" or db.execute("SELECT 1 FROM leases WHERE allocation=?", (entry["id"],)).fetchone():
                        raise Held("allocation unavailable or in use")
                    path = self.live(entry)
                    self.check_inode(entry, path)
                    locks.enter_context(self.idle(path))
            yield self.live(row)

    def check_idle(self, row):
        # The caller holds the journal writer lock through its lease or move.
        if row["kind"] in ("work", "scratch"):
            with self.idle(self.live(row)):
                pass

    def lease(self, allocation, holder, attempt=None, access="ordinary"):
        with self.writer() as db:
            row = self.get(db, allocation, access)
            if row["state"] != "live":
                raise Held("generation is unavailable")
            self.check_inode(row, self.live(row))
            self.check_idle(row)
            if row["archive"]:
                checked_archive(allocation, row["archive"])
            token = secrets.token_hex(24)
            db.execute("INSERT INTO leases VALUES(?,?,?,?,?)", (token, allocation, row["generation"], holder, attempt))
            self.event(db, "lease", allocation, holder)
            return token

    def finish(self, token, disposition=None):
        with self.writer() as db:
            lease = db.execute("SELECT * FROM leases WHERE token=?", (token,)).fetchone()
            if not lease:
                raise Held("stale lease")
            if disposition:
                db.execute("UPDATE allocations SET disposition=? WHERE id=? AND generation=?", (disposition, lease["allocation"], lease["generation"]))
            db.execute("DELETE FROM leases WHERE token=?", (token,))
            self.event(db, "finish", lease["allocation"], disposition or lease["holder"])

    def reconcile_leases(self, lookup):
        with self.writer() as db:
            for lease in db.execute("SELECT * FROM leases WHERE attempt IS NOT NULL").fetchall():
                attempt = lookup(lease["attempt"])
                if attempt and attempt.id == lease["attempt"] and attempt.state() in ("interrupted", "finished"):
                    db.execute("DELETE FROM leases WHERE token=?", (lease["token"],))
                    self.event(db, "recover lease", lease["allocation"], attempt.id)

    def holds(self, db, row, eligible):
        return self.journal_holds(db, row) + self.owner_holds(row, eligible)

    def journal_holds(self, db, row):
        holds = [str(r[0]) for r in db.execute("SELECT holder FROM leases WHERE allocation=?", (row["id"],))]
        if db.execute("SELECT 1 FROM settings WHERE key='unreconciled'").fetchone():
            holds.append("unregistered allocations from journal recovery")
        if not row["disposition"]:
            holds.append("producer review")
        review = db.execute("SELECT value FROM settings WHERE key=?", ("review/" + row["id"],)).fetchone()
        if review:
            group = self.get(db, review[0], row["access"])
            if not group["disposition"]:
                holds.append("scratch review " + group["id"])
        if row["kind"] == "inputs" and not row["archive"]:
            holds.append("unverified archive custody")
        return holds

    @staticmethod
    def owner_holds(row, eligible):
        if row["kind"] in ("work", "inputs"):
            try:
                reason = eligible(row) if eligible else "owner eligibility unverified"
            except (Held, OSError) as exc:
                reason = str(exc)
            if reason:
                return [reason]
        return []

    def _allocation(self, db, allocation, access, seen):
        """Keep the allocation even when its state alone rules out the request."""
        row = self.get(db, allocation, access)
        if seen is not None:
            seen["allocation"] = dict(row)
        return row

    def looked(self, db, row, eligible, seen):
        holds = self.holds(db, row, eligible)
        if seen is not None:
            seen["holds"] = holds
        return holds

    def plan(self, eligible=None, now=None, access="ordinary"):
        """Snapshot journal facts, then inspect the files without delaying allocations.

        Release and purge check the live generation and all holds again under the writer lock.
        """
        now = time.time() if now is None else now
        with self.lock(), self.reader() as db:
            rows = [(row, self.journal_holds(db, row)) for row in
                    db.execute("SELECT * FROM allocations WHERE access=? ORDER BY id", (access,))]
        result = []
        for row, holds in rows:
            holds.extend(self.owner_holds(row, eligible))
            size = {}
            if row["state"] != "purged":
                try:
                    loc = self.live(row) if row["state"] == "live" else self.bin(row)
                    self.check_inode(row, loc)
                    size = measure(loc)
                except (OSError, Held) as exc:
                    holds.append(str(exc))
            result.append({"id": row["id"], "generation": row["generation"], "owner": row["owner"], "purpose": row["purpose"],
                           "state": row["state"], "references": holds, "reason": row["disposition"], **size,
                           "earliestPurge": row["deadline"] or now + grace_period(), "freedBytes": row["freed"]})
        with self.writer(recover=False) as db:
            self.event(db, "plan", access, str(len(result)))
        return result

    def release(self, allocation, generation, eligible=None, now=None, access="ordinary", seen=None):
        """Set a copy aside for the grace period. SEEN takes what this looked at, also when it says no."""
        with self.writer() as db:
            row = self._allocation(db, allocation, access, seen)
            if row["state"] != "live" or row["generation"] != generation or self.looked(db, row, eligible, seen):
                raise Held("generation changed or a reference holds it")
            path = self.live(row)
            self.check_inode(row, path)
            self.check_idle(row)
            digest = measure(path, contents=True)["digest"]
            if row["kind"] == "inputs" and digest != row["digest"]:
                raise Held("live input differs from the generation in archive custody")
            deadline = (time.time() if now is None else now) + grace_period()
            self.event(db, "release bytes", allocation, str(measure(path)["exclusiveBytes"]))
            self.event(db, "release intent", allocation)
            db.execute("UPDATE allocations SET state='releasing',digest=?,deadline=? WHERE id=?", (digest, deadline, allocation))
            db.commit()
            self.recover(db)

    def _undo(self, db, row):
        if row["state"] != "quarantined":
            raise Held("allocation is not quarantined")
        path = self.bin(row)
        self.check_inode(row, path)
        if self.live(row).exists() or measure(path, contents=True)["digest"] != row["digest"]:
            raise Held("restore collision or changed contents; both locations preserved")
        self.event(db, "undo intent", row["id"])
        db.execute("UPDATE allocations SET state='restoring',deadline=NULL WHERE id=?", (row["id"],))
        db.commit()
        self.recover(db)

    def undo(self, allocation, access="ordinary"):
        with self.writer() as db:
            self._undo(db, self.get(db, allocation, access))

    def recall(self, key, expected, access):
        """Reuse a verified live copy, or recall it during grace. A purged generation needs a fresh restore."""
        with self.writer() as db:
            row = db.execute("SELECT * FROM allocations WHERE id=? AND access=?", (key, access)).fetchone()
            if row is None:
                return None
            if row["kind"] != "inputs" or row["digest"] != expected:
                raise Held("input key differs from the published archive reference")
            if row["state"] == "purged":
                return None
            if row["state"] == "quarantined":
                self._undo(db, row)
            elif row["state"] != "live":
                raise Held("input generation has an unfinished transition")
            path = self.live(row)
            self.check_inode(row, path)
            if measure(path, contents=True)["digest"] != expected:
                raise Held("local input generation differs from its archive reference")
            return path

    def purge(self, allocation, *, enabled=False, eligible=None, now=None, access="ordinary", seen=None):
        with self.writer() as db:
            row = self._allocation(db, allocation, access, seen)
            if (not enabled or row["state"] not in ("quarantined", "purging")
                    or (time.time() if now is None else now) < row["deadline"] or self.looked(db, row, eligible, seen)):
                raise Held("purge is disabled, within grace or held")
            path = self.bin(row)
            before = os.statvfs(self.root)
            if path.exists():
                self.check_inode(row, path)
                measured = measure(path, contents=row["state"] != "purging")
                if row["state"] != "purging" and measured["digest"] != row["digest"]:
                    raise Held("quarantined contents changed")
                manifest = self.control / "purge" / (name(row["generation"]) + ".json")
                remaining = [member for _, member in members(path, contents=True)]
                if row["state"] == "purging":
                    original = json.loads(manifest.read_bytes())
                    if immutable.digest(immutable.encoded(original)) != row["digest"]:
                        raise Held("purge inventory differs from the quarantined generation")
                    expected = {member["path"]: member for member in original}
                    if any(expected.get(member["path"]) != member for member in remaining):
                        raise Held("changed material in an interrupted purge")
                else:
                    if immutable.digest(immutable.encoded(remaining)) != row["digest"]:
                        raise Held("quarantined contents changed during purge verification")
                    immutable.publish(manifest, immutable.encoded(remaining))
                self.event(db, "purge intent", allocation)
                db.execute("UPDATE allocations SET state='purging' WHERE id=?", (allocation,))
                db.commit()
                shutil.rmtree(path)
                sync_dir(path.parent)
            else:
                if row["state"] != "purging":
                    raise Held("quarantined generation is missing")
                measured = {"exclusiveBytes": 0}
            db.execute("UPDATE allocations SET state='purged',freed=freed+? WHERE id=?", (measured["exclusiveBytes"], allocation))
            after = os.statvfs(self.root)
            self.event(db, "purge measured", allocation, str((after.f_bavail - before.f_bavail) * after.f_frsize))
            self.event(db, "purge", allocation)
            return measured["exclusiveBytes"]

    def canonical(self, project):
        project = project_id(project)
        if not self.dbfile.exists():
            return project
        with contextlib.closing(sqlite3.connect(self.dbfile.as_uri() + "?mode=ro", uri=True)) as db:
            alias = db.execute("SELECT project FROM aliases WHERE alias=?", (project,)).fetchone()
            return alias[0] if alias else project

    def mirror(self, project):
        self.verify()
        return self.confined("projects/" + self.canonical(project) + "/mirror.git")

    @contextlib.contextmanager
    def input_writer(self, key, action):
        if not HEX.fullmatch(key):
            raise Held("invalid durable input key")
        self._verify(journal=True)  # before creating the seal locks outside the journal lock
        locks = self.control / "seal-locks"
        locks.mkdir(mode=0o700, exist_ok=True)
        with (locks / key).open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            with self.writer() as db:
                self.event(db, action + " started", key)
            try:
                yield
            finally:
                with self.writer() as db:
                    self.event(db, action + " ended", key)

    @contextlib.contextmanager
    def project_writer(self, project, action):
        stable = self.canonical(project)
        self.verify()
        with self.writer() as db:
            mirror = self.confined("projects/" + stable + "/mirror.git")
            mirror.parent.mkdir(parents=True, exist_ok=True)
            self.event(db, action + " requested", stable)
        with (mirror.parent / ".mirror.git.pin.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            token = secrets.token_hex(24)
            with self.writer() as db:
                db.execute("INSERT INTO leases VALUES(?,?,?,?,?)",
                           (token, stable, "mirror", action, os.environ.get("VERIFY_ATTEMPT_ID")))
                self.event(db, action + " started", stable)
            try:
                yield mirror
            finally:
                with self.writer() as db:
                    db.execute("DELETE FROM leases WHERE token=?", (token,))
                    self.event(db, action + " ended", stable)

    def rename_project(self, old, new):
        stable, new = self.canonical(old), project_id(new)
        with self.writer() as db:
            if db.execute("SELECT 1 FROM refs WHERE project=?", (new,)).fetchone() or self.confined("projects/" + new).exists():
                raise Held("new project name belongs to another project")
            was = db.execute("SELECT project FROM aliases WHERE alias=?", (new,)).fetchone()
            if was and was[0] != stable:
                raise Held("project alias already assigned")
            db.execute("INSERT OR IGNORE INTO aliases VALUES(?,?)", (new, stable))
            self.event(db, "project alias", stable, new)

    def reference(self, allocation, *, project="", pr="", job="", assessment="", task="", parent="", landed="", access="ordinary"):
        project = self.canonical(project) if project else ""
        with self.writer() as db:
            self.get(db, allocation, access)
            added = db.execute("INSERT OR IGNORE INTO refs VALUES(?,?,?,?,?,?,?,?)",
                               (allocation, project, str(pr), job, assessment, task, parent, landed))
            if added.rowcount:
                self.event(db, "reference", allocation, job or project)

    def explain(self, *, allocation=None, project=None, pr=None, job=None, access="ordinary"):
        self.verify()
        with contextlib.closing(sqlite3.connect(self.dbfile.as_uri() + "?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            if project:
                project = project_id(project)
                was = db.execute("SELECT project FROM aliases WHERE alias=?", (project,)).fetchone()
                project = was[0] if was else project
            filters, values = ["a.access=?"], [access]
            for field, value in (("a.id", allocation), ("r.project", project), ("r.pr", pr)):
                if value is not None:
                    filters.append(field + "=?")
                    values.append(str(value))
            if job:
                filters.append("(a.owner=? OR r.job=?)")
                values.extend([job, job])
            result = []
            for row in db.execute("SELECT DISTINCT a.* FROM allocations a LEFT JOIN refs r ON r.allocation=a.id WHERE "
                                  + " AND ".join(filters) + " ORDER BY a.id", values):
                path = self.live(row) if row["state"] == "live" else self.bin(row)
                available = False
                if path.exists():
                    self.check_inode(row, path)
                    available = True
                if row["archive"]:
                    checked_archive(row["id"], row["archive"])
                blocker = db.execute("SELECT detail FROM events WHERE subject=? AND action IN ('archive held','metadata archive held') "
                                     "ORDER BY seq DESC LIMIT 1", (row["id"],)).fetchone() if not row["archive"] else None
                result.append({**({"archiveBlocker": blocker[0]} if blocker else {}), "key": row["id"], "generation": row["generation"], "kind": row["kind"], "owner": row["owner"],
                               "access": row["access"], "local": row["state"] if available else "absent",
                               "references": [dict(r) for r in db.execute("SELECT project,pr,job,assessment,task,parent,landed FROM refs WHERE allocation=?", (row["id"],))],
                               "archiveReceipt": row["archive"], "archiveState": "verified" if row["archive"] else
                               "pending" if row["kind"] == "inputs" else "owner review", "next": "undo" if row["state"] == "quarantined" else
                               "lease" if available else "restore" if row["archive"] else "locate producer"})
            return result

    def publish(self, stage, key, owner, *, role, access="ordinary", expected=None):
        """Install a verified directory once. A second producer observes the first whole generation.
        The caller owns its staging directory until this returns. Digest entries point into live
        generations, so the index alone never holds blocks after their last allocation is purged.
        """
        if not HEX.fullmatch(key):
            raise Held("input key must be a SHA-256")
        stage = Path(stage)
        if not stage.is_relative_to(self.root / "staging") or self.confined(str(stage.relative_to(self.root))) != stage:
            raise Held("publication requires a private staging allocation")
        access = name(access)
        with self.writer() as db:
            freeze(stage)
            content = measure(stage, contents=True)
            if expected and content["digest"] != expected:
                raise Held("staged input differs from its manifest")
            prior = db.execute("SELECT * FROM allocations WHERE id=?", (key,)).fetchone()
            if prior and (prior["access"] != access or prior["kind"] != "inputs" or prior["purpose"] != role
                          or prior["digest"] != content["digest"] or prior["state"] not in ("live", "purged")):
                raise Held("input key has another generation or access class")
            if prior and prior["state"] == "live":
                self.check_inode(prior, self.live(prior))
                if measure(self.live(prior), contents=True)["digest"] != prior["digest"]:
                    raise Held("published generation no longer matches its manifest")
                shutil.rmtree(stage)  # the verified peer already owns these exact bytes
                return self.public_ref(prior, content)
            relative = f"inputs/{access}/{key}"
            dest = self.confined(relative)
            dest.parent.mkdir(exist_ok=True)
            if dest.exists():
                raise Held("unregistered destination held for reconciliation")
            entries = []
            within = {}
            for _, member in members(stage, contents=True):
                if member["type"] != "file":
                    continue
                rel, sha, mode = member["path"], member["sha256"], member["mode"]
                path = stage / rel
                if (sha, mode) in within:
                    tmp = path.with_name(".link-" + secrets.token_hex(8))
                    os.link(within[sha, mode], tmp)
                    os.replace(tmp, path)
                    entries.append((access, sha, mode, key, rel))
                    continue
                within[sha, mode] = path
                for old in db.execute("SELECT a.*,b.member FROM blobs b JOIN allocations a ON a.id=b.allocation WHERE "
                                      "b.access=? AND b.digest=? AND b.mode=? AND a.state='live'", (access, sha, mode)):
                    candidate = self.confined(str(Path(old["rel"]) / old["member"]))
                    if candidate.is_file() and stat.S_IMODE(candidate.stat().st_mode) == mode and digest_file(candidate) == sha:
                        tmp = path.with_name(".link-" + secrets.token_hex(8))
                        os.link(candidate, tmp)
                        os.replace(tmp, path)
                        break
                entries.append((access, sha, mode, key, rel))
            generation = secrets.token_hex(16)
            dev, ino = identity(stage)
            if prior:
                db.execute("UPDATE allocations SET generation=?,dev=?,ino=?,state='publishing',deadline=NULL WHERE id=?",
                           (generation, dev, ino, key))
                db.execute("DELETE FROM blobs WHERE allocation=?", (key,))
                self.event(db, "replace purged generation", key, prior["generation"])
            else:
                db.execute("INSERT INTO allocations(id,generation,kind,owner,purpose,access,rel,dev,ino,state,digest,reserved,reserved_inodes)"
                           " VALUES(?,?,'inputs',?,?,?,?,?,?,'publishing',?,0,0)", (key, generation, owner, role, access, relative, dev, ino, content["digest"]))
            db.executemany("INSERT INTO blobs VALUES(?,?,?,?,?)", entries)
            db.execute("INSERT INTO settings VALUES(?,?)", ("stage/" + key, str(stage.relative_to(self.root))))
            self.event(db, "publish intent", key, content["digest"])
            db.commit()
            self.recover(db)
            return self.public_ref(self.get(db, key, access), content)

    @staticmethod
    def public_ref(row, counts):
        return {"schema": "proof-storage-ref/v1", "key": row["id"], "role": row["purpose"], "access": row["access"],
                "manifestDigest": row["digest"], "files": counts["files"], "bytes": counts["bytes"],
                "archiveReceipt": row["archive"]}

    def queued(self, job, access="ordinary"):
        """Pin declared keys and literal local paths through collection, including parked jobs."""
        keys = {entry.get("readiness") for entry in job.get("needs", [])}
        text = json.dumps([job.get("steps"), job.get("environment"), job.get("needs")])
        with self.writer() as db:
            holder = "queued/" + name(job["id"])
            for row in db.execute("SELECT * FROM allocations WHERE access=? AND state='live'", (access,)):
                path = str(self.live(row))
                if row["id"] not in keys and path not in text and path.replace(str(Path.home()), "~", 1) not in text:
                    continue
                self.check_idle(row)
                token = immutable.digest(immutable.encoded([holder, row["generation"]]))
                db.execute("INSERT OR IGNORE INTO leases VALUES(?,?,?,?,NULL)", (token, row["id"], row["generation"], holder))
                self.event(db, "queue reference", row["id"], holder)

    def collected(self, job, attempt):
        with self.writer() as db:
            db.execute("DELETE FROM leases WHERE holder=? AND attempt IS NULL", ("queued/" + name(job),))
            db.execute("DELETE FROM settings WHERE key=?", ("collect/" + attempt,))
            self.event(db, "collection complete", attempt)

    def record_review(self, allocation, disposition, access="ordinary"):
        if not disposition.strip():
            raise Held("review requires a disposition")
        with self.writer() as db:
            self.get(db, allocation, access)
            db.execute("UPDATE allocations SET disposition=? WHERE id=?", (disposition, allocation))
            self.event(db, "review", allocation, disposition)


ORDINARY = "ordinary"      # the view of every job. An older allocation can belong to one case of the assembly line
VIRTUAL = "~/.local/share/in-the-loop/proof-views/projects/"
PRODUCED = "~/.local/share/in-the-loop/proof-views/produced/"


def mirror_name(source):
    if source.get("mirror"):
        return source["mirror"]
    project = project_id(source["url"])
    router = configured()
    if router:
        project = router.canonical(project)
    return VIRTUAL + project + "/mirror.git"


def configured():
    if os.environ.get("ITL_STORAGE_VOLUME") and os.environ.get("ITL_STORAGE_JOURNAL"):
        return Router(os.environ["ITL_STORAGE_VOLUME"], os.environ["ITL_STORAGE_JOURNAL"])
    import pipeline
    return Router.from_runner(pipeline.load_config()["runner"])


def host_path(named):
    if str(named).startswith(VIRTUAL):
        project, suffix = str(named)[len(VIRTUAL):].rsplit("/", 1)
        if suffix != "mirror.git":
            raise Held("unknown project view")
        router = configured()
        if router is None:
            raise Held("a project view needs the configured data volume")
        return router.mirror(project)
    if str(named).startswith(PRODUCED):
        scope, sha = str(named)[len(PRODUCED):].split("/")
        router = configured()
        if not router or not HEX.fullmatch(sha):
            raise Held("unknown produced input")
        router.verify()
        return router.confined(f"inputs/{name(scope)}/readiness/produced/{sha}")
    return Path(named).expanduser()


def mount_views(reads):
    return [("ro", str(host_path(r["path"])), str(Path(r["path"]).expanduser()))
            for r in reads if r["path"].startswith((VIRTUAL, PRODUCED))]


def checked_archive(key, occurrence):
    # Keep withdrawal and classification in the originals service for every local opening as well.
    import replay_storage
    try:
        doc = replay_storage.artifacts.Reader().receipt(occurrence)
    except (replay_storage.artifacts.Unavailable, replay_storage.artifacts.StoreError,
            replay_storage.artifacts.ManifestError) as exc:
        raise Held(f"archive receipt {occurrence} unavailable: {exc}") from exc
    if doc["kind"] != "proof-replay-input" or doc["access"] != "ordinary" or doc["logical"] != "inputs/" + key:
        raise Held("archive custody or access differs")


def published_refs(repo, access):
    if access != "ordinary":
        return []
    root = repo / "verification/storage"
    refs = {}
    for path in sorted({*root.glob("references/*/*.json"), *root.glob("*/*-input.json")}):
        doc = json.loads(path.read_bytes())
        if doc.get("schema") == "proof-storage-ref/v1" and doc.get("access") == access:
            key = doc["key"]
            if not HEX.fullmatch(key):
                raise Held("invalid published input key")
            if key in refs and doc["manifestDigest"] != refs[key]["manifestDigest"]:
                raise Held("published input references disagree")
            if doc.get("operation") and not doc.get("pr"):
                operation = repo / "verification/readiness" / (name(doc["operation"]) + ".json")
                if operation.is_file():
                    desc = json.loads(operation.read_bytes())["describes"]
                    doc = {**doc, "pr": str(desc.get("pullRequest") or "").split("/")[-1]}
            refs[key] = doc
    return list(refs.values())
