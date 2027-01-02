"""Exercise retention in private, paused jj and Git writers, including a cold restore."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from factory.landing import commit_origin
from factory.landing.commit_writer import Authority, PREFIX, LINE, WriterError, key
from factory.older import sync
from factory.services import writer_gc
from factory.services import writer_recovery
from factory.landing.writer_workspace import jj

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402
from build.checks.own_git import setUpModule  # noqa: E402, F401


class Retention(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        scratch = Path(temp.name)
        self.root = scratch / "checkout"
        self.root.mkdir()
        config = scratch / "jj.toml"
        config.write_text("")
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(mock.patch.dict(os.environ, {
            "ITL_ORIGINALS_HOME": str(scratch / "archive"), "ITL_ORIGINALS_UPLOAD": "manual",
            "JJ_USER": "Retention", "JJ_EMAIL": "gc@example.invalid", "JJ_CONFIG": str(config),
            "GIT_CONFIG_GLOBAL": str(scratch / "gitconfig"), "XDG_STATE_HOME": str(scratch / "state"),
        }))
        stack.enter_context(mock.patch.object(sync, "REPO", self.root))
        stack.enter_context(mock.patch.object(sync, "STATE", scratch / "state"))
        jj(self.root, "git", "init", "--colocate", snapshot=True)
        self.base = self.commit("base")
        self.writer = Authority(self.root)
        self.writer.initialize(self.base, "retention-test")
        self.assertEqual(subprocess.check_output(["git", "rev-parse", LINE], cwd=self.root, text=True).strip(), self.base)

    def commit(self, name):
        (self.root / "content").write_text(name)
        jj(self.root, "commit", "-m", name, snapshot=True)
        return jj(self.root, "log", "--no-graph", "-r", "@-", "-T", "commit_id")

    def prepare(self, rev):
        change = jj(self.root, "log", "--no-graph", "-r", rev, "-T", "change_id")
        name = writer_gc.PREPARED + key([rev, change])
        self.writer.call("update-ref", name, rev)
        return name

    def paused(self):
        writer = self.writer
        old = self.commit("old")
        self.abandoned = self.prepare(old)
        writer.request("build", self.base, old, attempt="lost-race")
        jj(self.root, "new", self.base, snapshot=True)
        jj(self.root, "abandon", old, snapshot=True)
        self.tip = self.commit("winner")
        self.admitted = self.prepare(self.tip)
        op = commit_origin.Operation("a" * 32, "b" * 64, commit_origin.gap("unavailable"))
        writer.request("other", self.base, self.tip, attempt="accepted", origin=op.selected(0, self.tip, self.tip, ["content"], []))
        writer.admit("accepted", lambda *_: {})
        self.assertEqual(writer.admit("lost-race", None)["state"], "stale")
        writer.request("build", self.tip, self.tip, attempt="successor", predecessor="lost-race")
        self.successor = writer.admit("successor", lambda *_: {})
        self.live = self.commit("live")
        self.prepared = self.prepare(self.live)
        writer.request("open", self.tip, self.live, attempt="recorded")
        writer.request("hold", self.tip, self.live, attempt="blocked")
        writer.pending(writer.saved_attempt("blocked"), "blocked", why="checks", reason="retained")
        writer.request("visible", self.base, self.live, attempt="visible-stale")
        writer.admit("visible-stale", None)
        writer.set_mode("paused")
        with writer.ledger() as ledger:
            writer.reconcile(ledger)
        return old

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(sync.run("writer", ["gc", *args]), 0, err.getvalue())
        return json.loads(out.getvalue())

    @cost("tool")
    def test_preview_prune_restore_and_replay_after_lost_acknowledgement(self):
        old = self.paused()
        writer = self.writer
        baseline = writer_recovery.refs(writer)
        archive = self.root.parent / "archive/writer-backups"
        def files():
            return {p.name: p.read_bytes() for p in writer.directory.iterdir() if p.is_file()}
        before = files()
        preview = self.cli("--dry-run", "--keep-days", "0")
        self.assertEqual(files(), before)
        self.assertFalse(archive.exists())
        self.assertEqual(writer_recovery.refs(writer), baseline)
        self.assertEqual(preview["count"], 6)  # a stale attempt has four aliases, its latest record among them
        self.assertEqual(preview["pruned"][self.admitted]["reason"], "admitted")
        self.assertEqual(preview["pruned"][self.abandoned]["reason"], "abandoned")
        self.assertNotIn(self.prepared, preview["pruned"])
        apply = writer.transaction
        def interrupt(operations):
            apply(operations)
            raise InterruptedError("lost reply")
        with mock.patch.object(Authority, "transaction", lambda self, lines: interrupt(lines)):
            with self.assertRaises(InterruptedError):
                writer_gc.collect(writer, sync.STATE, keep_days=0)
        replay = self.cli("--keep-days", "0")
        self.assertEqual(replay["pruned"], preview["pruned"])
        self.assertEqual(self.cli("--keep-days", "0"), replay)
        kept = {name: oid for name, oid in baseline.items() if name not in replay["pruned"]}
        self.assertEqual(writer_recovery.refs(writer), kept)
        self.assertEqual(writer_recovery.verify_backup(writer, replay["backup"]["path"])[2], baseline)
        self.assertEqual(writer.admit("lost-race", None), self.successor)
        with self.assertRaisesRegex(WriterError, "different frozen inputs"):
            writer.request("other", self.tip, self.live, attempt="lost-race")
        after = self.root.parent / "post-retention"
        writer_recovery.backup(writer, after)
        self.assertEqual(writer_recovery.verify_backup(writer, after)[2], kept)
        self.assertLess((after / "refs.bundle").stat().st_size,
                        (Path(replay["backup"]["path"]) / "refs.bundle").stat().st_size)
        fresh = self.root.parent / "restored"
        subprocess.run(["git", "init", "-q", str(fresh)], check=True)
        recovered = Authority(fresh)
        with mock.patch.dict(os.environ, {"ITL_ORIGINALS_HOME": str(fresh.parent / "cold-archive")}):
            self.assertEqual(writer_recovery.restore(recovered, after)["state"], "restored-paused")
        self.assertEqual(writer_recovery.refs(recovered), kept)
        self.assertEqual(recovered.admit("lost-race", None), self.successor)
        self.assertEqual(recovered.saved_attempt("blocked")["candidate"], self.live)
        self.assertEqual(recovered.saved_attempt("recorded")["candidate"], self.live)
        self.assertEqual(recovered.ref(LINE), self.tip)
        # The chain is whole. Whoever had asked is at work elsewhere, if at all.
        before = writer.record.read()
        self.assertEqual(recovered.record.read(), before)
        self.assertEqual([r["origin"]["candidate"] for r in before["records"] if "origin" in r], [self.tip])
        self.assertEqual([r["data"]["attempt"] for r in before["open"]], ["recorded"])
        self.assertEqual(recovered.record.tend(), 0)
        recovered.set_mode("active")
        self.assertEqual(recovered.record.tend(), 1)
        self.assertEqual(recovered.record.read(before["head"])["records"][0]["data"]["evidence"], "restored")
        self.assertNotEqual(recovered.command("cat-file", "-e", old).returncode, 0)

    @cost("tool")
    def test_retention_clock_requires_pause_and_keeps_visible_workspace_ancestry(self):
        writer = self.writer
        old = self.paused()
        with mock.patch("factory.services.writer_gc.time.time", return_value=1000000):
            self.assertEqual(self.cli()["count"], 0)
            self.assertEqual(self.cli("--dry-run")["count"], 0)
        with mock.patch("factory.services.writer_gc.time.time", return_value=1000000 + 7 * 86400):
            self.assertEqual(self.cli("--dry-run")["count"], 6)
        writer.set_mode("active")
        self.assertEqual(self.cli("--dry-run", "--keep-days", "0")["count"], 6)
        with self.assertRaisesRegex(WriterError, "pause the local writer"):
            writer_gc.collect(writer, sync.STATE, keep_days=0)
        jj(self.root, "workspace", "add", "--name", "active", "-r", old, str(self.root.parent / "active"), snapshot=True)
        after = self.cli("--dry-run", "--keep-days", "0")
        self.assertEqual(set(after["pruned"]), {self.admitted})

    @cost("tool")
    def test_unknown_alias_backup_and_ownership_race(self):
        writer = self.writer
        old = self.paused()
        before = writer_recovery.refs(writer)
        unknown = PREFIX + "candidates/" + self.tip + "/unknown"
        writer.call("update-ref", unknown, old)
        with self.assertRaisesRegex(WriterError, "unknown writer ref"):
            writer_gc.collect(writer, sync.STATE, keep_days=0)
        writer.call("update-ref", "-d", unknown, old)
        alias = PREFIX + "candidates/" + old + "/" + key("lost-race")
        writer.call("update-ref", "-d", alias, before[alias])
        with self.assertRaisesRegex(WriterError, "missing or inconsistent writer alias"):
            writer_gc.collect(writer, sync.STATE, keep_days=0)
        writer.call("update-ref", alias, before[alias])
        latest = writer_gc.ENDED + key("lost-race")
        with self.assertRaisesRegex(WriterError, "lost its ending ref"):
            writer_gc.descriptors(writer, {ref: oid for ref, oid in before.items() if ref != latest})
        with mock.patch.object(writer_recovery, "verify_backup", side_effect=WriterError("damaged backup")):
            with self.assertRaisesRegex(WriterError, "damaged backup"):
                writer_gc.collect(writer, sync.STATE, keep_days=0)
        self.assertEqual(writer_recovery.refs(writer), before)
        verify = writer_recovery.verify_backup
        def late(*args):
            verified = verify(*args)
            with writer.ledger() as ledger:
                ledger.issue("retention-test", "still-due", "ReadPending", "read/old",
                             {"candidate": old}, ["review"])
            return verified
        with mock.patch.object(writer_recovery, "verify_backup", side_effect=late):
            with self.assertRaisesRegex(WriterError, "selection changed"):
                writer_gc.collect(writer, sync.STATE, keep_days=0)
        self.assertEqual(writer_recovery.refs(writer), before)
        self.assertEqual(self.cli("--dry-run", "--keep-days", "0")["count"], 1)
