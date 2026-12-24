"""What jobs found false, before it leaves this machine.

A brief that studies the checker keeps its results in verification/experiments/NAME, in a form of its own and without a plan
or a review. So this looks for a word that says false wherever one stands, and asks where it can't tell. A claim's role is no
reason to pass it over: what a brief calls a negative control can still say something true about the project.

What a job returned for a case or an example is on the line before anyone has reviewed it. Our own tools wrote it, so there
the few words that they use are enough.
"""
from __future__ import annotations

import json
import re

FOLDER = "verification/experiments/"
# The folder whose claims somebody answers for, and a file's place in it. What a job brought that did not pass lies beside its record.
PLACE = re.compile(r"(?:verification/results/.+?/outputs/)?"
                   r"(verification/experiments/[^/]+|examples/[^/]+|verification/projects/.+?(?=/[\w-]+/\d{8}-\d{6}-))/(.+)")
RECORD = re.compile(r"verification/results/(?:\d{4}/\d\d/\d\d/)?[^/]+/result\.json")
FALSE = re.compile(r"\b(refuted|refutation|violated|violation|broken|disproved|disproven|falsified|counterexample)s?\b", re.I)
ELSE = re.compile(r"(false|failure|not established|does not hold)\b|no$", re.I)  # how else a verdict begins that says so
HOLDS = {"established", "verified", "proved", "holds"}
OPEN = {"open", "unverifiable", "undecided"}
SAYS = re.compile(r"(verdict|outcome|answer|status|result|conclusion)s?$", re.I)
ASIDE = {"predicted", "prediction", "expected", "ending", "ended"}  # what somebody hoped for, and how one search stopped
# The code before a change, as a side, a key, a folder or the end of a file's name. What was wrong there is repaired, and public.
OLD = re.compile(r"(^|/)parent(/|$)|[_.-]parent\.\w+$")
NAME = re.compile(r"[A-Za-z0-9][\w.:#$/-]{0,99}", re.ASCII)
KEY = re.compile(r"(?=.*[\d.:#-])[A-Za-z][\w.:#$/-]{0,99}", re.ASCII)  # a claim's name, and neither a plain word nor an input
NAMES = ("id", "claim", "question", "name")

# What our tools write in a case or an example about a claim that came out false or not as predicted, and how they name the old code.
AGAINST = re.compile(r"(unexpected difference|refuted|violated|violation)( by original jvm)?", re.I)
BEFORE = re.compile(r"(^|[/_.-])parent(/|\.\w+$|$)")
CONTROL = "falseControl"  # they made this one false, to see that the checker says so


def says(key, item) -> str:
    """What one entry says about its claim: that it is `false`, `holds` or is `open`, or nothing."""
    nested = isinstance(item, (dict, list))
    word = "" if nested else str(item).strip().lower()
    if FALSE.match(word) or item is False and (key.lower() in HOLDS | {"passed"} or KEY.fullmatch(key)):
        return "false"
    if not SAYS.search(key):
        # The key can be the word, with something in it: {"refuted": ["A1"]}, {"counterexample": {...}}. A number of failures counts
        # inputs, but the status `failed` is about a job.
        wrong = FALSE.fullmatch(key) or key.lower() in ("failed", "failures")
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
    elif isinstance(value, dict):
        name, defect = (*name, *named(value)), defect or str(value.get("role")).strip().lower() == "remaining defect"
        now = not OLD.search(value["side"]) if isinstance(value.get("side"), str) else now
        for key, item in value.items():
            here, still = (*name, key) if KEY.fullmatch(key) else name, (now or key == "fix") and not OLD.search(key)
            if key.lower() in ASIDE:
                continue
            if said := says(key, item):
                found = still and (said == "false" or defect and said == "holds")
                yield from (((*here, *named(one)), found) for one in (item if isinstance(item, list) else [None]))
            yield from verdicts(item, here, still, defect)


def surprises(value, name=()):
    """The claims of a case or an example that came out false on the current code, or not as predicted."""
    if isinstance(value, list):
        for item in value:
            yield from surprises(item, name)
    elif isinstance(value, dict) and value.get("side") != "parent":
        name = named(value) or name
        for key, item in value.items():
            if isinstance(item, str) and (SAYS.search(key) or key == "prediction") and AGAINST.fullmatch(item) and name != (CONTROL,):
                yield name, True
            elif key != CONTROL and not BEFORE.search(key):
                yield from surprises(item, name)


def read(folder, path, data) -> set:
    """The verdicts of the file at PATH in FOLDER. Somebody has to look at one that can't be read."""
    own = folder.startswith(FOLDER)
    if not path.endswith((".json", ".jsonl")) or not own and BEFORE.search(path):
        return set()
    try:
        rows = [json.loads(line) for line in (data.splitlines() if path.endswith(".jsonl") else [data]) if line.strip()]
        return {found for row in rows for found in (verdicts(row, now=not OLD.search(path)) if own else surprises(row))}
    except (ValueError, RecursionError):
        return {((), True)}


def source(job) -> str:
    """The commit whose claims a job ran."""
    return job.get("sourceCommit") or ""


def stated(value, name) -> list:
    """What a plan or a registration says about the claim NAME, wherever it says so."""
    if isinstance(value, list):
        return [found for item in value for found in stated(item, name)]
    if not isinstance(value, dict):
        return []
    return [*([value] if named(value) == (name,) else []),
            *(found for key, item in value.items() for found in ([item] if key == name else stated(item, name)))]


def unanswered(files, jobs, answered, same=lambda folder, name, then, now: False) -> dict[str, list[str]]:
    """What nobody has answered for, by folder. FILES are pairs of a path and its content, and JOBS the records of the jobs that
    leave with them. ANSWERED holds for each folder and name the commits whose results were there when somebody answered. SAME
    says whether a claim is still the same at another commit."""
    said, claims, asked, brought = {}, {folder: set(names) for folder, names in answered.items()}, [], {}
    for job in jobs:
        for output in job.get("outputs") or []:
            brought.setdefault(output["path"], []).append(job)
    for path, data in files:
        place = PLACE.fullmatch(path)
        # What an author wrote into a case or an example is no result.
        if place and (place[1].startswith(FOLDER) or "/".join(place.groups()) in brought):
            said.setdefault(place.groups(), set()).update(read(*place.groups(), data))
    for (folder, _), found in said.items():
        claims.setdefault(folder, set()).update("/".join(name) for name, _ in found if name)
    for (folder, path), found in said.items():
        # The checker's own output names no claim. Its file is called after one and a side, or it stands for itself.
        stem = re.sub(r"(-fix|-pair)?\.\w+$", "", path.rsplit("/", 1)[-1])
        itself = stem if stem in claims[folder] else path
        commits = {source(job) for job in brought.get(f"{folder}/{path}", ())}
        asked += [(folder, "/".join(name) or itself, commits) for name, look in found if look]
    for job in jobs:
        mine = [key for output in job.get("outputs") or [] if (place := PLACE.fullmatch(output["path"])) and (key := place.groups()) in said]
        purpose = ((job.get("job") or {}).get("spec") or {}).get("purpose") or "verify"
        if mine and mine[0][0].startswith(FOLDER) and purpose == "verify" and not any(said[key] for key in mine):
            asked.append((mine[0][0], job["id"], ()))  # a proof, and nothing here can say how it ended
    missing = {}
    for folder, name, commits in asked:
        then = answered.get(folder, {}).get(name)
        if then is None or not all(now in then or any(same(folder, name, old, now) for old in then) for now in commits):
            missing.setdefault(folder, set()).add(name)
    return {folder: sorted(names) for folder, names in sorted(missing.items())}
