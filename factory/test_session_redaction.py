"""Q102. Only synthetic records, an in-memory authority and a disposable home."""
from collections import Counter
from dataclasses import replace
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import secrets
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.places import scratch
from factory.landing import session_inventory, session_parity
from factory.services import session_events, session_journal, session_records
from factory.services.session_redaction import Policy, Refused, State, Stream, Withheld
import redaction_rules
import trace_cut


def ref(n):
    return f"{n:032x}"


def line(**values):
    return (json.dumps(values, ensure_ascii=False) + "\n").encode()


def say(content, **more):
    return line(type="user", message=dict(role="user", content=content), **more)


def policy():
    return Policy(ref(1), ref(2), (), "", secrets.token_bytes(32), frozenset(), frozenset())


def full(raw, effective):
    """No checkpoint, variant, scan cache, pool or shared redactor."""
    rules = redaction_rules.Rules(effective.literals, effective.user,
                                  (effective.marker.hex(), effective.approved, effective.reviewed))
    rows, ends = trace_cut.complete(raw)
    visible, n = trace_cut.normalize(rows)
    return ends[n - 1] if n else 0, b"".join(rules(trace_cut.serialize(row)) for row in visible if row is not None)


class Redaction(unittest.TestCase):
    def setUp(self):
        temp = scratch("session-redaction-")
        self.addCleanup(temp.cleanup)
        self.enterContext(patch.dict(os.environ, session_journal._environment(Path(temp.name)), clear=True))
        self.state = State(policy(), frozenset(), frozenset())
        self.allowed = set()
        self.stream = self.make_stream(5)
        self.value = "/".join(["", "Users", "example"])
        self.decision = "other-home-dir", self.value

    def make_stream(self, number):
        return Stream(ref(3), ref(4), ref(number), current=lambda: self.state,
                      permitted=lambda seal, scope, purpose: (seal.cut, scope, purpose) in self.allowed)

    @property
    def p(self):
        return self.state.policy

    def change(self, **changes):
        self.state = replace(self.state, policy=replace(self.p, **changes))

    def read(self, stream, seal, **options):
        self.allowed.add((seal.cut, self.p.scope, "check"))
        return stream.read(self.p, seal, purpose="check", **options)

    def compare(self, stream, seal, raw):
        end, data = full(raw, self.p)
        self.assertEqual(seal.boundary if seal else 0, end)
        if seal:
            self.assertTrue(self.read(stream, seal) == data)
            self.assertEqual((seal.digest, seal.length), (sha256(data).hexdigest(), len(data)))

    def test_provider_prefixes_and_child_streams(self):
        def event(kind, **payload):
            return line(type=kind, payload=payload)

        prompt = say("é 🌊" + "\n" + self.value + '"\\')
        split = prompt.index("🌊".encode()) + 1
        answer = event("response_item", type="message", role="assistant", content="first")
        clients = [
            [prompt[:split], prompt[split:-2], prompt[-2:], say("hidden", visibility="private"), say("later")],
            [event("session_meta"), event("token_usage_record"), event("turn_context", model="fixture"),
             answer, event("token_usage_record", response_id="answer", usage={"output_tokens": 2}),
             answer, event("event_msg", type="turn_aborted"),
             event("token_usage_record", response_id="answer", usage={"output_tokens": 7})],
            [line(step_index=0, type="USER_INPUT", source="USER_EXPLICIT", content="question"),
             line(type="PLANNER_RESPONSE", tool_calls=[{"name": "one"}, {"name": "two"}]),
             line(type="GENERIC", content="first"), line(type="GENERIC", content="second")],
        ]
        for i, chunks in enumerate(clients):
            stream = self.make_stream(10 + i)
            raw, history = b"", {}
            for chunk in chunks:
                raw += chunk
                if len(raw) == len(chunk):
                    seal = stream.capture(self.p, ref(6), raw)
                else:
                    position = stream.position
                    seal = stream.append(self.p, position, chunk)
                    if chunk == chunks[-1] and i == 1:
                        self.assertEqual(stream.work.replayed, 1)
                    with self.assertRaises(Refused):
                        stream.append(self.p, position, chunk)
                self.compare(stream, seal, raw)
                self.assertEqual(stream.pending, len(raw) - (seal.boundary if seal else 0))
                self.assertEqual(stream.capture(self.p, ref(6), raw), seal)
                if seal:
                    history[seal] = raw[:seal.boundary]
            for seal, original in history.items():
                self.compare(stream, seal, original)
                self.assertTrue(self.read(stream, seal, full=True) == full(original, self.p)[1])

    def test_edit_pending_or_private_bytes_and_preserve_boundaries(self):
        s = self.stream
        first = say("left")
        raw = first + say("hidden", visibility="private")
        one = s.capture(self.p, ref(6), raw + b'{"a')
        two = s.capture(self.p, ref(6), raw + b'{"b')
        three = s.capture(self.p, ref(6), raw.replace(b"hidden", b"unseen"))
        four = s.capture(self.p, ref(6), raw.replace(b"left", b"next"))
        self.assertEqual([seal.generation for seal in (one, two, three, four)], [1, 2, 3, 4])
        self.assertEqual(len({one.digest, two.digest, three.digest}), 1)
        self.assertNotEqual(three.digest, four.digest)
        self.compare(s, one, raw)
        self.compare(s, four, raw.replace(b"left", b"next"))
        position = s.position
        with self.assertRaises(Refused):
            s.append(self.p, position, b'{\n')
        self.assertEqual(position, s.position)
        self.assertEqual(s.pending, 0)
        self.assertEqual(s.append(self.p, position, b""), four)
        replacement = s.capture(self.p, ref(7), raw.replace(b"left", b"next") + say("more"))
        self.assertEqual(replacement.generation, four.generation + 1)

    def test_linear_suffix_hash_and_independent_old_boundaries(self):
        s = self.stream
        series, raw = [], b""
        for i in range(16):
            delta = say(self.value if i == 2 else str(i))
            raw += delta
            seal = s.append(self.p, s.position, delta) if i else s.capture(self.p, ref(6), delta)
            self.assertEqual((s.work.compared, s.work.normalized, s.work.redacted, s.work.scanned), (0, 1, 1, 1))
            series.append((seal, raw))
            self.compare(s, seal, raw)
        self.change(approved=frozenset({self.decision}))
        changed = s.correct(self.p)
        self.assertEqual((s.work.redacted, s.work.scanned), (1, 1))
        self.assertEqual(s.work.hashed, changed[-1].length - changed[1].length)
        self.assertEqual(s.work.verified, series[-1][0].length)
        for (old, original), new in zip(series, changed, strict=True):
            self.assertEqual(new.revises, old.cut)
            self.assertNotEqual(new.cut, old.cut)
            self.compare(s, new, original)
        self.assertEqual(s.correct(self.p), changed)
        self.assertEqual(s.work.redacted, 0)
        self.change(marker=secrets.token_bytes(32))
        changed = s.correct(self.p)
        self.assertEqual(s.work.scanned, len(series))
        for (_, original), new in zip(series, changed, strict=True):
            self.compare(s, new, original)

    def test_effective_approvals_and_both_review_id_forms(self):
        # The second directory only appears to the matcher after the first has been marked.
        raw = say("/".join(["", "Users", "first"]) + self.value)
        for i, decision in enumerate((
                dict(approved=frozenset({self.decision})),
                *(dict(reviewed=frozenset({redaction_rules.finding_id(*self.decision, key)}))
                  for key in (None, self.p.marker)))):
            s = self.make_stream(100 + i)
            self.change(**decision)
            approved = s.capture(self.p, ref(7), raw)
            self.assertTrue(self.value.encode() in self.read(s, approved))
            self.change(approved=frozenset(), reviewed=frozenset())
            revoked, = s.correct(self.p)
            self.assertEqual(s.work.redacted, 1)
            self.assertTrue(self.value.encode() not in self.read(s, revoked))
            self.compare(s, revoked, raw)
            with self.assertRaises(Refused):
                self.read(s, approved)
            self.change(**decision, edition=ref(200 + i))
            again, = s.correct(self.p)
            self.assertEqual(s.work.redacted, 0)
            self.assertNotEqual(again.cut, approved.cut)
            self.compare(s, again, raw)
            self.change(approved=frozenset(), reviewed=frozenset())

    def test_literal_rotation_while_worker_is_busy(self):
        s = self.stream
        word = "".join(["made", "up", "fragment"])
        raw = say(word + "\n") + say("another")
        old = self.p
        before = s.capture(old, ref(7), raw)
        self.compare(s, before, raw)
        real = session_records.Records.render

        def rotate(records, text):
            result = real(records, text)
            self.change(literals=((word, "[hidden]", 0, "hostname"),))
            return result

        with patch.object(session_records.Records, "render", rotate), self.assertRaises(Refused):
            s.append(old, s.position, say("late"))
        with self.assertRaises(Refused):
            s.read(old, before, purpose="check")
        with self.assertRaises(Refused):
            s.correct(old)
        corrected, = s.correct(self.p)
        self.assertEqual((s.work.redacted, s.work.scanned), (2, 2))
        self.assertTrue(word.encode() not in self.read(s, corrected))
        cold = self.make_stream(8)
        new = cold.capture(self.p, ref(8), raw)
        self.assertEqual(corrected.digest, new.digest)
        self.compare(s, corrected, raw)

    def test_withdrawal_during_correction_and_while_waiting_for_access(self):
        s = self.stream
        seal = s.capture(self.p, ref(8), say(self.value))
        self.change(approved=frozenset({self.decision}))
        ready = self.state
        withdrawn = replace(ready, withdrawn=frozenset({seal.cut}))
        with patch.object(s, "_current", side_effect=[ready, withdrawn]), self.assertRaises(Refused):
            s.correct(self.p)
        self.assertEqual(len(s._entries), 1)
        successor, = s.correct(self.p)
        with patch.object(s, "_current", side_effect=[ready, withdrawn]), self.assertRaises(Refused):
            self.read(s, successor)
        self.state = withdrawn
        with self.assertRaises(Refused):
            self.read(s, successor)

    def test_permissions_scope_and_published_history(self):
        s = self.stream
        raw = say(self.value)
        seal = s.capture(self.p, ref(9), raw)
        self.read(s, seal)
        with self.assertRaises(Refused):
            s.read(self.p, seal, purpose="delivery")
        self.change(scope=ref(11))
        with self.assertRaises(Refused):
            self.read(s, seal)
        qualified, = s.correct(self.p)
        self.assertEqual(s.work.scanned, 1)
        self.assertEqual(qualified.digest, seal.digest)
        with self.assertRaises(Refused):
            s.read(self.p, qualified, purpose="check")
        self.state = replace(self.state, published=frozenset({seal.digest}))
        self.change(approved=frozenset({self.decision}))
        self.assertIsInstance(s.correct(self.p)[0], Withheld)
        with self.assertRaises(Refused):
            s.capture(self.p, ref(9), raw)
        for i in range(2):
            delta = say(str(i))
            raw += delta
            self.compare(s, s.append(self.p, s.position, delta), raw)
        self.assertIsInstance(s.correct(self.p)[0], Withheld)

    def test_rekey_preserves_published_occurrence_but_allows_a_later_cut(self):
        s = self.stream
        raw = say(self.value)
        first = s.capture(self.p, ref(6), raw)
        self.state = replace(self.state, published=frozenset({first.cut}))
        self.change(marker=secrets.token_bytes(32))
        for i in range(2):
            raw += say(str(i))
            self.compare(s, s.capture(self.p, ref(6), raw), raw)
        held, *new = s.correct(self.p)
        self.assertIsInstance(held, Withheld)
        self.assertEqual(held.revises, first.cut)
        self.assertEqual(len(new), 2)

    def test_new_mask_on_public_bytes_and_independent_refusal(self):
        s = self.stream
        self.change(approved=frozenset({self.decision}))
        name = "".join(["fictional", "example"])
        raw = say(self.value + " " + name)
        first = s.capture(self.p, ref(6), raw)
        second = s.append(self.p, s.position, say("later"))
        self.state = replace(self.state, published=frozenset({first.cut}), withdrawn=frozenset({second.cut}))
        self.change(approved=frozenset())
        stricter, held = s.correct(self.p)
        self.assertEqual((stricter.revises, held.revises), (first.cut, second.cut))
        self.assertIsInstance(held, Withheld)
        self.assertNotEqual(first.digest, stricter.digest)
        self.assertTrue(self.value.encode() not in self.read(s, stricter))
        self.compare(s, stricter, raw)
        # A second change needs both a new rendering and a new check against the published input.
        self.change(user=name)
        tighter, held = s.correct(self.p)
        self.assertIsInstance(held, Withheld)
        self.assertNotEqual(tighter.digest, stricter.digest)
        self.assertTrue(name.encode() not in self.read(s, tighter))
        self.compare(s, tighter, raw)
        with self.assertRaises(Refused):
            self.read(s, second)

    def test_loaded_cursor_and_cold_restart(self):
        before = session_records.loaded_normalizer()
        with patch.object(trace_cut.Cursor, "responses", lambda *_: None):
            self.assertNotEqual(session_records.loaded_normalizer(), before)
        s = self.stream
        raw = say("first")
        first = s.capture(self.p, ref(7), raw)
        new = self.make_stream(5)
        with self.assertRaises(Refused):
            self.read(new, first)
        with self.assertRaises(Refused):
            new.append(self.p, s.position, raw)
        # A fresh instance cannot continue an existing journal on its own.
        second = new.capture(self.p, ref(7), raw)
        stamp = dict(occurred="2026-12-27T00:00:00.000Z", actor={"kind": "unknown"})
        with self.assertRaises(session_events.Conflict):
            session_events.replay(first.repo, [*first.events(**stamp), *second.events(**stamp)])
        self.state = replace(self.state, withdrawn=frozenset({first.cut}))
        with self.assertRaises(Refused):
            new.capture(self.p, ref(7), raw)

    def test_duplicate_records_preserve_occurrences_and_reject_transplanted_variants(self):
        s = self.stream
        raw = say("one")
        first = s.capture(self.p, ref(6), raw)
        again = s.append(self.p, s.position, raw)
        self.assertEqual((s.work.redacted, s.work.scanned), (0, 0))
        self.assertEqual(again.length, first.length * 2)
        self.compare(s, again, raw * 2)
        table = s._variants[self.p.domain()]
        other = say("two")
        text = trace_cut.serialize(json.loads(other))
        table[text] = next(iter(table.values()))
        third = s.append(self.p, s.position, other)
        self.assertEqual(s.work.redacted, 1)
        self.compare(s, third, raw * 2 + other)

    def test_full_audit_bypasses_variants_and_missing_scans_never_clear(self):
        s = self.stream
        raw = say("test")
        seal = s.capture(self.p, ref(7), raw)
        s._variants.clear()
        with patch.object(session_records._Rules, "hits_of_line", return_value=([("hostname", "sample")], [])):
            with self.assertRaises(Refused):
                s.append(self.p, s.position, raw)
        with patch.dict(os.environ, {"LLM_TRACES_FULL": "1"}):
            self.read(s, seal)
            self.assertEqual((s.work.scanned, s.work.normalized), (1, 1))
        with patch.object(redaction_rules, "query_hashes_in_log", return_value=True), self.assertRaises(Refused):
            s.append(self.p, s.position, say("different"))
        with patch.object(session_records, "_SOURCES", (b"changed",)), self.assertRaises(Refused):
            self.read(s, seal)
        with patch.object(session_records.detections, "rules_changed", return_value=True), self.assertRaises(Refused):
            self.read(s, seal)
        original = self.p
        for field in ("normalizer", "scanner"):
            self.state = replace(self.state, policy=replace(original, **{field: b"stale"}))
            with self.assertRaises(Refused):
                s.capture(self.p, ref(7), raw)

    def test_damaged_earlier_cut_cannot_supply_a_successor(self):
        s = self.stream
        first = s.capture(self.p, ref(7), say("first"))
        last = s.append(self.p, s.position, say("last"))
        entry = s._entries[first.cut]
        s._entries[first.cut] = replace(entry, tip=replace(entry.tip, data=b"damage"))
        with self.assertRaises(Refused):
            self.read(s, first)
        self.change(edition=ref(77))
        with self.assertRaises(Refused):
            s.correct(self.p)
        self.assertEqual(set(s._entries), {first.cut, last.cut})

    def test_session_contract_and_parity(self):
        s = self.stream
        raw = say(self.value)
        old = s.capture(self.p, ref(7), raw)
        old_data = full(raw, self.p)[1]
        self.change(approved=frozenset({self.decision}))
        new, = s.correct(self.p)
        data = full(raw, self.p)[1]
        self.assertTrue(data != old_data)
        stamp = dict(occurred="2026-12-27T00:00:00.000Z", actor={"kind": "unknown"})
        events = [*old.events(**stamp), *new.events(**stamp)]
        self.assertTrue(self.value not in json.dumps(events))
        view = session_events.replay(old.repo, events)
        self.assertEqual(view.heads[old.stream], old.cut)
        self.assertEqual(view.cut(new.cut)["revises"], old.cut)
        self.assertEqual(view.status(new.cut, "public", "read"), "unauthorized")

        # Q99 derives expectations only from independent bytes. No permissions or origin listings.
        blobs = {"first": old_data, "next": data}
        sources, candidate = [], []
        for name, kind, seal in (("first", "main", old), ("next", "successor", new)):
            fields = dict(occurrence=name, client="claude-code", session=ref(4), stream=ref(5), generation=1,
                          cutId=None, kind=kind, access="ordinary")
            expected = dict(fields, file=name, sha256=sha256(blobs[name]).hexdigest(), bytes=len(blobs[name]))
            sources.append(expected)
            candidate.append(dict(fields, state="verified", sha256=seal.digest, bytes=seal.length))
        sources[0]["resealed"] = sources[1]["sha256"]
        gaps, diff = Counter(), Counter()
        records, links, decisions, _, _ = session_inventory.inventory(
            {"traces": sources}, lambda _, name: BytesIO(blobs[name]), gaps, diff)
        candidate.extend([dict(session=old.session, sha256=old.digest, disposition="resealed", successor=new.digest),
                          dict(session=new.session, sha256=new.digest, disposition="pending", successor=None)])
        doc = dict(through=1, last=1, batches=[dict(number=1, rows=candidate)])
        session_parity.compare_candidate(doc, 1, records, links, decisions, diff)
        self.assertFalse(gaps or diff)
        candidate[0]["sha256"] = new.digest
        session_parity.compare_candidate(doc, 1, records, links, decisions, diff)
        self.assertEqual(diff["changed-occurrence"], 1)
