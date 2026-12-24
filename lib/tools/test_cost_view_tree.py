"""Run the private test-cost reader on an old Git tree with a changed checkout."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cost_tier import cost
from cost_view_tree import pinned
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class CostViewTree(unittest.TestCase):
    @cost("tool")
    def test_pinned_regular_inputs_are_data_in_an_isolated_folder(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        env = dict(PATH=os.defpath, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)

        def git(*args):
            return subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args],
                                  cwd=root, env=env, check=True, capture_output=True, text=True).stdout.strip()

        git("init", "-q", "--template=")
        script = "lib/tools/test_costs.py"
        expected = {script: "raise RuntimeError('historical code ran')\n", "lib/src/lib.rs": "old",
                    "verification/test-costs/baseline.json.gz": "fixture", "engine/cli/tests/example.rs": "cli",
                    "examples/tools/helpers.py": "tools", "factory/with space.py": "module"}
        for name, data in {**expected, "examples/123/test_case.py": "", "verification/jobs/job.py": "",
                           "verification/results/test_result.py": "", "engine/target/src/generated.rs": ""}.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(data)
        (root / script).chmod(0o755)
        (root / "alias.py").symlink_to(script)
        git("add", "-A")
        tree = git("write-tree")
        commit = git("commit-tree", tree, "-m", "Fixture")
        git("update-ref", "refs/heads/past", commit)
        (root / "lib/src/lib.rs").write_text("new")
        git("add", "-A")
        later = git("commit-tree", git("write-tree"), "-p", commit, "-m", "Changed")
        git("update-ref", "HEAD", later)
        git("replace", commit, later)
        (root / script).write_text("uncommitted")
        before = git("status", "--porcelain")
        with pinned(root, "refs/heads/past") as (folder, revision, source):
            self.assertEqual((revision, source), (commit, tree))
            self.assertFalse(folder.is_relative_to(root))
            self.assertEqual({p.relative_to(folder).as_posix(): p.read_text() for p in folder.rglob("*") if p.is_file()}, expected)
            self.assertTrue((folder / script).stat().st_mode & 0o100)
            (folder / script).write_text("scratch")
        self.assertFalse(folder.exists())
        self.assertEqual((root / script).read_text(), "uncommitted")
        self.assertEqual(git("status", "--porcelain"), before)
        self.assertEqual(git("rev-parse", "HEAD"), later)


if __name__ == "__main__":
    unittest.main()
