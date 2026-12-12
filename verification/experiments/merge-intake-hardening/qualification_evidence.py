"""Reopen the packaged caller's publication and count the final verdicts on the six original merges."""
import json
from collections import Counter
from pathlib import Path

from focused_evidence import pe, replay_review


def population(rounds, first_grades):
    originals, latest = {}, {}
    for seal, _, line in rounds:
        for member in seal["members"]:
            identity = member["mergeIntake"]["merge"]
            if member["attempt"] == "first":
                if identity in originals:
                    raise ValueError("a merge has two original admissions")
                originals[identity] = member["case"]
            if member["outcome"]["state"] in ("reported", "held-by-policy"):
                latest[identity] = (line, member)
    if not originals.keys() == latest.keys() == first_grades.keys():
        raise ValueError("first admissions and final dispositions cover different merges")

    rows, grades = {}, {}
    for identity, (line, member) in latest.items():
        outcome = member["outcome"]
        proof = {}
        if outcome["state"] == "held-by-policy":
            grades[identity] = first_grades[identity]
            if member["case"] != originals[identity]:
                raise ValueError("policy disposition moved from its original admission")
        else:
            grades[identity] = pe.grades(member, line)
            review = pe.document(line, outcome["evidence"]["review"])
            for claim in review["claims"]:
                target = claim["sides"]["fix"].get("targetQualification") or {}
                if claim["role"].lower() not in ("control", "preservation") and target.get("status") == "established":
                    proof[claim["id"]] = str(Path(member["case"]) / target["receipt"])
        rows[identity] = {"originalCase": originals[identity], "slot": member["slot"], "state": outcome["state"],
                          "publication": outcome.get("evidence"), "qualifiedFix": proof,
                          "counts": pe.tally({identity: grades[identity]})}
    return {"byMerge": rows, "firstAttemptTotals": pe.tally(first_grades), "latestTotals": pe.tally(grades),
            "qualifiedFixPRs": sorted(identity for identity, row in rows.items() if row["qualifiedFix"])}


def target_readback(line, case, claim, anchor, stopped):
    sides = {}
    # The predecessor's fix-first driver also measured every caller member in the shared caller JAR.
    prior_members = stopped["fix"]["readback"]["callerClasses"]
    for side, result in claim["sides"].items():
        target = result["targetQualification"]
        old = stopped[side]
        original = anchor["previousReceipts"][side]
        native = pe.document(line, case / original["path"])
        path = case / target["receipt"]
        receipt = pe.document(line, path)
        records = pe.document(line, path.parent / "records/execution.json")["records"]
        driver, = [r for r in records if r["kind"] == "jvm-control" and r["exitCode"] == 0]
        trial, = driver["observations"]
        members = native["callerClassSha256"]
        if not (len(members) == 3 and members == original["callerClasses"] == trial["callerClasses"]
                and members == prior_members and members != old["firstCallerClasses"]
                and trial["origins"] == target["jvmClassOrigins"] == old["readback"]["origins"]
                and old["publishedJobStop"] and target["bounds"] == old["bounds"]
                and trial["input"] == 0 and trial["predicate"] is (trial["accent"] == 0)
                and trial["distinctAccentBoxes"] and (trial["equalAscii"], trial["unequalAscii"]) == (0, 1)):
            raise ValueError(f"{side}: caller members, original JVM or domain differ from the stopped target")
        sides[side] = {"firstReceipt": original["path"], "firstReceiptSha256": original["sha256"],
                       "firstNativeVerdict": native["verdicts"][0]["verdict"], "firstJvm": native["jvmReadbacks"],
                       "target": str(path), "targetSha256": pe.sha(pe.read(line, path)), "status": target["status"],
                       "entry": target["checkedEntry"], "assume": target["assume"], "bounds": target["bounds"],
                       "jdk": target["jdk"], "jvm": trial, "counterexampleReplay": receipt["evidence"]["replay"],
                       "vacuity": receipt["evidence"]["stated"].get("vacuity")}
    return sides


def freeze():
    seals = []
    for number in range(1, 6):
        path, = (pe.ROUNDS / str(number) / "results").glob("*.json")
        seals.append(pe.reader.read_seal(pe.ROOT, path, pe.ROUNDS.name))
    seal, [reg], line = seals[-1]
    member, = seal["members"]
    prior = pe.document(line, pe.EXPERIMENT / "registration-evidence.json")
    if [s["sealSha256"] for s, _, _ in seals[:-1]] != [*prior["previousSeals"], prior["seal"]]:
        raise ValueError("the earlier assessments belong to another set of seals")
    previous, = [r for r in prior["members"] if r["slot"] == reg["of"]["slot"]]
    case, sibling = Path(member["case"]), Path(previous["case"])
    pair = pe.document(line, case / "comparison.json")
    plan = pe.document(line, case / "plan.json")
    old_plan = pe.document(seals[-2][2], sibling / "plan.json")
    published = member["outcome"]["evidence"]
    if not (reg["of"]["round"] == "4" and case.parent == sibling.parent and member["attempt"] == "reassessment"
            and member["mergeIntake"]["observation"] == pe.document(line, sibling / "comparison.json")["mergeIntake"]["observation"]
            and pair["setup"] == previous["setup"] and plan["revisions"] == previous["revisions"]
            and plan["claims"] == old_plan["claims"]):
        raise ValueError("the named successor differs in owner, revision pair or registered question")
    sealed_review = pe.document(line, published["review"])
    review = replay_review(case, line, pair, sealed_review)
    first, qualified = [pe.collector(line, case, a) for a in review["attempts"]]
    anchor = pe.document(qualified["source"], case / "caller-target.json")
    if not (first["status"] == qualified["status"] == "passed" and first["publicCaller"]["measuredBy"] == first["job"]
            and anchor["sourceJob"] == first["job"] and anchor["sourceJobReceiptSha256"] == first["receiptSha256"]
            and anchor["planSha256"] == pe.sha(pe.read(line, case / "plan.json")) == sealed_review["planSha256"]):
        raise ValueError("the fresh measurement and numbered target do not bind this registered plan")

    files = dict(prior["priorAssessmentFilesUnchanged"])
    for row in prior["members"]:
        files[str(Path(row["case"]) / "plan.json")] = row["planSha256"]
        files[row["publication"]["review"]] = row["publication"]["reviewSha256"]
    owners = prior["originalSetupFilesUnchangedAtJobSourcesAndSeal"]
    asset_names = [*anchor["targetInputs"], "comparison.json", "runtime.json"]
    assets = pe.files_at(seals[-2][2], [sibling / "public" / name for name in asset_names])
    inherited = {str(case / Path(name).relative_to(sibling)): digest for name, digest in assets.items()}
    unchanged = {**owners, **files, **inherited}
    for at in (first["source"], qualified["source"], line):
        if pe.files_at(at, unchanged) != unchanged:
            raise ValueError(f"an original setup, earlier assessment or inherited caller asset changed at {at}")
    setup = pe.document(line, pair["setup"]["record"])
    expected = pe.document(line, pe.EXPERIMENT / "cross-repository-view-repair.json")["reopenedOriginalInventories"]
    if {task["task"] for task in setup["ready"]} != expected.keys():
        raise ValueError("the ready tasks differ from the three setup owners")
    for task in setup["ready"]:
        source = pe.job_outputs(line, task["job"]["id"])
        for name, digest in expected[task["task"]].items():
            if pe.sha(source.output(name)) != digest:
                raise ValueError("the original setup inventory differs from the allocated producer output")

    formal, = [c for c in review["claims"] if c["id"] == anchor["claim"]]
    targets = target_readback(line, case, formal, anchor, previous["failedTargetJobs"])
    prepared = pe.baseline.preparation(line, setup)
    first_grades = pe.document(line, pe.EXPERIMENT / "pair-evidence.json")["firstAttemptGrades"]
    bindings = pe.deployment_bindings(line, case, review, prepared, plan["route"]["provider"])
    return {"schema": "merge-intake-final-readback/v1", "seals": [s["sealSha256"] for s, _, _ in seals],
            "line": line, "of": reg["of"], "publication": published, "predecessor": previous["publication"],
            "claimsReproduced": len(review["claims"]), "inheritedAssetDigests": inherited,
            "unchangedSetupFiles": len(owners), "unchangedEarlierAssessmentFiles": len(files),
            "originalTaskInventories": expected, "bindings": bindings,
            "jobs": [{k: job[k] for k in ("job", "source", "receipt", "receiptSha256", "status")} |
                     {"verifiedOutputs": len(job["outputs"])} for job in (first, qualified)],
            "freshPublicCaller": first["publicCaller"], "targets": targets,
            "exposureAlerts": dict(Counter(e["kind"] for e in member["exposures"])),
            **population(seals, first_grades)}


if __name__ == "__main__":
    print(json.dumps(freeze(), indent=2, ensure_ascii=False))
