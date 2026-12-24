#!/usr/bin/env python3
"""A command that writes a decision commits it and ends. Its lock file and the commit writer are the real ones, in a small
repository. Run: python3 llm-dlc/tools/test_decision_commit.py"""
from __future__ import annotations

import contextlib
import io
import json
import os
import shlex
import signal
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from factory.landing import landing, writer_commit, writer_workspace
from factory.landing.commit_writer import Authority, LINE, WriterError
from factory.older import sync
from test_checkpoint import Sandbox
from test_promotion_records import paths

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

IP = "203.0." + "113.7"  # documentation range, which the rules do not treat as reserved
LIST = "llm-dlc/allowlist.json"


@contextlib.contextmanager
def at_most(seconds: int):
    """A command that waits for itself never ends. This ends it, and each later wait of the same test."""
    def late(*_):
        raise AssertionError(f"still waiting after {seconds} s")
    before = signal.signal(signal.SIGALRM, late)
    signal.setitimer(signal.ITIMER_REAL, seconds, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, before)


@contextlib.contextmanager
def one_lock(folder: Path):
    """sync.py finds its lock under STATE, and the commit writer by the environment. Outside the tests that is one file."""
    with (mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(folder)}), mock.patch.object(sync, "STATE", folder / "llm-traces"),
          mock.patch.object(sync, "PERF_LOG", folder / "perf.jsonl")):
        yield


class Commit(Sandbox):
    def setUp(self):
        super().setUp()
        state = Path(self.tmp.name) / "local"
        state.mkdir()
        self.enterContext(one_lock(state))
        for client in ("CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID", "ANTIGRAVITY_CONVERSATION_ID"):
            os.environ.pop(client, None)
        self.finding = sync.finding_id("public-ip", IP)
        values = state / "values.json"
        values.write_text(json.dumps({self.finding: {"level": "warn", "kind": "public-ip", "value": IP, "count": 1, "where": ["s"]}}))
        self.enterContext(mock.patch.object(sync, "FINDINGS_CACHE", values))
        self.base = self.commit("A folder for the lists", {"llm-dlc/README.md": "Made up\n"})
        self.writer = Authority(self.root)
        self.writer.initialize(self.base, "test-repository")
        self.enterContext(at_most(20))

    def command(self, *args):
        """The status of `sync.py ARGS` and what it says on stderr."""
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            return sync.main(list(args)), err.getvalue()

    def propose(self, reason):
        return self.command("allow", "propose", self.finding[:8], "--reason", reason)

    def on_the_line(self):
        return self.jj("file", "show", "-r", self.writer.ref(LINE), LIST)

    @cost("tool")
    def test_a_decision_is_committed_in_the_default_checkout(self):
        self.assertEqual(landing.sync_lock_path(sync.REPO), sync.Operation("allow").lock_path)
        self.assertEqual(self.propose("a version"), (0, ""))
        self.assertIn("a version", self.on_the_line())
        self.assertEqual(self.propose("a version"), (0, ""))  # nothing is left to commit, and that is no failure

    @cost("tool")
    def test_a_decision_is_committed_in_a_private_workspace(self):
        folder = self.root.parent / "private"
        self.jj("workspace", "add", "--name", "private", "-r", self.base, str(folder))
        for name, value in paths(folder).items():
            self.enterContext(mock.patch.object(sync, name, value))
        self.assertEqual(self.propose("a version"), (0, ""))
        self.assertIn("a version", sync.jj("file", "show", "-r", "@-", LIST).stdout)

    @cost("tool")
    def test_a_commit_that_fails_or_is_stopped_names_the_command_that_makes_it(self):
        for stop, status in ((WriterError("made up"), 1), (KeyboardInterrupt, 130)):
            with mock.patch.object(writer_commit, "prepare", side_effect=stop):
                said = self.propose(f"stopped with {status}")
            self.assertEqual(said[0], status)
            self.assertIn(f"The decision is written in {LIST}, but its commit did not finish. This commits it, unless", said[1])
        words = shlex.split(said[1].splitlines()[-1])
        self.assertEqual(words[:2], ["python3", "llm-dlc/tools/sync.py"])
        self.assertEqual(self.command(*words[2:]), (0, ""))
        self.assertIn("stopped with 130", self.on_the_line())


class Lock(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.enterContext(one_lock(Path(folder.name)))
        self.enterContext(at_most(20))

    def test_who_holds_the_lock_is_refused_it_at_once_and_another_thread_waits(self):
        ways = {"a command": lambda: sync.Operation("allow"), "a landing": lambda: landing.sync_lock(sync.REPO)}
        self.enterContext(mock.patch.object(sys, "argv", ["llm-dlc/tools/sync.py", "allow", "made-up"]))
        for first, second in (("a command", "a landing"), ("a landing", "a landing"), ("a landing", "a command")):
            with (self.subTest(held_by=first, asked_by=second), ways[first](),
                  self.assertRaisesRegex(RuntimeError, "^`sync.py allow` holds this repository's lock and asks for it again"), ways[second]()):
                self.fail("it has the lock twice")
        had = []

        def other():
            with landing.sync_lock(sync.REPO):
                had.append(True)
        thread = threading.Thread(target=other)
        with landing.sync_lock(sync.REPO):
            thread.start()
            thread.join(0.1)
            self.assertEqual(had, [])
        thread.join()
        self.assertEqual(had, [True])

    def test_what_a_command_decided_is_committed_once_its_lock_is_free_even_if_its_next_part_is_refused(self):
        def rekey(args):
            self.assertEqual(sync.commit_decision("The first list", "Body", sync.ALLOWLIST), 0)
            self.assertEqual(done, [])
            return 1

        def commit(args):
            held = sync.current_operation()
            done.append((args, held and held.command))
            return 0
        name = str(sync.ALLOWLIST.relative_to(sync.REPO))
        for writer, held in ((object(), None), (None, "commit")):  # without the writer a commit takes the lock as `sync.py commit` does
            done = []
            with (mock.patch.object(sync, "cmd_allow", rekey), mock.patch.object(sync, "cmd_commit", commit),
                  mock.patch.object(sync, "jj", return_value=mock.Mock(returncode=0, stdout=name)),
                  mock.patch.object(sync, "jj_commits", return_value=[{"description": ""}]),
                  mock.patch.object(writer_workspace, "configured", return_value=writer)):
                self.assertEqual(sync.main(["allow", "rekey"]), 1)
            self.assertEqual(done, [(["--only", name, "-m", "The first list", "-m", "Body"], held)])


if __name__ == "__main__":
    unittest.main()
