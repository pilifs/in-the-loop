"""Qualification of the stateful I/O measurements, without launching a checker or a JVM."""
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import measure
import report
from sweep_results import repeats


class Evidence(unittest.TestCase):
    def test_a_combined_batch_replaces_the_earlier_law_and_keeps_its_history(self):
        case = {"role": "law", "checks": [dict(id="toy", stream="controls", law="count", what="example",
                                                prediction={"fix": "establish"})]}
        def measurement(verdict):
            return {"answers": {"toy": {"fix": {"strict": dict(verdict=verdict, seconds=1),
                                                "jvm": dict(points=1, false=0, threw=0)}}}}

        for label in ("merged", "merged-again"):
            runs = {("laws", "demo"): measurement("open"), (label, "demo"): measurement("established")}
            def table(labels):
                return report.laws({"demo": case}, runs, labels, "laws", [None])
            self.assertIn("open", table(["laws"]))
            self.assertIn("proved, 1 s, open at first", table(["laws", label]))
            self.assertIn("open", table(["laws"]))

    def test_refresh_changes_only_the_law_rows_already_on_the_page(self):
        before = "| Library | Class | Result |\n|---|---|---|\n| Example | Reader | open |"
        new = before.replace("open", "proved")
        extra = "| Other | Reader | proved |"
        self.assertEqual(report.refresh_laws(before, new + "\n" + extra), new)
        with self.assertRaises(ValueError):
            report.refresh_laws(before, extra)
        with self.assertRaises(ValueError):
            report.refresh_laws(before, new.replace("proved", "proved | another"))

    def test_incomplete_combined_page_cannot_borrow_an_old_answer(self):
        frozen = {"demo": {"absent": ["parent"], "checks": [{"id": "toy", "strict": True}]}}
        jvm = {"points": 1, "false": 0, "threw": 0}
        answer = {"fix": {"strict": {"verdict": "established"}, "jvm": jvm}}
        runs = {("laws", "demo"): {"answers": {"toy": answer}}}
        for missing in ({}, {"fix": {"jvm": jvm}}, {"fix": {"strict": answer["fix"]["strict"]}}):
            runs["merged", "demo"] = {"answers": {"toy": missing}}
            with self.assertRaisesRegex(ValueError, "incomplete"):
                report.require_combined(frozen, runs, "merged")
        runs["merged", "demo"]["answers"]["toy"] = answer
        report.require_combined(frozen, runs, "merged")
        frozen["demo"]["checks"][0]["strict"] = False
        runs["merged", "demo"]["answers"]["toy"] = {"fix": {"jvm": jvm}}
        report.require_combined(frozen, runs, "merged")

    # guards: esc-8f53dd76302047e0ae0a33d5483ffbd5
    def test_an_inverted_control_needs_a_true_result_at_one_point(self):
        for attempt in (None, {"problem": "JVM failed"}, {"points": 0}, {"points": 1},
                        {"points": 2, "false": 0, "threw": 0}, {"points": 1, "false": 0, "threw": 1}):
            self.assertFalse(repeats(attempt, opposite=True), attempt)
        for value in (True, False):
            replay = dict(points=1, false=int(not value), threw=0)
            self.assertEqual(repeats(replay, opposite=True), value)
            self.assertEqual(repeats(replay, opposite=False), not value)

    # guards: esc-8f53dd76302047e0ae0a33d5483ffbd5
    def test_an_unavailable_class_cannot_refute_a_claim(self):
        replay = dict(points=1, false=0, threw=1, first=["0 -> throws java.lang.NoClassDefFoundError"])
        self.assertFalse(repeats(replay, opposite=False))
        replay["first"] = ["0 -> throws java.io.IOException"]
        self.assertTrue(repeats(replay, opposite=False))

    # guards: esc-3c94be2992a14085a1b72607be5cfdff
    def test_only_the_registered_strict_statement_counts(self):
        row = dict(id="control", cls="Study", method="check", params=[["int", "n"]], guard="n == 1", post={"fix": "!result"})
        proof = {"target": "Study#check(int)", "assume": "n == 1", "assert": "!result", "output": "", "proof": "complete",
                 "verdict": "verified", "search": {"gap_mode": "strict", "native": {"solver_calls": 3, "arithmetic_answers": 2}},
                 "stated": {"bounds": {"complete": True}, "vacuity": {"status": "non-vacuous"}, "gap_mode": "strict"}}
        with tempfile.TemporaryDirectory() as folder, patch.object(measure.subprocess, "run") as run:
            side = SimpleNamespace(classes=folder, cp=folder, work=folder, env={})
            for change in ({}, {"assert": "result"}, {"assume": "n == 0"}, {"target": "Other#check(int)"},
                           {"stated": dict(proof["stated"], gap_mode="assume")},
                           {"search": {}}, {"search": {"gap_mode": "assume"}}):
                run.return_value = SimpleNamespace(returncode=0, stdout=json.dumps([proof | change]))
                got = measure.strict("example", {}, row, "fix", {"fix": side}, Path(folder), "checker", 1)
                self.assertEqual(got["verdict"], "open" if change else "established", change)
                if not change:
                    self.assertEqual((got["solver_calls"], got.get("arithmetic_answers")), (3, 2))

    def test_the_heap_diagnostic_cannot_restore_a_proof_with_an_implicit_charset(self):
        row = dict(id="example", what="content", post={"fix": "result"}, strict=True, prediction={"fix": "establish"})
        held = dict(absent=["parent"], checks=[row])
        diagnostic = dict(verdict="established", seconds=1)
        refused = dict(verdict="open", blocker="unbound encoding")
        runs = {(label, "I4"): {"answers": {"example": {"fix": {"strict": strict}}}}
                for label, strict in [("heap-only", diagnostic), ("review-heap", refused)]}
        rendered = report.table("I4", held, runs, ["review-heap", "heap-only"])
        self.assertIn("open: unbound encoding", rendered)
        self.assertNotIn("proved", rendered)

    # guards: esc-8f53dd76302047e0ae0a33d5483ffbd5
    def test_a_proof_is_checked_against_points_measured_in_another_batch(self):
        row = dict(id="example", points=2, post={"fix": "result"})
        answers = {"unmodified": {"strict": {"verdict": "established"}},
                   "later": {"jvm": dict(points=2, false=1, threw=0)}}
        _, errors = report.compare(row, "fix", answers)
        self.assertEqual(len(errors), 1)
        self.assertIn("unmodified", errors[0])
        answers["later"]["jvm"].update(false=0)
        self.assertEqual(report.compare(row, "fix", answers)[1], [])
        answers["later"]["jvm"].update(points=1)
        self.assertTrue(report.compare(row, "fix", answers)[1])

        # A JVM can repeat a counterexample outside the sampled points.
        answers["later"]["jvm"].update(points=2)
        answers["later"]["strict"] = dict(verdict="refuted", replayed={"fix": dict(points=1, false=1, threw=0)})
        _, errors = report.compare(row, "fix", answers)
        self.assertEqual(len(errors), 1)
        self.assertIn("unmodified", errors[0])
        self.assertIn("later", errors[0])


if __name__ == "__main__":
    unittest.main()
