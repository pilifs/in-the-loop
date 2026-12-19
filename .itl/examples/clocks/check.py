"""Check the portable timing question against the collected receipts and attempts."""
from collections import Counter, defaultdict
import csv
import io
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
import tomllib

BASE = Path(__file__).resolve().parent
SOURCE = Path("verification/experiments/formal-verification-opportunities")
CSV_PIN = "38e1a3ad6fd6c6964ceb1546e785b20824958699dc1acdd4f333c98e0a8af5da"
INDEX_PIN = "9d294f15f070b13d6d8a3a1c867f21036ab4a2d353d02fa44cad9ee1d22f9c80"
CLOCKS = {"withinWhole": "wholeSeconds", "withinStep": "stepSeconds", "withinCommand": "commandSeconds"}


def project(root):
    """Project only the published table. The command clock can be missing."""
    from itl_inference import Ledger, pin, require
    raw = (root / SOURCE / "costs.csv").read_bytes()
    require(pin(raw) == CSV_PIN, "cost inventory changed")
    ledger = Ledger()
    for line, row in enumerate(csv.DictReader(io.StringIO(raw.decode())), 2):
        job = row["job"]
        whole, step = float(row["wholeElapsedSeconds"]), float(row["stepSeconds"])
        require(row["withinWholeEnvelope"] == str(whole <= 600), f"whole elapsed disagrees at {job}")
        facts = dict(job=job, task=row["task"], trial=row["trial"], arm=row["arm"],
                     wholeSeconds=whole, stepSeconds=step, withinWhole=whole <= 600, withinStep=step <= 600)
        gaps = {}
        if row["measuredCommandSeconds"]:
            command = float(row["measuredCommandSeconds"])
            facts.update(commandSeconds=command, withinCommand=command <= 600)
        else:
            gaps = dict(commandSeconds="no recorded command time", withinCommand="no recorded command time")
        ledger.add(job, "job", f"{SOURCE}/costs.csv#L{line}", facts=facts, gaps=gaps)
    return ledger


def originals(root):
    """Read the separate job index and the clock values it pins. Never unpack to disk."""
    from itl_inference import decode, pin, require
    raw = (root / SOURCE / "collected.json").read_bytes()
    require(pin(raw) == INDEX_PIN, "collection index changed")
    records = {}
    for entry in decode(raw)["jobs"]:
        job = entry["job"]
        folder = root / SOURCE / "receipts" / job
        receipt, packed = (folder / "result.json").read_bytes(), (folder / "evidence.tar.gz").read_bytes()
        require(pin(receipt) == entry["receiptSha256"] and pin(packed) == entry["packSha256"],
                f"evidence changed at {job}")
        result = decode(receipt)
        elapsed = result["timing"]["elapsed"]
        require(result["id"] == job and job not in records and elapsed["state"] == "measured",
                f"check identity and elapsed time at {job}")
        step, = result["steps"]
        with tarfile.open(fileobj=io.BytesIO(packed), mode="r:gz") as archive:
            member, = [m for m in archive if m.name == "attempt.json" and m.isfile()]
            attempt = decode(archive.extractfile(member).read())
        records[job] = dict(arm=entry["arm"], trial=entry["trial"], task=entry["task"],
                            wholeSeconds=elapsed["seconds"], stepSeconds=step["wallSeconds"],
                            commandSeconds=attempt.get("execution", {}).get("wallSeconds"))
    return records


def check(root, modules):
    sys.path.insert(0, str(modules))
    from itl_inference import decode, require
    from itl_questions import compare_frequency, evaluate
    history = project(root)
    config = tomllib.loads((BASE / "project.toml").read_text())["projects"]["timing"]
    project_dir = BASE / "projects/timing"
    require(history.export() == (project_dir / "fixtures" / config["fixture"]).read_bytes()
            and history.revision == config["sha256"], "fixture changed")
    spec = decode((project_dir / "questions/limit.json").read_bytes())
    jobs = originals(root)
    require(len(jobs) == len(history) == 97 and spec["group_by"] == ["arm"]
            and spec["question"]["measure"] == "withinWhole", "different study")
    results = []
    for measure, field in CLOCKS.items():
        question = dict(spec, question=dict(spec["question"], measure=measure))
        for fields in (["arm"], ["arm", "trial"], ["task"]):
            answer = evaluate(history, question, {} if fields == ["arm"] else dict(group_by=fields))
            require(answer["roster"] == sorted(jobs) and not answer["breakdown"]["unassigned"], "wrong roster")
            groups = defaultdict(dict)
            for job, data in sorted(jobs.items()):
                record, = answer["cases"][job]["records"]
                value = data[field]
                state = "unresolved" if value is None else "unexpected" if value > 600 else "expected"
                require(answer["cases"][job]["state"] == state and record["id"] == job
                        and all(record["context"].get(k) == v for k, v in data.items()), f"wrong reading at {job}")
                groups[tuple(data[f] for f in fields)][job] = state
            for group in answer["breakdown"]["groups"]:
                expected = groups.pop(tuple(group["key"]))
                require(group["ids"] == list(expected) and Counter(group["counts"]) == Counter(expected.values()),
                        f"wrong group for {measure} at {group['key']}")
            require(not groups, "missing group")
            if fields == ["arm", "trial"]:
                results.append(answer)
        print(measure, answer["counts"])
    whole, step, command = results
    require(whole["unexpected_ids"] == compare_frequency(whole, step)["cleared"], "wrong step comparison")
    delta = compare_frequency(whole, command)
    require(len(delta["cleared"]) == 12 and len(delta["lost"]) == 41 and not delta["breakdown"]["moved"],
            "wrong command comparison")
    for other in ("withinCommand", "withinStep"):
        proposal = dict(spec, schema="itl-frequency/v2", question=dict(spec["question"], same_as=other),
                        assumptions="Expect the other clock and the whole job to give the same classification.")
        result = evaluate(history, proposal, {})
        for job, data in jobs.items():
            seconds = data[CLOCKS[other]]
            same = None if seconds is None else (data["wholeSeconds"] <= 600) == (seconds <= 600)
            case = result["cases"][job]
            require(case.get("value") is same and (same is not None or case["state"] == "unresolved"),
                    f"wrong agreement for {other} at {job}")
        print("withinWhole compared to", other, result["counts"])
    pairs(history, jobs, decode((project_dir / "questions/change.json").read_bytes()))
    with TemporaryDirectory() as directory:
        subprocess.run(["git", "apply", "--no-index", str(BASE / "deadline.patch")], cwd=directory, check=True)
        target = Path(directory) / ".itl/projects/timing"
        spec = decode((target / "questions/deadline.json").read_bytes())
        checks = decode((target / "checks/deadline.json").read_bytes())
        deadlines(history, jobs, spec, checks)


def deadlines(history, jobs, spec, checks):
    """Read the first trial's tasks from the index and compare the receipt clocks directly."""
    from itl_inference import require
    from itl_questions import check_examples, compare_patterns, evaluate
    first = defaultdict(dict)
    for job, data in jobs.items():
        if data["trial"] == "first":
            task, arm = data["task"], data["arm"]
            require(arm not in first[task], f"duplicate first trial at {task}/{arm}")
            first[task][arm] = job
    require(len(first) == 12 and all("monolith" in slots for slots in first.values()), "incomplete first trial")

    def elapsed(task, arm):
        return jobs[first[task][arm]]["wholeSeconds"]

    over = {k for k in first if elapsed(k, "monolith") > 600}
    require(len(over) == 8, "different overrun population")
    require(checks["question"] == "timing/deadline" and checks["input"] == spec["input"] == "default"
            and checks["project"] == "timing" and spec["question"]["measure"] == "withinWhole",
            "wrong sample or default clock")
    examples = check_examples(history, spec, checks["examples"])
    require([r["case"] for r in examples] == spec["examples"] == ["chunks-1-14", "eof-bom", "eof-separate"]
            and all(r["status"] == "ok" for r in examples), "different reviewed readings")
    for partner in ("transition", "ranges"):
        if partner == "ranges":
            arms = ["monolith", partner]
            spec = dict(spec, question=dict(spec["question"], arms=arms), compare=[arms])
        limit = evaluate(history, spec, {})
        seconds = evaluate(history, spec, dict(measure="wholeSeconds"))
        paired = {k for k in over if partner in first[k]}
        met = {k for k in paired if elapsed(k, partner) <= 600}
        pair, = limit["pairs"]
        require(limit["roster"] == sorted(first) and (pair["left"], pair["right"]) == ("monolith", partner)
                and set(pair["changed_ids"]) == met and set(pair["same_ids"]) == paired - met
                and set(pair["unresolved_ids"]) == over - paired, f"wrong deadline readings for {partner}")
        for key, slots in first.items():
            state = "eligible" if key in over else "excluded"
            require(limit["eligibility"]["states"][key] == seconds["eligibility"]["states"][key] == state,
                    f"different reference outcome at {key}")
            for arm in ("monolith", partner):
                actual = [(r["id"], r["value"]) for r in seconds["cases"][key][arm]]
                expected = [(slots[arm], elapsed(key, arm))] if arm in slots else []
                require(actual == expected, f"wrong receipt at {key}/{arm}")
        change, = compare_patterns(limit, seconds, left_spec=spec, right_spec=spec)["pairs"]
        require(set(change["became_different"]) == {k for k in paired - met
                                                   if elapsed(k, "monolith") != elapsed(k, partner)},
                "elapsed time and crossing a deadline were conflated")
        print(partner, len(met), "met,", len(paired - met), "missed,", len(over - paired), "missing")


def pairs(history, jobs, spec):
    """Read trial, task and timing directly from registrations and receipts."""
    from itl_inference import require
    from itl_questions import compare_patterns, evaluate
    roster = defaultdict(dict)
    outside = set()
    for job, data in jobs.items():
        trial, task = data["trial"], data["task"]
        if data["arm"] != "monolith" or trial not in ("first", "whole-job"):
            outside.add(job)
            continue
        require(trial not in roster[task], f"duplicate {trial} for {task}")
        roster[task][trial] = job
    require(len(roster) == 12 and len(outside) == 81, "different monolith study")
    results = {}
    for measure, field in CLOCKS.items():
        answer = results[measure] = evaluate(history, spec, dict(measure=measure))
        require(answer["roster"] == sorted(roster) and not answer["unknown"] and
                set(answer["excluded"]) == outside, "different trial membership")
        pair, = answer["pairs"]
        require([pair["left"], pair["right"]] == ["first", "whole-job"], "wrong order")
        for task, slots in roster.items():
            values = []
            for trial in ("first", "whole-job"):
                job = slots.get(trial)
                elapsed = jobs[job][field] if job else None
                value = elapsed <= 600 if elapsed is not None else None
                values.append(value)
                expected = [dict(id=job, value=value)] if job else []
                require(answer["cases"][task][trial] == expected, f"wrong time for {task} in {trial}")
            state = "unresolved" if None in values else "same" if values[0] == values[1] else "changed"
            require(task in pair[state + "_ids"], f"wrong comparison for {task}")
        print(measure, pair["changed"], "changed", pair["same"], "same", pair["unresolved"], "unresolved")
    change = compare_patterns(results["withinWhole"], results["withinCommand"], left_spec=spec, right_spec=spec)
    require(change["pairs"][0]["became_equal"] == ["eof-bom", "eof-stream", "units-bom", "units-stream"],
            "wrong changes between clocks")


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
