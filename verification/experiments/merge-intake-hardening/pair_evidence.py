"""Verify the second intake round against the original setup owners and the sealed caller records."""
import json
import sys
from collections import Counter
from pathlib import Path

EXPERIMENT = Path("verification/experiments/merge-intake-hardening")
sys.path.insert(0, str(EXPERIMENT.resolve()))
import first_setups as baseline
from first_setups import ROOT, JobOutput, files_at, read, reader, sha

ROUNDS = Path("llm-dlc/loops/rounds/in-the-loop-merge-intake-hardening-2")
SIDES = ("parent", "fix")


def document(line, path):
    return json.loads(read(line, path))


def job_outputs(line, job):
    return JobOutput(ROOT, job, {"where": "other-head", "commit": line})


def costs(prep):
    completed = [r for r in prep["jobs"].values() if r["result"]]
    return {"resultBearingJobs": len(completed), "jobsWithoutResult": len(prep["jobs"]) - len(completed),
            **{key: round(sum(r[key] for r in completed), 1)
               for key in ("cpuSeconds", "stepWallSeconds", "runnerWallSeconds")}}


def inventory(line, prep, side):
    task = prep["callerRuntime"]
    desc = task["sides"][side]
    raw = job_outputs(line, task["job"]).output(desc["inventory"])
    if sha(raw) != desc["inventorySha256"]:
        raise ValueError("the inventory differs from its recorded owner")
    result = json.loads(raw)
    if result["revision"] != desc["revision"] or result["step"] != side:
        raise ValueError("the inventory names another revision or side")
    return result


def collector(line, case, attempt):
    job = attempt["job"]
    record = {"job": job, "state": attempt["state"], "blocker": attempt.get("blocker")}
    if "receiptSha256" not in attempt:
        if attempt["state"] != "invalid" or not record["blocker"]:
            raise ValueError("missing collector receipt without an admission refusal")
        return record
    source = job_outputs(line, job)
    if sha(source.raw) != attempt["receiptSha256"] or source.receipt["sourceCommit"] != attempt["sourceCommit"]:
        raise ValueError("invalid collector binding for " + job)
    folder = case / "runs" / job
    outputs = {p: r["sha256"] for p, r in source.outputs.items() if p.startswith(str(folder) + "/")}
    if not outputs or files_at(line, outputs) != outputs:
        raise ValueError("the sealed execution outputs differ from the collector for " + job)
    record.update(source=attempt["sourceCommit"], receipt=str(source.directory / "result.json"),
                  receiptSha256=sha(source.raw), status=source.receipt["status"], outputs=outputs)
    if str(folder / "observations.json") in outputs:
        record["publicCaller"] = baseline.caller_population(line, case, attempt)
    return record


def deployment_bindings(line, case, review, prep, provider):
    """Bind the published intent's actual provider to the qualified setup member on both revisions."""
    result = {}
    for side in SIDES:
        intent = next(c for c in review["claims"] if c["role"].lower() == "intent")
        claim = intent["sides"][side]
        path = case / claim["receipt"]
        obs = document(line, path)
        run = path.parent
        runtime = document(line, run / "runtime.json")
        deployment = runtime["deployments"][claim["deployment"]]
        entry = deployment["classpath"][side][deployment["providers"][provider]]
        jar, = inventory(line, prep, side)["jars"]
        member = provider.replace(".", "/") + ".class"
        if Path(entry).name != jar["name"] or not jar["members"].get(member):
            raise ValueError(f"wrong prepared provider for {case}/{side}")
        observed, = [r for r in obs["deployments"][claim["deployment"]]["observations"]
                     if (r["id"], r["side"]) == (intent["id"], side)]
        if observed["prediction"] != "matched" or observed["outcome"] != claim["observation"]:
            raise ValueError("the reviewed observation differs from the original JVM")
        archive_sha = runtime["sha256"][entry]
        job = run.name
        actual = document(line, run / "execution.json")
        if {"file": entry, "sha256": archive_sha} not in actual["classpath"][claim["deployment"]][side]:
            raise ValueError("the loaded provider is outside the executed classpath")
        level = "archive"
        if archive_sha != jar["sha256"]:
            changes = document(line, run / actual["freshBuilds"])
            change, = [r for r in changes if r["side"] == side and r["jar"] == jar["name"]]
            if (change["level"], change["setupSha256"], change["executedSha256"], change["entries"]) != (
                    "entries", jar["sha256"], archive_sha, jar["entries"]):
                raise ValueError("the executed archive differs from the setup entries")
            level = "entries"
        direct = observed.get("classBindings", {}).get(provider)
        if direct and (direct["entry"], direct["classpathEntry"], direct["sha256"]) != (member, entry, jar["members"][member]):
            raise ValueError("the observed class differs from the prepared member")
        source = job_outputs(line, job).receipt["sourceCommit"]
        plan = document(source, case / "plan.json")
        asset = Path(plan["route"]["asset"])
        trial, = [q for q in document(source, asset / "comparison.json")["questions"] if q["id"] == intent["id"]]
        if provider not in trial.get("callProviders", deployment["providers"]):
            raise ValueError("this public call did not require the claimed provider")
        result[side] = {"revision": prep["callerRuntime"]["sides"][side]["revision"], "job": job,
                        "observation": str(path), "id": intent["id"], "outcome": observed["outcome"],
                        "provider": provider, "classpathEntry": entry, "executedArchive": archive_sha,
                        "setupArchive": jar["sha256"], "setupBinding": level, "member": member,
                        "memberSha256": jar["members"][member], "jvmClassBinding": direct,
                        "bindingBasis": "JVM loaded-class digest" if direct else "JVM origin check and digest from its exact archive inventory"}
    return result


def grades(member, line):
    case = Path(member["case"])
    plan = document(line, case / "plan.json")
    rows = {}
    if evidence := member["outcome"].get("evidence"):
        raw = read(line, evidence["review"])
        if sha(raw) != evidence["reviewSha256"]:
            raise ValueError("the published review differs from its seal")
        rows = {c["id"]: c["sides"] for c in json.loads(raw)["claims"]}
        if set(rows) != {c["id"] for c in plan["claims"]}:
            raise ValueError("review and sealed plan cover different claims")
    by_id = {}
    for c in plan["claims"]:
        by_id[c["id"]] = {}
        for side in SIDES:
            evidence = rows.get(c["id"], {}).get(side, {})
            target = (evidence.get("targetQualification") or {}).get("status")
            if target in ("established", "refuted"):
                grade = target
            elif evidence.get("conclusion") == "refuted by original JVM" and evidence.get("witnesses"):
                grade = "refuted"
            elif evidence.get("formalConclusion") == "open" or evidence.get("kind", "open") == "open":
                grade = "open"
            elif evidence.get("kind") == "finite original JVM":
                grade = "finite JVM only"
            else:
                raise ValueError(f"unrecognized verdict for {member['slot']}, {c['id']}, {side}")
            by_id[c["id"]][side] = grade
    return by_id


def tally(rows):
    return {side: dict(Counter(by_side[side] for claims in rows.values() for by_side in claims.values()))
            for side in SIDES}


def freeze():
    base = json.loads((EXPERIMENT / "first-setups.json").read_bytes())
    earlier = {m["identity"].split(":")[1]: m for m in base["members"]}
    sealed, first_grades, latest, members = [], {}, {}, []
    for n in ("1", "2"):
        path, = (ROUNDS / n / "results").glob("*.json")
        seal, _, line = reader.read_seal(ROOT, path, ROUNDS.name)
        sealed.append(seal["sealSha256"])
        for m in seal["members"]:
            identity = m["mergeIntake"]["merge"]
            assessment = grades(m, line)
            if m["attempt"] == "first":
                if identity in first_grades:
                    raise ValueError("a merge has two first assessments")
                first_grades[identity] = assessment
            latest[identity] = assessment
            if n == "1":
                continue
            case = Path(m["case"])
            h = document(line, case / "handoff.json")
            orig = earlier[identity.split(":")[1]]
            owner = h["setup"]
            setup = document(line, owner["record"])
            prep = baseline.preparation(line, setup)
            before = orig["ownerAtSeal"]
            after = files_at(line, before)
            item = {"slot": m["slot"], "identity": identity, "case": str(case), "outcome": m["outcome"]["state"],
                    "revisions": h["revisions"], "owner": owner, "firstOwnerAtRound1Seal": before,
                    "firstOwnerAtRound2Seal": after, "firstOwnerUnchanged": before == after,
                    "firstSetupCosts": costs(orig["preparation"]), "secondSetupCosts": costs(prep),
                    "setup": prep, "caseFiles": files_at(line, [case / f for f in ("comparison.json", "routing.json", "plan.json", "handoff.json")]),
                    "grades": assessment}
            first_plan = case / "plan-revisions/frozen.json"
            if reader.git(ROOT, "ls-tree", line, "--", first_plan):
                item["caseFiles"].update(files_at(line, [first_plan]))
            item["generationClaims"] = len(document(line, first_plan if str(first_plan) in item["caseFiles"] else case / "plan.json")["claims"])
            first_side = inventory(base["line"], orig["preparation"], "fix")
            old, = first_side["jars"]
            if m["attempt"] == "first":
                second_side = inventory(line, prep, "parent")
                new, = second_side["jars"]
                first_lock, = [p for p in before if p.endswith("/input-lock.json")]
                def tools_at(rev, path):
                    return {e["id"]: e["tree"]["sha256"] for e in document(rev, path)["entries"]
                            if e["kind"] in ("jdk", "tree")}
                inputs = {"firstTools": tools_at(base["line"], first_lock), "secondTools": tools_at(line, h["lock"]),
                          "firstBuild": first_side["how"], "secondBuild": second_side["how"],
                          "firstRuntime": first_side.get("runtime"), "secondRuntime": second_side.get("runtime")}
                item["buildInputs"] = inputs
                item["firstFixToSecondParent"] = {"sameRevision": h["revisions"]["parent"] == orig["revisions"]["fix"],
                    "sameCallerRuntimeJob": orig["preparation"]["callerRuntime"]["job"] == prep["callerRuntime"]["job"],
                    "firstArchive": old["sha256"], "secondArchive": new["sha256"], "firstEntries": old["entries"],
                    "secondEntries": new["entries"], "identicalMembers": bool(old["members"]) and old["members"] == new["members"]}
            if evidence := m["outcome"].get("evidence"):
                review = document(line, evidence["review"])
                item["caseFiles"].update(files_at(line, [case / f for f in ("review.json", "original-deployment.json", "public/comparison.json", "public/runtime.json")]))
                item["attempts"] = [collector(line, case, a) for a in review["attempts"]]
                first_job = next(a for a in item["attempts"] if a.get("source"))
                item["firstOwnerBeforePublication"] = files_at(first_job["source"], before)
                provider = document(line, case / "plan.json")["route"]["provider"]
                item["bindings"] = deployment_bindings(line, case, review, prep, provider)
                if m["attempt"] == "first":
                    bound = item["bindings"]["parent"]
                    item["firstFixToSecondParent"]["firstFixMember"] = old["members"][bound["member"]]
                    item["firstFixToSecondParent"]["secondParentMember"] = bound["memberSha256"]
                else:
                    item["reusedSetupJobs"] = sorted(set(orig["preparation"]["jobs"]) & set(prep["jobs"]))
                    item["additionalSetupJobs"] = sorted(set(prep["jobs"]) - set(orig["preparation"]["jobs"]))
            else:
                item["policyDisposition"] = {k: m["outcome"][k] for k in ("state", "policy", "stage", "why")}
            members.append(item)
    if len(first_grades) != 6:
        raise ValueError("expected the six durable merge owners")
    return {"schema": "merge-intake-pair-readback/v1", "seals": sealed, "line": line, "baselineLine": base["line"],
            "sourceSetupBefore": base["sourceSetup"], "sourceSetupAfter": files_at(line, base["sourceSetup"]),
            "firstAttemptGrades": first_grades, "firstAttemptTotals": tally(first_grades),
            "latestAssessmentGrades": latest, "latestTotals": tally(latest), "members": members}


if __name__ == "__main__":
    print(json.dumps(freeze(), indent=2))
