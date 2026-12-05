"""Qualify disjoint restrictions of a frozen one-int claim at its original compiled entry."""
import re

import checker_output
from targets import finite_check


def check_cover(guard, cells, expected):
    """Require the same individual cells, plus an exact signed-integer union of the guard."""
    if not re.fullmatch(r"code >= 0 && code < [1-9][0-9]*", guard):
        raise ValueError("the original selector needs a contiguous signed-int guard")
    first, last = finite_check.envelope(guard, "code", (1 << 31)-1)
    if cells != expected:
        raise ValueError("cell intervals differ from the independent selector mapping")
    cursor = first
    for cell in cells:
        lo, hi = cell["lo"], cell["hi"]
        if type(lo) is not int or type(hi) is not int or lo != cursor or not lo < hi <= (1 << 31)-1:
            raise ValueError(f"missing, duplicate or overflowing selector at {cursor}")
        cursor = hi
    if cursor != last + 1:
        raise ValueError(f"uncovered selector {cursor}")


def restricted(guard, cell):
    return f"{guard} && code >= {cell['lo']} && code < {cell['hi']}"


def leaf_status(answer, rc, entry, claim, cell):
    wire = checker_output.wire
    if not wire.supported_version(answer):
        return "open", "unsupported checker output version"
    facts = wire.facts(answer)
    if (answer.get("target") != entry or answer.get("assume") != restricted(claim["assume"],cell)
            or answer.get("assert") != claim["assert"]
            or wire.at(answer,"stated","gap_mode") != "strict"
            or wire.at(answer,"stated","checker","engine") != "native"
            or wire.at(answer,"stated","bounds","unwind") != claim["bounds"]["unwind"]
            or wire.at(answer,"search","max_array_length") != claim["bounds"]["maxArrayLength"]
            or wire.at(answer,"stated","observations","exceptions") != "none may be thrown"):
        return "open", "different checker statement or bounds"
    if (rc == 0 and facts["verdict"] == "verified" and facts["complete"] is True
            and facts["vacuity"] == "non-vacuous" and facts["proof"] and
            type(wire.at(answer,"search","properties")) is int and wire.at(answer,"search","properties") == 1):
        return "established", None
    return "open", wire.text(answer.get("problem")) or wire.text(answer.get("output")) or str(facts["verdict"])


def qualify(guard, cells, expected, binding, leaves, inspect):
    """Inspect the raw result again. One missing, foreign or undecided leaf keeps its interval open."""
    check_cover(guard,cells,expected)
    indexed = {}
    for leaf in leaves:
        key = leaf["lo"], leaf["hi"]
        if key in indexed or leaf["binding"] != binding or key not in {(c["lo"],c["hi"]) for c in cells}:
            raise ValueError("duplicate, foreign or out-of-cover leaf")
        indexed[key] = leaf
    residual, proved = [], 0
    for cell in cells:
        leaf = indexed.get((cell["lo"],cell["hi"]))
        status, reason = inspect(leaf,cell) if leaf else ("open","no leaf receipt in this arm")
        if status == "established":
            proved += cell["hi"] - cell["lo"]
        else:
            residual.append({**cell,"reason":reason})
    return {"status":"open" if residual else "established", "admitted":cells[-1]["hi"]-cells[0]["lo"],
            "provedSelectors":proved, "residual":residual}
