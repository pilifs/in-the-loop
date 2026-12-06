#!/usr/bin/env python3
"""A review says, in the review itself, what the setup it rests on turned off, edited or rebuilt.

    python3 llm-dlc/tools/test_setup_conditions.py

guided-java-pr-calibration-10's setup ran Gradle's own build with its dependency verification off (J11) and gRPC's
with a line of its settings.gradle deleted (J13), and only the setup record said so: a reader of the review saw
neither. The setup record now carries such conditions on the task they belong to (jobs/setup.py), the handoff
repeats them, and the review renders them. In process, on made-up reviews.
"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "jobs"))
import project_review  # noqa: E402

OFF = {"kind": "verification-off", "by": ["dependency-verification-off"], "what": "the project's own verification of its inputs was turned off (--dependency-verification=off)"}
EDITED = {"kind": "build-edited", "side": "fix", "by": ["drop-r8-settings-classpath"], "what": "the build ran on a tree that differs from the pin: settings.gradle changed before the build"}
REBUILT = {"kind": "reconstructed-input", "side": "both", "by": ["receipt 0123456789ab"],
           "what": "an unreleased input is a reconstruction: jackson-core at 0e332b9a1234 (3.4.0-SNAPSHOT), rebuilt from the input's own repository"}


def review(*conditions, task="landed-tests"):
    return {"setup": {"lock": "verification/setups/made-up/input-lock.json", "jdk": {"id": "tool:jdk-21"}, "tasks": [
        {"task": task, "level": "tests-run", "receipt": "verification/readiness/receipts/abc.json", "job": "20261203-made-up", "jobStatus": "passed",
         **({"conditions": list(conditions)} if conditions else {})}]}}


class SetupConditions(unittest.TestCase):
    def test_a_review_names_each_condition_of_its_setup_once_with_the_sides_it_holds_at_and_the_receipt(self):
        lines = project_review.setup_conditions(review({**OFF, "side": "fix"}, {**OFF, "side": "parent"}, EDITED, REBUILT))
        self.assertEqual(lines[0], "**Setup conditions**")
        body = [line for line in lines if line.startswith("- ")]
        self.assertEqual(len(body), 3)      # the same condition at both sides is one line
        self.assertIn("- `landed-tests` at the fix and the parent: the project's own verification of its inputs was turned off (--dependency-verification=off) "
                      "(dependency-verification-off). [Setup receipt](verification/readiness/receipts/abc.json)", body)
        self.assertTrue(body[1].startswith("- `landed-tests` at the fix: the build ran on a tree that differs from the pin: settings.gradle changed before the build"))
        self.assertTrue(body[2].startswith("- `landed-tests`: an unreleased input is a reconstruction: jackson-core at 0e332b9a1234"))
        self.assertEqual(lines[-1], "")

    def test_a_setup_with_nothing_of_the_kind_adds_nothing_to_its_review(self):
        for quiet in (review(), {"setup": None}, {}):
            self.assertEqual(project_review.setup_conditions(quiet), [])

    def test_the_conditions_are_in_the_rendered_page_of_a_review(self):
        base = {"summary": "A made-up change.", "claims": [], "kind": "landed", "revisions": {"fix": "f" * 40, "parent": "p" * 40}, "attempts": [], "freshBuilds": [],
                "jarComparisons": [], "questions": [], "url": "https://git.example.invalid/made-up/pull/7", "compare": "https://git.example.invalid/made-up/compare/p...f",
                "preservation": {"controls": [], "unexpectedDifferences": [], "contradictedProperties": [], "changedMethodDenominator": None, "inventory": None, "untiedChanges": None},
                "metrics": {"sideConclusions": {}, "timeToFirstUsefulSeconds": None, "maintainerQuestions": 0, "openFormalSides": 0}, "priorWork": None}
        page = project_review.render({**base, **review(EDITED)})
        self.assertIn("**Setup conditions**", page)
        self.assertIn("- `landed-tests` at the fix: the build ran on a tree that differs from the pin: settings.gradle changed before the build", page)
        directory = Path("verification/projects/example/repo/7/p-f/assessments/check")
        model = {"status": "established", "statement": "one entry per link", "domain": "two actors",
                 "limitation": "abstract steps", "registration": "protocol-question.json", "invariants": ["AtMostOnce"],
                 "distinct": 3, "stateChecks": {}, "states": "states.txt", "output": "tlc.txt", "attempts": [],
                 "successorCover": {"enabledTransitions": 8, "semanticStates": 3, "actors": 2, "poolIdentities": 2}}
        page = project_review.render({**base, **review(EDITED), "protocolModel": model}, directory)
        self.assertIn("../" * 7 + "readiness/receipts/abc.json", page)
        self.assertIn("8 enabled steps across 3 protocol states", page)
        self.assertIn("every finite prefix with 2 actors", page)
        self.assertNotIn("**Setup conditions**", project_review.render({**base, **review()}))


if __name__ == "__main__":
    unittest.main()
