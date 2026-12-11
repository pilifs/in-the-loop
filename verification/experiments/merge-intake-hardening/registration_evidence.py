"""Reopen the three Round 4 publications and the target receipts that the packaged caller could not qualify."""
import json
from collections import Counter
from pathlib import Path

from focused_evidence import pe, replay_review
import build
import result_format


def stopped_targets(line, case, jobs):
    """Read the numbered results of the two failed jobs without promoting either into the sealed review."""
    rows = {}
    for job in jobs:
        if job["status"] != "failed":
            continue
        anchor = pe.document(job["source"], case / "caller-target.json")
        result_path, = [Path(name) for name in job["outputs"] if "/receipts/" in name and name.endswith("/result.json")]
        execution = result_path.parent
        receipt = pe.document(line, result_path)
        build.check_result(pe.ROOT / execution, result_format.view(receipt))
        evidence = pe.document(line, execution / "records/execution.json")["records"]
        verifier, = [r["identities"] for r in evidence if r["kind"] == "verifier" and r["status"] == "exited"]
        control, = [r for r in evidence if r["kind"] == "jvm-control" and r["exitCode"] == 0]
        trial, = control["observations"]
        side = control["revision"]
        cp = verifier["classpath"][side]
        earlier = anchor["previousReceipts"][side]
        native_raw = pe.read(line, case / earlier["path"])
        native = json.loads(native_raw)
        if not (pe.sha(native_raw) == earlier["sha256"] and earlier["callerClasses"] == native["callerClassSha256"]
                and execution.parent.name == anchor["tasks"][side]
                and receipt["conclusion"]["attempt"] == verifier["executionId"] == control["identities"]["executionId"]
                and [r["sha256"] for r in cp[1:]] == [r["sha256"] for r in native["classpath"]]
                and verifier["bounds"] == anchor["bounds"] and verifier["gaps"] == "strict"
                and verifier["engine"] == "native" and (trial["input"], trial["equalAscii"], trial["unequalAscii"]) == (0, 0, 1)
                and [r["value"] for r in native["jvmReadbacks"]] == [trial["predicate"]]):
            raise ValueError(f"{side}: the numbered result differs from its original registration or JVM control")
        rows[side] = {"job": job["job"], "publishedJobStop": job["blocker"], "receipt": str(result_path),
                      "receiptSha256": job["outputs"][str(result_path)], "localTargetStatus": receipt["conclusion"]["status"],
                      "vacuous": receipt["conclusion"]["vacuous"], "checkedEntry": verifier["checkedEntry"],
                      "assume": json.loads(pe.read(line, execution / "plan.json"))["inputs"]["claim"]["assume"],
                      "bounds": verifier["bounds"], "jdk": verifier["jdkRelease"]["JAVA_RUNTIME_VERSION"],
                      "callerArchiveSha256": cp[0]["sha256"], "originalDependencies": native["classpath"],
                      "readback": trial, "firstCallerClasses": native["callerClassSha256"]}
    if rows:
        actual = rows["fix"]["readback"]["callerClasses"]
        leaf = {Path(name).name: sha for name, sha in actual.items()}
        if not (len(actual) == len(leaf) == 3 and leaf != actual and rows["fix"]["firstCallerClasses"] == leaf
                and rows["parent"]["firstCallerClasses"] == leaf
                and rows["parent"]["callerArchiveSha256"] == rows["fix"]["callerArchiveSha256"]
                and (rows["parent"]["localTargetStatus"], rows["fix"]["localTargetStatus"]) == ("refuted", "established")
                and rows["fix"]["vacuous"] is False):
            raise ValueError("the two stopped targets do not reproduce the packaged-class key mismatch")
    return rows


def freeze():
    seal_path, = (pe.ROUNDS / "4/results").glob("*.json")
    seal, declared, line = pe.reader.read_seal(pe.ROOT, seal_path, pe.ROUNDS.name)
    prior_path, = (pe.ROUNDS / "3/results").glob("*.json")
    prior, _, _ = pe.reader.read_seal(pe.ROOT, prior_path, pe.ROUNDS.name)
    focused = pe.document(line, pe.EXPERIMENT / "focused-evidence.json")
    pairs = pe.document(line, pe.EXPERIMENT / "pair-evidence.json")
    if prior["sealSha256"] != focused["seal"] or pairs["seals"] != focused["previousSeals"]:
        raise ValueError("prior readbacks belong to other rounds")
    previous = {m["slot"]: m for m in prior["members"]}
    old_files = dict(focused["priorCaseFiles"])
    owners = focused["originalSetupFiles"]
    latest = dict(pairs["latestAssessmentGrades"])
    proven = set(focused["qualifiedFixPRs"])
    for row in focused["members"]:
        old_files[str(Path(row["case"]) / "plan.json")] = row["planSha256"]
        if pub := row.get("publication"):
            old_files[pub["review"]] = pub["reviewSha256"]
            latest[row["identity"]] = row["grades"]
    if pe.files_at(line, old_files) != old_files or pe.files_at(line, owners) != owners:
        raise ValueError("an earlier assessment, publication or setup owner changed")

    members, current, measurements = [], {}, {}
    for reg, member in zip(declared, seal["members"], strict=True):
        old = previous[reg["of"]["slot"]]
        case = Path(member["case"])
        original = case.parents[1]
        pair = pe.document(line, case / "comparison.json")
        owner = pe.document(line, original / "comparison.json")
        identity = member["mergeIntake"]["merge"]
        if not (reg["of"]["round"] == "3" and old["outcome"]["state"] == "blocked"
                and old["mergeIntake"]["observation"] == member["mergeIntake"]["observation"] == pair["mergeIntake"]["observation"]
                and pair["before"] == owner["before"] and pair["after"] == owner["after"]
                and pair["setup"] == {**owner["setup"], "created": False}):
            raise ValueError("a successor changed its observation, setup, or source revisions")
        published = member["outcome"]["evidence"]
        grades = pe.grades(member, line)
        latest[identity] = current[identity] = grades
        sealed_review = pe.document(line, published["review"])
        if pe.sha(pe.read(line, case / "plan.json")) != sealed_review["planSha256"]:
            raise ValueError("the published plan differs from its sealed registration")
        review = replay_review(case, line, pair, sealed_review)
        jobs = [pe.collector(line, case, attempt) for attempt in review["attempts"]]
        for job in jobs:
            if pe.files_at(job["source"], owners) != owners:
                raise ValueError("a shared setup changed before a member ran")
            if readback := job.get("publicCaller"):
                measurements[readback["measuredBy"]] = readback["registeredAndMatched"]
        prepared = pe.baseline.preparation(line, pe.document(line, owner["setup"]["record"]))
        plan = pe.document(line, case / "plan.json")
        bindings = pe.deployment_bindings(line, case, review, prepared, plan["route"]["provider"])
        formal = plan["route"]["formalAttempt"]
        claim, = [c for c in review["claims"] if c["id"] == formal["claim"]]
        checks = {}
        for side, side_row in claim["sides"].items():
            native = pe.document(line, case / side_row["receipt"])
            checks[side] = {"native": side_row["receipt"], "firstVerdict": native["verdicts"][0]["verdict"],
                            "originalJvm": native["jvmReadbacks"], "checkerBlocker": side_row.get("checkerBlocker"),
                            "qualifiedTarget": side_row.get("targetQualification")}
            if side == "fix" and grades[claim["id"]][side] == "established":
                proven.add(identity)
        members.append({"slot": member["slot"], "of": reg["of"], "case": str(case), "identity": identity,
                        "revisions": plan["revisions"], "planSha256": sealed_review["planSha256"], "setup": pair["setup"],
                        "publication": published, "claimsReproduced": True, "grades": grades, "bindings": bindings,
                        "fixtureReadbacks": {c["id"]: {s: r["observation"] for s, r in c["sides"].items()}
                                             for c in review["claims"] if all("observation" in r for r in c["sides"].values())},
                        "formal": {"entry": formal["entry"], "assume": formal["assume"], "sides": checks},
                        "enumeratedPairs": {c["id"]: c["paired"] for c in review["claims"] if c.get("paired")},
                        "failedTargetJobs": stopped_targets(line, case, jobs),
                        "previousPlanGrades": {a["job"]: a["gradedAgainst"] for a in review["attempts"] if a.get("gradedAgainst")},
                        "collectors": [{**{k: v for k, v in j.items() if k != "outputs"}, "verifiedOutputs": len(j["outputs"])}
                                       for j in jobs],
                        "exposures": dict(Counter(e["kind"] for e in member["exposures"]))})
    return {"schema": "merge-intake-registration-readback/v1", "seal": seal["sealSha256"], "line": line,
            "previousSeals": [*focused["previousSeals"], focused["seal"]],
            "originalSetupFilesUnchangedAtJobSourcesAndSeal": owners, "priorAssessmentFilesUnchanged": old_files,
            "firstAttemptTotals": pairs["firstAttemptTotals"], "round4OnlyTotals": pe.tally(current),
            "latestPublicationOrOriginalHoldTotals": pe.tally(latest), "qualifiedFixPRs": sorted(proven),
            "freshJvmMeasurements": measurements, "members": members}


if __name__ == "__main__":
    print(json.dumps(freeze(), indent=2, ensure_ascii=False))
