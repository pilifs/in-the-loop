#!/usr/bin/env python3
"""Tests for a family's proving session that starts as a compacted fork of its parent brief's session
(proving.py, `members.domain.session=parent-fork`, `members.domain.forkLife=round|brief`).
Run: python3 llm-dlc/tools/test_forked_proving.py

On test_round_handoff.py's made-up campaign: a brief that delegates rounds, a line whose cases are worked by
stand-ins, and no model. **A case's domain start goes through the queue's real step here** (brief_queue.step), with
the run tool a stand-in that records what the start was given: whether a fork is asked for, of which session, and
whether its copy is compacted first, is read from the very arguments `single_run.py start` would get. What the
clients then do with them is test_single_run.py's, test_feature_loop.py's and test_agent_client.py's."""
from __future__ import annotations

import hashlib
import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

import brief_queue
import fork_record
import proving
import round_handoff
import rounds
import single_run
from test_round_handoff import FABLE, Campaign, position
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

REAL_STEP = brief_queue.step   # before any test stands in for it


class Forks(Campaign):
    """The campaign, with the domain start of a case of a proving session taken by the real step."""

    def setUp(self):
        super().setUp()
        self.stories = None     # the text a fork writes as its story of each case, or None: it writes none
        self.can_fork = True    # whether a copy of the parent's session can be made on this machine (single_run.fork_source)
        for p in (mock.patch.object(brief_queue, "onto_line", lambda root, workspace: "as it is"),
                  mock.patch.object(single_run, "fork_source", lambda root, client, session: self.root if self.can_fork else None)):
            p.start()
            self.addCleanup(p.stop)

    def case_step(self, root, data, e, s, due, finished):
        if due == "domain-land" and proving.key_of(e) and self.stories:
            # The fork wrote the story of the case in the case's folder, and the turn's landing takes it to the line.
            (self.root / fork_record.story_path(e["project"])).write_text(self.stories.format(entry=e["name"]))
        if due != "domain-start" or not proving.key_of(e):
            return super().case_step(root, data, e, s, due, finished)
        self.case_steps.append((e["name"], due))
        pair_file = self.root / e["project"] / "comparison.json"
        pair = json.loads(pair_file.read_text())
        pair.setdefault("setup", {"request": f"{e['project']}/setup/request.json"})
        pair_file.write_text(json.dumps(pair))
        out = REAL_STEP(root, data, e, s, due, finished)
        if given := os.environ.get("ITL_PROOF_VIEW"):   # what the dispatcher gave the start to hide (proof_line.marker)
            self.views_given[out["started"]] = given
        record = single_run.Run(root, out["started"]).read()
        self.case_starts.append({"run": out["started"], "stage": "domain", "with": (record["client"], record["model"], record["effort"]),
                                 "session": record["session"], "fresh": not record.get("continued"), "workspace": record.get("workspace")})
        self.transcript(record["session"]).parent.mkdir(parents=True, exist_ok=True)
        self.transcript(record["session"]).write_text("{}\n")
        return out

    # -- reading what the starts were given
    def start_args(self, run: str) -> list[list[str]]:
        return [args for command, name, args in self.started if command == "start" and name == run and "--prompt-file" in args]

    def given(self, run: str, flag: str, leg: int = 0):
        args = self.start_args(run)[leg]
        return args[args.index(flag) + 1] if flag in args else None

    def session_of(self, run: str) -> str:
        return single_run.Run(self.root, run).read()["session"]

    def forking(self, parent: str, *more: str) -> None:
        code, _, err = self.queue("families", "set", parent, "members.domain.session=parent-fork", *more)
        self.assertEqual(code, 0, err)

    def round(self, parent: str, round_: str, *positions: dict, **more) -> None:
        """Declare a round, hand the brief's run over, and work the queue until the brief is returned to."""
        self.delegate(parent, round_, list(positions), **more)
        self.hand_off(self.brief_run(parent))
        self.drain()

    def brief_run(self, parent: str) -> str:
        """The brief's own run as it is now: a brief returned to in a new session has a new run."""
        return self.named(parent)["runs"]["domain"]

    def domain_runs(self) -> list[str]:
        return [row["run"] for row in self.case_starts if row["stage"] == "domain"]

    def receipt(self, parent: str, round_: str) -> dict:
        return json.loads((self.root / self.named(parent)["rounds"][round_]["results"]).read_text())


class OwnedPullRequests(Forks):
    @cost("tool")
    def test_a_waiting_pr_hands_the_fork_to_a_second_pr_then_continues_its_own_run(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        # The brief switch alone overrides a round-lived family and is frozen at staging.
        self.forking(parent, "members.domain.forkLife=round")
        self.assertEqual(self.queue("set", parent, "proofMode=single-parent")[0], 0)
        source = self.declaration(parent, "1", [position("alpha", 11)])
        self.assertIn("single-parent", self.queue("delegate", source)[2])
        self.assertEqual(self.queue("set", parent, "proofMode=two-pr-fork")[0], 0)
        self.delegate(parent, "1", [position("alpha", 11), position("beta", 12), position("gamma", 13)])
        self.assertEqual(self.queue("set", parent, "proofMode=single-parent")[0], 0)
        self.hand_off(parent)
        runs = [f"pr-up-{n}-brief" for n in (11, 12, 13)]

        def reach(run, leg=1):
            record = single_run.Run(self.root, run)
            for _ in range(25):
                self.poll()
                if record.running() and len(record.read()["legs"]) == leg:
                    return record
                for active in self.running():
                    if active not in runs:
                        self.end(active)
            self.fail(f"{run} never started leg {leg}")

        a = reach(runs[0])
        self.job_out[a.name] = ["job-a"]
        self.end(a.name)
        # The landing command enforces the case scope and cleanliness. A refusal cannot
        # reassign the checkout or mark A done. Let other phases finish while A waits.
        actual_tool = brief_queue.run_tool
        refused = []
        def fail_checkpoint(root, command, name, *args):
            if command == "land" and name == a.name:
                refused.append(name)
                raise brief_queue.Problem("uncommitted case work")
            return actual_tool(root, command, name, *args)
        with mock.patch.object(brief_queue, "run_tool", fail_checkpoint):
            for _ in range(12):
                self.poll()
                if refused:
                    break
                for active in self.running():
                    self.end(active)
        self.assertTrue(refused)
        self.assertNotIn("jobCheckpoint", self.named(a.name))
        self.assertNotIn(runs[1], self.domain_runs())
        b = reach(runs[1])
        first = self.named(a.name)
        self.assertEqual(first["jobCheckpoint"]["session"], b.read()["session"])
        self.assertNotIn("domain-land", first["done"])
        self.assertIn(a.name, self.landed)
        self.assertEqual(self.session_of(a.name), self.session_of(b.name))
        self.assertTrue(any(r["job"] == "job-a" and r["level"] == "wait" and r["source"] == "queue"
                            for r in first["jobObservations"]))
        # A's result arriving during B's turn cannot replace B's workspace marker.
        self.job_out[a.name] = []
        self.poll()
        self.assertFalse(a.running())
        self.assertTrue(b.running())
        shared = [r for r in self.named(a.name)["jobObservations"] if r["reason"] == "waiting-for-proving-session"]
        self.assertTrue(shared)
        self.assertEqual((shared[0]["source"], shared[0]["level"], shared[0]["observedAt"]),
                         ("proving-session", "wait", first["jobCheckpoint"]["at"]))
        self.job_out[a.name] = ["job-a"]
        self.job_out[b.name] = ["job-b"]
        self.end(b.name)
        self.poll()
        self.assertNotIn(runs[2], self.domain_runs(), "only two unfinished PRs")

        self.job_out[a.name] = []
        reach(a.name, 2)
        self.assertNotIn("jobCheckpoint", self.named(a.name))
        self.assertIn("jobCheckpoint", self.named(b.name))
        a.continuation(a.read()).touch()
        self.end(a.name)
        self.policy(maxStarts=1)
        self.poll()
        self.assertFalse(a.running(), "a technical continuation respects the model budget")
        self.policy(maxStarts="unlimited")
        commit = brief_queue.commit

        def interrupted(root, paths, title, body):
            if title == "Record the continued project phase":
                raise InterruptedError("watcher stopped after the leg started")
            return commit(root, paths, title, body)

        with mock.patch.object(brief_queue, "commit", interrupted):
            self.poll()
        reach(a.name, 3)
        ledger = self.data()["assemblyLedger"]["admissionLog"]
        self.assertEqual(sum(r.get("continuation") == "owner-2" and r["run"] == a.name for r in ledger), 1)
        self.assertFalse(a.continuation(a.read()).exists(), "a technical continuation was for one leg")
        self.end(a.name)
        self.job_out[b.name] = []
        self.drain()
        self.assertEqual(len(self.receipt(parent, "1")["members"]), 3)
        self.assertEqual(self.named(parent)["rounds"]["1"]["proofMode"], "two-pr-fork")
        returned = single_run.Run(self.root, self.brief_run(parent)).read()["queue"]
        self.assertIn("I trust you to carry this brief through in your own session.", single_run.proof_guidance(returned))
        self.assertEqual(len({self.session_of(run) for run in runs}), 1)
        self.assertEqual(len(self.named(parent)["phases"]), 1, "one parent return for the whole batch")
        self.assertEqual(self.named(a.name)["member"]["settings"]["domain"]["forkLife"], "brief")


class TheFirstTurnForksTheParent(Forks):
    def test_the_first_case_starts_as_a_compacted_fork_of_the_briefs_session_and_the_second_continues_the_fork(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        brief_session = self.session_of(parent)
        self.forking(parent)
        self.round(parent, "1", position("alpha", 11), position("beta", 12))
        first, second = self.domain_runs()
        self.assertEqual((self.given(first, "--fork"), "--compact-first" in self.start_args(first)[0], self.given(first, "--session")),
                         (brief_session, True, None), "the key's first turn is a copy of the brief's session, compacted before its first text")
        fork = self.session_of(first)
        self.assertNotEqual(fork, brief_session)
        self.assertEqual((self.given(second, "--session"), self.given(second, "--fork"), "--compact-first" in self.start_args(second)[0]),
                         (fork, None, False), "the round's second case is the next turn of the fork: nothing is forked or compacted again")
        self.assertEqual(self.session_of(parent), brief_session, "the brief's own run keeps its session: no case wrote to it")
        key = f"{parent}/claude"
        (row,) = self.data()["proving"][key]["sessions"]
        self.assertEqual((row["session"], row["start"], row["forkOf"]["session"], row["forkOf"]["entry"], row["life"], row["rounds"]),
                         (fork, "parent-fork", brief_session, parent, "round", [{"parent": parent, "round": "1"}]))
        self.assertEqual([t["entry"] for t in row["turns"]], [first, second])
        self.assertEqual(self.data()["sessions"][fork]["parent"], brief_session, "the queue's record of sessions knows the fork's parent")

    def test_the_first_text_says_whose_checkout_it_is_and_names_the_record_and_every_turn_is_told_where_its_story_goes(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.forking(parent)
        self.round(parent, "1", position("alpha", 11), position("beta", 12))
        first, second = self.domain_runs()
        text, later = self.prompts[first][0], self.prompts[second][0]
        record = fork_record.path_of(parent)
        workspace = proving.workspace(f"{parent}/claude")
        self.assertIn(record, text)
        self.assertIn(workspace, text, "the first text says which checkout is the fork's own")
        self.assertRegex(text, r"(?s)never edit|not.{0,80}edit", "and that the brief's workspace is not to be edited")
        for said in (text, later):
            self.assertIn(fork_record.story_path(self.named(first)["project"] if said is text else self.named(second)["project"]), said)
        self.assertIn(record, later, "a later turn of the fork is reminded of the record")
        self.assertLess(text.index(record), text.index("Proof Workflow review belongs"), "the handoff comes before the case's own text")

    def test_the_cases_follow_the_briefs_client_and_its_model_and_effort_unless_the_family_sets_them(self):
        parent = self.product("campaign-brief.md", "client=codex", "model=gpt-6.2-astra", "effort=max")
        self.poll()
        self.forking(parent)
        self.round(parent, "1", position("alpha", 11))
        (first,) = self.domain_runs()
        self.assertEqual(self.began(first)["with"], ("codex", "gpt-6.2-astra", "max"), "a fork can only be made on the brief's own client")
        self.assertEqual(self.named(first)["member"]["proving"], f"{parent}/codex")
        origin = self.named(first)["member"]["settingsFrom"]["domain"]
        self.assertIn(f"its parent {parent}", origin["client"])
        # The family may name the model and the effort its cases are worked with; the client stays the brief's.
        code, _, err = self.queue("families", "set", parent, "members.domain.effort=xhigh")
        self.assertEqual(code, 0, err)
        # The brief was returned to in a new run (its Codex session was not there to continue): round 2 forks that one.
        returned_in = self.brief_run(parent)
        self.assertNotEqual(returned_in, parent)
        self.round(parent, "2", position("gamma", 13))
        second = self.domain_runs()[-1]
        self.assertEqual(self.began(second)["with"], ("codex", "gpt-6.2-astra", "xhigh"))
        self.assertEqual(self.given(second, "--fork"), self.session_of(returned_in), "the session the brief's last leg ran in")


class TheForksLife(Forks):
    def two_rounds(self, life: str) -> tuple[str, str, str, str, list[dict]]:
        parent = self.product("campaign-brief.md")
        self.poll()
        self.forking(parent, f"members.domain.forkLife={life}")
        self.round(parent, "1", position("alpha", 11))
        brief_session = self.session_of(self.brief_run(parent))
        self.round(parent, "2", position("beta", 12))
        one, two = self.domain_runs()
        # Which life each case ran under is in its round's receipt, with what its session was forked from.
        for round_, run in (("1", one), ("2", two)):
            (member,) = self.receipt(parent, round_)["members"]
            fork = member["outcome"]["effective"]["fork"]
            self.assertEqual((member["forkLife"], fork["life"], fork["session"]), (life, life, self.session_of(run)))
        return parent, brief_session, one, two, self.data()["proving"][f"{parent}/claude"]["sessions"]

    def test_under_the_life_round_the_next_round_forks_the_brief_afresh(self):
        parent, brief_session, one, two, rows = self.two_rounds("round")
        self.assertEqual((self.given(two, "--fork"), "--compact-first" in self.start_args(two)[0], self.given(two, "--session")),
                         (brief_session, True, None), "round 2's first case forks the brief's session again, as it is after the brief read round 1")
        self.assertNotEqual(self.session_of(one), self.session_of(two))
        self.assertEqual([(r["life"], [x["round"] for x in r["rounds"]], "ended" in r) for r in rows],
                         [("round", ["1"], True), ("round", ["2"], True)])
        self.assertIn("round 1", rows[0]["ended"]["why"])
        self.assertEqual({r["session"] for r in self.logged("proving-session-ended")}, {self.session_of(one), self.session_of(two)})
        self.assertEqual(self.receipt(parent, "2")["members"][0]["outcome"]["effective"]["fork"]["of"], brief_session)

    def test_under_the_life_brief_one_fork_serves_all_the_briefs_rounds(self):
        parent, brief_session, one, two, rows = self.two_rounds("brief")
        self.assertEqual((self.given(two, "--session"), self.given(two, "--fork"), "--compact-first" in self.start_args(two)[0]),
                         (self.session_of(one), None, False), "round 2's case is the next turn of the fork round 1 began")
        self.assertEqual([(r["life"], [x["round"] for x in r["rounds"]], "ended" in r) for r in rows], [("brief", ["1", "2"], False)])
        self.assertEqual(self.logged("proving-session-ended"), [])

    def test_a_fork_with_the_life_brief_is_closed_when_its_brief_ends(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.forking(parent, "members.domain.forkLife=brief")
        self.round(parent, "1", position("alpha", 11))
        key = f"{parent}/claude"
        self.assertTrue(self.data()["proving"][key].get("session"), "it is kept while the brief may declare another round")
        self.hand_off(self.brief_run(parent), "stop")
        self.drain()
        rec = self.data()["proving"][key]
        self.assertEqual((self.named(parent)["state"], rec.get("session"), "ended" in rec["sessions"][0]), ("done", None, True))
        self.assertIn(f"the brief {parent} ended", rec["sessions"][0]["ended"]["why"])

    def test_a_life_the_family_changes_between_two_rounds_is_the_next_rounds_and_its_receipt_agrees_with_itself(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.forking(parent, "members.domain.forkLife=brief")
        self.round(parent, "1", position("alpha", 11))
        brief_session = self.session_of(self.brief_run(parent))
        self.forking(parent, "members.domain.forkLife=round")
        self.round(parent, "2", position("beta", 12))
        one, two = self.domain_runs()
        self.assertEqual((self.given(two, "--fork"), self.given(two, "--session")), (brief_session, None),
                         "round 2's case has the life `round`: it does not continue the fork that was to serve the whole brief")
        (member,) = self.receipt(parent, "2")["members"]
        self.assertEqual((member["forkLife"], member["outcome"]["effective"]["fork"]["life"]), ("round", "round"))
        ended = [r for r in self.logged("proving-session-ended") if r["session"] == self.session_of(one)]
        self.assertIn("the family's setting changed since it began", ended[0]["why"])

    def test_a_fork_that_was_at_work_when_its_brief_was_abandoned_is_ended_when_its_turn_lands(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.forking(parent)
        self.delegate(parent, "1", [position("alpha", 11)])
        self.hand_off(parent)
        for _ in range(40):   # up to the first turn of the fork, which is left at work
            self.poll()
            if self.domain_runs():
                break
            for run in self.running():
                self.end(run)
        (case,) = self.domain_runs()
        key = f"{parent}/claude"
        code, _, err = self.queue("rounds", "abandon", parent, "--reason", "given up")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.data()["proving"][key].get("session"), self.session_of(case), "a turn is open in it: it is not ended under the case")
        self.drain()
        rec = self.data()["proving"][key]
        self.assertEqual((rec.get("session"), "ended" in rec["sessions"][0]), (None, True), "it ended when the turn that held it had landed")
        self.assertIn("was at work then", rec["sessions"][0]["ended"]["why"])
        self.assertEqual([r["session"] for r in self.logged("proving-session-ended")], [self.session_of(case)])

    def test_a_fork_over_its_compaction_point_under_handover_new_is_replaced_by_a_fork_and_never_by_a_cold_session(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        brief_session = self.session_of(parent)
        self.forking(parent)
        real = brief_queue.handover
        # The fork is found over its compaction point at the round's second case, and the setting is to leave it behind.
        over = lambda root, s, session: ({**real(root, s, session), "did": "new-session", "why": "over the threshold (handover=new)"}
                                         if session != brief_session and self.domain_runs() else real(root, s, session))
        with mock.patch.object(brief_queue, "handover", over):
            self.round(parent, "1", position("alpha", 11), position("beta", 12))
        first, second = self.domain_runs()
        self.assertEqual((self.given(second, "--fork"), "--compact-first" in self.start_args(second)[0], self.given(second, "--session")),
                         (brief_session, True, None), "the case starts a new copy of the brief's session")
        one, two = self.data()["proving"][f"{parent}/claude"]["sessions"]
        self.assertEqual((two["start"], two["life"], two["forkOf"]["session"], "ended" in one), ("parent-fork", "round", brief_session, True))
        self.assertIn("You are a fork of the session", self.prompts[second][0], "and is told what it is, as any fork's first turn")

    def test_a_workspace_closed_after_the_forks_life_ended_still_names_the_session_that_is_replaced(self):
        data = {"proving": {"fam/claude": {"client": "claude", "family": "fam", "session": "s-1", "turns": [], "sessions": [
            {"session": "s-1", "start": "parent-fork", "life": "round", "rounds": [{"parent": "brief", "round": "1"}], "turns": []}]}}, "entries": []}
        proving.retire(data, "fam/claude", why="its round was sealed", at="t1")
        closed = proving._close(data, "fam/claude", why="a turn that will not land left its work there", at="t2", entries=["pr-x"])
        self.assertEqual(closed["session"], "s-1")
        proving.began(data, "fam/claude", {"name": "pr-y", "member": {}}, "pr-y", "s-2", client="claude", family="fam", at="t3")
        self.assertEqual(data["proving"]["fam/claude"]["replaced"][-1]["from"], "s-1")

    def test_two_versions_of_a_sessions_row_that_a_merge_of_the_queues_file_kept_are_read_as_one(self):
        row = {"session": "s-1", "start": "parent-fork", "life": "round", "rounds": [{"parent": "brief", "round": "1"}], "turns": [{"entry": "a", "run": "a"}]}
        data = {"proving": {"fam/claude": {"session": "s-1", "turns": [], "sessions": [
            dict(row), {**row, "turns": [{"entry": "a", "run": "a"}, {"entry": "b", "run": "b"}], "ended": {"at": "t", "why": "its brief was abandoned"}}]}}}
        one = proving._row(data["proving"]["fam/claude"])
        self.assertEqual((len(data["proving"]["fam/claude"]["sessions"]), [t["entry"] for t in one["turns"]], one["ended"]["why"]),
                         (1, ["a", "b"], "its brief was abandoned"))

    def test_a_case_of_another_round_does_not_continue_a_fork_that_served_a_round(self):
        """`renew`: when the seal did not end the fork (a case of it was still to land), the next round's first case does."""
        data = {"proving": {"fam/claude": {"client": "claude", "family": "fam", "session": "s-1", "turns": [], "sessions": [
            {"session": "s-1", "start": "parent-fork", "life": "round", "rounds": [{"parent": "brief", "round": "1"}], "turns": []}]}},
            "entries": []}
        same = {"name": "a", "member": {"parent": "brief", "round": "1", "proving": "fam/claude", "fork": {"life": "round"}}}
        later = {"name": "b", "member": {"parent": "brief", "round": "2", "proving": "fam/claude", "fork": {"life": "round"}}}
        self.assertIsNone(proving.renew(data, "fam/claude", same, at="t"), "a case of the same round is the fork's next turn")
        ended = proving.renew(data, "fam/claude", later, at="t")
        self.assertEqual((ended["session"], data["proving"]["fam/claude"].get("session")), ("s-1", None))
        self.assertIn("serves one round", ended["why"])

    def test_a_case_of_a_forked_session_does_not_continue_a_session_that_is_no_fork(self):
        data = {"proving": {"fam/claude": {"client": "claude", "family": "fam", "session": "s-1", "turns": []}}, "entries": []}
        case = {"name": "a", "member": {"parent": "brief", "round": "1", "proving": "fam/claude", "fork": {"life": "round"}}}
        plain = {"name": "b", "member": {"parent": "brief", "round": "1", "proving": "fam/claude"}}
        self.assertIsNone(proving.renew(data, "fam/claude", plain, at="t"), "a case of the family's plain session goes on in it")
        self.assertIn("no fork", proving.renew(data, "fam/claude", case, at="t")["why"])


class WhenThereIsNothingToFork(Forks):
    def fresh_start(self, parent: str) -> tuple[str, dict]:
        self.round(parent, "1", position("alpha", 11))
        (first,) = self.domain_runs()
        return first, self.data()["proving"][f"{parent}/claude"]["sessions"][0]

    def test_a_flagged_parent_is_not_forked_and_the_first_case_starts_fresh_with_the_reason_on_record(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.forking(parent)
        with brief_queue.locked(self.root) as data:
            proving.flag_session(data, self.session_of(parent), entry="another-brief", why="a filter stopped it", at="2026-12-06T00:00:00Z")
        first, row = self.fresh_start(parent)
        self.assertEqual((self.given(first, "--fork"), "--compact-first" in self.start_args(first)[0], row["start"]), (None, False, "fresh"))
        self.assertIn("flagged", row["fresh"])
        self.assertIn("VF-046", row["fresh"])
        (member,) = self.receipt(parent, "1")["members"]
        self.assertIn("flagged", member["outcome"]["effective"]["fork"]["fresh"], "the receipt says why the case began fresh")
        text = self.prompts[first][0]
        self.assertIn("begins new instead", text)
        self.assertIn("flagged", text, "the first text says why the session is no fork, in the queue's words")
        self.assertNotIn(self.session_of(parent), text, "and does not hand the flagged session's id to the one that begins in its place")
        for words in ("You are a fork", "compacted", "conversation above", "parent's workspace"):
            self.assertNotIn(words, text, "a session that began fresh has no copied conversation and is not told it has one")

    def test_a_session_no_copy_can_be_made_of_here_is_not_forked(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.forking(parent)
        self.can_fork = False
        first, row = self.fresh_start(parent)
        self.assertEqual((self.given(first, "--fork"), row["start"]), (None, "fresh"))
        self.assertIn("no copy of the session", row["fresh"])

    def test_a_parent_with_no_domain_session_yet_starts_its_cases_fresh(self):
        entry = {"name": "pr-x", "member": {"parent": "brief", "proving": "fam/claude", "fork": {"life": "round"}}}
        for parent in (None, {"entry": "brief", "run": None, "session": None}):
            start = proving.source({}, entry, parent)
            self.assertEqual(start["start"], "fresh")
            self.assertIn("no domain session yet", start["fresh"])

    def test_a_policy_hold_flags_the_session_its_run_was_stopped_in_whatever_the_entry(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        session = self.session_of(parent)
        self.end(parent, status=1)
        code, _, err = self.queue("hold", parent, "--policy", "provider-filter-stop", "--reason", "the provider's filter stopped its turn")
        self.assertEqual(code, 0, err)
        flag = proving.flag_of(self.data(), session)
        self.assertEqual((flag["entry"], proving.flag_of(self.data(), "another-session")), (parent, None))
        start = proving.source(self.data(), {"name": "pr-x", "member": {"parent": parent, "proving": f"{parent}/claude", "fork": {}}},
                               {"entry": parent, "run": parent, "session": session, "client": "claude"})
        self.assertEqual(start["start"], "fresh")

    def test_a_session_whose_entry_was_held_by_policy_before_the_list_of_flagged_sessions_existed_is_flagged_too(self):
        held = {"name": "brief", "state": "domain", "runs": {"domain": "brief-p1"},
                "deadLetter": {"since": "2026-12-05T00:00:00Z", "blocker": {"kind": "policy", "stage": "domain", "run": "brief-p1", "why": "a filter stopped it"}}}
        data = {"entries": [], "deadLetter": [held], "sessions": {"s-old": {"worked": [{"entry": "brief", "phase": "domain", "run": "brief-p1"}]},
                                                                  "s-other": {"worked": [{"entry": "brief", "phase": "domain", "run": "brief"}]}}}
        self.assertEqual(sorted(e["name"] for e in brief_queue.dead_letter.everywhere(data)), ["brief"], "the made-up queue holds the entry as the queue does")
        self.assertEqual((proving.flag_of(data, "s-old")["entry"], proving.flag_of(data, "s-other")), ("brief", None),
                         "the session its stopped run worked in, and not another the entry was worked in before")
        del held["deadLetter"]["blocker"]["run"]   # a hold on an entry that was still in the queue names no run: its stage's is the one
        self.assertEqual(proving.flag_of(data, "s-old")["entry"], "brief")
        held["deadLetter"]["blocker"]["kind"] = "person"
        self.assertIsNone(proving.flag_of(data, "s-old"), "an entry a person set aside flags nothing")

    def test_a_brief_that_changed_its_client_since_the_round_was_released_blocks_the_case_and_starts_nothing_cold(self):
        entry = {"name": "pr-x", "member": {"parent": "brief", "proving": "fam/claude", "fork": {"life": "round"}}}
        with self.assertRaisesRegex(ValueError, "a fork is made on the parent's own client"):
            proving.source({}, entry, {"entry": "brief", "run": "brief", "session": "s", "client": "codex"})

    def test_flagged_session_is_never_continued_by_previous_or_hardcoded_assignment(self):
        data = {
            "entries": [], "deadLetter": [],
            "flaggedSessions": {"bad-sess": {"entry": "stopped-brief", "at": "2026-12-10T19:55:51Z", "why": "filter stop"}},
            "sessionHistory": {
                "domain": {"codex": {"last": "bad-sess", "kind": "product", "byKind": {"product": "bad-sess"}}},
                "review": {"agy": {"last": "bad-sess"}},
            },
        }
        self.assertIsNone(brief_queue.previous_session(data, "codex", "product"))
        self.assertIsNone(brief_queue.review_session(data, {"reviewClient": "agy", "reviewSession": "previous"}))
        with self.assertRaisesRegex(brief_queue.Problem, "flagged by a provider policy stop"):
            brief_queue._check_unflagged_session(data, "bad-sess", "next-brief")
        with self.assertRaisesRegex(brief_queue.Problem, "flagged by a provider policy stop"):
            brief_queue.review_session(data, {"reviewClient": "agy", "reviewSession": "bad-sess"})
        # Non-flagged sessions and special keywords are accepted.
        brief_queue._check_unflagged_session(data, "previous", "next-brief")
        brief_queue._check_unflagged_session(data, "new", "next-brief")
        brief_queue._check_unflagged_session(data, "clean-sess", "next-brief")
        self.assertEqual(brief_queue.review_session(data, {"reviewClient": "agy", "reviewSession": "clean-sess"}), "clean-sess")


class AStartThatWasCutOff(Forks):
    def test_how_the_session_began_is_read_from_the_runs_own_record_when_the_queue_did_not_record_the_start(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        brief_session = self.session_of(parent)
        self.forking(parent)
        self.round(parent, "1", position("alpha", 11))
        (case,) = self.domain_runs()
        origin = brief_queue.proving_origin(self.root, case)
        self.assertEqual((origin["start"], origin["forkOf"]["session"], origin["life"]), ("parent-fork", brief_session, "round"),
                         "the start gave the run what the queue would have recorded (--queue-record)")
        # The queue's file as a `next` that was cut off after the start left it: no session of the key on record.
        data = {"proving": {}, "entries": []}
        entry = {"name": case, "project": "p", "member": {"parent": parent, "round": "1", "slot": "alpha--original", "fork": {"life": "round"}}}
        proving.began(data, f"{parent}/claude", entry, case, self.session_of(case), client="claude", family=parent, at="t", origin=origin)
        (row,) = data["proving"][f"{parent}/claude"]["sessions"]
        self.assertEqual((row["start"], row["forkOf"]["session"], entry["member"]["fork"]["of"]), ("parent-fork", brief_session, brief_session))


class AForkTheProviderFlags(Forks):
    def test_it_is_closed_and_the_rounds_next_case_forks_the_brief_again_which_the_flag_does_not_touch(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        brief_session = self.session_of(parent)
        self.forking(parent)
        self.delegate(parent, "1", [position("alpha", 11), position("beta", 12)])
        self.hand_off(parent)
        stopped = None
        for _ in range(40):   # up to the first turn of the fork
            self.poll()
            if self.domain_runs():
                stopped = self.domain_runs()[0]
                break
            for run in self.running():
                self.end(run)
        flagged = self.session_of(stopped)
        self.end(stopped, status=1)
        code, held, err = self.queue("hold", stopped, "--policy", "provider-filter-stop", "--reason", "the provider's filter stopped its turn")
        self.assertEqual(code, 0, err)
        self.assertEqual(held["provingSessionClosed"]["session"], flagged)
        self.drain()
        other = self.domain_runs()[-1]
        key = f"{parent}/claude"
        self.assertNotEqual(other, stopped)
        self.assertEqual((self.given(other, "--fork"), "--compact-first" in self.start_args(other)[0], self.given(other, "--session")),
                         (brief_session, True, None), "the case that waited starts a fork of the brief's session, not of the flagged one")
        self.assertEqual(self.given(other, "--workspace"), proving.workspace(key, 1), "in a workspace that holds nothing of the flagged turn")
        first, second = self.data()["proving"][key]["sessions"]
        self.assertEqual((first["session"], first["flagged"]["entry"], "ended" in first, second["forkOf"]["session"]),
                         (flagged, stopped, True, brief_session))
        self.assertIsNotNone(proving.flag_of(self.data(), flagged))
        self.assertIsNone(proving.flag_of(self.data(), brief_session), "the brief's own session is not flagged by its fork's stop")
        self.assertEqual(self.receipt(parent, "1")["denominator"]["byOutcome"], {"held-by-policy": 1, "reported": 1})


class AForkCaseAndItsView(Forks):
    """Item 4: the fork wins over a view that asks to narrow (the user, 2026-12-06)."""

    def views(self) -> tuple[dict, str]:
        hint = "verification/projects/made/up/hints.md"
        (self.root / hint).parent.mkdir(parents=True, exist_ok=True)
        (self.root / hint).write_text("try the epoch observer first\n")
        self.land("the project's hint", [hint])
        named = [{"path": hint, "sha256": hashlib.sha256(b"try the epoch observer first\n").hexdigest(), "role": "hint"}]
        self.snapshots["c" * 40] = dict(self.line_files)
        return {"given": {"mode": "assisted-assets", "snapshot": "c" * 40, "assets": named, "narrow": True},
                "hidden": {"mode": "blind", "snapshot": "c" * 40, "assets": [], "narrow": True}}, hint

    def test_a_fork_case_under_a_view_that_asks_to_narrow_works_in_the_whole_checkout_and_its_receipt_says_so(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        brief_session = self.session_of(parent)
        views, hint = self.views()
        self.assertEqual(self.queue("set", parent, "proofMode=two-pr-fork")[0], 0)
        # Alpha inherits the brief's fork, gamma also names it, and beta is blind.
        self.delegate(parent, "1", [position("alpha", 11, members=[{"view": "given", "assessment": "a"}]),
                                    position("beta", 12, members=[{"view": "hidden", "assessment": "b"}]),
                                    position("gamma", 13, settings={"domain": {"session": "parent-fork"}}, members=[{"view": "given", "assessment": "c"}])],
                      views=views)
        out = self.hand_off(parent)
        self.assertEqual([r.get("refused") for r in out["released"]], [None] * 3)
        key = f"{parent}/claude"
        alpha, beta, gamma = (self.named(f"pr-up-{n}-{k}") for n, k in ((11, "a"), (12, "b"), (13, "c")))
        for case in (alpha, gamma):
            self.assertEqual((case["member"]["settings"]["domain"]["session"], case["member"]["proving"], case["member"]["label"]),
                             ("parent-fork", key, "assisted"), "the fork wins: the case keeps its session")
            self.assertEqual((case["view"]["narrow"], case["view"]["notApplied"]["session"], rounds.narrows(case["view"]), "withheld" in case["view"]),
                             (True, key, False, False), "its entry keeps the view as declared and says it was not applied")
        self.assertEqual((beta["member"]["settings"]["domain"]["session"], beta["member"].get("proving"), rounds.narrows(beta["view"])),
                         ("fresh", None, True), "a blind member keeps a session of its own, and its view")
        self.assertNotIn("openCases", beta["member"]["settings"]["domain"])
        self.assertIn("its view hidden is `blind`: a session of its own", beta["member"]["settingsFrom"]["domain"]["session"])
        self.assertEqual(("forkLife" in beta["member"]["settings"]["domain"], "fork" in beta["member"], beta["member"]["settingsFrom"]["domain"]["client"]),
                         (False, False, "its kind's settings"), "and nothing of a fork: no life, and its kind's own client, model and effort")
        self.assertEqual(self.submitted_inputs["alpha--a"]["projectHints"], [hint], "the files its view names still reach the case")
        self.drain()
        turns = {row["run"]: row for row in self.case_starts if row["stage"] == "domain"}
        one, blind, two = (turns[f"pr-up-{n}-{k}-brief"] for n, k in ((11, "a"), (12, "b"), (13, "c")))
        self.assertEqual((one["session"], one["workspace"]), (two["session"], two["workspace"]), "two turns of the one fork, in its one checkout")
        self.assertEqual(self.given(one["run"], "--fork"), brief_session)
        self.assertNotEqual(blind["session"], one["session"])
        self.assertEqual({run.startswith("pr-up-12-b") for run in self.views_given}, {True},
                         "only the blind member's runs were given a list of what to hide: no phase of a fork case is narrowed")
        receipt = self.receipt(parent, "1")
        by_slot = {m["slot"]: m for m in receipt["members"]}
        said = by_slot["alpha--a"]["outcome"]["effective"]
        self.assertEqual((said["checkout"], said["viewNotApplied"]["session"], said["fork"]["of"], said["requestedMode"], by_slot["alpha--a"]["label"]),
                         ("whole", key, brief_session, "assisted-assets", "assisted"))
        self.assertIn("asks to narrow its checkout and was not applied", said["checkoutWhy"])
        self.assertIn("The fork wins over the view", said["checkoutWhy"])
        self.assertEqual(by_slot["beta--b"]["outcome"]["effective"]["checkout"], "only its view")
        self.assertNotIn("alpha--a", receipt.get("exposures") or {}, "what a fork case read in its whole checkout is no exposure")

    def test_a_round_may_name_the_fork_for_a_narrowing_view_and_never_for_a_blind_member_or_the_plain_session(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        views, _ = self.views()
        for session, view, said in (("parent-fork", "hidden", "it cannot be `blind`"), ("family", "given", "is not narrowed to a view")):
            code, _, err = self.queue("delegate", self.declaration(parent, "1", [position(
                "alpha", 11, settings={"domain": {"session": session}}, members=[{"view": view, "assessment": "a"}])], views={view: views[view]}))
            self.assertEqual(code, 1)
            self.assertIn(said, err)
        # The family's plain session does not win over a view: such a member works in a session of its own, narrowed.
        self.fable(parent, "members.domain.session=family")
        self.delegate(parent, "1", [position("alpha", 11, members=[{"view": "given", "assessment": "a"}])], views={"given": views["given"]})
        self.hand_off(parent)
        alone = self.named("pr-up-11-a")
        self.assertEqual((alone["member"].get("proving"), "notApplied" in alone["view"], rounds.narrows(alone["view"])), (None, False, True))


class TheRecordOfTheFamilysForks(Forks):
    """Item 5, on the queue's side: when the record is written, and what the brief is told (fork_record.py has the rest)."""

    def test_the_record_gets_each_turns_facts_and_story_when_it_lands_and_the_brief_is_told_to_curate_it_when_the_round_is_back(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        brief_session = self.session_of(parent)
        self.forking(parent)
        self.stories = "## What I set out to do, the approach I took, and what worked\n\nThe story of {entry}.\n"
        self.delegate(parent, "1", [position("alpha", 11), position("beta", 12)])
        self.hand_off(parent)
        record = self.root / fork_record.path_of(parent)
        seen = []
        for _ in range(80):   # as `drain`, reading the record after each poll
            took = self.poll()
            if record.is_file() and (not seen or record.read_text() != seen[-1]):
                seen.append(record.read_text())
            under_way = self.running()
            for run in under_way:
                self.end(run)
            if not under_way and not any(took.get(k) for k in ("startedRuns", "steps", "released", "settledRounds", "families")) and "started" not in took:
                break
        first, second = self.domain_runs()
        fork = self.session_of(first)
        text = record.read_text()
        self.assertIn(fork_record.path_of(parent), self.line_files, "the record is committed with the queue's records")
        self.assertIn(fork, text)
        self.assertIn(brief_session, text, "the entry names the session it was forked from")
        for run in (first, second):
            self.assertIn(f"The story of {run}.", text, "each case's story is taken from the file its fork wrote")
        self.assertTrue(any(f"The story of {first}." in t and f"The story of {second}." not in t for t in seen),
                        "the first turn's story was in the record before the second turn's: it is added at each turn's end")
        told = self.prompts[self.brief_run(parent)][-1]
        self.assertIn("Round 1 of this brief is back", told)
        self.assertIn(fork_record.path_of(parent), told)
        self.assertIn("fork_record.py curated", told, "the brief's curation step is part of what it is told when the round is back")
        report = fork_record.check(self.root, self.data(), parent)
        self.assertTrue(any("curat" in problem for problem in report["problems"]), "and until it has, the record says it waits")

    def test_the_record_is_left_alone_while_a_brief_of_the_family_is_at_work_and_committed_whenever_it_is_there(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.forking(parent)
        self.round(parent, "1", position("alpha", 11))
        brief = self.brief_run(parent)
        with mock.patch.object(fork_record, "refresh", return_value=None) as refresh, mock.patch.object(brief_queue, "commit") as commit:
            with mock.patch.object(brief_queue, "run_state", lambda root, run: "running" if run == brief else "ended"):
                self.assertIsNone(brief_queue.fork_record_refresh(self.root, self.data(), parent, "A turn landed."))
            self.assertEqual((refresh.call_count, commit.call_count), (0, 0),
                             "the brief curates the same file in its own workspace: a commit of the queue's beside its edit is a conflict")
            self.assertIn(f"{parent} is at work", self.logged("fork-record-deferred")[-1]["why"])
            with mock.patch.object(brief_queue, "run_state", lambda root, run: "ended"):
                brief_queue.fork_record_refresh(self.root, self.data(), parent, "A turn landed.")
            self.assertEqual(refresh.call_count, 1, "what was put off is written at the next call")
            self.assertEqual([call.args[1] for call in commit.call_args_list], [[fork_record.path_of(parent)]],
                             "the file is committed though this call changed nothing in it: a commit that failed is made good")

    def test_the_questions_a_familys_cases_asked_are_counted_before_a_seal_adds_its_costs_up(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.forking(parent)
        order, costs_of = [], round_handoff.costs_of
        with mock.patch.object(brief_queue, "fork_questions_counted", lambda root, data, family: order.append(("questions", family))), \
                mock.patch.object(round_handoff, "costs_of", lambda *a, **k: order.append(("costs", None)) or costs_of(*a, **k)):
            self.round(parent, "1", position("alpha", 11))
        self.assertEqual(self.named(parent)["rounds"]["1"]["state"], "sealed")
        self.assertEqual(order, [("questions", parent), ("costs", None)],
                         "a question is a turn of the asking case's run, also when no landing counted it before the seal")

    def test_a_brief_is_told_to_curate_only_while_an_entry_of_the_record_waits_for_it(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        record = self.root / fork_record.path_of(parent)
        record.parent.mkdir(parents=True, exist_ok=True)
        record.write_text("# A record\n")
        entry = self.named(parent)
        with mock.patch.object(fork_record, "check", return_value={"problems": [], "notes": ["a landed turn has no story"]}):
            self.assertIsNone(brief_queue.fork_curation(self.root, entry, "1"), "a family whose record waits for nothing is not told at every round")
        with mock.patch.object(fork_record, "check", return_value={"problems": ["the entry of a session waits to be curated"], "notes": []}):
            self.assertIn("fork_record.py curated", brief_queue.fork_curation(self.root, entry, "1"))


class AnotherClientIsRefusedWhileForkingIsOn(Forks):
    def test_families_set_refuses_a_member_client_that_is_not_the_briefs_and_says_why(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.forking(parent)
        code, _, err = self.queue("families", "set", parent, "members.domain.client=codex", "members.domain.model=gpt-6.2-astra", "members.domain.effort=max")
        self.assertEqual(code, 1)
        self.assertIn("a fork can only be made on the brief's own client", err)
        self.assertIn("nothing was changed", err)
        self.assertNotIn("client", brief_queue.families.settings(self.data(), parent)["members"]["domain"])
        # The same the other way round: forking is not turned on over a client that is another's.
        other = self.product("other-brief.md")
        code, _, err = self.queue("families", "set", other, "members.domain.client=codex", "members.domain.model=gpt-6.2-astra", "members.domain.effort=max")
        self.assertEqual(code, 0, err)
        code, _, err = self.queue("families", "set", other, "members.domain.session=parent-fork")
        self.assertEqual(code, 1)
        self.assertIn(f"{other} is claude's", err)
        # The brief's own client may be named: it is what the cases follow anyway.
        code, _, err = self.queue("families", "set", parent, "members.domain.client=claude", "members.domain.model=claude-fable-5-2", "members.domain.effort=xhigh")
        self.assertEqual(code, 0, err)

    def test_a_round_that_names_another_client_for_a_forked_member_is_refused_before_anything_is_submitted(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.forking(parent)
        self.delegate(parent, "1", [position("alpha", 11, settings={"domain": {"client": "codex", "model": "gpt-6.2-astra", "effort": "max"}}),
                                    position("beta", 12)])
        self.hand_off(parent)
        self.drain()
        by_slot = {m["slot"]: m for m in self.receipt(parent, "1")["members"]}
        self.assertEqual((by_slot["alpha--original"]["outcome"]["state"], by_slot["beta--original"]["outcome"]["state"]), ("refused", "reported"))
        self.assertIn("a fork can only be made on the parent's own client", json.dumps(by_slot["alpha--original"]["outcome"]))
        self.assertNotIn("pr-up-11", [e["name"] for e in self.data()["entries"]], "no entry was made for the refused member")

    def test_a_fork_life_is_one_of_two_and_means_nothing_without_a_fork(self):
        with self.assertRaisesRegex(rounds.Problem, "forkLife is `round`"):
            rounds.checked_settings({"domain": {"forkLife": "forever"}}, "the round")
        parent = self.product("campaign-brief.md")
        self.poll()
        self.fable(parent, "members.domain.session=family", "members.domain.forkLife=brief")
        table, origin, key = round_handoff.resolve_member(brief_queue, self.data(), round_handoff.prospective(brief_queue, self.data()), parent,
                                                          {"settings": {}}, {"mode": "ordinary", "name": "line"}, parent)
        self.assertEqual((table["domain"]["session"], table["domain"].get("forkLife"), key), ("family", None, f"{parent}/claude"))
        self.assertIn("no fork, no life", origin["domain"]["forkLife"])


class WhatTheWatcherReadsBeforeItTurnsForkingOn(Forks):
    def test_families_forks_says_what_each_briefs_first_case_would_fork_and_starts_nothing(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        started = len(self.started)
        code, rows, err = self.queue("families", "forks", parent, "--json")
        self.assertEqual(code, 0, err)
        (row,) = rows
        self.assertEqual((row["brief"], row["on"], row["parent"]["session"], row["firstCase"]["start"], row["firstCase"]["forkOf"]["session"],
                          row["cases"]["provingSession"]),
                         (parent, False, self.session_of(parent), "parent-fork", self.session_of(parent), f"{parent}/claude"))
        self.forking(parent, "members.domain.forkLife=brief")
        code, text, err = self.queue("families", "forks", parent)
        self.assertEqual(code, 0, err)
        self.assertEqual(len(self.started), started, "it reads; nothing is started")
        said = brief_queue.fork_view_text(brief_queue.fork_view(self.root, self.data(), parent))
        self.assertIn(f"forking is on (members.domain.session=parent-fork, forkLife=brief)", said)
        self.assertIn(f"would fork the session {self.session_of(parent)}", said)
        # With a fork there whose life reaches the next round, the next round's first case continues it: said so.
        self.round(parent, "1", position("alpha", 11))
        (case,) = self.domain_runs()
        said = brief_queue.fork_view_text(brief_queue.fork_view(self.root, self.data(), parent))
        self.assertIn(f"would continue the fork {self.session_of(case)} that is there", said)

    def test_families_forks_says_when_a_member_would_be_refused_as_the_settings_stand(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        with brief_queue.locked(self.root) as data:   # as a queue's file from before the refusal at `families set` could hold it
            data.setdefault("families", {}).setdefault("settings", {}).setdefault(parent, {}).setdefault("members", {})["domain"] = {
                "session": "parent-fork", "client": "codex", "model": "gpt-6.2-astra", "effort": "max"}
        (row,) = brief_queue.fork_view(self.root, self.data(), parent)
        self.assertIn("a fork can only be made on the parent's own client", row["cases"]["refused"])
        self.assertIn("A member would be refused as the settings stand", brief_queue.fork_view_text([row]))


if __name__ == "__main__":
    unittest.main()
