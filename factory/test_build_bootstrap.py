"""The first build package must work through the old startup paths and in small test copies."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import ROOT, copies  # noqa: E402
from factory.base import area_map, deprecation, layout, own_code  # noqa: E402
from factory.services import rehearse_move, watcher_gate_paths, writer_service  # noqa: E402
from cost_tier import cost  # noqa: E402


class Needed(unittest.TestCase):
    """What loads with a few tools in a small checkout."""

    # guards: esc-07436b597316482289c1fb65fe541b34
    def test_a_small_copy_gets_the_code_behind_each_old_name_and_nothing_that_only_a_function_imports(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for name, text in {
                "tools/run.py": "import json\nimport beside\nfrom pack import one, two\nif json:\n    try:\n        import plain\n    except ImportError:\n        pass\ndef main():\n    import later\n",
                "tools/beside.py": "from new.checks import beside\n", "new/__init__.py": "", "new/checks/__init__.py": "", "new/checks/beside.py": "class Kept:\n    from . import helper\n",
                "new/checks/helper.py": "match 1:\n    case 1:\n        from . import chosen\n", "new/checks/chosen.py": "", "new/checks/other.py": "", "pack/__init__.py": "", "pack/one.py": "from ..new import checks\n", "pack/two/__init__.py": "",
                "jobs/plain.py": "", "tools/later.py": "", "elsewhere.py": ""}.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text)
        said = copies.needed(root, ["tools/run.py"], ("jobs",))
        self.assertEqual(said, ["jobs/plain.py", "new/__init__.py", "new/checks/__init__.py", "new/checks/beside.py", "new/checks/chosen.py", "new/checks/helper.py", "pack/__init__.py",
                                "pack/one.py", "pack/two/__init__.py", "tools/beside.py", "tools/run.py"])
        self.assertIn("tools/later.py", copies.needed(root, ["tools/run.py", "tools/later.py"], ("jobs",)))
        with self.assertRaises(FileNotFoundError):
            copies.needed(root, ["tools/gone.py"], ())


class Bootstrap(unittest.TestCase):
    def setUp(self):
        self.temp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root = self.temp / "source"
        self.write("factory/__init__.py", "from pathlib import Path\nROOT = Path(__file__).resolve().parents[1]\n")
        self.write("factory/base/__init__.py")
        self.write("factory/base/refs.py", "VALUE = 1\n")
        self.write("factory/base/private.py", "VALUE = 2\n")
        self.rule = "factory/deprecations/inside.json"
        self.write(self.rule, json.dumps(dict(mode="visibility", targets=dict(files=["factory/base/private.py"]),
                                              visibleTo=dict(trees=["factory/base/"]))))

    def write(self, name, content=""):
        path = self.root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(content)
        return path

    def move(self):
        def listed(root, verb, folder):
            self.assertEqual(verb, "ls-files")
            return "\n".join(p.relative_to(root).as_posix() for p in sorted((root / folder).glob("*")))
        with patch.object(rehearse_move, "git", side_effect=listed):
            return rehearse_move.move(self.root, "factory/base", "build/libs")

    def test_rules_stay_where_the_old_checker_looks_and_private_names_disappear(self):
        self.write("build/libs/other.py")
        self.assertEqual(self.move(), {"factory/base/refs.py": "build/libs/refs.py"})
        rule = json.loads((self.root / self.rule).read_text())
        self.assertEqual(rule["targets"]["files"], ["build/libs/private.py"])
        self.assertEqual(rule["visibleTo"]["trees"], ["build/libs/"])
        self.assertFalse((self.root / "factory/base/private.py").exists())
        self.assertTrue((self.root / "build/libs/private.py").is_file())
        self.assertTrue((self.root / "build/libs/other.py").is_file())
        self.assertFalse((self.root / "build/checks").exists())

    def test_an_occupied_destination_is_not_overwritten(self):
        existing = self.write("build/libs/refs.py", "previous")
        with self.assertRaisesRegex(ValueError, "already occupied"):
            self.move()
        self.assertEqual(existing.read_text(), "previous")

    def test_a_small_copy_excludes_outputs_and_requires_local_forward_targets(self):
        self.assertEqual(copies.base_sources(self.root), [])
        self.move()
        self.write("build/reports/report.py")
        self.write("build/libs/test_demo.py")
        destination = self.temp / "copy"
        with patch.object(copies, "ROOT", self.root):
            copies.bring(destination)
            self.assertEqual({p.relative_to(destination).as_posix() for p in (destination / "build").rglob("*.py")},
                             {"build/__init__.py", "build/libs/__init__.py", "build/libs/refs.py", "build/libs/private.py"})
            target = self.root / "build/libs/refs.py"
            target.unlink()
            for linked in (False, True):
                if linked:
                    target.symlink_to(self.root / "build/libs/private.py")
                with self.assertRaisesRegex(ValueError, "refs.py"):
                    copies.bring(self.temp / "partial")
                self.assertFalse((self.temp / "partial").exists())

    # guards: esc-c03390463350440785b684bf3f031652
    @cost("tool")
    def test_the_job_tool_and_check_paths_prefer_their_own_checkout(self):
        for path in ("jobs/factory/__init__.py", "llm-dlc/tools/factory/__init__.py", "jobs/immutable.py",
                     "lib/tools/cost_observations.py", "factory/copies.py", "factory/base/area_map.py", "factory/base/layout.py",
                     "factory/base/person.py"):
            real = next(place for place in reversed(layout.places(path)) if (ROOT / place).is_file())    # an old name alone leads to code that isn't copied
            shutil.copyfile(ROOT / real, self.write(path))
        self.move()
        self.assertIs(rehearse_move.startup(self.root, self.temp), True)
        # At the root the new name can load first. A write through it must reach the old name.
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import build.libs.refs as current; "
                "current.VALUE = 2; from factory.base import refs; assert refs is current and refs.VALUE == 2")
        subprocess.run([sys.executable, "-ISB", "-c", code, self.root], cwd=self.temp, check=True, timeout=5)

    # guards: esc-30322fcb622312370cc8346f2ac47e48
    def test_the_question_about_the_startup_leaves_the_scratch_folder_to_the_next_one(self):
        """For factory/base a later question makes its own copies there, called small and small-before."""
        with patch.object(rehearse_move, "ask"), patch.object(rehearse_move.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)):
            self.assertIs(rehearse_move.startup(self.root, self.temp), True)
            for name in ("small", "small-before"):
                (self.temp / name).mkdir()    # fails if the question has used the name
            self.assertIs(rehearse_move.startup(self.root, self.temp), True)
        self.assertEqual([list((self.temp / name).iterdir()) for name in ("small", "small-before")], [[], []])

    def test_both_entry_points_are_seen_without_claiming_other_build_folders(self):
        names = ("build/__init__.py", "build/__main__.py")
        for name in names:
            self.write(name)
            self.assertIn(name, writer_service.FOLDERS)
            self.assertTrue(own_code.belongs(name, own_code.SHARED))
            self.assertEqual(watcher_gate_paths.reason(name, [("000000", "100644")], []), "paths.maintenance")
        self.write("build/unrelated.py")
        self.assertEqual([p.name for p in own_code.files(self.root, own_code.SHARED) if p.parent == self.root / "build"],
                         ["__init__.py", "__main__.py"])
        tree = deprecation.snapshot("stand-in", {**dict.fromkeys(names, ""), deprecation.MAP: Path(area_map.__file__).read_text()})
        self.assertEqual([tree.area(path) for path in names], ["commands", "commands"])
        self.assertIsNone(area_map.owner("build/unclaimed", area_map.FOLDERS))
        for name in ("areas", "calls", "run", "words"):
            self.assertEqual(layout.planned(f"factory/{name}.py"), f"build/commands/{name}.py")


if __name__ == "__main__":
    unittest.main()
