"""Check and time shared route witnesses against the older per-target search."""
from io import BytesIO
from pathlib import Path
from resource import getrusage, RUSAGE_SELF
import subprocess
import sys
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "engine/python"))
from itl_inference import Ledger, encode, pin, require, route_path
from itl_questions import evaluate, compare_frequency

QUERY = dict(schema="itl-frequency/v1", operation="frequency", title="Were targets expected?",
             input="default", assumptions="One decision per target", expected=[True], examples=[],
             question=dict(kind="decision", by=["case"], where={}, measure="ok"))
ROUTES = dict(source="start", via="gate")


def timed(label, f, *args, **kwargs):
    start = perf_counter()
    result = f(*args, **kwargs)
    print(f"{label} {(perf_counter() - start)*1000:.2f} ms")
    return result


def sample(size):
    h = Ledger()
    h.add("start", "input", "plan")
    h.add("gate", "rule", "plan", links=[("from", "start", "gate")])
    for i in range(size):
        links = [("from", str(i-1), "earlier")] if i else [("from", "gate", "reviewed"), ("uses", "start", "original")]
        h.add(str(i), "step", "plan", links=links)
    for i in range(512):
        h.add("target/" + str(i), "decision", "receipt", facts=dict(case=str(i), ok=i % 7 != 0),
              links=[("from", str(size-1), "later")])
    return h.export()


def measure(binary):
    for size in (256, 16384):
        raw = sample(size)
        revision = pin(raw)
        print(size, "shared steps", len(raw), "inventory bytes", revision)
        h = timed("checked read", Ledger.read, BytesIO(raw), expected=revision)
        targets = list(h.ids("decision"))
        with h.native(binary=binary) as index:
            # One empty selection converts the entire graph for the reusable index.
            timed("convert", index.source_paths, "start", [])
            if size == 256:
                triples = [("start", "gate", k) for k in targets]
                control = timed("per-target witnesses", index.bypass, triples, witnesses=True)
                print("expanded bytes", len(encode(control)))
            graph = timed("shared witnesses", index.source_paths, targets=targets, **ROUTES)
            print("compact bytes", len(encode(graph)))
            require(graph["counts"] == {"both": 512}, "unexpected membership")
            if size == 256:
                for row in control["comparisons"]:
                    for side in ("through", "bypass"):
                        path = route_path(graph, row["target"], through=side == "through")
                        require(row[side + "_path"] == ["start"] + [s["id"] for s in path]
                                and row[side + "_labels"] == [s["link"][2] for s in path], "witness mismatch")
            answer = timed("Python answer", evaluate, h, QUERY, ROUTES)
            require(answer["routes"] == graph, "route readers disagree")
            data = timed("encode", encode, answer)
            print("answer bytes", len(data), pin(data))
            other = dict(QUERY, routes=dict(ROUTES, exclude_labels=["earlier"]))
            changed = timed("new rule using index", evaluate, h, other, {}, index=index)
            require(changed == timed("new rule Python", evaluate, h, other, {}), "changed readers disagree")
            delta = timed("compare", compare_frequency, answer, changed)
            require(len(delta["routes"]["reclassified"]) == 512 and not delta["changed"], "wrong changes")
            restored = timed("restore using index", evaluate, h, QUERY, ROUTES, index=index)
            require(encode(restored) == data, "restored result changed")
        timed("fresh replay", subprocess.run, [sys.executable, "-I", "-S", "-B", __file__, revision, pin(data)],
              input=raw, check=True)
        print("peak parent RSS (KiB on Linux)", getrusage(RUSAGE_SELF).ru_maxrss)


if __name__ == "__main__":
    if len(sys.argv) == 2:
        measure(str(Path(sys.argv[1]).resolve()))
    else:
        ledger = Ledger.read(sys.stdin.buffer, expected=sys.argv[1])
        require(pin(encode(evaluate(ledger, QUERY, ROUTES))) == sys.argv[2], "replay differs")
