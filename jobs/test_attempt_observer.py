"""Synthetic on-host attempt records. No real spool or journal."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import attempt_observer as observer
import attempts
from itl_events import OccurrenceConflict, identity

JOB = "20261221-101010-example"
OTHER = "20261221-101011-other"


class History:
    def __init__(self):
        self.rows = {}

    def append(self, rows):
        added = {}
        for row in rows:
            ref = identity(row["source"], row["key"])
            if ref in self.rows and self.rows[ref] != row:
                raise OccurrenceConflict(ref)
            if ref not in self.rows:
                added[ref] = row
        self.rows.update(added)
        return list(added)


class RunnerAttempts(unittest.TestCase):
    def setUp(self):
        self.state = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.history = History()
        self.attempt = attempts.begin(self.state, JOB, "a" * 40, "private-host")

    def observe(self, *jobs):
        return observer.observe(self.state, jobs or [JOB], self.history)

    def test_refusal_pins_are_deduplicated_and_never_count_as_an_execution(self):
        import admission_history as admission
        import job_events
        spec = {"id": JOB}
        notice = admission.decision(spec, "b"*40, "c"*64, "invalid",
                                    "unrecognized registered project input: private-path")
        self.assertTrue(admission.matches(notice, spec, "b"*40))
        self.assertFalse(admission.matches(notice, {"id": JOB, "format": 11}, "b"*40))
        self.assertFalse(admission.matches(notice, spec, "d"*40))
        with patch.dict(os.environ, {"ITL_EVENT_CLI": "stand-in"}, clear=True), \
                patch.object(job_events, "destination") as destination:
            history = destination.return_value
            sent = set()
            for _ in range(2):
                admission.observe(self.state, {JOB: notice}, sent)
            history.append_batches.assert_called_once()
            row, = history.append_batches.call_args.args[0]
            self.assertNotIn("private-path", json.dumps(row))
            row["id"] = identity(row["source"], row["key"])
            group, = job_events.progress([row])
            self.assertEqual(group["refusals"][0]["reason"], "reader-inventory")
            self.assertEqual((group["results"], group.get("runnerFinishes")), ([], None))
            row["data"]["spec"] = "a"*64
            gaps = []
            self.assertEqual(job_events.progress([row], on_gap=gaps.append), [])
            self.assertEqual(gaps, [row])
            history.append_batches.side_effect = RuntimeError("private")
            with contextlib.redirect_stderr(io.StringIO()) as diagnostics:
                admission.observe(self.state, {JOB: notice}, set())
            self.assertIn("ITL admission history gap", diagnostics.getvalue())
            self.assertNotIn("private", diagnostics.getvalue())

    def test_opening_then_finish_then_capture_recovery_are_distinct_and_replayable(self):
        a = self.attempt
        attempts.begin(self.state, OTHER, None, "private-host").finished("passed")
        self.assertEqual(self.observe(), dict(attempts=1, added=2, gaps=[]))
        opened, snapshot = self.history.rows.values()
        self.assertFalse(opened["inputs"])
        self.assertEqual(snapshot["data"]["state"], "running")
        self.assertEqual(snapshot["data"]["capture"], "pending")
        a.save(spec=dict(id=JOB, title="private-title"),
               runnerRoles=dict(source=a.record["source"], preparation=dict(state="stopped"),
                                interpretation=dict(state="not reached")),
               pipelineError=dict(traceback="private-stack"))
        a.captured("failed", error="private-reason").finished("error")
        self.assertEqual(self.observe()["added"], 3)
        self.assertEqual(self.observe()["added"], 0)
        a.captured("recovered", dict(logs="private-occurrence"), number=1)
        self.assertEqual(self.observe()["added"], 1)
        spec, finish, failure, recovery = list(self.history.rows.values())[2:]
        self.assertEqual(spec["data"]["spec"], observer.spec_digest(a.record["spec"]))
        self.assertEqual((finish["kind"], finish["data"]["status"]), ("RunnerAttemptFinished", "error"))
        self.assertEqual(failure["data"]["capture"], "failed")
        self.assertEqual(recovery["data"]["capture"], "recovered")
        self.assertEqual(recovery["data"]["interpretation"], "not reached")
        self.assertTrue(recovery["data"]["pipelineError"])
        self.assertIn(identity(finish["source"], finish["key"]), recovery["inputs"])
        self.assertNotIn("private", json.dumps(self.history.rows))
        self.assertNotIn(OTHER, json.dumps(self.history.rows))
        a.finished("passed")
        with self.assertRaises(OccurrenceConflict):
            self.observe()

    def test_staged_finish_is_visible_before_collection_and_requires_matching_bytes(self):
        import hashlib
        import job_events
        a = self.attempt
        spec = dict(id=JOB)
        a.save(spec=spec).finished("passed")
        result = dict(id=JOB, status="passed", sourceCommit=a.record["source"],
                      job=dict(spec=spec, sha256=job_events.spec_digest(spec)), attempt=dict(id=a.id),
                      startedAt=a.record["startedAt"], finishedAt=a.record["finishedAt"], summary="private")
        raw = json.dumps(result).encode()
        (a.folder / "result.json").write_bytes(raw)
        observer.finished(a, self.history)
        self.assertEqual(observer.finished(a, self.history), [])
        self.assertEqual(self.observe()["added"], 0)
        self.assertNotIn("private", json.dumps(self.history.rows))

        def progress():
            group, = job_events.progress([dict(r, id=i) for i, r in self.history.rows.items()])
            return group

        group = progress()
        self.assertFalse(group["results"])
        finish, = group["runnerFinishes"]
        self.assertEqual(finish["status"], "passed")
        for pin in ("0" * 64, hashlib.sha256(raw).hexdigest()):
            result["collected"] = dict(at=a.record["finishedAt"], staged=pin)
            self.history.append(job_events.receipt_events(JOB, json.dumps(result).encode()))
        group = progress()
        mismatch, exact = group["results"]
        self.assertNotIn("runnerFinish", mismatch)
        self.assertEqual(exact["runnerFinish"], finish["event"])
        self.assertEqual(group["runnerFinishes"][0]["receipts"], [exact["event"]])

    def test_only_durable_interruption_counts_and_sealed_does_not_establish_completion(self):
        self.attempt.captured("sealed", dict(logs="private-log")).save(pid=2**31 - 1)
        self.assertEqual(self.attempt.state(), "interrupted")  # No interruption has been recorded yet.
        with patch.object(attempts.Attempt, "state", side_effect=AssertionError):
            self.assertEqual(self.observe()["added"], 2)
        self.attempt.save(state="interrupted", interruptedSeenAt=attempts.now())
        retry = attempts.begin(self.state, JOB, None, "other", at_least=4)
        self.assertEqual(self.observe()["added"], 4)
        rows = list(self.history.rows.values())
        self.assertEqual(rows[2]["kind"], "RunnerAttemptInterrupted")
        self.assertEqual(rows[4]["data"]["previous"], self.attempt.id)
        self.assertEqual(rows[4]["data"]["attempt"], retry.id)
        self.assertNotIn("RunnerAttemptFinished", json.dumps(rows))

    def test_invalid_identity_symlink_fifo_oversize_and_duplicate_keys_are_gaps(self):
        a = self.attempt
        path = a.folder / attempts.RECORD
        original = path.read_bytes()
        target = self.state / "private-target"
        target.write_bytes(original)
        for change in (dict(job=OTHER), dict(number=True), dict(source="private"), dict(state="interrupted"),
                       dict(status="passed"), dict(spec={"id": OTHER}), dict(capture=dict(state="private"))):
            path.write_text(json.dumps(dict(a.record, **change)))
            self.assertEqual(len(self.observe()["gaps"]), 1)
        for raw in (b'{"job":"other",' + original[1:], original + b" " * observer.MAX_BYTES):
            path.write_bytes(raw)
            self.assertEqual(len(self.observe()["gaps"]), 1)
        path.unlink()
        path.symlink_to(target)
        self.assertEqual(len(self.observe()["gaps"]), 1)
        path.unlink()
        os.mkfifo(path)
        self.assertEqual(len(self.observe()["gaps"]), 1)
        path.unlink()
        path.write_bytes(original)
        folder = a.folder.parent
        folder.rename(self.state / "private-folder")
        folder.symlink_to(self.state / "private-folder")
        self.assertEqual(len(self.observe()["gaps"]), 1)
        self.assertFalse(self.history.rows)

    def test_cli_requires_explicit_scope_and_does_not_attach_ambient_invocation(self):
        for selection in ([], [JOB, JOB], JOB, [123], ["../other"], [".."], [JOB + "\n"]):
            with self.assertRaises(ValueError):
                observer.observe(self.state, selection, self.history)
        with self.assertRaises(ValueError):
            observer.observe(Path("relative"), [JOB], self.history)
        with patch.object(observer, "MAX_RECORDS", 0), self.assertRaises(ValueError):
            self.observe()
        self.assertFalse(self.history.rows)
        legacy = "20261211T232343Z-af3015d0"
        attempts.begin(self.state, legacy, None, "private-host").finished("passed")
        self.assertEqual(self.observe(legacy), dict(attempts=1, added=3, gaps=[]))
        self.history.rows.clear()
        cli = Path(sys.executable)
        with patch.object(observer, "Events", return_value=self.history) as build, \
                patch.dict(os.environ, ITL_EVENT_INVOCATION="private", ITL_EVENT_INPUT="private"), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            status = observer.main(["--itl", str(cli), "--state", str(self.state), "--job", JOB, "--job", OTHER])
        build.assert_called_once_with(Path.cwd(), cli, timeout=10)
        self.assertEqual(status, 1)
        self.assertEqual(json.loads(output.getvalue())["gaps"][0]["job"], OTHER)
        self.assertNotIn("private", json.dumps(self.history.rows))
