"""Linux directory notifications are hints only. Always arm before checking the durable position."""

from __future__ import annotations

import ctypes
import os
import select
import struct
import time
from contextlib import contextmanager
from pathlib import Path

# MODIFY, ATTRIB, MOVED_FROM/TO, CREATE, DELETE, DELETE_SELF, MOVE_SELF.
CHANGED = 0x00000FC6
LOST = 0x0000EC00   # includes UNMOUNT, Q_OVERFLOW and IGNORED
EVENT = struct.Struct("iIII")
LIVENESS = 15.0


def _relevant(names, data):
    at = 0
    while at < len(data):
        wd, mask, _, size = EVENT.unpack_from(data, at)
        at += EVENT.size
        name = data[at:at + size].rstrip(b"\0")
        at += size
        if mask & LOST or name in names.get(wd, ()) or None in names.get(wd, ()):
            return True
    return False


def _wait(fd, names, seconds, extra_fd):
    deadline = time.monotonic() + seconds
    poll = select.poll()
    poll.register(fd, select.POLLIN)
    if extra_fd is not None:
        poll.register(extra_fd, select.POLLIN)
    while (left := deadline - time.monotonic()) > 0:
        ready = poll.poll(max(1, int(left * 1000)))
        if not ready:
            break
        if any(wd == extra_fd for wd, _ in ready):
            return True  # The owner of the checkout watch drains and re-arms it.
        try:
            if _relevant(names, os.read(fd, 65536)):
                return True
        except BlockingIOError:
            continue
    return False


@contextmanager
def watch(path: Path, policy=(), *, extra_fd=lambda: None):
    """Observe only the database and WAL. Reading a WAL database can itself change its -shm file."""
    libc = ctypes.CDLL(None)
    fd = -1
    names = {}
    try:
        try:
            fd = libc.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
            if fd < 0:
                raise OSError

            def add(folder, name):
                wd = libc.inotify_add_watch(fd, os.fsencode(folder), CHANGED)
                if wd < 0:
                    raise OSError
                names.setdefault(wd, set()).add(os.fsencode(name) if name else None)

            add(path.parent, path.name)
            add(path.parent, path.name + "-wal")
            for item in policy:
                add(item.parent, item.name)
                if item.is_dir():
                    add(item, None)
        except (AttributeError, OSError):
            # Includes an absent directory or watch quota. Retry registration after a bounded sleep.
            wait = lambda seconds=LIVENESS: time.sleep(min(seconds, 1.0))
        else:
            wait = lambda seconds=LIVENESS: _wait(fd, names, seconds, extra_fd())
        yield wait
    finally:
        if fd >= 0:
            os.close(fd)
