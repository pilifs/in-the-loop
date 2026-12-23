"""Read sealed and served release objects from local fixtures with controlled interruptions."""

import contextlib
import gzip
import hashlib
import http.client
import io
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

import artifacts
from factory.landing.commit_writer import WriterError
from release_delivery import Publisher
import served_logs
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


def response(data, header):
    """Exercise HTTPResponse's actual length and transfer framing on an in-memory wire."""
    wire = b"HTTP/1.1 200 OK\r\n" + header.encode() + b"\r\n\r\n" + data
    stream = http.client.HTTPResponse(SimpleNamespace(makefile=lambda *a: io.BytesIO(wire)))
    stream.begin()
    return stream


class Served(unittest.TestCase):
    def verify(self, wire, expected, header):
        sha = hashlib.sha256(expected).hexdigest()
        self.record = {}
        with mock.patch.object(served_logs.transfers, "budget") as budget, mock.patch.object(
            served_logs.urllib.request, "urlopen", return_value=response(wire, header)
        ):
            budget.return_value.admit.return_value = contextlib.nullcontext(SimpleNamespace(record=self.record))
            return served_logs.verified_length(served_logs.log_url("fixture", sha), sha, cdn_folder=lambda: None)

    @cost("tool")
    def test_short_http_body_retries_even_at_the_header_or_between_gzip_members(self):
        first = gzip.compress(b"first")
        packed = first + gzip.compress(b"second")
        header = f"Content-Length: {len(packed)}"
        for end in (0, 1, 2, len(first), len(first) + 1, len(packed) - 1):
            with self.subTest(end=end):
                with self.assertRaises(served_logs.RetryableRead):
                    self.verify(packed[:end], b"firstsecond", header)
                self.assertEqual(self.record["bytes"], end)
        # The first member has the requested digest, but some advertised bytes never arrived.
        with self.assertRaises(served_logs.RetryableRead):
            self.verify(first, b"first", header)
        self.assertEqual(self.verify(packed, b"firstsecond", header), 11)

    @cost("tool")
    def test_complete_bad_body_or_digest_is_an_integrity_failure(self):
        packed = gzip.compress(b"good")
        for data in (b"", packed[:1], packed[:-2], b"invalid header with trailing bytes", gzip.compress(b"wrong")):
            with self.subTest(size=len(data)), self.assertRaisesRegex(ValueError, "integrity failure"):
                self.verify(data, b"good", f"Content-Length: {len(data)}")

    @cost("tool")
    def test_chunked_payload_counts_only_the_compressed_bytes_and_requires_final_chunk(self):
        data = b"line\n" * 10000
        packed = gzip.compress(data)
        body = b"".join(b"%x\r\n" % len(part) + part + b"\r\n" for part in (packed[:1], packed[1:]))
        header = "Transfer-Encoding: chunked"
        self.assertEqual(self.verify(body + b"0\r\n\r\n", data, header), len(data))
        self.assertEqual(self.record["bytes"], len(packed))
        with self.assertRaises(served_logs.RetryableRead):
            self.verify(body, data, header)

    def test_retry_after_is_bounded_and_ignores_invalid_values(self):
        for raw, seconds in (("  25 ", 25), ("000001", 1), ("99999999", 600), ("8" * 5000, 600), ("later", 0), ("-1", 0)):
            self.assertEqual(served_logs.RetryableRead("busy", {"Retry-After": raw}).retry_after, seconds)


class Private(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.dict(os.environ, {
            "ITL_ORIGINALS_HOME": str(self.root / "archive"), "ITL_ORIGINALS_CACHE": str(self.root / "cache"),
            "ITL_ORIGINALS_STORE": "dir:" + str(self.root / "store"), "ITL_ORIGINALS_OFF": "",
            "ITL_TRANSFERS_HOME": str(self.root / "transfers"),
        }))
        self.data = b"sealed fixture\n"
        self.sha = hashlib.sha256(self.data).hexdigest()
        self.packed = gzip.compress(self.data)
        services = mock.Mock()
        services.state.STATE = self.root
        services.state.SCAN_CACHE = services.state.CHECK_CACHE = services.traces.UPLOADS = Path("unused")
        services.traces.log_path.return_value = self.root / "workspace-log.gz"
        self.publisher = Publisher(services, {"promotion": "fixture", "target": "frozen"})
        self.publisher.locations = mock.Mock()
        self.publisher.locations.holders.return_value = ([], [])

    @cost("tool")
    def test_private_interruption_retries_then_restores_only_verified_bytes(self):
        short = response(self.packed[:-1], f"Content-Length: {len(self.packed)}")
        replies = [artifacts.StoreError("busy", status=503, retry_after=99999),
                   artifacts._Body(mock.Mock(), short), io.BytesIO(self.packed)]
        with mock.patch.object(artifacts.Reader, "closed", return_value=None), mock.patch.object(
            artifacts.DirStore, "open", side_effect=replies
        ):
            with self.assertRaises(served_logs.RetryableRead) as failed:
                self.publisher.source("session", self.sha)
            self.assertEqual(failed.exception.retry_after, 600)
            with self.assertRaises(served_logs.RetryableRead):
                self.publisher.source("session", self.sha)
            self.assertFalse(list(self.root.rglob("*.gz")))
            self.assertEqual(self.publisher.source("session", self.sha).read_bytes(), self.packed)
        self.publisher.locations.holders.assert_not_called()

    def test_unavailable_closure_retries_but_closed_forbidden_and_corrupt_objects_block(self):
        with mock.patch.object(self.publisher.closures, "closed", side_effect=artifacts.Unavailable("busy")):
            with self.assertRaises(served_logs.RetryableRead):
                self.publisher.source("session", self.sha)
        with mock.patch.object(artifacts.Reader, "closed", return_value={"state": "closed"}):
            with self.assertRaisesRegex(artifacts.ManifestError, "closed"):
                self.publisher.source("session", self.sha)
        with mock.patch.object(artifacts.Reader, "closed", return_value=None), mock.patch.object(
            artifacts.DirStore, "open", side_effect=[artifacts.StoreError("denied", status=403), io.BytesIO(gzip.compress(b"wrong"))]
        ):
            with self.assertRaisesRegex(WriterError, "403"):
                self.publisher.source("session", self.sha)
            with self.assertRaisesRegex(artifacts.ManifestError, "verification"):
                self.publisher.source("session", self.sha)
        self.publisher.locations.holders.assert_not_called()

    def test_confirmed_absence_allows_workspace_recovery_or_reports_missing(self):
        with self.assertRaisesRegex(WriterError, "missing sealed trace"):
            self.publisher.source("session", self.sha)
        self.publisher.locations.holders.return_value = ([], [self.root])
        self.publisher.locations.trace_dir = Path("traces")
        expected = self.root / "traces/session/logs" / f"{self.sha}.jsonl.gz"
        expected.parent.mkdir(parents=True)
        expected.write_bytes(self.packed)
        self.assertEqual(self.publisher.source("session", self.sha), expected)
