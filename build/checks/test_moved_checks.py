"""The checks find what was recorded under an earlier place, and the names that they leave behind when they move."""
import ast
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from build.checks import cost_observations, quick_tests, run_evidence, test_costs  # noqa: E402
from build.checks.cost_tier import cost  # noqa: E402
from factory.base import layout  # noqa: E402
from factory.services import rehearse_checks  # noqa: E402

OLD, NEW = "lib/tools/test_a.py", "build/checks/test_a.py"


def duplicate_modules(modules, folder):
    """Map resolved files under FOLDER to module names when two distinct module objects loaded the same file."""
    by_file = {}
    for name, module in list(modules.items()):
        if name in ("__main__", "__mp_main__"):
            continue
        origin = getattr(module, "__file__", None)
        if not origin:
            continue
        resolved = Path(origin).resolve()
        if resolved.is_relative_to(folder):
            by_file.setdefault(resolved, []).append((name, id(module)))
    return {path.name: sorted({name for name, _ in items})
            for path, items in by_file.items() if len({mid for _, mid in items}) > 1}


def put(root, name, text=""):
    path = Path(root) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


class Places(unittest.TestCase):
    def test_the_list_gives_each_file_the_place_of_the_table(self):
        for old, new in run_evidence.MOVES:
            self.assertIn(new[:-1], layout.places(old[:-1])[1:])
        covered = {old[:-1] for old, _ in run_evidence.MOVES}
        self.assertEqual(covered, {path for path in layout.PLANNED if path.startswith(("engine", "factory/", "lib/tools", "llm-dlc/tools/", "loops/discovery", "loops/pelican"))
                                   or path in {f"jobs/{name}.py" for name in layout.JAVA_JOBS}} | {"jobs", "verification/capture.py", "verification/layout.py"})

    def test_the_content_is_read_where_it_lies(self):
        with tempfile.TemporaryDirectory() as tmp:
            for first, then in ((OLD, NEW), (NEW, OLD)):    # a forward stays at the old place, so the new one wins
                put(tmp, first)
                self.assertEqual({run_evidence.recorded_path(tmp, path) for path in (OLD, NEW)}, {first if first == OLD else NEW})
                put(tmp, then)
                self.assertEqual({run_evidence.recorded_path(tmp, path) for path in (OLD, NEW)}, {NEW})
                for path in (OLD, NEW):
                    (Path(tmp) / path).unlink()
            self.assertEqual(run_evidence.recorded_path(tmp, OLD), OLD)

    # guards: esc-efe216ec41744d95b71a279156e9080d
    def test_the_list_of_actions_names_the_file_that_holds_the_function(self):
        root = Path(__file__).resolve().parents[2]
        named = set(re.findall(r"\| `(\S+)` `\w+` \|", (root / "factory/actions.md").read_text()))
        self.assertIn("build/jobs/pipeline.py", named)
        self.assertEqual({file: new for file in named for new in layout.places(file)[1:] if (root / new).is_file()}, {})    # an old name holds no function

    # guards: esc-dc0fba686e89490797c9696678ac8222
    def test_a_runner_module_names_no_file_by_the_folder_of_another_module(self):
        root, found = Path(__file__).resolve().parents[2], []
        for folder in ("build/jobs", "build/jobs/workloads", "projects/java-proof-workflow/workloads"):
            for path in sorted((root / folder).glob("*.py")):
                found += [(path.name, use) for use in re.findall(r"\b[a-z_]+\.HERE\b", path.read_text())]
        self.assertEqual(found, [])    # a module moves, and a file that it opens can stay

    def test_no_moved_module_imports_a_planned_root_folder_by_its_bare_name(self):
        """Once such a module is loaded, Python finds nothing below that folder. factory/test_layout.py asks the same of the older folders."""
        root, roots = Path(__file__).resolve().parents[2], "|".join(layout.ROOTS)
        taken = re.compile(rf"^[ \t]*(?:import (?:{roots})[ \t]*(?:,|$|#|as\b)|from (?:{roots}) import)", re.M)
        self.assertTrue(taken.search("x = 1\n    import build  # late"))
        self.assertIsNone(taken.search("from build.jobs import storage"))
        files = [path for folder in ("build/jobs", "projects/java-proof-workflow/workloads") for path in (root / folder).rglob("*.py")]
        self.assertGreater(len(files), 60)
        self.assertEqual([path.name for path in files if taken.search(path.read_text())], [])

    def test_the_check_of_the_script_list_reads_the_file_that_holds_its_code(self):
        sys.path.append(str(Path(__file__).resolve().parents[2] / "jobs"))
        from factory.services import inventory_snapshot
        import script_inventory
        self.assertEqual(Path(script_inventory.__file__).resolve(), Path(__file__).resolve().parents[2] / inventory_snapshot.RENDERER)


class Recorded(unittest.TestCase):
    """The times and the inventory of a test from before its move."""
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.cache = self.root / "cache/times.json"

    def test_times_follow_the_test_in_each_checkout(self):
        put(self.root, "cache/times.json", json.dumps({NEW: {"A.test": [0.4]}, OLD: {"A.test": [0.1, 0.2, 0.3], "A.other": [1]}, "b.py": {"B.test": [5]}}))
        put(self.root, "cache/python-cases-once-quick.json", json.dumps({OLD: ["A.test"], NEW: ["A.new"]}))
        for place in (OLD, NEW):    # both checkouts share the record
            file = put(self.root, place)
            known, once = (read(self.cache, root=self.root) for read in (quick_tests.times, quick_tests.quick_once))
            file.unlink()
            self.assertEqual(known.keys(), {place, "b.py"})
            self.assertEqual(known[place]["A.other"], [1])
            self.assertEqual(sorted(known[place]["A.test"]), [0.2, 0.3, 0.4] if place == NEW else [0.1, 0.2, 0.3])
            self.assertEqual(once, {place: {"A.test", "A.new"}})
        self.assertEqual(quick_tests.times(self.cache).keys(), {OLD, NEW, "b.py"})    # what is saved again keeps its name

    def test_damage_at_either_place_stays_visible(self):
        put(self.root, NEW)
        for old, new, damaged in (({"A.test": ["x"], "A.other": [1]}, {"A.new": []}, {"A.test": ["x"], "A.new": []}),
                                  ("unreadable", {"A.new": []}, None), ({"A.test": ["x"]}, 3, None)):
            put(self.root, "cache/times.json", json.dumps({NEW: new, OLD: old}))
            problems = quick_tests.TimingProblems()
            known = quick_tests.times(self.cache, problems=problems, root=self.root)
            self.assertEqual(problems.invalid, {NEW: damaged})
            self.assertEqual(known[NEW], {"A.other": [1]} if "A.other" in old else {})

    def test_a_slow_test_stays_slow_until_its_new_place_has_three_times(self):
        slow = [0.3, 0.4, 0.5]
        for earlier, own, kept in ((slow, [0.1], slow), (slow, [0.1, 0.1, 0.1], [0.1, 0.1, 0.1]), ([0.1, 0.1, 0.1], slow, slow),
                                   ([0.1, 0.3], [0.4], [0.1, 0.3, 0.4]), (slow, [], slow), ([], [0.1], [0.1])):
            self.assertEqual(quick_tests._joined(earlier, own), kept)

    def test_a_moved_test_is_not_a_new_one(self):
        """A new test may start without a known time. One that moved may not."""
        (self.root / ".jj").mkdir()
        listed = {"parent": OLD + "\0", "older": ""}

        def listing(command, **_):
            self.assertTrue({f"root:{json.dumps(place)}" for place in (OLD, NEW, "b/test_b.py")} <= set(command))
            return subprocess.CompletedProcess(command, 0, listed[command[command.index("-r") + 1]])

        with mock.patch.object(quick_tests.subprocess, "run", side_effect=listing):
            self.assertEqual(quick_tests._new_files(self.root, {NEW, "b/test_b.py"}, ["older", "parent"]), {"b/test_b.py"})

    def test_the_commit_that_moves_a_test_does_not_edit_it(self):
        before = "class A:\n    def test_same(self): pass\n    def test_other(self): pass\n"
        put(self.root, NEW, before.replace("test_other(self): pass", "test_other(self): return 1"))

        def show(command, **_):
            there = command[-1] == f"root:{json.dumps(OLD)}"
            return subprocess.CompletedProcess(command, 0 if there else 1, before if there else "")

        with mock.patch.object(quick_tests.subprocess, "run", side_effect=show):
            self.assertEqual(quick_tests.rewritten(self.root, NEW, ["parent"]), {"A.test_other"})

    def test_measurements_and_exceptions_stay_with_the_moved_test(self):
        frozen = {"evidence": {"python": {f"{OLD}::A.test": {"single": [[2, "log:a"]]}}}}
        event = {"identity": {"language": "python", "file": OLD, "name": "A.test"}}
        tests = {"python": [{"file": NEW, "name": "A.test"}]}
        seen = []
        with (mock.patch.object(cost_observations, "events", return_value=[(event, "job:b")]),
              mock.patch.object(cost_observations, "apply", side_effect=lambda sample, record, source: seen.append(source))):
            found = cost_observations.project(self.root, frozen, tests, lambda sample: sample["single"])
        self.assertEqual((found, seen), ({("python", NEW, "A.test"): [[2, "log:a"]]}, ["job:b"]))
        row = {"file": NEW, "name": "A.test", "tier": "tool", "retier": "pending", "calls": ["jbmc"]}
        for previous, kept in (([{**row, "file": OLD}], True), ([], False)):
            now = dict(row)
            test_costs._listed([now], previous, set())
            self.assertEqual("retier" in now, kept)


class Started(unittest.TestCase):
    def test_a_moved_test_starts_by_its_full_name_and_without_its_own_folder(self):
        root = Path("/checkout")
        self.assertEqual(test_costs._module_for(root / NEW), (root, root / "lib/tools", "build.checks.test_a"))
        self.assertEqual(test_costs._module_for(root / OLD), (root / "lib/tools", root / "lib/tools", "test_a"))

    def test_only_a_module_or_launcher_leaves_an_old_name(self):
        left = {name for name in ("replay.py", "test_costs.py", "test_a.py", "install-nextest.sh", "solver_time.c", "test_uses/sitecustomize.py")
                if rehearse_checks.left("lib/tools/" + name)}
        self.assertEqual(left, {"replay.py", "test_costs.py"})
        self.assertEqual(rehearse_checks.left("lib/tools/replay.py", "#!/usr/bin/env python3\ncode\n").splitlines()[:2],
                         ["#!/usr/bin/env python3", rehearse_checks.left("lib/tools/replay.py").splitlines()[0]])
        for place in ("lib/tools", "build/checks"):    # the runner is no test, wherever it lies
            self.assertFalse(test_costs.unregistered_suite(test_costs.ROOT, place + "/test_costs.py"))

    def test_rust_reads_the_two_tools_at_either_place(self):
        for path, read in (("lib/tools/test_costs.py", True), ("build/checks/cost_tier.py", True), ("build/checks/replay.py", False),
                           ("lib/tools/replay.py", False), ("other/build/checks/cost_tier.py", False)):
            self.assertEqual((bool(test_costs.RUST_INPUTS.search(path)), bool(test_costs.TIERS_READS.fullmatch(path))), (read, read), path)

    @cost("tool")
    def test_an_old_name_is_a_script_and_a_module(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            body = ('"""Say it."""\nfrom pathlib import Path\nimport sys\n\nsys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib/tools"))\n'
                    'import second\n\nif __name__ == "__main__":\n    print(Path(sys.argv[0]).name, sys.argv[1:], second.__name__, __spec__)\n    sys.exit(3)\n')
            for name, text in (("first", body), ("second", "")):
                for path, content in ((f"build/checks/{name}.py", text), (f"lib/tools/{name}.py", rehearse_checks.left(f"lib/tools/{name}.py"))):
                    (root / path).parent.mkdir(parents=True, exist_ok=True)
                    (root / path).write_text(content)
            (root / "build/__init__.py").write_text("")
            (root / "other/build").mkdir(parents=True)
            (root / "other/build/__init__.py").write_text("raise ImportError('wrong build package')")
            env = {"PATH": os.environ["PATH"], "PYTHONPATH": str(root / "other"), "PYTHONDONTWRITEBYTECODE": "1"}

            def python(*args):
                done = subprocess.run([sys.executable, *map(str, args)], cwd="/", env=env, capture_output=True, text=True)
                return done.returncode, done.stdout, done.stderr

            self.assertEqual(python(root / "lib/tools/first.py", "a"), (3, "first.py ['a'] build.checks.second None\n", ""))
            self.assertEqual(python("-I", root / "lib/tools/first.py"), (3, "first.py [] build.checks.second None\n", ""))
            asked = (f"import sys; sys.path.insert(0, {str(root / 'lib/tools')!r})\nimport first\nfrom build.checks import first as new\n"
                     "print(first is new, first.second is sys.modules['second'])")
            self.assertEqual(python("-c", asked), (0, "True True\n", ""))

    def test_check_tests_use_full_names_and_load_no_second_copy(self):
        root = Path(__file__).resolve().parents[2]
        checks = root / "build/checks"
        modules = {path.stem for path in checks.glob("*.py") if path.stem != "__init__"}
        self.assertEqual(duplicate_modules(sys.modules, checks), {})
        spec = importlib.util.spec_from_file_location("cost_tier", checks / "cost_tier.py")
        second = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(second)
        self.assertEqual(duplicate_modules({**sys.modules, "cost_tier": sys.modules["build.checks.cost_tier"]}, checks), {})
        self.assertEqual(duplicate_modules({**sys.modules, "cost_tier": second}, checks),
                         {"cost_tier.py": ["build.checks.cost_tier", "cost_tier"]})

        bare, patches, no_root = [], [], []
        names = "|".join(sorted(modules))
        hint = re.compile(
            rf"(?:(?:^|[;:])[ \t]*(?:from[ \t]+(?:{names})\b|import[ \t]+[^#\n]*(?<!\.)\b(?:{names})\b)"
            rf"|patch\(\s*['\"](?:{names})(?:\.|['\"]))",
            re.M,
        )
        for path in sorted(checks.glob("test_*.py")):
            if path.stem in ("test_costs", "tests_leave_nothing"):
                continue
            source = path.read_text()
            if "parents[2]" not in source:
                no_root.append(path.name)
            if not hint.search(source.replace("\\\n", " ")):
                continue
            tree = ast.parse(source, filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    bare.extend((path.name, node.lineno, alias.name)
                                for alias in node.names if alias.name in modules)
                elif isinstance(node, ast.ImportFrom) and node.module in modules:
                    bare.append((path.name, node.lineno, node.module))
                elif isinstance(node, ast.Call):
                    callee = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
                    if callee == "patch" and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                        if node.args[0].value.split(".", 1)[0] in modules:
                            patches.append((path.name, node.lineno, node.args[0].value))
        self.assertEqual((bare, patches, no_root), ([], [], []))


if __name__ == "__main__":
    unittest.main()
