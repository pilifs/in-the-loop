"""Measure regrouping a checked journal. Compare every group to an independent partition."""
from collections import Counter, defaultdict
from io import BytesIO
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from measure_history import HISTORY_QUESTIONS, Ledger, sample, timed
from itl_inference import encode, pin, require
from itl_questions import breakdown, evaluate


def check(answer, fields, table):
    by_key = defaultdict(list)
    for key, row in answer["cases"].items():
        record, = row["records"]
        by_key[encode([record["context"][f] for f in fields])].append(key)
    require(len(table["groups"]) == len(by_key) and not table["unassigned"], "group counts")
    for group in table["groups"]:
        members = by_key.pop(encode(group["key"]))
        require(members == group["ids"], "wrong members")
        rows = [answer["cases"][k] for k in members]
        counts = Counter(row["state"] for row in rows)
        values = Counter(encode(row["value"]) for row in rows if "value" in row)
        require(counts == Counter(group["counts"]) and
                values == {encode(b["value"]): b["count"] for b in group["distribution"]}, "wrong counts")


def measure():
    h = sample("b")
    raw = h.export()
    spec = HISTORY_QUESTIONS["outcomes"]
    history = timed("check inventory", Ledger.read, BytesIO(raw), expected=h.revision)
    original = timed("flat calculation", evaluate, history, spec, {})
    print(len(raw), "input bytes", len(encode(original)), "flat bytes")
    for fields in (["gap"], ["session"], ["gap", "files"]):
        print("Grouping by", fields)
        detail = timed("regroup", breakdown, original, fields)
        whole = timed("fresh grouped calculation", evaluate, history, spec, {"group_by": fields})
        data = timed("encode", encode, whole)
        print(len(data), "grouped bytes", pin(data))
        require(detail == whole.pop("breakdown") and encode(whole) == encode(original), "recalculation differs")
        check(original, fields, detail)
        print(len(detail["groups"]), "groups checked")
        if fields == ["session"]:
            timed("fresh Python replay through pin including pipe", subprocess.run,
                  [sys.executable, "-I", "-S", "-B", __file__, h.revision, pin(data)], input=raw, check=True)
    print(next(line for line in Path("/proc/self/status").read_text().splitlines() if line.startswith("VmHWM:")))


if __name__ == "__main__":
    if len(sys.argv) == 1:
        measure()
    else:
        history = Ledger.read(sys.stdin.buffer, expected=sys.argv[1])
        answer = evaluate(history, HISTORY_QUESTIONS["outcomes"], {"group_by": ["session"]})
        require(pin(encode(answer)) == sys.argv[2], "fresh process disagrees")
