"""Exercise the public cutover barrier, explicit selections and early refusal on disposable repositories."""

import contextlib
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import unittest
from types import SimpleNamespace
from unittest import mock

import checkpoint
from commit_writer import LINE, WriterError
import queue_state
import single_run
import sync
from sync_commands.writer import submit
from test_writer_workflows import Outage
import writer_commit
import writer_effects
import writer_polls
import writer_runs
import writer_workspace

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Cutover(unittest.TestCase):
    @cost("tool")
    def test_an_older_site_worker_cannot_regress_the_visible_release_and_a_fresh_clone_reads_the_tag(self):
        from commit_writer import Authority
        import writer_projections

        host = Outage(self)
        receipts = host.land_two()
        events = []
        for landing, _ in receipts:
            sha = landing["after"]
            code, out, err = host.fixture.run_release("--rev", sha)
            self.assertEqual(code, 0, err + out)
            with host.authority.ledger() as ledger:
                events.append(next(e for e in ledger.lookup(commit=sha) if e["kind"] == "MainAdvanced"))
        current = writer_projections.site(host.authority, events[-1])
        self.assertEqual(writer_projections.site(host.authority, events[0])["state"], "superseded")
        with self.assertRaisesRegex(WriterError, "promotion tag"):
            writer_projections.site(host.authority, {**events[0], "tag": events[-1]["tag"]})
        self.assertEqual(writer_projections.visible_site(host.authority), current)
        fresh = host.root.parent / "cold-site"
        subprocess.run(
            ["git", "clone", "--quiet", "--branch", "main", str(host.fixture.remote), str(fresh)], check=True
        )
        public = writer_projections.visible_site(Authority(fresh))
        self.assertEqual(public["revision"], current["revision"])
        self.assertEqual(public["inventory"], current["inventory"])

    @cost("tool")
    def test_paused_baseline_imports_earlier_notification_and_preserves_the_authored_brief(self):
        host = Outage(self, baseline_files={"brief.md": "Selected by the operator\n"}, initialize=False)
        directory = (host.root / queue_state.QUEUE).parent
        directory.mkdir(exist_ok=True, parents=True)
        token = "old-observation"
        prior = {"job": "case-proof", "reason": "stuck", "level": "action", "source": "collector"}
        state = {
            "entries": [{"name": "one", "copy": "brief.md", "source": "brief.md", "state": "queued", "done": []}],
            "watchSaid": json.dumps({"jobActions": {token: prior}}),
        }
        (host.root / queue_state.QUEUE).write_text(json.dumps(state))

        def cli(*arguments):
            with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
                code = sync.run("writer", list(arguments))
                self.assertEqual(code, 0, err.getvalue())
            return json.loads(out.getvalue())

        installed = cli("init", "--base", host.base, "--repository", "cutover-demo")
        self.assertEqual(installed["mode"]["mode"], "paused")
        self.assertEqual(cli("init", "--base", host.base)["import"], installed["import"])
        self.assertEqual(writer_effects.work(host.authority, "notify", self.fail), [])
        (host.root / "brief.md").write_text("Changed after initial authorization\n")
        loaded = writer_runs.brief_at(host.authority, host.root, state["entries"][0], 0)
        self.assertEqual(loaded["digest"], hashlib.sha256(b"Selected by the operator\n").hexdigest())
        with host.authority.ledger() as ledger:
            self.assertEqual(ledger.status(), [])
            self.assertEqual(
                ledger.db.execute("SELECT count(*) FROM events WHERE kind='JobActionObserved'").fetchone()[0], 1
            )
            self.assertEqual(writer_polls.mode(ledger)["authority"], "watcher-only")
        cli("activate", "--version", "1")
        landed = host.producer("after-cutover", host.base)[1]
        cli("pause")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(sync.run("writer", ["activate", "--version", "2"]), 1)
        self.assertEqual(cli("activate", "--version", "1")["tip"], landed["after"])
        self.assertEqual(
            subprocess.check_output(["git", "-C", str(host.root), "rev-parse", LINE], text=True).strip(),
            landed["after"],
        )

    @cost("tool")
    def test_limits_are_scoped_and_an_old_preparation_cannot_launch_after_reselection(self):
        host = Outage(self)
        oversized = host.root / "oversized"
        oversized.write_bytes(b"x" * 129)
        boundary = host.root / "boundary"
        boundary.write_bytes(b"x" * 128)
        with mock.patch.object(checkpoint, "MAX_BLOB", 128):
            writer_commit.check_sizes(host.authority, ["boundary"])
            with self.assertRaisesRegex(WriterError, "129 bytes"):
                writer_commit.check_sizes(host.authority, ["oversized"])
        long = writer_workspace.generated_subject("Merge", "one very long case " * 10)
        self.assertTrue(long.startswith("Merge "))
        self.assertLessEqual(len(long), 72)
        run = single_run.Run(host.root, "selected")
        args = SimpleNamespace(
            leg_id=None, queue_record=None, brief=None, start_revision=host.base, prompt="Use my exact parent"
        )
        original = writer_runs.register(host.authority, sync.services(), run, args)
        later = host.fixture.commit("Admit an unrelated change", {"next": "present"})
        self.assertEqual(submit(sync.services(), host.authority, "later", host.base, later)["state"], "accepted")
        with host.authority.ledger() as ledger:
            self.assertIsNone(writer_runs.blocked(host.authority, ledger, run, original))
        writer_runs.select_parent(sync.services(), host.authority, run.name, 0, later)
        with self.assertRaisesRegex(WriterError, "selected parent"):
            writer_runs.reserve(host.authority, run, original)
        args.start_revision = None
        replacement = writer_runs.register(host.authority, sync.services(), run, args)
        self.assertNotEqual(replacement["id"], original["id"])
        self.assertTrue(writer_runs.reserve(host.authority, run, replacement))
        self.assertFalse(writer_runs.reserve(host.authority, run, replacement))
        self.assertEqual(
            subprocess.check_output(["git", "-C", str(host.root), "rev-parse", LINE], text=True).strip(), later
        )


if __name__ == "__main__":
    unittest.main()
