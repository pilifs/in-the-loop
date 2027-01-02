import builtins
import contextlib
import fcntl
import io
import itertools
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest import mock

from capture_store import CaptureStore
from factory.landing import commit_writer
from factory.landing.commit_writer import Authority, CONTROL, JOURNAL, LINE, WriterError
from factory.landing import landing_record
from factory.briefs import queue_state
from factory.briefs import run_record
from factory.briefs import single_run
from factory.older import sync
from test_writer_workflows import Outage
from factory.landing.writer_ledger import Ledger
from factory.services import writer_migration
from factory.briefs import writer_polls
from factory.services import writer_recovery
from factory.briefs import writer_runs
from factory.landing import writer_workspace

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402
from build.checks.own_git import setUpModule  # noqa: E402, F401


# One ordinary landing in a restored repository: its root, a state folder and the line's commit.
GO_ON = r"""
import json, subprocess, sys
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
import sync
from test_promotion_records import paths
from factory.landing import commit_writer
root, state, tip = Path(sys.argv[1]), *sys.argv[2:]
def run(*command):
    return subprocess.run(command, cwd=root, check=True, capture_output=True, text=True).stdout.strip()
if not (root / ".jj").exists():    # whoever goes on in a restored repository starts at its line
    run("git", "update-ref", "refs/heads/main", tip)
    run("jj", "git", "init", "--colocate")
run("jj", "new", tip)
(root / "after.txt").write_text("landed on the restored writer\n")
run("jj", "commit", "-m", "Land after the restore")
made = run("jj", "log", "--no-graph", "-r", "@-", "-T", "commit_id")
with ExitStack() as stack:
    for name, value in (paths(root) | {"STATE": Path(state)}).items():
        stack.enter_context(patch.object(sync, name, value))
    code = sync.run("writer", ["submit", "--submission", "after-restore", "--expected", tip, "--rev", made])
print(json.dumps({"made": made, "code": commit_writer.__file__}))
sys.exit(code)
"""


class Killed(BaseException):
    pass


def cut(moved):
    """Git is killed in the step that lands a commit, after it moved this many refs. The lock files of the others stay."""
    usual = Authority.command

    def command(self, *args, data=None, **options):
        if args[0] != "update-ref" or JOURNAL not in (data or b"").decode():
            return usual(self, *args, data=data, **options)
        changes = [line.split() for line in data.decode().splitlines() if line.startswith(("create ", "update "))]
        for _, name, new, *_ in changes[:moved]:
            usual(self, "update-ref", name, new)
        for _, name, *_ in changes[moved:]:
            lock = self.directory.parent / (name + ".lock")
            lock.parent.mkdir(parents=True, exist_ok=True)
            lock.touch()
        raise Killed

    return mock.patch.object(Authority, "command", command)


class CutOff(unittest.TestCase):
    """Git writes a lock file for each ref of a step, then moves one ref after another. A hard kill can hit anywhere."""

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.git("init", "-q")
        self.git("commit", "-q", "--allow-empty", "-m", "Base")
        self.authority = Authority(self.root)
        self.authority.initialize(self.git("rev-parse", "HEAD"), "cut-off")
        self.enterContext(mock.patch.object(commit_writer, "LEFT_OVER", 0))

    def git(self, *args):
        who = ("-c", "user.name=Test", "-c", "user.email=test@example.invalid")
        return subprocess.run(["git", *who, *args], cwd=self.root, check=True, capture_output=True, text=True).stdout.strip()

    def candidate(self, name):
        tip = self.authority.ref(LINE)
        return tip, self.git("commit-tree", tip + "^{tree}", "-p", tip, "-m", name)

    def land(self, name):
        request = self.authority.request("commit/" + name, *self.candidate(name))
        return self.authority.admit(request["attempt"], lambda *_: {})

    def hook(self, action):
        """Run `action` once Git holds the lock files of the step that lands a commit, and before it moves a ref."""
        hook = self.root / ".git/hooks/reference-transaction"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text(f'#!/bin/sh\n[ "$1" = prepared ] && grep -q {JOURNAL} && {{ {action}; }}\nexit 0\n')
        hook.chmod(0o755)
        return hook

    def assertSettled(self, landed):
        self.assertEqual(self.git("rev-list", "--count", LINE), str(landed + 1))
        self.assertEqual(self.authority.read(self.authority.ref(JOURNAL))[0]["after"], self.authority.ref(LINE))
        self.assertEqual([p for p in (self.root / ".git/refs").rglob("*.lock")], [])
        self.assertFalse((self.authority.directory / "step.json").exists())
        history = self.authority.record.read()
        self.assertEqual(sum(r["kind"] == "CommitLanded" for r in history["records"]), landed)
        self.assertEqual(self.authority.look(landing_record.CHAIN)[landing_record.CHAIN][1]["journal"] if history["head"] else
                         self.authority.ref(JOURNAL), self.authority.ref(JOURNAL))

    @cost("tool")
    def test_the_next_landing_settles_a_step_cut_off_at_any_point(self):
        landed = 0
        for moved in range(6):  # the line, receipt, journal, pin of the checked commit and chain of records
            with self.subTest(moved=moved), contextlib.redirect_stderr(io.StringIO()) as said:
                with cut(moved), self.assertRaises(Killed):
                    self.land(f"cut-{moved}")
                self.assertEqual(self.land(f"next-{moved}")["state"], "accepted")
                # A step that had begun is finished. One that had moved nothing counts as never tried.
                receipt = self.authority.receipt(f"commit/cut-{moved}")
                self.assertEqual(bool(receipt), moved > 0)
                landed += 1 + bool(receipt)
                self.assertSettled(landed)
                self.assertEqual("cut off" in said.getvalue(), moved < 5)

    @cost("tool")
    def test_a_killed_git_blocks_neither_a_retry_nor_a_pause(self):
        hook = self.hook("kill -9 $PPID")
        with self.assertRaisesRegex(WriterError, "git update-ref failed: exit status -9"):
            self.land("killed")
        hook.unlink()
        self.assertSettled(0)
        self.assertEqual(self.land("killed")["state"], "accepted")
        self.assertSettled(1)

    @cost("tool")
    def test_git_keeps_the_lock_when_only_its_caller_is_killed(self):
        waiting, go = self.root / "waiting", self.root / "go"
        here = shlex.quote(str(waiting))  # gone with the folder: a test that fails must not leave Git waiting for good
        self.hook(f"touch {here}; while [ -e {here} ] && [ ! -e {shlex.quote(str(go))} ]; do sleep .01; done")
        request = self.authority.request("commit/orphan", *self.candidate("orphan"))
        code = "import sys; from commit_writer import Authority; Authority(sys.argv[1]).admit(sys.argv[2], lambda *_: {})"
        with subprocess.Popen([sys.executable, "-c", code, str(self.root), request["attempt"]],
                              env={**os.environ, "PYTHONPATH": str(Path(__file__).parent)}) as caller:
            try:
                deadline = time.monotonic() + 10
                while not waiting.exists():
                    self.assertIsNone(caller.poll())
                    self.assertLess(time.monotonic(), deadline, "Git did not reach its prepared hook")
                    time.sleep(0.01)
                caller.kill()
                caller.wait()
                with (self.authority.directory / "writer.lock").open("ab") as lock, self.assertRaises(BlockingIOError):
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            finally:
                go.touch()
        with contextlib.redirect_stderr(io.StringIO()), self.authority.lock():
            # Git may finish the step or stop at its caller's closed pipe. Either way it has ended by now.
            self.assertSettled(bool(self.authority.receipt("commit/orphan")))
        self.assertEqual(self.land("next")["state"], "accepted")

    @cost("tool")
    def test_the_lock_file_of_a_git_process_at_work_stays(self):
        lock = self.root / ".git" / (LINE + ".lock")
        lock.touch()
        os.utime(lock, (1, 1))  # another Git can stay paused for longer than the cleanup grace period
        with self.assertRaisesRegex(WriterError, "cannot lock ref"):
            self.land("beside-it")
        self.assertTrue(lock.exists())
        self.assertFalse((self.authority.directory / commit_writer.STEP).exists())
        lock.unlink()
        self.assertEqual(self.land("beside-it")["state"], "accepted")
        self.assertSettled(1)

    @contextlib.contextmanager
    def other_git(self, change):
        """Another Git process has its locks and hasn't moved a ref yet. It has to succeed in the end."""
        with subprocess.Popen(["git", "update-ref", "--stdin"], cwd=self.root, text=True,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as other:
            try:
                other.stdin.write(f"start\n{change}\nprepare\n")
                other.stdin.flush()
                self.assertEqual([other.stdout.readline(), other.stdout.readline()], ["start: ok\n", "prepare: ok\n"])
                yield
                _, error = other.communicate("commit\n", timeout=5)
                self.assertEqual(other.returncode, 0, error)
            finally:
                if other.poll() is None:
                    other.kill()

    # guards: esc-e21f4734a61844df8f54c234d8faa9bb
    @cost("tool")
    def test_recovery_leaves_the_locks_of_other_processes_alone(self):
        def killed_before_git(writer, *args, **how):
            if args[0] == "update-ref":
                raise Killed
            return usual(writer, *args, **how)

        usual, step = Authority.command, self.authority.directory / commit_writer.STEP
        for name, early in (("value", True), ("check", True), ("value", False)):
            with self.subTest(name, before_the_step=early):
                tip, candidate = self.candidate(f"{name}-{early}")
                request = self.authority.request(f"commit/{name}-{early}", tip, candidate)
                theirs = self.candidate("theirs")[1]
                change = f"update {LINE} {theirs} {tip}" if name == "value" else f"verify {LINE} {tip}"
                with contextlib.ExitStack() as other:
                    if early:
                        other.enter_context(self.other_git(change))
                    with mock.patch.object(Authority, "command", killed_before_git), self.assertRaises(Killed):
                        self.authority.admit(request["attempt"], lambda *_: {})
                    if not early:
                        other.enter_context(self.other_git(change))
                    # Our own Git can have got this far before it was killed too.
                    ours = self.authority.lock_file(JOURNAL)
                    ours.touch()
                    with contextlib.redirect_stderr(io.StringIO()), Authority(self.root).lock():
                        self.assertFalse(step.exists())
                    self.assertFalse(ours.exists())
                    self.assertTrue(self.authority.lock_file(LINE).exists())
                self.assertEqual(self.authority.ref(LINE), theirs if name == "value" else tip)
                self.git("update-ref", LINE, tip)
        self.assertEqual(self.land("afterwards")["state"], "accepted")

    @cost("tool")
    def test_another_git_preparing_an_outcome_keeps_its_lock(self):
        tip, candidate = self.candidate("beside-it")
        request = self.authority.request("commit/beside-it", tip, candidate)
        end = landing_record.ENDED + commit_writer.key(request["attempt"])
        record = self.authority.ref(landing_record.CHAIN)
        with self.other_git(f"create {end} {record}"):
            self.authority.record.tend()
            with self.assertRaisesRegex(WriterError, "cannot lock ref"):
                self.authority.admit(request["attempt"], lambda *_: {})
        self.assertEqual(self.authority.ref(end), record)
        self.assertEqual(self.authority.ref(LINE), tip)

    @cost("tool")
    def test_a_replacement_lock_during_recovery_is_left_alone(self):
        tip, new = self.candidate("interrupted")
        step = self.authority.directory / commit_writer.STEP
        step.write_text(json.dumps({"lines": [f"update {LINE} {new} {tip}"]}))
        lock = self.root / ".git" / (LINE + ".lock")
        lock.touch()
        replacement = self.root / "next"
        replacement.touch()

        def replace(_seconds):
            replacement.replace(lock)

        clock = SimpleNamespace(time=time.time, monotonic=time.monotonic, sleep=replace)
        with mock.patch.object(commit_writer, "LEFT_OVER", 10), mock.patch.object(commit_writer, "time", clock):
            with contextlib.redirect_stderr(io.StringIO()), self.authority.lock():
                self.assertTrue(lock.exists())
                self.assertFalse(replacement.exists())
                self.assertFalse(step.exists())

    @cost("tool")
    def test_a_ref_that_already_matched_is_not_a_partial_commit(self):
        tip = self.authority.ref(LINE)
        with self.authority.lock(), self.assertRaisesRegex(WriterError, "git update-ref failed"):
            self.authority.transaction([f"create {LINE} {tip}", f"create {CONTROL} {tip}"])
        self.assertIsNone(self.authority.ref(CONTROL))
        self.assertSettled(0)

    @cost("tool")
    def test_commit_retries_settle_the_step_before_trusting_a_receipt_or_the_line(self):
        from factory.landing import writer_commit

        # The line and receipt moved, but the journal did not. A retry by key skips admission.
        tip = self.authority.ref(LINE)
        with cut(2), self.assertRaises(Killed):
            self.land("explicit")
        with (mock.patch("factory.landing.landing.sync_lock_path", return_value=self.root / "sync.lock"),
              mock.patch.object(writer_commit, "refresh") as refresh,
              contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO())):
            explicit = {"submission": "commit/explicit", "expected": tip}
            self.assertEqual(writer_commit.commit(None, self.authority, None, "Retry", explicit), 0)
        refresh.assert_called_once_with(self.authority)
        self.assertEqual(json.loads(out.getvalue())["descriptor"], self.authority.ref(JOURNAL))
        self.assertSettled(1)

        # The plain commit hook can return as soon as its revision is on the line.
        with cut(1), self.assertRaises(Killed):
            self.land("hook")
        parent = {"commit_id": self.authority.ref(LINE)}
        with contextlib.redirect_stderr(io.StringIO()):
            writer_commit.after_plain_commit(None, self.authority, None, parent, {})
        self.assertSettled(2)

    @cost("tool")
    def test_retrying_the_same_attempt_first_finishes_its_step(self):
        for moved in (1, 2):
            request = self.authority.request(f"commit/retry-{moved}", *self.candidate(f"retry-{moved}"))
            with cut(moved), self.assertRaises(Killed):
                self.authority.admit(request["attempt"], lambda *_: {})
            with contextlib.redirect_stderr(io.StringIO()):
                receipt = Authority(self.root).admit(request["attempt"], self.fail)
            self.assertEqual(receipt["state"], "accepted")
            self.assertEqual(receipt, self.authority.receipt(request["submission"]))
            self.assertSettled(moved)

    @cost("tool")
    def test_repair_checks_that_a_competing_outcome_is_still_absent(self):
        request = self.authority.request("commit/interrupted", *self.candidate("interrupted"))
        with cut(1), self.assertRaises(Killed):
            self.authority.admit(request["attempt"], lambda *_: {})
        ended = landing_record.ENDED + commit_writer.key(request["attempt"])
        self.git("update-ref", ended, self.authority.ref(landing_record.CHAIN))
        with self.assertRaises(WriterError):
            self.authority.settle_before_retry()
        self.assertIsNone(self.authority.receipt(request["submission"]))
        self.assertTrue((self.authority.directory / commit_writer.STEP).exists())
        self.git("update-ref", "-d", ended)
        self.authority.settle_before_retry()
        self.assertSettled(1)

    @cost("tool")
    def test_recovery_only_removes_possible_git_lock_contents(self):
        tip, candidate = self.candidate("interrupted")
        lock = self.authority.lock_file(LINE)
        with self.authority.lock():
            for data in (b"", candidate[:10].encode(), candidate.encode(), candidate.encode() + b"\n"):
                lock.write_bytes(data)
                self.authority.clear_lock(LINE, candidate)
                self.assertFalse(lock.exists())
            for data in (b"\n", b" ", b" " + candidate.encode(), candidate[:10].encode() + b"\n", b"0" * 4096):
                lock.write_bytes(data)
                self.authority.clear_lock(LINE, candidate)
                self.assertTrue(lock.is_file())
            lock.unlink()
            target = self.root / "unrelated"
            target.touch()
            lock.symlink_to(target)
            self.authority.clear_lock(LINE, candidate)
            self.assertTrue(lock.is_symlink())
            lock.unlink()
        # A blocking read here would stall everyone waiting for the writer lock.
        os.mkfifo(lock)
        step = self.authority.directory / commit_writer.STEP
        step.write_text(json.dumps({"lines": [f"update {LINE} {candidate} {tip}"]}))
        code = "import sys, commit_writer as c; c.LEFT_OVER=0; c.Authority(sys.argv[1]).settle_before_retry()"
        subprocess.run([sys.executable, "-c", code, str(self.root)], capture_output=True, check=True, timeout=5,
                       env={**os.environ, "PYTHONPATH": str(Path(__file__).parent)})
        self.assertTrue(lock.is_fifo())
        self.assertFalse(step.exists())

    @cost("tool")
    def test_a_lock_that_cannot_be_read_once_does_not_stay_for_good(self):
        with cut(0), self.assertRaises(Killed):
            self.land("interrupted")
        with mock.patch.object(commit_writer.os, "open", side_effect=OSError(24, "Too many open files")):
            with self.authority.lock():
                pass  # unrelated work can still take the lock
            with self.assertRaisesRegex(WriterError, "Too many open files"):
                self.authority.settle_before_retry()
        self.assertTrue(self.authority.lock_file(LINE).exists())
        self.assertTrue((self.authority.directory / commit_writer.STEP).exists())
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(self.land("next")["state"], "accepted")
        self.assertSettled(1)

    @cost("tool")
    def test_lock_swapped_between_stat_and_open_is_left_alone(self):
        tip, candidate = self.candidate("swapped")
        lock = self.authority.lock_file(LINE)
        step = self.authority.directory / commit_writer.STEP
        real_open = os.open

        for kind in ("fifo-writer", "fifo-empty", "dir", "symlink", "rewritten"):
            with self.subTest(kind=kind):
                lock.touch()
                step.write_text(json.dumps({"lines": [f"update {LINE} {candidate} {tip}"]}))
                writer_fd = None
                target = self.root / f"target-{kind}"
                target.touch()

                def swap(path, flags, *args, **kwargs):
                    nonlocal writer_fd
                    if Path(path) == lock:
                        if kind == "rewritten":
                            lock.write_text(candidate + "\n")
                        else:
                            lock.unlink()
                            if kind == "fifo-writer":
                                os.mkfifo(lock)
                                writer_fd = real_open(lock, os.O_RDWR | os.O_NONBLOCK)
                            elif kind == "fifo-empty":
                                os.mkfifo(lock)
                            elif kind == "dir":
                                lock.mkdir()
                            elif kind == "symlink":
                                lock.symlink_to(target)
                    return real_open(path, flags, *args, **kwargs)

                try:
                    with mock.patch.object(commit_writer.os, "open", side_effect=swap):
                        with contextlib.redirect_stderr(io.StringIO()):
                            self.authority.settle_before_retry()
                    self.assertFalse(step.exists())
                    if kind == "dir":
                        self.assertTrue(lock.is_dir())
                        lock.rmdir()
                    elif kind == "symlink":
                        self.assertTrue(lock.is_symlink())
                        lock.unlink()
                    elif kind.startswith("fifo"):
                        self.assertTrue(lock.is_fifo())
                        lock.unlink()
                    else:
                        self.assertTrue(lock.is_file())
                        lock.unlink()
                finally:
                    if writer_fd is not None:
                        os.close(writer_fd)

    # guards: esc-2c21deb4aef149f49880f2d4f1688c79
    @cost("tool")
    def test_a_landing_leaves_the_locks_of_other_attempts_alone(self):
        ended = [landing_record.ENDED + commit_writer.key(name) for name in ("living", "unreadable")]
        living, unreadable = map(self.authority.lock_file, ended)
        with self.other_git(f"verify {ended[0]} {'0' * 40}"):
            unreadable.touch()
            unreadable.chmod(0)
            with cut(1), self.assertRaises(Killed):
                self.land("cut")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(self.land("next")["state"], "accepted")
            self.assertEqual(self.authority.record.tend(), 0)
            self.assertTrue(living.exists() and unreadable.exists())
        unreadable.unlink()
        self.assertSettled(2)

    @cost("tool")
    def test_a_landing_clears_what_old_code_left_on_the_name_of_its_own_attempt(self):
        request = self.authority.request("commit/own", *self.candidate("own"))
        lock = self.authority.lock_file(landing_record.ENDED + commit_writer.key(request["attempt"]))
        lock.parent.mkdir(parents=True, exist_ok=True)
        lock.touch()
        self.assertEqual(self.authority.admit(request["attempt"], lambda *_: {})["state"], "accepted")
        self.assertSettled(1)

    @cost("tool")
    def test_damaged_steps_cannot_clear_other_locks_or_change_refs(self):
        step = self.authority.directory / commit_writer.STEP
        tip = self.authority.ref(LINE)
        lock = self.root / ".git/index.lock"
        lock.touch()
        for data in ("{", "{}", '{"lines": [null]}', json.dumps({"lines": [f"create index {tip}"]}),
                     json.dumps({"lines": [f"create {commit_writer.PREFIX}../../../../index {tip}"]}),
                     json.dumps({"lines": [f"update {LINE} {'0' * len(tip)} {tip}"]}),
                     json.dumps({"lines": [f"verify {LINE} {tip}"], "held": {"index": [1]}}),
                     *(json.dumps({"lines": [f"verify {LINE} {tip}"], "held": {LINE: bad}})
                       for bad in ([], [1], [1, 0, None, 4], [1, False, 3, 4], [1, -1, 3, 4]))):
            with self.subTest(data=data):
                step.write_text(data)
                with self.authority.lock():
                    pass  # unrelated work can still take the lock
                with self.assertRaisesRegex(WriterError, "step.json"):
                    self.authority.set_mode("paused")
                self.assertTrue(lock.exists())
                self.assertEqual(step.read_text(), data)
                self.assertIsNone(self.authority.ref(CONTROL))

    @cost("tool")
    def test_finishing_a_satisfied_receipt_still_requires_the_verified_line(self):
        tip, other = self.candidate("other")
        request = self.authority.request("commit/satisfied", tip, tip)
        with cut(1), self.assertRaises(Killed):
            self.authority.admit(request["attempt"], lambda *_: {})
        journal = self.authority.ref(JOURNAL)
        self.git("update-ref", LINE, other, tip)
        with self.assertRaisesRegex(WriterError, "step.json"):
            self.authority.set_mode("paused")
        self.assertEqual(self.authority.ref(JOURNAL), journal)
        self.assertTrue((self.authority.directory / commit_writer.STEP).exists())
        self.git("update-ref", LINE, tip, other)
        with contextlib.redirect_stderr(io.StringIO()), self.authority.lock():
            self.assertSettled(0)
            self.assertEqual(self.authority.receipt(request["submission"])["descriptor"], self.authority.ref(JOURNAL))

    @cost("tool")
    def test_a_step_that_is_all_done_verifies_nothing_any_more(self):
        before = self.authority.ref(JOURNAL)
        receipt = self.land("done")["descriptor"]
        accepted = commit_writer.PREFIX + "accepted/" + commit_writer.key("commit/done")
        step = self.authority.directory / commit_writer.STEP
        step.write_text(json.dumps({"lines": [f"create {accepted} {receipt}", f"verify {JOURNAL} {before}"]}))
        self.assertEqual(self.land("next")["state"], "accepted")
        self.assertSettled(2)

    @cost("tool")
    def test_a_step_that_cannot_be_finished_stops_changes_and_says_why(self):
        tip, new = self.candidate("elsewhere")
        step = self.authority.directory / "step.json"
        step.write_text(json.dumps({"lines": [f"update {LINE} {tip} {new}", f"update {JOURNAL} {new} {new}"]}))
        with self.authority.lock():
            pass  # reading and other work go on
        with self.assertRaisesRegex(WriterError, "neither at its old nor at its new value"):
            self.authority.set_mode("paused")
        self.assertIsNone(self.authority.ref(CONTROL))
        self.assertTrue(step.exists())

        # A descendant of the intended line with the old journal cannot be repaired by installing that journal.
        journal = self.authority.ref(JOURNAL)
        later = self.git("commit-tree", new + "^{tree}", "-p", new, "-m", "Later")
        self.git("update-ref", LINE, later, tip)
        step.write_text(json.dumps({"lines": [f"update {LINE} {new} {tip}", f"update {JOURNAL} {new} {journal}"]}))
        with self.assertRaisesRegex(WriterError, "advanced past"):
            self.authority.set_mode("paused")
        self.assertEqual(self.authority.ref(JOURNAL), journal)
        self.assertTrue(step.exists())


class Unmoved(Authority):
    """The real writer in a folder without a repository. Its Git gets as far as its lock files and is killed before it moves a ref."""

    def __init__(self, folder, refs, locks=()):
        self.root, self.directory, self.refs, self.locks = folder, folder / ".git/itl-writer-v1", refs, locks

    def command(self, *args, data=None, **options):
        if args[0] == "update-ref":
            for lock, text in self.locks:
                lock.write_text(text)
            raise Killed
        found = [self.refs.get(name, name + " missing") for name in (data or b"").decode().split()]
        return SimpleNamespace(returncode=int(not data), stdout="".join(line + "\n" for line in found).encode())


class WhoseLock(unittest.TestCase):
    """Which lock files recovery removes. No process starts, so this runs with every change. CutOff has it with real Git processes."""

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.object(commit_writer, "LEFT_OVER", 0))

    def lock(self, name, text=None):
        """The lock file of a ref, held with TEXT in it by somebody else."""
        lock = self.root / ".git" / (name + ".lock")
        lock.parent.mkdir(parents=True, exist_ok=True)
        if text is not None:
            lock.write_text(text)
        return lock

    def cut_off(self, lines, refs, locks=()):
        """A step is saved and Git is killed with LOCKS on disk. The next holder of the writer's lock settles that."""
        with self.assertRaises(Killed), (writer := Unmoved(self.root, refs, locks)).lock():
            writer.transaction(lines)
        with contextlib.redirect_stderr(io.StringIO()) as said, (writer := Unmoved(self.root, refs)).lock():
            self.assertFalse((writer.directory / commit_writer.STEP).exists(), "the step is still open")
        self.assertIn("cleared a step that was cut off", said.getvalue())
        return writer

    # guards: esc-e21f4734a61844df8f54c234d8faa9bb
    def test_a_lock_of_the_step_goes_only_if_it_came_later_with_what_the_step_writes(self):
        old, new = "1" * 40, "2" * 40
        value = {"update": new, "create": new, "verify": old, "absent": "0" * 40}
        # Git writes the new value of a ref into its lock, and nothing if it only checks the ref. Another process can take a lock with
        # the same in it after the step was saved. Nothing tells those apart, so they go: only the writer's lock keeps others away
        # from these refs. An empty lock on the name of the step's own attempt goes in any case, because old code left such locks.
        goes = {("later", kind, text) for kind in ("update", "create") for text in ("empty", "half", "own")}
        goes |= {("later", "verify", "empty"), ("later", "absent", "empty"), ("before", "absent", "empty")}
        lines, refs, during, locks = [], {}, [], {}
        for at in itertools.product(("before", "later"), value, ("empty", "half", "own", "other")):
            when, kind, text = at
            text = {"empty": "", "half": value[kind][:9], "own": value[kind] + "\n", "other": "3" * 40 + "\n"}[text]
            name = (landing_record.ENDED if kind == "absent" else commit_writer.PREFIX + "made-up/") + commit_writer.key(at)
            if kind in ("update", "verify"):
                refs[name] = old
            lines.append(f"{'verify' if kind == 'absent' else kind} {name} {value[kind]}" + f" {old}" * (kind == "update"))
            locks[at] = self.lock(name, text if when == "before" else None)
            if when == "later":
                during.append((locks[at], text))
        self.cut_off(lines, refs, during)
        self.assertEqual({at for at, lock in locks.items() if not lock.exists()}, goes)

    # guards: esc-2c21deb4aef149f49880f2d4f1688c79
    def test_a_lock_that_the_step_does_not_name_is_not_even_opened(self):
        old, new = "1" * 40, "2" * 40
        step = commit_writer.LINE, landing_record.ENDED + commit_writer.key("own")
        others = [landing_record.ENDED + commit_writer.key("living"), landing_record.ENDED + commit_writer.key("unreadable"),
                  commit_writer.LINE + "-2", JOURNAL, "refs/heads/main", "index"]
        locks = {lock: lock.stat() for lock in (self.lock(name, "") for name in others)}
        self.lock(others[1]).chmod(0)
        own = [(self.lock(name), "") for name in step]
        looked = []

        def noted(real):
            return lambda path, *rest, **how: looked.append(str(path)) or real(path, *rest, **how)

        with contextlib.ExitStack() as watched:
            for module in (os, io, builtins):  # Path.open and read_bytes go through io
                watched.enter_context(mock.patch.object(module, "open", noted(module.open)))
            writer = self.cut_off([f"update {step[0]} {new} {old}", f"verify {step[1]} {'0' * 40}"], {step[0]: old}, own)
            self.assertEqual(writer.record.tend(), 0)  # the maintenance service swept here too
        self.assertEqual([lock for lock, _ in own if lock.exists()], [])
        self.assertEqual({str(lock) for lock, _ in own} & set(looked), {str(lock) for lock, _ in own})
        self.assertEqual({str(lock) for lock in locks} & set(looked), set())
        self.assertEqual({lock: lock.stat().st_ino for lock in locks}, {lock: at.st_ino for lock, at in locks.items()})


class GoOn(unittest.TestCase):
    # guards: esc-b24a869927b344fc83e9a0d0961f0188
    def test_the_fresh_process_gets_a_program_that_compiles(self):
        """The landing that uses it is far slower, and then this would be its first failure."""
        compile(GO_ON, "GO_ON", "exec")


class Recovery(unittest.TestCase):
    @cost("tool")
    def test_process_death_between_authority_and_sqlite_transactions(self):
        host = Outage(self)
        candidate = host.fixture.commit("Record the candidate", {"case": "retained\n"})
        args = [str(host.root), host.base, candidate, str(host.fixture.root.parent / "state")]
        code = """
import os,sys
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
from commit_writer import Authority,JOURNAL
from writer_ledger import Ledger
from test_promotion_records import paths
import sync
from factory.landing.writer_checks import Evidence
root,base,candidate,state,stage=sys.argv[1:]
with ExitStack() as stack:
 for name,value in (paths(Path(root))|{"STATE":Path(state)}).items():
  stack.enter_context(patch.object(sync,name,value))
 w=Authority(root)
 original=Authority.transaction
 def transaction(self,lines):
  original(self,lines)
  if stage=="intake" and any("/attempts/" in s for s in lines):os._exit(81)
  if stage=="accepted" and any(s.startswith("update "+JOURNAL+" ") for s in lines):os._exit(82)
 Authority.transaction=transaction
 if stage=="intake":
  w.request("cut",base,candidate,attempt="cut-attempt",policy=Evidence(w,sync.services()).policy(candidate))
 elif stage=="accepted":
  sync.run("writer",["resume","cut-attempt"])
 else:
  advance=Ledger.advance
  def committed(self,previous,descriptor,event,consumers):
   made=advance(self,previous,descriptor,event,consumers)
   if event["kind"]=="CommitLanded":os._exit(83)
   return made
  Ledger.advance=committed
  sync.run("writer",["reconcile"])
"""
        env = {**os.environ, "PYTHONPATH": str(Path(__file__).parent)}
        for stage, exitcode in (("intake", 81), ("accepted", 82), ("indexed", 83)):
            result = subprocess.run([sys.executable, "-c", code, *args, stage], env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, exitcode, result.stderr + result.stdout)
            if stage == "intake":
                self.assertIsNone(host.authority.receipt("cut"))
                self.assertEqual(host.authority.pending_receipt("cut")["attempts"][0]["state"], "recorded")
            elif stage == "accepted":
                self.assertEqual(host.authority.receipt("cut")["after"], candidate)
                with host.authority.ledger() as ledger:
                    self.assertEqual(ledger.status(), [])
        with host.authority.ledger() as ledger:
            self.assertEqual(host.authority.reconcile(ledger)["indexed"], 0)
            self.assertEqual(len(ledger.status()), 3)
            self.assertEqual({r["state"] for r in ledger.status()}, {"pending"})

    @cost("tool")
    def test_empty_host_restores_cuts_commands_and_stopped_polling_before_resume(self):
        host = Outage(self)
        cuts = host.land_two()
        original = host.authority
        writer_polls.configure(original, "armed")
        waiting = writer_polls.trigger(original, "first", 1, "completed-receipt")
        writer_polls.configure(original, "stopped")
        with original.ledger() as ledger:
            ledger.issue("recovery-rehearsal", "reserved-leg", "ContinueRun", "run/first", {"run": "first"}, ["launch"])
            ledger.answer("reserved-leg", "launch_unknown", {"state": "launch_unknown", "reservation": "one"})
            ledger.issue(
                "recovery-rehearsal", "previously-started", "ContinueRun", "run/second", {"run": "second"}, ["launch"]
            )
            ledger.answer("previously-started", "started", {"pid": 123456789, "state": "started"})
        controller = run_record.Run(host.root, "second")
        controller.update(
            loop={
                "pid": 123456789,
                "launchIntent": "previously-started",
                "processIdentity": {"boot": "another boot", "startTicks": 0},
            }
        )
        controller.message.write_text("Keep this person-authored continuation.\n")
        boundary = original.set_mode("paused")
        backup = host.root.parent / "durable-backup"
        record = writer_recovery.backup(original, backup)
        self.assertEqual(record["tip"], cuts[-1][0]["after"])
        # Backup includes stream SQLite indexes cleanly without sidecars and verifies their integrity.
        stream_dbs = [p for p in (backup / "capture/streams").rglob("index.sqlite")]
        self.assertTrue(stream_dbs)
        self.assertEqual(list((backup / "capture/streams").rglob("*-journal")), [])
        corrupt_backup = host.root.parent / "corrupt-stream-backup"
        import shutil
        shutil.copytree(backup, corrupt_backup)
        bad_rel = str(stream_dbs[0].relative_to(backup))
        (corrupt_backup / bad_rel).write_bytes(b"corrupt sqlite index")
        desc = json.loads((corrupt_backup / "boundary.json").read_bytes())
        desc["files"][bad_rel] = writer_recovery.file_hash(corrupt_backup / bad_rel)
        (corrupt_backup / "boundary.json").write_text(json.dumps(desc, sort_keys=True) + "\n")
        with self.assertRaisesRegex(WriterError, "failed integrity check"):
            writer_recovery.verify_backup(original, corrupt_backup)
        with self.assertRaisesRegex(WriterError, "version"):
            original.set_mode("active", 2)
        self.assertEqual(original.mode(), boundary)
        empty = host.root.parent / "cold"
        empty.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=empty, check=True)
        fresh = Authority(empty)
        with mock.patch.dict(os.environ, {"ITL_ORIGINALS_HOME": str(host.root.parent / "cold-archive")}):
            restored = writer_recovery.restore(fresh, backup)
            self.assertEqual(restored["state"], "restored-paused")
            self.assertEqual(restored["uncertainLaunches"], ["previously-started"])
            self.assertEqual(run_record.Run(empty, "second").message.read_bytes(), controller.message.read_bytes())
            self.assertEqual(fresh.ref(LINE), record["tip"])
            for receipt, raw in cuts:
                (cut,) = receipt["evidence"]["bindings"]
                self.assertEqual(CaptureStore().restore(cut["session"], cut["sha256"], cut["cutId"])[1], raw)
            with fresh.ledger() as ledger:
                self.assertEqual(ledger.cursor(), record["cursor"])
                self.assertEqual(ledger.command("reserved-leg")["state"], "launch_unknown")
                self.assertEqual(ledger.command("previously-started")["state"], "launch_unknown")
                self.assertEqual(ledger.command(waiting["id"])["state"], "recorded")
                self.assertEqual(writer_polls.mode(ledger)["authority"], "stopped")
                before = ledger.status()
                ledger.rebuild()
                self.assertEqual(ledger.status(), before)
            self.assertEqual(writer_recovery.restore(fresh, backup)["state"], "already-restored")
            self.assertEqual(fresh.set_mode("active")["mode"], "active")
            with self.assertRaisesRegex(WriterError, "existing authority"):
                writer_recovery.restore(fresh, backup)
            # The restored writer goes on. A fresh process lands, so nothing of the old one is in memory.
            with fresh.ledger() as ledger:
                earlier = len(ledger.status())
            # GIT_DIR and its like would lead it to another repository than the one it is given.
            clean = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
            env = {**clean, "PYTHONPATH": str(Path(__file__).parent), "JJ_USER": "Test", "JJ_EMAIL": "test@example.invalid"}
            args = [str(empty), str(host.root.parent / "cold-state"), record["tip"]]
            result = subprocess.run([sys.executable, "-c", GO_ON, *args], env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            landed = json.loads(result.stdout.splitlines()[-1])
            self.assertEqual(landed["code"], commit_writer.__file__)
            new = fresh.call("rev-list", f"{record['tip']}..{fresh.ref(LINE)}").decode().split()
            self.assertEqual(new, [landed["made"]])
            receipt = fresh.receipt("after-restore")
            self.assertEqual((receipt["state"], receipt["before"], receipt["after"]), ("accepted", record["tip"], landed["made"]))
            with fresh.ledger() as ledger:
                self.assertEqual([fresh.reconcile(ledger)["indexed"] for _ in range(2)], [1, 0])
                self.assertEqual(ledger.cursor(), fresh.ref(JOURNAL))
                self.assertGreater(len(ledger.status()), earlier)
            self.assertEqual((original.mode(), original.ref(LINE)), (boundary, record["tip"]))

    @cost("tool")
    def test_pre_admission_rollback_verifies_backup_cancels_unstarted_launch_and_retires_refs(self):
        host = Outage(self, baseline_files={"brief.md": "# Approved brief\n"}, initialize=False)
        qpath = host.root / queue_state.QUEUE
        qpath.parent.mkdir(parents=True, exist_ok=True)
        qpath.write_text(
            json.dumps(
                {
                    "entries": [
                        {"name": "case-one", "copy": "brief.md", "source": "brief.md", "state": "queued", "done": []}
                    ]
                }
            )
        )
        sibling = host.root.parent / "sibling-ws"
        host.fixture.jj("workspace", "add", "--name", "sibling-ws", "-r", host.base, str(sibling))

        def cli(*arguments, expect=0):
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = sync.run("writer", list(arguments))
            self.assertEqual(code, expect, err.getvalue() or out.getvalue())
            return json.loads(out.getvalue()) if code == 0 else err.getvalue()

        cli("init", "--base", host.base, "--repository", "rollback-demo")
        cli("activate", "--version", "1")
        run = single_run.Run(host.root, "case-one")
        args = SimpleNamespace(
            leg_id="leg-1",
            queue_record=json.dumps({"entry": "case-one", "phase": "domain"}),
            brief=None,
            start_revision=host.base,
            prompt="Run once",
        )
        cmd = writer_runs.register(host.authority, sync.services(), run, args)
        self.assertEqual(cmd["state"], "recorded")
        cli("pause")
        backup = host.root.parent / "pre-admission-backup"
        cli("backup", "--to", str(backup))

        # A damaged backup is refused without mutating refs.
        tampered = host.root.parent / "tampered-backup"
        import shutil

        shutil.copytree(backup, tampered)
        (tampered / "events.sqlite").write_bytes(b"corrupt")
        err = cli("rollback", "--backup", str(tampered), expect=1)
        self.assertIn("damaged recovery file", err)
        self.assertIsNotNone(writer_workspace.configured(host.root))

        # An active (unpaused) writer is refused before touching refs.
        cli("activate", "--version", "1")
        err = cli("rollback", "--backup", str(backup), expect=1)
        self.assertIn("pause the local writer", err)
        cli("pause")
        fresh_backup = host.root.parent / "pre-admission-backup-2"
        cli("backup", "--to", str(fresh_backup))

        # Valid pre-admission rollback retires all four refs atomically, reconciles the unstarted launch,
        # preserves .git/itl-writer-v1/, and switches both integration and sibling workspaces back.
        receipt = cli("rollback", "--backup", str(fresh_backup))
        self.assertEqual(receipt["state"], "rolled-back")
        self.assertEqual(receipt["commit"], host.base)
        self.assertEqual(len(receipt["retiredRefs"]), 4)
        self.assertEqual([c["command"] for c in receipt["cancelledCommands"]], [cmd["id"]])
        self.assertEqual(len(receipt["supersededDeliveries"]), 1)
        self.assertIsNone(writer_workspace.configured(host.root))
        self.assertIsNone(writer_workspace.configured(sibling))
        self.assertEqual(writer_recovery.refs(host.authority), {})
        self.assertTrue((host.authority.directory / "events.sqlite").is_file())
        with host.authority.ledger() as ledger:
            self.assertEqual(ledger.command(cmd["id"])["state"], "cancelled")
            self.assertEqual(ledger.consumer_progress("launch")[0]["outstanding"], 0)
        self.assertEqual(cli("status")["mode"]["mode"], "uninitialized")

        # Reinstall over a rollback made by the original command. Both installations can
        # name the same brief and repository, but the later one approves the new bytes.
        head = host.fixture.commit("Revise the brief", {"brief.md": "# Revised brief\n"})
        args = ("init", "--base", head, "--repository", "rollback-demo")
        with mock.patch("factory.briefs.writer_attention.record_report", side_effect=WriterError("import interrupted")):
            self.assertIn("import interrupted", cli(*args, expect=1))
        self.assertEqual(writer_recovery.refs(host.authority), {})
        with host.authority.ledger() as ledger:
            self.assertEqual(ledger.command(cmd["id"])["state"], "cancelled")

        # A lost ref transaction leaves a staged baseline, never a live partial installation.
        with mock.patch.object(Authority, "transaction", side_effect=WriterError("refs interrupted")):
            self.assertIn("refs interrupted", cli(*args, expect=1))
        self.assertIsNone(writer_workspace.configured(sibling))
        self.assertEqual(writer_recovery.refs(host.authority), {})
        (retired,) = host.authority.directory.glob("retired-*/events.sqlite")
        with Ledger(retired) as prior:
            self.assertEqual(prior.command(cmd["id"])["state"], "cancelled")
            self.assertEqual(prior.cursor(), receipt["retiredRefs"][JOURNAL])

        installed = cli(*args)
        self.assertEqual(installed["mode"]["mode"], "paused")
        self.assertEqual(cli(*args)["import"], installed["import"])
        self.assertEqual(cli("activate", "--version", "1")["tip"], head)
        self.assertEqual(writer_workspace.configured(sibling).baseline()["after"], head)
        journal = subprocess.check_output(["git", "-C", str(host.root), "rev-parse", JOURNAL], text=True).strip()
        with host.authority.ledger() as ledger:
            self.assertEqual(ledger.cursor(), journal)
            self.assertIsNone(ledger.command(cmd["id"]))
            self.assertEqual(ledger.status(), [])
            selected = ledger.selected("brief/case-one")
            self.assertEqual(selected["generation"], 1)
            decision = ledger.command(selected["command"])["payload"]
            self.assertEqual(writer_runs.brief_file(host.authority, decision).read_bytes(), b"# Revised brief\n")

    def test_reinstall_keeps_a_ledger_with_unfinished_work_in_place(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "events.sqlite"
            with Ledger(path) as ledger:
                baseline = {"id": "init", "kind": "WriterInitialized", "descriptor": "initial"}
                ledger.advance(None, "initial", baseline, [])
                ledger.issue("repo", "leg", "ContinueRun", "run/one", {}, ["launch"])
            with self.assertRaisesRegex(WriterError, "unretired commands"):
                writer_migration.archive_retired_ledger(path)
            with Ledger(path) as ledger:
                self.assertEqual(ledger.command("leg")["state"], "recorded")
                ledger.answer("leg", "cancelled", {})
            with self.assertRaisesRegex(WriterError, "unsettled effects"):
                writer_migration.archive_retired_ledger(path)
            self.assertEqual(list(path.parent.glob("retired-*")), [])

    def test_pre_admission_rollback_refuses_after_admitted_commit_or_in_flight_launch(self):
        # 1. Refuses once a ContinueRun has already been reserved (state=launching).
        host1 = Outage(self, baseline_files={"brief.md": "# Brief\n"}, initialize=False)
        qpath = host1.root / queue_state.QUEUE
        qpath.parent.mkdir(parents=True, exist_ok=True)
        qpath.write_text(
            json.dumps(
                {"entries": [{"name": "c1", "copy": "brief.md", "source": "brief.md", "state": "queued", "done": []}]}
            )
        )
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(sync.run("writer", ["init", "--base", host1.base, "--repository", "rb-inflight"]), 0)
            self.assertEqual(sync.run("writer", ["activate", "--version", "1"]), 0)
        run = single_run.Run(host1.root, "c1")
        args = SimpleNamespace(
            leg_id="leg-1", queue_record=json.dumps({"entry": "c1", "phase": "domain"}),
            brief=None, start_revision=host1.base, prompt="Run",
        )
        cmd = writer_runs.register(host1.authority, sync.services(), run, args)
        self.assertTrue(writer_runs.reserve(host1.authority, run, cmd))
        host1.authority.set_mode("paused")
        backup1 = host1.root.parent / "backup-inflight"
        writer_recovery.backup(host1.authority, backup1)
        with self.assertRaisesRegex(WriterError, "in state launching"):
            writer_recovery.rollback(sync.services(), host1.authority, backup1)
        self.assertIsNotNone(writer_workspace.configured(host1.root))

        # 2. Refuses after a commit has been admitted on the canonical line.
        host2 = Outage(self)
        host2.producer("admitted", host2.base)
        host2.authority.set_mode("paused")
        backup2 = host2.root.parent / "backup-admitted"
        writer_recovery.backup(host2.authority, backup2)
        with self.assertRaisesRegex(WriterError, "four baseline writer refs|non-baseline|canonical line"):
            writer_recovery.rollback(sync.services(), host2.authority, backup2)
        self.assertIsNotNone(writer_workspace.configured(host2.root))


if __name__ == "__main__":
    unittest.main()
