"""Measure two private-transfer pass shapes on identical disposable writer streams.

Each arm starts a new interpreter. The first call includes the workers' lazy imports.
Warm calls retain the Python imports, each on a new writer with the same deliveries.
The only simulated dependency is the archive. No model, queue, credentials or upload.
"""
from collections import Counter
from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import resource
import sqlite3
import statistics
import subprocess
import sys
import time
from unittest.mock import patch

from commit_writer import Authority, key
import writer_effects
from writer_workspace import scratch


LIMIT = 64
WARM = 5
SCENARIOS = {"quiet": [], "burst": [None] * 70, "slowRetry": [None] * 4 + ["slow", "retry"] + [None] * 6}


class Archive:
    """One transfer completes after 25 ms. The other assembles but remains unreleased."""
    def __init__(self):
        self.transferred = set()

    def releasable(self, oid):
        return oid in self.transferred

    def prioritize(self, waiting):
        assert waiting in (["slow"], ["retry"])

    def upload(self, *, only, deadline):
        if only == ["slow"]:
            time.sleep(.025)
            self.transferred.update(only)

    def close(self):
        pass


class Meter(Authority):
    """Count real writer interactions during the pass, excluding preparation and readback."""
    def __init__(self, root):
        self.counts = Counter()
        super().__init__(root)

    def command(self, *args, **kwargs):
        self.counts["git"] += 1
        return super().command(*args, **kwargs)

    def ledger(self):
        self.counts["opens"] += 1
        return super().ledger()

    @contextmanager
    def lock(self):
        start = time.perf_counter()
        with super().lock():
            inside = time.perf_counter()
            self.counts["locks"] += 1
            self.counts["lockWaitMs"] += (inside - start) * 1000
            yield
            self.counts["lockHeldMs"] += (time.perf_counter() - inside) * 1000


def seed(authority, stream):
    base = authority.descriptor({"kind": "sample"})
    authority.initialize(base, "bench")
    events = []
    with authority.ledger() as ledger:
        authority.reconcile(ledger)
        with ledger.transaction():
            for index, name in enumerate(stream):
                cuts = [{"occurrence": name}] if name else []
                events.append(ledger.fact("bench", "CommitLanded", "develop", str(index),
                                          {"after": base, "evidence": {"bindings": cuts}}, ["private-transfer"])["id"])
            now = time.time()
            ledger.db.execute("UPDATE deliveries SET created=?,due=? WHERE consumer='private-transfer'",
                              (now - 60, now - 30))
            waits = {}
            for label in ("slow", "retry", "unrelated", "other-transfer", "deadline"):
                event = ledger.fact("bench", "ProjectionRequested", "metrics", label,
                                    {"handler": "metrics", "revision": base}, ["metrics"])["id"]
                waits[event] = label
                if label == "deadline":
                    ledger.db.execute("UPDATE deliveries SET due=? WHERE event=?", (now + 1200, event))
                    continue
                detail = {"reason": "unrelated render failure"}
                if label != "unrelated":
                    upstream = events[stream.index(label)] if label in stream else key(label)
                    detail = {"reason": "waiting for private-transfer", "upstreamEvent": upstream}
                lease = ledger.claim("metrics", event=event, now=now)
                assert ledger.settle(lease, "retry", detail, delay=300, now=now)
    return events, waits, now


def cpu():
    return time.process_time() + sum(resource.getrusage(resource.RUSAGE_CHILDREN)[:2])


def readback(authority, stream, receipts, events, waits, now):
    """Read durable rows independently of the consumer's return value."""
    path = (authority.directory / "events.sqlite").as_uri()
    db = sqlite3.connect(path + "?mode=ro", uri=True)
    try:
        transfers = db.execute("""SELECT event,state,tries,detail,created,due FROM deliveries
                                   WHERE consumer='private-transfer' ORDER BY rowid""").fetchall()
        metrics = db.execute("SELECT event,state,due FROM deliveries WHERE consumer='metrics'").fetchall()
    finally:
        db.close()
    end = time.time()
    expected = min(LIMIT, stream.index("retry") + 1 if "retry" in stream else len(stream))
    if [t[0] for t in transfers] != events or [r["event"] for r in receipts] != events[:expected]:
        raise ValueError("unexpected operation count or order")
    for i, (event, state, tries, detail, created, due) in enumerate(transfers):
        outcome = "pending" if i >= expected else "retry" if stream[i] == "retry" else "done"
        if state != outcome or tries != int(i < expected):
            raise ValueError("durable attempt disagrees with expected outcome")
        if i < expected and receipts[i]["state"] != outcome:
            raise ValueError("lost settlement")
        if state == "done":
            settled = json.loads(detail)
            if settled["verified"] != int(bool(stream[i])) or settled["occurrences"] != ([stream[i]] if stream[i] else []):
                raise ValueError("private transfer receipt does not account for its bindings")
        if state == "retry" and due <= now:
            raise ValueError("retry lost its backoff")
    wake = []
    if len(metrics) != len(waits):
        raise ValueError("metric delivery count changed")
    for event, state, due in metrics:
        label = waits[event]
        if label == "deadline":
            if state != "pending" or due != now + 1200:
                raise ValueError("pending metric deadline moved")
        elif state == "retry" and due == 0:
            wake.append(label)
        elif state != "retry" or due != now + 300:
            raise ValueError("metrics retry deadline changed")
    wanted = sorted(set(stream[:expected]) & {"slow", "retry"})
    if sorted(wake) != wanted:
        raise ValueError(f"metrics woke {sorted(wake)}, expected {wanted}")
    counts = Counter(t[1] for t in transfers)
    ages = [end - max(created, due) for _, state, _, _, created, due in transfers if state == "pending"]
    return {"done": counts["done"], "retry": counts["retry"], "pending": counts["pending"],
            "woken": wanted, "oldestDueSeconds": max(ages, default=None)}


def measure(stream, shape):
    with scratch("maintenance-benchmark-") as folder:
        root = Path(folder)
        subprocess.run(["git", "init", "--quiet", str(root)], check=True)
        authority = Meter(root)
        if not authority.directory.resolve().is_relative_to(root.resolve()):
            raise ValueError("measurement needs its own writer")
        events, waits, now = seed(authority, stream)
        receipts = []
        authority.counts.clear()
        with patch.object(writer_effects.artifacts, "Archive", Archive):
            start, initial_cpu = time.perf_counter(), cpu()
            for _ in range(LIMIT if shape == "single" else 1):
                authority.counts["consume"] += 1
                rows = writer_effects.consume(None, authority, "private-transfer", 1 if shape == "single" else LIMIT)
                receipts.extend(rows)
                if not rows or rows[-1]["state"] != "done":
                    break
            elapsed, used = time.perf_counter() - start, cpu() - initial_cpu
        result = readback(authority, stream, receipts, events, waits, now)
        return {**authority.counts, **result, "wallMs": elapsed * 1000, "cpuMs": used * 1000}


def arm(scenario, shape):
    stream = SCENARIOS[scenario]
    samples = [measure(stream, shape) for _ in range(WARM + 1)]
    report = {}
    for field, first in samples[0].items():
        values = [row[field] for row in samples[1:]]
        if field in ("wallMs", "cpuMs", "lockWaitMs", "lockHeldMs", "oldestDueSeconds") and first is not None:
            report[field] = {k: round(v, 3) for k, v in {
                "first": first, "p50": statistics.median(values),
                "p95": sorted(values)[math.ceil(.95 * len(values)) - 1], "max": max(values)}.items()}
        elif all(value == first for value in values):
            report[field] = first
        else:
            raise ValueError(f"inconsistent {field}")
    return {**report, "peakKiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "largestChildKiB": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss}


def benchmark():
    # Avoid carrying an operator's Git destination into the temporary fixture.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    output = {"warmSamples": WARM, "cap": LIMIT, "simulatedDelayMs": 25}
    started = time.monotonic()
    for scenario in SCENARIOS:
        output[scenario] = {}
        for shape in ("single", "batch"):
            remaining = 55 - (time.monotonic() - started)
            raw = subprocess.check_output([sys.executable, "-B", __file__, scenario, shape],
                                          env=env, timeout=max(.1, remaining))
            output[scenario][shape] = json.loads(raw)
    return {**output, "seconds": round(time.monotonic() - started, 3)}


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] in SCENARIOS and sys.argv[2] in ("single", "batch"):
        print(json.dumps(arm(*sys.argv[1:])))
    elif len(sys.argv) == 1:
        print(json.dumps(benchmark(), indent=2))
    else:
        raise SystemExit(__doc__)
