#!/usr/bin/env python3
"""Tests for run_common.py, what the tools of a run share: a run's state, the clock, the commits a
run made, the queue as a count, and the refusal to start a run from inside one.
Run: python3 llm-dlc/tools/test_run_common.py"""
from __future__ import annotations

import errno
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import run_common

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class ARunsState(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.run = run_common.Run(self.root, self.root / "llm-dlc" / "loop-summaries" / "single-made-up")

    def test_the_watchers_state_is_one_file_in_the_runs_directory_written_whole(self):
        self.assertEqual(self.run.read(), {})  # before anything is written
        self.run.update(session="s", cycles=3)
        self.assertEqual(self.run.update(cycles=4), {"session": "s", "cycles": 4})
        self.assertEqual(json.loads((self.run.dir / "watch.json").read_text()), {"session": "s", "cycles": 4})
        self.assertFalse((self.run.dir / "watch.tmp").exists())
        (self.run.dir / "watch.json").write_text("not JSON")
        self.assertEqual(self.run.read(), {})  # a file that cannot be read is no state, never an error

    def test_a_write_keeps_every_byte_of_a_state_that_it_cannot_read(self):
        self.run.update()
        self.assertEqual(self.run.update(cycles=3), {"cycles": 3}, "an empty state is a whole one")
        for data in (b'{"session": "s", "loop":', b'[{"session": "s"}]', b'{"session": "s\xff"}', b""):
            with self.subTest(data):
                self.run.path.write_bytes(data)
                with self.assertRaisesRegex(run_common.Problem, r": llm-dlc/loop-summaries/single-made-up/watch.json \(it holds no whole JSON object\)"):
                    self.run.update(interval=45)
                self.assertEqual(self.run.path.read_bytes(), data)
        self.run.path.write_text('{"session": "s", "of a later version": 1}')
        with mock.patch.object(Path, "read_text", side_effect=OSError(errno.EIO, "Input/output error")):
            self.assertRaisesRegex(run_common.Problem, r"\(Input/output error\)", self.run.update, interval=45)
        with self.assertRaises(ZeroDivisionError), self.run.edit() as state:
            state.update(session="another")
            raise ZeroDivisionError
        self.assertEqual(self.run.update(interval=45), {"session": "s", "of a later version": 1, "interval": 45})
        self.assertEqual({p.name for p in self.run.dir.iterdir()}, {"watch.json", "watch.lock"})

    def test_an_end_and_stop_written_together_both_survive(self):
        from concurrent.futures import ThreadPoolExecutor
        import threading
        with ThreadPoolExecutor(2) as pool:
            start = threading.Barrier(2)

            def record(**fields):
                start.wait(3)
                self.run.update(**fields)

            first = pool.submit(record, stopAsked={"leg": 1})
            second = pool.submit(record, loop={"status": 0})
            first.result()
            second.result()
        self.assertEqual(self.run.read(), {"loop": {"status": 0}, "stopAsked": {"leg": 1}})

    def test_times_are_printed_as_a_summary_reads_them_and_a_process_is_alive_or_not(self):
        self.assertEqual((run_common.span(59), run_common.span(600), run_common.span(3 * 3600 + 5 * 60)), ("0 min", "10 min", "3 h 05 min"))
        self.assertEqual(run_common.stamp("2026-01-01T00:00:00Z"), 1767225600.0)
        self.assertIsNone(run_common.stamp(None))
        self.assertIsNone(run_common.stamp("yesterday"))
        self.assertTrue(run_common.alive(os.getpid()))
        self.assertFalse(run_common.alive(None))

    def test_a_session_is_looked_for_where_the_client_files_it_under_the_folder_it_ran_in(self):
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(self.root / "config")}):
            path = run_common.transcript(Path("/home/made-up/code/a-checkout"), "0000")
        self.assertEqual(path, self.root / "config" / "projects" / "-home-made-up-code-a-checkout" / "0000.jsonl")

    def test_how_far_a_turn_has_come_is_read_from_what_the_client_wrote(self):
        self.assertEqual(run_common.turn(None), {"toolCalls": None, "lastOutput": None})
        log = self.root / "turn.jsonl"
        log.write_text('{"type":"tool_use"}\n{"type": "tool_use"} {"type":"text"}\n')
        self.assertEqual(run_common.turn(str(log))["toolCalls"], 2)
        log.write_bytes(b'{"type":"tool_use"}\n{"type":"text", "text": "caf\xc3')  # so far, in the middle of a character
        self.assertEqual(run_common.turn(str(log))["toolCalls"], 1)

    def test_the_queue_is_counted_by_job_and_an_answer_that_is_not_the_view_is_an_unknown_queue_not_an_empty_one(self):
        (self.root / "jobs").mkdir()
        rows = [("20260101-000000-a", "queued", None), ("20260101-000001-b", "finished", {"status": "failed"}),
                ("20260101-000002-c", "collected", {"status": "passed"}), ("20260101-000003-d", "blocked", None),
                ("20260101-000004-e", "waiting", None)]
        view = {"schema": "itl-job-lifecycle/v1", "idle": False, "jobs": [{"id": i, "state": s, "result": r} for i, s, r in rows]}
        (self.root / "jobs/pipeline.py").write_text(f"import json\nprint(json.dumps({view!r}))\n")
        self.assertEqual(run_common.jobs(self.root), {"pending": ["20260101-000000-a", "20260101-000004-e"], "running": [],
                                                      "finished": ["20260101-000001-b"], "collected": {"20260101-000002-c": "passed"}})
        (self.root / "jobs/pipeline.py").write_text("print('not JSON')\n")
        self.assertIsNone(run_common.jobs(self.root))
        (self.root / "jobs/pipeline.py").write_text(f"import json\nprint(json.dumps({dict(view, idle=None)!r}))\n")
        self.assertIsNone(run_common.jobs(self.root))    # the pipeline itself could not read the queue


class NestedRuns(unittest.TestCase):
    """VF-045: a process inside a running loop's scope may not start a run; anywhere else, or in the tests, it may."""

    def cgroup(self, text):
        f = Path(tempfile.mkdtemp()) / "cgroup"
        self.addCleanup(lambda: f.unlink(missing_ok=True))
        f.write_text(text)
        return str(f)

    def test_a_run_started_from_inside_a_loop_is_refused_and_elsewhere_it_is_not(self):
        inside = self.cgroup("0::/user.slice/user-1001.slice/user@1001.service/app.slice/"
                             "feature-loop-single-made-up-brief.scope\n")
        watcher = self.cgroup("0::/user.slice/user-1001.slice/user@1001.service/app.slice/tmux-spawn-1.scope\n")
        self.assertEqual(run_common.enclosing_loop(inside), "feature-loop-single-made-up-brief")
        self.assertIsNone(run_common.enclosing_loop(watcher))
        self.assertIsNone(run_common.enclosing_loop("/no/such/file"))
        with mock.patch.dict(os.environ, {run_common.NESTED_RUN_OK: ""}):
            refusal = run_common.nested_run_refusal("single_run.py start other", inside)
            self.assertIn("feature-loop-single-made-up-brief", refusal)
            self.assertIn("VF-045", refusal)
            self.assertIsNone(run_common.nested_run_refusal("single_run.py start other", watcher))
        with mock.patch.dict(os.environ, {run_common.NESTED_RUN_OK: "allow"}):  # the tests' made-up loops
            self.assertIsNone(run_common.nested_run_refusal("single_run.py start other", inside))


@cost("tool")
class ARepository(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "root"
        self.root.mkdir()
        self.env = {**os.environ, "JJ_USER": "Made Up", "JJ_EMAIL": "made@up.invalid", "JJ_CONFIG": os.devnull}
        patch = mock.patch.dict(os.environ, self.env)
        patch.start()
        self.addCleanup(patch.stop)

    def jj(self, *args: str) -> str:
        return subprocess.run(["jj", "--quiet", *args], cwd=self.root, env=self.env, check=True, capture_output=True,
                              text=True).stdout.strip()

    @cost("tool")
    def test_the_commits_after_a_base_that_turned_divergent_are_still_listed(self):
        """VF-049: a run's base is a change id; once a rewrite gives it a new commit and a bookmark keeps the old one,
        the change is divergent, and its commits must still be listed."""
        self.jj("git", "init", str(self.root))
        self.jj("describe", "-m", "The base")
        base = self.jj("log", "--no-graph", "-r", "@", "-T", "change_id")
        old = self.jj("log", "--no-graph", "-r", "@", "-T", "commit_id")
        self.jj("new", "-m", "The run's work")
        self.jj("new")
        self.jj("describe", "-r", base, "-m", "The base, its trace lines rewritten")  # as sync.py commit does
        self.jj("bookmark", "create", "-r", old, "run-v0")  # the agent's bookmark on the old version
        self.assertIn("divergent", self.jj("log", "--no-graph", "-r", "all()", "-T", 'if(divergent, "divergent ", "")'))
        self.assertEqual([c.split(" ", 1)[1] for c in run_common.commits(self.root, base)], ["The run's work"])
        self.assertEqual(run_common.since_revset(old), old, "a commit id is taken as it is")
        self.assertEqual(run_common.head_change(self.root).split(" ", 1)[1], "The run's work")

    @cost("tool")
    def test_the_workspaces_of_a_repository_are_listed_with_their_folders_and_share_one_store(self):
        self.jj("git", "init", "--colocate", str(self.root))
        (self.root / "a.txt").write_text("one\n")
        self.jj("describe", "-m", "base")
        side = self.root.parent / "side with space"
        gone = self.root.parent / "gone"
        self.jj("workspace", "add", "--name", "side", str(side))
        self.jj("workspace", "add", "--name", "gone", str(gone))
        self.jj("workspace", "add", "--name", "forgotten", str(self.root.parent / "forgotten"))
        self.jj("workspace", "forget", "forgotten")
        shutil.rmtree(gone)  # its recorded root is still listed
        found = {"default": self.root, "side": side, "gone": gone}
        real, asked = run_common.jj, []

        def jj(where, *args, **more):
            self.assertIs(more.get("snapshot"), False)
            asked.append(args)
            if refuses and args[:3] == ("workspace", "list", "-T") and "root" in args[3]:
                return subprocess.CompletedProcess(args, 1, "", "Error: Failed to parse template")
            return real(where, *args, **more)

        with mock.patch.object(run_common, "jj", jj):
            for refuses in (False, True):
                asked.clear()
                self.assertEqual(run_common.workspaces(self.root), found)
                self.assertEqual(len(asked), 2 + len(found) if refuses else 1, asked)
                if refuses:
                    self.assertEqual({a[-1] for a in asked if a[:2] == ("workspace", "root")}, set(found))
        self.assertEqual(run_common.store(side), run_common.store(self.root))
        self.assertIsNone(run_common.store(self.root.parent / "nowhere"))
        (side / "new.txt").write_text("not yet seen by jj\n")
        self.assertNotIn("new.txt", run_common.jj(side, "diff", "--name-only", snapshot=False).stdout)  # the working copy is left unread
        self.assertIn("new.txt", run_common.jj(side, "diff", "--name-only").stdout)
        self.assertEqual(run_common.loops_in(self.root), [])  # no loop is at work in a made-up folder
        self.assertTrue(run_common.SESSION.fullmatch("00000000-0000-4000-8000-000000000001"))



class WhatARecordSaysOfThisMachine(unittest.TestCase):
    """run_common.portable: the words a tool puts into a committed record or a commit message name no home."""

    HOME = "/home/made-up-reader"

    def setUp(self):
        self.enterContext(mock.patch.object(Path, "home", classmethod(lambda cls: Path(self.HOME))))
        self.root = f"{self.HOME}/code/the-checkout"

    def test_a_path_in_the_checkout_is_relative_and_any_other_under_the_home_has_a_tilde(self):
        said = run_common.portable(f"single_run.py: {self.root}/llm-dlc/loops/x-setup.md has no `## Setup record` section "
                                   f"(the brief is {self.HOME}/code/briefs/x.md)", self.root)
        self.assertEqual(said, "single_run.py: llm-dlc/loops/x-setup.md has no `## Setup record` section (the brief is ~/code/briefs/x.md)")
        # A sibling checkout whose name begins as this one's is not this one, and the checkout itself is a place under the home.
        self.assertEqual(run_common.portable(f"{self.root}-other/a and {self.root}", self.root), "~/code/the-checkout-other/a and ~/code/the-checkout")
        self.assertEqual(run_common.portable(f"`{self.root}/a/b`, ({self.root}/c)", self.root), "`a/b`, (c)")
        # An address stays an address, and a client's folder for a project is the redactor's `-home-user`.
        self.assertEqual(run_common.portable(f"file://{self.root}/mirror/ and file://{self.HOME}/.cache/m/", self.root),
                         "file://~/code/the-checkout/mirror/ and file://~/.cache/m/")
        self.assertEqual(run_common.portable(f"{self.HOME}/.claude/projects/-home-made-up-reader-code-x/s.jsonl"),
                         "~/.claude/projects/-home-user-code-x/s.jsonl")
        self.assertEqual(run_common.portable("llm-dlc/loops/x.md is relative already, and /opt/jdk is nobody's home", self.root),
                         "llm-dlc/loops/x.md is relative already, and /opt/jdk is nobody's home")

    def test_the_checkouts_own_folder_is_a_place_under_the_home_and_is_not_cut_to_nothing(self):
        # Until 2026-12-06 the folder with its last slash was taken off before any character that is not a space:
        # `cd '' failed`, `error in : bad`, `()`.
        for said, clean in ((f"cd '{self.root}/' failed", "cd '~/code/the-checkout/' failed"),
                            (f"error in {self.root}/: bad", "error in ~/code/the-checkout/: bad"),
                            (f"({self.root}/), and no workspace at {self.root}/.", "(~/code/the-checkout/), and no workspace at ~/code/the-checkout/."),
                            (f"{self.root}/.jj/repo and {self.root}/@x and {self.root}/a.", ".jj/repo and @x and a."),
                            (f"it is {self.root}", "it is ~/code/the-checkout"), (f"at {self.HOME}", "at ~"), (f"at {self.HOME}.", "at ~.")):
            self.assertEqual(run_common.portable(said, self.root), clean)

    def test_what_it_returns_holds_neither_form_of_the_home_whatever_name_it_stood_in(self):
        # Generated records use the same literal substitutions as the log redactor.
        for said in (f"{self.HOME}s/x is another user's", f"/mnt/backup{self.HOME}/x", f"https://example.invalid{self.HOME}/x",
                     "an option --go-home-made-up-reader", f"{self.root}-other/a", f"file://{self.root}/m/", f"{self.HOME}", f"PATH={self.root}/bin:{self.HOME}/bin"):
            clean = run_common.portable(said, self.root)
            for literal, _ in run_common.home_forms():
                self.assertNotIn(literal, clean, said)
        self.assertEqual(run_common.portable(f"{self.HOME}s/x", self.root), "~s/x", "as the redactor writes it, for want of a boundary in its rules")

    def test_every_text_of_a_nested_record_is_made_portable_and_nothing_else_is_touched(self):
        self.assertEqual(run_common.portable_value(("a", (f"{self.root}/b", 3), {"c": (f"{self.HOME}/d",)}), self.root), ["a", ["b", 3], {"c": ["~/d"]}],
                         "a tuple is a list of a record, as JSON would write it")
        record ={"blocker": {"why": f"{self.root}/a.json is unreadable", "retries": 2, "held": None},
                  "changed": [f"{self.root}/llm-dlc/loops/b.md", f"{self.HOME}/briefs/b.md"], f"{self.HOME}/a-key": True}
        self.assertEqual(run_common.portable_value(record, self.root),
                         {"blocker": {"why": "a.json is unreadable", "retries": 2, "held": None},
                          "changed": ["llm-dlc/loops/b.md", "~/briefs/b.md"], f"{self.HOME}/a-key": True})
        for literal, _ in run_common.home_forms():
            self.assertNotIn(literal, json.dumps(run_common.portable_value(record["blocker"], self.root)))

    def test_working_parents_rejects_the_empty_jj_root_commit(self):
        fake = subprocess.CompletedProcess([], 0, run_common.JJ_ROOT_COMMIT + "\n", "")
        with mock.patch.object(run_common, "jj", return_value=fake):
            with self.assertRaisesRegex(run_common.Problem, "empty root commit"):
                run_common.working_parents(Path(self.root))
        good = subprocess.CompletedProcess([], 0, "a" * 40 + "\n", "")
        with mock.patch.object(run_common, "jj", return_value=good):
            self.assertEqual(run_common.working_parents(Path(self.root)), ["a" * 40])


if __name__ == "__main__":
    unittest.main()
