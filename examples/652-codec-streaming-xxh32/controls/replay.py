"""Demand complete independent coverage before assigning a release verdict."""
import json


def driver_args():
    return ["--partitions"]


def read(lines):
    rows = [json.loads(s) for s in lines]
    expected = []
    base = 0
    for seed in (0, -1):
        for n in range(18):
            size = 1 << max(0, n - 1)
            expected.append((seed, n, base, size))
            base += size
    if [(r["seed"], r["length"], r["base"], r["cases"]) for r in rows] != expected:
        raise ValueError("missing, duplicated or reordered XXH32 partition group")
    for row in rows:
        if (row["vector"] is not True or row["disagreements"] != 0
                or type(row["wrong"]) is not int or not 0 <= row["wrong"] <= row["cases"]):
            raise ValueError("unreliable scalar or caller evidence")
    return rows


def correspondence(lines):
    return {"cases": sum(r["cases"] for r in read(lines)), "disagreements": 0}


def problems(lines):
    return [(r["base"], f'{r["wrong"]} scalar mismatches at length {r["length"]}')
            for r in read(lines) if r["wrong"]]
