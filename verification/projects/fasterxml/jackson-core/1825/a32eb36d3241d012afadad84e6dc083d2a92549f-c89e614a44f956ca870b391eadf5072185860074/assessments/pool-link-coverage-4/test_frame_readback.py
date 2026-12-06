"""Regression controls for the published conditional certificate, with no JVM or checker invocation."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

CASE = Path(__file__).resolve().parent
ROOT = next(p for p in CASE.parents if (p / "llm-dlc/tools").is_dir())
sys.path[:0] = [str(ROOT / "llm-dlc/tools"), str(ROOT / "lib/python")]
import case_helpers

reader = case_helpers.load(CASE / "frame_readback.py")


class DetachedInstallationReceipt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        readback = json.loads((CASE / "frame-readback.json").read_bytes())
        cls.packet = json.loads((CASE / readback["receipt"]).read_bytes())
        cls.dump = (ROOT / cls.packet["modelStates"]["path"]).read_text()
        cls.cover = json.loads((ROOT / cls.packet["model"]["path"]).read_bytes())["exploration"]["successorCover"]
        cls.question = json.loads((CASE / "frame-question.json").read_bytes())
        cls.counts = readback["coverage"]

    def check(self, packet):
        return reader.check_marked_cases(packet, self.dump, self.question, self.cover)

    def test_original_receipt_reproduces_the_marked_coverage(self):
        self.assertEqual(self.check(self.packet), self.counts)

    def test_same_java_reference_cannot_hide_a_foreign_installation_or_a_missing_falsifier(self):
        wrong = deepcopy(self.packet)
        wrong["cases"][0]["frames"][-1]["pending"]["installation"] = "fresh"
        with self.assertRaisesRegex(ValueError, "wrong ownership"):
            self.check(wrong)
        missing = deepcopy(self.packet)
        missing["cases"][0]["rejectedControls"].pop("same-pool-mark")
        with self.assertRaisesRegex(ValueError, "fault control"):
            self.check(missing)

    def test_identical_endpoint_cannot_hide_a_missing_prefix_or_a_wrong_abstract_action(self):
        missing = deepcopy(self.packet)
        missing["cases"][0]["frames"].pop(2)
        with self.assertRaisesRegex(ValueError, "actor-labelled prefix"):
            self.check(missing)
        wrong = deepcopy(self.packet)
        wrong["cases"][0]["permissionChecks"][0]["prefixes"][-1]["label"] = 1000
        with self.assertRaisesRegex(ValueError, "abstract edge label"):
            self.check(wrong)


if __name__ == "__main__":
    unittest.main()
