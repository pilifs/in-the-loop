"""Limits on reuse when the renderer or the record evidence differs."""
import os
from pathlib import Path
import secrets
import tempfile
import unittest
from unittest.mock import Mock, patch


class Variants(unittest.TestCase):
    def setUp(self):
        self.root = root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        env = {k: str(root / k) for k in (
            "HOME", "TMPDIR", "XDG_CONFIG_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME",
            "ITL_ORIGINALS_HOME", "ITL_ORIGINALS_CACHE", "ITL_JOURNAL", "ITL_TRANSFERS_HOME")}
        env.update(ITL_ORIGINALS_STORE=f"dir:{root / 'store'}", ITL_ORIGINALS_UPLOAD="manual",
                   ITL_ORIGINALS_RESERVE="0", ITL_UNDER_TEST="1")
        self.enterContext(patch.dict(os.environ, env, clear=True))
        import capture_store
        self.c = capture_store
        self.args = (([], "fixture"), {}, (secrets.token_hex(32), [], []))

    def test_untracked_renderers_cannot_borrow_another_rendering(self):
        from test_capture_decisions import say
        self.enterContext(patch("artifacts.os.fsync", lambda fd: None))
        source = self.root / "source"
        source.write_bytes(say("/".join(("", "Users", "example"))))
        store = self.c.CaptureStore(self.root / "store")

        class Other(self.c.Redactor):
            def __call__(self, text):
                return super().__call__(text.replace("example", "other"))

        class ExtraDecision(self.c.Redactor):
            def _approved(self, kind, value):
                return self.answer

        ordinary = self.c.Redactor(*self.args)
        extra = ExtraDecision(*self.args)

        def render(rules):
            return store.capture(source, "session", "stream", rules)[2]

        original = render(ordinary)
        self.assertTrue(render(Other(*self.args)) != original)
        self.assertTrue(render(ordinary) == original)
        extra.answer = True
        self.assertTrue(render(extra) != original)
        extra.answer = False
        self.assertTrue(render(extra) == original)

    def test_only_consistent_evidence_for_this_record_counts(self):
        rules = self.c.Redactor(*self.args)
        decisions = self.c._RecordDecisions(rules, self.c.key("selection"))
        record, first, second = map(self.c.key, ("record", "first", "second"))
        index = Mock()
        a = decisions.variant(record, [])
        questions = sorted([first, second])
        b = decisions.variant(record, questions)
        rows = {a: {"sha256": first, "questions": []}, b: {"sha256": second, "questions": questions}}
        index.record.return_value = rows
        self.assertIsNone(decisions.lookup(index, self.c.key("another record"))[1])
        with self.assertRaisesRegex(self.c.WriterError, "conflicting"):
            decisions.lookup(index, record)
        for invalid in (False, [], {a: {}}, {a: {"sha256": first, "questions": False}}):
            index.record.return_value = invalid
            with self.assertRaises(self.c.WriterError):
                decisions.lookup(index, record)
        index.record.side_effect = ValueError()
        with self.assertRaises(self.c.WriterError):
            decisions.lookup(index, record)
