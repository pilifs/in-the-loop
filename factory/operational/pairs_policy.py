"""Small private publication inputs. No subprocess or checkout-wide traversal in the reader."""
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile

from factory.base.refs import BASE, full_sha, key
from . import database, pairs_wire as wire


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


def replace_file(path, raw):
    """Private from creation, including while replacing a permit or publication witness."""
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as file:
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


def _directory(path):
    info = path.lstat()
    require(stat.S_ISDIR(info.st_mode) and path.resolve() == path)
    return str(path), info.st_dev, info.st_ino


def _baseline(git):
    try:
        return full_sha(read(git / BASE).decode("ascii").strip())
    except FileNotFoundError:
        packed = read(git / "packed-refs", 4 << 20)
        value, = [row.split(b" ")[0] for row in packed.splitlines() if row.endswith(b" " + BASE.encode())]
        return full_sha(value.decode("ascii"))


def installation(root, cfg):
    """Require the integrated checkout. A copy of its journal pointer is insufficient."""
    git = root / ".git"
    work = read(git / "itl/repository").decode("ascii").rstrip("\n")
    require(re.fullmatch("[0-9a-f]{32}", work))
    home = cfg.path.parent.parent / "itl/repositories" / work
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


def permit(root, cfg):
    path = cfg.path.parent / "pairs-access.json"
    try:
        info = path.lstat()
        raw = read(path, private=True)
        doc = json.loads(raw, object_pairs_hook=_distinct)
        require(isinstance(doc, dict) and doc.keys() == {
            "contract", "scope", "generation", "installation", "audience", "kept", "aliases", "work", "writer"})
        require(doc["contract"] == wire.CONTRACT and doc["aliases"] == "neutral-v1")
        require(doc["audience"] in ("fixture", "loopback") and doc["kept"] in ("strict", "independent"))
        if doc["audience"] == "fixture":
            private = Path.home() / ".cache/in-the-loop"
            require(root.is_relative_to(private) and cfg.path.is_relative_to(private))
        for name in ("scope", "generation"):
            require(re.fullmatch("[a-f0-9]{32}", doc[name]))
        require(re.fullmatch("[a-zA-Z0-9_.-]{1,128}", doc["writer"]))
        require(installation(root, cfg) == (doc["work"], doc["installation"]))
        stamp = key([doc, info.st_ino, info.st_ctime_ns, cfg.max_age_seconds, tool()])
        require(path.lstat().st_ctime_ns == info.st_ctime_ns)
        return Permit(doc["scope"], doc["work"], doc["writer"], stamp)
    except (OSError, TypeError, ValueError, RecursionError, KeyError):
        raise Denied() from None
