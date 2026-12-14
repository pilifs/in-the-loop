import json


def driver_args():
    return ["--partitions"]


def correspondence(lines):
    rows = [json.loads(s) for s in lines]
    expected = []
    for seed, base in [(0,0),(-1,131072)]:
        for n in range(18):
            size = 1 << max(0,n-1)
            expected.append((seed,n,base,size))
            base += size
    if [(r["seed"],r["length"],r["base"],r["cases"]) for r in rows] != expected:
        raise ValueError("missing, duplicated or reordered XXH32 partition group")
    return {"cases":sum(r["cases"] for r in rows),"disagreements":sum(r["disagreements"] for r in rows)}


def problems(lines):
    lines = list(lines)
    correspondence(lines)
    return [(r["base"],"direct or adapter control disagreed") for r in map(json.loads,lines)
            if r["wrong"] or r["disagreements"] or r["vector"] is not True]
