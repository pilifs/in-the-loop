"""Check the portable timing question against the collected receipts and attempts."""
from collections import Counter, defaultdict
import csv
import io
from pathlib import Path
import sys
import tarfile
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
    pairs(history, jobs, decode((project_dir / "questions/change.json").read_bytes()))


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
