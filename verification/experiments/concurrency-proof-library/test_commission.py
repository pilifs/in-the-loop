import unittest
from unittest import mock

import commission


class Rounds(unittest.TestCase):
    """The retained rounds stay readable without the tool that made them: it was removed on 2026-12-22, and every reader broke."""
    SEAL = "4c72542080ba9d42c719001c4cac47bf5d72e964a349cec02c6b162d50361512"

    def test_a_sealed_round_is_checked_against_its_plan_and_its_seal(self):
        self.assertEqual(commission.sealed_round("2", self.SEAL)["sealSha256"], self.SEAL)
        report = commission.read(commission.ROOT / f"llm-dlc/loops/rounds/in-the-loop-concurrency-proof-library/2/results/{self.SEAL}.json")
        plan = commission.read(commission.ROOT / "llm-dlc/loops/rounds/in-the-loop-concurrency-proof-library/2/declaration.json")
        report["members"][0]["outcome"]["state"] = "made up"
        with mock.patch.object(commission, "read", side_effect=[report, plan]), self.assertRaisesRegex(ValueError, "differs"):
            commission.sealed_round("2", self.SEAL)


if __name__ == "__main__":
    unittest.main()
