"""Disposable jobs, writer line, archive receipts and proof volume. No host queue."""
import contextlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import attempts
import job_copies_until_itl as copies
import pipeline
import repository_cleanup as cleanup
import storage
import storage_review
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Watching(unittest.TestCase):
    def test_only_machine_opt_in_starts_one_worker_and_changes_stop_it(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(pipeline, "machine_config", return_value=Path(tmp) / "machine"), \
                mock.patch.object(pipeline.subprocess, "Popen") as launch, mock.patch.object(pipeline.time, "monotonic") as clock:
            runner = SimpleNamespace(state=Path(tmp), code={"digest": "123"})
            launch.return_value.poll.return_value = None
            worker = pipeline.RepositoryCleanup()
            for n, mode in enumerate(("off", "unknown", "report", "report", "published", "off")):
                pipeline.machine_config().write_text(f'[runner]\nrepository_copies = "{mode}"\n')
                clock.return_value = n * 120
                worker.poll(runner, False)
                self.assertEqual(launch.call_count, int(n >= 2))
            self.assertTrue(launch.return_value.terminate.called)
            self.assertEqual(launch.call_args.args[0][-1], "report")
            pipeline.machine_config().write_text("broken")
            self.assertEqual(pipeline.repository_copy_mode(), "off")
            worker.poll(runner, True)

    def test_backoff_is_per_attempt_and_a_pass_is_bounded(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(copies, "named", return_value={}), \
                mock.patch.object(pipeline, "repository_copy_mode", return_value="published"):
            router = SimpleNamespace(control=Path(tmp))
            jobs = [{"id": str(i), "finished": "now"} for i in range(cleanup.LIMIT + 1)]
            with mock.patch.object(cleanup, "candidates", return_value=(jobs, {})), \
                    mock.patch.object(cleanup, "trim_one", side_effect=storage.Held("busy")) as trim:
                result = cleanup.run_pass(router, None, "published", watch=True)
                self.assertEqual(len(result["errors"]), cleanup.LIMIT)
                (router.control / cleanup.STATUS).write_text(json.dumps(result))
                previous = jobs[-1]
                cleanup.run_pass(router, None, "published", watch=True)
                self.assertEqual(trim.call_count, len(jobs))
                self.assertEqual(trim.call_args.args[0], previous)


class Export(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                                       cwd=self.repo, text=True).strip()

    def revision(self, *parents):
        self.git("add", "-A")
        return self.git("commit-tree", self.git("write-tree"), "-m", "test", *parents)

    def setUp(self):
        stack = self.enterContext(contextlib.ExitStack())
        base = Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.repo, self.state = base / "repo", base / "state"
        self.repo.mkdir()
        self.git("init", "-q")
        (self.repo / "original").write_bytes(b"source")
        (self.repo / "named").write_bytes(b"keep")
        self.source = self.revision()
        self.git("update-ref", "refs/remotes/origin/develop", self.source)
        self.git("update-ref", "HEAD", self.source)
        self.router = storage.Router(base / "volume", base / "journal")
        stack.enter_context(mock.patch.object(self.router, "backup"))
        self.archive = mock.Mock()
        self.originals = {}
        self.archive.occurrence_states.return_value = self.originals
        for module, attr, value in [(copies, "ROOT", self.repo), (pipeline, "ROOT", self.repo),
                                    (pipeline, "open_archive", lambda: self.archive),
                                    (attempts.os, "fsync", lambda _: None),
                                    (pipeline, "machine_config", lambda: base / "machine")]:
            stack.enter_context(mock.patch.object(module, attr, value))
        self.router.initialize()
        self.mode("published")

    def mode(self, value):
        pipeline.machine_config().write_text(f'[runner]\nrepository_copies="{value}"\n')

    def make(self, job, status="passed"):
        a = attempts.begin(self.state, job, self.source, "fixture")
        allocated = self.router.allocate("work", job, "test", allocation=a.id)
        a.save(storage={**allocated, "access": storage.ORDINARY})
        a._bulk = Path(allocated["path"])
        a.work_dir.mkdir()
        export = subprocess.check_output(["git", "archive", self.source], cwd=self.repo)
        subprocess.run(["tar", "-x", "-C", a.work_dir], input=export, check=True)
        (a.work_dir / "mine").write_bytes(b"new")
        review = storage_review.handoff(self.router, a, {"id": job}, copies.capture, self.repo)
        originals = {name: job + name for name in ("logs", "workdir", "outputs") if name != "workdir" or status != "passed"}
        for name, oid in originals.items():
            self.originals[oid] = {"job": job, "attempt": a.number, "kind": "job-" + name,
                                   "state": "missing_input" if name == "outputs" else "remote_verified"}
        a.captured("sealed", originals, number=a.number)
        a.finished(status)
        result = {"id": job, "attempt": {"id": a.id}, "sourceCommit": self.source, "status": status,
                  "finishedAt": a.record["finishedAt"], "storage": {"review": review, "allocation": a.id,
                  "generation": allocated["generation"]}}
        path = a.folder / "result.json"
        path.write_text(json.dumps(result))
        result["collected"] = {"staged": storage.digest_file(path)}
        receipt = self.repo / "verification/results" / job / "result.json"
        receipt.parent.mkdir(parents=True, exist_ok=True)
        receipt.write_text(json.dumps(result))
        (self.repo / job).write_text(f"proof-data/work/{job}/{a.id}/work/named")
        return a

    def admit(self):
        self.git("update-ref", "refs/itl/writer/v1/line", self.revision("-p", self.source))

    def run_cleanup(self, mode="published", **options):
        return cleanup.run_pass(self.router, self.state, mode, **options)

    @cost("tool")
    def test_wait_for_exact_admission_and_remote_originals_then_trim_a_failed_export(self):
        a = self.make("case", "failed")
        self.admit()
        self.assertEqual(self.run_cleanup("report")["eligible"], 0)
        self.router.collected(a.job, a.id)
        self.originals["caseworkdir"]["state"] = "locally_sealed"
        self.assertEqual(self.run_cleanup()["trimmed"], [])
        self.originals["caseworkdir"]["state"] = "remote_verified"
        report = self.run_cleanup("report", target=a.id)
        self.assertEqual(report["eligible"], 1)
        before = attempts.fingerprint(a.work_dir)
        path = a.folder / "result.json"
        staged = path.read_bytes()
        path.write_bytes(staged + b" ")
        self.assertEqual(self.run_cleanup()["trimmed"], [])
        path.write_bytes(staged)
        with self.assertRaisesRegex(storage.Held, "generation"):
            self.run_cleanup(target=a.id, generation="old")
        with mock.patch.object(pipeline, "repository_copy_mode", side_effect=["published", "published", "off"]):
            self.assertTrue(self.run_cleanup()["errors"])
        self.assertEqual(before, attempts.fingerprint(a.work_dir))
        self.assertFalse(copies.note_of(a.bulk))
        result = self.run_cleanup(target=a.id, generation=report["generation"])
        self.assertEqual(result["trimmed"][0]["files"], 1)
        self.assertEqual({p.name for p in a.work_dir.iterdir()}, {"mine", "named"})
        self.assertEqual(self.run_cleanup()["eligible"], 0)
        run = subprocess.run
        def local(command, **kw):
            return None if command[0] == "sync" else run(command, **kw)
        with contextlib.redirect_stdout(None), mock.patch.object(copies.subprocess, "run", local):
            self.assertEqual(copies.restore(self.router, a.id), 0)
        self.assertEqual(before, attempts.fingerprint(a.work_dir))
        self.assertEqual((a.work_dir / "original").read_bytes(), b"source")
        self.assertEqual(self.run_cleanup()["eligible"], 0)


if __name__ == "__main__":
    unittest.main()
