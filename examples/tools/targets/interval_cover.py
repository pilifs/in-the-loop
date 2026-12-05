"""Qualify disjoint restrictions of a frozen one-int claim at its original compiled entry."""
import re

import checker_output
import proof_coverage
from targets import finite_check


def check_cover(guard, cells, expected):
    """Require the independently derived cells and an exact signed-integer union of the guard."""
    if not re.fullmatch(r"code >= 0 && code < [1-9][0-9]*", guard):
        raise ValueError("the original selector needs a contiguous signed-int guard")
    first, last = finite_check.envelope(guard, "code", (1 << 31) - 1)
    if cells != expected:
        raise ValueError("cell intervals differ from the independent selector mapping")
    cursor = first
    for cell in cells:
        low, high = cell["lo"], cell["hi"]
        if type(low) is not int or type(high) is not int or low != cursor or not low < high < 1 << 31:
            raise ValueError(f"missing, duplicate or overflowing selector at {cursor}")
        cursor = high
    if cursor != last + 1:
        raise ValueError(f"uncovered selector {cursor}")


def restricted(guard, cell):
    return f"{guard} && code >= {cell['lo']} && code < {cell['hi']}"


def leaf_status(answer, rc, entry, claim, cell):
    wire = checker_output.wire
    if not wire.supported_version(answer):
        return "open", "unsupported checker output version"
    if (
        answer.get("target") != entry
        or answer.get("assume") != restricted(claim["assume"], cell)
        or answer.get("assert") != claim["assert"]
        or wire.at(answer, "stated", "gap_mode") != "strict"
        or wire.at(answer, "stated", "checker", "engine") != "native"
        or wire.at(answer, "stated", "bounds", "unwind") != claim["bounds"]["unwind"]
        or wire.at(answer, "search", "max_array_length") != claim["bounds"]["maxArrayLength"]
        or wire.at(answer, "stated", "observations", "exceptions") != "none may be thrown"
    ):
        return "open", "different checker statement or bounds"
    facts = wire.facts(answer)
    if facts["verdict"] == "verified":
        parameters = wire.at(answer, "stated", "domain", "parameters")
        expected = [{"name": "code", "type": "int", "kind": "primitive", "null": False}]
        if parameters != expected or facts["assumedGaps"] or facts["contractGaps"]:
            return "open", "different symbolic input domain or an assumed gap"
    if (
        rc == 0
        and facts["verdict"] == "verified"
        and facts["complete"] is True
        and facts["vacuity"] == "non-vacuous"
        and facts["proof"]
        and wire.integer(wire.at(answer, "search", "properties")) == 1
    ):
        return "established", None
    return "open", wire.text(answer.get("problem")) or wire.text(answer.get("output")) or str(facts["verdict"])


def qualify(guard, cells, expected, binding, leaves, inspect):
    """Inspect the sealed raw result again. A foreign, absent or undecided leaf cannot close its interval."""
    check_cover(guard, cells, expected)
    def key(leaf):
        if leaf["binding"] != binding or any(type(leaf[k]) is not int for k in ("lo", "hi")):
            raise ValueError("foreign or out-of-cover leaf")
        return leaf["lo"], leaf["hi"]

    indexed = proof_coverage.index_cover(((c["lo"], c["hi"]) for c in cells), leaves, key, partial=True)

    residual = []
    proved = 0
    for cell in cells:
        leaf = indexed.get((cell["lo"], cell["hi"]))
        status, reason = inspect(leaf, cell) if leaf else ("open", "no leaf receipt in this arm")
        if status == "established":
            proved += cell["hi"] - cell["lo"]
        else:
            residual.append({**cell, "reason": reason})
    return {
        "status": "open" if residual else "established",
        "admitted": cells[-1]["hi"] - cells[0]["lo"],
        "provedSelectors": proved,
        "residual": residual,
    }
