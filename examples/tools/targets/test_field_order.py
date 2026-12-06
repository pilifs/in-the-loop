"""Small falsifiers for the field-order evidence reader."""
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parents[2] / "lib/python")]
from targets import field_order as fields


class FieldEvidence(unittest.TestCase):
    def test_the_payload_needs_the_same_volatile_flag_and_the_guarded_read(self):
        write = fields.Actor("publish", (fields.Access(2, "data", False, 7), fields.Access(7, "ready", True, 1)))
        guard = fields.Access(1, "ready", True, None, -1)
        read = fields.Actor("read", (guard, fields.Access(10, "data", False, None)))
        trace, _, result = fields.execution((write, read), (0, 0, 1, 1))
        before, races = fields.happens_before(trace)
        self.assertEqual(result, [None, 7])
        self.assertIn(0, before[3])
        self.assertEqual(races, [])
        stale = [*trace[:3], {**trace[3], "readFrom": "initial", "value": 0}]
        self.assertFalse(fields.permitted_reads(stale, before))
        # A similarly named field never supplies the cross-actor edge.
        different = [*trace[:2], {**trace[2], "field": "otherReady"}, trace[3]]
        hb, races = fields.happens_before(different)
        self.assertNotIn(0, hb[3])
        self.assertIn([0, 3], races)
        early, _, answer = fields.execution((write, read), (1, 1, 0, 0))
        self.assertEqual(answer, [None, -1])
        self.assertEqual([e["field"] for e in early if e["actor"] == 1], ["ready"])

    def test_later_and_intervening_stores_cannot_supply_a_happens_before_read(self):
        actor = fields.Actor("set", (fields.Access(2, "x", False, 1), fields.Access(6, "x", False, 2)))
        peer = fields.Actor("right", (fields.Access(1, "other", False, 3), fields.Access(7, "x", False, None)))
        trace, _, _ = fields.execution((actor, peer), (0, 0, 1, 1))
        # Supply an explicit ordering to isolate the allowed-to-see test from schedule enumeration.
        earlier = [*trace[:3], {**trace[3], "readFrom": [0, 2], "value": 1}]
        self.assertFalse(fields.permitted_reads(earlier, [[], [0], [], [0, 1, 2]]))
        self.assertTrue(fields.permitted_reads(earlier, [[], [0], [], [2]]))
        self.assertFalse(fields.permitted_reads(earlier, [[3], [0, 3], [], [2]]))
        other = [*trace[:3], {**trace[3], "readFrom": [1, 1], "value": 3}]
        self.assertFalse(fields.permitted_reads(other, [[], [0], [], [2]]))


if __name__ == "__main__":
    unittest.main()
