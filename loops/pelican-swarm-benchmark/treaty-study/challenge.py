"""Which changes of judgment survive disagreement on exactly the same material?

For this sensitivity check assume each unique text has one label within a
story. Use only the two fresh readings of each of the starting manuscript,
plain edit and shared edit at the indicated step. The through-round-two
variant also includes readings of both first edits. Pool conflicting readings
of identical text even across arms. Treat unclear grades like conflicts.
The earlier advice defines a subgroup but is never a fresh vote. A range
describes what those assumptions permit, without assigning probabilities.
"""
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
import sys


def bounds(left, right, readings):
    """Assign one binary label per identity. Allow either on conflict or a missing reading."""
    options = defaultdict(set)
    for identity, values in readings:
        for v in values:
            options[identity].update((False, True) if v is None else (v,))
    if left == right:
        return (0, 0)
    delta = [r-l for l, r in product(options[left], options[right])]
    return min(delta), max(delta)


def totals(rows):
    return tuple(sum(r[j] for r in rows) for j in range(2))


def pelican(h, data):
    print("Pelican", h.revision)
    for stage, index in (("round two", 1), ("through round two", 1), ("terminal", -1)):
        table = defaultdict(list)
        examples = {}
        for c in data["cases"]:
            if "treaty" not in c:
                continue
            t = c["treaty"]

            def grade(k):
                return {"YES":True, "NO":False, "?":None}[h["post/"+k]["facts"]["code"]]

            a, b = (t[arm][index] for arm in ("plain", "shared"))
            books = [t["base"], *(r["edit"] for arm in ("plain", "shared") for r in t[arm])]
            identity = dict(zip(books, t["identities"], strict=True))
            base, left, right = [identity[k] for k in (t["base"], a["edit"], b["edit"])]
            start, plain, shared = [tuple(map(grade, r["grades"])) for r in (t, a, b)]
            earlier = grade(t["advice"])
            readings = [(base,start),(left,plain),(right,shared)]
            if stage=="through round two":
                for arm in ("plain","shared"):
                    first = t[arm][0]
                    readings.append((identity[first["edit"]],tuple(map(grade,first["grades"]))))
            outcome = bounds(left,right,readings)
            group = ("prior and two fresh NO" if earlier is False and start == (False, False) else
                     "prior and two fresh YES" if earlier is True and start == (True, True) else
                     "other prior NO" if earlier is False else "other")
            unanimous = all(u is not None and u == v for u,v in (plain, shared))
            direction = "unclear or split"
            if unanimous:
                direction = "tie" if plain == shared else ("shared" if shared[0] else "plain")
            for key in ("all", group):
                table[key].append((outcome, direction, left == right))
            examples.setdefault((group, outcome, direction, left == right),
                                (c["id"], t["advice"], t["grades"], a["grades"], b["grades"]))
        print(stage, "· repeated positive readings, then net shared minus plain YES bounds")
        for group, rows in table.items():
            print(group, len(rows), dict(Counter(d for _,d,_ in rows)), totals([r for r,_,_ in rows]),
                  "· identical edits", dict(Counter(d for _,d,same in rows if same)))
        for (group, outcome, direction, same), example in examples.items():
            if direction in ("shared","plain"):
                print(group, outcome, direction, "same text" if same else "distinct", *example)


def pool():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "java-formal-verification"))
    # For each lookup group by prepared request instead, comparing the
    # recommendation to refute with every other response grouped together.
    import pool_status
    h = pool_status.inventory(pool_status.RECEIPTS.read_bytes(), pool_status.PIN)
    arms = list(pool_status.trial.ARMS)
    w = h.watch_patterns(kind="reading", by=["lookup"], arm="arm", arms=arms, measure="parent")
    print("Commons Pool", h.revision, "· status minus selected refutations")
    for item, _ in pool_status.trial.CASES:
        spans, missing = [], []
        for row in h.rows():
            if row["kind"] != "lookup" or row["facts"]["item"] != item:
                continue
            k = row["facts"]["lookup"]
            case = w.case(dict(lookup=k))
            if case["status"] == "unresolved":
                missing.append(k)
                continue
            readings = [case["slots"][arm][0] for arm in arms]
            keys = [h[r["id"].removeprefix("reading/")]["facts"]["prepared"] for r in readings]
            records = [(key, [r["value"] == "refuted"]) for key, r in zip(keys, readings)]
            outcome = bounds(keys[0], keys[-1], records)
            spans.append(outcome)
            if case["status"] == "changed":
                print(k, *(r["value"] for r in readings), outcome)
        low, high = totals(spans)
        print(item, len(spans), (low, high), "· allow either direction on missing lookups",
              (low-len(missing), high+len(missing)), missing)


if __name__ == "__main__":
    from review import load
    pelican(*load())
    pool()
