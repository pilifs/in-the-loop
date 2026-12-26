"""A single background inbox wait per Antigravity conversation."""
from contextlib import contextmanager
import fcntl
import os

from factory.base import pairing
from factory.base.problem import Problem
from factory.rules.pair_dispatch import identity, require


def wait_path(d, owner):
    d.vault.check()
    return d.vault.folder / ("wait-" + identity(owner))


@contextmanager
def waiting(d, actor):
    """Only the held lock denotes a wait. A timeout, interrupt or process exit releases it."""
    session = pairing.session(actor)
    name = d.work.value(session)[0]
    require(name and d.work.value("pairs/owner/" + name)[0] == session, "wait in the registered conversation")
    if d.programs:
        d.programs.check(d, name, actor)
    path = wait_path(d, session.split("/")[-1])
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Problem("This conversation already has a wait. Leave it running.") from None
        yield
    finally:
        os.close(fd)


def listening(d, owner):
    """Probe without creating a marker. If uncertain, keep the manual fallback."""
    try:
        fd = os.open(wait_path(d, owner), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        finally:
            os.close(fd)
    except OSError:
        pass
    return False


def reminder(program):
    return ("Antigravity · Before going idle, leave your existing inbox wait running.\n"
            "If none is running, start this once as a background command and end your turn without polling.\n"
            f"{program} wait --seconds 28800")
