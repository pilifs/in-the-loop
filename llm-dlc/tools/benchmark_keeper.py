"""Compare a watcher pass and delegated collection in disposable jj workspaces.

A stand-in pipeline exposes one urgent job beside two ordinary completions.
The clock starts when all three are visible. The commit stand-in runs jj.
This measures the keeper and independent tree readback. The stand-ins lack
canonical admission, archive verification, staged release and live runner I/O.
"""
import json
import math
import os
import resource
import statistics
import time
from unittest import mock

from test_queue_keeping import KeepingTheQueue
import queue_keeping
import keeper_receipts


def cpu():
    return time.process_time() + sum(resource.getrusage(resource.RUSAGE_CHILDREN)[:2])


def sample(service):
    fixture = KeepingTheQueue()
    fixture.setUp()
    try:
        root = fixture.root
        if not (root / ".jj").is_dir() or (root / ".git/itl-writer-v1").exists():
            raise ValueError("the measurement requires an isolated test checkout")
        fixture.run.update(verification="on", legs=[{}], memberGeneration=2)
        jobs = [fixture.JOB, fixture.OTHER, "20260101-000002-ordinary"]
        for job in jobs:
            fixture.back(job, "passed")
        issued, visible = [], []
        original_view, submit = queue_keeping.queue, keeper_receipts.Operation.submit

        def job_view(folder):
            status = original_view(folder)
            visible.append(time.monotonic())
            for item in status["jobs"]:
                item["submitted"] = {"run": "single-made-up"}
                item["batch"] = {"id": "fixture"}
                item["purpose"] = "resolve" if item["id"] == jobs[0] else "build"
                item["result"] = {"status": "passed", "finishedAt": queue_keeping.conductor.now()}
            return status

        def admit(op, *args):
            start = time.monotonic()
            result = submit(op, *args)
            issued.append(time.monotonic() - start)
            return result

        with (mock.patch.object(queue_keeping, "queue", job_view),
              mock.patch.object(keeper_receipts.Operation, "submit", admit)):
            start, initial = time.monotonic(), cpu()
            output = queue_keeping.keep(root, service=service, authorize=lambda _: True)
            elapsed, used = time.monotonic() - start, cpu() - initial
        outcome, = output["outcomes"]
        admission, = issued
        if sorted(output["collected"]) != jobs or outcome["state"] != "confirmed":
            raise ValueError("collection did not confirm all jobs")
        for job in jobs:
            record = fixture.jj(root, "file", "show", "-r", "@-", f"verification/results/{job}/result.json")
            if json.loads(record)["status"] != "passed":
                raise ValueError("receipt mismatch")
        return {"views": len(visible), "observed": visible[0] - start, **outcome["seconds"],
                "admissionAndReadback": admission, "cpu": used, "wall": elapsed}
    finally:
        fixture.tearDown()
        fixture.doCleanups()


def benchmark(warm=5):
    groups = {"watcher": [], "service": []}
    for n in range(warm + 1):
        for mode in (reversed(groups) if n % 2 else groups):
            groups[mode].append(sample(mode == "service"))
    output = {"warm": warm, "unit": "ms", "receiptsPerPass": 3}
    for mode, rows in groups.items():
        if any(r["views"] != rows[0]["views"] for r in rows):
            raise ValueError("inconsistent pipeline count")
        report = {"views": rows[0]["views"]}
        for key in rows[0].keys() - {"views"}:
            first, *values = [round(row[key] * 1000, 3) for row in rows]
            report[key] = dict(first=first, p50=statistics.median(values),
                               p95=sorted(values)[math.ceil(warm * .95) - 1], maximum=max(values))
        output[mode] = report
    return {**output, "peakKiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "largestChildKiB": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss}


if __name__ == "__main__":
    for name in list(os.environ):
        if name.startswith("GIT_"):
            os.environ.pop(name)
    print(json.dumps(benchmark(), sort_keys=True))
