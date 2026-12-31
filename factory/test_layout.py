"""Both layouts of the restructure, before anything moves (base/layout.py)."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from factory.base import layout  # noqa: E402
from cost_tier import cost  # noqa: E402


class Ignores(unittest.TestCase):
    def setUp(self):
        # Only the rules of this checkout. The machine's own excludes must not decide.
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
        subprocess.run(["git", "init", "-q", str(self.root)], check=True, env=self.env)
        shutil.copy(ROOT / ".gitignore", self.root)

    def ignored(self, paths):
        said = subprocess.run(["git", "check-ignore", "--no-index", "-z", "--stdin"], cwd=self.root, env=self.env,
                              input="\0".join(paths).encode(), capture_output=True)
        self.assertIn(said.returncode, (0, 1), said.stderr)
        return set(filter(None, said.stdout.decode().split("\0")))

    @cost("tool")
    def test_every_tracked_file_is_as_visible_at_its_planned_place(self):
        listed = subprocess.check_output(["git", "ls-tree", "-rz", "--name-only", "HEAD"], cwd=ROOT).decode().split("\0")
        moves = {path: place for path in listed if (place := layout.planned(path))}
        self.assertGreater(len(moves), 10_000)
        hidden = self.ignored([*moves, *moves.values()])
        self.assertEqual([place for path, place in moves.items() if (path in hidden) != (place in hidden)][:20], [])

    @cost("tool")
    def test_private_notes_and_outputs_stay_out_and_the_source_folder_is_no_output(self):
        for old in ("briefs/inbox/note.md", "briefs/inbox/manual/draft.md", "briefs/artifacts/.pending-1/file",
                    "examples/.checkpoints/kept", "jobs/build/out", "engine/target/debug/itl", "factory/base/__pycache__/a.pyc"):
            self.assertEqual(self.ignored([old, layout.planned(old)]), {old, layout.planned(old)})
        # A build tool that writes to the root folder leaves nothing to track.
        outputs = {"build/classes/A.txt", "build/reports/tests.html", "build/tmp/x"}
        self.assertEqual(self.ignored(outputs), outputs)
        # prune_workspaces asks about the folder itself, and looks no further for lost work in an ignored one.
        (self.root / "build/jobs").mkdir(parents=True)
        self.assertEqual(self.ignored(["build/", "build/jobs/", "build/jobs/build/"]), {"build/jobs/build/"})

    @cost("tool")
    def test_the_planned_roots_are_no_strays(self):
        from factory.older.sync_commands import check
        for name in (*layout.ROOTS, "stray"):
            (self.root / name).mkdir()
        self.assertEqual([line.split("`")[1] for line in check.stray_root_folders(self.root)], ["stray/"])


class Places(unittest.TestCase):
    def test_the_nearest_folder_decides_and_each_place_is_used_once(self):
        self.assertEqual(layout.planned("lib/tools/replay.py"), "build/checks/replay.py")
        self.assertEqual(layout.planned("lib/src/lib.rs"), "projects/java-proof-workflow/jvmcontract/src/lib.rs")
        self.assertIsNone(layout.planned("library/x.py"))
        self.assertIsNone(layout.planned("factory/briefs/run_record.py"))
        self.assertEqual(len(set(layout.PLANNED.values())), len(layout.PLANNED))


if __name__ == "__main__":
    unittest.main()
