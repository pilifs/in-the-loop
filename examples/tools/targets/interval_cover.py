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

def batch(guard, cells, expected, argv, directory, env, *, workers=1, slice_end=None):
    """Prove the checked half-open partition in one native process. Rust checks
    the converted closed intervals again. Preserve leaf statements independently."""
    import json
    from targets import runtime

    scope = guard
    if slice_end is not None:
        if type(slice_end) is not int or not re.fullmatch(r"code >= 0 && code < [1-9][0-9]*", guard) or not 0 < slice_end <= int(guard.split()[-1]):
            raise ValueError("invalid slice of the frozen envelope")
        scope = f"code >= 0 && code < {slice_end}"
    check_cover(scope, cells, expected)
    request = {"schema": "jvmcontract-batch/v1", "kind": "intervals",
               "lo": cells[0]["lo"], "hi": cells[-1]["hi"] - 1,
               "cells": [{"lo": c["lo"], "hi": c["hi"] - 1} for c in cells]}
    directory.mkdir(parents=True, exist_ok=True)
    source = directory / "partition.json"
    source.write_text(json.dumps(request))
    command = list(argv)
    if command[command.index("--assume") + 1] != guard:
        raise ValueError("different interval guard at launch")
    for arg in ("--report", "--work"):
        if arg in command:
            at = command.index(arg)
            del command[at:at+2]
    command.extend(["--work", str(directory / "batch-work"), "--batch-json", str(source),
                    "--batch-jobs", str(workers)])
    usage = {}
    raw = directory / "batch.json"
    seconds = int(command[command.index("--timeout") + 1])
    state, rc, wall = runtime._run_one(command, directory, raw, directory / "stderr",
                                       seconds * len(cells) + 30, env, usage)
    if state != "exited" or rc not in (0, 1):
        raise ValueError(f"interval batch {state}, exit {rc}")
    result = json.loads(raw.read_bytes())
    if (result.get("schema") != "jvmcontract-batch-result/v1"
            or [item["id"] for item in result["items"]] != [f'{c["lo"]}:{c["hi"]-1}' for c in cells]):
        raise ValueError("interval coverage changed during execution")
    for item, cell in zip(result["items"], cells):
        if item["outcome"].get("assume") != restricted(guard, cell):
            raise ValueError("checker used a different restriction")
        _, completion = checker_output.wire.read(json.dumps([item["outcome"]]), "prove", item["exit"], rows=1)
        if not completion.ok:
            raise ValueError(completion.reason)
    return result["items"], {"wall": wall, "workers": result["workers"], **usage}
