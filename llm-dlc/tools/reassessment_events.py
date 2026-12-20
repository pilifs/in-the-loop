"""Follow a registered reassessment back to the exact review it selected."""
import json
import re
import subprocess

from factory_events import Java, digest, fields, identity, job_result, key


def pinned(root, commit, paths):
    """Read a fixed set of local files. Never follow a branch, replacement or remote."""
    from loop_review.pinned import LocalTree
    if not re.fullmatch("[0-9a-f]{40}", commit):
        raise ValueError("expected a full prior commit")
    try:
        tree = LocalTree(root, commit)
        if tree.sha == commit and tree.regular_paths(paths) == set(paths):
            files = tree.read_many(paths)
            if set(files) == set(paths):
                return files
    except subprocess.CalledProcessError:
        pass
    raise ValueError(f"prior evidence unavailable at {commit}. Restore the local history or use --plan-only")


def original(group, case):
    import project_assessment
    import project_pr
    import project_routing
    report = case.report
    ref = case.plan["reuse"]
    base = project_pr.folder({k: v for k, v in case.pair.items() if k != "assessment"})
    if (set(ref) != {"case", "planSha256", "reviewSha256", "commit"}
            or not case.pair.get("assessment") or ref["case"] != str(base) or report["reuse"] != ref
            or report["state"] != "reported" or report["planSha256"] != case.force["planSha256"]
            or report["routing"] != project_routing.checked(case.directory, case.pair)
            or case.handoff != dict(schema="project-reuse-handoff/v1", url=case.pair["url"],
                                    assessment=case.pair["assessment"], revisions=case.plan["revisions"],
                                    routingSha256=case.pair["routingSha256"], reuse=ref, tasks=[])):
        raise ValueError("reassessment differs from the registered reuse or handoff")
    names = ["comparison.json", "plan.json", "handoff.json", "review.json"]
    paths = [str(base / name) for name in names]
    files = pinned(case.root, ref["commit"], paths)
    comparison, plan, handoff, review = (files[path] for path in paths)
    if (digest(plan) != ref["planSha256"] or digest(review) != ref["reviewSha256"]
            or json.loads(review).get("state") != "reported" or json.loads(plan).get("reuse")):
        raise ValueError("previous plan or review differs from the selected edition")

    # The existing collector checks applied outputs in their original case.
    # Require its registration and setup to still match the historical ones.
    prior = Java(case.root, case.root / base)
    if (prior.pair != json.loads(comparison) or prior.pair["kind"] != case.pair["kind"]
            or prior.force["planSha256"] != ref["planSha256"] or prior.handoff_pin != digest(handoff)):
        raise ValueError("restore the original comparison, plan and setup for this assessment")

    # A prior routed claim keeps its subject only if that whole routing
    # row is unchanged. For older plans registration chooses the subject.
    routing = project_routing.checked(prior.directory, prior.pair)
    expected = project_assessment.reviewed_plan(case.pair, report["routing"], prior.plan, routing)
    if case.plan != dict(expected, reuse=ref):
        raise ValueError("reassessment changed the registered questions or their subjects")
    prior.register(group)
    prior.collect(group, pinned_review=review)
    attempts = [dict(job=a["job"], status=a.get("status"), receiptSha256=a.get("receiptSha256"),
                     firstBlocker=a.get("blocker")) for a in prior.report["attempts"]]
    if attempts != report["priorAttempts"]:
        raise ValueError("reassessment names different prior attempts")
    return prior


def supplemental(group, case, attempt):
    """Supplemental jobs use measurement or inspection receipts, not execution.json."""
    from project_evidence import JobOutput
    output = JobOutput(case.root, attempt["job"])
    receipt = output.receipt
    if (digest(output.raw) != attempt["receiptSha256"] or receipt["status"] != attempt["status"]
            or receipt["sourceCommit"] != attempt["sourceCommit"]
            or receipt["job"]["spec"].get("case") != case.pair["entry"]):
        raise ValueError("supplemental job differs from its collector receipt")
    ref = case.jobs[attempt["job"]] = job_result(group, output)
    return output, ref


def reused_sides(prior):
    """Check each cited JVM result against its own collector, once per job."""
    from project_evidence import JobOutput
    from project_review import finite
    selected = {}
    for claim in prior.report["claims"]:
        for side, answer in claim["sides"].items():
            if path := answer.get("receipt"):
                run, job, filename = path.split("/")
                if run != "runs" or job not in prior.jobs:
                    raise ValueError("missing prior job for reused observation")
                selected.setdefault(job, []).append((claim["id"], side, filename, answer))
    results = {}
    for job, citations in selected.items():
        output = JobOutput(prior.root, job)
        if identity("collector/" + job, digest(output.raw)) != prior.jobs[job]:
            raise ValueError("prior collector changed during import")
        prefix = f"{prior.path}/runs/{job}/"
        execution = json.loads(output.output(prefix + "execution.json"))
        observations = runtime = None
        for name, side, filename, answer in citations:
            row, = [r for r in execution["rows"] if r["claim"] == name and r["side"] == side]
            if filename == "observations.json" and row["kind"] == "finite":
                if observations is None:
                    raw = output.output(prefix + filename)
                    observations = json.loads(raw)
                    runtime_bytes = output.output(prefix + "runtime.json")
                    if digest(runtime_bytes) != observations["runtimeSha256"]:
                        raise ValueError("different runtime for reused observation")
                    runtime, pin = json.loads(runtime_bytes), digest(raw)
                if finite(prior.directory, row, prior.plan, execution, observations, runtime) != answer:
                    raise ValueError("prior judgment differs from the finite observation")
                result = pin
            elif filename == f"native-{side}.json" and row["receipt"] == answer["receipt"]:
                raw = output.output(prefix + filename)
                if json.loads(raw)["jvmReadbacks"] != answer["observations"]:
                    raise ValueError("different native readback for reused observation")
                result = digest(raw)
            else:
                raise ValueError("unsupported reused JVM observation")
            results[name, side] = dict(job=job, receiptSha256=result)
    return results


def measurements(group, case, prior):
    """Reproduce the finite measurement, including controls, separately from earlier evidence."""
    from project_evidence import within
    from project_review import public_comparison
    report = case.report
    results = {}
    for attempt in report["attempts"]:
        job = attempt["job"]
        output, collected = supplemental(group, case, attempt)
        if not any(q.get("freshObservation", {}).get("job") == job for q in report["claims"]):
            continue
        prefix = f"runs/{job}/"
        request = (case.directory / "observation-request.json").read_bytes()
        req = json.loads(request)
        measurement = output.output(case.path + "/" + prefix + "measurement.json")
        raw = json.loads(measurement)
        observations = output.output(case.path + "/" + prefix + "observations.json")
        observed = json.loads(observations)
        public = prior.directory / "public"
        comparison = (public / "comparison.json").read_bytes()
        runtime = (public / "runtime.json").read_bytes()
        inventory = json.loads(runtime)
        if (set(observed["deployments"]) != set(inventory["deployments"]) or raw["originalJars"] != inventory["sha256"]
                or attempt.get("previousRegistration") or attempt["status"] != "passed"
                or output.receipt["fulfillment"]["state"] != "fulfilled"
                or attempt["evidence"] != prefix + "measurement.json" or raw["job"] != job
                or req["original"] != prior.path or req["routingSha256"] != case.pair["routingSha256"]
                or raw["url"] != req["url"] or req["url"] != report["url"]
                or raw["revisions"] != req["revisions"] or req["revisions"] != report["revisions"]
                or raw["registrationSha256"] != digest(request) or raw["observationsSha256"] != digest(observations)
                or observed["runtimeSha256"] != digest(runtime) or observed["comparisonSha256"] != digest(comparison)
                or any(digest(within(public, name).read_bytes()) != pin for name, pin in observed["inputs"].items())):
            raise ValueError("fresh measurement differs from its registration or original caller")
        questions = {q["id"]: q for q in json.loads(comparison)["questions"]}
        answers = {}
        for deployment in observed["deployments"].values():
            for row in deployment["observations"]:
                name, side = row["id"], row["side"]
                if (name, side) in answers or side not in ("parent", "fix"):
                    raise ValueError("expected unique measurement per question and side")
                answers[name, side] = public_comparison.agrees(questions[name]["expected"][side], row["outcome"])
        ref = group.add(case.source, key("measurement", job, digest(measurement)), "MeasurementRecorded",
                        dict(job=job, measurementSha256=digest(measurement),
                             **fields(raw, "registrationSha256 observationsSha256")), collected, case.setup)
        for q in report["claims"]:
            name = q["id"]
            if name not in questions:
                continue
            if name in results:
                raise ValueError("more than one selected measurement")
            results[name] = (ref, questions[name], answers, prefix + "observations.json", job)
    if set(results) != {q["id"] for q in report["claims"] if "freshObservation" in q}:
        raise ValueError("missing selected measurement job")
    return results


def replacement(group, case, prior, claim, old, expected):
    """A later cold-start inspection can replace the old formal results only in this assessment."""
    from assessment_evidence import paired_formal
    from claim_events import caller_receipt
    from project_cold_qualification import apply_result
    from project_evidence import JobOutput
    from project_pr import assessment_key
    check = case.report["bytecodeInspection"]
    job, name = check["job"], claim["id"]
    attempt, = [a for a in check["attempts"] if a["job"] == job]
    output, collected = supplemental(group, case, attempt)
    base = f"inspections/{job}"
    registration = (case.directory / "bytecode-question.json").read_bytes()
    req = json.loads(registration)
    result = output.output(f"{case.path}/{base}/result.json")
    data = json.loads(result)
    execution = json.loads(output.output(f"{case.path}/{base}/target/execution.json"))
    if (check["method"] != "strict bounded bytecode from cold startup"
            or req["method"] != check["method"] or req["parentQuestions"] != [name]
            or req["routingSha256"] != case.pair["routingSha256"] or req["formalRelation"] != "same-property"
            or check["registration"] != "bytecode-question.json" or check["receipt"] != base + "/result.json"
            or check["sha256"] != digest(result) or data["registrationSha256"] != digest(registration)
            or data["job"] != job or execution["job"] != job or execution.get("blocker")
            or execution["planSha256"] != prior.force["planSha256"] or execution["handoffSha256"] != prior.handoff_pin
            or any(r[k] != case.report[k] for r in (req, data, execution) for k in ("url", "revisions"))
            or req["assessment"] != case.pair["assessment"] or data["assessment"] != req["assessment"]
            or data["id"] != req["id"] or check["id"] != req["id"]
            or attempt["status"] != "passed" or output.receipt["fulfillment"]["state"] != "fulfilled"):
        raise ValueError("different cold-start inspection, job or registration")
    lookup = req["observedCall"]
    sibling = assessment_key(lookup["assessment"])
    caller = assessment_key(lookup["caller"])
    observed = JobOutput(case.root, lookup["job"])
    path = f'callers/{caller}/runs/{lookup["job"]}/observations.json'
    if (lookup["job"] not in {n["job"] for n in output.receipt["job"]["spec"]["needs"]}
            or lookup["receipt"] != path or check["lookupReceipt"] != f"../{sibling}/{path}"
            or digest(observed.output(f"{prior.path}/assessments/{sibling}/{path}")) != lookup["sha256"]):
        raise ValueError("cold-start inspection needs its registered lookup observation")
    targets = {}
    for row in execution["rows"]:
        side = row["side"]
        previous = old["sides"][side]["targetQualification"]
        target = check["targetResults"][side]
        _, checked = caller_receipt(output, case.path, row, execution, run=base + "/target")
        old_receipt = JobOutput(case.root, previous["job"]).output(prior.path + "/" + previous["receipt"])
        if (row["claim"] != name or side in targets or row["task"] != req["targetTasks"][side]
                or req["bounds"] != target["bounds"] or any(target[k] != v for k, v in checked["bound"].items())
                or target["status"] != data["targetStatuses"][side] or target["status"] != checked["status"]
                or (target["status"] == "established" and checked["vacuous"] is not False)
                or (target["status"] == "refuted" and checked["reproduced"] is not True)
                or req["priorTargets"][side] != dict(path=previous["receipt"], status=previous["status"],
                    sha256=digest(old_receipt))):
            raise ValueError("cold-start target differs from its prior or current receipt")
        targets[side] = dict(**checked["bound"], status=target["status"], receiptSha256=checked["sha256"])
    paired = paired_formal(dict(old, formalRelation=req["formalRelation"]), check["targetResults"])
    if (set(targets) != {"parent", "fix"} or set(check["targetResults"]) != set(targets)
            or check["pairedFormal"] != paired or check["status"] != ("established" if paired else "open")):
        raise ValueError("cold-start assessment needs both original targets")
    apply_result(dict(claims=[expected], metrics={}), check)
    return group.add(case.source, key("inspection", case.review_pin, name), "ColdStartReviewed",
                     dict(claim=name, job=job, reviewSha256=case.review_pin, targets=targets,
                          registrationSha256=digest(registration), resultSha256=digest(result),
                          lookupSha256=lookup["sha256"]), collected, job_result(group, observed))


def reassess(group, case):
    """Keep the original judgments and bind each new one to the exact prior sides."""
    import project_assessment
    import project_routing
    from project_registration import assess_measurement
    prior = original(group, case)
    report = case.report
    receipts = reused_sides(prior)
    fresh = measurements(group, case, prior)
    pin = case.force["planSha256"]
    original_claims = {c["id"]: c for c in prior.report["claims"]}
    qualified = {q["id"]: q for q in prior.report.get("qualifiedQuestions", [])}
    registered = {q["id"]: q["subjectId"] for q in case.plan["claims"]}
    subjects = {r["id"]: r for r in report["routing"]["rows"]}
    if (list(original_claims) != [q["id"] for q in report["claims"]] or original_claims.keys() != registered.keys()):
        raise ValueError("reassessment needs the registered questions")
    results = []
    for claim in report["claims"]:
        name = claim["id"]
        old = original_claims[name]
        subject = subjects.get(registered[name])
        if project_routing.behavioral_stop(report["routing"], subject):
            raise ValueError("cannot reuse evidence withheld at routing")
        expected = project_assessment.question_result(old, subject["subject"], prior.directory, case.directory)
        if name in qualified:
            expected.update(fields(qualified[name], "verdict population"))
        target = None
        inspection = report.get("bytecodeInspection") or {}
        if "priorFormal" in claim or (inspection.get("method") == "strict bounded bytecode from cold startup"
                                     and name in inspection["parentQuestions"]):
            target = replacement(group, case, prior, claim, old, expected)
        measurement = None
        if name in fresh:
            measurement, *inputs = fresh[name]
            assess_measurement(expected, *inputs)
        if claim != expected or set(old["sides"]) != {"parent", "fix"}:
            raise ValueError("reassessment differs from the selected Java evidence")
        sides = {side: identity(prior.source, key(prior.review_pin, name, side)) for side in ("parent", "fix")}
        pair = identity(prior.source, key("pair", prior.review_pin, name)) if "paired" in old else None
        data = dict(claim=name, planSha256=pin, reviewSha256=case.review_pin, reuse=report["reuse"],
                    **fields(claim, "verdict subject evidenceClass expectedRelation pairedFormal priorVerdict"),
                    sides={s: dict(outcome=v["outcome"], receipt=v["receipt"], event=sides[s],
                                   **receipts.get((name, s), {})) for s, v in claim["sides"].items()},
                    formal={s: f["status"] for s, f in claim["formal"].items()})
        if measurement:
            data["freshObservation"] = dict(**claim["freshObservation"], event=measurement)
        if target:
            data["replacement"] = target
        if pair:
            data["pair"] = pair
        if claim["firstOperation"]:
            data["firstOperationSha256"] = digest(claim["firstOperation"].encode())
        results.append(group.add(case.source, key("reassess", case.review_pin, name), "ClaimReassessed", data,
                                 case.claims[pin, name], case.setup, *sides.values(), pair, measurement, target))
    return results
