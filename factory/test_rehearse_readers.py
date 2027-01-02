"""An old name has to do more than import, and the rehearsal of a move has to notice when it doesn't."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import copies  # noqa: E402
from factory.services import rehearse_move, rehearse_readers as readers  # noqa: E402
from cost_tier import cost  # noqa: E402

OLD, NEW = "factory/services/tool.py", "build/orchestration/pairs/tool.py"
CODE = 'import sys\n\nVALUE = []\n\nif __name__ == "__main__":\n    print("started", sys.argv[1:])\n    sys.exit(3)\n'


class Counts(unittest.TestCase):
    # guards: esc-e64566692447405f969d5f478b7bc894
    def test_only_a_count_from_the_file_itself_changes(self):
        own = ["ROOT = Path(__file__).resolve().parents[{}]", "ROOT = Path(__file__).absolute().parents[{}]", "sys.path.append(str(Path(__file__).parents[{}]))"]
        data = ["run = directory.parents[2]", "folder = path.resolve().parents[2]", "first = parents[2]", "near = Path(__file__).parents[1]"]
        before = "\n".join([*(line.format(2) for line in own), *data])
        self.assertEqual(readers.recounted(before, 2, 1), "\n".join([*(line.format(3) for line in own), *data]))


class Chosen(unittest.TestCase):
    @cost("tool")
    def test_factory_itself_stands_for_the_files_directly_in_it(self):
        """Files of factory and of the folders below it go to the same place, each folder in a move of its own."""
        root, place = Path(self.enterContext(tempfile.TemporaryDirectory())), "build/publication/sessions"
        below, here = ["factory/services/session_parts.py", "factory/services/session_scale.py"], ["factory/session_release_worker.mjs", "factory/session_store_fixture.py"]
        for name in (*below, *here, "factory/watcher_runner_fixture.py", "factory/services/writer_service.py"):
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text("made up\n")
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        subprocess.run(["git", "add", "."], cwd=root, check=True)
        self.assertEqual(rehearse_move.chosen(root, "factory", place), here)
        self.assertEqual(rehearse_move.chosen(root, "factory/services", place), below)


class Lost(unittest.TestCase):
    # guards: esc-eadf5d4eafa1473d8cdd07c545f34a41
    def test_a_small_copy_may_lose_a_page_or_a_service_file_but_no_program_or_declaration(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        module, node, kinds = "factory/operational/views.py", "factory/session_release_worker.mjs", "factory/operational/campaign.toml"
        held = [module, node, kinds, "factory/operational/README.md", "factory/services/itl-backup.service", "factory/services/itl-backup.timer"]
        new = {path: f"build/made-up/{Path(path).name}" for path in held}
        for name in (*(f"before/{path}" for path in held), *(f"after/{new[path]}" for path in (module, node, kinds))):
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).touch()

        def lost():
            return readers.lost(root / "before", root / "after", {module: new[module]}, held)

        with mock.patch.object(readers.layout, "planned", new.get):
            self.assertEqual(lost(), [])
            for path in (module, node, kinds):
                with self.subTest(path):
                    (root / "after" / new[path]).unlink()
                    self.assertEqual(lost(), [new[path]])
                    (root / "after" / new[path]).touch()
            (root / "before" / node).unlink()    # a file that the copy never had isn't missed
            (root / "after" / new[node]).unlink()
            self.assertEqual(lost(), [])


class Forward(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        for name, text in ((NEW, CODE), (OLD, readers.forward(OLD, NEW, CODE)), *((f"{Path(name).parent}/__init__.py", "") for name in (OLD, NEW))):
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).write_text(text)

    def run_python(self, *args, cwd=None):
        done = subprocess.run([sys.executable, "-B", *args], cwd=cwd or self.root, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=10)
        return done.returncode, done.stdout, done.stderr

    @cost("tool")
    def test_an_old_name_starts_the_module_as_a_module_and_as_a_file_and_imports_it_once(self):
        for args, cwd in ((("-m", "factory.services.tool", "a"), None), ((str(self.root / OLD), "a"), "/")):
            with self.subTest(args):
                self.assertEqual(self.run_python(*args, cwd=cwd), (3, "started ['a']\n", ""))
        both = "from factory.services import tool as old; from build.orchestration.pairs import tool as new; print(old is new, old.VALUE is new.VALUE)"
        self.assertEqual(self.run_python("-c", both), (0, "True True\n", ""))

        # A flat tool can be the first import, with only the old folder on the search path.
        flat = self.root / "llm-dlc/tools/tool.py"
        flat.parent.mkdir(parents=True)
        flat.write_text(readers.forward("llm-dlc/tools/tool.py", NEW, CODE))
        self.assertEqual(self.run_python("-I", str(flat), "a", cwd="/"), (3, "started ['a']\n", ""))
        imports = "import sys; sys.path.insert(0, sys.argv[1]); import tool; from build.orchestration.pairs import tool as new; print(tool is new)"
        self.assertEqual(self.run_python("-I", "-c", imports, str(flat.parent), cwd="/"), (0, "True\n", ""))

    @cost("tool")
    def test_a_module_that_just_ends_runs_once(self):
        code = 'print("loaded as", __name__)\nif __name__ == "__main__":\n    print("started")\n'
        (self.root / NEW).write_text(code)
        (self.root / OLD).write_text(readers.forward(OLD, NEW, code))
        self.assertEqual(self.run_python("-m", "factory.services.tool"), (0, "loaded as __main__\nstarted\n", ""))

    # guards: esc-3e9939fd65aa481696ba872d6da887a8
    @cost("tool")
    def test_a_file_that_is_started_by_its_path_alone_stays_one_at_both_names_and_in_a_small_copy(self):
        new = "build/orchestration/pairs/program.py"
        old = self.root / "factory/services/program.py"
        (self.root / new).write_text("#!/usr/bin/env python3\n" + CODE)
        (self.root / new).chmod(0o755)
        (self.root / OLD).chmod(0o644)
        readers.leave(self.root, "factory/services/program.py", new)
        readers.leave(self.root, OLD, NEW)
        for path in (self.root / new, old):
            done = subprocess.run([path, "a"], cwd="/", capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=10)
            self.assertEqual((done.returncode, done.stdout, done.stderr), (3, "started ['a']\n", ""))
        self.assertEqual([oct((self.root / path).stat().st_mode & 0o111) for path in (OLD, NEW)], ["0o0", "0o0"])
        for path in (new, NEW):
            copies.place(self.root / path, self.root / "small" / path)
            self.assertEqual(os.access(self.root / "small" / path, os.X_OK), path == new)

    # guards: esc-c5ee7ccad25d4ddca19a4cb4ac408227
    def test_every_form_of_an_old_name_is_short_enough_for_the_border_check(self):
        for first in ("", "#!/usr/bin/env python3\n"):
            for code in (CODE, "VALUE = []\n"):
                with self.subTest(first + code):
                    self.assertLess(readers.forward(OLD, NEW, first + code).count("\n"), 14)    # as factory/test_borders.py asks of every old name

    # guards: esc-af09d320401b47dcbb224ea145ff424f
    def test_text_that_a_module_writes_or_runs_elsewhere_keeps_its_count(self):
        own = "ROOT = Path(__file__).resolve().parents[{}]    # and Path(__file__).parents[{}] in words\n"
        data = ('entry = b"from pathlib import Path\\nROOT = Path(__file__).parents[1]\\n"\n'
                "SCRIPT = \"\"\"\nimport sys\nROOT = Path(__file__).resolve().parents[1]\n\"\"\"\n"
                "line = f'{name} = Path(__file__).parents[1]'\n")
        self.assertEqual(readers.recounted(own.format(1, 1) + data + own.format(1, 1), 1, 2), own.format(3, 3) + data + own.format(3, 3))

    def test_both_forms_hand_out_the_module_in_the_same_lines(self):
        plain = readers.forward(OLD, NEW, "VALUE = []\n")
        handed = "\nfrom build.orchestration.pairs import tool\n\nsys.modules[__name__] = tool\n"
        for text in (plain, readers.forward(OLD, NEW, CODE)):
            self.assertTrue(text.endswith(handed), text)
        self.assertNotIn("runpy", plain)
        self.assertTrue(plain.startswith(f'"""Moved to {NEW}.'))
        self.assertTrue(readers.forward(OLD, NEW, CODE).startswith(f'"""Moved to {NEW}.'))

    @cost("tool")
    def test_the_tests_that_load_a_moved_test_follow_it(self):
        # the tests of the Pairs board load helpers from test files in another folder, and a test leaves no old name behind
        tests = {f"factory/old/test_{name}.py": f"build/new/test_{name}.py" for name in ("wire", "wires")}
        uses = {"factory/test_one.py": ("from factory.old.test_wire import show\n", "from build.new.test_wire import show\n"),
                "factory/test_two.py": ("from factory.old import test_wire as a, test_wires as b\n", "from build.new import test_wire as a, test_wires as b\n"),
                "build/three.py": ('READ = ("factory/old/test_wires.py", "x/factory/old/test_wires.py")\n', 'READ = ("build/new/test_wires.py", "x/factory/old/test_wires.py")\n'),
                "factory/four.py": ("from factory.old import wire\nfrom factory.old.test_wired import show\n", None)}
        subprocess.run(["git", "init", "-q", self.root], check=True)
        for path, (text, _) in uses.items():
            (self.root / path).write_text(text)
        self.assertEqual(readers.borrowed(self.root, tests), {path: after for path, (_, after) in uses.items() if after})
        self.assertEqual(readers.borrowed(self.root, {}), {})

    # guards: esc-e0440b0bec7440dbe4497f967c6f6d0d
    @cost("tool")
    def test_a_program_that_gets_a_neighbour_instead_of_pythons_own_module_is_named(self):
        """As build/commands has a queue.py, and rehearse_move.py beside it loads Python's queue for its threads."""
        folder = "build/orchestration/pairs"
        bare = "import sys\nfrom queue import Queue\nif __name__ == '__main__':\n    raise SystemExit(open('ran', 'w').close())\n".replace("'__main__'", '"__main__"')
        own = 'import sys\nif __name__ == "__main__":\n    del sys.path[0]\n' + bare
        for name, text in {"queue.py": "A = 1\n", "bare.py": bare, "own.py": own, "idle.py": CODE, "library.py": "import queue\n"}.items():
            (self.root / folder / name).write_text(text)
        self.assertIn("cannot import name 'Queue' from 'queue'", self.run_python(str(self.root / folder / "bare.py"))[2])    # so a real start ends
        said = f"{folder}/bare.py gets {folder}/queue instead of Python's own queue"
        self.assertEqual(list(readers.shadowed(self.root, [NEW]).values()), [said])
        self.assertFalse((self.root / "ran").exists())    # it loads a program and never does its work
        # Nor does it where more follows the block, or where the work stands beside what sets the path. What the block loads still counts.
        work = "open('ran', 'w').close()"
        for block, after in ((work, "def helper(): pass"), (work, "import os"), (work, "class Kept: pass"), (f"del sys.path[0]; {work}", "import queue"),
                             (f"sys.path[:] = sys.path[1:]\n    {work}", "import queue"), (f"{work}\nelse:\n    {work}", "A = 1"), (f"import queue\n    {work}", "A = 1")):
            with self.subTest(block, after=after):
                (self.root / folder / "late.py").write_text(f'import sys\nif __name__ == "__main__":\n    {block}\n{after}\n')
                late = [text for (path, _), text in readers.shadowed(self.root, [NEW]).items() if path.endswith("/late.py")]
                self.assertEqual(late, [said.replace("bare.py", "late.py")] if block.startswith("import queue") else [])
                self.assertFalse((self.root / "ran").exists())
        (self.root / folder / "late.py").unlink()
        # An old name leaves its own folder on the path, where the repair in the new place doesn't reach.
        (self.root / "factory/services/queue.py").write_text("A = 1\n")
        (self.root / "factory/services/bare.py").write_text(readers.forward("factory/services/bare.py", f"{folder}/bare.py", bare))
        self.assertEqual(list(readers.shadowed(self.root, [OLD]).values()), ["factory/services/bare.py gets factory/services/queue instead of Python's own queue"])
        (self.root / folder / "queue.py").unlink()
        self.assertEqual(readers.shadowed(self.root, [NEW]), {})

    def test_the_rehearsal_names_what_an_import_does_not_show(self):
        answers = {readers.LISTED: ["the queue watched a and would miss b"], readers.rehearse_consumers.JUDGED: ["b: the landing's cost estimate no longer has it"], readers.LOADS: [], readers.SNAPSHOT: [], readers.KEPT: ["a rule: has changed"]}

        def ask(code, there, question, asked=None):
            if question == readers.SNAPSHOT and code == "before":
                return [OLD]
            if question == readers.RECORDS:
                return ["events"] if code == "before" else ["clients", "events"]
            return {} if question == readers.KEEP else answers[question]

        (self.root / OLD).write_text(readers.FORWARD.format(path=NEW, package="build.orchestration.pairs", name="tool"))
        said = readers.checks(lambda code, *rest: ask("before" if code == "before" else "after", *rest), "before", self.root, {OLD: NEW}, {OLD: NEW})
        self.assertEqual(list(said.values()), [answers[readers.LISTED], [OLD], True, answers[readers.rehearse_consumers.JUDGED], True, ["clients"],
                                              [f"the viewer's snapshot read {OLD} and now misses {NEW}"], answers[readers.KEPT]])
        answers[readers.SNAPSHOT] = [NEW]
        (self.root / OLD).write_text(readers.forward(OLD, NEW, CODE))
        result = readers.checks(lambda code, *rest: ask("before" if code == "before" else "after", *rest), "before", self.root, {OLD: NEW}, {OLD: NEW})
        self.assertIs(list(result.values())[1], True)
        self.assertIs(list(result.values())[6], True)


if __name__ == "__main__":
    unittest.main()
