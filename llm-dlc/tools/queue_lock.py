"""The brief queue's locks: who holds one, since when and for what, and a wait that ends.

Until 2026-12-04 the queue had one lock, taken with a blocking `flock`, and `brief_queue.py next --finish` held it
through a whole landing and its publication: an `add` waited 7.5 minutes behind Commons Collections #742's landing,
with nothing to say why. There are now two (brief_queue.py):

  - the queue's own lock, held only while `queue.json` is read, changed and written (milliseconds);
  - the handover's lock, held by a `next` from its first step to its last, so that two of them never land at once.

A command that has to wait for either says who holds it, since when and for what, and gives up after a stated time
(`Busy`), naming the holder. The holder is written beside the lock (`NAME.holder`) when the lock is taken, and a
holder that died released the lock with its process: the note it left is then overwritten by the next one.

Standard library only.
"""
from __future__ import annotations

import contextlib
import fcntl
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

SAY_AFTER = 1.0   # seconds a command waits in silence before it says whom it waits for
POLL = 0.05


class Busy(Exception):
    """The lock was not free within the time given: `holder` is who had it (None when it left no note)."""

    def __init__(self, name: str, holder: dict | None, waited: float):
        self.name, self.holder, self.waited = name, holder, waited
        super().__init__(f"{name} is held by {described(holder)}: gave up after {waited:.0f} s")


def described(holder: dict | None) -> str:
    if not holder:
        return "a process that left no note of itself"
    return (f"{holder.get('by') or 'a session'} (pid {holder.get('pid')}), since {holder.get('since')}, "
            f"for {holder.get('for') or 'a change it did not name'}")


def note_of(path: Path) -> Path:
    return path.with_name(path.name + ".holder")


def holder_of(path: Path) -> dict | None:
    """Who holds the lock at PATH, by the note beside it: None when there is none or it cannot be read."""
    try:
        said = json.loads(note_of(path).read_text())
    except (OSError, ValueError):
        return None
    return said if isinstance(said, dict) else None


def _write(path: Path, holder: dict) -> None:
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(holder) + "\n")
    os.replace(tmp, path)


class Held:
    """A lock that is held: `doing` says what it is held for from here on, for whoever waits."""

    def __init__(self, path: Path, holder: dict):
        self.path, self.holder = path, holder

    def doing(self, what: str) -> None:
        self.holder = {**self.holder, "for": what}
        with contextlib.suppress(OSError):
            _write(note_of(self.path), self.holder)


@contextlib.contextmanager
def held(path: Path, *, name: str, by: str, what: str, wait: float, say=None, clock=time.monotonic, sleep=time.sleep):
    """Take the lock at PATH, waiting at most WAIT seconds (0: not at all). SAY is told once, after SAY_AFTER
    seconds, whom the command waits for and when it gives up; `Busy` names the holder when it does."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a+") as lock:
        began, told = clock(), False
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                waited = clock() - began
                if waited >= wait:
                    raise Busy(name, holder_of(path), waited) from None
                if say and not told and waited >= min(SAY_AFTER, wait):
                    say(f"waiting for {name}, held by {described(holder_of(path))}; "
                        + ("it waits until the lock is free" if wait == float("inf") else f"giving up after {wait:.0f} s"))
                    told = True
                sleep(POLL)
        mine = Held(path, {"pid": os.getpid(), "by": by, "since": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                           "for": what})
        with contextlib.suppress(OSError):
            _write(note_of(path), mine.holder)
        try:
            yield mine
        finally:
            with contextlib.suppress(OSError):
                if (holder_of(path) or {}).get("pid") == os.getpid():
                    note_of(path).unlink()


@contextlib.contextmanager
def writer(root: Path):
    """The watcher's own writes to the default working copy (a merge, a collection of results) one at a time,
    whichever of its commands makes them."""
    path = root / "llm-dlc" / "loop-summaries" / "default-workspace.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)
