"""Who still takes a moved file by its old path (services/rehearse_consumers.py), on made-up trees."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import ROOT  # noqa: E402
from factory.base import layout  # noqa: E402
from factory.services import rehearse_consumers as consumers, rehearse_readers  # noqa: E402
from cost_tier import cost  # noqa: E402

OLD, NEW = "factory/services/", "build/orchestration/pairs/"
MOVED = {OLD + name: NEW + name for name in ("launcher.py", "events.toml", "unit@.service")}


class Left(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def put(self, path, text):
        (self.root / path).parent.mkdir(parents=True, exist_ok=True)
        (self.root / path).write_text(text)

    def test_a_module_that_stays_and_reads_a_declaration_beside_itself_is_named(self):
        for name in MOVED.values():
            self.put(name, "moved")
        self.put(OLD + "launcher.py", rehearse_readers.forward(OLD + "launcher.py", NEW + "launcher.py", "A = 1\n"))
        self.put(OLD + "stays.py", 'KINDS = Path(__file__).with_name("events.toml")\nPROGRAM = Path(__file__).with_name("launcher.py")\n')
        self.put(OLD + "knows.py", f'KINDS = ROOT / "{NEW}events.toml"\nOTHER = "my-events.toml"\n')
        self.assertEqual(consumers.beside(self.root, MOVED), [OLD + "stays.py (it reads events.toml beside itself)"])
        self.put(OLD + "events.toml", "not moved yet")
        self.assertEqual(consumers.beside(self.root, MOVED), [])

    def test_a_command_that_takes_the_file_is_named_and_a_start_is_not(self):
        for line, named in ((f"git show LINE:{OLD}launcher.py > new.py", True), (f"cp {OLD}unit@.service ~/units", True), (f"diff a ~/code/{OLD}events.toml", True),
                            (f"python3 check.py | diff {OLD}launcher.py -", True), (f"python3 check.py --kinds {OLD}events.toml", True),
                            (f"cp {OLD}unit@.* ~/units", True), (f"cp $TOP/{OLD}*.toml there", True), (f"cp {OLD}event?.toml there", True), (f"cp {OLD}[de]vents.toml there", True),
                            (f"cp {OLD}{{events,other}}.toml there", True), (f"ls {OLD}*", True), (f"cp {OLD}other.* there", False), (f"cp {OLD}{{a,b}}.toml there", False),
                            (f"cp {OLD}deeper/*.toml there", False), (f"cp {NEW}*.toml there", False), ("cp factory/*.toml there", False), (f"python3  -B  {OLD}launcher.py", False),
                            (f"python3 {OLD}launcher.py check", False), (f"python3 -I -B $TOP/{OLD}launcher.py", False),
                            (f"cp {NEW}launcher.py there", False), (f"cp {OLD}other.py there", False), (f"cp my{OLD}launcher.py there", False), (f"# {OLD}launcher.py", False)):
            with self.subTest(line):
                self.assertEqual(consumers.commands(f"Text about {OLD}launcher.py\n```sh\n{line}\n```\nafter it cp {OLD}launcher.py x\n", MOVED), [3] if named else [])
                self.assertEqual(consumers.commands(f"#!/bin/sh\n{line}\n", MOVED, script=True), [2] if named else [])

    def test_a_list_that_judges_a_file_otherwise_at_its_new_place_is_named(self):
        self.enterContext(patch.object(sys, "path", [str(ROOT / folder) for folder in (".", "llm-dlc/tools", "jobs", "lib/tools")] + sys.path))

        def judged(moved):    # the rehearsal asks this in a program of its own, in the tree after the move
            said = {"sys": sys, "Path": Path, "asked": moved}
            exec(consumers.JUDGED, said)
            return said["say"]

        self.assertEqual(judged({OLD + "launcher.py": NEW + "launcher.py", "factory/clients/README.md": "build/orchestration/clients/README.md"}), [])
        self.assertEqual(judged({"factory/clients/README.md": "nowhere/deep/README.md", "llm-dlc/tools/metrics.py": "build/nowhere/metrics.py",
                                 "factory/test_borders.py": "build/nowhere/test_borders.py", "a/b/c.txt": "a/b/c.py"}),
                         ["a/b/c.py: the landing's cost estimate has it only now", "nowhere/deep/README.md: the guides searched for callers no longer has it",
                          "build/nowhere/test_borders.py: the tests run for every change no longer has it", "build/nowhere/metrics.py: the landing's session figures no longer has it"])

    # guards: esc-65d3ce3cf46246acb50d3dbf8950615e
    def test_a_guide_that_copies_two_units_by_a_wildcard_is_named(self):
        """As factory/README.md installs the two units of the dark run."""
        names = [name for name in layout.PLANNED if name.rpartition("/")[2].startswith("itl-dark-run.")]
        self.assertEqual(len(names), 2)
        text = "```sh\nmkdir -p ~/.config/systemd/user\ncp factory/services/itl-dark-run.* ~/.config/systemd/user/\n```\n"
        self.assertEqual(consumers.commands(text, names), [3])
        self.assertEqual(consumers.commands(text.replace("```", "~~~"), names), [3])
        self.assertEqual(consumers.commands("```sh\n~~~\n" + text[6:], names), [4])
        for other in ("", "json", "text", "python"):
            self.assertEqual(consumers.commands(text.replace("```sh", "```" + other) + text, names), [7], other)
        self.assertEqual(consumers.commands(text, [*MOVED]), [])

    def test_a_command_is_found_whatever_root_the_files_leave(self):
        helper = "llm-dlc/tools/doctor.py"
        for line, named in ((f"cp {helper} there", True), ("cp ~/code/llm-dlc/tools/doc*.py there", True), (f"python3 {helper}", False), ("cp factory/tools/doctor.py there", False)):
            with self.subTest(line):
                self.assertEqual(consumers.commands(line, {helper: "build/libs/doctor.py"}, script=True), [1] if named else [])

    # guards: esc-af09d320401b47dcbb224ea145ff424f
    def test_a_text_in_quotes_that_changed_with_the_move_is_named(self):
        """As in the dispatcher's bundle list, whose builder writes the count of another program."""
        moved = {"factory/maker.py": "build/orchestration/pairs/maker.py", "factory/helper.py": "build/orchestration/pairs/helper.py"}
        code = ('from pathlib import Path\nROOT = Path(__file__).resolve().parents[1]\nHELPER, CALL = "factory/helper.py", "python3 -m factory.helper"\n'
                'def make(out):\n    out.write_bytes(b"from pathlib import Path\\nROOT = Path(__file__).parents[1]\\n")\n    return f"{out} by factory/maker.py"\n')
        right = (code.replace("resolve().parents[1]", "resolve().parents[3]").replace("factory/helper.py", moved["factory/helper.py"])
                 .replace("factory.helper", "build.orchestration.pairs.helper").replace("factory/maker.py", moved["factory/maker.py"]))
        before, after = self.root / "before", self.root / "after"
        self.put("before/factory/maker.py", code)
        self.put("before/factory/helper.py", "A = 1\n")
        self.put("after/build/orchestration/pairs/helper.py", "A = 1\n")
        for text, line in ((code, None), (right, None), (right.replace("parents[1]", "parents[3]"), 5), (right.replace("python3 -m", "python3 -B -m"), 3),
                           (right.replace("A = 1", "") + 'NEW = "more"\n', 7)):
            with self.subTest(line):
                self.put("after/build/orchestration/pairs/maker.py", text)
                self.assertEqual(consumers.rewritten(before, after, moved),
                                 [f"build/orchestration/pairs/maker.py (text in quotes changed, line {line})"] if line else [])
        self.put("after/build/orchestration/pairs/maker.py", right.replace("python3 -m build.orchestration.pairs.helper", moved["factory/helper.py"]))
        self.assertEqual(len(consumers.rewritten(before, after, moved)), 1, "a lost text")

    # guards: esc-e47194c91f2e174f6a3e853f2bb341be
    def test_a_test_that_names_a_moved_module_as_text_is_listed(self):
        """As the test of the borders that looked up the campaign evidence's records."""
        moved = {"factory/evidence/records.py": "build/orchestration/evidence/records.py"}
        for text, lines in (('known["factory.evidence.records"][0]\n', "1"), ('\nread("factory/evidence/records.py")\nknown["factory.evidence.records"]\nread("factory/evidence/records.py")\n', "2, 3, 4"),
                            ("from factory.evidence import records\n# factory/evidence/records.py\n", None), ('known["build.orchestration.evidence.records"]\n', None),
                            ('known["factory.evidence.records_old"], known["my.factory.evidence.records"]\n', None)):
            with self.subTest(text):
                self.put("factory/test_borders.py", text)
                self.put("factory/borders.py", 'KNOWN = "factory.evidence.records"\n')
                self.assertEqual(consumers.tested(self.root, moved), [f"factory/test_borders.py (look at line {lines}: a moved name as text)"] if lines else [])

    def test_a_function_that_hands_everything_to_python_is_a_start(self):
        """As in the guides of the session release and of the watcher's checkpoint."""
        for last, named in (('env -i HOME="$D" \\\n      PATH=/usr/bin python3 -B "$@"', False), ('python3 "$@"', False), ('cp "$@" there', True), ('python3 check.py; cat "$@"', True)):
            with self.subTest(last):
                text = f"```sh\ntrial() {{\n  {last}\n}}\ntest \"$(trial {OLD}launcher.py list)\" = '[]'\ntrial {OLD}events.toml\ncat {OLD}launcher.py\n```\n"
                first = text.splitlines().index(f"test \"$(trial {OLD}launcher.py list)\" = '[]'") + 1
                self.assertEqual(consumers.commands(text, MOVED), [first, first + 1, first + 2] if named else [first + 1, first + 2])

    @cost("tool")
    def test_the_guides_of_the_revision_count_and_records_do_not(self):
        command = f"```sh\ncp {OLD}launcher.py there\n```\n"
        for path in ("factory/guide.md", "llm-dlc/loops/old-results.md", "verification/README.md"):
            self.put(path, command)
        self.put("run.sh", f"cat {OLD}events.toml\n")
        for path in MOVED:
            self.put(path, "here")
        for args in (("init", "-q"), ("add", "-A"), ("-c", "user.name=x", "-c", "user.email=x@example.invalid", "commit", "-qm", "all")):
            subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)
        self.put("factory/guide.md", "changed later")
        found = consumers.left(self.root, self.root, "HEAD", MOVED)
        self.assertEqual([row.partition(" (")[0] for row in found], ["factory/guide.md", "run.sh"])
        self.assertIn("old path: 2)", found[0])
        with self.assertRaises(ValueError):
            consumers.left(self.root, self.root, "nowhere", MOVED)


class Claims(unittest.TestCase):
    # guards: esc-7d6e47a0a2969d6ccbc59428d1df728f
    def test_a_strategy_that_names_a_moved_rule_by_its_old_path_is_named(self):
        """As the strategies of the dispatcher's bundle list and of the campaign evidence did."""
        moved = {"factory/bundle.py": "build/orchestration/pairs/bundle.py", "factory/test_bundle.py": "build/orchestration/pairs/test_bundle.py"}
        folder = "llm-dlc/regressions/"
        rows = [("strategies/a.json", "factory/bundle.py"), ("strategies/a.json", "factory/test_bundle.py"), ("strategies/b.json", "build/orchestration/pairs/bundle.py"),
                ("strategies/b.json", "factory/other_bundle.py"), ("strategies/b.json", "factory/bundle.pyx"), ("esc-1.json", "factory/test_bundle.py")]
        said = "".join(f"HEAD:{folder}{path}\0\"{file}::\n" for path, file in rows)

        def git(command, **_):
            self.assertEqual(command[-3:], ["HEAD", "--", "llm-dlc/regressions"])
            return subprocess.CompletedProcess(command, code, said if code == 0 else "", "")

        for code, strategies, records in ((0, 2, 1), (1, 0, 0), (128, None, None)):
            with self.subTest(code), patch.object(consumers.subprocess, "run", git):
                if strategies is None:
                    self.assertRaises(ValueError, consumers.claims, "here", "HEAD", moved)
                    continue
                named, kept = consumers.claims("here", "HEAD", moved)
                self.assertEqual((len(named), len(kept)), (strategies, records))
                if named:
                    self.assertEqual(named[0], folder + "strategies/a.json (it names factory/bundle.py, give build/orchestration/pairs/bundle.py)")
                    self.assertTrue(kept[0].startswith(folder + "esc-1.json (it keeps factory/test_bundle.py"))

    @cost("tool")
    def test_it_reads_the_revision_and_not_the_folder(self):
        with tempfile.TemporaryDirectory() as root:
            file = Path(root) / "llm-dlc/regressions/strategies/one.json"
            file.parent.mkdir(parents=True)
            file.write_text('{"rule": "factory/bundle.py::members",\n "tests": ["factory/test_x.py::A.b"], "claim": "factory/bundle.py is read"}\n')
            for args in (("init", "-q"), ("add", "-A"), ("-c", "user.name=x", "-c", "user.email=x@example.invalid", "commit", "-qm", "all")):
                subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)
            file.write_text("{}")
            named, kept = consumers.claims(root, "HEAD", {"factory/bundle.py": "build/bundle.py"})
            self.assertEqual((named, kept), (["llm-dlc/regressions/strategies/one.json (it names factory/bundle.py, give build/bundle.py)"], []))


if __name__ == "__main__":
    unittest.main()
