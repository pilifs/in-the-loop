"""Measure a Pelican run on Linux and compare saved runs without calling a model."""
from argparse import ArgumentParser
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import resource
from threading import Event, Lock
import time


def _tree():
    """Walk each thread's children. An exiting child can disappear between reads."""
    todo = [os.getpid()]
    seen = set()
    pages = denied = 0
    while todo:
        pid = todo.pop()
        if pid in seen:
            continue
        proc = Path("/proc") / str(pid)
        try:
            pages += int((proc / "statm").read_text().split()[1])
            seen.add(pid)
            for thread in (proc / "task").iterdir():
                try:
                    todo.extend(map(int, (thread / "children").read_text().split()))
                except (ProcessLookupError, FileNotFoundError):
                    continue
                except PermissionError:
                    denied += 1
        except (ProcessLookupError, FileNotFoundError):
            continue
        except PermissionError:
            denied += 1
    return len(seen), pages * os.sysconf("SC_PAGE_SIZE"), denied


def _host_ticks():
    # Guest ticks are already included in user and nice on Linux.
    with open("/proc/stat") as f:
        ticks = list(map(int, f.readline().split()[1:9]))
    return sum(ticks), ticks[3] + ticks[4]


def _usage():
    own = resource.getrusage(resource.RUSAGE_SELF)
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    return dict(cpu_seconds=own.ru_utime + own.ru_stime + children.ru_utime + children.ru_stime,
                child_cpu_seconds=children.ru_utime + children.ru_stime,
                read_blocks=own.ru_inblock + children.ru_inblock,
                written_blocks=own.ru_oublock + children.ru_oublock)


class Meter:
    """One driver per process. Join workers and reap children before leaving the block."""

    def __init__(self, directory: Path, interval=0.5):
        self.directory = directory
        self.interval = interval
        self.stop = Event()
        self.lock = Lock()
        self.active = self.calls = self.peak = 0
        self.call_seconds = 0.0
        self.samples = self.max_rss = self.max_processes = 0
        self.denied = 0
        self.min_available = math.inf

    @contextmanager
    def call(self):
        """Record slot occupancy even when a call finishes between samples."""
        with self.lock:
            self.calls += 1
            self.active += 1
            self.peak = max(self.active, self.peak)
            start = time.monotonic()
        try:
            yield
        finally:
            with self.lock:
                self.call_seconds += time.monotonic() - start
                self.active -= 1

    def _sample(self, file):
        processes, rss, denied = _tree()
        available = next(int(line.split()[1]) * 1024 for line in Path("/proc/meminfo").read_text().splitlines()
                         if line.startswith("MemAvailable:"))
        self.samples += 1
        self.denied += denied
        self.max_rss = max(self.max_rss, rss)
        self.max_processes = max(self.max_processes, processes)
        self.min_available = min(self.min_available, available)
        ticks, idle = _host_ticks()
        row = dict(seconds=round(time.monotonic() - self.start, 6), calls_active=self.active,
                   processes=processes, rss_bytes=rss, available_bytes=available, denied_reads=denied,
                   host_ticks=ticks, host_idle_ticks=idle, load_1m=os.getloadavg()[0])
        print(json.dumps(row), file=file, flush=True)

    def _monitor(self):
        with (self.directory / "samples.jsonl").open("x") as file:
            self._sample(file)
            while not self.stop.wait(self.interval):
                self._sample(file)
            self._sample(file)

    def __enter__(self):
        self.before = _usage()
        self.ticks, self.idle = _host_ticks()
        self.start = time.monotonic()
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.job = self.pool.submit(self._monitor)
        return self

    def __exit__(self, exc_type, exc, tb):
        self.stop.set()
        self.pool.shutdown()
        self.job.result()
        seconds = time.monotonic() - self.start
        ticks, idle = _host_ticks()
        busy = None if ticks == self.ticks else 100 * (1 - (idle - self.idle) / (ticks - self.ticks))
        delta = {k: round(v - self.before[k], 6) for k, v in _usage().items()}
        summary = dict(seconds=round(seconds, 6), exception=exc_type.__name__ if exc_type else None,
                       calls=self.calls, peak_calls=self.peak, call_seconds=round(self.call_seconds, 6),
                       interval_seconds=self.interval, samples=self.samples,
                       peak_processes=self.max_processes, peak_rss_bytes=self.max_rss, denied_reads=self.denied,
                       min_available_bytes=self.min_available, host_busy_percent=busy,
                       affinity_cpus=len(os.sched_getaffinity(0)), **delta)
        with (self.directory / "resources.json").open("x") as file:
            print(json.dumps(summary, indent=2), file=file)


def _usage_total(events, key):
    values = [(event.get("usage") or {}).get(key) for event in events]
    known = [v for v in values if v is not None]
    if not known:
        return "—"
    total = f"${sum(known):.5f}" if key == "usd" else f"{sum(known):,}"
    return total if len(known) == len(events) else f"{total} ({len(known)}/{len(events)})"


def _cell(value):
    return " ".join(str(value).splitlines()).replace("|", r"\|")


def report(directories: list[Path]) -> str:
    """Render one row per supplied run, including failures, and break calls down by model."""
    runs = ["| Run | Profile | Workflow | Status | Agents seen / planned | Calls OK / logged | Wall s | OK/min | Workers | Mean / peak calls | USD |",
            "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    host = ["| Run | CPU s | Mean cores | CPU affinity | Host busy | Peak RSS MiB | Host available min GiB | Read / written blocks | Samples |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    roles = ["| Run | Role | Calls | Span s | Mean slots | OK/min |",
             "|---|---|---:|---:|---:|---:|"]
    models = ["| Run | CLI | Model | Calls OK / logged | p50 s | p95 s | Failed s | Input | Cached | Cache writes | Output | Reasoning | USD |",
              "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    warnings = []
    for directory in directories:
        run = json.loads((directory / "run.json").read_text())
        name = _cell(directory.resolve().name)
        resources = json.loads((directory / "resources.json").read_text())
        log = directory / "events.jsonl"
        groups = defaultdict(list)
        phases = defaultdict(list)
        agents = set()
        calls = []
        if log.exists():
            with log.open() as file:
                for line in file:
                    event = json.loads(line)
                    groups[event["cli"], event["model"]].append(event)
                    if "started" in event:
                        phases[event["role"]].append(event)
                    agents.add(event["agent"])
                    calls.append(event)
        ok = sum(event["ok"] for event in calls)
        count = len(calls)
        if count != resources["calls"]:
            warnings.append(f"- {name} recorded {resources['calls']} call starts and {count} events.")
        if resources.get("denied_reads"):
            warnings.append(f"- {name} has incomplete RSS measurements due to restricted process information.")
        wall = resources["seconds"]
        cpu = resources["cpu_seconds"]
        busy = resources["host_busy_percent"]
        busy_text = "—" if busy is None else f"{busy:.1f}%"
        runs.append(f"| {name} | {_cell(run['profile'])} | {_cell(run['workflow'])} | {_cell(run['status'])} "
                    f"| {len(agents)} / {run['agents']} | {ok} / {count} | {wall:.2f} | {60 * ok / wall:.2f} "
                    f"| {run['workers']} | {resources['call_seconds'] / wall:.2f} / {resources['peak_calls']} "
                    f"| {_usage_total(calls, 'usd')} |")
        host.append(f"| {name} | {cpu:.2f} | {cpu / wall:.2f} | {resources['affinity_cpus']} | {busy_text} "
                    f"| {resources['peak_rss_bytes'] / 2**20:.1f} | {resources['min_available_bytes'] / 2**30:.1f} "
                    f"| {resources['read_blocks']} / {resources['written_blocks']} | {resources['samples']} |")
        for role, events in phases.items():
            start = min(e["started"] for e in events)
            span = max(e["started"] + e["seconds"] for e in events) - start
            if span > 0:
                slots = sum(e["seconds"] for e in events) / span
                rate = 60 * sum(e["ok"] for e in events) / span
                roles.append(f"| {name} | {_cell(role)} | {len(events)} | {span:.2f} | {slots:.2f} | {rate:.1f} |")
        for (cli, model), events in sorted(groups.items()):
            times = sorted(e["seconds"] for e in events)
            failures = [e for e in events if not e["ok"]]
            failed = sum(e["seconds"] for e in failures)
            n = len(events)
            fields = ("input", "cached", "written", "output", "reasoning", "usd")
            usage = " | ".join(_usage_total(events, key) for key in fields)
            models.append(f"| {name} | {_cell(cli)} | {_cell(model)} | {n - len(failures)} / {n} "
                          f"| {times[math.ceil(n * .5) - 1]:.2f} | {times[math.ceil(n * .95) - 1]:.2f} "
                          f"| {failed:.2f} | {usage} |")
    return "\n".join([
        "# Pelican resource report", "", *runs, "", *warnings,
        "Throughput counts successful calls over the whole run. Compare like workloads at different worker limits.",
        "", "## Machine use", "", *host, "",
        "CPU and block operations include the driver and its reaped children. RSS sums sampled process sizes,",
        "so shared pages count more than once and brief peaks can be missed. Host figures include other workloads.",
        "", "## Work by role", "", *roles, "",
        "Span runs from the first start through the last return for a role. Mean slots divide summed call time by that span.",
        "Roles can overlap. Successful calls per minute within a role exclude time spent in other phases.",
        "", "## Model calls", "", *models, "",
        "Nearest-rank latencies include failures. Failed seconds sum across overlapping calls.",
        "A dash means unavailable. Partial sums show reporting calls over logged calls in parentheses.",
        "Token fields can overlap. USD uses the amounts reported by the clients.", ""
    ])


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directories", type=Path, nargs="+")
    print(report(parser.parse_args().directories), end="")
