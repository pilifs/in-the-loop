"""Terminal work updates from invented observations, including early closure and overlapping rounds."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.rules import pair_updates as updates
from factory.rules.pairs import Binding, Fact, Inclusion, Journal, Writer

BASE, HEAD, OTHER, LINE, JOURNAL = (c * 40 for c in "abcde")
WORKER = Fact(1, "w", "PairAssigned", "w", actor="one", seat="Cedar", role="worker", team="wood", round="first")
REVIEWER = replace(WORKER, seq=2, id="r", member="r", actor="two", role="reviewer", seat="Oak")
W = Binding("w", True, 1, "one", active_generation=1)
R = Binding("r", True, 1, "two", active_generation=1)
HAND = Fact(3, "h", "PairHandoff", "w", actor="one", phase="part", state="handoff", base=BASE, revision=HEAD, report=True)
REVIEW = replace(HAND, seq=4, id="v", member="r", actor="two", state="reviewed")
CLOSE_W = Fact(5, "cw", "PairHandoff", "w", actor="one", state="closed")
CLOSE_R = replace(CLOSE_W, seq=6, id="cr", member="r", actor="two")
LEFT_W = Binding("w", False)
LEFT_R = Binding("r", False)
OUTSIDE = Writer(LINE, JOURNAL, (Inclusion(HEAD, "outside"),))
LANDED = Writer(LINE, JOURNAL, (Inclusion(HEAD, "accepted", LINE, BASE, LINE, JOURNAL),))


def journal(*events, bindings=(W, R), **changes):
    return replace(Journal("repo", "1" * 64, 10, (WORKER, REVIEWER, *events), bindings), **changes)


def rows(cut, writer=OUTSIDE, invalid=()):
    return updates.board(updates.prepare(cut), writer, 123, invalid)["updates"]


def row(*events, writer=OUTSIDE, **options):
    result, = rows(journal(*events, **options), writer)
    return result


class Notices(unittest.TestCase):
    def test_review_and_inclusion_are_independent(self):
        self.assertEqual(row()["kind"], "active")
        self.assertEqual(row(HAND)["kind"], "handoff")
        match = row(HAND, REVIEW)
        self.assertEqual(match["kind"], "reviewed")
        self.assertIn("outside", match["message"])
        for state in ("accepted", "satisfied", "indirect"):
            writer = replace(LANDED, results=(Inclusion(HEAD, state),))
            for reports in [(HAND,), (HAND, REVIEW)]:
                item = row(*reports, writer=writer)
                self.assertEqual((item["kind"], item["integration"]), ("included", state))
                self.assertIn(HEAD[:12] + " is on the line", item["message"])
                self.assertNotIn("approved", str(item))

    def test_close_in_either_order_and_keep_the_remaining_owner(self):
        for close, bindings, remaining in [(CLOSE_W, (LEFT_W, R), "Oak"), (CLOSE_R, (W, LEFT_R), "Cedar")]:
            cut = journal(HAND, REVIEW, close, bindings=bindings)
            self.assertEqual(updates.writer_inputs(updates.prepare(cut)), ([HEAD], [BASE]))
            self.assertEqual(rows(cut)[0]["kind"], "handoff")
            self.assertEqual(rows(cut, LANDED)[0]["open"], [remaining])
            self.assertEqual(rows(cut, LANDED)[0]["kind"], "included")
            for field in ("replaced_bases", "unknown_bases"):
                self.assertEqual(rows(cut, replace(LANDED, **{field: (BASE,)}))[0]["kind"], "check")
        done = journal(HAND, REVIEW, CLOSE_W, CLOSE_R, bindings=(LEFT_W, LEFT_R))
        self.assertEqual(rows(done), [])
        self.assertEqual(updates.writer_inputs(updates.prepare(done)), ([], []))
        self.assertEqual(rows(journal(HAND, CLOSE_R, replace(CLOSE_W, seq=7), bindings=(LEFT_W, LEFT_R))), [])

    def test_next_assignment_and_support_do_not_take_over_the_old_round(self):
        log = replace(WORKER, seq=7, member="l", id="l", role="log", actor="support", seat="Log")
        new = replace(WORKER, seq=8, member="n", id="n", round="second", actor="three")
        bindings = (LEFT_W, R, Binding("l", True, 1, "support"), Binding("n", True, 2, "three"))
        cut = journal(HAND, REVIEW, CLOSE_W, log, new, bindings=bindings)
        self.assertEqual([(r["kind"], r["open"]) for r in rows(cut, LANDED)],
                         [("included", ["Oak"]), ("active", ["Cedar"])])
        self.assertEqual(rows(journal(HAND, CLOSE_W, CLOSE_R, log, bindings=(LEFT_W, LEFT_R, bindings[2]))), [])

    def test_replacement_even_at_equal_sequence_never_revives_old_work(self):
        owner = replace(W, owner="new", generation=2)
        fresh = replace(HAND, actor="new")
        for events in [(), (HAND,), (fresh, replace(HAND, seq=5, id="old"))]:
            cut = journal(*events, bindings=(owner, R))
            self.assertEqual(updates.writer_inputs(updates.prepare(cut)), ([], []))
            self.assertEqual(rows(cut, LANDED)[0]["kind"], "check")
        self.assertEqual(row(fresh, bindings=(owner, R))["kind"], "handoff")
        replaced = replace(CLOSE_W, actor="new")
        self.assertEqual(row(HAND, replaced, bindings=(LEFT_W, R), writer=LANDED)["kind"], "check")
        self.assertEqual(row(fresh, replaced, bindings=(LEFT_W, R), writer=LANDED)["kind"], "included")

    def test_supersession_and_resumption_retire_the_earlier_match(self):
        later = replace(HAND, seq=5, id="later")
        self.assertEqual(row(HAND, REVIEW), row(HAND, REVIEW, later, writer=replace(OUTSIDE, line=OTHER)))
        superseded = row(HAND, REVIEW, replace(later, revision=OTHER), writer=LANDED)
        self.assertEqual(superseded["kind"], "check")
        self.assertNotIn(HEAD[:12], str(superseded))
        for state in ("working", "waiting", "testing", "blocked", "incomplete"):
            resumed = replace(later, state=state, revision="")
            item = row(HAND, REVIEW, resumed, writer=LANDED)
            self.assertEqual(item["kind"], "blocked" if state in ("blocked", "incomplete") else "active")
            self.assertIsNone(item["handoff"])
            self.assertEqual(row(HAND, REVIEW, resumed, replace(HAND, id="again", seq=6))["kind"], "handoff")

    def test_review_from_another_base_is_visible_without_extending_coverage(self):
        # The two bases reported for the same head in zip-4, including after the worker left.
        shorter = replace(REVIEW, base=OTHER)
        item = row(HAND, shorter)
        self.assertEqual((item["kind"], item["review"]), ("handoff", "unmatched"))
        self.assertEqual(item["otherReviewBases"], [OTHER])
        self.assertIn("different base", item["message"])
        after = row(HAND, shorter, CLOSE_W, bindings=(LEFT_W, R), writer=LANDED)
        self.assertEqual((after["kind"], after["otherReviewBases"]), ("included", [OTHER]))
        again = row(HAND, shorter, replace(HAND, id="resume", seq=5, state="working"),
                    replace(HAND, id="again", seq=6))
        self.assertEqual(again["otherReviewBases"], [])

    def test_material_uses_full_scope_and_ownership_but_ignores_unrelated_activity(self):
        first = row(HAND)["material"]
        same = row(HAND, replace(HAND, seq=4, id="repeat"), seq=40, writer=replace(OUTSIDE, line=OTHER))
        self.assertEqual(first, same["material"])
        for options in [dict(repository="other"), dict(bindings=(replace(W, generation=2), R)),
                        dict(bindings=(W, replace(R, active_generation=2)))]:
            self.assertNotEqual(first, row(HAND, **options)["material"])
        for change in [dict(base=OTHER), dict(phase="new")]:
            self.assertNotEqual(first, row(replace(HAND, **change))["material"])
        rev = HEAD[:12] + "f" * 28
        revision = row(replace(HAND, revision=rev), writer=replace(OUTSIDE, results=(Inclusion(rev, "outside"),)))
        self.assertEqual(row(HAND)["message"], revision["message"])
        self.assertNotEqual(first, revision["material"])

    def test_check_blocker_and_inclusion_are_distinct(self):
        blocked = replace(REVIEW, state="incomplete")
        for writer in (LANDED, OUTSIDE):
            item = row(HAND, blocked, writer=writer)
            self.assertEqual(item["kind"], "blocked")
            self.assertIn("Oak", item["message"])
            self.assertIn("on the line" if writer == LANDED else "outside", item["message"])
        for writer in (replace(LANDED, problem="writer-moved"), replace(LANDED, problem="writer-unavailable"),
                       replace(LANDED, results=(Inclusion(HEAD, "conflict"),)), replace(LANDED, results=())):
            item = row(HAND, blocked, writer=writer)
            self.assertEqual(item["kind"], "check")
            self.assertIn("Oak", item["message"])
            self.assertNotIn("on the line", item["message"])
        for cut in [journal(HAND, paused=True), journal(HAND, bindings=(W,)), journal(replace(HAND, base=HEAD)),
                    journal(HAND, bindings=(replace(W, generation=0), R)), journal(replace(HAND, report=False))]:
            self.assertEqual(rows(cut, LANDED)[0]["kind"], "check")
        self.assertEqual(rows(journal(HAND), LANDED, [(BASE, HEAD)])[0]["kind"], "check")

    def test_contradictory_history_or_receipts_fail_closed(self):
        for cut in [journal(HAND, CLOSE_W), journal(HAND, bindings=(W, W)), journal(HAND, seq=1),
                    journal(HAND, CLOSE_W, replace(HAND, seq=7), bindings=(LEFT_W, R))]:
            with self.assertRaises(ValueError):
                rows(cut, LANDED)
        with self.assertRaises(ValueError):
            rows(journal(HAND), replace(LANDED, results=LANDED.results + OUTSIDE.results))


if __name__ == "__main__":
    unittest.main()
