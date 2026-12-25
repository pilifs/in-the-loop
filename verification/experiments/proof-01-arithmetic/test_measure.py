"""Check the registered Jackson postconditions against the same JVM answer."""
import json
import unittest
from unittest.mock import patch

import measure


class JacksonReplay(unittest.TestCase):
    def test_a_witness_has_to_refute_the_claim_that_was_asked(self):
        case = json.loads((measure.HERE / "registration.json").read_text())["cases"]["A2"]
        checks = {check["id"]: check for check in case["checks"]}
        for name, number, returned, expected in [
            ("A2.2", -1, 67108863, "refuted"),
            ("A2.2-value", -1, 67108863, "undecided"),
            ("A2.2-value", -1, 0, "refuted"),
            ("A2.2", -2147483648, -2147483, "undecided"),
            ("A2.1", -1, 67108863, "undecided"),
            ("A2.1", 1000, 0, "refuted"),
        ]:
            row = {"verdict": "violation", "counterexample": {"inputs": [{"value": number}]}}
            with self.subTest(name=name, number=number, returned=returned), patch.object(measure, "replay", return_value=f"return {returned}"):
                result = measure.judge(checks[name], "fix", 1, row, {"fix": {}}, {})
                self.assertEqual(result["outcome"], expected)


if __name__ == "__main__":
    unittest.main()
