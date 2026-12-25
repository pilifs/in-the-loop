"""Only the job report in factory now shares Git listings across workspace heads."""
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pipeline
import job_report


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

    def report(self, fast=False, last=None):
        self.listed.clear()
        diagnostics = []
        options = {"for_now": True, "last": last} if fast else {}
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

    def test_a_caller_that_reports_again_asks_only_about_heads_that_moved(self):
        self.revs, asked, plain, last = [B, C], [], self.git, {}

        def git(*args, **kwargs):
            if args[0] == "log":
                asked.append((args[3], args[-1]))
            return plain(*args, **kwargs)

        self.reply = SimpleNamespace(returncode=0, stdout=f"tree {SHARED}\ntree {OTHER}\n")
        with patch.object(pipeline, "git", git), patch.object(job_report.Reads, "check_commits"):
            first = self.report(True, last)
            self.assertEqual(asked, [(B, JOB), (C, EXTRA)])
            self.assertEqual((self.report(True, last), len(asked)), (first, 2))
            self.revs = [A, C]    # one head moved on: its own path is asked again, and the old head is forgotten
            self.assertEqual(self.report(True, last)[0], [({"id": "one", "title": "first"}, JOB, A), ({"id": "two"}, EXTRA, C)])
            self.assertEqual(asked[2:], [(A, JOB)])
            self.assertEqual(last.keys(), {A, C})
            self.report(True)    # everyone else asks Git each time
            self.assertEqual(asked[3:], [(A, JOB), (C, EXTRA)])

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

    def test_only_confirmed_commits_avoid_the_usual_resolution(self):
        report = job_report.Reads(pipeline.ROOT, pipeline.JOBS, [A])
        read = MagicMock(return_value="resolved")
        self.batch.side_effect = None
        self.batch.return_value = SimpleNamespace(returncode=0, stdout=f"commit {A}\ntag {B}\ncommit {B}\n")
        report.check_commits([A, A, B, C])
        self.assertEqual(self.batch.call_args.kwargs["input"], f"{A}\n{B}\n{C}\n")
        self.assertEqual([report.resolve(rev, read) for rev in self.revs], [A, "resolved", "resolved"])
        self.assertEqual([c.args for c in read.call_args_list], [(B,), (C,)])

    def test_added_paths_are_enough_only_after_every_base_path_was_taken(self):
        # B edits a path that A already supplied. C adds a job in a shard.
        first, second, third = SHARED, OTHER, "3" * 40
        trees = SimpleNamespace(returncode=0, stdout=f"tree {first}\ntree {second}\ntree {third}\n")
        pairs = f"{first} {second}\n{first} {third}\n"
        end = f"{first} {first}\n"
        diff = pairs + f":000000 100644 {'0'*40} {'6'*40} A\tundated/two.json\n" + end
        original = self.git

        def git(*args, **kwargs):
            result = original(*args, **kwargs)
            if args[0] == "ls-tree":
                result.stdout = "".join(line for line in result.stdout.splitlines(True) if BAD not in line)
            return result

        with patch.object(pipeline, "git", git):
            expected = self.report()
            for output in (diff, pairs, pairs.splitlines()[0] + "\n" + end, pairs + "bad\n" + end, diff.replace(" A\t", " M\t")):
                self.batch.side_effect = [trees, SimpleNamespace(returncode=0, stdout=output, stderr="")]
                self.assertEqual(self.report(True), expected)
                self.assertEqual(self.batch.call_args.kwargs["input"], pairs + end)
                self.assertEqual(self.listed, [A] if output == diff else self.revs)
            self.wip = True
            self.batch.side_effect = [trees]
            self.assertEqual(self.report(True), self.report())
        # A malformed base job still needs its own diagnostic on later heads.
        self.batch.side_effect = [trees]
        self.assertEqual(self.report(True), self.report())


class OpenJobs(unittest.TestCase):
    def test_collected_successors_still_clear_open_failures_without_reading_old_attempts(self):
        from factory.commands import jobs

        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        state = root / "state"
        config = {"runner": {"state_dir": state, "machine_name": "fixture", "fetch_allow": []}}
        queue = [({"id": "failed"}, JOB, None),
                 ({"id": "retry", "supersedes": "failed"}, EXTRA, A),
                 ({"id": "pass", "supersedes": "retry"}, "verification/jobs/pass.json", None)]
        result = root / "verification/results/pass/result.json"
        result.parent.mkdir(parents=True)
        result.write_text('{"status":"passed"}')
        (state / "attempts/pass").mkdir(parents=True)
        for name, answer in {
            "queued_jobs": queue, "load_priorities": {}, "repo_store": None, "originals": None,
            "runner_pid": None, "workspace_elsewhere": {"pid": None, "finished": {"failed": {"status": "failed", "root": "runner"}}},
            "code_digest": "digest", "disk_view": {}, "collected_index": {"pass": {"result": "pass/result.json", "status": "passed"}},
        }.items():
            self.enterContext(patch.object(pipeline, name, return_value=answer))
        self.enterContext(patch.object(pipeline, "ROOT", root))
        self.enterContext(patch.object(pipeline.storage.Router, "from_runner", return_value=None))
        heads = self.enterContext(patch.object(pipeline, "recorded_on_heads", return_value={}))
        with patch.object(pipeline.attempts, "of", return_value=[]) as attempts:
            reference = pipeline.lifecycle_view(config, [A])
            attempts.assert_called_once_with(state, "pass")
            attempts.reset_mock()
            heads.reset_mock()
            now = pipeline.lifecycle_view(config, [A], for_now=True)
            attempts.assert_not_called()
            heads.assert_called_once_with()
        self.assertEqual(jobs.open_jobs(now), jobs.open_jobs(reference))
        self.assertEqual(jobs.said(now), jobs.said(reference))
        self.assertEqual([r["id"] for r in jobs.open_jobs(now)], ["failed"])
        self.assertEqual(jobs.open_jobs(now)[0]["operationalReasons"][0]["successor"], "pass")
        # Only the full view carries the keeper's observations.
        self.assertNotIn("notices", now["runner"])
        notices = {side: {"status": "no-runner"} for side in ("local", "away")}
        self.assertEqual(reference["runner"], {**now["runner"], "notices": notices})
        for key in ("drain", "sources"):
            self.assertEqual(now[key], reference[key])


if __name__ == "__main__":
    unittest.main()
