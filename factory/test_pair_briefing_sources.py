"""Invented observations only. No store or live source."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.rules.pair_briefing_sources import SOURCES, observe, valid_key


def batch(source, after, *events):
    return dict(op="observe", base=0, source=source, after=after, events=list(events))


def fact(seq, kind, *, subject="ochre", status="known", ref="visit", until=500, **extra):
    return dict(seq=seq, kind=kind, subject=subject, status=status, ref=ref, until=until, **extra)


def assignment(seq, worker="first", until=500):
    return fact(seq, "assignment", until=until, binding=dict(worker=worker, reviewer="second", round=None))


class Observations(unittest.TestCase):
    def test_a_different_job_cannot_clear_a_refusal_gap_or_expiry(self):
        for status in ("withheld", "missing", "known"):
            with self.subTest(status=status):
                state = {}
                first = fact(1, "job", ref="first-job", status=status, until=110)
                observe(state, batch("job", 0, first), 1, 100)
                observe(state, batch("job", 1, fact(2, "job", ref="other-job")), 2, 105)
                jobs = state["facts"]["ochre"]["job"]
                self.assertIn("first-job", jobs)
                observe(state, batch("job", 2, fact(3, "job", ref="other-job")), 3, 110)
                self.assertEqual(jobs["first-job"], dict(first, revision=1, at=100))
                observe(state, batch("job", 3, fact(4, "job", ref="first-job", status="missing")), 4, 120)
                self.assertEqual(jobs["first-job"]["status"], "withheld" if status == "withheld" else "missing")
                observe(state, batch("job", 4, fact(5, "job", ref="first-job")), 5, 130)
                self.assertEqual(jobs["first-job"]["status"], "known")
                self.assertEqual(jobs["other-job"]["seq"], 3)

    def test_same_report_twice_advances_evidence_but_a_heartbeat_only_moves_the_cursor(self):
        state = {}
        report = fact(2, "report", role="worker")
        observe(state, batch("journal", 0, assignment(1), report), 1, 100)
        facts = state["facts"]["ochre"]
        original = deepcopy(facts)
        observe(state, batch("journal", 2, dict(seq=3, kind="heartbeat")), 2, 100)
        self.assertEqual(facts, original)
        observe(state, batch("journal", 3, dict(report, seq=4)), 3, 100)
        self.assertEqual(facts["journal"]["visit"], dict(original["journal"]["visit"], seq=4, revision=3))
        self.assertEqual(state["bindings"]["ochre"]["revision"], 1)

    def test_only_the_previous_batch_on_that_source_can_repeat(self):
        state = {}
        first = batch("job", 0, fact(1, "job"), fact(2, "job"))
        observe(state, first, 1, 100)
        observe(state, batch("writer", 0, fact(1, "writer")), 2, 110)
        saved = deepcopy(state)
        observe(state, dict(first, base=2), 3, 600)
        self.assertEqual(state, saved)
        for other in (batch("job", 0, fact(1, "job", ref="other"), fact(2, "job")),
                      batch("job", 1, fact(2, "job")), batch("job", 3, fact(4, "job")),
                      batch("job", 2, fact(3, "job"), fact(5, "job"))):
            self.assertRaises(ValueError, observe, state, other, 3, 120)
            self.assertEqual(state, saved)
        observe(state, batch("job", 2, fact(3, "job")), 3, 120)
        self.assertRaises(ValueError, observe, state, first, 4, 130)

    def test_only_assignment_can_replace_or_renew_a_binding(self):
        state = {}
        first = assignment(1, until=110)
        observe(state, batch("journal", 0, first), 1, 100)
        first["binding"]["worker"] = "later"
        self.assertEqual(state["facts"]["ochre"]["journal"]["visit"]["binding"]["worker"], "first")
        observe(state, batch("journal", 1, fact(2, "advice", role="reviewer")), 2, 110)
        self.assertEqual(state["bindings"]["ochre"], dict(worker="first", reviewer="second",
                                                          round=None, at=100, until=110, revision=1))
        observe(state, batch("journal", 2, fact(3, "assignment", status="missing"),
                             fact(4, "report", role="worker")), 3, 120)
        self.assertNotIn("ochre", state["bindings"])
        observe(state, batch("journal", 4, assignment(5, "later")), 4, 130)
        self.assertEqual(state["bindings"]["ochre"]["worker"], "later")

    def test_refusal_requires_recovery_for_that_source_and_subject(self):
        state = {}
        observe(state, batch("journal", 0, assignment(1), fact(2, "report", status="withheld", role="worker")), 1, 100)
        self.assertNotIn("ochre", state["bindings"])
        observe(state, batch("journal", 2, dict(seq=3, kind="heartbeat"), fact(4, "assignment", status="missing"),
                             fact(5, "advice", subject="umber", role="reviewer")), 2, 110)
        observe(state, batch("job", 0, fact(1, "job")), 3, 120)
        self.assertEqual(state["facts"]["ochre"]["journal"]["visit"]["status"], "withheld")
        observe(state, batch("journal", 5, assignment(6)), 4, 130)
        self.assertEqual(state["facts"]["ochre"]["journal"]["visit"]["status"], "known")

    def test_reference_bound_counts_distinct_entries_and_rejects_a_whole_batch(self):
        state = {}
        for after in range(0, 2048, 128):
            jobs = (fact(i, "job", ref=f"task-{i}") for i in range(after + 1, after + 129))
            observe(state, batch("job", after, *jobs), after + 1, 100)
        event = fact(2049, "job", ref="task-1")
        overflow = batch("job", 2048, event, fact(2050, "job", ref="another"))
        self.assertRaises(ValueError, observe, state, overflow, 2049, 110)
        jobs = state["facts"]["ochre"]["job"]
        self.assertEqual(jobs["task-1"]["seq"], 1)
        observe(state, batch("job", 2048, event, dict(event, seq=2050)), 2049, 110)
        self.assertEqual(len(jobs), 2048)
        self.assertEqual(jobs["task-1"]["seq"], 2050)

    def test_sources_are_separate_and_only_accept_their_own_closed_shapes(self):
        state = {}
        for source in SOURCES:
            kind = {"journal": "report", "list": "queue"}.get(source, source)
            event = fact(1, kind, role="worker") if source == "journal" else fact(1, kind)
            observe(state, batch(source, 0, event), 1, 100)
        self.assertEqual(set(state["facts"]["ochre"]), set(SOURCES))
        for event in (fact(2, "writer"), fact(2, "report"), fact(2, "advice", role="other"),
                      fact(2, "report", role="worker", until=100), dict(assignment(2), subject="general"),
                      assignment(2, "second"), dict(assignment(2), status="missing"),
                      dict(seq=2, kind="heartbeat", ref="extra")):
            self.assertRaises(ValueError, observe, state, batch("journal", 1, event), 2, 100)
        self.assertEqual(state["positions"]["journal"]["seq"], 1)

    def test_invalid_or_oversized_input_leaves_no_partial_state(self):
        self.assertTrue(valid_key("a" * 32))
        for value in (None, "", "a" * 33, "X", "1a", "a/b", "a\n"):
            self.assertFalse(valid_key(value))
        state = {}
        full = batch("metric", 0, *(fact(i, "metric", subject=f"slot-{i}") for i in range(1, 129)))
        for invalid in (dict(full, base=True), dict(full, after=False), dict(full, extra=None), batch("metric", 0),
                        batch("metric", 0, fact(True, "metric")), batch("metric", 0, fact(1, "metric", until=2**53)),
                        batch("metric", 0, *full["events"], fact(129, "metric"))):
            self.assertRaises(ValueError, observe, state, invalid, 1, 100)
            self.assertEqual(state, {})
        observe(state, full, 1, 100)
        saved = deepcopy(state)
        overflow = batch("metric", 128, fact(129, "metric", subject="slot-1"), fact(130, "metric"))
        self.assertRaises(ValueError, observe, state, overflow, 2, 110)
        self.assertEqual(state, saved)


if __name__ == "__main__":
    unittest.main()
