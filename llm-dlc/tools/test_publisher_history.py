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
