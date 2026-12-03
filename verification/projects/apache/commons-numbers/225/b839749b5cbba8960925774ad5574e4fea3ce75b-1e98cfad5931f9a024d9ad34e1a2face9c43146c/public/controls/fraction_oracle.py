"""Read all registered original-JVM values against exact signed rational truncation."""
from fractions import Fraction
import json
from pathlib import Path

PROBES = list(range(55, 63))


def check(lines):
    rows = [json.loads(line) for line in lines]
    if [r["input"] for r in rows] != PROBES:
        raise ValueError("missing, duplicated or reordered exponent")
    libraries = json.loads(Path(__file__).with_name("libraries.json").read_bytes())
    by_digest = {v["sha256"]: name for name, v in libraries.items()}
    problems = []
    for row in rows:
        side = by_digest[row["origins"]["org.apache.commons.numbers.core.DD"]]
        den = 1 << row["input"]
        oracle = int(Fraction(1 - den, den))
        if (row["mirror"] != int(Fraction(den - 1, den)) or row["integer"] != -1
                or row["predicate"] is not (row["negative"] == oracle)
                or (side == "numbers-fix" and row["negative"] != oracle)
                or (side == "numbers-parent" and row["negative"] != -1)):
            problems.append((row["input"], "predicate, direct conversion or unchanged control differs"))
    return problems
