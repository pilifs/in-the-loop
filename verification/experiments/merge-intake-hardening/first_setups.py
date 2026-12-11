"""Reopen the first three case plans, their setup owners and runner costs at the round seal."""
import argparse
import json
from pathlib import Path
import sys
from copy import deepcopy

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
import merge_wave_view as reader
from project_evidence import JobOutput
import project_reuse
from merge_wave_view import stamp as sha


def read(rev, path):
    return reader.blob(ROOT, rev, path)


def files_at(rev, paths):
    return {str(p): sha(read(rev, p)) for p in paths}


def dated(folder, job):
    return Path("verification") / folder / job[:4] / job[4:6] / job[6:8]


def caller_population(line, case, attempt):
    source = attempt["sourceCommit"]
    runs = case / "runs" / attempt["job"]
    execution = json.loads(read(line, runs / "execution.json"))
    plan_raw = read(source, case / "plan.json")
    if sha(plan_raw) != execution["planSha256"]:
        raise ValueError("the collector executed another plan")
    asset = Path(json.loads(plan_raw)["route"]["asset"])
    registered = json.loads(read(source, asset / "comparison.json"))
    observed = json.loads(read(line, runs / "observations.json"))
    runtime = read(line, runs / "runtime.json")
    normalized = (json.dumps(registered, indent=2, ensure_ascii=False) + "\n").encode()
    if sha(normalized) != observed["comparisonSha256"]:
        raise ValueError("the caller registration differs from the one measured")
    ids = [q["id"] for q in registered["questions"]]
    if not ids or len(set(ids)) != len(ids) or any(set(q["expected"]) != {"parent", "fix"} for q in registered["questions"]):
        raise ValueError("the first cohort needs distinct questions registered on both revisions")
    expected = {(q["deployment"], q["id"], side): outcome for q in registered["questions"]
                for side, outcome in q["expected"].items()}
    fields = project_reuse.derived(execution, observed, runtime)

    def check(record, keys):
        return project_reuse.borne_out(execution, json.dumps(record).encode(), runtime, fields, keys)

    keys = set(expected)
    measured = {(name, row["id"], row["side"]): row["outcome"] for name, data in observed["deployments"].items()
                for row in data["observations"]}
    if not keys or check(observed, keys) or measured != expected:
        raise ValueError(f"registered outcomes differ on {attempt['job']}")
    missing = deepcopy(observed)
    rows = next(iter(missing["deployments"].values()))["observations"]
    rows.pop()
    missing_reason = check(missing, keys)
    rows.append(rows[0])
    duplicate_reason = check(missing, keys)
    for data in missing["deployments"].values():
        data["observations"] = []
    empty_reason = check(missing, set())
    if not all((missing_reason, duplicate_reason, empty_reason)):
        raise ValueError("an incomplete or empty public caller population passed the reuse check")
    return {"comparisonSha256": sha(normalized), "registeredAndMatched": len(keys),
            "bySide": {side: sum(k[2] == side for k in keys) for side in ("parent", "fix")},
            "measuredBy": (execution["measurement"].get("reused") or {}).get("measuredBy", attempt["job"]),
            "controls": {"missing": missing_reason, "duplicate": duplicate_reason, "empty": empty_reason}}


def preparation(line, setup):
    jobs = {}
    operations = {}

    def cost(job):
        if job in jobs:
            return
        folder = dated("results", job) / job
        path = folder / "result.json"
        if not reader.git(ROOT, "ls-tree", line, "--", path):
            jobs[job] = {"result": None}
            return
        raw = read(line, path)
        result = json.loads(raw)
        if result["id"] != job:
            raise ValueError(f"wrong result for {job}")
        usage = result["usage"]
        jobs[job] = {"result": str(path), "sha256": sha(raw), "status": result["status"],
                     "runnerWallSeconds": result["wallSeconds"],
                     "stepWallSeconds": usage.get("wallSeconds"), "cpuSeconds": usage.get("cpuSeconds"),
                     "peakBytes": usage.get("peakMemoryBytes")}

    maps = {}
    for batch in (setup["batch"] + "-pin", setup["batch"]):
        path = Path("verification/batches") / (batch + ".json")
        raw = read(line, path)
        maps[str(path)] = sha(raw)
        for row in json.loads(raw)["rows"].values():
            for attempt in row["history"]:
                job = attempt["job"]
                cost(job)
                spec = json.loads(read(line, dated("jobs", job) / (job + ".json")))
                for need in spec.get("needs", []):
                    key = need.get("readiness") if isinstance(need, dict) else None
                    if not key or key in operations:
                        continue
                    receipt_path = Path("verification/readiness/receipts") / (key + ".json")
                    output_path = str(receipt_path)
                    if not reader.git(ROOT, "ls-tree", line, "--", receipt_path):
                        listing = reader.git(ROOT, "ls-tree", "-r", "--name-only", line, "--", dated("results", job)).decode().splitlines()
                        (retained,) = [p for p in listing if p.endswith("/outputs/" + output_path)]
                        receipt_path = Path(retained)
                    receipt_raw = read(line, receipt_path)
                    receipt = json.loads(receipt_raw)
                    if receipt["key"] != key:
                        raise ValueError(f"wrong readiness receipt for {job}")
                    resolver = receipt.get("resolvedBy", {}).get("job")
                    if resolver:
                        cost(resolver)
                        source = JobOutput(ROOT, resolver, {"where": "other-head", "commit": line})
                        if source.output(output_path) != receipt_raw:
                            raise ValueError(f"resolution output differs for {key}")
                    operations[key] = {"path": str(receipt_path), "sha256": sha(receipt_raw),
                                       "task": spec["title"], "taskJob": job, "resolver": resolver,
                                       "state": receipt["state"], "reason": receipt.get("why"),
                                       "bundle": (receipt.get("bundle") or {}).get("digest")}
    runtime = next(r for r in setup["ready"] if r["task"] == "caller-runtime")
    source = JobOutput(ROOT, runtime["job"]["id"], {"where": "other-head", "commit": line})
    sides = {}
    for name, output in source.outputs.items():
        if not name.endswith(("/artifacts-parent.json", "/artifacts-fix.json")):
            continue
        inventory = json.loads(source.output(name))
        side = Path(name).stem.removeprefix("artifacts-")
        sides[side] = {"revision": inventory["revision"], "inventory": name, "inventorySha256": output["sha256"],
                       "archives": [{k: jar[k] for k in ("name", "sha256", "entries") if k in jar}
                                    for jar in inventory["jars"]]}
        if not sides[side]["archives"]:
            raise ValueError(f"empty caller-runtime archive inventory on {side}")
    if set(sides) != {"parent", "fix"}:
        raise ValueError("caller-runtime needs both original inventories")
    return {"callerRuntime": {"job": source.receipt["id"], "key": runtime["key"], "sides": sides}, "batchMaps": maps, "operations": operations, "jobs": jobs}


def freeze(seal_path):
    seal = json.loads(seal_path.read_bytes())
    seal, _, line = reader.read_seal(ROOT, seal_path, seal["parent"])
    members = []
    for member in seal["members"]:
        case = Path(member["case"])
        pair_path = case / "comparison.json"
        pair = json.loads(read(line, pair_path))
        if (pair["mergeIntake"]["observation"] != member["mergeIntake"]["observation"]
                or pair["mergeIntake"]["comparison"] != member["mergeIntake"]["comparison"]):
            raise ValueError(f"wrong comparison for {member['slot']}")
        source = pair["setup"]
        owner = Path(source["record"]).parent
        paths = [owner / name for name in ("input-lock.json", "setup-record.json", "setup-record.md", "request.json")]
        setup = json.loads(read(line, source["record"]))
        artifacts = [pair_path, case / "routing.json", case / "plan.json"]
        earliest = case / "plan-revisions/frozen.json"
        if reader.git(ROOT, "ls-tree", line, "--", earliest):
            artifacts.append(earliest)
        item = {"slot": member["slot"], "identity": member["mergeIntake"]["merge"], "case": str(case),
                "revisions": {"parent": pair["before"], "fix": pair["after"]}, "outcome": member["outcome"]["state"],
                "ownerAtSeal": files_at(line, paths), "preparation": preparation(line, setup)}
        if {s: v["revision"] for s, v in item["preparation"]["callerRuntime"]["sides"].items()} != item["revisions"]:
            raise ValueError("prepared sides differ from the case")
        if evidence := member["outcome"].get("evidence"):
            review_raw = read(line, evidence["review"])
            if sha(review_raw) != evidence["reviewSha256"]:
                raise ValueError(f"invalid sealed review for {member['slot']}")
            review = json.loads(review_raw)
            attempts = review["attempts"]
            if not attempts:
                raise ValueError(f"expected a collected evidence job for {member['slot']}")
            artifacts.extend(case / f for f in ("handoff.json", "original-deployment.json", "review.json"))
            item["beforeFirstReview"] = {"sourceCommit": attempts[0]["sourceCommit"],
                                         "files": files_at(attempts[0]["sourceCommit"], paths)}
            item["collectors"] = {}
            for attempt in attempts:
                job = attempt["job"]
                folder = dated("results", job) / job
                raw = read(line, folder / "result.json")
                if sha(raw) != attempt["receiptSha256"]:
                    raise ValueError(f"wrong collector receipt for {job}")
                result = json.loads(raw)
                produced = {o["path"]: o["sha256"] for o in result["outputs"] if o["path"].startswith(str(case / "runs" / job) + "/")}
                if not produced or files_at(line, produced) != produced:
                    raise ValueError(f"collector outputs differ for {job}")
                item["collectors"][job] = {"receipt": str(folder / "result.json"), "sha256": sha(raw), "outputs": produced,
                                           "publicCaller": caller_population(line, case, attempt)}
        else:
            stop = case / "setup-stop.json"
            item["firstBlocker"] = member["outcome"]["why"]
            if json.loads(read(line, stop))["firstBlocker"] != item["firstBlocker"]:
                raise ValueError(f"setup and sealed disposition disagree for {member['slot']}")
            artifacts.append(stop)
        item["caseFiles"] = files_at(line, artifacts)
        members.append(item)
    trees = Path("verification/setups/merge-intake-hardening-trees")
    return {"schema": "merge-intake-setup-baseline/v1", "seal": seal["sealSha256"], "line": line,
            "sourceSetup": files_at(line, [trees / f for f in ("input-lock.json", "setup-record.json", "setup-record.md")]),
            "members": members}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seal", type=Path, help="repository-relative round results JSON")
    args = parser.parse_args()
    print(json.dumps(freeze(args.seal), indent=2))
