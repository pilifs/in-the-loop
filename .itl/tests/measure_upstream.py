"""Measure a long history with changing citations. Independently check the two full traces."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from measure_history import sample, timed
from itl_inference import encode, require, upstream_path


def measure():
    # A chain of 8,192 invocations. Every 32nd completion arrived late.
    a, b = sample("b"), sample("a")
    start, end = f"{0:032x}", f"{8191:032x}"
    delta = timed("all ancestors", a.compare_upstream, b, [end])
    print(len(timed("encode comparison", encode, delta)), "comparison bytes")
    path = timed("one witness", upstream_path, delta["before"], start)
    require([hop["id"] for hop in path] == [f"{i:032x}" for i in range(1, 8192)], "wrong chain")
    again = timed("first 16 only", a.compare_upstream, b, [f"{15:032x}"])
    require(list(again["changed"]) == [start] and len(again["citation_only"]) == 15, "wrong prefix")

    traces = timed("two full traces", lambda: [h.trace(end) for h in (a, b)])
    print(len(timed("encode traces", encode, traces)), "trace bytes")
    for side, trace in zip(("before", "after"), traces):
        ids = [r["id"] for r in trace["path"]]
        require(ids[::-1] == list(delta[side]["nodes"]), "different ancestors")
    changes = set()
    for x, y in zip(*(t["path"] for t in traces), strict=True):
        require(x.pop("source") != y.pop("source"), "expected a different journal head")
        if encode(x) != encode(y):
            changes.add(x["id"])
    require(len(changes) == 256 and changes == delta["changed"].keys(), "wrong changed records")
    require(set(delta["citation_only"]) == set(ids) - changes, "wrong citation changes")
    print(next(line for line in Path("/proc/self/status").read_text().splitlines() if line.startswith("VmHWM:")))


if __name__ == "__main__":
    measure()
