#!/usr/bin/env python3
"""Tests for what `test_costs.py run --changed` chooses when a case's own file changed, on made-up trees: a case's
helper or record (under `verification/projects/OWNER/REPO/NUMBER/`) is not every file of its name, and a shared
module still chooses its consumers. No test is run here, only chosen.
Run: python3 lib/tools/test_changed_selection.py"""
import tempfile
import unittest
from pathlib import Path

import test_costs as tc

CASE = "verification/projects/made-org/up-lib/7/" + "a" * 40 + "-" + "b" * 40
OTHER = "verification/projects/made-org/other-lib/8/" + "c" * 40 + "-" + "d" * 40

FILES = {
    # Shared code: a module called qualify, one that defines a function of that name, and one that reaches it.
    "tools/qualify.py": "def run():\n    return 1\n",
    "tools/project_environment.py": "def qualify():\n    return 1\n",
    "tools/middle.py": "import project_environment\n",
    "tools/test_shared_qualify.py": "import qualify\n",
    "tools/test_environment.py": "from project_environment import qualify\n",
    "tools/test_transitive.py": "import middle\n",
    "tools/test_names_a_file.py": 'SCRIPT = "qualify.py"\nRECORD = "result.json"\n',
    "tools/test_unrelated.py": "x = 1\n",
    # Tests that read the case as their fixture: by its folder, and by its pull request's address.
    "tools/test_fixture.py": 'CASE = "verification/projects/made-org/up-lib/7"\n',
    "tools/test_by_address.py": 'URL = "https://github.com/Made-Org/Up-Lib/pull/" + str(7)\n',
    # The case: a helper, a sibling that imports it by name, a test of the sibling, and a test file of the case.
    CASE + "/public/adapters/qualify.py": "def run():\n    return 2\n",
    CASE + "/public/adapters/review.py": "import qualify\n",
    CASE + "/public/adapters/test_review.py": "import review\n",
    CASE + "/test_case.py": "y = 1\n",
    CASE + "/runs/r1/change-plan/result.json": "{}\n",
    # Another case with a helper and a record of the same names.
    OTHER + "/public/adapter/qualify.py": "def run():\n    return 3\n",
    OTHER + "/public/adapter/test_other.py": "import qualify\n",
    OTHER + "/runs/r1/change-plan/result.json": "{}\n",
    "data/result.json": "{}\n",
    # A package, a folder without an __init__.py, and a plain module of that folder's name beside them.
    "pkg/__init__.py": "",
    "pkg/inner.py": "z = 1\n",
    "folder/part.py": "z = 2\n",
    "tools/folder.py": "part = 3\n",
    "tools/part.py": "z = 4\n",
    "tools/test_package.py": "from pkg import inner\n",
    "tools/test_folder.py": "from folder import part\n",
}


class CaseLocal(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for rel, text in FILES.items():
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.root / rel).write_text(text)
        self.doc = {"python": [{"file": rel, "name": "T.test", "tier": "unit"} for rel in FILES if "/test_" in rel]}

    def chosen(self, *changed):
        return tc.changed_selection(self.root, self.doc, list(changed))[1]

    def test_a_case_s_own_helper_chooses_the_tests_of_its_case_not_every_file_that_imports_its_name(self):
        # 2026-12-03: a one-line fix of jsoup #2615's public/adapters/qualify.py chose 92 of 93 test files, every one
        # that imports a module called qualify or takes a function of that name from another module.
        helper = CASE + "/public/adapters/qualify.py"
        self.assertEqual(self.chosen(helper), {
            CASE + "/public/adapters/test_review.py": f"it imports {helper}",
            CASE + "/test_case.py": f"it is a test of the case of {helper}",
            "tools/test_fixture.py": f"it names the case of {helper}",
            "tools/test_by_address.py": f"it names the case of {helper}",
        })

    def test_a_case_s_record_is_not_chosen_for_by_a_file_name_every_case_has(self):
        # The same day a report of that case chose 89 test files, 69 of them because their code names `result.json`.
        record = CASE + "/runs/r1/change-plan/result.json"
        self.assertEqual(set(self.chosen(record)), {CASE + "/public/adapters/test_review.py", CASE + "/test_case.py",
                                                    "tools/test_by_address.py", "tools/test_fixture.py"})
        self.assertNotIn("tools/test_names_a_file.py", self.chosen(record, CASE + "/public/adapters/qualify.py"))
        # A test that names the very file is chosen for it, as for any file.
        (self.root / "tools/test_reads_it.py").write_text(f'PATH = "{record}"\n')
        self.doc["python"].append({"file": "tools/test_reads_it.py", "name": "T.test", "tier": "unit"})
        self.assertEqual(self.chosen(record)["tools/test_reads_it.py"], f"it names {record}")
        self.assertNotIn("tools/test_reads_it.py", self.chosen(OTHER + "/runs/r1/change-plan/result.json"))

    def test_a_test_that_reads_every_case_s_helpers_is_chosen_for_one_and_a_fixture_s_path_is_not_a_case_s_file(self):
        # The one shared consumer a case's helper has: a test that walks the cases' folder and holds each case's
        # Python files to a rule (llm-dlc/tools/test_case_helpers.py). It names the folder whole, never one case.
        helper, record = CASE + "/public/adapters/qualify.py", CASE + "/runs/r1/change-plan/result.json"
        (self.root / "tools/test_every_case.py").write_text('import pathlib\nCASES = pathlib.Path("verification/projects")\n')
        # A test whose made-up case keeps its adapter where every case does: the string ends the real case's path,
        # and until the review of 2026-12-04 that made the test one "that runs" the real adapter.
        (self.root / "tools/test_made_up_case.py").write_text('ADAPTER = "public/adapters/qualify.py"\n')
        for name in ("tools/test_every_case.py", "tools/test_made_up_case.py"):
            self.doc["python"].append({"file": name, "name": "T.test", "tier": "unit"})
        chosen = self.chosen(helper)
        self.assertEqual(chosen["tools/test_every_case.py"], f"it reads every case's Python files (verification/projects), and {helper} is one")
        self.assertNotIn("tools/test_made_up_case.py", chosen)
        # A case's record is not its code: the test of every case's helpers is not chosen for it.
        self.assertNotIn("tools/test_every_case.py", self.chosen(record))
        self.assertNotIn("tools/test_every_case.py", self.chosen("tools/qualify.py"))
        # Named through its case's folder, the same path does mean the case's file (a load by path of a real case's helper).
        real = self.root.resolve()
        modules, test = tc._python_modules(real), real / "tools/test_made_up_case.py"
        shared = lambda m: tc.case_of(m, real) is None
        self.assertEqual(tc._by_path(test, "public/adapters/qualify.py", modules, shared), [])
        self.assertEqual(tc._by_path(test, helper, modules, shared), [real / helper])

    def test_another_case_s_tests_are_not_chosen(self):
        chosen = self.chosen(CASE + "/public/adapters/qualify.py", CASE + "/runs/r1/change-plan/result.json")
        self.assertNotIn(OTHER + "/public/adapter/test_other.py", chosen)
        self.assertEqual(self.chosen(OTHER + "/public/adapter/qualify.py"),
                         {OTHER + "/public/adapter/test_other.py": f"it imports {OTHER}/public/adapter/qualify.py"})

    def test_control_a_shared_module_still_chooses_its_consumers(self):
        # A shared module of the same name as a case's helper: the files that import it and a test that names it.
        # The cases' own files import the helper beside them, which is what the name means there.
        self.assertEqual(self.chosen("tools/qualify.py"), {
            "tools/test_shared_qualify.py": "it imports tools/qualify.py",
            "tools/test_names_a_file.py": "it names tools/qualify.py",
        })
        # Through another module, and by taking a name from it.
        self.assertEqual(self.chosen("tools/project_environment.py"), {
            "tools/test_environment.py": "it imports tools/project_environment.py",
            "tools/test_transitive.py": "it imports tools/project_environment.py",
        })
        # A shared record is still chosen for by its file name.
        self.assertEqual(self.chosen("data/result.json"), {"tools/test_names_a_file.py": "it names data/result.json"})

    def test_a_name_taken_from_a_plain_module_is_not_an_import_of_every_file_of_that_name(self):
        # `from project_environment import qualify` takes a function: tools/qualify.py is not what it imports.
        self.assertNotIn("tools/test_environment.py", self.chosen("tools/qualify.py"))

    def test_control_a_module_taken_from_a_package_or_a_folder_is_still_an_import(self):
        self.assertEqual(self.chosen("pkg/inner.py"), {"tools/test_package.py": "it imports pkg/inner.py"})
        # `folder` is also the name of a plain module (tools/folder.py): the part of the folder is still meant, and
        # the file of that name elsewhere is not.
        self.assertEqual(self.chosen("folder/part.py"), {"tools/test_folder.py": "it imports folder/part.py"})
        self.assertEqual(self.chosen("tools/part.py"), {})
        self.assertEqual(self.chosen("tools/folder.py"), {"tools/test_folder.py": "it imports tools/folder.py"})

    def test_the_run_says_which_changed_files_were_a_case_s_own(self):
        helper, record = CASE + "/public/adapters/qualify.py", OTHER + "/runs/r1/change-plan/result.json"
        changed = [helper, CASE + "/runs/r1/change-plan/result.json", record, "tools/qualify.py"]
        lines = tc.case_lines(changed, self.chosen(*changed))
        self.assertEqual(len(lines), 2)
        self.assertIn("2 of them are the case made-org/up-lib/7's own", lines[0])
        self.assertIn("4 test file(s)", lines[0])
        self.assertIn("1 of them is the case made-org/other-lib/8's own", lines[1])
        self.assertEqual(tc.case_lines(["tools/qualify.py"], {}), [])

    def test_case_of(self):
        self.assertEqual(tc.case_of(CASE + "/public/adapters/qualify.py"), "verification/projects/made-org/up-lib/7")
        self.assertIsNone(tc.case_of("verification/projects/earlier-evidence.json"))
        self.assertIsNone(tc.case_of("tools/qualify.py"))
        self.assertEqual(tc.case_of(self.root / CASE / "x.py", self.root), "verification/projects/made-org/up-lib/7")
        self.assertIsNone(tc.case_of(Path("/elsewhere") / CASE / "x.py", self.root))


SHARED_FILES = {
    # Two folders with a module of one name, as jobs/evidence.py and a benchmark's evidence.py are.
    "jobs2/evidence.py": "a = 1\n",
    "jobs2/readiness.py": "import evidence\n",
    "bench/evidence.py": "b = 1\n",
    "tools/test_readiness.py": 'import sys\nsys.path.append("jobs2")\nimport readiness\n',
    "tools/test_bench.py": 'import sys\nfrom pathlib import Path\nsys.path.insert(0, str(Path("lib") / "bench"))\nimport evidence\n',
    "tools/test_unknown.py": "import evidence\n",
    # A file loaded by its path, directly and through a function of the repository's that does it.
    "tools/leaf.py": "c = 1\n",
    "tools/loaded.py": "import leaf\n",
    "tools/test_loads.py": ('import importlib.util\nfrom pathlib import Path\nSCRIPT = Path(__file__).with_name("loaded.py")\n'
                            'spec = importlib.util.spec_from_file_location("loaded", SCRIPT)\n'),
    "tools/records.py": ("import importlib.util\n\n\ndef load(name, path):\n"
                         "    return importlib.util.spec_from_file_location(name, path)\n"),
    "tools/test_wrapper.py": 'import records\nfrom pathlib import Path\nmodule = records.load("x", Path(__file__).parent / "loaded.py")\n',
    # A script a test runs as a command, and a sentence that only mentions it.
    "tools/leaf2.py": "d = 1\n",
    "tools/script.py": "import leaf2\n",
    "tools/test_runs_script.py": 'import subprocess\nimport sys\nsubprocess.run([sys.executable, "tools/script.py"])\n',
    "tools/test_mentions.py": 'MESSAGE = "run tools/script.py to see it"\n',
    # A test file inside a package.
    "pkg/__init__.py": "e = 1\n",
    "pkg/test_inside.py": "f = 1\n",
}


class SharedNames(unittest.TestCase):
    """Which file a name means among several of that name, and the files a test loads or runs by their paths."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for rel, text in SHARED_FILES.items():
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.root / rel).write_text(text)
        self.doc = {"python": [{"file": rel, "name": "T.test", "tier": "unit"} for rel in SHARED_FILES if "/test_" in rel]}

    def chosen(self, *changed):
        return tc.changed_selection(self.root, self.doc, list(changed))[1]

    def test_a_name_means_the_neighbour_or_the_folder_the_file_names_and_every_file_when_neither_shows(self):
        # 2026-12-04: a change to any shared tool chose 93 of 134 test files, because jobs/readiness.py's import of
        # its neighbour evidence.py was also read as an import of a benchmark's evidence.py, and so on.
        self.assertEqual(self.chosen("bench/evidence.py"), {"tools/test_bench.py": "it imports bench/evidence.py",
                                                            "tools/test_unknown.py": "it imports bench/evidence.py"})
        self.assertEqual(self.chosen("jobs2/evidence.py"), {"tools/test_readiness.py": "it imports jobs2/evidence.py",
                                                            "tools/test_unknown.py": "it imports jobs2/evidence.py"})

    def test_a_file_loaded_by_its_path_is_imported_and_so_is_what_it_imports(self):
        # jobs/pipeline.py loads its neighbours by path (records.load): until 2026-12-04 a change to one of them
        # chose the pipeline's tests only where a shared name happened to lead there.
        chosen = self.chosen("tools/leaf.py")
        self.assertEqual(chosen, {"tools/test_loads.py": "it imports tools/leaf.py", "tools/test_wrapper.py": "it imports tools/leaf.py"})
        self.assertEqual(set(self.chosen("tools/loaded.py")), {"tools/test_loads.py", "tools/test_wrapper.py"})

    def test_a_script_a_test_runs_chooses_the_test_for_what_the_script_imports(self):
        self.assertEqual(self.chosen("tools/leaf2.py"),
                         {"tools/test_runs_script.py": "it names tools/script.py, which imports tools/leaf2.py"})
        self.assertEqual(self.chosen("tools/script.py"), {"tools/test_runs_script.py": "it names tools/script.py",
                                                          "tools/test_mentions.py": "it names tools/script.py"})

    def test_a_test_file_in_a_package_imports_the_package(self):
        self.assertEqual(self.chosen("pkg/__init__.py"), {"pkg/test_inside.py": "it imports pkg/__init__.py"})


if __name__ == "__main__":
    unittest.main()
