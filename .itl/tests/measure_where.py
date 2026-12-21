"""Time a cold study index and repeat lookups. Compare to complete per-question calculations."""
from io import BytesIO
from pathlib import Path
from random import Random
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from measure_history import HISTORY_QUESTIONS, Ledger, sample, timed
from itl_inference import encode, pin, require, route_path
from itl_questions import QuestionIndex, evaluate


def build(history):
    index = QuestionIndex(history)
    for code in range(3):
        index.add(str(code), dict(HISTORY_QUESTIONS["outcomes"], expected=[{"Exit": code}],
                                  assumptions=f"Only exit {code} is expected in this trial."))
    return index


def control(history, source, result):
    for code, detail in result["studies"].items():
        spec = dict(HISTORY_QUESTIONS["outcomes"], expected=[{"Exit": int(code)}],
                    assumptions=f"Only exit {code} is expected in this trial.")
        answer = evaluate(history, spec, dict(source=source))
        graph = answer["routes"]
        targets = [t for t, state in graph["targets"].items() if state in ("source", "reached")]
        require(detail["counts"] == answer["counts"] and detail["policy_sha256"] == answer["policy_sha256"],
                "different study or counts")
        require([row["case"] for row in detail["matches"]] == targets, "different membership")
        for row in detail["matches"]:
            case = answer["cases"][row["case"]]
            key = row["record"]["id"]
            require(case["state"] == row["state"] and case["reason"] == row["reason"]
                    and case["records"] == [row["record"]] and graph["targets"][key] == row["path"]
                    and graph["nodes"][key] == result["routes"]["nodes"][key], "different reading or path")


def measure():
    h = sample("b")
    raw = h.export()
    print(len(raw), "inventory bytes", h.revision)
    history = timed("check inventory", Ledger.read, BytesIO(raw), expected=h.revision)
    index = timed("index three policies", build, history)
    for n in (8190, 1):
        key = f"{n:032x}"
        report = timed("lookup", index.lookup, key)
        data = timed("encode", encode, report)
        print(n, len(report["routes"]["targets"]), "targets", len(data), "bytes", pin(data))
        timed("three fresh answers plus comparison", control, history, key, report)
        timed("fresh Python read, build, lookup and pin", subprocess.run,
              [sys.executable, "-I", "-S", "-B", __file__, h.revision, key, pin(data)], input=raw, check=True)
    print(next(line for line in Path("/proc/self/status").read_text().splitlines() if line.startswith("VmHWM:")))


def check_native(binary):
    # Build the control from every Rust witness plus a separate scan of
    # immediate references. Preserve contextual links without following them.
    rng = Random(20261219)
    h = Ledger()
    rows = {}
    with h.native(binary=binary) as native:
        for batch in range(10):
            for _ in range(36):
                key = str(len(h))
                mode = rng.choice(["derived", "external", "external", "gap", "opaque"])
                links = [(rng.choice(["from", "uses", "uses", "cites", "available"]), str(rng.randrange(len(h))),
                          str(i)) for i in range(rng.randrange(10))] if rows else []
                h.add(key, "item", "sample", mode=mode, links=links, gaps={"x": "missing"} if mode == "gap" else {})
                rows[key] = links
            for _ in range(30):
                source = rng.choice(list(rows))
                targets = set(rng.sample(list(rows), 30))
                full = native.source_paths(source, sorted(targets))
                expected = [k for k, links in rows.items() if k in targets and (
                    full["targets"][k] in ("source", "reached") or any(link[1] == source for link in links))]
                sparse = h._downstream(source, targets)
                require(list(sparse["targets"]) == expected, "different order or membership")
                for key in expected:
                    require(full["targets"][key] == sparse["targets"][key]
                            and route_path(full, key) == route_path(sparse, key), "different witness")
    print("300 lookups agree with native paths and direct references across 10 cutoffs")


if __name__ == "__main__":
    if len(sys.argv) == 4:
        h = Ledger.read(sys.stdin.buffer, expected=sys.argv[1])
        require(pin(encode(build(h).lookup(sys.argv[2]))) == sys.argv[3], "changed lookup in fresh process")
    else:
        measure()
        if len(sys.argv) == 2:
            check_native(str(Path(sys.argv[1]).resolve()))
