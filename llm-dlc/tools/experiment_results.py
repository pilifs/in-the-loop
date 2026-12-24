"""What jobs found false, before it leaves this machine.

What a job returned is on the line before anyone has reviewed it. Experiments, cases and examples keep it in many forms, written by
our tools and by scripts for a single case. So this looks for a word that says false wherever one stands, and asks where it can't
tell. A claim's role is no reason to pass it over: what a brief calls a negative control can still say something true about the
project.
"""
from __future__ import annotations

import json
import re

FOLDER = "verification/experiments/"
# The folder whose claims somebody answers for, and a file's place in it. What a job brought that did not pass lies beside its record.
PLACE = re.compile(r"(?:verification/results/.+?/outputs/)?(verification/experiments/[^/]+|examples/[^/]+|"
                   r"verification/projects(?:/[^/]+){4}(?:/assessments/[^/]+)?(?:/callers/[^/]+)?)/(.+)")
RECORD = re.compile(r"verification/results/(?:\d{4}/\d\d/\d\d/)?[^/]+/result\.json")
FALSE = re.compile(r"\b(refuted|refutation|violated|violation|broken|disproved|disproven|falsified|counterexample|unexpected difference|"
                   r"prediction mismatch)s?\b", re.I)
# How else a verdict begins that says so. A false proposition that was rejected is a control that worked.
ELSE = re.compile(r"(false(?! proposition rejected)|failure|not established|does not hold)\b|no$", re.I)
HOLDS = {"established", "verified", "proved", "holds"}
OPEN = {"open", "unverifiable", "undecided"}
SAYS = re.compile(r"(verdict|outcome|answer|status|result|conclusion)s?$", re.I)
YES = HOLDS | {"passed", "matches", "returned"}  # `false` under one of these says so
COUNTS = ("failed", "failures", "mismatches")     # and so does a number here
ASIDE = {"predicted", "expected", "ending", "ended"}  # what somebody hoped for, and how one search stopped
CONTROL = "falseControl"  # our tools made this one false, to see that the checker says so
# The code before a change, as a side, a key, a folder or the end of a file's name. What was wrong there is repaired, and public.
OLD = re.compile(r"(^|/)parent(/|$)|[_.-]parent\.\w+$")
OLD_TASK = re.compile(r"(^|/)[^/]+-parent/")  # and how our tools name the folder of a case's task that ran it
NAME = re.compile(r"[A-Za-z0-9][\w.:#$/-]{0,99}", re.ASCII)
KEY = re.compile(r"(?=.*[\d.:#-])[A-Za-z][\w.:#$/-]{0,99}", re.ASCII)  # a claim's name, and neither a plain word nor an input
NAMES = ("id", "claim", "question", "name")


def says(key, item) -> str:
    """What one entry says about its claim: that it is `false`, `holds` or is `open`, or nothing."""
    nested = isinstance(item, (dict, list))
    word = "" if nested else str(item).strip().lower()
    if key in NAMES or word == "none":  # a name, and no verdict yet
        return ""
    if key == "jvmReadbacks" and nested:  # what the program itself returned for some inputs
        rows = item.values() if isinstance(item, dict) else item
        return "false" if any(str(row.get("value") if isinstance(row, dict) else row).lower() == "false" for row in rows) else ""
    if FALSE.match(word) or word == "different" or item is False and (key.lower() in YES or KEY.fullmatch(key)):
        return "false"
    if not SAYS.search(key):
        # The key can be the word, with something in it: {"refuted": ["A1"]}, {"counterexample": {...}}. A number of failures counts
        # inputs, but the status `failed` is about a job.
        wrong = FALSE.fullmatch(key) or key.lower() in COUNTS
        return "false" if wrong and item and not isinstance(item, str) else ""
    if word in HOLDS | OPEN:
        return "holds" if word in HOLDS else "open"
    # A `verdict` in words that nobody knows counts as false.
    return "false" if not nested and (FALSE.search(word) or ELSE.match(word) or key.lower().endswith("verdict")) else ""


def named(value) -> tuple:
    """The claim that a row is about, or that a word in a list stands for."""
    words = [value.get(key) for key in NAMES] if isinstance(value, dict) else [value]
    return next(((word,) for word in words if isinstance(word, str) and NAME.fullmatch(word)), ())


def verdicts(value, name=(), now=True, defect=False):
    """Each verdict in VALUE: the claim it is for, and whether somebody has to look at it. That is one that is false on the
    current code, and a predicted defect that is there. A claim is known by its `id`, or by the key its verdict stands under."""
    if isinstance(value, list):
        for item in value:
            yield from verdicts(item, name, now, defect)
    elif isinstance(value, dict) and named(value) != (CONTROL,):
        name, defect = (*name, *named(value)), defect or str(value.get("role")).strip().lower() == "remaining defect"
        now = not OLD.search(value["side"]) if isinstance(value.get("side"), str) else now
        for key, item in value.items():
            here, still = (*name, key) if KEY.fullmatch(key) else name, (now or key == "fix") and not OLD.search(key)
            # A `prediction` beside an outcome says how the two compare. Alone it is what somebody hoped for.
            if key.lower() in ASIDE or key == CONTROL or key == "prediction" and "outcome" not in value:
                continue
            if said := says(key, item):
                found = still and (said == "false" or defect and said == "holds")
                yield from (((*here, *named(one)), found) for one in (item if isinstance(item, list) else [None]))
            yield from verdicts(item, here, still, defect)


def read(path, data) -> set:
    """The verdicts of the file at PATH in its folder. Somebody has to look at one that can't be read."""
    if not path.endswith((".json", ".jsonl")):
        return set()
    try:
        lines = data.splitlines() if path.endswith(".jsonl") else [data]
        return {found for line in lines if line.strip() for found in verdicts(json.loads(line), now=not OLD.search(path))}
    except (ValueError, RecursionError):
        return {((), True)}


def source(job) -> str:
    """The commit whose claims a job ran."""
    return job.get("sourceCommit") or ""


def false_claims(files, jobs, known) -> dict[str, dict[str, set[str]]]:
    """What is false on the current code, by folder and name, each with the commits whose jobs said so. FILES are pairs of a path and
    its content, JOBS the records that go with them. KNOWN holds the names in each folder that somebody has answered for."""
    said, names, found, brought = {}, {folder: set(claims) for folder, claims in known.items()}, {}, {}
    for job in jobs:
        for output in job.get("outputs") or []:
            brought.setdefault(output["path"], []).append(job)
    for path, data in files:
        place = PLACE.fullmatch(path)
        # What an author wrote into a case or an example is no result.
        if place and (place[1].startswith(FOLDER) or "/".join(place.groups()) in brought and not OLD_TASK.search(place[2])):
            said.setdefault(place.groups(), set()).update(read(place[2], data))
    for (folder, _), rows in said.items():
        names.setdefault(folder, set()).update("/".join(name) for name, _ in rows if name)
    for (folder, path), rows in said.items():
        # The checker's own output names no claim. Its file is called after one and a side, or it stands for itself.
        stem = re.sub(r"(-fix|-pair)?\.\w+$", "", path.rsplit("/", 1)[-1])
        itself = stem if stem in names[folder] else path
        for name in ("/".join(name) or itself for name, look in rows if look):
            found.setdefault(folder, {}).setdefault(name, set()).update(source(job) for job in brought.get(f"{folder}/{path}", ()))
    for job in jobs:
        places = [place.groups() for output in job.get("outputs") or [] if (place := PLACE.fullmatch(output["path"]))]
        mine = [place for place in places if place in said and place[0].startswith(FOLDER)]
        purpose = ((job.get("job") or {}).get("spec") or {}).get("purpose") or "verify"
        if mine and purpose == "verify" and not any(said[place] for place in mine):
            found.setdefault(mine[0][0], {})[job["id"]] = set()  # a proof, and nothing here can say how it ended
    return found


def unanswered(found, answered, same=lambda folder, name, then, now: False) -> dict[str, list[str]]:
    """The names of FOUND that nobody has answered for, by folder. ANSWERED holds for each name the commits whose results somebody
    had seen. SAME says whether a claim is still the same at another commit."""
    def settled(folder, name, commits):
        then = answered.get(folder, {}).get(name)
        return then is not None and all(now in then or any(same(folder, name, old, now) for old in then) for now in commits)

    left = {folder: sorted(name for name, commits in names.items() if not settled(folder, name, commits)) for folder, names in sorted(found.items())}
    return {folder: names for folder, names in left.items() if names}


def stated(value, name) -> list:
    """What a plan or a registration says about the claim NAME, wherever it says so."""
    if isinstance(value, list):
        return [found for item in value for found in stated(item, name)]
    if not isinstance(value, dict):
        return []
    return [*([value] if named(value) == (name,) else []),
            *(found for key, item in value.items() for found in ([item] if key == name else stated(item, name)))]
