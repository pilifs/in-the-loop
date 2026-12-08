"""Qualify a case's exploration of schedules on the JVM for its review.

A case registers the question before it runs: `route.scheduleCover` in its plan names a file of its own folder and
that file's SHA-256, and the file (`schedule-cover-question/v1`) says for each claim which scenario class is run with
how many actors, which terminal observations the property allows, and what each revision is predicted to give
(`established`: every schedule ends in an allowed observation; `refuted`: some schedule ends outside them). The
case's job runs `examples/tools/targets/schedule_explorer.py` on the original archives of each side and hands the
review one row a side: `{"claim", "side", "kind": "schedule-cover", "receipt": "runs/JOB/.../receipt.json"}`, with a
`classpath.json` beside the receipt that lists what the explored JVM loaded from, by digest and role.

Nothing of the explorer's own account is taken on trust here. The publisher reads the run records again with
`lib/python/schedule_cover.py`, holds the result to the registered observations, and requires that every archive
the job calls `original` is one the review's public comparison executed for that side, and that the scenario's
source is the registered one. A row that fails any of this is refused; an exploration that stopped at a refusal is
an open row with that first stop.
"""
import gzip
import json
import sys
from pathlib import Path

from project_evidence import ROOT, digest, load, within
from project_pr import Problem

sys.path.insert(0, str(ROOT / "lib/python"))
import schedule_cover  # noqa: E402

SCHEMA = "schedule-cover-question/v1"
PREDICTIONS = ("established", "refuted")


def registration(directory, plan):
    """The case's registered question, as the plan pins it. Problem when the plan names none or another file."""
    pin = (plan.get("route") or {}).get("scheduleCover")
    if not isinstance(pin, dict) or not pin.get("path") or not pin.get("sha256"):
        raise Problem("a schedule cover needs `route.scheduleCover` in the registered plan, with the question's path and SHA-256")
    path = within(directory, pin["path"])
    if not path.is_file() or digest(path.read_bytes()) != pin["sha256"]:
        raise Problem("the schedule-cover question is not the file the plan registers")
    question = load(path)
    claims = question.get("claims")
    if question.get("schema") != SCHEMA or not isinstance(claims, list) or not claims:
        raise Problem(f"the schedule-cover question is no {SCHEMA}")
    known = {claim["id"] for claim in plan["claims"]}
    for entry in claims:
        scenario = entry.get("scenario") or {}
        expected = entry.get("expected") or {}
        if (entry.get("claim") not in known or not isinstance(entry.get("actors"), int) or entry["actors"] < 1
                or not isinstance(entry.get("allowed"), list) or not entry["allowed"] or not all(isinstance(o, str) for o in entry["allowed"])
                or not scenario.get("class") or not scenario.get("source") or not scenario.get("sha256")
                or not expected or not set(expected) <= {"parent", "fix"} or not set(expected.values()) <= set(PREDICTIONS)):
            raise Problem(f"{entry.get('claim')}: register the scenario with its source digest, the actors, the allowed observations and each side's prediction")
    if len({entry["claim"] for entry in claims}) != len(claims):
        raise Problem("one schedule-cover question a claim")
    return {entry["claim"]: entry for entry in claims}


def executed(raw, side):
    """The digests of the archives the public comparison of this job ran for a side."""
    return {entry["sha256"] for deployment in (raw.get("classpath") or {}).values() if isinstance(deployment, dict)
            for entry in deployment.get(side, []) if isinstance(entry, dict)}


def first_stop(summary):
    stop = summary.get("open")
    if isinstance(stop, dict):
        return f"First stop, `{stop.get('class')}`: {stop.get('why')} At `{stop.get('at')}`, in run {stop.get('run')} of the exploration."
    return f"The exploration stopped short: {stop}."


def qualify(root, directory, row, plan, raw, out):
    """One side of one claim, from its collected exploration. Returns the review's row."""
    entry = registration(directory, plan).get(row["claim"])
    side = row["side"]
    if entry is None or side not in entry["expected"]:
        raise Problem(f"{row['claim']} has no registered schedule-cover question for the {side} side")
    receipt_path = within(directory, row["receipt"])
    folder = receipt_path.parent
    if out not in folder.parents or receipt_path.name != "receipt.json":
        raise Problem("the schedule-cover receipt is outside this project execution")
    receipt = load(receipt_path)
    records_path = folder / receipt["records"]["file"]
    if records_path.parent != folder or digest(records_path.read_bytes()) != receipt["records"]["sha256"]:
        raise Problem("the run records are not the ones the schedule-cover receipt names")
    with gzip.open(records_path, "rt") as lines:
        records = [json.loads(line) for line in lines]
    if (receipt.get("scenario") != entry["scenario"]["class"] or receipt.get("actors") != entry["actors"]
            or receipt.get("timedWaits") != entry.get("timedWaits") or receipt.get("blind")):
        raise Problem("the exploration ran another scenario, actor count or wait rule than the one registered")
    source = within(directory, entry["scenario"]["source"])
    if not source.is_file() or digest(source.read_bytes()) != entry["scenario"]["sha256"]:
        raise Problem("the scenario's source is not the registered one")
    loaded = load(folder / "classpath.json")
    originals = [item for item in loaded if item.get("role") == "original"]
    if (not originals or not {item["sha256"] for item in originals} <= executed(raw, side)
            or not any(item.get("role") == "scenario" and item.get("sourceSha256") == entry["scenario"]["sha256"] for item in loaded)):
        raise Problem("the explored classes are not the original archives this job's public comparison ran, or not the registered scenario")
    try:
        summary = schedule_cover.verify(receipt, records, allowed=entry["allowed"])
    except ValueError as refusal:
        raise Problem(f"the schedule-cover records of {row['claim']} ({side}) do not hold: {refusal}") from None
    cover = {"verdict": summary["verdict"], "predicted": entry["expected"][side], "scenario": entry["scenario"]["class"], "actors": entry["actors"],
             "memoryModel": "sequential consistency", "runs": summary["runs"], "transitions": summary["transitions"],
             "instructions": summary["instructions"], "allowed": entry["allowed"], "terminals": summary["terminals"],
             "outside": summary.get("outside", []), "restsOn": summary["rests_on"], "jdk": receipt.get("jdk"),
             "originals": [{"file": Path(item["file"]).name, "sha256": item["sha256"]} for item in originals],
             "ranWhole": sorted(receipt.get("ranWhole") or {}), "seconds": receipt.get("seconds")}
    answer = {"claim": row["claim"], "side": side, "receipt": row["receipt"], "scheduleCover": cover}
    if summary["verdict"] == "open":
        return {**answer, "kind": "open", "conclusion": "open", "blocker": first_stop(summary)}
    if summary["verdict"] == "refuted":
        schedule = next(t for t in receipt["terminals"] if t["observation"] + " | " + t["ends"] == summary["outside"][0])
        cover["witness"] = {"observation": schedule["observation"], "ends": schedule["ends"], "kind": schedule["kind"],
                            "transitions": len(schedule["schedule"]), "run": schedule["first"], "replayed": True}
    kind = "schedule cover" if summary["verdict"] == "established" else "schedule counterexample"
    return {**answer, "kind": kind, "conclusion": "matched" if summary["verdict"] == entry["expected"][side] else "unexpected difference"}


def sentence(row):
    """What a qualified row says in the review, in one sentence."""
    cover = row["scheduleCover"]
    scope = (f"{cover['actors']} actor(s) of `{cover['scenario']}` under sequential consistency: {cover['runs']} run(s), "
             f"{cover['transitions']} transitions, {cover['instructions']} instructions of the original classes")
    if cover["verdict"] == "established":
        seen = ", ".join(f"`{t['terminal'].split(' | ')[0]}`" for t in cover["terminals"])
        return f"Every schedule of {scope} ends in an allowed observation ({seen})."
    if cover["verdict"] == "refuted":
        witness = cover["witness"]
        return (f"A schedule of {scope} ends in `{witness['observation']}` ({witness['kind']}), outside the allowed observations. "
                f"The explorer found it and ran it a second time on the original classes ({witness['transitions']} transitions, run {witness['run']}).")
    return row.get("blocker", "")
