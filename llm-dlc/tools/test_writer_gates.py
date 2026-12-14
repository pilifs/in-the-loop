"""Failure and rewrite controls for the writer line's review and finish gates."""
from pathlib import Path
import contextlib
import io
import sync
import subprocess
import sys
import unittest
from unittest import mock

import brief_queue
import commit_writer
import queue_state
import run_common
import single_run
from sync_commands.writer import check_owners
import test_commit_writer
import writer_runs

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


@cost("tool")
class Gates(unittest.TestCase):
    def setUp(self):
        f = self.f = test_commit_writer.Writer()
        f.setUp()
        self.addCleanup(f.tearDown)
        self.addCleanup(f.doCleanups)
        line = subprocess.check_output(["git", "rev-parse", commit_writer.LINE], cwd=f.root, text=True)
        self.assertEqual(line.strip(), f.base)

    @cost("tool")
    def test_review_ownership_follows_describe_rebase_and_squash_without_claiming_the_base(self):
        f = self.f
        owner = {"workspace": "private", "domain": "domain", "generation": 3, "entry": "product"}
        private = f.commit("Private", {"private": "private"})
        f.authority.request("review", f.base, private, phase=owner)

        def refused(base):
            actual = f.jj("log", "--no-graph", "-r", "@-", "-T", "commit_id")
            with self.assertRaisesRegex(commit_writer.WriterError, "reserved"):
                check_owners(f.authority, base, actual)
            check_owners(f.authority, base, actual, owner)
            with self.assertRaisesRegex(commit_writer.WriterError, "reserved"):
                check_owners(f.authority, base, actual, {**owner, "generation": 4})
            return actual

        f.jj("describe", "-r", "@-", "-m", "Renamed")
        renamed = refused(f.base)
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(sync.run("writer", ["submit", "--submission", "rewrite", "--expected", f.base,
                                                  "--rev", renamed]), 1)
        self.assertIn("reserved", err.getvalue())
        f.jj("new", f.base)
        other = f.commit("Independent", {"maintenance": "maintenance"})
        self.assertEqual(f.send("maintenance", other)["state"], "accepted")
        f.jj("new", renamed)
        f.jj("rebase", "-s", "@-", "-d", other)
        refused(other)
        f.jj("new", "--insert-before", "@-")
        (f.root / "prior").write_text("prior")
        f.jj("describe", "-m", "Prior")
        f.jj("new", "description(exact:\"Renamed\\n\")")
        f.jj("squash", "-r", "@-", "-m", "Combined")
        refused(other)

    @cost("tool")
    def test_bare_and_named_finish_resume_checkpoint_then_journal_without_relanding(self):
        f = self.f
        entry = {"name": "product", "state": "review", "runs": {"domain": "domain", "review": "fixer"},
                 "generation": 3, "done": ["domain-start", "review-start"]}
        state = {"entries": [entry]}
        calls = []

        def advance():
            if "domain-land" not in entry["done"]:
                calls.append("land")
                entry["done"].append("domain-land")
                return {"failedAt": "checkpoint"}
            calls.extend(["checkpoint", "cleanup"])
            entry["done"].extend(["checkpoint", "cleanup"])
            entry["state"] = "done"
            return {"done": ["product"], "logNotCommitted": "stale"}

        with (mock.patch.object(queue_state, "read", return_value=state),
              mock.patch.object(brief_queue, "run_state", return_value="stopped"),
              mock.patch.object(brief_queue, "commit_log") as journal):
            self.assertEqual(brief_queue.finished_entry(f.root, state, [entry], "product"), "product")
            one = writer_runs.finish(f.authority, f.root, True, None, advance)
            self.assertEqual(one["failedAt"], "checkpoint")
            two = writer_runs.finish(f.authority, f.root, "product", None, advance)
            self.assertEqual(two["logNotCommitted"], "stale")
            three = writer_runs.finish(f.authority, f.root, True, None, self.fail)
            self.assertEqual(three["receipt"]["run"], "fixer")
            self.assertEqual(writer_runs.finish(f.authority, f.root, "fixer", None, self.fail), three)
            journal.assert_called_once()
            self.assertEqual(calls, ["land", "checkpoint", "cleanup"])
            whole = {"name": "whole", "wholeBrief": True, "state": "domain", "runs": {"domain": "whole-run"},
                     "generation": 1, "done": ["domain-start"]}
            state["entries"].append(whole)

            def finish_whole():
                whole["state"] = "done"
                return {"done": ["whole"], "logNotCommitted": "stale"}

            first_whole = writer_runs.finish(f.authority, f.root, "whole-run", None, finish_whole)
            self.assertEqual(first_whole["logNotCommitted"], "stale")
            done_whole = writer_runs.finish(f.authority, f.root, True, None, self.fail)
            self.assertEqual(done_whole["receipt"]["run"], "whole-run")
            self.assertEqual(journal.call_count, 2)

    @cost("tool")
    def test_dead_domain_must_match_the_selected_controller_and_have_a_free_loop_lock(self):
        import fcntl

        f = self.f
        run = single_run.Run(f.root, "domain")
        payload = {"run": "domain", "leg": "leg", "phase": "domain", "entry": "product", "memberGeneration": 3,
                   "parent": f.base}
        entry = {"name": "product", "state": "domain", "runs": {"domain": "domain"}, "generation": 3,
                 "done": ["domain-start"]}
        with f.authority.ledger() as ledger:
            ledger.issue("test-repository", "intent", "ContinueRun", "run/domain", payload, [])
            ledger.answer("intent", "launching", {})
        loop = {"pid": 99999999, "processIdentity": {"startTicks": 123}, "launchIntent": "different"}
        run.update(session="session", launchIntent="intent", loop=loop)
        writer_runs.started(f.authority, run, "intent", loop["pid"])
        with self.assertRaisesRegex(commit_writer.WriterError, "uncertain"):
            writer_runs.reconcile_domain(f.authority, run, entry)
        run.update(loop={**loop, "launchIntent": "intent"})
        with (run.dir / "lock").open("a") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            with self.assertRaisesRegex(commit_writer.WriterError, "still active"):
                writer_runs.reconcile_domain(f.authority, run, entry)
        f.jj("workspace", "add", "--name", "reviewed", "-r", f.base, str(f.root.parent / "reviewed"))
        run.update(workspace="reviewed", startRevision=f.base)
        with mock.patch.object(brief_queue, "log"):
            self.assertIsNone(brief_queue._start_review_step(f.root, {"entries": [entry]}, entry, {}, True))
        self.assertEqual(entry["reviewNote"]["status"], "skipped")
        self.assertEqual(entry["reviewNote"]["head"], [f.base])
        with f.authority.ledger() as ledger:
            self.assertEqual(ledger.command("intent")["answer"]["id"], run.read()["endedLegReceipt"])

    @cost("tool")
    def test_handover_finishes_only_its_selected_leg_and_next_round_has_its_own_receipt(self):
        f = self.f
        entry = {"name": "product", "state": "domain", "runs": {"domain": "worker"},
                 "generation": 1, "done": ["domain-start"]}
        state = {"entries": [entry]}
        def select(leg):
            with f.authority.ledger() as ledger:
                ledger.issue("test-repository", leg, "ContinueRun", "run/worker", {"leg": leg}, [])
                ledger.answer(leg, "completed", {"id": leg})

        carried = {}
        def interrupted(selection):
            carried.update(selection)
            entry["done"].append("domain-land")
            raise InterruptedError

        def advance():
            entry["state"] = "awaiting"
            return {"awaiting": "round"}

        with mock.patch.object(queue_state, "read", return_value=state):
            select("first")
            with self.assertRaises(InterruptedError):
                writer_runs.finish(f.authority, f.root, "product", None, interrupted, bind=True)
            first = writer_runs.finish(f.authority, f.root, False, None, advance, carry=carried)
            entry.update(state="domain", done=["domain-start"])
            select("second")
            with self.assertRaisesRegex(run_common.Problem, "handover"):
                writer_runs.finish(f.authority, f.root, False, None, self.fail, carry=carried)
            second = writer_runs.finish(f.authority, f.root, "worker", None, advance)
            self.assertNotEqual(first["receipt"]["id"], second["receipt"]["id"])

    @cost("tool")
    def test_admission_survives_interrupted_refresh_and_replay_updates_only_the_checkout(self):
        import writer_workspace

        f = self.f
        incoming = f.commit("Private", {"unlanded": "private"})
        f.jj("new", f.base)
        with mock.patch.object(writer_workspace, "refresh", side_effect=commit_writer.WriterError("interrupted")):
            first = f.cli("land-candidate", incoming)
        self.assertEqual(first["workspaceView"]["state"], "pending")
        self.assertEqual(f.authority.ref(commit_writer.LINE), first["after"])
        self.assertEqual(run_common.working_parents(f.root), [f.base])
        with mock.patch.object(writer_workspace, "merge_candidate", side_effect=self.fail):
            replay = f.cli("land-candidate", incoming)
        self.assertEqual(first["descriptor"], replay["descriptor"])
        self.assertEqual(run_common.working_parents(f.root), [first["after"]])
