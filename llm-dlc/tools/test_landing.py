#!/usr/bin/env python3
"""Writer admission, watcher decisions, conflict parsing and idle workspace preparation.

The disposable checkout and commit stand-in are also used by the queue keeper and run tests.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from factory.landing import landing
import run_common

TOOLS = Path(__file__).resolve().parent
sys.path.append(str(TOOLS.parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402
# The keeper's readback test substitutes a failed post-commit check in this stand-in.
FAKE_SYNC = textwrap.dedent('''\
    import subprocess, sys
    if sys.argv[1] == "commit":
        args = sys.argv[2:]
        paths = args[1:args.index("-m")] if args[0] == "--only" else []
        message = "\\n\\n".join(args[i + 1] for i, a in enumerate(args) if a == "-m")  # each -m a paragraph, as sync.py takes them
        sys.exit(subprocess.run(["jj", "commit", "-m", message, *paths]).returncode)
''')
MESSAGE = ("Merge the run made-up into the line", "Its agent worked in a workspace of its own while this line moved on.")


class Fixture(unittest.TestCase):
    """A made-up checkout: a jj repository with sync.py's stand-in, and the directory of a run named made-up."""
    FILES: dict[str, str] = {}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name).resolve()
        self.root = base / "root"
        self.statuses = base / "statuses"
        self.statuses.mkdir()
        (base / "jj-config.toml").write_text("")
        env = {"JJ_USER": "Made Up", "JJ_EMAIL": "made-up@example.com", "JJ_CONFIG": str(base / "jj-config.toml"),
               "STATUSES": str(self.statuses), "XDG_STATE_HOME": str(base / "state")}
        self.env = mock.patch.dict(os.environ, env)
        self.env.start()
        files = {".gitignore": "llm-dlc/loop-summaries/\n", "llm-dlc/tools/sync.py": FAKE_SYNC, "sessions/base": "",
                 "llm-dlc/index.json": "base\n", "lib.txt": "one\n", **self.FILES}
        for path, text in files.items():
            (self.root / path).parent.mkdir(parents=True, exist_ok=True)
            (self.root / path).write_text(text)
        self.jj(self.root, "git", "init", "--colocate")
        self.jj(self.root, "commit", "-m", "base: a made-up checkout")
        self.run = run_common.Run(self.root, self.root / "llm-dlc" / "loop-summaries" / "single-made-up")
        self.run.name = "made-up"

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def jj(self, where: Path, *args: str) -> str:
        r = subprocess.run(["jj", *args], cwd=where, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def write(self, path: str, text: str, where: Path | None = None, message: str | None = None) -> None:
        where = where or self.root
        (where / path).parent.mkdir(parents=True, exist_ok=True)
        (where / path).write_text(text)
        if message:
            self.jj(where, "commit", "-m", message)

    def workspace(self, name: str = "ws") -> Path:
        folder = self.root.parent / f"root-{name}"
        self.jj(self.root, "workspace", "add", "--name", name, "-r", "@-", str(folder))
        return folder

    def head(self, template: str = "commit_id") -> str:
        return self.jj(self.root, "log", "--no-graph", "-r", "@-", "-T", template)


@cost("tool")
class Landing(Fixture):
    @cost("tool")
    def test_a_queue_read_during_a_merge_uses_one_committed_parent_for_every_kind_of_evidence(self):
        from factory.briefs import brief_queue
        root, base = self.root, self.head()
        review = "verification/projects/made/up/7/edition/review.json"
        self.write(review, '{"side":"first"}')
        (root / "asset.zip").write_bytes(bytes([255, 0, 1]))
        self.jj(root, "commit", "-m", "first parent evidence")
        first = self.head()
        self.jj(root, "new", base)
        self.write(review, '{"side":"second"}')
        self.write("other", "second", message="second parent evidence")
        second = self.head()
        self.jj(root, "new", first, second)
        self.assertEqual(landing.commit_id(root, "@-"), first)
        with self.assertRaisesRegex(landing.Problem, "names 2 commits"):
            landing.commit_id(root, f"{first} | {second}")
        self.assertEqual(brief_queue.Landed(root).json(review), {"side": "first"})
        self.assertEqual(brief_queue.landed_bytes(root, "asset.zip"), bytes([255, 0, 1]))
        self.assertIsNone(brief_queue.landed_bytes(root, "other"))

    @cost("tool")
    def test_of_llm_dlc_readme_only_a_change_to_its_session_table_is_trace_output(self):
        table = f"# Changes\n\n{landing.INDEX_BEGIN}\n| a session |\n{landing.INDEX_END}\n\nWritten by people.\n"
        self.write("llm-dlc/README.md", table, message="the page with its table")
        self.write("llm-dlc/README.md", table.replace("| a session |", "| a session |\n| another |"))
        self.assertTrue(landing.regenerable(self.root, "llm-dlc/README.md"))
        self.write("llm-dlc/README.md", table.replace("Written by people.", "Edited by a session."))
        self.assertFalse(landing.regenerable(self.root, "llm-dlc/README.md"))
        self.assertTrue(landing.regenerable(self.root, "llm-dlc/decisions/made-up.md"))
        self.assertFalse(landing.regenerable(self.root, "llm-dlc/decisions/made-up.jsonl"))
        self.assertFalse(landing.regenerable(self.root, "llm-dlc/loops/made-up.md"))


class OntoTheLine(Fixture):
    @cost("tool")
    def test_an_idle_workspace_is_moved_to_the_lines_last_commit(self):
        self.assertEqual(landing.onto_line(self.root, "later"), "made by the run's start")  # no such workspace yet
        folder = self.workspace()
        self.assertEqual(landing.onto_line(self.root, "ws"), "on the line already")
        self.write("lib.txt", "two\n", message="the line moves")
        self.write("llm-dlc/index.json", "stale\n", folder)  # trace output a sync.py run left in the workspace
        self.jj(folder, "status")
        with mock.patch.object(landing, "loops_in", return_value=[7]), self.assertRaisesRegex(run_common.Problem, "a loop is at work"):
            landing.onto_line(self.root, "ws")
        self.assertTrue(landing.onto_line(self.root, "ws").startswith("moved onto "))
        self.assertEqual((folder / "lib.txt").read_text(), "two\n")
        self.assertEqual((folder / "llm-dlc/index.json").read_text(), "base\n")


class TheSyncLock(unittest.TestCase):
    def test_it_is_the_lock_sync_py_takes_on_the_repository(self):
        sys.path.insert(0, str(TOOLS))
        from factory.older import sync
        with mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(sync.STATE.parent)}):
            self.assertEqual(landing.sync_lock_path(sync.REPO), sync.Operation("check").lock_path)


class LandingDecisions(unittest.TestCase):
    def test_writer_checks_reverse_ancestry_only_when_needed(self):
        from factory.landing import writer_workspace

        for incoming, responses, expected in (("line", [True], "already"), ("tip", [True], "forward"),
                                              ("tip", [False, True], "already"), ("tip", [False, False], "merge")):
            with self.subTest(expected=expected, incoming=incoming):
                authority = mock.Mock()
                authority.ancestor.side_effect = responses
                self.assertEqual(writer_workspace._movement(authority, "line", incoming), expected)
                calls = [mock.call("line", incoming), mock.call(incoming, "line")]
                self.assertEqual(authority.ancestor.call_args_list, calls[:len(responses)])


class WriterLanding(unittest.TestCase):
    def setUp(self):
        from factory.landing import writer_workspace
        self.request = SimpleNamespace(root=Path("made-up"), name="example", dir=None)
        self.configured = self.enterContext(mock.patch.object(writer_workspace, "configured"))
        self.admit = self.enterContext(mock.patch.object(writer_workspace, "land"))
        self.enterContext(mock.patch.object(landing, "jj", side_effect=AssertionError("direct checkout change")))

    def test_no_writer_refuses_before_opening_an_attempt_or_touching_the_checkout(self):
        self.configured.return_value = None
        with mock.patch.object(landing.timing, "attempt") as attempt, self.assertRaisesRegex(landing.Problem, "writer status"):
            landing.land(self.request, "ws")
        self.configured.assert_called_once_with(self.request.root)
        attempt.assert_not_called()
        self.admit.assert_not_called()

    def test_a_writer_lookup_failure_cannot_start_a_landing(self):
        self.configured.side_effect = OSError("unreadable")
        with self.assertRaisesRegex(OSError, "unreadable"):
            landing.land(self.request, "ws")
        self.admit.assert_not_called()

    def test_an_admission_uses_the_supplied_writer_and_retry_budget(self):
        self.admit.return_value = {"landed": "accepted", "commit": "admitted", "receipt": "receipt"}
        result = landing.land(self.request, "producer", MESSAGE, attempts=3)
        self.admit.assert_called_once_with(self.request, "producer", MESSAGE, self.configured.return_value, attempts=3)
        self.assertEqual((result["commit"], result["receipt"], result["timing"]["outcome"]), ("admitted", "receipt", "landed"))

    def test_a_pending_checkout_does_not_lose_an_existing_receipt(self):
        self.admit.return_value = {"landed": "satisfied", "workspaceView": {"state": "pending"}, "receipt": "original"}
        result = landing.land(self.request, "ws")
        self.assertEqual((result["receipt"], result["workspaceView"]["state"]), ("original", "pending"))
        self.admit.assert_called_once_with(self.request, "ws", None, self.configured.return_value, attempts=1)

    def test_the_dispatcher_does_not_retry_a_writer_refusal(self):
        self.admit.side_effect = landing.Problem("producer moved")
        with self.assertRaisesRegex(landing.Problem, "producer moved"):
            landing.land(self.request, "ws", attempts=3)
        self.admit.assert_called_once()


class RunPreparation(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.request = SimpleNamespace(root=self.root, name="made-up")

    def test_landing_commits_only_its_runs_appended_watcher_decisions(self):
        import io
        import json
        import decisions
        import test_decisions

        folder = self.root / "llm-dlc/decisions"
        name = "single-" + self.request.name
        with mock.patch("sys.stdout", io.StringIO()):
            code = decisions.main(["record", name], root=folder, stdin=io.StringIO(json.dumps(test_decisions.decided())))
        self.assertEqual(code, 0)
        draft = self.root / "another-author.md"
        draft.write_text("keep this draft")
        record = folder / (name + ".jsonl")
        path = record.relative_to(self.root).as_posix()
        committed = {}

        def jj(root, command, *args, **kw):
            if command == "diff":
                self.assertEqual(args[-2:], (path, path.removesuffix(".jsonl") + ".md"))
                return subprocess.CompletedProcess([], 0, path)
            self.assertEqual(command, "file")
            self.assertEqual(args[-1], path)
            text = "\n".join(committed) if args[0] == "list" else committed[path]
            return subprocess.CompletedProcess([], 0, text)

        def commit(argv, **kwargs):
            self.assertEqual(kwargs["cwd"], self.root)
            self.assertEqual(argv[2:4], ["commit", "--only"])
            for selected in argv[4:argv.index("-m")]:
                committed[selected] = (self.root / selected).read_text()
            return subprocess.CompletedProcess([], 0, "")

        with mock.patch.object(landing, "jj", jj), mock.patch.object(landing, "working_parents", return_value=["line"]), \
                mock.patch.object(landing.subprocess, "run", side_effect=commit) as save:
            landing.commit_pending_decisions(self.request)
            self.assertEqual(set(committed), {path, f"llm-dlc/decisions/{name}.md"})
            self.assertEqual(draft.read_text(), "keep this draft")
            self.assertTrue(committed[path].strip())
            record.write_text(record.read_text().replace("Runtime adapts", "Changed after landing"))
            with self.assertRaisesRegex(landing.Problem, "previously recorded decisions"):
                landing.commit_pending_decisions(self.request)
            save.assert_called_once()

    def test_a_workspace_with_work_the_line_lacks_or_uncommitted_files_is_not_moved(self):
        folder = self.root / "worker"
        folder.mkdir()
        self.enterContext(mock.patch.object(landing, "workspaces", return_value={"ws": folder}))
        self.enterContext(mock.patch.object(landing, "_canonical_line_tip", return_value="line"))
        self.enterContext(mock.patch.object(landing, "commit_id", return_value="producer"))
        self.enterContext(mock.patch.object(landing, "loops_in", return_value=[]))
        included = self.enterContext(mock.patch.object(landing, "is_ancestor", return_value=False))
        jj = self.enterContext(mock.patch.object(landing, "jj"))
        for already, dirty, reason in ((False, "", "has commits the line lacks: land its run first"),
                                       (True, "unfinished.txt\n", "has uncommitted files (unfinished.txt)")):
            included.return_value = already
            jj.return_value.stdout = dirty
            with self.assertRaises(run_common.Problem) as refused:
                landing.onto_line(self.root, "ws")
            self.assertIn(reason, str(refused.exception))
        self.assertEqual(jj.call_args_list, [mock.call(folder, "diff", "-r", "@", "--name-only")] * 2)
        included.assert_called_once_with(self.root, "producer", "line")


class ConflictListing(unittest.TestCase):
    """What jj 0.47 prints for `jj resolve --list`: a path is padded to a column only up to 35 characters, so a
    longer one, which every trace file's is, is followed by a single space."""

    LONG = "llm-dlc/traces/2dca147d-0000-4000-8000-00000000made/manifest.json"
    LISTING = ("llm-dlc/index.json                     2-sided conflict\n"
               f"{LONG} 2-sided conflict\n"
               "a file with  two spaces.txt 3-sided conflict including 1 deletion\n")

    def test_a_long_path_is_read_as_a_short_one_is(self):
        self.assertEqual(landing.listed_conflicts(self.LISTING), ["llm-dlc/index.json", self.LONG, "a file with  two spaces.txt"])

    def test_a_merge_where_only_one_sessions_trace_files_met_is_listed_and_not_called_unrecognized(self):
        # The same session committed on both lines, and nothing else met: every conflicted path is a long one. Until
        # 2026-12-03 this ended the landing before anything was regenerated.
        answer = subprocess.CompletedProcess([], 0, f"{self.LONG} 2-sided conflict\n", "")
        with mock.patch.object(landing, "jj", return_value=answer):
            self.assertEqual(landing.conflicted(Path(".")), [self.LONG])
        strange = subprocess.CompletedProcess([], 0, f"{self.LONG} 2-sided conflict\nsomething jj never printed before\n", "")
        with mock.patch.object(landing, "jj", return_value=strange), self.assertRaisesRegex(landing.Problem, "unrecognized jj conflict listing"):
            landing.conflicted(Path("."))
        none = subprocess.CompletedProcess([], 2, "", "Error: No conflicts found at this revision")
        with mock.patch.object(landing, "jj", return_value=none):
            self.assertEqual(landing.conflicted(Path(".")), [])


if __name__ == "__main__":
    unittest.main()
