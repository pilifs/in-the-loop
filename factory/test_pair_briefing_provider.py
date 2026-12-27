"""Private disposable socket, synthetic bodies, no browser or live broker."""
import json
import os
from pathlib import Path
import socket
import stat
import sys
import tempfile
from threading import Event
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.contracts.pairs_briefing_v1 import check as wire
from factory.services import pair_briefing_provider as provider
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402


NOW = 1_900_000_050_000
ORIGIN = "http://127.0.0.1:12345"
PROOF, SESSION = ("1a" * 32, "2b" * 32)
PAIR = wire.encode(dict(proof=PROOF))
LOGIN = wire.encode(dict(session=SESSION, capabilities=["briefing.read"], expiresAtMs=NOW + 5000))


def example(name):
    return (wire.HERE / "examples" / (name + ".json")).read_bytes()


def request(method="GET", suffix="", raw=b""):
    lines = [f"{method} {wire.PATH}{suffix} HTTP/1.1", "host: pairs-briefing", "Accept: application/json",
             "accept-encoding: identity", "connection: close"]
    if method != "GET":
        lines.extend([f"origin: {ORIGIN}", "pairs-briefing: 1"])
    if method != "POST" or suffix != "/session":
        lines.append("Authorization: Bearer " + SESSION)
    if method == "POST":
        lines.extend(["content-type: application/json", f"content-length: {len(raw)}"])
    return ("\r\n".join(lines) + "\r\n\r\n").encode("ascii") + raw


class BriefingProvider(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.root / "private" / "briefing.sock"
        self.path.parent.mkdir(mode=0o700)
        self.enterContext(patch.object(provider.time, "time_ns", return_value=NOW * 1_000_000))

    def connect(self, frame, *, finish=True):
        peer = socket.socket(socket.AF_UNIX)
        peer.settimeout(2)
        peer.connect(str(self.path))
        peer.sendall(frame)
        if finish:
            peer.shutdown(socket.SHUT_WR)
        return peer

    def exchange(self, frame, expected):
        with self.connect(frame) as peer, peer.makefile("rb") as reply:
            raw = reply.read()
        if expected is None:
            self.assertFalse(raw)
            return
        header, separator, body = raw.partition(b"\r\n\r\n")
        self.assertTrue(separator and header.startswith(f"HTTP/1.1 {expected} ".encode()))
        self.assertIn(b"Cache-Control: no-store", header)
        self.assertIn(b"Connection: close", header)
        if expected == 204:
            self.assertFalse(body)
        else:
            self.assertIn(b"Content-Type: application/json", header)
            self.assertIn(f"Content-Length: {len(body)}".encode(), header)
        if expected >= 400:
            wire.validate("error", body, status=expected)
        return body

    @cost("tool")
    def test_five_operations_forward_only_contract_inputs_and_never_cache(self):
        refresh = example("02-refresh-selected")
        cases = (("POST", "/session", PAIR.ljust(8192), 200, LOGIN),
                 ("GET", "", b"", 200, example("01-briefing")),
                 ("GET", "", b"", 403, provider._error(403, "withheld")[1]),
                 ("POST", "/refreshes", refresh, 202, example("03-queued")),
                 ("GET", "/refreshes", b"", 200, example("receipt-list")),
                 ("DELETE", "/session", b"", 204, b""))
        broker = Mock()
        with provider.running(self.path, broker):
            self.assertEqual(list(self.path.parent.iterdir()), [self.path])
            self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
            for method, suffix, payload, status, body in cases:
                broker.return_value = (status, body)
                self.assertTrue(self.exchange(request(method, suffix, payload), status) == body)
                args, kwargs = broker.call_args
                self.assertTrue(args == (method, wire.PATH + suffix, payload))
                self.assertTrue(kwargs == dict(origin=None if method == "GET" else ORIGIN,
                                               authorization=None if payload.startswith(PAIR) else SESSION))
            logout = request("DELETE", "/session").replace(b"\r\n\r\n", b"\r\nContent-Length: 0\r\n\r\n")
            self.exchange(logout, 204)
            self.assertEqual(broker.call_count, len(cases) + 1)
        self.assertEqual(list(self.path.parent.iterdir()), [])

    @cost("tool")
    def test_bad_framing_credentials_and_bodies_never_reach_broker(self):
        read, pair = request(), request("POST", "/session", PAIR)
        invalid = [read.replace(b"GET", b"HEAD"), read.replace(b"/v1", b"/api/v1"), read.replace(b" HTTP", b"? HTTP"),
                   read.replace(b"1.1", b"1.0"), read.replace(b"host:", b"Host: pairs-briefing\r\nhost:"),
                   read.replace(b"identity", b"gzip"), read.replace(b"host:", b" host:"),
                   read.replace(b"host:", b"other: 1\r\nhost:"), read + b"x", read + read,
                   pair.replace(b"127.0.0.1", b"localhost"), pair.replace(b":12345", b":65536"),
                   pair.replace(b"briefing: 1", b"briefing: 0"), pair.replace(b"content-length:", b"missing:"),
                   pair.replace(b"length: ", b"length: 0"), pair[:-1], pair + b" ",
                   request("POST", "/session", PAIR[:-1] + b',"proof":null}'),
                   request("POST", "/session", b"\xff"), request("POST", "/session", wire.encode(dict(proof="0" * 64))),
                   request("POST", "/refreshes", PAIR), request("DELETE", "/session", b"x")]
        broker = Mock()
        with provider.running(self.path, broker):
            for i, frame in enumerate(invalid):
                with self.subTest(case=i):
                    self.exchange(frame, 400)
            self.exchange(read.replace(b"Bearer ", b"Bearer  "), 401)
            self.exchange(read.replace(SESSION.encode(), b"0" * 64), 401)
            self.exchange(pair.replace(b"content-type: application/json", b"content-type: text/plain"), 415)
            self.exchange(request("POST", "/session", PAIR.ljust(8193)), 413)
        broker.assert_not_called()

    def test_unknown_peer_is_refused_before_read(self):
        client, broker = Mock(), Mock()
        for credentials in (b"", provider._PEER.pack(1, os.geteuid() + 1, 0)):
            client.getsockopt.return_value = credentials
            self.assertEqual(provider._answer(client, broker, None, None, 0), provider._error(403, "withheld"))
        client.recv.assert_not_called()
        broker.assert_not_called()

    @cost("tool")
    def test_bad_replies_cannot_disclose_or_claim_acceptance(self):
        receipt = json.loads(example("03-queued"))
        other = wire.encode(dict(receipt, requestId="e" * 32))
        stale = wire.encode(dict(json.loads(example("01-briefing")), expiresAtMs=NOW))
        echo = wire.encode(dict(json.loads(LOGIN), session=PROOF))
        broker = Mock(side_effect=[(403, b"private"), (200, stale), (503, example("error-paused")),
                                   RuntimeError("private"), (200, echo), (202, other), (200, example("03-queued")), None])
        read, login, submit = request(), request("POST", "/session", PAIR), request("POST", "/refreshes", example("02-refresh-selected"))
        with provider.running(self.path, broker):
            for frame in (read, read, read, read, login, submit, submit):
                self.assertEqual(self.exchange(frame, 503), provider._UNAVAILABLE[1])
            self.exchange(submit, None)
        self.assertEqual(broker.call_count, 8)

    @cost("tool")
    def test_command_proceeds_while_one_read_is_occupied(self):
        entered, release = Event(), Event()

        def broker(method, *args, **kwargs):
            if method == "GET":
                entered.set()
                release.wait(2)
                return provider._error(403, "withheld")
            return 204, b""

        with provider.running(self.path, broker), self.connect(request(), finish=False) as waiting:
            try:
                self.assertTrue(entered.wait(1))
                self.exchange(request(), 503)
                self.exchange(request("DELETE", "/session"), 204)
            finally:
                release.set()
            with waiting.makefile("rb") as reply:
                self.assertTrue(reply.read().startswith(b"HTTP/1.1 403 "))

    @cost("tool")
    def test_overlapping_socket_checks_each_see_the_private_directory(self):
        entered, release = Event(), Event()
        listdir = os.listdir

        def overlap(directory):
            if entered.is_set():
                return listdir(directory)
            # Hold the first scan after consuming the only entry, before
            # closing the iterator rewinds the directory position.
            with os.scandir(directory) as rows:
                first = next(rows)
                entered.set()
                release.wait(2)
                return [first.name, *(row.name for row in rows)]

        briefing = example("01-briefing")

        def broker(method, *args, **kwargs):
            return (200, briefing) if method == "GET" else (204, b"")

        with provider.running(self.path, broker), patch.object(provider.os, "listdir", overlap):
            with self.connect(request()) as read:
                try:
                    self.assertTrue(entered.wait(1))
                    self.exchange(request("DELETE", "/session"), 204)
                finally:
                    release.set()
                with read.makefile("rb") as reply:
                    raw = reply.read()
                self.assertTrue(raw.startswith(b"HTTP/1.1 200 "))
                self.assertEqual(raw.partition(b"\r\n\r\n")[2], briefing)

    @cost("tool")
    def test_a_late_command_finishes_once_without_a_response(self):
        clock = Mock()
        clock.monotonic.return_value = 100
        clock.time_ns.return_value = NOW * 1_000_000
        accepted = []

        def late(method, path, raw, **kwargs):
            accepted.append(raw)
            clock.monotonic.return_value = 103
            return 202, example("03-queued")

        body = example("02-refresh-selected")
        with patch.object(provider, "time", clock), provider.running(self.path, late):
            self.exchange(request("POST", "/refreshes", body), None)
        self.assertEqual(accepted, [body])

    @cost("tool")
    def test_replaced_folder_cannot_receive_the_reply_or_lose_a_file(self):
        moved = self.root / "moved"

        def replace(*args, **kwargs):
            self.path.parent.rename(moved)
            self.path.parent.mkdir(mode=0o700)
            self.path.write_bytes(b"replacement")
            return 200, example("01-briefing")

        with provider.running(self.path, replace):
            self.exchange(request(), None)
        self.assertEqual(self.path.read_bytes(), b"replacement")
        self.assertEqual(list(moved.iterdir()), [])

    def test_only_an_empty_private_real_directory_can_start(self):
        alias = self.root / "alias"
        alias.symlink_to(self.path.parent)
        for path in (alias / self.path.name, Path("relative"), self.path.parent / ("a" * 108)):
            with self.assertRaises(ValueError), provider.running(path, Mock()):
                self.fail()
        self.path.parent.chmod(0o755)
        with self.assertRaises(ValueError), provider.running(self.path, Mock()):
            self.fail()
        self.path.parent.chmod(0o700)
        self.path.touch()
        with self.assertRaises(ValueError), provider.running(self.path, Mock()):
            self.fail()
        self.assertTrue(self.path.is_file())
