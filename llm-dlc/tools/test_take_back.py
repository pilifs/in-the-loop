"""Taking back one workspace leaves the Git entry of every other one, also of those that are out of sight.

On 2 January 2027 a preview in a sandbox removed the entries of nearly all workspaces. Each repository here is made up and thrown away.
A folder is out of sight when it is moved away for a moment, so no sandbox is needed."""
import contextlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from factory.landing import writer_commit
import run_common

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "lib/tools"))
from cost_tier import cost  # noqa: E402

KEEPERS = {"llm-dlc/tools/run_common.py", "build/landing/prune_workspaces.py"}    # the second one is started only by a person
SWEEPS = re.compile(r'"workspace",\s*"forget"|"worktree",\s*"prune"')


class Order(unittest.TestCase):
    """With stand-ins for jj and Git."""

    def setUp(self):
        self.top = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.folder, self.said, self.git_says, self.forgotten = self.top / "made", [], 0, lambda: None
        self.folder.mkdir()
        (self.folder / ".git").write_text("gitdir: ../repo/.git/worktrees/made\n")
        self.enterContext(mock.patch.object(run_common, "jj", self.jj))
        self.enterContext(mock.patch.object(run_common.subprocess, "run", self.git))

    def jj(self, where, *args, **_):
        self.said.append(" ".join(args[:2]))
        if args[1] == "forget":
            self.forgotten()
        return subprocess.CompletedProcess(args, 0, f"{self.top / 'made'}\n", "")

    def git(self, command, **_):
        self.said.append(" ".join(command[:3]))
        self.assertEqual(command[3:], ["--force", str(self.folder)], "this one folder, and a lock still counts")
        if not self.git_says:
            shutil.rmtree(self.folder)
        return subprocess.CompletedProcess(command, self.git_says, "", "made-up refusal")

    # guards: esc-4627c44a0abc44ac9d0b4c0903878b05
    def test_the_own_entry_goes_before_jj_forgets(self):
        run_common.take_back(self.top, "made", run_common.SameFolder(self.folder))
        self.assertEqual(self.said, ["workspace root", "git worktree remove", "workspace forget"])
        self.assertFalse(self.folder.exists())

    def test_jj_is_not_asked_while_the_link_is_there(self):
        self.git_says = 128
        with self.assertRaisesRegex(run_common.Problem, "made is left over in .*made and stays on jj's list: made-up refusal"):
            run_common.take_back(self.top, "made", run_common.SameFolder(self.folder))
        self.assertNotIn("workspace forget", self.said)
        self.assertTrue(self.folder.exists())

    # guards: esc-170b47de8a464a62984ea71cd7538a3a
    def test_a_new_workspace_at_the_same_place_keeps_its_files(self):
        """As soon as jj has forgotten the name, a run that is started again can use it."""
        def again():
            self.folder.mkdir()
            (self.folder / "new").write_text("somebody else's\n")

        self.forgotten = again
        for link in (True, False):
            with self.subTest(link=link):
                if not link:
                    (self.folder / "new").unlink()    # the made workspace has no entry of its own this time
                run_common.take_back(self.top, "made", run_common.SameFolder(self.folder))
                self.assertEqual((self.folder / "new").read_text(), "somebody else's\n")

    # guards: esc-170b47de8a464a62984ea71cd7538a3a
    def test_a_folder_that_was_replaced_or_cannot_be_deleted_stays_and_is_named(self):
        made = run_common.SameFolder(self.folder)
        shutil.rmtree(self.folder)
        self.folder.mkdir()
        with self.assertRaisesRegex(run_common.Problem, f"{self.folder} is no longer the folder that was made"):
            run_common.take_back(self.top, "made", made)
        with mock.patch.object(run_common.shutil, "rmtree", side_effect=PermissionError("made-up stop half way")), \
                self.assertRaisesRegex(run_common.Problem, f"left over in {self.folder} .*made-up stop half way"):
            run_common.take_back(self.top, "made", run_common.SameFolder(self.folder))
        self.assertEqual(self.said, ["workspace root"] * 2)
        self.assertTrue(self.folder.exists())

    def test_neither_another_folder_nor_the_repository_itself_is_taken_back(self):
        (lasting := self.top / "lasting").mkdir()
        with self.assertRaisesRegex(run_common.Problem, "is not the folder of the workspace made"):
            run_common.take_back(self.top, "made", run_common.SameFolder(lasting))
        (self.folder / ".jj/repo").mkdir(parents=True)
        with self.assertRaisesRegex(run_common.Problem, "holds the repository itself"):
            run_common.take_back(self.top, "made", run_common.SameFolder(self.folder))
        self.assertEqual(self.said, ["workspace root"] * 2)
        self.assertTrue(lasting.exists() and self.folder.exists())

    def test_no_other_code_of_ours_forgets_or_prunes(self):
        found = {path.relative_to(ROOT).as_posix() for folder in ("build", "llm-dlc/tools", "factory", "jobs") for path in (ROOT / folder).rglob("*.py")
                 if not path.name.startswith("test_") and SWEEPS.search(path.read_text())}
        self.assertEqual(found, KEEPERS, "use run_common.take_back, which leaves the entries of hidden workspaces alone")


class OutOfSight(unittest.TestCase):
    """With real jj and Git."""

    def setUp(self):
        self.top = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(mock.patch.dict(os.environ, HOME=str(self.top), XDG_CONFIG_HOME=str(self.top / "config"), XDG_STATE_HOME=str(self.top / "state"),
                                          GIT_CONFIG_GLOBAL=os.devnull, JJ_USER="x", JJ_EMAIL="x@example.invalid"))
        self.root = self.top / "repo"
        self.root.mkdir()
        self.run_in(self.root, "jj", "git", "init", "--colocate")
        (self.root / "a").write_text("a\n")
        self.run_in(self.root, "jj", "commit", "-m", "a")
        for name in ("one", "two", "side"):
            self.run_in(self.root, "jj", "workspace", "add", "--name", name, "-r", "@-", str(self.top / f"repo-{name}"))

    def run_in(self, where, *command):
        return subprocess.run(command, cwd=where, check=True, capture_output=True, text=True).stdout.strip()

    @contextlib.contextmanager
    def hidden(self, *names):
        (away := self.top / "away").mkdir()
        for name in names:
            (self.top / f"repo-{name}").rename(away / name)
        try:
            yield
        finally:
            for name in names:
                (away / name).rename(self.top / f"repo-{name}")
            away.rmdir()

    def works(self, *names):
        for name in names:
            self.assertEqual(Path(self.run_in(self.top / f"repo-{name}", "git", "rev-parse", "--show-toplevel")), self.top / f"repo-{name}")

    # guards: esc-4627c44a0abc44ac9d0b4c0903878b05
    @cost("tool")
    def test_a_preparation_leaves_the_entries_of_hidden_workspaces(self):
        base, before = self.run_in(self.root, "git", "rev-parse", "HEAD"), set((self.root / ".git/worktrees").iterdir())
        for fails in (False, True):
            with self.subTest(fails=fails), self.hidden("one", "two"), self.assertRaises(KeyError) if fails else contextlib.nullcontext():
                with writer_commit.preparation(self.root, [base], sparse=("a",)) as folder:
                    self.assertTrue((folder / ".git").is_file(), "only a workspace with an entry of its own can do harm")
                    if fails:
                        raise KeyError("made up")
            self.assertEqual(set((self.root / ".git/worktrees").iterdir()), before)
            self.assertNotIn("prepare-", self.run_in(self.root, "jj", "workspace", "list"))
        self.works("one", "two", "side")

    @cost("tool")
    def test_a_lasting_workspace_with_a_lock_is_never_taken_back(self):
        folder = self.top / "repo-side"
        self.run_in(self.root, "git", "worktree", "lock", str(folder))
        with self.assertRaisesRegex(run_common.Problem, "locked"):
            run_common.take_back(self.root, "side", run_common.SameFolder(folder))
        self.assertEqual((folder / "a").read_text(), "a\n")
        self.assertIn("side", self.run_in(self.root, "jj", "workspace", "list"))
        self.works("side")


if __name__ == "__main__":
    unittest.main()
