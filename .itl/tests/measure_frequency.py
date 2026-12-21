"""Measure a full frequency answer and challenge. Include an independent, slower grouping path."""
from io import BytesIO
from pathlib import Path
from resource import RUSAGE_SELF, getrusage
from statistics import median
import subprocess
import sys
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "engine/python"))
from itl_inference import Ledger, encode, pin, require
from itl_questions import case_groups, compare_frequency, evaluate

SIZE = 16384
SPEC = dict(schema="itl-frequency/v1", operation="frequency", input="default", title="Check",
            question=dict(kind="reading", by=["id"], measure="result", where={"team": "blue"}),
            expected=["ok"], assumptions="Expect ok", examples=[])


def measure():
    h = Ledger()
    for i in range(SIZE):
        h.add(f"r{i}", "reading", "register",
              facts=dict(id=f"case{i}", team="blue", result="ok" if i % 4 else "other"))
    raw, revision = h.export(), h.revision
    del h
    start = perf_counter()
    h = Ledger.read(BytesIO(raw), expected=revision)
    read = perf_counter()
    before = evaluate(h, SPEC, {})
    first = perf_counter()
    data = encode(before)
    digest = pin(data)
    saved = perf_counter()
    after = evaluate(h, dict(SPEC, expected=["other"], assumptions="Expect other"), {})
    challenged = perf_counter()
    delta = compare_frequency(before, after)
    compared = perf_counter()
    require(delta["cleared"] == before["unexpected_ids"] and delta["flagged"] == after["unexpected_ids"]
            and not delta["changed"] and len(delta["cleared"]) == SIZE // 4, "wrong reclassification")
    print(len(raw), "input bytes", revision, len(data), "answer bytes", digest)
    print(f"read {read-start:.4f}s · answer {first-read:.4f}s · encode/pin {saved-first:.4f}s · "
          f"alternative {challenged-saved:.4f}s · compare {compared-challenged:.4f}s")
    print("peak RSS before control (KiB on Linux)", getrusage(RUSAGE_SELF).ru_maxrss)

    start = perf_counter()
    subprocess.run([sys.executable, "-I", "-S", "-B", __file__, revision, digest], input=raw, check=True)
    print(f"fresh Python replay through pin including pipe {perf_counter()-start:.4f}s")

    times, exported = [], []
    for _ in range(8):
        start = perf_counter()
        roster = case_groups(before, after)
        grouped = perf_counter()
        wire = encode(roster)
        times.append(grouped - start)
        exported.append(perf_counter() - grouped)
    require([g["ids"] for g in roster["groups"]] == [delta["cleared"], delta["flagged"]], "wrong work lists")
    print(f"two answers · medians of eight · group {median(times):.4f}s · encode {median(exported):.4f}s · {len(wire)} bytes")

    start = perf_counter()
    control = h.repeats(**SPEC["question"])
    grouped = perf_counter()
    for group in control["groups"]:
        record, = group["records"]
        row = before["cases"][group["case"]["id"]]
        key = record["id"]
        require(record == {"id": key, "value": row["value"]} and row["records"] == [dict(record, source="register")]
                and row["state"] == ("unexpected" if int(key[1:]) % 4 == 0 else "expected"), "wrong reading")
    print(f"repeat grouping alone {grouped-start:.4f}s · checked {len(control['groups'])} memberships")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        measure()
    else:
        history = Ledger.read(sys.stdin.buffer, expected=sys.argv[1])
        require(pin(encode(evaluate(history, SPEC, {}))) == sys.argv[2], "different result on replay")
