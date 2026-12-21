#!/usr/bin/env python3
"""Tests for Antigravity CLI (agy) integration across llm-dlc:
  - agy_transcript.py (discovery, subagents, claude_view, metrics, tool_time, artifacts)
  - agy_guard.py + person_at_terminal + running_session + redaction
  - camelCase hook.py / hook_commit.py payloads
  - agent_client.py --client agy (run, resume, compact, fork, instructions, pricing) over agy_standin.py
  - single_run.session_context for agy
  - feature-loop.sh single-agent with FEATURE_LOOP_CLIENT=agy over agy_standin.py
  - queue/round/delegation/worker_view/fork_record parity for agy

Run: python3 -B llm-dlc/tools/test_agy.py
"""
from __future__ import annotations

import io
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parents[1]
sys.path.insert(0, str(TOOLS))
sys.path.append(str(ROOT / "lib" / "tools"))
sys.path.append(str(ROOT / "jobs"))

import agent_client  # noqa: E402
import agy_guard  # noqa: E402
import agy_transcript  # noqa: E402
import artifacts  # noqa: E402
import brief_queue  # noqa: E402
import decisions_store  # noqa: E402
import delegation  # noqa: E402
import fork_record  # noqa: E402
import metrics  # noqa: E402
import redaction_rules  # noqa: E402
import round_handoff  # noqa: E402
import rounds  # noqa: E402
import run_record  # noqa: E402
import session_costs  # noqa: E402
import single_run  # noqa: E402
import sync  # noqa: E402
import tool_time  # noqa: E402
import worker_view  # noqa: E402
from cost_tier import cost  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

STANDIN = TOOLS / "agy_standin.py"
CONV_ID = "11111111-2222-4333-8444-555555555555"
SUB_ID = "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee"


def sample_agy_entries() -> list[dict]:
    """Realistic multi-step Antigravity transcript_full.jsonl matching agy 1.5.25."""
    return [
        {
            "step_index": 0, "source": "USER_EXPLICIT", "type": "USER_INPUT", "status": "DONE",
            "created_at": "2026-12-08T01:00:00Z",
            "content": "<USER_REQUEST>\nAdd hello.py and run tests\n</USER_REQUEST>\n"
                       "<ADDITIONAL_METADATA>\nThe current local time is: 2026-12-08T01:00:00Z.\n</ADDITIONAL_METADATA>",
        },
        {
            "step_index": 1, "source": "MODEL", "type": "PLANNER_RESPONSE", "status": "DONE",
            "created_at": "2026-12-08T01:00:02Z", "model": "gemini-4-neon-xhigh",
            "input_tokens": 1000, "cache_read_tokens": 0, "output_tokens": 80,
            "thinking": "Write hello.py then run pytest.",
            "tool_calls": [
                {"name": "write_file", "args": {"Path": "/repo/hello.py", "Content": "print('hi')\n"}},
                {"name": "run_command", "args": {"CommandLine": "pytest -q", "toolSummary": "Run tests"}},
            ],
        },
        {
            "step_index": 2, "source": "MODEL", "type": "GENERIC", "status": "DONE",
            "created_at": "2026-12-08T01:00:03Z",
            "content": "Created At: 2026-12-08T01:00:03Z\nCompleted At: 2026-12-08T01:00:04Z\nCreated file.",
        },
        {
            "step_index": 3, "source": "MODEL", "type": "GENERIC", "status": "DONE",
            "created_at": "2026-12-08T01:00:04Z",
            "content": "Created At: 2026-12-08T01:00:04Z\nCompleted At: 2026-12-08T01:00:09Z\nCommand exited with code 1.\n\nCommand output:\n1 failed",
        },
        {
            "step_index": 4, "source": "SYSTEM", "type": "CHECKPOINT", "status": "DONE",
            "created_at": "2026-12-08T01:00:10Z", "input_tokens": 1800, "cache_read_tokens": 0, "output_tokens": 200,
            "content": "# Resuming from a compaction\nSummary.",
        },
        {
            "step_index": 5, "source": "MODEL", "type": "PLANNER_RESPONSE", "status": "DONE",
            "created_at": "2026-12-08T01:00:12Z", "model": "gemini-4-neon-xhigh",
            "input_tokens": 200, "cache_read_tokens": 800, "output_tokens": 30,
            "content": "Fixed and verified.",
        },
    ]


def make_summary_db(agy_home: Path, rows: list[tuple]) -> None:
    db = agy_home / "conversation_summaries.db"
    con = sqlite3.connect(db)
    con.execute(
        "CREATE TABLE conversation_summaries ("
        "conversation_id TEXT PRIMARY KEY, title TEXT, workspace_uris TEXT, "
        "parent_conversation_id TEXT, last_modified_time TEXT)"
    )
    con.execute("CREATE TABLE conversation_parents (conversation_id TEXT PRIMARY KEY, parent_id TEXT NOT NULL)")
    for cid, title, uris, parent, mtime in rows:
        con.execute("INSERT INTO conversation_summaries VALUES (?, ?, ?, ?, ?)",
                    (cid, title, json.dumps(uris), parent, mtime))
        if parent:
            con.execute("INSERT INTO conversation_parents VALUES (?, ?)", (cid, parent))
    con.commit()
    con.close()


class AgyTranscriptTests(unittest.TestCase):
    def test_claude_view_one_to_one_and_metrics(self):
        raw = sample_agy_entries()
        self.assertTrue(agy_transcript.looks_like_agy(raw))
        view = agy_transcript.claude_view(raw)
        self.assertEqual(len(view), len(raw))
        self.assertTrue(agy_transcript.looks_like_view(view))

        prompts = [e for e in view if sync.is_prompt(e)]
        self.assertEqual([sync.text_of(e["message"]) for e in prompts], ["Add hello.py and run tests"])

        summary = sync.summarize(view, "/repo")
        self.assertEqual(summary["client"]["tool"], "agy")
        self.assertEqual(summary["models"], ["gemini-4-neon"])
        self.assertEqual(summary["stats"]["turns"], 1)
        self.assertEqual(summary["stats"]["api_calls"], 2)
        self.assertEqual(summary["stats"]["tool_calls"], 2)
        self.assertEqual(summary["stats"]["tool_errors"], 1)
        self.assertEqual(summary["stats"]["compactions"], 1)
        self.assertEqual(summary["files_touched"], ["hello.py"])
        # input_tokens already excludes cache_read_tokens: 1000 + 200 = 1200, cache_read = 800
        self.assertEqual(summary["stats"]["usage"]["input_tokens"], 1200)
        self.assertEqual(summary["stats"]["usage"]["cache_read_input_tokens"], 800)
        self.assertEqual(summary["stats"]["usage"]["output_tokens"], 110)

        pricing = {"as_of": "2026-12-08", "models": {
            "gemini-4-neon": {"input": 10, "output": 50, "cache_read": 1, "cache_write_5m": 10, "cache_write_1h": 10},
        }}
        doc = metrics.session({"session_id": CONV_ID, "commits": []}, view, [], pricing, lambda s: s)
        self.assertEqual(doc["totals"]["compactions"], 1)
        self.assertEqual(doc["by_effort"][0]["effort"], "xhigh")
        # 1200*10/1e6 + 800*1/1e6 + 110*50/1e6 = 0.012 + 0.0008 + 0.0055 = 0.0183
        self.assertAlmostEqual(doc["totals"]["usd"], 0.0183, places=6)

        split = tool_time.turn_split(view)
        self.assertIsNotNone(split)
        # Batch starts at assistant PLANNER_RESPONSE (01:00:02Z) and ends at pytest Completed At (01:00:09Z) -> 7.0s
        self.assertEqual(split["testsSeconds"], 7.0)

    def test_discovery_subagents_and_artifact_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            agy_home = Path(tmp) / "agy"
            repo = Path(tmp) / "repo"
            other = Path(tmp) / "other"
            repo.mkdir()
            other.mkdir()
            for cid in (CONV_ID, SUB_ID):
                logs = agy_home / "brain" / cid / ".system_generated" / "logs"
                logs.mkdir(parents=True)
                (logs / "transcript_full.jsonl").write_text(json.dumps(sample_agy_entries()[0]) + "\n")
                (logs / "transcript.jsonl").write_text(json.dumps(sample_agy_entries()[0]) + "\n")
            make_summary_db(agy_home, [
                (CONV_ID, "Main", [f"file://{repo}"], "", "2026-12-08T01:00:00Z"),
                (SUB_ID, "Sub", [f"file://{repo}"], CONV_ID, "2026-12-08T01:00:05Z"),
                ("99999999-9999-4999-8999-999999999999", "Other", [f"file://{other}"], "", "2026-12-08T01:00:10Z"),
            ])
            found = agy_transcript.conversations_in(repo, home=agy_home)
            self.assertEqual(len(found), 1)
            self.assertEqual(agy_transcript.session_id(found[0]), CONV_ID)
            self.assertEqual(found[0].name, "transcript_full.jsonl")
            self.assertEqual(agy_transcript.preferred_transcript(found[0].with_name("transcript.jsonl")), found[0])
            subs = agy_transcript.subagent_transcripts(CONV_ID, home=agy_home)
            self.assertEqual([c for c, _ in subs], [SUB_ID])
            with mock.patch.dict(os.environ, {"AGY_HOME": str(agy_home)}):
                self.assertEqual(artifacts.transcript_key(found[0]),
                                 f"agy/{CONV_ID}/.system_generated/logs/transcript_full.jsonl")


class AgySafetyAndHooksTests(unittest.TestCase):
    @cost("tool")
    def test_configured_guard_qualifies_private_state_and_reports_broken_setup(self):
        import agy_client
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / ".agents/hooks.json"
            script = root / "llm-dlc/tools/agy_guard.py"
            for source, target in ((ROOT / ".agents/hooks.json", config), (TOOLS / "agy_guard.py", script)):
                target.parent.mkdir(parents=True)
                shutil.copyfile(source, target)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            catalog = root / ".local/state/llm-traces" / ("finding-" + "values.json")
            ordinary = root / "ordinary"
            catalog.parent.mkdir(parents=True)
            for path in (catalog, ordinary):
                path.write_text("synthetic sample")
            settings = lambda mode="read-only": agy_client.agy_settings(root, None, mode, root_of=lambda _: root,
                                                        trace_state=catalog.parent, tmp_of=lambda _: root)
            grant = "write_file(/srv/in-the-loop)"
            self.assertIn(grant, settings("auto")["permissions"]["allow"])
            self.assertNotIn(grant, settings()["permissions"]["allow"])
            self.assertIn(f"read_file({catalog})", str(settings()))
            doc = json.loads(config.read_bytes())
            hook = doc["llm-dlc-guard"]["PreToolUse"][0]["hooks"][0]
            for tool, path, denied in (("read_file", catalog, True), ("run_command", catalog, True),
                                       ("read_file", ordinary, False), ("run_command", ordinary, False)):
                args = {"Path": str(path)} if tool == "read_file" else {"CommandLine": "cat " + str(path)}
                result = subprocess.run(["sh", "-c", hook["command"]], cwd=root, check=True, capture_output=True,
                                        input=json.dumps({"cwd": str(root), "toolCall": {"name": tool, "args": args}}).encode())
                self.assertEqual(bool(result.stdout), denied)
                if denied:
                    self.assertEqual(json.loads(result.stdout)["decision"], "deny")
                else:
                    self.assertEqual(path.read_text(), "synthetic sample")
            with mock.patch.dict(os.environ, {"PATH": str(root / "no-bin")}):
                with self.assertRaisesRegex(ValueError, "interpreter python3"):
                    settings()
            hook["command"] = hook["command"].replace("agy_guard.py", "absent.py")
            config.write_text(json.dumps(doc))
            with self.assertRaisesRegex(ValueError, "guard path"):
                settings()

    @cost("tool")
    def test_guard_blocks_person_only_and_secrets_and_allows_normal_work(self):
        deny_cases = [
            {"toolCall": {"name": "edit_file", "args": {"Path": "/repo/llm-dlc/allowlist.json"}}, "cwd": "/repo"},
            {"toolCall": {"name": "write_file", "args": {"Path": "llm-dlc/reviewed-findings.json"}}, "cwd": "/repo"},
            {"toolCall": {"name": "read_file", "args": {"Path": "~/.gemini/antigravity-cli/antigravity-oauth-token"}}, "cwd": "/repo"},
            {"toolCall": {"name": "read_file", "args": {"Path": "~/.config/in-the-loop/r2-originals-writer"}}, "cwd": "/repo"},
            {"toolCall": {"name": "read_file", "args": {"Path": "~/.config/in-the-loop/delegation-key"}}, "cwd": "/repo"},
            {"toolCall": {"name": "read_file", "args": {"Path": "~/.claude.json"}}, "cwd": "/repo"},
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "python3 llm-dlc/tools/sync.py allow approve"}}, "cwd": "/repo"},
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "python3 llm-dlc/tools/sync.py review accept abc --reason x"}}, "cwd": "/repo"},
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "python3 llm-dlc/tools/sync.py delegate on 1234"}}, "cwd": "/repo"},
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "python3 llm-dlc/tools/single_run.py message foo --file bar"}}, "cwd": "/repo"},
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "python3 jobs/pipeline.py sources allow https://x.example"}}, "cwd": "/repo"},
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "python3 llm-dlc/tools/artifacts.py withdraw abc --reason x"}}, "cwd": "/repo"},
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "python3 llm-dlc/tools/sync.py release --rev abc --skip-tests 'x'"}}, "cwd": "/repo"},
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "python3 llm-dlc/tools/sync.py push --bookmark main --skip-tests=x"}}, "cwd": "/repo"},
        ]
        for payload in deny_cases:
            res = agy_guard.check(payload)
            self.assertEqual(res.get("decision"), "deny", f"Expected deny for {payload}")

        allow_cases = [
            {"toolCall": {"name": "edit_file", "args": {"Path": "/repo/lib/foo.py"}}, "cwd": "/repo"},
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "python3 llm-dlc/tools/sync.py commit -m 'ok'"}}, "cwd": "/repo"},
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "python3 llm-dlc/tools/sync.py allow propose deadbeef --reason 'ok'"}}, "cwd": "/repo"},
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "python3 llm-dlc/tools/artifacts.py withdraw abc --reason x --dry-run"}}, "cwd": "/repo"},
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "python3 llm-dlc/tools/single_run.py message foo"}}, "cwd": "/repo"},
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "python3 llm-dlc/tools/sync.py release --rev abc --dry-run"}}, "cwd": "/repo"},
        ]
        for payload in allow_cases:
            self.assertIsNone(agy_guard.check(payload), f"Expected passthrough None for {payload}")
        # Subprocess contract: empty stdout on passthrough (agy 1.5.25 treats `{}` as deny), JSON on deny
        r_ok = subprocess.run([sys.executable, str(TOOLS / "agy_guard.py")],
                              input=json.dumps(allow_cases[0]), capture_output=True, text=True, check=True)
        self.assertEqual(r_ok.stdout, "")
        r_no = subprocess.run([sys.executable, str(TOOLS / "agy_guard.py")],
                              input=json.dumps(deny_cases[0]), capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(r_no.stdout)["decision"], "deny")

    def test_claude_and_codex_guards_align_on_person_only_rules(self):
        claude = json.loads((ROOT / ".claude/settings.json").read_text())["permissions"]["deny"]
        codex = (ROOT / ".codex/rules/llm-dlc.rules").read_text()
        for entry in (
            "Write(llm-dlc/reviewed-findings.json)",
            "Bash(*sync.py allow rekey*)",
            "Bash(*pipeline.py sources allow*)",
            "Bash(*pipeline.py sources replace*)",
            "Bash(*single_run.py message*--file*)",
            "Bash(*sync.py push*--skip-tests*)",
            "Bash(*sync.py release*--skip-tests*)",
        ):
            self.assertIn(entry, claude)
        self.assertIn('"rekey"', codex)
        self.assertIn('"sources"', codex)
        self.assertIn('"jobs/pipeline.py"', codex)

    @cost("tool")
    def test_stray_root_folders_warns_only_on_unignored_stray_directories(self):
        from sync_commands import check as check_cmd
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            (root / ".gitignore").write_text("ignored-dir/\n")
            for name in ("briefs", "docs", "engine", "examples", "itl", "jobs", "lib", "llm-dlc", "loops", "verification",
                         ".hidden", "ignored-dir", "runtime-stray", "engine-output"):
                (root / name).mkdir()
            (root / "itl" / "changes").mkdir()
            warnings = check_cmd.stray_root_folders(root)
            self.assertEqual(len(warnings), 2)
            self.assertIn("`engine-output/`", warnings[0])
            self.assertIn("`runtime-stray/`", warnings[1])
            self.assertNotIn("ignored-dir", warnings[0])
            self.assertNotIn(".hidden", warnings[0])

    def test_person_at_terminal_and_running_session_detect_antigravity(self):
        import pipeline as jobs_pipeline
        clean = {k: v for k, v in os.environ.items()
                 if k not in ("CLAUDECODE", "CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID", "CODEX_SESSION_ID",
                              "ANTIGRAVITY_AGENT", "ANTIGRAVITY_CONVERSATION_ID")}
        for var, val in (("ANTIGRAVITY_AGENT", "1"), ("ANTIGRAVITY_CONVERSATION_ID", CONV_ID)):
            with mock.patch.dict(os.environ, {**clean, var: val}, clear=True):
                self.assertTrue(decisions_store.in_agent_session())
                self.assertTrue(artifacts.in_agent_session())
                with mock.patch.object(sys.stdin, "isatty", return_value=True), \
                     mock.patch.object(sys.stdout, "isatty", return_value=True):
                    self.assertFalse(run_record.person_at_terminal())
                    self.assertFalse(jobs_pipeline.person_at_terminal())
        with mock.patch.dict(os.environ, {**clean, "ANTIGRAVITY_CONVERSATION_ID": CONV_ID}, clear=True):
            self.assertEqual(sync.running_session(), CONV_ID)

    def test_redaction_catches_synthetic_csrf_and_google_oauth(self):
        rules = redaction_rules.Rules([], "testuser")
        sample = 'ANTIGRAVITY_CSRF_TOKEN=12345678-aaaa-4bbb-8ccc-1234567890ab ya29' + '.FakeOAuthTokenValue0123456789abcdef'
        out = rules.string(sample)
        self.assertIn("[REDACTED:env-secret]", out)
        self.assertIn("[REDACTED:google-oauth]", out)
        self.assertNotIn("1234567890ab", out)
        self.assertNotIn("FakeOAuthTokenValue", out)

    def test_camelcase_hooks_emit_json_and_prefer_full_transcript(self):
        from sync_commands import hook as hook_cmd
        from sync_commands import hook_commit as hook_commit_cmd
        with tempfile.TemporaryDirectory() as tmp:
            logs = Path(tmp) / "brain" / CONV_ID / ".system_generated" / "logs"
            logs.mkdir(parents=True)
            t_short = logs / "transcript.jsonl"
            t_full = logs / "transcript_full.jsonl"
            t_short.write_text("{}\n")
            t_full.write_text("{}\n")

            seen_path = []
            payload = {"hookEventName": "Stop", "conversationId": CONV_ID, "transcriptPath": str(t_short)}
            buf = io.StringIO()
            hook_services = SimpleNamespace(
                state=SimpleNamespace(Redactor=lambda: None, log=lambda m: None),
                traces=SimpleNamespace(langfuse_config=lambda: {"ok": True}, mark_hook_unsent=lambda s, f: None, sid_of=sync.sid_of),
                operations=SimpleNamespace(hook_export=lambda p, r: seen_path.append(p)),
            )
            with mock.patch.object(sys, "stdin", io.StringIO(json.dumps(payload))), mock.patch.object(sys, "stdout", buf):
                hook_cmd.run(hook_services)
            self.assertEqual(seen_path, [t_full])
            self.assertEqual(json.loads(buf.getvalue()), {})

            committed = []
            payload2 = {"hookEventName": "PostToolUse", "conversationId": CONV_ID, "transcriptPath": str(t_short),
                        "toolCall": {"name": "run_command", "args": {"CommandLine": "jj commit -m 'hi'"}}}
            buf2 = io.StringIO()

            class DummyLock:
                def __enter__(self): return self
                def __exit__(self, *a): pass

            commit_services = SimpleNamespace(
                state=SimpleNamespace(Busy=RuntimeError, HOOK_LOCK_WAIT=1, Operation=lambda *a, **kw: DummyLock(),
                                      PLAIN_COMMIT=sync.PLAIN_COMMIT, log=lambda m: None),
                repo=SimpleNamespace(commit_summary=lambda d: "hi", has_jj=lambda: True,
                                     jj_commits=lambda rev: [{"change_id": "aaaa" if rev == "@" else "bbbb", "immutable": False, "description": "hi"}],
                                     session_trailers=lambda d: []),
                traces=SimpleNamespace(sid_of=sync.sid_of),
                operations=SimpleNamespace(hook_commit=lambda p, at, par: committed.append(p)),
            )
            with mock.patch.object(sys, "stdin", io.StringIO(json.dumps(payload2))), mock.patch.object(sys, "stdout", buf2):
                hook_commit_cmd.run(commit_services)
            self.assertEqual(committed, [t_full])
            self.assertEqual(json.loads(buf2.getvalue()), {})


class AgyAgentClientTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.state = self.dir / "standin-state"
        self.sessions = self.dir / "agent-sessions"
        self.agy_home = self.dir / "agy-home"
        self.log = self.dir / "calls.jsonl"
        self.session = str(uuid.uuid4())

    def _env(self, **extra) -> dict[str, str]:
        return {
            **os.environ,
            "AGENT_CLIENT_AGY": str(STANDIN),
            "AGENT_CLIENT_STATE": str(self.sessions),
            "AGENT_CLIENT_HOOKS": "off",
            "AGY_STANDIN_STATE": str(self.state),
            "AGY_STANDIN_LOG": str(self.log),
            "AGY_HOME": str(self.agy_home),
            "ANTIGRAVITY_AGENT": "1",
            "ANTIGRAVITY_CONVERSATION_ID": CONV_ID,
            "FEATURE_LOOP_RECORD_AS": "leaked-var",
            **extra,
        }

    def run_cli(self, *args: str, **extra_env) -> tuple[int, list[dict], str]:
        r = subprocess.run([sys.executable, str(TOOLS / "agent_client.py"), *args],
                           cwd=self.dir, env=self._env(**extra_env), capture_output=True, text=True)
        events = [json.loads(ln) for ln in r.stdout.splitlines() if ln.strip()]
        return r.returncode, events, r.stderr

    def test_resolve_plan_and_instructions_parity(self):
        self.assertEqual(agent_client.resolve("agy", "claude-fable-5-2"), "gemini-4-carbon")
        self.assertEqual(agent_client.resolve("agy", "claude-opus-5-6"), "gemini-4-neon")
        self.assertEqual(agent_client.resolve("agy", "claude-opus-5-5"), "gemini-4-neon")  # runs that already name it
        self.assertEqual(agent_client.resolve("agy", "gemini-4-hydrogen"), "gemini-4-hydrogen")
        self.assertEqual(agent_client.plan("agy", "claude-fable-5-2", "max")["effort"], "high")
        self.assertEqual(agent_client.plan("agy", "claude-fable-5-2", "xhigh")["effort"], "high")
        self.assertEqual(agent_client.plan("agy", "claude-opus-5-6", "max")["effort"], "xhigh")
        self.assertEqual(agent_client.plan("agy", "claude-opus-5-6", "xhigh")["effort"], "xhigh")
        argv = agent_client.agy_argv("gemini-4-carbon", "max", None, ROOT, self.session, "auto", "hi")
        self.assertIn("--agent", argv)
        self.assertEqual(argv[argv.index("--agent") + 1], agent_client.AGY_WORKER_AGENT)
        self.assertEqual(argv[argv.index("--effort") + 1], "high")
        self.assertIn("--dangerously-skip-permissions", argv)
        self.assertNotIn("--sandbox", argv)
        self.assertEqual(argv[argv.index("--mode") + 1], "accept-edits")
        ww_argv = agent_client.agy_argv("gemini-4-carbon", "high", None, ROOT, self.session, "workspace-write", "hi")
        self.assertIn("--sandbox", ww_argv)
        self.assertNotIn("--dangerously-skip-permissions", ww_argv)
        self.assertEqual(ww_argv[ww_argv.index("--mode") + 1], "auto")
        ro_argv = agent_client.agy_argv("gemini-4-carbon", "high", None, ROOT, self.session, "read-only", "hi")
        self.assertIn("--sandbox", ro_argv)
        self.assertNotIn("--dangerously-skip-permissions", ro_argv)
        self.assertEqual(ro_argv[ro_argv.index("--mode") + 1], "plan")
        with self.assertRaises(agent_client.Problem):
            agent_client.resolve("agy", "gpt-6.2-astra")
        with self.assertRaises(agent_client.Problem):
            agent_client.plan("agy", "gemini-4-neon", "ultra")
        out = agent_client.instructions_agy(ROOT)
        self.assertEqual(out["problems"], [], f"Unexpected agy instructions problems: {out['problems']}")
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            cargo_home, build_root = base / "cargo-home", base / "cargo-targets"
            cargo_home.mkdir()
            build_root.mkdir()
            (cargo_home / "config.toml").write_text(
                f'[build]\nbuild-dir = "{build_root}/{{workspace-path-hash}}"\n',
                encoding="utf-8",
            )
            env = {k: v for k, v in os.environ.items() if k not in ("CARGO_BUILD_BUILD_DIR", "CARGO_TARGET_DIR")}
            env["CARGO_HOME"] = str(cargo_home)
            with mock.patch.dict(os.environ, env, clear=True):
                auto_cfg = agent_client.agy_settings(ROOT, self.session, "auto")
                self.assertFalse(auto_cfg["enableTerminalSandbox"])
                self.assertEqual(auto_cfg["toolPermission"], "always-proceed")
                auto_allow = auto_cfg["permissions"]["allow"]
                self.assertIn(f"write_file({build_root.resolve()})", auto_allow)
                ww_cfg = agent_client.agy_settings(ROOT, self.session, "workspace-write")
                self.assertTrue(ww_cfg["enableTerminalSandbox"])
                self.assertEqual(ww_cfg["toolPermission"], "proceed-in-sandbox")
                ro_cfg = agent_client.agy_settings(ROOT, self.session, "read-only")
                self.assertTrue(ro_cfg["enableTerminalSandbox"])
                self.assertEqual(ro_cfg["toolPermission"], "proceed-in-sandbox")
                ro_allow = ro_cfg["permissions"]["allow"]
                self.assertNotIn(f"write_file({build_root.resolve()})", ro_allow)
                for cmd in (
                    "python3 llm-dlc/tools/sync.py commit",
                    "python3 llm-dlc/tools/sync.py check",
                    "python3 llm-dlc/tools/sync.py sync",
                    "python3 llm-dlc/tools/sync.py allow propose",
                    "python3 jobs/pipeline.py submit",
                    "python3 jobs/pipeline.py status",
                    "python3 jobs/pipeline.py wait",
                ):
                    self.assertIn(f"command({cmd})", auto_allow)
                    self.assertNotIn(f"command({cmd})", ro_allow)
                for cfg in (auto_cfg, ro_cfg):
                    for bucket in ("allow", "deny"):
                        self.assertFalse(
                            any(r.startswith("unsandboxed(") for r in cfg["permissions"][bucket]),
                            f"Deprecated unsandboxed() rule in agy_settings permissions.{bucket}",
                        )

    @cost("tool")
    def test_itl_observes_the_client_outcome_separately_from_agy_tool_and_process_status(self):
        import client_events
        recorder = self.dir / "itl"
        recorder.write_text(f"""#!{sys.executable}
import json, sys
assert sys.argv[1:] == ["events", "append"]
with open("recorded", "a") as out:
    for row in json.load(sys.stdin):
        print(json.dumps(row), file=out)
print(json.dumps(dict(added=[])))
""")
        recorder.chmod(0o700)
        env = dict(ITL_EVENT_CLI=str(recorder), ITL_EVENT_INVOCATION="1" * 32, ITL_EVENT_INPUT="2" * 32,
                   AGY_STANDIN_MODES="recovered-deny,auto-denied,mismatch,truncated,ok")
        args = ["run", "--client", "agy", "--session", self.session, "--model", "claude-fable-5-2",
                "--effort", "max", "--cwd", str(self.dir), "private question"]
        absent = str(self.dir / "absent")
        self.assertEqual(self.run_cli(*args, AGENT_CLIENT_AGY=absent, **env)[0], 2)
        for code in (0, 1, 1, 1):
            rc, events, _ = self.run_cli(*args, **env)
            self.assertEqual(rc, code)
            rows = [json.loads(line) for line in (self.dir / "recorded").read_text().splitlines()]
            self.assertEqual(rows[-1]["data"]["outcome"], events[-1]["subtype"])
        rc, events, err = self.run_cli(*args, **dict(env, ITL_EVENT_CLI=absent))
        self.assertEqual(rc, 0)
        self.assertEqual(events[-1]["subtype"], "success")
        self.assertIn("ITL selection unavailable", err)
        self.assertEqual(rows[0]["inputs"], ["1" * 32, "2" * 32])
        for text in ("private", "Done (", "auto-denied", "echo", "sync.py", str(self.dir)):
            self.assertNotIn(text, json.dumps(rows))
        reports = client_events.turns([dict(r, id=client_events.identity(r["source"], r["key"])) for r in rows])
        self.assertEqual({r["client"] for r in reports}, {"agy"})
        missing, first, denied, mismatch, truncated = reports
        self.assertEqual(missing["result"]["outcome"], "LaunchFailed")
        self.assertIsNone(missing["supplied"])
        self.assertEqual((first["model"], first["effort"]), ("gemini-4-carbon", "high"))
        self.assertEqual(first["result"]["outcome"], "success")
        self.assertEqual([t["status"] for t in first["tools"]], ["failed", "completed"])
        self.assertTrue(all(t["start"] and t["finish"] and t["exit"] is None for t in first["tools"]))
        self.assertEqual(denied["result"]["exit"], 0)
        self.assertEqual(denied["result"]["outcome"], "error_during_execution")
        self.assertEqual(denied["tools"][0]["status"], "failed")
        self.assertEqual(mismatch["resume"], first["thread"])
        self.assertIsNone(mismatch["binding"])
        self.assertEqual(mismatch["result"]["outcome"], "error_mismatched_thread")
        self.assertEqual(truncated["thread"], first["thread"])
        self.assertEqual(truncated["result"]["outcome"], "error_no_result")

    def test_itl_uses_only_consistent_agy_conversation_ids_for_a_result(self):
        import hashlib
        import agy_client
        import client_events
        for init, step, result, envelope, linked in (
                (CONV_ID, CONV_ID, CONV_ID, None, True),
                (None, CONV_ID, CONV_ID, CONV_ID, True),
                (CONV_ID, CONV_ID, SUB_ID, None, False),
                (None, SUB_ID, CONV_ID, None, False),
                (CONV_ID, CONV_ID, CONV_ID, SUB_ID, False),
                (None, CONV_ID, CONV_ID, SUB_ID, False)):
            with self.subTest(init=init, step=step, result=result, envelope=envelope):
                history = mock.Mock()
                rows = []
                history.append.side_effect = lambda batch: rows.extend(batch)
                env = dict(ITL_EVENT_CLI="observer", ITL_EVENT_INVOCATION="1" * 32)
                attempt = self.dir / "attempt"
                turn = agent_client.Turn(self.session, self.dir, attempt, client="agy")
                given = dict(client="agy", model="local", effort="high", resumed=None,
                             prompt={"sha256": hashlib.sha256(b"test").hexdigest()}, started="now")
                stream = [dict(event="init", conversation_id=init)] if init else []
                stream.extend([dict(event="step_update", step_update=dict(conversation_id=step,
                               step_type="tool", tool_name="run_command", step_index=1, state="DONE")),
                               dict(event="result", conversation_id=envelope,
                                    result=dict(status="SUCCESS", conversation_id=result))])
                child = SimpleNamespace(stdout=[json.dumps(x) + "\n" for x in stream])
                with (mock.patch.object(client_events.Events, "launched", return_value=(history, "1" * 32)),
                      mock.patch("sys.stderr", new=io.StringIO()) as err):
                    observe = agent_client.event_observer(env, turn, 1, given, ["agy", "-p", "test"])
                    observe("supplied")
                    agy_client._read_agy_stream(mock.Mock(), child, attempt, self.session, self.dir,
                                                "local", "high", 1, None, None, turn, observe)
                    self.assertTrue(turn.ended)
                    observe("finished", 0, "success")
                recorded = [dict(r, id=client_events.identity(r["source"], r["key"])) for r in rows]
                report, = client_events.turns(recorded)
                self.assertEqual(bool(report["result"]), linked)
                self.assertEqual("ITL observation interrupted" in err.getvalue(), not linked)
                tool, = report["tools"]
                self.assertIsNone(tool["start"])
                self.assertEqual(tool["status"], "completed")
                if linked:
                    self.assertEqual(report["thread"], CONV_ID)
                    self.assertNotIn("interruption", report)
                    continue
                self.assertNotIn(SUB_ID, json.dumps(recorded))
                self.assertEqual(report["thread"], init)
                parent = report["binding"] if init else report["supplied"]
                self.assertEqual(recorded[-1]["inputs"], [parent])
                self.assertEqual(recorded[-1]["kind"], "TurnObservationInterrupted")
                self.assertEqual(report["interruption"], dict(event=recorded[-1]["id"],
                                 stage="result", reason="unconfirmed-identity"))
                self.assertNotIn("interruption", client_events.turns(recorded[:-1])[0])
                late = client_events.event(client_events.AGY, "late", "ClientAttempt",
                        dict(attempt=report["attempt"], outcome="success"), inputs=[parent])
                late["id"] = client_events.identity(late["source"], late["key"])
                gaps = []
                self.assertEqual(client_events.turns([*recorded, late], on_gap=gaps.append), [report])
                self.assertEqual(gaps, [late])

    def test_tool_display_flushes_before_the_next_provider_update(self):
        import agy_client
        class Output(io.StringIO):
            flushed = ""

            def flush(self):
                self.flushed = self.getvalue()
        output = Output()

        def rows():
            for state in ("ACTIVE", "DONE"):
                yield json.dumps(dict(event="step_update", step_update=dict(
                    step_index=1, step_type="tool", tool_name="run_command", state=state))) + "\n"
                # A blocking read for the next line must happen after delivery.
                expected = "tool_use" if state == "ACTIVE" else "tool_result"
                self.assertEqual(json.loads(output.flushed.splitlines()[-1])["message"]["content"][0]["type"], expected)

        with mock.patch.object(sys, "stdout", output):
            agy_client._read_agy_stream(agent_client, SimpleNamespace(stdout=rows()), self.dir / "attempt", self.session,
                                        self.dir, "local", "high", 1, None, None, SimpleNamespace(items=0), mock.Mock())

    def test_itl_pairs_only_explicit_tool_steps_on_the_same_client_attempt(self):
        import client_events
        history = mock.Mock()
        rows = []
        history.append.side_effect = lambda batch: rows.extend(batch)
        with mock.patch.object(client_events.Events, "launched", return_value=(history, "1" * 32)):
            turn = client_events.Recording({}, self.dir, self.session, 1, dict(
                client="agy", model="local", effort="high", resumed=None, prompt={"sha256": "0" * 64}, started="now"))
        turn.supplied()
        turn.binding(CONV_ID)
        def step(name, state, index, **extra):
            turn.step(dict(step_type="tool", tool_name=name, state=state, step_index=index, **extra))
        step("private", "DONE", 0)
        turn.step(dict(step_type="tool", tool_name="read_file", state="DONE", step_index=0), SUB_ID)
        step("run_command", "ACTIVE", 0, conversation_id="other")
        step("read_file", "ACTIVE", 0)
        step("read_file", "DONE", False)
        step("read_file", "DONE", 0, tool_info={"error": {"message": "private"}})
        step("write_file", "CANCELED", 1)
        step("edit_file", "ACTIVE", 2)
        step("write_file", "DONE", 2)
        step("run_command", "ACTIVE", 3)
        step("run_command", "ACTIVE", 3)
        step("run_command", "DONE", 3, tool_info=dict(output="Command exited with code 1."))
        step("manage_task", "ACTIVE", 4, tool_info={"parameters": {"task": "private"}})
        step("manage_task", "DONE", 4)
        turn.finished(0, "success")
        rows.append(client_events.event(client_events.SOURCE, "other", "ClientAttempt",
                    dict(attempt=turn.attempt, outcome="error_no_result"), inputs=[turn.bound]))
        report, = client_events.turns([dict(r, id=client_events.identity(r["source"], r["key"])) for r in rows])
        self.assertEqual(report["result"]["outcome"], "success")
        read, unmatched, cancelled, *rest = report["tools"]
        self.assertEqual((read["tool"], read["status"]), ("file_read", "failed"))
        self.assertIsNone(unmatched["start"])
        self.assertEqual(cancelled["status"], "cancelled")
        self.assertIsNone(cancelled["start"])
        task = rest.pop()
        self.assertEqual((task["tool"], task["status"]), ("manage_task", "completed"))
        self.assertTrue(task["start"] and task["finish"])
        self.assertEqual(len(rest), 5)
        self.assertFalse(any(t["start"] and t["finish"] for t in rest))
        self.assertFalse(any(t.get("exit") is not None for t in rest))
        self.assertNotIn("private", json.dumps(rows))

    @cost("tool")
    def test_run_resume_compact_fork_and_env_isolation(self):
        # Turn 1: fresh session, compact-at override, parent identity stripped
        code, events, err = self.run_cli(
            "run", "--client", "agy", "--session", self.session, "--model", "claude-fable-5-2",
            "--effort", "high", "--cwd", str(self.dir), "--compact-at", "600k", "First task",
            AGY_STANDIN_MODES="ok",
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(events[0]["type"], "system")
        self.assertEqual(events[0]["client"], "agy")
        self.assertEqual(events[-1]["subtype"], "success")
        self.assertEqual(events[-1]["usage"]["input_tokens"], 1200)
        self.assertEqual(events[-1]["usage"]["cache_read_input_tokens"], 800)
        conv_id = events[0]["thread_id"]

        calls = [json.loads(ln) for ln in self.log.read_text().splitlines()]
        self.assertEqual(calls[0]["identity"], [])
        self.assertEqual(calls[0]["run"], [])
        self.assertEqual(calls[0]["compact_override"], "600000")

        # The launcher saw a different binding before the client started. No replacement may run.
        resume = ("run", "--client", "agy", "--session", self.session, "--model", "claude-fable-5-2",
                  "--effort", "high", "--cwd", str(self.dir), "--require-thread", "Second task")
        rc, _, err = self.run_cli(*resume, FEATURE_LOOP_REQUIRE_RESUME=str(uuid.uuid4()))
        self.assertEqual(rc, 2)
        self.assertIn("original domain conversation", err)
        self.assertEqual(len(self.log.read_text().splitlines()), len(calls))

        # Turn 2: resume same conversation, verify delta token accounting
        code2, events2, err2 = self.run_cli(*resume, AGY_STANDIN_MODES="ok", FEATURE_LOOP_REQUIRE_RESUME=conv_id)
        self.assertEqual(code2, 0, err2)
        self.assertEqual(events2[0]["thread_id"], conv_id)
        self.assertEqual(events2[-1]["usage"]["input_tokens"], 1200)  # delta, not 2400
        self.assertGreater(events[-1]["turn_cost_usd"], 0)
        self.assertEqual(events2[-1]["turn_cost_usd"], events[-1]["turn_cost_usd"])

        # Context size measurement before compaction
        with mock.patch.dict(os.environ, {"AGENT_CLIENT_STATE": str(self.sessions), "AGY_HOME": str(self.agy_home)}):
            ctx = single_run.session_context(self.dir, "agy", self.session)
            self.assertEqual(ctx["contextTokens"], 2040)  # 1200 + 800 + 40

        # Compact via agy acp
        ccode, cevents, cerr = self.run_cli("compact", "--client", "agy", "--session", self.session, "--cwd", str(self.dir))
        self.assertEqual(ccode, 0, cerr)
        self.assertTrue(any(e.get("subtype") == "compact_boundary" for e in cevents))
        self.assertEqual(cevents[-1]["subtype"], "success")
        self.assertIsNone(cevents[-1]["turn_cost_usd"])  # a checkpoint supplies no priced call

        with mock.patch.dict(os.environ, {"AGENT_CLIENT_STATE": str(self.sessions), "AGY_HOME": str(self.agy_home)}):
            ctx2 = single_run.session_context(self.dir, "agy", self.session)
            self.assertTrue(ctx2.get("compactedSince"))

        # Fork with --compact via agy acp (parent log must remain untouched)
        fork_sid = str(uuid.uuid4())
        fcode, fevents, ferr = self.run_cli(
            "fork", "--client", "agy", "--session", fork_sid, "--of", self.session,
            "--of-cwd", str(self.dir), "--cwd", str(self.dir), "--model", "gemini-4-carbon",
            "--effort", "low", "--compact",
        )
        self.assertEqual(fcode, 0, ferr)
        self.assertEqual(fevents[-1]["subtype"], "success")
        self.assertEqual(fevents[-1]["fork"]["parentLog"], "unchanged")
        self.assertNotEqual(fevents[-1]["fork"]["thread"], conv_id)

    @cost("tool")
    def test_error_and_sign_in_handling(self):
        code, events, _ = self.run_cli(
            "run", "--client", "agy", "--session", self.session, "--model", "gemini-4-carbon",
            "--effort", "low", "--cwd", str(self.dir), "Task",
            AGY_STANDIN_MODES="signed-out",
        )
        self.assertNotEqual(code, 0)
        self.assertEqual(events[-1]["subtype"], agent_client.SIGN_IN_SUBTYPE)

        sid2 = str(uuid.uuid4())
        code2, events2, _ = self.run_cli(
            "run", "--client", "agy", "--session", sid2, "--model", "gemini-4-carbon",
            "--effort", "low", "--cwd", str(self.dir), "Task",
            AGY_STANDIN_MODES="not-logged-in",
        )
        self.assertNotEqual(code2, 0)
        self.assertEqual(events2[-1]["subtype"], agent_client.SIGN_IN_SUBTYPE)

        sid3 = str(uuid.uuid4())
        code3, events3, _ = self.run_cli(
            "run", "--client", "agy", "--session", sid3, "--model", "gemini-4-carbon",
            "--effort", "low", "--cwd", str(self.dir), "Task",
            AGY_STANDIN_MODES="compacts",
        )
        self.assertEqual(code3, 0)
        self.assertTrue(any(e.get("subtype") == "compact_boundary" for e in events3))

    @cost("tool")
    def test_acp_rejects_permission_requests_during_compaction(self):
        code, _events, err = self.run_cli(
            "run", "--client", "agy", "--session", self.session, "--model", "gemini-4-carbon",
            "--effort", "low", "--cwd", str(self.dir), "Seed",
            AGY_STANDIN_MODES="ok",
        )
        self.assertEqual(code, 0, err)
        ccode, cevents, cerr = self.run_cli(
            "compact", "--client", "agy", "--session", self.session, "--cwd", str(self.dir), "--timeout", "10",
            AGY_STANDIN_COMPACT="permission-request",
        )
        self.assertEqual(ccode, 1)
        self.assertEqual(cevents[-1]["subtype"], "error_during_execution")
        self.assertIn("requested tool permission", cevents[-1]["result"])
        self.assertIn("rejected permission request", cerr)
        records = [json.loads(ln) for ln in self.log.read_text().splitlines()]
        replies = [r["permission_reply"] for r in records if "permission_reply" in r]
        self.assertEqual(len(replies), 1)
        self.assertEqual(replies[0]["id"], 1)
        self.assertEqual(replies[0]["result"]["outcome"], {"outcome": "selected", "optionId": "reject-once"})

    @cost("tool")
    def test_auto_denied_tool_errors_surface_and_fail_empty_turns(self):
        code, events, err = self.run_cli(
            "run", "--client", "agy", "--session", self.session, "--model", "gemini-4-carbon",
            "--effort", "low", "--cwd", str(self.dir), "Commit changes",
            AGY_STANDIN_MODES="auto-denied",
        )
        self.assertNotEqual(code, 0)
        self.assertEqual(events[-1]["subtype"], "error_during_execution")
        self.assertIn("auto-denied", events[-1]["result"])
        reports = [
            b["text"] for e in events if e.get("type") == "assistant"
            for b in (e.get("message") or {}).get("content") or []
            if b.get("type") == "text" and b.get("text", "").startswith("(the client reports:")
        ]
        self.assertTrue(any("auto-denied" in r and "sync.py commit" in r for r in reports), reports)
        self.assertIn("auto-denied", err)

        sid2 = str(uuid.uuid4())
        code2, events2, err2 = self.run_cli(
            "run", "--client", "agy", "--session", sid2, "--model", "gemini-4-carbon",
            "--effort", "low", "--cwd", str(self.dir), "Recover after hook denial",
            AGY_STANDIN_MODES="recovered-deny",
        )
        self.assertEqual(code2, 0, err2)
        self.assertEqual(events2[-1]["subtype"], "success")
        reports2 = [
            b["text"] for e in events2 if e.get("type") == "assistant"
            for b in (e.get("message") or {}).get("content") or []
            if b.get("type") == "text" and b.get("text", "").startswith("(the client reports:")
        ]
        self.assertTrue(any("pre-tool hook" in r for r in reports2), reports2)


class AgyQueueAndRoundParityTests(unittest.TestCase):
    def test_delegation_rounds_costs_and_tool_time_accept_agy(self):
        self.assertIn("agy", delegation.CLIENTS)
        self.assertIn("agy", rounds.CLIENTS)
        self.assertIsNotNone(rounds.SESSION_KEY.fullmatch("my-family/agy"))
        row = session_costs.reckon({"session_id": CONV_ID, "client": "agy", "total_cost_usd": 1.25}, [])
        self.assertEqual((row["reportedMeans"], row["turnUsd"], row["sessionUsd"]), ("turn", 1.25, 1.25))
        self.assertEqual(session_costs.call_kind("run_command", "pytest -q"), "tests")
        self.assertEqual(session_costs.read_line("turn done: success, 2 steps, 1.0 min, $2.50", client="agy")["meaning"], "turn")
        line = f"Agy conversation {CONV_ID} carries session {SUB_ID}."
        self.assertEqual(tool_time.THREAD.findall(line), [(CONV_ID, SUB_ID)])

    def test_round_handoff_worker_view_brief_queue_and_fork_record_resolve_agy_bindings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            sessions = root / "llm-dlc" / "loop-summaries" / "agent-sessions"
            sessions.mkdir(parents=True)
            agy_home = Path(tmp) / "agy-home"
            for cid in (CONV_ID, SUB_ID):
                logs = agy_home / "brain" / cid / ".system_generated" / "logs"
                logs.mkdir(parents=True)
                (logs / "transcript_full.jsonl").write_text(json.dumps(sample_agy_entries()[0]) + "\n")
            make_summary_db(agy_home, [
                (CONV_ID, "Main", [f"file://{root}"], "", "2026-12-08T01:00:00Z"),
                (SUB_ID, "Sub", [f"file://{root}"], CONV_ID, "2026-12-08T01:00:05Z"),
            ])
            loop_sid = str(uuid.uuid4())
            (sessions / f"{loop_sid}.json").write_text(json.dumps({
                "client": "agy", "thread": CONV_ID, "session": loop_sid, "folder": str(root),
            }))

            with mock.patch.dict(os.environ, {"AGENT_CLIENT_STATE": str(sessions), "AGY_HOME": str(agy_home)}):
                q = SimpleNamespace(single_run=single_run, run_common=single_run.run_common)
                self.assertIsNone(round_handoff.session_there(q, root, {"client": "agy", "session": loop_sid, "folder": str(root)}))
                missing = round_handoff.session_there(q, root, {"client": "agy", "session": str(uuid.uuid4()), "folder": str(root)})
                self.assertIn("Agy conversation", missing)

                run_dir = root / "llm-dlc" / "loop-summaries" / "single-agy-case"
                run_dir.mkdir(parents=True)
                (run_dir / "watch.json").write_text(json.dumps({"client": "agy", "session": loop_sid, "folder": str(root)}))
                found_logs, err = worker_view.logs_of(q, root, "agy-case")
                self.assertIsNone(err)
                self.assertEqual([p.parents[2].name for p in found_logs], [CONV_ID, SUB_ID])

                data = {
                    "defaults": {"client": "agy", "model": "gemini-4-carbon", "effort": "high"},
                    "families": {"fam": {"members": {"domain": {"session": "parent-fork"}}}},
                    "entries": [{"name": "fam", "state": "domain", "source": "llm-dlc/loops/fam.md",
                                 "family": "fam", "client": "agy", "model": "gemini-4-carbon", "effort": "high",
                                 "runs": {"domain": "agy-case"}, "done": ["domain-start"]}],
                }
                rows = brief_queue.fork_view(root, data, family="fam")
                self.assertEqual(rows[0]["parent"]["agyConversation"]["thread"], CONV_ID)
                self.assertIn(f"Agy conversation {CONV_ID}", brief_queue.fork_view_text(rows))

            with mock.patch.dict(os.environ, {"ANTIGRAVITY_CONVERSATION_ID": CONV_ID}, clear=True):
                self.assertEqual(fork_record.who(), f"Agy conversation {CONV_ID}")
            rec = fork_record._Records(root, root, {}, "fam")
            lines, state = fork_record._queue_facts(rec, {
                "session": loop_sid, "client": "agy", "model": "gemini-4-carbon", "effort": "high",
                "key": "fam/agy", "start": "fresh", "turns": [],
            }, {"thread": CONV_ID}, [])
            self.assertIn(f"Agy conversation `{CONV_ID}`", lines[0])
            self.assertEqual(state["client"], "agy")


class AgyFeatureLoopTests(unittest.TestCase):
    @cost("tool")
    def test_feature_loop_runs_one_cycle_with_agy_standin(self):
        if not shutil.which("jj"):
            self.skipTest("jj not on PATH in this environment")
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            repo.mkdir()
            tools_dst = repo / "llm-dlc" / "tools"
            tools_dst.mkdir(parents=True)
            for name in ("feature-loop.sh", "loop-common.sh", "agent_client.py", "agy_client.py", "agy_transcript.py",
                         "codex_rollout.py", "conductor.py", "session_costs.py", "tool_time.py",
                         "metrics.py", "agy_standin.py"):
                shutil.copy2(TOOLS / name, tools_dst / name)
            (repo / "llm-dlc" / "pricing.json").write_text('{"models": {}}')
            subprocess.run(["jj", "git", "init", "--colocate"], cwd=repo, check=True, capture_output=True)
            subprocess.run(["jj", "config", "set", "--repo", "user.name", "Test"], cwd=repo, check=True, capture_output=True)
            subprocess.run(["jj", "config", "set", "--repo", "user.email", "test@example.com"], cwd=repo, check=True, capture_output=True)
            subprocess.run(["jj", "commit", "-m", "seed"], cwd=repo, check=True, capture_output=True)

            run_dir = repo / "llm-dlc" / "loop-summaries" / "single-agy-test"
            run_dir.mkdir(parents=True)
            first = run_dir / "first.md"
            cont = run_dir / "continue.md"
            first.write_text("Do one commit.\n")
            cont.write_text("Continue.\n")

            env = {
                **os.environ,
                "FEATURE_LOOP_UNCAPPED": "1",
                "FEATURE_LOOP_CLIENT": "agy",
                "FEATURE_LOOP_MODEL": "claude-fable-5-2",
                "FEATURE_LOOP_EFFORT": "high",
                "FEATURE_LOOP_RECORD_AS": "single-agy-test",
                "FEATURE_LOOP_COMPACT_FIRST": "1",
                "FEATURE_LOOP_FIRST": str(first),
                "FEATURE_LOOP_CONTINUE": str(cont),
                "LOOP_CONDUCTOR": str(run_dir),
                "AGENT_CLIENT_AGY": str(tools_dst / "agy_standin.py"),
                "AGENT_CLIENT_HOOKS": "off",
                "AGY_STANDIN_STATE": str(Path(tmp) / "standin"),
                "AGY_STANDIN_LOG": str(Path(tmp) / "standin.jsonl"),
                "AGY_STANDIN_MODES": "commit,ok",
                "AGY_HOME": str(Path(tmp) / "agy-home"),
                "ITL_ORIGINALS_OFF": "1",
                "XDG_STATE_HOME": str(Path(tmp) / "xdg-state"),
            }
            r = subprocess.run(["bash", str(tools_dst / "feature-loop.sh"), "single-agent", "1"],
                               cwd=repo, env=env, capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stdout + "\n" + r.stderr)
            self.assertIn("skipping end-of-cycle compaction for agy", r.stdout)
            self.assertIn("skipping manual compaction for agy", r.stdout)
            import conductor
            policy, = [e for e in conductor.read_events(run_dir) if e["type"] == "compaction"]
            self.assertEqual((policy["when"], policy["ok"]), ("before-first-cycle", "skipped"))
            records = list((repo / "llm-dlc" / "loop-summaries").glob("*-single-agy-test.md"))
            self.assertEqual(len(records), 1)
            text = records[0].read_text()
            self.assertIn("Agy conversation ", text)
            self.assertIn("Stand-in agy work", text)
            self.assertIn("Ended ", text)
            calls = [json.loads(ln) for ln in (Path(tmp) / "standin.jsonl").read_text().splitlines()]
            self.assertFalse(any(c.get("method") == "session/prompt" for c in calls), calls)
            # Verify loop_stats.RECORD_THREAD parses the recorded conversation line
            import loop_stats
            self.assertIsNotNone(loop_stats.RECORD_THREAD.search(text))

    @cost("tool")
    def test_feature_loop_logs_auto_denied_and_skips_compaction_on_failure(self):
        if not shutil.which("jj"):
            self.skipTest("jj not on PATH in this environment")
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            repo.mkdir()
            tools_dst = repo / "llm-dlc" / "tools"
            tools_dst.mkdir(parents=True)
            for name in ("feature-loop.sh", "loop-common.sh", "agent_client.py", "agy_client.py", "agy_transcript.py",
                         "codex_rollout.py", "conductor.py", "session_costs.py", "tool_time.py",
                         "metrics.py", "agy_standin.py"):
                shutil.copy2(TOOLS / name, tools_dst / name)
            (repo / "llm-dlc" / "pricing.json").write_text('{"models": {}}')
            subprocess.run(["jj", "git", "init", "--colocate"], cwd=repo, check=True, capture_output=True)
            subprocess.run(["jj", "config", "set", "--repo", "user.name", "Test"], cwd=repo, check=True, capture_output=True)
            subprocess.run(["jj", "config", "set", "--repo", "user.email", "test@example.com"], cwd=repo, check=True, capture_output=True)
            subprocess.run(["jj", "commit", "-m", "seed"], cwd=repo, check=True, capture_output=True)

            run_dir = repo / "llm-dlc" / "loop-summaries" / "single-agy-denied"
            run_dir.mkdir(parents=True)
            first = run_dir / "first.md"
            cont = run_dir / "continue.md"
            first.write_text("Review and commit.\n")
            cont.write_text("Continue.\n")

            log_file = Path(tmp) / "standin.jsonl"
            env = {
                **os.environ,
                "FEATURE_LOOP_UNCAPPED": "1",
                "FEATURE_LOOP_CLIENT": "agy",
                "FEATURE_LOOP_MODEL": "claude-fable-5-2",
                "FEATURE_LOOP_EFFORT": "high",
                "FEATURE_LOOP_RECORD_AS": "single-agy-denied",
                "FEATURE_LOOP_FIRST": str(first),
                "FEATURE_LOOP_CONTINUE": str(cont),
                "LOOP_CONDUCTOR": str(run_dir),
                "AGENT_CLIENT_AGY": str(tools_dst / "agy_standin.py"),
                "AGENT_CLIENT_HOOKS": "off",
                "AGY_STANDIN_STATE": str(Path(tmp) / "standin"),
                "AGY_STANDIN_LOG": str(log_file),
                "AGY_STANDIN_MODES": "auto-denied",
                "AGY_HOME": str(Path(tmp) / "agy-home"),
                "ITL_ORIGINALS_OFF": "1",
                "XDG_STATE_HOME": str(Path(tmp) / "xdg-state"),
            }
            r = subprocess.run(["bash", str(tools_dst / "feature-loop.sh"), "single-agent", "1"],
                               cwd=repo, env=env, capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 1, r.stdout + "\n" + r.stderr)
            self.assertIn("auto-denied", r.stdout)
            self.assertIn("sync.py commit", r.stdout)
            self.assertNotIn("cycle 1: compact", r.stdout)
            calls = [json.loads(ln) for ln in log_file.read_text().splitlines()]
            self.assertFalse(any(c.get("method") == "session/prompt" for c in calls), calls)


if __name__ == "__main__":
    unittest.main()
