"""Compare the cost of larger, invented Codex families. See session-index.md."""
from contextlib import closing
from dataclasses import replace
import json
from pathlib import Path
import resource
import sqlite3
from tempfile import TemporaryDirectory
from time import perf_counter_ns
import tracemalloc

if __package__:
    from .itl_lineage import read_thread
    from .itl_session_index import family, pin, refresh
    from .session_index_trial import COMMIT, _timed
else:
    from itl_lineage import read_thread
    from itl_session_index import family, pin, refresh
    from session_index_trial import COMMIT, _timed


def line(kind, **payload):
    return json.dumps(dict(type=kind, payload=payload), separators=(",", ":")).encode() + b"\n"


def history(n, *, last=0):
    """One explicitly bound effect, response count and cumulative sample per turn."""
    rows = [line("session_meta", id="trial-root")]
    for i in range(n):
        name = f"trial-{i}"
        rows.append(line("event_msg", type="item_completed", response_id=name, item=dict(
            type="CommandExecution", id=name, call_id=name, exit_code=last if i == n - 1 else 0)))
        rows.append(line("event_msg", type="token_count", response_id=name, info=dict(
            last_token_usage=dict(output_tokens=i % 2), total_token_usage=dict(output_tokens=(i + 1) // 2))))
    return b"".join(rows)


def root_of(data, *, previous=None, generation=1):
    return read_thread("codex", "trial-root", data, generation=generation, stream="trial-main",
                       policy="trial-policy", previous=previous)


def child_of(root, data, kind):
    return read_thread("codex", "trial-" + kind, data, kind=kind, parent=root,
                       generation=1, policy="trial-policy", stream="trial-stream-" + kind)


def helper(root):
    data = (line("session_meta", id="trial-helper", parent_thread_id="trial-root", source="subagent")
            + line("token_usage_record", response_id="trial-0", usage=dict(output_tokens=3)))
    return child_of(root, data, "helper"), data


def measure(n):
    data = history(n)
    root = root_of(data)
    side = helper(root)
    start = perf_counter_ns()
    first = family((root, data))
    build_us = (perf_counter_ns() - start) / 1000
    commit = replace(COMMIT, makers=(pin(first[0]),))
    both = family((root, data), side)
    with TemporaryDirectory() as folder:
        path = Path(folder) / "index"
        with closing(sqlite3.connect(path)) as db:
            _, cold = _timed(db, first, commit)
            before = db.total_changes
            new, late = _timed(db, both, commit)
            writes = db.total_changes - before
            repeat, warm = _timed(db, both, commit)
            size = path.stat().st_size
        with closing(sqlite3.connect(Path(folder) / "fresh")) as fresh:
            rebuilt, rebuild = _timed(fresh, both, commit)
        if new != repeat or new != rebuilt:
            raise ValueError("projection mismatch")
        with closing(sqlite3.connect(":memory:")) as scratch:
            tracemalloc.start()
            try:
                refresh(scratch, family((root_of(data), data), side), [commit])
                _, peak = tracemalloc.get_traced_memory()
            finally:
                tracemalloc.stop()
    print(dict(responses=n, root_bytes=len(data), index_bytes=size, python_peak_bytes=peak,
               process_maxrss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, late_writes=writes,
               family_us=build_us, first_us=cold, late_us=late, repeat_us=warm, rebuild_us=rebuild))


if __name__ == "__main__":
    for _ in range(2):
        for count in (1, 32, 512):
            measure(count)
