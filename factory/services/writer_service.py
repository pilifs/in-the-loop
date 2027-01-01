"""One maintenance owner. Verify the loaded code before taking another unit of work."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import os
import contextlib
import threading
from pathlib import Path
import sqlite3
import subprocess
import sys
import time

from factory.base import layout
from factory.base.problem import shown
from factory.landing.commit_writer import Authority, LINE, WriterError, key
from git_objects import git_blob_id
from factory.landing import writer_maintenance as control

CARRY = "ITL_MAINTENANCE_HANDOVER"
TRIED = "ITL_MAINTENANCE_TRIED"
# A handover (`--handover`) compares the old code's answer over this list with the new code's. All of factory/ is on it.
# So are the folders where the restructure puts their files, before any moves: the two answers have to agree over a move too.
# Of the project folders only the two with code are here. The third (its verification/) holds evidence by the ten thousand files,
# so a tool that goes there needs its own row.
FOLDERS = ("llm-dlc/tools", "jobs", "factory", "verification/layout.py", "verification/capture.py", *layout.BUILD_ENTRIES,
           "build/jobs", "build/landing", "build/libs", "build/observability", "build/orchestration", "build/publication",
           "build/commands", "planning/briefs", "planning/intake",
           "projects/java-proof-workflow/workflow", "projects/java-proof-workflow/workloads",
           *(layout.planned(path) for path in layout.CHECKS))    # the other checks are no code of this service
SCHEMA = "maintenance-health/v1"
REQUIRED = {"jobs/pipeline.py", "factory/older/sync.py", "factory/older/sync_commands/writer.py", "factory/services/writer_service.py",
            "factory/briefs/writer_upcoming.py", "factory/briefs/queue_keeping.py",
            "factory/landing/writer_effects.py", "factory/landing/writer_maintenance.py", "llm-dlc/tools/sync.py", "llm-dlc/tools/writer_service.py",
            "llm-dlc/tools/writer_reviews.py"}


def source(path):
    return (path.endswith((".py", ".sh", "/queue.schema.json")) and not Path(path).name.startswith("test_")
            and "/fixtures/" not in path)


def code(authority):
    """Compare path, executable bit and blob for all service modules, including new imports."""
    revision = authority.ref(LINE)
    if not revision:
        raise WriterError("maintenance has no admitted implementation")
    listed = authority.call("ls-tree", "-rz", revision, "--", *FOLDERS)
    admitted = {}
    for entry in filter(None, listed.split(b"\0")):
        meta, path = entry.decode().split("\t", 1)
        if source(path):
            mode, _, sha = meta.split()
            admitted[path] = [mode, sha]
    actual = {}
    for folder in FOLDERS:
        base = authority.root / folder
        for path in (base.rglob("*") if base.is_dir() else [base]):
            name = path.relative_to(authority.root).as_posix()
            if source(name) and path.exists():
                if path.is_symlink() or not path.is_file():
                    raise WriterError("indirect maintenance module")
                actual[name] = ["100755" if path.stat().st_mode & 0o100 else "100644",
                                git_blob_id(path.read_bytes(), len(revision))]
    if any(admitted.keys().isdisjoint(layout.places(path)) for path in REQUIRED):
        raise WriterError("incomplete admitted maintenance code")
    return key(actual), key(admitted)


def compatible(authority):
    mode = authority.mode()
    if mode.get("version") != 1:
        return False
    with control.Ledger(authority.directory / "events.sqlite", readonly=True) as ledger:
        # Test the installed schema with read-only queries. No migration at handover.
        ledger.db.execute("SELECT token, expiry, tries, detail, due FROM deliveries LIMIT 0")
        ledger.selected(control.SCOPE)
        ledger.cursor()
    return True


def restart_reason(authority, loaded):
    try:
        actual, admitted = code(authority)
        if actual != admitted:
            return "dirty-or-unrefreshed", admitted
        if not compatible(authority):
            return "incompatible-writer", admitted
        return ("new-code" if loaded != admitted else None), admitted
    except (ValueError, OSError, sqlite3.Error):
        return "implementation-unavailable", None


def handover(authority, expected, argv, environ, *, attempted=(), run=subprocess.run, replace=os.execve):
    """Attempt each admitted implementation once across the whole chain of replacements."""
    prior = set(environ.get(TRIED, "").split()).union(attempted)
    if CARRY in environ:
        prior.add(environ[CARRY])
    if expected in prior:
        return "restart-limit"
    mode = authority.mode()
    if mode["mode"] != "active":
        return "writer-paused"
    root = authority.root
    candidate = root / "llm-dlc/tools/writer_service.py"
    try:
        checked = run([sys.executable, "-B", str(candidate), "--preflight", expected],
                      cwd=root, stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
        if checked.returncode or checked.stdout.strip() != expected.encode():
            return "preflight-failed"
        with authority.lock():
            if authority.mode() != mode or restart_reason(authority, expected) != (None, expected):
                return "handover-inputs-changed"
            # Keep the previous startup check intact. Carry failed attempts
            # too, so a later successful exec cannot reopen a bad version.
            replace(sys.executable, [sys.executable, "-B", *argv],
                    {**environ, CARRY: expected, TRIED: " ".join(sorted(prior))})
        return "exec-failed"
    except (OSError, subprocess.SubprocessError, ValueError):
        return "preflight-failed"


class Service:
    def __init__(self, authority, interval, *, clock=time.time, auto=False):
        self.authority, self.interval, self.clock = authority, interval, clock
        self.auto = auto
        self.attempted = {}
        try:
            self.loaded = code(authority)[0]
        except (WriterError, OSError):
            self.loaded = None
        self.report = {"schema": SCHEMA, "interval": interval, "loaded": self.loaded,
                       "lastSuccess": None, "recent": [], "state": "active"}
        self.next_scan, self.signal, self.worker, self.lease = 0, None, None, None

    def heartbeat(self, **fields):
        from factory.briefs import writer_upcoming
        now = self.clock()
        self.report.update(heartbeat=now, upcoming=writer_upcoming.health(self.authority, now), **fields)
        control.write(self.authority.directory / control.HEALTH, self.report)

    def follow(self):
        """Which delivery the pass is at, and since when. Read beside the pass, so that a step that hangs shows too."""
        from factory.landing import writer_effects
        names = writer_effects.MAINTENANCE_CONSUMERS
        with control.Ledger(self.authority.directory / "events.sqlite", readonly=True) as ledger:
            row = ledger.db.execute(f"""SELECT consumer, token FROM deliveries WHERE state='leased' AND expiry>?
                AND consumer IN ({','.join('?' * len(names))}) ORDER BY expiry DESC LIMIT 1""", (self.clock(), *names)).fetchone()
        consumer, lease = row or (None, None)
        if lease != self.lease:
            self.lease = lease
            self.report["step"] = {"consumer": consumer, "since": self.clock()}

    def observe(self, receipts):
        stamp = self.clock()
        self.report["recent"] = (self.report["recent"] + [
            {"consumer": r["consumer"], "state": r["state"], "at": stamp,
             "seconds": r.get("seconds"), "reason": r.get("reasonCode")} for r in receipts])[-64:]

    def transfers(self):
        """Even a paused owner can count outstanding work without taking a lease."""
        try:
            with control.Ledger(self.authority.directory / "events.sqlite", readonly=True) as ledger:
                ledger.db.execute("PRAGMA busy_timeout=0")
                rows = ledger.db.execute("""SELECT state, count(*) FROM deliveries
                    WHERE consumer='private-transfer' AND state IN ('pending','retry','leased') GROUP BY state""")
                self.report["privateTransfers"] = dict(rows)
        except (OSError, ValueError, sqlite3.Error, WriterError):
            self.report["privateTransfers"] = None

    def attention(self):
        """Periodic counters query over the due index, never an examination of job history."""
        from factory.landing import writer_effects
        from factory.briefs import writer_polls
        with control.Ledger(self.authority.directory / "events.sqlite", readonly=True) as ledger:
            now = self.clock()
            self.report["polling"] = writer_polls.mode(ledger)["authority"]
            rows = ledger.db.execute("""SELECT consumer, count(*), min(CASE WHEN state='leased'
                THEN expiry WHEN due=0 THEN created ELSE due END) FROM deliveries
                WHERE ((state IN ('pending','retry') AND due<=?) OR (state='leased' AND expiry<=?))
                GROUP BY consumer""", (now, now))
            self.report["eligible"] = {c: {"count": n, "oldestSeconds": max(0, now - age)}
                                       for c, n, age in rows if c in writer_effects.CONSUMERS}

    def _verify(self, grant):
        start = time.monotonic()
        try:
            return {**control.tend(self.authority, grant, lambda: not restart_reason(self.authority, self.loaded)[0]),
                    "seconds": round(time.monotonic() - start, 4)}
        except Exception:
            # The keeper retains recovery details. Never copy worker output into health.
            return {"state": "keeper-unavailable"}

    def schedule(self, pool, grant, once):
        from factory.briefs import writer_upcoming
        if self.worker:
            if not self.worker.done():
                return
            self.report["keeper"] = self.worker.result()
            if deadline := self.report["keeper"].get("nextDue"):
                self.next_scan = min(self.next_scan, time.monotonic() + deadline - self.clock())
            self.worker = None
        if grant["verification"] == "watcher":
            self.report["keeper"] = {"state": "watcher"}
            return
        signal = (grant["generation"], self.authority.ref(LINE), writer_upcoming.jobs_signal(self.authority.root))
        now = time.monotonic()
        if not once and self.signal == signal and now < self.next_scan:
            return
        self.signal = signal
        self.next_scan = now + max(self.interval, 60)
        if once:
            self.report["keeper"] = self._verify(grant)
        else:
            self.worker = pool.submit(self._verify, grant)
            self.report["keeper"] = {"state": "observing"}

    @contextlib.contextmanager
    def during_pass(self, pool, once):
        # An upload can consume a whole lease interval. Continue to observe
        # and tend the verification spool independently of its reply.
        from factory.briefs import writer_upcoming

        stopped = threading.Event()

        def pulse():
            while not stopped.wait(self.interval):
                try:
                    reason, _ = restart_reason(self.authority, self.loaded)
                    if not reason:
                        self.schedule(pool, control.selected(self.authority), False)
                        writer_upcoming.refresh(self.authority)
                    with contextlib.suppress(ValueError, OSError, sqlite3.Error):
                        self.follow()  # a busy ledger must not cost the sign of life
                    self.heartbeat(restart=reason)
                except (ValueError, OSError, sqlite3.Error):
                    self.report["observer"] = "unavailable"

        if once:
            yield
            return
        thread = threading.Thread(target=pulse, name="maintenance-pulse", daemon=True)
        thread.start()
        try:
            yield
        finally:
            stopped.set()
            thread.join()

    @staticmethod
    def _record_history(root, cli, queue_cache=None):
        # The observer owns no writer connection, lease or verification work.
        try:
            if not Path(cli).is_absolute():
                raise ValueError("absolute observer executable required")
            import writer_observe
            result = writer_observe.observe(Authority(root), writer_observe.Events(root, cli, timeout=15),
                                            queue=queue_cache is not None, queue_cache=queue_cache)
            summary = {k: result[k] for k in ("scan", "through", "records", "added", "journalPending")}
            if "queue" in result:
                q = result["queue"]
                summary["queue"] = ({k: q[k] for k in ("gap", "reason", "where") if k in q} if "gap" in q else
                                    dict(added=q["added"], checked=q["checked"], skipped=q["skipped"],
                                         gaps=len(q["gaps"]), cached=q.get("cached", False)))
            return summary
        except Exception as exc:
            return shown(exc)

    def _sample(self, cli, queue_cache):
        return self._record_history(self.authority.root, cli, queue_cache), self.clock()

    def recorded(self, answer, at, log):
        """The next recording, half a minute later, replaces this answer. The last failure stays beside it with its time
        and with the part that failed, and one line of the log keeps it for good. A failure that goes on is told once."""
        failed, before = (next(({"part": name, **part} for name, part in (("history", said), ("queue history", said.get("queue") or {}))
                                if "gap" in part), None) for said in (answer, self.report.get("itl") or {}))
        self.report["itl"] = answer
        if failed:
            self.report["itlLastGap"] = {**failed, "at": at}
            if failed != before:
                part, *why = failed.values()
                log(f"{part} not recorded: {', '.join(why)}")

    def run(self, services, argv, *, once, log):
        from factory.briefs import queue_state
        from factory.landing import writer_effects
        from factory.briefs import writer_upcoming

        auth = self.authority
        if queue_state.watcher_root(auth.root) != auth.root.resolve():
            raise WriterError("maintenance runs in the integration checkout")
        auth.baseline()
        last_warning = None
        recorder = os.environ.get("ITL_EVENT_WRITER")
        queue_cache = {} if os.environ.get("ITL_EVENT_WRITER_QUEUE") == "1" else None
        sample, due = None, 0
        with (control.exclusive(auth.directory / "maintenance.lock", wait=False), ThreadPoolExecutor(1) as pool,
              ThreadPoolExecutor(1) if recorder else contextlib.nullcontext() as observers):
            while True:
                start = time.monotonic()
                reason, admitted = restart_reason(auth, self.loaded)
                if os.environ.get(CARRY, self.loaded) != self.loaded:
                    reason = "handover-inputs-changed"
                # A failed preflight describes only that candidate.
                if reason != "new-code" or admitted != self.report.get("admitted"):
                    self.report.pop("intervention", None)
                try:
                    grant = control.selected(auth)
                except (ValueError, KeyError, TypeError, OSError, sqlite3.Error):
                    grant = {**control.DEFAULT, "reason": "invalid-grant"}
                self.transfers()
                if sample and sample.done():
                    # Before anything else: new code can replace this process in the same pass.
                    self.recorded(*sample.result(), log)
                    sample = None
                self.lease, began = None, self.clock()
                self.heartbeat(operation="checking", restart=reason, admitted=admitted, passStarted=began,
                               step={"consumer": None, "since": began},
                               verification=grant["verification"], actions=grant["actions"],
                               generation=grant["generation"], grantIssue=grant.get("reason"))
                rows = []
                if reason:
                    if (reason == "new-code" and self.auto and not once and sample is None
                            and not writer_upcoming.busy() and (not self.worker or self.worker.done())):
                        outcome = self.attempted.get(admitted)
                        if outcome is None:
                            outcome = handover(auth, admitted, argv, os.environ, attempted=self.attempted)
                            if outcome != "writer-paused":  # No preflight until the writer resumes.
                                self.attempted[admitted] = outcome
                        self.report["intervention"] = outcome
                    reason = self.report.get("intervention", reason)
                    self.heartbeat(operation="paused", restart=reason)
                    if last_warning != reason:
                        log("maintenance requires operator attention (" + reason + "). Inspect writer verification status")
                        last_warning = reason
                else:
                    last_warning = None
                    self.attention()
                    self.schedule(pool, grant, once)
                    if not once:
                        writer_upcoming.refresh(auth)
                    self.heartbeat(operation="deliveries")
                    with self.during_pass(pool, once):
                        rows = writer_effects.maintenance(services, auth)
                    self.observe(rows)
                    # One optional sample at a time. The verification pool and
                    # the delivery loop never wait behind an observation.
                    if observers:
                        if once:
                            self.recorded(*self._sample(recorder, queue_cache), log)
                        elif sample is None and time.monotonic() >= due:
                            try:
                                sample = observers.submit(self._sample, recorder, queue_cache)
                            except RuntimeError:
                                self.recorded({"gap": "unavailable"}, self.clock(), log)
                            due = time.monotonic() + max(30, self.interval)
                    if once:
                        writer_upcoming.refresh(auth, wait=True)
                    if rows:
                        self.transfers()
                    self.heartbeat(operation="idle", lastSuccess=self.clock(),
                                   passSeconds=round(time.monotonic() - start, 4), work=len(rows))
                if once:
                    return {"receipts": rows, "health": self.report, "state": "blocked" if reason else "complete"}
                for r in rows:
                    log(f"{r['consumer']} event={r['event'][:12]} state={r['state']} try={r['try']}")
                if not rows:
                    time.sleep(self.interval)


def main() -> int:
    """Whether this code can take over from the service that asks."""
    if len(sys.argv) != 3 or sys.argv[1] != "--preflight":
        return 2
    import importlib
    for name in ("factory.older.sync", "factory.older.sync_commands.writer", "factory.briefs.queue_keeping", "factory.landing.writer_effects", "factory.briefs.writer_upcoming",
                 "writer_reviews", "writer_projections", "factory.briefs.writer_runs", "factory.briefs.writer_polls", "factory.briefs.writer_attention",
                 "factory.landing.writer_publication", "finding_disclosure", "publication_guard.projection"):
        importlib.import_module(name)

    authority = Authority(Path(__file__).resolve().parents[2])
    if restart_reason(authority, sys.argv[2]) != (None, sys.argv[2]):
        return 1
    print(sys.argv[2])
    return 0
