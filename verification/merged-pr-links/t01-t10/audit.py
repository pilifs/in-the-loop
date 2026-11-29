"""Collect the T-series observations from immutable job receipts and independently rescore each history."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
from tempfile import NamedTemporaryFile

from assess import assess
from replay import HERE, ROOT, read, registration_sha


def git(repo, *args):
    return subprocess.check_output(["git", "-C", repo, *args])


def digest(data):
    return hashlib.sha256(data).hexdigest()


def projection_digest(spec, raw):
    projection = {}
    for q in spec["claims"]:
        selection = q.get("expected", q.get("supporting"))
        projection[q["id"]] = {
            s: {k: raw["sides"][s]["trials"][q["id"]]["fields"][k] for k in fields}
            for s, fields in selection.items()
        }
    return digest(json.dumps(projection, sort_keys=True, separators=(",", ":")).encode())


def replace(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file() and path.read_bytes() == data:
        return
    with NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
        temporary.write(data)
    Path(temporary.name).replace(path)


def collect(repo, ids):
    tip = subprocess.check_output(["jj", "--ignore-working-copy", "log", "--no-graph", "-r", "@-", "-T", "commit_id"],
                                  cwd=repo, text=True).strip()
    ledger = HERE / "jobs.json"
    entries = {r["job"]: r for r in read(ledger)} if ledger.exists() else {}
    current = read(ROOT / "verification/batches/boot-t-public.json")["rows"]
    measurements = {}
    for job in ids:
        day = "/".join((job[:4], job[4:6], job[6:8]))
        result_path = f"verification/results/{day}/{job}/result.json"
        revision = git(repo, "log", "-1", "--format=%H", tip, "--", result_path).decode().strip()
        if not revision:
            raise ValueError("Missing committed collector result for " + job)
        receipt = git(repo, "show", revision + ":" + result_path)
        result = json.loads(receipt)
        spec = read(ROOT / result["job"]["path"])
        source = result["sourceCommit"]
        original_spec = json.loads(git(repo, "show", source + ":" + result["job"]["path"]))
        if (result["id"] != job or spec != original_spec or spec != result["job"]["spec"]
                or digest(json.dumps(spec, sort_keys=True).encode()) != result["job"]["sha256"]):
            raise ValueError("Job definition does not match " + job)
        case = spec["case"]
        row = {"job": job, "case": case, "status": result["status"], "source": source, "collector": revision,
               "fulfillment": result["fulfillment"]["state"], "wallSeconds": result["wallSeconds"],
               "receipt": result_path, "receiptSha256": digest(receipt), "summary": result["summary"], "outputs": []}
        for output in result["outputs"]:
            path = output["path"]
            if path != f"verification/merged-pr-links/t01-t10/measurements/{case}.json":
                raise ValueError("Unexpected public measurement " + path)
            # Failed attempts retain their output alongside their receipt. A passed
            # measurement usually lands at the requested path on the collector.
            retained = str(Path(result_path).parent / "outputs" / path)
            if subprocess.run(["git", "-C", repo, "cat-file", "-e", revision + ":" + retained],
                              stderr=subprocess.DEVNULL).returncode != 0:
                retained = path
            data = git(repo, "show", revision + ":" + retained)
            if len(data) != output["bytes"] or digest(data) != output["sha256"]:
                raise ValueError("Original result bytes do not match " + job)
            raw = json.loads(data)
            original = json.loads(git(repo, "show", source + ":verification/merged-pr-links/t01-t10/claims.json"))
            if raw["registrationSha256"] != registration_sha(original[case]):
                raise ValueError("Measurement registration differs at the job source")
            row["outputs"].append({**{k: output[k] for k in ("path", "bytes", "sha256")}, "storedAt": retained})
            if result["status"] == "passed":
                row["registeredFieldsSha256"] = projection_digest(original[case], raw)
            if result["status"] == "passed" and job == current[case]["current"]:
                if result["fulfillment"]["state"] != "fulfilled" or raw["assessment"] != assess(case, raw):
                    raise ValueError("Unfulfilled job or unreproducible assessment for " + case)
                measurements[ROOT / path] = data
        entries[job] = row
    for dest, data in measurements.items():
        replace(dest, data)
    ledger_data = json.dumps(sorted(entries.values(), key=lambda r: (r["case"], r["job"])), indent=2) + "\n"
    replace(ledger, ledger_data.encode())


def check_buildpack_commands(raw):
    oracle = read(HERE / "buildpack-commands.json")
    if oracle["revision"] != raw["pins"]["fix"]:
        raise ValueError("Buildpack fixture revision changed")
    trials = raw["sides"]["fix"]["trials"]
    fields = trials["spring-projects/spring-boot#50899.4"]["fields"]
    equal, cache_mount = True, False
    for history in ("untrusted", "trusted"):
        for phase in fields[history].split(","):
            expected = [fields["image"] if arg == "my-cache-image" else arg for arg in oracle["phases"][phase]["arguments"]]
            equal &= json.loads(fields[f"{history}-{phase}-args"]) == expected
            for mount in json.loads(fields[f"{history}-{phase}-binds"]):
                parts = mount.split(":")
                cache_mount |= len(parts) >= 2 and (parts[0].endswith(".build") or parts[1] in ("/cache", "/build-cache"))
    if equal != (fields["fullArgumentsMatch"] == "true") or cache_mount != (fields["noBuildCacheMount"] == "false"):
        raise ValueError("Reported buildpack result differs from the original arrays or mounts")
    if trials["spring-projects/spring-boot#50899.6"]["fields"]["initialCachePresent"] != "true":
        raise ValueError("The named image was missing before the cleanup experiment")


def audit():
    registration = read(HERE / "claims.json")
    brief_file = ROOT / "llm-dlc/loops/spring-boot-merged-pr-links-t01-t10-brief.md"
    declared = re.findall(r"^\| (spring-projects/spring-boot#\d+\.\d+) · ([^|]+?) \|",
                          brief_file.read_text(), re.MULTILINE)
    if declared != [(q["id"], q["role"]) for r in registration.values() for q in r["claims"]]:
        raise ValueError("The registered questions or roles differ from the brief")
    ledger = read(HERE / "jobs.json")
    batch = read(ROOT / "verification/batches/boot-t-public.json")["rows"]
    results = {}
    for case in registration:
        path = HERE / "measurements" / (case + ".json")
        data = path.read_bytes()
        records = [r for r in ledger if r["job"] == batch[case]["current"] and r["status"] == "passed" and any(
            o["path"] == str(path.relative_to(ROOT)) and o["bytes"] == len(data) and o["sha256"] == digest(data)
            for o in r["outputs"])]
        if not records:
            raise ValueError("No fulfilled job accounts for the bytes of " + case)
        raw = json.loads(data)
        if records[-1]["registeredFieldsSha256"] != projection_digest(registration[case], raw):
            raise ValueError("Retained fields differ from the independently collected projection")
        expected_ids = {q["id"] for q in registration[case]["claims"]}
        if set(raw["sides"]) != {"parent", "fix"}:
            raise ValueError("Missing deployment for " + case)
        for side in raw["sides"].values():
            if (set(side["trials"]) != expected_ids or not side["callerClasses"] or not side["classpath"]
                    or any("fields" not in trial for trial in side["trials"].values())):
                raise ValueError("Incomplete public observations for " + case)
        if case == "T10":
            check_buildpack_commands(raw)
        rows = assess(case, raw)
        if raw["assessment"] != rows:
            raise ValueError("Recorded assessment differs for " + case)
        questions = []
        for row in rows:
            registered = {s: outcome["status"] for s, outcome in row["outcomes"].items()}
            brief = registered.copy()
            if row["id"] == "spring-projects/spring-boot#51505.4":
                # The dated preregistration additionally required help after the diagnostic.
                # The brief's parent criterion only requires the diagnostic and an absent file.
                fields = raw["sides"]["parent"]["trials"][row["id"]]["fields"]
                brief["parent"] = "matched" if (fields["unknown"], fields["fileExists"]) == ("true", "false") else "refuted"
            questions.append({"id": row["id"], "role": row["role"], "registered": registered, "brief": brief})
        results[case] = {"job": records[-1]["job"], "measurementSha256": digest(data), "questions": questions}
    counts = {}
    for scope in ("brief", "registered"):
        pairs = [q[scope] for case in results.values() for q in case["questions"]]
        counts[scope] = {s: dict(Counter(pair[s] for pair in pairs)) for s in ("parent", "fix")}
        counts[scope]["paired"] = dict(Counter(
            "open" if "open" in pair.values() else "refuted" if "refuted" in pair.values() else "matched"
            for pair in pairs))
    repeats = {}
    for case in registration:
        passed = [r for r in ledger if r["case"] == case and r["status"] == "passed"]
        if len(passed) > 1:
            repeats[case] = {"jobs": [r["job"] for r in passed],
                             "registeredFieldsAgree": len({r["registeredFieldsSha256"] for r in passed}) == 1}
    return {"counts": counts, "cases": results, "repeatComparisons": repeats, "qualification": {
        "spring-projects/spring-boot#51505.4": "The frozen harness expected help on the parent after an unknown-command diagnostic. The brief requires the diagnostic and no destination file. Both assessments are retained.",
        "spring-projects/spring-boot#51505.5": "Only the distinct-destination source-integrity control was executed.",
        "spring-projects/spring-boot#50957.6": "Context construction and duration representability were observed. The watchdog outcome for that duration remains open."}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collector", type=Path)
    parser.add_argument("--write-scorecard", action="store_true")
    parser.add_argument("jobs", nargs="*")
    args = parser.parse_args()
    if args.collector:
        batch = read(ROOT / "verification/batches/boot-t-public.json")["rows"]
        collect(args.collector, args.jobs or [entry["job"] for row in batch.values() for entry in row["history"]])
    else:
        scorecard = audit()
        dest = HERE / "scorecard.json"
        if args.write_scorecard:
            dest.write_text(json.dumps(scorecard, indent=2) + "\n")
        elif dest.is_file() and read(dest) != scorecard:
            raise SystemExit("The retained scorecard differs from the independently assessed observations")
        print(json.dumps(scorecard["counts"], indent=2))
