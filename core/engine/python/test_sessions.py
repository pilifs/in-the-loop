"""Synthetic root histories. Exercise the same Core API available outside the repository."""
from dataclasses import asdict, replace
from hashlib import sha256
import json
import unittest
from unittest.mock import patch

import itl_jsonl
from itl_sessions import ReadGap, claude, codex, compare, read_jsonl

PRIVATE = "invented private value"
SESSION = "trial-session"
SCOPE = dict(stream="project/checkout-a/stream", generation=1, policy="allowed/v1")
HINT = dict(type="call-started", toolUseId=PRIVATE)
OPEN = dict(type="assistant", sessionId=SESSION, message=dict(content=[
    dict(type="text", text="hélp"), dict(type="tool_use", name="Read", id=PRIVATE)]))
END = dict(type="user", sessionId=SESSION, message=dict(content=[
    dict(type="tool_result", tool_use_id=PRIVATE, is_error=False)]))
META = dict(type="session_meta", payload=dict(id=SESSION))
EFFECT = dict(type="event_msg", payload=dict(type="item_completed", item=dict(
    type="CommandExecution", id="trial-call", exit_code=7)))


def lines(*records):
    return b"".join(json.dumps(row, ensure_ascii=False).encode() + b"\n" for row in records)


def read(data, previous=None, *, client="claude", session=SESSION, **overrides):
    return read_jsonl(client, session, data, previous=previous, **{**SCOPE, **overrides})


class CatchUp(unittest.TestCase):
    def test_every_byte_split_agrees_with_a_clean_read_including_utf8_and_crlf(self):
        for decoder, rows in ((claude, [HINT, OPEN, END]), (codex, [META, EFFECT])):
            client = decoder.__name__
            data = lines(*rows).replace(b"\n", b"\r\n")
            clean = read(data, client=client)
            self.assertEqual(clean.snapshot, decoder(SESSION, rows))
            self.assertEqual(clean.sha256, sha256(data).hexdigest())
            for cut in range(len(data) + 1):
                prefix = read(data[:cut], client=client)
                complete = data.rfind(b"\n", 0, cut) + 1
                self.assertEqual((prefix.offset, prefix.pending_bytes), (complete, cut - complete))
                self.assertEqual(read(data, prefix, client=client), clean)
            self.assertEqual(read(data, clean, client=client), clean)

    # guards: esc-3dbe990052bf44c4b671a5028b9dc8a6
    def test_revisit_the_tail_and_decode_only_new_records(self):
        first = read(lines(HINT) + b'{"discarded"')
        self.assertEqual(first.snapshot.gaps, ((1, "unmodeled-call"),))
        with patch.object(itl_jsonl.json, "loads", wraps=json.loads) as parse:
            mid = read(lines(HINT, OPEN, END)[:-1], first)
            same = read(lines(HINT, OPEN), mid)
            self.assertEqual(parse.call_count, 1)
            self.assertIs(same.snapshot, mid.snapshot)
            self.assertEqual(same.pending_bytes, 0)
            self.assertEqual(mid.snapshot.gaps, ())
            last = read(lines(HINT, OPEN, END), mid)
            self.assertEqual(parse.call_count, 2)
        self.assertEqual([o.row for o in last.snapshot.observations], [2, 3])
        self.assertEqual(compare(last.snapshot)["counts"], {"native-only": 1})
        self.assertEqual(last, read(lines(HINT, OPEN, END)))
        self.assertEqual(first.snapshot.gaps, ((1, "unmodeled-call"),))
        # Multi-gap rows keep physical block order whether or not a prior start hint cleared earlier.
        mixed = dict(type="assistant", sessionId=SESSION, message=dict(content=[
            dict(type="weird"), dict(type="tool_use", id="bad", name="")]))
        data = lines(HINT, OPEN, mixed)
        clean = read(data)
        self.assertEqual(clean.snapshot.gaps, ((3, "unknown-record"), (3, "invalid-record")))
        for cut in (len(lines(HINT)), len(lines(HINT, OPEN)), len(data) - 1):
            self.assertEqual(read(data, read(data[:cut])), clean)

    def test_late_fork_evidence_withholds_prior_and_subsequent_effects(self):
        parent = read(lines(META, EFFECT), client="codex")
        fork = lines(META, EFFECT, dict(forked_from_id=PRIVATE))
        child = read(fork, parent, client="codex")
        self.assertEqual(child.snapshot.gaps, ((3, "uncertain-history"),))
        self.assertEqual(child.snapshot.observations, ())
        later = read(fork + lines(EFFECT), child, client="codex")
        self.assertEqual(later.snapshot.observations, ())
        self.assertEqual(later, read(fork + lines(EFFECT), client="codex"))
        self.assertEqual(parent.snapshot.observations[0].exit, 7)

    # guards: esc-7d8a216981d94134bd9c3fd40c6609bf
    def test_the_old_boundary_survives_rewrites_truncation_and_source_changes(self):
        data = lines(OPEN, END)
        saved = read(data)
        for raw, options, reason in (
            (data[:-1], {}, "truncated-prefix"),
            (data.replace(b"Read", b"Edit"), {}, "changed-prefix"),
            (data, dict(session="other"), "different-source"),
            (data, dict(stream="project/checkout-b/stream"), "different-source"),
            (data, dict(client="codex"), "different-source"),
            (data, dict(generation=2), "different-generation"),
            (data, dict(policy="changed"), "different-policy"),
        ):
            with self.assertRaisesRegex(ReadGap, "^" + reason + "$"):
                read(raw, saved, **options)
        for client, raw in (("claude", data), ("codex", lines(META, EFFECT))):
            earlier = replace(read(raw, client=client), decoder=f"{client}-tools/v1")
            with self.assertRaisesRegex(ReadGap, "^different-decoder$"):
                read(raw, earlier, client=client)
        with self.assertRaisesRegex(ReadGap, "^different-generation$"):
            read(data, replace(saved, generation=True))
        with self.assertRaisesRegex(ReadGap, "^invalid-position$"):
            read(data, replace(saved, offset=-1))
        self.assertEqual(read(data, saved), read(data))

    # guards: esc-a5ffa76db369454298dae18886518fcf
    def test_malformed_lines_keep_their_positions_without_disclosing_content(self):
        bad = b'\n\xff\n[\n{"type":"system","type":"system"}\n{"type":"system","a":NaN}\n{"type":"system","a":1e500}\n'
        raw = lines(HINT) + bad + lines(OPEN) + PRIVATE.encode()
        scope = dict(stream=PRIVATE, policy=PRIVATE)
        first = read(lines(HINT), **scope)
        last = read(raw, first, **scope)
        self.assertEqual(last.snapshot.gaps, tuple((i, "invalid-record") for i in range(2, 8)))
        self.assertEqual(last.snapshot.observations[0].row, 8)
        self.assertEqual(last.pending_bytes, len(PRIVATE))
        for result in (first, last):
            stored = json.dumps(asdict(result), ensure_ascii=False)
            for hidden in (PRIVATE, SESSION, "hélp"):
                self.assertNotIn(hidden, stored)
        meta = lines(META)
        finite = b'{"type":"turn_context","payload":{"a":1e50}}\n'
        overflow = finite.replace(b"1e50", b"-1e500")
        rollout = read(meta + finite + overflow, read(meta, client="codex"), client="codex")
        self.assertEqual(rollout.snapshot.gaps, ((3, "invalid-record"),))

    # guards: esc-fab70da9efe3421a847a9f543defabe7
    def test_bounds_stop_even_on_a_tail_and_never_advance_an_earlier_read(self):
        small = lines({})
        saved = read(small)
        with patch.object(itl_jsonl, "_MAX_BYTES", len(small)):
            with self.assertRaisesRegex(ReadGap, "source-too-large"):
                read(small + b"x", saved)
        with patch.object(itl_jsonl, "_MAX_ROWS", 1):
            self.assertEqual(read(small + b"partial", saved).snapshot, saved.snapshot)
            with self.assertRaisesRegex(ReadGap, "too-many-rows"):
                read(small + small, saved)
        with patch.object(itl_jsonl, "_MAX_ROWS", 0):
            with self.assertRaisesRegex(ReadGap, "too-many-rows"):
                read(small, saved)
        with patch.object(itl_jsonl, "_MAX_RECORD", 2):
            for suffix in (b"123", b"123\n"):
                with self.assertRaisesRegex(ReadGap, "record-too-large"):
                    read(small + suffix, saved)
        self.assertEqual(saved, read(small))
        for field, value in (("generation", True), ("generation", -1), ("stream", ""), ("policy", None),
                             ("client", PRIVATE), ("session", "\0")):
            with self.assertRaises(ValueError) as caught:
                read(small, **{field: value})
            self.assertNotIn(PRIVATE, str(caught.exception))
        with self.assertRaises(ValueError):
            read(bytearray(small))
