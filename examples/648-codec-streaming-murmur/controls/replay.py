import json


def driver_args():
    return ["--histories"]


def correspondence(lines):
    rows = [json.loads(s) for s in lines]
    expected = [(seed,330) for seed in (0,-1,0x12345678)]
    if [(r["seed"],r["cases"]) for r in rows] != expected:
        raise ValueError("missing, duplicated or reordered Codec history group")
    return {"cases":sum(r["cases"] for r in rows),"disagreements":sum(r["disagreements"] for r in rows)}


def problems(lines):
    lines = list(lines)
    correspondence(lines)
    return [(r["seed"],"direct or adapter control disagreed") for r in map(json.loads,lines)
            if r["wrong"] or r["disagreements"] or r["vector"] is not True]
