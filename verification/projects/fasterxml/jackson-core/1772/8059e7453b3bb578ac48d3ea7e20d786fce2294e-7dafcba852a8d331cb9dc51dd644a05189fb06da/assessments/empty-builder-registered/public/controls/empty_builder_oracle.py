"""Compare the predicate with an independent write and the unchanged second-byte control."""
import json
from pathlib import Path

PROBES = [0, 1]


def check(lines):
    rows = [json.loads(line) for line in lines]
    if [row["input"] for row in rows] != PROBES:
        return ["Expected each admitted offset once in order"]
    libraries = json.loads(Path(__file__).with_name("libraries.json").read_text())
    exits = {libraries["jackson-parent"]["sha256"]: "ok", libraries["jackson-fix"]["sha256"]: "bounds"}
    for row in rows:
        archive = row["origins"]["tools.jackson.core.util.ByteArrayBuilder"]
        if archive not in exits or (row["exit"], row["size"], row["length"]) != (exits[archive], 0, 0):
            return ["Independent first-write exit or empty readback differs"]
        if row["predicate"] is not (row["exit"] == "bounds") or row["valid"] != "ok/1/c":
            return ["Predicate or valid second-byte control differs"]
    return []
