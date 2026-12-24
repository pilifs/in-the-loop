"""What an experiment's results say is false, before they leave this machine.

A brief that studies the checker keeps its results in verification/experiments/NAME, in a form of its own and without a plan
or a review. So this looks for a word that says false wherever one stands, and asks where it can't tell. A claim's role is no
reason to pass it over: what a brief calls a negative control can still say something true about the project.
"""
from __future__ import annotations

import json
import re

FOLDER = "verification/experiments/"
# An experiment and a file's place in it. What a job brought that did not pass lies beside its record.
PLACE = re.compile(r"(?:verification/results/.+?/outputs/)?" + re.escape(FOLDER) + r"([^/]+)/(.+)")
RECORD = re.compile(r"verification/results/(?:\d{4}/\d\d/\d\d/)?[^/]+/result\.json")
FALSE = re.compile(r"\b(refuted|refutation|violated|violation|broken|disproved|falsified|counterexample)s?\b", re.I)
HOLDS = {"established", "verified", "proved", "holds"}
OPEN = {"open", "unverifiable", "undecided"}
SAYS = re.compile(r"(verdict|outcome|answer|status|result|conclusion)s?$", re.I)
ASIDE = {"predicted", "prediction", "expected", "ending", "ended"}  # what somebody hoped for, and how one search stopped
OLD = re.compile(r"(^|[/_.-])parent(/|\.\w+$|$)")  # the code before a change: what was wrong there is repaired, and public
NAME = re.compile(r"[A-Za-z0-9][\w.:#$/-]{0,99}", re.ASCII)
KEY = re.compile(r"(?=.*[\d.:#-])[A-Za-z][\w.:#$/-]{0,99}", re.ASCII)  # a claim's name, and neither a plain word nor an input
NAMES = ("id", "claim", "question", "name")


def says(key, item) -> str:
    """What one entry says about its claim: that it is `false`, `holds` or is `open`, or nothing."""
    word = str(item).strip().lower()
    if not SAYS.search(key):
        wrong = FALSE.fullmatch(word) or item is True and FALSE.fullmatch(key) or item is False and key.lower() in HOLDS
        return "false" if wrong else ""
    if word in HOLDS | OPEN:
        return "holds" if word in HOLDS else "open"
    # A `verdict` in words that nobody knows counts as false.
    return "false" if FALSE.search(word) or word in ("false", "failure", "no") or key.lower().endswith("verdict") else ""


def verdicts(value, name=(), now=True, defect=False):
    """Each verdict in VALUE: the claim it is for, and whether somebody has to look at it. That is one that is false on the
    current code, and a predicted defect that is there. A claim is known by its `id`, or by the key its verdict stands under."""
    if isinstance(value, list):
        for item in value:
            yield from verdicts(item, name, now, defect)
    elif isinstance(value, dict):
        name = next(((*name, value[key]) for key in NAMES if isinstance(value.get(key), str) and NAME.fullmatch(value[key])), name)
        now = not OLD.search(value["side"]) if isinstance(value.get("side"), str) else now
        defect = defect or str(value.get("role")).strip().lower() == "remaining defect"
        for key, item in value.items():
            here, still = (*name, key) if KEY.fullmatch(key) else name, now and not OLD.search(key)
            if key.lower() in ASIDE:
                continue
            if isinstance(item, list) and FALSE.fullmatch(key):  # {"refuted": ["A1"]}
                yield from (((*name, one) if NAME.fullmatch(one) else name, still) for one in item if isinstance(one, str))
            if isinstance(item, (dict, list)):
                yield from verdicts(item, here, still, defect)
            elif said := says(key, item):
                yield here, still and (said == "false" or defect and said == "holds")


def read(path, data) -> set:
    """The verdicts of the file at PATH in its experiment. Somebody has to look at one that can't be read."""
    if not path.endswith((".json", ".jsonl")):
        return set()
    try:
        lines = data.splitlines() if path.endswith(".jsonl") else [data]
        return {found for line in lines if line.strip() for found in verdicts(json.loads(line), now=not OLD.search(path))}
    except (ValueError, RecursionError):
        return {((), True)}


def unanswered(files, jobs, answered) -> dict[str, list[str]]:
    """What nobody has answered for, by experiment. FILES are pairs of a path and its content, JOBS the records of the jobs that
    leave with them, and ANSWERED holds for each experiment what somebody has answered for."""
    said, claims, asked = {}, {name: set(known) for name, known in answered.items()}, set()
    for path, data in files:
        place = PLACE.fullmatch(path).groups()
        said.setdefault(place, set()).update(read(place[1], data))
    for (experiment, _), found in said.items():
        claims.setdefault(experiment, set()).update("/".join(name) for name, _ in found if name)
    for (experiment, path), found in said.items():
        # The checker's own output names no claim. Its file is called after one and a side, or it stands for itself.
        stem = path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        itself = next((name for name in (stem, stem.rpartition("-")[0]) if name in claims[experiment]), path)
        asked.update((experiment, "/".join(name) or itself) for name, look in found if look)
    for job in jobs:
        mine = [key for output in job.get("outputs") or [] if (place := PLACE.fullmatch(output["path"])) and (key := place.groups()) in said]
        purpose = ((job.get("job") or {}).get("spec") or {}).get("purpose") or "verify"
        if mine and purpose == "verify" and not any(said[key] for key in mine):
            asked.add((mine[0][0], job["id"]))  # a proof, and nothing here can say how it ended
    missing = {}
    for experiment, name in sorted(asked):
        if name not in answered.get(experiment, ()):
            missing.setdefault(experiment, []).append(name)
    return missing
