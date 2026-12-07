"""Requalify the same bounded property on both original deployments after a cold-start retry."""
from project_registration import attach_registration
import json
import os

from accept import same_target
import assessment_evidence
import project_pr
import project_routing
from project_caller_qualification import checked, qualify as qualify_target
from project_evidence import digest, load, within
from project_startup_qualification import retain


def lookup_basis(stated, previous, expected):
    """Allow only the registered image lookup in addition to the old cold proof's assumptions."""
    assumptions = stated.get("assumptions", [])
    lookup = [a for a in assumptions if (a.get("id") or "").startswith("bootstrap-class-absence:")]
    if expected is None:
        if lookup:
            return False
    elif (len(lookup) != 1 or lookup[0].get("id") != expected
          or lookup[0].get("basis") != "engine" or lookup[0].get("kind") != "library"):
        return False
    def signature(rows):
        return sorted(json.dumps(a, sort_keys=True) for a in rows)
    return signature(a for a in assumptions if a not in lookup) == signature(previous)


def lookup_evidence(root, original, req, view):
    ref = req["observedCall"]
    earlier = original / "assessments" / project_pr.assessment_key(ref["assessment"])
    pair = load(earlier / "comparison.json")
    checked(earlier == root / project_pr.folder(pair) and pair["url"] == req["url"]
            and (pair["before"], pair["after"]) == (req["revisions"]["parent"], req["revisions"]["fix"]),
            "the bootstrap observation belongs to another revision pair")
    context = {"revisions": req["revisions"], "routing": project_routing.checked(earlier, pair),
               "reuse": load(earlier / "plan.json")["reuse"]}
    caller = earlier / "callers" / project_pr.assessment_key(ref["caller"])
    group = attach_registration(root, pair, context, view, caller)
    evidence = within(earlier, ref["receipt"])
    if (not group or not evidence.is_file() or digest(evidence.read_bytes()) != ref["sha256"]
            or evidence.parent.name != ref["job"]):
        return None
    results = {q["id"]: q for q in group["questions"]}
    if any(results.get(ident, {}).get("verdict") != "established" or results[ident]["receipt"] != ref["receipt"]
           for ident in (ref["id"], ref["control"])):
        return None
    if (results[ref["control"]]["role"] != "Control" or results[ref["id"]]["control"] != ref["control"]
            or not set(req["parentQuestions"]) <= set(results[ref["id"]]["parentQuestions"])):
        return None
    return evidence


def qualify(root, directory, req, data, source, review, view):
    original, _, plan, prior_review, identity = assessment_evidence.baseline(root, load(directory / "comparison.json"), review["reuse"]["commit"])
    original = root / original
    checked(identity == review["reuse"] and req["formalRelation"] == "same-property" and req["sides"] == ["parent", "fix"],
            "the cold retry requires the same registered property on both original sides")
    ident, = req["parentQuestions"]
    question = next(q for q in prior_review["claims"] if q["id"] == ident)
    routed = next(q for q in load(directory / "plan.json")["claims"] if q["id"] == ident)
    checked(routed["subjectId"] == req["subjectId"] and
            any(r["id"] == req["subjectId"] and r["subject"] == "shipped-runtime" for r in review["routing"]["rows"]),
            "the strict claim is not bound to its shipped runtime subject")
    anchor = load(original / "caller-target.json")
    handoff = load(original / "handoff.json")
    checked(anchor["claim"] == ident and anchor["tasks"] == req["targetTasks"] and anchor["bounds"] == req["bounds"]
            and all(req[k] == question[k] for k in ("statement", "domain", "basis", "falsifier"))
            and anchor["control"] == req["control"]["id"] == question["control"], "the original obligation or control changed")
    for name, sha in req["inputs"].items():
        checked(digest(assessment_evidence.original_bytes(root, source.receipt["sourceCommit"], within(root, name).relative_to(root))) == sha,
                "the worker or an original input differs at the job revision")
    checked(req["observedCall"]["job"] in {n.get("job") for n in source.receipt["job"]["spec"]["needs"]},
            "the independent lookup observation was not a prerequisite")
    observation = lookup_evidence(root, original, req, view)
    out = retain(directory, root, source, data["job"])
    sealed = {p.relative_to(root).as_posix() for p in out.rglob("*") if p.is_file()}
    checked(sealed == {p for p in source.outputs if p.startswith(out.relative_to(root).as_posix() + "/")},
            "the cold target directory contains an uncollected input")
    controls = load(out / "controls.json")
    boot = req["bootstrap"]
    checked(controls["image"] == {"indexSha256": boot["indexSha256"], **boot["nativeLibraries"]}
            and controls["jvm"] == boot["expectedJvm"] and controls["jvm"]["plainStartup"] == "true"
            and controls["jvm"]["candidateModules"] == "0" and controls["jvm"]["candidateLookup"] == "java.lang.ClassNotFoundException"
            and controls["jvm"]["presentString"] == controls["jvm"]["applicationVisible"] == "true",
            "the independent module inventory, loader, class or JVM outcome differs")
    checked(controls["checker"].keys() == boot["checkerControls"].keys(), "a registered checker control is missing")
    for method, expectation in boot["checkerControls"].items():
        wire, = controls["checker"][method]["outcomes"]
        checked(wire["verdict"] == expectation and wire["stated"]["gap_mode"] == "strict"
                and same_target(wire["target"], boot["controlClass"] + "#" + method + "()Z"),
                "the checker control differs at " + method)
        if method == "applicationOnlyMiss":
            key = f"bootstrap-class-absence:{boot['controlClass']}:{boot['indexSha256']}"
            facts = [a for a in wire["stated"]["assumptions"] if a.get("id") == key]
            checked(len(facts) == 1 and facts[0].get("basis") == "engine" and facts[0].get("kind") == "library"
                    and wire["stated"]["bounds"]["complete"] is True and wire["stated"]["vacuity"]["status"] == "non-vacuous",
                    "the independent checker control did not use the registered image for an application-only name")
        elif expectation == "unverifiable":
            operation = "getMessage" if method == "hasDiagnostic" else "forName"
            checked(operation in (wire.get("problem") or ""), "the control stopped before " + operation)
    raw = load(out / "target/execution.json")
    checked(raw["job"] == data["job"] and raw["revisions"] == req["revisions"] and raw["url"] == req["url"]
            and not raw.get("blocker") and sorted(r["side"] for r in raw["rows"]) == ["fix", "parent"],
            "the cold execution is missing an original side")
    formal, old_receipts = {}, {}
    old_fixed = within(original, question["sides"]["fix"]["targetQualification"]["receipt"])
    old_basis = load(old_fixed.parent / "records/verifier.stdout")[0]["stated"]["assumptions"]
    for row in raw["rows"]:
        side = row["side"]
        old = question["sides"][side]
        prior = within(original, old["targetQualification"]["receipt"])
        checked(req["priorTargets"][side] == {"path": old["targetQualification"]["receipt"], "sha256": digest(prior.read_bytes()),
                                             "status": old["targetQualification"]["status"]}, "the original side receipt changed")
        old_receipts[side] = os.path.relpath(prior, directory)
        answer = qualify_target(root, original, row, plan, handoff, raw, source.receipt, prior_review["attempts"], old,
                                output=(out / "target").relative_to(original))
        result = answer["targetQualification"]
        receipt = within(original, result["receipt"])
        current_plan, original_plan = load(receipt.parent / "plan.json"), load(prior.parent / "plan.json")
        checked(current_plan["inputs"] == original_plan["inputs"] and current_plan["key"] == original_plan["key"],
                "the cold target changed its frozen question, inputs or bounds")
        wire, = load(receipt.parent / "records/verifier.stdout")
        verifier, = (r["identities"] for r in load(receipt.parent / "records/execution.json")["records"] if r["kind"] == "verifier")
        checked(verifier["libTree"] == source.receipt["jvmcontract"]["libTree"] and data["targetStatuses"][side] == load(receipt)["conclusion"]["status"],
                "the target conclusion or checked library tree differs from its collector")
        if result["status"] == "established":
            stated = wire["stated"]
            expected = f"bootstrap-class-absence:{boot['binaryName']}:{boot['indexSha256']}" if side == "parent" else None
            checked(wire["verdict"] == "verified" and stated["gap_mode"] == "strict" and stated["bounds"]["complete"] is True
                    and stated["vacuity"]["status"] == "non-vacuous" and lookup_basis(stated, old_basis, expected)
                    and wire["assume"] == result["assume"] and wire["assert"] == result["assert"]
                    and same_target(wire["target"], result["checkedEntry"]), "the cold checker statement or its startup assumptions changed")
            if side == "parent" and not observation:
                result.update(status="unresolved", firstOperation="Requalify the original bootstrap lookup and its independent image control.")
        formal[side] = {**result, "receipt": os.path.relpath(receipt, directory)}
    paired = assessment_evidence.paired_formal({**question, "formalRelation": req["formalRelation"]}, formal)
    return {"status": "established" if paired else "open", "pairedFormal": paired, "targetResults": formal,
            "priorReceipts": old_receipts, "controlsReceipt": str((out / "controls.json").relative_to(directory)),
            "lookupReceipt": os.path.relpath(observation, directory) if observation else None, "imageIndexSha256": boot["indexSha256"],
            "firstOperation": {side: {"qualify cold target": f.get("firstOperation", "qualify the original strict outcome")}
                               for side, f in formal.items() if f["status"] != "established"}}


def apply_result(review, inspection):
    """Replace the wider claim only after qualifying an unchanged whole target at this generation."""
    claim = next(q for q in review["claims"] if q["id"] == inspection["parentQuestions"][0])
    claim["priorFormal"] = claim["formal"]
    claim["formal"] = inspection["targetResults"]
    claim["pairedFormal"] = inspection["pairedFormal"]
    claim["expectedRelation"] = "predicted preservation"
    claim["evidenceClass"] = "strict bounded bytecode with JVM controls"
    claim["verdict"] = ("established" if claim["pairedFormal"] else
                        "refuted" if any(f["status"] == "refuted" for f in claim["formal"].values()) else "open")
    claim["pairedReceipt"] = inspection["receipt"] if claim["verdict"] != "open" else None
    claim["firstOperation"] = next((f["firstOperation"] for f in claim["formal"].values() if f.get("firstOperation")), None)
    eligible = [q for q in review["claims"] if q["subject"] == "shipped-runtime" and q["role"].lower() != "control"]
    review["metrics"]["formalProductSides"] = {s: sum(q["formal"].get(s, {}).get("status") == "established" for q in eligible)
                                              for s in ("parent", "fix")}
    review["metrics"]["pairedProductProofs"] = sum(q["pairedFormal"] for q in eligible)
