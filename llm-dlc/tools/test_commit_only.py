#!/usr/bin/env python3
"""Tests for `sync.py commit --only`: the commit made beside the working copy and what stays uncommitted in it, on
a real jj repository in a temporary directory, and what `pipeline.py commit-paths` names for the result collector.
The shared working copy with a merge in progress is in test_shared_working_copy.py.
Run: python3 llm-dlc/tools/test_commit_only.py"""
from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import sync

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class CommitOnly(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "root"
        self.root.mkdir()
        (Path(self.tmp.name) / "jj-config.toml").write_text("")
        self.env = mock.patch.dict(os.environ, {"JJ_USER": "Made Up", "JJ_EMAIL": "made-up@example.com",
                                                "JJ_CONFIG": str(Path(self.tmp.name) / "jj-config.toml")})
        self.env.start()
        self.patch = mock.patch.object(sync, "jj", lambda *args: subprocess.run(["jj", "--quiet", *args], cwd=self.root,
                                                                                capture_output=True, text=True))
        self.patch.start()
        self.write("verification/results/old/result.json", "{}\n")
        self.write("lib/a.txt", "one\n")
        self.jj("git", "init", "--colocate")
        self.jj("commit", "-m", "base")

    def tearDown(self):
        self.patch.stop()
        self.env.stop()
        self.tmp.cleanup()

    def jj(self, *args: str) -> str:
        r = subprocess.run(["jj", *args], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def write(self, path: str, text: str) -> None:
        (self.root / path).parent.mkdir(parents=True, exist_ok=True)
        (self.root / path).write_text(text)

    def commit(self, only: list[str], message: str) -> list[str]:
        """What cmd_commit does around its sync: the commit beside the working copy, then the trace files into it."""
        made = sync.beside(only, message)
        sync.traces_into(made, self.jj("log", "--no-graph", "-r", "@", "-T", "commit_id").strip())
        return made["theirs"]

    @cost("tool")
    def test_the_commit_takes_the_named_paths_and_leaves_the_rest_uncommitted_as_it_was(self):
        self.write("verification/results/new/result.json", '{"status": "passed"}\n')  # the collector's
        self.write("examples/README.md", "table\n")
        self.write("lib/a.txt", "two\n")  # another session's: modified, added, and a file in a folder not named
        self.write("lib/b.txt", "new\n")
        self.write("examples/123/notes.md", "theirs\n")
        theirs = self.commit(["verification", "examples/README.md"], "Record verification results")
        self.assertEqual(sorted(theirs), ["examples/123/notes.md", "lib/a.txt", "lib/b.txt"])
        self.assertEqual(sorted(self.jj("diff", "-r", "@-", "--name-only").split()),
                         ["examples/README.md", "verification/results/new/result.json"])
        self.assertEqual(self.jj("log", "--no-graph", "-r", "@-", "-T", "description").strip(), "Record verification results")
        self.assertEqual(sorted(self.jj("diff", "-r", "@", "--name-only").split()), ["examples/123/notes.md", "lib/a.txt", "lib/b.txt"])
        self.assertEqual(((self.root / "lib/a.txt").read_text(), (self.root / "lib/b.txt").read_text()), ("two\n", "new\n"))
        self.assertEqual(self.jj("log", "--no-graph", "-r", "@", "-T", "description"), "")  # still nobody's commit
        self.assertNotIn("wip", self.jj("log", "--no-graph", "-r", "all()", "-T", 'description ++ "\\n"'))

    @cost("tool")
    def test_thousands_of_other_files_are_left_where_they_are_by_one_short_command(self):
        for i in range(600):  # as an example's records are, added by one session while another commits its own
            self.write(f"examples/901-made-up/records/calls/abc/cases/p{i}/native.json", "[]\n")
        self.write('lib/odd "name" here.txt', "theirs too\n")
        self.write("verification/findings.md", "VF-1\n")
        calls, real = [], sync.jj
        with mock.patch.object(sync, "jj", lambda *args: calls.append(args) or real(*args)):
            theirs = self.commit(["verification"], "Record a finding")
        self.assertEqual(len(theirs), 601)
        squash = next(args for args in calls if args[0] == "squash")
        self.assertLess(sum(len(a) for a in squash), 200)  # it names what it takes; the other paths are not on the line
        self.assertNotIn("split", [args[0] for args in calls])  # nothing of theirs is put into a commit, even for a moment
        self.assertEqual(self.jj("diff", "-r", "@-", "--name-only").split(), ["verification/findings.md"])
        self.assertEqual(len(self.jj("diff", "-r", "@", "--name-only").splitlines()), 601)
        self.assertEqual(sync.listed(theirs, most=2).split(" and ")[1], "599 more")
        self.assertEqual(sync.listed(["a", "b"]), "a b")

    @cost("tool")
    def test_a_pile_of_commits_on_neither_develop_nor_main_is_warned_of_and_a_few_are_not(self):
        self.assertEqual(sync.unpublished_commits(), [])  # one commit, far from many
        for i in range(3):
            self.write("lib/a.txt", f"{i}\n")
            self.jj("commit", "-m", f"change {i}")
        with mock.patch.object(sync, "UNPUBLISHED_MANY", 4):
            (warning,) = sync.unpublished_commits()
            self.assertIn("4 commits of this line are on neither develop nor main", warning)
            self.assertIn("sync.py checkpoint --rev REV", warning)
            self.jj("bookmark", "create", "main", "-r", "@--")  # what is on main is published, and no longer counts
            self.jj("config", "set", "--repo", 'revset-aliases."trunk()"', "main")
            self.assertEqual(sync.unpublished_commits(), [])

    @cost("tool")
    def test_a_late_edit_to_an_excluded_new_file_does_not_publish_a_conflict(self):
        self.write("jobs/ours.txt", "job")
        self.write("lib/theirs.txt", "first edit")
        made = sync.beside(["jobs"], "Only the job")
        since = self.jj("log", "-r", "@", "--no-graph", "-T", "commit_id").strip()
        self.write("lib/theirs.txt", "second edit")  # the disk stays live while the commit's sync writes its trace
        self.write("lib/late.txt", "a new file")
        sync.traces_into(made, since)
        self.assertEqual(self.jj("log", "-r", "@- & conflicts()", "--no-graph", "-T", "change_id"), "")
        self.assertEqual(self.jj("diff", "-r", "@-", "--name-only").split(), ["jobs/ours.txt"])
        self.assertEqual((self.root / "lib/theirs.txt").read_text(), "second edit")
        self.assertEqual((self.root / "lib/late.txt").read_text(), "a new file")

    @cost("tool")
    def test_with_nothing_else_changed_the_working_copy_is_left_empty(self):
        self.write("verification/findings.md", "VF-1\n")
        self.assertEqual(self.commit(["verification"], "Record a finding"), [])
        self.assertEqual(self.jj("diff", "-r", "@-", "--name-only").split(), ["verification/findings.md"])
        self.assertEqual(self.jj("diff", "-r", "@", "--name-only"), "")

    @cost("tool")
    def test_only_takes_its_paths_up_to_the_message(self):
        self.assertEqual(sync.only_paths(["--only", "verification/", "examples/README.md", "-m", "S", "-m", "P"]),
                         (["verification", "examples/README.md"], ["-m", "S", "-m", "P"]))
        self.assertEqual(sync.only_paths(["-m", "S"]), (None, ["-m", "S"]))
        self.assertEqual(sync.only_paths(["--only", "-m", "S"])[0], [])  # no path named: cmd_commit refuses it


class AFoldedCommitNamesTwoLogs(unittest.TestCase):
    """VF-096: a fold (jj squash of one change into another) keeps both descriptions, so one commit can carry two
    trailers of the same session. The manifest records both logs, keeps both stored, and counts both as referenced:
    before the fix the second was recorded nowhere, finalize_logs deleted its only stored copy, and a promotion
    found it missing."""

    def test_both_logs_of_a_session_are_recorded_kept_and_referenced(self):
        sid, first, second, current = "01a20c2d-0000-7000-8000-000000000000", "a" * 64, "b" * 64, "c" * 64
        description = f"Summary\n\nBody\n\n{sync.TRAILER}: {sid} sha256:{first}\n{sync.TRAILER}: {sid} sha256:{second}\n"
        folded = {"change_id": "zzzz", "commit_id": "1" * 40, "immutable": True, "description": description}
        at = {"change_id": "atat", "commit_id": "2" * 40, "immutable": False, "description": ""}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(sync, "TRACES", Path(d)):
            logs = Path(d) / sid / "logs"
            logs.mkdir(parents=True)
            for sha in (first, second, current, "d" * 64):          # the last one nothing references
                (logs / f"{sha}.jsonl.gz").write_bytes(b"")
            m = {"log": {"sha256": current}, "subagents": [], "logs": {}}
            with mock.patch.object(sync, "jj_commits", side_effect=lambda revset: [at] if revset == "@" else [folded]), \
                    mock.patch.object(sync, "log_info", return_value={"bytes": 0, "lines": 0, "gzip_bytes": 0}):
                sync.link_commits(sid, m, current=False)
                sync.finalize_logs(sid, m)
            entry, = m["commits"]
            self.assertEqual((entry["log_sha256"], entry["also_log_sha256"]), (first, [second]))
            self.assertEqual(sync.commit_logs(entry), [first, second])
            self.assertEqual(sorted(m["logs"]), sorted([first, second, current]))
            self.assertEqual(sorted(f.name.split(".")[0] for f in logs.iterdir()), sorted([first, second, current]))
        # A commit with one trailer of the session is recorded as before: no `also_log_sha256` key.
        single = {**folded, "description": f"Summary\n\n{sync.TRAILER}: {sid} sha256:{first}\n"}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(sync, "TRACES", Path(d)):
            (Path(d) / sid).mkdir()
            m = {"log": {"sha256": current}, "subagents": [], "logs": {}}
            with mock.patch.object(sync, "jj_commits", side_effect=lambda revset: [at] if revset == "@" else [single]):
                sync.link_commits(sid, m, current=False)
            self.assertNotIn("also_log_sha256", m["commits"][0])
            self.assertEqual(sync.commit_logs(m["commits"][0]), [first])



class NoHomeInWhatIsPublishedAsWritten(unittest.TestCase):
    """A commit's message and the queue's records are published as they were written. A message that names this
    machine's home is refused before the commit exists, and a new line of the records that does is the same error
    in `check`; what the published line already holds stands, for a person to decide. On CommitOnly's repository."""

    HOME = "/home/made-up-reader"
    jj, write, tearDown = CommitOnly.jj, CommitOnly.write, CommitOnly.tearDown

    def setUp(self):
        CommitOnly.setUp(self)
        self.enterContext(mock.patch.object(Path, "home", classmethod(lambda cls: Path(self.HOME))))
        self.enterContext(mock.patch.object(sync, "REPO", self.root))

    def descriptions(self) -> str:
        return self.jj("log", "--no-graph", "-r", "all()", "-T", 'description ++ "\\n"')

    def test_a_message_that_names_this_machines_home_is_refused_before_any_commit_exists(self):
        self.write("lib/a.txt", "two\n")
        before = self.jj("log", "--no-graph", "-r", "all()", "-T", 'commit_id ++ "\\n"')
        for args in (["-m", "Set the entry aside", "-m", f"single_run.py: {self.HOME}/code/the-checkout/llm-dlc/loops/x.md has no record"],
                     ["--only", "lib", "-m", f"Record what {self.HOME}/.cache held"],
                     ["-m", "Read the session", "-m", "It is in ~/.claude/projects/-home-made-up-reader-code-x"]):
            err = io.StringIO()
            with mock.patch.object(sync, "cmd_sync", side_effect=AssertionError("nothing is synced for a refused message")), \
                    mock.patch.object(sync, "beside", side_effect=AssertionError("no commit is made beside the working copy for one")), \
                    contextlib.redirect_stderr(err):
                self.assertEqual(sync.cmd_commit(args), 2)
            self.assertIn("no commit was made: the message names this machine's home directory (1 time(s))", err.getvalue())
            self.assertIn("relative to the repository's root, or with `~`", err.getvalue())
            self.assertNotIn(self.HOME, err.getvalue())
        self.assertEqual(self.jj("log", "--no-graph", "-r", "all()", "-T", 'commit_id ++ "\\n"'), before, "no commit, and no description, was made")
        self.assertNotIn("made-up-reader", self.descriptions())
        self.assertEqual(self.jj("diff", "-r", "@", "--name-only").split(), ["lib/a.txt"])
        # The same words as a record may carry them go through to the commit's own steps.
        with mock.patch.object(sync, "beside", side_effect=KeyError("reached")), self.assertRaises(KeyError):
            sync.cmd_commit(["--only", "lib", "-m", "Record what ~/.cache held, and llm-dlc/loops/x.md"])

    def test_a_new_line_of_the_queues_records_that_names_the_home_is_an_error_and_a_published_one_stands(self):
        blocked = '{"action": "dead-letter", "blocker": {"why": "%s/code/the-checkout/llm-dlc/loops/x-setup.md has no record"}}\n' % self.HOME
        resolved = f"- Resolved from, in order: `file://{self.HOME}/.cache/mirror/`.\n"
        self.write("llm-dlc/loops/queue.jsonl", '{"action": "add"}\n' + blocked)
        self.write("llm-dlc/loops/x-setup.md", "# Setup\n\n" + resolved)
        self.jj("commit", "-m", "what the published line holds")
        self.jj("bookmark", "create", "main", "-r", "@-")
        self.jj("config", "set", "--repo", 'revset-aliases."trunk()"', "main")
        errors, notes = sync.record_home_lines()
        self.assertEqual(errors, [])
        self.assertEqual(len(notes), 1)
        self.assertIn("2 different line(s) of the queue's records (llm-dlc/loops, and each setup's setup-record) on the published line name this machine's home", notes[0])
        # After it: a tool quotes the standing blocker again (new), a setup record is taken into its brief (a copy of a
        # standing line), a round's results quote the path (new), a line that names it with `~`, and a job's log
        # outside the queue's records, which is the pipeline's own.
        self.write("llm-dlc/loops/queue.jsonl", '{"action": "add"}\n' + blocked + '{"action": "next"}\n'
                   + blocked.replace("dead-letter", "unblocked") + blocked.replace("dead-letter", "release"))
        self.write("llm-dlc/loops/x.md", "# The brief\n\n## Setup record\n\n" + resolved + "- The mirror is ~/.cache/mirror.\n")
        self.write("llm-dlc/loops/rounds/x/1/results/r.md", f"| a | blocked | {self.HOME}/code/the-checkout/y.md is gone |\n")
        self.write("llm-dlc/loops/rounds/x/1/results/s.md", "A session's folder is -home-made-up-reader-code-x.\n")
        self.write("verification/results/new/log.txt", f"javac {self.HOME}/.cache/jdk/bin/javac\n")
        # A setup's record where `jobs/setup.py record` keeps it is held to it; the request beside it, whose mirror
        # the resolution reads by its real address, is not.
        self.write("verification/setups/made-up/setup-record.md", "# Setup record of made-up\n\n" + resolved.replace("mirror", "another-mirror"))
        self.write("verification/setups/made-up/request.json", '{"resolveFrom": ["file://%s/.cache/mirror/"]}\n' % self.HOME)
        self.jj("commit", "-m", "what the line added")
        errors, notes = sync.record_home_lines()
        self.assertIn("verification/setups/made-up/setup-record.md names this machine's home directory in 1 line(s)", errors.pop())
        self.assertEqual(len(errors), 3, errors)
        self.assertIn("llm-dlc/loops/queue.jsonl names this machine's home directory in 2 line(s) the published line does not hold "
                      "(line 4 is the first). Write the path relative to the repository's root, or with `~`", errors[0])
        self.assertIn("llm-dlc/loops/rounds/x/1/results/r.md names this machine's home directory in 1 line(s) the published line does not "
                      "hold (line 1).", errors[1])
        self.assertTrue(errors[2].startswith("llm-dlc/loops/rounds/x/1/results/s.md names"))
        self.assertNotIn(self.HOME, "".join(errors + notes))
        self.assertEqual(len(notes), 1)
        # A later commit that changes the lines settles it; nothing is rewritten.
        self.write("llm-dlc/loops/queue.jsonl", '{"action": "add"}\n' + blocked + '{"action": "next"}\n'
                   + (blocked.replace("dead-letter", "unblocked") + blocked.replace("dead-letter", "release")).replace(self.HOME + "/code/the-checkout/", ""))
        self.write("llm-dlc/loops/rounds/x/1/results/r.md", "| a | blocked | y.md is gone |\n")
        self.write("llm-dlc/loops/rounds/x/1/results/s.md", "A session's folder is -home-user-code-x.\n")
        self.write("verification/setups/made-up/setup-record.md", "# Setup record of made-up\n\n- Resolved from, in order: `file://~/.cache/another-mirror/`.\n")
        self.jj("commit", "-m", "the lines, changed")
        self.assertEqual(sync.record_home_lines()[0], [])
        self.assertIn("what the line added", self.descriptions())

    def test_a_line_committed_where_the_rule_had_not_arrived_is_counted_and_one_committed_after_it_is_an_error(self):
        # The landing that brings this rule to a checkout merges what the queue's code before it wrote since the last
        # checkpoint, and a run's workspace made before it lands later still. The log is never edited, and a landing
        # reports a failing check as its own failure: such lines are counted, and published as written.
        line = lambda action: '{"action": "%s", "blocker": {"why": "%s/code/the-checkout/x.md has no record"}}\n' % (action, self.HOME)
        self.write("llm-dlc/tools/sync.py", "def cmd_check():\n    pass\n")          # this repository's tool, before the rule
        self.write("llm-dlc/loops/queue.jsonl", '{"action": "add"}\n')
        self.jj("commit", "-m", "what the published line holds")
        self.jj("bookmark", "create", "main", "-r", "@-")
        self.jj("config", "set", "--repo", 'revset-aliases."trunk()"', "main")
        self.write("llm-dlc/loops/queue.jsonl", '{"action": "add"}\n' + line("dead-letter"))
        self.jj("commit", "-m", "the queue's code before the rule sets an entry aside")
        errors, notes = sync.record_home_lines()
        self.assertEqual(errors, [])
        self.assertIn("1 line(s) of the queue's records that name this machine's home directory were committed where the rule against it had "
                      "not arrived", notes[0])
        self.write("llm-dlc/tools/sync.py", "def cmd_check():\n    pass\n\n\ndef record_home_lines():\n    pass\n")
        self.jj("commit", "-m", "the rule arrives")
        self.assertEqual(sync.record_home_lines()[0], [], "the landing that brings the rule does not fail on what stood before it")
        self.write("llm-dlc/loops/queue.jsonl", '{"action": "add"}\n' + line("dead-letter") + line("unblocked"))
        self.jj("commit", "-m", "a line written with the rule there")
        (error,), notes = sync.record_home_lines()
        self.assertIn("llm-dlc/loops/queue.jsonl names this machine's home directory in 1 line(s) the published line does not hold (line 3).", error)
        self.assertEqual(len(notes), 1)

    def test_on_a_line_with_nothing_published_every_such_line_is_new_and_one_that_is_published_whole_has_none(self):
        self.write("llm-dlc/loops/queue.jsonl", '{"why": "%s/x"}\n' % self.HOME)
        self.jj("commit", "-m", "a record")
        (error,), notes = sync.record_home_lines()
        self.assertIn("llm-dlc/loops/queue.jsonl names this machine's home directory in 1 line(s)", error)
        self.assertEqual(notes, [])
        self.jj("bookmark", "create", "main", "-r", "@-")
        self.jj("config", "set", "--repo", 'revset-aliases."trunk()"', "main")
        errors, notes = sync.record_home_lines()
        self.assertEqual((errors, len(notes)), ([], 1))

    def test_the_two_forms_are_the_redactors_own_and_the_run_tools_write_the_same_replacements(self):
        import run_common
        self.assertEqual(sync.home_literals(), [(self.HOME, "~"), ("-home-made-up-reader", "-home-user")])
        self.assertEqual(run_common.home_forms(), sync.home_literals())
        self.assertEqual(sync.home_named(f"{self.HOME}/a and {self.HOME}/b and -home-made-up-reader-x"), 3)
        self.assertEqual(sync.home_named(run_common.portable(f"{self.HOME}/a and -home-made-up-reader-x")), 0)

    def test_a_name_that_only_holds_the_homes_words_is_refused_as_the_redactor_reads_it_and_the_refusal_says_so(self):
        # The redactor's two literals have no boundary, and the check after a commit reads the manifest's copy of the
        # message with them: a message that passed here with `/home/made-up-readers` in it would be that check's error.
        # So such a name is refused too, and whoever is refused is told that it is not the home it was taken for.
        self.assertEqual((sync.home_named(f"{self.HOME}/a, {self.HOME}. and -home-made-up-reader-code-x"), sync.home_in_other_names(
            f"{self.HOME}/a, {self.HOME}. and -home-made-up-reader-code-x")), (3, 0))
        others = f"{self.HOME}s/x, /mnt/backup{self.HOME}/x, {self.HOME}.bak and --go-home-made-up-reader"
        self.assertEqual((sync.home_named(others), sync.home_in_other_names(others)), (4, 4))
        err = io.StringIO()
        with mock.patch.object(sync, "beside", side_effect=AssertionError("no commit is made")), contextlib.redirect_stderr(err):
            self.assertEqual(sync.cmd_commit(["-m", "Read the other user's files", "-m", f"They are in {self.HOME}s/x, beside {self.HOME}/y"]), 2)
        self.assertIn("names this machine's home directory (2 time(s))", err.getvalue())
        self.assertIn("1 of them is another name that holds the home's words", err.getvalue())
        self.assertNotIn(self.HOME, err.getvalue())
        self.assertEqual(sync.without_home(others), "~s/x, /mnt/backup~/x, ~.bak and --go-home-user")

    def test_a_reason_for_the_allow_list_that_names_the_home_is_refused_before_anything_is_recorded(self):
        # Until 2026-12-06 `allow propose` wrote the list and then asked for the commit: with nothing else changed the
        # commit was refused and the proposal stayed uncommitted, and with other work in the working copy it was made
        # by `jj commit` directly, with the path in its message.
        nothing = AssertionError("nothing is read or written for a refused reason")
        err = io.StringIO()
        with mock.patch.object(sync, "load_allowlist", lambda: {}), mock.patch.object(sync, "save_allowlist", side_effect=nothing), \
                mock.patch.object(sync, "load_findings_cache", side_effect=nothing), contextlib.redirect_stderr(err):
            self.assertEqual(sync.cmd_allow(["propose", "0a1b2c3d", "--reason", f"the mirror under {self.HOME}/.cache is this machine's own"]), 2)
        self.assertIn("nothing was proposed: the reason names this machine's home directory", err.getvalue())
        self.assertNotIn(self.HOME, err.getvalue())
        self.assertIsNone(sync.reason_names_home("the mirror under ~/.cache is this machine's own", "proposed"))
        # A reason on file from before (an approval of an old proposal): the list's own commit carries no home, by
        # either way it is made.
        said = []
        self.enterContext(mock.patch.object(sync, "ALLOWLIST", self.root / "llm-dlc/allowlist.json"))
        # Other work in the working copy: the list alone is committed, by `jj commit` directly.
        with mock.patch.object(sync, "jj", lambda *args: said.append(args) or subprocess.CompletedProcess(args, 0, "", "")), \
                mock.patch.object(sync, "jj_commits", lambda *a, **k: [{"description": ""}]), \
                mock.patch.object(sync, "uncommitted_work", lambda: ["lib/a.txt", "llm-dlc/allowlist.json"]), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(sync.commit_allowlist_file("Allow list: a person approved 0a1b2c3d", f"0a1b2c3d  path: under {self.HOME}/.cache"), 0)
        (command,) = said
        self.assertEqual((command[0], command[-1]), ("commit", "Allow list: a person approved 0a1b2c3d\n\n0a1b2c3d  path: under ~/.cache"))
        given = []
        with mock.patch.object(sync, "jj_commits", lambda *a, **k: [{"description": ""}]), mock.patch.object(sync, "uncommitted_work", lambda: []), \
                mock.patch.object(sync, "cmd_commit", lambda args: given.append(args) or 0):
            sync.commit_allowlist_file("Allow list", f"under {self.HOME}/.cache")
        self.assertEqual(given, [["-m", "Allow list", "-m", "under ~/.cache"]])

    def test_the_lines_a_diff_adds_are_read_by_its_hunks_and_a_file_by_its_own_name(self):
        diff = ("diff --git a/llm-dlc/loops/plus.md b/llm-dlc/loops/plus.md\nindex 1111111..2222222 100644\n--- a/llm-dlc/loops/plus.md\n+++ b/llm-dlc/loops/plus.md\n"
                "@@ -1 +1,3 @@\n-- a/was.md\n+++ b/llm-dlc/loops/other.md\n+second\n+@@ -9 +9 @@ not a hunk\n\\ No newline at end of file\n"
                "@@ -7,0 +10 @@\n+tenth\n"
                'diff --git "a/llm-dlc/loops/a \\"quoted\\" name.md" "b/llm-dlc/loops/a \\"quoted\\" name.md"\n--- "a/llm-dlc/loops/a \\"quoted\\" name.md"\n'
                '+++ "b/llm-dlc/loops/a \\"quoted\\" name.md"\n@@ -0,0 +1 @@\n+one\n'
                "diff --git a/llm-dlc/loops/sp ace.md b/llm-dlc/loops/sp ace.md\n--- a/llm-dlc/loops/sp ace.md\t\n+++ b/llm-dlc/loops/sp ace.md\t\n@@ -2 +2 @@\n-old\n+new\n"
                "diff --git a/llm-dlc/loops/gone.md b/llm-dlc/loops/gone.md\ndeleted file mode 100644\n--- a/llm-dlc/loops/gone.md\n+++ /dev/null\n@@ -1 +0,0 @@\n-it was here\n")
        self.assertEqual(sync.added_lines(diff), {
            "llm-dlc/loops/plus.md": {1: "++ b/llm-dlc/loops/other.md", 2: "second", 3: "@@ -9 +9 @@ not a hunk", 10: "tenth"},
            'llm-dlc/loops/a "quoted" name.md': {1: "one"}, "llm-dlc/loops/sp ace.md": {2: "new"}})

    def test_a_file_with_any_name_is_read_and_a_line_that_looks_like_a_header_names_no_other_file(self):
        # Until 2026-12-06 git's quoting of a name outside ASCII hid the file from the check altogether, and a line of
        # a record that began `++ b/` gave the lines after it to the file it seemed to name.
        self.jj("bookmark", "create", "main", "-r", "@-")
        self.jj("config", "set", "--repo", 'revset-aliases."trunk()"', "main")
        self.write("llm-dlc/loops/café.md", f"{self.HOME}/x\n")
        self.write("llm-dlc/loops/plus.md", f"++ b/llm-dlc/loops/other.md\nthe brief is {self.HOME}/briefs/x.md\n")
        self.write("llm-dlc/loops/sp ace.md", f"{self.HOME}/y\n")
        self.jj("commit", "-m", "three records")
        errors, _ = sync.record_home_lines()
        self.assertEqual([error.split(" names this machine's home directory")[0] for error in errors],
                         ["llm-dlc/loops/café.md", "llm-dlc/loops/plus.md", "llm-dlc/loops/sp ace.md"])
        self.assertIn("(line 2)", errors[1])

    def test_a_line_the_published_line_holds_stands_though_this_line_forked_before_it_was_published(self):
        # `develop` moves on with such a line; a workspace made before that takes a copy of it into a brief, and has
        # not merged `develop`. Until 2026-12-06 what stands was read from the commit the two lines share.
        line = '{"action": "dead-letter", "blocker": {"why": "%s/code/the-checkout/x.md has no record"}}\n' % self.HOME
        self.jj("bookmark", "create", "fork", "-r", "@-")
        self.write("llm-dlc/loops/queue.jsonl", line)
        self.jj("commit", "-m", "what the published line gained after the fork")
        self.jj("bookmark", "create", "main", "-r", "@-")
        self.jj("config", "set", "--repo", 'revset-aliases."trunk()"', "main")
        self.jj("new", "fork")
        self.write("llm-dlc/loops/x-brief.md", "# The brief\n\n    " + line + f"\nand its own: {self.HOME}/briefs/x.md\n")
        self.jj("commit", "-m", "a copy of a published line, and a line of this workspace's own")
        (error,), notes = sync.record_home_lines()
        self.assertIn("llm-dlc/loops/x-brief.md names this machine's home directory in 1 line(s) the published line does not hold (line 5)", error)
        self.assertIn("1 different line(s) of the queue's records", notes[0])

    def test_a_line_of_the_log_that_the_code_before_the_rule_wrote_and_a_commit_with_the_rule_carried_is_counted(self):
        # A call of the queue that is running when the landing brings the rule goes on with the code it loaded, and
        # what it writes is committed by the `sync.py` on disk, which has the rule. The log is never edited: such a
        # line is counted for the hour after the rule arrived, by the time the line itself gives.
        from datetime import datetime, timedelta, timezone
        at = lambda minutes: (datetime.now(timezone.utc) + timedelta(minutes=minutes)).isoformat(timespec="seconds").replace("+00:00", "Z")    # noqa: E731
        line = lambda action, time: json.dumps({"time": time, "action": action, "blocker": {"why": f"{self.HOME}/code/the-checkout/x.md has no record"}}) + "\n"   # noqa: E731
        self.write("llm-dlc/tools/sync.py", "def cmd_check():\n    pass\n")
        self.write("llm-dlc/loops/queue.jsonl", '{"action": "add"}\n')
        self.jj("commit", "-m", "what the published line holds")
        self.jj("bookmark", "create", "main", "-r", "@-")
        self.jj("config", "set", "--repo", 'revset-aliases."trunk()"', "main")
        self.write("llm-dlc/tools/sync.py", "def cmd_check():\n    pass\n\n\ndef record_home_lines():\n    pass\n")
        self.jj("commit", "-m", "the landing that brings the rule")
        self.write("llm-dlc/loops/queue.jsonl", '{"action": "add"}\n' + line("dead-letter", at(2)))
        self.jj("commit", "-m", "the running call's next commit of its log")
        errors, notes = sync.record_home_lines()
        self.assertEqual(errors, [])
        self.assertIn("1 line(s) of the queue's log (llm-dlc/loops/queue.jsonl) that name this machine's home directory are dated no later than 60 minutes "
                      "after the rule against it arrived on this line", notes[0])
        # Two hours on, the code that writes the log is the new one, which cannot write such a line: one that is there
        # is an error. So is a line that gives no time of its own, and a line of any other record whenever it was written.
        self.write("llm-dlc/loops/queue.jsonl", '{"action": "add"}\n' + line("dead-letter", at(2)) + line("unblocked", at(125))
                   + line("release", at(3)).replace('"time"', '"when"'))
        self.write("llm-dlc/loops/rounds/x/1/results/r.md", f"| a | blocked | {self.HOME}/code/the-checkout/y.md is gone |\n")
        self.jj("commit", "-m", "later lines")
        errors, notes = sync.record_home_lines()
        self.assertEqual(len(errors), 2, errors)
        self.assertIn("llm-dlc/loops/queue.jsonl names this machine's home directory in 2 line(s) the published line does not hold (line 3 is the first)", errors[0])
        self.assertTrue(errors[1].startswith("llm-dlc/loops/rounds/x/1/results/r.md names"))
        self.assertEqual(len(notes), 1)

    def test_a_setups_own_record_in_json_is_held_to_it_and_a_record_that_is_gone_is_not_read(self):
        self.write("verification/setups/made-up/setup-record.json", '{\n  "resolveFrom": ["file://%s/.cache/mirror/"]\n}\n' % self.HOME)
        self.write("llm-dlc/loops/old.md", f"{self.HOME}/x\n")
        self.jj("commit", "-m", "what the published line holds")
        self.jj("bookmark", "create", "main", "-r", "@-")
        self.jj("config", "set", "--repo", 'revset-aliases."trunk()"', "main")
        (self.root / "llm-dlc/loops/old.md").unlink()
        self.write("verification/setups/another/setup-record.json", '{\n  "resolveFrom": ["file://%s/.cache/another/"]\n}\n' % self.HOME)
        self.jj("commit", "-m", "one record gone, one new")
        (error,), _ = sync.record_home_lines()
        self.assertIn("verification/setups/another/setup-record.json names this machine's home directory in 1 line(s) the published line does not hold (line 2)", error)


if __name__ == "__main__":
    unittest.main()
