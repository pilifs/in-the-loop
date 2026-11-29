"""Where replay.py puts the build's temporary tree: TMPDIR unless it is under /tmp, else the cache's tmp/."""
import importlib.util
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("s48_maven_war_replay", HERE / "replay.py")
replay = importlib.util.module_from_spec(spec)
spec.loader.exec_module(replay)

CACHE = Path("/made-up/view/spring-boot-pr-links-s01-s50")


class TempFolder(unittest.TestCase):
    def test_a_job_s_own_work_tree_is_taken_as_given(self):
        # The door-online run's first consumer (2026-11-29): TMPDIR="$PWD/tmp" in its attempt's work tree, outside
        # ~/.cache/in-the-loop, was sent to the readiness view's tmp/, which is read-only and not there.
        work = "/made-up/verification/.state/attempts/a-job/001/work/tmp"
        self.assertEqual(replay.temp_folder(work, CACHE), Path(work))

    def test_a_folder_under_the_machine_s_cache_is_taken_as_given(self):
        given = str(Path.home() / ".cache/in-the-loop/tmp/made-up")
        self.assertEqual(replay.temp_folder(given, CACHE), Path(given))

    def test_tmp_which_is_memory_here_falls_back_to_the_cache(self):
        self.assertEqual(replay.temp_folder("/tmp", CACHE), CACHE / "tmp")
        self.assertEqual(replay.temp_folder("/tmp/made-up", CACHE), CACHE / "tmp")

    def test_no_tmpdir_falls_back_to_the_cache(self):
        self.assertEqual(replay.temp_folder(None, CACHE), CACHE / "tmp")
        self.assertEqual(replay.temp_folder("", CACHE), CACHE / "tmp")


if __name__ == "__main__":
    unittest.main()
