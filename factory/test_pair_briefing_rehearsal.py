"""Drive the disposable source through the same two sockets and control pipe as a rehearsal."""
from contextlib import closing
import os
from pathlib import Path
import secrets
import select
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import ROOT
from factory.contracts.pairs_briefing_v1 import check as wire
from factory.operational import pairs_wire
from factory.services import pair_briefing_rehearsal as rehearsal
sys.path.append(str(ROOT / "lib/tools"))
from child_processes import ends_with, until
from cost_tier import cost

# Check transitive imports and process launches during a real request as well
# as the static boundary. Never print a request, proof or interpreter input.
WATCH = """
import os, runpy, sys

def audit(event, args):
    if event == "import" and args[0].startswith(("factory.services.dispatch", "factory.commands.")):
        os._exit(90)
    if event == "subprocess.Popen":
        exe, argv = args[:2]
        if os.path.basename(exe) != "itl" or argv[1] != "work" or argv[2] not in ("init", "kinds", "ask", "apply"):
            os._exit(91)
    if event in ("os.system", "os.exec", "os.posix_spawn"):
        os._exit(92)

sys.addaudithook(audit)
runpy.run_module("factory.services.pair_briefing_rehearsal", run_name="__main__")
"""

class Rehearsal(unittest.TestCase):
    def request(self, path, route, session=None, data=None, status=200):
        board = route == "/v2/pairs"
        method = "GET" if data is None else "POST"
        headers = [f"{method} {route} HTTP/1.1", "host: pairs" if board else "host: pairs-briefing",
                   "accept: application/json", "accept-encoding: identity", "connection: close"]
        if session:
            headers.append("authorization: Bearer " + session)
        body = b""
        if data is not None:
            body = wire.encode(data)
            headers.extend(["origin: http://127.0.0.1:12345", "pairs-briefing: 1",
                            "content-type: application/json", f"content-length: {len(body)}"])
        with socket.socket(socket.AF_UNIX) as peer:
            peer.settimeout(2)
            peer.connect(str(path))
            peer.sendall(("\r\n".join(headers) + "\r\n\r\n").encode() + body)
            with peer.makefile("rb") as stream:
                head, separator, raw = stream.read(270336).partition(b"\r\n\r\n")
        self.assertTrue(separator and head.startswith(f"HTTP/1.1 {status} ".encode()))
        self.assertTrue(b"cache-control: no-store" in head.lower())
        if board:
            return pairs_wire.decode(raw)
        return wire.body(method, route, raw, status=status, now=time.time_ns() // 1_000_000)

    @cost("tool")
    def test_launch_pair_publish_and_stop(self):
        env = {k: os.environ[k] for k in ("PATH", "HOME", "TMPDIR") if k in os.environ}
        process = ends_with(self, subprocess.Popen(
            [sys.executable, "-B", "-c", WATCH], cwd=ROOT,
            env=dict(env, ITL_HOOKS="off"), start_new_session=True, stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL))
        os.set_blocking(process.stdout.fileno(), False)
        pending = bytearray()

        def lines(count, *, seconds):
            def ready():
                pending.extend(process.stdout.read1(2048) or b"")
                return pending.count(b"\n") >= count
            until(ready, process, seconds=seconds)
            *values, rest = pending.split(b"\n", count)
            pending[:] = rest
            return [value.decode("ascii") for value in values]

        try:
            # Creating the source, journal and both sockets can take over eight
            # seconds under load. Give all four settings one deadline.
            settings = dict(value.split("=", 1) for value in lines(4, seconds=12))
            board = Path(settings["PAIRS_V2_SOCKET"])
            path = Path(settings["PAIRS_BRIEFING_SOCKET"])
            home = path.parent.parent
            self.assertEqual(home.parent, Path.home() / ".cache/in-the-loop/tmp")
            self.assertTrue(board.parent.parent == home and board.parent != path.parent)
            self.assertTrue(self.request(board, "/v2/pairs")["scope"] == settings["PAIRS_V2_SCOPE"])
            process.stdin.write(b"code\n")
            process.stdin.flush()
            code, = lines(1, seconds=4)
            self.assertTrue(code.startswith("code "))
            session = self.request(path, wire.PATH + "/session", data=dict(proof=code[5:]))["session"]
            view = self.request(path, wire.PATH, session)
            self.assertTrue(view["scope"] == settings["PAIRS_BRIEFING_SCOPE"] != settings["PAIRS_V2_SCOPE"])
            intent = dict(schema="pairs.refresh/1", scope=view["scope"], epoch=view["epoch"], mode="all",
                          selectionRevision=view["selectionRevision"], requestId=secrets.token_hex(16), targets=[])
            route = wire.PATH + "/refreshes"
            queued = self.request(path, route, session, intent, 202)
            wire.match(view, intent, queued)

            next_poll = 0

            def finished():
                nonlocal next_poll
                if time.monotonic() < next_poll:
                    return False
                # Stay below the session's 120 reads per minute even if publication stalls.
                next_poll = time.monotonic() + .1
                rows = self.request(path, route, session)["requests"]
                return rows and rows[0]["state"] not in wire.ACTIVE and rows[0]

            receipt = until(finished, process, seconds=8)
            wire.follows(queued, receipt)
            self.assertTrue(receipt["state"] == "published")
        finally:
            process.send_signal(signal.SIGINT)
            self.assertEqual(process.wait(timeout=3), 0)
        self.assertFalse(home.exists())

    # guards: esc-0a18dc0070934efb9d62cadf3573a24d
    @cost("tool")
    def test_a_client_that_is_ended_itself_leaves_no_home_behind(self):
        env = {k: os.environ[k] for k in ("PATH", "HOME", "TMPDIR") if k in os.environ}
        command = [sys.executable, "-B", str(ROOT / "factory/services/pair_briefing_rehearsal.py")]
        started = [(name, ends_with(self, subprocess.Popen(command, env=env, start_new_session=True, text=True,
                                                           stdin=subprocess.PIPE, stdout=subprocess.PIPE)))
                   for name in (signal.SIGTERM, signal.SIGHUP)]
        for name, process in started:
            until(lambda: select.select([process.stdout], [], [], 0)[0], process, seconds=8)
            home = Path(process.stdout.readline().strip().split("=", 1)[1]).parent.parent
            self.assertTrue(home.is_dir())
            os.killpg(process.pid, name)
            self.assertEqual(process.wait(timeout=5), 0)
            self.assertFalse(home.exists())
            self.assertRaises(ProcessLookupError, os.killpg, process.pid, 0)

    @cost("tool")
    def test_briefing_restart_and_withdrawal_leave_the_same_board_serving(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="briefing-")))
        self.enterContext(patch.dict(os.environ, HOME=str(home)))
        board, briefing = home / "board/source.sock", home / "review/source.sock"
        for path in (board, briefing):
            path.parent.mkdir(mode=0o700)
        policy = rehearsal.Policy("script")
        rehearsal.Source(home).create()

        with rehearsal.board(board) as scope:
            node = board.lstat()
            initial = self.request(board, "/v2/pairs")
            self.assertEqual(initial["scope"], scope)

            def board_still_serves():
                current = self.request(board, "/v2/pairs")
                self.assertTrue(os.path.samestat(node, board.lstat()))
                self.assertTrue(wire.same(initial, current, ("scope", "epoch")))
                self.assertGreaterEqual(current["version"], initial["version"])
                if current["version"] == initial["version"]:
                    self.assertTrue(current == initial)

            previous = session = None
            for _ in range(2):
                source = rehearsal.Source(home)
                broker = rehearsal.Broker(home, source, rehearsal.Journal(home), policy)
                with closing(broker), rehearsal.transport.running(briefing, broker.handle):
                    if session:
                        self.request(briefing, wire.PATH, session, status=401)
                    paired = self.request(briefing, wire.PATH + "/session", data=dict(proof=broker.issue()))
                    session = paired["session"]
                    # Compare the exact publication used to answer this GET.
                    # An independent later read might already have advanced.
                    observed, read = [], source.read

                    def capture(read_only):
                        doc = read(read_only)
                        observed.append(wire.encode(doc))
                        return doc

                    with patch.object(source, "read", capture):
                        current = self.request(briefing, wire.PATH, session)
                    self.assertTrue(observed == [wire.encode(current)])
                    board_still_serves()
                    if previous:
                        wire.follows(previous, current)
                        self.assertGreater(current["version"], previous["version"])
                        broker.control("advisor", "paused")
                        self.assertFalse(self.request(briefing, wire.PATH, session)["canRefresh"])
                        broker.control("access", "withheld")
                        self.request(briefing, wire.PATH, session, status=403)
                        board_still_serves()
                    previous = current
                with socket.socket(socket.AF_UNIX) as peer, self.assertRaises(FileNotFoundError):
                    peer.connect(str(briefing))
                board_still_serves()
