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
        self.store = ft.Instruction("Fixture", "save", "()V", "a" * 64, 9, 10, 0x4c, None, "b" * 64)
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
        boolean_actor = {tuple(bool(a) for a in path): state for path, state in paths.items()}
        with self.assertRaisesRegex(ValueError, "integer actor labels"):
            ft.check_prefixes(boolean_actor, paths)
        saved = paths[1, 0]
        wrong = replace(saved.frames[0], locals=(ft.Ref("r"), ft.Ref("pool", "second"), "tail"))
        with self.assertRaisesRegex(ValueError, r"locals\[1\].installation"):
            ft.check_prefixes({**paths, (1, 0): replace(saved, frames=(wrong, saved.frames[1]))}, paths)

    def exchange_entry(self):
        descriptor = ft.EXCHANGE_ARGS + "Ljava/lang/String;"
        exchange = replace(self.store, pc=6, following=9, opcode=0xb6, member=(ft.VH, "getAndSet", descriptor))
        left = replace(self.frames[0], pc=6, stack=("prefix", self.cell.handle, self.cell.array, 1, None))
        pair = ft.Pair((left, self.frames[1]), ("neighbour", self.old, "other neighbour"))
        return pair, ((exchange, self.store), self.cas), ft.ReturnCast("Ljava/lang/String;", frozenset({"pool"}))

    def test_exchange_moves_the_existing_mark_and_an_early_offer_fails_on_the_occupied_cell(self):
        pair, sites, cast = self.exchange_entry()
        paths = ft.prefixes(pair, sites, self.cell, "second", cast=cast)
        self.assertEqual(set(paths), {(), (0,), (1,), (0, 0), (0, 1), (1, 0), (0, 0, 1), (0, 1, 0), (1, 0, 0)})
        self.assertEqual(paths[0,].frames[0].stack, ("prefix", self.old))
        self.assertEqual(paths[0,].elements, ("neighbour", None, "other neighbour"))
        self.assertEqual(paths[1,].elements, pair.elements)
        self.assertEqual(paths[1,].frames[1].stack, ("peer prefix", 0))
        self.assertIsNone(paths[1, 0, 0].elements[1])
        self.assertEqual(paths[0, 1, 0].elements[1], ft.Ref("pool", "second"))
        self.assertEqual(paths[0, 1, 0].frames[0], ft.Frame(10, (ft.Ref("r"), self.old, "tail"), ("prefix",)))
        self.assertEqual(paths[0, 1, 0], paths[0, 0, 1])

    def test_empty_cell_can_return_the_peers_installation_and_the_cast_is_a_conditional_boundary(self):
        pair, sites, cast = self.exchange_entry()
        empty = replace(pair, elements=("neighbour", None, "other neighbour"))
        paths = ft.prefixes(empty, sites, self.cell, "second", cast=cast)
        self.assertIsNone(paths[0, 1, 0].frames[0].locals[1])
        self.assertEqual(paths[1, 0, 0].frames[0].locals[1], ft.Ref("pool", "second"))
        with self.assertRaisesRegex(ValueError, "bound return cast"):
            ft.prefixes(empty, sites, self.cell, "second")
        with self.assertRaisesRegex(ValueError, "throw after the exchange writes"):
            ft.prefixes(empty, sites, self.cell, "second", cast=replace(cast, compatible=frozenset()))
        exchange = replace(sites[0][0], member=(ft.VH, "getAndSet", ft.EXCHANGE_ARGS + "Ljava/lang/Object;"))
        self.assertEqual(ft.prefixes(empty, ((exchange, self.store), self.cas), self.cell, "second"), paths)

    def test_interval_refuses_spliced_code_missing_entries_and_nonfresh_installations(self):
        pair, sites, cast = self.exchange_entry()
        for bad in (replace(self.store, pc=8), replace(self.store, code_sha256="another"),
                    replace(self.store, class_sha256="foreign class"), replace(self.store, method="foreign")):
            with self.subTest(site=bad), self.assertRaisesRegex(ValueError, "consecutive instructions"):
                ft.prefixes(pair, ((sites[0][0], bad), self.cas), self.cell, "second", cast=cast)
        late = replace(pair, frames=(self.frames[0], self.frames[1]))
        with self.assertRaisesRegex(ValueError, "registered first instruction"):
            ft.prefixes(late, sites, self.cell, "second", cast=cast)
        with self.assertRaisesRegex(ValueError, "already in use"):
            ft.prefixes(pair, sites, self.cell, "first", cast=cast)
        unknown = replace(pair, elements=(None, ft.Ref("pool"), None))
        with self.assertRaisesRegex(ValueError, "registered installation"):
            ft.prefixes(unknown, sites, self.cell, "second", cast=cast)
        with self.assertRaisesRegex(ValueError, "compatible identities"):
            ft.ReturnCast("Ljava/lang/String;", "pool")


if __name__ == "__main__":
    unittest.main()
