"""Check the two independent public frames, path multiplicities and falsifiers used by the collector."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "llm-dlc/tools"), str(ROOT / "examples/tools")]
import project_exchange_entry as check


class PublicReleaseFrames(unittest.TestCase):
    def test_first_exchange_can_precede_every_load_of_its_peer(self):
        state = check.expected_state("B", (0, 6), ("R", 0, 1, ""))
        self.assertEqual(state["slot"], None)
        self.assertEqual(state["events"], [])
        self.assertEqual(state["frames"], [[["release", 0, ["r", check.TOP], []]],
                                           [["release", 15, ["r", check.TOP], ["B@i"]]]])
        empty = check.expected_state(None, (6, 3), ("L", 2, 0, ""))
        self.assertEqual(empty["frames"][0][0][2], ["r", None])
        self.assertEqual(empty["frames"][1][0][2], ["r", check.TOP])
        with self.assertRaisesRegex(ValueError, "before it had its operands"):
            check.expected_state("A", (0, 1), ("R", 0, 1, ""))

    def test_completed_orders_keep_first_exchanger_and_last_endpoint(self):
        prefixes, ends = check.arithmetic(True)
        self.assertEqual((prefixes, sum(ends.values())), (144570243, 36933624))
        self.assertEqual(ends, {"L/LR": 7684248, "L/RL": 10782564, "R/RL": 7684248, "R/LR": 10782564})
        prefixes, ends = check.arithmetic(False)
        self.assertEqual((prefixes, sum(ends.values())), (2704155, 705432))
        self.assertEqual(ends["L/LR"]+ends["R/LR"], 352716)

    def test_same_count_different_enabled_label_is_refused(self):
        root = ((0, 0), check.suffix.ROOT_NODE)
        only = {check.node_key(*root): {"state": check.expected_state(None, *root),
                   "next": {"L": "0,1|-/0/0/", "R": "1,0|-/0/0/"}}}
        with self.assertRaisesRegex(ValueError, "enabled peer step"):
            check.account(None, only)

    def test_index_keeps_the_occupied_and_empty_result_and_control_together(self):
        counts = {name: {"completePaths": n, "prefixes": n+2, "labelledPrefixEdges": n+1}
                  for name,n in (("A",7),("B",7),("empty",3))}
        receipt = "runs/test/release-from-entry.json"
        result = {"profile":check.PROFILE,"byClaim":{},"scope":"public entries","receipt":receipt,
                  "coverage":{"cases":counts}}
        for ident, kind, control in (("q15","occupied","q4"),("q16","empty","q3")):
            part = check.claim_coverage(counts, kind, receipt, control)
            result["byClaim"][ident] = part
            row = {"id":ident,"conditionalScope":"public entries, "+kind+" slot","control":control,"conditionalCoverage":part}
            self.assertEqual(check.coverage_for_question(result,row),part)
            self.assertIsNone(check.coverage_for_question(result,{**row,"control":"other"}))
            self.assertIsNone(check.coverage_for_question(result,{**row,"conditionalScope":"public entries, other slot"}))
            changed = {**part, "prefixes":0}
            self.assertIsNone(check.coverage_for_question({**result,"byClaim":{ident:changed}},
                                                         {**row,"conditionalCoverage":changed}))

    def test_callback_parks_and_keeps_the_unstarted_peer_frame(self):
        state = check.expected_state("A", (6, 0), ("L", 11, 0, "L"))
        self.assertEqual(state["events"], [["L","typed","A","i","r"]])
        self.assertEqual(state["frames"][0][-1], ["typed", 0, ["A@i","r"], []])
        self.assertEqual(state["frames"][1], [["release", 0, ["r",check.TOP], []]])


if __name__ == "__main__":
    unittest.main()
