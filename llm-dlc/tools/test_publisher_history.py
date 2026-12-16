"""Compare the real publisher and its caller to the reviewed project decisions."""
import json
import unittest

import finite_review
from loop_review import ROOT, control_focus, publisher_history
from project_review import project_assessment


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

    def test_reviewed_project_decisions(self):
        case = json.loads((ROOT / publisher_history.CASE).read_bytes())
        result = publisher_history.replay(case, finite_review.qualify, project_assessment.live_summary)
        self.assertEqual((result["assessments"], result["finite"]), (117, 943))
        self.assertEqual(result["calls"], 10875 if "focus" in case else 10859)


if __name__ == "__main__":
    unittest.main()
