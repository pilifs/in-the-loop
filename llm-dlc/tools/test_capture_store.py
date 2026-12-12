"""Provider finality, cut restoration, scanner parity and bounded corrections on synthetic input."""
import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import agy_transcript
import codex_rollout
from capture_store import CaptureStore
from commit_writer import WriterError
import redactor
import trace_cut


def row(doc):
    return (json.dumps(doc, ensure_ascii=False) + "\n").encode()


class Cuts(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        env = mock.patch.dict(os.environ, {"ITL_ORIGINALS_HOME": str(root / "archive"), "ITL_ORIGINALS_OFF": "",
                                          "ITL_ORIGINALS_RESERVE": "0"})
        env.start()
        self.addCleanup(env.stop)
        self.store = CaptureStore(root / "cuts")
        self.source = root / "provider"
        self.secret = bytes(range(32))
        self.policy = self.rules()

    def rules(self, approved=(), literals=()):
        return redactor.Redactor((list(literals), "fixtureuser"), {},
                                 (self.secret.hex(), [list(p) for p in approved], []))

    def capture(self, raw, **options):
        self.source.write_bytes(raw)
        return self.store.capture(self.source, "fixture", "fixture/child", options.pop("policy", self.policy), **options)

    def test_partial_utf8_rotation_duplicate_and_corrupt_retained_segment(self):
        visible = row({"type": "user", "message": {"role": "user", "content": "First"}})
        later = row({"type": "assistant", "message": {"role": "assistant", "content": "next €"}})
        boundary = later.index("€".encode()) + 1
        a, once, plain = self.capture(visible + later[:boundary])
        self.assertEqual(once["pendingSourceBytes"], boundary)
        b, next_, full = self.capture(visible + later)
        self.assertTrue(full.startswith(plain))
        self.assertEqual((b["generation"], next_["recordsRedacted"]), (a["generation"], 1))
        self.assertEqual(a["segments"][0], b["segments"][0])
        duplicate, warm, _ = self.capture(visible + later)
        self.assertEqual((duplicate, warm["recordsRedacted"]), (b, 0))
        restored = self.store.restore("fixture", a["sha256"], once["cutId"])
        self.assertEqual(restored, (a, plain))
        rr, _, _ = self.capture(later)
        self.assertGreater(rr["generation"], b["generation"])
        self.store.object(a["segments"][0]["sha256"]).write_bytes(b"changed")
        with self.assertRaisesRegex(WriterError, "altered segment"):
            self.store.restore("fixture", a["sha256"], once["cutId"])

    def test_codex_waits_for_the_response_id_and_uses_the_full_reader_on_restart(self):
        docs = [{"type": "session_meta", "payload": {"cwd": "/fixture"}},
                {"type": "turn_context", "payload": {"model": "fixture"}},
                {"type": "response_item", "payload": {"type": "message", "role": "assistant", "channel": "final",
                                                     "content": [{"type": "output_text", "text": "Ready"}]}}]
        a, state, prefix = self.capture(b"".join(map(row, docs)))
        self.assertNotIn(b"Ready", prefix)
        self.assertGreater(state["pendingSourceBytes"], 0)
        docs += [{"type": "token_usage_record", "payload": {"response_id": "completed-call", "usage": {"output_tokens": 2}}}]
        self.store = CaptureStore(self.store.root)
        b, _, full = self.capture(b"".join(map(row, docs)))
        expected = b"".join(self.policy(trace_cut.serialize(trace_cut.visible(item))) for item in codex_rollout.claude_view(docs))
        self.assertEqual(full, expected)
        self.assertTrue(full.startswith(prefix))
        self.assertNotEqual(a["sha256"], b["sha256"])

    def test_agy_nested_tool_state_and_unreviewed_shapes_stay_scoped(self):
        docs = [{"type": "USER_INPUT", "source": "USER_EXPLICIT", "step_index": 0, "content": "Search"},
                {"type": "PLANNER_RESPONSE", "source": "MODEL", "step_index": 1, "content": "Done",
                 "tool_calls": [{"name": "sample", "args": {"ordinary": "value"}}]},
                {"type": "GENERIC", "source": "TOOL", "step_index": 2, "content": "result"}]
        first_cut, first_state, full = self.capture(b"".join(map(row, docs)))
        expected = b"".join(self.policy(trace_cut.serialize(trace_cut.visible(item))) for item in agy_transcript.claude_view(docs))
        self.assertEqual(full, expected)
        self.assertIn(b"agy-call-1-0", full)
        self.assertNotIn("unknownRecordTypes", first_state)
        docs.append({"type": "NEW_FORMAT", "source": "MODEL", "step_index": 3, "body": "synthetic-unreviewed-body"})
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            second_cut, second_state, after_unknown = self.capture(b"".join(map(row, docs)))
        self.assertEqual(after_unknown, full)
        self.assertNotIn(b"synthetic-unreviewed-body", after_unknown)
        self.assertIn("antigravity", err.getvalue())
        self.assertIn("NEW_FORMAT", err.getvalue())
        self.assertNotIn("synthetic-unreviewed-body", err.getvalue())
        self.assertEqual(second_state.get("unknownRecordTypes"), {"antigravity": ["NEW_FORMAT"]})
        self.assertEqual(second_cut["segments"], first_cut["segments"])
        docs.append({"type": "PLANNER_RESPONSE", "source": "MODEL", "step_index": 4, "content": "Continued"})
        with contextlib.redirect_stderr(io.StringIO()):
            third_cut, third_state, extended = self.capture(b"".join(map(row, docs)))
        self.assertTrue(extended.startswith(full))
        self.assertIn(b"Continued", extended)
        self.assertEqual(third_state["recordsRedacted"], 1)
        self.assertEqual(third_cut["segments"][:len(first_cut["segments"])], first_cut["segments"])

    def test_claude_classification_metadata_validation_and_unknown_drop_with_warning(self):
        ts1 = "2026-12-12T10:00:00Z"
        ts2 = "2026-12-12T10:00:05.123Z"
        ts3 = "2026-12-12T10:00:10+00:00"
        docs = [
            {"type": "user", "timestamp": ts1, "uuid": "u1", "sessionId": "s1", "parentUuid": None,
             "version": "2.1.0", "isSidechain": False,
             "message": {"role": "user", "content": "Hello world"}},
            {"type": "assistant", "timestamp": ts2, "uuid": "a1", "sessionId": "s1", "parentUuid": "u1",
             "requestId": "req-1", "effort": "high", "thinkingDurationMs": 420,
             "message": {"role": "assistant", "id": "msg-1", "model": "claude-fixture", "stop_reason": "end_turn",
                         "usage": {"input_tokens": 10, "output_tokens": 5},
                         "content": [{"type": "thinking", "thinking": "synthetic-private-thought", "signature": "sig"},
                                     {"type": "text", "text": "Hi there"}]}},
            {"type": "system", "subtype": "compact_boundary", "timestamp": ts3,
             "compactMetadata": {"trigger": "auto", "preTokens": 500000, "postTokens": 12000, "durationMs": 900,
                                 "privateExtra": "must-not-appear"}},
            {"type": "ai-title", "aiTitle": "Synthetic session title", "extraField": "dropped"},
            {"type": "progress", "timestamp": ts3, "data": {"body": "synthetic-progress-body"}},
            {"type": "user", "timestamp": ts3, "isMeta": True, "message": {"role": "user", "content": "meta-private"}},
            {"type": "user", "timestamp": ts3, "isCompactSummary": True,
             "message": {"role": "user", "content": "compact-private"}},
            {"type": "assistant", "timestamp": ts3,
             "message": {"role": "assistant", "channel": "analysis", "content": "channel-private"}},
            *(
                {"type": kind, "timestamp": ts3, "payload": f"synthetic-dropped-{kind}"}
                for kind in sorted(trace_cut.CLAUDE_DROPPED)
            ),
            {"type": "future-telemetry-v9", "timestamp": ts3, "body": "synthetic-future-body"},
            {"type": "weird type with spaces", "body": "synthetic-spaced-body"},
        ]
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            first_cut, first_state, plain = self.capture(b"".join(map(row, docs)))
        expected_rows = [
            {"type": "user", "timestamp": ts1, "uuid": "u1", "sessionId": "s1",
             "version": "2.1.0", "isSidechain": False, "message": {"role": "user", "content": "Hello world"}},
            {"type": "assistant", "timestamp": ts2, "uuid": "a1", "sessionId": "s1", "parentUuid": "u1",
             "requestId": "req-1", "effort": "high", "thinkingDurationMs": 420,
             "message": {"role": "assistant", "id": "msg-1", "model": "claude-fixture", "stop_reason": "end_turn",
                         "usage": {"input_tokens": 10, "output_tokens": 5},
                         "content": [{"type": "text", "text": "Hi there"}]}},
            {"type": "system", "subtype": "compact_boundary", "timestamp": ts3,
             "compactMetadata": {"trigger": "auto", "preTokens": 500000, "postTokens": 12000, "durationMs": 900}},
            {"type": "ai-title", "aiTitle": "Synthetic session title"},
            {"type": "progress", "timestamp": ts3},
        ]
        expected = b"".join(self.policy(trace_cut.serialize(item)) for item in expected_rows)
        self.assertEqual(plain, expected)
        for forbidden in (b"synthetic-private-thought", b"must-not-appear", b"synthetic-progress-body",
                          b"meta-private", b"compact-private", b"channel-private", b"synthetic-dropped-",
                          b"synthetic-future-body", b"synthetic-spaced-body", b"future-telemetry-v9"):
            self.assertNotIn(forbidden, plain)
        self.assertIn("claude", err.getvalue())
        self.assertIn("future-telemetry-v9", err.getvalue())
        self.assertIn("<str>", err.getvalue())
        self.assertNotIn("weird type with spaces", err.getvalue())
        self.assertNotIn("synthetic-future-body", err.getvalue())
        self.assertEqual(first_state.get("unknownRecordTypes"), {"claude": ["<str>", "future-telemetry-v9"]})
        # Appending another record reuses the verified prefix segments cleanly.
        docs.append({"type": "user", "timestamp": "2026-12-12T10:01:00Z",
                     "message": {"role": "user", "content": "Second turn"}})
        with contextlib.redirect_stderr(io.StringIO()):
            second_cut, second_state, extended = self.capture(b"".join(map(row, docs)))
        self.assertTrue(extended.startswith(plain))
        self.assertEqual(second_state["recordsRedacted"], 1)
        self.assertEqual(second_cut["segments"][:len(first_cut["segments"])], first_cut["segments"])

    def test_claude_metadata_shape_validation_rejects_malformed_fields(self):
        bad_rows = [
            {"type": "progress", "timestamp": {"nested": "body"}},
            {"type": "progress", "timestamp": 1234567890},
            {"type": "progress", "timestamp": "not-an-iso-timestamp"},
            {"type": "user", "timestamp": "bad-ts", "message": {"role": "user", "content": "hi"}},
            {"type": "system", "subtype": "compact_boundary", "compactMetadata": "not-a-dict"},
            {"type": "system", "subtype": "compact_boundary", "compactMetadata": {"trigger": ["bad"]}},
            {"type": "system", "subtype": "compact_boundary", "compactMetadata": {"preTokens": True}},
            {"type": "ai-title", "aiTitle": {"nested": "not-a-string"}},
        ]
        for bad in bad_rows:
            with self.subTest(bad=bad), self.assertRaisesRegex(WriterError, "invalid provider"):
                self.capture(row(bad))

    def test_approved_correction_only_redacts_affected_records_and_keeps_both_cuts(self):
        value = "198.51." + "100.46"
        raw = b"".join(row({"type": "user", "message": {"role": "user", "content": text}})
                       for text in ("first " + value, "independent second", "independent third"))
        a, state, before = self.capture(raw)
        approved = self.rules([("public-ip", value)])
        b, work, after = self.capture(raw, policy=approved)
        self.assertEqual(work["recordsRedacted"], 1)
        self.assertEqual(work["bytesHashed"], len(after))
        self.assertNotEqual(before, after)
        self.assertIn(value.encode(), after)
        self.assertEqual(self.capture(raw, policy=approved, full=True)[2], after)
        self.assertEqual(self.capture(raw)[2], before)
        self.assertEqual(self.store.restore("fixture", a["sha256"], state["cutId"])[1], before)
        self.assertNotEqual(a["sha256"], b["sha256"])

    def test_private_channels_are_excluded_before_provider_normalization(self):
        private = "synthetic withheld text"
        for docs in ([{"type": "assistant", "message": {"role": "assistant", "channel": "analysis", "content": private}}],
                     [{"type": "session_meta", "payload": {}}, {"type": "response_item", "payload": {
                         "type": "message", "role": "assistant", "channel": "summary", "content": private}},
                      {"type": "token_usage_record", "payload": {"response_id": "settled"}}],
                     [{"type": "PLANNER_RESPONSE", "source": "MODEL", "step_index": 0,
                       "content": private, "visibility": "private"}]):
            self.assertNotIn(private.encode(), self.capture(b"".join(map(row, docs)))[2])


if __name__ == "__main__":
    unittest.main()
