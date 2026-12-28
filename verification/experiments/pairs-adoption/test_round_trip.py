"""Equal-sized event histories cannot substitute for the expected deliveries, decisions or revisions."""
from copy import deepcopy
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

sys.path[:0] = [str(Path(__file__).resolve().parents[3]), str(Path(__file__).resolve().parent)]
import round_trip


class ReturnChecks(unittest.TestCase):
    people = dict(worker=SimpleNamespace(actor="Oak"), reviewer=SimpleNamespace(actor="Pine"))
    assignments = dict(worker="W", reviewer="R")

    def test_exchange_actors_and_ids_without_changing_receipt_or_decision_counts(self):
        rows = []
        for delivery, actor in (("first", "Oak"), ("second", "Pine")):
            for result in ("read", "acknowledged"):
                rows.append(dict(event=dict(kind="DispatchReceipt", inputs=[delivery], actor=actor,
                                            data=dict(delivery=delivery, result=result))))
        for note, actor, member in (("one", "Oak", "W"), ("two", "Pine", "R")):
            rows.append(dict(event=dict(kind="PairOffer", actor=actor, data=dict(advice=note, member=member))))
            rows.append(dict(event=dict(kind="PairDecision", inputs=["offer-"+note], actor=actor,
                                        data=dict(advice=note, recipient=member, decision="decline"))))

        def check(observed):
            round_trip.verify_obligations(observed, self.people, self.assignments, dict(worker="first", reviewer="second"),
                                          dict(one=("worker", "decline"), two=("reviewer", "decline")))

        check(rows)
        for left, right, key in ((0, 2, "actor"), (1, 3, "inputs"), (4, 6, "data"), (5, 7, "inputs")):
            changed = deepcopy(rows)
            a, b = changed[left]["event"], changed[right]["event"]
            a[key], b[key] = b[key], a[key]
            with self.subTest(left=left, key=key), self.assertRaises(AssertionError):
                check(changed)
        with self.assertRaises(AssertionError):
            check(rows[:1] + rows)

    def test_a_review_of_the_first_revision_or_a_different_move_cannot_cover_the_return(self):
        rows = []

        def append(actor, kind, member, inputs, **fields):
            rows.append(dict(event=dict(actor=actor, kind=kind, id=member+kind, inputs=inputs,
                                        data=dict(member=member, **fields))))

        for rev in ("one", "two"):
            for actor, member, state in (("Oak", "W", "handoff"), ("Pine", "R", "reviewed")):
                append(actor, "PairHandoff", member, [member], state=state, revision=rev, base="start")
        for actor, member in (("Oak", "W"), ("Pine", "R")):
            append(actor, "PairMove", member, [member], target="merged")
            append(actor, "PairMoveChecked", member, [member+"PairMove"], result="moved")
            append(actor, "PairHandoff", member, [member], state="closed")

        def check(observed):
            round_trip.verify_returns(observed, self.people, self.assignments, "start", ("one", "two"), "merged")

        check(rows)
        for index, change in ((3, dict(revision="one")), (2, dict(base="other")), (4, dict(target="two")),
                              (5, dict(result="unchanged")), (9, dict(member="W"))):
            changed = deepcopy(rows)
            changed[index]["event"]["data"].update(change)
            with self.subTest(index=index), self.assertRaises(AssertionError):
                check(changed)
        with self.assertRaises(AssertionError):
            check([rows[1], rows[0], *rows[2:]])
