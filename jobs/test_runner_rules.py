"""The runner's own decisions about clocks, reservations and results, and how it lays a job's tree, without starting a job."""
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
