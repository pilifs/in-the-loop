#!/usr/bin/env python3
"""tests_leave_nothing.py: a test run that changes what a commit's sync reads is named and fails.

In process, on a made-up checkout, home and state folder, with the test run stood in for by a function that does
what the run of 2026-12-03 did (it rewrote two real sessions' manifests) or nothing.

Run: python3 -m unittest lib/tools/test_tests_leave_nothing.py
"""
import contextlib
import io
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tests_leave_nothing as tln  # noqa: E402

A, B, MINE = ("11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222",
              "33333333-3333-4333-8333-333333333333")


class TestsLeaveNothing(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root, self.home = Path(tmp.name) / "checkout", Path(tmp.name) / "home"
        for sid in (A, B):
            (self.root / "llm-dlc/traces" / sid).mkdir(parents=True)
            (self.root / "llm-dlc/traces" / sid / "manifest.json").write_text(json.dumps({"session_id": sid, "status": "open"}))
        (self.root / "lib/tests").mkdir(parents=True)
        (self.root / "lib/tests/costs.json").write_text(json.dumps({"python": [
            {"file": "llm-dlc/tools/test_made_up.py", "name": "T.test_a", "tier": "unit"},
            {"file": "jobs/test_other.py", "name": "T.test_b", "tier": "unit"}], "rust": [{"name": "r"}]}))
        self.projects = self.home / ".claude/projects" / re.sub(r"[^A-Za-z0-9]", "-", str(self.root))
        self.projects.mkdir(parents=True)
        (self.projects / f"{A}.jsonl").write_text("{}\n")
        (self.projects / f"{MINE}.jsonl").write_text("{}\n")
        env = mock.patch.dict(os.environ, {"HOME": str(self.home), "CLAUDE_CODE_SESSION_ID": MINE})
        env.start()
        self.addCleanup(env.stop)
        for name in ("CLAUDE_CONFIG_DIR", "CODEX_HOME", "CODEX_THREAD_ID", "XDG_STATE_HOME"):
            os.environ.pop(name, None)

    def check(self, during, *args, code=0):
        """main with the test run stood in for by DURING: (exit status, what it printed, the runner's arguments)."""
        asked = []

        def ran(argv):
            asked.append(argv)
            doc = json.loads(Path(argv[argv.index("--path") + 1]).read_text())
            asked.append(sorted({r["file"] for r in doc["python"]}) + [f"{len(doc['rust'])} rust"])
            during()
            return code

        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            status = tln.main(list(args), root=self.root, run=ran)
        return status, out.getvalue(), asked

    def test_a_run_that_leaves_everything_as_it_was_passes_and_runs_the_session_tools_tests_through_the_runner(self):
        status, said, asked = self.check(lambda: None)
        self.assertEqual(status, 0, said)
        self.assertIn("the test run left nothing for the next commit to sync", said)
        self.assertEqual(asked[0][1:5], [str(self.root / "lib/tools/test_costs.py"), "run", "--only", "python"])
        self.assertEqual(asked[1], ["llm-dlc/tools/test_made_up.py", "0 rust"], "the default: the tests beside the session tools")
        self.assertEqual(self.check(lambda: None, "--all")[2][1], ["jobs/test_other.py", "llm-dlc/tools/test_made_up.py", "0 rust"])
        self.assertEqual(self.check(lambda: None, "--files", "no/such/")[0], 2)

    def test_a_run_that_rewrites_a_sessions_manifest_fails_and_names_the_session_the_next_commit_would_sync(self):
        def ended():  # what the test of cmd_sync did until 2026-12-04
            (self.root / "llm-dlc/traces" / B / "manifest.json").write_text(json.dumps({"session_id": B, "status": "ended"}))

        status, said, _ = self.check(ended)
        self.assertEqual(status, 1, said)
        self.assertIn(f"changed: {self.root / 'llm-dlc/traces' / B / 'manifest.json'}", said)
        self.assertIn(f"the next commit would sync 1 session(s) again ({B})", said)
        self.assertNotIn(A, said.split("watched")[1], "the other session was left alone")

    def test_a_transcript_touched_a_new_one_and_a_cache_written_are_each_a_difference(self):
        def touched():
            os.utime(self.projects / f"{A}.jsonl", ns=(1, 1))

        def started():
            (self.home / ".codex/sessions/2026/12/03").mkdir(parents=True)
            (self.home / ".codex/sessions/2026/12/03" / f"rollout-2026-12-03T00-00-00-{B}.jsonl").write_text("{}\n")

        def cached():
            state = self.home / ".local/state/llm-traces"
            state.mkdir(parents=True)
            name = next(p.name for p in tln.watched(self.root)["state"])
            (state / name).write_text("{}")

        for during, what in ((touched, f"changed: {self.projects / f'{A}.jsonl'}"), (started, "appeared: "), (cached, "appeared: ")):
            with self.subTest(during=during.__name__):
                status, said, _ = self.check(during)
                self.assertEqual(status, 1, said)
                self.assertIn(what, said)

    def test_the_session_that_runs_the_check_is_not_a_difference_and_failing_tests_decide_only_when_asked(self):
        def mine():
            (self.projects / f"{MINE}.jsonl").write_text("{}\n{}\n")
            (self.projects / MINE / "subagents").mkdir(parents=True)
            (self.projects / MINE / "subagents" / "agent-1.jsonl").write_text("{}\n")

        status, said, _ = self.check(mine, code=1)
        self.assertEqual(status, 0, said)
        self.assertIn("the tests failed (exit 1)", said)
        self.assertEqual(self.check(lambda: None, "--strict", code=1)[0], 1)
        self.assertEqual(self.check(lambda: None, "--strict", code=0)[0], 0)


if __name__ == "__main__":
    unittest.main()
