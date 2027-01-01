"""What one saved run shows about Python tests that somebody names. They need no regression record, and nothing is started.

The verdict is that of guard_evidence, so a linked test has the same one in `factory test guards`. What each attempt recorded comes
from failed_again. Both read the run's receipt and the attempts of the named files, never a log or another run."""
import json
import math
from pathlib import Path
import re

import failed_again
import guard_evidence
import guard_links
import quick_tests
import run_evidence
import test_costs


def _tree(value):
    return value if isinstance(value, str) and re.fullmatch("[0-9a-f]{40}(?:[0-9a-f]{24})?", value) else None


def _request(saved, scope, draws):
    """Optional quick-run inputs. Missing or inconsistent metadata cannot establish the requested policy."""
    def digest(value):
        return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value)

    fields = {"policy", "bases", "only", "rustTestFilter", "timingSha256", "drawSource"}
    if not isinstance(saved, dict) or set(saved) - {"scopeSha256"} != fields:
        return None
    if "scopeSha256" in saved and not digest(saved["scopeSha256"]):
        return None
    policy, bases, only = saved["policy"], saved["bases"], saved["only"]
    if (policy not in ("ordinary", "quick-only", "no-slow-exceptions") or only not in (None, "python", "rust")
            or only == "rust" and policy != "ordinary" or type(saved["rustTestFilter"]) is not bool
            or saved["timingSha256"] is not None and not digest(saved["timingSha256"])
            or saved["drawSource"] not in ("absent", "unavailable", "unused") and not digest(saved["drawSource"])):
        return None
    if draws and (not digest(saved["drawSource"]) or saved["timingSha256"] is None):
        return None
    if scope == "files-quick":
        if bases != [] or only or saved["rustTestFilter"] or saved["drawSource"] != "unused":
            return None
    elif bases is not None and (not isinstance(bases, list) or not bases or not all(map(_tree, bases))):
        return None
    return saved


def _inventory(root):
    try:
        inventory = json.loads((Path(root) / test_costs.INVENTORY_PATH).read_bytes())
    except (OSError, ValueError, RecursionError):
        return {}
    return inventory if isinstance(inventory, dict) else {}


def _registrations(inventory):
    rows = inventory.get("python")
    if not isinstance(rows, list):
        return []
    rows = [r for r in rows if isinstance(r, dict) and isinstance(r.get("file"), str)
            and isinstance(r.get("name"), str)]
    # A run from before a move has the test under its earlier place. Its key only fits the same methods and tiers.
    files = {r["file"] for r in rows}
    earlier = {f: place for f in files if (place := run_evidence.earlier_place(f)) and place not in files}
    return rows + [{**r, "file": earlier[r["file"]]} for r in rows if r["file"] in earlier]


def _choices(selection, registered):
    """Only a matching registration key identifies the methods in a receipt's anonymous slots."""
    for file, key, names in quick_tests.roster(registered, {r["file"] for r in registered}):
        choices = selection["files"].get(key)
        if not isinstance(choices, list) or len(choices) != len(names):
            continue
        for name, item in zip(names, choices):
            if isinstance(item, list) and len(item) == 3:
                yield file, name, item[0]


def _invocation(doc, covered, inventory):
    """Only disclose known fields of a receipt, never paths, command arguments or unrelated selectors."""
    scope = doc.get("scope")
    quick = ("files-quick", "changed-quick")
    other = ("full-default", "changed", "fixture-selection", *(tier + "-selection" for tier in test_costs.RUN_TIERS))
    result = doc.get("result")
    info = dict(scope=scope if scope in quick + other else None, testedTree=_tree(doc.get("tree")),
                endTree=_tree(doc.get("endTree")), covered=covered,
                treeVerified=doc.get("treeVerified") if type(doc.get("treeVerified")) is bool else None,
                result=result if result in ("clean-pass", "verified-retry", "failed/incomplete", "incomplete") else None)
    if scope in quick:
        info["quickRequest"] = None
        workers = doc.get("workers")
        limit = workers.get("python") if isinstance(workers, dict) else None
        info["pythonJobs"] = limit if type(limit) is int and limit > 0 else None
    if "quickSelection" not in doc:
        info["selectionGap"] = "not a quick selection" if scope in other else "selection not recorded"
        return info, {}, set()
    q = doc["quickSelection"]
    # Version 1 uses three samples and a strict 0.2 second threshold. A policy change needs a new
    # format version. Never interpret an older selection using the current machine's settings.
    if (not isinstance(q, dict) or type(q.get("version")) is not int or q["version"] != 1
            or scope not in quick or "tree" not in q or "tree" not in doc or doc["tree"] != info["testedTree"]
            or (q.get("run"), q.get("tree"), q.get("scope")) != (doc["id"], info["testedTree"], scope)
            or q.get("limit") != 0.2 or q.get("tries") != 3
            or type(q.get("drawCount")) is not int or q["drawCount"] < 0 or not isinstance(q.get("files"), dict)):
        info["selectionGap"] = "invalid or mismatched selection"
        return info, {}, set()
    info.update(drawCount=q["drawCount"], limitSeconds=q["limit"], tries=q["tries"],
                quickRequest=_request(q.get("request"), scope, q["drawCount"]))
    draw = quick_tests.recorded_draw(q)
    conflicts = set()
    if draw:
        drawn = set(draw)
        for file, name, choice in _choices(q, _registrations(inventory)):
            selector = file + "::" + name
            if (choice == "drawn") != (selector in drawn):
                conflicts.add(selector)
    if conflicts or not q["drawCount"] and any(
            isinstance(item, list) and item and item[0] == "drawn"
            for choices in q["files"].values() if isinstance(choices, list) for item in choices):
        info["drawGap"] = "recorded draw conflicts with method choices"
    elif scope == "files-quick" and q["drawCount"]:
        info["drawGap"] = "named files have no draw"
    elif draw is None and (q["drawCount"] or "draw" in q):
        info["drawGap"] = "draw order unavailable"
    return info, q["files"], conflicts


def _unknown(reason):
    return dict(state="unknown", reason=reason)


def _selection(info, files, group, row, selected):
    if "selectionGap" in info:
        return _unknown(info["selectionGap"])
    key, names = group
    choices = files.get(key)
    method = row["selector"].partition("::")[2]
    if choices is None or method not in names:
        return _unknown("file not reached or registration changed")
    pos = names.index(method)
    if not isinstance(choices, list) or len(choices) != len(names):
        return _unknown("incomplete selection for this file")
    item = choices[pos]
    if not isinstance(item, list) or len(item) != 3:
        return _unknown("invalid selection record")
    why, count, least = item
    if (type(count) is not int or not 0 <= count <= info["tries"]
            or (count == 0 and least is not None)
            or (count and (type(least) not in (int, float) or not 0 <= least < math.inf))):
        return _unknown("invalid timing basis")
    high = least > info["limitSeconds"] if count == info["tries"] else None
    if (why not in ("filtered", "drawn", "unconditional", "edited", "timing", "unknown")
            or why in ("filtered", "drawn", "edited") and not high
            or why == "timing" and high
            or why in ("drawn", "edited") and info["scope"] != "changed-quick"
            or why == "drawn" and not info["drawCount"]
            or not isinstance(selected, list) or why != "filtered" and row["target"] not in selected):
        return _unknown("inconsistent selection record")
    state = why if why in ("filtered", "drawn", "unknown") else "included"
    if state == "included" and not guard_evidence._in_tier(row, {"TEST_COST": "tool"}):
        state = "other tier"
    if why == "timing":
        why = "no usable samples" if not count else "short history" if high is None else "within limit"
    return dict(state=state, reason=why, samples=count, minimumSeconds=least, overLimit=high,
                roster=key, position=pos)


def read(root, run, rev, selectors, *, receipt=None, inventory=None):
    """One row for each of SELECTORS, FILE.py::Class.test, with its result in RUN if that run covers the commit REV.

    A name that can't be resolved, a test file that isn't the one of REV and an unreadable attempt stay with their own row."""
    root, sources = Path(root).resolve(), {}
    if inventory is None:
        inventory = _inventory(root)
    rows = [dict(selector=selector, execution="unavailable", evidence="unknown", attempts=[]) for selector in dict.fromkeys(selectors)]
    for row in rows:
        try:
            if not row["selector"].partition("::")[0].endswith(".py"):
                raise ValueError("not a Python test, FILE.py::Class.test")
            row.update(guard_links._registered(root, row["selector"], inventory, sources))
        except (ValueError, OSError, SyntaxError, KeyError, TypeError, AttributeError) as error:
            row["problem"] = str(error) if type(error) is ValueError else "the test file or its registration can't be read"
    found = [row for row in rows if "problem" not in row]
    data, receipt = guard_evidence.results_and_receipt(root, run, rev, found,
                                                       dict(run=run, requestedRevision=rev, tests=rows), receipt=receipt)
    for row in rows:
        row["selection"] = _unknown("method identity unavailable" if "problem" in row else "receipt unavailable")
    if not receipt:
        return data
    _, doc = receipt
    if not isinstance(doc, dict) or doc.get("id") != run or doc.get("schema") != "test-run/v1":
        return data
    info, files, conflicts = _invocation(doc, "problem" not in data, inventory)
    data["invocation"] = info
    found = [row for row in found if "problem" not in row]
    if not found:
        return data
    targets = {row["target"] for row in found}
    groups = {f: (key, names) for f, key, names in quick_tests.roster(_registrations(inventory), targets)}
    _, attempts, _ = failed_again._read(run, targets, receipt=receipt)
    for row in found:
        row["selection"] = _selection(info, files, groups[row["target"]], row, doc.get("selected"))
        if f"{row['target']}::{row['selector'].partition('::')[2]}" in conflicts:
            row["selection"] = _unknown(info["drawGap"])
        observed = failed_again._case(attempts, row["target"], row["name"], references=True)
        choice = row["selection"]
        first = observed[0]
        if choice["state"] == "filtered" and (first.get("observed") or first["status"] in
                                              ("passed", "failed", "error", "skipped")):
            choice.update(recordedState="filtered", state="unknown", reason="filter conflicts with observed attempt")
        if choice["state"] == "drawn" and first["status"] == "case absent":
            choice["warning"] = "drawn method absent from the completed attempt"
        if not info["covered"]:
            # Keep observations on the run's own tree apart from evidence for the requested revision.
            row["uncreditedAttempts"] = observed
            continue
        row["attempts"] = observed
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
    if execution == "incomplete" and last["status"] == "passed" and attempts[0]["status"] in failed_again.FAILED:
        return "the recorded pass does not establish a valid retry"
    if execution == "incomplete" and last["status"] == "passed" and attempts[0]["status"] == "passed":
        return "it passed, and another test of its file failed in that attempt"
    return f"the run's evidence for it is {execution}"
