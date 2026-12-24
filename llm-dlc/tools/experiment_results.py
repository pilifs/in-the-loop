"""What an experiment's results say is false, before they leave this machine.

A brief that studies the checker keeps its results in verification/experiments/NAME, in a form of its own and without a plan
or a review. So this looks for a verdict wherever one stands, and asks where it can't tell. A claim's role is no reason to
pass it over: what a brief calls a negative control can still say something true about the project.
"""
from __future__ import annotations

import json
import re

FOLDER = "verification/experiments/"
PLACE = re.compile(re.escape(FOLDER) + r"([^/]+)/(.+)")
SAYS = ("verdict", "outcome", "answer", "status", "result", "conclusion")
FALSE = {"refuted", "violation", "violated", "broken", "false"}
FINE = {"established", "verified", "proved", "holds", "open", "unverifiable", "undecided"}
BEFORE = {"parent", "before", "base"}  # the code before a change: what was wrong there is repaired, and public
NAMES = ("id", "claim", "question", "name")


def verdicts(value, name=(), now=True):
    """Each verdict in VALUE: its claim, and whether that is false on the current code. A claim is known by its `id`, or by the
    key that its answers stand under. One inside another has both names. A `verdict` in words nobody knows counts as false."""
    if isinstance(value, list):
        for item in value:
            yield from verdicts(item, name, now)
    elif isinstance(value, dict):
        own = next((value[key] for key in NAMES if isinstance(value.get(key), str) and re.fullmatch(r"\S{1,100}", value[key])), None)
        name, now = (*name, own) if own else name, now and str(value.get("side")) not in BEFORE
        for key, item in value.items():
            if isinstance(item, (dict, list)):
                yield from verdicts(item, (*name, key) if re.fullmatch(r"(?=.*[\d._:#-])\S{1,100}", key) else name, now and key not in BEFORE)
            elif key in SAYS and (key == "verdict" or str(item).lower() in FALSE | FINE):
                yield name, now and str(item).lower() not in FINE


def read(path, data) -> set:
    """The verdicts of one file. One that can't be read says something false."""
    if not path.endswith((".json", ".jsonl")):
        return set()
    try:
        lines = data.splitlines() if path.endswith(".jsonl") else [data]
        return {found for line in lines if line.strip() for found in verdicts(json.loads(line))}
    except (ValueError, RecursionError):
        return {((), True)}


def unanswered(files, jobs, answered) -> dict[str, list[str]]:
    """What nobody has answered for, by experiment. FILES are pairs of a path and its content, JOBS the records of the jobs that
    leave with them, and ANSWERED holds for each experiment what somebody has answered for, with all that lies below it."""
    said, names, asked = {}, {}, set()
    for path, data in files:
        said.setdefault(path, set()).update(read(path, data))
    for path, found in said.items():
        names.setdefault(PLACE.fullmatch(path)[1], set()).update(name[-1] for name, _ in found if name)
    for path, found in said.items():
        experiment, below = PLACE.fullmatch(path).groups()
        for name, _ in filter(lambda row: row[1], found):
            # The checker's own output names no claim, and its file is called after one. Any other file stands for itself.
            if name or not below.rsplit("/", 1)[-1].startswith(tuple(names[experiment])):
                asked.add((experiment, "/".join(name) or below))
    for job in jobs:
        mine = [output["path"] for output in job.get("outputs") or [] if output["path"] in said]
        if mine and not any(said[path] for path in mine) and ((job.get("job") or {}).get("spec") or {}).get("purpose") == "verify":
            asked.add((PLACE.fullmatch(mine[0])[1], job["id"]))  # a proof, and nothing here can say how it ended
    missing = {}
    for experiment, name in sorted(asked):
        known = [*answered.get(experiment, ()), *missing.get(experiment, ())]
        if not any(name == one or name.startswith(one + "/") for one in known):
            missing.setdefault(experiment, []).append(name)
    return missing
