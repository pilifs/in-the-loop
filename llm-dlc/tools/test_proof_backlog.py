"""Safety of cross-record reconciliation and stable, read-only reports."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import backlog_links
import backlog_targets
import proof_backlog


class Backlog(unittest.TestCase):
    def test_ordinary_decision_requires_completion_and_independent_replay(self):
        r = dict(taskInputsCurrent=True, execution="completed", vacuous=False, conclusion="refuted",
                 replay={"by": "jvm", "reproduced": True})
        self.assertTrue(backlog_targets.qualified(r))
        for change in (dict(vacuous=True), dict(taskInputsCurrent=False), dict(execution="failed"),
                       dict(replay=None), dict(replay={"by": "interpreter", "reproduced": True})):
            self.assertFalse(backlog_targets.qualified({**r, **change}))

    def test_distinguish_qualified_conditional_and_finite_answers(self):
        row = dict(expected="established", route="unresolved", blocker=None, results=[])
        row["results"].append(dict(scope="finite", status="established"))
        self.assertEqual(backlog_targets.classify(row)[0], "strengthen")
        row["results"].append(dict(scope="conditional", status="established"))
        self.assertEqual(backlog_targets.classify(row)[0], "conditional")
        self.assertEqual(row["formal"], "open")
        row["results"].append(dict(scope="original", status="refuted"))
        self.assertEqual(backlog_targets.classify(row)[0], "reconcile")
        self.assertEqual(row["formal"], "disputed")
        row["results"][-1].update(method="original JVM startup witness", vmOptions=["-Dline.separator=|"])
        self.assertEqual(backlog_targets.classify(row)[0], "decided")
        self.assertEqual(row["formal"], "refuted")
        self.assertEqual(row["finite"], "established")

    def test_refusal_has_to_match_the_registration(self):
        row = dict(expected="unresolved", route="unresolved", expectedRefusalMatched=False, results=[])
        self.assertEqual(backlog_targets.classify(row)[0], "reconcile")
        row["expectedRefusalMatched"] = True
        self.assertEqual(backlog_targets.classify(row)[0], "control")

    def test_crosswalk_keeps_the_old_row_and_applies_holds_only_to_their_scope(self):
        common = dict(url="https://github.com/team/demo/pull/1", revisions={"parent": "x", "fix": "y"})
        project = dict(**common, source="pair/review.json", disposition="strengthen", claim="history", reason="test")
        successor = dict(project, source="pair/assessments/later/review.json")
        observation = dict(common, source="example/comparison.json")
        other = dict(observation, revisions={"parent": "x", "fix": "z"})
        with tempfile.TemporaryDirectory() as tmp, patch.object(backlog_links, "holds", return_value=[
            {"scope": "assessment", "folder": "pair"}]):
            backlog_links.reconcile(Path(tmp), [], [project, successor], [observation, other], [])
        self.assertEqual(project["disposition"], "protected")
        self.assertEqual(successor["disposition"], "strengthen")
        self.assertEqual(len(observation["relatedReviews"]), 2)
        self.assertEqual(other["relatedReviews"], [])

    def test_caller_match_requires_guard_and_independent_controls(self):
        row = dict(source="pair/review.json", revisions={"parent": "a", "fix": "b"}, entry="read",
                   formal={"assert": "result", "assume": "x"}, setup={"jdk": {"path": "jdk"}},
                   sides={s: {"receipt": s} for s in ("parent", "fix")})
        spec = dict(entry="read", revisions=row["revisions"], jdk="jdk", assume="x", caller={"caller": "hash"},
                    array=8, unwind=16, inputs=[["1"]],
                    sides={s: dict(jars=[{"sha256": "jar"}], expected=[True]) for s in row["sides"]})
        args = ["checker", "prove", "read", "--engine", "native", "--gaps", "strict", "--assert", "result",
                "--unwind", "16", "--max-array-length", "8", "--assume", "x"]
        receipt = dict(argv=args, callerClassSha256=spec["caller"], classpath=[{"sha256": "jar"}],
                       jvmReadbacks=[{"args": ["1"], "value": True}])
        proof = dict(verdict="verified", complete=True, vacuity="non-vacuous", assume="x", assertion="result")
        negative = dict(verdict="violation", jvmReplay={"reproduced": True})
        side = dict(positive=proof, negative=negative, claim=proof, controlsPassed=True, qualified=True, jvm=[True])
        record = dict(case="example", job="job", sides={"parent": side, "fix": side})
        with patch.object(backlog_links, "_read", return_value=receipt):
            def check():
                return backlog_links._check_gate(Path.cwd(), row, spec, record)
            self.assertTrue(check()["sameArchiveBytes"])
            receipt["classpath"][0]["sha256"] = "other"
            self.assertFalse(check()["sameArchiveBytes"])
            negative["jvmReplay"]["reproduced"] = False
            with self.assertRaisesRegex(ValueError, "negative"):
                check()
            args[-1] = "other"
            with self.assertRaisesRegex(ValueError, "guard"):
                check()

    def test_filters_preserve_denominator_and_diagnostics(self):
        rows = [dict(collection="targets", example="012", claim="reader", open=True,
                     disposition="decided", id="t", statement="old", reason="later"),
                dict(collection="targets", example="013", claim="reader", open=False)]
        doc = dict(rows=rows, summary={"targets": {"rows": 2}}, issues=["unreadable evidence"])
        out = io.StringIO()
        with patch.object(proof_backlog, "inventory", return_value=doc), contextlib.redirect_stdout(out):
            status = proof_backlog.main(["--example", "12", "--open", "--search", "LATER", "--json"])
        self.assertEqual(status, 1)
        result = json.loads(out.getvalue())
        self.assertEqual(result["rows"], [rows[0]])
        self.assertEqual(result["summary"]["targets"]["rows"], 2)


if __name__ == "__main__":
    unittest.main()
