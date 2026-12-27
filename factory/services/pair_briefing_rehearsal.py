"""Stand-alone, synthetic Pairs source. Only the inherited control pipes operate the scene."""
from __future__ import annotations

from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import secrets
import socket
import sys
import tempfile
from threading import Event, Thread
import time

if __name__ == "__main__" and not __package__:
    sys.path[0] = str(Path(__file__).resolve().parents[2])

from factory import ROOT
from factory.contracts.pairs_briefing_v1 import check as wire
from factory.operational import pairs_wire
from factory.rules.pair_briefing_script import review
from factory.services import pairs_provider, pair_briefing_provider as transport
from factory.services.pair_briefing_journal import Journal
from factory.services.pair_briefing_requests import Broker, Policy, FAULTS
from factory.services.pair_briefing_source import Source, now_ms


@contextmanager
def board(path):
    """Independent v2 control using its existing GET-only handler on a fresh socket."""
    scene = json.loads((ROOT / "factory/contracts/pairs_board_v2/examples/01-open.json").read_bytes())
    scene.update(scope=secrets.token_hex(16), epoch=secrets.token_hex(16))
    start = now_ms()
    stop = Event()

    def read():
        # The publication clock is independent of the number of readers.
        step = max(0, (now_ms() - start) // 15_000)
        at = start + step * 15_000
        return 200, pairs_wire.encode(dict(scene, checkedAtMs=at, expiresAtMs=at+60_000, version=step+1))

    def serve(server, stable):
        while not stop.is_set():
            try:
                client, _ = server.accept()
            except TimeoutError:
                continue
            try:
                with client:
                    if stable():
                        status, raw = pairs_provider._answer(client, read, time.monotonic())
                        client.settimeout(.5)
                        pairs_provider._send(client, status, raw)
            except (OSError, ValueError):
                pass

    with transport._listener(path) as (server, stable):
        thread = Thread(target=serve, args=(server, stable), daemon=True)
        thread.start()
        try:
            yield scene["scope"]
        finally:
            stop.set()
            thread.join(2)


class Pump:
    """The supervisor has the lease. The scripted interpreter receives only immutable bytes."""

    def __init__(self, broker):
        self.broker = broker
        self.pace = .45
        self.late = None
        self.pending = None
        self.next_check = time.monotonic() + 15

    def advance(self):
        app = self.broker
        ready = None
        with app.lock:
            mode = app.data["mode"]
            try:
                app.tick()
            finally:
                if time.monotonic() >= self.next_check:
                    app.source.recover()
                    self.next_check = time.monotonic() + 15
            if self.pending:
                task, due = self.pending
                active = app._active()
                if not active or active["uid"] != task.uid or active["stage"] != "reviewing":
                    self.pending = None
                elif time.monotonic() >= due and mode in ("ready", "failing"):
                    ready = task
                    self.pending = None
                else:
                    return
            if not self.pending and app._active() and app._active()["stage"] in ("queued", "claiming"):
                taken = app.take(app.policy.interpreter)
                if taken:
                    self.pending = (taken, time.monotonic() + self.pace)
                    if self.late:
                        target, self.late = self.late, None
                        app.control("report", target)
                return
        if ready is not None:
            app.submit(ready, b"" if mode == "failing" else review(ready.packet))

    def run(self, stop):
        while not stop.wait(.05):
            try:
                self.advance()
            except FAULTS:
                # A transient outage must not silently destroy a durable admission.
                stop.wait(.25)

    def line(self, text):
        words = text.split()
        app = self.broker
        if words in (["code"], ["code", "read"]):
            return "code " + app.issue(read_only=len(words) == 2)
        with app.lock:
            if len(words) == 2 and words[0] == "pace":
                pace = float(words[1])
                if not math.isfinite(pace) or pace < 0:
                    raise ValueError("invalid pace")
                self.pace = max(.05, min(3, pace / 1000 if pace > 10 else pace))
            elif len(words) == 2 and words[0] == "late":
                if not any(r["id"] == words[1] and r["type"] == "pair" for r in app.source.read()["subjects"]):
                    raise ValueError("unknown subject")
                self.late = words[1]
            elif len(words) == 2 and words[0] in ("advisor", "access", "report", "replace"):
                app.control(*words)
            elif len(words) == 1 and words[0] in ("rebuild", "revoke", "group", "lose"):
                app.control(words[0])
            elif len(words) == 1 and words[0] in ("ready", "offline", "paused", "failing"):
                app.control("advisor", words[0])
            elif len(words) == 1 and words[0] in ("open", "withheld", "down"):
                app.control("access", words[0])
            else:
                raise ValueError("unknown control")
        return "ok"


def main():
    if len(sys.argv) != 1:
        return 2
    base = Path.home() / ".cache/in-the-loop/tmp"
    base.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.TemporaryDirectory(prefix="briefing-", dir=base) as folder:
        home = Path(folder)
        os.environ.update(HOME=folder, ITL_HOOKS="off", TMPDIR=folder)
        for area in ("STATE", "DATA", "CACHE", "CONFIG"):
            os.environ[f"XDG_{area}_HOME"] = str(home / area.lower())
        old, new = home / "board/source.sock", home / "review/source.sock"
        for path in (old, new):
            path.parent.mkdir(mode=0o700)
        source = Source(home)
        scope = source.create()["scope"]
        broker = Broker(home, source, Journal(home), Policy(secrets.token_hex(16)))
        stop = Event()
        pump = Pump(broker)
        worker = Thread(target=pump.run, args=(stop,), daemon=True)
        try:
            with board(old) as old_scope, transport.running(new, broker.handle):
                worker.start()
                print(f"PAIRS_V2_SOCKET={old}\nPAIRS_V2_SCOPE={old_scope}\n"
                      f"PAIRS_BRIEFING_SOCKET={new}\nPAIRS_BRIEFING_SCOPE={scope}", flush=True)
                for line in sys.stdin:
                    try:
                        reply = pump.line(line)
                    except Exception:
                        reply = "error invalid-control"
                    print(reply, flush=True)
        finally:
            stop.set()
            if worker.ident is not None:
                worker.join(3)
            broker.close()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyboardInterrupt, BrokenPipeError):
        sys.exit(0)
    except Exception:
        sys.exit("briefing rehearsal unavailable")
