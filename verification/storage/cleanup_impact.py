"""Compare one fixed TLC proof with and without a concurrent cleanup, inside one queue allocation."""
from __future__ import annotations

import hashlib
import json
import multiprocessing
import os
from pathlib import Path
import re
import resource
import shutil
import statistics
import subprocess
import tempfile
import time

MODEL = "TwoPhaseCommit"
CONFIG = MODEL + "Crash.cfg"
STATES = 3448  # examples/apps/quorum/README.md, coordinator crashes, three participants
PROBE_FILES = 10_000
FILES = (CONFIG, MODEL + ".tla", "TCommit.tla", "CoordinatorContract.tla", "RecoveryContract.tla", "ParticipantContract.tla")
VERDICT = "Model checking completed. No error has been found."


def check_proof(output):
    matches = re.findall(r"([0-9,]+) distinct states found", output)
    if output.count(VERDICT) != 1 or not matches or int(matches[-1].replace(",", "")) != STATES:
        raise ValueError("TLC did not confirm the expected verdict and state count")


def proof(directory, jar, unpack, fingerprint):
    with tempfile.TemporaryDirectory(dir=directory) as tmp:
        work = Path(tmp) / "export"
        work.mkdir()
        for name in FILES:
            shutil.copyfile(directory / name, work / name)
        command = ["java", "-Xmx768m", "-XX:+UseParallelGC", "-XX:ActiveProcessorCount=1", "-cp", str(jar),
                   "tlc2.TLC", "-workers", "1", "-fp", "0", "-config", CONFIG, MODEL + ".tla"]
        cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
        start = time.monotonic()
        unpack(work)
        prepared = time.monotonic()
        # Give TLC a separate directory for its temporary state, as the
        # fingerprint should compare only immutable proof inputs.
        done = subprocess.run(command, cwd=work, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
        checked = time.monotonic()
        inventory = fingerprint(work / "data")
        end = time.monotonic()
        used = resource.getrusage(resource.RUSAGE_CHILDREN)
        if not inventory or inventory["files"] != PROBE_FILES or inventory["bytes"] != PROBE_FILES * 38_000:
            raise ValueError("incomplete proof export")
        if done.returncode or VERDICT not in done.stdout:
            raise ValueError(f"TLC failed ({done.returncode}). Last output\n{done.stdout[-1200:]}")
        check_proof(done.stdout)
        for line in done.stdout.splitlines():
            if VERDICT in line or " distinct states found" in line and "states generated" in line:
                print(line, flush=True)
        return {"start": start, "end": end, "seconds": end - start, "states": STATES, "export": inventory,
                "unpack": prepared - start, "tlc": checked - prepared, "fingerprint": end - checked,
                "cpuSeconds": used.ru_utime + used.ru_stime - cpu.ru_utime - cpu.ru_stime}


def summarize(before, concurrent, after, interval):
    """The proof must finish inside the cleanup interval to count as a concurrent sample."""
    left, right = interval
    controls = before + after
    if (not before or not after or not left < right or
            any(row["states"] != STATES or not row["end"] > row["start"] for row in controls + concurrent)
            or any(row["end"] > left for row in before) or any(row["start"] < right for row in after)):
        raise ValueError("invalid proof comparison")
    overlap = []
    for row in concurrent:
        row["overlapSeconds"] = max(0, min(row["end"], right) - max(row["start"], left))
        if left <= row["start"] and row["end"] <= right:
            overlap.append(row)
    if not overlap:
        raise ValueError("no complete proof ran during cleanup")
    if any(row["export"] != before[0]["export"] for row in controls + concurrent):
        raise ValueError("proof inputs changed between samples")
    def comparison(field):
        def median(rows):
            return statistics.median(row[field] for row in rows)
        control, busy = median(controls), median(overlap)
        if control <= 0 or busy <= 0:
            raise ValueError("missing elapsed time for " + field)
        return {"beforeSeconds": median(before), "afterSeconds": median(after), "baselineSeconds": control,
                "concurrentSeconds": busy, "deltaSeconds": busy - control, "deltaPercent": 100 * (busy / control - 1)}
    return {**comparison("seconds"), "completeConcurrent": len(overlap),
            "phases": {key: comparison(key) for key in ("unpack", "tlc", "fingerprint")}}


def background(trim, result):
    """Run the real disposable pass at the same CPU and disk priority as the watching worker."""
    os.nice(10)
    subprocess.run(["ionice", "-c3", "-p", str(os.getpid())], check=True)
    start = time.monotonic()
    outcome = trim()
    end = time.monotonic()
    result.write_text(json.dumps({"interval": [start, end], "pass": outcome}))


def compare(directory, trim, sample):
    """Warm the model, bracket the pass with controls and retain the raw intervals."""
    warmup = sample()
    before = [sample() for _ in range(3)]
    result = directory / "worker.json"
    # The trial is single threaded here. The child inherits the synthetic
    # router and archive stand-in. It opens its own storage transactions.
    child = multiprocessing.get_context("fork").Process(target=background, args=(trim, result))
    concurrent = []
    child.start()
    try:
        while child.is_alive():
            concurrent.append(sample())
        child.join()
        if child.exitcode:
            raise RuntimeError(f"cleanup process exited {child.exitcode}")
    finally:
        if child.is_alive():
            child.terminate()
            child.join()
        child.close()
    report = json.loads(result.read_bytes())
    after = [sample() for _ in range(3)]
    summary = summarize(before, concurrent, after, report["interval"])
    return report["pass"], {"warmup": warmup, "before": before, "during": concurrent, "after": after,
                            "cleanupInterval": report["interval"], "summary": summary}


def measure(trim, unpack, fingerprint):
    root = Path.cwd()
    if not os.environ.get("VERIFY_JOB_ID") or Path(os.environ["VERIFY_WORKDIR"]).resolve() != root:
        raise ValueError("the concurrent TLC measurement requires a queue job in its export")
    jar = Path(os.environ["TLA2TOOLS_JAR"]).resolve(strict=True)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        directory = Path(tmp)
        specs = root / "examples/apps/quorum/spec"
        for name in FILES:
            shutil.copyfile(specs / name, directory / name)
        hashes = {name: hashlib.sha256((directory / name).read_bytes()).hexdigest() for name in FILES}
        outcome, record = compare(directory, trim, lambda: proof(directory, jar, unpack, fingerprint))
        record.update(model=MODEL, config=CONFIG, inputSha256=hashes, jarSha256=hashlib.sha256(jar.read_bytes()).hexdigest(),
                      job=os.environ["VERIFY_JOB_ID"], source=os.environ["VERIFY_SOURCE_COMMIT"])
        return outcome, record
