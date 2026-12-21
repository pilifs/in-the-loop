"""Exercise the checkout-only lineage of the frozen Java inventory."""
import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import writer_evidence as reader

CASE = ("apache/commons-codec/pull/455@7ab7a26bde60a0de8ab8b67a51844247ad321fed"
        "..1b087286f8b755a8c9776670d424f693b2e21e4e#uniform")
SETUP = "20261203-093000-verification-intake-commons-codec-455-la-71fbd946"


class History(unittest.TestCase):
    def test_all_historical_jobs_bind_without_claiming_a_turn(self):
        result = reader.report()
        self.assertEqual(len(result["questions"]), 13)
        self.assertEqual(len(result["jobs"]), 17)
        self.assertEqual(result["policies"], {
            "budget": "ef5b91f6bd684823862e32840278bb3686e5d8499592c0e2f03595afe3af39f9",
            "attempt": "9516c2cfb74225837ab7f57a444551c7a45e96cfd564fcdce91e866a3d9e3c59"})
        for key, job in result["jobs"].items():
            self.assertFalse(job["turn_claim_present"])
            self.assertEqual(job["submitting_turn"], "unknown")
            self.assertEqual(job["gap"], "no observed submission attempt in this inventory")
            self.assertEqual(reader.layout.job_id_of(job["spec"]), key)
            self.assertIn("history_index", job)
        self.assertTrue(any(not row["current"] for row in result["jobs"].values()))

    def test_losing_setup_changes_budget_support_but_keeps_the_original_assessment(self):
        intact = reader.report(CASE)
        self.assertEqual(list(intact["questions"]), [CASE])
        job = intact["jobs"][SETUP]
        self.assertEqual((job["batch"], job["row"]), ("verification-intake-fast-follow-10", "commons-codec-455-landed-tests"))
        reduced = reader.report(CASE, [SETUP])
        self.assertEqual(set(reduced["jobs"]), intact["jobs"].keys() - {SETUP})
        before, after = (r["questions"][CASE] for r in (intact, reduced))
        self.assertEqual((before["budget"]["state"], after["budget"]["state"]), ("covered", "incomplete"))
        self.assertEqual(after["historical_verdict"], "refuted")
        self.assertEqual(before["attempt"], after["attempt"])
        self.assertEqual(before["review_sha256"], after["review_sha256"])
        with self.assertRaisesRegex(ValueError, "unknown case"):
            reader.report("uniform")

    def test_missing_records_end_the_link_and_contradictions_fail(self):
        evidence = reader.project_receipts.project()[SETUP]
        with patch.object(reader.layout, "find_job", return_value=None):
            link = reader.lineage(reader.ROOT, evidence)
            self.assertEqual(link["gap"], "missing job file")
            self.assertNotIn("batch", link)
        with patch.object(reader.batch, "read_map", return_value=None):
            link = reader.lineage(reader.ROOT, evidence)
            self.assertEqual(link["gap"], "no readable batch map")
            self.assertNotIn("history_index", link)
        doc = reader.batch.read_map(reader.ROOT, link["batch"])
        items = doc["rows"][link["row"]]["history"]
        with patch.object(reader.batch, "read_map", return_value=doc):
            items.append(copy.deepcopy(items[0]))
            with self.assertRaisesRegex(ValueError, "ambiguous"):
                reader.lineage(reader.ROOT, evidence)
            items.pop()
            items[0]["work"] = "wrong"
            with self.assertRaisesRegex(ValueError, "contradictory"):
                reader.lineage(reader.ROOT, evidence)
            items.clear()
            self.assertEqual(reader.lineage(reader.ROOT, evidence)["gap"], "missing batch history entry")


if __name__ == "__main__":
    unittest.main()
