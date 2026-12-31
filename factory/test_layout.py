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
from factory.base import layout, own_code  # noqa: E402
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
        self.assertEqual(len(set(moves.values())), len(moves), "two files get one place")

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
        self.assertEqual(layout.places("factory/briefs/run_record.py")[:2], ("factory/briefs/run_record.py", "build/orchestration/queue/run_record.py"))
        self.assertEqual(layout.places("verification/jobs/2026/a.json"), ("verification/jobs/2026/a.json",))
        self.assertFalse(layout.PLANNED.keys() & layout.SPLIT.keys())


class LongRunning(unittest.TestCase):
    """The old code and the code that takes over each list their files. A file that only one of them lists stops the handover."""

    def test_the_queue_and_the_runner_list_their_files_at_every_place(self):
        from factory.briefs import brief_queue
        import pipeline
        for parts in (brief_queue.OWN_CODE, pipeline.CODE_PARTS):
            names = [path.relative_to(ROOT).as_posix() for path in own_code.files(ROOT, parts)]
            self.assertGreater(len(names), 50)
            self.assertEqual([place for name in names for place in layout.places(name) if not own_code.belongs(place, parts)], [])
        self.assertFalse(own_code.belongs("build/jobs/test_pipeline.py", pipeline.CODE_PARTS))
        self.assertFalse(own_code.belongs("build/landing/landing.py", pipeline.CODE_PARTS))    # the queue's, not the runner's

    def test_the_writer_service_watches_every_place_outside_the_projects(self):
        from factory.services import watcher_gate_paths, writer_service
        folders = [path for path in (*layout.PLANNED, *layout.SPLIT) if watcher_gate_paths.under(path, writer_service.FOLDERS)
                   and path != "factory/deprecations"]    # rules, no code: the service never read them
        self.assertGreater(len(folders), 8)
        for folder in (*folders, "jobs/workloads"):
            for place in layout.places(folder):
                if not place.startswith("projects/"):
                    self.assertTrue(watcher_gate_paths.under(place, writer_service.FOLDERS), place)
        for path in ("planning/accepted/a.md", "planning/inbox/auto/a.md", "build/jobs/pipeline.py", "build/checks/replay.py",
                     "build/checks/deprecations/a.json", "core/engine/python/itl_work.py", "build/landing/new.py"):
            self.assertIsNotNone(watcher_gate_paths.reason(path, [("000000", "100644")], []), path)

    @cost("tool")
    def test_the_writer_service_asks_for_a_restart_over_a_move_and_misses_no_required_file(self):
        from factory.landing.commit_writer import WriterError
        from factory.services import writer_service
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def git(*args):
                return subprocess.run(["git", "-C", tmp, "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                                      check=True, capture_output=True).stdout

            def commit():
                git("add", "-A")
                git("commit", "-qm", "one")
                return writer_service.code(authority)

            class authority:
                call = staticmethod(git)
                ref = staticmethod(lambda _: git("rev-parse", "HEAD").decode().strip())
            authority.root = root
            for name in writer_service.REQUIRED:
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(name)
            git("init", "-q")
            before, admitted = commit()
            self.assertEqual(before, admitted)
            (root / "build/jobs").mkdir(parents=True)
            moved = (root / "jobs/pipeline.py").rename(root / "build/jobs/pipeline.py")
            self.assertNotEqual(*writer_service.code(authority))    # under way, not landed yet
            after, admitted = commit()
            self.assertEqual(after, admitted)
            self.assertNotEqual(before, after)
            moved.write_text("edited")
            self.assertNotEqual(*writer_service.code(authority))
            moved.unlink()
            with self.assertRaisesRegex(WriterError, "incomplete"):
                commit()


class Rehearsal(unittest.TestCase):
    def test_a_whole_folder_of_this_checkout_can_move_and_the_answer_names_what_stops_it(self):
        from factory.services import rehearse_move
        said = rehearse_move.rehearse("factory/operational", "HEAD")
        self.assertTrue(said["ok"], said["checks"])
        self.assertGreater(said["names"], 20)
        self.assertTrue(any(line.startswith("factory/operational/revision.py") for line in said["byHand"]))
        with self.assertRaisesRegex(ValueError, "no whole-folder move"):
            rehearse_move.rehearse("factory/briefs", "HEAD")


if __name__ == "__main__":
    unittest.main()
