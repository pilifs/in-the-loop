"""The retained terminal is identical to the end of each constructed acyclic chain."""
import json

PROBES = list(range(9))


def check(lines):
    rows = [json.loads(line) for line in lines]
    if [r["input"] for r in rows] != PROBES:
        raise ValueError("the fresh original-JVM controls omitted or reordered a chain length")
    return [(r["input"], "the terminal identity or the original single-element control differs")
            for r in rows if any(r[k] is not True for k in ("predicate", "identity", "q3"))]
