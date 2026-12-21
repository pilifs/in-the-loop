"""Read-only controls for the private attempt inventory and linked ITL observations."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import unittest
from unittest.mock import patch

from factory_events import Group, identity
import attempt_roster
import evidence_match
import evidence_projection


def materialize(group):
    return [dict(row, id=identity(row["source"], row["key"])) for row in group.rows]


class Attempts(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory()))
        self.folder = self.base / "receipts"
        self.folder.mkdir(mode=0o700)
        self.enterContext(patch.dict(os.environ, ITL_EVENT_ATTEMPT_ROSTER=str(self.folder)))
        self.work = self.base / "work"
        self.work.mkdir()
        (self.work / ".git").touch()
        self.stream = attempt_roster.stream_id(self.work)
        self.group = Group(None)
        self.start = self.group.add("job-attempts/direct", "test", "JobSubmissionAttempted",
                                    dict(operation="submit", attempt="test", job="count",
                                         requestedSpec="a" * 64), at="now")

    def test_private_receipt_survives_the_worker_and_rejects_tampering(self):
        row, = self.group.rows
        for _ in range(2):
            attempt_roster.record(self.work, row)
        (self.work / ".git").unlink()
        self.work.rmdir()
        call, = attempt_roster.calls(self.folder, self.stream)
        self.assertTrue(call["expectStart"])
        self.assertNotIn("due", call)
        self.assertEqual(list(attempt_roster.calls(self.folder, "elsewhere")), [])
        saved, = self.folder.iterdir()
        self.assertEqual(saved.stat().st_mode & 0o777, 0o600)
        saved.write_bytes(saved.read_bytes() + b" ")
        with self.assertRaises(ValueError):
            list(attempt_roster.calls(self.folder, self.stream))

    def test_unsafe_destinations_and_fields_cannot_capture_details(self):
        row, = self.group.rows
        alias = self.base / "alias"
        alias.symlink_to(self.folder)
        for where in (alias, self.work, self.work / ".git"):
            with self.assertRaises(ValueError):
                attempt_roster.private(where)
        self.folder.chmod(0o755)
        with self.assertRaises(ValueError):
            attempt_roster.record(self.work, row)
        self.folder.chmod(0o700)
        row["data"]["extra"] = "discard"
        attempt_roster.record(self.work, row)
        self.assertNotIn("discard", next(self.folder.iterdir()).read_text())
        with self.assertRaises(ValueError):
            attempt_roster.checked(dict(row, key="other"))

    def test_interrupted_start_then_receipt_only_counts_one_physical_attempt(self):
        attempt_roster.record(self.work, self.group.rows[0])
        roster = list(attempt_roster.calls(self.folder, self.stream))
        def answer(observations):
            native = dict(legs=[], calls=roster, exhaustive=False)
            def gap(*_):
                self.fail("unexpected unreadable event")
            scoped, _ = evidence_projection.project({self.stream: observations}, native, gap)
            report = evidence_match.reconcile(scoped, native, gap)
            self.assertEqual(report["counts"]["observedCalls"], 1)
            self.assertEqual(report["counts"]["matchedCalls"], 1)
            return report
        early = answer(materialize(self.group))
        self.assertEqual(early["counts"]["unconfirmedSubmissions"], 1)
        self.assertEqual(early["counts"]["jobs"], 0)
        submission = self.group.add("jobs/direct", "test", "JobSubmitted",
                                    dict(attempt="test", request="r", job="count", work=None), self.start)
        self.group.add("jobs/direct", "return", "JobResolved", dict(returned=dict(job="count", work=None),
                       spec="b" * 64, file_action="reuse"), submission)
        rows = materialize(self.group)
        matched = answer(rows)
        self.assertEqual(matched["counts"]["unconfirmedSubmissions"], 0)
        self.assertEqual(matched["observations"][0]["publication"], "confirmed")
        self.assertEqual(matched["counts"]["reuse"], 1)
        rows[1]["inputs"] = []
        disputed = answer(rows)
        self.assertEqual(disputed["observations"][0]["publication"], "conflict")
        self.assertTrue(disputed["observations"][0]["rows"][0]["disputed"])
        dropped = answer(rows[1:])
        self.assertTrue(any(r["firstMissing"] == "durable start" for r in dropped["findings"]))

    def test_batch_row_count_is_not_a_submission_count(self):
        group = Group(None)
        group.add("job-attempts/batch", "request", "BatchSubmissionAttempted",
                  dict(attempt="request", batch="work", manifest="b" * 64, rows=15))
        attempt_roster.record(self.work, group.rows[0])
        calls = list(attempt_roster.calls(self.folder, self.stream))
        report = evidence_match.reconcile({self.stream: materialize(group)}, dict(calls=calls),
                                          lambda *_: self.fail())
        self.assertEqual(report["observations"][0]["requestedRows"], 15)
        self.assertEqual(report["counts"]["observedCalls"], 1)
        self.assertEqual(report["counts"]["resolutions"], 0)
