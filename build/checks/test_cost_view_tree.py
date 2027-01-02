"""Run the private test-cost reader on an old Git tree with a changed checkout."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from build.checks.cost_tier import cost  # noqa: E402
from build.checks.cost_view_tree import pinned  # noqa: E402


class CostViewTree(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.root, self.cache = base / "checkout", base / "cache"
        root = self.root
        root.mkdir()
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
        self.git, self.script, self.expected = git, script, expected
        self.tree, self.commit = tree, commit

    @cost("tool")
    def test_pinned_regular_inputs_are_data_in_an_isolated_folder(self):
        root, git, script, expected = self.root, self.git, self.script, self.expected
        tree, commit = self.tree, self.commit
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

    def pin(self, revision="past", stats=None):
        return pinned(self.root, revision, cache=self.cache, stats=stats)

    @cost("tool")
    def test_reuse_checks_contents_and_handles_a_file_becoming_a_directory(self):
        stats = {}
        count, size = len(self.expected), sum(len(data) for data in self.expected.values())
        with self.pin(stats=stats) as (folder, _, _):
            self.assertEqual(stats, dict(files=count, reused=0, copied=count, removed=0, bytesCopied=size, bytesChecked=0))
            with self.assertRaisesRegex(ValueError, "another test-cost comparison"), self.pin():
                self.fail("a second reader could replace the first reader's tree")
        with self.pin(stats=stats):
            self.assertEqual(stats, dict(files=count, reused=count, copied=0, removed=0, bytesCopied=0, bytesChecked=size))
        changed = folder / "lib/src/lib.rs"
        before = changed.stat()
        changed.write_text("bad")
        os.utime(changed, ns=(before.st_atime_ns, before.st_mtime_ns))
        (folder / self.script).unlink()
        with self.pin(stats=stats):
            self.assertEqual(stats["copied"], 2)
            self.assertEqual(changed.read_text(), "old")
            self.assertTrue((folder / self.script).stat().st_mode & 0o100)

        name = "examples/tools/helpers.py"
        path = self.root / name
        path.unlink()
        path.mkdir()
        (path / "test_nested.py").write_text("new")
        (self.root / "lib/src/lib.rs").write_text("now")
        self.git("add", "-A")
        new = self.git("commit-tree", self.git("write-tree"), "-m", "Directory")
        with self.pin(new, stats):
            self.assertEqual((stats["removed"], stats["copied"], stats["reused"]), (1, 2, count - 2))
            self.assertEqual(changed.read_text(), "now")
            self.assertEqual((folder / name / "test_nested.py").read_text(), "new")
        with self.pin(stats=stats):
            self.assertEqual((stats["removed"], stats["copied"]), (1, 2))
            self.assertEqual((folder / name).read_text(), "tools")

    @cost("tool")
    def test_killed_reader_leaves_one_repairable_tree_and_unowned_paths_are_preserved(self):
        code = """
from pathlib import Path
import os, sys
sys.path.insert(0, sys.argv[1])
from build.checks.cost_view_tree import pinned
with pinned(Path(sys.argv[2]), "past", cache=Path(sys.argv[3])) as (folder, _, _):
    (folder / "lib/src/lib.rs").write_bytes(b"")
    os._exit(37)
"""
        args = [sys.executable, "-B", "-c", code, ROOT, self.root, self.cache]
        self.assertEqual(subprocess.run(args, timeout=8).returncode, 37)
        stats = {}
        with self.pin(stats=stats) as (folder, _, _):
            self.assertEqual((stats["copied"], stats["reused"]), (1, len(self.expected) - 1))
            self.assertEqual((folder / "lib/src/lib.rs").read_text(), "old")
        self.assertEqual(list(self.cache.iterdir()), [folder.parent])

        name = "examples"
        outside = self.root.parent / "outside"
        (folder / name).rename(outside)
        (folder / name).symlink_to(outside)
        (self.root / name / "tools/helpers.py").unlink()
        self.git("add", "-A")
        fewer = self.git("commit-tree", self.git("write-tree"), "-m", "Fewer")
        with self.assertRaises(ValueError), self.pin(fewer):
            self.fail("followed a symlink while removing obsolete inputs")
        self.assertEqual((outside / "tools/helpers.py").read_text(), "tools")
        (folder / name).unlink()
        outside.rename(folder / name)
        foreign = folder / "notes"
        foreign.write_text("mine")
        with self.assertRaisesRegex(ValueError, "unregistered"), self.pin(fewer):
            self.fail("accepted unknown files")
        self.assertEqual(foreign.read_text(), "mine")
        self.assertTrue((folder / name / "tools/helpers.py").is_file())
        foreign.unlink()
        os.link(folder / self.script, outside)
        with self.assertRaises(ValueError), self.pin():
            self.fail("accepted a hardlink")
        self.assertEqual(outside.read_text(), self.expected[self.script])
        outside.unlink()
        self.cache.chmod(0o755)
        with self.assertRaises(ValueError), self.pin():
            self.fail("used an unsafe cache")


if __name__ == "__main__":
    unittest.main()
