"""Check only the inactive handover checklist. No provider, lookup, journal or permission."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.refs import key
from factory.rules.pair_verdicts import Target
from factory.services.reviewer_fallback_lab import Capacity, Transfer, agree, preflight, route, same_owner


class Fallback(unittest.TestCase):
    def setUp(self):
        scope = Target("c" * 32, "album", "labels", "repair", key("writer"), (key("reader"),),
                       "a" * 40, "b" * 40, key("edition"), key("handoff"), key("checks"))
        self.proposal = Transfer(key("reader"), "Oak", 1, "Willow", "West", "West-independent", scope,
                                 "North", "North-shared")
        self.capacity = Capacity("West", "West-independent", 100, 150, True)
        self.facts = dict(stopped=True, notice="reconciled", eligible=True, independent=True, budget=True,
                          privacy=True, ordinary=True, paused=False, consent=self.proposal)
        self.next = "check the current seat in person"

    # guards: esc-639899e8ca6244d68d2e4ce7760f6db3
    def test_return_requires_rechecking_owner_and_generation(self):
        expected = "Willow", 2
        self.assertTrue(same_owner(expected, expected))
        for observed in (("Oak", 3), ("Willow", 4), ("Oak", 2), None):
            self.assertFalse(same_owner(expected, observed))

    # guards: esc-e6a09507bb2243c18e29c76b2e4e053c esc-5daaf59150c44c439c0a3ac60133bb0d
    def test_named_alternate_needs_an_independent_round(self):
        for original in (True, False):
            self.assertEqual(route(registered=True, closed=False, original_folder=original, on_line=False), "wait")
            self.assertEqual(route(registered=True, closed=True, original_folder=original, on_line=None), "wait")
            self.assertEqual(route(registered=True, closed=True, original_folder=original, on_line=False),
                             "ask about an additional reviewer")
            self.assertEqual(route(registered=True, closed=True, original_folder=original, on_line=True),
                             "request a fresh round")
        self.assertEqual(route(registered=False, closed=False, original_folder=False, on_line=False), "wait")
        self.assertEqual(route(registered=False, closed=False, original_folder=True, on_line=False),
                         "ask about same-seat continuation")

    # guards: esc-75e7fcbd26164abb98a72cab99664b4a
    def test_all_observations_need_the_new_round(self):
        for observed in (("reviewed", "unmatched", True), ("reviewed", "observed-match", False),
                         ("working", "unmatched", False)):
            self.assertFalse(agree(observed, current_owner=True, fresh_review=True))
        fresh = ("reviewed", "observed-match", True)
        self.assertTrue(agree(fresh, current_owner=True, fresh_review=True))
        self.assertFalse(agree(fresh, current_owner=True, fresh_review=False))
        self.assertFalse(agree(fresh, current_owner=False, fresh_review=True))

    # guards: esc-64f17b0012bf41f6a2db9cc865aa6bc9
    def test_only_recent_supplied_evidence_of_the_right_pool_can_describe_capacity(self):
        self.assertEqual(self.capacity.summary(100, "West", "West-independent"), "available")
        self.assertEqual(replace(self.capacity, available=False).summary(110, "West", "West-independent"), "unavailable")
        for facts in (dict(source="hearsay"), dict(provider="North"), dict(pool="North-shared"),
                      dict(observed=111), dict(expires=110), dict(available=1)):
            evidence = replace(self.capacity, **facts)
            self.assertEqual(evidence.summary(110, "West", "West-independent"), "unknown")
            self.assertNotEqual(preflight(self.proposal, 110, evidence, **self.facts), self.next)
        for fields in (dict(provider="North"), dict(pool="North-shared")):
            other = replace(self.proposal, **fields)
            self.assertEqual(preflight(other, 110, replace(self.capacity, **fields),
                                       **(self.facts | dict(consent=other))), "shared outage")
        for fields in (dict(primary_provider="WEST"), dict(primary_pool=" west-independent ")):
            other = replace(self.proposal, **fields)
            self.assertEqual(preflight(other, 110, self.capacity, **(self.facts | dict(consent=other))), "shared outage")
        for field in ("primary_provider", "primary_pool", "provider", "pool"):
            other = replace(self.proposal, **{field: ""})
            self.assertEqual(preflight(other, 110, self.capacity, **(self.facts | dict(consent=other))),
                             "wait for capacity evidence")

    def test_no_inference_from_an_outage_a_timeout_or_unknown_delivery(self):
        self.assertEqual(preflight(self.proposal, 110, self.capacity, **self.facts), self.next)
        for fields in (dict(stopped=False), dict(stopped=None), dict(consent=None), dict(notice="attempting"),
                       dict(notice="unknown"), dict(independent=False), dict(budget=False), dict(eligible=False),
                       dict(privacy=False), dict(ordinary=False), dict(paused=True), dict(paused=None)):
            result = preflight(self.proposal, 110, self.capacity, **(self.facts | fields))
            self.assertNotEqual(result, self.next)

    def test_named_consent_does_not_transfer_to_another_owner_or_range(self):
        target = self.proposal.target
        for fields in (dict(generation=2), dict(reviewer=key("other")), dict(owner="Elm"), dict(alternate="Ivy"),
                       *(dict(target=replace(target, **delta)) for delta in
                         (dict(phase="followup"), dict(revision="d" * 40), dict(base="e" * 40),
                          dict(edition=key("new")), dict(assignment=key("substitute")), dict(series=key("rerun"))))):
            self.assertEqual(preflight(replace(self.proposal, **fields), 110, self.capacity, **self.facts),
                             "wait for the person")
