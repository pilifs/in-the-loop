"""Compare the real publisher and its caller to the reviewed project decisions."""
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

from loop_review import ROOT, capture, control_focus, publisher_history

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class PublisherHistory(unittest.TestCase):
    def test_ambiguous_finite_inputs_are_refused_before_answering_or_accepting_a_report(self):
        from loop_review import control_cases, controls, files, finite_calls

        def claim(name, expected, actual):
            return dict(id=name, control="check", expected=dict(parent=expected, fix=expected),
                        sides={s: dict(observation=actual) for s in ("parent", "fix")})

        stable = claim("check", {"return": "ok"}, {"return": "ok"})
        for expected, actual in [
                ({"return": 1}, {"return": True}), ({"return": False}, {"return": 0}),
                ({"return": 1.0}, {"return": 1}), ({"return": -0.0}, {"return": 0.0}),
                ({"return": [{"n": 1}]}, {"return": [{"n": True}]}),
                ({"contains": ["ok"], "files": {"name": 1}}, {"return": "ok", "files": {"name": True}}),
                ({"contains": ["ok"], "files": None}, {"return": "ok"})]:
            self.assertTrue(finite_calls.v1.agrees(expected, actual))
            self.assertFalse(controls._agrees(expected, actual))
            self.assertFalse(finite_calls.agrees(expected, actual))
            bad = claim("question", expected, actual)
            groups = [((stable, stable), True), ((bad, stable), False)]
            with self.subTest(expected=expected), self.assertRaisesRegex(ValueError, "ambiguous"):
                finite_calls.inputs(groups)
            candidate = mock.Mock()
            with self.assertRaisesRegex(ValueError, "ambiguous"):
                finite_calls.answer(groups, candidate)
            candidate.assert_not_called()

            item = dict(id=bad["id"], inputs=finite_calls.v1.inputs(groups[-1]).decode(), kind="branch", expected={})
            case = dict(schema=control_cases.SCHEMA, cases=[item], adapterSha256=files.source_digest(finite_calls.v1))
            with self.assertRaisesRegex(ValueError, "ambiguous"):
                control_cases._plan(case)

        # Each side matches its own measurement. Only the relationship
        # between the two registered control predictions changed type.
        control = claim("check", {"return": 1}, {"return": 1})
        control["expected"]["fix"] = control["sides"]["fix"]["observation"] = {"return": True}
        with self.assertRaisesRegex(ValueError, "control prediction"):
            finite_calls.admit(dict(stable, id="q"), control)
        with self.assertRaisesRegex(ValueError, "self-controlled"):
            finite_calls.admit(stable, dict(stable, role="another"))
        self.assertTrue(finite_calls.agrees({"contains": ["a"], "files": {"name": None}},
                                            {"return": "abc", "files": {"name": None}}))
        self.assertTrue(finite_calls.agrees({"return": None}, {"return": None}))
        self.assertFalse(finite_calls.agrees({"return": None}, {}))
        self.assertEqual(finite_calls.inputs(iter([((stable, stable), True)])),
                         finite_calls.v1.inputs([((stable, stable), True)]))

    def test_an_unchanged_publisher_cannot_disagree_with_replay_on_a_retyped_return(self):
        from loop_review import controls, controls_v1, digest, encode, finite_calls, finite_v1

        case = "verification/projects/test"
        receipt = "runs/worker/observations.json"
        attempt = dict(job="worker", state="collected", status="passed",
                       receiptSha256="b"*64, fulfillment=dict(state="fulfilled"))
        claims, questions, trials = [], [], []
        for key, role in [("check", "Control"), ("target", "Intent")]:
            base = dict(id=key, control="check", role=role, domain="test", statement="result", falsifier="other",
                        expected={side: {"return": 1} for side in controls.SIDES})
            readings, grades = {}, {}
            for side in controls.SIDES:
                changed = key == "target" and side == "fix"
                actual = {"return": True if changed else 1}
                grade = "unexpected difference" if changed else "matched"
                readings[side] = dict(side=side, claim=key, kind="finite original JVM", receipt=receipt,
                                      conclusion=grade, observation=actual)
                grades[side] = dict(observed=actual, outcome=grade, receipt=receipt)
                if key == "target":
                    grades[side]["finiteVerdict"] = "refuted" if changed else "established"
                trials.append(dict(id=key, side=side, outcome=actual, prediction="refuted" if changed else "matched"))
            claims.append(dict(base, subjectId="actor", sides=readings))
            questions.append(dict(base, subject="test", sides=grades,
                                  verdict="refuted" if key == "target" else "established"))
        review = dict(schema="project-pr-review/v1", claims=claims, qualifiedQuestions=questions,
                      routing=dict(rows=[dict(id="actor", subject="test")]), attempts=[attempt], state="reported")
        source = dict(schema="public-observations/v1", deployments=dict(test=dict(observations=trials)))
        inventory = dict(schema=controls.INPUTS, revision="a"*40,
                         reviews={case+"/review.json": json.dumps(review)},
                         observations={case+"/"+receipt: json.dumps(source)})
        pin, pairs = digest(encode(inventory)), {}
        report = controls_v1.compare(inventory, pin, set(), set(), calls=pairs)
        self.assertEqual(report["rows"][1]["verdict"], "refuted")
        old = finite_calls.v1.answer([(pairs[case, "target"], False)], finite_v1.qualify)
        self.assertEqual(old["decisions"][0]["verdict"], "open")
        calls = {}
        for destination in (None, calls):
            with self.assertRaisesRegex(ValueError, "ambiguous fix observation"):
                controls.compare(inventory, pin, set(), set(), calls=destination)
            self.assertEqual(calls, {})

    def test_focus_reopens_the_target_and_only_its_unavoidable_peers(self):
        def row(key, *failed):
            return dict(case="review", id=key, reviewSha256="a"*64, gap=None, failures=list(failed))

        report = dict(evidenceSha256="b"*64, allow=[], rows=[
            row("same subject", "stable"), row("target", "stable", "subject"),
            row("another", "stable", "subject", "anchor"), row("unchanged"), dict(gap="open")])
        plan = control_focus.plan(report, 1)
        self.assertEqual(plan["acceptAny"], ["stable", "subject"])
        self.assertEqual(plan["additional"], [2])
        with self.assertRaisesRegex(ValueError, "control focus"):
            control_focus.focus(report, dict(plan, additional=[]))
        for index in (3, 4, True):
            with self.assertRaises(ValueError):
                control_focus.plan(report, index)

    def test_missing_pinned_observation_cannot_fall_back_to_current_files(self):
        case = json.loads((ROOT / publisher_history.CASE).read_bytes())
        with mock.patch.object(capture, "LocalTree") as local:
            tree = local.return_value
            tree.sha = case["revision"]
            tree.read_many.return_value = {}
            with self.assertRaisesRegex(ValueError, "incomplete pinned"):
                publisher_history.inventory(case)
            local.assert_called_once_with(ROOT, case["revision"])
            tree.read_many.assert_called_once()

    @cost("tool")
    def test_reviewed_project_decisions(self):
        # Exercise the checkout publisher, including the transition from Git to offline replay.
        case = json.loads((ROOT / publisher_history.CASE).read_bytes())
        calls = 10_859 + (16 if "focus" in case else 0)  # All four binary control checks in a focused review.
        result = subprocess.check_output([sys.executable, ROOT / "llm-dlc/tools/loop.py", "publisher"], text=True)
        self.assertIn(f"· {calls:,} calls matched", result)
        self.assertIn("943 reviewed decisions", result)
        self.assertIn("1029 questions in 117 assessments", result)


if __name__ == "__main__":
    unittest.main()
