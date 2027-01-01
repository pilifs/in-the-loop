"""Which claims the results of jobs say are false on the current code, so that a push asks somebody about them.

The two briefs that first kept such results in an experiment read them in their own way, and that counts as recorded. For a case
it is what its observations said about the plan."""
import json
from pathlib import Path
import re

import experiment_results

WATCH = [experiment_results]
ROOT = Path(__file__).parents[2]


def history():
    from replay_inputs import Tree

    yield from cases(Tree(ROOT, "verification/projects"))
    tree = Tree(ROOT, *(f"{experiment_results.FOLDER}{name}" for name in ("proof-01-arithmetic", "proof-03-stateful-io")))
    folders = {}
    for path in tree.files:
        if "/runs/" in path and path.endswith(".json"):
            folders.setdefault(path.split("/raw/")[0].removesuffix("/result.json").removesuffix("/summary.json"), []).append(path)
    for (folder, _), files in zip(folders.items(), tree.groups(folders.values()), strict=True):
        found = set().union(*(own(path, data) for path, data in files.items() if path.endswith(("/summary.json", "/result.json"))))
        yield folder.removeprefix(experiment_results.FOLDER), {path: cut(data) for path, data in files.items()}, sorted(found)


def cases(tree):
    jobs = {}
    for path in tree.files:
        place = experiment_results.PLACE.fullmatch(path)
        job = place and re.match(r"[\w-]+/(\d{8}-\d{6}-[^/]+)/(?!collector).*\.json$", place[2])  # the collector adds a file of its own
        if job and job[1] != "20261201-015531-pr-eclipse-collect-1-review-78c8f944":  # one of its files was cut off at half a megabyte
            jobs.setdefault((place[1], job[1]), []).append(path)
    for (folder, job), files in zip(jobs, tree.groups(jobs.values()), strict=True):
        found = {name for path, data in files.items() if path.endswith("/observations.json") for name in missed(data)}
        yield f"{folder.removeprefix('verification/projects/')}/{job}", {path: cut(data) for path, data in files.items()}, sorted(found)


def missed(data):
    """The claims that an observation of the current code missed."""
    return [row["id"] for deployment in (data.get("deployments") or {}).values() for row in deployment.get("observations") or []
            if row.get("side") != "parent" and row.get("prediction") not in ("matched", "observed only", "unassessed", None)]


def own(path, data):
    """The false claims as the briefs' own readers find them."""
    if re.fullmatch(experiment_results.FOLDER + r"proof-01-arithmetic/runs/[^/]+/random-[^/]+/summary[.]json", path):
        # Random-method comparisons count violations among expected outcomes.
        # Only a disagreement with the JVM is wrong. There are no claim IDs here.
        rows = data.get("rows")
        if (not isinstance(rows, list) or not rows or data.get("wrong") != []
                or not all(isinstance(row.get("answers"), dict) and row["answers"] for row in rows)):
            raise ValueError("random-method comparison needs review")
        return set()
    if "checks" in data:
        return {row["id"] for row in data["checks"] if row["side"] != "parent" and row["outcome"] == "refuted"}
    return {claim for claim, sides in data["answers"].items() if (fix := sides.get("fix"))
            and (fix.get("strict", {}).get("verdict") == "refuted" or fix.get("jvm", {}).get("answer") == "broken")}


def matters(key, item) -> bool:
    return bool(key in (*experiment_results.NAMES, "side", "role", "prediction") or key in experiment_results.HOLDS or experiment_results.FALSE.fullmatch(str(item))
                or experiment_results.SAYS.search(key) or experiment_results.FALSE.fullmatch(key))


def cut(value):
    """VALUE without anything but names, sides, roles and what may be a verdict."""
    if isinstance(value, list):
        return [part for item in value if isinstance(item, (dict, list)) and (part := cut(item))]
    parts = {key: cut(item) if isinstance(item, (dict, list)) else item for key, item in value.items() if isinstance(item, (dict, list)) or matters(key, item)}
    return {key: part for key, part in parts.items() if part not in ({}, [])} | ({"outcome": "-"} if {"outcome", "prediction"} <= set(value) else {})


def answer(files):
    job = {"id": "-", "outputs": [{"path": path} for path in files if not path.startswith(experiment_results.FOLDER)]}
    found = experiment_results.false_claims([(path, json.dumps(data).encode()) for path, data in files.items()], [job], {})
    return sorted(next(iter(found.values()), []))
