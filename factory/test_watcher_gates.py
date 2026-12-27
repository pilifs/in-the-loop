"""Synthetic watcher evidence only. No live repository, reports, grants or dispatcher calls."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.refs import key
from factory.rules import watcher_gates as rules
from factory.services.watcher_gate_fixture import example, oid


class Evidence(unittest.TestCase):
    def setUp(self):
        self.x = example()
        self.p, self.f = self.x.proposal, self.x.facts

    def review(self):
        rules.proposal(self.p)
        rules.review(self.p, self.f["members"], self.f["verdict"], self.f["series"])

    def controls(self):
        return rules.controls(self.p, self.f["writer"], self.f["orders"], self.x.now())

    def test_only_a_current_ordinary_handoff_with_exact_scope_can_continue(self):
        self.review()
        for name in ("assignment", "reviewers", "team", "round", "phase", "base", "edition", "repository",
                     "revision", "handoff", "expectedLine", "scope", "generation", "control", "policy", "grant"):
            with self.subTest(name=name), patch.dict(self.p, {name:None}), self.assertRaises(rules.Refusal):
                self.review()
        for who in ("members", "verdict"):
            for name in (*rules.IDENTITY, "head", "seq", "handoffDigest"):
                with self.subTest(who=who, name=name), patch.dict(self.f[who], {name:key("different")}), self.assertRaises(rules.Refusal):
                    self.review()
        for change in (dict(active=False), dict(cancelled=True), dict(kind="setup"), dict(blockers=["open"])):
            with self.subTest(change=change), patch.dict(self.f["members"], change), self.assertRaises(rules.Refusal):
                self.review()

    def test_every_required_reviewer_must_be_present_and_clear(self):
        v = self.f["verdict"]
        first, second = v["responses"]
        for change in (dict(responses=[first]), dict(responses=[first, first]), dict(nextCheck="true"),
                       dict(disposition="withdrawn"), dict(authorized=True), dict(reasons=["pending"])):
            with self.subTest(change=change), patch.dict(v, change), self.assertRaises(rules.Refusal):
                self.review()
        for change in (dict(disposition="conditional"), dict(review=first["review"]), dict(decision=None),
                       dict(blockers=1), dict(blockers=False), dict(reportDigest=""), dict(limitations=-1)):
            with self.subTest(change=change), patch.dict(second, change), self.assertRaises(rules.Refusal):
                self.review()
        self.review()

    def test_a_passed_series_still_has_to_match_the_reviewed_digest_and_range(self):
        for change in (dict(run=key("another")), dict(status="failed"), dict(complete=1), dict(revision=oid(2))):
            with patch.dict(self.f["series"], change), self.assertRaises(rules.Refusal):
                self.review()
        self.f["series"]["revision"] = oid("other")
        self.f["verdict"]["series"] = key(self.f["series"])
        with self.assertRaises(rules.Refusal):
            self.review()

    def test_writer_policy_grant_and_clock_must_all_be_current(self):
        self.assertFalse(self.controls())
        for change in (dict(expectedLine=oid("new")), dict(repository=key("other")[:32]), dict(generation=9),
                       dict(control=oid("new")), dict(policy=key("new")), dict(grant=key("other")),
                       dict(cancelled=True), dict(active=1), dict(validUntil=1000), dict(validFrom=1001)):
            with self.subTest(change=change), patch.dict(self.f["writer"], change), self.assertRaises(rules.Refusal):
                self.controls()

    def test_an_explicit_remote_stop_is_independent_of_a_local_freeze_or_idle_wait(self):
        order = self.f["orders"]
        order["pushStop"] = True
        self.assertTrue(self.controls())
        for change in (dict(freeze=True), dict(localStop=True), dict(complete=False), dict(idleSince=881),
                       dict(superseded=[self.p["edition"]]), dict(never=None), dict(pushStop="false")):
            with self.subTest(change=change), patch.dict(order, change), self.assertRaises(rules.Refusal):
                self.controls()
        order["idleSince"] = 880
        self.assertTrue(self.controls())


class Holds(unittest.TestCase):
    def setUp(self):
        from factory.services.watcher_gate_fixture import hold
        self.x = example()
        self.p, self.f = self.x.proposal, self.x.facts
        self.buried = oid("earlier")
        self.start = hold(self.x, original=self.buried, current=oid("different seat"))

    def history(self):
        from factory.rules import watcher_gate_holds as checks
        return checks.history(self.p, self.f["members"], self.f["writer"]["installed"], self.f["holds"], self.f["history"])

    def test_a_changed_seat_cannot_move_or_hide_the_original_hold(self):
        from factory.rules import watcher_gate_holds as checks
        open_, _ = self.history()
        for rev in (self.p["revision"], self.buried):
            with self.subTest(rev=rev), self.assertRaisesRegex(rules.Refusal, "holds.active"):
                checks.check(self.p, open_, {rev, self.buried}, {self.p["assignment"]})
        checks.check(self.p, open_, {oid("different seat")}, {self.p["assignment"]})
        with self.assertRaisesRegex(rules.Refusal, "holds.active"):
            checks.check(self.p, open_, set(), {self.start["assignment"]})
        with patch.dict(self.start, handoffs=[]):
            checks.check(self.p, open_, {self.p["revision"]}, {self.p["assignment"]})
            with self.assertRaises(rules.Refusal):
                checks.check(dict(self.p, team="birch", round="birch-3"), open_, set(), set())

    def test_only_the_verified_exact_personal_release_settles_a_known_hold(self):
        from factory.rules import watcher_gate_holds as checks
        _, original = self.history()
        self.f["holds"]["stdout"] = "[]"
        with self.assertRaisesRegex(rules.Refusal, "incomplete"):
            self.history()
        doc = dict(format="pairs.dispatch.lift/1", **{k:self.start[k] for k in ("scope","grant","batch","team","round")})
        self.start["release"] = dict(document=doc, actor="Filip", verified=True)
        unresolved, lifted = self.history()
        self.assertFalse(unresolved)
        checks.continuity(original, lifted)
        for field in doc:
            with self.subTest(field=field), patch.dict(doc, {field:"another"}), self.assertRaises(rules.Refusal):
                self.history()
        for change in (dict(actor="manager"), dict(verified=1)):
            with patch.dict(self.start["release"], change), self.assertRaises(rules.Refusal):
                self.history()
        with self.assertRaises(rules.Refusal):
            checks.continuity(original, {})

    def test_a_failed_partial_or_ambiguous_hold_answer_blocks_the_group(self):
        data = self.f["holds"]
        row = data["stdout"][1:-1]
        for change in (dict(exit=False), dict(exit=1), dict(stderr="partial"), dict(installed=key("other")),
                       dict(argv=["dispatch", "holds"]), dict(stdout=""), dict(stdout="[]"), dict(stdout="null"),
                       dict(stdout="["+row+","+row+"]"), dict(stdout='[{"team":"a","team":"b"}]'),
                       dict(stdout=data["stdout"]+" extra"), dict(stdout=data["stdout"].replace("B7", "B8"))):
            with self.subTest(change=change), patch.dict(data, change), self.assertRaises(rules.Refusal) as error:
                self.history()
            self.assertEqual(error.exception.impact, "group")
