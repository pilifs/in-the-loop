"""Historical comparison never infers a missing width or interprets emission as a proof."""
import copy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from targets import array_induction_native as adapter


class Comparison(unittest.TestCase):
    def test_every_original_record_with_and_without_explicit_widths(self):
        root = Path(__file__).resolve().parents[2]
        seen = set()
        for example in ("336", "337", "346"):
            for file in root.glob(example + "-*/records/array-induction/*/*/result.json"):
                original = json.loads(file.read_bytes())
                full = "indexBits" in original and "heapCellBits" in original
                seen.add(full)
                self.assertEqual(adapter.equivalent(original, original), full)
                generated = copy.deepcopy(original)
                generated["status"] = "generated"
                for obligation in generated["obligations"]:
                    del obligation["obtained"]
                self.assertFalse(adapter.equivalent(generated, original))
                self.assertEqual(adapter.equivalent(generated, original, formula_only=True), full)
                generated["indexBits"] = 64
                self.assertFalse(adapter.equivalent(generated, original, formula_only=True))
        self.assertEqual(seen, {True,False})


if __name__ == "__main__":
    unittest.main()
