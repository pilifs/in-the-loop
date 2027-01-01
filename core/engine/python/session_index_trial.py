"""Measure the first S6 slice on invented snapshots. See session-index.md."""
from contextlib import closing
from dataclasses import replace
import json
from pathlib import Path
import resource
import sqlite3
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns
import tracemalloc

if __package__:
    from .itl_jsonl import read_jsonl
    from .itl_session_index import Commit, pin, refresh
else:
    from itl_jsonl import read_jsonl
    from itl_session_index import Commit, pin, refresh


ROOT = "invented-root"
COMMIT = Commit("a" * 40, "b" * 40, ("c" * 40, "d" * 40))


def _line(**row):
    return json.dumps(row, separators=(",", ":")).encode() + b"\n"


def _effect(name, code):
    item = dict(type="CommandExecution", id=name, exit_code=code)
    return _line(type="event_msg", payload=dict(type="item_completed", item=item))


def stages():
    """Name a maker on the initial cut and explicitly bind again after a rewrite."""
    def read(data, previous=None, **overrides):
        opts = dict(stream="invented-project/tree-a/root", generation=1, policy="allow-1")
        return read_jsonl("codex", ROOT, data, previous=previous, **{**opts, **overrides})

    first = _line(type="session_meta", payload=dict(id=ROOT)) + _effect("first", 0)
    append = first + _effect("second", 7)
    rewrite = first + _effect("second", 0)
    initial = read(first)
    made = replace(COMMIT, makers=(pin(initial),))
    yield "initial", [initial], made
    pending = read(append[:-1], initial)
    yield "tail", [pending], made
    yield "append", [read(append, pending)], made
    yield "truncate", [read(first, generation=2)], made
    yield "restore", [read(append, generation=2)], made
    changed = read(rewrite, generation=2)
    yield "rewrite", [changed], made
    rebound = replace(COMMIT, makers=(pin(changed),))
    yield "rebound", [changed], rebound
    # A separately supplied helper. Its relation to the root is not inferred by the index.
    child = _line(type="assistant", sessionId="invented-helper", message=dict(content=[
        dict(type="tool_use", id="helper-call", name="Read", input={"path": "invented-private"})]))
    helper = read_jsonl("claude", "invented-helper", child, stream="invented-project/helper",
                        generation=1, policy="allow-1")
    yield "late-helper", [changed, helper], rebound
    yield "withdraw", [changed, helper], COMMIT
    yield "policy", [read(rewrite, generation=2, policy="allow-2")], COMMIT


def _timed(connection, readings, commit):
    start = perf_counter_ns()
    view = refresh(connection, readings, [commit])
    return view, (perf_counter_ns() - start) / 1000


def measure():
    """Time projection through commit and return, excluding input construction and connection open."""
    inputs = list(stages())
    for trial in (1, 2):
        with TemporaryDirectory() as folder, closing(sqlite3.connect(Path(folder) / "index")) as db:
            updates, repeats, rebuilds, written = [], [], [], []
            path = Path(folder) / "index"
            sizes = []
            for name, readings, commit in inputs:
                before = db.total_changes
                current, update = _timed(db, readings, commit)
                updates.append(update)
                written.append(db.total_changes - before)
                sizes.append(path.stat().st_size)
                repeated, warm = _timed(db, readings, commit)
                repeats.append(warm)
                with closing(sqlite3.connect(Path(folder) / name)) as empty:
                    clean, cold = _timed(empty, readings, commit)
                    rebuilds.append(cold)
                if repeated != current or clean != current:
                    raise ValueError("projection mismatch")
            tracemalloc.start()
            try:
                for _, readings, commit in inputs:
                    refresh(db, readings, [commit])
                _, peak = tracemalloc.get_traced_memory()
            finally:
                tracemalloc.stop()
            print(dict(trial=trial, scratch_bytes=max(sizes), python_peak_bytes=peak,
                       process_maxrss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                       first_us=updates[0], update_median_us=median(updates[1:]),
                       repeat_median_us=median(repeats), rebuild_median_us=median(rebuilds), writes=written))


if __name__ == "__main__":
    measure()
