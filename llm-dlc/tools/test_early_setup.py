"""Real queue state and handoff sequencing with tiny, in-process controllers."""
from __future__ import annotations

import argparse
import contextlib
import functools
import io
import json
import os
from pathlib import Path
import sqlite3
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from factory.briefs import brief_queue as q
from factory.briefs import early_dispatch
from factory.briefs import early_setup
from factory.briefs import queue_history
from factory.briefs import queue_state
from factory.briefs import run_record


RUN_STATE = q.run_state


class Capacity:
    def __init__(self):
        self.active = set()
        self.jobs_by_run = {}

    def limits(self):
        return {"sessions": 4}

    def reserve(self, run, phase, **kwargs):
        self.active.add(run)

    def release(self, run):
        self.active.discard(run)

    def jobs(self, run, ended=None):
        return self.jobs_by_run.get(run, {"outstanding": [], "attempts": {}, "returnedSince": []})


class Advance(unittest.TestCase):
    briefs = "active", "one", "two", "three"

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        # These tests exercise selection, journal replay and ownership. The
        # store's separate crash tests cover the cost of syncing each rename.
        self.enterContext(patch("os.fsync", new=lambda fd: None))
        self.budget = Capacity()
        self.starts, self.actions = [], []
        self.revisions = {}
        self.alive = set()
        for module, method, call in (
            (q, "run_tool", self.controller), (q, "commit", lambda *a, **kw: None),
            (q, "line", lambda root: "a"*40), (q, "landed_bytes", lambda root, path, rev=None: (root/path).read_bytes()),
            (q, "_review_parents", lambda folder: [self.revisions.get(folder, "b"*40)]),
            (q, "run_state", self.run_state), (q, "permits_file", lambda root: root/"permits.json"),
            (q.run_common, "enclosing_loop", lambda *a: None),
            (q.machine_budget, "HostBudget", lambda root: self.budget),
            (q, "onto_line", lambda root, name: name), (q, "prompt_files", lambda *a: ("first", "continue")),
        ):
            self.enterContext(patch.object(module, method, call))
        template = self.root / run_record.SETUP_TEMPLATE
        template.parent.mkdir(parents=True)
        template.write_text("setup template")
        for name in self.briefs:
            path = self.root / f"{name}.md"
            path.write_text(f"# {name}\n")
            q.add(self.root, path, name, over={"earlySetup": "no" if name == "active" else "yes", "session": "new"})

    def run_state(self, root, run, data=None):
        if run in self.alive:
            return "running"
        return "stopped" if run_record.Run(root, run).read().get("session") else "none"

    def controller(self, root, action, run, *args):
        self.actions.append((action, run))
        if action in ("land", "notes"):
            return {"commit": "e"*40, "changed": []}
        self.assertIn(action, ("setup", "start"))
        record = json.loads(args[args.index("--queue-record")+1])
        workspace = args[args.index("--workspace")+1]
        self.starts.append((record["entry"], record["phase"], workspace, run))
        self.alive.add(run)
        folder = self.root / workspace
        folder.mkdir(exist_ok=True)
        owner = run_record.Run(root, run)
        setup = {"record": q.single_run.setup_record(record["entry"]+".md")} if action == "setup" else {}
        owner.update(queue=record, setup=setup, session=f"fixture-{run}", workspace=workspace,
                     folder=str(folder), legs=[{}], loop={})
        return {"session": f"fixture-{run}", "model": "setup"}

    def ended(self, run):
        self.alive.remove(run)
        record = run_record.Run(self.root, run)
        record.update(loop={"ended": "2026-12-15T09:00:00Z", "status": 0})
        if record.read()["setup"]:
            path = record.folder / record.read()["setup"]["record"]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("## Setup record\n\n" + "\n".join(f"### {k}\nverified\n" for k in run_record.SETUP_SECTIONS))

    def poll(self):
        return early_dispatch.poll(q, self.root)

    def entry(self, name):
        return next(e for e in q.read(self.root)["entries"] if e["name"] == name)

    def prepare(self, name="one"):
        result = self.poll()
        self.assertTrue(result, "preparation was not started")
        self.assertIn("started", result[-1], result)
        run = result[-1]["started"]
        self.assertEqual(self.starts[-1][0], name)
        return run

    def test_a_setup_starts_although_what_it_looked_at_cannot_be_described(self):
        with patch.object(early_dispatch.queue_order, "standing", side_effect=KeyError("state")), contextlib.redirect_stderr(io.StringIO()):
            self.prepare()

    def done(self, run):
        self.ended(run)
        self.assertEqual(early_dispatch.accept(q, self.root, run)["prepared"], run)

    def test_ready_window_rolls_only_at_foreground_and_replays(self):
        first = self.prepare()
        self.assertEqual(self.entry("one")["runs"], {})
        self.assertEqual(self.poll(), [])
        self.done(first)
        self.assertNotIn(first, self.budget.active)
        second = self.prepare("two")
        self.done(second)
        self.assertEqual(self.poll(), [])
        self.assertEqual(early_setup.summary(q.read(self.root))["ahead"], ["one", "two"])
        self.assertEqual(len({s[2] for s in self.starts}), 2)
        with q.locked(self.root) as data:
            queue_state.transition(data["entries"][0], "remove", "person", "test finished active")
        self.prepare("three")
        self.assertEqual(self.entry("one")["state"], "queued")
        self.assertFalse(queue_history.replay(queue_state.journal_rows(self.root), q.read(self.root))["differences"])

    def test_waiting_keeps_one_owner_and_a_return_does_not_restart_it(self):
        # Recover a paid launch whose acknowledgement was lost and whose
        # first leg already ended by the next poll.
        with patch.object(early_dispatch.session_record, "note"):
            run = self.prepare()
        with q.locked(self.root) as data:
            early_setup.change(data["entries"][1], "reserved")
        self.ended(run)
        self.budget.jobs_by_run[run] = {"outstanding": ["job"]}
        self.poll()
        self.assertEqual(self.entry("one")["preparation"]["state"], "waiting")
        worked = q.read(self.root)["sessions"]["fixture-" + run]["worked"]
        self.assertEqual([row["run"] for row in worked], [run])
        self.assertFalse(self.budget.active)
        self.budget.jobs_by_run[run] = {"outstanding": ["pin-job"], "outstandingWhy": {"pin-job": {"state": "finished", "why": "finished (passed)"}}}
        with self.assertRaisesRegex(q.Problem, r"1 only to collect \(python3 jobs/pipeline.py collect\): pin-job"):
            early_dispatch.accept(q, self.root, run)
        self.budget.jobs_by_run[run] = {"outstanding": [], "returnedSince": ["job"]}
        self.poll()
        self.assertIn("start "+run, self.entry("one")["preparation"]["attention"])
        with self.assertRaisesRegex(q.Problem, "returned jobs"):
            early_dispatch.accept(q, self.root, run)
        self.assertEqual(len(self.starts), 1)

    def test_a_setup_that_was_stopped_does_not_count_as_finished(self):
        run = self.prepare()
        self.ended(run)  # with status 0 and a complete record, as after a stop that reached its agent
        run_record.Run(self.root, run).update(stopAsked={"leg": 1, "now": False})
        with self.assertRaisesRegex(q.Problem, "needs a successful, stopped leg"):
            early_dispatch.accept(q, self.root, run)
        self.poll()
        self.assertEqual(self.entry("one")["preparation"]["state"], "blocked")

    def test_turn_consumes_same_private_run_before_domain(self):
        run = self.prepare()
        self.ended(run)
        result = q.cmd_next(self.root, run)
        self.assertEqual(result.get("prepared"), run)
        self.assertNotIn(("land", run), self.actions)
        with q.locked(self.root) as data:
            queue_state.transition(data["entries"][0], "remove", "person", "test finished active")
        result = q.cmd_next(self.root, False)
        self.assertEqual(self.entry("one")["preparation"]["state"], "consumed", result)
        self.assertEqual(self.entry("one")["runs"]["setup"], run)
        self.assertEqual(self.actions.count(("land", run)), 1)
        self.assertEqual(self.actions.count(("notes", run)), 1)
        self.assertEqual([s[:2] for s in self.starts if s[0] == "one"], [("one","setup"), ("one","domain")])
        self.assertEqual(next(s[2] for s in self.starts if s[1] == "domain"), q.DEFAULTS["workspace"])

        # Lose the queue's acknowledgement after the setup was consumed. The domain still needs its own.
        data = q.read(self.root)
        entry = next(e for e in data["entries"] if e["name"] == "one")
        domain = run_record.Run(self.root, entry["runs"].pop("domain"))
        entry["done"].remove("domain-start")
        entry["state"] = "setup"
        entry["ranWith"].pop("domain")
        settings = q.effective(data, entry)
        result = q.step(self.root, data, entry, settings, "domain-start", False)
        self.assertEqual(result["failedAt"], "domain-start")
        self.assertNotIn("domain", entry["runs"])
        domain.update(name=domain.name, client=settings["client"], model=settings["model"], effort=settings["effort"],
                      legs=[{"started": "then"}], loop={"started": "then", "pid": 123})
        result = q.step(self.root, data, entry, settings, "domain-start", False)
        self.assertTrue(result["recovered"])
        self.assertEqual(entry["runs"]["domain"], domain.name)
        self.assertEqual(self.actions.count(("start", domain.name)), 1)

    def test_pause_resume_revoke_and_reorder(self):
        run = self.prepare()
        prep = self.entry("one")["preparation"]
        permit = early_setup.permit(prep)
        for paused in (True, False):
            with q.locked(self.root) as data:
                queue_state.set_preparation_policy(data, {**early_setup.DEFAULTS, "paused": paused})
            self.assertEqual(json.loads((self.root/"permits.json").read_text())["early"], [] if paused else [permit])
        self.done(run)
        with q.locked(self.root) as data:
            e = data["entries"][1]
            queue_state.remove_entry(data, e)
            q.placed(data["entries"], e, None, None)
        self.assertEqual(self.entry("one")["preparation"]["state"], "ready")
        self.prepare("two")
        self.assertEqual(early_setup.summary(q.read(self.root))["ahead"], ["two","one"])
        with q.locked(self.root) as data:
            queue_state.settings_of(data["entries"][-1])["earlySetup"] = "no"
        self.assertEqual(self.entry("one")["preparation"]["state"], "cancelled")

    def test_recovery_and_late_launch_gate(self):
        run = self.prepare()
        with q.locked(self.root) as data:
            entry = data["entries"][1]
            early_setup.change(entry, "reserved")
        self.poll()
        self.assertEqual(self.entry("one")["preparation"]["state"], "running")
        self.assertEqual(len(self.starts), 1)
        ticket = early_setup.permit(self.entry("one")["preparation"])
        (self.root/"one.md").write_text("# New plan")
        data = q.read(self.root)
        self.assertIn("changed", early_setup.launch_refusal(self.root, data, data["entries"][1], run, ticket))
        # Cut power between the file write and publication of the new gate.
        # The old permission must already have been removed at this point.
        with patch.object(early_dispatch, "_publish", side_effect=OSError("interrupted")):
            self.poll()
        self.assertEqual(json.loads((self.root/"permits.json").read_text())["early"], [])
        self.assertEqual(self.entry("one")["preparation"]["state"], "stale")
        self.assertTrue(self.entry("one")["preparation"]["draining"])
        self.assertEqual(len(self.starts), 1)

    def hold_front(self):
        with q.locked(self.root) as data:
            queue_state.settings_of(data["entries"][0])["holdAfter"] = "yes"
            queue_state.transition(data, "hold", "person", "stop before more work",
                                   record={"since": q.now(), "by": "watcher", "reason": "inspect"})
        self.control("--pause")

    def test_one_named_setup_can_start_without_releasing_either_hold(self):
        self.hold_front()
        before = q.read(self.root)
        self.assertEqual(self.control("--allow-held", "two", "--preview")["whileHeld"]["name"], "two")
        self.assertEqual(q.read(self.root), before)
        with self.assertRaises(q.Problem):
            self.control("--allow-held", "active")
        chosen = self.control("--allow-held", "two")["whileHeld"]
        run = self.prepare("two")
        self.assertEqual(self.poll(), [])
        data = q.read(self.root)
        self.assertEqual(data["hold"], before["hold"])
        self.assertTrue(early_setup.policy(data)["paused"])
        ticket = early_setup.permit(self.entry("two")["preparation"])
        self.assertEqual((ticket["generation"], ticket["run"]), (chosen["generation"], run))
        self.assertEqual(early_setup.permits(data), ([ticket], []))
        with self.assertRaises(q.Problem):
            self.control("--allow-held", "one")
        self.control("--revoke-held")
        self.assertEqual(early_setup.permits(q.read(self.root)), ([], []))
        self.assertEqual(self.alive, {run})

    def test_writer_rechecks_the_one_held_preparation_at_launch(self):
        from factory.briefs import writer_runs
        from unittest.mock import Mock
        self.hold_front()
        self.control("--allow-held", "one")
        name = self.prepare()
        entry = self.entry("one")
        prep = entry["preparation"]
        run = run_record.Run(self.root, name)
        authority, ledger = Mock(), Mock()
        authority.mode.return_value = dict(mode="active")
        ledger.selected.side_effect = lambda key: dict(command="cmd" if key == "run/" + name else None, generation=0)
        def blocked(**fields):
            payload = dict(entry="one", memberGeneration=entry.get("generation") or 0,
                           workspace=prep["workspace"], phase="setup", earlySetup=early_setup.permit(prep))
            command = dict(id="cmd", aggregate="run/" + name, payload={**payload, **fields})
            return writer_runs.blocked(authority, ledger, run, command)
        self.assertIsNone(blocked())
        self.assertTrue(blocked(earlySetup=None))
        self.assertTrue(blocked(phase="domain"))
        self.assertTrue(blocked(workspace="another"))
        self.control("--revoke-held")
        self.assertTrue(blocked())

    def test_existing_setup_permit_cannot_cross_generations_or_a_replaced_hold(self):
        run = self.prepare()
        self.hold_front()
        self.control("--allow-held", "one")
        data = q.read(self.root)
        grant = early_setup.permits(data)[0][0]
        self.assertEqual(grant["run"], run)
        data["hold"]["reason"] = "different stop"
        self.assertEqual(early_setup.permits(data), ([], []))
        data = q.read(self.root)
        data["entries"][1]["preparation"]["generation"] = "0"*32
        self.assertEqual(early_setup.permits(data), ([], []))
        self.control("--pause")
        self.assertNotIn("whileHeld", early_setup.policy(q.read(self.root)))

    def queue(self, *words):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(q.main(list(words), root=self.root), 0)
        return json.loads(out.getvalue())

    def permitted(self):
        permits = json.loads((self.root / "permits.json").read_text())
        return [ticket["run"] for ticket in [*permits["early"], *permits["foreground"]]]

    def at_work(self):
        """`active` is in its domain run, and `one` is being set up beside it."""
        with q.locked(self.root) as data:
            data["entries"][0].update(state="domain", done=["setup-start", "setup-land", "notes", "domain-start"], runs={"domain": "active"})
        return self.prepare()

    def land(self, name):
        with patch.object(q, "step", lambda *args: None):   # its review, landing and cleanup, each done
            return q.cmd_next(self.root, name)

    def test_a_planned_hold_lets_the_running_brief_land_and_the_named_setup_get_ready(self):
        # What VF-139 asks for: one command, given while both are at work.
        run = self.at_work()
        plan = self.queue("hold", "--after", "active", "--finish-setup", "one", "--reason", "update itl")["plannedHold"]
        self.assertEqual((plan["awaited"], plan["finishSetups"], plan["stopsSetups"]), (["active"], ["one"], []))
        with q.locked(self.root) as data:
            queue_state.set_preparation_policy(data, {"maxEarlySetups": 3, "maxPreparedAhead": 3})
        self.assertEqual((self.poll(), self.control()["entries"][1]["reason"]), ([], "a hold is planned"), "no other setup starts")
        out = self.land("active")
        self.assertEqual((out["done"], out["heldAfter"], out["heldAt"], out["brief"]), (["active"], "active", "setup-start", "one"))
        self.poll()
        self.assertEqual(self.permitted(), [run], "its jobs may run, although the queue is held and its brief has the turn now")
        self.done(run)
        self.assertEqual(self.entry("one")["preparation"]["state"], "ready")
        self.assertEqual((self.poll(), self.permitted()), ([], []))
        self.assertEqual(q.cmd_next(self.root, False)["heldAt"], "setup-start")
        self.assertEqual([start[0] for start in self.starts], ["one"], "nothing else has started")

    def test_a_setup_that_may_finish_keeps_its_permit_whatever_else_changes(self):
        run = self.at_work()
        self.queue("hold", "--after", "active", "--finish-setup", "one")
        def settings(index, **changes):
            with q.locked(self.root) as data:
                queue_state.settings_of(data["entries"][index]).update(changes)
        for change in (lambda: settings(0, holdAfter="yes"), lambda: settings(2, holdAfter="yes"), lambda: self.control("--pause"),
                       lambda: self.control("--resume"), lambda: self.queue("hold", "--reason", "now"), lambda: self.queue("resume"),
                       lambda: self.queue("resume"), lambda: self.queue("hold"), lambda: self.queue("resume"), self.poll):
            change()
            self.assertEqual(self.permitted(), [run])
        self.queue("hold")
        self.control("--revoke-held")
        self.assertEqual(self.permitted(), [], "until it is withdrawn")
        self.assertNotIn("finish", self.entry("one")["preparation"])
        self.assertEqual(self.queue("hold", "--finish-setup", "one")["finishSetups"], ["one"], "added to the hold there is")
        self.assertEqual(self.permitted(), [run])
        (self.root / "one.md").write_text("# New plan")
        self.poll()
        self.assertEqual((self.entry("one")["preparation"]["state"], self.permitted()), ("stale", []), "or its brief changes")

    def test_the_save_that_ends_the_last_brief_holds_the_queue_and_takes_the_permit(self):
        # Between two saves the setup, whose brief has the turn now, would have had its permit back.
        run = self.at_work()
        self.queue("hold", "--after", "active")
        self.assertEqual(self.permitted(), [run])
        with q.worked(self.root) as data:
            queue_state.transition(data["entries"][0], "complete", "queue", "workflow complete")
        self.assertTrue(q.read(self.root)["hold"])
        self.assertEqual(self.permitted(), [])
        rows = [row for row in queue_state.journal_rows(self.root) if row["action"] == "transition" and not row["name"]]
        self.assertEqual([op["event"] for row in rows for op in row["operations"]], ["hold"], "the log has the reason of the hold")
        self.assertEqual(queue_history.replay(rows)["differences"], [])

    def test_a_revoked_setup_that_was_blocked_meanwhile_does_not_get_its_permit_back_by_a_retry(self):
        run = self.at_work()
        self.queue("hold", "--finish-setup", "one")
        self.assertTrue(q.read(self.root)["hold"], "with neither a hold nor a plan, it holds the queue now")
        self.ended(run)
        with q.locked(self.root) as data:
            early_dispatch._block(data["entries"][1], "a stopped run")
        self.control("--revoke-held")
        self.control("--retry", "one")
        self.assertEqual((self.entry("one")["preparation"]["state"], self.permitted()), ("stopped", []))

    def test_a_hold_names_the_setups_it_stops(self):
        run = self.at_work()
        self.assertEqual(self.queue("hold", "--after", "active")["plannedHold"]["stopsSetups"], ["one"])
        self.assertEqual(self.permitted(), [run], "it goes on until then")
        self.land("active")
        self.poll()
        self.assertEqual(self.permitted(), [])
        self.assertEqual(self.queue("hold")["stopsSetups"], ["one"])
        for name, why in (("two", "two has no early setup under way"), ("nobody", "no brief nobody")):
            with contextlib.redirect_stderr(io.StringIO()) as said:
                self.assertEqual(q.main(["hold", "--finish-setup", name], root=self.root), 1)
            self.assertIn(why, said.getvalue())

    def test_a_restart_beside_a_planned_hold_is_launched_and_a_new_start_is_not(self):
        from factory.briefs import writer_runs
        from unittest.mock import Mock
        self.at_work()
        with q.locked(self.root) as data:
            queue_state.settings_of(data["entries"][3])["workspace"] = "stream-2"
            data["entries"][3].update(state="domain", done=["domain-start"], runs={"domain": "three"})
        self.queue("hold", "--after", "active")
        authority, ledger = Mock(), Mock()
        authority.mode.return_value = dict(mode="active")

        def blocked(name, phase="domain"):
            ledger.selected.side_effect = lambda key: dict(command="cmd" if key == "run/" + name else None, generation=0)
            command = dict(id="cmd", aggregate="run/" + name, payload=dict(entry=name, memberGeneration=0, phase=phase, parent="p"))
            return writer_runs.blocked(authority, ledger, run_record.Run(self.root, name), command)
        self.assertEqual([blocked("active"), blocked("three")], [None, None])
        self.land("active")
        self.assertTrue(q.read(self.root)["hold"])
        self.assertEqual((blocked("three"), blocked("two")), (None, "queue held or prerequisite not met"))
        self.queue("hold", "--reason", "now")
        self.assertEqual(blocked("three"), "queue held or prerequisite not met")

    def test_select_only_opted_in_and_respect_hold_boundaries(self):
        with q.locked(self.root) as data:
            queue_state.settings_of(data["entries"][0])["holdAfter"] = "yes"
        self.assertEqual(self.poll(), [])
        with q.locked(self.root) as data:
            queue_state.settings_of(data["entries"][0]).pop("holdAfter")
            queue_state.settings_of(data["entries"][1])["earlySetup"] = "no"
            queue_state.set_preparation_policy(data, {"maxEarlySetups": 2, "maxPreparedAhead": 3})
        self.prepare("two")
        self.prepare("three")
        self.assertEqual(early_setup.summary(q.read(self.root))["active"], ["two", "three"])

    def control(self, *words):
        parser = argparse.ArgumentParser()
        early_dispatch.parser(parser.add_subparsers())
        args = parser.parse_args(["preparation", *words])
        with contextlib.redirect_stdout(io.StringIO()) as out:
            early_dispatch.cli(q, self.root, args)
        return json.loads(out.getvalue())

    def test_preview_and_competing_look_do_not_start_work(self):
        before = q.read(self.root)
        self.assertEqual(self.control("--ahead", "5", "--preview")["maxPreparedAhead"], 5)
        self.assertEqual(q.read(self.root), before)
        with self.assertRaisesRegex(q.Problem, "positive"):
            self.control("--concurrency", "0")
        with q.locks.held((self.root / queue_state.QUEUE).with_suffix(".preparation.lock"),
                          name="setup", by="watcher", what="first poll", wait=0):
            self.assertEqual(self.poll(), [])
        self.assertFalse(self.starts)
        self.prepare()

    def test_interrupted_reservation_holds_capacity_until_reconciled(self):
        with patch.object(early_dispatch, "_unresolved", return_value=True), \
                patch.object(q, "launch_setup", side_effect=q.Problem("transport lost")):
            run = self.poll()[-1]["run"]
            self.poll()
            self.assertIn(run, self.budget.active)
            self.assertEqual(self.entry("one")["preparation"]["state"], "reserved")
            with self.assertRaisesRegex(q.Problem, "wait for"):
                self.control("--retry", "one")
        self.poll()
        self.assertNotIn(run, self.budget.active)
        self.assertEqual(self.entry("one")["preparation"]["state"], "blocked")
        self.assertTrue(all(name != "one" for name, *_ in self.starts))

    def test_changed_job_evidence_stops_reuse_and_skip_runs_ordinary_setup(self):
        run = self.prepare()
        self.done(run)
        self.budget.jobs_by_run[run] = {"attempts": {"job": ["changed"]}}
        with q.locked(self.root) as data:
            queue_state.transition(data["entries"][0], "remove", "person", "finished active")
        q.cmd_next(self.root, False)
        self.assertEqual(self.entry("one")["preparation"]["state"], "blocked")
        self.assertNotIn(("land", run), self.actions)
        with self.assertRaisesRegex(q.Problem, "reason"):
            self.control("--skip", "one")
        self.control("--skip", "one", "--reason", "changed upstream inputs")
        q.cmd_next(self.root, False)
        entry = self.entry("one")
        self.assertEqual(entry["preparation"]["state"], "cancelled")
        self.assertNotEqual(entry["runs"]["setup"], run)
        self.assertNotIn("domain", entry["runs"])

    def test_hold_between_verification_and_adoption_wins(self):
        run = self.prepare()
        self.done(run)
        with q.locked(self.root) as data:
            queue_state.transition(data["entries"][0], "remove", "person", "finished active")
        save = q.save_admission

        def hold(data, proposed):
            with q.locked(self.root) as current:
                queue_state.transition(current, "hold", "person", "hold during handoff",
                                       record={"since": q.now(), "by": "watcher", "reason": "hold"})
            return save(data, proposed)

        with patch.object(q, "save_admission", hold):
            q.cmd_next(self.root, False)
        self.assertEqual(self.entry("one")["runs"], {})
        self.assertNotIn(("land", run), self.actions)
        self.assertTrue(q.read(self.root)["hold"])

    def test_a_prepared_setup_can_land_at_its_turn_without_its_domain_run(self):
        run = self.prepare()
        self.done(run)
        with q.locked(self.root) as data:
            queue_state.transition(data["entries"][0], "remove", "person", "finished active")
        out = q.cmd_next(self.root, False, hold_before_domain=True)
        entry = self.entry("one")
        self.assertIn(("land", run), self.actions)
        self.assertEqual((entry["preparation"]["state"], out["heldAt"]), ("consumed", "domain-start"))
        self.assertNotIn("domain", entry["runs"])
        self.assertIn("hold-before-domain", q.read(self.root)["hold"]["reason"])
        # The next look starts nothing either, with or without the option.
        for option in (False, True):
            self.assertEqual(q.cmd_next(self.root, False, hold_before_domain=option)["heldAt"], "domain-start")
        self.assertNotIn("domain", self.entry("one")["runs"])

    def withheld_fixture(self):
        from unittest.mock import MagicMock
        import setup_permits
        name = self.prepare()
        self.ended(name)
        self.poll()
        record = run_record.Run(self.root, name)
        p = self.entry("one")["preparation"]
        import readiness
        key = readiness.key({})
        task = dict(id="job", case="U1", needs=[dict(readiness=key)], batch=dict(id="setup", row="one"),
                    labels=dict(setup=["setup"]))
        setup_permits.attach(task, early_setup.permit(p))
        path = "verification/jobs/job.json"
        verdict = dict(stage="consumer", outcome="gradle-build", key=key, level="tests-run")
        operation = "verification/readiness/" + key + ".json"
        withheld = dict(**verdict, case="U1", task="tests", job=dict(id="job", state="blocked"), operation=operation)
        setup = dict(schema="itl-setup-record/v1", batch="setup", folder="verification/setups/setup",
                     ready=[], withheld=[withheld])
        result = dict(id="resolve", job=dict(spec=dict(id="resolve", purpose="resolve")), status="failed",
                      collected=dict(at="now"), conclusion=dict(readiness=[dict(**verdict, verdict="withheld")]))
        files = {path:task, operation:{}, "verification/setups/setup/setup-record.json":setup,
                 "verification/results/resolve/result.json":result}
        for rel, data in files.items():
            f = record.folder / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(json.dumps(data).encode())
        host = MagicMock()
        host.ref.return_value = "c"*40
        host.call.side_effect = lambda command, kind, source: json.dumps(files[source.split(":", 1)[1]]).encode()
        self.enterContext(patch("factory.landing.writer_workspace.configured", return_value=host))
        self.enterContext(patch.object(early_dispatch, "_unresolved", return_value=False))
        self.enterContext(patch("run_common.working_parents", return_value=["b"*40]))
        view = dict(jobs=[dict(task, path=path, state="blocked", needs=[dict(readiness=key, state="failed")]),
                          dict(id="resolve", state="collected", result=dict(status="failed", path="verification/results/resolve"))],
                    readiness=[dict(key=key, state="failed", wantedBy=["job"], resolvers=["resolve"])])
        self.budget.observed_view = lambda: view
        self.budget.jobs_by_run[name] = dict(stuck=["job (blocked)"], outstanding=[], returnedSince=[])
        return name, view, result

    def test_only_a_pinned_withheld_consumer_can_be_set_aside_for_handoff(self):
        name, view, result = self.withheld_fixture()
        args = ("--acknowledge-withheld", "one", "--job", "job")
        before = q.read(self.root)
        preview = self.control(*args, "--preview")
        self.assertEqual(q.read(self.root), before)
        with self.assertRaisesRegex(q.Problem, "blocked"):
            early_dispatch.accept(q, self.root, name)
        with self.assertRaisesRegex(q.Problem, "preview"):
            self.control(*args, "--confirm", "wrong", "--reason", "cannot provide this input")
        self.control(*args, "--confirm", preview["confirm"], "--reason", "consumer requires an unavailable classpath")
        revoke = ("--revoke-withheld", "one", "--job", "job")
        withdrawal = self.control(*revoke, "--preview")
        self.control(*revoke, "--confirm", withdrawal["confirm"], "--reason", "inspect the cause again")
        with self.assertRaisesRegex(q.Problem, "blocked"):
            early_dispatch.accept(q, self.root, name)
        self.control(*args, "--confirm", preview["confirm"], "--reason", "consumer remains unavailable")
        # A later setup in the same poll can refresh the view. Keep this decision with its own observation.
        self.control("--concurrency", "2")
        other = self.prepare("two")
        self.ended(other)
        current = None

        def read_jobs(run, ended):
            nonlocal current
            current = view if run == name else {"jobs": []}
            return self.budget.jobs_by_run.get(run, {"outstanding": []})

        with patch.object(self.budget, "jobs", read_jobs), patch.object(self.budget, "observed_view", lambda: current):
            self.poll()
        prep = self.entry("one")["preparation"]
        self.assertEqual(prep["state"], "stopped", prep.get("reason"))
        self.assertEqual(view["jobs"][0]["state"], "blocked")
        work = self.budget.jobs_by_run[name]
        work["outstanding"] = ["another"]
        with self.assertRaisesRegex(q.Problem, "outstanding"):
            early_dispatch.accept(q, self.root, name)
        work["outstanding"] = []
        work["stuck"].append("another (held)")
        with self.assertRaisesRegex(q.Problem, "another"):
            early_dispatch.accept(q, self.root, name)
        work["stuck"].pop()
        result["collected"]["at"] = "changed"
        with self.assertRaisesRegex(q.Problem, "changed"):
            early_dispatch.accept(q, self.root, name)
        result["collected"]["at"] = "now"
        self.assertEqual(early_dispatch.accept(q, self.root, name)["prepared"], name)
        self.assertTrue(self.entry("one")["preparation"]["receipt"]["withheld"])
        self.assertEqual(work["stuck"], ["job (blocked)"])

    def test_withheld_preview_rejects_a_different_permit_or_a_task_that_ran(self):
        _, view, result = self.withheld_fixture()
        row = view["jobs"][0]
        for patch_ in ({"attempts":[{}]}, {"supersededBy":["later"]}, {"state":"held"},
                       {"labels":{}}, {"needs":[dict(job="other")]}):
            with self.subTest(patch_=patch_), patch.dict(row, patch_), self.assertRaises(q.Problem):
                self.control("--acknowledge-withheld", "one", "--preview")
        result["conclusion"]["readiness"][0]["verdict"] = "satisfied"
        with self.assertRaisesRegex(q.Problem, "withholding"):
            self.control("--acknowledge-withheld", "one", "--preview")

    def test_recheck_readiness_receipt_from_private_setup(self):
        root = self.root
        (root / ".jj").mkdir()
        file = root / "verification/setups/fixture/setup-record.json"
        file.parent.mkdir(parents=True)
        key = "f"*64
        file.write_text(json.dumps({"ready": [{"key": key, "bundle": "original"}]}))
        diff = argparse.Namespace(returncode=0, stdout=str(file.relative_to(root)).encode() + b"\0")
        self.budget.store = argparse.Namespace(check=lambda k, root: {"state": "satisfied"},
                                               receipt=lambda k: {"bundle": {"digest": "original"}})
        with patch.object(early_dispatch.git_objects, "git", return_value=diff):
            self.assertEqual(early_dispatch._ready_files(root, "a", "b", self.budget), {key: "original"})
            self.budget.store.receipt = lambda k: {"bundle": {"digest": "replaced"}}
            with self.assertRaisesRegex(q.Problem, "bundle changed"):
                early_dispatch._ready_files(root, "a", "b", self.budget)
            link = root / "verification/setups/symlinked/setup-record.json"
            link.parent.mkdir(parents=True)
            link.symlink_to(file)
            bad = argparse.Namespace(returncode=0, stdout=str(link.relative_to(root)).encode() + b"\0")
            with patch.object(early_dispatch.git_objects, "git", return_value=bad):
                with self.assertRaisesRegex(q.Problem, "invalid setup record"):
                    early_dispatch._ready_files(root, "a", "b", self.budget)

    def test_turn_handover_promotes_early_permit_instead_of_dropping_it(self):
        run = self.prepare()
        permit = early_setup.permit(self.entry("one")["preparation"])
        with q.locked(self.root) as data:
            queue_state.set_preparation_policy(data, {**early_setup.DEFAULTS, "paused": True})
        self.assertEqual(json.loads((self.root / "permits.json").read_text())["early"], [])
        # A crash before the turn is saved cannot grant foreground priority.
        work = q.Working(self.root)
        queue_state.transition(work.data["entries"][0], "remove", "person", "active finished")
        permits = lambda: {k: v for k, v in json.loads((self.root / "permits.json").read_text()).items() if k in ("early", "foreground")}
        self.assertEqual(permits(), {"early": [], "foreground": []})
        work.save()
        self.assertEqual(permits(), {"early": [], "foreground": [permit]})
        self.assertEqual(run, permit["run"])
        # A hold set meanwhile by another command withdraws it.
        with q.locked(self.root) as data:
            queue_state.transition(data, "hold", "person", "concurrent hold",
                                   record={"since": q.now(), "by": "watcher", "reason": "hold"})
        self.assertEqual(permits(), {"early": [], "foreground": []})

    def test_accept_allows_landing_retry_after_adoption_and_skip_closes_open_phase(self):
        run = self.prepare()
        self.done(run)
        with q.locked(self.root) as data:
            queue_state.transition(data["entries"][0], "remove", "person", "finished active")
        # Adopt at setup-start, then simulate setup-land failing once.
        real = self.controller
        failed = {"once": False}

        def fail_land(root, action, r, *args):
            if action == "land" and not failed["once"]:
                failed["once"] = True
                raise q.Problem("transient landing error")
            return real(root, action, r, *args)

        with patch.object(q, "run_tool", fail_land):
            first = q.cmd_next(self.root, False)
        self.assertEqual(first.get("failedAt"), "setup-land")
        self.assertEqual(self.entry("one")["runs"]["setup"], run)
        # Retrying with `next --finished RUN` must not short-circuit in early_dispatch.accept.
        self.assertIsNone(early_dispatch.accept(q, self.root, run))
        q.cmd_next(self.root, run)
        self.assertEqual(self.entry("one")["preparation"]["state"], "consumed")
        self.assertEqual(self.actions.count(("land", run)), 1)
        # Skipping a stopped preparation releases its share of the machine.
        second = self.entry("two")["preparation"]["run"]
        self.ended(second)
        self.poll()
        self.assertEqual(self.entry("two")["preparation"]["state"], "stopped")
        self.control("--skip", "two", "--reason", "discard stopped setup")
        self.assertNotIn(second, self.budget.active)

    def test_dead_letter_frees_window_and_uncommitted_brief_does_not_block_later_briefs(self):
        run = self.prepare()
        self.done(run)
        with q.locked(self.root) as data:
            q.dead_letter.put(data, data["entries"][1], {"kind": "person", "why": "hold"}, commit="a" * 40, at=q.now(), hold={})
        # Quiescent dead-lettered ready preparation must not occupy the ahead window or accept retry.
        self.assertEqual(early_setup.summary(q.read(self.root))["ahead"], [])
        with self.assertRaisesRegex(q.Problem, "dead-lettered"):
            self.control("--retry", "one")
        # An uncommitted brief at `two` must not stop `three` from preparing.
        real_landed = q.landed_bytes

        def uncommitted_two(root, path, rev=None):
            return b"older" if Path(path).name == "two.md" else real_landed(root, path, rev)

        with patch.object(q, "landed_bytes", uncommitted_two):
            started = self.prepare("three")
        self.assertRegex(started, run_record.NAME)
        # At the usual limit of one setup, a set-aside waiting controller
        # must free the same slot in the scheduler as it does in the status view.
        self.ended(started)
        self.budget.jobs_by_run[started] = {"outstanding": ["held-job"]}
        self.poll()
        with q.locked(self.root) as data:
            later = next(e for e in data["entries"] if e["name"] == "three")
            self.assertEqual(later["preparation"]["state"], "waiting")
            q.dead_letter.put(data, later, {"kind": "person", "why": "hold"}, commit="a" * 40, at=q.now(), hold={})
        self.assertEqual(early_setup.summary(q.read(self.root))["active"], [])
        self.prepare("two")
        # Legacy names with underscores or uppercase still produce schema-valid run names.
        self.assertRegex(early_dispatch._run_name("My_Legacy.Brief--", "c" * 32), run_record.NAME)

    def test_failed_queue_read_retries_without_blocking_or_losing_permit_or_slot(self):
        run = self.prepare()
        permit = early_setup.permit(self.entry("one")["preparation"])
        self.ended(run)
        self.budget.jobs_by_run[run] = {"outstanding": ["pin-job"]}
        self.poll()
        self.assertEqual(self.entry("one")["preparation"]["state"], "waiting")
        self.assertEqual(self.entry("one")["preparation"]["jobs"], ["pin-job"])
        self.assertEqual(json.loads((self.root / "permits.json").read_text())["early"], [permit])

        # A transient pipeline.py view failure (such as git ls-tree against jj's empty root commit)
        # must keep the preparation active with its permit and slot intact so no later brief steals it.
        err = q.machine_budget.QueueReadError(
            "the job queue could not be read (python3 jobs/pipeline.py view): unavailable: "
            "git ls-tree -r --name-only 0000000000000000000000000000000000000000 -- verification/jobs/"
        )
        with patch.object(self.budget, "jobs", side_effect=err):
            first = self.poll()
            self.assertTrue(first)
            prep = self.entry("one")["preparation"]
            self.assertEqual(prep["state"], "waiting")
            self.assertEqual(prep["jobs"], ["pin-job"])
            self.assertTrue(prep["queueReadRetry"])
            self.assertIn("retrying job queue read:", prep["attention"])
            self.assertNotIn("blockedAt", prep)
            self.assertEqual(json.loads((self.root / "permits.json").read_text())["early"], [permit])
            self.assertEqual(early_setup.summary(q.read(self.root))["active"], ["one"])
            self.assertEqual(len(self.starts), 1, "later brief must not steal the early-setup slot")
            # Repeating the same transient failure produces no duplicate queue-change commit.
            self.assertEqual(self.poll(), [])
            self.assertEqual(json.loads((self.root / "permits.json").read_text())["early"], [permit])

        # Returning None from budget.jobs is also a retryable observation failure.
        with patch.object(self.budget, "jobs", return_value=None):
            self.poll()
            self.assertEqual(self.entry("one")["preparation"]["state"], "waiting")
            self.assertEqual(json.loads((self.root / "permits.json").read_text())["early"], [permit])

        # Once the queue read succeeds, the retry flag clears and the preparation advances normally.
        self.budget.jobs_by_run[run] = {"outstanding": [], "returnedSince": ["pin-job"]}
        self.poll()
        prep = self.entry("one")["preparation"]
        self.assertEqual(prep["state"], "stopped")
        self.assertNotIn("queueReadRetry", prep)
        self.assertIn("start " + run, prep["attention"])
        self.assertEqual(json.loads((self.root / "permits.json").read_text())["early"], [permit])

    def test_failed_queue_read_after_first_leg_and_at_foreground_handoff_keeps_preparation(self):
        # First-leg end followed immediately by a queue-read failure moves running -> waiting,
        # releases host session capacity, keeps permit and slot, and does not block.
        run = self.prepare()
        permit = early_setup.permit(self.entry("one")["preparation"])
        self.ended(run)
        with patch.object(self.budget, "jobs", side_effect=q.machine_budget.QueueReadError("view unavailable")):
            self.poll()
        prep = self.entry("one")["preparation"]
        self.assertEqual(prep["state"], "waiting")
        self.assertTrue(prep["queueReadRetry"])
        self.assertNotIn(run, self.budget.active)
        self.assertEqual(json.loads((self.root / "permits.json").read_text())["early"], [permit])
        self.assertEqual(early_setup.summary(q.read(self.root))["active"], ["one"])
        # Once readable, accept succeeds cleanly.
        self.budget.jobs_by_run[run] = {"outstanding": [], "attempts": {}, "returnedSince": []}
        self.assertEqual(early_dispatch.accept(q, self.root, run)["prepared"], run)

        # At foreground handoff (take), a transient queue-read failure must not block a ready preparation.
        with q.locked(self.root) as data:
            queue_state.transition(data["entries"][0], "remove", "person", "finished active")
        with patch.object(self.budget, "jobs", side_effect=q.machine_budget.QueueReadError("view unavailable")):
            waiting = q.cmd_next(self.root, False)
        self.assertEqual(waiting.get("waitingFor"), run)
        self.assertEqual(self.entry("one")["preparation"]["state"], "ready")
        # Next call adopts and consumes normally once the queue is readable.
        q.cmd_next(self.root, False)
        self.assertEqual(self.entry("one")["preparation"]["state"], "consumed")

    def test_manual_retry_restores_waiting_permit_and_reserve_rejects_root_commit(self):
        # Never reserve a preparation pinned to jj's empty root commit.
        with patch.object(q, "line", return_value=q.run_common.JJ_ROOT_COMMIT):
            self.assertEqual(self.poll(), [])
            self.assertFalse(self.starts)
        run = self.prepare()
        permit = early_setup.permit(self.entry("one")["preparation"])
        self.ended(run)
        self.budget.jobs_by_run[run] = {"outstanding": ["pin-job"]}
        self.poll()
        # Simulate a preparation that was previously marked blocked while waiting on a job.
        with q.locked(self.root) as data:
            early_dispatch._block(data["entries"][1], "stale blocker")
        self.assertEqual(json.loads((self.root / "permits.json").read_text())["early"], [])
        self.control("--retry", "one")
        prep = self.entry("one")["preparation"]
        self.assertEqual(prep["state"], "waiting")
        self.assertEqual(prep["jobs"], ["pin-job"])
        self.assertNotIn("blockedAt", prep)
        self.assertEqual(json.loads((self.root / "permits.json").read_text())["early"], [permit])


class Calls(Capacity):
    """The made-up budget, and what was asked of it."""
    def __init__(self):
        super().__init__()
        self.calls = []

    def reserve(self, run, phase, **kwargs):
        self.calls.append(("reserve", run))
        super().reserve(run, phase, **kwargs)

    def release(self, run):
        self.calls.append(("release", run))
        super().release(run)


@functools.cache
def empty_ledger():
    """The file of a new ledger. To make one waits for the disk a dozen times, to copy it doesn't."""
    from factory.landing.writer_ledger import Ledger
    with tempfile.TemporaryDirectory() as folder:
        with Ledger(Path(folder) / "events.sqlite"):
            pass
        return (Path(folder) / "events.sqlite").read_bytes()


class UnreadState(unittest.TestCase):
    """The same queue and controllers, with the real reader of a run's state. `Advance` answers for it, so nothing there
    notices what a failed read does."""
    poll, entry, prepare, control, permitted = Advance.poll, Advance.entry, Advance.prepare, Advance.control, Advance.permitted
    run_state, ended, briefs = Advance.run_state, Advance.ended, Advance.briefs

    def setUp(self):
        Advance.setUp(self)
        self.enterContext(patch.object(q, "run_state", RUN_STATE))
        self.budget = Calls()

    def controller(self, root, action, run, *args):
        out = Advance.controller(self, root, action, run, *args)
        run_record.Run(root, run).update(loop={"pid": os.getpid()})
        return out

    @contextlib.contextmanager
    def unread(self, run, how="cut off", only=None):
        """The state of RUN is there and can't be read, or just read number ONLY of it. Then it is whole again."""
        path, real, reads = run_record.Run(self.root, run).path, Path.read_text, []
        raw = path.read_bytes()
        left = {"cut off": raw[:len(raw)//2], "empty": b""}.get(how, raw)
        path.write_bytes(left)

        def read_text(file, *args, **kwargs):
            if file == path:
                reads.append(1)
                if how == "denied" and only in (None, len(reads)):
                    raise PermissionError(13, "Permission denied")
            return real(file, *args, **kwargs)
        with patch.object(Path, "read_text", read_text):
            yield reads
        self.assertEqual(path.read_bytes(), left, "the damaged state is left as it is")
        path.write_bytes(raw)

    def standing(self, run):
        """What nobody may lose or gain by a look that saw nothing: the setup, its permit, the budget and the starts."""
        prep = {**self.entry("one")["preparation"], "attention": None}
        return prep, self.permitted(), sorted(self.budget.active), list(self.budget.calls), len(self.starts)

    def look_in_vain(self, run, faults=(("cut off", True), ("cut off", False), ("empty", False), ("denied", False))):
        """Whatever keeps the state from being read, and whether or not the writer has an open launch: the look says so and changes
        nothing else. The next look at a whole state goes on as before."""
        sound = self.entry("one")["preparation"]
        for how, launch in faults:
            with self.subTest(state=sound["state"], how=how, launch=launch):
                before = self.standing(run)
                with self.unread(run, how), patch.object(early_dispatch, "_unresolved", return_value=launch):
                    event, = self.poll()
                    self.assertIn("its place is kept while the run's state can't be read: llm-dlc/", event["attention"])
                    self.assertEqual(self.standing(run), before)
                    if launch:
                        self.assertEqual(self.poll(), [], "said once")
                self.poll()
                self.assertEqual(self.entry("one")["preparation"], sound)

    # guards: esc-42f2b1e2fb27422ab954b01d2f884221
    def test_a_setup_at_work_keeps_its_reservation_while_its_state_cannot_be_read(self):
        run = self.prepare()
        self.poll()
        self.assertIn(run, self.budget.active)
        self.look_in_vain(run)

    # guards: esc-42f2b1e2fb27422ab954b01d2f884221
    def test_a_waiting_setup_keeps_its_place_while_its_state_cannot_be_read(self):
        run = self.prepare()
        self.ended(run)
        for state, jobs, how in (("waiting", {"outstanding": ["job"]}, "cut off"), ("stopped", {"outstanding": [], "returnedSince": ["job"]}, "denied")):
            self.budget.jobs_by_run[run] = jobs
            self.poll()
            self.assertEqual((self.entry("one")["preparation"]["state"], self.budget.active), (state, set()))
            self.look_in_vain(run, [(how, False)])  # its launch has ended with the leg

    # guards: esc-42f2b1e2fb27422ab954b01d2f884221
    def test_a_withdrawn_setup_drains_only_once_its_end_can_be_read(self):
        run = self.prepare()
        (self.root / "one.md").write_text("# New plan")
        self.poll()
        before = self.standing(run)
        self.assertTrue(before[0]["draining"])
        for how in ("cut off", "empty", "denied"):
            with self.subTest(how), self.unread(run, how):
                self.assertIn("can't be read", self.poll()[0]["attention"])
                self.assertEqual((self.standing(run), self.poll()), (before, []))
            self.poll()
            self.assertEqual((self.standing(run), self.entry("one")["preparation"]["attention"]), (before, None))
        self.ended(run)
        with self.unread(run):
            self.poll()
            self.assertEqual(self.standing(run), before, "also when it has ended meanwhile")
        self.assertEqual(self.prepare("two"), self.starts[-1][3])
        self.assertEqual((self.entry("one")["preparation"]["draining"], self.budget.calls.count(("release", run))), (False, 1))

    # guards: esc-42f2b1e2fb27422ab954b01d2f884221
    def test_a_read_that_fails_later_in_one_look_changes_nothing(self):
        run = self.prepare()
        self.poll()
        for scene, reads_once in (("running", 5), ("waiting", 8)):  # so many reads there were in one look, and each could fail
            before = self.standing(run)
            for number in range(1, reads_once + 1):
                with self.subTest(scene=scene, read=number):
                    with self.unread(run, "denied", only=number) as reads:
                        self.poll()
                    if number == 1:
                        self.assertGreater(len(reads), 1, "a look reads it before the lock and under it")
                    prep, permits, active, _, starts = self.standing(run)
                    self.assertEqual((prep, permits, active, starts), (*before[:3], before[4]))
                    self.poll()
                    self.assertEqual(self.entry("one")["preparation"], {**before[0], "attention": None})
            if scene == "running":
                self.ended(run)
                self.budget.jobs_by_run[run] = {"outstanding": ["job"]}
                self.poll()

    # guards: esc-42f2b1e2fb27422ab954b01d2f884221
    def test_a_launch_with_a_lost_answer_and_an_unread_state_is_neither_released_nor_repeated(self):
        launch, damage = q.launch_setup, contextlib.ExitStack()

        def lost(root, entry, settings, run, common):
            launch(root, entry, settings, run, common)
            damage.enter_context(self.unread(run))
            raise q.Problem("transport lost")
        with damage:
            with patch.object(q, "launch_setup", lost):
                run = self.poll()[-1]["run"]
            for _ in range(2):
                prep, permits, active, calls, starts = self.standing(run)
                self.assertEqual((prep["state"], permits, active, calls, starts), ("reserved", [run], [run], [("reserve", run)], 1))
                self.assertIn("can't be read", self.entry("one")["preparation"]["attention"])
                self.poll()
        self.poll()
        self.assertEqual((self.entry("one")["preparation"]["state"], self.budget.calls, len(self.starts)), ("running", [("reserve", run)], 1))

    def test_a_missing_state_is_not_an_unread_one(self):
        run = self.prepare()
        run_record.Run(self.root, run).path.unlink()
        with patch.object(early_dispatch, "_unresolved", return_value=True):
            self.poll()
            self.assertEqual((self.entry("one")["preparation"]["state"], self.budget.active), ("reserved", {run}))
        self.poll()
        prep = self.entry("one")["preparation"]
        self.assertEqual((prep["state"], run in self.budget.active), ("blocked", False))
        self.assertIn("without a controller", prep["reason"])
        self.control("--skip", "one", "--reason", "its state is gone")
        self.assertEqual(self.entry("one")["preparation"]["state"], "cancelled")

    def test_an_unread_state_does_not_hold_up_another_setup(self):
        with q.locked(self.root) as data:
            queue_state.set_preparation_policy(data, {"maxEarlySetups": 2, "maxPreparedAhead": 3})
        one, two = self.prepare("one"), self.prepare("two")
        self.ended(two)
        self.budget.jobs_by_run[two] = {"outstanding": ["job"]}
        with self.unread(one):
            self.poll()
            self.assertEqual([self.entry(n)["preparation"]["state"] for n in ("one", "two")], ["running", "waiting"])
            self.assertEqual((self.budget.active, self.permitted(), len(self.starts)), ({one}, [one, two], 2))

    def test_a_session_that_may_be_at_work_counts_for_a_new_setup(self):
        with q.locked(self.root) as data:
            data["entries"][0].update(state="domain", done=["domain-start", "review-start"], runs={"domain": "active", "review": "reviewer"})
        for run in ("active", "reviewer"):
            run_record.Run(self.root, run).update(session=run, loop={"pid": os.getpid()})
        for sessions, run in ((2, "reviewer"), (3, "active")):  # of three, one stays free while nobody knows of a domain agent
            with self.subTest(run), patch.object(self.budget, "limits", lambda n=sessions: {"sessions": n}), self.unread(run):
                self.assertEqual((self.poll(), self.starts, self.budget.calls), ([], [], []))

    def test_a_new_setup_does_not_start_where_nobody_can_say_what_is_there(self):
        real = Path.read_text

        def read_text(file, *args, **kwargs):
            if file.name == "watch.json":
                raise PermissionError(13, "Permission denied")
            return real(file, *args, **kwargs)
        with patch.object(Path, "read_text", read_text):
            self.assertEqual((self.poll(), self.budget.calls, self.starts), ([], [], []))
        self.prepare()

    def test_no_choice_rests_on_an_unread_state(self):
        run = self.prepare()
        self.ended(run)
        self.poll()
        before = self.standing(run)
        with self.unread(run):
            for words in (("--skip", "one", "--reason", "unused"), ("--retry", "one")):
                with self.assertRaisesRegex(q.Problem, "can't be read"):
                    self.control(*words)
            with self.assertRaisesRegex(q.Problem, "can't be read"):
                early_dispatch.accept(q, self.root, run)
        self.assertEqual(self.standing(run), before)

    def test_a_prepared_setup_waits_for_its_turn_while_its_state_cannot_be_read(self):
        run = self.prepare()
        self.ended(run)
        self.assertEqual(early_dispatch.accept(q, self.root, run)["prepared"], run)
        with q.locked(self.root) as data:
            queue_state.transition(data["entries"][0], "remove", "person", "test finished active")
        for number in (1, 2):
            with self.subTest(read=number), self.unread(run, "denied", only=number):
                out = q.cmd_next(self.root, False)
                self.assertEqual((out["waitingFor"], self.entry("one")["preparation"]["state"]), (run, "ready"))
                self.assertIn("can't be read", out["next"])
        q.cmd_next(self.root, False)
        self.assertEqual(self.entry("one")["preparation"]["state"], "consumed")


    # guards: esc-dfed56019f3a48c29ea73c74c36184cd
    def test_a_state_that_is_gone_or_replaced_after_its_check_refuses_the_handoff(self):
        run = self.prepare()
        self.ended(run)
        early_dispatch.accept(q, self.root, run)
        with q.locked(self.root) as data:
            queue_state.transition(data["entries"][0], "remove", "person", "test finished active")
            for other in data["entries"][2:]:
                queue_state.settings_of(other)["earlySetup"] = "no"
        before, path = self.entry("one"), run_record.Run(self.root, run).path
        real, whole = Path.read_text, path.read_text()
        other = lambda **fields: json.dumps({**json.loads(whole), **fields})
        for left, why in ((None, "is gone"), ("{}", "is gone"), *((left, "has changed") for left in (
                other(queue=None), other(queue={}), other(session=None), other(session="another"), other(workspace="another"), other(legs=[{}, {}]),
                other(loop={"pid": os.getpid()})))):
            with self.subTest(why, left=left):
                path.write_text(whole)

                def read_text(file, *args, **kwargs):  # the first read is the check
                    text = real(file, *args, **kwargs)
                    if file == path and text == whole:
                        path.unlink() if left is None else path.write_text(left)
                    return text
                with patch.object(Path, "read_text", read_text):
                    out = q.cmd_next(self.root, False)
                self.assertEqual(out["waitingFor"], run)
                self.assertIn(f"the state of {run} {why} since its check: llm-dlc/loop-summaries/single-{run}/watch.json", out["next"])
                self.assertEqual({**self.entry("one"), "preparation": {**self.entry("one")["preparation"], "foregroundAt": None}},
                                 {**before, "preparation": {**before["preparation"], "foregroundAt": None}})
                self.assertEqual((len(self.starts), self.budget.active, ("land", run) in self.actions), (1, set(), False))


class Launches:
    """The writer's real ledger in a file of the test's own, and what the writer does with a run's launch."""
    name = "made-up"

    def keep_ledger(self, folder):
        self.path = folder / "events.sqlite"
        self.path.write_bytes(empty_ledger())
        self.writer = self.enterContext(patch("factory.landing.writer_workspace.configured", return_value=SimpleNamespace(ledger=self.ledger)))
        self.enterContext(self.ledger())  # an open one spares each of the others its clean-up
        self.enterContext(patch.object(self.budget, "release", self.release))

    def release(self, run):
        """The budget's own, at a moment in which the writer can't reserve for a new launch."""
        with contextlib.closing(sqlite3.connect(self.path, timeout=0, isolation_level=None)) as other:
            with self.assertRaisesRegex(sqlite3.OperationalError, "locked"):
                other.execute("BEGIN IMMEDIATE")
        Capacity.release(self.budget, run)

    def ledger(self):
        from factory.landing.writer_ledger import Ledger
        ledger = Ledger(self.path)
        ledger.db.execute("PRAGMA synchronous=OFF")  # nothing here has to survive a crash
        return ledger

    def launch(self, leg, state):
        """What the writer knows of this leg. With its reservation it takes the run's share of the machine."""
        with self.ledger() as ledger, ledger.transaction():
            ledger.issue("made-up", leg, "ContinueRun", "run/" + self.name, {"run": self.name, "leg": leg}, [])
            if state == "launching":
                self.budget.reserve(self.name, "setup")
            ledger.answer(leg, state, {"state": state})


class Released(Launches, unittest.TestCase):
    """The rule by itself: what a stopped run holds goes back only if no other launch of it is open."""
    def setUp(self):
        self.budget = Capacity()
        self.keep_ledger(Path(self.enterContext(tempfile.TemporaryDirectory())))

    def after(self, leg):
        """Whether the end of LEG gives the reservation back, by the answer and by the budget, which have to agree."""
        self.budget.active = {self.name}
        info = leg and {"launchIntent": leg, "loop": {"ended": "then"}}
        answer = early_dispatch.released(self.root, self.name, self.budget, info)
        self.assertEqual(self.budget.active, set() if answer else {self.name})
        return answer
    root = None  # the stand-in for the writer doesn't ask for it

    # guards: esc-d6388db654734e61890097106335b333
    def test_only_an_open_launch_of_another_leg_keeps_the_reservation(self):
        self.assertTrue(self.after("first"), "the writer knows no launch at all")
        for state, open_ in (("recorded", False), ("preparing", False), ("launching", True), ("launch_unknown", True), ("started", True), ("completed", False)):
            self.launch("second", state)
            self.assertEqual([self.after(leg) for leg in ("first", None, "second")], [not open_, not open_, True], state)
        self.launch("third", "launching")
        self.launch("third", "cancelled")
        self.assertTrue(self.after("second"), "one that was given up holds nothing")

    # guards: esc-d6388db654734e61890097106335b333
    def test_no_launch_comes_between_the_question_and_the_release(self):
        self.assertTrue(self.after("first"), "`release` looks at the ledger's lock")
        self.writer.assert_called_once_with(None)  # one connection asks and holds the lock
        with contextlib.closing(sqlite3.connect(self.path, isolation_level=None)) as other:
            other.execute("BEGIN IMMEDIATE")  # and the other way round: the writer is reserving
            with patch("sqlite3.connect", lambda *args, real=sqlite3.connect, **kwargs: real(*args, **{**kwargs, "timeout": 0})):
                self.assertFalse(self.after("first"))
            other.execute("ROLLBACK")
        from factory.landing.writer_ledger import Ledger
        for step in ("__init__", "selected"):
            with patch.object(Ledger, step, side_effect=sqlite3.OperationalError("made up")):
                self.assertFalse(self.after("first"), step)
        self.assertTrue(self.after("first"))


class NextLeg(Launches, unittest.TestCase):
    """The queue while a setup's next leg is being started: the writer has reserved for it, and the run's state shows the leg before."""
    poll, entry, prepare, control, permitted = Advance.poll, Advance.entry, Advance.prepare, Advance.control, Advance.permitted
    run_state, ended, controller = Advance.run_state, Advance.ended, UnreadState.controller
    briefs = "active", "one"

    def setUp(self):
        UnreadState.setUp(self)
        self.keep_ledger(self.root)
        self.name = self.prepare()
        run_record.Run(self.root, self.name).update(launchIntent="first")
        self.ended(self.name)
        self.launch("first", "completed")
        self.budget.jobs_by_run[self.name] = {"outstanding": [], "returnedSince": ["job"]}
        self.poll()
        self.assertEqual((self.entry("one")["preparation"]["state"], self.budget.active), ("stopped", set()), "the end of a leg gives its own back")

    # guards: esc-d6388db654734e61890097106335b333
    def test_a_leg_that_is_being_started_keeps_its_reservation(self):
        before = self.entry("one")["preparation"]
        self.launch("second", "launching")
        event, = self.poll()
        self.assertIn(f"single_run.py stop {self.name}", event["attention"])
        self.launch("second", "started")
        self.assertEqual((self.poll(), self.budget.active), ([], {self.name}), "said once")
        self.assertEqual(self.entry("one")["preparation"], {**before, "attention": event["attention"]})
        run_record.Run(self.root, self.name).update(launchIntent="second", legs=[{}, {}], loop={"pid": os.getpid()})
        self.poll()
        prep = self.entry("one")["preparation"]
        self.assertEqual((prep["state"], prep["attention"], self.budget.active), ("running", None, {self.name}))
        run_record.Run(self.root, self.name).update(loop={"ended": "2026-12-15T10:00:00Z", "status": 0})
        self.poll()  # the end of the same leg, although the writer hasn't heard of it yet
        self.assertEqual((self.entry("one")["preparation"]["legs"], self.budget.active), (2, set()))

    # guards: esc-d6388db654734e61890097106335b333
    def test_a_launch_without_an_answer_keeps_its_reservation_if_the_writer_knows_of_it(self):
        self.control("--skip", "one", "--reason", "made up")
        for known, state in ((False, "blocked"), (True, "reserved")):
            self.control("--retry", "one")
            def lost(root, entry, settings, run, common):
                self.name = run
                if known:
                    self.launch("lost", "launching")
                raise q.Problem("transport lost")
            with patch.object(q, "launch_setup", lost):
                self.assertIn("transport lost", self.poll()[-1]["blocked"])
            self.assertEqual((self.entry("one")["preparation"]["state"], self.budget.active), (state, {self.name} if known else set()))

    # guards: esc-d6388db654734e61890097106335b333
    def test_a_landing_gives_back_only_what_the_landed_leg_held(self):
        def land(root, action, run):
            if meanwhile:
                self.launch(meanwhile, "launching")
            return {"commit": "e"*40}
        for meanwhile, kept in ((None, set()), ("second", {self.name})):
            self.budget.active = {self.name}
            with q.locked(self.root) as data, patch.object(q, "run_tool", land), patch.object(q.landing, "pending_decision_paths", return_value=[]):
                data["entries"][0].update(state="setup", done=["setup-start"], runs={"setup": self.name})
                self.assertIsNone(q.land_phase(self.root, data, data["entries"][0], "setup-land", True))
            self.assertEqual(self.budget.active, kept)

    def launched_after(self, step, leg):
        """The writer reserves for LEG right after this step of a command."""
        real = getattr(early_dispatch, step)

        def then_a_launch(*args):
            out = real(*args)
            self.launch(leg, "launching")
            return out
        return patch.object(early_dispatch, step, then_a_launch)

    # guards: esc-d6388db654734e61890097106335b333
    def test_a_setup_is_not_accepted_while_its_next_leg_starts_and_a_skip_takes_nothing_from_it(self):
        self.budget.jobs_by_run.clear()
        before = self.entry("one")
        for step in ("_controller", "_receipt"):  # before the evidence is read, and after it
            with self.launched_after(step, "second"), self.assertRaisesRegex(q.Problem, f"next leg is being started.*stop {self.name}"):
                early_dispatch.accept(q, self.root, self.name)
            self.assertEqual((self.entry("one"), self.budget.active), (before, {self.name}))
        with self.assertRaisesRegex(q.Problem, "wait for"):
            self.control("--skip", "one", "--reason", "made up")
        self.launch("second", "cancelled")
        with self.launched_after("configure", "third"):
            self.control("--skip", "one", "--reason", "made up")
        self.assertEqual((self.entry("one")["preparation"]["state"], self.budget.active), ("cancelled", {self.name}))


class HostBudgetQueueReads(unittest.TestCase):
    def test_host_budget_jobs_does_not_cache_unavailable_view_and_rejects_root_workspace_head(self):
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            budget = object.__new__(q.machine_budget.HostBudget)
            budget.root = root
            (root / ".jj").mkdir()
            workspace = "early-setup-" + "a" * 32
            run_record.Run(root, "prep-test").update(workspace=workspace)
            first, second = "c" * 40, "d" * 40

            def view(*heads, code=0, queue="available", live="available", jobs=()):
                return subprocess.CompletedProcess([], code, json.dumps({
                    "schema": q.run_common.VIEW, "idle": None if code else not jobs, "jobs": jobs,
                    "snapshot": {"views": {"queue": queue, "live": live}, "queueHeads": heads},
                }), "")

            def listed(*parents, name=workspace):
                return subprocess.CompletedProcess([], 0, name + "\0" + " ".join(parents) + "\0", "")

            for failure in [view(queue="unavailable: git ls-tree"), view(first, code=4, live="unavailable"),
                            view(first, jobs=None)]:
                with patch("subprocess.run", return_value=failure) as sub:
                    with self.assertRaises(q.machine_budget.QueueReadError):
                        budget.jobs("prep-test")
                    self.assertEqual(sub.call_count, 1)
                    self.assertIsNone(getattr(budget, "_view", None))

            # One listing checks all parents. A retry needs a fresh view even within the cache lifetime.
            merged = listed(first, second)
            job = {"id": "pin", "labels": {"proof-producer": ["prep-test"]}, "state": "queued"}
            complete = view(first, second, jobs=[job])
            with patch("subprocess.run", side_effect=[view(first), merged, complete, merged, merged]) as sub:
                with self.assertRaisesRegex(q.machine_budget.QueueReadError, second[:12]):
                    budget.jobs("prep-test")
                self.assertEqual(budget.jobs("prep-test")["outstanding"], ["pin"])
                self.assertEqual(budget.observed_view()["snapshot"]["queueHeads"], [first, second])
                self.assertEqual(budget.jobs("prep-test")["all"], 1)
                self.assertEqual(sub.call_count, 5)

            with patch("subprocess.run", side_effect=[view(first, jobs=[None]), listed(first)]):
                with self.assertRaisesRegex(q.machine_budget.QueueReadError, "invalid job"):
                    budget.jobs("prep-test", "2099-01-01T00:00:00Z")
                with self.assertRaises(q.machine_budget.QueueReadError):
                    budget.observed_view()

            with patch("subprocess.run", return_value=listed(first, q.run_common.JJ_ROOT_COMMIT)):
                with self.assertRaisesRegex(q.machine_budget.QueueReadError, "empty root commit"):
                    budget.workspace_heads("prep-test")
            with patch("subprocess.run", return_value=listed(first, name="default")):
                self.assertEqual(budget.workspace_heads("prep-test"), [])
                # Without its state nobody knows the workspace, so its jobs can't be told from none.
                run_record.Run(root, "prep-test").path.write_text("{")
                with self.assertRaisesRegex(q.machine_budget.QueueReadError, "can't be read"):
                    budget.workspace_heads("prep-test")

    def test_early_setup_workspace_shape_matches_only_32_hex_generations(self):
        valid = "early-setup-" + "0123456789abcdef" * 2
        self.assertTrue(early_setup.is_workspace(valid))
        for other in (
            None,
            "",
            "early-setup",
            "early-setup-",
            "early-setup-queue-read-fix",
            "early-setup-deadbeef",
            "early-setup-" + "a" * 31,
            "early-setup-" + "a" * 33,
            "early-setup-" + "A" * 32,
        ):
            self.assertFalse(early_setup.is_workspace(other), repr(other))
        data = {"entries": []}
        self.assertEqual(
            early_setup.launch_refusal(Path("."), data, {}, "ordinary-run", None, valid),
            "missing early setup authorization",
        )
        self.assertIsNone(
            early_setup.launch_refusal(Path("."), data, {}, "ordinary-run", None, "early-setup-queue-read-fix"),
        )
