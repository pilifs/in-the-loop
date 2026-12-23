#!/usr/bin/env python3
"""Private end-to-end shadow probe, with bounded index lag and a storage check.

All events are unique in a new, exclusively owned stream. A head advance
equal to the request size lets this fixture index its own submitted rows.
This shortcut is invalid for a general stream with retries or other writers.
Compare the entire index with verified replay after the timed run.
"""

from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
from queue import Queue
import sqlite3
import subprocess
from time import perf_counter

from bench import check, worker, sizes, metrics
from test_cli import InboxCLI
import projection as sql


def compress(path):
    raw = path.read_bytes()
    encoded = subprocess.run(["zstd", "-q", "-T1", "-3", "-c"], input=raw,
                             capture_output=True, check=True).stdout
    decoded = subprocess.run(["zstd", "-q", "-d", "-c"], input=encoded,
                             capture_output=True, check=True).stdout
    check(decoded == raw, "compression changed canonical bytes")
    return dict(raw=len(raw), zstd3=len(encoded), exact=True)


def generate(n, batch):
    for start in range(0, n, batch):
        rows = [dict(id=sha256(f"bulk-{i}".encode()).hexdigest(), session=f"{i%1024:032x}",
                     client="codex", kind="ToolStarted", at_ms=i+1)
                for i in range(start, min(n, start+batch))]
        yield rows, json.dumps(rows, separators=(",", ":")).encode() + b"\n"


def index(path, initial, feed):
    peak, head = 0, initial
    with sql.open_index(path, head) as db:
        while True:
            item = feed.get(timeout=30)
            if item is None:
                return perf_counter(), peak, head
            after, rows = item
            sql.advance(db, head, after, rows)
            head = after
            peak = max(peak, sizes(path.parent)["logical"])


def probe(batches):
    with ExitStack() as stack:
        case = InboxCLI()
        stack.callback(case.doCleanups)
        case.setUp()
        cache = case.base / "cache"
        cache.mkdir(mode=0o700)
        path, initial = sql.rebuild(cache, BytesIO(case.invoke("export")))
        feed = Queue(maxsize=8)
        timing = []
        with ThreadPoolExecutor(max_workers=1) as pool, worker(case, "bulk") as proc:
            job = pool.submit(index, path, initial, feed)
            before = initial
            start = perf_counter()
            try:
                for rows, payload in batches:
                    sent = perf_counter()
                    proc.stdin.write(payload)
                    proc.stdin.flush()
                    receipt = json.loads(proc.stdout.readline())
                    committed = perf_counter()
                    timing.append(committed-sent)
                    after = sql.Head(before.stream, **receipt)
                    check(after.next == before.next+len(rows), "unexpected group count")
                    if job.done():
                        job.result()
                    feed.put((after, rows), timeout=15)
                    before = after
            finally:
                proc.stdin.close()
                if not job.done():
                    feed.put(None, timeout=15)
            projected, peak, head = job.result()
        check(head == before, "wrong projection head")
        cold = perf_counter()
        raw = case.invoke("export")
        export_s = perf_counter() - cold
        header, *actual = map(json.loads, raw.splitlines())
        check(header == dict(format="itl-shadow/v1", **vars(head)), "wrong verified head")
        check(actual == [row for rows, _ in batches for row in rows], "wrong journal order or content")
        cold = perf_counter()
        rebuilt, new_head = sql.rebuild(cache, BytesIO(raw))
        rebuild_s = perf_counter() - cold
        check(new_head == head, "wrong rebuilt head")
        for candidate in (path, rebuilt):
            with sql.open_index(candidate, head) as db:
                it = sql.ordered(db)
                for i, row in enumerate(actual):
                    check(next(it) == (i, bytes.fromhex(row["id"]), bytes.fromhex(row["session"])),
                          "projection mismatch")
        body, = case.state.rglob("observations-v1")
        pin, = case.state.rglob("witness-v1")
        return dict(rows=head.next, verified_all_rows=True, commit_s=committed-start,
                    projected_s=projected-start, projected_per_s=round(head.next/(projected-start)),
                    request_to_reply=metrics(timing), index_bytes=path.stat().st_size,
                    index_peak_observed_bytes=peak, rebuilt_bytes=rebuilt.stat().st_size,
                    verified_export_s=export_s, rebuild_s=rebuild_s,
                    private_bytes=sizes(body.parent), journal=compress(body), witness=compress(pin))


if __name__ == "__main__":
    exe = Path(os.environ.get("ITL_LAB_BIN", ""))
    if not exe.is_absolute() or not exe.is_file():
        raise SystemExit("set ITL_LAB_BIN to the absolute path of a Linux inbox-lab build")
    prepared = list(generate(56_000, 512))
    print(json.dumps(dict(binary_sha256=sha256(exe.read_bytes()).hexdigest(),
                          sqlite=sqlite3.sqlite_version, batch=512, queue_capacity=8,
                          runs=[probe(prepared) for _ in range(3)])))
