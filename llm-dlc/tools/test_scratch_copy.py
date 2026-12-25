#!/usr/bin/env python3
"""Tests for scratch_copy.py: made-up scratch and a throwaway store. No test reaches the real proof storage."""
from concurrent.futures import ThreadPoolExecutor
import contextlib
import fcntl
import io
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from factory.briefs import conductor, run_record, scratch_copy, scratch_newer
import storage
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


def tree(folder):
    """Every file and link of FOLDER, with what it holds and whether it can be run."""
    return {str(p.relative_to(folder)): os.readlink(p) if p.is_symlink() else (p.read_bytes(), bool(p.stat().st_mode & 0o100))
            for p in folder.rglob("*") if p.is_symlink() or p.is_file()}


class Scratch(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(mock.patch.dict(os.environ, XDG_CACHE_HOME=str(self.base / "cache")))
        self.enterContext(mock.patch.object(storage, "check_folder"))  # a fixture can lie in /tmp
        self.enterContext(mock.patch.object(scratch_copy, "SPARE", 0))
        self.run_ = run_record.Run(self.base / "checkout", "made-up")
        self.run_.dir.mkdir(parents=True)
        self.scratch = scratch_copy.folder_of(self.run_)
        self.scratch.mkdir(parents=True)

    def store(self):
        self.enterContext(mock.patch.object(scratch_copy, "store_of", lambda run, make=False: scratch_copy.Store(self.base / "store")))
        (self.base / "store").mkdir()

    def write(self, **files):
        for name, text in files.items():
            (self.scratch / name).write_text(text)

    def back(self, copy=None):
        return scratch_copy.restore(self.run_, self.base / f"back-{copy}", copy)

    def test_a_copy_holds_every_file_as_it_was_and_lists_what_it_leaves_out(self):
        self.store()
        scratch = self.scratch
        (scratch / "dev/src").mkdir(parents=True)
        (scratch / "dev/.gitattributes").write_text("* text=auto eol=crlf\n*.id ident\n")
        (scratch / "dev/src/windows.txt").write_bytes(b"one\r\ntwo\n")
        (scratch / "dev/mark.id").write_text("$Id$\n")
        (scratch / "dev/src/a name\nin two lines").write_text("x")
        (scratch / "run.sh").write_text("#!/bin/sh\n")
        (scratch / "run.sh").chmod(0o755)
        (scratch / "link").symlink_to("/nowhere")
        copied = tree(scratch)
        for folder, file in (("dev/target", "CACHEDIR.TAG"), ("dev/.git", "HEAD"), ("dev/__pycache__", "m.pyc")):
            (scratch / folder).mkdir()
            (scratch / folder / file).write_text("12345")
        (scratch / "A.class").write_text("compiled")
        (scratch / "tool").write_bytes(b"\x7fELF")
        (scratch / "tool").chmod(0o755)
        (scratch / "large").touch()
        os.truncate(scratch / "large", 20_000_001)
        (scratch / "closed").write_text("x")
        (scratch / "closed").chmod(0)
        (scratch / "feature-loop.x1").write_text("the loop's own")
        done = scratch_copy.copy(self.run_, "one")
        self.assertEqual((done["files"], done["changed"], done["leftOut"]), (len(copied), len(copied), 7))
        out = self.back()
        self.assertEqual(tree(Path(out["to"])), copied)
        self.assertEqual([line.split("\t") for line in Path(out["leftOut"]).read_text().splitlines()],
                         [["20000001", "over 20 MB", "'large'"], ["8", "compiled", "'A.class'"], ["5", "repository", "'dev/.git'"],
                          ["5", "compiled", "'dev/__pycache__'"], ["5", "build folder", "'dev/target'"], ["4", "program", "'tool'"],
                          ["1", "unreadable", "'closed'"]])

    def test_the_next_copy_holds_what_changed_and_the_one_before_stays(self):
        self.store()
        self.write(stays="1", changes="1", goes="1", turns="a file")
        first, before = scratch_copy.copy(self.run_, "one")["copy"], tree(self.scratch)
        self.write(changes="2")
        (self.scratch / "goes").unlink(), (self.scratch / "turns").unlink(), (self.scratch / "turns").mkdir()
        self.write(**{"turns/into": "a folder"})
        done = scratch_copy.copy(self.run_, "two")
        self.assertEqual((done["files"], done["changed"]), (3, 4))
        again = scratch_copy.copy(self.run_, "three")
        self.assertEqual((again["changed"], again["copy"]), (0, done["copy"]), "nothing new, no copy")
        self.assertEqual([row["when"] for row in scratch_copy.copies(self.run_)], ["two", "one"])
        self.assertEqual(tree(Path(self.back(first)["to"])), before)
        self.assertEqual(tree(Path(self.back()["to"])), tree(self.scratch))
        with self.assertRaisesRegex(scratch_copy.Problem, "not empty"):
            self.back()
        with self.assertRaisesRegex(scratch_copy.Problem, "no such copy"):
            self.back("0" * 40)

    def test_a_short_name_restores_a_copy_only_if_no_other_begins_with_it(self):
        self.store()
        one, two, three = "ab" + "0" * 38, "ab" + "1" * 38, "c" * 40
        with mock.patch.object(scratch_copy.Store, "copies", return_value=[{"copy": name} for name in (one, two, three)]), \
                mock.patch.object(scratch_copy.Store, "git", return_value=b"") as git:
            for name, says in (("ab", "2 copies of the run made-up begin like that.*`single_run.py scratch made-up` lists"), ("", "no such copy"),
                               ("d", "no such copy"), (one + "0", "no such copy"), ("b", "no such copy")):
                with self.subTest(refused=name), self.assertRaisesRegex(scratch_copy.Problem, says):
                    self.back(name)
                self.assertFalse((self.base / f"back-{name}").exists())
            git.assert_not_called()
            for name, whole in ((None, one), (two, two), ("ab1", two), ("c", three)):
                with self.subTest(restored=name):
                    self.assertEqual(self.back(name)["restored"], whole)
                    self.assertEqual(git.call_args_list[0].args, ("read-tree", whole))
                    git.reset_mock()

    def test_a_restore_keeps_to_the_store_and_the_copy_it_chose(self):
        stores = []
        for text in ("1", "2"):
            (self.base / f"store-{text}").mkdir()
            stores.append(scratch_copy.Store(self.base / f"store-{text}"))
            self.write(work=text)
            stores[-1].add(self.scratch, ["work"], [], text)
        listed = scratch_copy.Store.copies

        def then_a_newer_one(store):
            rows = listed(store)
            self.write(work="newer")
            store.add(self.scratch, ["work"], [], "newer")
            return rows
        with mock.patch.object(scratch_copy, "store_of", side_effect=stores), mock.patch.object(scratch_copy.Store, "copies", then_a_newer_one):
            back = self.back()
        self.assertEqual((Path(back["to"]) / "work").read_text(), "1")
        self.assertEqual([row["when"] for row in stores[0].copies()], ["newer", "1"])
        self.assertEqual(back["restored"], stores[0].copies()[1]["copy"])

    def test_what_is_restored_is_private_and_the_callers_file_mode_comes_back_however_it_ends(self):
        self.store()
        self.write(work="1")
        scratch_copy.copy(self.run_, "one")
        self.addCleanup(os.umask, os.umask(0o022))
        real = scratch_copy.Store.git

        def git(store, *args, **more):
            if args[0] == "checkout-index":
                raise scratch_copy.GitError("no space", b"")
            return real(store, *args, **more)
        other = self.base / "store" / f"restore-{os.getpid()}"
        other.write_text("another restore's")
        file = Path(self.back()["to"]) / "work"
        self.assertEqual((os.umask(0o022), file.stat().st_mode & 0o077, file.parent.stat().st_mode & 0o077), (0o022, 0, 0))
        for name, broken in (("not empty", contextlib.nullcontext()), ("no space", mock.patch.object(scratch_copy.Store, "git", git)),
                             ("read-only", mock.patch.object(Path, "mkdir", side_effect=OSError("read-only")))):
            with self.subTest(name), broken, self.assertRaisesRegex((scratch_copy.Problem, OSError), name):
                scratch_copy.restore(self.run_, self.base / ("back-None" if name == "not empty" else name))
            self.assertEqual(os.umask(0o022), 0o022)
            self.assertEqual(list((self.base / "store").glob("restore-*")), [other], "it leaves nothing behind and takes nothing else away")

    def test_two_copies_never_overlap(self):
        self.store()
        self.write(one="1")
        with (self.run_.dir / "scratch.lock").open("a") as other, ThreadPoolExecutor(1) as pool:
            fcntl.flock(other, fcntl.LOCK_EX)
            copy = pool.submit(scratch_copy.copy, self.run_, "one")
            with self.assertRaises(TimeoutError):
                copy.result(0.03)
            self.assertFalse((self.base / "store/HEAD").exists())
            fcntl.flock(other, fcntl.LOCK_UN)
            self.assertEqual(copy.result(5)["files"], 1)

    def test_a_file_that_fails_while_it_is_read_costs_only_itself(self):
        self.store()
        self.write(good="1", shrinks="1")
        scratch_copy.copy(self.run_, "one")
        self.write(shrinks="2")
        (self.scratch / "shrinks").chmod(0)  # Git stops at either in the same way
        with mock.patch.object(scratch_copy, "look", lambda folder: (["good", "shrinks"], [])):
            done = scratch_copy.copy(self.run_, "two")
        self.assertEqual((done["files"], done["leftOut"]), (1, 1))
        back = self.back()
        self.assertEqual(list(tree(Path(back["to"]))), ["good"], "and doesn't come back as it was in the copy before")
        self.assertIn("changed while it was read", Path(back["leftOut"]).read_text())

    def test_a_copy_that_fails_or_takes_long_is_said_without_a_name_and_holds_nothing_up(self):
        (self.run_.root / "jobs").mkdir()
        (self.run_.root / "jobs/storage.py").touch()
        secret, says = OSError(13, "Permission denied", "a-telling-name"), []
        with mock.patch.object(subprocess, "Popen") as start:
            start.return_value.wait.side_effect = subprocess.TimeoutExpired("x", 60)
            says.append(scratch_copy.now(self.run_.dir, "a compaction"))
            start.return_value.wait.assert_called_once_with(60)
            self.assertTrue(start.call_args.kwargs["stdout"] and start.call_args.kwargs["stderr"], "it holds no output of the caller's open")
            start.side_effect = secret
            says.append(scratch_copy.now(self.run_.dir, "a compaction"))
            start.side_effect, start.return_value.wait.return_value = None, -9
            start.return_value.wait.side_effect = lambda limit: conductor.append_event(self.run_.dir, type="scratch-copy", when="another") and -9
            says.append(scratch_copy.now(self.run_.dir, "a compaction"))
            self.assertEqual(says[-1], scratch_copy.told(scratch_copy.last(self.run_.dir)), "`status` has it too")
            start.return_value.wait.side_effect = None
            with mock.patch.object(conductor, "append_event", side_effect=secret):
                self.assertEqual(scratch_copy.now(self.run_.dir, "before stop --now"), says[-1].replace("a compaction", "before stop --now"))
            start.return_value.wait.return_value = 0
            self.assertIsNone(scratch_copy.now(self.run_.dir, "a compaction"), "there was nothing to copy")
        with mock.patch.object(scratch_copy, "copy", side_effect=secret), mock.patch.object(scratch_copy.signal, "alarm") as alarm, \
                mock.patch.object(scratch_copy.signal, "signal"), mock.patch.object(os, "nice"):
            self.assertEqual(scratch_copy.work(self.run_.dir, "the end of cycle 1"), 1)
        alarm.assert_called_once_with(900)
        says.append(scratch_copy.told(scratch_copy.last(self.run_.dir)))
        denied = "PermissionError: Permission denied"
        self.assertEqual(says, ["the scratch is not copied (a compaction): it takes over 60 s and goes on in the background",
                                f"the scratch is not copied (a compaction): {denied}", "the scratch is not copied (a compaction): its process ended "
                                "with status -9", f"the scratch is not copied (the end of cycle 1): {denied}"])

    def test_a_made_up_checkout_never_reaches_the_storage(self):
        with mock.patch.object(subprocess, "Popen", side_effect=AssertionError):
            self.assertIsNone(scratch_copy.now(self.run_.dir, "a compaction"))

    def test_the_storage_registers_one_folder_for_a_run_and_a_released_one_is_replaced(self):
        os.environ.update(ITL_STORAGE_VOLUME=str(self.base / "volume"), ITL_STORAGE_JOURNAL=str(self.base / "journal"))
        connect = storage.sqlite3.connect

        def quick(*args, **more):  # the real register, without waiting for the disk
            db = connect(*args, **more)
            db.execute("PRAGMA synchronous=OFF")
            return db
        self.enterContext(mock.patch.object(storage.sqlite3, "connect", quick))
        self.enterContext(mock.patch.object(os, "fsync"))
        volume = storage.configured()
        volume.initialize()
        self.assertIsNone(scratch_copy.copy(self.run_, "nothing there yet"))
        self.assertEqual(volume.plan(), [])
        self.write(one="1")
        scratch_copy.copy(self.run_, "one"), scratch_copy.copy(self.run_, "two")
        row, = volume.plan()
        self.assertEqual((row["owner"], row["references"]), ("single-made-up", ["producer review"]), "held until somebody has looked")
        self.assertEqual(scratch_copy.store_of(self.run_).path.stat().st_mode & 0o777, 0o700)
        volume.record_review(row["id"], "made up")
        volume.release(row["id"], row["generation"])
        self.assertEqual(scratch_copy.copies(self.run_), [])
        scratch_copy.copy(self.run_, "three")
        self.assertEqual([row["when"] for row in scratch_copy.copies(self.run_)], ["three"])
        self.assertEqual(sorted(row["state"] for row in volume.plan()), ["live", "quarantined"], "a folder of its own, registered again")
        with mock.patch.object(scratch_copy, "SPARE", 10**18), self.assertRaisesRegex(scratch_copy.Problem, "30 GB"):
            scratch_copy.copy(self.run_, "four")
        (self.base / "volume").rename(self.base / "unmounted")
        with self.assertRaisesRegex(scratch_copy.Problem, "the proof storage: "):
            scratch_copy.copies(self.run_)

    def test_a_run_whose_state_cannot_be_read_gets_no_second_store(self):
        self.run_.path.write_text('{"scratch":')
        volume = self.enterContext(mock.patch.object(storage, "configured")).return_value
        with self.assertRaisesRegex(scratch_copy.Problem, "the run's state can't be read"):
            scratch_copy.store_of(self.run_, make=True)
        volume.allocate.assert_not_called()

    def test_a_scratch_folder_is_a_copy_by_whole_repository_paths_or_by_names_with_their_contents(self):
        tracked = {**{f"lib/src/{n}.rs": n for n in "abcdef"}, "lib/build.toml": "t", "README.md": "r"}
        scratch = {**{f"dev/{path}": content for path, content in tracked.items()}, **{f"saved/one/{n}.rs": n for n in "abcdef"},
                   "dev/lib/src/b.rs": "b2", "dev/lib/new/g.rs": "g", "saved/one/c.rs": "c2", "notes.txt": "n",
                   **{f"draft/lib/src/{n}.rs": n + "3" for n in "abc"},
                   **{f"results/{n}.rs": "only the name is the same" for n in "abcd"}, "results/e.rs": "e"}
        self.assertEqual(scratch_newer.origins(scratch, tracked), {"dev": "", "saved/one": "lib/src", "draft": ""})
        self.assertEqual(scratch_newer.changed(scratch, tracked), [
            ("dev", "dev/lib/src/b.rs", "lib/src/b.rs"), ("saved/one", "saved/one/c.rs", "lib/src/c.rs"), ("dev", "dev/lib/new/g.rs", "lib/new/g.rs"),
            *(("draft", f"draft/lib/src/{n}.rs", f"lib/src/{n}.rs") for n in "abc")])
        loose = {"a.rs": "a", "b.rs": "b", "c.rs": "c", "d.rs": "d2", "notes.txt": "n"}
        self.assertEqual(scratch_newer.changed(loose, tracked), [("", "d.rs", "lib/src/d.rs")], "a new file there is anything")

    @cost("tool")
    def test_newer_work_was_never_committed_and_is_younger_than_the_last_commit(self):
        self.store()
        repo = self.base / "repo"

        def commit(**files):
            for name, text in files.items():
                (repo / f"lib/{name}.rs").write_text(text)
            for args in (["add", "-A"], ["-c", "user.name=a", "-c", "user.email=a@b.invalid", "commit", "-qm", "x"]):
                subprocess.run(["git", "-C", repo, *args], check=True)
            return {"commit": subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip(),
                    "at": time.time() - 100}
        (repo / "lib").mkdir(parents=True)
        subprocess.run(["git", "init", "-q", repo], check=True)
        commit(back="an old version\n", same3="held elsewhere\n", **dict.fromkeys(("same", "same2", "old", "work"), "1\n2\n"))
        last = commit(back="the version of today\n")
        shutil.copytree(repo / "lib", self.scratch / "dev/lib")
        self.write(**{"dev/lib/back.rs": "an old version\n", "dev/lib/old.rs": "1\n", "dev/lib/work.rs": "1\nb\nc\nd\n",
                      "dev/lib/new.rs": "a\nb\n", "dev/lib/known.rs": "held elsewhere\n", os.fsdecode(b"dev/lib/\xff\n.rs"): "c\n"})
        os.utime(self.scratch / "dev/lib/old.rs", (0, last["at"] - 1))
        # The store holds it, as it holds every state that jj has seen, but no commit does.
        subprocess.run(["git", "-C", repo, "hash-object", "-w", self.scratch / "dev/lib/work.rs"], check=True, capture_output=True)
        with mock.patch.object(scratch_newer, "last_commit", return_value=last), \
                mock.patch.object(scratch_newer, "repository_of", return_value=f"{repo}/.git") as repository, \
                mock.patch.object(scratch_copy, "now") as fresh:
            done = scratch_copy.copy(self.run_, "one")
            row, = done["newer"]
            self.assertEqual((row["folder"], row["files"], row["lines"], done["since"]), ("dev", 3, 6, last["commit"]))
            conductor.append_event(self.run_.dir, type="scratch-copy", when="one", **done)
            self.assertRegex(scratch_copy.handover(self.run_), r"^made-up: Its scratch holds changed copies of repository files, newer than its "
                             r"last commit: dev \(6 lines, changed 0 min ago\)\. `single_run.py scratch made-up --restore FOLDER --copy " + done["copy"][:12] + "` gives it to you$")
            fresh.assert_called_once_with(self.run_.dir, "the handover")
            repository.side_effect = OSError("a-telling-name")
            conductor.append_event(self.run_.dir, type="scratch-copy", **(done := scratch_copy.copy(self.run_, "two")), when="two")
            self.assertEqual(scratch_copy.handover(self.run_).split(".")[1], " It could not be compared with the last commit (OSError)")
            self.assertEqual(scratch_copy.newer(self.run_.dir), [row], "what the copy before found still holds")
            scratch_newer.last_commit.return_value = None
            self.assertEqual(scratch_copy.newer(self.run_.dir), [row], "nor does it fall silent when jj doesn't answer")
            scratch_newer.last_commit.return_value = {"commit": "another"}
            self.assertEqual(scratch_copy.newer(self.run_.dir), [], "only the next copy tells what a commit has left")
            (self.run_.dir / conductor.EVENTS).chmod(0)
            self.assertEqual(scratch_copy.handover(self.run_), "made-up: its scratch could not be looked at (PermissionError: Permission denied)")


if __name__ == "__main__":
    unittest.main()
