"""A simulated monotonic clock. Neither busy queue input nor moving cuts can starve the writer."""
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from factory.base.refs import key
from factory.commands import store
from factory.operational import (activity, activity_events, briefing, database, follow, local, local_inputs, local_views, pairs_refresh,
                                 project, revision, source, wake)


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
            stamp=self.stamp, fixed_inputs=self.stamp, state=self.root, heads=[], sides=[], paths=[])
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

    # guards: esc-d65b6ad5d5a048a99a74bcd9f4cbe378
    def test_code_that_lands_right_after_a_look_at_it_never_saves_a_reading_by_the_old_rules(self):
        helper, self.duration = "jobs/claim_owner.py", 0  # The reading is over before the next look is due.
        landed = {helper: "old"}
        with (patch.object(revision, "time", self.clock), patch.object(revision, "_git", return_value="tip"),
              patch.object(revision, "_code", side_effect=lambda *_: dict(landed))):
            code = revision.Code(self.root, local=True)
            self.assertTrue(self.session.refresh(self.db, check=code.verify))
            before = local.header(self.db, self.session.scope)
            board = SimpleNamespace(wait_time=lambda period: period)
            for check in (code.verify, pairs_refresh.Refresh.between_events(board, self.db, code.verify)):
                landed[helper] = "old"
                self.now += self.session.remaining()
                code.verify(force=True)  # So does the follower at the start of each pass.
                landed[helper], self.stamp = "new", "b"*64
                code.verify()
                with self.assertRaisesRegex(database.Error, "^restart-required$"):
                    self.session.refresh(self.db, check=check)
                self.assertEqual(local.header(self.db, self.session.scope), before)

    def test_an_early_wake_during_a_pause_is_checked_again_shortly_after(self):
        waits = []

        def wait(seconds):
            waits.append(seconds)
            if len(waits) == 3:
                raise database.Error("stopped")
            return len(waits) == 1  # The ledger signals before its commit can be read.

        self.duration = 5
        with (patch.object(follow, "Code"), patch.object(follow.source, "path"), patch.object(follow.source, "repository", return_value="fixture"),
              patch.object(database, "config", return_value=SimpleNamespace(sources=("writer",), max_age_seconds=60)),
              patch.object(database, "checkpoint"),
              patch.object(database, "writer") as writer, patch.object(project, "catch_up") as ledger,
              patch.object(local_inputs, "Tracker"), patch.object(local_inputs, "watch", return_value=()),
              patch.object(local, "Session", return_value=self.session), patch.object(follow.query, "read", return_value={"state": "current"}),
              patch.object(wake, "watch") as watch):
            writer.return_value.__enter__.return_value = self.db
            watch.return_value.__enter__.return_value = wait
            self.assertEqual([page["state"] for page in follow.ingest(self.root, follow=True, local=True)], ["current", "stopped"])
        self.assertEqual(waits, [15, 0.2, 15])
        self.assertEqual((self.read.call_count, ledger.call_count), (1, 4))

    def with_records(self):
        """A session with --briefing. Its brief and run records are `self.records`, their events are caught up."""
        self.records = "1" * 64
        empty = {table: {} for table in database.BRIEFING_TABLES if table != "briefing_cuts"}
        self.enterContext(patch.object(activity, "stamp", side_effect=lambda root: self.records))
        self.enterContext(patch.object(activity, "paths", return_value=[]))
        self.enterContext(patch.object(briefing, "prepare", side_effect=lambda *_: empty))
        self.events = self.enterContext(patch.object(activity_events, "catch_up"))
        self.session = local.Session(self.root, "fixture", self.tracker, follow=True, briefing=True)
        return lambda: briefing._cut(self.db, self.session.scope)

    def test_a_run_writing_its_record_neither_starts_nor_discards_a_reading_of_the_jobs(self):
        cut = self.with_records()
        self.assertTrue(self.session.refresh(self.db))
        first = cut()
        self.now += self.session.remaining()
        self.records = "2" * 64
        self.assertFalse(self.session.refresh(self.db))
        self.assertEqual(self.read.call_count, 1)
        self.assertEqual(cut(), first | dict(stamp=self.records, verified=self.now))
        self.assertEqual(self.session.remaining(), 1)
        self.now += 1
        self.stamp, read = "b" * 64, self.read.side_effect

        def beat(*args, **kwargs):
            self.records = "3" * 64
            return read(*args, **kwargs)
        self.read.side_effect = beat
        self.assertTrue(self.session.refresh(self.db))
        self.assertEqual((cut()["stamp"], self.session.discarded), (self.records, 0))
        before = cut()
        self.now += self.session.remaining()
        self.records = "4" * 64
        with self.assertRaisesRegex(database.Error, "restart-required"):
            self.session.refresh(self.db, check=Mock(side_effect=database.Error("restart-required")))
        self.assertEqual(cut(), before)
        self.assertEqual(self.session.activity_stamp, before["stamp"])

    def test_a_fault_in_the_records_withholds_the_briefing_and_never_the_jobs(self):
        cut = self.with_records()
        good = activity.stamp.side_effect
        bad = database.Error("activity-unavailable")
        for part, fault, said in ((activity.stamp, bad, "activity-unavailable"), (self.events, source.Gap("invalid-activity-event"), "activity-gap")):
            with self.subTest(said):
                part.side_effect, self.stamp = fault, key(said)
                self.assertTrue(self.session.refresh(self.db))
                saved, reads = local.header(self.db, self.session.scope), self.read.call_count
                self.assertEqual((saved["stamp"], self.session.withheld), (self.stamp, said))
                self.assertNotEqual(cut() and cut()["local"], key(saved))    # so its reader refuses
                part.side_effect = good if part is activity.stamp else None
                self.now += self.session.remaining()
                self.assertFalse(self.session.refresh(self.db))
                self.assertEqual((cut()["local"], self.session.withheld, self.read.call_count), (key(saved), None, reads))
                self.now += self.session.remaining()
        self.events.side_effect = database.Error("restart-required")
        with self.assertRaisesRegex(database.Error, "restart-required"):
            self.session.refresh(self.db)

    def test_moving_activity_alone_never_discards_jobs_or_reports_recovery(self):
        cut = self.with_records()
        first, second = self.records, "2" * 64
        activity.stamp.side_effect = [first, second, first, second, second, second]
        self.assertTrue(self.session.refresh(self.db))
        self.assertIsNone(cut())
        self.assertEqual((self.session.withheld, self.session.discarded), ("activity-changed", 0))
        self.now += self.session.remaining()
        self.assertFalse(self.session.refresh(self.db))
        self.assertIsNone(cut())
        self.assertEqual(self.session.withheld, "activity-changed")
        self.now += self.session.remaining()
        self.assertFalse(self.session.refresh(self.db))
        self.assertIsNone(self.session.withheld)
        self.assertEqual((cut()["stamp"], self.read.call_count), (second, 1))

    def test_one_shot_saves_the_jobs_and_says_that_the_briefing_is_missing(self):
        self.with_records()
        activity.stamp.side_effect = database.Error("activity-unavailable")
        with (patch.object(follow.source, "path"), patch.object(follow.source, "repository", return_value="fixture"),
              patch.object(database, "config", return_value=SimpleNamespace(sources=("writer",), max_age_seconds=60)),
              patch.object(database, "checkpoint"), patch.object(database, "writer") as writer, patch.object(project, "catch_up"),
              patch.object(local_inputs, "Tracker"), patch.object(local, "Session", return_value=self.session)):
            writer.return_value.__enter__.return_value = self.db
            self.assertEqual(list(follow.ingest(self.root, briefing=True)), [{"state": "activity-unavailable"}])
        self.assertTrue(local.header(self.db, self.session.scope))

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
