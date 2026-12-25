"""The sole SQLite writer polls one disposable, deadline-limited source reader."""
import os
import signal
import sqlite3
import subprocess
import sys
import time

from factory import ROOT
from . import database, pairs, pairs_policy as policy, pairs_wire

PERIOD = 15
BUDGET = 10
LATE = 25  # A finished reading may wait for a busy ingester. 35 of its 60 seconds are left then.
RETRY = 2
FAILED = (OSError, ValueError, TypeError, KeyError, RecursionError, sqlite3.Error, policy.Denied, subprocess.SubprocessError)


class Refresh:
    def __init__(self, root, cfg, repo):
        self.root, self.cfg, self.repo = root, cfg, repo
        self.child = self.buffer = None
        self.due = 0
        self.state = None
        self.retry = True

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        if self.child and self.child.poll() is None:
            try:
                os.killpg(self.child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            self.child.wait()
        if self.buffer:
            self.buffer.close()
        self.child = self.buffer = None

    def wait_time(self, interval):
        return min(interval, 0.2 if self.child else max(0, self.due - time.monotonic()))

    def start(self, db):
        self.start_time = time.monotonic()
        self.due = self.start_time + PERIOD
        self.checked = pairs.now()
        database.enable_pairs(db)
        self.instance = database.instance(db)
        self.access = policy.permit(self.root, self.cfg)
        pairs.require(self.repo == self.access.writer)
        self.epoch, self.serial = pairs.next_version(db, self.cfg, self.access)
        # No pipe can fill while the writer is busy. Only the validated response
        # travels back, in anonymous memory, and every descriptor closes on exit.
        self.buffer = os.fdopen(os.memfd_create("pairs-board"), "w+b")
        self.child = subprocess.Popen(
            [sys.executable, "-B", "-m", "factory.operational.pairs_capture", str(self.root),
             self.access.stamp, self.epoch, str(self.serial), str(self.checked)],
            cwd=ROOT, stdin=subprocess.DEVNULL, stdout=self.buffer, stderr=subprocess.DEVNULL, start_new_session=True)

    def tick(self, db, *, once=False, check=lambda: None):
        if not self.child and self.due > time.monotonic():
            return
        try:
            if not self.child:
                self.start(db)
            if once:
                self.child.wait(timeout=BUDGET)
            if self.child.poll() is None and time.monotonic() - self.start_time < BUDGET:
                return
            pairs.require(self.child.returncode == 0)
            payload = os.pread(self.buffer.fileno(), pairs_wire.MAX_BYTES+1, 0)
            doc = pairs_wire.decode(payload)
            pairs.require((self.epoch, self.serial, self.checked) == (doc["epoch"], doc["version"], doc["checkedAtMs"]))
            check()
            pairs.require(policy.permit(self.root, self.cfg) == self.access)
            elapsed = time.monotonic() - self.start_time
            now = pairs.now()
            pairs.require(elapsed < LATE and abs(elapsed*1000 - (now-self.checked)) < 1000
                          and self.checked <= now < doc["expiresAtMs"])
            pairs.publish(db, self.cfg, self.access, self.instance, payload)
            self.state, self.retry = "published", True
        except (database.Error, *FAILED) as error:
            if self.child and self.retry:  # Sources move. Look again soon, once, then at the usual pace.
                self.due, self.retry = min(self.due, time.monotonic() + RETRY), False
            self.close()
            if isinstance(error, database.Error) and str(error) == "restart-required":
                raise
            self.state = "unavailable"
            try:
                pairs.failed(db, self.cfg)
            except FAILED:
                pass  # An unusable database cannot give a verified answer.
        self.close()
