"""Disposable jobs, writer line, archive receipts and proof volume. No host queue."""
import contextlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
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
import held_results  # noqa: E402
from factory.landing import writer_workspace  # noqa: E402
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
        self.git("update-ref", copies.PUSHED, self.source)
        public = self.make("public")
        (self.repo / "original").write_bytes(b"unpublished")
        self.source = self.revision("-p", self.source)
        private = self.make("private", "failed")
        backup = {"line": self.source, "occurrence": "stand-in"}
        self.admit()
        before = {}
        for a in (public, private):
            (a.work_dir / "deleted").unlink()
            (a.work_dir / "edited").write_text("amended")
            before[a.id] = attempts.fingerprint(a.work_dir)
            self.router.collected(a.job, a.id)
        self.mode("protected")
        with mock.patch.object(repository_source, "require_clear"), mock.patch.object(repository_source, "verified_backup", return_value=backup):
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
                self.assertEqual(copies.note_of(folder).get("dailyBackup"), backup if a == private else None)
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
    def test_only_a_verified_daily_backup_covers_an_unpushed_source_and_replacement_never_redirects_restore(self):
        base = self.repo.parent
        published = self.source
        (self.repo / "original").write_bytes(b"exact original")
        self.source = self.revision("-p", published)
        first, second = self.make("first"), self.make("second")
        self.admit()
        for a in first, second:
            self.router.collected(a.job, a.id)
        self.assertEqual(self.run_cleanup("report")["eligible"], 0)
        self.assertFalse(self.run_cleanup()["trimmed"])
        self.archive.rows.assert_not_called()
        self.mode("protected")
        self.enterContext(mock.patch.object(repository_source, "require_clear"))
        self.enterContext(mock.patch.dict(os.environ, XDG_STATE_HOME=str(base)))
        self.archive.rows.return_value = []
        self.assertFalse(self.run_cleanup("protected")["trimmed"])
        # An existing daily backup and its verified readback. Cleanup creates neither.
        bundle = base / "refs.bundle"
        self.git("bundle", "create", str(bundle), copies.LINE, "^" + copies.PUSHED)
        (base / "itl-backups").mkdir()
        backup = base / "itl-backups/day"
        with tarfile.open(backup, "w") as out:
            out.add(bundle, "writer/refs.bundle")
        row = {"id": "receipt", "logical": "itl-backups/day", "raw": {"sha256": storage.digest_file(backup)}}
        self.archive.rows.return_value = [row]
        with mock.patch.object(repository_source.hashlib, "file_digest", wraps=repository_source.hashlib.file_digest) as digest:
            result = self.run_cleanup("protected", target=first.id, generation=first.record["storage"]["generation"])
            self.assertEqual(sum(call.args[0].name == str(backup) for call in digest.call_args_list), 1)
        self.assertEqual(result["backedUp"], 1)
        self.assertEqual(copies.note_of(first.bulk)["dailyBackup"]["sha256"], row["raw"]["sha256"])
        self.assertFalse((first.work_dir / "original").exists())
        self.archive.rows.assert_called_with(kind="itl-backup", access="restricted", status="complete", state="remote_verified")
        self.archive.capture.assert_not_called()
        self.assertFalse(self.git("for-each-ref", "refs/itl/pins/"))
        # The old line survives only under the writer's retained ref. Even
        # a Git replacement for this exact commit cannot redirect restoration.
        self.git("update-ref", "refs/itl/writer/v1/retained/old", self.git("rev-parse", copies.LINE))
        (self.repo / "original").write_bytes(b"replacement")
        successor = self.revision("-p", published)
        self.git("update-ref", copies.LINE, successor)
        self.git("update-ref", "refs/replace/" + self.source, successor)
        self.assertFalse(self.run_cleanup("protected")["trimmed"])
        self.assertTrue((second.work_dir / "original").exists())
        self.assertEqual(copies.relying(self.router), [(self.source, first.id)])
        copies.tree.cache_clear()
        command = subprocess.run
        with mock.patch.object(copies.subprocess, "run", lambda argv, **kw: None if argv[0] == "sync" else command(argv, **kw)):
            self.assertEqual(copies.restore(self.router, first.id), 0)
        self.assertEqual((first.work_dir / "original").read_bytes(), b"exact original")
        self.assertEqual((first.work_dir / "mine").read_bytes(), b"new")


class Protection(unittest.TestCase):
    def test_protected_refuses_uncertain_or_private_history_before_looking_at_any_export(self):
        writer = mock.Mock()
        writer.ref.return_value = "a" * 40
        writer.mode.return_value = {"mode": "active"}
        writer.call.return_value = b""
        with mock.patch.object(writer_workspace, "configured", return_value=writer) as configured, \
                mock.patch.object(held_results, "holds", return_value=[]) as holds, mock.patch.object(copies, "folders") as select:
            repository_source.require_clear(Path("."))
            for fault in ([{"state": held_results.KEPT}], [{"state": held_results.WAITS}], held_results.Problem("unreadable")):
                holds.side_effect = [fault]
                with self.assertRaises(storage.Held):
                    cleanup.run_pass(None, None, "protected")
            holds.side_effect = None
            for reason in ({"excluded": ["a"]}, {"replacements": ["b"]}, {"mode": "paused"}):
                writer.mode.return_value = {"mode": "active", **reason}
                with self.assertRaises(storage.Held):
                    cleanup.run_pass(None, None, "protected")
            writer.mode.return_value = {"mode": "active"}
            writer.call.return_value = b"retained"
            with self.assertRaises(storage.Held):
                cleanup.run_pass(None, None, "protected")
            configured.return_value = None
            with self.assertRaises(storage.Held):
                cleanup.run_pass(None, None, "protected")
            select.assert_not_called()

    def test_a_changed_backup_or_receipt_invalidates_the_pass_cache(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, XDG_STATE_HOME=tmp):
            path = Path(tmp) / "itl-backups/day"
            path.parent.mkdir()
            bundle = Path(tmp) / "bundle"
            tip = "a" * 40
            bundle.write_text(f"# v2 git bundle\n{tip} {copies.LINE}\n\n")
            with tarfile.open(path, "w") as out:
                out.add(bundle, "writer/refs.bundle")
            archive = mock.Mock()
            row = {"logical": "itl-backups/day", "id": "one", "raw": {"sha256": storage.digest_file(path)}}
            archive.rows.return_value = [row]
            cache = {}
            self.assertEqual(repository_source.verified_backup(archive, cache)["line"], tip)
            archive.rows.return_value = []
            self.assertIsNone(repository_source.verified_backup(archive, cache))
            archive.rows.return_value = [row]
            other = path.with_suffix(".new")
            other.write_bytes(b"x" * path.stat().st_size)
            other.replace(path)
            self.assertIsNone(repository_source.verified_backup(archive, cache))


if __name__ == "__main__":
    unittest.main()
