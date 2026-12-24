"""One checkout's lock file: held by one command at a time, and never waited for by the command that holds it.

`flock` takes a second opening of a file for a second holder. So whoever asks for a lock while holding it waits for good,
without a word, and everyone else waits behind them. `sync.py allow rekey` did that on 2026-12-24."""
from __future__ import annotations

import contextlib
import os
import sys
import threading
from pathlib import Path

_OURS = set()  # (lock file, thread) of each hold or wait in this process


@contextlib.contextmanager
def held(path: Path, take):
    """Hold the lock at PATH. TAKE gets the open file: it takes the lock, and can say meanwhile whom it waits for. An error
    at once if this thread has the lock already. What another thread holds comes free by itself."""
    mine = path, threading.get_ident()
    if mine in _OURS:
        command = " ".join([Path(sys.argv[0]).name, *sys.argv[1:2]])
        raise RuntimeError(f"`{command}` holds this repository's lock and asks for it again: it would wait for itself, so it stops here")
    _OURS.add(mine)
    try:
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o600)
        try:
            take(fd)
            yield
        finally:
            os.close(fd)  # and with it the lock
    finally:
        _OURS.discard(mine)
