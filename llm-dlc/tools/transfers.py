#!/usr/bin/env python3
"""One transfer budget for this host: every network request of the trace and artifact tools is admitted here.

Before 2026-12-02 each caller throttled itself: `sync.py upload` handled four logs at once, `artifacts.py upload`
eight objects, a promotion ran passes of its own on top, and a commit's uploader ran beside them. Nothing bounded
their sum, and a connection reset could not be told from a host that had too much in flight. This module is the one
bound, and the one place the requests are measured:

  admission   `Budget.admit(endpoint, write=..., size=...)` holds one of REQUESTS slots for as long as a request is
              in flight, and a write holds one of WRITES slots besides. The slots are files locked with flock(2) in
              this host's state folder, so the bound holds across processes and threads, and a process that dies
              gives its slots back with no lease to expire. A request larger than LARGE_BYTES may take all but one
              slot of each kind: a receipt, an intent or a small snapshot always has one to itself, however many
              large objects wait.
  measurement every admitted request is one line in `requests-YYYYMMDD.jsonl`: when it started, how long it waited
              for a slot and how long it took, its endpoint and method, its bytes, its attempt and how it ended.
              `transfers.py report` adds them up: by endpoint, the peak of requests and writes in flight, bytes,
              retries by cause, and from the archive's journal the time from seal to verified custody.
  outcomes    `classify` names how a request ended, the same way for every caller: `ok`, `absent` (confirmed: the
              store answered that there is no such object), `exists` (a create-if-absent write found one),
              `retryable` (a transport failure or a 5xx), `throttled` (the provider said when to come back),
              `unauthorized` (a credential the store refuses: retrying cannot help) and `mismatch` (bytes that are
              not those of their name). `backoff` gives the wait before a retry: exponential, with jitter, under a
              ceiling, and never less than a delay the provider asked for.
  attention   `attention()` lists the cases that need judgment, as data: an integrity failure, a credential the
              store refuses, a transfer still failing at its ceiling, a spool close to its reserve. `transfers.py
              attention` prints them, `jobs/pipeline.py status` shows them to the watcher, and each names the
              commands that would settle it, so that an agent given this surface could work it.

No agent runs any of this (the user, 2026-12-02): the budget is code inside each caller, and the private uploads are
worked by the spool's one uploader, a process started when something is sealed that stays for as long as work is
due (`artifacts.py upload --drain --stay`). It is a host service started on demand, and not a step of the runner's
loop: transfers are due when no job is (a commit seals a transcript and its logs), the runner's loop is the user's
to rework and takes no new duty meanwhile (llm-dlc/operating-notes.md), and a lock the kernel releases needs no
supervisor.

The pilot's settings are four requests in flight and two writes, for this host; change them in `budget.json` in the
state folder, after reading `report`. ITL_TRANSFER_REQUESTS and ITL_TRANSFER_WRITES set a budget that was named
(ITL_TRANSFERS_HOME, or a store on disk: a test's, a rehearsal's) and never the host's own: one process with the
variable set would otherwise have slots the others do not count. Several hosts writing to one account will need the
budget divided between them: nothing here coordinates hosts.

    transfers.py status [--json]      the budget, what is in flight, and what waits in the archive's journal
    transfers.py attention [--json] [--kick]
                                      the cases that need judgment, each with what would settle it; --kick also
                                      starts the uploader when transfers are due and none is at work
    transfers.py report [--days N] [--json]
                                      the measurements: requests by endpoint, peaks, retries, seal-to-verified
    transfers.py retry DIGEST... --reason TEXT
                                      try named objects again now (an intervention: it is counted)

Standard library only.
"""
from __future__ import annotations

import argparse
import contextlib
import fcntl
import json
import os
import random
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

REQUESTS, WRITES = 4, 2          # the pilot's budget for this host: requests in flight, and writes among them
LARGE_BYTES = 1 << 20            # a request over this leaves one slot of each kind to the small ones
BACKOFF_BASE, BACKOFF_CEILING = 30.0, 3600.0   # seconds: the first retry's wait, and the most any retry waits
ATTEMPTS_CEILING = 8             # a transfer still failing after this many attempts is a case for judgment
SLOT_HELD_LONG = 3600.0          # seconds a slot may be held before it is a case: no request is meant to take an hour
RECEIPT_LATE = 3600.0            # seconds a receipt may keep failing after its objects were verified before it is one
EARLIER_SLACK_MS = 5.0         # peak(): a measurement of 2026-12-02 ended this much after its slot was given back, at most
OUTCOMES = ("ok", "absent", "exists", "retryable", "throttled", "unauthorized", "mismatch")


def home() -> Path:
    """Where this host's slots and measurements are. A budget is for a host and a destination: a store on disk
    standing in for the buckets (ITL_ORIGINALS_STORE=dir:PATH, as the tests and rehearsals use) is another
    destination, with a budget of its own beside it, so a rehearsal never takes the real one's slots."""
    if os.environ.get("ITL_TRANSFERS_HOME"):
        return Path(os.environ["ITL_TRANSFERS_HOME"])
    where = os.environ.get("ITL_ORIGINALS_STORE", "")
    if where.startswith("dir:"):
        return Path(where[4:]) / ".transfers"
    state = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state")
    if not os.environ.get("XDG_STATE_HOME") and _under_test():
        # A test that named no budget of its own (one run by hand, outside the runner that names one) takes no slot of
        # this host's and writes nothing into its measurements, as it seals nothing into the host's archive.
        import tempfile
        return Path(tempfile.gettempdir()) / "itl-transfers-of-tests"
    return state / "in-the-loop" / "transfers"


def _under_test() -> bool:
    import artifacts  # llm-dlc/tools/artifacts.py: how a test harness is recognised
    return artifacts.under_test()


def hosts_own() -> Path:
    """Where the host's own budget is, whatever names another one."""
    state = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state")
    return state / "in-the-loop" / "transfers"


def settings(root: Path | None = None) -> dict:
    """The budget in force: the pilot's defaults, then `budget.json` in the state folder, then, for a budget that is
    not the host's own, the environment. The host's own is the same for every process: until 2026-12-02 one with
    ITL_TRANSFER_REQUESTS set took slots the others did not count."""
    out = {"requests": REQUESTS, "writes": WRITES, "large_bytes": LARGE_BYTES}
    root = Path(root or home())
    try:
        stored = json.loads((root / "budget.json").read_text())
        out.update({k: int(v) for k, v in stored.items() if k in out})
    except (OSError, ValueError, TypeError):
        pass
    for key, name in (("requests", "ITL_TRANSFER_REQUESTS"), ("writes", "ITL_TRANSFER_WRITES")):
        if root == hosts_own():
            break
        try:
            out[key] = int(os.environ[name])
        except (KeyError, ValueError):
            pass
    out["requests"] = max(1, out["requests"])
    out["writes"] = max(1, min(out["writes"], out["requests"]))
    return out


def classify(error: BaseException | None = None, status: int | None = None, retry_after: float | None = None) -> str:
    """How a request ended, for every caller alike. `status` is an HTTP status when there was one; an exception with
    no status is a transport failure, after which a write's outcome is not known."""
    status = status if status is not None else getattr(error, "status", None)
    if status is None:
        return "retryable" if error is not None else "ok"
    if status in (401, 403):
        return "unauthorized"
    if status == 404:
        return "absent"
    if status == 412:
        return "exists"
    if status == 429 or (status == 503 and (retry_after or getattr(error, "retry_after", None))):
        return "throttled"
    if status >= 500 or status == 408:
        return "retryable"
    return "ok" if 200 <= status < 300 else "retryable"


def backoff(attempt: int, retry_after: float | None = None, rng=random.random) -> float:
    """Seconds before a transfer that failed on its ATTEMPT-th try is tried again: BACKOFF_BASE doubled each time,
    never over BACKOFF_CEILING, with half of it at random (two transfers that failed together do not come back
    together), and never less than the delay a provider asked for."""
    wait = min(BACKOFF_CEILING, BACKOFF_BASE * 2 ** max(0, attempt - 1))
    wait *= 0.5 + 0.5 * rng()
    return max(wait, min(float(retry_after), BACKOFF_CEILING)) if retry_after else wait


class Busy(Exception):
    """No slot came free within the wait asked for."""


class Admitted:
    """One request in flight: its slots are held until `done`, which writes its line of the measurements."""

    def __init__(self, budget: "Budget", fds: list[int], record: dict) -> None:
        self.budget, self.fds, self.record, self.began = budget, fds, record, time.monotonic()

    def done(self, outcome: str = "ok", size: int | None = None, detail: str | None = None) -> None:
        if self.fds is None:
            return
        # How long the slot was held, taken before it is given back and cut, never rounded up: the next request is
        # admitted after this moment, so no two that shared a slot overlap in the measurements. Until 2026-12-02 the
        # time was taken after the slot was given back, and the report counted a third write in flight for the
        # millisecond or two between (5 moments of 5,065 writes on the first day; the locks never admitted one).
        held = int((time.monotonic() - self.began) * 10000) / 10
        for fd in self.fds:
            os.close(fd)  # closing the file gives the slot back
        self.fds = None
        self.record.update(ms=held, held_ms=held, outcome=outcome)
        if size is not None:
            self.record["bytes"] = size
        if detail:
            self.record["detail"] = detail[:200]
        self.budget.log(self.record)

    def __enter__(self) -> "Admitted":
        return self

    def __exit__(self, kind, error, trace) -> None:
        if error is None:
            self.done(self.record.get("outcome") or "ok")
        else:  # what the caller made of the answer stands: a 403 it named is not measured as a failure to be retried
            self.done(self.record.get("outcome") or classify(error), detail=f"{kind.__name__}: {error}")


class Budget:
    """The host's slots. One object a process is enough; it holds no state but where the slots are."""

    def __init__(self, root: Path | None = None) -> None:
        self.root = Path(root or home())
        (self.root / "slots").mkdir(parents=True, exist_ok=True, mode=0o700)
        self.settings = settings(self.root)
        self._log_lock = threading.Lock()

    def _take(self, kind: str, usable: int) -> int | None:
        order = list(range(usable))
        random.shuffle(order)
        for i in order:
            fd = os.open(self.root / "slots" / f"{kind}-{i}.lock", os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o600)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                os.close(fd)
                continue
            try:  # who holds it and since when, for whoever asks why a slot never comes free (attention)
                os.ftruncate(fd, 0)
                os.pwrite(fd, f"{os.getpid()} {time.time():.0f}\n".encode(), 0)
            except OSError:
                pass
            return fd
        return None

    def held_long(self, longer_than: float = 0.0) -> list[dict]:
        """The slots some process has held for more than that many seconds: {slot, pid, seconds}. A slot is a file
        lock, which the kernel gives back when its holder dies; one whose holder is stopped, or hangs in a request
        with no timeout, is held for good, and nothing else shows it."""
        out = []
        for path in sorted((self.root / "slots").glob("*.lock")):
            for _ in range(2):  # twice: a status that counts the slots holds each for a moment, with an earlier holder's line in it
                fd = os.open(path, os.O_RDWR | os.O_CLOEXEC)
                try:
                    try:
                        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        line = None
                    except BlockingIOError:
                        line = os.pread(fd, 64, 0).decode(errors="replace").split()
                finally:
                    os.close(fd)
                if line is None:
                    break
                time.sleep(0.05)
            else:
                try:
                    pid, since = int(line[0]), float(line[1])
                except (IndexError, ValueError):
                    continue
                if time.time() - since > longer_than:
                    out.append({"slot": path.stem, "pid": pid, "seconds": round(time.time() - since)})
        return out

    def admit(self, endpoint: str, method: str, *, write: bool = False, size: int | None = None, attempt: int = 1,
              queue: str | None = None, wait: float | None = None) -> Admitted:
        """Hold a request slot (and for a write, a write slot) until the returned object's `done`, or the end of its
        `with`. Waits for one; `wait` bounds that, and Busy says it ran out."""
        s = self.settings
        large = size is not None and size > s["large_bytes"]
        requests = max(1, s["requests"] - 1) if large else s["requests"]
        writes = max(1, s["writes"] - 1) if large else s["writes"]
        began = time.monotonic()
        while True:
            w = self._take("write", writes) if write else None
            if not write or w is not None:
                r = self._take("request", requests)
                if r is not None:
                    break
                if w is not None:
                    os.close(w)  # never held while waiting for the other kind
            if wait is not None and time.monotonic() - began > wait:
                raise Busy(f"no transfer slot came free in {wait:.0f} s ({s['requests']} requests, {s['writes']} writes)")
            time.sleep(0.01 + 0.04 * random.random())
        record = {"at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ"), "endpoint": endpoint, "method": method,
                  "write": write, "bytes": size, "attempt": attempt, "queue": queue, "pid": os.getpid(),
                  "waited_ms": round((time.monotonic() - began) * 1000, 1)}
        return Admitted(self, [fd for fd in (w, r) if fd is not None], record)

    def log(self, record: dict) -> None:
        line = (json.dumps(record, separators=(",", ":")) + "\n").encode()
        path = self.root / f"requests-{record['at'][:10].replace('-', '')}.jsonl"
        with self._log_lock:
            try:
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_CLOEXEC, 0o600)
                try:
                    os.write(fd, line)  # one write of one short line: whole, whoever else appends
                finally:
                    os.close(fd)
            except OSError:
                pass  # a measurement lost is not a transfer failed

    def in_flight(self) -> dict:
        """How many slots of each kind are held now, by any process: asked of the locks themselves."""
        held = {}
        for kind, n in (("request", self.settings["requests"]), ("write", self.settings["writes"])):
            count = 0
            for i in range(n):
                fd = os.open(self.root / "slots" / f"{kind}-{i}.lock", os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o600)
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    count += 1
                finally:
                    os.close(fd)
            held[kind + "s"] = count
        return held


_shared: dict[str, Budget] = {}


def budget() -> Budget:
    """This process's view of the host's budget (one per state folder, so a test's is its own)."""
    key = str(home())
    if key not in _shared:
        _shared[key] = Budget()
    return _shared[key]


# --------------------------------------------------------------------------- the measurements

def records(days: float = 7, root: Path | None = None) -> list[dict]:
    root, out = Path(root or home()), []
    since = datetime.now(timezone.utc) - timedelta(days=days)
    for path in sorted(root.glob("requests-*.jsonl")):
        if path.name[9:17] < since.strftime("%Y%m%d"):
            continue
        for line in path.read_text().splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if row.get("at", "") >= since.strftime("%Y-%m-%dT%H:%M:%S"):
                out.append(row)
    return out


def percentile(values: list[float], p: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(round(p / 100 * (len(ordered) - 1))))]


def peak(rows: list[dict], only_writes: bool = False) -> int:
    """The most requests (or writes) that held a slot at one moment, from each one's start and the time it held its
    slot (`held_ms`). A line from before that was measured ends EARLIER_SLACK sooner than it says: its time was
    taken after its slot had been given back."""
    events = []
    for r in rows:
        if only_writes and not r.get("write"):
            continue
        try:
            start = datetime.strptime(r["at"], "%Y-%m-%dT%H:%M:%S.%fZ").timestamp()
        except (KeyError, ValueError):
            continue
        held = r["held_ms"] if "held_ms" in r else max(0.0, (r.get("ms") or 0) - EARLIER_SLACK_MS)
        events += [(start, 1), (start + held / 1000, -1)]
    most = now = 0
    for _, step in sorted(events, key=lambda e: (e[0], e[1])):
        now += step
        most = max(most, now)
    return most


def report(days: float = 7, root: Path | None = None) -> dict:
    rows = records(days, root)
    by = {}
    for r in rows:
        e = by.setdefault(f"{r.get('endpoint')} {r.get('method')}", {"requests": 0, "bytes": 0, "outcomes": {}, "retries": 0, "ms": [], "waited": []})
        e["requests"] += 1
        e["bytes"] += r.get("bytes") or 0
        e["outcomes"][r.get("outcome")] = e["outcomes"].get(r.get("outcome"), 0) + 1
        e["retries"] += (r.get("attempt") or 1) > 1
        e["ms"].append(r.get("ms") or 0)
        e["waited"].append(r.get("waited_ms") or 0)
    endpoints = {name: {"requests": e["requests"], "bytes": e["bytes"], "outcomes": e["outcomes"], "retried": e["retries"],
                        "ms_p50": percentile(e["ms"], 50), "ms_p95": percentile(e["ms"], 95),
                        "waited_ms_p50": percentile(e["waited"], 50), "waited_ms_p95": percentile(e["waited"], 95)}
                 for name, e in sorted(by.items())}
    failed = {}
    for r in rows:
        if r.get("outcome") not in ("ok", "absent", "exists"):
            failed[r.get("outcome")] = failed.get(r.get("outcome"), 0) + 1
    out = {"days": days, "budget": settings(root), "requests": len(rows), "peak_requests_in_flight": peak(rows),
           "peak_writes_in_flight": peak(rows, only_writes=True), "failed_by_cause": failed, "endpoints": endpoints,
           "interventions": len(interventions(days, root))}
    out["custody"] = custody(days)
    return out


def _archive(must: bool = False):
    """The archive's journal on this machine, or None when it has none or capture is off. A journal that is there
    and could not be opened is None too, unless the caller `must` know: then the error is its own."""
    try:
        import artifacts
        if artifacts.off() or not (artifacts.home() / "journal.sqlite").exists():
            return None
        return artifacts.Archive()
    except Exception:
        if must:
            raise
        return None


def custody(days: float = 7) -> dict | None:
    """From the archive's journal: how long sealed objects took to be verified in the store, and what still waits,
    by age. None on a machine with no journal."""
    archive = _archive()
    if archive is None:
        return None
    try:
        since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
        took, parse = [], lambda t: datetime.strptime(t, "%Y-%m-%dT%H:%M:%SZ").timestamp()
        for r in archive.db.execute("SELECT sealed_at, verified_at FROM objects WHERE state='remote_verified' AND verified_at>=?", (since,)):
            took.append(parse(r["verified_at"]) - parse(r["sealed_at"]))
        now, ages = time.time(), {"under 1 h": 0, "1 h to 1 d": 0, "over 1 d": 0}
        pending = archive.db.execute("SELECT sealed_at, stored_bytes FROM objects WHERE state NOT IN ('remote_verified','integrity_failure','withdrawn')").fetchall()
        for r in pending:
            age = now - parse(r["sealed_at"])
            ages["under 1 h" if age < 3600 else "1 h to 1 d" if age < 86400 else "over 1 d"] += r["stored_bytes"]
        return {"verified_objects": len(took), "seal_to_verified_seconds_p50": percentile(took, 50),
                "seal_to_verified_seconds_p95": percentile(took, 95), "pending_objects": len(pending),
                "pending_bytes_by_age": ages}
    finally:
        archive.close()


# --------------------------------------------------------------------------- what needs judgment

def interventions(days: float = 3650, root: Path | None = None) -> list[dict]:
    """What a person or an agent did to a transfer by hand, from the record `retry` keeps."""
    since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        lines = (Path(root or home()) / "interventions.jsonl").read_text().splitlines()
    except OSError:
        return []
    out = []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if row.get("at", "") >= since:
            out.append(row)
    return out


def attention() -> list[dict]:
    """The cases a transfer cannot settle itself, as data: {id, kind, subject, since, detail, settle}. `kind` is one
    of: integrity (the store holds other bytes under an object's name, or a sealed file is gone), authorization
    (the store refuses the credential), stuck (still failing after ATTEMPTS_CEILING attempts, or as many attempts
    of which none recorded how it ended), receipt (an occurrence whose objects are verified and whose receipt has
    kept failing for RECEIPT_LATE), slot (a process has held one of the host's slots for SLOT_HELD_LONG), disk (the
    spool is within twice its reserve of full, so producers are close to being refused), public (the CDN serves
    other bytes under a log's name), journal (it could not be opened), uploader (the uploader that stays on the
    spool runs other code than the default checkout's). Empty when nothing needs anyone."""
    out = []
    tool = "python3 llm-dlc/tools/artifacts.py"
    try:
        archive = _archive(must=True)
    except Exception as e:  # no answer is not "none": what waits and what failed is then not known, and that is a case
        archive = None
        out.append({"id": "journal:unread", "kind": "journal", "subject": "the private archive's journal on this machine", "since": None,
                    "detail": f"it could not be opened ({type(e).__name__}: {str(e)[:200]}): what waits, and what failed, is not known",
                    "settle": [f"{tool} status   # says what is wrong with it"]})
    if archive is not None:
        try:
            for r in archive.db.execute("SELECT * FROM objects WHERE state='integrity_failure' ORDER BY sealed_at LIMIT 50"):
                out.append({"id": f"integrity:{r['digest'][:16]}", "kind": "integrity", "subject": f"object {r['digest']} ({r['access']})",
                            "since": r["sealed_at"], "detail": r["last_error"],
                            "settle": [f"{tool} verify   # is the sealed copy sound", f"{tool} list --digest {r['digest']}   # whose it is"]})
            for r in archive.db.execute("SELECT * FROM objects WHERE state='retryable_error' ORDER BY sealed_at LIMIT 500"):
                error = r["last_error"] or ""
                if "HTTP 401" in error or "HTTP 403" in error or "no credential" in error or "refused" in error:
                    out.append({"id": f"authorization:{r['digest'][:16]}", "kind": "authorization", "subject": f"object {r['digest']} ({r['access']})",
                                "since": r["sealed_at"], "detail": error,
                                "settle": [f"{tool} canary   # which credential the store refuses", "the token files in ~/.config/in-the-loop/ are the user's to replace"]})
                elif r["attempts"] >= ATTEMPTS_CEILING:
                    out.append({"id": f"stuck:{r['digest'][:16]}", "kind": "stuck", "subject": f"object {r['digest']} ({r['access']})",
                                "since": r["sealed_at"], "detail": f"{r['attempts']} attempts; the last: {error}",
                                "settle": [f"python3 llm-dlc/tools/transfers.py retry {r['digest']} --reason TEXT   # once its cause is gone"]})
            # Attempts that never recorded an end: a worker killed each time (out of memory on one large object, say)
            # leaves the object `transferring`, and each lease's end starts another.
            for r in archive.db.execute("SELECT * FROM objects WHERE state='transferring' AND attempts>=? ORDER BY sealed_at LIMIT 50", (ATTEMPTS_CEILING,)):
                out.append({"id": f"stuck:{r['digest'][:16]}", "kind": "stuck", "subject": f"object {r['digest']} ({r['access']})",
                            "since": r["sealed_at"], "detail": f"{r['attempts']} attempts, and none recorded how it ended: its worker died or was "
                                                               f"killed each time ({r['stored_bytes']:,} stored bytes)",
                            "settle": [f"{tool} upload --limit 1   # watch one attempt", f"{tool} list --digest {r['digest']}   # whose it is"]})
            late = datetime.now(timezone.utc) - timedelta(seconds=RECEIPT_LATE)
            for r in archive.receipts_waiting()[:50]:
                try:
                    verified = datetime.strptime(r["verified_at"] or "", "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
                except ValueError:
                    continue
                if verified < late:
                    out.append({"id": f"receipt:{r['id'][-16:]}", "kind": "receipt", "subject": f"occurrence {r['id']}", "since": r["verified_at"],
                                "detail": f"every object is verified in the store, and its receipt is not written: {r['last_error']}",
                                "settle": [f"{tool} upload   # one pass tries it again", f"{tool} canary   # whether the store takes a small put"]})
            status = archive.status()
            free, reserve = status["disk"]["free_bytes"], status["disk"]["reserve_bytes"]
            if reserve and free < 2 * reserve:
                out.append({"id": "disk:spool", "kind": "disk", "subject": status["home"], "since": status["oldest_unverified"],
                            "detail": f"{free:,} bytes free, and a capture is refused under {reserve:,}: {status['exposure']}",
                            "settle": [f"{tool} status", f"{tool} upload --drain   # what is verified can be released by its producer"]})
        finally:
            archive.close()
        try:
            import artifacts
            staying = artifacts.uploader_state()
        except Exception:
            staying = None
        if staying and staying["stale"]:
            # An uploader of this code hands over by itself between two passes; one that stays stale is of code from
            # before it could (started before 2026-12-03, or by a checkout that has not taken that change).
            runs = f"code {staying['code'][:12]} from {staying['tool']}" if staying.get("code") else "code from before it recorded which (2026-12-03)"
            out.append({"id": f"uploader:{staying.get('pid') or 'unknown'}", "kind": "uploader", "subject": "the uploader that stays on this spool",
                        "since": staying.get("started_at"),
                        "detail": f"it runs {runs}, and the default checkout's is {staying['default_code'][:12]}: what a landing changed is not "
                                  "what uploads",
                        "settle": ["it ends by itself once nothing waits, after six hours at most, and the next sealing starts the default checkout's",
                                   f"ending it sooner is the user's or the watcher's (process {staying.get('pid') or 'unknown'}: "
                                   f"pgrep -af 'artifacts.py upload'), then: {tool} upload --drain --stay"]})
    try:
        held = budget().held_long(SLOT_HELD_LONG)
    except OSError:
        held = []
    for h in held:
        out.append({"id": f"slot:{h['slot']}", "kind": "slot", "subject": f"transfer slot {h['slot']}", "since": None,
                    "detail": f"process {h['pid']} has held it for {h['seconds'] // 60} min: every other transfer on this host has one slot "
                              "fewer until it ends",
                    "settle": [f"ps -o pid,stat,etime,args -p {h['pid']}   # stopped (T), or hung in a request",
                               "ending that process gives the slot back; it is the user's or the watcher's to end"]})
    try:
        public = json.loads((home() / "public-attention.json").read_text())
    except (OSError, ValueError):
        public = {}
    for key, row in sorted(public.items()):
        out.append({"id": f"public:{key[-16:]}", "kind": "public", "subject": f"log {key}", "since": row.get("at"), "detail": row.get("detail"),
                    "settle": ["python3 llm-dlc/tools/sync.py check --remote   # what the CDN serves under each name",
                               "taking a published log down is the user's (`sync.py unpublish`)"]})
    return out


def note_public(key: str, detail: str | None) -> None:
    """Record (or with no detail, clear) a published log the CDN serves other bytes for: a case for a person."""
    path = home() / "public-attention.json"
    if detail is None and not path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path.with_name("public-attention.lock"), "w") as lock:  # two uploads at once: each reads what the other wrote
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            doc = json.loads(path.read_text())
        except (OSError, ValueError):
            doc = {}
        if detail is None:
            if key not in doc:
                return
            doc.pop(key)
        else:
            doc[key] = {"at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "detail": detail[:300]}
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}")
        tmp.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
        os.replace(tmp, path)


def status() -> dict:
    b = budget()
    out = {"home": str(b.root), "budget": b.settings, "in_flight": b.in_flight(), "attention": attention()}
    archive = _archive()
    if archive is not None:
        try:
            rows = archive.db.execute("SELECT state, COUNT(*) n, SUM(stored_bytes) b, MIN(next_try) t FROM objects "
                                      "WHERE state NOT IN ('remote_verified','integrity_failure','withdrawn') GROUP BY state").fetchall()
            out["waiting"] = {r["state"]: {"objects": r["n"], "stored_bytes": r["b"] or 0} for r in rows}
            due = archive.db.execute("SELECT COUNT(*) FROM objects WHERE state IN ('locally_sealed','transferring','retryable_error') "
                                     "AND next_try<=? AND lease_until<=?", (time.time(), time.time())).fetchone()[0]
            out["due_now"] = due
            with open(archive.root / "uploader.lock", "a") as lock:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    out["uploader"] = "none at work"
                except BlockingIOError:
                    out["uploader"] = "at work"
        finally:
            archive.close()
    return out


def retry(digests: list[str], reason: str) -> int:
    """Try named objects again now, whatever their backoff: an intervention, which is recorded and counted."""
    archive = _archive()
    if archive is None:
        return 0
    try:
        n = 0
        with archive.transaction():
            for digest in digests:
                n += archive.db.execute("UPDATE objects SET next_try=0, attempts=0 WHERE digest=? AND state='retryable_error'", (digest,)).rowcount
                archive.event(digest, "retry asked by hand", reason[:300])
    finally:
        archive.close()
    row = {"at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "action": "retry", "objects": digests, "reason": reason, "changed": n}
    path = home() / "interventions.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as f:
        f.write(json.dumps(row) + "\n")
    return n


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="transfers.py", description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status").add_argument("--json", action="store_true")
    c = sub.add_parser("attention")
    c.add_argument("--json", action="store_true")
    c.add_argument("--kick", action="store_true", help="also start the uploader when transfers are due and none is at work")
    c = sub.add_parser("report")
    c.add_argument("--days", type=float, default=7)
    c.add_argument("--json", action="store_true")
    c = sub.add_parser("retry")
    c.add_argument("digests", nargs="+")
    c.add_argument("--reason", required=True)
    args = p.parse_args(argv)
    if args.cmd == "status":
        doc = status()
        if args.json:
            print(json.dumps(doc, indent=1))
            return 0
        b, f = doc["budget"], doc["in_flight"]
        print(f"budget: {b['requests']} requests in flight, {b['writes']} writes among them; now {f['requests']} and {f['writes']}")
        for state, w in sorted((doc.get("waiting") or {}).items()):
            print(f"  {state:18} {w['objects']:6} object(s)  {w['stored_bytes']:>15,} stored bytes")
        if "uploader" in doc:
            print(f"  due now: {doc['due_now']}; uploader: {doc['uploader']}")
        print(f"  {len(doc['attention'])} case(s) need judgment" + (" (`transfers.py attention`)" if doc["attention"] else ""))
    elif args.cmd == "attention":
        if args.kick:
            doc = status()
            if doc.get("due_now") and doc.get("uploader") == "none at work":
                import artifacts
                artifacts.kick()
        cases = attention()
        if args.json:
            print(json.dumps(cases, indent=1))
            return 0
        for case in cases:
            print(f"{case['kind']}: {case['subject']}, since {case['since']}: {case['detail']}")
            for step in case["settle"]:
                print(f"    {step}")
        print(f"{len(cases)} case(s) need judgment")
    elif args.cmd == "report":
        doc = report(args.days)
        if args.json:
            print(json.dumps(doc, indent=1))
            return 0
        print(f"last {args.days:g} day(s): {doc['requests']} request(s); at most {doc['peak_requests_in_flight']} in flight and "
              f"{doc['peak_writes_in_flight']} write(s) (budget {doc['budget']['requests']} and {doc['budget']['writes']}); "
              f"failed by cause: {doc['failed_by_cause'] or 'none'}; {doc['interventions']} intervention(s) by hand")
        for name, e in doc["endpoints"].items():
            print(f"  {name:34} {e['requests']:6} req  {e['bytes']:>14,} B  p50 {e['ms_p50']} ms  p95 {e['ms_p95']} ms  "
                  f"waited p95 {e['waited_ms_p95']} ms  {e['outcomes']}")
        if c := doc.get("custody"):
            print(f"  seal to verified custody: p50 {c['seal_to_verified_seconds_p50']} s, p95 {c['seal_to_verified_seconds_p95']} s over "
                  f"{c['verified_objects']} object(s); {c['pending_objects']} pending, by age {c['pending_bytes_by_age']}")
    elif args.cmd == "retry":
        print(f"{retry(args.digests, args.reason)} object(s) will be tried again now; recorded as an intervention")
    return 0


if __name__ == "__main__":
    sys.exit(main())
