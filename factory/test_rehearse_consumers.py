"""Who still takes a moved file by its old path (services/rehearse_consumers.py), on made-up trees."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import ROOT  # noqa: E402
from factory.services import rehearse_consumers as consumers, rehearse_move, rehearse_readers  # noqa: E402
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
                            (f"python3 {OLD}launcher.py check", False), (f"python3 -I -B $TOP/{OLD}launcher.py", False),
                            (f"cp {NEW}launcher.py there", False), (f"cp {OLD}other.py there", False), (f"cp my{OLD}launcher.py there", False), (f"# {OLD}launcher.py", False)):
            with self.subTest(line):
                self.assertEqual(consumers.commands(f"Text about {OLD}launcher.py\n```sh\n{line}\n```\nafter it cp {OLD}launcher.py x\n", MOVED), [3] if named else [])
                self.assertEqual(consumers.commands(f"#!/bin/sh\n{line}\n", MOVED, script=True), [2] if named else [])

    def test_a_list_that_judges_a_file_otherwise_at_its_new_place_is_named(self):
        def judged(moved):
            return rehearse_move.ask(ROOT, self.root, consumers.JUDGED, moved)

        self.assertEqual(judged({OLD + "launcher.py": NEW + "launcher.py", "factory/clients/README.md": "build/orchestration/clients/README.md"}), [])
        self.assertEqual(judged({"factory/clients/README.md": "build/nowhere/deep/README.md", "llm-dlc/tools/metrics.py": "build/nowhere/metrics.py",
                                 "factory/test_borders.py": "build/nowhere/test_borders.py", "a/b/c.txt": "a/b/c.py"}),
                         ["a/b/c.py: the landing's cost estimate has it only now", "build/nowhere/deep/README.md: the guides searched for callers no longer has it",
                          "build/nowhere/test_borders.py: the tests run for every change no longer has it", "build/nowhere/metrics.py: the landing's session figures no longer has it"])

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


if __name__ == "__main__":
    unittest.main()
