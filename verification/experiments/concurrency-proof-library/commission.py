"""Repeat the original numbered concurrency checks in a job and retain each fresh result."""

import argparse
import gzip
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


def recheck_frontier(number, contract, receipt, out):
    packet = read(receipt)
    command(number, "--monitor-histories", contract["id"], "--check-frontier", str(receipt))
    if contract["id"] != "tickets-method":
        return
    graphs = json.loads(gzip.decompress((receipt.parent / "frontier.json.gz").read_bytes()))
    rows = graphs["modes"]["overlap"]["nodes"]
    node, row = next((i, r) for i, r in enumerate(rows) if r[1] >= 0 and r[2] >= 0)
    row[2] = -1
    with tempfile.TemporaryDirectory() as td:
        changed = Path(td) / "result.json"
        compressed = changed.parent / "frontier.json.gz"
        compressed.write_bytes(gzip.compress(json.dumps(graphs).encode(), mtime=0))
        packet["frontier"]["sha256"] = digest(compressed)
        changed.write_text(json.dumps(packet))
        cmd = [sys.executable, str(BUILD), number, "--monitor-histories", contract["id"], "--check-frontier", str(changed)]
        failed = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
        expected = f"missing enabled successor at state {node} for worker-1"
        if failed.returncode != 1 or expected not in failed.stderr:
            raise ValueError(f"removed enabled edge did not reach its coverage check: {failed.stderr}")
        diagnostic = next(line for line in failed.stderr.splitlines() if expected in line)
    (out / "missing-successor.json").write_text(json.dumps(
        {"contract": contract["id"], "mode": "overlap", "node": node, "actor": "worker-1",
         "fault": "remove an enabled edge and rehash the certificate", "refused": diagnostic}, indent=2) + "\n")


def rerun(number, folder, target, prior, out, trial):
    decisions = {}
    numbered = []
    if number in {"342", "343"}:
        for contract in target["monitorContracts"]:
            records = folder / "records/monitor-histories" / contract["id"]
            before = {p: digest(p) for p in records.glob("*/result.json")}
            command(number, "--monitor-histories", contract["id"])
            fresh = [p for p in records.glob("*/result.json") if before.get(p) != digest(p)]
            if len(fresh) != 1:
                raise ValueError(f"{contract['id']} produced {len(fresh)} new receipts")
            packet = read(fresh[0])
            if trial.startswith("qualified"):
                recheck_frontier(number, contract, fresh[0], out)
                numbered.extend((fresh[0], fresh[0].parent / "frontier.json.gz"))
            else:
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
            if trial.startswith("qualified"):
                archived = [p for p in path.with_suffix("").glob("*/result.json") if digest(p) == digest(path)]
                if len(archived) != 1:
                    raise ValueError("the new seat measurement has no unique immutable numbered receipt")
                numbered.append(archived[0])
            else:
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
    return decisions, numbered


def verified_collection(record):
    """Reopen one original collector and each file its output inventory names."""
    result_file = ROOT / record["receipt"]
    raw = gzip.decompress((ROOT / record["archivedReceipt"]).read_bytes())
    if hashlib.sha256(raw).hexdigest() != record["receiptSha256"]:
        raise ValueError(f"{record['job']} collector receipt differs")
    if result_file.is_file() and result_file.read_bytes() != raw:
        raise ValueError(f"{record['job']} archived and published receipts disagree")
    result = json.loads(raw)
    inventory = {item["path"]: item["sha256"] for item in result["outputs"]}
    if ((result["id"], result["status"], result["sourceCommit"]) !=
            (record["job"], record["status"], record["source"]) or inventory != record["outputs"]):
        raise ValueError(f"{record['job']} job or output inventory differs")
    files = {}
    for name, expected in inventory.items():
        path = ROOT / record.get("retained", {}).get(name, name)
        if digest(path) != expected:
            raise ValueError(f"{name} differs from its collector")
        files[name] = path
    return result, files


def read_results():
    """Read the immutable receipt index and reproduce the counts without launching a checker."""
    records = read(HERE / "commissioning-receipts.json")["jobs"]
    batches = {}
    for record in records:
        result, files = verified_collection(record)
        inventory = record["outputs"]
        row = {"status": result["status"], "job": result["id"], "stepSeconds": result["steps"][0]["wallSeconds"]}
        batches.setdefault(record["batch"], {})[record["example"]] = row
        if result["status"] != "passed":
            row["firstFailure"] = record["firstFailure"]
            continue
        summary, = (read(path) for path in files.values() if path.name == "summary.json")
        for name, expected in summary.get("numberedReceipts", {}).items():
            if inventory.get(name) != expected:
                raise ValueError(f"{name} was not collected on this attempt")
        row["claims"] = {k: v["status"] for k, v in summary["claims"].items()}
        if record["example"] in ("342", "343") and summary.get("numberedReceipts"):
            counts = [v for p in files.values() if p.name == "result.json"
                      for v in read(p)["frontier"]["checked"].values()]
            row.update(modes=len(counts), states=sum(v["states"] for v in counts),
                       enabledTransitions=sum(v["enabledTransitions"] for v in counts))
        if record["example"] == "344" and summary.get("numberedReceipts"):
            two, = (read(p) for p in files.values() if p.name == "result.json" and "2-workers" in p.parts)
            case, = (c for c in two["cases"] if c["shape"] == "shared-log" and c["calls"] == [2, 2])
            row["sharedLogTwoCallsEach"] = case["measurements"]
            row["byNameMissing"] = case["byNameMissing"]
    return batches


def read_round_two():
    """Reopen the sealed transfer, both numbered attempts and the setup that stopped before execution."""
    sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
    import project_environment
    import rounds

    folder = ROOT / "llm-dlc/loops/rounds/in-the-loop-concurrency-proof-library/2"
    seal = "4c72542080ba9d42c719001c4cac47bf5d72e964a349cec02c6b162d50361512"
    report = read(folder / "results" / (seal + ".json"))
    plan = read(folder / "declaration.json")
    outcomes = {m["slot"]: m["outcome"] for m in report["members"]}
    if (rounds.digest({k: v for k, v in plan.items() if k != "planSha256"}) != plan["planSha256"]
            or rounds.seal_of(plan, outcomes) != seal or report["sealSha256"] != seal):
        raise ValueError("round two differs from the declared plan and sealed outcomes")
    jackson, reactor = report["members"]
    evidence = jackson["outcome"]["evidence"]
    review_file = ROOT / evidence["review"]
    if digest(review_file) != evidence["reviewSha256"]:
        raise ValueError("the landed Jackson review differs from its seal")
    review = read(review_file)
    attempts = []
    for job in review["attempts"]:
        result = ROOT / "verification/results/2026/12/06" / job["job"] / "result.json"
        if digest(result) != job["receiptSha256"]:
            raise ValueError(f"{job['job']}: collector differs from the landed review")
        collected = read(result)
        for item in collected["outputs"]:
            if digest(ROOT / item["path"]) != item["sha256"]:
                raise ValueError(f"{item['path']} differs from the original collector")
        attempts.append({"job": job["job"], "status": collected["status"], "outputs": len(collected["outputs"])})
    claims = {c["id"]: c for c in review["claims"]}
    formal = claims["q7"]["sides"]["fix"]
    numbered = read(review_file.parent / formal["receipt"])
    bindings = read(review_file.parent / "runs" / attempts[-1]["job"] / "site-bindings.json")
    first, = (review_file.parent / "runs" / attempts[0]["job"]).glob("receipts/q7-fix/executions/*/attempt.json")
    case = ROOT / reactor["case"]
    gate = project_environment.admission(ROOT, read(case / "comparison.json"), read(case / "plan.json"), read(case / "handoff.json"))
    if gate["eligible"] or gate["roleStops"].get("observation") != reactor["outcome"]["why"]:
        raise ValueError("the sealed Reactor handoff no longer reproduces its recorded stop")
    return {"seal": seal, "jobs": attempts, "firstNumberedStop": read(first)["refusal"],
            "serial": {k: {side: v["observation"] for side, v in c["sides"].items()}
                       for k, c in claims.items() if c.get("paired", {}).get("status") == "established"},
            "strict": {**{k: formal[k] for k in ("checkedEntry", "engine", "assume", "assert", "bounds", "jdk")},
                       "status": numbered["conclusion"]["status"], "vacuous": numbered["conclusion"]["vacuous"]},
            "jvmSlot": bindings["jvmReadback"], "reactor": {"eligible": gate["eligible"], "blocked": gate["blocked"]}}


def reactor_setup():
    """Recompose the launch environment in memory from the original setup jobs."""
    sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
    import project_environment
    import project_evidence

    frozen = ROOT / "llm-dlc/loops/rounds/in-the-loop-concurrency-proof-library/2"
    receipt = read(frozen / "results/4c72542080ba9d42c719001c4cac47bf5d72e964a349cec02c6b162d50361512.json")
    member, = (m for m in receipt["members"] if m["position"] == "reactor-current-connection")
    case = ROOT / member["case"]
    pair, plan = read(case / "comparison.json"), read(case / "plan.json")
    first = read(case / "handoff.json")
    bound = project_evidence.handoff(ROOT, pair, project_evidence.job_setup.queue_view())
    gate = project_environment.admission(ROOT, pair, plan, bound)
    if (gate["blocked"] or gate["eligible"] != [q["id"] for q in plan["claims"]]
            or bound["lockSha256"] != first["lockSha256"] or bound["buildJdk"] != first["jdk"]):
        raise ValueError("the registered roles did not resolve on the original setup")
    return {"roundSeal": receipt["sealSha256"], "slot": member["slot"], "revisions": bound["revisions"],
            "firstHandoffSha256": digest(case / "handoff.json"), "firstStop": member["outcome"]["why"],
            "inputLockSha256": bound["lockSha256"], "buildJdk": bound["buildJdk"], "launcher": bound["jdk"],
            "eligible": gate["eligible"], "roles": gate["prepared"],
            "scope": "Environment admission on the original receipts. The project caller and checker have not run."}


def read_permission():
    """Validate the collector and independently check the published model graph without starting TLC."""
    sys.path[:0] = [str(ROOT / "llm-dlc/tools"), str(ROOT / "examples/tools")]
    import project_protocol

    job, outputs = verified_collection(read(HERE / "round-3/permission-job.json"))
    folder = ROOT / "examples/650-reference-array-atomics/protocol"
    registration = folder / "protocol-question.json"
    req = read(registration)
    by_name = {p.name: p for p in outputs.values()}
    summary = read(by_name["result.json"])
    invoked = f"python3 {(folder / 'trial.py').relative_to(ROOT)} --run {digest(registration)}"
    if ([step["run"] for step in job["job"]["spec"]["steps"]] != [invoked]
            or summary["job"] != job["id"] or summary["registrationSha256"] != digest(registration)
            or summary["arguments"] != project_protocol.configuration(req, (folder / req["config"]).read_text())
            or any(summary[k] != req[k] for k in ("assessment", "url", "toolSha256", "jdkReleaseSha256"))
            or any(digest(ROOT / name) != sha for name, sha in req["inputs"].items())):
        raise ValueError("the registered model, toolchain or recorded job differs")
    exploration = project_protocol.exploration(req, by_name["tlc-output.txt"].read_text(), by_name["states.txt"].read_text(),
                                               summary["exitCode"])
    controls = read(by_name["controls.json"])
    if exploration != summary["exploration"] or exploration != controls["exploration"]:
        raise ValueError("the independent successor cover differs from the original collector")
    return {"job": job["id"], "status": job["status"], "seconds": job["steps"][0]["wallSeconds"],
            "peakBytes": job["usage"]["peakMemoryBytes"], **controls}


def read_atomics():
    """Recover the native decisions and independent JVM observations from each numbered attempt."""
    index = read(HERE / "round-2/atomic-jobs.json")
    rows = []
    for entry in index["jobs"]:
        job, files = verified_collection(entry)
        tasks = {}
        for name, path in files.items():
            if path.name != "result.json" or "/receipts/" not in name:
                continue
            receipt = read(path)
            claim = receipt["claim"]["statement"]["claim"]
            task, attempt = claim["task"], receipt["attempt"]["id"]
            prefix = Path(name).parent
            journal = prefix.parent / "executions" / attempt
            raw, = read(files[(journal / "checker.json").as_posix()])["outcomes"]
            execution = read(files[(journal / "attempt.json").as_posix()])
            checker = execution["checker"]
            decision = receipt["conclusion"]
            verdicts = {"verified": "established", "violation": "refuted", "unverifiable": "unresolved"}
            if (task in tasks or prefix.name != attempt or execution["claimKey"] != claim["key"]
                    or receipt["attempt"]["pipeline"]["jobId"] != job["id"]
                    or checker["commit"] != job["sourceCommit"] or checker["libTree"] != job["jvmcontract"]["libTree"]
                    or raw["stated"]["checker"]["engine"] != "native" or raw["stated"]["gap_mode"] != "strict"
                    or (raw["assume"], raw["assert"]) != (claim["assume"], claim["assert"])
                    or verdicts[raw["verdict"]] != decision["status"]):
                raise ValueError(f"{name}: the raw native result or claim binding differs")
            controls = read(files[(prefix / "records/controls.json").as_posix()])["records"]
            measured = {}
            for control in controls:
                observations = control["observations"]
                if (control["status"] != "exited" or control["exitCode"] != 0 or control["revision"] in measured
                        or any(type(r.get("input")) is not int or type(r.get("result")) is not int for r in observations)
                        or [r["input"] for r in observations] != list(range(14))):
                    raise ValueError(f"{name}: incomplete original JVM control")
                measured[control["revision"]] = [r["result"] for r in observations]
            if set(measured) != set(receipt["claim"]["target"]["revisions"]):
                raise ValueError(f"{name}: the independent JVM did not run every declared revision")
            tasks[task] = {"status": decision["status"], "expectation": decision["expectation"],
                           "vacuous": decision["vacuous"], "claimKey": claim["key"], "firstStop": raw.get("problem"),
                           "replay": receipt["evidence"].get("replay"), "jvmValues": measured,
                           "jdkRelease": checker["jdkRelease"],
                           "entryClasses": {rev: binding["classSha256"] for rev, binding in checker["entryBindings"].items()},
                           "classpath": {rev: [a["sha256"] for a in jars] for rev, jars in checker["classpath"].items()}}
            if raw.get("counterexample"):
                candidate = raw["counterexample"]
                tasks[task]["witness"] = {"inputs": candidate["inputs"], "outcome": candidate["outcome"]}
            if claim.get("expectedRefusal") and decision["expectation"] == "yes" and raw.get("problem") != claim["expectedRefusal"]:
                raise ValueError(f"{name}: matched a different refusal")
        rows.append({"job": job["id"], "source": job["sourceCommit"], "status": job["status"], "tasks": tasks,
                     "steps": [{"name": s["name"], "status": s["status"], "exit": s["exitCode"],
                                "seconds": s["wallSeconds"]} for s in job["steps"]],
                     "peakBytes": job["usage"]["peakMemoryBytes"]})
    if "audit" in index:
        audit, files = verified_collection(index["audit"])
        report = read(files[(HERE / "round-2/qualified.json").relative_to(ROOT).as_posix()])
        fresh = report["freshWitness"]
        path = files[fresh["path"]]
        packet = read(path)
        mutant = rows[-1]["tasks"]["wrong-array"]
        if (audit["status"] != "passed" or report["measurements"] != rows or fresh["sha256"] != digest(path)
                or packet["reproduced"] is not True or packet["inputs"] != mutant["witness"]["inputs"]
                or packet["jdkRelease"] != mutant["jdkRelease"] or packet["claimKey"] != mutant["claimKey"]
                or packet["sides"]["redirected"]["entryClassSha256"] != mutant["entryClasses"]["redirected"]
                or packet["sides"]["redirected"]["classpath"] != mutant["classpath"]["redirected"]
                or packet["sides"]["redirected"]["values"] != fresh["values"] or fresh["values"] != [12, None]):
            raise ValueError("the fresh JVM witness or audited measurements differ from the sealed originals")
    return rows


def replay_atomics():
    """Requalify the sealed outputs and replay the solver's typed wrong-array input in a fresh JVM."""
    opening, measured = read_atomics()
    before = opening["tasks"]["cells"]
    tasks = measured["tasks"]
    expected = {"cells": "established", "wrong-array": "refuted", "weak": "unresolved"}
    if (before["status"] != "unresolved" or "MethodHandles.arrayElementVarHandle" not in before["firstStop"]
            or {name: row["status"] for name, row in tasks.items()} != expected
            or any(row["expectation"] != "yes" or row["vacuous"] for row in tasks.values())
            or before["claimKey"] != tasks["cells"]["claimKey"] or before["claimKey"] != tasks["wrong-array"]["claimKey"]):
        raise ValueError("the sealed opening or one of the registered native outcomes differs")
    original = before["jvmValues"]["original"]
    changed = tasks["wrong-array"]["jvmValues"]["redirected"]
    differences = [(i, a, b) for i, (a, b) in enumerate(zip(original, changed, strict=True)) if a != b]
    candidate = tasks["wrong-array"]["witness"]
    if (any(before[key] != tasks["cells"][key] for key in ("entryClasses", "classpath", "jdkRelease"))
            or tasks["cells"]["jvmValues"]["original"] != original or differences != [(4, 201, 12)]
            or candidate != {"inputs": [{"name": "code", "type": "int", "value": 4}], "outcome": "12"}
            or tasks["wrong-array"]["replay"] != {"by": "jvm", "reproduced": True}):
        raise ValueError("the original JVM observation or typed native witness differs")
    with tempfile.TemporaryDirectory() as work:
        inputs = Path(work) / "inputs.json"
        inputs.write_text(json.dumps({"inputs": candidate["inputs"]}))
        replay = subprocess.run([sys.executable, str(BUILD), "650", "--task", "wrong-array",
                                 "--replay-witness", str(inputs)], cwd=ROOT, capture_output=True, text=True, check=True)
        review = json.loads(replay.stdout)
    folder = ROOT / "examples/650-reference-array-atomics"
    path = folder / review["path"]
    packet = read(path)
    side = packet["sides"]["redirected"]
    if (review["status"] != "witness-reproduced" or packet["reproduced"] is not True
            or packet["claimKey"] != tasks["wrong-array"]["claimKey"] or packet["inputs"] != candidate["inputs"]
            or packet["observations"] != ["result", "exception"] or side["values"] != [12, None]
            or packet["jdkRelease"] != tasks["wrong-array"]["jdkRelease"]
            or side["entryClassSha256"] != tasks["wrong-array"]["entryClasses"]["redirected"]
            or side["classpath"] != tasks["wrong-array"]["classpath"]["redirected"]
            or side["admitted"] is not True or side["satisfies"] is not False):
        raise ValueError("fresh original JVM did not reproduce the typed wrong-array witness")
    return {"measurements": [opening, measured], "differentSelectors": differences,
            "freshWitness": {"path": path.relative_to(ROOT).as_posix(), "sha256": digest(path), "values": side["values"],
                             "inputs": packet["inputs"], "entryClassSha256": side["entryClassSha256"]}}


def main():
    if sys.argv[1:] == ["--read-permission"]:
        print(json.dumps(read_permission(), indent=2))
        return
    if sys.argv[1:] == ["--check-transfer-setup"]:
        print(json.dumps(reactor_setup(), indent=2))
        return
    if sys.argv[1:] == ["--read-round-2"]:
        print(json.dumps(read_round_two(), indent=2))
        return
    if sys.argv[1:] == ["--read-results"]:
        print(json.dumps(read_results(), indent=2))
        return
    if sys.argv[1:] == ["--read-atomics"]:
        print(json.dumps(read_atomics(), indent=2))
        return
    if sys.argv[1:] == ["--replay-atomics"]:
        print(json.dumps(replay_atomics(), indent=2))
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", choices=("baseline", "baseline-repeat", "qualified", "qualified-repeat"))
    parser.add_argument("number", choices=("342", "343", "344"))
    args = parser.parse_args()
    folder, = (ROOT / "examples").glob(args.number + "-*")
    prior = next(x for x in read(CAMPAIGN)["examples"] if str(x["example"]) == args.number)
    baseline = read(HERE / "first-read.json")
    implementation = {name: digest(ROOT / name) for name in baseline["methods"]}
    if args.trial.startswith("baseline") and implementation != baseline["methods"]:
        raise ValueError("the baseline job requires the original proof and publication methods")
    if args.trial.startswith("qualified"):
        for name in ("lib/python/proof_coverage.py", "examples/tools/targets/monitor_cover.py"):
            implementation[name] = digest(ROOT / name)
    out = HERE / "runs" / args.trial / args.number
    out.mkdir(parents=True, exist_ok=True)
    decisions, numbered = rerun(args.number, folder, read(folder / "target.json"), prior, out, args.trial)
    summary = {"schema": "concurrency-commissioning/v1", "example": args.number, "trial": args.trial,
               "targetSha256": digest(folder / "target.json"), "methods": implementation,
               "claims": decisions, "receipts": {p.relative_to(out).as_posix(): digest(p) for p in sorted(out.rglob("*"))
                                                  if p.is_file() and p.name != "summary.json"},
               "numberedReceipts": {p.relative_to(ROOT).as_posix(): digest(p) for p in numbered}}
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"{args.number}: {len(decisions)} registered verdicts reproduced")


if __name__ == "__main__":
    main()
