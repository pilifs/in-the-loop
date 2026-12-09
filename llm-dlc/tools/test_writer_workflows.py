"""Exercise ordinary scoped commits, watcher landing and producer loss in an isolated repository."""
import contextlib
import gzip
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
import unittest
from unittest import mock

import artifacts
import commit_writer
from capture_store import CaptureStore
import landing
import run_common
import sync
import test_promotion
from test_promotion_records import paths
import writer_workspace
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Outage:
    def __init__(self, case, baseline_files=None, *, checkpoint_baseline=True):
        self.case = case
        self.fixture = test_promotion.Writer()
        self.fixture.setUp()
        case.addCleanup(self.fixture.tearDown)
        case.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root
        # This fixture's destinations are the local bare repository, folder CDN and directory archive.
        for patch in (mock.patch.object(sync, "person_at_terminal", return_value=True),
                      mock.patch.object(sync, "fetch_log", lambda url: gzip.decompress(
                          (self.fixture.cdn / url.removeprefix(sync.CDN_BASE + "/")).read_bytes()))):
            patch.start()
            case.addCleanup(patch.stop)
        if baseline_files:
            original=self.fixture.jj
            with mock.patch.object(self.fixture,"jj",lambda *args:original("--config","snapshot.max-new-file-size=100MiB",*args)):
                self.fixture.commit("Install the rehearsal inputs", baseline_files)
            if checkpoint_baseline:
                self.fixture.checkpointed()
        self.authority = commit_writer.Authority(self.root)
        self.base = run_common.working_parents(self.root)[0]
        self.authority.initialize(self.base, "recovery-rehearsal")
        self.timings = {}

    def stage(self, operation, task):
        start = time.monotonic()
        result = task()
        self.timings[operation] = round(time.monotonic() - start, 6)
        return result

    def producer(self, name, parent):
        folder = self.root.parent / name
        self.fixture.jj("workspace", "add", "--name", name, "-r", parent, str(folder))
        sid = "evidence-" + name
        source = self.root.parent / (sid + ".jsonl")
        source.write_text(json.dumps({"type": "user", "timestamp": "2026-12-09T12:00:00Z",
                                      "message": {"role": "user", "content": "Record " + name}}) + "\n")
        relative = name + ".txt"
        (folder / relative).write_text(name + "\n")
        (folder / "unrelated.txt").write_text("another edit\n")
        out, err = io.StringIO(), io.StringIO()
        with contextlib.ExitStack() as stack:
            for k, v in paths(folder).items():
                stack.enter_context(mock.patch.object(sync, k, v))
            for k, v in {"session_transcripts": [source], "running_session": sid, "own_transcript": True,
                         "running_transcript": None, "transcript_of": source}.items():
                stack.enter_context(mock.patch.object(sync, k, return_value=v))
            stack.enter_context(contextlib.redirect_stdout(out))
            stack.enter_context(contextlib.redirect_stderr(err))
            result = self.stage("prepare-" + name, lambda: sync.run("commit", ["--only", relative, "-m", "Record " + name]))
        self.case.assertEqual(result, 0, err.getvalue() or out.getvalue())
        self.case.assertIn("in the commit: " + relative, out.getvalue())
        self.case.assertEqual((folder / "unrelated.txt").read_text(), "another edit\n")
        run = run_common.Run(self.root, self.root / "llm-dlc/loop-summaries" / ("single-" + name))
        landed = self.stage("land-" + name, lambda: landing.land(run, name))
        self.case.assertEqual(landed["workspaceView"]["state"], "refreshed", landed)
        self.case.assertEqual(run_common.working_parents(self.root), [landed["commit"]])
        self.case.assertEqual(landing.land(run, name)["receipt"], landed["receipt"])
        receipt = self.authority.receipt(landed["submission"])
        binding, = receipt["evidence"]["bindings"]
        self.case.assertEqual(binding["session"], sid)
        self.case.assertEqual(receipt["producer"], sid)
        self.case.assertNotIn("unrelated.txt", receipt["paths"])
        sha = binding["sha256"]
        payload = CaptureStore().restore(sid, sha, binding["cutId"])[1]
        self.case.assertEqual(hashlib.sha256(payload).hexdigest(), sha)
        return folder, receipt, payload

    def land_two(self):
        folder, first, a = self.producer("first", self.base)
        self.case.assertEqual(self.fixture.run_checkpoint("--rev", first["after"])[0], 0)
        self.case.assertEqual(self.fixture.remote_ref("develop"), first["after"])
        self.case.assertEqual(self.fixture.puts, [])
        _, second, b = self.producer("second", first["after"])
        shutil.rmtree(folder)  # only the first disposable producer, after its durable acceptance
        self.case.assertEqual(self.fixture.puts, [])
        import writer_effects
        private = self.stage("private-transfer", lambda: writer_effects.work(
            self.authority, "private-transfer", writer_effects.transfer, limit=2))
        self.case.assertEqual([row["state"] for row in private], ["done", "done"], private)
        with contextlib.closing(artifacts.Archive()) as archive:
            for receipt, plain in [(first, a), (second, b)]:
                cut, = receipt["evidence"]["bindings"]
                self.case.assertEqual(gzip.decompress(archive.object_path("ordinary", cut["sha256"], "gzip").read_bytes()), plain)
        self.case.assertEqual(self.fixture.checkpointed(), second["after"])
        return [(first, a), (second, b)]


class Workflows(unittest.TestCase):
    @cost("tool")
    def test_watcher_lands_two_scoped_commits_while_the_publisher_is_offline(self):
        rehearsal = Outage(self)
        cuts = rehearsal.land_two()
        with rehearsal.authority.ledger() as ledger:
            self.assertEqual(rehearsal.authority.reconcile(ledger)["indexed"], 0)
            statuses = ledger.status()
            self.assertEqual(sum(row["kind"] == "CommitLanded" for row in statuses), 6)
            self.assertEqual([row["state"] for row in statuses if row["consumer"] == "checkpoint"], ["done", "done"])
        remote = subprocess.check_output(["git", "--git-dir", str(rehearsal.fixture.remote),
                                          "rev-parse", "refs/heads/develop"], text=True).strip()
        self.assertEqual(remote, cuts[-1][0]["after"])
        self.assertTrue(all(cut["state"] == "accepted" for cut, _ in cuts))


if __name__ == "__main__":
    unittest.main()
