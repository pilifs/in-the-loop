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
    def test_rejected_checkpoint_keeps_the_line_and_stopped_poll_independent(self):
        host = Outage(self)
        _, first, _ = host.producer("first", host.base)
        writer_polls.configure(host.authority, "stopped")
        wake = writer_polls.trigger(host.authority, "first", 1, "test-receipt")
        before = host.fixture.remote_ref("develop")
        hook = host.fixture.remote / "hooks/pre-receive"
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
        self.assertEqual(host.fixture.run_checkpoint("--rev", first["after"])[0], 1)
        self.assertEqual(host.fixture.remote_ref("develop"), before)
        _, second, _ = host.producer("second", first["after"])
        self.assertEqual(
            writer_effects.work(host.authority, "poll", lambda e: writer_polls.deliver(host.authority, e))[0]["result"][
                "state"
            ],
            "stopped-or-superseded",
        )
        with host.authority.ledger() as ledger:
            self.assertEqual(ledger.command(wake["id"])["answer"]["mutations"], 0)
            self.assertEqual(
                ledger.db.execute("SELECT count(*) FROM commands WHERE kind='RequestPromotion'").fetchone()[0], 0
            )
        tip = subprocess.check_output(["git", "-C", str(host.root), "rev-parse", LINE], text=True).strip()
        self.assertEqual(tip, second["after"])
        self.assertEqual(host.fixture.puts, [])
        hook.unlink()
        self.assertEqual(host.fixture.run_checkpoint("--rev", first["after"])[0], 0)
        self.assertEqual(host.fixture.remote_ref("develop"), first["after"])

    @cost("tool")
    def test_watcher_wait_and_blocker_events_have_the_same_occurrence_keys_after_reopening(self):
        from test_run_operations import Operations

        host = Outage(self)
        example = Operations("test_action_edges_survive_reopen_and_leave_ordinary_waits_quiet")
        try:
            with mock.patch.object(writer_workspace, "configured", return_value=host.authority):
                example.test_action_edges_survive_reopen_and_leave_ordinary_waits_quiet()
            self.assertEqual(example.observed["falseWaitAlerts"], 0)
            self.assertEqual(example.observed["alertsAfterReopen"], 0)
            self.assertEqual(example.observed["firstBlockerAlerts"], 1)
            with host.authority.ledger() as ledger:
                old = [(f["kind"], f["blocker"]) for f in ledger.lookup() if "blocker" in f]
                self.assertEqual(len([r for r in old if r[0] == "JobActionObserved"]), 3)
                ledger.rebuild()
                self.assertEqual([(f["kind"], f["blocker"]) for f in ledger.lookup() if "blocker" in f], old)
            self.assertEqual(
                subprocess.check_output(["git", "-C", str(host.root), "rev-parse", LINE], text=True).strip(), host.base
            )
        finally:
            example.doCleanups()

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
        import writer_trace

        named = hashlib.sha256(b"historical fixture").hexdigest()
        locator = sync.log_url("legacy-session", named)
        historical = host.fixture.commit(
            "Inspect an older record\n\nLLM-Trace-Log: " + locator, {"legacy.txt": "record"}
        )
        with mock.patch.object(
            sync, "fetch_log", side_effect=AssertionError("a historical lookup contacted the network")
        ):
            (row,) = writer_trace.lookup(sync.services(), historical)["bindings"]
        self.assertEqual((row["historicalLocator"], row["binding"], row["state"]), (locator, named, "pending"))
        self.assertNotIn("publicUrl", row)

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

        self.assertEqual(cli("status")["mode"]["mode"], "uninitialized")
        self.assertEqual(cli("receipt", "unsubmitted")["state"], "unknown")
        self.assertFalse((host.authority.directory / "events.sqlite").exists())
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
        with contextlib.redirect_stdout(io.StringIO()) as selected:
            self.assertEqual(
                sync.run("writer", ["select-parent", "--run", run.name, "--generation", "0", "--rev", later]), 0
            )
        self.assertEqual(json.loads(selected.getvalue())["payload"]["parent"], later)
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
