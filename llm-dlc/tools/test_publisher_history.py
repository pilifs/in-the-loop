"""Compare the real publisher and its caller to the reviewed project decisions."""
import json
import unittest

import finite_review
from loop_review import ROOT, publisher_history
from project_review import project_assessment


class PublisherHistory(unittest.TestCase):
    def test_reviewed_project_decisions(self):
        case = json.loads((ROOT / publisher_history.CASE).read_bytes())
        result = publisher_history.replay(case, finite_review.qualify, project_assessment.live_summary)
        self.assertEqual((result["assessments"], result["finite"], result["calls"]), (117, 943, 10859))


if __name__ == "__main__":
    unittest.main()
