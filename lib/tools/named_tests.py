"""What one saved run shows about Python tests that somebody names. They need no regression record, and nothing is started.

The verdict is that of guard_evidence, so a linked test has the same one in `factory test guards`. What each attempt recorded comes
from failed_again. Both read the run's receipt and the attempts of the named files, never a log or another run."""
import json
from pathlib import Path

import failed_again
import guard_evidence
import guard_links
import test_costs


def read(root, run, rev, selectors):
    """One row for each of SELECTORS, FILE.py::Class.test, with its result in RUN if that run covers the commit REV.

    A name that can't be resolved, a test file that isn't the one of REV and an unreadable attempt stay with their own row."""
    root, sources = Path(root).resolve(), {}
    inventory = json.loads((root / test_costs.INVENTORY_PATH).read_bytes())
    rows = [dict(selector=selector, execution="unavailable", evidence="unknown", attempts=[]) for selector in dict.fromkeys(selectors)]
    for row in rows:
        try:
            if not row["selector"].partition("::")[0].endswith(".py"):
                raise ValueError("not a Python test, FILE.py::Class.test")
            row.update(guard_links._registered(root, row["selector"], inventory, sources))
        except (ValueError, OSError, SyntaxError, KeyError, TypeError, AttributeError) as error:
            row["problem"] = str(error) if type(error) is ValueError else "the test file or its registration can't be read"
    found = [row for row in rows if "problem" not in row]
    data = guard_evidence.results(root, run, rev, found, dict(run=run, requestedRevision=rev, tests=rows))
    if "problem" in data:
        return data
    found = [row for row in found if "problem" not in row]
    _, attempts, _ = failed_again._read(run, {row["target"] for row in found})
    for row in found:
        row["attempts"] = failed_again._case(attempts, row["target"], row["name"])
        row["evidence"] = _evidence(row["execution"], [a["status"] for a in row["attempts"]])
        if row["evidence"] == "unknown":
            row["problem"] = _doubt(row["execution"], row["attempts"])
    return data


def _evidence(execution, states):
    """The verdict in a reader's words, if the attempts agree with it. It never says why a test is absent."""
    if execution == "mismatch" and all(state in failed_again.FAILED for state in states):
        return "failure"
    if execution == "retry-only" and states[0] in failed_again.FAILED and states[1:] == ["passed"]:
        return "passed on retry"
    return {("matched", "passed"): "first pass", ("skipped", "skipped"): "skip", ("left out", "case absent"): "case absent",
            ("left out", "target left out"): "file absent"}.get((execution, *states), "unknown")


def _doubt(execution, attempts):
    """What keeps a verdict from counting, as far as the record says it."""
    for attempt in attempts:
        if attempt["status"] not in (*failed_again.FAILED, "passed", "skipped", "case absent", "target left out"):
            return f"attempt {attempt['number']} is {attempt['status']}"
    last = attempts[-1]
    if execution == "left out" and last["status"] == "passed":
        tier = last["profile"].get("TEST_COST")
        return f"it passed under TEST_COST={tier}, which isn't for its tier" if tier else "its attempt doesn't say for which tier it ran"
    if execution == "incomplete" and last["status"] == "passed" and attempts[0]["status"] in (*failed_again.FAILED, "passed"):
        return "it passed, and another test of its file failed in that attempt"
    return f"the run's evidence for it is {execution}"
