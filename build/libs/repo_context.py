"""Checkout and machine paths, guarded atomic writes and jj execution for the trace tools."""
import os
from pathlib import Path
import shutil
import subprocess
import time

from .cache_files import atomic_write as _write_atomically
from .measure import perf

REPO = Path(__file__).resolve().parents[2]
CHANGES = REPO / "llm-dlc"
TRACES = CHANGES / "traces"
# The checkout this file is in and its traces, whatever a test points REPO and TRACES at: what no test may write
# (kept_from_tests) and whose working copy no test snapshots (jj).
OWN_REPO, OWN_TRACES = REPO, TRACES
# Set by the test runner for every test it starts (lib/tools/test_costs.py, tier_runs).
UNDER_TEST = "ITL_UNDER_TEST"
# Where older commits keep their manifests: before the changes/ layout, then before llm-dlc/.
LEGACY_TRACES = ("traces", "changes/traces")
INDEX = CHANGES / "index.json"
# The standing sessions: ones meant to stay open for days in a role (the advisor, a queue's watcher), which the
# README lists apart from the ordinary rows, under their roles (VF-074). Written by `sync.py standing`.
STANDING = CHANGES / "standing-sessions.json"
CHANGES_README = CHANGES / "README.md"
SUMMARY_TEMPLATE = CHANGES / "summary-template.md"
SESSION_NOTES = CHANGES / "session-notes"
LOOP_SUMMARIES = CHANGES / "loop-summaries"  # feature-loop.sh's run records: gitignored, published redacted (runs/)
TRACES_README = TRACES / "README.md"
TRACES_README_TEMPLATE = CHANGES / "traces-readme-template.md"
METRICS_ROLLUP = TRACES / "metrics.json"
PRICING = CHANGES / "pricing.json"
DECISIONS = CHANGES / "decisions"  # parallel runs' decision records and their views (decisions.py)
STATE = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")) / "llm-traces"
JJ = shutil.which("jj") or str(Path.home() / ".local" / "bin" / "jj")


class TestWroteTraces(AssertionError):
    """A test wrote, or was about to write, into the traces of the checkout its tools run from."""


def kept_from_tests(path: Path) -> None:
    """Refuses, under the test runner, a write into this checkout's own traces: a session's manifest, summary, metrics
    or log, the folder's README. A test gives the functions it calls a folder of its own (TRACES, and REPO with it),
    and one that does not would rewrite real sessions' files: until 2026-12-04 a test of cmd_sync marked every
    session `ended` whose manifest said `open` and whose transcript was not among its three made-up ones, in the
    working copy, and the next `sync.py commit` then synced those sessions again, a 190 MB log among them. The
    guard makes that test fail where it writes, whoever writes the next one."""
    if os.environ.get(UNDER_TEST) and Path(os.path.abspath(path)).is_relative_to(OWN_TRACES):
        raise TestWroteTraces(f"a test was about to write {path}, a trace file of the checkout it runs from: point sync.TRACES (and "
                              f"sync.REPO) at a folder of the test's own ({UNDER_TEST} is set, so this is a test run)")


def atomic_write(path: Path, data: str | bytes, private: bool = False) -> None:
    """cache_files.atomic_write, which no test may point at this checkout's traces (kept_from_tests)."""
    kept_from_tests(path)
    _write_atomically(path, data, private)


def jj(repo: Path, executable: str, *args: str) -> subprocess.CompletedProcess:
    started = time.perf_counter()
    # A test that asks about the checkout it runs from (its commits, to compare with what sync works out) reads the
    # repository as it is and snapshots nothing: until 2026-12-04 each such `jj log` took a snapshot of a working copy
    # other sessions were writing, an operation of the real repository a call, a thousand calls a test run.
    asis = ["--ignore-working-copy"] if os.environ.get(UNDER_TEST) and repo == OWN_REPO else []
    try:
        return subprocess.run([executable, "--quiet", *asis, "--config", "snapshot.max-new-file-size=100MiB", *args],
                              capture_output=True, text=True, timeout=60, cwd=repo)
    finally:
        perf.count(f"subprocess jj {args[0]}")
        perf.count(f"subprocess jj {args[0]} seconds", time.perf_counter() - started)
