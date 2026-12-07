"""Check the independent private-frame, actor and endpoint equations used in callback publication."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "llm-dlc/tools"), str(ROOT / "examples/tools")]
import project_callback_entry as check
from slot_permission import ACTIONS, State


class CallbackEvidence(unittest.TestCase):
    def test_bridge_entry_preserves_a_mark_without_spending_it_until_typed_entry(self):
        bridge, before = check.observation("B", ("R", 0, 7, ""))
        typed, after = check.observation("B", ("R", 0, 11, "R"))
        self.assertEqual(bridge["frames"][1][-1], ["bridge", 0, ["B@i", "r"], []])
        self.assertEqual(typed["frames"][1][-1], ["typed", 0, ["B@i", "r"], []])
        self.assertEqual(typed["frames"][1][:-1], [["release", 27, ["r", "B@i"], []],
                                                    ["bridge", 8, ["B@i", "r"], []]])
        self.assertEqual((bridge["events"], before.entries), ([], 0))
        self.assertEqual((typed["events"], after.entries), ([["R", "typed", "B", "i", "r"]], 1))
        self.assertEqual(before.right, after.right)

    def test_silent_return_and_typed_entry_each_leave_the_other_actor_enabled(self):
        for cell in (None, "A"):
            limit = 5 if cell is None else 11
            self.assertEqual(dict(check.enabled(cell, ("L", limit, 0, "L"))), {"R": ("L", limit, 1, "L")})
            finished = ("L", limit, 5, "RL")
            self.assertEqual(dict(check.enabled(cell, finished)), {})
            with self.assertRaisesRegex(ValueError, "endpoint order"):
                check.observation(cell, ("L", limit, 5, "L"))

    def test_empty_exchange_has_an_actor_label_even_when_the_model_self_loops(self):
        before_wire, before = check.observation(None, check.ROOT_NODE)
        after_wire, after = check.observation(None, ("R", 0, 1, ""))
        self.assertEqual(before, after)
        self.assertNotEqual(before_wire["frames"], after_wire["frames"])
        missing_peer = {check.identity(check.ROOT_NODE): {"state": before_wire, "next": {"L": "L/1/0/"}}}
        with self.assertRaisesRegex(ValueError, "labelled successor"):
            check.account(None, missing_peer, {})

    def test_occupied_root_needs_the_collected_selected_installation(self):
        with self.assertRaisesRegex(ValueError, "installation predecessor"):
            check.account("B", {}, {(State().number(), ACTIONS.index("select link A")): State(slot=-1, chosen=True)})


if __name__ == "__main__":
    unittest.main()
