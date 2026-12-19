"""Measure a long history with changing citations. Independently check the two full traces."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from measure_history import sample, timed
from itl_catalog import HISTORY_QUESTIONS, calculate
from itl_inference import encode, require, upstream_path
from itl_questions import compare_inputs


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
    # Every attempt is itself a case. The nearest new completion is the last
    # multiple of 32, even though only 256 outcome readings changed.
    first, second = [calculate(h, HISTORY_QUESTIONS["outcomes"], {}) for h in (a, b)]
    scan = timed("all 8192 cases", compare_inputs, a, first, b, second)
    require(scan["changed"] == {key: dict(record=ids[i - i % 32], distance=i % 32)
                                for i, key in enumerate(ids)}, "wrong nearest change")
    print(len(timed("encode roster", encode, scan)), "roster bytes")
    # Give each case one more starting record, keeping its own earlier one.
    starts = {key: [key] for key in ids[1:]}
    later = {key: [ids[0], key] for key in starts}
    extended = timed("retained inputs in 8191 expanded cases", a.scan_upstream, b, starts, later_cases=later)
    changes = extended["target_changes"]
    require(list(changes) == list(starts) and all(
        changes[k] == dict(shared=1, added=1, removed=0, reordered=False, changed=scan["changed"][k])
        for k in starts), "an extra starting record masked a shared change")
    print(len(timed("encode expanded roster", encode, extended)), "expanded roster bytes")
    # Limit the quadratic control to one prefix. Both methods see the same targets.
    subset = {key: [key] for key in ids[:256]}
    prefix = timed("shared 256", a.scan_upstream, b, subset)
    def separate():
        return {k: next(iter(a.compare_upstream(b, v)["changed"])) for k, v in subset.items()}
    individual = timed("separate 256", separate)
    require(individual == {k: hit["record"] for k, hit in prefix["changed"].items()}, "disagree on prefix")
    print(next(line for line in Path("/proc/self/status").read_text().splitlines() if line.startswith("VmHWM:")))


if __name__ == "__main__":
    measure()
