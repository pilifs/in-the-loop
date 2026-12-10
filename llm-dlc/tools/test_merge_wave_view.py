import json
from pathlib import Path
import unittest
from unittest.mock import patch

import merge_wave_view as view


class WaveView(unittest.TestCase):
    def test_refused_membership_recovers_only_its_own_published_assessment(self):
        case = Path("example")
        pins = {"parent": "a" * 40, "fix": "b" * 40}
        m = {"slot": "readme", "operation": "delegate", "url": "https://github.com/example/sample/pull/1",
             "assessment": "source", "revisions": pins}
        origin = {"slot": "readme", "wave": ["sample", "1"]}
        report = {"state": "reported", "revisions": pins, "assessment": "source", "url": m["url"]}
        files = {"comparison.json": {"mergeIntake": origin}, "review.json": report}
        def read(root, revision, path):
            return json.dumps(files[path.name]).encode()
        self.enterContext(patch.object(view, "blob", side_effect=read))
        self.enterContext(patch.object(view, "git", return_value=b"abc 2026-12-10T15:00:00Z"))
        outcome = {"state": "refused"}
        got = view.publication(Path("."), "cut", m, outcome, case, origin)
        self.assertEqual(got["basis"], "same wave's landed review")
        self.assertEqual(outcome["state"], "refused")
        self.assertIsNone(view.publication(Path("."), "cut", m, outcome, case, {"slot": "other"}))
        changed = {**outcome, "evidence": {"review": "example/review.json", "commit": "cut", "reviewSha256": "wrong"}}
        with self.assertRaisesRegex(ValueError, "does not match"):
            view.publication(Path("."), "cut", m, changed, case, origin)
        report["assessment"] = "other"
        with self.assertRaisesRegex(ValueError, "does not match"):
            view.publication(Path("."), "cut", m, outcome, case, origin)

    def test_population_yield_keeps_imported_strict_grades_withheld_and_counts_a_reassessment_once(self):
        imported = {"state": "imported", "claims": [{"sides": {"parent": "open", "fix": "formal proof"}}]}
        checked = {"publication": {"claims": [{"id": "q", "sides": dict.fromkeys(("parent", "fix"), "finite original JVM")}]}}
        repo = {"eligibleCandidates": 2, "rows": [
            {"identity": "first", "imports": [imported]}, {"identity": "second", "imports": [], "waveHistory": [checked, checked]}]}
        counts = view.yield_counts(repo, include_imports=True)
        self.assertEqual(counts["allMerges"], 2)
        self.assertEqual(counts["pairedFormalPRs"], 0)
        self.assertEqual(counts["claims"]["finiteOnly"], 1)
        self.assertEqual(counts["sides"]["fix"]["withheld pending recheck"], 1)
        self.assertEqual(view.yield_counts(repo, include_imports=False)["claims"]["open"], 0)

    def test_cost_counts_shared_executions_once_and_keeps_unknown_turns_separate(self):
        one = {"run": "first", "actualUsd": 1.25, "turns": 2, "unknownTurns": 1}
        other = {"run": "second", "reservedUsd": 7, "unpriced": True}
        got = view.cost([one, one, other])
        self.assertEqual((got["executions"], got["actualUsd"], got["reservedUsd"]), (2, 1.25, 7))
        self.assertEqual((got["turns"], got["unknownTurns"], got["unpricedExecutions"]), (2, 1, 1))
