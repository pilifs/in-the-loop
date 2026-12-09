"""Provider finality, cut restoration, scanner parity and bounded corrections on synthetic input."""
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
        _, _, full = self.capture(b"".join(map(row, docs)))
        expected = b"".join(self.policy(trace_cut.serialize(trace_cut.visible(item))) for item in agy_transcript.claude_view(docs))
        self.assertEqual(full, expected)
        self.assertIn(b"agy-call-1-0", full)
        docs.append({"type": "NEW_FORMAT", "source": "MODEL", "step_index": 3})
        with self.assertRaisesRegex(WriterError, "private format review"):
            self.capture(b"".join(map(row, docs)))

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
