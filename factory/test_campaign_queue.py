"""Only synthetic actors and the CAM-01 disposable Work fixture."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
import subprocess
import sys
from threading import Barrier
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.python import itl_work as itl
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import campaign_queue as rules, campaigns
from factory.services import campaign_fixture as lab
from factory.services.campaign_queue import CampaignQueue, QUEUE
from factory.services.campaigns import Campaigns
from cost_tier import cost  # noqa: E402

MANAGER = lab.agent("atlas")
DESK = campaigns.DISPATCHER
A, B, C = lab.TEAMS[:3]
INDEX, LINKS, LABELS, CHECK, NOTES, BOTH = [rules.task_id("atlas", n)
    for n in ("index", "links", "labels", "check", "notes", "both")]
LINE = "d" * 40


def spec(task, priority=1, needs=(), canonical=(), shares=()):
    return dict(task=task, check=key(["check", task]), content=key(["input", task]),
                priority=priority, needs=list(needs), canonical=list(canonical), shares=list(shares))


def required(*tasks):
    return {n: spec(n)["check"] for n in tasks}


def start(journal, *tasks):
    desk = Campaigns(journal)
    offer = lab.proposal(journal)
    offer["frozen"] = rules.commission(offer, required(*tasks))
    admitted = desk.admit(DESK, offer)
    journal.protect(desk.inspect("atlas"))
    desk.change(DESK, "atlas", admitted, 1, "start", key("start"))
    return CampaignQueue(journal)


class Scenario:
    """Drive the same actions against the rule or the journal."""
    def act(self, action, **fields):
        return self.apply(action, key([action, fields]), fields)

    def assign(self, team=A, number=1):
        self.act("assign", team=team, round=f"{team}-{number}", phase="links")

    def attempt(self, name):
        return self.view()["tasks"][name]["held"]

    def update(self, name, action, **fields):
        self.act(action, task=name, item=self.attempt(name)["work"]["item"], **fields)

    def review(self, name):
        for status in ("sent", "received"):
            self.update(name, "delivery", status=status)
        for status in ("active", "in-review"):
            self.update(name, "activity", status=status)
        self.update(name, "review", revision="a" * 40, review=key("reviewed"), checks=key("checks"),
                    criteria=key(self.view()["tasks"][name]["criteria"]))
        return self.attempt(name)["expected"]

    def integrate(self, name):
        receipt = self.review(name)
        self.act("branch", tip="b" * 40, included=[*self.view()["included"], key(receipt)])
        self.update(name, "accept")
        return receipt


class Selection(Scenario, unittest.TestCase):
    def setUp(self):
        v = dict(version=1, campaign="atlas", parent="Q801", edition=1, manager=campaigns.owner(MANAGER),
                 generation=1, head=key("start"), base="e" * 40, retained=[A, B, C], outstanding={},
                 eligible=True, state="active")
        v["frozen"] = rules.commission(v, required(INDEX, LINKS))
        self.members = v
        self.q = rules.empty(v)
        self.act("commission", required=required(INDEX, LINKS))

    def apply(self, action, reason, fields):
        q, effect = rules.step(self.q, self.members, action, reason, fields)
        if effect:
            item = effect["item"]
            if effect["action"] == "open":
                self.members["outstanding"][item] = effect["team"]
            else:
                del self.members["outstanding"][item]
            self.members["head"] = key([self.members["head"], effect])
        self.q = q

    def view(self):
        return dict(rules.inspect(self.q, self.members), included=self.q["included"])

    def test_split_combine_reorder_and_credit_follow_the_original_outcome(self):
        self.act("plan", specs=[spec(INDEX), spec(LINKS, needs=[INDEX])])
        self.act("reshape", sources=[INDEX], specs=[spec(LABELS), spec(CHECK)])
        self.assertEqual(self.view()["summary"]["open"], 3)
        self.act("priority", task=LABELS, priority=0)
        self.assertEqual(self.view()["summary"]["next"], LABELS)
        self.act("reshape", sources=[LABELS, CHECK], specs=[spec(BOTH)])
        self.assertEqual(self.view()["summary"]["open"], 2)
        self.assertEqual(self.view()["tasks"][BOTH]["criteria"], required(CHECK, LABELS, BOTH))
        self.assign()
        self.integrate(BOTH)
        self.assertFalse(self.view()["selectable"])
        self.assertEqual(self.view()["assemblies"], [INDEX])
        self.act("assembly", task=INDEX, tip=self.q["branch"], included=self.q["included"],
                 criteria=key(required(INDEX)), review=key("whole"), checks=key("passed"))
        self.assertEqual(self.view()["selectable"], [LINKS])
        self.assign(B)
        self.integrate(LINKS)
        self.assertTrue(self.view()["readyToReturn"])
        self.act("input", task=BOTH, content=key("a change"))
        self.assertEqual(self.view()["summary"]["onBranch"], 0)
        self.assertEqual(self.view()["tasks"][LINKS]["version"], 2)
        self.assertEqual(self.view()["selectable"], [BOTH])
        self.assertFalse(self.view()["readyToReturn"])

    def test_split_preserves_the_whole_check_but_independent_halves_can_run_together(self):
        self.act("plan", specs=[spec(INDEX, shares=["api", "docs"]), spec(LINKS, needs=[INDEX])])
        self.assertRaises(Problem, self.act, "reshape", sources=[INDEX], specs=[spec(CHECK), spec(LABELS)])
        self.act("reshape", sources=[INDEX], specs=[spec(CHECK, shares=["api"]), spec(LABELS, shares=["docs"])])
        self.assign(A)
        self.act("assign", team=B, round="Ash-1", phase="docs")
        self.assertEqual(self.view()["summary"]["reservedPairs"], 2)
        self.integrate(CHECK)
        self.integrate(LABELS)
        self.assertFalse(self.view()["selectable"])
        check = dict(task=INDEX, criteria=key(required(INDEX)), tip=self.q["branch"],
                     review=key("whole"), checks=key("passed"))
        self.assertRaises(Problem, self.act, "assembly", included=self.q["included"][:1], **check)
        self.act("assembly", included=self.q["included"], **check)
        self.assertEqual(self.view()["selectable"], [LINKS])
        self.act("input", task=CHECK, content=key("another"))
        self.assertIsNone(self.view()["tasks"][INDEX]["assembly"])
        self.assertEqual(self.view()["selectable"], [CHECK])

    def test_only_the_half_with_a_late_input_waits_and_new_edges_cannot_cycle(self):
        self.act("plan", specs=[spec(INDEX, needs=[LINKS], canonical=[LINE]), spec(LINKS, priority=8)])
        self.assertRaises(Problem, self.act, "reshape", sources=[INDEX], specs=[spec(CHECK), spec(LABELS)])
        self.act("reshape", sources=[INDEX], specs=[spec(CHECK, needs=[LINKS], canonical=[LINE]), spec(LABELS)])
        self.assertEqual(self.view()["selectable"], [LABELS, LINKS])
        self.assertRaises(Problem, self.act, "depend", task=LINKS, needs=[INDEX], canonical=[])
        self.assign(A)
        self.integrate(LABELS)
        self.act("discover", source=LABELS, scope="within", specs=[spec(NOTES)])
        self.act("depend", task=LABELS, needs=[NOTES], canonical=[])
        self.assertEqual(self.view()["tasks"][LABELS]["state"], "blocked")
        self.assertEqual(self.view()["tasks"][LABELS]["version"], 2)
        self.assertRaises(Problem, self.act, "retire", task=NOTES)

    def test_an_out_of_scope_discovery_can_end_without_dropping_a_commitment(self):
        self.act("plan", specs=[spec(INDEX), spec(LINKS)])
        self.act("discover", specs=[spec(CHECK)], source=INDEX, scope="uncertain")
        self.assertRaises(Problem, self.act, "retire", task=CHECK)
        self.assertRaises(Problem, self.act, "depend", task=INDEX, needs=[CHECK], canonical=[])
        decision = self.view()["tasks"][CHECK]["decision"]
        self.act("ruling", task=CHECK, decision=decision, answer="outside")
        self.assertEqual(self.view()["tasks"][CHECK]["state"], "superseded")
        self.act("discover", specs=[spec(NOTES)], source=INDEX, scope="within")
        self.act("retire", task=NOTES)
        self.assertRaises(Problem, self.act, "retire", task=INDEX)
        self.assertEqual(self.view()["summary"]["open"], 2)
        self.assertEqual(self.view()["summary"]["decisions"], {})
        self.assign(A)
        self.integrate(INDEX)
        self.assign(B)
        self.integrate(LINKS)
        self.assertTrue(self.view()["readyToReturn"])

    def test_manager_change_requires_explicit_adoption_and_a_new_witness(self):
        self.act("plan", specs=[spec(INDEX)])
        self.assign()
        result = self.review(INDEX)
        self.act("branch", tip=LINE, included=[key(result)])
        self.members.update(manager=key("replacement"), generation=2)
        self.assertRaises(Problem, self.update, INDEX, "accept")
        self.assertRaises(Problem, self.update, INDEX, "adopt")
        self.act("branch", tip=LINE, included=[key(result)])
        self.update(INDEX, "adopt")
        row = self.view()["tasks"][INDEX]
        self.assertEqual(row["accepted"], key(result))
        self.assertEqual(len(row["attempts"]), 1)

    def test_cycles_and_namespace_fail_atomically(self):
        unchanged = deepcopy(self.q)
        for specs in ([spec(INDEX, needs=[LINKS]), spec(LINKS, needs=[INDEX])],
                      [spec("boreal/task/index")], [spec(INDEX, needs=[CHECK])],
                      [dict(spec(INDEX), check=key("weaker"))], [spec(INDEX, shares=["a/../b"])]):
            self.assertRaises(Problem, self.act, "plan", specs=specs)
            self.assertEqual(self.q, unchanged)
        self.act("plan", specs=[spec(INDEX), spec(LINKS, needs=[INDEX])])
        self.assertRaises(Problem, self.act, "reshape", sources=[INDEX], specs=[spec(CHECK, needs=[LINKS]), spec(NOTES)])
        self.assertEqual(self.view()["selectable"], [INDEX])

    def test_pending_decisions_cannot_drop_a_required_check_or_hide_late_work(self):
        self.act("plan", specs=[spec(INDEX)])
        self.act("discover", specs=[spec(CHECK)], source=INDEX, scope="uncertain")
        self.act("block", task=INDEX, issue="check")
        decisions = self.view()["summary"]["decisions"]
        self.assertEqual({r["owner"] for r in decisions.values()}, {"Filip"})
        self.assertEqual(self.view()["summary"]["open"], 3)
        self.assertEqual(self.view()["missing"], [LINKS])
        self.assertEqual(self.view()["selectable"], [])
        for ref, pending in decisions.items():
            args = dict(task=pending["task"], decision=ref)
            self.assertRaises(Problem, self.act, "resume", **args)
            self.assertRaises(Problem, self.act, "ruling", **args, answer="drop")
            self.act("ruling", **args, answer="within" if pending["issue"] == "scope" else "retain")
        self.assertRaises(Problem, self.act, "finish")
        self.assertEqual(self.view()["tasks"][CHECK]["origin"], [INDEX])

    def test_unknown_delivery_keeps_pair_and_shared_scope_until_withdrawn(self):
        self.act("plan", specs=[spec(INDEX, shares=["api"]), spec(LINKS, shares=["api/tiles.py"])])
        self.assign()
        first = self.attempt(INDEX)["work"]
        self.update(INDEX, "delivery", status="unknown")
        self.assertRaises(Problem, self.update, INDEX, "reconcile")
        self.assertRaises(Problem, self.assign, B)
        self.assertNotIn(A, self.view()["available"])
        self.assertEqual(self.view()["tasks"][LINKS]["waitingFor"], [INDEX])
        self.update(INDEX, "withdrawn")
        self.assertNotIn(A, self.view()["available"])
        self.update(INDEX, "reconcile")
        self.assign(B)
        self.assertEqual(self.attempt(INDEX)["work"]["attempt"], 2)
        self.assertEqual(self.view()["summary"]["open"], 2)
        self.assertRaises(Problem, self.act, "delivery", task=INDEX, item=first["item"], status="sent")
        self.assertRaises(Problem, self.act, "reshape", sources=[INDEX], specs=[spec(CHECK), spec(LABELS)])

    def test_a_review_or_foreign_receipt_never_counts_as_inclusion(self):
        self.act("plan", specs=[spec(INDEX), spec(LINKS, needs=[INDEX], canonical=[LINE])])
        self.assign()
        receipt = self.review(INDEX)
        self.assertEqual(self.view()["summary"]["review"], 1)
        self.assertFalse(self.view()["selectable"])
        self.assertRaises(Problem, self.update, INDEX, "accept")
        for change in (dict(campaign="boreal"), dict(parent="Q802"), dict(attempt=2), dict(base=LINE),
                       dict(generation=2), dict(review=key("another")), dict(checks=key("other"))):
            self.act("branch", tip=LINE, included=[key(dict(receipt, **change))])
            self.assertRaises(Problem, self.update, INDEX, "accept")
        self.act("branch", tip=LINE, included=[key(receipt)])
        self.update(INDEX, "accept")
        self.assertEqual(self.view()["tasks"][LINKS]["waitingFor"], [LINE])
        self.act("line", tip=LINE, landed=[LINE])
        self.assign(B)
        self.assertEqual(self.attempt(LINKS)["work"]["base"], LINE)
        self.act("branch", tip="c" * 40, included=[])
        self.assertEqual(self.view()["summary"]["onBranch"], 0)
        self.assertRaises(Problem, self.update, LINKS, "delivery", status="sent")
        self.assertNotIn(B, self.view()["available"])
        self.act("branch", tip=LINE, included=[key(receipt)])
        self.assertEqual(self.view()["selectable"], [INDEX])

    def test_losing_a_canonical_prerequisite_reopens_the_graph(self):
        self.act("line", tip=LINE, landed=[LINE])
        self.act("plan", specs=[spec(INDEX, canonical=[LINE]), spec(LINKS, needs=[INDEX])])
        self.assign()
        self.integrate(INDEX)
        self.assign(B)
        self.integrate(LINKS)
        self.assertTrue(self.view()["readyToReturn"])
        self.act("line", tip="a" * 40, landed=[])
        self.assertFalse(self.view()["readyToReturn"])
        self.assertEqual(self.view()["summary"]["open"], 2)
        self.assertFalse(self.view()["selectable"])

    def test_three_pairs_keep_an_unrelated_decision_and_bind_the_exact_local_cut(self):
        self.act("plan", specs=[spec(INDEX)])
        self.assign(A)
        self.act("block", task=INDEX, issue="check")
        question = self.view()["tasks"][INDEX]["decision"]
        self.act("discover", source=INDEX, scope="within", specs=[spec(CHECK)])
        self.act("plan", specs=[spec(LINKS, needs=[CHECK])])
        self.assign(B)
        receipt = self.integrate(CHECK)
        self.assign(C)
        self.assertEqual(self.attempt(LINKS)["prerequisites"], {CHECK: key(receipt)})
        for status in ("sent", "received"):
            self.update(LINKS, "delivery", status=status)
        self.update(LINKS, "activity", status="active")
        report = self.view()
        self.assertEqual(report["tasks"][INDEX]["decision"], question)
        self.assertIn("Pairs 1/3 active · 2 reserved for tasks", rules.describe(report))
        self.assertIn("1 working · 0 in review · 1 on branch · 2 open", rules.describe(report))
        self.assertIn("Filip on atlas/task/index (check)", rules.describe(report))
        self.act("input", task=INDEX, content=key("revised"))
        self.assertRaises(Problem, self.act, "ruling", task=INDEX, decision=question, answer="retain")
        new = self.view()["tasks"][INDEX]["decision"]
        self.assertEqual(self.view()["summary"]["decisions"][new]["previous"], question)
        self.assertEqual(self.view()["tasks"][LINKS]["state"], "active")
        self.assertEqual(self.view()["tasks"][CHECK]["state"], "on-branch")

    def test_a_predicted_receipt_still_needs_a_current_observation_after_review(self):
        self.act("plan", specs=[spec(INDEX)])
        self.assign()
        work = self.attempt(INDEX)["work"]
        expected = dict({k: v for k, v in work.items() if k != "item"}, kind="local-acceptance",
                        revision="a" * 40, review=key("reviewed"), checks=key("checks"))
        self.act("branch", tip=LINE, included=[key(expected)])
        self.assertEqual(self.review(INDEX), expected)
        self.assertRaises(Problem, self.update, INDEX, "accept")
        self.act("branch", tip=LINE, included=[key(expected)])
        self.update(INDEX, "accept")
        self.act("input", task=INDEX, content=key("new"))
        self.assertEqual(self.view()["tasks"][INDEX]["attempts"][0]["status"], "superseded")
        self.assertEqual(self.view()["tasks"][INDEX]["state"], "selectable")

    # guards: esc-de65c62f068349919e6d2cdc08ad4129
    def test_external_settlement_requires_explicit_recovery(self):
        self.act("plan", specs=[spec(INDEX), spec(LINKS)])
        self.assign()
        outstanding = self.members["outstanding"]
        item = self.attempt(INDEX)["work"]["item"]
        del outstanding[item]
        self.assertRaises(Problem, self.update, INDEX, "delivery", status="sent")
        self.assertRaises(Problem, self.update, INDEX, "reconcile")
        self.assertNotIn(A, self.view()["available"])
        self.update(INDEX, "withdrawn")
        self.update(INDEX, "reconcile")  # No second CAM-01 settlement.
        self.assertIn(A, self.view()["available"])
        marker = self.q["marker"]
        del outstanding[marker]
        self.assertFalse(self.view()["selectable"])
        self.assertRaises(Problem, self.assign, B)
        self.act("restore")
        self.assertNotEqual(self.q["marker"], marker)
        self.assertRaises(Problem, self.act, "restore")
        self.assign(B)
        self.assertEqual(self.attempt(INDEX)["work"]["attempt"], 2)

    # guards: esc-27cd4ac5fc0b47a6a1ad8933367d91d6
    def test_retire_only_entire_unneeded_discovery_groups(self):
        self.act("plan", specs=[spec(INDEX), spec(LINKS)])
        self.act("discover", specs=[spec(CHECK)], source=INDEX, scope="within")
        self.act("reshape", sources=[CHECK], specs=[spec(NOTES), spec(LABELS)])
        self.act("reshape", sources=[NOTES, LABELS], specs=[spec(BOTH)])
        self.act("retire", task=CHECK)
        self.assertEqual(self.view()["summary"]["open"], 2)
        self.assertTrue(all(self.q["tasks"][n]["retired"] for n in (CHECK, NOTES, LABELS, BOTH)))
        self.act("reshape", sources=[INDEX], specs=[spec(INDEX+"A"), spec(INDEX+"B")])
        self.assertRaises(Problem, self.act, "retire", task=INDEX+"A")
        self.assertFalse(self.view()["readyToReturn"])

    # guards: esc-bfb172429fb14a6eb1f47db0d75423e5
    def test_retiring_one_part_preserves_siblings_and_the_combined_check(self):
        self.act("plan", specs=[spec(INDEX, priority=9)])
        self.act("discover", specs=[spec(CHECK)], source=INDEX, scope="within")
        self.act("plan", specs=[spec(LINKS, needs=[CHECK])])
        extra = CHECK + "Extra"
        self.act("reshape", sources=[CHECK], specs=[spec(NOTES), spec(LABELS, 0), spec(BOTH), spec(extra)])
        self.act("block", task=NOTES, issue="scope")
        self.act("ruling", task=NOTES, decision=self.q["tasks"][NOTES]["decision"], answer="outside")
        self.assertEqual(set(self.view()["selectable"]), {INDEX, LABELS, BOTH, extra})
        self.assign()
        receipt = key(self.integrate(LABELS))
        self.act("retire", task=BOTH)
        self.act("block", task=extra, issue="scope")
        self.act("ruling", task=extra, decision=self.q["tasks"][extra]["decision"], answer="outside")
        self.assertEqual(self.view()["assemblies"], [CHECK])
        self.assertEqual(self.view()["summary"]["onBranch"], 1)
        self.assertNotIn(LINKS, self.view()["selectable"])
        check = dict(task=CHECK, criteria=key(required(CHECK)), tip=self.q["branch"],
                     review=key("whole"), checks=key("passed"))
        self.assertRaises(Problem, self.act, "assembly", included=[], **check)
        self.act("assembly", included=[receipt], **check)
        self.assign(B)
        self.assertEqual(self.attempt(LINKS)["prerequisites"], {LABELS: receipt})
        self.integrate(LINKS)
        self.assign(C)
        self.integrate(INDEX)
        self.assertTrue(self.view()["readyToReturn"])

    def test_only_the_last_retired_part_closes_its_source(self):
        self.act("plan", specs=[spec(INDEX)])
        self.act("discover", specs=[spec(CHECK)], source=INDEX, scope="within")
        self.act("reshape", sources=[CHECK], specs=[spec(NOTES), spec(LABELS)])
        self.act("retire", task=NOTES)
        first = self.q["tasks"][NOTES]["retired"]
        self.assertIsNone(self.q["tasks"][CHECK]["retired"])
        self.act("retire", task=LABELS)
        self.assertTrue(self.q["tasks"][CHECK]["retired"])
        self.assertEqual(self.q["tasks"][NOTES]["retired"], first)
        self.assertFalse(self.view()["assemblies"])
        for n in (CHECK+"A", CHECK+"B"):
            self.act("discover", specs=[spec(n)], source=INDEX, scope="within")
        self.act("reshape", sources=[CHECK+"A", CHECK+"B"], specs=[spec(BOTH)])
        self.assertRaises(Problem, self.act, "retire", task=CHECK+"A")
        self.act("retire", task=BOTH)
        self.assertTrue(all(self.q["tasks"][n]["retired"] for n in (CHECK+"A", CHECK+"B", BOTH)))

    # guards: esc-0c2717d0b65f4b0e9c41c03f846bee57
    def test_negative_ruling_reopens_dependent_without_dropping_its_check(self):
        self.act("plan", specs=[spec(INDEX)])
        self.act("discover", source=INDEX, specs=[spec(CHECK)], scope="within")
        self.act("plan", specs=[spec(LINKS, needs=[CHECK])])
        self.assertRaises(Problem, self.act, "retire", task=CHECK)
        self.act("block", task=CHECK, issue="scope")
        self.act("ruling", task=CHECK, decision=self.q["tasks"][CHECK]["decision"], answer="outside")
        self.assertIn(LINKS, self.view()["selectable"])
        row = self.view()["tasks"][LINKS]
        self.assertEqual((row["version"], row["criteria"]), (2, required(LINKS)))
        self.assertEqual(self.view()["summary"]["open"], 2)
        self.assertFalse(self.view()["summary"]["decisions"])
        self.assertFalse(self.view()["readyToReturn"])

    # guards: esc-dfe571e897fc4857aba317e8ca6e15cd
    def test_split_directory_into_disjoint_paths(self):
        self.act("plan", specs=[spec(INDEX, shares=["api"]), spec(LINKS, shares=["api"], priority=9)])
        self.assertRaises(Problem, self.act, "reshape", sources=[INDEX],
                          specs=[spec(CHECK, shares=["api2/one"]), spec(NOTES)])
        self.act("reshape", sources=[INDEX], specs=[spec(CHECK, shares=["api/one"]), spec(NOTES, shares=["api/two"])])
        self.assign(A)
        self.assertEqual(self.view()["selectable"], [NOTES])
        self.assign(B)
        self.assertFalse(self.view()["selectable"])
        self.assertEqual(set(self.view()["tasks"][LINKS]["waitingFor"]), {CHECK, NOTES})

    def test_malformed_actions_or_foreign_backend_cannot_enter_the_queue(self):
        self.assertRaises(Problem, CampaignQueue, object())
        self.assertRaises(Problem, self.act, "dispatch", message="none")
        self.assertRaises(Problem, self.act, "plan", specs=[spec(INDEX, priority=True)])
        self.assertRaises(Problem, self.act, "commission", required=required(INDEX))
        self.assertRaises(Problem, self.act, "finish")


class Recovery(Scenario, unittest.TestCase):
    def setUp(self):
        self.j = self.enterContext(lab.rehearsal())
        # Check the actual repository and starting object before exercising the queue.
        roots = subprocess.check_output(["git", "rev-parse", "--show-toplevel", "refs/heads/start"],
                                        cwd=self.j.root, text=True, timeout=5).splitlines()
        self.assertEqual(roots, [str(self.j.root), self.j.base])
        self.queue = start(self.j, INDEX, LINKS)
        self.act("commission", required=required(INDEX, LINKS))

    def view(self):
        return self.queue.inspect("atlas")

    def apply(self, action, reason, fields):
        view = self.view()
        if action in rules.MANAGER:
            return self.queue.change(MANAGER, view, action, reason, **fields)
        return self.queue.observe(view, action, reason, **fields)

    @cost("tool")
    def test_one_parent_three_pairs_reopen_decisions_and_repeat_exactly_once(self):
        self.act("plan", specs=[spec(INDEX), spec(LINKS, needs=[INDEX])])
        self.act("discover", source=INDEX, specs=[spec(CHECK, priority=0)], scope="within")
        self.act("block", task=INDEX, issue="commitment")
        seen = self.view()
        call = (MANAGER, seen, "assign", key("one selection"))
        args = dict(team=B, round="Birch-7", phase="links")
        write = self.j.apply

        def lost(*args, **options):
            write(*args, **options)
            raise itl.Unrecorded("lost")

        with patch.object(self.j, "apply", lost):
            self.assertRaises(itl.Unrecorded, self.queue.change, *call, **args)
        self.queue = CampaignQueue(self.j)
        first = self.queue.change(*call, **args)
        self.assertEqual(self.view()["head"], first)
        self.update(CHECK, "delivery", status="unknown")
        again = CampaignQueue(self.j)
        self.assertEqual(again.change(*call, **args), first)
        current = again.inspect("atlas")
        self.assertEqual(current["summary"]["decisions"], seen["summary"]["decisions"])
        self.assertEqual(len(current["tasks"][CHECK]["attempts"]), 1)
        self.assertEqual(current["summary"]["reservedPairs"], 1)
        self.assertEqual(current["summary"]["open"], 3)
        self.assertFalse(current["readyToReturn"])
        cut = self.j.ask({"status": {}})["head"]
        self.assertEqual(current, self.view())
        self.assertEqual(self.j.ask({"status": {}})["head"], cut)
        self.assertFalse(list(self.j.events(kind="DispatchDelivery")))
        self.assertEqual(len(list(self.j.events(kind="CampaignAdmitted"))), 1)

    @cost("tool")
    def test_the_queue_and_open_assignment_have_one_winner_under_a_race(self):
        self.act("plan", specs=[spec(INDEX), spec(LINKS)])
        view = self.view()
        barrier, original = Barrier(2), self.j.apply

        def race(*changes, **options):
            barrier.wait(timeout=4)
            return original(*changes, **options)

        def select(team):
            try:
                self.queue.change(MANAGER, view, "assign", key(team), team=team, round=team+"-1", phase="links")
                return True
            except itl.Refused:
                return False

        with patch.object(self.j, "apply", race), ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(select, (A, B))), [False, True])
        current = self.view()
        self.assertEqual(len(current["tasks"][INDEX]["attempts"]), 1)
        self.assertEqual(len(self.queue.desk.inspect("atlas")["outstanding"]), 2)
        self.assertEqual(len(list(self.j.events(item=QUEUE+"atlas"))), 3)

    @cost("tool")
    def test_wrong_actor_pause_and_manager_rotation_cannot_move_or_orphan_work(self):
        self.act("plan", specs=[spec(INDEX)])
        view = self.view()
        self.assertRaises(Problem, self.queue.change, lab.agent("not-owner"), view, "priority", key(A),
                          task=INDEX, priority=3)
        self.assertRaises(Problem, self.queue.change, MANAGER, view, "line", key(A), tip=LINE, landed=[LINE])
        self.assign()
        desk = self.queue.desk
        current = self.view()
        pause = desk.change(DESK, "atlas", current["membership"], 1, "pause", key("pause"))
        self.assertFalse(self.view()["selectable"])
        other = lab.agent("replacement")
        desk.change(DESK, "atlas", pause, 1, "replace", key("change"), replacement=campaigns.owner(other))
        self.j.protect(desk.inspect("atlas"))
        desk.change(DESK, "atlas", desk.inspect("atlas")["head"], 2, "resume", key("return"))
        self.assertRaises(Problem, self.update, INDEX, "delivery", status="sent")
        self.assertRaises(Problem, self.queue.change, MANAGER, current, "priority", key(A), task=INDEX, priority=1)
        self.update(INDEX, "withdrawn")
        work = self.attempt(INDEX)["work"]
        self.queue.change(other, self.view(), "reconcile", key("withdrawal"), task=INDEX, item=work["item"])
        self.assertEqual(self.view()["summary"]["reservedPairs"], 0)
        self.assertRaises(Problem, desk.change, DESK, "atlas", self.view()["membership"], 2, "consolidate", key("bad"))

    @cost("tool")
    def test_abandoned_queue_stays_readable_after_external_settlement_and_release(self):
        self.act("plan", specs=[spec(INDEX), spec(LINKS)])
        self.assign()
        self.act("block", task=INDEX, issue="scope")
        pending = self.view()["summary"]["decisions"]
        item = self.attempt(INDEX)["work"]["item"]
        desk = self.queue.desk

        def change(action, **fields):
            head = desk.inspect("atlas")["head"]
            desk.change(DESK, "atlas", head, 1, action, key([action, fields]), **fields)

        change("settle", item=item)
        self.assertIn("released-outside-queue", self.view()["tasks"][INDEX]["waitingFor"])
        self.assertRaises(Problem, self.update, INDEX, "delivery", status="sent")
        self.assertRaises(Problem, self.assign, A, 2)
        self.assign(B)
        # A reissued item is not ours. Retiring our attempt leaves it alone.
        change("open", team=A, item=item)
        self.update(INDEX, "withdrawn")
        self.update(INDEX, "reconcile")
        self.assertEqual(desk.inspect("atlas")["outstanding"][item], A)
        change("settle", item=item)
        self.assertIn(A, self.view()["available"])
        link = self.attempt(LINKS)["work"]["item"]
        marker, = set(desk.inspect("atlas")["outstanding"]) - {link}
        change("settle", item=marker)
        self.act("restore")
        known = desk.inspect("atlas")["outstanding"]
        self.assertNotIn(marker, known)
        self.assertIn(link, known)
        self.assertEqual(len(known), 2)
        change("pause")
        change("abandon")
        for item in list(desk.inspect("atlas")["outstanding"]):
            change("settle", item=item)
        for team in (A, B, C):
            change("release", team=team)
        recovered = CampaignQueue(self.j).inspect("atlas")
        self.assertFalse(recovered["readyToReturn"])
        self.assertEqual(recovered["summary"]["allocatedPairs"], 0)
        self.assertEqual(recovered["summary"]["decisions"], pending)
        self.assertEqual(len(recovered["tasks"][INDEX]["attempts"]), 1)
        self.assertIn("released-queue-reservation", recovered["summary"]["exceptions"])

    @cost("tool")
    def test_one_exact_private_receipt_unblocks_and_only_the_complete_queue_can_finish(self):
        self.act("plan", specs=[spec(INDEX)])
        sample = lab.example(self.queue.desk.inspect("atlas"))
        self.assign(number=7)
        self.assertEqual(self.attempt(INDEX)["work"], sample["queue"])
        self.integrate(INDEX)
        self.assertRaises(Problem, self.act, "finish")
        self.act("plan", specs=[spec(LINKS, needs=[INDEX])])
        self.assign(B)
        self.integrate(LINKS)
        self.assertTrue(self.view()["readyToReturn"])
        self.act("finish")
        state = self.queue.desk.inspect("atlas")
        self.assertEqual((state["state"], state["outstanding"]), ("consolidating", {}))
        self.assertTrue(self.view()["finished"])
        self.assertFalse(self.view()["readyToReturn"])
        self.assertEqual(state["retained"], list(lab.TEAMS[:3]))

    @cost("tool")
    def test_successor_can_adopt_an_already_reviewed_result_once_on_the_journal(self):
        self.act("plan", specs=[spec(INDEX)])
        self.assign(B)
        result = self.review(INDEX)
        desk = self.queue.desk
        pause = desk.change(DESK, "atlas", self.view()["membership"], 1, "pause", key("pause"))
        other = lab.agent("other")
        desk.change(DESK, "atlas", pause, 1, "replace", key("rotate"), replacement=campaigns.owner(other))
        desk = Campaigns(self.j)
        self.j.protect(desk.inspect("atlas"))
        desk.change(DESK, "atlas", desk.inspect("atlas")["head"], 2, "resume", key("resume"))
        item = self.attempt(INDEX)["work"]["item"]
        self.act("branch", tip=LINE, included=[key(result)])
        seen = self.view()
        fields = dict(task=INDEX, item=item)
        self.assertRaises(Problem, self.queue.change, MANAGER, seen, "adopt", key("wrong"), **fields)
        receipt = self.queue.change(other, seen, "adopt", key("takeover"), **fields)
        again = CampaignQueue(self.j)
        self.assertEqual(again.change(other, seen, "adopt", key("takeover"), **fields), receipt)
        row = again.inspect("atlas")["tasks"][INDEX]
        self.assertEqual(row["accepted"], key(result))
        self.assertEqual(len(row["attempts"]), 1)
        self.assertNotIn(item, desk.inspect("atlas")["outstanding"])
