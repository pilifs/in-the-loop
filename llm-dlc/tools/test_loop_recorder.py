"""A live commitment stream must produce one independently replayable private close."""
from contextlib import ExitStack
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase, mock

from loop_review import digest, encode, native, turn_capture, turn_protocol as protocol, turns


class RecorderTests(TestCase):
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
