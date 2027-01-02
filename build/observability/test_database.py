"""Only temporary, private state. There is no call into a real writer or follower."""
from __future__ import annotations

import os
import sqlite3
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from factory.operational import database as store


class Database(unittest.TestCase):
    def setUp(self):
        self.top = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.state = self.top / "state ? #"
        self.enterContext(patch.dict(os.environ, XDG_STATE_HOME=str(self.state)))
        self.root = self.top / "checkout"
        self.declaration = self.root / ".itl/operational-store.toml"
        self.declaration.parent.mkdir(parents=True)
        self.original = (Path(__file__).resolve().parents[2] / ".itl/operational-store.toml").read_text()
        self.declaration.write_text(self.original)
        self.cfg = store.config(self.root)
        self.path = self.cfg.path

    def refusal(self, reason):
        return self.assertRaisesRegex(store.Error, "^" + reason + "$")

    def test_cold_reader_and_missing_writer_create_nothing(self):
        for access in (store.reader(self.cfg), store.writer(self.cfg, "local", False)):
            with self.refusal("missing"), access:
                self.fail()
        self.assertEqual(store.owner(self.cfg)["state"], "stopped")
        self.assertFalse(self.state.exists())

    def test_client_preferences_are_not_identity(self):
        store.init(self.cfg)
        self.declaration.write_text(self.original.replace('["writer"]', '["writer", "next"]').replace(
            'max_age_seconds = 60', 'max_age_seconds = 2') + 'other = 42\n')
        new = store.config(self.root)
        self.assertEqual((new.sources, new.max_age_seconds), (("writer", "next"), 2))
        self.assertEqual(new.identity, self.cfg.identity)
        with store.reader(new) as db:
            self.assertRegex(store.instance(db), r"^[0-9a-f]{32}$")
        for before, after, reason in (
            ('"operational"', '"foreign"', "bad-declaration"), ("in-the-loop/", "../", "bad-declaration"),
            ("format = 1", "format = 2", "incompatible"), ("format = 1", "format = true", "bad-declaration"),
            ("seconds = 60", "seconds = 0", "bad-declaration"), ('["writer"]', '"writer"', "bad-declaration"),
        ):
            with self.subTest(before=before), self.refusal(reason):
                self.declaration.write_text(self.original.replace(before, after))
                store.config(self.root)

    def test_only_local_private_state_outside_every_checkout(self):
        for state in (self.root / "state", Path("relative"), self.top / ".." / "not-here"):
            with patch.dict(os.environ, XDG_STATE_HOME=str(state)), self.refusal("unsafe-path"):
                store.config(self.root)
        with patch.object(store, "_local", return_value=False), self.refusal("unsafe-path"):
            store.init(self.cfg)
        self.assertFalse(self.state.exists())
        self.state.symlink_to(self.top)
        with self.refusal("unsafe-path"):
            store.init(self.cfg)
        self.state.unlink()
        self.state.mkdir()
        for marker in (".git", ".jj"):
            (self.state / marker).touch()
            with self.refusal("unsafe-path"):
                store.init(self.cfg)
            (self.state / marker).unlink()
        self.path.parent.mkdir()
        self.path.parent.chmod(0o755)
        with self.refusal("unsafe-path"):
            store.init(self.cfg)
        self.assertFalse(self.path.exists())

    def test_refuse_redirected_or_exposed_files_even_for_readers(self):
        store.init(self.cfg)
        for suffix in ("-wal", "-shm", "-journal", ".lock"):
            extra = Path(str(self.path) + suffix)
            extra.symlink_to(self.top / "absent")
            with self.refusal("unsafe-path"), store.reader(self.cfg):
                self.fail()
            extra.unlink()
        (self.top / "linked").hardlink_to(self.path)
        with self.refusal("unsafe-path"), store.reader(self.cfg):
            self.fail()
        (self.top / "linked").unlink()
        self.path.chmod(0o640)
        with self.refusal("unsafe-path"), store.writer(self.cfg, "local", True):
            self.fail()

    def test_read_only_and_serialized_maintenance(self):
        store.init(self.cfg)
        with store.writer(self.cfg, "abc", True) as db:
            self.assertEqual(store.owner(self.cfg), {"state": "following", "revision": "abc"})
            with patch.object(store, "_started", return_value=-1):
                self.assertEqual(store.owner(self.cfg)["state"], "unknown")
            with self.refusal("busy"), store.writer(self.cfg, "def", False):
                self.fail()
            self.assertEqual(stat.S_IMODE(self.path.parent.stat().st_mode), 0o700)
            self.assertTrue(all(stat.S_IMODE(p.stat().st_mode) == 0o600 for p in self.path.parent.iterdir()))
            for setting, value in (("synchronous", 2), ("busy_timeout", 1000), ("cache_size", -8192),
                                   ("journal_mode", "wal"), ("page_size", store.PAGE_BYTES)):
                self.assertEqual(db.execute("PRAGMA " + setting).fetchone()[0], value)
            with store.reader(self.cfg) as other:
                self.assertEqual(other.execute("PRAGMA busy_timeout").fetchone()[0], 100)
                self.assertEqual(other.execute("PRAGMA cache_size").fetchone()[0], -2048)
                self.assertEqual(other.execute("PRAGMA query_only").fetchone()[0], 1)
                other.execute("PRAGMA query_only=OFF")  # mode=ro must still suffice
                with self.assertRaises(sqlite3.OperationalError):
                    other.execute("DELETE FROM metadata")
            self.assertEqual(store.checkpoint(db)["busy"], 0)
        self.assertEqual(store.owner(self.cfg)["state"], "stopped")
        with store.writer(self.cfg, "abc", False):
            self.assertEqual(store.owner(self.cfg)["state"], "ingesting")

    def test_document_constraints_and_indexed_action_pages(self):
        store.init(self.cfg)
        with store.writer(self.cfg, "local", False) as db:
            for bad in ('{', '{}', '{"type":"sources","version":1}', '{"type":"actions","version":true}',
                        '{"type":"actions","version":1,"value":"' + 'a' * 16384 + '"}'):
                with self.assertRaises(sqlite3.Error):
                    db.execute("INSERT INTO actions VALUES ('a', ?)", (bad,))
            for field in ("job", "open"):
                plan = db.execute(f"""EXPLAIN QUERY PLAN SELECT doc FROM actions
                    WHERE json_extract(doc,'$.repository')=? AND json_extract(doc,'$.{field}')=?
                    AND key>? ORDER BY key LIMIT 10""", ("repo", "a", "")).fetchall()
                self.assertIn("SEARCH actions USING INDEX actions_" + field, str(plan))
                self.assertNotIn("TEMP B-TREE", str(plan))

    def test_a_look_at_the_owner_never_makes_a_writer_busy(self):
        store.init(self.cfg)
        with store.writer(self.cfg, "local", False):
            pass
        look = open(str(self.path) + ".lock", "rb")
        self.addCleanup(look.close)
        store.fcntl.flock(look, store.fcntl.LOCK_SH)
        with patch.object(store.time, "sleep", side_effect=lambda _: look.close()) as waited, store.writer(self.cfg, "local", False):
            waited.assert_called_once()

    def test_a_stopped_init_can_be_repeated_and_never_replaces_a_finished_one(self):
        real = store.uuid.uuid4

        def stop():
            self.assertFalse(self.path.exists())
            raise KeyboardInterrupt

        def overtaken():
            with patch.object(store.uuid, "uuid4", real):
                store.init(self.cfg)
            return real()

        with patch.object(store.uuid, "uuid4", side_effect=stop), self.assertRaises(KeyboardInterrupt):
            store.init(self.cfg)
        self.assertEqual(os.listdir(self.path.parent), [])
        with patch.object(store.uuid, "uuid4", side_effect=overtaken), self.refusal("exists"):
            store.init(self.cfg)
        self.assertEqual(os.listdir(self.path.parent), [self.path.name])
        with store.reader(self.cfg) as db:
            self.assertRegex(store.instance(db), r"^[0-9a-f]{32}$")

    def test_empty_corrupt_and_foreign_database_are_never_reinitialized(self):
        self.path.parent.mkdir(mode=0o700, parents=True)
        self.path.touch(mode=0o600)
        for content, reason in [(b"", "empty"), (b"bad" * 1024, "corrupt")]:
            self.path.write_bytes(content)
            with self.refusal(reason), store.reader(self.cfg):
                self.fail()
            with self.refusal("exists"):
                store.init(self.cfg)
            self.assertEqual(self.path.read_bytes(), content)
        self.path.write_bytes(b"")
        db = sqlite3.connect(self.path)
        db.execute("CREATE TABLE other(id INT)")
        db.close()
        before = self.path.read_bytes()
        for rebuild in (False, True):
            with self.refusal("foreign"), store.writer(self.cfg, "local", False, rebuild=rebuild):
                self.fail()
        self.assertEqual(self.path.read_bytes(), before)

    def test_new_writer_version_can_be_read_but_cannot_be_overwritten(self):
        store.init(self.cfg)
        with store.writer(self.cfg, "local", True) as db:
            db.execute("CREATE TABLE extra(key TEXT PRIMARY KEY, doc TEXT)")
            db.execute("UPDATE metadata SET doc=json_set(doc, '$.writer', 3)")
        with store.reader(self.cfg) as db:
            self.assertEqual(store.version(db), 3)
            self.assertTrue(store.instance(db))
        for rebuild in (False, True):
            with self.refusal("incompatible"), store.writer(self.cfg, "local", False, rebuild=rebuild):
                self.fail()

    def test_legacy_store_upgrades_only_with_the_replay_transaction(self):
        with (patch.object(store, "TABLES", store.ACTION_TABLES), patch.object(store, "WRITER", 1),
              patch.object(store, "PAGE_BYTES", 4096)):
            store.init(self.cfg)
        with self.refusal("rebuild-required"), store.writer(self.cfg, "local", False):
            self.fail()
        with store.reader(self.cfg) as old, store.writer(self.cfg, "local", False, rebuild=True) as db:
            old.execute("BEGIN")
            original = store.instance(old)
            self.assertEqual(store.version(old), 1)
            self.assertEqual(old.execute("SELECT count(*) FROM actions").fetchone(), (0,))
            with self.refusal("rebuild-required"):
                store.renew(db)
            with self.assertRaisesRegex(ValueError, "failed replay"), db:
                db.execute("BEGIN IMMEDIATE")
                store.renew(db)
                self.assertEqual(store.version(db), 2)
                raise ValueError("failed replay")
            self.assertEqual((store.version(db), store.instance(db)), (1, original))
            self.assertFalse(db.execute("SELECT 1 FROM sqlite_schema WHERE name='jobs'").fetchone())
            with db:
                db.execute("BEGIN IMMEDIATE")
                current = store.renew(db)
                db.execute("""INSERT INTO jobs VALUES ('j', '{"type":"jobs","version":1}')""")
            self.assertNotEqual(current, original)
            self.assertEqual((store.version(old), store.instance(old)), (1, original))
            self.assertFalse(old.execute("SELECT 1 FROM sqlite_schema WHERE name='jobs'").fetchone())
            old.commit()
            self.assertEqual((store.version(old), store.instance(old)), (2, current))
            self.assertEqual(old.execute("SELECT key FROM jobs").fetchall(), [("j",)])
            self.assertEqual(old.execute("PRAGMA user_version").fetchone(), (1,))
            self.assertEqual(old.execute("PRAGMA page_size").fetchone(), (4096,))
        with store.writer(self.cfg, "local", False, rebuild=True) as db, db:
            db.execute("BEGIN IMMEDIATE")
            self.assertNotEqual(store.renew(db), current)
        with patch.object(store, "WRITER", 1), patch.object(store, "TABLES", store.ACTION_TABLES):
            with store.reader(self.cfg) as db:
                self.assertEqual(db.execute("SELECT count(*) FROM actions").fetchone(), (0,))
            with self.refusal("incompatible"), store.writer(self.cfg, "local", True):
                self.fail()

    def test_incomplete_catalog_and_malformed_writer_are_refused(self):
        store.init(self.cfg)
        with store.writer(self.cfg, "local", False) as db:
            db.execute("UPDATE metadata SET doc=json_set(doc, '$.writer', '2')")
            with self.refusal("corrupt"), store.reader(self.cfg):
                self.fail()
            db.execute("UPDATE metadata SET doc=json_set(doc, '$.writer', 2)")
            db.execute("DROP TABLE job_versions")
        with self.refusal("corrupt"), store.reader(self.cfg):
            self.fail()
        with self.refusal("corrupt"), store.writer(self.cfg, "local", False, rebuild=True):
            self.fail()

    def test_replay_is_bounded_and_isolated_with_the_same_document_checks(self):
        with store.scratch() as db:
            self.assertEqual(store.version(db), 2)
            self.assertEqual(db.execute("PRAGMA database_list").fetchone()[2], "")
            page = db.execute("PRAGMA page_size").fetchone()[0]
            self.assertLessEqual(db.execute("PRAGMA max_page_count").fetchone()[0] * page, 128 * 1024**2)
            for table in store.CATALOG_TABLES:
                db.execute(f"INSERT INTO {table} VALUES ('j', ?)", ('{"type":"' + table + '","version":1}',))
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute(f"""INSERT INTO {table} VALUES ('k', '{{"type":"actions","version":1}}')""")
            with store.scratch() as other:
                self.assertNotEqual(store.instance(other), store.instance(db))
                self.assertEqual(other.execute("SELECT count(*) FROM jobs").fetchone(), (0,))
        self.assertFalse(self.state.exists())


if __name__ == "__main__":
    unittest.main()
