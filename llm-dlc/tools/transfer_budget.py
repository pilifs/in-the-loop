"""Host-wide transfer slots, retries, and per-request measurements shared by all stores."""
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
    if not os.environ.get("XDG_STATE_HOME") and under_test():
        # A test that named no budget of its own (one run by hand, outside the runner that names one) takes no slot of
        # this host's and writes nothing into its measurements, as it seals nothing into the host's archive.
        import tempfile
        return Path(tempfile.gettempdir()) / "itl-transfers-of-tests"
    return state / "in-the-loop" / "transfers"


_UNDER_TEST: bool | None = None


def under_test() -> bool:
    """Whether this process runs under a test harness: started as a `test_*.py` file, by `python -m unittest` or
    by pytest, or by a process that was (ITL_UNDER_TEST, which is set here for whatever a test starts)."""
    global _UNDER_TEST
    if os.environ.get("ITL_UNDER_TEST"):
        return True
    if _UNDER_TEST is None:
        started = Path(getattr(sys.modules.get("__main__"), "__file__", None) or (sys.argv[0] if sys.argv else "") or "")
        _UNDER_TEST = bool((started.name.startswith("test_") and started.suffix == ".py") or started.parent.name in ("unittest", "pytest")
                           or (sys.argv and sys.argv[0] == "python -m unittest") or "pytest" in sys.modules
                           or os.environ.get("PYTEST_CURRENT_TEST"))
    if _UNDER_TEST:
        os.environ["ITL_UNDER_TEST"] = "1"
    return _UNDER_TEST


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
