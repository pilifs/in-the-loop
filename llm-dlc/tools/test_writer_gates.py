"""Failure and rewrite controls for the writer line's review and finish gates."""
from pathlib import Path
import contextlib
import io
from factory.older import sync
import subprocess
import sys
import unittest
from unittest import mock

from factory.briefs import brief_queue
from factory.landing import commit_writer
from factory.landing import landing
from factory.briefs import queue_order
from factory.briefs import queue_state
import run_common
from factory.briefs import single_run
from factory.older.sync_commands import writer
from factory.older.sync_commands.writer import check_owners
import test_commit_writer
from factory.briefs import writer_runs
from factory.landing import writer_workspace

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


CASE = "briefs/accepted/proof-backlog-stages-2-3.md"


def reviewed_landing(case, fixture, texts):
    """Use the real scoped landing, race it with a line edit, then lose the answer."""
    f = fixture
    base, line, review, comparison = texts
    common = f.commit("Initial brief", {CASE: base})
    launched = f.commit("Record launch", {CASE: line})
    moved = f.commit("Advance the line", {"independent": "unchanged by the review"})
    f.jj("new", launched)
    f.send("line", launched)
    folder = f.root.parent / "shared"
    f.jj("workspace", "add", "--name", "shared", "-r", common, str(folder))
    (folder / CASE).write_text(review)
    writer_workspace.jj(folder, "commit", "-m", "Review", snapshot=True)
    head, = run_common.working_parents(folder)
    run = single_run.Run(f.root, "domain")
    run.update(workspace="shared", memberGeneration=3, legs=[{}])
    owner = {"name": "reviewed", "state": "final", "runs": {"domain": "domain", "review": "fixer"},
             "generation": 3, "finalNote": {"status": "ok", "head": [head]}}
    waiting = {**queue_state.new_entry("next"), "generation": 7,
               "problem": "domain-start: " + landing.unlanded_workspace("shared")}
    data = {"entries": [owner, waiting], "defaults": {"workspace": "shared", "setup": "none", "review": "none"}}
    seen = []
    original = writer.Evidence.evaluate

    def race(check, request, satisfied):
        if request["submission"].startswith("land/"):
            seen.append(request)
            if len(seen) == 1:
                f.send("advance", moved, expected=launched)
        return original(check, request, satisfied)

    def land():
        return writer_workspace.land(run, "shared", None, f.authority, attempts=3)

    with (mock.patch.object(queue_state, "read", return_value=data),
          mock.patch.object(run_common, "nested_run_refusal", return_value=None)):
        blocked = ("domain-start", "shared", waiting["problem"])
        case.assertFalse(landing.start_obstruction_cleared(f.root, *blocked))
        with writer_workspace.queue_landing(f.root, {**owner, "finalNote": {"status": "ok", "head": [common]}}):
            with case.assertRaisesRegex(run_common.Problem, "no longer matches"):
                land()
        with writer_workspace.queue_landing(f.root, owner), mock.patch.object(writer.Evidence, "evaluate", race):
            initial = writer_workspace.refresh
            with mock.patch.object(writer_workspace, "refresh") as refresh:

                def lose_reply(authority):
                    if seen and authority.receipt(seen[-1]["submission"]):
                        raise InterruptedError("lost reply")
                    return initial(authority)

                refresh.side_effect = lose_reply
                with case.assertRaisesRegex(run_common.Problem, "lost reply"):
                    land()
            receipt = f.authority.receipt(seen[-1]["submission"])
            case.assertEqual(land()["receipt"], receipt["descriptor"])
            case.assertEqual(land()["receipt"], receipt["descriptor"])
        case.assertEqual(len(seen), 2)
        case.assertEqual(receipt["parents"], [moved, head])
        case.assertEqual(receipt["predecessor"], seen[0]["attempt"])
        case.assertEqual(f.authority.call("cat-file", "blob", receipt["after"] + ":" + CASE).decode(), comparison)
        case.assertTrue(landing.start_obstruction_cleared(f.root, *blocked))
        case.assertEqual((waiting["generation"], owner["finalNote"]["head"]), (7, [head]))
        case.assertEqual(run_common.working_parents(folder), [head])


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

        def advance(_):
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
            one = writer_runs.finish(f.authority, f.root, True, advance)
            self.assertEqual(one["failedAt"], "checkpoint")
            two = writer_runs.finish(f.authority, f.root, "product", advance)
            self.assertEqual(two["logNotCommitted"], "stale")
            three = writer_runs.finish(f.authority, f.root, True, self.fail)
            self.assertEqual(three["receipt"]["run"], "fixer")
            self.assertEqual(writer_runs.finish(f.authority, f.root, "fixer", self.fail), three)
            journal.assert_called_once()
            self.assertEqual(calls, ["land", "checkpoint", "cleanup"])

    @cost("tool")
    def test_a_bare_finish_needs_exactly_one_stopped_run_among_the_workspaces(self):
        entries = [{"name": name, "state": "domain", "runs": {"domain": name}, "done": ["domain-start"],
                    "settings": {"workspace": name + "-ws"}} for name in ("one", "two")]
        states = dict.fromkeys(("one", "two"), "stopped")
        with (mock.patch.object(queue_state, "read", return_value={"entries": entries}),
              mock.patch.object(brief_queue, "run_state", lambda root, run: states[run])):
            with self.assertRaisesRegex(run_common.Problem, "next --finished RUN"):
                writer_runs.finish(self.f.authority, self.f.root, True, self.fail)
            states["one"] = "running"
            self.assertEqual(writer_runs.finish(self.f.authority, self.f.root, True, lambda chosen: {"run": chosen["run"]}), {"run": "two"})

    @cost("tool")
    def test_retrying_a_domain_finish_by_its_run_name_never_finishes_the_review(self):
        entry = {"name": "product", "state": "domain", "runs": {"domain": "product"}, "done": ["domain-start"]}

        def start_review(selection):
            self.assertEqual(selection["run"], "product")
            entry["state"] = "review"
            entry["runs"]["review"] = "product-review"
            entry["done"].append("review-start")
            return {"started": "product-review"}

        with mock.patch.object(queue_state, "read", return_value={"entries": [entry]}):
            first = writer_runs.finish(self.f.authority, self.f.root, "product", start_review)
            again = writer_runs.finish(self.f.authority, self.f.root, "product", self.fail)
            self.assertEqual(again["receipt"], first["receipt"])
            self.assertEqual(again["alreadyFinished"], "product")

    @cost("tool")
    def test_exact_review_head_lands_once_and_clears_only_the_workspace_obstruction(self):
        from factory.briefs import durable_brief
        from test_durable_brief import _sample_doc

        base = _sample_doc()
        launch, _ = durable_brief.deliver_event(base, {
            "eventId": "launch", "kind": "run-recorded", "at": "2026-12-15T16:08:27Z",
            "payload": {"phase": "review", "runId": "review", "status": "started"}})
        args = ("review", "Checked", "2026-12-15T16:15:49Z")
        reviewed, _ = durable_brief.add_review_notes(base, *args)
        expected, _ = durable_brief.add_review_notes(launch, *args)
        reviewed_landing(self, self.f, [doc["raw"] for doc in (base, launch, reviewed, expected)])

    @cost("tool")
    def test_an_interrupted_domain_gives_up_its_turn_only_with_nothing_of_it_left(self):
        f = self.f
        folder = f.root.parent / "shared"
        f.jj("workspace", "add", "--name", "shared", "-r", f.base, str(folder))
        run = single_run.Run(f.root, "domain")
        active = {"name": "later", "state": "domain", "done": ["domain-start"], "runs": {"domain": run.name}}
        data = {"entries": [queue_state.new_entry("first"), active],
                "defaults": {"setup": "none", "review": "none", "workspace": "shared"}}
        payload = {"run": run.name, "leg": "1", "phase": "domain", "entry": "later",
                   "memberGeneration": 0, "parent": f.base}
        with f.authority.ledger() as ledger:
            ledger.issue("test-repository", "intent", "ContinueRun", "run/domain", payload, [])
            ledger.answer("intent", "started", {})
        run.update(session="session", workspace="shared", folder=str(folder), startRevision=f.base,
                   launchIntent="intent", memberGeneration=0, legs=[{}], stopAsked={"now": True, "leg": 1},
                   loop={"ended": "now", "status": 130, "launchIntent": "intent"})

        def mark():
            return brief_queue.parkable(f.root, active)

        self.assertIsNone(mark())  # no terminal receipt
        with mock.patch.object(writer_runs, "release_host_budget"):
            writer_runs.ended(f.authority, run, "intent", 130)
        self.assertFalse(writer_runs.confirmed_stop(f.authority, run, {**active, "generation": 1}))
        with mock.patch.object(writer_runs, "_live_controller_pid", return_value=1234):
            self.assertIsNone(mark())
        with mock.patch.object(writer_runs, "_loop_lock_held", return_value=True):
            self.assertIsNone(mark())
        (folder / "lib/a.txt").write_text("unfinished")
        self.assertIsNone(mark())
        (folder / "lib/a.txt").write_text("one\n")
        with mock.patch.object(landing, "merged_in", return_value=False):
            self.assertIsNone(mark())
        self.assertEqual(queue_order.named(data)["current"], "later", "it began, so it keeps its turn until it is moved back")
        active["parked"] = mark()
        self.assertEqual(queue_order.named(data)["current"], "first")
        self.assertEqual(active["done"], ["domain-start"])
        self.assertIn("waits behind first", writer_runs._out_of_turn(data, active, run, "domain"))
        data["entries"][0]["state"] = "done"
        self.assertIsNone(writer_runs._out_of_turn(data, active, run, "domain"))
        self.assertEqual(brief_queue.taken_up(f.root, active), "domain", "the mark stays until the run is continued")
        self.assertIn("parked", active)

    @cost("tool")
    def test_an_unused_reviewed_domain_gives_up_its_workspace_after_another_brief_advanced_the_line(self):
        from types import SimpleNamespace
        from factory.landing import writer_workspace

        f = self.f
        run = single_run.Run(f.root, "paused")
        folder = f.root.parent / "shared"
        later = f.commit("Other tenant", {"other": "landed"})
        f.send("other", later)
        private = f.commit("Unlanded work\n\nLLM-Trace: original")
        f.jj("new", later)
        f.jj("workspace", "add", "--name", "shared", "-r", later, str(folder))
        entry = {"name": "paused", "state": "domain", "done": ["domain-start"], "runs": {"domain": run.name}}
        data = {"entries": [queue_state.new_entry("next"), entry],
                "defaults": {"setup": "none", "workspace": "shared", "review": "auto"}}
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
            self.assertIsNone(brief_queue.parkable(f.root, entry))
        # A private commit by this session still counts after another checkout took its place.
        pin = commit_writer.PREFIX + "prepared/fixture"
        f.authority.call("update-ref", pin, private)
        self.assertIsNone(brief_queue.parkable(f.root, entry))
        f.authority.call("update-ref", "-d", pin, private)
        with mock.patch.object(queue_state, "read", return_value=data):
            self.assertEqual(writer_workspace.review_owner(f.root, "shared")["domain"], run.name)
            entry["parked"] = brief_queue.parkable(f.root, entry)
            self.assertIsNone(writer_workspace.review_owner(f.root, "shared"))
            self.assertEqual(entry["done"], ["domain-start"])
            data["entries"][0]["state"] = "done"
            self.assertEqual(brief_queue.taken_up(f.root, entry), run.name)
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
    def test_handover_finishes_only_its_selected_leg_and_a_later_leg_has_its_own_receipt(self):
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

        def advance(_):
            entry.update(state="done", done=["domain-start", "domain-land", "checkpoint", "cleanup"])
            return {"done": ["product"]}

        with mock.patch.object(queue_state, "read", return_value=state):
            select("first")
            with self.assertRaises(InterruptedError):
                writer_runs.finish(f.authority, f.root, "product", interrupted)
            first = writer_runs.finish(f.authority, f.root, False, advance, carry=carried)
            entry.update(state="domain", done=["domain-start"])
            select("second")
            with self.assertRaisesRegex(run_common.Problem, "handover"):
                writer_runs.finish(f.authority, f.root, False, self.fail, carry=carried)
            second = writer_runs.finish(f.authority, f.root, "worker", advance)
            self.assertNotEqual(first["receipt"]["id"], second["receipt"]["id"])

    @cost("tool")
    def test_admission_survives_interrupted_refresh_and_replay_updates_only_the_checkout(self):
        from factory.landing import writer_workspace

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
