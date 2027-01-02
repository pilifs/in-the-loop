"""The host finds the engine's Python clients at their old place, behind a forward and at the new place (base/layout.py)."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "loops")]
import factory  # noqa: E402
from factory import dispatch_bundle  # noqa: E402
from factory.base import layout  # noqa: E402
from factory.operational import pairs_checkpoint, revision  # noqa: E402
from factory.services import pairs_unit, rehearse_engine_host as host, rehearse_move  # noqa: E402
from cost_tier import cost  # noqa: E402
import managed_recording  # noqa: E402
import plugin_review  # noqa: E402

WORK = "engine/python/itl_work.py"


class Tree(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def put(self, path, text):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)

    def move(self, name="itl_work"):
        new = f"core/engine/python/{name}.py"
        self.put(new, (self.root / f"engine/python/{name}.py").read_text())
        self.put(f"engine/python/{name}.py", host.forward(name))
        return new


class Lists(Tree):
    def test_every_list_of_the_host_names_both_places(self):
        """The literal lists can't ask the table of moves: one is installed alone, and the others are compared as they stand."""
        lists = {"Pairs loader": pairs_unit.SOURCES, "rehearsal": rehearse_move.COPIED, "review host": plugin_review.OWN,
                 "worker check": managed_recording.WORKER_SOURCES,
                 "follower": revision._paths(local=True, briefing=True, pairs=True)}
        for name, listed in lists.items():
            with self.subTest(name):
                engine = {path for path in listed if path.startswith("engine/")}
                self.assertTrue(engine)
                self.assertEqual({path for path in listed if path.startswith("core/engine/")}, {layout.planned(path) for path in engine})

    def test_only_the_new_place_may_be_empty_and_only_while_no_old_name_leads_there(self):
        def read():
            return [path.read_text() and path.relative_to(self.root).as_posix() for path in revision.present(self.root, revision.both((WORK,)))]

        self.put(WORK, "one")
        self.assertEqual(read(), [WORK])
        new = self.move()
        self.assertEqual(read(), [new, WORK])
        (self.root / new).unlink()
        self.assertRaises(FileNotFoundError, read)    # the old name leads to nothing
        self.put(new, "one")
        (self.root / WORK).unlink()
        self.assertRaises(FileNotFoundError, read)    # every import uses the old name
        (self.root / new).unlink()
        self.assertRaises(FileNotFoundError, read)

    def test_an_unfinished_reading_ends_when_the_code_behind_the_old_name_changes(self):
        self.put(WORK, "one")
        new = self.move()
        with patch.object(factory, "ROOT", self.root), patch.multiple(revision, FILES=(), PAIR_FILES=(WORK,)):
            before = pairs_checkpoint.implementation()
            self.assertEqual(pairs_checkpoint.implementation(), before)
            self.put(new, "two")
            self.assertNotEqual(pairs_checkpoint.implementation(), before)

    def test_the_follower_restarts_over_the_move_and_over_an_edit_at_either_place(self):
        def git(*args):
            return rehearse_move.git(self.root, *args)

        def ready():
            try:
                revision._code(self.root, git("rev-parse", "HEAD"), revision.both((WORK,)))
                return True
            except revision.database.Error as error:
                self.assertEqual(str(error), "restart-required")
                return False

        self.put(WORK, "one")
        git("init", "-q")
        rehearse_move.commit(self.root, "before")
        self.assertTrue(ready())
        new = self.move()
        self.assertFalse(ready())    # under way, not landed yet
        rehearse_move.commit(self.root, "moved")
        self.assertTrue(ready())
        for path in (WORK, new):
            with self.subTest(path):
                text = (self.root / path).read_text()
                self.put(path, text + "# edited")
                self.assertFalse(ready())
                (self.root / path).unlink()
                self.assertFalse(ready())
                rehearse_move.commit(self.root, "gone")    # landed like that, the checkout agrees and still can't start
                self.assertFalse(ready())
                self.put(path, text)
                rehearse_move.commit(self.root, "back")
        self.assertTrue(ready())


class Forwards(Tree):
    @cost("tool")
    def test_an_old_name_finds_the_code_without_the_checkout_on_the_path_and_loads_it_once(self):
        """project_plan.py has only its own folder there when it joins the recorder, and takes a failed import for a checkout without one."""
        self.put(WORK, "import itl_events\nVALUE = itl_events.VALUE\n")
        self.put("engine/python/itl_events.py", "VALUE = 'moved'\n")
        for name in ("itl_work", "itl_events"):
            self.move(name)
        for first, second in (("itl_work", "core.engine.python.itl_work"), ("core.engine.python.itl_work", "engine.python.itl_work")):
            code = ("import importlib, sys\nroot, first, second = sys.argv[1:]\nsys.path.append(root + '/engine/python')\n"
                    "if '.' in first: sys.path.append(root)\n"
                    "one, two = map(importlib.import_module, (first, second))\nassert one is two\nprint(one.VALUE)")
            done = subprocess.run([sys.executable, "-ISB", "-c", code, str(self.root), first, second], cwd="/", capture_output=True, text=True)
            self.assertEqual((done.stdout, done.stderr), ("moved\n", ""))

    def test_a_worker_records_only_if_the_old_name_leads_to_the_code(self):
        old, marker = managed_recording.TOOLS["events"]

        def missing():
            return "events" in managed_recording.capabilities(self.root)

        self.assertTrue(missing())
        self.put(old, marker)
        self.assertFalse(missing())
        new = self.move("itl_events")
        self.assertFalse(missing())
        self.put(old, '"""Another file."""')    # the worker imports this one
        self.assertTrue(missing())
        self.put(old, host.forward("itl_events"))
        self.put(new, "")
        self.assertTrue(missing())
        self.put(new, marker)
        (self.root / old).unlink()
        self.assertTrue(missing())


class Bundle(Tree):
    def test_the_bundle_takes_the_code_along_or_is_not_made(self):
        old, new = b"value = 1", host.forward("itl_work").encode()
        moved = "core/engine/python/itl_work"

        def members(**files):
            at = {WORK: files.get("old"), moved + ".py": files.get("new")}
            return dispatch_bundle.members(lambda path: at[path] if path in at else b"" if path.startswith("factory/") else None)

        self.assertEqual(members(old=old), dispatch_bundle.MODULES)
        self.assertEqual(set(members(old=new, new=old)) - set(dispatch_bundle.MODULES), {moved})
        for broken in ({}, {"new": old}, {"old": new}, {"old": old, "new": old}):
            with self.subTest(broken), self.assertRaisesRegex(ValueError, "itl_work.py needs its code"):
                members(**broken)
        with patch.object(dispatch_bundle, "ROOT", self.root), self.assertRaises(ValueError):
            dispatch_bundle.build(self.root / "dispatch")
        self.assertFalse((self.root / "dispatch").exists())

    @cost("tool")
    def test_a_bundle_made_after_the_move_starts_and_loads_everything_before_a_wait(self):
        for module in (*dispatch_bundle.MODULES, "factory/services/dispatch_entry"):
            self.put(module + ".py", "")
        self.move()
        self.put("factory/services/dispatch_entry.py", "import sys\nfrom engine.python import itl_work\n"
                 "def main():\n    print(itl_work.__name__, 'factory.run' in sys.modules)\n")
        made = self.root / "dispatch"
        with patch.object(dispatch_bundle, "ROOT", self.root):
            dispatch_bundle.build(made)
        for words, loaded in ((["wait"], True), ([], False)):
            done = subprocess.run([sys.executable, "-ISB", str(made), *words], cwd="/", capture_output=True, text=True)
            self.assertEqual((done.stdout, done.stderr), (f"core.engine.python.itl_work {loaded}\n", ""))


class Rehearsal(Tree):
    def test_the_copy_leaves_out_what_a_revision_lacks_and_the_move_leaves_an_old_name_for_each_client(self):
        for path in (WORK, "engine/python/test_work.py", "engine/python/turns.md", "factory/a.py", "other/b.py"):
            self.put(path, "one")
        rehearse_move.git(self.root, "init", "-q")
        made = rehearse_move.commit(self.root, "before")
        copy = self.root / "copy"
        rehearse_move.export(self.root, made, copy)
        host._move(copy)
        self.assertEqual({path.relative_to(copy).as_posix() for path in copy.rglob("*") if path.is_file()},
                         {"factory/a.py", WORK, *(f"core/engine/python/{name}" for name in ("itl_work.py", "test_work.py", "turns.md"))})
        self.assertEqual((copy / WORK).read_text(), host.forward("itl_work"))


if __name__ == "__main__":
    unittest.main()
