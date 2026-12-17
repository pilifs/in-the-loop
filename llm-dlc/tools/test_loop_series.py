"""File transport and signed exchange verification have independent commitments."""
from contextlib import redirect_stdout
from io import BytesIO, StringIO
import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import loop
from loop_review import demo, digest, native, proposal, review_reference, series


def header(data):
    return bytes.fromhex(digest(data)) + len(data).to_bytes(8, "little")


def literal(data):
    return len(data).to_bytes(4, "little") + data


def single(data):
    parts = (literal(data[i:i+8192]) for i in range(0, len(data), 8192))
    return b"ITLSER01" + header(data) + b"".join(parts)


def run(first, count):
    return struct.pack("<II", (1 << 31) + count, first)


KEY = "6f2b3cb76b7a964fc752daa19e6e1d73d5779b24004e4786028eee927d7be710"


class Series(unittest.TestCase):
    def test_copies_only_name_earlier_literals_and_audit_is_separate_from_extraction(self):
        a, b = bytes(range(256)) * 2, b"end"
        first = b"ITLSER01" + header(a + b) + literal(a) + literal(b)
        last = b + a + b
        packet = first + header(last) + run(1, 1) + run(0, 2)
        pin = digest(packet)
        for backend in (native.library(), None):
            with self.subTest(compiled=bool(backend)), patch.object(native, "library", return_value=backend):
                self.assertEqual(series.inventory(packet, pin, audit=True),
                                 [[digest(a + b), 515, len(first)], [digest(last), 518, len(packet)]])
                self.assertEqual(series.restore(packet, pin, 2, digest(last)), last)
                for n in (1, 3, True, 2.0, -1, 0):
                    with self.assertRaises(ValueError):
                        series.restore(packet, pin, n, digest(last))
                for bad in [first, bytearray(packet), packet[:-1]]:
                    with self.assertRaises(ValueError):
                        series.restore(bad, pin, 1, digest(a + b))
                # A malformed later entry must block even earlier selections.
                for tail in (header(a) + run(2, 1), header(a) + run(1, 2), header(b) + run(0, 0),
                             header(last) + literal(b) + run(0, 2), header(last) + run(0, 2)[:-1]):
                    with self.assertRaises(ValueError):
                        series.restore(first + tail, digest(first + tail), 1, digest(a + b))
                changed = packet[:8] + bytes(32) + packet[40:]
                self.assertEqual(series.restore(changed, digest(changed), 2, digest(last)), last)
                with self.assertRaisesRegex(ValueError, "digest mismatch for series member 1"):
                    series.inventory(changed, digest(changed), audit=True)
                with patch.object(series, "AUDIT", 1032), self.assertRaises(ValueError):
                    series.inventory(packet, pin, audit=True)

    def test_members_bind_both_digests_and_never_bypass_the_signature_check(self):
        frame = demo._read("correction").splitlines(keepends=True)[0]
        # A byte series can contain anything, even an invalid signed registration.
        pos = frame.rindex(b'"signature":"') + len(b'"signature":"')
        bad = frame[:pos] + (b"0" if frame[pos:pos+1] != b"0" else b"1") + frame[pos+1:]
        packet = single(bad)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "private"
            path.write_bytes(packet)
            args = loop.parser().parse_args(["review", str(path), "--series", "1", digest(packet),
                                            "--expect", digest(bad)])
            raw = review_reference.read(args)
            self.assertEqual(raw, bad)
            with self.assertRaisesRegex(ValueError, "invalid witness signature"):
                proposal.verify(raw, expected=args.expect)
            for args.expect in (None, digest(frame)):
                with self.assertRaises(ValueError):
                    review_reference.read(args)

    def test_streamed_members_reproduce_every_prefix_and_failed_reads_save_nothing(self):
        journal = demo._read("correction")
        prefix = b"".join(journal.splitlines(keepends=True)[:2])
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "private"
            if not native.library():
                with self.assertRaisesRegex(ValueError, "compiled"):
                    proposal.follow(BytesIO(journal), self.fail, fingerprint=KEY, save_series=path)
                self.assertFalse(path.exists())
                return
            for raw, pin in ((journal[:-1], None), (journal, digest(prefix)), (journal + b"{}\n", None)):
                updates = []
                with self.assertRaises(ValueError):
                    proposal.follow(BytesIO(raw), updates.append, fingerprint=KEY, expected=pin, save_series=path)
                self.assertFalse(path.exists())
                self.assertFalse(any(row["final"] for row in updates))
            updates, recorded = [], []
            proposal.follow(BytesIO(journal), updates.append, selected=3, fingerprint=KEY, expected=demo.REVIEW)
            proposal.follow(BytesIO(journal[len(prefix):]), recorded.append, selected=3, fingerprint=KEY,
                            prefix=(BytesIO(prefix), digest(prefix)), expected=demo.REVIEW, save_series=path)
            packet = path.read_bytes()
            self.assertEqual(recorded[-1].pop("seriesSha256"), digest(packet))
            self.assertEqual(recorded, updates[1:])
            self.assertEqual(path.stat().st_mode & 0o077, 0)
            self.assertEqual(len(series.inventory(packet, digest(packet), audit=True)), len(updates) - 1)
            for row in updates[:-1]:
                cut = series.restore(packet, digest(packet), row["records"], row["transcriptSha256"])
                self.assertEqual(cut, journal[:row["bytes"]])
            writer = series.Writer((packet, digest(packet)))
            writer.add(prefix)
            with self.assertRaises(FileExistsError):
                writer.save(path)
            tail = path.with_name("tail")
            saved = writer.save(tail)
            self.assertEqual(saved["after"], len(updates) - 1)
            self.assertEqual(saved["baseSha256"], digest(packet))
            self.assertEqual(saved["addedSha256"], digest(tail.read_bytes()))
            joined = packet + tail.read_bytes()
            restored = series.restore(joined, saved["sha256"], saved["after"] + 1, digest(prefix))
            self.assertFalse(proposal.verify(restored, fingerprint=KEY).summary["complete"])

    def test_restart_from_a_series_member_retains_the_pending_request_and_requires_the_tail(self):
        journal = demo._read("correction")
        prefix = b"".join(journal.splitlines(keepends=True)[:20])
        packet = single(prefix)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "prefixes"
            path.write_bytes(packet)

            def resume(tail, pin, exit_code):
                args = ["loop", "review", "--follow", "--series", "1", digest(packet), "--expect-witness", KEY,
                        "--resume", str(path), digest(prefix), "--expect", pin, "--attempt", "3"]
                output = StringIO()
                with patch.object(sys, "argv", args), patch.object(sys, "stdin", buffer=BytesIO(tail)), \
                        patch.object(sys, "addaudithook") as install, redirect_stdout(output):
                    self.assertEqual(loop.main(), exit_code)
                    install.assert_called_once_with(loop.offline)
                return list(map(json.loads, output.getvalue().splitlines()))

            start, end = resume(b"", digest(prefix), 1)
            self.assertFalse(end["complete"] or end["ok"])
            self.assertEqual(start["pendingRequest"], end["pendingRequest"])
            restart, answer, report, final = resume(journal[len(prefix):], demo.REVIEW, 0)
            self.assertEqual(restart, start)
            self.assertNotIn("pendingRequest", answer)
            self.assertFalse(report["final"])
            self.assertTrue(final["ok"])

    def test_saved_directory_cannot_be_changed_by_later_appends_or_a_lost_fragment(self):
        if not native.library():
            with self.assertRaises(ValueError):
                series.Writer()
            return
        with TemporaryDirectory() as tmp:
            writer = series.Writer()
            writer.add(b"prefix")
            first = writer.save(Path(tmp) / "first")
            writer.add(b"suffix", append=True)
            self.assertEqual(len(first["members"]), 1)
            first["members"][0][0] = "edited"
            second = writer.save(Path(tmp) / "second")
            self.assertEqual(second["members"][0][0], digest(b"prefix"))
            with patch.object(series, "LIMIT", second["bytes"]), self.assertRaises(ValueError):
                writer.add(b"")
            with self.assertRaisesRegex(ValueError, "interrupted"):
                writer.add(b"retry")
            with self.assertRaisesRegex(ValueError, "interrupted"):
                writer.save(Path(tmp) / "failed")
            self.assertFalse((Path(tmp) / "failed").exists())
