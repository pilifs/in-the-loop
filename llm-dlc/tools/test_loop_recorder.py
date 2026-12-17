"""A live commitment stream must produce one independently replayable private close."""
from contextlib import ExitStack
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase, mock

from loop_review import digest, encode, native, turn_capture, turn_protocol as protocol, turns


class RecorderTests(TestCase):
    def test_reports_detach_edits_and_check_openings_against_the_actual_selection(self):
        receipts, edit = turns.example()
        history = turns.SignedTurns(receipts)
        proposal = [edit, dict(edit, at=4)]
        report = history.compare(proposal)
        before = encode(report)
        edit["at"] = 1
        proposal.pop()
        self.assertEqual(encode(report), before)
        for bad in (dict(number=1, role="prompt"), dict(number=777, role="reply"),
                    (True, "prompt", "", ""), (2, "proposal", "", ""), (6, "reply", "", "")):
            with self.assertRaises(ValueError):
                history.compare(edit, [bad])

        with TemporaryDirectory() as folder, mock.patch.dict("os.environ", {"FEATURE_LOOP_TURN_RUN": ""}):
            root = Path(folder)
            turn = SimpleNamespace(attempt=root / "local.log", cwd=root, session="example")
            with ExitStack() as stack:
                turn_capture.Observer(stack, turn, 1, {}, ["absent-example", "original"],
                                      "gpt-example", "high", Path(__file__))
            selection = turns.SignedTurns([(root / "local.turn.loop").read_bytes()])
            original, changed, proof = root / "original", root / "changed", root / "local.prompt.open"
            original.write_bytes(b"original")
            changed.write_bytes(b"changed")
            candidate = dict(at=1, prompt=turns.block(selection.turn(1), "prompt", changed, proof))
            blocks = [(1, "prompt", original, proof), (1, "proposal", changed, proof)]
            checked = selection.compare(candidate, blocks)
            self.assertEqual(checked["openings"], [dict(number=1, role=r) for r in ("prompt", "proposal")])
            self.assertNotIn(str(root).encode(), encode(checked))
            with self.assertRaisesRegex(ValueError, "repeated"):
                selection.compare(candidate, blocks * 2)
            changed.write_bytes(b"changed\n")
            with self.assertRaisesRegex(ValueError, "no matching proposal"):
                selection.compare(candidate, blocks)
            proof.write_bytes(b"{}\n")
            with self.assertRaisesRegex(ValueError, "invalid turn opening"):
                selection.compare(candidate, blocks)

    def test_fork_transport_preserves_every_signed_byte_until_authentication(self):
        receipts, a = turns.example()
        # Include a signed start without its second frame.
        receipts[-1] = receipts[-1].partition(b"\n")[0] + b"\n"
        for proposal in (None, a, [a, dict(a, at=4)]):
            raw = turns.pack(receipts, proposal)
            self.assertEqual(turns.unpack(raw, digest(raw)), (receipts, proposal))
            source = bytearray(raw)
            selection, edits = turns.SignedTurns.open(source, digest(source), interruptions=True)
            source.clear()
            self.assertEqual(edits, proposal)
            self.assertEqual(selection.share(edits), raw)
            before = selection.compare(edits)
            before["rows"][0]["request"].clear()
            self.assertEqual(selection.compare(edits), turns.compare(*turns.history(receipts), edits))
            self.assertEqual(selection.interruptions()["selected"][-1][0], 7)
        self.assertEqual(turns.inspect(bytearray(receipts[0])), turns.inspect(receipts[0]))
        other = turns.pack(receipts, a)
        with mock.patch.object(turns, "inspect", wraps=turns.inspect) as read:
            selection, merged = turns.SignedTurns.open(other, digest(other), [(raw, digest(raw))])
            self.assertEqual(read.call_count, len(receipts))
            self.assertEqual(selection.share(merged), raw)
            self.assertEqual(selection.turn(8)["status"], "unconfirmed")
            for bad in (True, 0, 9):
                with self.assertRaises(ValueError):
                    selection.turn(bad)
            with self.assertRaises(ValueError):
                selection.interruptions()

        def verified(data):
            return turns.SignedTurns.open(data, digest(data))[0].sha256

        self.assertEqual(verified(raw), turns.history(receipts)[1])
        for corrupt in (
                raw[:-1], raw + b"\n", raw.replace(b'[[{', b'[[ {', 1),
                raw.replace(b'"sequence":0', b'"sequence":0,"sequence":0', 1),
                raw.replace(b'"receipts":', b'"receipts":[],"receipts":', 1),
                raw.replace(b'"events":[', b'"events": [', 1),
                raw.replace(b'"signature":', b'"signature":\n', 1),
                raw.replace(b'"at":4', b'"at":4.0', 1),
                raw.replace(b'"receipts":[', b'"receipts":[[],', 1)):
            with self.assertRaises(ValueError):
                verified(corrupt)
        with self.assertRaises(ValueError):
            turns.pack([receipts[0].replace(b'"events":[', b'"events": [', 1)], None)
        with self.assertRaises(ValueError):
            turns.SignedTurns.open(raw, digest(b"unrelated"))

    def test_signed_array_requires_canonical_signals_and_the_original_signature(self):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        key = Ed25519PrivateKey.generate()
        public = key.public_key().public_bytes_raw()
        signer = digest(public)
        template = turns.example()[0][0].splitlines()[0]
        request = dict(json.loads(template)["body"]["event"]["request"], resume=None, attempt=1,
                       parent=None, forkOf=None)
        header = dict(schema=protocol.FRAME, witness=public.hex(), unixNs=2**80)

        def frame(raw):
            return b'{"body":' + raw + b',"signature":"' + key.sign(raw).hex().encode() + b'"}\n'

        event = dict(request=request, before=protocol.request_id(signer, request))
        first = frame(encode(dict(header, previous=None, sequence=0, event=event)))
        thread, reply, tool = map(digest, (b"thread", b"reply", b"tool"))
        events = [["thread", thread], ["start"], ["begin", tool], ["end", tool]]
        events += [["item"]] * 1024 + [["message", reply], ["complete"]]
        result = dict(events=events, answer=reply, elapsedNs=2**80, stream=digest(b"stream"), exit=0, success=True)
        close = dict(result=result, assessment=protocol._portable(request, result))
        body = encode(dict(header, previous=digest(first[:-1]), sequence=1, event=close))
        signed = first + frame(body)
        bad = [signed.replace(tool.encode(), reply.encode())]  # Still a balanced tool pair.
        bad.extend(first + frame(encode(dict(header, previous=digest(first[:-1]), sequence=1, event=item)))
                   for item in ({}, dict(close, result=None), dict(close, result=dict(result, events=[[[]]]))))
        for original, replacement in (
                (b'["item"]', b'[ "item"]'), (b'["item"]', br'["\u0069tem"]'),
                (b'["item"]', b'["item",null]'), (b'["complete"]', b'["close"]'),
                (b'"exit":0', b'"exit":false'), (b'"tools":1', b'"tools":true'),
                (b'"events":[', b'"events":[],"events":['), (b'"result":', b'"result":null,"result":'),
                (b'"sequence":1', b'"sequence":1,"sequence":1'), (b'"exit":0', b'"exit":-0')):
            self.assertIn(original, body)
            bad.append(first + frame(body.replace(original, replacement, 1)))
        for lib in (native.library(), None):
            with mock.patch.object(native, "library", return_value=lib):
                self.assertEqual(turns.inspect(signed)["reply"], reply)
                for altered in bad:
                    with self.assertRaises(ValueError):
                        turns.inspect(altered)
        if native.library():
            # Python still checks the complete signed header and closing
            # claims, but should never materialize this array.
            read = json.loads

            def metadata(raw):
                self.assertLess(len(raw), 4096)
                return read(raw)

            with mock.patch.object(json, "loads", side_effect=metadata):
                self.assertEqual(turns.inspect(signed)["events"], len(events))

    def test_append_and_close_require_the_exact_cursor_and_no_embedded_close(self):
        if not native.library():
            return
        recorder = native.Prepared({"Capture": None})

        def append(at, signals):
            return recorder.query({"Capture": {"Append": [at, signals]}})

        def close(at, answer):
            return recorder.query({"Capture": {"Finish": [at, True, answer]}}, binary=True)

        thread = digest(b"thread")
        reply = digest(b"final")
        self.assertEqual(append(0, [["thread", thread], ["start"]]), 2)
        for invalid in (["close"], ["message", None], ["item", 1], ["end", "g" * 64]):
            with self.assertRaises(ValueError):
                append(2, [["error"], invalid])
        for at in (1, 3):
            with self.assertRaises(ValueError):
                append(at, [["error"]])
            with self.assertRaises(ValueError):
                close(at, None)
        with self.assertRaises(ValueError):
            close(2, "x" * 64)
        self.assertEqual(append(2, [["message", reply], ["complete"]]), 4)
        result, events = close(4, reply).split(b"\n")
        self.assertEqual(bytes(json.loads(result)["Closed"]["reply"]).hex(), reply)
        self.assertEqual(events, encode([["thread", thread], ["start"], ["message", reply], ["complete"]]))
        with self.assertRaises(ValueError):
            close(4, reply)
        with self.assertRaises(ValueError):
            append(4, [["error"]])

    def test_earlier_messages_cannot_be_opened_after_a_batch_boundary(self):
        a, b, t = map(digest, (b"discard", b"final", b"thread"))
        prefix = [["thread", t], ["start"], ["message", a]]
        events = prefix + [["item"]] * 510 + [["message", b], ["complete"]]
        end = dict(answer=b, stream=digest(b"stream"), elapsedNs=1, exit=0, success=True)
        for extra in ([], [["invalid"]]):
            recorder = turn_capture.Recorder(t)
            for event in events + extra:
                recorder.push(event)
            raw, actual = recorder.finish(end)
            self.assertNotIn(a.encode(), bytes(raw))
            expected = events[:2] + [["item"]] + events[3:] + extra
            self.assertEqual(raw, encode(expected))
            portable = protocol._portable(dict(resume=t), dict(end, events=expected))
            self.assertEqual(actual, portable)
            self.assertEqual(actual["reply"], None if extra else b)
            with self.assertRaises(ValueError):
                recorder.finish(end)
            with self.assertRaises(ValueError):
                recorder.push(["start"])

    def test_real_observer_binds_only_the_last_reply_and_retains_an_interrupted_start(self):
        with TemporaryDirectory() as folder, mock.patch.dict("os.environ", {"FEATURE_LOOP_TURN_RUN": ""}):
            root = Path(folder)
            for close in (True, False):
                attempt = root / ("complete.log" if close else "interrupted.log")
                turn = SimpleNamespace(attempt=attempt, cwd=root, session="example")
                with ExitStack() as stack:
                    observer = turn_capture.Observer(stack, turn, 1, {}, ["absent-example", "question"],
                                                     "gpt-example", "high", Path(__file__))
                    earlier = observer.message("first")
                    for event in [dict(type="thread.started", thread_id="thread"), dict(type="turn.started"),
                                  dict(type="item.completed", item=dict(type="agent_message", text="first")),
                                  dict(type="item.completed", item=dict(type="agent_message", text="second")),
                                  dict(type="turn.completed")]:
                        observer.see(json.dumps(event), event)
                    if close:
                        observer.close(0, dict(subtype="success", is_error=False, result="second"))
                raw = attempt.with_suffix(".turn.loop").read_bytes()
                with mock.patch.object(native, "library", return_value=None):
                    info = turns.inspect(raw)
                self.assertNotIn(earlier.encode(), raw)
                self.assertEqual(info["status"], "complete" if close else "unconfirmed")
                self.assertEqual(attempt.with_suffix(".reply.open").exists(), close)
                if close:
                    self.assertEqual(info["reply"], observer.message("second"))

    def test_partial_launch_preserves_a_signed_run_link_without_guessing_a_coordinate(self):
        from contextlib import redirect_stderr
        from io import StringIO

        fields = dict(FEATURE_LOOP_TURN_RUN="fixture", FEATURE_LOOP_TURN_LEG="2",
                      FEATURE_LOOP_TURN_CYCLE="4", FEATURE_LOOP_TURN_KIND="cycle")
        key = protocol.identity("run", "fixture")
        with mock.patch.dict("os.environ", fields, clear=True):
            self.assertEqual(turn_capture._launch(), dict(run=key, kind="cycle", leg=2, cycle=4))
        with TemporaryDirectory() as folder, redirect_stderr(StringIO()) as diagnostics:
            root = Path(folder)
            partial = dict(kind="run", run=key)
            for field in ("KIND", "CYCLE", "LEG"):
                env = fields.copy()
                del env["FEATURE_LOOP_TURN_" + field]
                with mock.patch.dict("os.environ", env, clear=True):
                    self.assertEqual(turn_capture._launch(), partial)
            for value in ("0", "-1", "2_3", " ", "1" * 5000):
                with mock.patch.dict("os.environ", dict(fields, FEATURE_LOOP_TURN_CYCLE=value)):
                    self.assertEqual(turn_capture._launch(), partial)
            turn = SimpleNamespace(attempt=root / "partial.log", cwd=root, session="example")
            with mock.patch.dict("os.environ", dict(fields, FEATURE_LOOP_TURN_KIND="")), ExitStack() as stack:
                observer = turn_capture.Observer(stack, turn, 1, {}, ["absent-example", "prompt"],
                                                 "gpt-example", "high", Path(__file__))
                for event in [dict(type="thread.started", thread_id="thread"), dict(type="turn.started"),
                              dict(type="item.completed", item=dict(type="agent_message", text="result")),
                              dict(type="turn.completed")]:
                    observer.see(json.dumps(event), event)
                observer.close(0, dict(subtype="success", is_error=False, result="result"))
            raw = (root / "partial.turn.loop").read_bytes()
            self.assertNotIn(b"fixture", raw)
            self.assertNotIn("fixture", diagnostics.getvalue())
            info = turns.inspect(raw)
            self.assertEqual(info["status"], "complete")
            self.assertEqual(info["request"]["launch"], partial)
            with self.assertRaisesRegex(ValueError, "invalid factory launch"):
                protocol.validate(dict(info["request"], launch=dict(partial, leg=2, cycle=1)))

    def test_an_unbound_start_blocks_its_retry_even_when_a_complete_turn_is_hidden(self):
        with TemporaryDirectory() as folder, mock.patch.dict("os.environ", {"FEATURE_LOOP_TURN_RUN": ""}):
            def capture(session, number, status, parent=None):
                attempt = Path(folder) / f"{number:03d}-20261217T000000Z-{status}.jsonl"
                turn = SimpleNamespace(attempt=attempt, cwd=Path(folder), session=session)
                before = {} if not parent else {"attempt": str(parent), "thread": session}
                with ExitStack() as stack:
                    observer = turn_capture.Observer(stack, turn, number, before, ["absent-example", "question"],
                                                     "gpt-example", "high", Path(__file__))
                    if status == 0:
                        return attempt
                    if status == 1:
                        observer.close(1, dict(subtype="failure"))
                    else:
                        for event in [dict(type="thread.started", thread_id=session), dict(type="turn.started"),
                                      dict(type="item.completed", item=dict(type="agent_message", text="answer")),
                                      dict(type="turn.completed")]:
                            observer.see(json.dumps(event), event)
                        observer.close(0, dict(subtype="success", is_error=False, result="answer"))
                return attempt

            start = capture("a", 1, 0)
            failed = capture("a", 1, 1)
            independent = capture("b", 1, 2)
            bound = capture("a", 1, 3)
            later = capture("a", 2, 1, bound)
            receipts = [p.with_suffix(".turn.loop").read_bytes() for p in (start, independent, failed, bound, later)]

        for library in (native.library(), None):
            with mock.patch.object(native, "library", return_value=library):
                history = turns.SignedTurns(receipts, interruptions=True)
                report = history.compare(survey=True)
                self.assertEqual(report, turns.SignedTurns(receipts).compare(survey=True))
                self.assertEqual([r["outcome"] for r in report["rows"]],
                                 ["unknown", "recorded", "dependent", "dependent", "dependent"])
                self.assertEqual([r["gap"] for r in report["rows"]], [False, False, True, True, False])
                self.assertIsNone(report["rows"][3]["historicalReply"])
                self.assertEqual(report["rows"][3]["blockedBy"], 1)
                with self.assertRaisesRegex(ValueError, "earlier gap"):
                    history.changes(dict(at=4, prompt=digest(b"change")))
                with self.assertRaisesRegex(ValueError, "different parent"):
                    turns.history(receipts[:3] + receipts[4:])
                with self.assertRaisesRegex(ValueError, "session attempt"):
                    turns.history([receipts[3], receipts[2]])
                log, packets = turns.Publisher(), []
                for i, raw in enumerate(receipts):
                    self.assertEqual(log.append(i, [raw]), [report["rows"][i]["gap"]])
                    packet = log.interruptions(i)
                    packets.append((packet, turns._cut(packet["root"])))
                partial, combined = turns.follow(packets)
                self.assertEqual(combined, history.interruptions())
                self.assertEqual([(r["number"], r["gap"]) for r in partial["rows"]],
                                 [(1, False), (3, True), (5, True)])

    def test_only_an_unchanged_executable_reuses_its_digest(self):
        import hashlib
        import os

        with TemporaryDirectory() as folder, mock.patch.object(hashlib, "file_digest", wraps=hashlib.file_digest) as read:
            path = Path(folder) / "launcher"
            path.write_bytes(b"original")
            stamp = path.stat().st_mtime_ns
            for _ in range(2):
                self.assertEqual(turn_capture._hash_file(path, 8, executable=True), digest(b"original"))
            self.assertEqual(read.call_count, 1)
            other = path.with_suffix(".next")
            other.write_bytes(b"replaced")
            os.utime(other, ns=(stamp, stamp))
            other.replace(path)
            self.assertEqual(turn_capture._hash_file(path, 8, executable=True), digest(b"replaced"))
            self.assertIsNone(turn_capture._hash_file(path, 7, executable=True))
            self.assertEqual(turn_capture._hash_file(path, 8), digest(b"replaced"))
            self.assertEqual(read.call_count, 3)
            other.symlink_to(path)
            self.assertIsNone(turn_capture._hash_file(other, 8, executable=True))

    def test_overflow_revokes_an_earlier_message_even_when_the_last_message_is_outside_the_prefix(self):
        a, b, thread = map(digest, (b"first", b"final", b"thread"))
        writer = turn_capture.Recorder(None)
        signal = ["thread", thread]
        writer.push(signal)
        signal[:] = ["start"]
        writer.push(signal)
        signal[:] = ["message", a]
        writer.push(signal)
        signal[:] = ["item"]
        for _ in range(protocol.LIMIT - 3):
            writer.push(signal)
        writer.push(["message", b])
        writer.push(["complete"])
        end = dict(answer=b, stream=digest(b"stream"), elapsedNs=10, exit=0, success=True)
        raw, checked = writer.finish(end)
        self.assertEqual(checked["events"], protocol.LIMIT)
        self.assertEqual(checked["reason"], protocol.INTERRUPTIONS["Invalid"])
        self.assertEqual(checked["thread"], thread)
        self.assertIsNone(checked["reply"])
        raw = bytes(raw)
        self.assertTrue(raw.endswith(b'["invalid"]]'))
        self.assertNotIn(b'"message"', raw)
        self.assertNotIn(a.encode(), raw)

    def test_growing_sweep_retains_no_old_reply_on_a_changed_path(self):
        receipts, edit = turns.example()
        other = dict(edit, at=4)
        menu = [None, edit, other, [edit, other]] * 17
        for backend in (native.library(), None):
            with mock.patch.object(native, "library", return_value=backend):
                original = turns.SignedTurns(receipts[:4])
                snapshot = original.sweep(menu)
                with mock.patch.object(turns, "inspect", wraps=turns.inspect) as check:
                    watch = original.watch(menu)
                    self.assertEqual(watch.sweep(), snapshot)
                    self.assertEqual(watch.append(4, iter(receipts[4:6])), [False, False])
                    self.assertEqual(check.call_count, 2)
                view = turns.SignedTurns(receipts[:6], interruptions=True)
                for invalid in ([receipts[6], receipts[0]], [receipts[6], receipts[7][:-1]], []):
                    with self.assertRaises(ValueError):
                        watch.append(6, invalid)
                    self.assertEqual(watch.sweep(), view.sweep(menu))
                    self.assertEqual(watch.interruptions(4), view.interruptions(4))
                with self.assertRaises(ValueError):
                    watch.append(5, receipts[6:])
                watch.append(6, receipts[6:])
                full = turns.SignedTurns(receipts, interruptions=True)
                self.assertEqual(watch.interruptions(), full.interruptions())
                self.assertEqual(watch.history_sha256, full.sha256)
                watch.sweep()["choices"][1]["proposal"].clear()
                self.assertEqual(watch.sweep(), full.sweep(menu))
                self.assertEqual(original.sweep(menu), snapshot)
                self.assertEqual(watch.sweep()["choices"][1]["recorded"], 3)
                with self.assertRaises(ValueError):
                    full.watch([dict(edit, at=7)])

    def test_signed_updates_bind_the_last_sweep_and_refuse_private_bad_batches(self):
        from io import BytesIO

        receipts, edit = turns.example()
        history = turns.SignedTurns(receipts[:2])
        pin = "bc9dbe9abcee98c0d361c36ebd9eae68b8ac91f3a9979a13884d203065f74ae7"
        next_pin = "1f94f2feb32668672349259bd2ed720831118db4ed175eda8f029ec2488dbcdb"
        final_pin = "b5ab689aeefab5d8a6bc144f6730508207a340c0c57278eb1f2f1be7c7b86b61"

        def batch(first, parent, items):
            return encode(dict(first=first, parentSha256=parent, receipts=[r.decode() for r in items])) + b"\n"

        watch = history.watch([None, edit])
        data = (batch(2, pin, receipts[2:5]) + batch(5, pin, receipts[5:]) +
                batch(5, next_pin, [receipts[5], b"private evidence"]) + batch(5, next_pin, receipts[5:]))
        out = BytesIO()
        with self.assertRaises(ValueError):
            turns.stream_sweep(watch, BytesIO(data), out, next_pin)
        self.assertEqual(out.getvalue(), b"")
        self.assertEqual(turns.stream_sweep(watch, BytesIO(data), out, pin), 1)
        self.assertNotIn(b"private evidence", out.getvalue())
        responses = list(map(json.loads, out.getvalue().splitlines()))
        self.assertEqual([r.pop("sweepSha256") for r in responses], [pin, next_pin, next_pin, next_pin, final_pin])
        for pos, n in [(0, 2), (1, 5), (4, 8)]:
            self.assertEqual(responses[pos], turns.SignedTurns(receipts[:n]).sweep([None, edit]))
        self.assertEqual(responses[2:4], [dict(refused=True, count=5, historySha256=responses[1]["historySha256"])] * 2)
