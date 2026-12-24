"""Disposable jobs, writer line, archive receipts and proof volume. No host queue."""
import contextlib
import json
import os
from pathlib import Path
import shutil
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
import repository_source
sys.path.append(str(Path(__file__).resolve().parents[1] / "llm-dlc/tools"))
import artifacts  # noqa: E402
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
            jobs = [{"id": str(i), "finished": "now", "published": True} for i in range(cleanup.LIMIT + 1)]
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
    durable = False   # The queued storage trial exercises real fsync and journal backup.
    scratch = None

    def git(self, *args):
        return subprocess.check_output(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                                       cwd=self.repo, text=True).strip()

    def revision(self, *parents):
        self.git("add", "-A")
        return self.git("commit-tree", self.git("write-tree"), "-m", "test", *parents)

    def setUp(self):
        stack = self.enterContext(contextlib.ExitStack())
        base = Path(stack.enter_context(tempfile.TemporaryDirectory(dir=self.scratch))).resolve()
        self.repo, self.state = base / "repo", base / "state"
        self.repo.mkdir()
        self.git("init", "-q")
        (self.repo / "original").write_bytes(b"source")
        (self.repo / "named").write_bytes(b"keep")
        self.source = self.revision()
        self.git("update-ref", "refs/remotes/origin/develop", self.source)
        self.git("update-ref", "HEAD", self.source)
        self.router = storage.Router(base / "volume", base / "journal")
        if not self.durable:
            stack.enter_context(mock.patch.object(self.router, "backup"))
            stack.enter_context(mock.patch.object(attempts.os, "fsync", lambda _: None))
        self.archive = mock.Mock()
        self.originals = {}
        self.archive.occurrence_states.return_value = self.originals
        for module, attr, value in [(copies, "ROOT", self.repo), (pipeline, "ROOT", self.repo),
                                    (pipeline, "open_archive", lambda: self.archive),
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
        pipeline.unpack(self.source, a.work_dir)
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
    def test_restore_after_moving_trimmed_exports_and_rebuilding_the_journal(self):
        for name in ("deleted", "edited", "executable"):
            (self.repo / name).write_text(name)
        (self.repo / "executable").chmod(0o755)
        (self.repo / "link").symlink_to("original")
        self.source = self.revision("-p", self.source)
        self.git("update-ref", repository_source.PUBLISHED, self.source)
        public = self.make("public")
        (self.repo / "original").write_bytes(b"unpublished")
        self.source = self.revision("-p", self.source)
        private = self.make("private", "failed")
        backup = {"commit": self.source, "occurrence": "stand-in"}
        self.admit()
        before = {}
        for a in (public, private):
            (a.work_dir / "deleted").unlink()
            (a.work_dir / "edited").write_text("amended")
            before[a.id] = attempts.fingerprint(a.work_dir)
            self.router.collected(a.job, a.id)
        self.mode("protected")
        with mock.patch.object(repository_source, "protect", return_value=backup):
            result = self.run_cleanup("protected")
        self.assertEqual(result["errors"], [])
        self.assertEqual(len(result["trimmed"]), 2)
        old = self.router
        new = storage.Router(old.root.with_name("copy"), old.control)
        shutil.copytree(old.root, new.root, symlinks=True)
        receipt = new.bind_copy(old.root)
        self.assertEqual(receipt["trimmedExports"], 2)
        new.dbfile.rename(new.dbfile.with_suffix(".lost"))
        new.reconcile([])
        invoke = subprocess.run

        def local(command, **kw):
            return None if command[0] == "sync" else invoke(command, **kw)

        with contextlib.redirect_stdout(None), mock.patch.object(copies.subprocess, "run", local):
            for a in (public, private):
                folder = new.root / a.bulk.relative_to(old.root)
                work = folder / "work"
                self.assertNotEqual(storage.identity(work), storage.identity(a.work_dir))
                self.assertEqual((folder / copies.NOTE).read_bytes(), (a.bulk / copies.NOTE).read_bytes())
                self.assertEqual(copies.note_of(folder).get("sourceBackup"), backup if a == private else None)
                self.assertFalse((work / "original").exists())
                self.assertEqual((work / "named").read_bytes(), b"keep")
                self.assertEqual(copies.restore(new, a.id), 0)
                self.assertEqual(attempts.fingerprint(work), before[a.id])
                self.assertEqual((work / "original").read_bytes(), b"unpublished" if a == private else b"source")
                self.assertEqual((work / "edited").read_text(), "amended")
                self.assertFalse((work / "deleted").exists())
                self.assertTrue(os.access(work / "executable", os.X_OK))
                self.assertEqual(os.readlink(work / "link"), "original")
                self.assertFalse((a.work_dir / "original").exists())
        with self.assertRaisesRegex(storage.Held, "copied work differs"):
            old.bind_copy(new.root)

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


    @cost("tool")
    def test_two_jobs_share_one_private_backup_and_restore_from_its_base_alone(self):
        base = self.repo.parent
        env = {"ITL_ORIGINALS_HOME": str(base / "archive"), "ITL_ORIGINALS_CACHE": str(base / "cache"),
               "ITL_ORIGINALS_STORE": f"dir:{base / 'store'}", "ITL_ORIGINALS_RESERVE": "0",
               "ITL_TRANSFERS_HOME": str(base / "transfers"), "ITL_ORIGINALS_UPLOAD": "manual"}
        self.enterContext(mock.patch.dict(os.environ, env))
        os.environ.pop("ITL_ORIGINALS_OFF", None)
        archive = self.enterContext(contextlib.closing(artifacts.Archive()))
        stores = {name: artifacts.DirStore(base / "store", bucket) for name, bucket in artifacts.BUCKETS.items()}
        self.archive.rows.side_effect = archive.rows
        self.archive.releasable.side_effect = archive.releasable
        backup, history, cold = base / "private.bundle", base / "published.bundle", base / "cold"

        def capture(path, *args, **kw):
            backup.write_bytes(path.read_bytes())  # preserve the disposable fixture for the recovery drill
            return archive.capture(path, *args, **kw)

        self.archive.capture.side_effect = capture
        module = self.enterContext(mock.patch.object(pipeline, "originals"))
        module.return_value.tool.return_value = artifacts
        self.git("bundle", "create", str(history), repository_source.PUBLISHED)
        (self.repo / "original").write_bytes(b"private revision")
        published = self.source
        self.source = self.revision("-p", published)
        first = self.make("one")
        second = self.make("two")
        self.admit()
        for a in first, second:
            self.router.collected(a.job, a.id)
        self.assertEqual(self.run_cleanup()["eligible"], 0)
        self.mode("protected")
        self.assertEqual(self.run_cleanup("report")["eligible"], 0)
        self.archive.capture.assert_not_called()

        def process():
            return self.run_cleanup("protected")

        result = process()
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["held"]["awaiting verified source backup"], 2)
        self.assertEqual(process()["trimmed"], [])
        self.assertEqual(self.archive.capture.call_count, 1)
        self.assertEqual(archive.rows(kind=repository_source.KIND)[0]["access"], "restricted")
        ref = repository_source.PREFIX + self.source
        self.assertEqual(self.git("rev-parse", ref), self.source)
        with self.assertRaises(subprocess.CalledProcessError):
            repository_source.retire(self.router, self.source)
        archive.upload(stores=stores)
        pin = self.router.control / "repository-sources" / (self.source + ".json")
        binding = json.loads(pin.read_bytes())
        pin.write_text(json.dumps({**binding, "sha256": "0" * 64}))
        self.assertEqual(len(process()["errors"]), 2)
        self.assertFalse(copies.note_of(first.bulk))
        pin.unlink()  # simulate losing the acknowledgement between capture and durable publication
        self.git("update-ref", ref, published)
        self.assertEqual(len(process()["errors"]), 2)
        self.assertEqual(self.git("rev-parse", ref), published)
        self.git("update-ref", ref, self.source)
        result = process()
        self.assertEqual(result["errors"], [])
        self.assertEqual(len(result["trimmed"]), 2)
        self.assertEqual(self.archive.capture.call_count, 1)
        self.assertEqual(binding["sha256"], storage.digest_file(backup))

        self.git("init", "--bare", "-q", str(cold))
        def recovered(*args):
            return self.git("-C", str(cold), *args)
        with self.assertRaises(subprocess.CalledProcessError):
            recovered("bundle", "verify", "--quiet", str(backup))
        recovered("bundle", "unbundle", str(history))
        recovered("update-ref", repository_source.PUBLISHED, published)
        recovered("bundle", "verify", "--quiet", str(backup))
        recovered("bundle", "unbundle", str(backup))
        self.assertEqual(recovered("rev-parse", self.source + "^{tree}"), binding["tree"])
        copies.tree.cache_clear()
        with mock.patch.object(copies, "ROOT", cold):
            for a in first, second:
                note = copies.note_of(a.bulk)
                self.assertEqual(note["sourceBackup"], binding)
                self.assertFalse((a.work_dir / "original").exists())
                copies.put_back(a.work_dir, note)
                self.assertEqual((a.work_dir / "original").read_bytes(), b"private revision")
                self.assertEqual((a.work_dir / "mine").read_bytes(), b"new")
        self.git("update-ref", repository_source.PUBLISHED, self.source)
        repository_source.retire(self.router, self.source)
        self.assertEqual(self.git("for-each-ref", ref), "")
        self.assertTrue(pin.is_file())


if __name__ == "__main__":
    unittest.main()
