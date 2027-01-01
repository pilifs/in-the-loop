"""Small private publication inputs. No subprocess or checkout-wide traversal in the reader."""
from dataclasses import dataclass
from functools import lru_cache
import json
import mmap
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile
import uuid

import held_results
from factory.base import person
from factory.base.refs import BASE, encoded, full_sha, key
from factory.operational import database, pairs_wire as wire
from factory.operational.pairs_board import ALIASES


class Denied(Exception):
    """Do not distinguish disabled, changing or unverifiable access to a reader."""


def require(value):
    if not value:
        raise Denied()


def read(path, limit=8192, *, private=False):
    """Bound the actual read and never wait for a substituted pipe."""
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as file:
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and info.st_size <= limit)
        if private:
            require(info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o600 and info.st_nlink == 1)
        raw = file.read(limit+1)
        require(len(raw) == info.st_size and info.st_ctime_ns == os.fstat(fd).st_ctime_ns)
        return raw


def replace_file(path, raw, *, staging=None):
    """Private from creation, including while replacing a permit or publication witness.

    Commands can change a permit at the same time, so each writes a file of its own. A caller that
    is the only writer names its file and so discards whatever a sudden stop left there.
    """
    if staging:
        staging.unlink(missing_ok=True)
        file = open(staging, "xb", opener=lambda name, flags: os.open(name, flags, 0o600))
    else:
        file = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    with file:
        tmp = Path(file.name)
        try:
            file.write(raw)
            file.flush()
            os.fsync(file.fileno())
            os.replace(tmp, path)
            fd = os.open(path.parent, os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        finally:
            tmp.unlink(missing_ok=True)


@lru_cache(maxsize=8)
def _offset(path, identity, needle):
    """Remember only where to look in this immutable Git file. Never retain a ref or a permit."""
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb"):
        info = os.fstat(fd)
        require(identity == (info.st_dev, info.st_ino, info.st_size, info.st_ctime_ns))
        with mmap.mmap(fd, 0, access=mmap.ACCESS_READ) as rows:
            at = rows.find(needle)
            require(at >= 40 and rows.find(needle, at+1) < 0)
            return at


def _packed(path, ref, limit=1 << 28):
    """Always read and verify the entire record. A repack invalidates the offset."""
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb"):
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= limit)
        needle = b" " + ref.encode() + b"\n"
        at = _offset(path, (info.st_dev, info.st_ino, info.st_size, info.st_ctime_ns), needle)
        start = max(0, at-65)
        row = os.pread(fd, at-start+len(needle), start)
        require(row.endswith(needle) and path.lstat().st_ctime_ns == info.st_ctime_ns)
        return full_sha(row[:-len(needle)].rsplit(b"\n", 1)[-1].decode("ascii"))


def _directory(path):
    info = path.lstat()
    require(stat.S_ISDIR(info.st_mode) and path.resolve() == path)
    return str(path), info.st_dev, info.st_ino


def _baseline(git):
    try:
        return full_sha(read(git / BASE).decode("ascii").strip())
    except FileNotFoundError:
        return _packed(git / "packed-refs", BASE)


def journal_home(cfg, work):
    require(re.fullmatch("[0-9a-f]{32}", work))
    return cfg.path.parent.parent / "itl/repositories" / work


def installation(root, cfg):
    """Require the integrated checkout. A copy of its journal pointer is insufficient."""
    git = root / ".git"
    work = read(git / "itl/repository").decode("ascii").rstrip("\n")
    home = journal_home(cfg, work)
    identity = key([_directory(root), _directory(git), _directory(cfg.path.parent),
                    _directory(home), key(read(home / "home").hex()), cfg.identity, _baseline(git)])
    return work, identity


def tool():
    binary = Path(shutil.which("itl")).resolve(strict=True)
    s = binary.stat()
    require(stat.S_ISREG(s.st_mode))
    return key([str(binary), s.st_dev, s.st_ino, s.st_size, s.st_ctime_ns])


@dataclass(frozen=True)
class Permit:
    scope: str
    work: str
    writer: str
    stamp: str


def _distinct(items):
    doc = dict(items)
    require(len(doc) == len(items))
    return doc


def _restrictions(root, cfg, mode):
    """All decisions, including releases, participate in the policy generation.

    A missing directory means no holds have yet been made. Never interpret
    an unreadable directory, truncated scan or unexpected decision that way.
    """
    home = held_results.home()
    require(home.parent == cfg.path.parent)
    try:
        stat_before = home.lstat()
    except FileNotFoundError:
        return None
    require(stat.S_ISDIR(stat_before.st_mode))
    stamps, size = [], 0
    with os.scandir(home) as entries:
        for index, entry in enumerate(entries):
            require(index < 512)
            if not entry.name.startswith("H"):
                continue
            folder = home / entry.name
            require(entry.is_dir(follow_symlinks=False))
            path = folder / "hold.json"
            before = path.lstat()
            raw = read(path, 65536)
            size += len(raw)
            require(size <= 2**20)
            hold = held_results.checked_hold(folder, json.loads(raw, object_pairs_hook=_distinct))
            require(before.st_ctime_ns == path.lstat().st_ctime_ns)
            if hold["repository"] == str(root):
                require(hold["state"] == held_results.CLEARED or
                        mode == "independent" and hold["state"] == held_results.KEPT)
                stamps.append((hold["id"], before.st_ctime_ns, key(hold)))
    require(home.lstat().st_ctime_ns == stat_before.st_ctime_ns)
    return stat_before.st_ctime_ns, sorted(stamps)


def configure(root, cfg, action, *, scope=None, audience=None, kept="strict"):
    """A deliberate operator action. A denial needs neither a working source nor a readable database."""
    from factory.operational import source

    path = cfg.path.parent / "pairs-access.json"
    if action == "deny":
        require(_directory(path.parent) and path.parent.stat().st_uid == os.geteuid())
        replace_file(path, b'{"state":"denied"}')
        return
    require(action == "allow" and audience in ("fixture", "loopback") and kept in ("strict", "independent"))
    require(isinstance(scope, str) and re.fullmatch("[a-f0-9]{32}", scope))
    if audience == "loopback":
        require(person.at_terminal())
    else:
        private = Path.home() / ".cache/in-the-loop"
        require(root.is_relative_to(private) and cfg.path.is_relative_to(private))
    with database.reader(cfg):
        pass
    work, identity = installation(root, cfg)
    access = dict(contract=wire.CONTRACT, scope=scope, generation=uuid.uuid4().hex, installation=identity,
                  audience=audience, aliases=ALIASES, kept=kept, work=work, writer=source.repository(root))
    replace_file(path, encoded(access).encode())


def permit(root, cfg):
    path = cfg.path.parent / "pairs-access.json"
    try:
        info = path.lstat()
        raw = read(path, private=True)
        doc = json.loads(raw, object_pairs_hook=_distinct)
        require(isinstance(doc, dict) and doc.keys() == {
            "contract", "scope", "generation", "installation", "audience", "kept", "aliases", "work", "writer"})
        require(doc["contract"] == wire.CONTRACT and doc["aliases"] == ALIASES)
        require(doc["audience"] in ("fixture", "loopback") and doc["kept"] in ("strict", "independent"))
        if doc["audience"] == "fixture":
            private = Path.home() / ".cache/in-the-loop"
            require(root.is_relative_to(private) and cfg.path.is_relative_to(private))
        for name in ("scope", "generation"):
            require(re.fullmatch("[a-f0-9]{32}", doc[name]))
        require(re.fullmatch("[a-zA-Z0-9_.-]{1,128}", doc["writer"]))
        require(installation(root, cfg) == (doc["work"], doc["installation"]))
        holds = _restrictions(root, cfg, doc["kept"])
        stamp = key([doc, info.st_ino, info.st_ctime_ns, cfg.max_age_seconds, tool(), holds])
        require(path.lstat().st_ctime_ns == info.st_ctime_ns)
        return Permit(doc["scope"], doc["work"], doc["writer"], stamp)
    except (OSError, TypeError, ValueError, RuntimeError, KeyError, OverflowError):
        raise Denied() from None
