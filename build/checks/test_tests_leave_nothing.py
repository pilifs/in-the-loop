#!/usr/bin/env python3
"""tests_leave_nothing.py: a test run that changes what a commit's sync reads is named and fails.

In process, on a made-up checkout, home and state folder, with the test run stood in for by a function that does
what the run of 2026-12-03 did (it rewrote two real sessions' manifests) or nothing.

Run: python3 lib/tools/test_costs.py run build/checks/test_tests_leave_nothing.py
"""

import contextlib
import io
import json
import os
import re
import sys
import subprocess
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [p for p in (str(ROOT), str(ROOT / "lib/tools")) if p not in sys.path[:2]]
from build.checks import tests_leave_nothing as tln  # noqa: E402
from build.checks.cost_tier import cost  # noqa: E402

A, B, MINE = (
    "11111111-1111-4111-8111-111111111111",
    "22222222-2222-4222-8222-222222222222",
    "33333333-3333-4333-8333-333333333333",
)


class TestsLeaveNothing(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        # A managed checkout can itself live under a different session UUID.
        self.root, self.home = Path(tmp.name) / MINE / "checkout", Path(tmp.name) / MINE / "home"
        for sid in (A, B):
            (self.root / "llm-dlc/traces" / sid).mkdir(parents=True)
            (self.root / "llm-dlc/traces" / sid / "manifest.json").write_text(
                json.dumps({"session_id": sid, "status": "open"})
            )
        (self.root / "lib/tests").mkdir(parents=True)
        (self.root / "lib/tests/costs.json").write_text(
            json.dumps(
                {
                    "python": [
                        {"file": "llm-dlc/tools/test_made_up.py", "name": "T.test_a", "tier": "unit"},
                        {"file": "jobs/test_other.py", "name": "T.test_b", "tier": "unit"},
                    ],
                    "rust": [{"name": "r"}],
                }
            )
        )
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

        def ran(argv, env):
            self.guard_env = env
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
        self.assertEqual(asked[0][1:6], [str(self.root / "lib/tools/test_costs.py"), "run", "--whole", "--only", "python"])
        self.assertEqual(
            asked[1], ["llm-dlc/tools/test_made_up.py", "0 rust"], "the default: the tests beside the session tools"
        )
        self.assertEqual(
            self.check(lambda: None, "--all")[2][1], ["jobs/test_other.py", "llm-dlc/tools/test_made_up.py", "0 rust"]
        )
        self.assertEqual(self.check(lambda: None, "--files", "no/such/")[0], 2)

    def test_a_run_that_rewrites_a_sessions_manifest_fails_and_names_the_session_the_next_commit_would_sync(self):
        def ended():  # what the test of cmd_sync did until 2026-12-04
            (self.root / "llm-dlc/traces" / B / "manifest.json").write_text(
                json.dumps({"session_id": B, "status": "ended"})
            )

        status, said, _ = self.check(ended)
        self.assertEqual(status, 1, said)
        self.assertIn(f"changed: {self.root / 'llm-dlc/traces' / B / 'manifest.json'}", said)
        self.assertIn(f"across 1 session(s) ({B})", said)
        self.assertNotIn(A, said.split("watched")[1], "the other session was left alone")

    def test_a_transcript_touched_a_new_one_and_a_cache_written_are_each_a_difference(self):
        def touched():
            # A concurrent agent writes the real transcript. It is outside the private mounts.
            os.utime(self.projects / f"{A}.jsonl", ns=(1, 1))

        self.assertEqual(self.check(touched)[0], 0)

        def started():
            sessions = Path(self.guard_env["CODEX_HOME"]) / "sessions"
            sessions.mkdir(parents=True)
            (sessions / f"{B}.jsonl").write_text("{}")

        def cached():
            cache = tln.watched(self.root, self.guard_env)["state"][0]
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text("{}")

        for write in (started, cached):
            self.assertEqual(self.check(write)[0], 1)

    @cost("tool")
    def test_another_process_writes_the_host_while_the_test_sees_its_own_client_tree(self):
        if not shutil.which("bwrap"):
            self.skipTest("requires the Linux mount namespace guard")
        from build.checks.test_costs import tests_own

        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, **tests_own(Path(tmp))}
            shared = self.home / ".codex"
            shared.mkdir(exist_ok=True)
            release = Path(tmp) / "go"
            script = (
                "import sys,time; from pathlib import Path; "
                "p=Path(sys.argv[1]); p.parent.mkdir(parents=True,exist_ok=True); "
                "p.write_text('external'); Path(sys.argv[2]).touch()"
            )
            host = shared / "sessions" / "other.jsonl"
            host.parent.mkdir(parents=True)
            before = tln.snapshot(tln.watched(self.root, env))
            with subprocess.Popen([sys.executable, "-c", script, str(host), str(release)]) as writer:
                check = (
                    "from pathlib import Path; import sys,time; "
                    "p=Path(sys.argv[1]); "
                    "exec('while not p.exists(): time.sleep(0.01)'); "
                    "assert not Path(sys.argv[2]).exists()"
                )
                self.assertEqual(
                    tln.isolated([sys.executable, "-c", check, str(release), str(host)], self.root, env), 0
                )
                self.assertEqual(writer.wait(timeout=10), 0)
            self.assertEqual(tln.left(before, tln.snapshot(tln.watched(self.root, env))), [])
            bad = shared / "sessions" / "bad.jsonl"
            self.assertEqual(tln.isolated([sys.executable, "-c", script, str(bad), str(release)], self.root, env), 0)
            changes = tln.left(before, tln.snapshot(tln.watched(self.root, env)))
            self.assertEqual([Path(row["path"]).name for row in changes], ["bad.jsonl"])
            self.assertFalse(bad.exists())
            view = tln.RepositoryView(self.root, Path(tmp))
            host_log = self.root / "llm-dlc/traces" / A / "logs" / "sealed.gz"
            host_log.parent.mkdir(parents=True)
            host_log.write_bytes(b"host adoption")
            self.assertEqual(tln.isolated([sys.executable, "-c", "pass"], self.root, env, view), 0)
            self.assertEqual(view.changes(), [])
            manifest = self.root / "llm-dlc/traces" / B / "manifest.json"
            original = manifest.read_bytes()
            self.assertEqual(
                tln.isolated([sys.executable, "-c", script, str(manifest), str(release)], self.root, env, view), 0
            )
            self.assertEqual([r["path"] for r in view.changes()], [str(manifest)])
            self.assertEqual(manifest.read_bytes(), original)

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
