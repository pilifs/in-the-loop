"""The independent returns must still hold for freshly extracted records."""
from pathlib import Path
import sys
import unittest

import review

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "loops/java-formal-verification"))
from pool_discovery import extract


class Discovery(unittest.TestCase):
    def test_the_dispute_replays_in_both_domains(self):
        review.rebuild()
        pool, studio, season = review.checked()
        self.assertEqual(sum(r["facts"]["attempts"] for r in season["rows"] if r["kind"] == "rehearsal"), 2048000)
        ballots = season["reviews"][0]["answer"]
        self.assertEqual((len(ballots["matches"]), len(ballots["excluded"])), (37, 11))
        tie = next(r["facts"] for r in season["rows"] if r["id"] == "29/page-2")
        for policy, winner in [("original", "kite"), ("alternate", "hat")]:
            votes = tie[policy]["votes"]
            self.assertEqual(max(tie[policy]["first_seen"], key=votes.get), winner)
            self.assertEqual(sum(n == max(votes.values()) for n in votes.values()), 2)
        author, peer = (r["answer"] for r in pool["reviews"])
        self.assertEqual(author["matches"], ["diagnostic-54", "diagnostic-339", "diagnostic-516", "primary-2"])
        self.assertIn("diagnostic-26", author["excluded"])
        self.assertEqual(peer["matches"], ["primary-2"])
        self.assertEqual(len(peer["unknown"]), 16)
        rows = {r["id"]:r for r in studio["rows"]}
        supplied = studio["reviews"][0]["answer"]["matches"]
        peers = [k for k,r in rows.items() if any(x[0] == "included" and x[2] == "draft supplied"
                                                 for x in r["links"])]
        self.assertEqual(supplied, peers)
        self.assertEqual(sum(rows[k]["facts"]["action"] == "adopt" for k in peers), 30)
        self.assertEqual([rows[k]["facts"]["prop"] for k in ("0/2", "1/0", "1/4")], ["hat", "hat", "fish"])

    def test_a_reused_case_label_cannot_supply_the_request(self):
        h = extract()
        self.assertEqual(h["handoff"]["facts"]["entry"], h["job-2"]["facts"]["entry"])
        self.assertIsNone(h.trace("handoff")["included"])
        self.assertIsNone(h.trace("session")["included"])
        self.assertEqual(h["stop"]["facts"]["action"], "round-abandoned")
        self.assertEqual(h["session"]["facts"]["proof_mode"], "single-parent")
        self.assertEqual(h["job-1"]["facts"]["caller"], h["job-2"]["facts"]["caller"])
        self.assertEqual(h["primary-1"]["facts"]["scenario"], h["primary-2"]["facts"]["scenario"])
        self.assertNotEqual(h["job-1"]["facts"]["controller"], h["job-2"]["facts"]["controller"])
        self.assertNotIn("review-1", [r["id"] for r in h.trace("citation")["path"]])
        self.assertIn("citation", h.trace("review-1")["later"])

    def test_the_offline_page_handles_text_as_data(self):
        payload = "</script><script>throw 1</script>"
        page = review.page([dict(label=payload)])
        self.assertNotIn(payload, page)
        self.assertIn("default-src 'none'", page)
        self.assertNotIn("@DIGEST@", page)


if __name__ == "__main__":
    unittest.main()
