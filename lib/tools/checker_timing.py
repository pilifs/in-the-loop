"""Queue on Linux to time one quick check as for an edit to lib/src/lib.rs.

The job export has no jj working copy. Give run_tier the changed path directly.
Use a fresh target with dependencies built and the checker's own artifacts absent.
No timing code or flags enter ordinary test builds.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import resource
import struct
import subprocess
import tempfile
import threading
import time

import default_run
import run_evidence
import test_costs

# Identify the executable directly. Some tests use JAVA_HOME/bin directly.
TOOLS = {"rustc": "compiler", "cc1": "compiler", "cc1plus": "compiler",
         "rust-lld": "linker", "lld": "linker", "ld": "linker", "ld.bfd": "linker", "ld.lld": "linker", "ld.gold": "linker",
         "javac": "javac", "java": "java", "jbmc": "jbmc"}


def sample(stop):
    """CPU up to each observed process's last sample, plus time with at least one running per tool."""
    ticks = os.sysconf("SC_CLK_TCK")
    last, active = {}, Counter()
    previous = time.monotonic()
    longest = 0
    scans = 0
    while not stop.is_set():
        seen, kinds, pending = set(), set(), [str(os.getpid())]
        while pending:
            pid = pending.pop()
            if pid in seen:
                continue
            seen.add(pid)
            proc = Path("/proc") / str(pid)
            try:
                tool = TOOLS.get((proc / "exe").readlink().name)
                if tool:
                    # Fields 14, 15 and 22 after stripping pid and (comm).
                    stat = (proc / "stat").read_text().rsplit(")", 1)[1].split()
                    last[pid, stat[19], tool] = (int(stat[11]) + int(stat[12])) / ticks
                    kinds.add(tool)
                for children in proc.glob("task/*/children"):
                    try:
                        pending.extend(children.read_text().split())
                    except OSError:
                        pass  # thread exited
            except OSError:
                continue  # process exited
        now = time.monotonic()
        longest = max(longest, now - previous)
        if kinds & {"java", "javac"}:
            active["javaOrJavac"] += now - previous
        for tool in kinds:
            active[tool] += now - previous
        scans += 1
        previous = now
        stop.wait(0.02)
    cpu, counts = Counter(), Counter()
    for (_, _, tool), seconds in last.items():
        cpu[tool] += seconds
        counts[tool] += 1
    return cpu, counts, active, scans, longest


def prepare(folder, timings):
    # The runner can satisfy the Cargo and JDK requirements outside PATH.
    # Include jj for the Python architecture checks in a non-login shell.
    paths = [os.environ.get("PATH", os.defpath), str(Path.home() / ".cargo/bin"), str(Path.home() / ".local/bin")]
    if os.environ.get("JAVA_HOME"):
        paths.append(str(Path(os.environ["JAVA_HOME"]) / "bin"))
    os.environ["PATH"] = os.pathsep.join(paths)
    # An archive keeps the wrapper out of programs that never reference CaDiCaL.
    obj, archive = folder / "solver.o", folder / "solver.a"
    subprocess.run(["cc", "-O2", "-fPIC", "-c", Path(__file__).with_name("solver_time.c"),
                    "-DTIMINGS=" + json.dumps(str(timings)), "-o", obj], check=True)
    subprocess.run(["ar", "rcs", archive, obj], check=True)
    flags = ["-Clink-arg=-Wl,--wrap=ccadical_solve", f"-Clink-arg={archive}"]
    os.environ.update(CARGO_TARGET_DIR=str(folder / "target"), CARGO_BUILD_BUILD_DIR=str(folder / "build"),
                      CARGO_NET_OFFLINE="true",
                      CARGO_ENCODED_RUSTFLAGS="\x1f".join(flags))
    profile = ["--manifest-path", "lib/Cargo.toml", "--profile", "test-fast", "--target-dir", str(folder / "target")]
    subprocess.run(["cargo", "build", "--locked", "--lib", *profile], check=True)
    subprocess.run(["cargo", "clean", "-p", "jvmcontract", *profile], check=True)
    timings.write_bytes(b"")


def children_cpu():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime + usage.ru_stime


def measure(timings, output):
    evidence = {}
    stop = threading.Event()
    with default_run.lock(), ThreadPoolExecutor(max_workers=1) as pool:
        samples = pool.submit(sample, stop)
        before = children_cpu()
        try:
            code = test_costs.run_tier("default", changed=["lib/src/lib.rs"], slow=False,
                                       rust_jobs=test_costs.RUST_JOBS, python_jobs=test_costs.PYTHON_JOBS,
                                       workload="measurement", evidence=evidence)
        finally:
            stop.set()
        total = children_cpu() - before
        cpu, counts, active, scans, longest = samples.result()

    # The solver runs inside test processes. Its intervals can overlap one another.
    calls = list(struct.iter_unpack("=QQQ", timings.read_bytes()))
    cpu["cadical"] = sum(used for _, _, used in calls) / 1e9
    counts["cadical"] = len(calls)
    active["cadical"] = run_evidence.wall_seconds({"start": a / 1e9, "seconds": (b - a) / 1e9}
                                                 for a, b, _ in calls)
    # Include missed short processes and CPU after the last sample in the residual.
    cpu["other"] = total - sum(cpu.values())
    build = next((a for a in evidence["attempts"] if a["target"] == "cargo build tests"), None)
    if not build or "lib/src/lib.rs" not in evidence.get("rustTargets", []):
        raise SystemExit("The checker did not build or its unit tests were absent")
    path = run_evidence.home() / evidence["id"] / build["log"]
    report = {k: evidence[k] for k in ("id", "tree", "scope", "workers", "result", "selectionSeconds",
                                       "elapsedSeconds", "buildSeconds", "retrySeconds", "rustTargets")}
    report.update(cargoBuildSeconds=json.loads(path.with_name("attempt.json").read_bytes())["seconds"],
                  childCpuSeconds=total, cpuSeconds=cpu, observed=counts, activeSeconds=active,
                  scans=scans, longestScanGapSeconds=longest, replays=evidence.get("replays"),
                  selected=evidence["selected"], sourceCommit=evidence.get("sourceCommit"),
                  failed=evidence["failed"], sampledPeakTreeRssMiB=evidence["sampledPeakTreeRssMiB"])
    output.write_text(json.dumps(report, indent=2) + "\n")
    print(f"Child CPU seconds {dict(cpu)}")
    missing = [name for name in ("compiler", "linker", "javac", "java", "cadical") if not counts[name]]
    if missing:
        raise SystemExit(f"Missing timing samples for {missing}")
    return code


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="JSON summary for the job to keep")
    args = parser.parse_args()
    test_costs.join_kill_order()
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp).resolve()
        timings = folder / "calls"
        prepare(folder, timings)
        raise SystemExit(measure(timings, args.output))
