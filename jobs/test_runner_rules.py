"""The runner's own decisions about clocks, reports, reservations and results, and how it lays a job's tree, without starting a job."""
import os
import subprocess
import sys
import tempfile
import tracemalloc
import unittest
from pathlib import Path
from unittest import mock

import pipeline
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402


def attention(plan=None, **step):
    """What the runner tells whoever reads the result of a job of one step."""
    result = dict(steps=[dict(dict(index=1, name="build", status="passed", wallSeconds=10, peakMemoryBytes=None, cpuSeconds=None), **step)],
                  status=None, outputs=[], attention=[], limits=dict(cpus=4, timeoutSeconds=900))
    pipeline.Runner.finish_result({}, result, dict(memoryEstimate=1024, durationEstimate=60))
    return result["attention"]


def run_steps(job, folder, play, **entry):
    """What the runner records of JOB's steps, by its own loop in folders under FOLDER. PLAY(command, cwd, env, box) stands in
    for each process and gives its exit code. ENTRY is what the runner prepared, such as the lease of a storage volume."""
    work, attempt = folder / "work", folder / "attempt"
    work.mkdir(exist_ok=True)
    (attempt / "logs").mkdir(parents=True)
    runner = pipeline.Runner.__new__(pipeline.Runner)
    runner.stopping, runner.isolation, runner.state, runner.wrapper = False, "none", folder / "state", folder / "wrapper"
    runner.runner = dict(stall_window=5, max_timeout=30, job_oom_score_adj=None, data_root=str(folder / "volume"), storage_journal=str(folder / "journal"))
    result = dict(sourceCommit="a" * 40, startedAt="2026-12-26T00:00:00+00:00", steps=[], limits=dict(cpus=1, memoryLimitBytes=1 << 30, timeoutSeconds=30))

    def run(step, command, cwd, env, log, *_):
        log.open("a").close()
        began = pipeline.time.time()
        return dict(exitCode=play(command, cwd, env, step.prefix), wallSeconds=pipeline.time.time() - began, cancelled=False, timedOut=False, oomKills=0)

    with mock.patch.object(pipeline, "git", return_value=mock.Mock(stdout="tree")), mock.patch.object(pipeline.Step, "run", run), \
            mock.patch.object(pipeline.sandbox, "probe", return_value={"enforced": True}):
        runner.run_steps(dict(id="made-up", schema=pipeline.JOB_SCHEMA_V2, **job), work, attempt, result,
                         dict(steps=[], attempt=mock.Mock(id="made-up-1", bulk=attempt), **entry))
    return result["steps"]


class Clocks(unittest.TestCase):
    def test_a_steps_own_timeout_can_only_lower_the_jobs_and_zero_seconds_is_a_timeout(self):
        for own, limit in (("1m30s", 90.0), ("20m", 600), ("0s", 0), (0, 600), (None, 600)):
            with self.subTest(own=own):
                self.assertEqual(pipeline.step_timeout(600, dict(run="unused", **({} if own is None else {"timeout": own}))), limit)

    def test_a_step_past_its_timeout_is_stopped_only_once_it_uses_no_cpu_and_writes_nothing(self):
        idle = pipeline.StepProgress(5, 900, 30)
        self.assertIsNone(idle.stop(5, self.fail))  # not over its timeout: no sample is taken
        self.assertIsNone(idle.stop(6, lambda: (1.0, 9)))
        self.assertIsNone(idle.stop(20, self.fail))  # nor another one so soon
        self.assertEqual(idle.stop(36, lambda: (1.0, 9)), "stalled")
        busy = pipeline.StepProgress(5, 900, 30)
        for second in range(6, 900, 30):
            self.assertIsNone(busy.stop(second, lambda: (float(second), 9)))
        self.assertEqual(busy.stop(901, self.fail), "ceiling")


class WhoseReports(unittest.TestCase):
    """C8 of the review of 28 November: a step passed on tests that an earlier step had run. Until 26 December it still did
    if the report was less than two seconds old."""

    def second(self, writes=None, **promise):
        """Two steps with one promise look for reports in the same place. The first one writes its report as the last thing it
        does. The second one's has the time of its start and WRITES seconds, or there is none. What it is held to have run."""
        def play(name, cwd, *_):
            if name == "first" or writes is not None:
                report = cwd / name / "TEST-made-up.xml"
                report.parent.mkdir()
                report.write_text(f'<testsuite name="{name}"><testcase classname="made.Up" name="works"/></testsuite>')
                if name == "second":
                    log, = (cwd.parent / "attempt/logs").glob("2-*")      # nothing has been written there since the step began
                    os.utime(report, ns=(log.stat().st_mtime_ns + writes * 10 ** 9,) * 2)
            return 0

        promise = {"min": 1, "reports": ["*/TEST-*.xml", "**/*.xml"], **promise}      # both patterns find each report
        with tempfile.TemporaryDirectory() as folder:
            first, second = run_steps({"steps": [{"name": name, "run": name, "promises": {"tests": promise}} for name in ("first", "second")],
                                       "stopOnFailure": False}, Path(folder), play)
        counted, = second["evidence"]
        self.assertEqual(first["evidence"][0]["suites"], ["first"])
        return second["status"], counted["executed"], counted["suites"]

    # guards: esc-4a42201c1312459b89f34985792f679c
    def test_a_report_counts_only_for_the_step_that_wrote_it(self):
        own, none = ("passed", 1, ["second"]), ("failed", 0, [])
        for promise in ({}, {"population": ["made.Up.works"], "changed": ["made.Up.works"]}):
            with self.subTest(names=bool(promise)):
                self.assertEqual([self.second(writes, **promise) for writes in (0, 1, None)], [own, own, none])
        self.assertEqual(self.second(min=0), ("passed", 0, []))      # a step may promise that none need run
        self.assertEqual(self.second(1, aggregate=True), ("passed", 2, ["first", "second"]))      # or count the whole job's

    def test_only_a_step_whose_own_reports_are_read_waits_for_its_start(self):
        reports = {"min": 1, "reports": ["*.xml"]}
        promises = {"none": None, "log": {"min": 1}, "log alone": {**reports, "reader": "repository-test-runner"},
                    "whole job": {**reports, "aggregate": True}, "own reports": reports}
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(pipeline.evidence, "started", return_value=0) as started:
            run_steps({"steps": [{"name": name, "run": name, **({"promises": {"tests": promise}} if promise else {})} for name, promise in promises.items()],
                       "stopOnFailure": False}, Path(folder), lambda *_: 0)
        self.assertEqual([call.args[0].name for call in started.call_args_list], ["5-own-reports.log"])


class TheTreeOfAJob(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo, self.work = Path(folder.name, "repo"), Path(folder.name, "work")
        self.work.mkdir()
        self.git("init", "-q", str(self.repo), cwd=folder.name)
        patched = mock.patch.object(pipeline, "ROOT", self.repo)
        patched.start()
        self.addCleanup(patched.stop)

    def git(self, *args, cwd=None):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", *args], cwd=cwd or self.repo,
                              check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, size):
        (self.repo / "run.sh").write_text("echo hello\n")
        (self.repo / "run.sh").chmod(0o755)
        with open(self.repo / "large.bin", "wb") as f:
            f.truncate(size)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "A tree")
        return self.git("rev-parse", "HEAD")

    @cost("tool")
    def test_it_is_laid_without_the_runner_ever_holding_it(self):
        size = 32 << 20
        source = self.commit(size)
        tracemalloc.start()
        self.addCleanup(tracemalloc.stop)
        pipeline.unpack(source, self.work)
        self.assertLess(tracemalloc.get_traced_memory()[1], size // 8)
        self.assertEqual(sorted(p.name for p in self.work.iterdir()), ["large.bin", "run.sh"])
        self.assertEqual((self.work / "large.bin").stat().st_size, size)
        self.assertTrue((self.work / "run.sh").stat().st_mode & 0o100)

    @cost("tool")
    def test_a_revision_git_cannot_export_is_named_with_gits_own_words(self):
        self.commit(1)
        with self.assertRaisesRegex(RuntimeError, "git archive no-such-revision: .*not a (valid|tree) object"):
            pipeline.unpack("no-such-revision", self.work)

    @cost("tool")
    def test_a_folder_that_cannot_take_the_tree_fails_as_tar(self):
        source = self.commit(32 << 20)
        with self.assertRaises(subprocess.CalledProcessError) as raised:
            pipeline.unpack(source, self.work / "missing")
        self.assertEqual(raised.exception.cmd[0], "tar")


class Results(unittest.TestCase):
    def test_a_warning_names_the_steps_own_timeout_even_when_it_is_zero(self):
        note, = attention(timeoutSeconds=0., wallSeconds=5, overranTimeout=True)
        self.assertIn("past its 0.0s timeout", note)

    def test_a_step_held_back_by_its_cpu_quota_is_reported_and_asks_for_nothing(self):
        for below in (None, 0, 5):
            self.assertEqual(attention(cpuThrottledSeconds=below), [])
        note, = attention(cpuThrottledSeconds=12)  # throttling adds up across CPUs and can exceed the elapsed time
        self.assertIn("12.0s of throttling", note)
        self.assertIn("10.0s elapsed", note)
        older = "step 1 (compile) was held back 12.0s by its 4-CPU quota in 10.0s: it would run faster with more CPUs (a JVM needs 2)"
        for text in (note, older):
            reason, = pipeline.job_attention.reasons(pipeline.job_attention.from_receipt(dict(id="one", status="passed", attention=[text])))
            self.assertEqual((reason["reason"], reason["level"]), ("resource-estimate", "info"))


class Reservations(unittest.TestCase):
    def test_a_started_job_records_what_ran_beside_it_and_the_memory_it_was_admitted_on(self):
        runner = pipeline.Runner.__new__(pipeline.Runner)
        runner.instance, runner.sequence, runner.running, runner.threads = "a" * 32, 0, {}, []
        runner.runner = dict(workers=3, cpus=8, memory=12 << 30, memory_floor=1 << 30)
        runner.claim, runner.moment = mock.Mock(return_value=True), mock.Mock()
        size = 2 << 30
        with mock.patch.object(pipeline, "threading"), mock.patch.object(pipeline, "mem_available", return_value=16 << 30):
            for name, cores in (("a", 3), ("b", 2)):
                probes = []
                self.assertIsNone(runner.fits(cores, size, probes=probes))
                job = dict(id=name, purpose="test", workload="generic", environment={"network": "none"})
                self.assertTrue(runner.start(job, "fixture", "b" * 40, dict(cpus=cores), size, probes=probes))
            self.assertIn("5 of 8 CPUs in use", runner.fits(4, size))
            self.assertIn("reserved", runner.fits(1, 9 << 30))
        second = runner.running["b"]
        self.assertEqual({k: second["assignment"][k] for k in ("sequence", "active", "early")}, dict(sequence=2, active=[1], early=False))
        self.assertEqual({k: second["capacity"][k] for k in ("active", "floorBytes", "probes")}, dict(
            active=[dict(sequence=1, cpus=3, memoryBytes=size)], floorBytes=1 << 30,
            probes=[dict(cpus=2, memoryBytes=size, availableBytes=16 << 30)]))


if __name__ == "__main__":
    unittest.main()
