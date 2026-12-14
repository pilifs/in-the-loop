"""Cover every registered selector of `Partitions.history` with leaves whose cut bits stay free.

A leaf fixes the seed and the payload length and leaves each interior cut undecided. The machine
runs the caller's own bytecode from its first instruction. Where the caller tests a free bit, both
sides are followed; where two paths come back to the loop with the same state, they continue as
one. The count of selectors behind each result is carried through every merge, so the cover
accounts for the whole guard by itself.
"""
from collections import Counter

from stream_machine import Bits, Machine, Refuse, Thrown

ENTRY = ("streams/Partitions", "history", "(I)I")
SELECTORS = 262144


def leaves():
    """Aligned blocks [low, low + 2^free) that tile the guard: one per seed and payload length."""
    out = []
    for seed in (0, 1):
        for n in range(18):
            free = max(0, n - 1)
            low = (seed << 17) + (1 << (n - 1) if n else 0)
            out.append({"seed": -seed, "length": n, "low": low, "free": free})
    return out


def check_tiling(rows, total=SELECTORS):
    """The blocks are aligned, disjoint and leave no selector of [0, total) out."""
    at = 0
    for row in sorted(rows, key=lambda r: r["low"]):
        size = 1 << row["free"]
        if row["low"] != at or row["low"] % size:
            raise Refuse(f"selector cover: block at {row['low']} of {size} does not continue at {at}")
        at += size
    if at != total:
        raise Refuse(f"selector cover: {at} selectors covered of {total}")
    return at


def selector(row):
    low = row["low"]
    return Bits.free([("v", i) if i < row["free"] else (low >> i) & 1 for i in range(32)]) if row["free"] else low


def explore(machine, row, dead, entry=ENTRY):
    """Every result of the entry method over one leaf, with the number of selectors that reach it."""
    machine.start(*entry, [selector(row)])
    machine.merge_at = machine.frames[0].method.targets
    results, witness = Counter(), {}
    level, states, forks, merges = [(machine, 1, frozenset(), {})], 0, 0, 0
    while level:
        merged = {}
        for item in level:
            todo = [item]
            while todo:
                m, count, decided, example = todo.pop()
                states += 1
                try:
                    event = m.run()
                except Thrown as thrown:
                    event = ("return", "throws " + thrown.cls)
                if event[0] == "return":
                    reached = count << (row["free"] - len(decided))
                    results[event[1]] += reached
                    witness.setdefault(event[1], row["low"] + sum(1 << k for k, v in example.items() if v))
                elif event[0] == "fork":
                    kind, (target, fall), operands = event[1:]
                    if kind[0] != "bit":
                        raise Refuse(f"leaf {row['low']}: a branch on words the leaf does not decide")
                    _, bit, polarity = kind
                    if bit in decided:
                        raise Refuse(f"leaf {row['low']}: selector bit {bit} is tested again after a merge")
                    forks += 1
                    for chosen in (True, False):
                        side = m.clone()
                        side.take(operands, target if chosen == polarity else fall)
                        todo.append((side, count, decided | {bit}, {**example, bit: chosen}))
                else:
                    key = (m.snapshot(dead), decided)
                    if key in merged:
                        merged[key][1] += count
                        merges += 1
                    else:
                        merged[key] = [m, count, decided, example]
        level = [tuple(v) for v in merged.values()]
    if sum(results.values()) != 1 << row["free"]:
        raise Refuse(f"leaf {row['low']}: results account for {sum(results.values())} selectors of {1 << row['free']}")
    return {"results": dict(results), "witness": witness, "states": states, "forks": forks, "merges": merges}


def cover(make, dead, assertion=1, rows=None, entry=ENTRY):
    """Run every leaf from the state `make()` returns. Count selectors per result; keep the first refutation."""
    rows = leaves() if rows is None else rows
    covered = check_tiling(rows) if rows == leaves() else sum(1 << r["free"] for r in rows)
    totals, table, first, shared = Counter(), [], None, None
    for row in rows:
        machine = make()
        if shared:
            machine.methods, machine.sites, machine.calls, machine.work = (shared.methods, shared.sites,
                                                                           shared.calls, shared.work)
        shared = shared or machine
        found = explore(machine, row, dead(machine), entry)
        table.append({**row, **{k: found[k] for k in ("states", "forks", "merges")},
                      "results": {str(k): v for k, v in found["results"].items()}})
        for result, count in found["results"].items():
            totals[result] += count
            if result != assertion and (first is None or found["witness"][result] < first["selector"]):
                first = {"selector": found["witness"][result], "result": result, "seed": row["seed"],
                         "length": row["length"]}
    return {"selectors": covered, "results": {str(k): v for k, v in totals.items()}, "leaves": table,
            "firstRefutation": first, "machine": shared}
