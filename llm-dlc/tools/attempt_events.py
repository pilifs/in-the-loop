"""Bind Java reviews to their original jobs, registrations and JVM measurements."""
import json
from pathlib import Path
import re

from factory_events import Java, digest, identity, job_result, key
from writer_ledger import encoded


def original_observations(output, prefix, raw):
    """Read both parts of a collector's JVM measurement once per execution."""
    if raw.get("observations") != "observations.json":
        raise ValueError("review needs the independent original JVM observations")
    evidence = output.output(prefix + "observations.json")
    observations = json.loads(evidence)
    runtime = output.output(prefix + "runtime.json")
    if digest(runtime) != observations["runtimeSha256"]:
        raise ValueError("observations identify a different runtime")
    return observations, json.loads(runtime), digest(evidence)


def check_finite(case, output, raw, measurement, answers):
    """Use the JVM reviewer for each cited side, even without a paired claim."""
    import project_review
    observations, runtime, pin = measurement
    job = raw["job"]
    checked = set()
    for row in raw["rows"]:
        name, side = row["claim"], row["side"]
        answer = answers.get((name, side))
        if answer is None:
            continue
        if row["kind"] != "finite" or (name, side) in checked:
            raise ValueError("expected a finite worker observation")
        if answer["kind"] == "complete finite original JVM":
            check_population(case, output, observations, name, side, answer)
        elif project_review.finite(case.directory, row, case.plan, raw, observations, runtime) != answer:
            raise ValueError("review differs from the finite observation")
        case.finite[name, side] = dict(job=job, receiptSha256=pin)
        checked.add((name, side))
    if checked != answers.keys():
        raise ValueError("finite judgment has no recorded observation")


def check_population(case, output, observations, name, side, answer):
    """The aggregate property needs all registered selectors and the separate control."""
    from project_evidence import within
    from project_selector_domain import population
    domain, = (d for d in case.plan["finiteDomains"] if d["claim"] == name)
    checked, = (d for d in case.report["finiteDomains"] if d["claim"] == name)
    original = within(case.root, case.plan["route"]["asset"] + "/comparison.json").read_bytes()
    if (digest(original) != observations["comparisonSha256"] or checked["firstOperation"] is not None
            or not domain["deterministic"] or any(domain["remaining"][k] for k in ("symbolicInputs", "schedules"))):
        raise ValueError("incomplete selector domain")
    value = population(domain, json.loads(original), observations, side)
    conclusion = "matched" if value["property"] is domain["prediction"][side] else "unexpected difference"
    if (conclusion != answer["conclusion"] or checked["sides"][side] != dict(
            value, job=output.receipt["id"], receipt=answer["receipt"], receiptSha256=digest(output.raw))):
        raise ValueError("review differs from the registered selector population")


def population_key(data):
    return key("selectors", data["reviewSha256"], data["claim"], data["side"])


def selectors(group, case, name, side, answer, support):
    """Bind the qualified aggregate to the actual selector rows and control in order."""
    measured = case.finite[name, side]
    domain, = (d for d in case.plan["finiteDomains"] if d["claim"] == name)
    checked, = (d for d in case.report["finiteDomains"] if d["claim"] == name)
    census = checked["sides"][side]
    inputs = []
    for question in [*(row["question"] for row in domain["histories"]), domain["control"]]:
        matches = support.get((question, side, answer["receipt"]), [])
        if len(matches) != 1 or case.finite.get((question, side)) != measured:
            raise ValueError("selector or control cites a different observation")
        inputs.append(matches[0][0])
    pin = case.force["planSha256"]
    data = dict(claim=name, side=side, planSha256=pin, reviewSha256=case.review_pin,
                job=measured["job"], observationsSha256=measured["receiptSha256"],
                deployment=domain["deployment"], parameter=domain["parameter"], guard=domain["guard"],
                control=domain["control"], predicted=domain["prediction"][side], observed=census["property"],
                selectors=census["population"])
    return group.add(case.source, population_key(data), "SelectorsChecked", data, case.claims[pin, name], *inputs)


def population_view(row, by_id):
    """Join each checked selector to the cited question on that side."""
    data = row["data"]
    population = by_id.get(identity(row["source"], population_key(data)))
    if not population:
        return None
    census = population["data"]
    inputs = population["inputs"]
    if (population["kind"] != "SelectorsChecked" or population["source"] != row["source"]
            or any(census[k] != data[k] for k in ("claim", "side", "planSha256", "reviewSha256"))
            or len(inputs) != len(census["selectors"]) + 2 or inputs[0] != row["inputs"][0]):
        raise ValueError("selector population belongs to a different review")
    if (len(set(inputs)) != len(inputs) or data["receipt"] != f'runs/{census["job"]}/observations.json'):
        raise ValueError("different receipt or repeated worker in selector population")
    workers = [by_id[i] for i in inputs[1:]]
    for worker in workers:
        item = worker["data"]
        if (worker["kind"] != "WorkerOutput" or worker["source"] != row["source"] or item["kind"] != "finite"
                or any(item[k] != census[k] for k in ("planSha256", "job", "side"))):
            raise ValueError("different job or side in selector population")
    if workers[-1]["data"]["claim"] != census["control"]:
        raise ValueError("different selector control")
    result = dict(**census, event=population["id"], controlEvent=workers[-1]["id"])
    result["selectors"] = [dict(**v, question=w["data"]["claim"], event=w["id"])
                           for v, w in zip(census["selectors"], workers[:-1], strict=True)]
    return result


def _registration(case, review, plan, job, attempt):
    """Only explicit retention links. Never search a repository for similar observations."""
    retained = plan.get("retainedAttempt")
    published = review.get("firstReceiptPublication")
    if not retained and not published:
        return None
    root, sep, _ = case.partition("/assessments/")
    if not sep or retained and published:
        raise ValueError(f"ambiguous retained assessment at {case}")
    link = retained or published
    # The registration names one attempt. Siblings use their own outputs,
    # unless they too claim retention and so need a matching registration.
    claimed = attempt.get("retainedFrom")
    if link["job"] != job and claimed is None:
        return None
    path = retained["plan"] if retained else published["originalRegistration"]
    revision = retained["revision"] if retained else published["planRevision"]
    pattern = r"/assessments/([a-zA-Z0-9][a-zA-Z0-9_.-]*)/plan-revisions/([1-9][0-9]*)\.plan\.json"
    match = re.fullmatch(re.escape(root) + pattern, path)
    if (not match or type(revision) is not int or str(revision) != match[2] or link["job"] != job
            or link["receiptSha256"] != attempt["receiptSha256"]):
        raise ValueError(f"unrelated retained registration at {case}")
    source = path.partition("/plan-revisions/")[0]
    expected = dict(assessment=match[1], revision=revision, planSha256=link["planSha256"])
    if (source == case or retained and retained["assessment"] != match[1]
            or (retained or claimed is not None) and encoded(claimed) != encoded(expected)):
        raise ValueError(f"retained attempt differs at {case}")
    return dict(case=source, path=path, **expected)


def _verify_registration(origin, records, job, plan, hand_sha, execution_sha, observations_sha):
    source = origin["case"]
    prior_sha, prior = records[origin["path"]]
    if (prior_sha != origin["planSha256"] or prior["schema"] != "project-review-plan/v1"
            or any(encoded(prior[k]) != encoded(plan[k]) for k in ("url", "revisions", "claims"))
            or records[f"{source}/handoff.json"][0] != hand_sha
            or records[f"{source}/runs/{job}/execution.json"][0] != execution_sha
            or records[f"{source}/runs/{job}/observations.json"][0] != observations_sha):
        raise ValueError(f"retained evidence differs from original registration at {source}")


def retained_attempt(group, case):
    """A different assessment reviewed a single execution at its original revision."""
    from project_evidence import JobOutput, retained_registration, within
    import project_review
    import project_schedule_cover

    if len(case.report["attempts"]) != 1:
        raise ValueError("expected just the retained job in this review")
    attempt, = case.report["attempts"]
    job = attempt["job"]
    origin = _registration(case.path, case.report, case.plan, job, attempt)
    if not origin or case.report["planSha256"] != case.force["planSha256"]:
        raise ValueError("missing retained registration for this review")
    prior = Java(case.root, within(case.root, origin["case"]), revision=origin["revision"])
    if "retainedAttempt" in case.plan:
        directory, owner = retained_registration(case.root, case.pair, case.plan)
        if str(directory) != prior.path or owner != prior.pair["entry"]:
            raise ValueError("retained registration has a different owner")

    output = JobOutput(case.root, job)
    receipt = output.receipt
    run = f"runs/{job}/"
    prefix = f"{prior.path}/{run}"
    if (digest(output.raw) != attempt["receiptSha256"] or receipt["job"]["spec"]["case"] != prior.pair["entry"]
            or receipt["sourceCommit"] != attempt["sourceCommit"] or receipt["status"] != attempt["status"]
            or receipt["status"] != "passed" or receipt["fulfillment"]["state"] != "fulfilled"
            or attempt["evidence"] != run + "execution.json" or attempt.get("previousRegistration")):
        raise ValueError("different retained job, receipt or owner")
    # Both the schedule reader and the review use applied files. Require
    # every copied output to match the original collector's inventory.
    for path in output.outputs:
        if not path.startswith(prefix):
            raise ValueError("retained output outside its original assessment")
        data = output.output(path)
        if (within(prior.root, path).read_bytes() != data or
                within(case.directory, run + path.removeprefix(prefix)).read_bytes() != data):
            raise ValueError("retained copy differs from collected output")
    raw = json.loads(output.output(prefix + "execution.json"))
    observations, runtime, observation_pin = original_observations(output, prefix, raw)
    records = {origin["path"]: (prior.force["planSha256"], prior.plan),
               prior.path + "/handoff.json": (prior.handoff_pin, prior.handoff),
               prefix + "execution.json": (output.outputs[prefix + "execution.json"]["sha256"], raw),
               prefix + "observations.json": (observation_pin, observations)}
    _verify_registration(origin, records, job, case.plan, case.handoff_pin,
                         digest((case.directory / run / "execution.json").read_bytes()),
                         digest((case.directory / run / "observations.json").read_bytes()))
    if raw["planSha256"] != origin["planSha256"] or raw["handoffSha256"] != case.handoff_pin:
        raise ValueError("retained execution differs from the frozen plan or setup")
    answers = {}
    for row in raw["rows"]:
        if row["kind"] == "finite":
            answer = project_review.finite(prior.directory, row, prior.plan, raw, observations, runtime)
        elif row["kind"] == "schedule-cover":
            # The qualifier reads each stage's own outputs from the collector.
            # A failure before the receipt has only the stage record.
            answer = project_schedule_cover.qualify(
                case.root,
                prior.directory,
                row,
                prior.plan,
                raw,
                prior.directory / run,
                evidence=output,
                source_commit=output.receipt["sourceCommit"],
                handoff=prior.handoff,
            )
        else:
            raise ValueError("unsupported retained observation")
        answers[row["claim"], row["side"]] = answer
    reviewed = {(c["id"], s): a for c in case.report["claims"] for s, a in c["sides"].items()}
    if (len(answers) != len(raw["rows"]) or reviewed != answers
            or len(answers) != sum(len(c["sides"]) for c in case.report["claims"])):
        raise ValueError("retained review differs from its original observations")

    prior.register(group)
    support, _ = prior.execution(group, job, attempt=attempt)
    case.jobs.update(prior.jobs)
    pin = records[prefix + "execution.json"][0]
    data = dict(job=job, executionSha256=pin, receiptSha256=attempt["receiptSha256"],
                planSha256=case.force["planSha256"], reviewSha256=case.review_pin, origin=origin)
    ref = group.add(case.source, key("retained", case.review_pin, job), "AttemptRetained", data,
                    case.registration, case.setup, prior.registration, identity(prior.source, key("execution", job, pin)))
    return support, ref


def measurement_key(job, pin):
    return key("measurement", job, pin)


def measurement(group, case, output, raw, recorded, attempt):
    """Check a worker's explicit receipt for a previous job's JVM observations."""
    from project_evidence import JobOutput, within
    from project_reuse import checked_reuse

    job = raw["job"]
    reuse = checked_reuse(case.root, case.directory, job, raw)
    if attempt and reuse != attempt.get("reusedObservations"):
        raise ValueError("review differs from the recorded measurement reuse")
    if not reuse:
        return None
    owner = reuse["from"]
    original = JobOutput(case.root, owner)
    receipt = original.receipt
    earlier = json.loads(original.output(f"{case.path}/runs/{owner}/execution.json"))
    if (owner == job or owner != reuse["measuredBy"] or receipt["status"] != "passed"
            or receipt["fulfillment"]["state"] != "fulfilled" or earlier["job"] != owner
            or earlier["measurement"].get("reused") or earlier["measurement"]["records"] != reuse["records"]
            or earlier["measurement"]["fields"] != raw["measurement"]["fields"]
            or any(earlier[k] != raw[k] for k in ("schema", "url", "revisions", "planSha256", "handoffSha256"))
            or digest(original.raw) != raw["measurement"]["reused"]["receiptSha256"]):
        raise ValueError("expected one original measurement on the same registration")
    for name in ("runtime.json", "observations.json"):
        path = f"{case.path}/runs/{job}/{name}"
        if within(case.root, path).read_bytes() != output.output(path):
            raise ValueError("reused observations differ from collected output")
    prior = identity("collector/" + owner, digest(original.raw))
    if owner not in case.jobs and not attempt:
        case.jobs[owner] = job_result(group, original)
    if case.jobs.get(owner) != prior:
        raise ValueError("review does not identify the earlier measurement attempt")
    pin = output.outputs[f"{case.path}/runs/{job}/execution.json"]["sha256"]
    data = dict(job=job, measuredBy=owner, planSha256=raw["planSha256"], executionSha256=pin,
                key=reuse["key"], records=reuse["records"], receiptSha256=digest(original.raw))
    return group.add(case.source, measurement_key(job, pin), "MeasurementReused", data, recorded, prior)


def admission_key(data):
    return key("admission", data["reviewSha256"], data["claim"], data["side"])


def withheld(group, case, name, side, answer, support):
    """A blocked question cites one admission, even if another job stopped there too."""
    matches = support.get((name, side, answer.get("admissionReceipt")), [])
    if (not answer.get("admissionReceipt") or answer.get("receipt")
            or len(matches) != 1 or matches[0][1] != answer):
        raise ValueError("withheld claim differs from its admission receipt")
    ref = matches[0][0]
    data = dict(claim=name, side=side, reviewSha256=case.review_pin, planSha256=case.force["planSha256"],
                job=answer["admissionReceipt"].split("/")[1], receipt=answer["admissionReceipt"])
    decision = group.add(case.source, admission_key(data), "AdmissionWithheld", data, ref)
    return [ref, decision]
