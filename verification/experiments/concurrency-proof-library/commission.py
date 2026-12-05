"""Repeat the original numbered concurrency checks in a job and retain each fresh result."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BUILD = ROOT / "examples/tools/build.py"
CAMPAIGN = ROOT / "verification/next-proof-campaign-results.json"


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def command(number, *args):
    subprocess.run([sys.executable, str(BUILD), number, *args], cwd=ROOT, check=True)


def monitor_claim(task, record, modes):
    property_ = task.split("-")[0]
    rows = [(mode, row) for mode in modes for row in record["explorations"][mode]["completed"]]
    if not rows or any(not record["explorations"][mode]["completed"] for mode in modes):
        raise ValueError(f"{task} lacks a completed invocation order")
    if property_ == "size":
        decisions = [sum(owner != 0 for owner in row["field"]) == (2 if mode.startswith("distinct-") else 1)
                     for mode, row in rows]
    elif property_ == "distinct":
        decisions = [row["returns"] == [1, 1] and row["field"] == [1, 2] for _, row in rows]
    elif property_ in {"history", "histories", "serial"}:
        decisions = [row["linearizable"] for _, row in rows]
    else:
        raise ValueError(f"unregistered monitor property {task}")
    return {"status": "established" if all(decisions) else "refuted", "histories": len(rows),
            "violations": decisions.count(False), "modes": modes}


def rerun(number, folder, target, prior, out):
    decisions = {}
    if number in {"342", "343"}:
        for contract in target["monitorContracts"]:
            records = folder / "records/monitor-histories" / contract["id"]
            before = {p: digest(p) for p in records.glob("*/result.json")}
            command(number, "--monitor-histories", contract["id"])
            fresh = [p for p in records.glob("*/result.json") if before.get(p) != digest(p)]
            if len(fresh) != 1:
                raise ValueError(f"{contract['id']} produced {len(fresh)} new receipts")
            packet = read(fresh[0])
            shutil.copyfile(fresh[0], out / (contract["id"] + ".json"))
            if packet["status"] != contract["expected"] or packet["entry"] != contract["entry"]:
                raise ValueError(f"{contract['id']} changed its subject or conclusion")
            for claim in prior["claims"]:
                if claim["revisions"] == [contract["revision"]]:
                    modes = claim["compiledScheduleProperty"]["modes"]
                    decisions[claim["task"]] = monitor_claim(claim["task"], packet, modes)
    else:
        for workers in (2, 3):
            path = folder / f"records/schedule-reduction/{workers}-workers.json"
            before = digest(path)
            command(number, "--schedule-reduction", "--workers", str(workers))
            if before == digest(path):
                raise ValueError(f"no fresh {workers}-worker result")
            packet = read(path)
            if (not packet["exactOutcomeAgreement"] or len(packet["cases"]) != (12 if workers == 2 else 3)
                    or packet["JVMHistoriesMatched"] != (36 if workers == 2 else 0)):
                raise ValueError(f"incomplete {workers}-worker schedule corpus")
            shutil.copyfile(path, out / path.name)
        decisions["owners-identity"] = {"status": "established", "twoWorkerJVMHistories": 36,
                                         "threeWorkerJVMHistories": 0}
        witness = next(c["JVMWitnessReplays"][0] for c in prior["claims"] if c["task"] == "owners-named")
        archived = ROOT / witness["file"]
        if digest(archived) != witness["sha256"]:
            raise ValueError("the archived JVM witness changed")
        with tempfile.TemporaryDirectory() as tmp:
            inputs = Path(tmp) / "inputs.json"
            inputs.write_text(json.dumps({"inputs": read(archived)["inputs"]}))
            args = [sys.executable, str(BUILD), number, "--task", "owners-named", "--replay-witness", str(inputs)]
            replay = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, check=True)
            reviewed = json.loads(replay.stdout)
        packet = folder / reviewed["path"]
        result = read(packet)
        shutil.copyfile(packet, out / "owners-named.json")
        if (reviewed["status"] != "witness-reproduced" or result.get("reproduced") is not True
                or result["observations"] != ["result", "exception"]
                or result["inputs"] != read(archived)["inputs"] or result["sides"]["named"]["values"] != [0, None]):
            raise ValueError("the original JVM did not reproduce the named-seat control")
        decisions["owners-named"] = {"status": "refuted", "method": "original JVM replay"}
    actual = {k: v["status"] for k, v in decisions.items()}
    expected = {c["task"]: c["expected"] for c in prior["claims"]}
    if actual != expected:
        raise ValueError(f"changed commissioning outcomes: {actual}, registered {expected}")
    return decisions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", choices=("baseline", "baseline-repeat", "qualified"))
    parser.add_argument("number", choices=("342", "343", "344"))
    args = parser.parse_args()
    folder, = (ROOT / "examples").glob(args.number + "-*")
    prior = next(x for x in read(CAMPAIGN)["examples"] if str(x["example"]) == args.number)
    baseline = read(HERE / "first-read.json")
    implementation = {name: digest(ROOT / name) for name in baseline["methods"]}
    if args.trial.startswith("baseline") and implementation != baseline["methods"]:
        raise ValueError("the baseline job requires the original proof and publication methods")
    out = HERE / "runs" / args.trial / args.number
    out.mkdir(parents=True, exist_ok=True)
    decisions = rerun(args.number, folder, read(folder / "target.json"), prior, out)
    summary = {"schema": "concurrency-commissioning/v1", "example": args.number, "trial": args.trial,
               "targetSha256": digest(folder / "target.json"), "methods": implementation,
               "claims": decisions, "receipts": {p.name: digest(p) for p in sorted(out.glob("*.json"))
                                                  if p.name != "summary.json"}}
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"{args.number}: {len(decisions)} registered verdicts reproduced")


if __name__ == "__main__":
    main()
