#!/usr/bin/env python3
"""A case's own helpers are loaded by path, and an import by a name several files carry is refused before a review
job measures (case_helpers.py).

In process, on made-up files, and read-only on this checkout: the recorded cases' helpers are a control (none of
them is refused), and jsoup #2615's adapter as its second review job ran it is the case the rule is for.

    python3 llm-dlc/tools/test_case_helpers.py
"""
import shutil
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "jobs"))
import case_helpers  # noqa: E402

# The first lines of jsoup #2615's adapter at the commit of its second review job (27232e06b759), which failed with
# "cannot import name 'trace' from 'measure' (.../llm-dlc/tools/measure.py)" after its measurements had run.
AS_IT_FAILED = '''import os
from pathlib import Path
import sys
import tempfile

ROOT = Path.cwd()
CASE = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "llm-dlc/tools"), str(ROOT / "jobs"),
                str(ROOT / "verification/experiments/java-pr-fast-follow")]

import classpath
from measure import trace
from project_evidence import load, write
from project_worker import rebuilt
'''
CASE = "verification/projects/made/up/7/" + "a" * 40 + "-" + "b" * 40


def put(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


class Checkout(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="case-helpers-test-")).resolve()
        self.addCleanup(shutil.rmtree, self.root, True)
        self.case = self.root / CASE
        put(self.root / "llm-dlc/tools/measure.py", "def spent():\n    return 'the tools folder'\n")
        put(self.root / "llm-dlc/tools/project_evidence.py", "def load(path):\n    return path\n")
        put(self.root / "verification/experiments/follow/measure.py", "def trace():\n    return 'the experiment'\n")
        # Another case's file of the same name is that case's own, and a record is nobody's code.
        put(self.root / "verification/projects/other/case/1/x-y/public/adapter/project_evidence.py", "")
        put(self.root / "verification/results/2026/12/04/job/outputs/project_evidence.py", "")


class LoadingByPath(Checkout):
    def test_two_files_of_one_name_are_two_modules_and_the_path_is_left_alone(self):
        before, known = list(sys.path), set(sys.modules)
        tools = case_helpers.load(self.root / "llm-dlc/tools/measure.py")
        follow = case_helpers.load(self.root / "verification/experiments/follow/measure.py")
        self.assertEqual((tools.spent(), follow.trace()), ("the tools folder", "the experiment"))
        self.assertFalse(hasattr(tools, "trace"))
        self.assertEqual(sys.path, before)
        added = set(sys.modules) - known
        self.addCleanup(lambda: [sys.modules.pop(name, None) for name in added])
        self.assertNotIn("measure", added)                      # nothing a plain `import measure` would then find
        self.assertEqual(len(added), 2)
        self.assertTrue(all(name.startswith("itl_by_path_") and name.endswith("_measure") for name in added))
        self.assertIs(case_helpers.load(self.root / "llm-dlc/tools/measure.py"), tools)   # one file, one module

    def test_the_old_name_of_a_moved_helper_gives_the_moved_module(self):
        known = set(sys.modules)
        self.addCleanup(lambda: [sys.modules.pop(name, None) for name in set(sys.modules) - known])
        old = put(self.root / "jobs/reading.py", "import sys, types\nmoved = types.ModuleType('moved')\nmoved.answer = 7\nsys.modules[__name__] = moved\n")
        self.assertEqual(case_helpers.load(old).answer, 7)

    def test_a_helper_that_fails_to_load_leaves_nothing_behind_and_a_missing_one_is_said(self):
        known = set(sys.modules)
        with self.assertRaises(ZeroDivisionError):
            case_helpers.load(put(self.root / "broken.py", "1 / 0\n"))
        self.assertEqual(set(sys.modules), known)
        with self.assertRaisesRegex(case_helpers.Problem, "no helper at"):
            case_helpers.load(self.root / "nowhere.py")


class ImportsByName(Checkout):
    def test_an_import_of_a_name_two_files_carry_is_refused_with_both_files_and_the_way_out(self):
        put(self.case / "public/adapters/qualify.py", "import sys\nfrom measure import trace\nfrom project_evidence import load\n")
        problem, = case_helpers.ambiguous(self.root, self.case)
        self.assertIn(f"{CASE}/public/adapters/qualify.py:2 imports `measure` by name, and 2 files of this checkout carry that name", problem)
        self.assertIn("llm-dlc/tools/measure.py, verification/experiments/follow/measure.py", problem)
        self.assertIn("case_helpers.load(", problem)
        with self.assertRaisesRegex(case_helpers.Problem, "loaded by path") as raised:
            case_helpers.refuse_ambiguous(self.root, self.case)
        self.assertIsInstance(raised.exception, ValueError)     # what the worker records as an attempt's blocker

    def test_the_same_adapter_loading_by_path_is_accepted(self):
        put(self.case / "public/adapters/qualify.py",
            "import runpy, sys\nimport case_helpers\nfrom project_evidence import load\n"
            "trace = case_helpers.load('verification/experiments/follow/measure.py').trace\n")
        put(self.root / "llm-dlc/tools/case_helpers.py", "")
        self.assertEqual(case_helpers.ambiguous(self.root, self.case), [])

    def test_a_helper_of_the_cases_own_folder_imported_by_name_is_refused(self):
        put(self.case / "public/adapters/readback.py", "def read():\n    return 1\n")
        put(self.case / "public/adapters/qualify.py", "from readback import read\n")
        problem, = case_helpers.ambiguous(self.root, self.case)
        self.assertIn("imports the case's own helper `readback` by name", problem)

    def test_a_case_file_named_as_a_standard_library_module_is_refused_though_the_case_loads_it_by_path(self):
        # A script run as `python3 .../public/adapters/qualify.py` has its folder first on sys.path, ahead of the
        # standard library: `collections.py` beside it is what `import collections` then gets, in the script and in
        # every shared tool it imports. The case follows the rule (it loads its helper by path) and still fails.
        put(self.case / "public/adapters/collections.py", "X = 1\n")
        put(self.case / "public/logging.py", "def trace():\n    return 'the case\\'s own'\n")
        put(self.case / "public/adapters/qualify.py", "import case_helpers\nfrom collections import deque\n"
                                                      "helper = case_helpers.load('PATH/collections.py')\n")
        put(self.root / "llm-dlc/tools/case_helpers.py", "")
        problems = case_helpers.ambiguous(self.root, self.case)
        self.assertEqual(len(problems), 2)
        self.assertIn(f"{CASE}/public/adapters/collections.py has the name of the standard library's module `collections`", problems[0])
        self.assertIn("public/logging.py has the name of the standard library's module `logging`", problems[1])
        self.assertIn("Give the file another name", problems[0])
        # Under another name the same helper, loaded by path, is accepted.
        (self.case / "public/adapters/collections.py").rename(self.case / "public/adapters/collected.py")
        (self.case / "public/logging.py").rename(self.case / "public/traces.py")
        self.assertEqual(case_helpers.ambiguous(self.root, self.case), [])

    def test_records_other_cases_and_further_assessments_are_not_the_cases_code(self):
        put(self.case / "runs/job/qualify.py", "from measure import trace\n")
        put(self.case / "assessments/again-1/public/adapter/qualify.py", "from measure import trace\n")
        put(self.case / "public/adapters/qualify.py", "from project_evidence import load\n")
        self.assertEqual(case_helpers.ambiguous(self.root, self.case), [])
        # The further assessment is a case of its own, and is refused as one.
        self.assertEqual(len(case_helpers.ambiguous(self.root, self.case / "assessments/again-1")), 1)

    def test_a_file_that_is_not_python_is_said(self):
        put(self.case / "public/adapters/qualify.py", "def (:\n")
        problem, = case_helpers.ambiguous(self.root, self.case)
        self.assertIn("cannot be read as Python", problem)


class ThisCheckout(unittest.TestCase):
    """Read-only on the checkout the test is in."""

    def test_no_recorded_cases_helper_is_refused(self):
        # A case is a folder with a comparison of its own: the pinned pair's, or a further assessment's.
        cases = sorted({p.parent for p in (ROOT / "verification/projects").rglob("comparison.json")
                        if p.parent.name != "public" and "runs" not in p.parts})
        shared = case_helpers.shared_modules(ROOT)
        helpers = {p for case in cases for p in case_helpers.case_files(case)}
        self.assertGreaterEqual(len(helpers), 10)                # the control has something to say
        refused = {str(case.relative_to(ROOT)): problems for case in cases
                   if (problems := case_helpers.ambiguous(ROOT, case, shared))}
        self.assertEqual(refused, {})

    def test_the_adapter_as_jsoup_2615s_second_review_job_ran_it_is_refused(self):
        self.assertGreater(len(case_helpers.shared_modules(ROOT).get("measure", [])), 1)
        with tempfile.TemporaryDirectory(prefix="case-helpers-test-") as tmp:
            put(Path(tmp) / "public/adapters/qualify.py", AS_IT_FAILED)
            problems = case_helpers.ambiguous(ROOT, Path(tmp))
        self.assertEqual(len(problems), 1)                       # `classpath`, `project_evidence`, `project_worker`: one file each
        self.assertIn("qualify.py:12 imports `measure` by name", problems[0])
        self.assertIn("llm-dlc/tools/measure.py", problems[0])

    def test_the_review_jobs_manifest_is_not_written_for_a_case_that_would_be_refused(self):
        import project_evidence
        import project_pr
        root = Path(tempfile.mkdtemp(prefix="case-helpers-test-")).resolve()
        self.addCleanup(shutil.rmtree, root, True)
        pair = {"url": "https://github.com/made/up/pull/7", "before": "a" * 40, "after": "b" * 40, "kind": "landed",
                "entry": "pr-made-up-7", "submittedAt": "2026-12-04T00:00:00Z"}
        directory = root / project_pr.folder(pair)
        project_evidence.write(directory / "handoff.json", {"tasks": [{"task": "built", "receiptKey": "prepared", "job": "j"}]})
        plan = {"summary": "made up", "route": {"kind": "public-comparison", "setupTask": "built"}, "claims": []}
        put(root / "llm-dlc/tools/measure.py", "")
        put(root / "verification/experiments/follow/measure.py", "")
        adapter = put(directory / "public/adapters/qualify.py", "from measure import trace\n")

        def manifest():
            with unittest.mock.patch.object(project_evidence, "registered_plan", return_value=plan), \
                    unittest.mock.patch.object(project_evidence.project_routing, "checked", return_value=None), \
                    unittest.mock.patch.object(project_evidence, "work_key", return_value="k" * 64):
                return project_evidence.job_manifest(root, pair)
        with self.assertRaisesRegex(project_pr.Problem, "imports `measure` by name"):
            manifest()
        adapter.write_text("import runpy\n")
        self.assertEqual(manifest()["rows"][0]["row"], "review")


if __name__ == "__main__":
    unittest.main()
