"""Tests for own_git.py, with made-up repositories in a temporary folder."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from build.checks import own_git  # noqa: E402

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

INNER = '''import os, subprocess, sys, unittest
from build.checks.own_git import setUpModule
class Inner(unittest.TestCase):
    def test_it(self):
        subprocess.run(["git", "init", "-q"], cwd=sys.path[0], check=True)
        subprocess.run(["git", "config", "a.test", "wrote"], cwd=sys.path[0], check=True)
if __name__ == "__main__":
    done = unittest.main(exit=False).result.wasSuccessful()
    sys.exit(not (done and "GIT_DIR" in os.environ))
'''


class OwnGit(unittest.TestCase):
    # guards: esc-07077cb35d9043c282781ceb7b9d35ff
    @cost("tool")
    def test_a_file_started_by_itself_stays_out_of_the_repository_of_git_dir(self):
        top = Path(self.enterContext(tempfile.TemporaryDirectory()))
        decoy, own = top / "decoy", top / "own"
        own.mkdir()
        clean = own_git.without_git()
        subprocess.run(["git", "init", "-q", str(decoy)], env=clean, check=True)
        config = (decoy / ".git/config").read_bytes()
        (own / "inner.py").write_text(INNER)
        root = str(Path(__file__).resolve().parents[2])
        out = subprocess.run([sys.executable, str(own / "inner.py")], env={**clean, "GIT_DIR": str(decoy / ".git"), "PYTHONPATH": root},
                             cwd=top, capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual((decoy / ".git/config").read_bytes(), config)
        self.assertIn("wrote", (own / ".git/config").read_text())


if __name__ == "__main__":
    unittest.main()
