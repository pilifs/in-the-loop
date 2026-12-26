"""Synthetic register and projection, with a temporary home and a manual clock."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.refs import key
from factory.operational import database
from factory.services import pair_briefing_store as store


def apply(state, batch, revision, at):
    return dict(times=state.get("times", []) + [at], value=batch["value"],
                positions={"reports": dict(seq=revision, digest=key(batch))})


def project(state, scope, epoch, version, at):
    if not state:
        return store.UNAVAILABLE
    if state["value"] is None:
        return store.WITHHELD
    return dict(schema="pairs.briefing/1", scope=scope, epoch=epoch, version=version,
                checkedAtMs=at, expiresAtMs=at + 50, sample=state["value"])


class FixtureStore(unittest.TestCase):
    def setUp(self):
        home = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, HOME=home))
        self.at = 100
        self.first = store.create("trial")
        self.cfg, self.witness = store._fixture("trial")

    def update(self, batch=None, *, rebuild=False, replay=apply, publish=project):
        return store.update("trial", batch, replay, publish, rebuild=rebuild, clock=lambda: self.at)

    def read(self):
        return store.read("trial", clock=lambda: self.at)

    def test_private_named_fixture_only_and_reads_never_create(self):
        self.assertEqual(self.cfg.path, Path.home() / ".cache/in-the-loop/pairs-briefing-fixtures/trial" / database.LOCATION)
        for name in ("../other", "/tmp", "x/y", "a" * 33, "a\n", "Other", ""):
            self.assertRaises(database.Error, store.create, name)
        self.assertEqual(store.read("absent"), store.UNAVAILABLE)
        root = self.cfg.path.parents[2]
        self.assertFalse((root / "absent").exists())
        (root / "alias").symlink_to(root / "trial")
        self.assertRaises(database.Error, store.status, "alias")
        self.assertRaises(database.Error, store.create, "trial")
        self.update(dict(base=0, value="first"))
        self.witness.chmod(0o644)
        self.assertEqual(self.read(), store.UNAVAILABLE)
        self.assertRaises(database.Error, self.update)
        self.witness.chmod(0o600)
        (root / "trial").chmod(0o755)
        self.assertEqual(self.read(), store.UNAVAILABLE)

    def test_restart_incremental_heartbeat_and_explicit_replay(self):
        self.assertEqual(self.read(), store.UNAVAILABLE)
        self.assertEqual((self.first["revision"], self.first["version"], self.first["positions"]), (0, 0, {}))
        self.update(dict(base=0, value="a" * 40000))
        self.assertEqual(self.read()["sample"], "a" * 40000)
        self.at = 103
        replay = Mock(wraps=apply)
        second = self.update(dict(base=1, value="second"), replay=replay)
        self.assertEqual(replay.call_count, 1)
        self.assertEqual(replay.call_args.args[0]["times"], [100])
        self.assertEqual(second, dict(self.first, revision=2, version=2, positions={"reports": 2}))
        self.assertEqual(store.status("trial"), second)
        self.at = 105
        self.assertEqual(self.update(replay=replay), dict(second, version=3))
        self.assertEqual(replay.call_count, 1)
        self.assertEqual(self.read()["sample"], "second")
        replay.reset_mock()
        rebuilt = self.update(rebuild=True, replay=replay)
        self.assertEqual([call.args[2:] for call in replay.call_args_list], [(1, 100), (2, 103)])
        self.assertNotEqual(second["epoch"], rebuilt["epoch"])
        self.assertEqual(rebuilt, dict(second, epoch=rebuilt["epoch"], version=1))
        self.assertEqual(self.read()["sample"], "second")

    def test_conflict_competing_writer_expiry_and_withdrawal(self):
        batch = dict(base=0, value="active")
        self.update(batch)
        for base in (0, True, 1.0):
            self.assertRaisesRegex(database.Error, "conflict", self.update, dict(batch, base=base))
        with database.writer(self.cfg, "local", False), patch.object(database.time, "sleep"):
            self.assertRaisesRegex(database.Error, "busy", self.update)
        self.at = 99
        self.assertEqual(self.read(), store.UNAVAILABLE)
        self.assertRaises(database.Error, self.update)
        self.at = 149
        self.assertEqual(self.read()["version"], 1)
        self.at = 150
        self.assertEqual(self.read(), store.UNAVAILABLE)
        self.update()

        def withdraw():
            self.update(dict(base=1, value=None))
            return self.at

        self.assertEqual(store.read("trial", clock=withdraw), store.UNAVAILABLE)
        self.assertEqual(self.read(), store.WITHHELD)
        self.update(rebuild=True)
        self.assertEqual(self.read(), store.WITHHELD)

    def test_a_database_restore_cannot_revive_withdrawn_text(self):
        self.update(dict(base=0, value="older"))
        backup = self.cfg.path.read_bytes()
        self.update(dict(base=1, value=None))
        self.cfg.path.write_bytes(backup)
        self.assertEqual(self.read(), store.UNAVAILABLE)
        self.assertRaises(database.Error, self.update)
        self.assertRaises(database.Error, self.update, rebuild=True)

    def test_interruption_before_commit_requires_the_same_input(self):
        self.update(dict(base=0, value="older"))
        withdrawal = dict(base=1, value=None)

        def stop(*args):
            self.assertEqual(self.read(), store.UNAVAILABLE)
            raise ValueError("interrupted")

        self.assertRaises(ValueError, self.update, withdrawal, publish=stop)
        self.assertEqual(self.read(), store.UNAVAILABLE)
        self.assertRaises(database.Error, self.update)
        self.assertRaises(database.Error, self.update, dict(base=1, value="other"))
        self.at += 60000  # A retry can come after the submitted observation expired.
        replay = Mock(wraps=apply)
        self.assertEqual(self.update(withdrawal, replay=replay)["revision"], 2)
        self.assertEqual(replay.call_args.args[-1], 100)
        self.assertEqual(self.read(), store.WITHHELD)

    def test_interruption_after_commit_resumes_from_the_new_cut(self):
        self.update(dict(base=0, value="older"))
        seal = store._seal

        def stop(path, content):
            if len(content) == 64:
                raise OSError()
            seal(path, content)

        with patch.object(store, "_seal", side_effect=stop):
            self.assertRaises(database.Error, self.update, dict(base=1, value=None))
        self.assertEqual(self.read(), store.UNAVAILABLE)
        self.assertEqual(self.update()["revision"], 2)
        self.assertEqual(self.read(), store.WITHHELD)

    def test_explicit_rebuild_can_abandon_an_input_that_never_committed(self):
        first = self.update(dict(base=0, value="accepted"))
        self.assertRaises(ValueError, self.update, dict(base=1, value="lost"), publish=Mock(side_effect=ValueError))
        self.assertRaisesRegex(database.Error, "interrupted", store.status, "trial")
        self.assertEqual(self.read(), store.UNAVAILABLE)
        second = self.update(rebuild=True)
        self.assertNotEqual(second["epoch"], first["epoch"])
        self.assertEqual(second["revision"], 1)
        self.assertEqual(self.read()["sample"], "accepted")
        self.update(dict(base=1, value="corrected"))
        self.assertEqual(self.read()["sample"], "corrected")

    def test_only_a_verified_register_can_rebuild_the_projection(self):
        self.update(dict(base=0, value="first"))
        self.update(dict(base=1, value="second"))
        with database.writer(self.cfg, "local", False) as db:
            db.execute("DELETE FROM advisor_projection WHERE key='view/000'")
        self.assertEqual(self.read(), store.UNAVAILABLE)
        self.assertRaises(database.Error, self.update)
        self.update(rebuild=True)
        self.assertEqual(self.read()["sample"], "second")
        with database.writer(self.cfg, "local", False) as db:
            db.execute("DELETE FROM advisor_register WHERE key='1/000'")
        self.assertEqual(self.read()["sample"], "second")
        self.assertRaises(database.Error, self.update, rebuild=True)

    def test_changed_rows_are_refused_although_each_one_is_well_formed(self):
        for value in ("first", "second"):
            self.update(dict(base=int(value == "second"), value=value))

        def swap(table, name, change):
            with database.writer(self.cfg, "local", False) as db, db:
                doc = store._load(db, table, name, store.STATE)
                db.execute(f"DELETE FROM {table} WHERE key LIKE ?", (name + "/%",))
                store._save(db, table, name, change(doc), store.STATE)

        for name, at in (("state", dict(times=[1])), ("view", dict(sample="other"))):
            swap("advisor_projection", name, lambda doc: dict(doc, **at))
            self.assertRaises(database.Error, self.update)
            if name == "view":
                self.assertEqual(self.read(), store.UNAVAILABLE)
            self.update(rebuild=True)
            self.assertEqual(self.read()["sample"], "second")
        swap("advisor_register", "2", lambda doc: dict(doc, batch=dict(base=1, value="other")))
        self.assertRaises(database.Error, self.update, rebuild=True)
