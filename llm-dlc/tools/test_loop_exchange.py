"""A growing local review never releases a conclusion before its final boundary."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from loop_review import demo, digest, encode, exchange, native, proposal, witness


PIN = "6f2b3cb76b7a964fc752daa19e6e1d73d5779b24004e4786028eee927d7be710"


class SignedProgress(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = demo._read("correction")
        cls.frames = cls.raw.splitlines(keepends=True)

    def test_each_input_advances_one_step_before_the_reader_asks_for_more(self):
        updates = []

        class Feed(BytesIO):
            def readline(source, limit):
                self.assertEqual(len(updates), self.raw[:source.tell()].count(b"\n"))
                return super().readline(limit)

        with patch("loop_review.implementation.answer", side_effect=AssertionError("ran local rule")):
            result = proposal.follow(Feed(self.raw), updates.append, selected=3, fingerprint=PIN, expected=demo.REVIEW)
            full = proposal.verify(self.raw, selected=3, fingerprint=PIN, expected=demo.REVIEW)
        self.assertEqual(encode(result.summary), encode(full.summary))
        self.assertEqual(encode(result.report), encode(full.report))
        self.assertEqual(len(updates), 23)
        for i, item in enumerate(updates[:-1], 1):
            self.assertFalse(item["final"])
            self.assertNotIn("ok", item)
            prefix = b"".join(self.frames[:i])
            self.assertEqual((item["records"], item["bytes"], item["transcriptSha256"]),
                             (i, len(prefix), digest(prefix)))
        self.assertNotIn(b'"diff"', encode(updates))
        self.assertNotIn(b'"answers"', encode(updates))
        self.assertNotIn(b'"sources"', encode(updates))
        self.assertEqual(updates[1]["next"], dict(kind="answer", attempt=1, round="budget"))
        self.assertEqual(updates[-3]["next"], dict(kind="report", attempt=3))
        self.assertEqual(updates[-2]["next"], dict(kind="eof"))
        self.assertIsNone(updates[-1]["next"])
        self.assertTrue(updates[-1]["ok"])
        self.assertEqual([item["fixed"] for item in updates[-1]["attempts"]], [0, 2, 3])
        portable = []
        with patch.object(native, "library", return_value=None):
            proposal.follow(BytesIO(self.raw), portable.append, selected=3, fingerprint=PIN, expected=demo.REVIEW)
        self.assertEqual(encode(portable), encode(updates))

    def test_an_interrupted_request_has_the_same_identity_at_every_resume(self):
        import json

        updates = []
        proposal.follow(BytesIO(self.raw), updates.append, selected=3, fingerprint=PIN)
        outstanding = set()
        for i, frame in enumerate(self.frames):
            event = json.loads(frame)["body"]["event"]
            if "kind" not in event:
                self.assertNotIn("pendingRequest", updates[i])
                continue
            expected = dict(recordSha256=digest(frame[:-1]), sequence=i, ordinal=0,
                            questionsSha256=event["questionsSha256"])
            self.assertEqual(updates[i]["pendingRequest"], expected)
            outstanding.add(expected["recordSha256"])
            cut = b"".join(self.frames[:i+1])
            partial = []
            proposal.follow(BytesIO(cut), partial.append, selected=3, fingerprint=PIN)
            self.assertEqual(partial[-1]["pendingRequest"], expected)
            self.assertFalse(partial[-1]["complete"] or partial[-1]["ok"])
            restored = []
            proposal.follow(BytesIO(self.raw[len(cut):]), restored.append, selected=3, fingerprint=PIN,
                            prefix=(BytesIO(cut), digest(cut)))
            self.assertEqual(restored, updates[i:])
        self.assertEqual(len(outstanding), 9)

    def test_live_and_replayed_exchanges_follow_the_same_durable_records(self):
        sha = digest(b"same question")
        failure = dict(status="timeout", elapsedNs=4, exit=None, answers=None)
        requests = []
        with TemporaryDirectory() as folder:
            path = Path(folder) / "live"
            with exchange.journal(path, witness.FRAME) as (pin, publish):
                publish(dict(registered=2))
                protocol = witness.Exchange(2, 1, report=False, stream=publish)
                for n in (1, 2):
                    publish(dict(start=n))
                    protocol.start(n, 1, sha)
                    requests.append(protocol.pending)
                    publish(failure)
                    protocol.finish(failure, {}, {})
                    self.assertIsNone(protocol.pending)
                self.assertTrue(protocol.complete)
            raw = path.read_bytes()
        self.assertNotEqual(requests[0][0], requests[1][0])
        for n, (record, offset, ordinal, subject) in enumerate(requests):
            self.assertEqual((offset, ordinal, subject), (2*n + 1, 0, sha))
            self.assertEqual(record, digest(raw.splitlines()[offset]))
        for omit in (False, True):
            _, _, frames = witness.open_frames(raw, pin)
            next(frames)
            protocol = witness.Exchange(2, 1, report=False, stream=frames)
            next(frames)
            if omit:
                next(frames)
                with self.assertRaises(ValueError):
                    protocol.start(1, 1, sha)
                self.assertIsNone(protocol.pending)
            else:
                protocol.start(1, 1, sha)
                self.assertEqual(protocol.pending, requests[0])
                with self.assertRaises(ValueError):
                    protocol.finish(failure, {}, {})
                self.assertEqual(protocol.pending, requests[0])

                # An early read must not consume the cursor or its
                # outstanding request. The actual next record still works.
                next(frames)
                protocol.finish(failure, {}, {})
                self.assertIsNone(protocol.pending)
                next(frames)
                protocol.start(2, 1, sha)
                self.assertEqual(protocol.pending, requests[1])

    def test_refused_live_events_never_enter_the_signed_history(self):
        sha = digest(b"questions")
        program = digest(b"reader")
        failure = dict(status="timeout", elapsedNs=4, exit=None, answers=None)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "signed"
            with exchange.journal(path, witness.FRAME) as (pin, publish):
                publish(dict(registered=1))
                protocol = witness.Exchange(1, 1, report=False, publish=publish)
                prior = path.read_bytes()
                for n in (True, 1.0, 2):
                    with self.assertRaises(ValueError):
                        protocol.start(n, 1, sha, program=program)
                    self.assertIsNone(protocol.pending)
                    self.assertEqual(path.read_bytes(), prior)
                protocol.start(1, 1, sha, program=program)
                request = protocol.pending
                issued = path.read_bytes()
                with self.assertRaises(ValueError):
                    protocol.start(1, 1, sha, program=program)
                with self.assertRaises(ValueError):
                    protocol.finish(dict(failure, elapsedNs=True), {}, {})
                self.assertEqual(path.read_bytes(), issued)
                self.assertEqual(protocol.pending, request)
                protocol.finish(failure, {}, {})
                self.assertTrue(protocol.complete)
            _, _, frames = witness.open_frames(path.read_bytes(), pin)
            self.assertEqual([event for _, event in frames], [
                dict(registered=1), dict(start=1, programSha256=program), failure])

    def test_an_uncertain_sync_releases_neither_a_request_nor_a_settlement(self):
        sha = digest(b"questions")
        program = digest(b"reader")
        failure = dict(status="timeout", elapsedNs=4, exit=None, answers=None)
        for completing in (False, True):
            with self.subTest(completing=completing), TemporaryDirectory() as folder:
                path = Path(folder) / "signed"
                with exchange.journal(path, witness.FRAME) as (pin, publish):
                    publish(dict(registered=1))
                    protocol = witness.Exchange(1, 1, report=False, publish=publish)
                    if completing:
                        protocol.start(1, 1, sha, program=program)
                    before = publish.link, protocol.state, protocol.pending

                    def fail(_):
                        self.assertEqual((publish.link, protocol.state, protocol.pending), before)
                        raise OSError("sync interrupted")

                    with patch.object(exchange.os, "fsync", fail), self.assertRaises(OSError):
                        if completing:
                            protocol.finish(failure, {}, {})
                        else:
                            protocol.start(1, 1, sha, program=program)
                    self.assertEqual((publish.link, protocol.state, protocol.pending), before)
                    with self.assertRaisesRegex(ValueError, "uncertain"):
                        publish(failure)
                # The bytes can be visible even when no reply was released.
                _, _, frames = witness.open_frames(path.read_bytes(), pin)
                next(frames)
                restored = witness.Exchange(1, 1, report=False, stream=frames)
                next(frames)
                restored.start(1, 1, sha)
                if completing:
                    self.assertEqual(restored.pending, before[2])
                    restored.finish(next(frames)[1], {}, {})
                self.assertEqual(restored.complete, completing)

    def test_resume_rechecks_the_old_digest_and_the_link_across_the_cut(self):
        left, right = b"".join(self.frames[:10]), b"".join(self.frames[10:])
        original = []
        proposal.follow(BytesIO(self.raw), original.append, selected=3, fingerprint=PIN)
        received = []
        proposal.follow(BytesIO(right), received.append, selected=3, fingerprint=PIN, prefix=(BytesIO(left), digest(left)))
        self.assertEqual(received, original[9:])
        for prefix, suffix in [(left[:-1], right), (left, self.frames[9] + right), (left, b"".join(self.frames[11:])),
                               (left, right[:-1]), (left, right + self.frames[0])]:
            received.clear()
            with self.assertRaises(ValueError):
                proposal.follow(BytesIO(suffix), received.append, fingerprint=PIN, prefix=(BytesIO(prefix), digest(left)))
            self.assertFalse(any(row["final"] for row in received))
        received.clear()
        with self.assertRaisesRegex(ValueError, "prefix"):
            proposal.follow(BytesIO(right), received.append, fingerprint=PIN, prefix=(BytesIO(left), demo.REVIEW))
        self.assertEqual(received, [])

    def test_selected_match_is_provisional_when_a_later_attempt_lacks_a_report(self):
        # Build a new two-attempt registration from a successful existing source review.
        import json
        parent = json.loads(self.frames[0])["body"]["event"]["parent"]
        frames = [json.loads(line)["body"]["event"] for line in parent["review"].splitlines()]
        self.assertEqual(len(frames), 8)
        plan = dict(frames[0], candidates=frames[0]["candidates"] * 2)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "reviews"
            with exchange.journal(path, proposal.FRAME) as (key, publish):
                publish(plan)
                for item in frames[1:]:
                    publish(item)
                for item in frames[1:-1]:
                    publish(dict(item, attempt=2) if "attempt" in item else item)
            raw = path.read_bytes()
        updates = []
        proposal.follow(BytesIO(raw), updates.append, fingerprint=key, selected=1)
        result = updates[-1]
        self.assertTrue(result["final"] and result["matched"])
        self.assertFalse(result["ok"] or result["complete"])
        self.assertEqual(result["next"], dict(kind="report", attempt=2))
        self.assertEqual(result["attempts"][1]["status"], "awaiting report")

    def test_missing_or_conflicting_pins_never_issue_a_final_result(self):
        for key, expected in [(None, demo.REVIEW), (digest(b"wrong"), demo.REVIEW), (PIN, digest(b"wrong"))]:
            received = []
            with self.assertRaises(ValueError):
                proposal.follow(BytesIO(self.raw), received.append, fingerprint=key, expected=expected)
            self.assertFalse(any(row["final"] for row in received))

    def test_a_refused_transition_does_not_consume_the_pending_answer(self):
        key = digest(b"one")
        protocol = witness.Exchange(2, 1, report=False)
        protocol.start(1, 1, key)
        for attempt in (1, 2):
            with self.assertRaises(ValueError):
                protocol.start(attempt, 1, key)
        protocol.finish(dict(status="failed", exit=1, answers=None, elapsedNs=1), {}, {})
        protocol.start(2, 1, key)
        protocol.finish(dict(status="timeout", exit=None, answers=None, elapsedNs=1), {}, {})
        self.assertTrue(protocol.complete)
        with self.assertRaises(ValueError):
            protocol.report(2)

    def test_a_valid_signature_cannot_legitimize_ambiguous_or_unlinked_bytes(self):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        key = Ed25519PrivateKey.generate()
        public = key.public_key().public_bytes_raw()

        def signed(body):
            return b'{"body":' + body + b',"signature":"' + key.sign(body).hex().encode() + b'"}'

        body = dict(event=None, schema="example", witness=public.hex(), sequence=0, previous=None, unixNs=2**80)
        first = signed(encode(body))
        event = {"n": 2208810334574436.2, "values": [-0.0, 1e-5, "\ud800", "☃"]}
        last = dict(body, sequence=1, previous=digest(first), event=event)
        raw = encode(last)
        for backend in (native.library(), None):
            with patch.object(native, "library", return_value=backend):
                for bad in [dict(last, previous=None), dict(last, sequence=True), dict(last, unixNs=1.0),
                            dict(last, extra=None), dict(last, sequence=1.0),
                            raw.replace(b'4436.2', b'4436.3'), raw.replace(b'1e-05', b'0.00001'),
                            raw.replace(b'"n":', b'"n":0,"n":'), raw.replace(b'"n"', br'"\u006e"'),
                            raw.replace(b'"values"', b' "values"')]:
                    line = signed(bad if isinstance(bad, bytes) else encode(bad))
                    _, _, frames = witness.open_lines([first, line], digest(public))
                    self.assertEqual(next(frames), (2**80, None))
                    with self.assertRaises(ValueError):
                        next(frames)
                    self.assertEqual(frames.link, (0, None, digest(first)))
                _, _, frames = witness.open_lines([first, signed(raw)], digest(public))
                self.assertEqual(list(frames), [(2**80, None), (2**80, event)])

    def test_registration_spans_are_single_use_and_only_cover_authenticated_inputs(self):
        from loop_review import scope_exchange

        history = dict(schema="factory-time-history/v1", revision="a" * 40, jobs=[], sourceGaps=0)
        inputs = dict(proof=dict(historySha256=digest(encode(history))))
        page = dict(schema=scope_exchange.SCHEMA, history=history, inputs=inputs, answers=None,
                    scope=dict(evidenceSha256=digest(encode(inputs))))
        event = dict(page=page, nested=dict(page=dict(inputs={}, history={})))
        with TemporaryDirectory() as folder:
            def read(name, registration):
                path = Path(folder) / name
                with exchange.journal(path, "example") as (pin, publish):
                    publish(registration)
                return witness.open_frames(path.read_bytes(), pin)[2]

            for n, backend in enumerate((native.library(), None)):
                with patch.object(native, "library", return_value=backend):
                    frames = read(f"page-{n}", event)
                    self.assertEqual(scope_exchange.registration(frames), (
                        event, (digest(encode(history)), digest(encode(inputs)), encode(page))))
                    with self.assertRaises(ValueError):
                        frames.registration()
                    if backend:
                        frames = read("borrowed", event)
                        _, fragments = frames.registration()
                        for view, expected in zip(fragments, [page, history, inputs], strict=True):
                            self.assertTrue(view.readonly)
                            self.assertIs(view.obj, fragments[0].obj)
                            self.assertEqual(view, encode(expected))
                    for field in ("history", "inputs"):
                        changed = dict(event, page=dict(page, **{field: dict(page[field], extra=0)}))
                        frames = read(f"{field}-{n}", changed)
                        with self.assertRaisesRegex(ValueError, "embedded evidence"):
                            scope_exchange.registration(frames)

    def test_witness_rejects_129_containers_before_admission_on_both_readers(self):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        key = Ed25519PrivateKey.generate()
        public = key.public_key().public_bytes_raw()
        branch = "[" * 200  # Quoted delimiters do not add containers.
        for _ in range(126):
            branch = [branch]
        body = dict(event=[branch], schema="example", witness=public.hex(), sequence=0, previous=None, unixNs=1)
        invalid = encode(dict(body=body, signature=key.sign(encode(body)).hex())) + b"\n"
        for backend in (native.library(), None):
            with patch.object(native, "library", return_value=backend), TemporaryDirectory() as folder:
                with self.assertRaisesRegex(ValueError, "128"):
                    witness.open_frames(invalid, digest(public))
                path = Path(folder) / "deep"
                with exchange.journal(path, "example") as (pin, publish):
                    with self.assertRaisesRegex(ValueError, "128"):
                        publish([branch], prepare=lambda _: self.fail("staged invalid event"))
                    with self.assertRaises(ValueError):
                        publish({}, item=b'{"x":1,"x":1}')
                    self.assertEqual(path.read_bytes(), b"")
                    publish(branch)
                self.assertEqual(next(witness.open_frames(path.read_bytes(), pin)[2])[1], branch)

    def test_typed_canonical_boundaries_reject_ambiguous_or_deep_values(self):
        from loop_review import bundle, decode, files, same

        for a, b in [(True, 1), (False, 0), ("false", False), (300, 300.0), (0.0, -0.0)]:
            self.assertFalse(same({"v": [a]}, {"v": [b]}))
            self.assertEqual(encode(decode(encode(a))), encode(a))
        for raw in (b'{"v":1,"v":1}', b'{"v":NaN}', b'{"v":-0}', b'[' * 129 + b']' * 129):
            packet = files.Embedded(raw + b"\n")
            with self.assertRaises(ValueError):
                bundle.read(packet)
            with self.assertRaises(ValueError):
                files.read_receipt(packet)
            with self.assertRaises(ValueError):
                files.unpack(digest(raw).encode() + b"\n" + packet.raw)

    def test_a_growing_buffer_cannot_close_a_pinned_prefix(self):
        prefix = b"".join(self.frames[:2])
        source = bytearray(prefix)
        _, _, stream = witness.open_frames(source, PIN)
        source.extend(self.raw[len(source):])
        self.assertEqual(len(list(stream)), 2)

        read = witness.open_frames

        def extend(raw, *args):
            source.extend(self.raw[len(source):])
            return read(raw, *args)

        source = bytearray(prefix)
        with patch.object(witness, "open_frames", side_effect=extend):
            result = proposal.verify(source, selected=3, expected=digest(prefix), fingerprint=PIN)
        self.assertEqual(result.summary["transcriptSha256"], digest(prefix))
        self.assertFalse(result.summary["complete"] or result.summary["ok"])

    def test_projections_use_the_signed_registration_even_if_the_caller_edits_its_copy(self):
        def project(start, line):
            self.assertEqual(start, dict(context=[1]))
            start["context"].clear()
            begin = line.index(b'"events":[1]') + len(b'"events":')
            return begin, begin + 3, 1

        with TemporaryDirectory() as folder:
            path = Path(folder) / "stream"
            with exchange.journal(path, "example") as (pin, publish):
                publish(dict(context=[1]))
                publish(dict(events=[1]))
                publish(dict(events=[1]))
            frames = witness.open_frames(path.read_bytes(), pin, project=project)[2]
            next(frames)[1]["context"].append(2)
            self.assertEqual([item for _, item in frames], [(dict(events=None), 1)] * 2)

    def test_export_uses_the_selected_report_bytes_only_after_confirmation(self):
        for selected in (None, 1, 2, 3):
            review = proposal.verify(self.raw, fingerprint=PIN, selected=selected, keep_bytes=True)
            index = review.summary["selected"] - 1
            self.assertEqual(review.report_bytes, encode(review.report))
            self.assertEqual(digest(review.report_bytes), review.summary["attempts"][index]["reportSha256"])
        partial = proposal.verify(b"".join(self.frames[:-1]), fingerprint=PIN, selected=3, keep_bytes=True)
        self.assertIsNone(partial.report_bytes)
        self.assertIsNone(partial.report)
        with self.assertRaises(ValueError):
            proposal.verify(self.raw + self.frames[0], selected=1, fingerprint=PIN, keep_bytes=True)
        self.assertIsNone(proposal.verify(self.raw, fingerprint=PIN).report_bytes)
