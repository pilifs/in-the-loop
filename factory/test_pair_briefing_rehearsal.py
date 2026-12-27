"""Drive the disposable source through the same two sockets and control pipe as a rehearsal."""
import os
from pathlib import Path
import secrets
import signal
import socket
import subprocess
import sys
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import ROOT
from factory.contracts.pairs_briefing_v1 import check as wire
from factory.operational import pairs_wire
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

        def line():
            def ready():
                pending.extend(process.stdout.read1(2048) or b"")
                return b"\n" in pending
            until(ready, process, seconds=4)
            value, _, rest = pending.partition(b"\n")
            pending[:] = rest
            return value.decode("ascii")

        try:
            settings = dict(line().split("=", 1) for _ in range(4))
            board = Path(settings["PAIRS_V2_SOCKET"])
            path = Path(settings["PAIRS_BRIEFING_SOCKET"])
            home = path.parent.parent
            self.assertEqual(home.parent, Path.home() / ".cache/in-the-loop/tmp")
            self.assertTrue(board.parent.parent == home and board.parent != path.parent)
            self.assertTrue(self.request(board, "/v2/pairs")["scope"] == settings["PAIRS_V2_SCOPE"])
            process.stdin.write(b"code\n")
            process.stdin.flush()
            code = line()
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
                next_poll = time.monotonic() + .05
                rows = self.request(path, route, session)["requests"]
                return rows and rows[0]["state"] not in wire.ACTIVE and rows[0]

            receipt = until(finished, process, seconds=4)
            wire.follows(queued, receipt)
            self.assertTrue(receipt["state"] == "published")
        finally:
            process.send_signal(signal.SIGINT)
            self.assertEqual(process.wait(timeout=3), 0)
        self.assertFalse(home.exists())
