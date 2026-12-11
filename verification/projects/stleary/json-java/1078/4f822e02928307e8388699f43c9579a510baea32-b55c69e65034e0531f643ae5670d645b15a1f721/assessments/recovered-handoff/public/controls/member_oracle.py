"""Check selection and the unchanged getter against the original archive identity."""
import json
from pathlib import Path

PROBES = [0]


def check(lines):
    rows = [json.loads(line) for line in lines]
    if [r["input"] for r in rows] != PROBES:
        raise ValueError("Missing or unexpected pointer history")
    libraries = json.loads(Path(__file__).with_name("libraries.json").read_bytes())
    landed = {lib["sha256"]: name == "json-fix" for name, lib in libraries.items()}
    row = rows[0]
    literal = landed[row["origins"]["org.json.JSONPointer"]]
    expected = ("literal" if literal else "slash", literal, "literal", "slash", "ordinary", "ordinary")
    actual = tuple(row[name] for name in ("selected", "predicate", "literal", "alias", "ordinary", "ordinaryGetter"))
    return [] if actual == expected else [(0, "Unexpected member, predicate or unchanged control")]
