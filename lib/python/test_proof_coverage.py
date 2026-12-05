import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import proof_coverage


class Frontier(unittest.TestCase):
    # At the initial state both peers can act. At 'held' only the second
    # peer can proceed. Normal and exceptional completion are distinguishable.
    graph = {"root": {"first": "held", "second": "throw"}, "held": {"second": "done"},
             "done": {}, "throw": {}}
    cert = {"actors": ["first", "second"], "nodes": [[1, 2], [-1, 3], [-1, -1], [-1, -1]],
            "terminals": {"2": "exceptional", "3": "normal"}}

    def verify(self, cert):
        return proof_coverage.verify_frontier(cert, "root", ("first", "second"), self.graph.__getitem__,
                                              {"throw": "exceptional", "done": "normal"}.__getitem__)

    def test_all_enabled_actions_and_terminal_classes_are_reconstructed(self):
        counts, _ = self.verify(self.cert)
        self.assertEqual(counts, {"states": 4, "enabledTransitions": 3, "terminalClasses": {"normal": 1, "exceptional": 1}})
        for change, message in [
            (lambda c: c["nodes"][0].__setitem__(1, -1), "missing enabled successor.*second"),
            (lambda c: c["nodes"][0].__setitem__(1, 1), "distinct states merged"),
            (lambda c: c["nodes"][1].__setitem__(0, 3), "disabled successor"),
            (lambda c: c["terminals"].__setitem__("1", "blocked"), "runnable state"),
            (lambda c: c["terminals"].__setitem__("2", "normal"), "wrong terminal class"),
            (lambda c: c["nodes"].append([-1, -1]), "unreachable"),
            (lambda c: c["actors"].pop(), "different actors"),
        ]:
            with self.subTest(message=message):
                changed = copy.deepcopy(self.cert)
                change(changed)
                with self.assertRaisesRegex(ValueError, message):
                    self.verify(changed)

    def test_partial_or_duplicated_partition_keeps_its_original_denominator(self):
        expected = [(0, 1), (1, 2), (2, 4)]
        with self.assertRaisesRegex(ValueError, "duplicate.*first missing.*1, 2"):
            proof_coverage.index_cover(expected, [expected[0], expected[0], expected[2]], tuple)
        with self.assertRaisesRegex(ValueError, "first missing"):
            proof_coverage.index_cover(expected, expected[1:], tuple)
        self.assertEqual(set(proof_coverage.index_cover(expected, expected[1:], tuple, partial=True)), set(expected[1:]))
        with self.assertRaisesRegex(ValueError, "unregistered"):
            proof_coverage.index_cover(expected, [(0, 2)], tuple, partial=True)


if __name__ == "__main__":
    unittest.main()
