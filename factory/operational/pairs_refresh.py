"""The sole SQLite writer asks one isolated reader for a bounded observation at a time."""
import os
import select
import signal
import sqlite3
import subprocess
import sys
import time

from factory import ROOT
from factory.operational import database, pairs, pairs_checkpoint, pairs_policy as policy, pairs_wire

PERIOD = 15
BUDGET = 10
LATE = 25  # A finished reading may wait for a busy ingester. 35 of its 60 seconds are left then.
RETRY = 2
FAILED = (OSError, ValueError, TypeError, KeyError, RecursionError, sqlite3.Error, policy.Denied, subprocess.SubprocessError)


class Refresh:
    def __init__(self, root, cfg, repo):
        self.root, self.cfg, self.repo = root, cfg, repo
        self.child = self.buffer = None
        self.checkpoint = None
        self.reading = False
        self.pending = False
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
        if self.child:
            self.child.stdin.close()
            self.child.stdout.close()
        if self.buffer:
            self.buffer.close()
        if self.checkpoint:
            self.checkpoint.file.close()
            self.checkpoint = None
        self.child = self.buffer = None
        self.pending = False

    def wait_time(self, interval):
        return min(interval, 0.2 if self.pending else max(0, self.due - time.monotonic()))

    def between_events(self, db, check):
        """Preserve every code check. Poll the reader at the usual cadence between transactions."""
        next_poll = time.monotonic() + self.wait_time(PERIOD)

        def progress(**how):
            nonlocal next_poll
            check(**how)
            now = time.monotonic()
            if now >= next_poll and not db.in_transaction:
                self.tick(db, check=check)
                next_poll = now + self.wait_time(PERIOD)

        return progress

    def start(self, db):
        self.reading = False
        self.start_time = time.monotonic()
        self.due = self.start_time + PERIOD
        self.checked = pairs.now()
        database.enable_pairs(db)
        self.instance = database.instance(db)
        self.access = policy.permit(self.root, self.cfg)
        pairs.require(self.repo == self.access.writer)
        self.epoch, self.serial = pairs.next_version(db, self.cfg, self.access)
        identity = self.access.stamp, self.epoch, self.instance
        if self.child and (self.identity != identity or self.child.poll() is not None):
            self.close()
        if not self.child:
            self.identity = identity
            self.checkpoint = pairs_checkpoint.Checkpoint(db, self.cfg, self.access)
            if self.checkpoint.reading or not self.checkpoint.count:
                pairs.starting(db, self.cfg, self.access)
            self.buffer = os.fdopen(os.memfd_create("pairs-board"), "w+b")
            fd = self.buffer.fileno()
            self.child = subprocess.Popen(
                [sys.executable, "-B", "-m", "factory.operational.pairs_capture", str(self.root),
                 self.access.stamp, self.epoch, str(self.checkpoint.fd), str(fd)],
                cwd=ROOT, pass_fds=(self.checkpoint.fd, fd), start_new_session=True,
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0, stderr=subprocess.DEVNULL)
        # A short line out, one byte back. Even a maximum-sized board can
        # finish in anonymous memory while the writer is busy elsewhere.
        self.pending = True
        request = f"{self.serial} {self.checked} {self.start_time + BUDGET}\n".encode()
        pairs.require(self.child.stdin.write(request) == len(request))

    def ready(self, once):
        poll = select.poll()
        poll.register(self.child.stdout, select.POLLIN)
        remaining = max(0, self.start_time + BUDGET - time.monotonic())
        if poll.poll(remaining * 1000 if once else 0):
            response = self.child.stdout.read(1)
            self.reading = response == b"~"
            pairs.require(self.reading or response == b"+" and self.child.poll() is None)
            return True
        pairs.require(not once and time.monotonic() < self.start_time + BUDGET)
        return False

    def tick(self, db, *, once=False, check=lambda: None):
        if not self.pending and self.due > time.monotonic():
            return
        try:
            if not self.pending:
                self.start(db)
            if not self.ready(once):
                return
            payload = os.pread(self.buffer.fileno(), pairs_wire.MAX_BYTES+1, 0)
            if self.reading:
                pairs.require(not payload)
                doc = None
            else:
                doc = pairs_wire.decode(payload)
                pairs.require((self.epoch, self.serial, self.checked) == (doc["epoch"], doc["version"], doc["checkedAtMs"]))
            update = self.checkpoint.update(doc) if self.checkpoint else None
            check()
            pairs.require(policy.permit(self.root, self.cfg) == self.access)
            elapsed = time.monotonic() - self.start_time
            now = pairs.now()
            pairs.require(elapsed < LATE and abs(elapsed*1000 - (now-self.checked)) < 1000 and self.checked <= now)
            if self.reading:
                pairs.reading(db, self.cfg, self.access, self.instance, self.epoch, self.serial, update)
                self.close()
                self.state, self.retry, self.due = "reading", True, time.monotonic()
                return
            pairs.require(now < doc["expiresAtMs"])
            pairs.publish(db, self.cfg, self.access, self.instance, payload, checkpoint=update)
            self.pending = False
            self.state, self.retry = "published", True
        except (database.Error, *FAILED) as error:
            if self.pending and self.retry:  # Sources move. Look again soon, once, then at the usual pace.
                self.due, self.retry = min(self.due, time.monotonic() + RETRY), False
            self.close()
            if isinstance(error, database.Error) and str(error) == "restart-required":
                raise
            self.state = "unavailable"
            try:
                pairs.failed(db, self.cfg)
            except FAILED:
                pass  # An unusable database cannot give a verified answer.
