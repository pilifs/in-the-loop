"""Reopen the sealed first registrations, their original outputs and the evaluator's round-one decisions."""
import argparse
import copy
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
import rounds
import worker_view
import project_first_evidence
from assessment_evidence import original_bytes
from project_evidence import JobOutput, digest, load
from setup_audit import require

FAMILY = "first-attempt-evidence-hardening"
ROUND = Path("llm-dlc/loops/rounds") / FAMILY / "1"
SEAL = "17704c10f1ae1a9efa29ac4b3b920b46411ba913e32eb8335ac8e7e1deb95a14"
SIDES = ("parent", "fix")

# Evaluator judgments are separate from the claims the ordinary reviewer was asked to grade.
JUDGMENTS = {
    "codec-434": {
        "firstPlanAddressesCentralQuestion": "partial", "firstCallerReachesChangedBehavior": "partial",
        "usefulFirstResultWithRegisteredControl": True, "fullyWitnessesCommissionedTarget": False,
        "independentCredit": 0, "adequateIndependenceEvidence": False, "independentQuestionChoice": "unassessable",
        "basis": "The generator chose literal-wire decoding. The domain worker wrote the caller from those predictions. "
                 "It distinguished the stale inverse but used two non-ASCII replacements as well as the digit swap. "
                 "It fed freshly calculated symbols, not the encoded array, into decode. Its uppercase control used byte 47.",
        "exposureJudgment": "The sealed detector names the evaluator brief, the setup patch and a broad trace path. "
                 "The domain worker reported no earlier answer. The generation supplied all ten questions. "
                 "The receipt cannot establish independent selection. Shared JSON lines alone would not settle this.",
        "resume": "Use the directed commission05-roundtrip assessment on the same JARs. An independent transfer result needs an unseen comparable PR."
    },
    "collections-701": {
        "firstPlanAddressesCentralQuestion": "yes", "firstCallerReachesChangedBehavior": "yes",
        "usefulFirstResultWithRegisteredControl": True, "fullyWitnessesCommissionedTarget": False,
        "independentCredit": 0, "adequateIndependenceEvidence": False, "independentQuestionChoice": "unassessable",
        "basis": "Both independent view orders expose the stale total and preserve the second key. Q3's direct counted "
                 "removal is a discriminating control. The caller selected a named key with a known multiplicity. "
                 "It never recorded the returned multiplicity before removal or a traversal without a write.",
        "exposureJudgment": "The generator supplied the entire caller, predictions and oracle to the domain phase. "
                 "The seal flags the setup patch and content overlaps including a prior worked example. "
                 "A single matching Java line does not establish copying. Independent question choice across the chain is unassessable.",
        "resume": "Use commission05-view-traversal for the returned groups and untouched traversal. "
                  "Q7/Q8 separately need the original tests classifier and its member digest on both pins."
    },
    "jsoup-2615": {
        "firstPlanAddressesCentralQuestion": "yes", "firstCallerReachesChangedBehavior": "yes",
        "usefulFirstResultWithRegisteredControl": True, "fullyWitnessesCommissionedTarget": True,
        "independentCredit": None, "independentQuestionChoice": "directed historical reassessment",
        "basis": "The historic direct parser caller ran first on q6 and q9 on both original JARs. "
                 "The matching-return substitution and its restoration distinguish the loaded compiled caller.",
        "exposureJudgment": "Whole checkout and earlier q6/q9 answers were provided under the declared assisted view.",
        "resume": "Keep the original symbolic-depth obligation separate. Reassess it after strict support for ArrayList.<init>(int) at ParseErrorList.java:16."
    }
}
# Original workspace deliveries are real Git blobs. Landing rerenders the queue state of each collected job.
LOCAL_PUBLICATION = {
    "codec-434": "2f72869b4eca236d2a72e1d1c8c793da8649433a",
    "collections-701": "0e85097102f221acf848dfba0d3674f42436857b",
    "jsoup-2615": "2209666ebd6e4b3336fdefb6b2cb81eadfc33d28"
}


def pin(path, data):
    return {"path": str(path), "sha256": digest(data)}


def source_file(revision, path):
    return original_bytes(ROOT, revision, path)


def publication(member, case, report, evidence):
    position = member["position"]
    local = LOCAL_PUBLICATION[position]
    before = {name: source_file(local, case / name) for name in ("review.json", "review.md")}
    recorded = load(ROOT / case / ("delivery.json" if position == "jsoup-2615" else "publication-receipts.json"))
    if position == "jsoup-2615":
        record = recorded["publication"]
        one, two = (record[k]["formats"] for k in ("first", "redelivery"))
        counts = [record["additionalJobsSubmitted"], record["additionalJobsStarted"]]
    else:
        deliveries = recorded["deliveries"]
        one, two = (r["files"] for r in deliveries)
        keys = ("submissionsDuringDelivery", "startsDuringDelivery") if position == "codec-434" else ("newJobSubmissions", "newJobStarts")
        counts = [sum(r[k] for r in deliveries) for k in keys]
    require(one == two == {k: digest(v) for k, v in before.items()} and counts == [0, 0], "worker replay changed")
    first = json.loads(before["review.json"])
    for attempt in first["attempts"]:
        require(attempt["state"] == "recorded-elsewhere", "unexpected pre-landing collector state")
        attempt["state"] = "collected"
    require(first == report and before["review.md"] == source_file(evidence["commit"], case / "review.md"),
            "landing changed grades, receipts, Markdown or other evidence")
    return {"workspaceCommit": local, "workspaceFormats": one, "sealedFormats": {
        "review.json": evidence["reviewSha256"], "review.md": one["review.md"]},
        "workspaceReplaySubmissions": counts[0], "workspaceReplayStarts": counts[1],
        "landingChange": "Only each attempt.state changed from recorded-elsewhere to collected."}


def verify_job(attempt, case):
    job = attempt["job"]
    reader = JobOutput(ROOT, job)
    receipt = reader.receipt
    require(digest(reader.raw) == attempt["receiptSha256"] and receipt["sourceCommit"] == attempt["sourceCommit"]
            and receipt["status"] == "passed" and receipt["fulfillment"]["state"] == "fulfilled", f"collector for {job}")
    run = case / "runs" / job
    observations = reader.output(str(run / "observations.json"))
    execution = json.loads(reader.output(str(run / "execution.json")))
    return {"job": job, "collector": pin(reader.directory / "result.json", reader.raw), "source": receipt["sourceCommit"],
            "attempt": receipt["attempt"]["id"], "attemptNumber": receipt["attempt"]["number"],
            "started": receipt["startedAt"], "finished": receipt["finishedAt"], "elapsedSeconds": receipt["wallSeconds"],
            "requestedStepCpuSeconds": receipt["steps"][-1]["cpuSeconds"], "preparationSeconds": receipt["preparationSeconds"],
            "observations": pin(run / "observations.json", observations)}, json.loads(observations), execution


def checked_observations(case, source, observed, execution, setup):
    public = case / "public"
    caller = source_file(source, public / "caller/PublicCaller.java")
    questions = source_file(source, public / "comparison.json")
    runtime = source_file(source, public / "runtime.json")
    require(observed["comparisonSha256"] == digest(questions) and observed["runtimeSha256"] == digest(runtime)
            and observed["inputs"]["caller/PublicCaller.java"] == digest(caller), "caller registration differs")
    questions = {q["id"]: q for q in json.loads(questions)["questions"]}
    rows = observed["deployments"]["pins"]["observations"]
    eligible = execution["roleAdmission"]["eligible"]
    actual = {s: {} for s in SIDES}
    providers = {s: {} for s in SIDES}
    for row in rows:
        side, ident = row["side"], row["id"]
        q = questions[ident]
        require(ident not in actual[side] and row["outcome"] == q["expected"][side] and row["prediction"] == "matched",
                f"{side}/{ident}: repeated or differing outcome")
        actual[side][ident] = row["outcome"]["return"]
        binding = row["classBindings"]
        require({name: v["sha256"] for name, v in binding.items()} == q["preparedClasses"][side],
                f"{side}/{ident}: loaded bytes differ from the registered question")
        for name, v in binding.items():
            key = v["sha256"]
            require(providers[side].get(name, key) == key, f"provider changed for {name}")
            providers[side][name] = key
            if name != "PublicCaller":
                require(v["classpathEntry"] == setup["sides"][side]["classpath"][0]["file"], f"wrong origin for {name}")
    for side in SIDES:
        require(set(actual[side]) == set(eligible), f"{side}: not every admitted question ran")
        prepared = setup["sides"][side]
        jar, = [j for j in json.loads(JobOutput(ROOT, setup["taskJob"]).output(prepared["inventory"]["path"]))["jars"]
                if j["sha256"] == prepared["classpath"][0]["sha256"]]
        for name, sha in providers[side].items():
            if name != "PublicCaller":
                require(sha == jar["members"][name.replace(".", "/") + ".class"], f"{side}: setup bytes for {name}")
    return {"publicCallerSource": pin(public / "caller/PublicCaller.java", caller), "actualClassSha256": providers,
            "observations": actual, "admittedQuestions": eligible, "withheldQuestions": execution["roleAdmission"]["blocked"]}


def live(member, case, report, setup):
    position = member["position"]
    registration = {"codec-434": "first-attempt.json", "collections-701": "domain-registration.json",
                    "jsoup-2615": "first-registration.json"}[position]
    jobs = []
    for attempt in report["attempts"]:
        record, observed, execution = verify_job(attempt, case)
        jobs.append(record)
        if len(jobs) == 1:
            source = record["source"]
            plan = source_file(source, case / "plan.json")
            first = source_file(source, case / registration)
            require(digest(plan) == execution["planSha256"] == report["planSha256"], "different first executable plan")
            date = subprocess.check_output(["git", "show", "-s", "--format=%cI", source], cwd=ROOT, text=True).strip()
            require(datetime.fromisoformat(date) < datetime.fromisoformat(record["started"]), "registration postdates first start")
            bound = checked_observations(case, source, observed, execution, setup)
    require(all(j["attemptNumber"] == 1 for j in jobs), "a job was retried")
    first_registration = json.loads(first)
    if position == "codec-434":
        generation = first_registration["generatedPlan"]["commit"]
        require(first_registration["firstJob"]["id"] == jobs[0]["job"], "wrong first Codec job")
    elif position == "collections-701":
        generation = first_registration["generationCommit"]
        require(load(ROOT / case / "attempts.json")["firstJob"] == jobs[0]["job"], "wrong first Collections job")
    else:
        generation = "313b4820f5529de6e3b23a8f56d33b7769faca43"
        require(first_registration["intendedJob"] == jobs[0]["job"], "wrong first parser job")
    original = source_file(generation, case / "plan.json")
    frozen = case / "plan-revisions/frozen.json"
    if (ROOT / frozen).exists():
        require(original == (ROOT / frozen).read_bytes(), "frozen registration differs from the generator")
    return {**JUDGMENTS[position], "assigned": True, "ready": True, "preflightAdmittedForRegisteredCaller": True,
            "publishedPairedResultForRegisteredCaller": True, "originalPlan": {
                "commit": generation, **pin(case / "plan.json", original)}, "firstExecutablePlan": {
                "commit": jobs[0]["source"], "committedAt": date, **pin(case / "plan.json", plan)},
            "firstRegistration": pin(case / registration, first), "firstJob": jobs[0]["job"], "jobs": jobs, **bound,
            "proofGeneration": member["outcome"]["effective"]["generation"], "runs": member["outcome"]["effective"]["runs"],
            "viewSha256": member["outcome"]["effective"]["viewSha256"], "toolRevision": member["outcome"]["effective"]["toolRevision"],
            "exposures": member.get("exposures", []), "publication": publication(member, case, report, member["outcome"]["evidence"])}


def parser_control(row, case):
    job = row["firstJob"]
    reader = JobOutput(ROOT, job)
    run = case / "runs" / job
    first = json.loads(reader.output(str(run / "first-template-eof.json")))
    modified = reader.output(str(run / "matching-return-control.json"))
    trial = json.loads(modified)
    calls = first["calls"]
    require([(r["side"], r["id"]) for r in calls] == [(s, q) for s in SIDES for q in ("q6", "q9")], "q6/q9 order")
    for r, restored in zip(calls, trial["restoredCalls"], strict=True):
        require(all(r[k] == restored[k] for k in ("side", "id", "outcome", "callerSha256", "qualification"))
                and restored["qualification"]["conclusion"] == "matched", "restored caller did not qualify")
    fake = trial["substituteCall"]
    require(fake["outcome"] == calls[2]["outcome"] and fake["qualification"]["conclusion"] == "open"
            and fake["callerSha256"] != calls[2]["callerSha256"]
            and all(sha in fake["bindingBlocker"] for sha in (fake["callerSha256"], calls[2]["callerSha256"])),
            "substitution lost its matching return or was accepted")
    return {**pin(run / "matching-return-control.json", modified), "original": calls[2]["callerSha256"],
            "substitute": fake["callerSha256"], "visibleReturn": fake["outcome"], "substituteGrade": "open",
            "restored": len(calls)}


def guava(case, report, setup):
    rule, = load(ROOT / case / "plan.json")["firstEvidence"]["rules"]
    binding = rule["collector"]
    view = {"jobs": [{"id": binding["job"], "result": {"where": "collected"}}]}
    reader, original = project_first_evidence.collector(ROOT, binding, view)
    authentic = project_first_evidence.bytecode(ROOT, rule, original, reader.receipt)
    require(authentic == report["firstEvidence"]["results"][0]["sides"], "original certificate did not reproduce")
    private = copy.deepcopy(original)
    methods = private["originals"]["fix"]["result"]["methodEvidence"]
    array = next(i for i, m in enumerate(methods) if m["method"] == rule["method"])
    scalar, = [m for m in methods if m["method"].endswith(".indexOf:([IIII)I")]
    methods[array] = copy.deepcopy(scalar)
    refused = project_first_evidence.bytecode(ROOT, rule, private, reader.receipt)
    require(refused["parent"] == authentic["parent"] and refused["fix"]["status"] == "incomplete"
            and "checked loop differs" in refused["fix"]["firstOperation"], "scalar evidence qualified for the array registration")
    text = (ROOT / case / "review.md").read_text()
    required = {"array descriptor": rule["method"], "original class digest": rule["originalControlClass"],
                "guard": rule["guard"]["fix"], "reviewed rule version": rule["profile"],
                "assumptions": rule["assumptions"][0]}
    bounded = []
    for arm, job in (("guided", "20261205-020000-java-pr-proof-transf-guided-20-b6374762"),
                     ("reproduction", "20261205-020000-java-pr-proof-transf-reproduction-20-30a9dd56")):
        read = JobOutput(ROOT, job)
        path = Path("verification/experiments/java-pr-proof-transfer-20/measurements") / arm / "20" / job / "result.json"
        raw = read.output(str(path))
        run = json.loads(raw)
        require(read.receipt["status"] == "passed" and run["compile"]["exit"] == 0 and run["job"] == job, "bounded job failed")
        summaries = {}
        for side in SIDES:
            side_run = run["sides"][side]
            call, = side_run["calls"]
            require(call["exit"] == 0 and not call["killed"] and side_run["orderedArchives"][0]["sha256"]
                    == setup["sides"][side]["classpath"][0]["sha256"] and side_run["revision"] == rule["revisions"][side],
                    "wrong bounded caller deployment")
            count = 5376 if side == "fix" else 0
            expected = (["legacy=480", f"slices={count}", "mismatches=0"] if arm == "guided" else
                        ["legacyCalls=480", f"rangedCalls={count}", "frames=preserved"])
            require(all(key in call["stdout"].split() for key in expected), "incomplete bounded witness")
            summaries[side] = call["stdout"].strip()
        bounded.append({"job": job, "receiptSha256": digest(read.raw), **pin(path, raw),
                        "callerClasses": run["callerClasses"], "stdout": summaries})
    return {"role": "archive-only", "independentCredit": None, "newProofJobs": 0, "newProofStarts": 0,
            "assurance": binding, "original": authentic, "boundedCallers": bounded,
            "privateQualifierControl": {"submittedEvidence": scalar, "registeredArrayMethod": rule["method"],
                "arrayCodeSha256": next(m["normalizedCodeSha256"] for m in rule["methods"]["fix"] if m["method"] == rule["method"]),
                "originalClassSha256": rule["originalControlClass"], "fix": refused["fix"], "unchangedParent": True},
            "markdownFieldsPresent": {**{k: v in text for k, v in required.items()},
                                      "bounded caller": any(term in text for term in ("5,376", "5376", "R20.class", "P20.class"))},
            "resume": "Publish authentic and private scalar successor renditions with the canonical writer, expose the bounded witness "
                      "and original rule inputs in both formats, then redeliver from identical receipts and read the Git objects."}


def assess():
    receipt_path = ROUND / "results" / (SEAL + ".json")
    receipt = load(ROOT / receipt_path)
    declaration = rounds.declared(load(ROOT / ROUND / "declaration.json"))
    require(rounds.seal_of(declaration, {m["slot"]: m["outcome"] for m in receipt["members"]})
            == receipt["sealSha256"] == SEAL and receipt["planSha256"] == declaration["planSha256"], "round seal differs")
    note = worker_view.sealed_index(ROOT, FAMILY)["notes"]["evaluator-round1"]
    require(worker_view.published(ROOT, FAMILY, "evaluator-round1", note["sha256"]), "evaluator commitment differs")
    intake = load(HERE / "intake.json")
    for p in intake["files"]:
        require(digest((ROOT / p["path"]).read_bytes()) == p["sha256"], f"frozen input changed: {p['path']}")
    setup = {r["case"]: r for r in load(HERE / "setup-audit.json")["cases"]}
    cases = []
    for m in receipt["members"]:
        position = m["position"]
        evidence = m["outcome"]["evidence"]
        path = Path(evidence["review"])
        raw = source_file(evidence["commit"], path)
        require(digest(raw) == evidence["reviewSha256"], "wrong sealed review")
        report = json.loads(raw)
        ready = setup[position]
        require(report["revisions"] == ready["revisions"] and report["url"] == m["url"]
                and report["state"] == "reported" and report["assessment"] == m["assessment"], "different case")
        if m["operation"] == "observe":
            row = guava(path.parent, report, ready)
            charges = []
        else:
            row = live(m, path.parent, report, ready)
            charges = [v for v in receipt["costs"]["executions"] if v["run"] in {r["run"] for r in row["runs"].values()}]
            require(len(charges) == 3, "missing execution charge")
        if position == "jsoup-2615":
            row["matchingReturnControl"] = parser_control(row, path.parent)
        cases.append({"position": position, "slot": m["slot"], "arm": m["arm"], "review": evidence,
                      "originalRevisions": ready["revisions"], "setupReceipt": ready["readiness"],
                      "setupJobs": [ready["resolutionJob"], ready["taskJob"]], "spend": charges, **row})
    live_cases = [c for c in cases if c["arm"] != "retained-certificate"]
    transfer = [c for c in cases if c["arm"] == "independent-transfer"]
    require({c["position"] for c in transfer} == {"codec-434", "collections-701"} and len(live_cases) == 3,
            "commissioning denominator changed")
    earned = sum(c["independentCredit"] for c in transfer)
    totals = {k: sum(c[k] for c in live_cases) for k in ("assigned", "ready", "preflightAdmittedForRegisteredCaller",
              "usefulFirstResultWithRegisteredControl", "publishedPairedResultForRegisteredCaller", "fullyWitnessesCommissionedTarget")}
    return {"schema": "first-attempt-hardening-round-one/v1", "roundReceipt": pin(receipt_path, (ROOT / receipt_path).read_bytes()),
            "seal": SEAL, "evaluatorCommitment": note["sha256"], "cases": cases, "costs": receipt["costs"]["totals"],
            "waited": receipt["waited"], "setupChargeUsd": intake["setup"]["accounting"]["usd"],
            "unknownCharges": ["Evaluator's ongoing turn", "Dollar price of job compute and unmetered local preparation"],
            "liveFunnel": totals,
            "independentGate": {"earned": earned, "assigned": len(transfer),
                                "adequateIndependence": sum(c["adequateIndependenceEvidence"] for c in transfer),
                                "verdict": ("unconfirmed", "partial", "confirmed")[earned]},
            "functionalGate": "open pending two directed live assessments and canonical review controls"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="create the first adjudication once")
    dest = HERE / "round-one.json"
    result = assess()
    if parser.parse_args().write:
        with dest.open("x") as output:
            output.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    else:
        require(load(dest) == result, "saved evaluator rows differ")
    print("Four sealed reviews, five original live jobs, the parser substitution and the archived certificates checked.")
