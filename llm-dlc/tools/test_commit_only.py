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

    @cost("tool")
    def test_git_keeps_home_paths_and_the_generated_manifest_uses_the_log_spelling(self):
        home = "/ho" + "me/made-up-reader"
        changes = self.root / "llm-dlc"
        for name, path in {"REPO": self.root, "TRACES": changes / "traces", "INDEX": changes / "index.json",
                           "CHANGES_README": changes / "README.md"}.items():
            self.enterContext(mock.patch.object(sync, name, path))
        self.enterContext(mock.patch.object(Path, "home", return_value=Path(home)))
        pairs = [(name, shown, 0, "home") for name, shown in sync.home_literals()]
        redact = sync.redactor.Redactor((pairs, "made-up-reader"), {})
        sid, sha = "session", "a" * 64
        manifest = {"started": "2020-01-01T00:00:00Z", "ended": "2099-01-01T00:00:00Z", "log": {"sha256": sha}}
        def sync_session(*args, **kwargs):
            sync.link_commits(sid, manifest, current=True)
            return redact
        for name in ("nudge_queue", "note_commit_made", "adopt_outside_view"):
            self.enterContext(mock.patch.object(sync, name))
        self.enterContext(mock.patch.object(sync, "cmd_sync", side_effect=sync_session))
        self.enterContext(mock.patch.object(sync, "cmd_check", return_value=0))
        for args, path in [([], "llm-dlc/loops/brief.md"), (["--only", "verification/setups"], "verification/setups/sample/setup-record.md")]:
            with self.subTest(args=args):
                self.write(path, f"Read {home}/sources.\n")
                if args:
                    self.write("lib/other.txt", "still working")
                subject = f"Record {home} in {path}"
                body = "Inspect the -home-made-up-reader-project folder."
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(sync.cmd_commit([*args, "-m", subject, "-m", body]), 0)
                message = self.jj("log", "-r", "@-", "--no-graph", "-T", "description")
                self.assertIn(subject + "\n\n" + body, message)
                self.assertIn(home, self.jj("file", "show", "-r", "@-", path))
                raw = sync.manifest_path(sid).read_text()
                entry = json.loads(raw)["commits"][-1]
                self.assertEqual((entry["summary"], entry["body"]), (subject.replace(home, "~"), body.replace("-home-made-up-reader", "-home-user")))
                self.assertEqual(redact.leaks(raw), [])
                sealed = redact(json.dumps({"text": subject + "\n" + body}))
                self.assertEqual(json.loads(sealed)["text"], entry["summary"] + "\n" + entry["body"])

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
            self.assertEqual(sorted(f.name.split(".")[0] for f in logs.iterdir()), sorted([first, second, current, "d" * 64]))  # no verified host object to retire it against
        # A commit with one trailer of the session is recorded as before: no `also_log_sha256` key.
        single = {**folded, "description": f"Summary\n\n{sync.TRAILER}: {sid} sha256:{first}\n"}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(sync, "TRACES", Path(d)):
            (Path(d) / sid).mkdir()
            m = {"log": {"sha256": current}, "subagents": [], "logs": {}}
            with mock.patch.object(sync, "jj_commits", side_effect=lambda revset: [at] if revset == "@" else [single]):
                sync.link_commits(sid, m, current=False)
            self.assertNotIn("also_log_sha256", m["commits"][0])
            self.assertEqual(sync.commit_logs(m["commits"][0]), [first])



if __name__ == "__main__":
    unittest.main()
