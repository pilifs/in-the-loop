"""The provider accepts only a guarded read, over a private socket in a temporary directory."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import socket
import stat
import sys
import tempfile
from threading import Event
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.services import pairs_provider as provider
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402


GET = (b"GET /v2/pairs HTTP/1.1\r\nhost: pairs\r\naccept: application/json\r\n"
       b"accept-encoding: identity\r\nconnection: close\r\n\r\n")
CURL = b"GET /v2/pairs HTTP/1.1\r\nAccept: */*\r\nHost: pairs\r\nUser-Agent: curl\r\n\r\n"
BOARD = json.dumps(dict(schema="pairs.board/2", policy="pairs-desk/2", state="complete",
                        scope="a"*32, epoch="b"*32, workPin="c"*32, writerPin="d"*32,
                        version=1, checkedAtMs=1800000090000, expiresAtMs=1800000150000, rounds=[], gaps=[],
                        limits=dict.fromkeys(("readiness", "approval", "clients", "watcher"), "unknown"))).encode()


class SocketFixture:
    """A private listener on self.path. Wait for bind without a probe request."""
    @contextmanager
    def running(self, read):
        stop, started = Event(), Event()
        listen = provider._listen

        @contextmanager
        def ready(path):
            with listen(path) as server:
                started.set()
                yield server

        with patch.object(provider, "_listen", ready), ThreadPoolExecutor(max_workers=1) as pool:
            service = pool.submit(provider.serve, self.path, read, stop)
            try:
                self.assertTrue(started.wait(2))
                yield
            finally:
                stop.set()
                self.totals = service.result(timeout=2)

    @contextmanager
    def connected(self, request):
        with socket.socket(socket.AF_UNIX) as peer:
            peer.settimeout(2)
            peer.connect(str(self.path))
            peer.sendall(request)
            yield peer

    def exchange(self, request=GET):
        with self.connected(request) as peer:
            with peer.makefile("rb") as stream:
                return stream.read()


class Provider(SocketFixture, unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.path = self.home / "board.sock"
        if len(os.fsencode(self.path)) <= 107:
            return

        # test_costs gives workers <own>/tmp and <own>/state. On managed runs
        # <own> alone takes 100 of the 107 address bytes. Reserve a short,
        # private sibling for each parallel worker inside that same run.
        scratch = self.home.parent
        state = os.environ.get("XDG_STATE_HOME")
        if not (os.environ.get("ITL_UNDER_TEST") == "1" and scratch.name == "tmp"
                and state and Path(state).resolve() == scratch.parent / "state"):
            self.fail("long socket path needs the test runner's private scratch")
        for slot in range(1000):
            self.home = scratch.parent / f"p{slot}"
            self.path = self.home / "s"
            self.assertLessEqual(len(os.fsencode(self.path)), 107, "socket address exceeds the Linux limit")
            try:
                self.home.mkdir(mode=0o700)
            except FileExistsError:
                continue
            self.addCleanup(shutil.rmtree, self.home)
            return
        self.fail("no free socket directory in test scratch")

    def expect(self, request, status, body):
        head = (f"HTTP/1.1 {status}\r\nContent-Type: application/json\r\n"
                f"Content-Length: {len(body)}\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n")
        self.assertEqual(self.exchange(request), head.encode() + body)

    @cost("tool")
    def test_one_fresh_guard_per_read_and_no_details_in_either_failure(self):
        refused = b'{"schema":"pairs.board/2","state":"withheld"}'
        unavailable = b'{"schema":"pairs.board/2","state":"unavailable"}'
        read = Mock(side_effect=[(200, BOARD), (403, BOARD), OSError("private"), (503, b"private"),
                                 (200, b"!" * 262145), (200, BOARD)])
        with self.running(read):
            self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
            self.expect(GET, "200 OK", BOARD)
            self.expect(GET, "403 Forbidden", refused)
            self.expect(GET, "403 Forbidden", refused)
            self.expect(GET, "503 Service Unavailable", unavailable)
            self.expect(GET, "503 Service Unavailable", unavailable)
            self.expect(CURL, "200 OK", BOARD)
        self.assertEqual(read.call_count, 6)
        self.assertEqual([self.totals[k] for k in ("ok", "withheld", "unavailable")], [2, 2, 2])
        self.assertTrue(all(type(n) is int for n in self.totals.values()))
        self.assertGreaterEqual(self.totals["totalUs"], self.totals["maxUs"])
        self.assertFalse(self.path.exists())

    def test_only_the_guarded_reading_reply_signals_progress(self):
        from factory.operational import pairs_read

        for result in (pairs_read.READING, pairs_read.UNAVAILABLE, pairs_read.WITHHELD):
            with self.subTest(status=result[0]), patch.object(provider, "_request", return_value=True):
                client = Mock()
                client.getsockopt.return_value = provider._PEER.pack(1, os.geteuid(), 0)
                status, body = provider._answer(client, lambda: result, 0)
                provider._send(client, status, body)
                head, raw = client.sendall.call_args.args[0].split(b"\r\n\r\n")
                self.assertEqual(b"Pairs-Progress: reading" in head, result is pairs_read.READING)
                self.assertEqual(raw, result[1])
                self.assertTrue(head.startswith(f"HTTP/1.1 {int(result[0])} ".encode()))

    @cost("tool")
    def test_only_one_bodyless_request_reaches_the_reader(self):
        read = Mock(return_value=(200, BOARD))
        header = b"GET /v2/pairs HTTP/1.1\r\nHost: pairs\r\n"
        invalid = [GET.replace(b"GET", b"POST"), GET.replace(b"/v2/pairs", b"/"), GET.replace(b"/v2/", b"/v1/"),
                   GET.replace(b"pairs HTTP", b"pairs? HTTP"), GET.replace(b"1.1", b"1.0"),
                   GET.replace(b"host: pairs", b"host: elsewhere"), GET + GET, GET + b"x",
                   header + b"Content-Length: 1\r\n\r\nx", header + b"Transfer-Encoding: chunked\r\n\r\n0\r\n\r\n",
                   header + b"Host: pairs\r\n\r\n", header + b"Content-Length : 1\r\n\r\n",
                   header + b" Content-Length: 1\r\n\r\n", header + b"x: \x00\r\n\r\n", b"x" * 8192]
        with self.running(read):
            for request in invalid:
                with self.subTest(request=request[:25]):
                    self.expect(request, "503 Service Unavailable", provider._UNAVAILABLE)
            read.assert_not_called()
            self.expect(header + b"cOnTeNt-LeNgTh:\t0\r\n\r\n", "200 OK", BOARD)

    def test_unknown_or_different_peer_never_reaches_the_reader(self):
        read, client = Mock(), Mock()
        client.getsockopt.side_effect = [provider._PEER.pack(1, os.geteuid() + 1, 1), OSError("private")]
        for _ in range(2):
            self.assertEqual(provider._answer(client, read, 0), (403, provider._REFUSED))
        read.assert_not_called()

    @cost("tool")
    def test_dropped_or_slow_connections_do_not_hold_other_readers(self):
        big = BOARD.ljust(262144)
        began = Event()

        def read():
            began.set()
            return 200, big

        with self.running(read):
            with self.connected(GET[:5]), self.connected(GET):
                self.assertTrue(began.wait(1))
                with ThreadPoolExecutor(max_workers=4) as readers:
                    for response in readers.map(self.exchange, [GET] * 4):
                        self.assertEqual(response.partition(b"\r\n\r\n")[2], big)
            self.expect(GET, "200 OK", big)

    @cost("tool")
    def test_saturation_returns_a_bounded_refusal_without_starting_another_read(self):
        began, finish = Event(), Event()

        def read():
            began.set()
            finish.wait(2)
            return 200, BOARD

        with patch.object(provider, "_CLIENTS", 1), self.running(read), ThreadPoolExecutor(1) as reader:
            first = reader.submit(self.exchange)
            try:
                self.assertTrue(began.wait(1))
                self.expect(GET, "503 Service Unavailable", provider._UNAVAILABLE)
            finally:
                finish.set()
            self.assertEqual(first.result().partition(b"\r\n\r\n")[2], BOARD)

    @cost("tool")
    def test_refuse_unsafe_paths_and_leave_other_files_and_listeners_in_place(self):
        def refuse(path):
            stop = Event()
            stop.set()
            with self.assertRaisesRegex(ValueError, "^pairs-socket-unavailable$"):
                provider.serve(path, Mock(), stop)

        refuse(Path("relative.sock"))
        refuse(self.home / ("x" * 108))
        self.home.chmod(0o755)
        refuse(self.path)
        self.home.chmod(0o700)
        self.path.write_bytes(b"keep")
        refuse(self.path)
        self.assertEqual(self.path.read_bytes(), b"keep")
        self.path.unlink()
        self.path.symlink_to(self.home / "elsewhere")
        refuse(self.path)
        self.assertTrue(self.path.is_symlink())
        self.path.unlink()
        with socket.socket(socket.AF_UNIX) as other:
            other.bind(str(self.path))
            other.listen()
            refuse(self.path)
            self.assertTrue(self.path.is_socket())
        refuse(self.path)  # Even a refused connection cannot identify an unrelated socket as ours.
        self.assertTrue(self.path.is_socket())

    # guards: esc-a6ef8031f18e422e9b370bf9aab58e9f
    @cost("tool")
    def test_restart_recognizes_own_crash_and_never_unlinks_a_replacement(self):
        mark = self.home / provider._MARK
        with socket.socket(socket.AF_UNIX) as old:
            # Use the service's directory-relative address. The private marker can
            # exceed the socket path limit even when the public address fits.
            directory = os.open(self.home, os.O_DIRECTORY | os.O_RDONLY)
            try:
                old.bind(f"/proc/self/fd/{directory}/{provider._MARK}")
            finally:
                os.close(directory)
            old.listen()
            os.link(mark, self.path)
        with self.running(lambda: (200, BOARD)):
            self.expect(GET, "200 OK", BOARD)
            stopped = Event()
            stopped.set()
            with self.assertRaises(ValueError):
                provider.serve(self.path, Mock(), stopped)
            self.path.unlink()
            self.path.write_bytes(b"replacement")
        self.assertEqual(self.path.read_bytes(), b"replacement")
        self.assertFalse(mark.exists())


if __name__ == "__main__":
    unittest.main()
