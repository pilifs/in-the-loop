"""Control draws are independent of the editorial rule under test."""
import io
import unittest

from dialogue import Ledger, Policy, editorial, key, network, production, run, season


class StudioDialogue(unittest.TestCase):
    def test_every_tier_has_a_way_to_receive_feedback(self):
        for size in production.SIZES:
            team = production.roster("mixed", "swarm", size)
            routes = network(team)
            self.assertTrue(all(routes))
            self.assertTrue(all(i in routes[j] and i != j for i, row in enumerate(routes) for j in row))

    def test_replay_and_seed_identify_one_history(self):
        a, preview = run(10, 24, 17)
        b, _ = run(10, 24, 170)
        self.assertNotEqual(a["revision"], b["revision"])
        self.assertEqual((a["adoptions"], a["gaps"]), (30, 6))
        self.assertEqual(a["changed"], [2, 3, 5, 6, 8, 9, 10, 11, 12])
        self.assertEqual(len(Ledger.read(io.BytesIO(preview.export()), expected=a["preview"])), 21)

    def test_retries_preserve_questions_and_missing_replies_never_vote(self):
        h = Ledger()
        for _ in season(h, production.roster("mixed", "swarm", 10), 24, 17):
            pass
        asks = retries = 0
        for row in h.rows(1):
            r = row["facts"]
            if r["action"] == "ask":
                asks += 1
            for kind, parent, _ in row["links"]:
                if kind == "retry":
                    retries += 1
                    old = h[parent]["facts"]
                    self.assertIn(old["action"], ("ask", "timeout"))
                    self.assertEqual((old["partner"],old["page"]), (r["partner"],r["page"]))
                if kind == "included" and parent != "studio":
                    self.assertIn("prop", h[parent]["facts"])
        self.assertGreater(retries, 0)
        self.assertEqual(editorial(h, Policy(0, 0, False), 24)["counts"],
                         {"excluded": asks, "missing": 6, "selected": 234 - asks})
        self.assertEqual(h[key(0, 0)]["facts"]["turn"], 0)
        with self.assertRaises(ValueError):
            editorial(h, Policy(3, 0, False), 25)


if __name__ == "__main__":
    unittest.main()
