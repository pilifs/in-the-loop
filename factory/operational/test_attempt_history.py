"""Isolated runner records only. No job execution, collector, archive or live runner state."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from factory.base.refs import key
from factory.operational import attempt_history as history, database
import attempts

SCOPE = "fixture:" + "a" * 64
OTHER = "fixture:" + "b" * 64
JOB = "example"


class AttemptHistory(unittest.TestCase):
    def setUp(self):
        self.top = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.state = self.top / "state"
        self.base = self.state / attempts.FOLDER
        self.db = self.enterContext(database.scratch())
        database.enable_local(self.db)

    def start(self, job=JOB, number=0):
        return attempts.begin(self.state, job, "c" * 40, "private-host", at_least=number)

    def update(self, *, scope=SCOPE, jobs=None):
        prepared = history.prepare(self.db, scope, self.state, jobs=jobs)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            prepared.apply(self.db)
        self.assertEqual(prepared.stamp, history.stored_stamp(self.db, scope, jobs=jobs))
        return prepared.changed

    def test_recorded_interruption_only_and_links_across_missing_numbers(self):
        first = self.start().save(pid=2**31 - 1)
        self.assertEqual(first.state(), "interrupted")  # The live answer differs from the record.
        with patch.object(attempts.Attempt, "state", side_effect=AssertionError):
            self.assertEqual(self.update(), {JOB})
        row, = history.read(self.db, SCOPE, JOB)
        self.assertEqual((row["attempt"], row["state"], row["status"]), (key(first.id), "running", None))
        self.assertEqual([event["kind"] for event in row["events"]], ["RunnerAttemptOpened", "RunnerAttemptObserved"])
        first.save(state="interrupted", interruptedSeenAt=attempts.now())
        retry = self.start(number=7).finished("passed")
        self.assertEqual(self.update(jobs={JOB}), {JOB})
        second, interrupted = history.read(self.db, SCOPE, JOB)
        self.assertEqual((second["attempt"], second["number"], second["previous"]), (key(retry.id), 7, key(first.id)))
        self.assertEqual(interrupted["events"][1]["kind"], "RunnerAttemptInterrupted")
        self.assertEqual(history.read(self.db, SCOPE, JOB, limit=1), [second])
        with self.assertRaisesRegex(database.Error, "bad-query"):
            history.read(self.db, SCOPE, JOB, limit=101)

    def test_current_capture_and_only_reconstructible_facts_survive_replay(self):
        a = self.start().save(spec=dict(id=JOB, title="private-title"), pipelineError=dict(traceback="private-frame"),
                              storage=dict(path="private-location"), path="private-source")
        a.captured("failed", error="private-error").finished("failed")
        self.update()
        row, = history.read(self.db, SCOPE, JOB)
        self.assertEqual([event["kind"] for event in row["events"]], [
            "RunnerAttemptOpened", "RunnerAttemptSpecified", "RunnerAttemptFinished", "RunnerAttemptObserved"])
        self.assertEqual(row["capture"], "failed")
        a.save(capture=dict(state="recovered", at=attempts.now(), occurrences=dict(logs="private-log")))
        self.update(jobs={JOB})
        row, = history.read(self.db, SCOPE, JOB)
        self.assertEqual((row["state"], row["status"], row["capture"]), ("finished", "failed", "recovered"))
        self.assertEqual(len(row["events"]), 4)
        self.assertEqual(row["events"][-1]["capture"], "recovered")
        self.assertIsNone(row["events"][-1]["at"])
        dump = " ".join(self.db.iterdump())
        for omitted in (a.id, json.dumps(a.record["token"]), "private-", str(self.top)):
            self.assertNotIn(omitted, dump)
        self.assertEqual(self.update(scope=OTHER), {JOB})
        self.assertEqual(history.read(self.db, OTHER, JOB), [row])

    def test_steady_and_selected_refresh_and_removals_are_scoped(self):
        first = self.start()
        other = self.start(JOB + "-retry")
        jobs = {JOB, other.job}
        self.assertEqual(self.update(), jobs)
        self.assertEqual(self.update(scope=OTHER), jobs)
        with self.assertRaisesRegex(database.Error, "invalid-local-observation"):
            history.prepare(self.db, "fixture", self.state)
        before = self.db.total_changes
        self.assertEqual(self.update(jobs=jobs), set())
        self.assertEqual(self.update(), set())
        self.assertEqual(self.db.total_changes, before)
        first.finished("failed")
        other.finished("passed")
        with patch.object(history, "_record", wraps=history._record) as reads:
            self.assertEqual(self.update(jobs={JOB}), {JOB})
            self.assertEqual([call.args[1] for call in reads.call_args_list], [JOB])
        self.assertEqual(history.read(self.db, SCOPE, JOB)[0]["status"], "failed")
        self.assertIsNone(history.read(self.db, SCOPE, other.job)[0]["status"])
        self.assertIsNone(history.read(self.db, OTHER, JOB)[0]["status"])
        shutil.rmtree(first.folder.parent)
        self.assertEqual(self.update(jobs={JOB}), {JOB})
        self.assertFalse(history.read(self.db, SCOPE, JOB))
        self.assertTrue(history.read(self.db, OTHER, JOB))
        shutil.rmtree(self.base)
        self.assertEqual(self.update(), {other.job})
        self.assertFalse(list(history._stored(self.db, SCOPE, None)))
        self.assertTrue(history.read(self.db, OTHER, other.job))

    def test_bad_files_and_identity_drop_old_facts_without_making_an_attempt(self):
        a = self.start().finished("passed")
        self.update()
        path = a.folder / attempts.RECORD
        original = path.read_bytes()
        target = self.top / "record"
        target.write_bytes(original)

        def unknown():
            self.update()
            self.assertEqual(history.read(self.db, SCOPE, JOB),
                             [dict(state="unknown", reason="unreadable-attempt", events=[])])
            self.assertEqual(self.db.execute("SELECT count(*) FROM attempt_events").fetchone(), (0,))

        for raw in (b'{"job":"other",' + original[1:], b"{", b" " * (history.observer.MAX_BYTES + 1),
                    json.dumps(dict(a.record, status="private-status")).encode(),
                    json.dumps(dict(a.record, number=2)).encode()):
            path.write_bytes(raw)
            unknown()
        path.unlink()
        unknown()
        path.hardlink_to(target)
        unknown()
        path.unlink()
        path.symlink_to(target)
        unknown()
        path.unlink()
        os.mkfifo(path)
        unknown()
        path.unlink()
        path.write_bytes(original)
        self.assertEqual(self.update(), {JOB})
        self.assertEqual(history.read(self.db, SCOPE, JOB)[0]["status"], "passed")

    def test_watch_only_selected_jobs_and_never_follow_substituted_directories(self):
        self.assertEqual(history.paths(self.state, {JOB}), [self.state])
        a = self.start()
        self.start("other")
        self.assertEqual(set(history.paths(self.state, {JOB, "new"})),
                         {a.folder.parent, a.folder / attempts.RECORD, self.base / "new"})
        here = a.folder.parent
        here.rename(self.top / "private")
        here.symlink_to(self.top / "private")
        self.assertFalse(history.paths(self.state, {JOB}))
        self.update(jobs={JOB})
        self.assertEqual(history.read(self.db, SCOPE, JOB)[0]["state"], "unknown")
        self.base.rename(self.top / "attempts")
        self.base.symlink_to(self.top / "attempts")
        with self.assertRaisesRegex(database.Error, "attempts-unavailable"):
            self.update()
        self.update(jobs={JOB})
        self.assertEqual(history.read(self.db, SCOPE, JOB)[0]["state"], "unknown")

    def test_failure_rolls_back_and_reads_reject_mixed_or_unchecked_rows(self):
        self.start().finished("passed")
        prepared = history.prepare(self.db, SCOPE, self.state)
        with self.assertRaisesRegex(database.Error, "transaction-required"):
            prepared.apply(self.db)
        with self.assertRaisesRegex(ValueError, "stopped"), self.db:
            self.db.execute("BEGIN IMMEDIATE")
            prepared.apply(self.db)
            raise ValueError("stopped")
        self.assertFalse(list(history._stored(self.db, SCOPE, None)))
        self.update()
        self.db.execute("DELETE FROM attempt_events")
        with self.assertRaisesRegex(database.Error, "bad-document"):
            history.read(self.db, SCOPE, JOB)
        self.assertEqual(self.update(), {JOB})
        self.db.execute("UPDATE attempts SET doc=json_set(doc, '$.stage', 'private')")
        with self.assertRaisesRegex(database.Error, "bad-document"):
            history.read(self.db, SCOPE, JOB)


if __name__ == "__main__":
    unittest.main()
