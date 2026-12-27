"""A single background inbox wait per Antigravity conversation."""
from contextlib import contextmanager
import fcntl
import os
import stat
import time

from factory.base import pairing
from factory.base.problem import Problem
from factory.rules.pair_dispatch import identity, require

COLLECTION_SECONDS = 300


def wait_path(d, owner, *, landings=False):
    d.vault.check()
    return d.vault.folder / (("landing-wait-" if landings else "wait-") + identity(owner))


@contextmanager
def waiting(d, actor, *, landings=False):
    """Only the held lock denotes a wait. A timeout, interrupt or process exit releases it."""
    session = pairing.session(actor)
    name = d.work.value(session)[0]
    require(name and d.work.value("pairs/owner/" + name)[0] == session, "wait in the registered conversation")
    if d.programs:
        d.programs.check(d, name, actor)
    path = wait_path(d, session.split("/")[-1], landings=landings)
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        meta = os.fstat(fd)
        require(stat.S_ISREG(meta.st_mode) and meta.st_uid == os.getuid() and meta.st_nlink == 1
                and not meta.st_mode & 0o077, "expected a private wait file")
        # An overview can briefly hold a shared lock while reading the last wake-up.
        for attempt in range(3):
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if attempt == 2:
                    raise Problem("This conversation already has a wait. Leave it running.") from None
                time.sleep(.01)
        # A new wait supersedes the previous wake-up, even if interrupted.
        os.ftruncate(fd, 0)
        yield fd
    finally:
        os.close(fd)


def woke(fd, at):
    """Give this conversation time to read and to pick up any adjacent arrivals."""
    data = str(at).encode("ascii")
    try:
        if os.write(fd, data) != len(data):
            os.ftruncate(fd, 0)
    except OSError:
        pass  # Return the eligible IDs even if we cannot defer the paste.


def collection(d, owner, *, landings=False):
    """A local hint for timing a paste. It never authorizes or records a delivery."""
    try:
        fd = os.open(wait_path(d, owner, landings=landings), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                return "unknown" if landings else None
            fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
            data = os.read(fd, 64)
        except BlockingIOError:
            return "running" if landings else "inboxWait"
        finally:
            os.close(fd)
        if landings:
            return "not running"
        if data and 0 <= d.clock() - float(data) < COLLECTION_SECONDS:
            return "collecting"
    except FileNotFoundError:
        return "not running" if landings else None
    except (OSError, ValueError):
        return "unknown" if landings else None
    return None


def listening(d, owner):
    return collection(d, owner) == "inboxWait"


def reminder(program):
    return ("Antigravity · Leave an existing inbox wait running. If none is running, start one now.\n"
            "Run this as a background command. Continue your work without polling it.\n"
            f"{program} wait --seconds 28800")
