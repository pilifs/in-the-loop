"""Reopen the Proof Workflow records and rebuild the routing study index with the collector's receipts."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import runpy
import tempfile
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0,str(ROOT/"llm-dlc/tools"))
import project_assessment
import project_pr
import project_review
from project_evidence import JobOutput, digest, handoff, job_setup, load, pinned_runtime, verify_public_runtime, write
import project_environment
from project_routing import amend, checked, digest as routing_digest


def link(path):
    return os.path.relpath(path, HERE)


def job_receipt(view, job):
    found = next((j for j in view["jobs"] if j["id"] == job), {})
    result = found.get("result") or {}
    return JobOutput(ROOT,job,result) if result and result.get("where") not in ("staged","staged-elsewhere") else None


def artifact(batch, row, view):
    history = load(ROOT/"verification/batches"/(batch+".json"))["rows"][row]
    receipts = []
    latest = None
    for h in history["history"]:
        job = h["job"]
        output = job_receipt(view,job)
        if not output:
            receipts.append({"job":job,"status":"pending"})
            continue
        receipt = output.receipt
        rec = {"job":job,"status":receipt["status"],"sha256":digest(output.raw),
               "wallSeconds":receipt.get("usage",{}).get("wallSeconds")}
        receipts.append(rec)
        if receipt["status"] != "passed":
            rec["firstBlocker"] = (receipt.get("attention") or ["the job did not fulfill its outputs"])[0]
        elif job == history["current"]:
            files = [p for p in output.outputs if p.endswith("/result.json")]
            if len(files) != 1:
                raise ValueError(f"{job}: expected one newly measured result, got {len(files)}")
            raw = output.output(files[0])
            doc = json.loads(raw)
            if row == "admission" and doc.get("job") != job:
                raise ValueError("the admission controls belong to another job")
            dest = HERE/"controls"/job/"result.json"
            dest.parent.mkdir(parents=True,exist_ok=True)
            if dest.exists() and dest.read_bytes() != raw:
                raise ValueError("a previously recovered control or calibration changed")
            dest.write_bytes(raw)
            if row == "whole-monitor":
                doc = {"status":doc["status"],"scope":doc["scope"],"originalJarSha256":doc["originalJarSha256"],
                       "explorations":{k:{"visited":v["visited"],"transitions":v["transitions"],
                       "completed":len(v["completed"])} for k,v in doc["explorations"].items()},
                       "originalJvmReplays":len(doc["jvmReplays"])}
            latest = {"job":job,"receipt":link(dest),"sha256":digest(raw),"result":doc}
    return {"attempts":receipts,"latest":latest}


def parser_assessment(pin, packaging, view):
    pair = project_pr.lookup(ROOT, pin["url"], pin["after"], "parser-1")
    directory = ROOT / project_pr.folder(pair)
    report = project_review.publish(ROOT, pair, view)
    if (pair["previousReport"] != str((packaging / "review.md").relative_to(ROOT))
            or checked(directory, pair) != checked(packaging, load(packaging / "comparison.json"))):
        raise ValueError("the parser assessment lost its predecessor or its pinned subject inventory")
    plan = load(directory / "plan.json")
    task = next(t for t in report["setup"]["tasks"] if t["task"] == plan["route"]["setupTask"])
    previous = load(packaging / "review.json")
    detector = next(q for q in previous["claims"] if q["id"] == "detector")
    gate = report["environmentAdmission"]
    active = {"detected", "legacy", "canonical", "untyped"}
    strict = plan["route"]["formalAttempt"]["claim"]
    if set(gate["eligible"]) != active or set(gate["blocked"]) != {strict} or "17.0.10+7" not in gate["blocked"][strict]:
        raise ValueError("the intended parser histories or exact-JDK admission control changed")
    parser = {"review": link(directory / "review.md"), "previousReview": link(packaging / "review.md"),
              "before": "The earlier caller stopped after OPCPackageDetector returned the 3MF media type.",
              "beforeReceipt": link((packaging / detector["sides"]["fix"]["receipt"]).resolve()),
              "revisions": report["revisions"], "registration": link(directory / "plan.json"),
              "fixture": plan["fixture"],
              "manifest": link(directory / "job.manifest.json"), "state": report["state"], "primary": report["primaryOutcome"],
              "attempts": report["attempts"], "qualifiedQuestions": report["qualifiedQuestions"], "admission": gate,
              "subjectEvidence": project_assessment.subject_evidence(directory, report["routing"], report),
              "previousSubjectEvidence": project_assessment.subject_evidence(packaging, previous["routing"], previous),
              "remaining": plan["limitations"][0]}
    if not report["attempts"]:
        return parser
    attempt = report["attempts"][-1]
    output = job_receipt(view, attempt["job"])
    if not output or output.receipt["status"] != "passed" or output.receipt.get("fulfillment", {}).get("state") != "fulfilled":
        return parser
    spec = output.receipt["job"]["spec"]
    prepared = gate["prepared"]["observation"]
    if (spec["case"] != pair["entry"] or spec["workload"] != "generic" or spec["purpose"] != "test"
            or set(spec["requires"]) != {"java", "javac"} or spec["needs"] != [{"readiness": prepared["receiptKey"]}]
            or prepared["resolved"]["version"] != "17.0.21+9" or prepared["receiptKey"] != Path(task["receipt"]).stem):
        raise ValueError("the executed job differs from the parser's admitted toolchain or readiness")
    run = directory / "runs" / attempt["job"]
    measured = json.loads(output.output((run / "execution.json").relative_to(ROOT).as_posix()))
    if (measured["roleAdmission"] != gate
            or any(row["kind"] != ("finite" if row["claim"] in active else "open") for row in measured["rows"])
            or Counter((r["claim"], r["side"]) for r in measured["rows"]) != Counter(
                (q, side) for q in active | {strict} for side in ("parent", "fix"))
            or any(Path(name).name.startswith("native-") for name in output.outputs)):
        raise ValueError("the execution did not preserve the admitted histories and withheld checker on both revisions")
    parser["execution"] = {"job": attempt["job"], "purpose": spec["purpose"], "requires": spec["requires"],
                           "receipt": link(run / "execution.json"), "observations": link(run / "observations.json"),
                           "wallSeconds": output.receipt["usage"]["wallSeconds"]}
    return parser


def cold_assessment(pin, members, view):
    pair = project_pr.lookup(ROOT, pin["url"], pin["after"], "cold-start-1")
    directory = ROOT / project_pr.folder(pair)
    review = project_review.publish(ROOT, pair, view)
    check = review["bytecodeInspection"]
    original = ROOT / members[5]["case"]
    if review["routing"] != load(original / "routing.json") or review["revisions"] != {"parent": pin["before"], "fix": pin["after"]}:
        raise ValueError("the cold proof selects different Guava revisions or subjects")
    member = {**members[5], "case": str(directory.relative_to(ROOT))}
    current = project_assessment.rollup(ROOT, [*members[:5], member, *members[6:]])
    q = next(q for q in review["claims"] if q["id"] == "bounded-chains")
    if (q["pairedFormal"] != bool(check.get("pairedFormal")) or
            current["strictProductProofs"]["paired"] != int(q["pairedFormal"])):
        raise ValueError("the current product-proof total differs from the paired qualification")
    executed = job_receipt(view, check["job"]) if check.get("job") else None
    steps = [{"name": s["name"], "wallSeconds": s["wallSeconds"], "status": s["status"]}
             for s in executed.receipt["steps"]] if executed else []
    return {"review": link(directory / "review.md"), "previousReview": link(original / "review.md"),
            "case": member["case"], "registration": link(directory / check["registration"]),
            "manifest": link(directory / "cold-target.manifest.json"), "inspection": check,
            "historicalVerdict": next(q["verdict"] for q in load(original / "review.json")["claims"] if q["id"] == "bounded-chains"),
            "currentVerdict": q["verdict"], "currentPopulations": current["populations"],
            "currentStrictProductProofs": current["strictProductProofs"], "measuredSteps": steps}


def protocol_assessment(pin, old_member, view):
    pair = project_pr.lookup(ROOT, pin["url"], pin["after"], "protocol-1")
    directory = ROOT / project_pr.folder(pair)
    review = project_review.publish(ROOT, pair, view)
    original = ROOT / old_member["case"]
    previous = load(original / "review.json")
    model = review["protocolModel"]
    if (review["revisions"] != previous["revisions"] or review["routing"] != previous["routing"]
            or {q["id"]: q["verdict"] for q in review["claims"]} != {q["id"]: q["verdict"] for q in previous["claims"]}
            or model["implementationSides"] or review["metrics"]["pairedProductProofs"]):
        raise ValueError("the protocol result changed an implementation claim, subject or comparison")
    totals = project_assessment.rollup(ROOT, [{"case": str(directory.relative_to(ROOT)), "position": 1, "url": pair["url"]}])
    if totals["protocolModelVerdicts"] != {model["status"]: 1} or any(totals["strictProductProofs"].values()):
        raise ValueError("the model needs a separate denominator from the Java questions and strict proofs")
    populations = {}
    if model["status"] == "established":
        from project_protocol import scalar_states
        saved = load(directory / "model-readbacks.json")["stateCountControl"]
        states = scalar_states((directory / model["states"]).read_text())
        measured = Counter((s["phase"], s["attempts"], s["peer"], s["ignored"]) for s in states)
        expected = {(r["phase"], r["attempts"], peer, ignored): r["withPeer" if peer else "alone"]
                    for r in saved["perPeerAndUnknownFlag"] for peer in (False, True) for ignored in (False, True)}
        if measured != expected or sum(measured.values()) != saved["expectedDistinct"] or len(states) != model["distinct"]:
            raise ValueError("TLC's graph differs from the independently registered phase and attempt counts")
        populations = {"matchedCohorts": len(measured), **saved}
    return {"case": str(directory.relative_to(ROOT)), "review": link(directory / "review.md"), "stateCountControl": populations,
            "registration": link(directory / model["registration"]), "manifest": link(directory / "protocol.manifest.json"),
            "previousReview": link(original / "review.md"), "previousMonitorReceipt": link(original / previous["bytecodeInspection"]["receipt"]),
            "openImplementationQuestions": {q["id"]: q["firstOperation"] for q in review["claims"]
                                            if q["population"] == "original" and q["verdict"] == "open"},
            "model": model, "modelVerdicts": totals["protocolModelVerdicts"], "strictProductProofs": totals["strictProductProofs"]}


def runtime_controls(directory, report, view):
    """Present the earlier incomplete deployment and the repaired one to the same pinned manifest."""
    plan = load(directory / "plan.json")
    registered = pinned_runtime(ROOT, plan)
    results = []
    for attempt in report["attempts"]:
        job = attempt["job"]
        source = job_receipt(view, job)
        run = directory / "runs" / job
        path = run / "runtime.json"
        key = path.relative_to(ROOT).as_posix()
        if not source or key not in source.outputs:
            continue
        raw = source.output(key)
        if raw != path.read_bytes():
            raise ValueError("the recovered runtime control differs from its collected bytes")
        changes = run / "fresh-builds.json"
        changes_key = changes.relative_to(ROOT).as_posix()
        actual = json.loads(raw)
        try:
            verify_public_runtime(registered, actual, json.loads(source.output(changes_key)) if changes_key in source.outputs else [])
        except project_pr.Problem as exc:
            outcome, why = "withheld", str(exc)
        else:
            outcome, why = "matched", None
        missing = {side: [p for p in paths if p not in actual["deployments"]["pins"]["classpath"][side]]
                   for side, paths in registered["deployments"]["pins"]["classpath"].items()}
        results.append({"receipt": link(path), "sha256": digest(raw), "job": job, "verdict": outcome,
                        "firstOperation": why, "missingFromClasspath": missing})
    return {"plan": link(directory / "plan.json"), "runtimeSha256": plan["route"]["runtimeSha256"], "checks": results}


def mixed_subject_controls(directory):
    """Run the admission gate with one real Tika subject withheld, keeping its sealed plan and deployment as controls."""
    pair, plan, prepared = (load(directory / (name + ".json")) for name in ("comparison", "plan", "handoff"))
    routing = checked(directory, pair)
    original = project_environment.admission(ROOT, pair, plan, prepared)
    trials = []
    for ident in ("detector", "registry"):
        claim = next(q for q in plan["claims"] if q["id"] == ident)
        subject = next(r for r in routing["rows"] if r["id"] == claim["subjectId"])
        basis = next(f for f in subject["files"] if f["side"] == "fix")
        correction = {"schema": "project-routing-correction/v1", "url": pair["url"], "revisions": routing["revisions"],
                      "supersedes": pair["routingSha256"], "by": "counterfactual admission control",
                      "reason": "Identify the consumer of " + basis["path"] + " before admitting its questions.",
                      "rows": [{"subject": "unresolved", "id": subject["id"], "question": subject["question"],
                                "basis": {k: basis[k] for k in ("path", "side", "blob")}}]}
        revised = amend(routing, correction)
        variant = {**pair, "assessment": "withhold-" + ident, "routingSha256": routing_digest(revised)}
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            dest = root / project_pr.folder(variant)
            for name, data in (("routing", revised), ("routing-before", routing), ("routing-correction", correction)):
                write(dest / (name + ".json"), data)
            for path in (Path(prepared["lock"]), Path(plan["route"]["asset"]) / "runtime.json"):
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_bytes((ROOT / path).read_bytes())
            gate = project_environment.admission(root, variant, {**plan, "assessment": variant["assessment"],
                                                 "routingSha256": variant["routingSha256"]}, prepared)
        trials.append({"withheld": ident, "basis": correction["rows"][0]["basis"],
                       "decisionSha256": variant["routingSha256"], "eligible": gate["eligible"], "blocked": gate["blocked"]})
    if (set(original["eligible"]) != {"registry", "detector", "control"} or original["blocked"]
            or set(trials[0]["eligible"]) != {"registry", "control"} or set(trials[0]["blocked"]) != {"detector"}
            or trials[1]["eligible"] or set(trials[1]["blocked"]) != set(original["eligible"])
            or "independent control" not in trials[1]["blocked"]["detector"]):
        raise ValueError("withholding a Tika subject failed to isolate its claims or propagate its missing control")
    return {"basis": link(directory / "routing.json"), "plan": link(directory / "plan.json"),
            "handoff": link(directory / "handoff.json"), "originalEligible": original["eligible"],
            "method": "counterfactual admission on the pinned inputs", "trials": trials}


def cursor_audit(pin, source_member, view):
    pair = project_pr.lookup(ROOT, pin["url"], pin["after"], "cursor-audit-1")
    directory = ROOT / project_pr.folder(pair)
    previous = ROOT / source_member["case"]
    scoped = load(previous / "review.json")
    report = project_review.publish(ROOT, pair, view)
    plan = load(directory / "plan.json")
    if (pair["previousReport"] != str((previous / "review.md").relative_to(ROOT))
            or not report["routing"]["auditRequested"] or report["routing"]["decision"] != "focused"
            or report["routing"]["revisions"] != scoped["revisions"]
            or scoped["primaryOutcome"] != "source scope established" or scoped["claims"]):
        raise ValueError("the requested contract audit lost its source-only predecessor or its original revisions")
    oracle = directory / "oracle.py"
    if digest(oracle.read_bytes()) != plan["oracle"]["sha256"]:
        raise ValueError("the independent cursor oracle changed after registration")
    expected = runpy.run_path(str(oracle))["expected"]()
    if ({q["id"] for q in plan["claims"]} != set(expected)
            or any(q["expected"] != {s: expected[q["id"]] for s in report["revisions"]} for q in plan["claims"])):
        raise ValueError("the registered cursor readbacks differ from the finite set oracle")
    attempts = report["attempts"]
    gate = report["environmentAdmission"]
    observed_role = gate["prepared"]["observation"]
    earlier_setup = load(previous.parents[1] / "handoff.json")
    if not any(t["receiptKey"] == observed_role["receiptKey"] and t["jobReceiptSha256"] == observed_role["jobReceiptSha256"]
               for t in earlier_setup["tasks"]):
        raise ValueError("the optional audit did not reuse the original Lucene task receipt")
    member = {"url": pair["url"], "position": 1, "case": str(project_pr.folder(pair))}
    totals = project_assessment.rollup(ROOT, [member, {**member, "position": 2}])
    by_role = {"callerPredictions": Counter(), "independentControls": Counter()}
    for q in totals["questions"]:
        by_role["independentControls" if q["role"] == "Control" else "callerPredictions"][q["verdict"]] += 1
    audit = {"case": member["case"], "review": link(directory / "review.md"), "previousReview": link(previous / "review.md"),
             "registration": link(directory / "plan.json"), "oracle": link(oracle), "manifest": link(directory / "job.manifest.json"),
             "sourceChangedMethods": scoped["changedExecutableMethods"], "primary": report["primaryOutcome"],
             "qualified": {q["id"]: q["verdict"] for q in report["qualifiedQuestions"]},
             "questionCounts": totals["populations"], "strictProductProofs": totals["strictProductProofs"],
             "verdictsByRole": by_role, "reusedSetup": observed_role["receiptKey"], "jobs": totals["assessmentJobs"],
             "attempts": attempts, "remaining": report["limitation"], "readbacks": {}}
    if not attempts or not (source := job_receipt(view, attempts[-1]["job"])):
        return audit
    receipt = source.receipt
    if receipt["status"] != "passed" or receipt.get("fulfillment", {}).get("state") != "fulfilled":
        return audit
    spec = receipt["job"]["spec"]
    if (spec["purpose"] != "test" or spec["workload"] != "generic" or spec["case"] != pair["entry"]
            or set(spec["requires"]) != {"java", "javac"} or gate["blocked"]
            or spec["needs"] != [{"readiness": gate["prepared"]["observation"]["receiptKey"]}]
            or len(totals["questions"]) != len(expected) or any(audit["strictProductProofs"].values())):
        raise ValueError("the optional audit has a different admission, duplicated questions or product proof credit")
    job = attempts[-1]["job"]
    run = directory / "runs" / job
    raw = source.output((run / "observations.json").relative_to(ROOT).as_posix())
    if (raw != (run / "observations.json").read_bytes()
            or project_assessment.original_bytes(ROOT, receipt["sourceCommit"], oracle.relative_to(ROOT)) != oracle.read_bytes()):
        raise ValueError("the audit observations or independent oracle differ from their job originals")
    observations = json.loads(raw)["deployments"]["pins"]["observations"]
    if Counter((r["id"], r["side"]) for r in observations) != Counter((q, s) for q in expected for s in report["revisions"]):
        raise ValueError("the audit did not return one observation for each question on each revision")
    audit.update(observations=link(run / "observations.json"), execution=link(run / "execution.json"),
                 runtime=link(run / "runtime.json"), jdk=gate["prepared"]["observation"]["resolved"]["version"])
    for name in expected:
        audit["readbacks"][name] = {r["side"]: r["outcome"] for r in observations if r["id"] == name}
    audit["matchesOracle"] = all(value == expected[name] for name, sides in audit["readbacks"].items() for value in sides.values())
    if audit["matchesOracle"]:
        audit["twoWindowHistoriesPerRevision"] = sum(int(expected[name]["return"].removeprefix("histories="))
                                                     for name in ("adjacent", "gap"))
    return audit


def main():
    flags = argparse.ArgumentParser(description=__doc__)
    flags.add_argument("--require-settled",action="store_true")
    args = flags.parse_args()
    frozen = load(HERE/"generation.json")
    pins = load(HERE/"pins.json")
    population = (ROOT/"llm-dlc/loops/java-pr-intake-2026-11-30.md").read_text().splitlines()
    submission = next((ROOT/"verification/project-submissions/d62ac972a40c5f8032fa6769504ad8b297c6cb7bb30f18b41875b4a838531a31").glob("*.json"))
    members = load(submission)["members"]
    if [m["url"] for m in members] != population or len(members) != 10 or len(pins) != 11:
        raise ValueError("the original ten positions or the separate held-out case changed")
    first = subprocess.check_output(["git","log","--diff-filter=A","-1","--format=%H","--",str((HERE/"generation.json").relative_to(ROOT))],cwd=ROOT,text=True).strip()
    classifier = project_assessment.original_bytes(ROOT,first,Path("llm-dlc/tools/project_routing.py"))
    if digest(classifier) != frozen["author"]["implementationSha256"]:
        raise ValueError("the isolated author digest differs from the frozen classifier revision")
    if not frozen["author"]["isolated"]:
        raise ValueError("the generation did not use the isolated source classifier")
    view = job_setup.queue_view()
    summary = []
    attempts = {}
    for i, (m,pin,g) in enumerate(zip(members,pins,frozen["positions"]),1):
        directory = ROOT/m["case"]; pair = load(directory/"comparison.json")
        if (m["position"]!=i or pin["url"]!=g["url"] or pair["before"]!=pin["before"] or pair["after"]!=pin["after"]
                or checked(directory,pair)!=g["routing"] or pair["routingSha256"]!=g["routingSha256"]):
            raise ValueError("a replay decision differs from the frozen ordered batch")
        admission = load(directory/"admission.json")
        review = project_review.publish(ROOT,pair,view)
        summary.append({"position":i,"url":pair["url"],"case":str(directory.relative_to(ROOT)),
            "route":g["routing"]["decision"],"subjects":list(dict.fromkeys(r["subject"] for r in g["routing"]["rows"])),
            "firstHandoff":admission,"primary":review["primaryOutcome"],"changedExecutableMethods":review["changedExecutableMethods"],"priorAttempts":len(review["priorAttempts"]),
            "freshMatched":sum(q.get("freshObservation",{}).get("status")=="matched" for q in review["claims"]),
            "freshMeasurements":review["metrics"].get("freshMeasurements",0),"implementationReach":review.get("implementationReach"),
            "attempts":review["attempts"],"review":link(directory/"review.md")})
        for a in review["attempts"]:
            attempts[a["job"]] = a
    totals = project_assessment.rollup(ROOT,members)
    if totals["populations"] != {"original":{"established":43,"open":4},"supplemental":{"established":5,"open":1},
                                 "general":{"open":10}} or totals["priorJobs"] != {"passed":13,"failed":5}:
        raise ValueError("the original populations, open obligations or first attempts did not reopen")
    # The supplied evaluator table is consulted only after the isolated decisions have frozen.
    expected = ["repository-test","documentation","shipped-runtime","shipped-runtime","shipped-runtime",
                "shipped-runtime","published-test-tooling","shipped-runtime","ci-build","shipped-runtime"]
    compared = [r["position"] for r,subject in zip(summary,expected,strict=True) if subject in r["subjects"]]
    if compared != list(range(1,11)):
        raise ValueError("a classified comparison disagrees with the evaluator's primary subject")
    ti = pins[-1]
    tika = project_pr.lookup(ROOT,ti["url"],ti["after"]); tdir=ROOT/project_pr.folder(tika)
    tr = project_review.publish(ROOT,tika,view)
    if checked(tdir,tika)!=frozen["positions"][-1]["routing"]:
        raise ValueError("cold per-PR Tika admission differs from the source-only author packet")
    packaging = project_pr.lookup(ROOT, ti["url"], ti["after"], "packaging-1")
    packaging_dir = ROOT / project_pr.folder(packaging)
    packaged_review = project_review.publish(ROOT, packaging, view)
    packaged_test = packaged_review["bytecodeInspection"]
    second = load(HERE / "packaging-generation.json")
    if (not second["author"]["isolated"] or len(second["positions"]) != len(frozen["positions"])
            or any((a["position"], a["url"], a["revisions"]) != (b["position"], b["url"], b["revisions"])
                   or b["routingSha256"] != routing_digest(b["routing"])
                   for a, b in zip(frozen["positions"], second["positions"]))
            or [p["routingSha256"] for p in frozen["positions"][:-1]] != [p["routingSha256"] for p in second["positions"][:-1]]
            or second["positions"][-1]["routing"] != checked(packaging_dir, packaging)):
        raise ValueError("the packaging reassessment lost an input, changed an original routing decision or selected different Tika bytes")
    if (packaged_review["revisions"] != tr["revisions"] or len(packaged_review["claims"]) != 3
            or any(q["verdict"] != "established" or q["subject"] == "unknown" for q in packaged_review["claims"])):
        raise ValueError("the new Tika packaging assessment lost the original registry, detector or control")
    controls = artifact("pr-intake-routing-controls","admission",view)
    positive = artifact("pr-intake-routing-controls","whole-monitor",view)
    negative = ROOT/"examples/343-synchronized-map-reservations/records/monitor-histories/reservations-split/result.json"
    old = load(negative)
    if old["status"]!="refuted" or not old["jvmReplays"]:
        raise ValueError("the retained split-monitor calibration lacks its original replay")
    firsts = {r["id"]:r["firstOperation"] for r in totals["questions"] if r["case"]==summary[3]["case"]
              and r["population"]=="original" and r["verdict"]=="open"}
    if set(firsts)!={"q1","q4","q5","q6"}:
        raise ValueError("the Kafka obligations or their first blockers changed")
    setup_receipts = set()
    for m in members:
        case = ROOT/m["case"]; cfg = case/"observation-request.json"
        if cfg.is_file():
            request = load(cfg); prior = load(ROOT/request["original"]/"handoff.json")
            setup_receipts.update(t["receiptKey"] for t in prior["tasks"] if t["task"]==request["task"])
    source_only = [r for r in summary if r["route"] == "scope"]
    costs = {"reusedSetupTaskReceipts":sorted(setup_receipts),
             "skippedUpstreamBuildsAtSourceDispositions":sum(r["firstHandoff"]["newSetupTasks"] == 0 for r in source_only),
             "freshCallerAttempts":len(attempts),"retryCount":len(attempts)-sum(bool(r["attempts"]) for r in summary),
             "originalGenerations":len(members),"sourceCompletions":len(source_only),
             "upstreamBuildsAdmittedForOriginals":0,"priorEvidenceHandoffs":len(members),
             "freshCallerAdmissions":sum(bool(r["attempts"]) for r in summary),"freshCallerStates":dict(Counter(a.get("status","pending") for a in attempts.values())),
             "freshCallerWallSeconds":sum(a.get("wallSeconds") or 0 for a in attempts.values()),
             "historicalProofJobs":totals["priorJobs"],"tikaAttempts":[{k:a.get(k) for k in ("job","status","blocker","previousRegistration","operationalStops","wallSeconds")}
                                                                        for a in tr["attempts"]]}
    crosswalk = []
    for q in totals.pop("questions"):
        status=("still open" if q["verdict"]=="open" else "rerun" if q.get("freshObservation",{}).get("status")=="matched"
                else "retained")
        crosswalk.append({**q,"disposition":status,
                          "beforeReview":str(Path(q["case"]).parents[1]/"review.json"),
                          "afterReview":str(Path(q["case"])/"review.json")})
    setup_request = load(ROOT/"verification/setups/java-pr-intake-2026-11-30/request.json")
    routed = job_setup.routed_tasks({**setup_request,"routingIndex":{
        "path":str((HERE/"generation.json").relative_to(ROOT)),"sha256":digest((HERE/"generation.json").read_bytes())}})
    setup_choices = []
    for case in setup_request["cases"]:
        for task in case.get("tasks",[]):
            chosen_task = dict(task)
            decision = routed[(case["pullRequest"],case["revisions"]["parent"],case["revisions"]["fix"])]
            if decision["decision"] == "focused" and task["name"] in ("caller-runtime","workflow-documents"):
                chosen_task["routingSubject"] = next(row["id"] for row in decision["rows"] if row["decision"] == "focused")
            why = job_setup.routing_stop(routed,case,chosen_task)
            setup_choices.append({"case":case["case"],"task":task["name"],"admitted":why is None,"firstBlocker":why})
    result = {"schema":"pr-intake-routing-study/v1","baseline":"3689459c9cf0cb66ce599ec590be3684b799155b",
              "submission":str(submission.relative_to(ROOT)),"generation":"generation.json","author":frozen["author"],
              "classifierCommit":first,"aggregateSetupPlannerReplay":setup_choices,"assistance":"The implementation author read the brief and its evaluator. The isolated classifier received pinned source and packaging only. Subsequent reassessment explicitly reused the prior plans and collector receipts.",
              "originals":summary,"accounting":totals,"crosswalk":crosswalk,"operatingCost":costs,
              "kafkaOpen":firsts,"tika":{"url":ti["url"],"review":link(tdir/"review.md"),"primary":tr.get("primaryOutcome"),
              "claims":tr.get("qualifiedQuestions",[]),"attempts":tr["attempts"]},"controls":controls,
              "calibration":{"positive":positive,"negative":{"status":old["status"],"source":"retained original replay",
              "receipt":link(negative),"sha256":digest(negative.read_bytes()),"scope":old["scope"]}}}
    # Exact compiler and test launchers are separate roles in the original Maven setup.
    guava = ROOT/members[5]["case"]
    env_req = load(guava/"observation-request.json")
    original_pair = project_pr.lookup(ROOT,pins[5]["url"],pins[5]["after"])
    original_dir = ROOT/project_pr.folder(original_pair)
    original_handover = load(original_dir/"handoff.json")
    roles = {"observation":env_req["environments"]["observation"]}
    matched_setup = project_environment.runtime_setup(ROOT,original_pair,original_pair["setup"],roles["observation"])
    if not matched_setup or matched_setup["request"] != original_handover["setup"]["request"]:
        raise ValueError("the exact observation JDK was not found in the prepared setup records")
    original_handover["roleHandoffs"] = {}
    for name, tool_id, version in (("compile","tool:jdk-25","25.0.5+8-LTS"),("upstream-test","tool:jdk-17","17.0.21+9")):
        roles[name] = {"setup":original_pair["setup"],"jdkId":tool_id,"version":version,"match":"exact","task":"landed-tests"}
        original_handover["roleHandoffs"][name] = handoff(ROOT,original_pair,view,role_source=original_pair["setup"],jdk_id=tool_id)
    result["guavaToolchainRoles"] = {"qualified":project_environment.qualify(ROOT,original_pair,{"environments":roles},original_handover),
        "compilerRequestedByProject":"27","compilerSubstitution":"the original build used the setup's documented Java 25 substitution",
        "checkerSemantics":next(q["formal"] for q in crosswalk if q["case"]==members[5]["case"] and q["id"]=="bounded-chains"),
        "setupRecord":link(ROOT/"verification/setups/java-pr-intake-2026-11-30/setup-record.md")}
    result["newAttributionObservations"] = []
    for position, ident, limitation in (
            (8,"android-sized-factory","The general Android-runtime and memory obligations remain open."),
            (3,"farmhash-selected-reader","Dispatch from this public caller to the endian-specific fallback remains open.")):
        case = summary[position-1]
        directory = ROOT/case["case"]
        reached = case["implementationReach"]
        prior_case = directory.parents[1]
        prior_q = next(q for q in load(prior_case/"review.json")["claims"] if q["id"]=="q1")
        if reached:
            result["newAttributionObservations"].append({"id":ident,"role":"finite implementation attribution",
                "url":case["url"],"scope":"the registered original caller on its positive input and unchanged control",
                "before":"the existing output observation did not identify the executed method",
                "beforeReceipt":link(prior_case/prior_q["sides"]["fix"]["receipt"]),
                "registration":link(directory/"observation-request.json"),"afterReceipt":link(directory/reached["receipt"]),
                "observed":{side:[{"args":v["args"],"methods":sorted({h["method"] for h in v["entries"]})}
                                   for v in samples] for side,samples in reached["sides"].items()},
                "qualification":"matching plain and traced return values with original class and JAR identity",
                "remaining":limitation})
    result["tika"]["packagingReassessment"] = {"sourceGeneration":"packaging-generation.json",
        "assistance":"This follow-up used the earlier Tika review and pinned POM to design the archive consumer. The classifier ran in the isolated source view.",
        "review": link(packaging_dir / "review.md"),
        "previousReview": link(tdir / "review.md"), "routing": link(packaging_dir / "routing.json"),
        "admission": link(packaging_dir / "admission.json"),
        "firstStop": link(packaging_dir / packaged_review["firstPublicationStop"]["receipt"]),
        "inspection": packaged_test}
    result["tika"]["parserReassessment"] = parser_assessment(ti, packaging_dir, view)
    result["controls"]["pinnedRuntime"] = runtime_controls(tdir, tr, view)
    result["controls"]["mixedSubjects"] = mixed_subject_controls(tdir)
    audit = result["luceneContractAudit"] = cursor_audit(pins[1], members[1], view)
    costs["optionalContractAuditJobs"] = audit["attempts"]
    cold = result["guavaColdStartReassessment"] = cold_assessment(pins[5], members, view)
    costs["coldTargetAttempts"] = cold["inspection"]["attempts"]
    cross = next(q for q in crosswalk if q["case"] == members[5]["case"] and q["id"] == "bounded-chains")
    cross["reassessment"] = {"review": cold["review"], "currentVerdict": cold["currentVerdict"],
                             "pairedFormal": bool(cold["inspection"].get("pairedFormal"))}
    protocol = result["kafkaProtocolReassessment"] = protocol_assessment(pins[3], members[3], view)
    costs["protocolModelJobs"] = protocol["model"]["attempts"]
    selected = list(members)
    for position, reassessment in ((3, protocol), (5, cold)):
        selected[position] = {**members[position], "case": reassessment["case"]}
    current = project_assessment.rollup(ROOT, selected)
    result["currentAssessmentRollup"] = {"members": selected, **{k: current[k] for k in
        ("received", "classified", "scopedOutOfRuntimeProof", "unresolvedOrBlocked", "primaryOutcomes",
         "populations", "strictProductProofs", "protocolModelVerdicts")}}
    if (current["received"] != 10 or current["populations"] != cold["currentPopulations"]
            or current["strictProductProofs"] != cold["currentStrictProductProofs"]
            or current["protocolModelVerdicts"] != protocol["modelVerdicts"]):
        raise ValueError("the two latest assessments changed another population or double-counted a model or proof")
    for q in crosswalk:
        if q["case"] == members[3]["case"] and q["id"] in protocol["model"]["parentQuestions"]:
            q["protocolModel"] = {"review": protocol["review"], "modelVerdict": protocol["model"]["status"],
                                  "implementationVerdict": q["verdict"]}
    if packaged_test.get("receipt"):
        measurements = load(packaging_dir / packaged_test["receipt"])
        result["tika"]["packagingReassessment"]["observed"] = {
            side: {k: row[k] for k in ("testArchive", "testArchiveSha256", "classSha256", "methods", "mainContainsTester")}
            for side, row in measurements["sides"].items()}
    inspections = totals["additionalInspections"]
    inspection_attempts = {a["job"]:a for item in inspections for a in item["attempts"]}
    startup = next((i for i in inspections if i["method"] == "strict bytecode after observed initialization"), {})
    startup_jobs = {a["job"] for a in startup.get("attempts", [])}
    costs["bytecodeInspectionAttempts"] = len(inspection_attempts.keys() - startup_jobs)
    costs["bytecodeInspectionWallSeconds"] = sum(a.get("wallSeconds") or 0 for j, a in inspection_attempts.items() if j not in startup_jobs)
    costs["conditionalStartupAttempts"] = len(startup_jobs)
    costs["conditionalStartupWallSeconds"] = sum(inspection_attempts[j].get("wallSeconds") or 0 for j in startup_jobs)
    costs["heldOutPackagingAttempts"] = packaged_test["attempts"]
    costs["heldOutParserAttempts"] = result["tika"]["parserReassessment"]["attempts"]
    linked_trials = totals.get("linkedCallerAttempts", [])
    costs["linkedCallerAttempts"] = len(linked_trials)
    costs["linkedCallerWallSeconds"] = sum(a.get("wallSeconds") or 0 for a in linked_trials)
    costs["linkedCallerStates"] = dict(Counter(a.get("status", a["state"]) for a in linked_trials))
    result["linkedCallerEvidence"] = [{
        "id": q["id"], "case": q["case"], "originalQuestions": q["parentQuestions"],
        "before": link(ROOT / q["case"] / "plan.json"), "registration": link(ROOT / q["case"] / q["registration"]),
        "receipt": link(ROOT / q["case"] / q["receipt"]) if q["receipt"] else None,
        "population": q["role"], "verdict": q["verdict"], "values": q["observed"], "firstOperation": q["firstOperation"]
    } for q in totals.get("linkedCallerQuestions", [])]
    for check in inspections:
        if not check.get("receipt"):
            continue
        receipt = load(ROOT / check["case"] / check["receipt"])
        if check["method"] == "bounded class-file inspection":
            request = load(ROOT / check["case"] / check["registration"])
            lengths = range(request["lengthMin"], request["lengthMax"] + 1)
            complete = sum(max(0, length - 7) for length in lengths)
            expected_counts = {"word-read":complete, "range-error":sum(length + 1 for length in lengths) - complete}
            if (not receipt["methods"] or any(m["cases"] != expected_counts for m in receipt["methods"])
                    or any(m["rangeErrorBlock"] >= m["wordReadBlock"] or m["wordReadBlock"] >= m["nativeCallSite"]
                           for m in receipt["methods"])):
                raise ValueError("the registered guard domain or native boundary differs from the measured class file")
            check["casesPerMethod"] = expected_counts
            check["inspectedMethods"] = len(receipt["methods"])
    if args.require_settled:
        controls_by_kind = Counter(r["verdict"] for r in result["controls"]["pinnedRuntime"]["checks"])
        if controls_by_kind != {"withheld": 1, "matched": 1}:
            raise SystemExit("The first Tika runtime and its corrected launch must exercise both sides of the manifest check.")
        if (audit["primary"] != "covered" or audit["questionCounts"] != {"new": {"established": 4}}
                or set(audit["readbacks"]) != {"adjacent", "gap", "sparse", "control"}
                or not audit.get("matchesOracle") or audit["verdictsByRole"] != {
                    "callerPredictions": {"established": 3}, "independentControls": {"established": 1}}):
            raise SystemExit("The optional Lucene audit still needs matching original observations and its independent control.")
        model = protocol["model"]
        if (model["status"] != "established" or not model.get("states") or model["remaining"] != 0
                or model.get("originalReadbacks", {}).get("status") != "matched"
                or len(model["originalReadbacks"]["readbacks"]) != 6
                or set(protocol["openImplementationQuestions"]) != {"q1", "q4", "q5", "q6"}):
            raise SystemExit("The bounded protocol graph, original snapshot comparison or wider Kafka obligations need review.")
        retry = cold["inspection"]
        if (not retry.get("receipt") or set(retry.get("targetResults", {})) != {"parent", "fix"}
                or not retry.get("controlsReceipt") or (not retry["pairedFormal"] and not retry.get("firstOperation"))):
            raise SystemExit("The cold targets still need their receipts and independent controls or first checker stop.")
        parser = result["tika"]["parserReassessment"]
        def questions_for(index, filename):
            subject, = (s for s in index["subjects"] if any(Path(p).name == filename for p in s["paths"]))
            return {q["id"] for q in subject["evidence"]}
        if (parser["subjectEvidence"]["unattributed"] or parser["previousSubjectEvidence"]["unattributed"]
                or questions_for(parser["previousSubjectEvidence"], "OPCPackageDetector.java") != {"detector"}
                or questions_for(parser["previousSubjectEvidence"], "ZipParser.java")
                or questions_for(parser["previousSubjectEvidence"], "MimeTypesReaderTest.java") != {"published-registry-test"}
                or questions_for(parser["subjectEvidence"], "ZipParser.java") != {q["id"] for q in parser["qualifiedQuestions"]}):
            raise SystemExit("The two runtime subjects or the attached test archive lost their independent evidence.")
        if (not parser.get("execution") or parser["primary"] != "covered"
                or {q["id"]: q["verdict"] for q in parser["qualifiedQuestions"]} != {
                    "detected":"established", "legacy":"established", "canonical":"established",
                    "untyped":"established", "advertised-base-types":"open"}):
            raise SystemExit("The original parser observations or the independent control still need qualification.")
        active = [r for r in summary if r["attempts"]]
        right_jdk = ((controls["latest"] or {}).get("result") or {}).get("wrongObservationJdk",{})
        if (len(active)!=7 or sum(r["freshMatched"] for r in active) != 36
                or any(r["attempts"][-1].get("status")!="passed" or r["freshMatched"] != r["freshMeasurements"] for r in active)
                or right_jdk.get("presented") != "17.0.21+9" or not positive["latest"] or tr.get("primaryOutcome")!="covered"
                or packaged_test["status"] != "established"
                or {r["id"]:r["status"] for r in inspections if r is not startup} != {"landed-word-read-guard":"established",
                                                                  "disconnect-monitor-admission":"unsupported"}):
            raise SystemExit("The current measurement jobs or registered controls still require attention.")
        expected = {"genuine-leave-last", "genuine-leave-with-peer", "genuine-leave-control",
                    "bootstrap-lookup-outcome", "bootstrap-image-control"}
        if ({q["id"] for q in result["linkedCallerEvidence"]} != expected
                or any(q["verdict"] not in ("established", "refuted") or not q["receipt"] or
                       set(q["values"]) != {"parent", "fix"} for q in result["linkedCallerEvidence"])):
            raise SystemExit("The linked original-JVM questions or controls remain open.")
        if (startup.get("status") not in ("established", "open") or not startup.get("receipt")
                or (startup["status"] == "open" and not startup.get("firstOperation"))):
            raise SystemExit("The startup-conditioned target still needs its original receipt or first checker stop.")
    write(HERE/"results.json",result)
    render(result)
    print(json.dumps({"originals":len(members),"historical":totals["populations"],"current":current["populations"],
                      "strictProductProofs":current["strictProductProofs"],"protocolModels":current["protocolModelVerdicts"],
                      "luceneContractAudit":audit["verdictsByRole"],
                      "fresh":costs["freshCallerStates"],
                      "matched":sum(r["freshMatched"] for r in summary),"tika":tr.get("primaryOutcome"),
                      "inspections":{i["id"]:i["status"] for i in inspections},
                      "controls":bool(controls["latest"]),"positiveCalibration":bool(positive["latest"])}))


def render(data):
    repo = ROOT/"llm-dlc/loops"
    page = repo/"in-the-loop-pr-intake-classification-and-proof-routing-brief-results.md"
    def href(path):
        return os.path.relpath((HERE/path).resolve(),repo)
    costs = data["operatingCost"]
    lines = ["# PR intake classification and evidence routing", ""]
    cold = data["guavaColdStartReassessment"]
    protocol = data["kafkaProtocolReassessment"]
    if cold["inspection"].get("pairedFormal") and protocol["model"]["status"] == "established":
        lines += ["On both revisions of Guava #8921, `getRootCause` returns the identical terminal exception for "
                  "acyclic cause chains of depth 0–8 from cold startup on Temurin 17.0.10+7. "
                  f"The Kafka #24425 protocol model preserves session ownership and partition counts in all "
                  f"{protocol['model']['distinct']} reachable states. Four questions about the Java implementation remain open. "
                  f"[Guava proof]({href(cold['review'])}) · [Kafka model]({href(protocol['review'])})", ""]
    lines += ["## Product behavior","",
           "The watcher classifies the original Git trees before admitting work. An explained source disposition can publish with zero behavioral claims. A module that attaches a Maven test JAR can route its test classes and resources to a focused consumer check. Admission checks the role-specific JDK and artifact identity.","",
           "A reassessment can recover a missing caller or plan from the selected commit and requalify each claim on its own subject. A blocked input keeps its first stop while the other positions proceed. The review distinguishes finite observations, artifact checks, method eligibility and strict proofs on each side.","",
           "A new case-owned caller can now test a narrower question on the original deployments. The publisher checks both side predictions against an independent control. A strict retry can also bind an original initializer to two matching JVM captures. Its receipt and counts retain the startup premise.","",
           "If a strict claim requires a different JDK, the planner can send eligible caller histories to a Java test job. The review shows which claim was withheld and links the decision on each revision. The batch report lists questions and receipt links under the changed files they were registered to check.","",
           "Admission now checks the public runtime manifest and the artifacts required on each launch path. A question also needs a qualified subject and an eligible independent control. Earlier proof receipts keep their historical status when a new assessment cannot bind them to a changed artifact.", "",
           "## Original ten comparisons","",f"All ten original input positions are accounted for. The classifier ran without the checkout or network. The subsequent reassessment explicitly reused the November plans after freezing the decisions. {costs['sourceCompletions']} source dispositions finished without an upstream build or proof job.","",
           "| PR | Changed subjects | Primary outcome | Fresh matching histories |","|---|---|---|---:|"]
    for r in data["originals"]:
        org,repo_name,_,number=r["url"].rsplit("/",3)
        lines.append(f"| [{repo_name} #{number}]({href(r['review'])}) | {', '.join(r['subjects'])} | {r['primary']} | {r['freshMatched']} |")
    lines += ["", "Seventeen of the 43 established original predictions concern the repository test, documented contract, published test library or CI configuration. The remaining 26 concern finite product behavior.", "", "Of 47 original questions, 43 were established on their registered finite histories and four remain open. Of six additional questions, five were established and one remains open. Each of the ten general obligations stays open. The historical strict product-proof count is one landed side, zero parent sides and zero paired proofs.","",
              f"The seven caller jobs matched {sum(r['freshMatched'] for r in data['originals'])} registered histories, including their unchanged controls. Across {costs['freshCallerAttempts']} attempts, {costs['freshCallerStates'].get('failed',0)} failed. Their summed measured execution time was {costs['freshCallerWallSeconds']:.1f} seconds. The original 18 attempts include five historical failures.","",
              "Kafka #24425 retains four open questions about replacement ownership, intermediate partition accounting during replacement, exceptional notification and generation-bound record ownership. The original recorder covered completed operations. The concurrent replacement objective remains incomplete.",""]
    for check in data["accounting"]["additionalInspections"]:
        if not check.get("receipt"):
            continue
        receipt = os.path.relpath(ROOT / check["case"] / check["receipt"], repo)
        if check["method"] == "monitor eligibility":
            lines += ["The monitor explorer checked the original disconnect callback on both Kafka revisions. Its "
                      "one-argument, void entry falls outside both supported models. The same-revision cache size method "
                      "passed the counter entry gate. Schedule exploration stopped before the first transition. "
                      f"[Admission and control on both revisions]({receipt})", ""]
        if check["method"] == "bounded class-file inspection":
            counts = check["casesPerMethod"]
            lines += [f"Guava #8922 now has a landed class-file result for both endian-specific fallback readers. "
                      f"On each, {counts['range-error']} short tails took the range-error branch and "
                      f"{counts['word-read']} complete words took the branch containing the native read. "
                      "The check enumerated array lengths 0–16 and positions from zero through the array length. "
                      f"Public dispatch to the fallback remains open. [Original class files and branch counts]({receipt})", ""]
    guava = {r["url"].rsplit("/",1)[-1]:r for r in data["originals"]}
    for number, title in (("8920","Android multimap factory"),("8922","FarmHash word reader")):
        rec = guava[number]
        lines += [f"**Guava #{number} — {title}.**", ""]
        if reach := rec["implementationReach"]:
            for side, samples in reach["sides"].items():
                entries = sorted({h["method"].split("#")[0].rsplit("/",1)[-1]+"#"+h["method"].split("#")[1].split("(")[0]
                                  for sample in samples for h in sample["entries"]})
                lines.append(f"- {side} · "+(", ".join(f"`{e}`" for e in entries) or "no original method entry observed")+".")
        else:
            lines.append("The method-entry observation remains open.")
        lines.append("")
    lines += ["The FarmHash samples use valid public inputs. The VarHandle reader was selected on the recorded JVM. "
              "The Android artifact ran on a JVM. Its caller records insertion order and builder reuse; Android-device execution and memory savings remain unmeasured.","",
              "Guava #8921 independently separates lookup timing from terminal identity. On the exact 17.0.10+7 JVM, the lookup moves from the first root-cause call to the first lazy-stack call. "
              "The original strict receipt establishes identity on landed code for zero through eight enclosing exceptions. The November parent check stopped at the three-argument Class.forName in Throwables.getJla.",""]
    lines += ["## New observations inside the original calls", "",
              "Each child ran on the same two deployments as its wider question. Its registration identifies the inputs, expected values, falsifier and independent control.", ""]
    for q in data["accounting"].get("linkedCallerQuestions", []):
        parent_ids = ", ".join(q["parentQuestions"]) or "independent control"
        lines += [f"**{q['id']} · {q['verdict']}** ({parent_ids}). {q['statement']}" if q["verdict"] == "established"
                  else f"**{q['id']} · {q['verdict']}** ({parent_ids}). Registered prediction · {q['statement']}", ""]
        if q["receipt"]:
            lines += [f"[Both original JVM observations]({os.path.relpath(ROOT / q['case'] / q['receipt'], repo)})", ""]
        if q["firstOperation"]:
            lines += [f"First stop — {q['firstOperation']}.", ""]
    lines += [f"The linked callers used {costs['linkedCallerAttempts']} job attempts and "
              f"{costs['linkedCallerWallSeconds']:.1f} seconds of measured execution time. "
              "These observations have their own question and control counts in the result index.", ""]
    audit = data["luceneContractAudit"]
    lines += ["## Lucene #16982 optional contract audit", "",
              "The default review finished from the five Javadoc lines and the pinned blobs. The separately requested audit "
              "uses the original default bulk scorer, a retained iterator and an independent set-based oracle. "
              f"[Default disposition]({href(audit['previousReview'])}) · [Audit registration]({href(audit['registration'])}) · "
              f"[Oracle]({href(audit['oracle'])})", ""]
    if audit.get("matchesOracle") and audit["primary"] == "covered":
        counts = {name: audit["readbacks"][name]["fix"]["return"].split("=")[1] for name in ("adjacent", "gap")}
        lines += [f"On each revision, all {int(counts['adjacent']):,} adjacent-window histories and {int(counts['gap']):,} "
                  "histories with a gap matched the predicted documents, continuations, iterator positions and scorer requests. "
                  "Each used one of the 16 candidate sets and 16 acceptance masks over document IDs 0–3. When a further match exists, "
                  "the public contract permits a continuation between the window end and that match. The audit records the default scorer’s exact return.", "",
                  "In one of the adjacent histories, the candidates were 0, 2 and 3 and only 0 and 3 were accepted. The first window collected 0 and left the cursor at 2. "
                  "The second began at 2, collected 3 and exhausted that iterator. On fresh inputs the independent control "
                  "returned documents 1 and 3 through both direct iteration and one unfiltered window. "
                  f"[Original JVM readbacks]({href(audit['observations'])}) · [Executed classpath]({href(audit['runtime'])})", "",
                  f"The opt-in run used the existing Lucene setup on Temurin {audit['jdk']}. Its three caller questions and "
                  f"one control count as finite contract-audit results. The current job took {audit['attempts'][-1]['wallSeconds']:.1f} seconds. "
                  f"{audit['remaining']} [Per-PR audit]({href(audit['review'])})", ""]
    else:
        lines += [f"The optional audit’s primary status is {audit['primary']}. [Current review]({href(audit['review'])})", ""]
    model = protocol["model"]
    base = ROOT / protocol["case"]
    lines += ["## Kafka session ownership and accounting model", "", model["domain"], "",
              f"The earlier monitor checker stopped at the callback entry. The protocol assessment checks the registered "
              f"atomic transitions. [Earlier monitor receipt]({href(protocol['previousMonitorReceipt'])}) · "
              f"[Model registration]({href(protocol['registration'])})", ""]
    if model["status"] == "established":
        lines += [f"TLC checked {len(model['invariants'])} invariants across {model['distinct']} distinct states "
                  f"({model['generated']} generated, zero left on the queue). All {len(model['stateChecks'])} registered state checks "
                  "were reached, including a refresh during delivery and a retry after a failed notification. "
                  f"[Complete state dump]({os.path.relpath(base / model['states'], repo)}) · "
                  f"[TLC output]({os.path.relpath(base / model['output'], repo)})", ""]
        lines += [f"The state counts also matched all {protocol['stateCountControl']['matchedCohorts']} independently registered "
                  "combinations of peer presence, unknown read, notification phase and attempt number. "
                  f"[Expected populations]({os.path.relpath(base / 'model-readbacks.json', repo)})", ""]
    if (readbacks := model.get("originalReadbacks", {})).get("status") == "matched":
        lines += [f"On each original revision, {len(readbacks['readbacks'])} ordinary partition-count snapshots matched the model. "
                  "These cover a last departure, a departure with a distinct peer and an unknown connection. "
                  f"[Original JVM observations]({os.path.relpath(base / readbacks['receipt'], repo)})", ""]
    finished = [a for a in model["attempts"] if a.get("wallSeconds") is not None]
    if finished:
        lines += [f"The {len(finished)} recorded job attempts took {sum(a['wallSeconds'] for a in finished):.1f} seconds of measured execution time.", ""]
    for attempt in model["attempts"]:
        if attempt.get("firstBlocker") and attempt.get("receipt"):
            lines += [attempt["firstBlocker"] + f" [First attempt]({os.path.relpath(base / attempt['receipt'], repo)})", ""]
    lines += [model["limitation"] + f" [Kafka model review]({href(protocol['review'])})", ""]
    for check in data["accounting"]["additionalInspections"]:
        if check["method"] != "strict bytecode after observed initialization" or not check.get("receipt"):
            continue
        base = ROOT / check["case"]
        lines += ["## Guava parent identity after observed initialization", ""]
        if check["status"] == "established":
            lines += [f"The native checker established terminal identity at depths 0–8 on parent {check['jdk']} "
                      f"under the recorded initializer state. A second JVM capture matched the state and original class bytes, "
                      f"and all {check['originalJvmControls']} independent original-JVM controls passed. "
                      f"[Strict target receipt]({os.path.relpath(base / check['targetReceipt'], repo)})", ""]
        else:
            for side, stops in check.get("firstOperation", {}).items():
                lines += [f"The {side} target remains open. " + ". ".join(f"{op} — {why}" for op, why in stops.items()) + ".", ""]
        lines += ["This target has an explicit initializer-state premise. The original cold-start parent stop and "
                  "landed proof stay in the historical totals. "
                  f"[First capture]({os.path.relpath(base / check['capture'], repo)}) · "
                  f"[Original parent stop]({os.path.relpath(base / check['priorReceipt'], repo)})", ""]
    check = cold["inspection"]
    base = ROOT / cold["case"]
    lines += ["## Guava identity from cold application startup", "",
              "The reassessment reruns the frozen parent and landed tasks on Temurin 17.0.10+7. Both start at the original "
              "caller with zero through eight enclosing exceptions. The JVM driver and oracle are unchanged. "
              f"[Registration and falsifier]({href(cold['registration'])}) · [Per-PR review]({href(cold['review'])})", ""]
    if check.get("targetResults"):
        lines += ["| Revision | Earlier cold target | New strict result | Original JVM inputs |", "|---|---|---|---:|"]
        for side, row in check["targetResults"].items():
            lines.append(f"| {side} | [Earlier receipt]({os.path.relpath(base / check['priorReceipts'][side], repo)}) | "
                         f"[{row['status']}]({os.path.relpath(base / row['receipt'], repo)}) | {row['observations']} |")
        lines += ["", "The native checker qualifies an absent class by reading the selected module index under a clean "
                  "bootstrap search. An independent JVM checks an application-only class, the bootstrap definition of String "
                  "and the image-wide absence of the requested name. "
                  f"[Image and model controls]({os.path.relpath(base / check['controlsReceipt'], repo)})", ""]
        if check["pairedFormal"]:
            lines += ["Both revisions establish the same terminal-reference predicate from cold application startup. "
                      "The current ten-comparison rollup counts one paired strict product proof. "
                      "All six supplemental questions now have a result on their registered domains. The four original Kafka "
                      "questions and ten general obligations remain open.", ""]
            for step in cold["measuredSteps"]:
                lines.append(f"- {step['name']} · {step['wallSeconds']:.1f} seconds.")
            lines.append("")
        else:
            for side, stops in check["firstOperation"].items():
                lines += [f"The {side} target remains open. " + ". ".join(stops.values()) + ".", ""]
    t=data["tika"]
    lines += ["## Held-out mixed change and controls","",f"Tika #3543 has primary status **{t['primary']}** for its original registry and detector questions. Its first caller reads the packaged MIME registry, calls OPCPackageDetector on the original 3MF fixture, and checks an independent ZIP control. "
              f"[Tika review]({href(t['review'])})","",
              "Tika’s former 3MF name resolves to itself on the parent and to model/3mf on the landed revision. Both resolved types have application/zip as their supertype. "
              "Direct OPC container detection returned the corresponding name on both pins. The first caller lacked commons-secure-xml; its receipt and the corrected classpath are retained.","",
              ("Tika’s core POM also attaches a test JAR. A separate downstream JVM found the annotated 3MF test only in the landed test archive. "
               "It found the unchanged comment test on both revisions. The archive consumer checked the defining JAR and the separate main artifact. "
               if t["packagingReassessment"]["inspection"]["status"] == "established" else
               "A separate assessment follows the test JAR attached by Tika’s core POM. ") +
              f"[Packaging reassessment]({href(t['packagingReassessment']['review'])})", ""]
    lines += ["The publisher checked the earlier and corrected classpaths against the detector plan’s frozen runtime manifest.", ""]
    for check in data["controls"]["pinnedRuntime"]["checks"]:
        missing = sorted({Path(p).name for paths in check["missingFromClasspath"].values() for p in paths})
        description = ("The earlier runtime was withheld because both classpaths lacked " + ", ".join(missing) + "."
                       if missing else "The repaired runtime matched both ordered classpaths and their providers.")
        lines.append(f"- {description} [Collector runtime]({href(check['receipt'])})")
    lines.append("")
    mixed = data["controls"]["mixedSubjects"]
    lines += ["Two counterfactual admission checks reused the original Tika plan and setup. With the detector subject "
              "unresolved, the registry and its control stayed eligible. With the registry subject unresolved, the detector "
              "also stopped because its independent control reads that registry. "
              f"[Registered subjects]({href(mixed['basis'])}) · [Decisions and first blockers]({href('results.json')})", ""]
    parser = t["parserReassessment"]
    lines += ["### Tika container metadata after parsing", "",
              "A fresh assessment runs ZipParser directly on the same 3MF fixture. A recording extractor reads the names "
              "of embedded entries. The independent control starts with empty metadata and compares those names with the original archive directory. "
              f"[Earlier detector receipt]({href(parser['beforeReceipt'])}) · [Registered parser histories]({href(parser['registration'])})", ""]
    if executed := parser.get("execution"):
        lines += ["| Type supplied to ZipParser | Parent metadata | Landed metadata | Verdict |", "|---|---|---|---|"]
        inputs = {"detected": "OPC detector return", "legacy": "Former 3MF name", "canonical": "`model/3mf`", "untyped": "Unset (control)"}
        for row in parser["qualifiedQuestions"]:
            if row["id"] not in parser["admission"]["eligible"]:
                continue
            cells = [inputs[row["id"]]]
            for side in ("parent", "fix"):
                observed = row["sides"][side].get("observed", {})
                cells.append(observed.get("return", observed.get("throws", "unmeasured")).split("|", 1)[0])
            lines.append("| " + " | ".join([*cells, row["verdict"]]) + " |")
        if all(q["verdict"] == "established" for q in parser["qualifiedQuestions"] if q["id"] in inputs):
            lines += ["", "All eight invocations reported `3D/3dmodel.model`, `[Content_Types].xml` and `_rels/.rels`. "
                      "The names matched the independent ZIP directory each time, and the container exception field stayed empty."]
        lines += ["", f"The test job ran on Temurin 17.0.21+9 in {executed['wallSeconds']:.1f} seconds. "
                  "Its separate strict claim requested 17.0.10+7 as an admission control. The two withheld sides retain their JDK mismatch. "
                  f"[Collector-backed execution]({href(executed['receipt'])}) · [Original JVM readbacks]({href(executed['observations'])})", ""]
    lines += [parser["remaining"] + f" [Parser reassessment]({href(parser['review'])})", "",
              "The wrong-flavor control uses the original JRE artifact on the Android case’s landed revision. Its public call returns [1], and admission rejects the artifact digest. "
              "The exact-runtime control records the specific JDK substitution in its receipt. Kafka q6 has no original generation-bound lease readback to supply.","",
              "Example 343 has its own calibration population. The split-monitor refutation reuses the prior witnessed result. The whole-monitor job checks the original two-thread bound.","",
              "## Reproduce","",f"The first classification used classifier commit `{data['classifierCommit'][:12]}`. "
              "The packaging generation keeps the same eleven pairs and records Tika’s attached test artifact under a new assessment. "
              "The parser assessment uses the same Tika pins and packaging decision. The index reopens the collector receipts for all three assessments.","",
              "```sh","python3 llm-dlc/tools/brief_queue.py classify verification/experiments/pr-intake-routing/pins.json --isolated",
              "python3 llm-dlc/tools/brief_queue.py prove llm-dlc/loops/java-pr-intake-2026-11-30.md --reassess routing-1 --routing-index verification/experiments/pr-intake-routing/generation.json --reuse-from 3689459c9cf0cb66ce599ec590be3684b799155b",
              "python3 llm-dlc/tools/brief_queue.py classify verification/experiments/pr-intake-routing/pins.json --isolated --output verification/experiments/pr-intake-routing/packaging-generation.json",
              "python3 llm-dlc/tools/brief_queue.py prove https://github.com/apache/tika/pull/3543 --revision 5992a150a7fe4f7ee7c04420c70fa4d379095799 --reassess packaging-1 --routing-index verification/experiments/pr-intake-routing/packaging-generation.json --reuse-from 56010b5ded8a0a1531f3b3bdf0ace37b2c22f144",
              "python3 llm-dlc/tools/brief_queue.py prove https://github.com/apache/tika/pull/3543 --revision 5992a150a7fe4f7ee7c04420c70fa4d379095799 --reassess parser-1 --routing-index verification/experiments/pr-intake-routing/packaging-generation.json",
              "python3 llm-dlc/tools/brief_queue.py prove https://github.com/google/guava/pull/8921 --revision 9d7e29c251d8ad9ae0401a5b21f795409661c99c --reassess cold-start-1 --routing-index verification/experiments/pr-intake-routing/generation.json --reuse-from 3689459c9cf0cb66ce599ec590be3684b799155b",
              "python3 llm-dlc/tools/brief_queue.py prove https://github.com/apache/kafka/pull/24425 --revision 23d53d245fbabf46a820258f6c0245e5a047c08d --reassess protocol-1 --routing-index verification/experiments/pr-intake-routing/generation.json --reuse-from 3689459c9cf0cb66ce599ec590be3684b799155b",
              "python3 llm-dlc/tools/brief_queue.py prove https://github.com/apache/lucene/pull/16982 --revision 99cbcf1294cda8651e4eb3ebf611a3a9bdaa0eb6 --reassess cursor-audit-1 --audit",
              "python3 verification/experiments/pr-intake-routing/evaluate.py --require-settled","```","",
              f"[Ordered pins]({href('pins.json')}) · [Frozen decisions]({href('generation.json')}) · [Supplemental job registration]({href('register.py')}) · [Crosswalk, costs and receipts]({href('results.json')})",""]
    manifests = {str(Path(q["registration"]).parents[1]/"jobs.manifest.json") for q in data["linkedCallerEvidence"]}
    manifests.add(parser["manifest"])
    manifests.add(cold["manifest"])
    manifests.add(protocol["manifest"])
    manifests.add(audit["manifest"])
    startup_case = next((r["case"] for r in data["accounting"]["additionalInspections"]
                         if r["method"] == "strict bytecode after observed initialization"), None)
    if startup_case:
        manifests.add(link(ROOT / startup_case / "startup-target.manifest.json"))
    lines += ["Submit a recorded caller or startup check with `python3 jobs/pipeline.py submit --manifest FILE`. "
              "The job identity is stable on repeated submission.", ""]
    for manifest in sorted(manifests):
        path = (HERE / manifest).resolve()
        description = load(path)["title"]
        lines.append(f"- [{description.rstrip('.')}]({href(manifest)})")
    lines.append("")
    page.write_text("\n".join(lines))


if __name__ == "__main__":
    main()
