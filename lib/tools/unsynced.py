"""A test on a made-up checkout does not wait for the disk (`llm-dlc/operating-notes.md`, under that heading).

A fixture that builds a checkout, a queue or an archive in a temporary folder calls `unsynced(self)` first in its
`setUp`, before it opens anything. A file whose classes share no fixture says it once for all of them:

    def setUpModule():
        unittest.addModuleCleanup(unsynced())

For as long as it lasts, in the test's own process: `os.fsync` returns at once, and a SQLite connection opened with
`sqlite3.connect` runs with `synchronous=OFF` whatever level the code under test then asks for, so a commit and the
checkpoint at a close no longer wait for the disk. Nothing reads a test's folder after a power cut, and what the
connection reads and writes is the same. A child the test starts syncs as before, and so does a connection opened
before the call. A test of durability itself patches or counts `os.fsync` inside the test: its patch stands in place
of this one for as long as it lasts.

A test file reaches this module as it reaches `cost_tier`.
"""
import contextlib
import re
import sqlite3
from unittest import mock

_SETS_LEVEL = re.compile(r"(?i)\bPRAGMA\s+(?:\w+\s*\.\s*)?synchronous\s*=")


class _Unsynced(sqlite3.Connection):
    """A connection that keeps `synchronous=OFF`: after a statement or a script that sets a level, it is set again.
    The statement itself runs as written."""

    def _kept_off(self, sql, done):
        if isinstance(sql, str) and _SETS_LEVEL.search(sql):
            with contextlib.suppress(sqlite3.Error):
                sqlite3.Connection.execute(self, "PRAGMA synchronous=OFF")
        return done

    def execute(self, sql, *parameters):
        return self._kept_off(sql, super().execute(sql, *parameters))

    def executescript(self, script):
        return self._kept_off(script, super().executescript(script))


def unsynced(test=None):
    """Start it, and return what stops it. With TEST (a `unittest.TestCase`), it stops when the test ends."""
    opened = sqlite3.connect

    def connect(*args, **kwargs):
        if len(args) < 6:  # `factory` is the sixth positional argument: a caller that gives its own keeps it
            kwargs.setdefault("factory", _Unsynced)
        db = opened(*args, **kwargs)
        with contextlib.suppress(sqlite3.Error):
            sqlite3.Connection.execute(db, "PRAGMA synchronous=OFF")
        return db

    stack = contextlib.ExitStack()
    stack.enter_context(mock.patch("os.fsync", lambda fd: None))
    stack.enter_context(mock.patch("sqlite3.connect", connect))
    if test is not None:
        test.addCleanup(stack.close)
    return stack.close
