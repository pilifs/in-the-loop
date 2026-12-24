"""Which claims an experiment's results say are false on the current code, so that a push asks somebody about them.

The two briefs that first kept results like these read them in their own way. That is what counts as recorded here."""
import json
from pathlib import Path

import experiment_results

WATCH = [experiment_results]
ROOT = Path(__file__).parents[2]


def history():
    from replay_inputs import Tree

    tree = Tree(ROOT, *(f"{experiment_results.FOLDER}{name}" for name in ("proof-01-arithmetic", "proof-03-stateful-io")))
    folders = {}
    for path in tree.files:
        if "/runs/" in path and path.endswith(".json"):
            folders.setdefault(path.split("/raw/")[0].removesuffix("/result.json").removesuffix("/summary.json"), []).append(path)
    for (folder, _), files in zip(folders.items(), tree.groups(folders.values()), strict=True):
        found = set().union(*(own(data) for path, data in files.items() if path.endswith(("/summary.json", "/result.json"))))
        yield folder.removeprefix(experiment_results.FOLDER), {path: cut(data) for path, data in files.items()}, sorted(found)


def own(data):
    """The false claims as the briefs' own readers find them."""
    if "checks" in data:
        return {row["id"] for row in data["checks"] if row["side"] != "parent" and row["outcome"] == "refuted"}
    return {claim for claim, sides in data["answers"].items() if (fix := sides.get("fix"))
            and (fix.get("strict", {}).get("verdict") == "refuted" or fix.get("jvm", {}).get("answer") == "broken")}


def matters(key, item) -> bool:
    return bool(key in (*experiment_results.NAMES, "side", "role") or key in experiment_results.HOLDS or experiment_results.FALSE.fullmatch(str(item))
                or experiment_results.SAYS.search(key) or experiment_results.FALSE.fullmatch(key))


def cut(value):
    """VALUE without anything but names, sides, roles and what may be a verdict."""
    if isinstance(value, list):
        return [part for item in value if isinstance(item, (dict, list)) and (part := cut(item))]
    parts = {key: cut(item) if isinstance(item, (dict, list)) else item for key, item in value.items() if isinstance(item, (dict, list)) or matters(key, item)}
    return {key: part for key, part in parts.items() if part not in ({}, [])}


def answer(files):
    found = experiment_results.unanswered([(path, json.dumps(data).encode()) for path, data in files.items()], [], {})
    return next(iter(found.values()), [])
