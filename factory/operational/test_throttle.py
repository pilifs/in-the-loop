"""A simulated monotonic clock. Neither busy queue input nor moving cuts can starve the writer."""
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from factory.commands import store
from factory.operational import database, local, local_views


class Pause(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.db = self.enterContext(database.scratch())
        self.anchor = (database.instance(self.db), "a"*40, 2)
        self.enterContext(patch.object(local, "_anchor", side_effect=lambda *_: self.anchor))
        self.now = 100
        self.duration = 2
        self.moving = False
        self.stamp = "a"*64
        self.clock = SimpleNamespace(monotonic=lambda: self.now, time=lambda: self.now)
        self.enterContext(patch.object(local, "time", self.clock))
        self.tracker = Mock()
        self.tracker.probe.side_effect = lambda: SimpleNamespace(
            stamp=self.stamp, state=self.root, heads=[], sides=[], paths=[])
        self.real_project = local._project
        self.read = self.enterContext(patch.object(local, "_project", side_effect=self.observe))
        self.session = local.Session(self.root, "fixture", self.tracker, follow=True)

    def observe(self, *args, **kwargs):
        self.now += self.duration
        if self.moving:
            self.stamp = ("a" if self.stamp[0] == "b" else "b") * 64
        return {t: {} for t in local_views.OBSERVED}, set(), None

    def test_coalesce_inputs_without_postponing_the_due_read(self):
        self.assertTrue(self.session.refresh(self.db))
        self.assertEqual(self.session.remaining(), 6)
        self.stamp = "b"*64
        for _ in range(5):
            self.now += 1
            self.assertIsNone(self.session.refresh(self.db))
        self.assertEqual(self.session.wait_time(20), 1)
        self.now += 1
        self.duration = 0
        self.assertTrue(self.session.refresh(self.db))
        self.assertEqual(self.session.remaining(), 1)
        self.now += 1
        self.assertFalse(self.session.refresh(self.db))
        self.assertEqual(self.session.remaining(), 0)
        self.assertEqual(self.read.call_count, 2)

    def test_a_new_anchor_or_expiration_bypasses_the_pause_once(self):
        self.duration = 12
        self.session.refresh(self.db)
        self.assertEqual(self.session.remaining(), 15)
        self.anchor = (self.anchor[0], "b"*40, 2)
        self.assertTrue(self.session.refresh(self.db))
        self.session.deadline = self.now + 3
        self.assertEqual(self.session.wait_time(15), 3)
        self.now += 3
        self.moving = True
        with self.assertRaisesRegex(database.Error, "inputs-moved"):
            self.session.refresh(self.db)
        self.assertIsNone(self.session.refresh(self.db))
        self.anchor = (self.anchor[0], "b"*40, 3)
        with self.assertRaisesRegex(database.Error, "inputs-moved"):
            self.session.refresh(self.db)
        self.assertIsNone(self.session.refresh(self.db))

    def test_warning_survives_restarts_without_publishing_a_moving_cut(self):
        self.moving = True
        for count in range(1, 5):
            with self.assertRaisesRegex(database.Error, "inputs-moved"):
                self.session.refresh(self.db)
            self.assertIsNone(self.session.refresh(self.db))
            self.assertIsNone(local.header(self.db, self.session.scope))
            answer = local.summary(self.db, self.root, "fixture", None)
            self.assertEqual(answer["discarded"], count)
            self.assertEqual("warning" in answer, count >= 3)
            self.now += self.session.remaining()
            if count == 2:
                self.session = local.Session(self.root, "fixture", self.tracker, follow=True)
        self.assertIn("4 consecutive", store.answer(answer).lines[0])
        self.moving = False
        self.session.refresh(self.db)
        self.assertEqual(local.discards(self.db, self.session.scope), 0)

    def test_one_shot_and_independent_compare_always_use_new_lookups(self):
        with patch.object(local.observe, "read", return_value={"snapshot": {"views": {"queue": "available"}},
                          "runner": {"atWork": False}, "jobs": []}) as observe:
            self.assertEqual(self.session.last, {})
            self.assertIsNot(local.Session(self.root, "fixture", self.tracker).last, self.session.last)
            self.session.refresh(self.db)
            self.assertIs(self.read.call_args.kwargs["last"], self.session.last)
            # The call made by comparison has no session cache.
            cut = SimpleNamespace(heads=(), changes={})
            self.real_project(self.root, self.session.scope, cut, self.now)
            self.assertIsNone(observe.call_args.kwargs["last"])


if __name__ == "__main__":
    unittest.main()
