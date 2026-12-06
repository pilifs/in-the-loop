"""Unit controls for a private reference store concurrent with a strong array installation."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parents[2] / "lib/python")]
from targets import frame_transfer as ft


class FrameTransfer(unittest.TestCase):
    def setUp(self):
        self.cell = ft.Cell(ft.Ref("handle"), ft.Ref("array"), 1)
        self.old = ft.Ref("pool", "first")
        self.store = ft.Instruction("Fixture", "save", "()V", "", 9, 10, 0x4c, None)
        self.cas = ft.Instruction("Fixture", "link", "()V", "", 5, 8, 0xb6, (ft.VH, "compareAndSet", ft.OBJECT_CAS))
        self.frames = (ft.Frame(9, (ft.Ref("r"), "old local", "tail"), ("prefix", self.old)),
                       ft.Frame(5, ("peer local",), ("peer prefix", self.cell.handle, self.cell.array, 1, None, ft.Ref("pool"))))
        self.entry = ft.Pair(self.frames, ("first cell", None, "last cell"))

    def edges(self, pair):
        return ft.successors(pair, (self.store, self.cas), self.cell, "second")

    def test_private_store_and_peer_install_preserve_distinct_ownership_in_both_orders(self):
        saved, installed = self.edges(self.entry).values()
        expected = ft.Frame(10, (ft.Ref("r"), self.old, "tail"), ("prefix",))
        self.assertEqual(saved, ft.Pair((expected, self.frames[1]), self.entry.elements))
        peer = ft.Frame(8, ("peer local",), ("peer prefix", 1))
        cells = ("first cell", ft.Ref("pool", "second"), "last cell")
        self.assertEqual(installed, ft.Pair((self.frames[0], peer), cells))
        self.assertEqual(self.edges(saved)[1], ft.Pair((expected, peer), cells))
        self.assertEqual(self.edges(installed)[0], self.edges(saved)[1])
        self.assertFalse(self.edges(self.edges(saved)[1]))

    def test_occupied_cell_and_an_unqualified_coordinate_or_call(self):
        occupied = replace(self.entry, elements=(None, ft.Ref("other", "prior"), None))
        refused = self.edges(occupied)[1]
        self.assertEqual(refused.elements, occupied.elements)
        self.assertEqual(refused.frames[1].stack, ("peer prefix", 0))
        for cell in (replace(self.cell, index=0), replace(self.cell, array=ft.Ref("other")),
                     replace(self.cell, handle=ft.Ref("other"))):
            with self.assertRaisesRegex(ValueError, "coordinates"):
                ft.successors(self.entry, (self.store, self.cas), cell, "second")
        with self.assertRaisesRegex(ValueError, "unsupported"):
            ft.successors(self.entry, (self.store, replace(self.cas, member=(ft.VH, "weakCompareAndSet", ft.OBJECT_CAS))),
                          self.cell, "second")

    def test_missing_enabled_actor_and_wrong_saved_mark_have_separate_diagnostics(self):
        paths = ft.prefixes(self.entry, (self.store, self.cas), self.cell, "second")
        without_peer_first = {p: v for p, v in paths.items() if not p or p[0] == 0}
        with self.assertRaisesRegex(ValueError, "missing enabled actor 1"):
            ft.check_prefixes(without_peer_first, paths)
        saved = paths[1, 0]
        wrong = replace(saved.frames[0], locals=(ft.Ref("r"), ft.Ref("pool", "second"), "tail"))
        with self.assertRaisesRegex(ValueError, r"locals\[1\].installation"):
            ft.check_prefixes({**paths, (1, 0): replace(saved, frames=(wrong, saved.frames[1]))}, paths)


if __name__ == "__main__":
    unittest.main()
