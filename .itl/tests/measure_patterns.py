"""Time a complete ordered study, a change of measure, and a cold replay on shared readings."""
from io import BytesIO
from pathlib import Path
from resource import RUSAGE_SELF, getrusage
import subprocess
import sys
from time import perf_counter

MODULES = Path(__file__).resolve().parents[2] / "engine/python"
sys.path.insert(0, str(MODULES))
from itl_inference import Ledger, encode, pin, require
from itl_questions import compare_patterns, evaluate

SIZE = 8192
SPEC = dict(schema="itl-inference-study/v1", operation="patterns", title="test",
            question=dict(kind="reading", by=["case"], arm="arm", arms=["z", "b", "a"], measure="first"),
            measures=["first", "second"], compare=[["z", "b"], ["z", "a"]], examples=[])


def fixture():
    h = Ledger()
    for i in range(SIZE):
        for j, arm in enumerate(SPEC["question"]["arms"]):
            h.add(str(i) + arm, "reading", "desk",
                  facts=dict(case=str(i), arm=arm, first=(i + (j == 1)) % 5, second=(i + (j == 2 and i % 7 == 0)) % 5))
    return h.export()


def measure():
    raw = fixture()
    revision = pin(raw)
    start = perf_counter()
    h = Ledger.read(BytesIO(raw), expected=revision)
    read = perf_counter()
    first = evaluate(h, SPEC, {})
    done = perf_counter()
    data = encode(first)
    digest = pin(data)
    saved = perf_counter()
    other = evaluate(h, SPEC, {"measure": "second"})
    challenged = perf_counter()
    delta = compare_patterns(first, other, left_spec=SPEC, right_spec=SPEC)
    compared = perf_counter()
    require(delta["pairs"][0]["became_equal"] == sorted(map(str, range(SIZE)))
            and delta["pairs"][1]["became_different"] == sorted(map(str, range(0, SIZE, 7))), "wrong cases")
    print(len(raw), "inventory bytes", revision, len(data), "answer bytes", digest, "other", pin(encode(other)))
    print(f"read {read-start:.4f}s · answer {done-read:.4f}s · encode/pin {saved-done:.4f}s · "
          f"alternative {challenged-saved:.4f}s · compare {compared-challenged:.4f}s")
    print("peak RSS before control (KiB on Linux)", getrusage(RUSAGE_SELF).ru_maxrss)
    start = perf_counter()
    subprocess.run([sys.executable, "-I", "-S", "-B", __file__, revision, digest], input=raw, check=True)
    print(f"fresh Python replay through pin including pipe {perf_counter()-start:.4f}s")

    # Independent incremental route over the same checked rows.
    for answer in first, other:
        watch = h.watch_patterns(**dict(SPEC["question"], measure=answer["measure"]))
        control = watch.pairwise(SPEC["compare"])["pairs"]
        for pair, counts in zip(answer["pairs"], control, strict=True):
            require({k: pair[k] for k in counts} == counts, "pair counts differ")
        detail = watch.answer()
        checked = {c["case"]["case"]: c["slots"] for state in ("changed", "same", "unresolved") for c in detail[state]}
        require(encode(checked) == encode(answer["cases"]), "different readings")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        measure()
    else:
        h = Ledger.read(sys.stdin.buffer, expected=sys.argv[1])
        require(pin(encode(evaluate(h, SPEC, {}))) == sys.argv[2], "different result on replay")
