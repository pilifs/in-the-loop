#!/usr/bin/env python3
"""Linux release probe. Run ITL_LAB_BIN=/absolute/path/to/itl python3 -B bench.py.

Reuses the disposable Git/XDG fixture in test_cli.py. Hooks measure subprocess
launch through exit, including scheduling under load. Bulk measures one
prepared request through its durability reply. No setup or export is timed.
"""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, ExitStack
from hashlib import sha256
import argparse
import json
import math
import multiprocessing
import os
from pathlib import Path
import re
import signal
import subprocess
from threading import Barrier as ThreadGate
from time import perf_counter, sleep

from test_cli import InboxCLI


# Leave room for both capture modes under the lab's single-segment limit.
MAX_DEPTH = 500_000 - 2*(128 + 32*8)


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def metrics(times):
    samples = sorted(times)
    return dict(n=len(samples), **{f"p{n}_ms": round(1000*samples[math.ceil(n*len(samples)/100)-1], 3)
                                   for n in (50, 95, 99, 100)})


@contextmanager
def worker(case, command):
    def timeout(*_):
        raise TimeoutError(f"stalled {command}")

    previous = signal.signal(signal.SIGALRM, timeout)
    with subprocess.Popen([*case.cli, command], cwd=case.tree, env=case.env, stdout=subprocess.PIPE,
                          stdin=subprocess.PIPE if command == "bulk" else subprocess.DEVNULL) as proc:
        signal.alarm(120)
        try:
            yield proc
            check(proc.wait(timeout=20) == 0, f"{command} failed")
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, previous)
            if proc.poll() is None:
                proc.kill()


def prefill(case, depth):
    ids = [sha256(f"bulk-{i}".encode()).hexdigest() for i in range(depth)]
    batches = []
    for start in range(0, depth, 512):
        rows = [dict(id=ids[i], session=f"{i%1024:032x}", client="codex", kind="ToolStarted", at_ms=i+1)
                for i in range(start, min(start+512, depth))]
        batches.append((start+len(rows), json.dumps(rows, separators=(",", ":")).encode()+b"\n"))

    times = []
    with worker(case, "bulk") as proc:
        for end, data in batches:
            start = perf_counter()
            proc.stdin.write(data)
            proc.stdin.flush()
            reply = proc.stdout.readline()
            times.append(perf_counter() - start)
            head = json.loads(reply)
            check(head["next"] == end and re.fullmatch("[0-9a-f]{64}", head["sha256"]), "bad receipt")
        proc.stdin.close()
    check(all(f.stat().st_size == 0 for f in case.lanes.glob("*.lane")), "bulk wrote the inbox")
    check(json.loads(case.invoke("export").splitlines()[0])["sha256"] == head["sha256"], "bulk head lost")
    return ids, dict(batch_limit=512, events_per_s=round(depth/sum(times)), **metrics(times))


def expected_id(key, width, strict, hot):
    """Compute the roster from the intended calls before issuing any hook."""
    def handle(*parts):
        return sha256("\0".join(("itl-hook/v1", *parts)).encode()).hexdigest()[:32]

    session = handle("session", "codex", f"agent-{0 if hot else key % width}")
    call = handle("call", session, f"{width}-{strict}-{key}")
    return sha256(f"shadow/v1\0codex\0{session}\0{call}/start".encode()).hexdigest()


def init_worker(gate, command, directory, env, width, strict, hot):
    global RUN
    RUN = gate, command, directory, env, width, strict, hot


def once(key):
    gate, command, directory, env, width, strict, hot = RUN
    payload = json.dumps(dict(hook_event_name="PreToolUse", tool_name="Bash",
                              session_id=f"agent-{0 if hot else key%width}", tool_use_id=f"{width}-{strict}-{key}",
                              turn_id="turn", tool_input={"command": "true"})).encode()
    gate.wait(timeout=12)
    start = perf_counter()
    try:
        result = subprocess.run(command, cwd=directory, env=env, input=payload,
                                capture_output=True, timeout=6)
    except subprocess.TimeoutExpired:
        return "Timeout", None, perf_counter() - start
    elapsed = perf_counter() - start
    if result.returncode:
        busy = result.stderr.strip() == b"itl: inbox lane lock timed out"
        return "Busy" if busy else "Error", None, elapsed
    reply = json.loads(result.stdout)
    return reply["status"], reply.get("id"), elapsed


def captures(case, width, strict, launcher, hot=False, control=False):
    command = [*case.cli, "capture", "codex"] + (["--strict"] if strict else [])
    env = dict(case.env, ITL_HOOKS="off") if control else case.env
    args = command, case.tree, env, width, strict, hot
    keys = range(128 if width == 1 else width*8)
    roster = [expected_id(key, width, strict, hot) for key in keys]
    # Independent parents remove the single Python interpreter's
    # scheduling/pipe contention from the coordinated spawn test.
    if launcher == "process":
        context = multiprocessing.get_context("fork")
        with context.Pool(width, initializer=init_worker,
                          initargs=(context.Barrier(width), *args)) as pool:
            results = pool.map(once, keys, chunksize=1)
    else:
        init_worker(ThreadGate(width), *args)
        with ThreadPoolExecutor(max_workers=width) as pool:
            results = list(pool.map(once, keys))
    counts = Counter(status for status, _, _ in results)
    if control:
        return dict(clients=width, statuses=counts, ok=counts["Ignored"] == len(results),
                    **metrics([r[2] for r in results]))
    mismatches = sum(key != wanted for (status, key, _), wanted in zip(results, roster, strict=True)
                     if status in ("Queued", "Staged") or key is not None)
    refusals = len(results) - counts["Queued"] - counts["Staged"]
    return roster, dict(clients=width, strict=strict, statuses=counts, refusals=refusals,
                        receipt_mismatches=mismatches, **metrics([r[2] for r in results]))


def reconcile(ids, header, rows):
    """Compare every intended occurrence, including calls without a receipt."""
    expected = Counter(ids)
    actual = Counter(row["id"] for row in rows)
    missing = (expected - actual).total()
    duplicates = len(rows) - len(actual)
    unexpected = sum(n for key, n in actual.items() if key not in expected)
    header_ok = (header["format"] == "itl-shadow/v1" and header["next"] == len(rows)
                 and bool(re.fullmatch("[0-9a-f]{64}", header["sha256"])))
    return dict(roster_ok=header_ok and expected == actual and not duplicates,
                expected=len(ids), verified_distinct=len(actual), missing=missing,
                duplicates=duplicates, unexpected=unexpected, header_ok=header_ok)


def sizes(directory):
    files = [path.stat() for path in directory.rglob("*") if path.is_file()]
    return dict(logical=sum(s.st_size for s in files), allocated=sum(s.st_blocks*512 for s in files))


def trial(depth, launcher, hot=False):
    case = InboxCLI()
    with ExitStack() as cleanup:
        cleanup.callback(case.doCleanups)
        case.setUp()
        ids, bulk = prefill(case, depth) if depth else ([], None)
        controls = [captures(case, w, False, launcher, hot, control=True) for w in (1, 32)]
        live, = case.state.rglob("live")
        prior = live.stat().st_mtime_ns
        hooks = []
        cold = perf_counter()
        with worker(case, "record") as proc:
            deadline = perf_counter()+15
            while live.stat().st_mtime_ns == prior:
                check(proc.poll() is None and perf_counter() < deadline, "recorder failed to warm")
                sleep(.01)
            ready = perf_counter()-cold
            for strict in (False, True):
                for width in (1, 32):
                    intended, stats = captures(case, width, strict, launcher, hot)
                    ids.extend(intended)
                    hooks.append(stats)
                    check(proc.poll() is None, "recorder exited mid-trial")

        start = perf_counter()
        raw = case.invoke("export")
        export_s = perf_counter()-start
        header, *rows = map(json.loads, raw.splitlines())
        roster = reconcile(ids, header, rows)
        refusals = sum(h["refusals"] for h in hooks)
        ok = (roster["roster_ok"] and not refusals and all(c["ok"] for c in controls)
              and all(not h["receipt_mismatches"]
                      and h["statuses"]["Staged" if h["strict"] else "Queued"] == h["n"]
                      for h in hooks))
        return dict(ok=ok, initial_events=depth, opt_out_controls=controls, bulk=bulk, captures=hooks,
                    hot_session=hot, cold_to_healthy_s=ready, verified_export_s=export_s,
                    refusals=refusals, **roster,
                    bytes=dict(inbox=sizes(case.lanes), private=sizes(live.parent),
                               journal=(live.parent/"observations-v1").stat().st_size))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--depth", default=56_000, type=int)
    parser.add_argument("--launcher", choices=["process", "thread"], default="process")
    parser.add_argument("--hot-session", action="store_true", help="send all hook calls to one session")
    args = parser.parse_args()
    exe = Path(os.environ.get("ITL_LAB_BIN", ""))
    if not exe.is_absolute() or not exe.is_file() or not 0 < args.depth <= MAX_DEPTH:
        parser.error(f"use an absolute ITL_LAB_BIN and a depth from 1 to {MAX_DEPTH}")
    runs = [trial(d, args.launcher, args.hot_session) for d in (0, args.depth)]
    print(json.dumps(dict(launcher=args.launcher, binary_sha256=sha256(exe.read_bytes()).hexdigest(), trials=runs)))
    raise SystemExit(0 if all(run["ok"] for run in runs) else 1)
