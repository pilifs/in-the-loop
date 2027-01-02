#!/usr/bin/env python3
"""Tests for what `test_costs.py run --changed` chooses, on made-up trees: the test files that a changed file reaches.
A case's helper or record (under `verification/projects/OWNER/REPO/NUMBER/`) is not every file of its name. No test is
run here, only chosen.
Run: python3 lib/tools/test_costs.py run build/checks/test_changed_selection.py"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from build.checks import test_costs as tc  # noqa: E402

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
        expected = {
            CASE + "/public/adapters/test_review.py": f"it imports {helper}",  # through review.py, beside it
            CASE + "/test_case.py": f"it is a test of the case of {helper}",
            "tools/test_fixture.py": f"it names the case of {helper}",
            "tools/test_by_address.py": f"it names the case of {helper}",
        }
        self.assertEqual(self.chosen(helper), expected)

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
        # By taking a name from it and through another module.
        self.assertEqual(self.chosen("tools/project_environment.py"),
                         {"tools/test_environment.py": "it imports tools/project_environment.py",
                          "tools/test_transitive.py": "it imports tools/project_environment.py"})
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


NAMED_FILES = {
    # Guides: one read by its path, one a message points at, the root guide, and a helper that makes one up.
    "tools/test_reads_guide.py": 'GUIDE = "jobs/README.md"\n',
    "tools/test_reads_notes.py": 'from pathlib import Path\nNOTES = Path("llm-dlc") / "operating-notes.md"\n',
    "tools/test_points_at_guides.py": 'HELP = "see jobs/README.md, llm-dlc/operating-notes.md and README.md"\n',
    "tools/test_root_guide.py": 'from pathlib import Path\nGUIDE = Path("..") / "README.md"\n',
    "tools/test_numbers_findings.py": 'PAGE = "verification/findings.md"\n',
    "tools/checkout.py": 'PAGE = "README.md"\nSCRIPT = "tools/script.py"\nRECORD = "data/record.json"\n',
    "tools/test_made_up_checkout.py": "import checkout\n",
    # Examples: every one has an example.json.
    "tools/test_any_example.py": 'FORM = "example.json"\n',
    "tools/test_one_example.py": 'CASE = "060-made-up"\n',
    "tools/script.py": "x = 1\n",
    "tools/test_script.py": 'SCRIPT = "tools/script.py"\n',
}


class DirectNames(unittest.TestCase):
    """What counts as a test's code naming the changed file."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for rel, text in NAMED_FILES.items():
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.root / rel).write_text(text)
        self.doc = {"python": [{"file": rel, "name": "T.test", "tier": "unit"} for rel in NAMED_FILES if "/test_" in rel]}

    def chosen(self, *changed):
        return set(tc.changed_selection(self.root, self.doc, list(changed))[1])

    def test_a_guide_chooses_the_tests_that_read_it_not_those_that_point_at_it_or_read_another(self):
        # 2026-12-21: one line of the root README.md chose 126 of 348 test files, because its name ends the path of
        # every other guide, and CLAUDE.md chose 63 for the messages that send a reader to it.
        self.assertEqual(self.chosen("README.md"), {"tools/test_root_guide.py"})
        self.assertEqual(self.chosen("jobs/README.md"), {"tools/test_reads_guide.py"})
        self.assertEqual(self.chosen("llm-dlc/operating-notes.md"), {"tools/test_reads_notes.py"})
        # A record that dozens of made-up checkouts hold is read by none of them.
        self.assertEqual(self.chosen("verification/findings.md"), set())

    def test_a_guide_edit_and_import_change_are_visible_on_the_next_selection(self):
        test = "tools/test_reads_guide.py"
        self.assertIn(test, self.chosen("jobs/README.md"))
        self.assertNotIn(test, self.chosen("tools/checkout.py"))
        (self.root / test).write_text('import checkout\nGUIDE = "engine/README.md"\n')
        self.assertNotIn(test, self.chosen("jobs/README.md"))
        self.assertIn(test, self.chosen("engine/README.md"))
        self.assertIn(test, self.chosen("tools/checkout.py"))

    def test_an_example_s_file_chooses_the_tests_that_name_the_example(self):
        self.assertEqual(self.chosen("examples/060-made-up/example.json"), {"tools/test_one_example.py"})
        self.assertEqual(self.chosen("examples/061-another/example.json"), set())

    def test_a_file_that_only_a_helper_names_chooses_the_helper_s_tests(self):
        self.assertEqual(self.chosen("tools/script.py"), {"tools/test_script.py", "tools/test_made_up_checkout.py"})
        self.assertEqual(self.chosen("data/record.json"), {"tools/test_made_up_checkout.py"})

    def test_a_file_that_a_moved_helper_names_is_found_behind_its_old_name(self):
        old = '"""Moved to build/made/reading.py. This file keeps the old name working."""\nfrom build.made import reading\n'
        for rel, text in {"build/__init__.py": "", "build/made/__init__.py": "", "build/made/reading.py": 'SCHEMA = "data/made-up-schema.json"\n',
                          "tools/reading.py": old, "tools/test_reading.py": "import reading\n"}.items():
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.root / rel).write_text(text)
        self.doc["python"].append({"file": "tools/test_reading.py", "name": "T.test", "tier": "unit"})
        self.assertEqual(self.chosen("data/made-up-schema.json"), {"tools/test_reading.py"})
        (self.root / "tools/reading.py").write_text(old.replace("Moved to", "Uses"))    # an ordinary helper, whose imports' strings don't count
        self.assertEqual(self.chosen("data/made-up-schema.json"), set())

    # guards: esc-a49cd93aa6bb4e5eab5ff4a1422fd895
    def test_a_name_that_moved_twice_is_followed_to_the_real_module(self):
        forward = '"""Moved to {path}.py. This file keeps the old name working."""\nfrom {package} import reading\n'
        chain = {"tools/reading.py": forward.format(path="factory/made/reading", package="factory.made"), "factory/made/reading.py": forward.format(path="build/made/reading", package="build.made"),
                 "build/made/reading.py": 'from build.made import further\nSCHEMA, PROGRAM = "data/made-up-schema.json", "tools/started.py"\n',
                 "build/made/further.py": 'OTHER = "data/not-for-this-test.json"\n', "tools/started.py": "import worker_behind\n", "tools/worker_behind.py": "",
                 **dict.fromkeys(("factory/__init__.py", "factory/made/__init__.py", "build/__init__.py", "build/made/__init__.py"), ""), "tools/test_reading.py": "import reading\n"}
        for rel, text in chain.items():
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.root / rel).write_text(text)
        self.doc["python"].append({"file": "tools/test_reading.py", "name": "T.test", "tier": "unit"})
        for changed in ("data/made-up-schema.json", "tools/worker_behind.py"):    # a file that the module names, and a module of a program that it names
            self.assertEqual(self.chosen(changed), {"tools/test_reading.py"}, changed)
        self.assertEqual(self.chosen("data/not-for-this-test.json"), set(), "what the real module imports is a step too far, as before the move")
        (self.root / "build/made/reading.py").write_text(forward.format(path="tools/reading", package="tools"))
        self.assertEqual(self.chosen("data/made-up-schema.json"), set(), "names that lead in a circle end the search")

    def test_the_power_cut_guard_is_chosen_for_its_simulator_with_an_empty_and_a_filled_cache(self):
        """Only a program in a string imports the simulator there, so the guard has to name the file."""
        guard = tc.run_evidence.recorded_path(tc.ROOT, "engine/tools/test_power_cut.py")
        folder = Path(guard).parent
        simulator, other = (folder / "power_cut.py").as_posix(), (folder / "unrelated.py").as_posix()
        for rel, text in {guard: (tc.ROOT / guard).read_text(), simulator: "x = 1\n", other: "x = 1\n"}.items():
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.root / rel).write_text(text)
        self.doc["python"].append({"file": guard, "name": "Stop.test", "tier": "tool"})
        kept = self.root / "facts.json"
        with mock.patch.multiple(tc, ROOT=self.root.resolve(), FACTS_KEPT=kept):
            for filled in (False, True):
                with self.subTest(filled=filled):
                    self.assertEqual(kept.exists(), filled)
                    self.assertEqual(self.chosen(simulator), {guard})
                    self.assertEqual(self.chosen(other), set())

    def test_a_deleted_module_chooses_what_still_imports_it_also_through_other_modules(self):
        (self.root / "tools/between.py").write_text("import checkout\n")
        (self.root / "tools/test_unrelated.py").write_text("import between\n")
        self.doc["python"].append({"file": "tools/test_unrelated.py", "name": "T.test", "tier": "unit"})
        (self.root / "tools/checkout.py").unlink()
        self.assertEqual(self.chosen("tools/checkout.py"), {"tools/test_made_up_checkout.py", "tools/test_unrelated.py"})


    def test_records_alone_choose_the_tests_that_read_everything_without_reading_a_source(self):
        always = tc.quick_tests.EVERYWHERE[:2]  # the third isn't there
        for rel, text in {**dict.fromkeys(always, "import checkout\n"), "llm-dlc/decisions/made_up.py": "x = 1\n",
                          "tools/test_of_record.py": "import made_up\n"}.items():
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.root / rel).write_text(text)
        self.doc["python"] += [{"file": rel, "name": "T.test", "tier": "unit"} for rel in (*always, tc.quick_tests.EVERYWHERE[2], "tools/test_of_record.py")]
        records = ["llm-dlc/traces/a.json", "llm-dlc/README.md", "verification/jobs/b.json", "lib/tests/costs.json"]
        chosen = lambda *changed: tc.changed_selection(self.root, self.doc, list(changed))
        with mock.patch.object(tc, "_python_modules") as walk, mock.patch.object(tc.Facts, "of") as read:
            for some in (records[:1], records[1:], records):
                self.assertEqual(chosen(*some), (None, dict.fromkeys(sorted(always), "it reads the whole repository")))
            self.assertEqual(chosen("lib/tests/costs.json"), (None, {}))
            walk.assert_not_called(), read.assert_not_called()
        # Anything else beside them is looked up as before, also a Python file among the records.
        for more, test in (("tools/checkout.py", "tools/test_made_up_checkout.py"), ("llm-dlc/decisions/made_up.py", "tools/test_of_record.py"),
                           ("jobs/README.md", "tools/test_reads_guide.py"), ("tools/test_script.py", "tools/test_script.py")):
            with self.subTest(more):
                self.assertEqual(chosen(*records, more), chosen(more))
                self.assertIn(test, chosen(*records, more)[1])
        link = "verification/results/test_link.py"  # a test file by its name, whatever it leads to
        (self.root / link).parent.mkdir(parents=True, exist_ok=True)
        (self.root / "source.fixture").write_text("")
        (self.root / link).symlink_to(self.root / "source.fixture")
        for registered in (False, True):
            self.doc["python"] += [{"file": link, "name": "T.test", "tier": "unit"}] * registered
            self.assertEqual(chosen(link)[1].get(link), "it changed", registered)


class CampaignInputs(unittest.TestCase):
    """Selection only. Keep the split manifest path and the import between verifier tests."""
    pilot, main, review = (f"factory/test_campaign_{stem}.py" for stem in ("pilot", "evidence", "evidence_review"))
    manifest = "build/orchestration/campaigns/campaign-pilot/pilot-evidence-v1" + ".json"
    records, moved = "factory/campaign_evidence/records/", "build/orchestration/campaigns/campaign_evidence/records/"

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.doc = {"python": [{"file": f, "name": "T.test", "tier": "unit"} for f in (self.pilot, self.main, self.review)]}
        folder = self.root / "factory"
        folder.mkdir()
        (self.root / self.manifest).parent.mkdir(parents=True)
        (self.root / self.manifest).write_bytes((tc.ROOT / self.manifest).read_bytes())
        (self.root / self.pilot).write_text("from factory import campaign_pilot as pilot\n")
        (folder / "campaign_pilot.py").write_text(f"SOURCE = PACKAGE / {Path(self.manifest).name!r}\n")
        (self.root / self.main).write_text("def trace(): pass\n")
        (self.root / self.review).write_text("from factory.test_campaign_evidence import trace\n")

    def chosen(self, *paths):
        return tc.changed_selection(self.root, self.doc, list(paths))[1]

    # guards: esc-1985af9b18b14b2395d8fcd2f5eeabd2
    def test_the_pilot_follows_its_manifest_even_after_a_recording_moves_or_is_deleted(self):
        file = self.root / self.manifest
        manifest = json.loads(file.read_bytes())
        original = manifest["partial"]["file"]
        self.assertEqual(original, self.records + "the-return" + ".json")
        self.assertEqual(set(self.chosen(self.manifest)), {self.pilot})
        self.assertEqual(set(self.chosen("factory/campaign-pilot/" + file.name)), {self.pilot}, "a move names the old place too")
        path = self.root / original
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("invented")
        prior = self.chosen(original)
        self.assertIn(self.pilot, prior)
        self.assertIn(original, prior[self.pilot])
        path.unlink()
        self.assertEqual(self.chosen(original), prior)
        self.assertIn(self.pilot, self.chosen(self.moved + path.name), "the manifest keeps the name of its pin")
        new = "factory/other/" + path.name
        manifest["partial"]["file"] = new
        file.write_text(json.dumps(manifest))
        self.assertEqual(set(self.chosen(new)), {self.pilot})
        self.assertNotIn(self.pilot, self.chosen(original))
        for namesake in (file.name, "other/" + file.name):
            self.assertNotIn(self.pilot, self.chosen(namesake))
        for broken in ("{", "{}", '{"partial":{"file":[]}}'):
            file.write_text(broken)
            self.assertEqual(set(self.chosen(self.manifest)), {self.pilot})
            self.assertNotIn(self.pilot, self.chosen(new))
        file.unlink()
        self.assertEqual(set(self.chosen(self.manifest)), {self.pilot})

    def test_each_retained_recording_and_its_facts_reach_only_their_readers(self):
        from factory.campaign_evidence import audit
        from factory.test_campaign_evidence import trace
        with mock.patch.object(audit, "earlier", return_value=(None, [])) as earlier:
            trace()
        default, = earlier.call_args.args
        self.assertEqual(set(audit.KEPT), set(audit.EXTRACTED))
        self.assertEqual(len(audit.KEPT), 3)
        prior = json.loads((self.root / self.manifest).read_bytes())["partial"]["file"]
        for name in audit.KEPT:
            for suffix in (".json", ".facts.json"):
                path = self.records + name + suffix
                expected = {self.main}
                if name == default:
                    expected.add(self.review)
                if path == prior:
                    expected.add(self.pilot)
                selected = self.chosen(path)
                self.assertEqual(set(selected), expected, path)
                self.assertTrue(all(path in reason for reason in selected.values()))
                self.assertEqual(set(self.chosen(self.moved + name + suffix)), expected, "at its new place")
                for folder in ("factory/campaign_rehearsal/records/", "elsewhere/"):
                    self.assertEqual(self.chosen(folder + name + suffix), {})
        # The exception for a known input must not suppress another test's ordinary name match.
        other = "factory/test_ordinary.py"
        (self.root / other).write_text(f"DATA = {Path(path).name!r}\n")
        self.doc["python"].append({"file": other, "name": "T.test", "tier": "unit"})
        self.assertEqual(set(self.chosen("elsewhere/" + Path(path).name)), {other})
        self.assertEqual(self.chosen(self.main)[self.main], "it changed")
        self.assertIn(self.review, self.chosen(self.main))


class KeptFacts(unittest.TestCase):
    """What parsing a file says is kept by its content, and a damaged cache costs time, never an answer."""

    def test_a_file_is_worked_out_again_when_its_text_changes_and_at_no_other_time(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        page, kept, asked = root / "a.py", root / "cache/facts.json", []
        length = lambda text: asked.append(text) or len(text)
        page.write_text("one")
        facts = tc.Facts()
        self.assertEqual([facts.of(page, "length", length) for _ in range(2)], [3, 3])
        facts.save(kept)
        later = tc.Facts()
        later.load(kept)
        (root / "copy.py").write_text("one")
        self.assertEqual([later.of(page, "length", length), later.of(root / "copy.py", "length", length)], [3, 3])
        self.assertEqual(asked, ["one"])
        page.write_text("four")
        self.assertEqual((later.of(page, "length", length), later.of(page, "other", len)), (4, 4))
        self.assertEqual(asked, ["one", "four"])
        self.assertEqual(later.of(root / "missing.py", "length", length), 0)

    def test_a_damaged_or_foreign_cache_is_ignored_and_a_large_one_keeps_what_was_read(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        page, kept = root / "a.py", root / "facts.json"
        page.write_text("one")
        for content in ("{", "[1]"):
            kept.write_text(content)
            facts = tc.Facts()
            facts.load(kept)
            self.assertEqual(facts.known, {})
            self.assertEqual(facts.of(page, "length", len), 3)
        facts.LIMIT, facts.known["left by another run"] = 1, 7
        facts.save(kept)
        self.assertEqual(list(json.loads(kept.read_bytes())["facts"].values()), [3])
        # Even a parseable cache can be damaged. Never let a changed answer hide a test.
        damaged = json.loads(kept.read_bytes())
        damaged["facts"][next(iter(damaged["facts"]))] = 9
        kept.write_text(json.dumps(damaged))
        later = tc.Facts()
        later.load(kept)
        self.assertEqual(later.of(page, "length", len), 3)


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

    def test_prose_does_not_redirect_a_neighbouring_import_but_an_explicit_path_still_counts(self):
        local = self.root / "sample"
        local.mkdir()
        (local / "evidence.py").touch()
        user = local / "test_report.py"
        self.doc["python"].append(dict(file="sample/test_report.py", name="T.test", tier="unit"))
        user.write_text('import evidence\nMESSAGE = "compare bench results"\n')
        self.assertNotIn("sample/test_report.py", self.chosen("bench/evidence.py"))
        self.assertIn("sample/test_report.py", self.chosen("sample/evidence.py"))
        for path in ("bench", "lib/bench", "python3 bench/run.py"):
            user.write_text(f'import evidence\nSOURCE = {path!r}\n')
            self.assertIn("sample/test_report.py", self.chosen("bench/evidence.py"))

    def test_a_file_loaded_by_its_path_is_imported_and_so_is_what_it_imports(self):
        # jobs/pipeline.py loads its neighbours by path (records.load): until 2026-12-04 a change to one of them
        # chose the pipeline's tests only where a shared name happened to lead there.
        chosen = self.chosen("tools/leaf.py")
        self.assertEqual(chosen, {"tools/test_loads.py": "it imports tools/leaf.py", "tools/test_wrapper.py": "it imports tools/leaf.py"})
        readers = {"tools/test_loads.py", "tools/test_wrapper.py"}
        self.assertEqual(set(self.chosen("tools/loaded.py")), readers)
        (self.root / "tools/loaded.py").unlink()
        self.assertEqual(set(self.chosen("tools/loaded.py")), readers)

    def test_a_script_a_test_runs_chooses_the_test_for_what_the_script_imports(self):
        self.assertEqual(self.chosen("tools/leaf2.py"),
                         {"tools/test_runs_script.py": "it names tools/script.py, which imports tools/leaf2.py"})
        self.assertEqual(self.chosen("tools/script.py"), {"tools/test_runs_script.py": "it names tools/script.py",
                                                          "tools/test_mentions.py": "it names tools/script.py"})
        (self.root / "tools/leaf2.py").unlink()
        self.assertEqual(set(self.chosen("tools/leaf2.py")), {"tools/test_runs_script.py"})

    def test_an_import_that_names_its_package_means_the_module_there_and_no_neighbour_of_that_name(self):
        for n in range(3):
            (self.root / f"pkg{n}/deep").mkdir(parents=True)
            for file, text in (("__init__.py", ""), ("same.py", f"x = {n}\n"), ("deep/__init__.py", ""), ("deep/part.py", "y = 1\n")):
                (self.root / f"pkg{n}" / file).write_text(text)
        (self.root / "pkg0/between.py").write_text("from pkg1.same import x\n")
        test = "pkg0/test_customer.py"
        self.doc["python"] = [{"file": test, "name": "T.test", "tier": "unit"}]
        for line, means in (("from pkg1.same import x", 1), ("import pkg1.same", 1), ("from pkg1 import same", 1), ("import pkg1.same as other", 1),
                            ("from ..pkg1.same import x", 1), ("import between", 1), ("from .same import x", 0), ("from . import same", 0), ("import same", 0)):
            (self.root / test).write_text(line + "\n")
            with self.subTest(line):
                self.assertEqual([self.chosen(f"pkg{n}/same.py") for n in range(3)],
                                 [{test: f"it imports pkg{n}/same.py"} if n == means else {} for n in range(3)])
        (self.root / test).write_text("import nowhere.same\n")  # the repository doesn't have that one: as if only the name were given
        self.assertEqual(set(self.chosen("pkg0/same.py")), {test})
        # Python runs the __init__.py of every package above a module, also for a consumer elsewhere.
        (self.root / test).write_text("from pkg1.deep.part import y\n")
        for package in ("pkg1/__init__.py", "pkg1/deep/__init__.py"):
            self.assertEqual(self.chosen(package), {test: f"it imports {package}"})
        (self.root / "pkg1/__init__.py").unlink()
        self.assertEqual(self.chosen("pkg1/__init__.py"), {test: "it imports pkg1/__init__.py, which is gone"})
        self.assertEqual(self.chosen("pkg2/__init__.py", "pkg2/deep/part.py"), {})

    def test_a_test_file_in_a_package_imports_the_package(self):
        self.assertEqual(self.chosen("pkg/__init__.py"), {"pkg/test_inside.py": "it imports pkg/__init__.py"})
        (self.root / "pkg/__init__.py").unlink()
        self.assertEqual(set(self.chosen("pkg/__init__.py")), {"pkg/test_inside.py"})


if __name__ == "__main__":
    unittest.main()
