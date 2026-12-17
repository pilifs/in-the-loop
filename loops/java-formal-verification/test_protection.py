"""Names, not totals, define a protection promise."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import protection


class Coverage(unittest.TestCase):
    def test_december_scope_changes_by_identity(self):
        report = protection.report()
        expected = {
            "shared": {"commons-codec/455/strict-hex-1#uniform", "commons-numbers/225#negative"},
            "lost": {"commons-codec/455#uniform", "micronaut-core/14581/processor-path-1#metadata",
                     "reactor-core/4440/backlog-13-v1#early", "spring-data-elasticsearch/3023#D10.5"},
            "added": {"commons-codec/455/strict-hex-1#formal", "commons-numbers/225#formal",
                      "commons-text/768/recording-matcher#recorded-window-predicate",
                      "commons-text/770/packaged-caller-qualification#accent-score-is-zero"},
            "neither": {"maven/12744#drop", "maven/12744#matching", "maven/12744/flatten-1#keep"},
        }
        text = "\n".join(protection.render(report))
        for group, ids in expected.items():
            actual = []
            for question in report[group]:
                self.assertIn(question, text)
                case, key = question.split("#")
                title, pair = case.split("@")
                actual.append(title.split("/", 1)[1].replace("/pull/", "/") +
                              ("/" + pair.split("/")[-1] if "/" in pair else "") + "#" + key)
            self.assertCountEqual(actual, ids)
        for view in protection.VIEWS:
            self.assertFalse(report["complete"][view])
            selected = protection.report(scope=view)
            self.assertTrue(selected["complete"][view])
            self.assertEqual(len(selected["requested"]), 6)

    def test_missing_receipt_withdraws_only_dependent_support(self):
        with patch.object(protection.review_order, "receipt", return_value=None):
            report = protection.report()
        self.assertEqual(len(report["neither"]), 13)
        for answers in report["questions"].values():
            for item in answers.values():
                self.assertEqual(item["state"], "incomplete" if item["jobs"] else "excluded")
                self.assertTrue(item["reason"])

    def test_prefix_is_irrelevant_and_both_revisions_matter(self):
        case = next(iter(protection.cohort()["reviews"]))
        original = protection.identity(case, "x")
        self.assertEqual(protection.identity("loops/java-formal-verification/" + case, "x"), original)
        self.assertNotEqual(protection.identity(case.replace(case.split("/")[5][:40], "0" * 40), "x"), original)


if __name__ == "__main__":
    unittest.main()
