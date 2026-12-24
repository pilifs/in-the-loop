"""Only the job report in factory now shares Git listings across workspace heads."""
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pipeline


A, B, C = ("a" * 40, "b" * 40, "c" * 40)
SHARED, OTHER = "1" * 40, "2" * 40
JOB, BAD, EXTRA = ("verification/jobs/one.json", "verification/jobs/bad.json", "verification/jobs/undated/two.json")


class JobReport(unittest.TestCase):
    def setUp(self):
        self.revs = [A, B, C]
        self.listed = []
        self.wip = False
        self.reply = SimpleNamespace(returncode=0, stdout=f"tree {SHARED}\ntree {SHARED}\ntree {OTHER}\n")
        root = MagicMock()
        (root / ".jj").exists.return_value = True
        self.enterContext(patch.object(pipeline, "ROOT", root))
        self.enterContext(patch.object(pipeline, "git", self.git))
        self.enterContext(patch.object(pipeline, "show_many", self.show_many))
        self.batch = self.enterContext(patch.object(pipeline.subprocess, "run", side_effect=self.lookup))

    def lookup(self, command, **kwargs):
        self.assertEqual(command, ["git", "cat-file", "--batch-check=%(objecttype) %(objectname)"])
        self.assertTrue(kwargs["text"])
        self.assertEqual(kwargs["input"], "".join(f"{rev}:verification/jobs\n" for rev in self.revs))
        return self.reply

    def git(self, *args, **kwargs):
        if args[0] == "ls-tree":
            rev = args[3]
            self.listed.append(rev)
            paths = [(JOB, "5"), (EXTRA, "6")] if rev == C else [(JOB, "3"), (BAD, "4")]
            return SimpleNamespace(stdout="".join(f"{digit * 40} {path}\n" for path, digit in paths), returncode=0)
        if args[0] == "log":
            rev = args[3]
            subject = "wip: another session's files" if self.wip and rev == A else "Queue work"
            return SimpleNamespace(stdout=f"{rev}\n{subject}\n")
        if args[0] == "rev-parse":
            return SimpleNamespace(stdout=args[-1].removesuffix("^{commit}") + "\n")
        self.fail(args)

    def show_many(self, rev, paths, blobs):
        data = {"3": b'{"id":"one","title":"first"}', "4": b'{',
                "5": b'{"id":"one","title":"later"}', "6": b'{"id":"two"}'}
        return {path: data[blobs[path][0]] for path in paths}

    def report(self, fast=False):
        self.listed.clear()
        diagnostics = []
        options = {"for_now": True} if fast else {}
        jobs = pipeline.queued_jobs(self.revs, lambda job: True, diagnostics, **options)
        return jobs, diagnostics

    def test_reuse_is_per_report_and_the_first_head_still_wins(self):
        expected = self.report()
        self.batch.assert_not_called()
        self.assertEqual(self.listed, self.revs)
        self.assertEqual(expected[0], [({"id": "one", "title": "first"}, JOB, A), ({"id": "two"}, EXTRA, C)])
        for _ in range(2):
            self.assertEqual(self.report(True), expected)
            self.assertEqual(self.listed, [A, C])
        self.assertEqual(self.batch.call_count, 2)

    def test_shared_tree_keeps_source_decisions_and_diagnostics_per_head(self):
        self.wip = True
        jobs, errors = self.report()
        self.assertEqual(jobs[0][2], B)
        self.assertEqual([(e["path"], e["revision"]) for e in errors], [(BAD, A), (BAD, B)])
        self.assertEqual(self.report(True), (jobs, errors))
        self.assertEqual(self.listed, [A, C])

    def test_a_job_waiting_for_a_brief_stays_on_the_first_head_that_has_it(self):
        def jobs(rev, paths, blobs):
            return {path: b'{"id":"one","links":{"afterBriefs":["task"]}}' if path == JOB else None
                    for path in paths}

        with (patch.object(pipeline, "show_many", jobs),
              patch.object(pipeline.brief_source, "first_source", return_value=None) as first):
            rows, _ = self.report(True)
        self.assertIsNone(rows[0][2])
        first.assert_called_once_with(pipeline.git, A, A, ("task",), [JOB])

    def test_small_additions_use_per_path_history_and_only_exact_commits_are_reused(self):
        self.revs = [C]
        with (patch.object(pipeline, "_batch_last_commits", side_effect=AssertionError("whole history")),
              patch.object(pipeline, "resolve", wraps=pipeline.resolve) as resolve):
            jobs, errors = self.report(True)
            self.assertEqual([row[2] for row in jobs], [C, C])
            self.assertFalse(errors)
            resolve.assert_called_once_with(C)
            resolve.reset_mock()
            with patch.object(pipeline, "job_revision", return_value="develop"):
                self.report(True)
            self.assertEqual(resolve.call_count, 2)

    def test_a_failed_resolution_does_not_hide_the_next_occurrence(self):
        with patch.object(pipeline, "job_revision", return_value=A), patch.object(
                pipeline, "resolve", side_effect=[RuntimeError("missing"), A, A]):
            jobs, errors = self.report(True)
        self.assertEqual([row[0]["id"] for row in jobs], ["one", "two"])
        self.assertEqual([e["revision"] for e in errors if e["path"] == JOB], [A])
        self.assertEqual(self.listed, [A, C])

    def test_missing_partial_or_unavailable_tree_ids_fall_back_to_direct_listings(self):
        expected = self.report()
        for reply in (SimpleNamespace(returncode=0, stdout="".join(f"{rev}:verification/jobs missing\n" for rev in self.revs)),
                      SimpleNamespace(returncode=0, stdout="tree wrong\n" * len(self.revs)),
                      SimpleNamespace(returncode=0, stdout=f"tree {SHARED}\n"),
                      SimpleNamespace(returncode=1, stdout="")):
            with self.subTest(reply=reply):
                self.reply = reply
                self.assertEqual(self.report(True), expected)
                self.assertEqual(self.listed, self.revs)
        self.batch.side_effect = OSError("unavailable")
        self.assertEqual(self.report(True), expected)
        self.assertEqual(self.listed, self.revs)


if __name__ == "__main__":
    unittest.main()
