"""Read recorded public calls and the historical three-profile matrix without executing callers."""

from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import zlib


SIDES = ("parent", "fix")
PROFILES = ("native", "integrated", "stock")
INVALID = (OSError, ValueError, KeyError, TypeError, AttributeError, EOFError, zlib.error)


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _local(base, name, *, within=None):
    path = base / name
    _require(not Path(name).is_absolute() and '..' not in Path(name).parts
             and path.resolve().is_relative_to((within or base).resolve()),
             f"outside evidence directory: {name}")
    return path


def _bound(base, name, expected, *, within=None):
    path = _local(base, name, within=within)
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    _require(digest == expected, f"SHA-256 mismatch for {name}")
    return path


def _public(source, spec, url):
    folder = source.parent
    observations = folder / "observations.json"
    data = json.loads(observations.read_text())
    _require(spec["schema"] == "public-comparison/v1" and spec["source"] == url
             and data["schema"] == "public-observations/v1", "wrong schema or comparison URL")
    _bound(folder, source.name, data["comparisonSha256"])
    runtime = _bound(folder, "runtime.json", data["runtimeSha256"])
    evidence = [observations, runtime]
    # Several S series callers symlink to the same committed Java fixture.
    evidence.extend(_bound(folder, name, sha, within=folder.parents[1]) for name, sha in data["inputs"].items())
    names = json.loads(runtime.read_text())["deployments"]
    _require(names and names.keys() == data["deployments"].keys(), "deployment mismatch")
    grades = {}
    for name, deployment in data["deployments"].items():
        for row in deployment["observations"]:
            key = name, row["id"], row["side"]
            _require(key not in grades and "outcome" in row, f"duplicate or empty observation {key}")
            grades[key] = row["prediction"]
    for question in spec["questions"]:
        deployments = {}
        for name in names:
            if question.get("deployment", name) == name:
                deployments[name] = {side: grades.pop((name, question["id"], side))
                                     for side in SIDES if side not in question.get("omit", {})}
        yield question, spec["revisions"], deployments, evidence, ""
    _require(not grades, "unregistered observations")


def _recorded(root, source, spec):
    """The S series grades are in its audit. The T series kept a per-case assessment."""
    _require(spec["schema"] == "recorded-public-comparison/v1", "wrong archive schema")
    evidence = [_bound(root, name, sha, within=root / "verification") for name, sha in spec["evidence"].items()]
    linked = root / "verification/merged-pr-links"
    measurement = next((f for f in evidence if f.parent == linked / "t01-t10/measurements"), None)
    ids = spec["questions"]
    if measurement:
        result = json.loads(measurement.read_text())
        claims = linked / "t01-t10/claims.json"
        evidence.append(claims)
        registration = json.loads(claims.read_text())[result["case"]]
        raw = json.dumps(registration, sort_keys=True, separators=(",", ":")).encode()
        _require(hashlib.sha256(raw).hexdigest() == result["registrationSha256"]
                 and registration["example"] == source.parent.name, "wrong T series registration")
        _require([q["id"] for q in registration["claims"]] == ids, "T series question mismatch")
        for question, row in zip(registration["claims"], result["assessment"], strict=True):
            _require(row["id"] == question["id"] and row["role"] == question["role"],
                     "T series assessment mismatch")
            grades = {side: row["outcomes"][side]["status"] for side in SIDES}
            reasons = dict.fromkeys(o["reason"] for o in row["outcomes"].values() if o["status"] == "open")
            yield question, result["pins"], {result["case"]: grades}, evidence, " ".join(reasons)
    else:
        audit = linked / "s01-s50/audit.json"
        brief = root / "llm-dlc/loops/spring-boot-merged-pr-links-s01-s50-brief.md"
        evidence.extend([audit, brief])
        case, = [c for c in json.loads(audit.read_text())["cases"] if c["example"] == source.parent.name]
        _require(case["questions"] == ids and all(audit.parent / p in evidence for p in case["evidence"]),
                 "S series evidence mismatch")
        for line in brief.read_text().splitlines():
            if not line.startswith("| spring-projects/spring-boot#"):
                continue
            label, history, prediction, *_ = line.strip("|").split(" | ")
            ident, role = label.strip().split(" · ")
            if ident in ids:
                question = dict(id=ident, role=role, history=history, prediction=prediction)
                grades = {s: o["verdict"] for s, o in case["observations"][ident].items()}
                yield question, case["revisions"], {case["evidenceKind"]: grades}, evidence, ""


def _comparison(root, path, example):
    archived = "recordedComparison" in example
    name = example["recordedComparison" if archived else "publicComparison"]
    _require(Path(name).name == name, "invalid comparison filename")
    source = _local(path.parent, name)
    spec = json.loads(source.read_text())
    url, number = example["source"]["url"], example["id"]
    records = _recorded(root, source, spec) if archived else _public(source, spec, url)
    rows = []
    for question, pins, deployments, evidence, reason in records:
        ident = question["id"]
        grades = {grade for sides in deployments.values() for grade in sides.values()}
        _require(set(pins) == set(SIDES) and grades and grades <= {
            "open", "unassessed", "matched", "refuted", "observed only"}, f"incomplete grades or pins for {ident}")
        unresolved = bool(grades & {"open", "unassessed"})
        surprising = "refuted" in grades
        if not reason:
            reason = ("Observation withheld or incomplete" if unresolved else
                      "Recorded outcome contradicts a prediction" if surprising else
                      "Finite observations on the registered histories and deployments")
        rows.append(dict(id=f"observation:{number}:{ident}", source=str(source.relative_to(root)),
                         example=number, url=url, revisions=pins, role=question["role"], claim=ident,
                         kind="recorded" if archived else "public", statement=question["prediction"],
                         history=question["history"], deployments=deployments, open=unresolved,
                         blocker=reason if unresolved else None,
                         disposition="clarify" if surprising or unresolved else "strengthen", reason=reason,
                         evidence=[str(p.relative_to(root)) for p in evidence]))
    ids = [r["claim"] for r in rows]
    _require(ids and len(set(ids)) == len(ids) == len(spec["questions"]), "missing or duplicate questions")
    return rows


def collect(root: Path, issues: list[str]) -> list[dict]:
    rows = []
    for path in sorted((root / "examples").glob("[0-9]*/example.json")):
        try:
            example = json.loads(path.read_text())
            if "publicComparison" in example or "recordedComparison" in example:
                rows.extend(_comparison(root, path, example))
        except INVALID as exc:
            issues.append(f"{path.relative_to(root)}: {exc}")
    return rows


def casebook(root: Path, issues: list[str]) -> list[dict]:
    base = root / "verification/beyond-jbmc"
    source = base / "casebook/matrix.json.gz"
    rows = []
    try:
        with gzip.open(source, "rt") as stream:
            tasks = json.load(stream)["tasks"]
        _require(isinstance(tasks, list) and tasks, "missing casebook tasks")
    except INVALID as exc:
        issues.append(f"{source.relative_to(root)}: {exc}")
        return rows
    for task in tasks:
        try:
            batch = []
            additional = []
            for item in task["additionalEvidence"]:
                folder = root if item["file"].startswith("examples/") else base
                additional.append(_bound(folder, item["file"], item["sha256"]))
            counts = Counter()
            for prop in task["properties"]:
                name = prop["receipt"]
                # Competition entries record source digests, not a digest of the receipt.
                if "receiptSha256" in prop:
                    receipt = _bound(base, name, prop["receiptSha256"])
                else:
                    receipt = _local(base, name)
                    _require(prop["sourceSha256"] and receipt.is_file(), f"missing receipt {name}")
                profiles = {k: {"disposition": prop[k]["disposition"], "firstProblem": prop[k].get("firstProblem")}
                            for k in PROFILES}
                answers = {k: p["disposition"] for k, p in profiles.items()
                           if p["disposition"] in ("proved", "refuted")}
                counts.update(answers.keys())
                conflict = len(set(answers.values())) > 1
                native = profiles["native"]
                blocker = None if "native" in answers else native["firstProblem"] or native["disposition"]
                method = prop["method"]
                key = f"casebook:{task['id']}:{prop.get('measurement', 'competition')}:{method}"
                batch.append(dict(id=key, source=str(source.relative_to(root)), claim=method, task=task["id"],
                                 unit=task["unit"], statement=task["scope"], profiles=profiles, blocker=blocker,
                                 measurement=prop.get("measurement"),
                                 expected=prop["expected"], open=conflict or not answers,
                                 disposition="reconcile" if conflict else "decided" if answers else "capability",
                                 reason=", ".join(f"{k} {p['disposition']}" for k, p in profiles.items()),
                                 evidence=[str(p.relative_to(root)) for p in [receipt, *additional]]))
            _require(all(counts[k] == task["qualified"][k] for k in PROFILES),
                     f"{task['id']} qualified totals disagree")
            rows.extend(batch)
        except INVALID as exc:
            issues.append(f"{source.relative_to(root)}: {exc}")
    return rows
