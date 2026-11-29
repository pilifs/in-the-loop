"""Collect the T-series observations from immutable job receipts and independently rescore each history."""
import argparse
import base64
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
from tempfile import NamedTemporaryFile
from typing import NamedTuple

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
    cleanup = trials["spring-projects/spring-boot#50899.6"]["fields"]
    if cleanup["initialCachePresent"] != "true":
        raise ValueError("The named image was missing before the cleanup experiment")
    args = json.loads(cleanup["untrusted-analyzer-args"])
    pair = ("-cache-image", cleanup["image"]) in zip(args, args[1:])
    if not args or Path(args[0]).name != cleanup["firstPhase"] or str(pair).lower() != cleanup["pair"]:
        raise ValueError("The clean-cache observation disagrees with the command at analyzer creation")


def check_sbom_output(raw, fixtures):
    diagnostic = b'Error: Unknown command "sbom"\n\n'
    invocation = b"  java -Djarmode=tools -jar fixture.jar\n"
    for side, deployment in raw["sides"].items():
        trials = deployment["trials"]
        fields = {n: trials[f"spring-projects/spring-boot#51505.{n}"]["fields"] for n in range(1, 6)}
        stdout = {n: base64.b64decode(f["stdoutBytes"], validate=True) for n, f in fields.items()}
        help_bytes = stdout[3]
        fixture = fixtures[side]
        # Upstream named its disposable archive test.jar. Only that argument may differ.
        normalized = help_bytes.replace(invocation, invocation.replace(b"fixture.jar", b"test.jar"), 1)
        if (fixture["revision"] != raw["pins"][side] or help_bytes.count(invocation) != 1
                or digest(normalized) != fixture["sha256"]):
            raise ValueError(f"{side} help differs from the pinned tools-help-output.txt")
        command_lines = help_bytes.split(b"Available commands:\n", 1)[1].splitlines()
        if fields[3]["commands"] != ",".join(line.split()[0].decode() for line in command_lines):
            raise ValueError(f"{side} command order differs from the captured help")
        for n, output in stdout.items():
            f = fields[n]
            if (f["unknown"] != str(output.startswith(diagnostic)).lower()
                    or f["help"] != str(help_bytes in output).lower()):
                raise ValueError(f"{side} T05.{n} diagnostic or help disagrees with the captured bytes")
        if side == "parent":
            for n in (1, 2):
                if stdout[n] != diagnostic + help_bytes or fields[n]["exit"] != "returned":
                    raise ValueError(f"Parent T05.{n} differs from the diagnostic and complete help")
            for n in (4, 5):
                f = fields[n]
                if (stdout[n] != diagnostic or f["fileExists"] != "false" or "fileBytes" in f
                        or f["exit"] != "java.lang.IllegalStateException"
                        or f["rootCause"] != "org.springframework.boot.jarmode.tools.UnknownOptionException"):
                    raise ValueError(f"Parent T05.{n} differs from the captured option rejection")
        else:
            for n in (4, 5):
                f = fields[n]
                if (stdout[n] or f["exit"] != "returned" or f["fileExists"] != "true"
                        or base64.b64decode(f["fileBytes"], validate=True) != stdout[1]):
                    raise ValueError(f"Merged T05.{n} file differs from the independent stdout trial")


def check_upstream_sources(mirror, reviews):
    def blob(ref, pin):
        if ref["revision"] != pin:
            raise ValueError("Source belongs to a different Spring Boot pin: " + ref["path"])
        at = pin + ":" + ref["path"]
        data = git(mirror, "--no-lazy-fetch", "cat-file", "blob", at)
        blob_id = git(mirror, "--no-lazy-fetch", "rev-parse", at).decode().strip()
        if digest(data) != ref["sha256"] or blob_id != ref["gitBlob"]:
            raise ValueError("Pinned source differs: " + at)

    for case, review in reviews.items():
        pins = read(HERE / "measurements" / (case + ".json"))["pins"]
        for side, pin in pins.items():
            blob(review["sources"][side], pin)
            if case == "T05":
                blob(review["helpFixtures"][side], pin)
        for source in review["parentSources"]:
            blob(source, pins["parent"])

    oracle = read(HERE / "buildpack-commands.json")
    for phase, entry in oracle["phases"].items():
        data = git(mirror, "--no-lazy-fetch", "cat-file", "blob", oracle["revision"] + ":" + entry["path"])
        if digest(data) != entry["sha256"] or json.loads(data)["Cmd"] != entry["arguments"]:
            raise ValueError("Buildpack command fixture differs for " + phase)


class TimedEvent(NamedTuple):
    name: str
    ns: int
    thread: str


def jms_timings(raw):
    """Reconstruct the callback and watchdog times before interpreting public health."""
    timing = {}
    watchdog = "jms-health-indicator"
    for side, deployment in raw["sides"].items():
        timing[side] = {}
        for number in (1, 2, 3, 5):
            claim = f"spring-projects/spring-boot#50957.{number}"
            fields = deployment["trials"][claim]["fields"]
            count = sum(k.startswith("event.") for k in fields)
            if count != int(fields["eventCount"]) or not count:
                raise ValueError(f"{side} T09.{number} event count differs from the timeline")
            events = []
            for i in range(count):
                name, elapsed, thread = fields[f"event.{i}"].split("\t", 2)
                events.append(TimedEvent(name, int(elapsed), thread))
            names = [e.name for e in events]
            times = [e.ns for e in events]
            if (names[0] != "start" or times[0] != 0 or times != sorted(times)
                    or names.count("start") != 1 or names.count("health-returned") != 1):
                raise ValueError(f"{side} T09.{number} has an invalid start, return or clock")
            caller = events[0].thread
            returned = events[names.index("health-returned")]
            warnings = [e for e in events if e.name == "timeout-warning"]
            closes = [e for e in events if e.name == "close"]
            allowed = {"start", "start-threw", "ready", "close", "metadata", "timeout-warning", "health-returned"}
            if (set(names) - allowed or caller == watchdog or returned.thread != caller
                    or any(e.thread != caller for e in events if e.name not in ("timeout-warning", "close"))
                    or any(e.thread != watchdog for e in warnings) or any(e.thread not in (caller, watchdog) for e in closes)):
                raise ValueError(f"{side} T09.{number} has an unexpected event or thread")
            callbacks = [e.name for e in events if e.name not in ("timeout-warning", "health-returned")]
            if ",".join(callbacks) != fields["order"]:
                raise ValueError(f"{side} T09.{number} callback order disagrees with the timeline")
            if number == 5:
                initial = names[:names.index("health-returned")].count("close")
                late_worker = len(closes) > 1 and closes[1].thread == watchdog
                if ((int(fields["initialClose"]), int(fields["totalClose"]), int(fields["timeoutWarnings"]))
                        != (initial, len(closes), len(warnings)) or fields["laterCloseOnWatchdog"] != str(late_worker).lower()):
                    raise ValueError(f"{side} T09.5 cleanup summary disagrees with the timeline")
            else:
                resolved, = [e for e in events if e.name in ("ready", "start-threw")]
                if resolved.ns // 1_000_000 != int(fields["startElapsedMs"]):
                    raise ValueError(f"{side} T09.{number} start duration disagrees with the timeline")
            timing[side][claim] = {
                "healthReturned": returned.ns, "callerCloses": [e.ns for e in closes if e.thread == caller],
                "watchdogWarnings": [e.ns for e in warnings], "watchdogCloses": [e.ns for e in closes if e.thread == watchdog]}
    return timing


def delayed_cleanup(side, times):
    warnings = times["watchdogWarnings"]
    closes = times["watchdogCloses"]
    if len(warnings) != 1 or len(closes) != 1 or len(times["callerCloses"]) != 1:
        return "refuted"
    # Broad timing margins for reading this follow-up. A late return or a scheduling
    # overrun does not establish the early-return history described in the brief.
    lower_ms, upper_ms = (4000, 6500) if side == "parent" else (25, 750)
    if (times["healthReturned"] >= lower_ms * 1_000_000 or warnings[0] < lower_ms * 1_000_000
            or closes[0] > upper_ms * 1_000_000):
        return "open"
    in_order = times["callerCloses"][0] <= times["healthReturned"] < warnings[0] <= closes[0]
    return "matched" if in_order else "refuted"


def audit(source_mirror=None):
    registration = read(HERE / "claims.json")
    brief_file = ROOT / "llm-dlc/loops/spring-boot-merged-pr-links-t01-t10-brief.md"
    declared = re.findall(r"^\| (spring-projects/spring-boot#\d+\.\d+) · ([^|]+?) \|",
                          brief_file.read_text(), re.MULTILINE)
    if declared != [(q["id"], q["role"]) for r in registration.values() for q in r["claims"]]:
        raise ValueError("The registered questions or roles differ from the brief")
    ledger = read(HERE / "jobs.json")
    batch = read(ROOT / "verification/batches/boot-t-public.json")["rows"]
    source_review = {row["question"]: row for row in read(HERE / "source-review.json")}
    reviews = {"T05": source_review["spring-projects/spring-boot#51505.5"],
               "T09": source_review["spring-projects/spring-boot#50957.6"]}
    if source_mirror is not None:
        check_upstream_sources(source_mirror, reviews)
    results = {}
    attempts = {(case, e["job"]) for case, b in batch.items() for e in b["history"]}
    if len(ledger) != len(attempts) or {(r["case"], r["job"]) for r in ledger} != attempts:
        raise ValueError("The ledger must account for every batch attempt exactly once")
    for case in registration:
        path = HERE / "measurements" / (case + ".json")
        data = path.read_bytes()
        records = [r for r in ledger if r["job"] == batch[case]["current"] and r["case"] == case
                   and r["status"] == "passed" and r["fulfillment"] == "fulfilled" and any(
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
        if case == "T05":
            check_sbom_output(raw, reviews[case]["helpFixtures"])
        if case == "T10":
            check_buildpack_commands(raw)
        timings = jms_timings(raw) if case == "T09" else None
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
            if row["id"] == "spring-projects/spring-boot#50957.5":
                for side in brief:
                    if brief[side] == "matched":
                        brief[side] = delayed_cleanup(side, timings[side][row["id"]])
            questions.append({"id": row["id"], "role": row["role"], "registered": registered, "brief": brief})
        results[case] = {"job": records[-1]["job"], "measurementSha256": digest(data), "questions": questions}
        if timings is not None:
            results[case]["nanosecondsFromStart"] = timings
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
        "spring-projects/spring-boot#51505.5": "The distinct-destination source-integrity control ran on both sides. The parent parser rejects the option before interpreting its value. The coincident-destination archive state was not measured.",
        "spring-projects/spring-boot#50957.6": "Both contexts were constructed. The parent contributor receives only the connection factory. The exact health result and worker exit at the configured duration remain unmeasured."}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--collector", type=Path)
    mode.add_argument("--source-mirror", type=Path, help="also verify Boot source and fixture bytes in a local Git mirror")
    parser.add_argument("--write-scorecard", action="store_true")
    parser.add_argument("jobs", nargs="*")
    args = parser.parse_args()
    if args.collector:
        batch = read(ROOT / "verification/batches/boot-t-public.json")["rows"]
        collect(args.collector, args.jobs or [entry["job"] for row in batch.values() for entry in row["history"]])
    else:
        scorecard = audit(args.source_mirror)
        dest = HERE / "scorecard.json"
        if args.write_scorecard:
            dest.write_text(json.dumps(scorecard, indent=2) + "\n")
        elif not dest.is_file() or read(dest) != scorecard:
            raise SystemExit("The retained scorecard is missing or differs from the independently assessed observations")
        print(json.dumps(scorecard["counts"], indent=2))
