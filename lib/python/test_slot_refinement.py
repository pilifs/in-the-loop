"""Exercise the cycle, event and initial-state checks used by the compiled mailbox proof."""
import unittest

from slot_permission import State, successors
from slot_refinement import Edge, check


class SlotRefinement(unittest.TestCase):
    def setUp(self):
        self.idle = State()
        self.model = {(self.idle.number(), action): target for action, target in successors(self.idle).items()}
        self.rows = {"idle": {(1, "begin"): Edge("ready", ())},
                     "ready": {(1, "exchange"): Edge("idle", (12,))}}

    def verify(self, rows, *, oracle=None, project=None):
        return check(rows, "idle", successors=self.rows.__getitem__ if oracle is None else oracle,
                     project=(lambda state: self.idle) if project is None else project, model=self.model)

    def test_closed_walk_keeps_the_empty_exchange_observable(self):
        coverage = self.verify(self.rows)
        self.assertEqual((coverage["concreteStates"], coverage["terminalStates"], coverage["privateEdges"]), (2, 0, 1))
        self.assertEqual(coverage["modelStepsByAction"], {"exchange": 1})
        for wrong in (Edge("idle", ()), Edge("idle", (4,)), Edge("ready", (12,))):
            with self.subTest(wrong=wrong), self.assertRaisesRegex(ValueError, "successor or action"):
                self.verify({**self.rows, "ready": {(1, "exchange"): wrong}})

    def test_labels_and_projections_need_a_real_model_step(self):
        actor = {"idle": {(1, "begin"): Edge("idle", (4,))}}
        with self.assertRaisesRegex(ValueError, "another actor"):
            self.verify(actor, oracle=actor.__getitem__)
        impossible = {"idle": {(0, "enter"): Edge("idle", (5,))}}
        with self.assertRaisesRegex(ValueError, "missing or unsafe"):
            self.verify(impossible, oracle=impossible.__getitem__)
        with self.assertRaisesRegex(ValueError, "projection differs"):
            self.verify(self.rows, project=lambda s: self.idle if s == "idle" else State(slot=1))
        self.model[self.idle.number(), 12] = State(slot=1)
        with self.assertRaisesRegex(ValueError, "missing or unsafe"):
            self.verify(self.rows)

    def test_omitted_enabled_move_and_unreachable_rows_are_refused(self):
        with self.assertRaisesRegex(ValueError, "missing"):
            self.verify({**self.rows, "ready": {}})
        with self.assertRaisesRegex(ValueError, "unreachable"):
            self.verify({**self.rows, "extra": {}})
        with self.assertRaisesRegex(ValueError, "initial"):
            self.verify(self.rows, project=lambda s: State(slot=1))


if __name__ == "__main__":
    unittest.main()
