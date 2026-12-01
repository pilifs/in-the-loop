"""Recover the intake's original test summaries and publish the evidence boundary for each open question."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
from project_evidence import JobOutput, digest, job_setup, load, registered_plan
import project_pr

CAMPAIGN = "java-pr-intake-2026-11-30"
SETUP = ROOT / "verification/setups" / CAMPAIGN
BRIEF = ROOT / "llm-dlc/loops" / (CAMPAIGN + "-brief.md")
RECORD = Path(__file__).with_name("recovery.json")

# One uncovered part of each original general obligation. The plan still supplies its full domain and falsifier.
OUTSIDE = {
    "kafka-24444": "Bind an actual controller leader transition to the affected partition. The recording Admin supplies completed command responses.",
    "lucene-16982": "Bind the continuation and delivered documents to arbitrary legal advancing windows and acceptance masks. The four histories use one all-matching four-document iterator.",
    "guava-8922": "Identify the selected word reader and qualify other valid slice lengths and alignments on each supported backend.",
    "kafka-24425": "Associate the notification, ownership generation and partition accounting in a single observation. The serial cache recorder supplies completed departures.",
    "guava-8882": "Establish duplicate selection and retained-map ordering across other collision layouts, table sizes and builder histories.",
    "guava-8921": "Bind initialization and the observable stack-trace behavior for the remaining supported loader states and operation histories.",
    "guava-8919": "Qualify the generator’s declared order and the selected leaves for other map features, generators and sample orders.",
    "guava-8920": "Establish the ordering and immutability relation through arbitrary supported growth, count hints and builder reuse.",
    "kafka-24438": "Bind the artifact identity and download outcome to an actual hosted completion run. The recorded comparisons use symbolic matrix rows and synthetic pages.",
    "kafka-24440": "Bind other supported classic-group states and membership histories to the converted ownership and the records replayed by the coordinator.",
}
# These are published regression names. Only their original Gradle result lines are recovered.
CACHE_TESTS = {
    "testMemberLeaveNotificationDoesNotEvictSessionReplacedDuringNotification",
    "testRemoveIfConnectionMatches",
    "testShareGroupListenerSkipsReleaseWhenSessionAlreadyReplacedByReconnect",
    "testShareGroupListenerReleasesAcquiredRecordsOnGenuineMemberLeave",
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def link(directory, path, title):
    return f"[{title}]({os.path.relpath(path, directory)})"


def materialize(path, data, restore, immutable=False):
    if path.is_file() and path.read_bytes() == data:
        return
    if not restore or (immutable and path.exists()):
        raise ValueError("missing or different recovered evidence: " + str(path))
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name("." + path.name + ".recover")
    temporary.write_bytes(data)
    os.replace(temporary, path)


def upstream(directory, row, name, revisions, jobs, restore):
    if row is None:
        return None
    job = row["job"]["id"]
    source = JobOutput(ROOT, job, jobs[job]["result"])
    spec = source.receipt["job"]["spec"]
    readiness = load(ROOT / row["receipt"])
    require(row["level"] == "tests-run" and not job_setup.shows_ready(readiness, row["key"], row["level"]),
            "unqualified upstream readiness " + name)
    require(source.receipt["status"] == "passed" and spec["case"] == name and {"readiness": row["key"]} in spec["needs"]
            and readiness["operation"]["describes"]["revisions"] == revisions, "upstream task does not bind the pair")
    reports = []
    for step in source.receipt["steps"]:
        stage = step["name"]
        require(stage in ("parent", "fix", "transplant") and step["status"] == "passed", "unexpected upstream task step")
        filename = "tests-" + stage + ".json"
        collected = (SETUP / "out" / name / row["task"] / filename).relative_to(ROOT).as_posix()
        data = source.output(collected)
        path = directory / "upstream-tests" / filename
        facts = json.loads(data)
        revision = revisions["fix" if stage == "fix" else "parent"]
        require((facts["case"], facts["step"], facts["revision"]) == (name, stage, revision), "test report belongs to another pin")
        require(all(type(facts[k]) is int and facts[k] >= 0 for k in ("tests", "skipped", "failures", "errors"))
                and facts["skipped"] <= facts["tests"], "invalid upstream test counts")
        materialize(path, data, restore, immutable=True)
        report = {"stage": stage, "revision": revision, "file": path.relative_to(ROOT).as_posix(),
                  "collectorOutput": collected, "sha256": digest(data),
                  "executed": facts["tests"] - facts["skipped"], "failures": facts["failures"], "errors": facts["errors"],
                  "skipped": facts["skipped"], "buildExit": facts["buildExit"]}
        if stage == "transplant":
            report.update(testSource=revisions["fix"], verdict=facts["verdict"])
        if name == "kafka-24425" and stage in ("parent", "fix"):
            log = step["log"]
            raw = source.read(source.directory / log["path"])
            require(raw is not None and not log["truncated"] and len(raw) == log["bytes"] and digest(raw) == log["sha256"],
                    "upstream result log is incomplete or changed")
            results = []
            for n, line in enumerate(raw.decode().splitlines(), 1):
                match = re.search(r" > (ShareSessionCacheTest|SharePartitionManagerTest) > (\w+)\(\) (PASSED|FAILED|SKIPPED)$", line)
                if match and match[2] in CACHE_TESTS:
                    results.append({"test": match[1] + "." + match[2], "line": n, "outcome": match[3]})
            report["log"] = {"path": str(source.directory / log["path"]), "sha256": log["sha256"], "namedResults": results}
        reports.append(report)
    require(set(x["stage"] for x in reports) >= {"parent", "fix"}, "upstream pair is incomplete")
    return {"job": job, "jobReceiptSha256": digest(source.raw), "readiness": row["key"], "reports": reports}


def first_native(directory, claim, side, attempts):
    for a in attempts:
        artifact = directory / "runs" / a["job"] / ("native-" + side + ".json")
        if not artifact.is_file():
            continue
        execution = load(artifact.parent / "execution.json")
        candidate = next((r for r in execution["rows"] if r.get("claim") == claim["id"] and r.get("side") == side
                          and r.get("receipt") == artifact.relative_to(directory).as_posix()), None)
        if candidate:
            proof = load(artifact)
            verdict, = proof["verdicts"]
            argv = proof["argv"]
            return {"receipt": str(artifact.relative_to(directory)), "sha256": digest(artifact.read_bytes()),
                    "job": a["job"], "operation": candidate["blocker"], "candidate": verdict["verdict"],
                    "options": {k: argv[argv.index(k) + 1] for k in ("--engine", "--gaps", "--assume", "--assert",
                                                                       "--unwind", "--max-array-length", "--timeout")}}
    raise ValueError("first native result is missing for " + side)


def worker_stops(directory, attempts, jobs, restore):
    """Retain a pre-execution failure only when the original job log authenticates its operation."""
    stops = []
    for attempt in attempts:
        if attempt.get("status") != "failed":
            continue
        if attempt.get("evidence"):
            raw = load(directory / attempt["evidence"])
            if not raw.get("qualificationSha256"):
                continue
            for journal in sorted((directory / attempt["evidence"]).parent.glob("receipts/*/executions/*/attempt.json")):
                event = load(journal)
                refusal = event.get("refusal", {})
                if refusal.get("stage") == "build" and "error: release version 21 not supported" in refusal.get("diagnostic", ""):
                    stops.append({"job": attempt["job"], "receiptSha256": attempt["receiptSha256"],
                                  "stage": "build", "operation": "Compile the JVM control on JDK 17 with --release 21",
                                  "diagnostic": "error: release version 21 not supported",
                                  "journal": journal.relative_to(directory).as_posix(), "sha256": digest(journal.read_bytes())})
                elif refusal.get("stage") == "classpath":
                    stops.append({"job": attempt["job"], "receiptSha256": attempt["receiptSha256"],
                                  "stage": "classpath", "operation": "Resolve the declared dependency class providers",
                                  "diagnostic": refusal["diagnostic"], "journal": journal.relative_to(directory).as_posix(),
                                  "sha256": digest(journal.read_bytes())})
                elif refusal.get("interface") == "ingest" and "does not match" in refusal.get("reason", ""):
                    stops.append({"job": attempt["job"], "receiptSha256": attempt["receiptSha256"],
                                  "stage": "receipt validation", "operation": f"Publish {event['task']} under its project comparison ID",
                                  "diagnostic": refusal["reason"].rsplit("/result.json: ", 1)[-1],
                                  "journal": journal.relative_to(directory).as_posix(), "sha256": digest(journal.read_bytes())})
            continue
        job = attempt["job"]
        source = JobOutput(ROOT, job, jobs[job]["result"])
        require(digest(source.raw) == attempt["receiptSha256"] and not source.outputs,
                "a missing execution must be accounted for against the original collector receipt")
        step = next(s for s in source.receipt["steps"] if s["status"] == "failed")
        log = step["log"]
        data = source.read(source.directory / log["path"])
        require(data is not None and not log["truncated"] and digest(data) == log["sha256"]
                and len(data) == log["bytes"], "the worker failure log is missing or changed")
        # Publish the import diagnostic. Paths in the surrounding traceback identify a runner worktree.
        lines = data.decode().splitlines()
        message = re.fullmatch(r"(ImportError: cannot import name '[\w.]+' from '[\w.]+') \(.+\)", lines[-1])
        require(message and job_setup.shown(attempt["sourceCommit"],
                (directory.relative_to(ROOT) / "caller-target.json").as_posix()), "unrecognized pre-execution failure")
        retained = directory / "worker-stops" / job
        materialize(retained / "receipt.json", source.raw, restore, immutable=True)
        materialize(retained / "step.txt", data, restore, immutable=True)
        stops.append({"job": job, "sourceCommit": attempt["sourceCommit"], "receiptSha256": digest(source.raw),
                      "receiptPath": str(source.directory / "result.json"), "operation": message[1],
                      "step": step["name"], "log": str(source.directory / log["path"]),
                      "localReceipt": (retained / "receipt.json").relative_to(directory).as_posix(),
                      "localLog": (retained / "step.txt").relative_to(directory).as_posix(),
                      "logSha256": log["sha256"], "logLine": len(lines), "jobOutputs": 0})
    return stops


def barriers(directory, plan, review, brief_lines):
    registered = {r["id"]: r for r in plan["claims"]}
    observations = {r["id"]: r for r in review["claims"]}
    rows = []
    for ident, claim in registered.items():
        current = observations[ident]
        if current.get("paired", {}).get("status") in ("established", "refuted"):
            continue
        control = observations[claim["control"]]
        require(control["role"] == "Control" and control.get("paired", {}).get("status") == "established",
                "open obligation lacks its registered, independently qualified control")
        row = {k: claim[k] for k in ("id", "role", "statement", "domain", "basis", "control", "falsifier")}
        if "briefId" in claim:
            q = claim["briefId"]
            hits = [(n,l) for n,l in enumerate(brief_lines, 1) if l.startswith("| " + q + " · ")]
            require(len(hits) == 1, "original obligation is missing or ambiguous: " + q)
            n, line = hits[0]
            row["originalRow"] = {"id": q, "line": n, "sha256": digest(line.encode())}
        row["controlEvidence"] = {"receipt": control["paired"]["receipt"], "job": control["paired"]["job"],
                                  "sha256": digest((directory / control["paired"]["receipt"]).read_bytes())}
        if "blocker" in claim:
            row["firstOperation"] = claim["blocker"]
        elif plan["route"].get("formalAttempt", {}).get("claim") == ident:
            row["firstBySide"] = {s: first_native(directory, claim, s, review["attempts"]) for s in ("parent", "fix")}
            require(row["firstBySide"]["parent"]["options"] == row["firstBySide"]["fix"]["options"], "different native bounds")
            row["latestTargets"] = {s: {**proof, "sha256": digest((directory / proof["receipt"]).read_bytes())}
                                    for s, side in current["sides"].items() if (proof := side.get("targetQualification"))}
        else:
            raise ValueError("missing first actionable operation for " + ident)
        rows.append(row)
    return rows


def note(directory, name, pair, facts, open_rows, stops):
    title = "Original evidence and open obligations"
    lines = ["# " + title, "", f"Parent `{pair['before']}` and landed revision `{pair['after']}`.",
             "", link(directory, directory / "plan.json", "Frozen statements, domains, independent controls and falsifiers")
             + " · " + link(directory, directory / "original-deployment.json", "Original ordered deployment"), ""]
    if facts:
        lines += ["## Recovered upstream tests", "", f"Collector job `{facts['job']}` supplies these original summaries. "
                  "The project caller’s verdict for each question is recorded separately in the review.", "",
                  "| Test source and runtime | Executed | Failures | Errors | Build exit | Receipt |",
                  "|---|---:|---:|---:|---:|---|"]
        for item in facts["reports"]:
            stage = {"parent":"Parent tests on parent", "fix":"Landed tests on landed",
                     "transplant":"Landed tests on parent"}[item["stage"]]
            outcome = item.get("verdict", "Original summary")
            lines.append(f"| {stage} | {item['executed']} | {item['failures']} | {item['errors']} | {item['buildExit']} | "
                         + link(directory, ROOT / item["file"], outcome) + " |")
        if name == "kafka-24425":
            landed = next(item for item in facts["reports"] if item["stage"] == "fix")
            require({r["test"].split(".")[-1] for r in landed["log"]["namedResults"] if r["outcome"] == "PASSED"}
                    == CACHE_TESTS, "the landed upstream guard observations are incomplete")
            lines += ["", "The landed log records passing ownership-guard and manager notification regressions. "
                      "The parent transplant stopped at compilation. The logs supply test outcomes. The original questions additionally require their registered event, ownership and accounting readbacks.",
                      "", link(directory, RECORD, "Named regression results, log line numbers and collector digests")]
    else:
        lines += ["The setup pins the two workflow files. The workflow-document receipt and its synthetic-input JVM comparisons are linked from the review."]
    if stops:
        lines += ["", "## Earlier target attempts", ""]
        for stop in stops:
            if "journal" in stop:
                lines += [f"Job `{stop['job']}` reached {stop['stage']}. {stop['operation']}. "
                          f"The target reported `{stop['diagnostic']}`. " +
                          link(directory, directory / stop["journal"], "First preparation diagnostic"), ""]
            else:
                lines += [f"Job `{stop['job']}` stopped before producing its execution record. "
                          f"The last line of the sealed step log reads `{stop['operation']}`. "
                          + link(directory, directory / stop["localReceipt"], "Original collector receipt") + " · "
                          + link(directory, directory / stop["localLog"], "Original step log"), ""]
    lines += ["", "## Outstanding scope"]
    for row in open_rows:
        lines += ["", "### " + row["id"] + " · " + row["role"], "", row["domain"], ""]
        if source := row.get("originalRow"):
            lines += [f"The original input, prediction, independent basis and falsifier are in "
                      f"[{source['id']}]({os.path.relpath(BRIEF, directory)}#L{source['line']}).", ""]
        if "firstOperation" in row:
            lines.append(row["firstOperation"])
            if row.get("nextObservation"):
                lines.append(row["nextObservation"])
        else:
            options = row["firstBySide"]["parent"]["options"]
            lines += [f"The registered precondition is `{options['--assume']}`, assertion `{options['--assert']}`, "
                      f"unwind {options['--unwind']}, maximum array length {options['--max-array-length']} "
                      f"and gap policy `{options['--gaps']}`.", ""]
            for side, first in row["firstBySide"].items():
                lines.append(f"- **{side}** · {first['operation']}. " + link(directory, directory / first["receipt"], "First native receipt"))
            if row["latestTargets"]:
                lines += [""]
                for side, proof in row["latestTargets"].items():
                    lines.append(f"- **{side}** · Latest strict target **{proof['status']}**. "
                                 + link(directory, directory / proof["receipt"], "Qualified target receipt"))
        lines += ["", "Registered control " + row["control"] + ". "
                  + link(directory, directory / row["controlEvidence"]["receipt"], "Independent control receipt")]
    return ("\n".join(lines) + "\n").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="restore missing collector outputs and render the evidence notes")
    args = parser.parse_args()
    view = job_setup.queue_view()
    jobs = {r["id"]:r for r in view["jobs"]}
    setup = load(SETUP / "setup-record.json")
    primary = {t["case"]: t for t in setup["ready"] if t["task"] == "landed-tests"}
    cases = {c["case"]: c for c in load(SETUP / "request.json")["cases"]}
    batch = load(ROOT / "verification/batches" / (CAMPAIGN + "-proofs.json"))["rows"]
    lock = load(SETUP / "input-lock.json")
    locked = {(c["case"], c["as"], e["commit"]) for e in lock["entries"] if e["kind"] == "revision" for c in e["cases"]}
    brief = BRIEF.read_bytes()
    output = {"schema": "java-pr-intake-recovery/v1", "briefSha256": digest(brief),
              "inputLockSha256": digest((SETUP / "input-lock.json").read_bytes()), "comparisons": []}
    totals = Counter()
    for name in OUTSIDE:
        case = cases[name]
        pair = project_pr.lookup(ROOT, case["pullRequest"], case["revisions"]["fix"])
        d = ROOT / project_pr.folder(pair)
        plan = registered_plan(d, pair)
        review = load(d / "review.json")
        require(pair["setup"]["case"] == name and review["revisions"] == plan["revisions"] == case["revisions"]
                and all((name,s,r) in locked for s,r in plan["revisions"].items()), "original comparison changed")
        # The brief reference is anchored to a real measured registration, including cases with later native-only work.
        first = next(a for a in review["attempts"] if a.get("status") == "passed" and a.get("changePlan"))
        pinned_brief = job_setup.shown(first["sourceCommit"], BRIEF.relative_to(ROOT).as_posix())
        require(pinned_brief == brief, "the working brief differs from the measured registration")
        proof_jobs = [r["job"] for r in batch[name]["history"]]
        require([a["job"] for a in review["attempts"]] == proof_jobs, name + ": reopen the current jobs before recovery")
        facts = upstream(d, primary.get(name), name, plan["revisions"], jobs, args.write)
        rows = barriers(d, plan, review, brief.decode().splitlines())
        next(r for r in rows if r["id"] == "general")["nextObservation"] = OUTSIDE[name]
        stops = worker_stops(d, review["attempts"], jobs, args.write)
        notes = note(d, name, pair, facts, rows, stops)
        materialize(d / "evidence-notes.md", notes, args.write)
        output["comparisons"].append({"url": pair["url"], "revisions": plan["revisions"],
              "planSha256": digest((d / "plan.json").read_bytes()), "originalBriefAt": first["sourceCommit"],
              "upstream": facts, "targetAttemptStops": stops, "openObligations": rows, "notesSha256": digest(notes)})
        totals["comparisons"] += 1
        totals["originalTestSummaries"] += len(facts["reports"]) if facts else 0
        if facts:
            for report in facts["reports"]:
                totals[report["stage"] + "TestExecutions"] += report["executed"]
                if report["stage"] == "transplant":
                    totals["transplants_" + report["verdict"]] += 1
        totals["openObligationsWithControl"] += len(rows)
    output["totals"] = dict(totals)
    encoded = (json.dumps(output, indent=2, ensure_ascii=False) + "\n").encode()
    materialize(RECORD, encoded, args.write)
    print(json.dumps(totals))


if __name__ == "__main__":
    main()
