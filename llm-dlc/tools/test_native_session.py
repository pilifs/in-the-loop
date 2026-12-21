"""Native CLI hooks, command markers and offline evidence. No real clients or sessions."""
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

import evidence_coverage as coverage
import native_session as native
from native_events import HOOKS, event, identity


ID = "a" * 32
COMMAND = "python3 -IB llm-dlc/tools/native_session.py command test-case -- echo ignored"


class Store:
    def __init__(self):
        self.entries = {}

    def read(self, **_):
        return list(self.entries.values())

    def append(self, rows):
        added = []
        for row in rows:
            ref = identity(row["source"], row["key"])
            if ref not in self.entries:
                added.append(ref)
                self.entries[ref] = dict(row, id=ref)
        return added


class Terminal(unittest.TestCase):
    def setUp(self):
        self.history = Store()

    def observe(self, hook, **fields):
        row = dict(hook_event_name=hook, turn_id="first", session_id="private-session",
                   tool_use_id="private-tool", tool_name="Bash", tool_input=dict(command=COMMAND))
        row.update(fields)
        with patch.object(native, "_context", return_value=(self.history, ID)):
            native.observe("codex", json.dumps(row).encode())

    def test_only_one_guarded_claim_can_supply_the_command(self):
        self.observe("UserPromptSubmit")
        self.observe("PreToolUse")
        prompt, tool, marker = self.history.read()
        self.assertNotIn("ignored", json.dumps(self.history.read()))
        for label in ("wrong-label", "x"):
            with self.assertRaises(ValueError):
                native.command_context(self.history, ID, "codex", label)
        ref = native.command_context(self.history, ID, "codex", "test-case")
        with self.assertRaises(ValueError):
            native.command_context(self.history, ID, "codex", "test-case")
        self.assertEqual(ref, tool["id"])
        call = event("jobs/direct", "test", "JobSubmitted", dict(job="count", attempt="test", work=None,
                                                                request="t"), inputs=[ID, ref])
        operation = "b" * 32
        plan = event("plan-attempts", operation, "PlanOperationAttempted",
                     dict(operation="check", attempt=operation), inputs=[ID, ref])
        tests = event("test-runs", "c" * 32, "TestRunRequested", {}, inputs=[ID, ref])
        self.history.append([call, plan, tests])
        self.observe("PostToolUse", tool_response=dict(exit_code=0))
        self.observe("Stop")
        rows = self.history.read()
        report, = native.reports(rows)
        self.assertEqual([r["kind"] for r in report["actions"]],
                         ["JobSubmitted", "PlanOperationAttempted", "TestRunRequested"])
        self.assertTrue(all(r["prompt"] == prompt["id"] for r in report["actions"]))
        for removed in (marker, rows[3]):
            unbound, = native.reports([r for r in rows if r != removed])
            self.assertEqual(unbound["actions"], [])
        result = coverage.analyze(dict(scope={}, streams={"s": dict(status="verified", priorImports="excluded")},
                                       sources=[]), {"s": rows}, dict(calls=[], exhaustive=False))
        self.assertEqual(result["observations"][0]["nativeContext"]["prompt"], prompt["id"])
        self.assertEqual(len(result["nativeSessions"]), 1)
        self.assertEqual(result["counts"]["unresolvedAttribution"], 0)
        managed = coverage.analyze(dict(scope={}, streams={"s": dict(status="verified", priorImports="excluded")},
                                        sources=[]), {"s": rows}, dict(calls=[], legs=[], exhaustive=False))
        self.assertEqual(managed["nativeSessions"], [])

    def test_unavailable_stale_and_duplicate_context_always_runs_the_child_once(self):
        self.observe("PreToolUse")
        self.observe("PreToolUse", tool_use_id="second")
        with self.assertRaises(ValueError):
            native.command_context(self.history, ID, "codex", "test-case")
        with (patch.dict(os.environ, ITL_EVENT_NATIVE="codex", ITL_EVENT_INPUT="stale"),
              patch.object(native.os, "execvpe") as launch, patch.object(native.sys, "stderr")):
            native.command("test-case", ["echo", "ok"])
        launch.assert_called_once()
        self.assertNotIn("ITL_EVENT_INPUT", launch.call_args.args[2])
        self.assertEqual(launch.call_args.args[1], ["echo", "ok"])

    def test_no_assignment_after_tool_end_or_without_an_explicit_literal_prefix(self):
        self.observe("PreToolUse")
        self.observe("PostToolUse")
        with self.assertRaises(ValueError):
            native.command_context(self.history, ID, "codex", "test-case")
        for command in ("echo " + COMMAND, COMMAND.replace("test-case", "$runtime"), "ordinary"):
            self.history = Store()
            self.observe("PreToolUse", tool_input=dict(command=command))
            self.assertEqual(len(self.history.read()), 1)

    def test_unsupported_hook_payloads_and_managed_context_do_not_record(self):
        with patch.object(native, "_context", return_value=(self.history, ID)):
            for raw in (b"", b'{"x":1,"x":2}', b'{"unknown":"data"}', b"x" * (native.MAX_INPUT + 1)):
                with self.assertRaises(ValueError):
                    native.observe("codex", raw)
        self.assertEqual(self.history.read(), [])
        env = dict(ITL_EVENT_NATIVE="agy", ITL_EVENT_NATIVE_ROOT=str(Path.cwd()), ITL_EVENT_NATIVE_ID=ID,
                   ITL_EVENT_NATIVE_CLI="/cli", ITL_EVENT_CLI="/cli", ITL_EVENT_INVOCATION=ID,
                   ITL_EVENT_START="a" * 64)
        for update in (dict(ITL_EVENT_INPUT="parent"), dict(ITL_EVENT_LEG="managed"),
                       dict(ITL_EVENT_START=""), dict(ITL_EVENT_NATIVE_CLI="/other"),
                       dict(ITL_EVENT_NATIVE_ID="b" * 32)):
            with patch.dict(os.environ, dict(env, **update), clear=True), self.assertRaises(ValueError):
                native._context("agy")

    def test_agy_pre_tool_is_silent_on_success_and_failure(self):
        from io import StringIO, BytesIO
        from types import SimpleNamespace
        for error in (None, ValueError()):
            output = StringIO()
            with (patch.object(native, "observe", side_effect=error),
                  patch.object(native.sys, "stdin", SimpleNamespace(buffer=BytesIO(b"{}"))),
                  patch.object(native.sys, "stderr", StringIO()), patch.object(native.sys, "stdout", output)):
                native.hook("agy")
            self.assertEqual(output.getvalue(), "")

    def test_agy_command_line_never_overrides_a_conflicting_alias(self):
        args = dict(CommandLine=COMMAND)
        data = dict(hookEventName="PreToolUse", conversationId="test", toolCall=dict(name="run_command",
                                                                                    id="call", args=args))
        tool = native.native_events.make_event("agy", ID, data)
        self.assertIsNotNone(native._marker(tool, ID, data))
        args.update(command="other")
        self.assertIsNone(native._marker(tool, ID, data))

    def test_hook_matrix_is_guarded_and_does_not_bypass_existing_hooks(self):
        root = Path(__file__).resolve().parents[2]
        for provider, path in (("claude", ".claude/settings.json"), ("codex", ".codex/hooks.json"),
                               ("agy", ".agents/hooks.json")):
            doc = json.loads((root / path).read_bytes())
            config = doc["itl-native" if provider == "agy" else "hooks"]
            covered = set()
            for name, groups in config.items():
                commands = [h for group in groups for h in group.get("hooks", [group])
                            if "native_session.py" in h["command"]]
                self.assertLessEqual(len(commands), 1)
                if commands:
                    covered.add(name)
                    item, = commands
                    self.assertEqual((item["type"], item["timeout"]), ("command", 3))
                    if provider == "agy":
                        self.assertNotIn("echo", item["command"])
                    for guard in ("ITL_EVENT_NATIVE_ID", "ITL_EVENT_INVOCATION", "ITL_EVENT_START",
                                  "git rev-parse --show-toplevel", "hook " + provider):
                        self.assertIn(guard, item["command"])
            self.assertEqual(covered, set(HOOKS[provider]))
