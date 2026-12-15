"""Compare an isolated observer with independent fixture counts and warm CLI reads.

Run with python3 llm-dlc/tools/benchmark_upcoming.py. No real queue, controller,
model, collector or service setting participates in this measurement.
"""
import argparse
from contextlib import contextmanager
import json
import math
from pathlib import Path
import resource
import shutil
import statistics
import subprocess
import sys
import time

from commit_writer import Authority
import queue_state
import writer_upcoming as upcoming
from writer_workspace import scratch


@contextmanager
def fixture(njobs, count):
    with scratch("upcoming-benchmark-") as folder:
        root = Path(folder)
        subprocess.run(["git", "init", "--quiet", str(root)], check=True)
        authority = Authority(root)
        base = authority.descriptor({"kind": "fixture"})
        authority.initialize(base, "upcoming-fixture")
        queue = root / queue_state.QUEUE
        queue.parent.mkdir(parents=True)
        queue.write_text(json.dumps({"entries": [queue_state.new_entry("alpha"), queue_state.new_entry("beta")]}))
        with authority.ledger() as ledger:
            authority.reconcile(ledger)
            with ledger.transaction():
                for i in range(count):
                    event = ledger.fact("upcoming-fixture", "ProjectionRequested", "metrics", str(i),
                                        {"revision": base}, ["metrics"])
                    if i % 20:
                        ledger.cover(event["id"], "metrics", {"state": "covered"})
        (authority.directory / "maintenance-health.json").write_text(json.dumps({
            "schema": "maintenance-health/v1", "heartbeat": time.time(), "state": "active",
            "interval": 15, "verification": "watcher", "polling": "watcher-only"}))
        jobs = {"schema": "itl-job-lifecycle/v1", "idle": False, "runner": {"atWork": True},
                "snapshot": {"queueHeads": [base], "revision": base,
                             "views": dict.fromkeys(("queue", "live", "collected", "otherHeads"), "available")},
                "jobs": [{"id": f"20261215-110000-sample-{i}", "state": "collected" if i % 20 else "queued",
                          "result": {"status": "passed"} if i % 20 else None,
                          "submitted": {"session": "private-placeholder"}, "batch": "test-series",
                          "title": "a private job title", "why": "private job note"} for i in range(njobs)]}
        yield authority, jobs


def distribution(samples):
    return {"n": len(samples), "p50": round(statistics.median(samples), 3),
            "p95": round(sorted(samples)[math.ceil(.95 * len(samples)) - 1], 3), "max": round(max(samples), 3)}


def benchmark(n):
    with fixture(4000, 3300) as (writer, jobs), scratch("upcoming-producer-") as workspace:
        agent = Path(workspace) / "agent"
        for args in (["git", "init", "--colocate", "."],
                     ["workspace", "add", "--colocate", "--name", "agent", str(agent)]):
            subprocess.run(["jj", *args], cwd=writer.root, check=True, capture_output=True)
        tools = Path(__file__).resolve().parent
        for source in (tools, tools.parents[1] / "jobs", tools.parents[1] / "verification"):
            for f in source.glob("**/*.py" if source == tools else "*.py"):
                if not f.name.startswith("test_"):
                    target = agent / f.relative_to(tools.parents[1])
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(f, target)
        tripwire = "from pathlib import Path\nPath('unwanted-pipeline-call').touch()\nraise SystemExit(9)\n"
        for checkout in (writer.root, agent):
            (checkout / "jobs").mkdir(exist_ok=True)
            (checkout / "jobs/pipeline.py").write_text(tripwire)
        at = time.perf_counter()
        if not upcoming._refresh(writer, read_jobs=lambda root: jobs):
            raise ValueError("fixture moved during observation")
        build = time.perf_counter() - at
        parser = argparse.ArgumentParser()
        upcoming.configure(parser.add_subparsers(dest="action"))
        args = parser.parse_args(["upcoming"])
        doc = upcoming.read(writer, args)
        assert doc["state"] == "observed", (doc.get("reason"), doc.get("sources"), doc.get("reasons"))
        assert doc["pipeline"]["jobs"] == 4000 and doc["writer"]["deliveries"] == 3300
        assert doc["queue"]["activeFamily"] is None and doc["writer"]["consumers"][0]["outstanding"] == 165
        frozen = upcoming._boundary(writer, writer.root, [])
        command = [sys.executable, "llm-dlc/tools/sync.py", "writer", "upcoming"]

        def sample(*args):
            start = time.perf_counter()
            output = subprocess.check_output([*command, *args], cwd=agent)
            return (time.perf_counter() - start) * 1000, len(output)
        started = resource.getrusage(resource.RUSAGE_CHILDREN)
        cold, size = sample()
        _, json_size = sample("--json")
        warm = [sample()[0] for _ in range(n)]
        used = resource.getrusage(resource.RUSAGE_CHILDREN)
        assert not any((r / "unwanted-pipeline-call").is_file() for r in (agent, writer.root))
        assert frozen == upcoming._boundary(writer, writer.root, [])
        return {"jobs": 4000, "deliveries": 3300, "cacheBytes": (writer.directory / upcoming.CACHE).stat().st_size,
                "coldMs": round(cold, 3), "warmMs": distribution(warm), "outputBytes": size,
                "jsonBytes": json_size, "observerMs": round(1000 * build, 3),
                "childCpuSeconds": round(used.ru_utime + used.ru_stime - started.ru_utime - started.ru_stime, 3),
                "largestChildKiB": used.ru_maxrss, "pipelineCallsPerRead": 0}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--samples", type=int, default=100)
    print(json.dumps(benchmark(p.parse_args().samples), indent=2))
