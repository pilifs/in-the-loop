"""Hook-shaped stand-ins only. No client, configuration or journal access."""
from copy import deepcopy
import json
import unittest

import native_events as native

INVOCATION = "a" * 32


def hook(kind, client="codex", invocation=INVOCATION, **extra):
    if client == "agy":
        payload = dict(hookEventName=kind, conversationId="private-session",
                       toolCall=dict(id="private-call", name="run_command"))
    else:
        payload = dict(hook_event_name=kind, session_id="private-session", tool_use_id="private-call",
                       tool_name="Bash")
        if client == "codex":
            payload["turn_id"] = "private-turn"
    payload.update(extra)
    observation = native.make_event(client, invocation, payload)
    return dict(observation, id=native.identity(observation["source"], observation["key"]))


class Native(unittest.TestCase):
    def test_identical_delivery_deduplicates_and_reversed_finish_has_exact_identity(self):
        task = hook("PostToolUse", "agy", toolCall=dict(id="private-id", name="manage_task", args="private"),
                    error="")
        self.assertEqual(task["data"]["tool"], "manage_task")
        self.assertNotIn("private", json.dumps(task))
        start = hook("PreToolUse")
        finish = hook("PostToolUse", tool_response={"exit_code": 1})
        self.assertEqual(start, hook("PreToolUse", tool_input={"command": "private"}))
        report, = native.project([hook("UserPromptSubmit"), finish, deepcopy(finish), start, hook("Interrupt")])
        self.assertEqual(len(report["events"]), 4)
        tool, = report["tools"]
        self.assertEqual((tool["start"], tool["finish"], tool["status"], tool["state"]),
                         (start["id"], finish["id"], "failed", "paired"))
        turn, = report["turns"]
        self.assertEqual(turn["turn"], tool["turn"])
        self.assertEqual(turn["state"], "interrupted")
        self.assertFalse(report["gaps"])

    def test_new_turn_session_agent_client_and_launch_cannot_borrow_a_start(self):
        raw = [hook("PreToolUse"), hook("PostToolUse", turn_id="second"),
               hook("PostToolUse", session_id="changed"), hook("PostToolUse", agent_id="private-child"),
               hook("PostToolUse", "claude", turn_id="private-turn"),
               hook("PostToolUse", invocation="b" * 32)]
        reports = native.project(raw)
        self.assertEqual(len(reports), 5)
        self.assertEqual(len(reports[0]["turns"]), 2)
        calls = [t for r in reports for t in r["tools"]]
        self.assertEqual([t["state"] for t in calls], ["open"] + ["unmatched"] * 5)
        self.assertEqual(len({t["call"] for t in calls}), 6)
        self.assertTrue(all(t["status"] == "unknown" for t in calls))

    def test_privacy_scope_for_resumed_session_and_child(self):
        fields = dict(prompt="private", transcript_path="private", cwd="private", last_assistant_message="private",
                      tool_input={"command": "private"}, tool_response={"output": "private"}, extra="private")
        data = deepcopy(fields)
        rows = [hook("SessionStart", source="resume", **fields), hook("SubagentStart", agent_id="private", **fields),
                hook("PreToolUse", agent_id="private", tool_name="mcp__private", **fields),
                hook("PostToolUse", agent_id="private", tool_name="mcp__private", **fields),
                hook("SubagentStop", agent_id="private", **fields), hook("Stop", **fields)]
        parent, child = native.project(rows)
        self.assertEqual(data, fields)
        self.assertEqual(parent["events"][0]["mode"], "resume")
        self.assertNotEqual(parent["session"], child["session"])
        self.assertFalse(parent["tools"])
        self.assertEqual(child["tools"][0]["tool"], "mcp_tool_call")
        self.assertEqual(child["tools"][0]["status"], "unknown")
        self.assertNotIn("private", json.dumps([rows, parent, child]))
        self.assertEqual(rows[0]["inputs"], [INVOCATION])
        self.assertTrue(all(row["source"] == "native/codex" for row in rows))

    def test_claude_boundaries_remain_distinct_without_turn_id(self):
        first = hook("UserPromptSubmit", "claude")
        second = hook("UserPromptSubmit", "claude")
        self.assertNotEqual(first["id"], second["id"])
        report, = native.project([first, hook("PreToolUse", "claude"), second,
                                  hook("PostToolUseFailure", "claude", is_interrupt=True),
                                  hook("StopFailure", "claude"), hook("SessionEnd", "claude")])
        self.assertFalse(report["turns"])
        self.assertEqual(len(report["events"]), 6)
        self.assertEqual([r["kind"] for r in report["events"][-2:]], ["TurnFailed", "SessionEnded"])
        call, = report["tools"]
        self.assertEqual((call["state"], call["status"], call["turn"]), ("paired", "cancelled", None))
        self.assertEqual(hook("PostToolUseFailure", "claude")["data"]["status"], "failed")

    def test_missing_or_conflicting_calls_cannot_pair_or_report_success(self):
        rows = [hook("PreToolUse", tool_use_id=None), hook("PostToolUse", tool_use_id=None),
                hook("PreToolUse"), hook("PostToolUse", tool_response={"exit_code": 0}),
                hook("PostToolUse", tool_response={"exit_code": 1}), hook("Stop"), hook("Interrupt")]
        report, = native.project(rows)
        self.assertEqual([r["state"] for r in report["tools"]], ["open", "unmatched", "conflict"])
        self.assertTrue(all(r["status"] == "unknown" for r in report["tools"]))
        self.assertEqual(report["turns"][0]["state"], "conflict")
        self.assertIsNone(report["turns"][0]["stop"])
        self.assertIsNone(report["turns"][0]["interruption"])
        self.assertEqual(len(report["gaps"]), 7)
        self.assertEqual(native.project([hook("PreToolUse"), hook("PostToolUse", tool_name="Edit")])
                         [0]["tools"][0]["state"], "conflict")

    def test_agy_model_activity_is_separate_from_user_turns_and_result_text(self):
        rows = [hook("PreInvocation", "agy", invocationNum=0), hook("PreToolUse", "agy", stepIdx=0),
                hook("PostToolUse", "agy", error="private", result="private", stepIdx=8),
                hook("PostInvocation", "agy", invocationNum=0), hook("Stop", "agy")]
        report, = native.project(rows)
        self.assertFalse(report["turns"])
        self.assertEqual(report["events"][0]["modelCall"], report["events"][3]["modelCall"])
        self.assertEqual(report["tools"][0]["status"], "failed")
        self.assertEqual(hook("PostToolUse", "agy")["data"]["status"], "unknown")
        self.assertEqual(hook("PostToolUse", "agy", error="")["data"]["status"], "completed")
        self.assertNotIn("private", json.dumps(report))
        self.assertIsNone(native.make_event("agy", INVOCATION, {"hookEventName": "PreToolUse", "toolCall": []}))

    def test_compaction_discards_text_and_repeated_requests_do_not_share_a_turn_outcome(self):
        failed = [hook("PostModelRequest", status="failed", error="private") for _ in range(2)]
        self.assertNotEqual(failed[0]["id"], failed[1]["id"])
        compact = hook("PostCompact", trigger="auto", compact_summary="private")
        report, = native.project([hook("PreModelRequest"), *failed, compact])
        self.assertEqual([r.get("status") for r in report["events"]], [None, "failed", "failed", None])
        self.assertEqual(report["events"][-1]["trigger"], "auto")
        self.assertEqual(report["turns"][0]["state"], "open")
        self.assertNotIn("private", json.dumps(report))

    def test_invalid_shapes_and_untrusted_fields_never_become_managed_events(self):
        for client, invocation, payload in [("unknown", INVOCATION, {}), ("codex", "x", {}),
                                            ("agy", INVOCATION, None), ("claude", INVOCATION, {}),
                                            ("codex", INVOCATION, dict(hook_event_name="ContextSelected")),
                                            ("codex", INVOCATION, dict(hook_event_name="Stop", turn_id=[]))]:
            self.assertIsNone(native.make_event(client, invocation, payload))
        start = hook("PreToolUse", session_id=None)
        finish = hook("PostToolUse", session_id=None)
        bad = hook("PreToolUse")
        bad["data"]["command"] = "private"
        other = dict(start, source="agent-client/codex")
        with self.assertRaisesRegex(ValueError, "invalid native"):
            native.project([bad])
        rejected = []
        report, = native.project([other, start, bad, finish], on_gap=rejected.append)
        self.assertEqual(rejected, [bad])
        self.assertEqual([t["state"] for t in report["tools"]], ["open", "unmatched"])
        self.assertFalse(report["turns"])
        self.assertNotIn("private", json.dumps(report))
