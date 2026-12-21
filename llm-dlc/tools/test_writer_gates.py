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
import families
import landing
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
    def test_exact_review_head_lands_once_and_clears_only_the_workspace_obstruction(self):
        import durable_brief
        import maintenance_replay
        from test_durable_brief import _sample_doc

        base = _sample_doc()
        launch, _ = durable_brief.deliver_event(base, {
            "eventId": "launch", "kind": "run-recorded", "at": "2026-12-15T16:08:27Z",
            "payload": {"phase": "review", "runId": "review", "status": "started"}})
        args = ("review", "Checked", "2026-12-15T16:15:49Z")
        reviewed, _ = durable_brief.add_review_notes(base, *args)
        expected, _ = durable_brief.add_review_notes(launch, *args)
        maintenance_replay.reviewed_landing(self, self.f, [doc["raw"] for doc in (base, launch, reviewed, expected)])

    @cost("tool")
    def test_parked_empty_interruption_yields_to_a_previously_blocked_start(self):
        f = self.f
        folder = f.root.parent / "shared"
        f.jj("workspace", "add", "--name", "shared", "-r", f.base, str(folder))
        run = single_run.Run(f.root, "domain")
        active = {"name": "later", "state": "domain", "done": ["domain-start"], "runs": {"domain": run.name}}
        waiting = {**queue_state.new_entry("first"), "problem": "domain-start: " + landing.unlanded_workspace("shared")}
        data = {"entries": [waiting, active], "families": {"active": "later"},
                "defaults": {"setup": "none", "review": "none", "workspace": "shared"}}
        families.park(data, "later", {"landed": "first"}, by="watcher", at="now")
        families.ask_next(data, "first")
        payload = {"run": run.name, "leg": "1", "phase": "domain", "entry": "later",
                   "memberGeneration": 0, "parent": f.base}
        with f.authority.ledger() as ledger:
            ledger.issue("test-repository", "intent", "ContinueRun", "run/domain", payload, [])
            ledger.answer("intent", "started", {})
        run.update(session="session", workspace="shared", folder=str(folder), startRevision=f.base,
                   launchIntent="intent", memberGeneration=0, legs=[{}], stopAsked={"now": True, "leg": 1},
                   loop={"ended": "now", "status": 130, "launchIntent": "intent"})

        def select():
            return families.select(f.root, data, brief_queue, now="now")

        self.assertIsNone(select())  # no terminal receipt
        with mock.patch.object(writer_runs, "release_host_budget"):
            writer_runs.ended(f.authority, run, "intent", 130)
        self.assertFalse(writer_runs.confirmed_stop(f.authority, run, {**active, "generation": 1}))
        with mock.patch.object(writer_runs, "_live_controller_pid", return_value=1234):
            self.assertIsNone(select())
        with mock.patch.object(writer_runs, "_loop_lock_held", return_value=True):
            self.assertIsNone(select())
        (folder / "lib/a.txt").write_text("unfinished")
        self.assertIsNone(select())
        (folder / "lib/a.txt").write_text("one\n")
        with mock.patch.object(landing, "merged_in", return_value=False):
            self.assertIsNone(select())
            self.assertEqual(families.stand(f.root, data, waiting, brief_queue), "person")
        self.assertEqual(families.stand(f.root, data, waiting, brief_queue), "startable")
        other = {**waiting, "problem": "domain-start: invalid settings"}
        self.assertEqual(families.stand(f.root, data, other, brief_queue), "person")
        self.assertEqual(select()["to"], "first")
        self.assertEqual(brief_queue.lane(data), [waiting])
        self.assertEqual(active["done"], ["domain-start"])
        self.assertIn("parked", writer_runs._parked_restart(data, active, run, "domain"))
        families.unpark(data, "later")
        self.assertIn("parked", writer_runs._parked_restart(data, active, run, "domain"))
        data["families"]["active"] = "later"
        self.assertIsNone(writer_runs._parked_restart(data, active, run, "domain"))
        self.assertEqual(families.stand(f.root, data, active, brief_queue), "landing")

    @cost("tool")
    def test_unused_reviewed_domain_can_yield_after_another_tenant_advanced_the_line(self):
        from types import SimpleNamespace
        import writer_workspace

        f = self.f
        run = single_run.Run(f.root, "paused")
        folder = f.root.parent / "shared"
        later = f.commit("Other tenant", {"other": "landed"})
        f.send("other", later)
        private = f.commit("Unlanded work\n\nLLM-Trace: original")
        f.jj("new", later)
        f.jj("workspace", "add", "--name", "shared", "-r", later, str(folder))
        entry = {"name": "paused", "state": "domain", "done": ["domain-start"], "runs": {"domain": run.name}}
        data = {"entries": [entry, queue_state.new_entry("next")], "families": {"active": "paused"},
                "defaults": {"setup": "none", "workspace": "shared", "review": "auto"}}
        families.park(data, "paused", {"landed": "next"}, by="watcher", at="now")
        queue = {"entry": "paused", "phase": "domain", "watcherLanding": True}
        payload = {**queue, "run": run.name, "leg": "1", "memberGeneration": 0, "parent": f.base}
        with f.authority.ledger() as ledger:
            ledger.issue("test-repository", "intent", "ContinueRun", "run/paused", payload, [])
            ledger.answer("intent", "started", {})
        run.update(session="original", workspace="shared", folder=str(folder), startRevision=f.base,
                   queue=queue, launchIntent="intent", memberGeneration=0, legs=[{}], stopAsked={"now": True, "leg": 1},
                   loop={"ended": "now", "status": 130, "launchIntent": "intent"})
        with mock.patch.object(writer_runs, "release_host_budget"):
            writer_runs.ended(f.authority, run, "intent", 130)
        with mock.patch.object(brief_queue, "review_launch_state", return_value="launching"):
            self.assertIsNone(families.select(f.root, data, brief_queue, now="now"))
        # A private commit by this session still counts after another checkout took its place.
        pin = commit_writer.PREFIX + "prepared/fixture"
        f.authority.call("update-ref", pin, private)
        self.assertIsNone(families.select(f.root, data, brief_queue, now="now"))
        f.authority.call("update-ref", "-d", pin, private)
        with mock.patch.object(queue_state, "read", return_value=data):
            self.assertEqual(writer_workspace.review_owner(f.root, "shared")["domain"], run.name)
            self.assertEqual(families.select(f.root, data, brief_queue, now="now")["to"], "next")
            self.assertIsNone(writer_workspace.review_owner(f.root, "shared"))
            self.assertEqual(entry["done"], ["domain-start"])
            families.unpark(data, "paused")
            data["families"]["active"] = "paused"
            self.assertEqual(brief_queue.step(f.root, data, entry, {}, "review-start", True)["stopped"], run.name)
            self.assertEqual(writer_workspace.review_owner(f.root, "shared")["domain"], run.name)
            ticket = writer_runs.register(f.authority, sync.services(), run, SimpleNamespace())
            self.assertEqual(ticket["payload"]["parent"], later)
            self.assertNotIn("privateHead", ticket["payload"])
            self.assertEqual(run.read()["session"], "original")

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
