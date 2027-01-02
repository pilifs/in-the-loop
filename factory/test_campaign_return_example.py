"""Check the owned Q242 capture and the separate proposal. Never run a campaign here."""
from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules.campaigns import DISPATCHER
from factory.services import campaign_return_card as card, campaign_return_example as model

PIN = "a81c01fdadcfb73810723c596a3523ba88206f72156aea54453efd4044ab9957"


class ReturnExample(unittest.TestCase):
    def setUp(self):
        raw = (Path(__file__).parents[1] / "build/orchestration/campaigns/campaign-return/combined-only.json").read_bytes()
        self.assertEqual(sha256(raw).hexdigest(), PIN)
        self.recording = json.loads(raw)
        self.source = self.recording["throughPause"]
        self.steps = self.recording["independentProposal"]
        self.cut = model.observation(self.source)

    def stage(self, name):
        return next(i for i, row in enumerate(self.steps) if row["event"]["data"].get("step") == name)

    def prefix(self, name):
        return self.steps[:self.stage(name)]

    def test_the_actual_grant_stops_before_any_repair_and_stays_revoked(self):
        actual = model.replay(self.recording)
        self.assertEqual(actual, dict(current="uncovered · no authorized correction", head=self.cut.head,
                                      authorized=False, proposal="proposal complete"))
        records = self.source["rows"]
        self.assertEqual(len([r for r in records if r["kind"] == "CampaignDispatch"]), 2)
        self.assertTrue(all(r["data"]["operation"] == "start" for r in records if r["kind"] == "CampaignDispatch"))
        self.assertRaisesRegex(Problem, "dispatcher pause", model.observation, dict(self.source, rows=records[:-1]))
        for fault, reason in (("line", "private head or line"), ("head", "private head or line"),
                              ("report", "individual report"), ("refusal", "observed revision refusal"),
                              ("tree", "different failing tree"), ("first", "individually passing"),
                              ("second", "individually passing")):
            # Corrupt only the in-memory observation. The original journal and both reviews stay intact.
            with self.subTest(fault=fault), self.assertRaisesRegex(Problem, reason):
                doc = deepcopy(self.source)
                rows = doc["rows"]
                if fault == "line":
                    rows.insert(-4, dict(kind="Line", id="unexpected", data={}))
                elif fault == "head":
                    ref = next(row for row in rows if row["kind"] == "Ref")
                    ref["data"]["head"] = "b" * 40
                elif fault == "report":
                    review = next(row for row in rows if row["id"] == doc["second"])
                    ref = review["doc"]["reports"]["worker"]["report"]
                    next(row for row in rows if row["id"] == ref)["data"]["state"] = "blocked"
                elif fault == "refusal":
                    del rows[-2]
                elif fault == "tree":
                    doc["tree"] = key("a different tree")
                else:
                    review = next(row for row in rows if row["id"] == doc[fault])
                    review["doc"]["positive"] = False
                    review["data"]["document"] = key(review["doc"])
                model.observation(doc)
        self.recording["revocationControl"]["stop"].clear()
        self.assertRaises(Problem, model.replay, self.recording)

    def test_public_judge_also_leaves_the_correction_uncovered(self):
        # The only cross-check against the current workshop. Preserve the original observation.
        from factory.campaign_rehearsal import reader, scenarios
        advice = "Check current Q113 reader compatibility separately. Keep the Q242 capture and original pilot pins."
        try:
            result = scenarios.judge("five-pairs", reader.read(self.source["rows"]))
        except (KeyError, ValueError, AttributeError) as error:
            self.fail(f"{advice} {type(error).__name__}")
        question = "The repair of that failure gets its own review before it counts"
        self.assertIn(question, result["sees"], advice)
        self.assertEqual(result["sees"][question][0], scenarios.MISSING, advice)

    # guards: esc-d0cc519cdb1e46a69593471a1da3c768
    def test_a_bad_component_is_not_a_combination_failure(self):
        rows = self.source["rows"]
        trial = next(r for r in rows if r["id"] == self.source["trial"])
        single = trial["doc"]["individual"]
        single["result"] = single["named"]["time"] = "failed"
        trial["data"]["document"] = key(trial["doc"])
        self.assertTrue(card.passes(card.FAILED, "route"))
        self.assertFalse(card.passes(card.FAILED, "time"))
        with self.assertRaisesRegex(Problem, "individually passing"):
            model.observation(self.source)

    def test_no_other_grant_head_or_unsettled_attempt_can_take_over(self):
        other = key("different")
        for mutation in (dict(grant=other), dict(sequence=2), dict(base=other[:40]), dict(head=other[:40]),
                         dict(scope=other), dict(owner=other), dict(reviewer=other), dict(item=other),
                         dict(used=self.cut.cap), dict(now=self.cut.until), dict(held=True), dict(certain=False),
                         dict(paused=True), dict(revoked=True), dict(prior="unknown"), dict(prior="accepted")):
            with self.subTest(mutation=mutation), self.assertRaises(Problem):
                model.boundary(self.cut, replace(self.cut, **mutation))
        self.assertRaises(Problem, model.boundary, replace(self.cut, used=60), replace(self.cut, used=60))
        self.assertRaises(Problem, model.observation, dict(self.source, base=other[:40]))

    def test_only_the_dispatcher_after_the_answer_can_reopen_this_exact_item(self):
        self.assertEqual(model.check(self.source, self.prefix("answer")), "uncovered · answer")
        self.assertEqual(model.check(self.source, self.prefix("reopen")), "uncovered · reopen")
        for name in ("answer", "resume", "reopen", "edit", "review", "whole-review", "accept-example"):
            steps = deepcopy(self.steps)
            row = steps[self.stage(name)]
            row["by"] = row["event"]["actor"] = model.MANAGER
            self.assertRaises(Problem, model.check, self.source, steps)
        before = model.verify(self.source, self.cut, self.prefix("reopen"))
        self.assertRaises(Problem, model.event, self.source, self.cut, self.cut, before, "reopen", model.MANAGER)
        wrong = replace(self.cut, item=key("already on branch"))
        self.assertRaises(Problem, model.event, self.source, self.cut, wrong, before, "reopen", DISPATCHER)
        task = model.payload(self.source, self.cut, "reopen", {})["intent"]
        self.assertEqual(task["task"], "harbour/task/time")
        self.assertEqual((task["item"], task["head"]), (self.cut.item, self.cut.head))

    # guards: esc-e07c6476719243ff9803074fd710b25b
    def test_each_read_and_its_own_delivery_are_required(self):
        for index, row in enumerate(self.steps):
            if row["event"]["kind"] == "ReturnExampleInbox":
                with self.subTest(index=index):
                    bad = deepcopy(self.steps)
                    bad[index]["outcome"] = dict(state="recorded", answer=None)
                    self.assertRaises(Problem, model.check, self.source, bad)
                    bad[index]["outcome"] = dict(state="completed", answer=key("unrelated receipt"))
                    self.assertRaises(Problem, model.check, self.source, bad)
                    changed = deepcopy(self.steps)
                    changed[index]["event"]["generation"] = 23
                    self.assertRaisesRegex(Problem, "inbox generation", model.check, self.source, changed)
        changed = deepcopy(self.steps)
        changed[self.stage("worker-read")]["by"] = model.PEER
        self.assertRaisesRegex(Problem, "actor changed", model.check, self.source, changed)
        # Neither lost response nor the owner's word substitutes for a committed answer.
        waiting = deepcopy(self.prefix("worker-read"))
        for row in waiting[-2:]:
            row["outcome"] = dict(state="recorded", answer=None)
        self.assertRaisesRegex(Problem, "missing issued commands", model.check, self.source, waiting[:-1])
        self.assertEqual(model.check(self.source, waiting), "uncovered · worker-read")
        self.assertRaises(Problem, model.event, self.source, self.cut, self.cut,
                          model.verify(self.source, self.cut, waiting), "edit", model.WORKER)
        self.assertEqual(model.check(self.source, self.steps), "proposal complete")

    # guards: esc-4a36f062794e4543b9cc5d267bdff382
    def test_an_assumed_edit_changed_review_or_second_acceptance_fails(self):
        extra = deepcopy(self.source)
        source = next(r for r in extra["rows"] if r["id"] == extra["second"])
        extra["rows"].insert(-3, deepcopy(source))
        self.assertRaises(Problem, model.observation, extra)
        for i, row in enumerate(self.steps):
            with self.subTest(index=i):
                # Maintain a contiguous sequence. The missing dependency itself must be detected.
                bad = deepcopy(self.steps[:i] + self.steps[i+1:])
                for seq, event in enumerate(bad, 1):
                    event["seq"] = seq
                if i == len(self.steps)-1:
                    self.assertEqual(model.check(self.source, bad), "uncovered · accept-example")
                else:
                    self.assertRaises(Problem, model.check, self.source, bad)
        for step in ("request", "review", "whole-review", "accept-example"):
            i = self.stage(step)
            bad = deepcopy(self.steps)
            bad[i]["event"]["data"]["evidence"] = self.source["second"]
            self.assertRaises(Problem, model.check, self.source, bad)
            repeated = dict(self.steps[i], seq=i+2)
            self.assertRaises(Problem, model.check, self.source, [*self.steps[:i+1], repeated])
        corrected = model.edit(self.source["tree"])
        self.assertTrue(all(card.passes(corrected, name) for name in ("time", "route", "whole", "pace")))
        self.assertEqual(set(card.FAILED), set(corrected))
        self.assertEqual([path for path, old in card.FAILED.items() if corrected[path] != old], ["card.py"])
        self.assertRaises(Problem, model.edit, key("other candidate"))
