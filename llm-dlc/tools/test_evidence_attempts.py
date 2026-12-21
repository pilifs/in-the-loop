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

    def test_direct_writes_require_the_requested_pin_and_operation_even_if_only_the_roster_survives(self):
        attempt_roster.record(self.work, self.group.rows[0])
        roster = list(attempt_roster.calls(self.folder, self.stream))

        def submit(operation, action, spec, start):
            group = Group(None)
            selection = group.add("agent-client/agy", "turn", "ContextSelected",
                                  dict(session="s", invocation="i", attempt="t"), "i")
            if start:
                group.add("job-attempts/direct", "test", "JobSubmissionAttempted",
                          dict(self.group.rows[0]["data"], operation=operation), selection)
            request = group.add("jobs/direct", "test", "JobSubmitted",
                                dict(attempt="test", request="r", job="count", work=None),
                                self.start if start else None, selection)
            group.add("jobs/direct", "return", "JobResolved", dict(returned=dict(job="count", work=None),
                      spec=spec, file_action=action), request)
            native = dict(calls=[dict(roster[0], operation=operation)], results=[
                dict(ref="receipt", job="count", spec=spec, sourceCommit="source", receipt="pin")])
            report = evidence_match.reconcile({self.stream: materialize(group)}, native, lambda *_: self.fail())
            return report["observations"][0], report["results"][0]

        for start in (True, False):
            for operation, action, spec in (("submit", "write", "b"), ("resubmit", "resubmit", "b"),
                                            ("resubmit", "write", "a"), ("submit", "resubmit", "a")):
                call, result = submit(operation, action, spec * 64, start)
                self.assertEqual(call["publication"], "conflict")
                self.assertTrue(call["rows"][0]["disputed"])
                self.assertEqual((result["origin"], result["requesters"]), ("unknown", []))
            for action, pin, expected in (("write", "a", "attributed"), ("reuse", "b", "unknown")):
                call, result = submit("submit", action, pin * 64, start)
                self.assertEqual(result["origin"], expected)
                self.assertEqual(result["requesters"][0]["action"], action)

    def test_partial_and_duplicate_batch_returns_leave_unique_siblings_usable(self):
        group = Group(None)
        start = group.add("job-attempts/batch", "a", "BatchSubmissionAttempted",
                          dict(attempt="a", batch="b", manifest="a"*64, rows=2))
        request = group.add("jobs/batch", "a", "BatchSubmitted",
                            dict(request="r", attempt="a", batch="b", manifest="a"*64), start)

        def add(row, key):
            group.add("jobs/batch", key, "JobResolved", dict(batch="b", row=row,
                      returned=dict(job=row, work="work"), file_action="write"), request)

        def read():
            results = [dict(job=row, ref=row, receipt=row, sourceCommit="c", spec="s",
                            batch=dict(id="b", row=row, work="work")) for row in ("one", "two")]
            report = evidence_match.reconcile({self.stream: materialize(group)}, dict(results=results),
                                              lambda *_: self.fail())
            first, second = report["results"]
            self.assertEqual(len(first["requesters"]), 1)
            return report, second

        add("one", "1")
        partial, second = read()
        self.assertEqual(partial["observations"][0]["publication"], "partial")
        self.assertEqual(partial["counts"]["batchRows"], 1)
        self.assertEqual(partial["counts"]["unresolvedCalls"], 1)
        self.assertTrue(any(f["reason"] == "conflict" for f in partial["findings"]))
        self.assertFalse(second["requesters"])
        add("two", "2")
        complete, second = read()
        self.assertEqual(complete["observations"][0]["publication"], "confirmed")
        self.assertEqual(len(second["requesters"]), 1)
        add("two", "3")
        duplicate, second = read()
        self.assertFalse(second["requesters"])
        self.assertEqual([duplicate["counts"][k] for k in ("batchRows", "resolutions", "writes")], [2, 3, 1])
        self.assertEqual(duplicate["observations"][0]["publication"], "partial")

    def test_lower_boundary_preserves_only_the_referenced_start_as_context(self):
        attempt_roster.record(self.work, self.group.rows[0])
        native = dict(calls=list(attempt_roster.calls(self.folder, self.stream)), legs=[])
        group = Group(None)
        selection = group.add("agent-client/agy", "turn", "ContextSelected",
                              dict(session="s", invocation="i", attempt="t"), "i")
        data = self.group.rows[0]["data"]
        group.add("job-attempts/direct", "other", "JobSubmissionAttempted", dict(data, attempt="other"), selection)
        group.add("job-attempts/direct", "test", "JobSubmissionAttempted", data, selection)
        request = group.add("jobs/direct", "test", "JobSubmitted",
                            dict(attempt="test", request="r", job="count", work=None), self.start, selection)
        group.add("jobs/direct", "return", "JobResolved",
                  dict(returned=dict(job="count", work=None), spec=data["requestedSpec"], file_action="write"), request)
        rows = materialize(group)
        for row in rows[:3]:
            row["_prior"] = True
        scoped, projected = evidence_projection.project({self.stream: rows}, native, lambda *_: self.fail())
        report = evidence_match.reconcile(scoped, native, lambda *_: self.fail())
        call, = report["observations"]
        self.assertEqual((call["start"], call["turns"], call["publication"]), (self.start, [selection], "confirmed"))
        self.assertEqual((report["counts"]["recordedStarts"], projected["clients"]["facts"]), (0, 0))
        self.assertFalse(any(f["firstMissing"] == "durable start" for f in report["findings"]))
