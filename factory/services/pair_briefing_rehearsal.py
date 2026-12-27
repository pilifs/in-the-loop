"""Stand-alone, synthetic Pairs source. Only the inherited control pipes operate the scene."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import secrets
import signal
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

    def __init__(self, broker, pace=.45):
        self.broker = broker
        self.pace = pace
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
            if words in (["published"], ["published", "read"]):
                # What a session gets now, or nothing. A page can compute the same digest from the parsed document,
                # because the order of the keys doesn't count.
                app._allowed()
                doc = app.source.read(len(words) == 2)
                raw = json.dumps(doc, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")
                return f"published {doc['version']} {sha256(raw).hexdigest()}"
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


class Briefing:
    """The new part alone. It ends and comes back on the same private files while the board beside it goes on."""

    def __init__(self, home, path, policy):
        self.home, self.path, self.policy = home, path, policy
        self.pace, self.pump, self.parts = .45, None, None

    def start(self):
        if self.parts:
            raise ValueError("already on")
        with ExitStack() as parts:
            broker = Broker(self.home, Source(self.home), Journal(self.home), self.policy)
            parts.callback(broker.close)
            # A command can outlive its caller and its socket. Everything that writes to the ledger runs in this pool.
            # Leaving it waits for all of them, however long, so that no older answer replaces what a new broker wrote.
            pool = parts.enter_context(ThreadPoolExecutor())
            pump, stop = Pump(broker, self.pace), Event()
            pool.submit(pump.run, stop)
            parts.callback(stop.set)
            parts.enter_context(transport.running(
                self.path, lambda *request, **headers: pool.submit(broker.handle, *request, **headers).result()))
            self.pump, self.parts = pump, parts.pop_all()

    def stop(self):
        if not self.parts:
            raise ValueError("already off")
        parts, self.pace = self.parts, self.pump.pace
        self.parts = self.pump = None
        parts.close()

    def line(self, text):
        words = text.split()
        if words == ["restart"]:
            self.stop()
            self.start()
        elif words == ["briefing", "off"]:
            self.stop()
        elif words == ["briefing", "on"]:
            self.start()
        elif self.pump:
            return self.pump.line(text)
        else:
            raise ValueError("the briefing is off")
        return "ok"


def main():
    if len(sys.argv) != 1:
        return 2
    # Whoever ends this, also a client that is itself interrupted, leaves no private home behind.
    for name in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(name, signal.default_int_handler)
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
        scope = Source(home).create()["scope"]
        briefing = Briefing(home, new, Policy(secrets.token_hex(16)))
        with board(old) as old_scope:
            try:
                briefing.start()
                print(f"PAIRS_V2_SOCKET={old}\nPAIRS_V2_SCOPE={old_scope}\n"
                      f"PAIRS_BRIEFING_SOCKET={new}\nPAIRS_BRIEFING_SCOPE={scope}", flush=True)
                for line in sys.stdin:
                    try:
                        reply = briefing.line(line)
                    except Exception:
                        reply = "error invalid-control"
                    print(reply, flush=True)
            finally:
                if briefing.parts:
                    briefing.stop()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyboardInterrupt, BrokenPipeError):
        sys.exit(0)
    except Exception:
        sys.exit("briefing rehearsal unavailable")
