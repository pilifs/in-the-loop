"""Disposable jobs, writer line, archive receipts and proof volume. No host queue."""
import contextlib
import json
import os
from pathlib import Path
import shutil
import signal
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
import repository_bundle as bundles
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
            router = SimpleNamespace(control=Path(tmp), root=Path(tmp))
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

    def unlanded(self, *names):
        self.pushed = self.source
        (self.repo / "original").write_bytes(b"unlanded")
        self.source = self.revision("-p", self.pushed)
        jobs = [self.make(name) for name in names]
        for job in jobs:
            self.router.collected(job.job, job.id)
        # The receipt landed, the source did not. The writer line has no path to it.
        self.git("update-ref", copies.LINE, self.revision("-p", self.pushed))
        self.mode("local-bundle")
        self.store = self.router.root / storage.EXPORT_BUNDLES
        return jobs

    def recover(self, job, router=None):
        run = subprocess.run
        with mock.patch.object(subprocess, "run", lambda cmd, **kw: None if cmd[0] == "sync" else run(cmd, **kw)), \
                contextlib.redirect_stdout(None), contextlib.redirect_stderr(None):
            return copies.restore(router or self.router, job.id)

    @cost("tool")
    def test_private_bundle_restores_on_a_rebound_volume_without_the_live_repository(self):
        job, = self.unlanded("single")
        self.assertEqual(self.run_cleanup("report")["eligible"], 0)
        self.assertEqual(self.run_cleanup("report-local")["needBundle"], 1)
        self.assertFalse(self.store.exists())
        self.assertEqual(self.run_cleanup("local-bundle")["errors"], [])
        self.assertFalse((job.work_dir / "original").exists())
        self.assertEqual(copies.relying(self.router), [])
        self.archive.rows.assert_not_called()
        self.archive.capture.assert_not_called()
        self.assertEqual(self.router.reconcile([])["unknown"], [])
        note = copies.note_of(job.bulk)
        with bundles.reader(self.router.root, note) as repo:
            self.assertEqual(bundles.git(repo, "rev-parse", self.source + "^{tree}").decode().strip(),
                             self.git("rev-parse", self.source + "^{tree}"))
            with self.assertRaises(subprocess.CalledProcessError):
                bundles.git(repo, "cat-file", "-e", self.pushed)
        self.mode("off")
        self.repo.rename(self.repo.with_name("gone"))
        moved = storage.Router(self.router.root.with_name("copy"), self.router.control)
        shutil.copytree(self.router.root, moved.root)
        self.assertEqual(moved.bind_copy(self.router.root)["trimmedExports"], 1)
        moved.dbfile.unlink()
        moved.reconcile([])
        # Even a cached tree or an inherited object store must not supply the missing Git.
        with mock.patch.object(copies, "tree", side_effect=AssertionError), \
                mock.patch.dict(os.environ, GIT_DIR="/missing", GIT_ALTERNATE_OBJECT_DIRECTORIES="/missing"):
            self.assertEqual(self.recover(job, moved), 0)
        work = moved.root / job.work_dir.relative_to(self.router.root)
        self.assertEqual((work / "original").read_bytes(), b"unlanded")
        self.assertEqual((work / "named").read_bytes(), b"keep")
        self.assertEqual((work / "mine").read_bytes(), b"new")
        self.assertEqual(cleanup.bundle_report(moved)["unreferenced"], 1)

    @cost("tool")
    def test_share_one_written_trial_but_require_a_fresh_independent_import_for_every_trim(self):
        first, second = self.unlanded("one", "two")
        with mock.patch.object(bundles, "unpack", wraps=bundles.unpack) as unpack, \
                mock.patch.object(copies, "put_back", wraps=copies.put_back) as put_back:
            result = self.run_cleanup("local-bundle")
        self.assertEqual(result["errors"], [])
        self.assertEqual(len(result["trimmed"]), 2)
        self.assertEqual(unpack.call_count, 2)
        self.assertEqual(put_back.call_count, 1)
        self.assertNotEqual(unpack.call_args_list[0].args[0], unpack.call_args_list[1].args[0])
        note = copies.note_of(first.bulk)
        self.assertEqual(note["localBundle"], copies.note_of(second.bulk)["localBundle"])
        self.assertEqual(cleanup.bundle_report(self.router),
                         {"count": 1, "bytes": note["localBundle"]["bytes"], "unreferenced": 0, "unknown": 0})
        path = self.store / self.source / bundles.BUNDLE
        with self.assertRaises(storage.Held):
            self.router.declared_read(path, storage.ORDINARY)
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        path.write_bytes(path.read_bytes()[:-1])
        self.assertEqual(self.recover(first), 1)
        path.unlink()
        self.assertEqual(self.recover(second), 1)
        self.assertFalse((first.work_dir / "original").exists())
        self.assertFalse((second.work_dir / "original").exists())

    @cost("tool")
    def test_hold_before_unlink_on_failed_recovery_low_space_or_a_changed_bundle(self):
        job, = self.unlanded("held")
        with mock.patch.object(bundles, "pack", side_effect=AssertionError):
            self.assertIn("insufficient room", self.run_cleanup("local-bundle", floor=(10**20, 0))["errors"][0]["why"])
        with mock.patch.object(copies, "put_back", side_effect=ValueError("failed trial")):
            self.assertEqual(self.run_cleanup("local-bundle")["errors"][0]["why"], "failed trial")
        self.assertFalse((self.store / self.source).exists())
        plan = copies.plan
        def change(*args, **kw):
            result = plan(*args, **kw)
            (self.store / self.source / bundles.BUNDLE).write_bytes(b"changed after rehearsal")
            return result
        with mock.patch.object(copies, "plan", change):
            self.assertIn("differs", self.run_cleanup("local-bundle")["errors"][0]["why"])
        self.assertFalse(copies.note_of(job.bulk))
        self.assertEqual((job.work_dir / "original").read_bytes(), b"unlanded")

    @cost("tool")
    def test_interrupted_local_trim_cannot_switch_sources_even_after_a_push(self):
        job, = self.unlanded("retry")
        with mock.patch.object(copies, "check_lease", side_effect=[None, None, storage.Held("stop")]):
            self.assertEqual(self.run_cleanup("local-bundle")["errors"][0]["why"], "stop")
        note = copies.note_of(job.bulk)
        self.assertEqual(note["state"], "trimming")
        self.git("update-ref", copies.PUSHED, self.source)
        self.mode("published")
        self.assertFalse(self.run_cleanup()["trimmed"])
        self.assertFalse(copies.folders(self.router, self.state)[0])
        self.mode("local-bundle")
        self.assertTrue(self.run_cleanup("local-bundle")["trimmed"])
        finished = copies.note_of(job.bulk)
        self.assertEqual(finished["localBundle"], note["localBundle"])
        finished["kept"] = []
        attempts.write_durably(job.bulk / copies.NOTE, finished)
        self.assertEqual(self.recover(job), 1)
        self.assertFalse((job.work_dir / "original").exists())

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
    def test_reap_only_idle_bundle_trials_and_refuse_a_redirected_store(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "work").mkdir()
            base = bundles.store(root, create=True)
            retained = base / ("a" * 40)
            retained.mkdir(mode=0o700)
            old = base / ".trial-abcd1234"
            old.mkdir(mode=0o700)
            (old / "export").write_text("unfinished recovery")
            (retained / bundles.BUNDLE).write_text("kept")
            (retained / bundles.BUNDLE).chmod(0o600)
            router = SimpleNamespace(root=root, verify=mock.Mock(), control=root)
            with bundles.scratch(base) as live, bundles.scratch(base) as new, \
                    mock.patch.object(cleanup, "candidates", return_value=([], {})), \
                    mock.patch.object(cleanup, "bundle_report", return_value={}), \
                    mock.patch.object(pipeline, "repository_copy_mode", return_value="published"):
                report = cleanup.run_pass(router, None, "report")
                self.assertEqual(report["abandonedTrials"]["count"], 1)
                self.assertGreater(report["abandonedTrials"]["bytes"], 0)
                self.assertTrue(old.exists())
                self.assertEqual(cleanup.run_pass(router, None, "published")["removedTrials"], 1)
                self.assertFalse(old.exists())
                self.assertTrue(live.exists() and new.exists() and retained.exists())
            base.rename(root / "elsewhere")
            base.symlink_to(root / "elsewhere")
            with self.assertRaises(storage.Held):
                bundles.store(root, create=True)

    def test_term_during_written_trial_removes_its_files_and_restores_the_handler(self):
        before = signal.getsignal(signal.SIGTERM)
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(SystemExit) as stopped, bundles.scratch(Path(tmp)) as stage:
                (stage / "export").write_text("disposable")
                self.assertNotEqual(signal.getsignal(signal.SIGTERM), before)
                signal.raise_signal(signal.SIGTERM)
            self.assertEqual(stopped.exception.code, 128 + signal.SIGTERM)
            self.assertFalse(stage.exists())
        self.assertEqual(signal.getsignal(signal.SIGTERM), before)
        with self.assertRaisesRegex(storage.Held, "missing or unreadable source blob"):
            copies.regular_files(b"100644 blob abc BAD\tfile\0")

    def test_missing_bundle_fields_and_changed_state_cannot_fall_back_to_the_checkout(self):
        source = "a" * 40
        note = {"schema": bundles.SCHEMA, "localBundle": {"source": source}, "source": source,
                "modes": {"file": 0o644}, "state": "trimmed"}
        note["planSha256"] = bundles.plan_digest(note)
        bundles.validate(note)
        for change in ({"state": "restored"}, {"schema": "repository-copy/v2"}, {"localBundle": None}, {"kept": []}):
            with self.assertRaises(storage.Held):
                bundles.validate({**note, **change})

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
