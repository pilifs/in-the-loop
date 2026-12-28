"""No area uses one that comes after it (borders.py)."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import borders  # noqa: E402
from cost_tier import cost  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Borders(unittest.TestCase):
    def test_every_module_has_one_area_and_every_listed_one_is_there(self):
        known, listed = borders.modules(), [name for names in borders.AREAS.values() for name in names.split()]
        self.assertEqual([name for name, (area, _) in known.items() if area is None], [], "give a new module its area in factory/base/area_map.py")
        self.assertEqual([name for name in listed if name not in known], [])
        self.assertEqual(len(listed), len(set(listed)))

    def test_no_new_link_breaks_the_order_and_a_cut_one_leaves_the_list(self):
        wrong, order = borders.wrong(), " < ".join(borders.AREAS)
        self.assertEqual(sorted(wrong - borders.KNOWN), [], f"an area uses one that comes after it. The order: {order}. Pass what you need in, or "
                         "move a small helper to factory/base")
        self.assertEqual(sorted(borders.KNOWN - wrong), [], "these links are gone: take them out of KNOWN in factory/borders.py")
        # The viewer package and the CLI file have the same name. Check both.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tools = root / borders.FLAT
            (tools / "viewer_export").mkdir(parents=True)
            (tools / "viewer_export/__init__.py").write_text("import loop_events\n")
            (tools / "viewer_export.py").write_text("import run_events\n")
            (tools / "loop_events.py").touch()
            (tools / "run_events.py").write_text("import brand_new\n")
            (tools / "brand_new.py").write_text("import loop_events\n")    # has no area yet, which the first test says
            self.assertEqual(borders.wrong(root), {("viewer_export", "loop_events"), ("viewer_export", "run_events")})

    def test_a_file_that_moved_leaves_only_its_old_name_behind(self):
        there, moved = borders.modules(), borders.moved()
        self.assertEqual(moved["sync_commands.writer"], "factory.older.sync_commands.writer")
        for name, new in moved.items():
            text = (borders.ROOT / borders.FLAT / f"{name.replace('.', '/')}.py").read_text()
            self.assertIn(new, there, name)
            self.assertIn(new, borders.used(text), name)
            self.assertLess(text.count("\n"), 14, f"{name}: the code belongs into {new}")

    @cost("tool")
    def test_every_module_can_be_imported_from_the_checkout_alone(self):
        names = [name for name, (_, path) in borders.modules().items() if name.startswith("factory.") and name != "factory.__main__"]
        code = "import importlib, sys\nfor name in sys.argv[1:]: importlib.import_module(name)\n" \
               "print(importlib.import_module('factory.clients.agent_client').agy_transcript is not None)"
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        said = subprocess.run([sys.executable, "-c", code, *names], cwd=borders.ROOT, env=env, capture_output=True, text=True)
        self.assertEqual((said.stdout, said.stderr), ("True\n", ""))

    def test_every_form_of_an_import_is_seen(self):
        text = ("import a, b.c as d\nfrom e import (f,\n    g as h)\n    import later  # inside a function\nfrom . import near\nfrom .near import x\n"
                "from ..up import y\ntext = 'import no'\n")
        self.assertEqual(borders.used(text, "p.q"), {"a", "b.c", "e", "e.f", "e.g", "later", "p.q", "p.q.near", "p.q.near.x", "p.up", "p.up.y"})
        # Initializers can introduce dependencies too. Count a named submodule once.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for area in ("base", "briefs", "commands"):
                (root / "factory" / area).mkdir(parents=True)
            (root / "factory/base/__init__.py").write_text("from ..briefs import sample\n")
            (root / "factory/base/reader.py").write_text("from factory import briefs\n")
            (root / "factory/briefs/__init__.py").write_text("import factory.commands\n")
            (root / "factory/briefs/sample.py").touch()
            (root / "factory/commands/__init__.py").touch()
            self.assertEqual(borders.wrong(root), {("factory.base", "factory.briefs.sample"),
                                                  ("factory.base.reader", "factory.briefs"),
                                                  ("factory.briefs", "factory.commands")})


if __name__ == "__main__":
    unittest.main()
