"""Compare durable cuts to independent renders of invented provider prefixes."""
from hashlib import sha256
import json
import os
from pathlib import Path
import secrets
import sqlite3
import tempfile
import unittest
from unittest.mock import patch


def say(content):
    return (json.dumps({"type": "user", "message": {"role": "user", "content": content}}) + "\n").encode()


class Decisions(unittest.TestCase):
    def setUp(self):
        self.root = root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        env = {k: str(root / k) for k in (
            "HOME", "TMPDIR", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_STATE_HOME", "XDG_DATA_HOME",
            "ITL_TRANSFERS_HOME", "ITL_JOURNAL", "ITL_ORIGINALS_HOME", "ITL_ORIGINALS_CACHE")}
        env.update(ITL_ORIGINALS_STORE=f"dir:{root / 'store'}", ITL_ORIGINALS_UPLOAD="manual",
                   ITL_ORIGINALS_RESERVE="0", ITL_UNDER_TEST="1")
        self.enterContext(patch.dict(os.environ, env, clear=True))
        import capture_store
        import redactor
        self.c, self.r = capture_store, redactor
        self.enterContext(patch("artifacts.os.fsync", lambda fd: None))
        self.source = root / "source"
        self.marker = secrets.token_bytes(32)
        self.kind = "other-home-dir"
        self.first, self.value, self.other = ["/".join(("", "Users", word)) for word in ("first", "example", "other")]

    def rules(self, decision=None, *, first=False):
        approved = [(self.kind, self.first)] if first else []
        ids = []
        if decision == "value":
            approved.append((self.kind, self.value))
        elif decision:
            ids.append(self.r.finding_id(self.kind, self.value, self.marker if decision == "current" else None))
        return self.r.Redactor(([], "fixture"), dict.fromkeys(ids), (self.marker.hex(), approved, ids))

    def compare(self, raw, rules, cut, data):
        # No shared renderer, parser state, store or scan cache, even between historical boundaries.
        import redaction_rules
        import trace_cut
        fresh = redaction_rules.Rules(*rules.inputs, rules.marking)
        rows, ends = trace_cut.complete(raw)
        visible, count = trace_cut.normalize(rows)
        expected = b"".join(fresh(trace_cut.serialize(row)) for row in visible if row is not None)
        self.assertEqual(cut["sourceEnd"], ends[count - 1])
        self.assertTrue(data == expected)
        self.assertEqual(cut["bytes"], len(expected))
        self.assertTrue(cut["sha256"] == sha256(expected).hexdigest())
        self.assertFalse(self.rejected(rules, data))

    def rejected(self, rules, data):
        scan = self.r.ScanCache(rules, path=None, trusted=False)
        hits = scan.hits(None, sha256(data).hexdigest(), data)
        return bool(rules.cached_leaks(hits) or rules.cached_review(hits))

    def capture(self, raw, rules, **options):
        self.source.write_bytes(raw)
        cut, state, data = self.store.capture(self.source, "session", "stream", rules, **options)
        self.compare(raw, rules, cut, data)
        return cut, state, data

    def historical(self, raw, original, rules):
        cut, state, data = original
        # A prior binding, including one already used for publication, still names exactly those bytes.
        self.assertTrue(self.store.restore("session", cut["sha256"], state["cutId"]) == (cut, data))
        successor = self.store.rendition("session", cut["sha256"], rules)
        self.assertIsNotNone(successor)
        current, plain = self.store.restore("session", successor["sha256"], successor["cutId"])
        self.assertTrue(successor["bytes"] == len(plain) and successor["sha256"] == current["sha256"])
        self.compare(raw, rules, current, plain)

    def transitions(self, decision):
        for later in (False, True):
            root = self.root / str(later)
            self.store = self.c.CaptureStore(root)
            one = say((self.first if later else "") + self.value)
            two = one + say(self.other)
            three = two + say("third")
            first = self.capture(one, self.rules())
            second = self.capture(two, self.rules())
            self.assertEqual(second[1]["segmentsReused"], 1)
            self.assertFalse(self.value.encode() in second[2])
            approved = self.capture(two, self.rules(decision))
            self.assertTrue(self.value.encode() in approved[2])
            self.assertEqual(approved[1]["recordsRedacted"], 1)  # The neighbor has a different decision.
            for raw, old in ((one, first), (two, second)):
                self.historical(raw, old, self.rules(decision))
            self.store = self.c.CaptureStore(root)
            _, same, _ = self.capture(two, self.rules(decision))
            self.assertEqual((same["recordsNormalized"], same["recordsRedacted"], same["segmentsReused"]), (0, 0, 2))
            appended = self.capture(three, self.rules(decision))
            self.assertEqual((appended[1]["recordsNormalized"], appended[1]["segmentsReused"]), (1, 2))
            self.store = self.c.CaptureStore(root)
            revoked = self.capture(three, self.rules())
            self.assertFalse(self.value.encode() in revoked[2])
            self.assertTrue(self.rejected(self.rules(), appended[2]))
            for raw, old in ((two, approved), (three, appended)):
                self.historical(raw, old, self.rules())
            # Change the decision and append in the same call. Both variants already exist.
            four = three + say("fourth")
            again = self.capture(four, self.rules(decision))
            self.assertEqual(again[1]["recordsRedacted"], 1)
            self.store = self.c.CaptureStore(root)
            last = self.capture(four + say("last"), self.rules())
            self.assertEqual(last[1]["recordsRedacted"], 1)
            self.historical(four, again, self.rules())

    def test_value(self):
        self.transitions("value")

    def test_current_review(self):
        self.transitions("current")

    def test_legacy_review(self):
        self.transitions("legacy")

    def test_each_variant_keeps_its_own_marking_path(self):
        self.store = self.c.CaptureStore(self.root / "store")
        raw = say(self.first + self.value)
        # Approving the first match removes the question about the second. Removing
        # that approval makes the second decision matter again.
        for first, later in ((False, None), (True, None), (True, "legacy"), (False, "legacy"), (False, None)):
            self.capture(raw, self.rules(later, first=first))
        with sqlite3.connect(self.store.stream("stream") / "index.sqlite") as db:
            metadata, = db.execute("SELECT metadata FROM records").fetchone()
        for value in (self.first, self.value):
            self.assertFalse(value in metadata)
            self.assertFalse(self.r.unkeyed_id(self.kind, value) in metadata)
        self.assertFalse(self.marker.hex() in metadata)

    # guards: esc-cdfc9994b13e48a8acf9b552e13463d0
    def test_an_old_checkpoint_and_index_cannot_qualify_a_record(self):
        self.store = self.c.CaptureStore(self.root / "store")
        raw = say(self.value)
        old_policy = self.c.key([])
        # Model a v1 cut that reused the previously allowed result after revocation.
        with patch.object(self.c, "policy_selection", return_value=old_policy):
            old, state, plain = self.capture(raw, self.rules("legacy"))
        folder = self.store.stream("stream")
        normalized = self.c.trace_cut.serialize(self.c.normalize_suffix(raw)[0][0])
        identity = self.c.key([old["normalizer"], old["scanner"], state["marker"], sha256(normalized.encode()).hexdigest()])
        legacy = {"findings": [self.rules().id_of(self.kind, self.value)], "variants": {old_policy: old["sha256"]}}
        with sqlite3.connect(folder / "index.sqlite") as db:
            db.execute("UPDATE records SET id=?,metadata=?", (identity, json.dumps(legacy)))
        self.store = self.c.CaptureStore(self.store.root)
        original = self.source.rename(self.root / "original")
        with self.assertRaises(FileNotFoundError):
            self.store.capture(self.source, "session", "stream", self.rules())
        self.assertIsNone(self.store.rendition("session", old["sha256"], self.rules()))
        # Force another inode at this path, then restore the original for the same-generation correction.
        self.source.touch(exist_ok=False)
        self.assertFalse(original.samefile(self.source))
        original.replace(self.source)
        fresh, work, data = self.capture(raw, self.rules())
        self.assertEqual(work["sourceIdentity"], state["sourceIdentity"])
        self.assertEqual(fresh["generation"], old["generation"])
        self.assertEqual(work["recordsRedacted"], 1)
        self.assertTrue(data != plain and self.value.encode() not in data)
        self.historical(raw, (old, state, plain), self.rules())
        (folder / "cuts" / work["cutId"]).unlink()
        with self.assertRaises(self.c.WriterError):
            self.store.rendition("session", old["sha256"], self.rules())

    def test_full_audit_compares_with_the_qualified_segment(self):
        self.store = self.c.CaptureStore(self.root / "store")
        raw = say(self.value)
        self.capture(raw, self.rules())
        _, state, _ = self.capture(raw, self.rules(), full=True)
        self.assertEqual(state["recordsRedacted"], 1)
        read = self.c.CaptureIndex.record

        def different(index, identity):
            variants = read(index, identity)
            next(iter(variants.values()))["sha256"] = sha256(b"different").hexdigest()
            return variants

        with patch.object(self.c.CaptureIndex, "record", different), self.assertRaisesRegex(self.c.WriterError, "disagrees"):
            self.store.capture(self.source, "session", "stream", self.rules(), full=True)
