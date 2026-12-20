#!/usr/bin/env python3
"""Tests for unsynced.py: what a test's own process stops waiting for, that a connection reads and writes the same,
and that everything is as it was once it ends.
Run: python3 lib/tools/test_unsynced.py
In process: one small SQLite file in a temporary folder, and no sync of it."""
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path

from unsynced import unsynced


def level(db):
    return db.execute("PRAGMA synchronous").fetchone()[0]


class TheTestsOwnSyncs(unittest.TestCase):
    def test_a_connection_stays_at_off_whatever_the_code_asks_for_and_reads_and_writes_the_same(self):
        with tempfile.TemporaryDirectory() as tmp:
            stop = unsynced()
            try:
                db = sqlite3.connect(Path(tmp) / "journal.sqlite", isolation_level=None)
                self.assertEqual(level(db), 0)
                db.execute("PRAGMA journal_mode=WAL")
                db.execute("PRAGMA synchronous=FULL")  # as artifacts.Archive opens its journal
                self.assertEqual(level(db), 0)
                db.executescript("pragma main.synchronous = EXTRA; CREATE TABLE t(v); INSERT INTO t VALUES ('PRAGMA synchronous=FULL')")
                self.assertEqual(level(db), 0)
                db.execute("INSERT INTO t VALUES (?)", ("two",))
                self.assertEqual([row[0] for row in db.execute("SELECT v FROM t ORDER BY rowid")], ["PRAGMA synchronous=FULL", "two"])
                db.close()

                class Mine(sqlite3.Connection):
                    pass
                own = sqlite3.connect(Path(tmp) / "journal.sqlite", factory=Mine)  # a caller's own kind of connection is kept
                self.assertIs(type(own), Mine)
                self.assertEqual((level(own), own.execute("SELECT count(*) FROM t").fetchone()[0]), (0, 2))
                own.close()
            finally:
                stop()
            after = sqlite3.connect(Path(tmp) / "journal.sqlite")
            self.addCleanup(after.close)
            self.assertIs(type(after), sqlite3.Connection)
            after.execute("PRAGMA synchronous=FULL")
            self.assertEqual((level(after), after.execute("SELECT count(*) FROM t").fetchone()[0]), (2, 2))

    def test_fsync_returns_at_once_until_the_test_that_asked_ends(self):
        real = os.fsync
        holder = unittest.TestCase()
        unsynced(holder)
        self.assertIsNone(os.fsync(-1))  # no descriptor: the real call raises
        holder.doCleanups()
        self.assertIs(os.fsync, real)
        self.assertRaises(ValueError, os.fsync, -1)


if __name__ == "__main__":
    unittest.main()
