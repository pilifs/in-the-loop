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
        self.reads = []

    def read(self, *, focus=None, sources=None, **_):
        self.reads.append(dict(focus=focus, sources=sources))
        rows = list(self.entries.values())
        if focus is not None:
            rows = [r for r in rows if focus in r.get("inputs", ())]
        if sources is not None:
            rows = [r for r in rows if r["source"] in sources]
        return rows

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
        # A malformed native event from an unrelated earlier invocation must not break command_context.
        bad_ref, = self.history.append([event("native/codex", "foreign-bad", "ToolStarted", {"bad": True}, inputs=["b" * 32])])
        for label in ("wrong-label", "x"):
            with self.assertRaises(ValueError):
                native.command_context(self.history, ID, "codex", label)
        ref = native.command_context(self.history, ID, "codex", "test-case")
        self.assertEqual(self.history.reads[-1]["focus"], ID)
        self.history.entries.pop(bad_ref)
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
        # Even if a claim were injected after two markers shared the token, reports() must refuse it.
        dup_rows = self.history.read()
        first_marker = next(r for r in dup_rows if r["kind"] == "CommandContext")
        token = native._token(ID, "test-case")
        dup_claim = event(native.SOURCE, "claim/" + token, "CommandClaimed", {}, inputs=[ID, first_marker["id"]])
        dup_claim_id = identity(dup_claim["source"], dup_claim["key"])
        dup_call = event("jobs/direct", "dup", "JobSubmitted",
                         dict(job="count", attempt="dup", work=None, request="t"),
                         inputs=[ID, first_marker["inputs"][1]])
        dup_call_id = identity(dup_call["source"], dup_call["key"])
        claim, call = dict(dup_claim, id=dup_claim_id), dict(dup_call, id=dup_call_id)
        self.observe("PostToolUse", tool_response=dict(exit_code=0))
        finish = self.history.read()[-1]
        for before in (dup_rows, [*dup_rows[:-1], dict(dup_rows[-1], data={"bad": True})],
                       [*dup_rows[:2], finish]):
            report, = native.reports([*before, claim, call])
            self.assertEqual(report["actions"], [])
        # Later reuse and completion do not undo the first legitimate claim.
        report, = native.reports([*dup_rows[:2], claim, *dup_rows[2:], call, finish])
        self.assertEqual([item["event"] for item in report["actions"]], [dup_call_id])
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
                        self.assertIn("|| :;", item["command"])
                    else:
                        self.assertIn("|| echo '{}';", item["command"])
                    for guard in ("ITL_EVENT_NATIVE_ID", "ITL_EVENT_INVOCATION", "ITL_EVENT_START",
                                  "git rev-parse --show-toplevel", "hook " + provider):
                        self.assertIn(guard, item["command"])
            self.assertEqual(covered, set(HOOKS[provider]))

    def test_native_cli_rejects_empty_scope_and_focuses_explicit_invocations(self):
        with patch.object(native.sys, "argv", ["native_session.py", "show", "--itl", "/abs/itl", "--invocation", ""]):
            with self.assertRaises(SystemExit) as caught, patch.object(native.sys, "stderr"):
                native.main()
            self.assertEqual(caught.exception.code, 1)

        with (patch.object(native.sys, "argv", ["native_session.py", "run", "--itl", "/abs/itl",
                                                "--session", "  ", "codex"]),
              patch.object(native.sys, "stderr"), patch.object(native.subprocess, "Popen") as launch,
              self.assertRaises(SystemExit) as caught):
            native.main()
        self.assertEqual(caught.exception.code, 1)
        launch.assert_not_called()
        with (patch.object(native.sys, "argv", ["native_session.py", "show", "--itl", "/abs/itl",
                                                "--invocation", ID]),
              patch.object(native.sys, "stdout"), patch.object(native, "Events", return_value=self.history)):
            native.main()
        self.assertEqual(self.history.reads[-1]["focus"], ID)
