"""No area uses one that comes after it (borders.py)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import borders  # noqa: E402


class Borders(unittest.TestCase):
    def test_every_module_has_one_area_and_every_listed_one_is_there(self):
        known, listed = borders.modules(), [name for names in borders.AREAS.values() for name in names.split()]
        self.assertEqual([name for name, (area, _) in known.items() if area is None], [], "give a new module its area in factory/borders.py")
        self.assertEqual([name for name in listed if name not in known], [])
        self.assertEqual(len(listed), len(set(listed)))

    def test_no_new_link_breaks_the_order_and_a_cut_one_leaves_the_list(self):
        wrong, order = borders.wrong(), " < ".join(borders.AREAS)
        self.assertEqual(sorted(wrong - borders.KNOWN), [], f"an area uses one that comes after it. The order: {order}. Pass what you need in, or "
                         "move a small helper to factory/base")
        self.assertEqual(sorted(borders.KNOWN - wrong), [], "these links are gone: take them out of KNOWN in factory/borders.py")

    def test_every_form_of_an_import_is_seen(self):
        text = ("import a, b.c as d\nfrom e import (f,\n    g as h)\n    import later  # inside a function\nfrom . import near\nfrom .near import x\n"
                "from ..up import y\ntext = 'import no'\n")
        self.assertEqual(borders.used(text, "p.q"), {"a", "b.c", "e", "e.f", "e.g", "later", "p.q", "p.q.near", "p.q.near.x", "p.up", "p.up.y"})


if __name__ == "__main__":
    unittest.main()
