"""Taking back one workspace leaves the Git entry of every other one, also of those that are out of sight.

On 2 January 2027 a preview in a sandbox removed the entries of nearly all workspaces. Each repository here is made up and thrown away.
A folder is out of sight when it is moved away for a moment, so no sandbox is needed."""
import contextlib
import io
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from factory.landing import prune_workspaces, writer_commit
import run_common

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "lib/tools"))
from cost_tier import cost  # noqa: E402

KEEPERS = {"llm-dlc/tools/run_common.py", "build/landing/prune_workspaces.py"}    # both take the own entry away by its name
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

    def test_only_lasting_git_worktrees_need_a_lock_and_an_unconfirmed_lock_is_an_error(self):
        calls = []
        def git(cmd, **options):
            calls.append(cmd)
            self.assertNotIn("GIT_DIR", options["env"])
            return subprocess.CompletedProcess(cmd, 1, b"", b"refused")

        with mock.patch.object(run_common.subprocess, "run", git), mock.patch.dict(os.environ, GIT_DIR="elsewhere"):
            with self.assertRaisesRegex(run_common.Problem, "could not lock .*refused"):
                run_common.lock_workspace(self.top, self.folder, "Keep this run")
            self.assertEqual(calls[0], ["git", "worktree", "lock", "--reason", "Keep this run", str(self.folder)])
            (self.folder / ".git").unlink()
            calls.clear()
            run_common.lock_workspace(self.top, self.folder, "No Git entry")
            self.assertEqual(calls, [])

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

    def delete_side(self, code=0, typed=lambda: None, *options):
        """As a person does it, with the word typed for them. TYPED happens just before."""
        def answer(_):
            typed()
            return prune_workspaces.CONFIRMATION

        said, here, self.recordings = io.StringIO(), os.getcwd(), mock.Mock()
        os.chdir(self.root)
        self.addCleanup(os.chdir, here)
        with (self.hidden("one", "two"), mock.patch.object(prune_workspaces, "person_at_terminal", return_value=True),
              mock.patch.dict(os.environ, ITL_ORIGINALS_OFF="1"), mock.patch.dict(sys.modules, recording_archive=self.recordings),
              mock.patch("builtins.input", answer), contextlib.redirect_stdout(said), contextlib.redirect_stderr(said)):
            self.assertEqual(prune_workspaces.main(["--delete", *options, "side"]), code, said.getvalue())
        return said.getvalue()

    # guards: esc-4627c44a0abc44ac9d0b4c0903878b05
    @cost("tool")
    def test_a_confirmed_deletion_removes_its_own_locked_entry_and_no_other(self):
        for name in ("one", "side"):
            self.run_in(self.root, "git", "worktree", "lock", str(self.top / f"repo-{name}"))
        self.delete_side()
        self.assertFalse((self.top / "repo-side").exists())
        self.assertEqual({entry.name for entry in (self.root / ".git/worktrees").iterdir()}, {"repo-one", "repo-two"})
        self.works("one", "two")

    # guards: esc-170b47de8a464a62984ea71cd7538a3a
    @cost("tool")
    def test_a_confirmed_deletion_deletes_once(self):
        """Somebody makes a new workspace in the same place the moment its name is free."""
        folder, jj = self.top / "repo-side", prune_workspaces.jj

        def then_again(root, *args):
            said = jj(root, *args)
            if "forget" in args:
                self.assertFalse(folder.exists(), "the files go first and the name last")
                self.run_in(self.root, "jj", "workspace", "add", "--name", "side", "-r", "@-", str(folder))
                (folder / "new").write_text("somebody else's\n")
            return said

        with mock.patch.object(prune_workspaces, "jj", then_again):
            self.delete_side()
        self.assertEqual((folder / "new").read_text(), "somebody else's\n")
        self.works("one", "two", "side")

    # guards: esc-170b47de8a464a62984ea71cd7538a3a esc-685b06b841c1406984e3b903c63deb3c
    @cost("tool")
    def test_a_confirmed_deletion_leaves_a_folder_that_was_replaced_after_the_check(self):
        folder, link = self.top / "repo-side", []

        def replace():
            copy = self.top / "copy"
            shutil.copytree(folder, copy, symlinks=True)
            shutil.rmtree(folder)
            copy.rename(folder)
            (folder / "new").write_text("somebody else's\n")
            link.append((folder / ".git").stat())

        self.assertIn(f"{folder} is no longer the folder that was checked", self.delete_side(1, replace))
        self.assertFalse(self.recordings.preserve.called, "nobody's recording is saved as if it were the old one's")
        self.assertEqual((folder / "new").read_text(), "somebody else's\n")
        now = (folder / ".git").stat()
        self.assertEqual((now.st_ino, now.st_mtime_ns), (link[0].st_ino, link[0].st_mtime_ns), "nobody wrote into it")
        self.assertIn("side", self.run_in(self.root, "jj", "workspace", "list"), "nor forgot it")
        self.works("one", "two", "side")

    # guards: esc-685b06b841c1406984e3b903c63deb3c
    @cost("tool")
    def test_nothing_is_deleted_through_a_link(self):
        folder, elsewhere = self.top / "repo-side", self.top / "elsewhere"
        folder.rename(elsewhere)
        folder.symlink_to(elsewhere)
        (elsewhere / "only-here").write_text("nowhere else\n")
        copies = self.top / "copies"
        self.assertIn("its path is a link", self.delete_side(1, lambda: None, "--archive", str(copies)))
        self.assertFalse(copies.exists() and any(copies.rglob("only-here")), "nothing is copied through it either")
        self.assertTrue((elsewhere / "a").is_file() and folder.is_symlink())
        self.assertIn("side", self.run_in(self.root, "jj", "workspace", "list"))


if __name__ == "__main__":
    unittest.main()
