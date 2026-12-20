"""Read a retained merge assessment. Only the frozen sources can answer here."""
import json

from factory_events import digest, fields, job_result, key
from round_events import Wave, discovery, source_review
from round_work import phase_start, phase_finish


def membership(case):
    wave, member = Wave.for_case(case)
    return wave.membership(member, case)


def intake(group, case, *, reviewed=False):
    """Bind each retained registration separately, without changing its original inputs."""
    wave, member = Wave.for_case(case)
    record, pin = wave.membership(member, case)
    if record.get("existingIntake") and not reviewed:
        raise ValueError("an existing owner requires the full --workflow review")
    selected = wave.select(group, member)
    admitted = wave.release(group, selected, record, pin, case)
    if not record.get("existingIntake"):
        for number, plan_pin, registration in case.registrations:
            plan = case.plans[plan_pin]["plan"]
            if (not case.pair.get("routingSha256") or plan.get("routingSha256") != case.pair["routingSha256"]
                    or plan.get("assessment") != member["assessment"] or plan["url"] != member["url"]
                    or plan["revisions"] != member["revisions"]):
                raise ValueError("registered plan differs from the routed merge comparison")
            group.add("round-plans", key(admitted, registration), "RoundPlanLinked",
                      dict(case=case.path, planSha256=plan_pin, revision=number,
                           routingSha256=plan["routingSha256"], revisions=plan["revisions"]),
                      admitted, registration)
    return admitted


def setup_receipts(group, case, handoff, setup):
    import project_evidence
    receipts, sources = {}, [setup]
    for task in handoff["tasks"]:
        job = task["job"]
        output = project_evidence.JobOutput(case.root, job)
        if digest(output.raw) != task["jobReceiptSha256"] or output.receipt["status"] != "passed":
            raise ValueError("setup job differs from the launch handoff")
        receipts[job] = {task["jobReceiptSha256"]}
        sources.append(job_result(group, output))
    return receipts, sources


def launch_inputs(group, case, generation, expected, tree, current):
    """Consult only the literal handoff path at the launch digest. Never use a nearby revision."""
    if expected == case.handoff_pin:
        return {generation: (None, case.handoff)}, *current
    version = tree.version(case.path + "/handoff.json", expected) if tree and expected else None
    if not version:
        return {}, {}, []
    revision, raw = version
    if digest(raw) != expected:
        raise ValueError("historical handoff digest differs from the launch")
    handoff = json.loads(raw)
    setup = case.setup_available(group, expected, handoff)
    return {generation: (revision, handoff)}, *setup_receipts(group, case, handoff, setup)


def launches(group, case, admitted, tree):
    """Use the ordinary phase reader on one case and the receipts present in this copy."""
    from loop_review import phases
    path = case.path
    assembly = case.directory / "assembly"
    blobs = {str(p.relative_to(case.root)): p.read_bytes() for p in assembly.glob("*/*")
             if p.name == "brief.md" or p.name.startswith("effort-") and p.suffix == ".json"}
    events = {str(p.relative_to(case.root)): p.read_bytes() for p in assembly.glob("*/*.json")
              if phases.EVENT.fullmatch(str(p.relative_to(case.root)))}
    if not events:
        return []
    groups = phases.phase_groups(events)
    for name in ("comparison.json", "routing.json"):
        blobs[f"{path}/{name}"] = (case.directory / name).read_bytes()
    if json.loads(blobs[f"{path}/comparison.json"]) != case.pair:
        raise ValueError("comparison changed during import")
    plans = {}
    for p in [case.directory / "plan.json", *(case.directory / "plan-revisions").glob("*.json")]:
        if p.name not in ("plan.json", "frozen.json") and not p.name.endswith(".plan.json"):
            continue
        raw = p.read_bytes()
        name = str(p.relative_to(case.root))
        blobs[name] = raw
        plans[path, digest(raw)] = name
    current = setup_receipts(group, case, case.handoff, case.setup)
    refs = []
    for (_, generation), records in sorted(groups.items()):
        prior = admitted
        for stage in phases.STAGES:
            if (stage, "start") not in records:
                continue
            start = records[stage, "start"][1]
            handoffs, receipts, sources = {}, {}, []
            if stage == "domain":
                handoffs, receipts, sources = launch_inputs(group, case, generation, start.get("handoffSha256"), tree, current)
            row = phases.baseline(path, generation, records, stage, blobs, plans, handoffs, receipts)
            data = fields(row, "case generation run stage start toolRevision briefSha256 planSha256 handoffSha256 "
                               "contextSha256 effortReceipt launchChoice invocation reusedSetup gap")
            if "requested" in row:
                data["requested"] = fields(row["requested"], "model effort client session")
            if "effortReceipt" in row:
                decision = json.loads(blobs[row["effortReceipt"]])
                data.update(effortSha256=start["intakeEffortSha256"],
                            **fields(decision, "automaticIncrease policy operatorOverride at"))
            if row.get("handoffRevision"):
                data["handoffRevision"] = row["handoffRevision"]
            if not row.get("tasks"):
                sources = []
            # Restore missing evidence by appending another check. The
            # controller's start and finish never depend on the local copy.
            prior = phase_start(group, row, start, prior)
            refs.append(group.add("assembly", key(prior, data, sources), "PhaseInputsChecked", data, prior, *sources))
            if row["finish"]:
                refs.append(phase_finish(group, row, prior))
    return refs


def observe(group, case, *, tree=None):
    """Add a join at this cut. A prior import of Java evidence stays byte-for-byte valid."""
    claims = case.register(group)
    reviewed = case.collect(group)
    admitted = intake(group, case, reviewed=True)
    phases = launches(group, case, admitted, tree)
    inputs = [admitted, case.setup, *phases, *claims, *reviewed]
    return group.add("assessments", key(case.path, case.review_pin, inputs), "AssessmentObserved",
                     dict(case=case.path, url=case.pair["url"], reviewSha256=case.review_pin,
                          planSha256=case.force["planSha256"]), *inputs)


def cases(rows):
    """Only join the exact records included by an assessment, even on later imports."""
    import claim_events
    by_id = {r["id"]: r for r in rows if r["version"] == 1}
    reports = []
    for row in by_id.values():
        if (row["source"], row["kind"]) != ("assessments", "AssessmentObserved"):
            continue
        inputs = [by_id[i] for i in row["inputs"]]
        admitted, = [r for r in inputs if r["source"] == "rounds" and r["kind"] == "RoundMemberAdmitted"]
        selected = by_id[admitted["inputs"][0]]
        observed = discovery(selected, by_id)
        finished = {r["inputs"][0] for r in inputs if r["source"] == "assembly" and r["kind"] == "PhaseFinished"}
        stages = [dict(**r["data"], event=r["id"], started=r["inputs"][0], finished=r["inputs"][0] in finished)
                  for r in inputs if r["source"] == "assembly" and r["kind"] == "PhaseInputsChecked"]
        sides = [claim_events.reviewed(r, by_id) for r in inputs
                 if r["source"] == "java/" + row["data"]["case"] and r["kind"] == "ClaimReviewed"]
        pairs = [dict(**r["data"], event=r["id"], inputs=r["inputs"]) for r in inputs
                 if r["source"] == "java/" + row["data"]["case"] and r["kind"] == "PairedClaimReviewed"]
        reassessed = [claim_events.reassessment(r, by_id) for r in inputs
                      if r["source"] == "java/" + row["data"]["case"] and r["kind"] == "ClaimReassessed"]
        reports.append(dict(**row["data"], event=row["id"], merge=selected["data"]["merge"],
                            discovery=observed["id"], selection=selected["id"], membership=admitted["id"],
                            admission=admitted["data"], phases=stages, sides=sides, pairs=pairs))
        if reassessed:
            reports[-1]["reassessments"] = reassessed
    return reports


def describe(reports):
    import claim_events
    if not reports:
        print("No assessment recorded. Use import-java CASE --workflow.")
    for report in reports:
        admission = report["admission"]
        print(report["url"], admission["slot"], report["event"])
        print("  discovery", report["merge"], report["discovery"])
        print("  selection", report["selection"], "membership", report["membership"])
        if admission["existing"]:
            print("  linked existing review", admission["entry"], "round", admission["round"], "zero new starts")
        else:
            print("  admitted", admission["entry"], "round", admission["round"])
        for phase in report["phases"]:
            selected = phase.get("invocation") or {}
            print(" ", phase["stage"], phase["run"], *(selected.get(k, "?") for k in ("client", "model", "effort")),
                  "finished" if phase["finished"] else "no recorded finish", phase["event"])
            if phase.get("handoffRevision"):
                print("    launch handoff from", phase["handoffRevision"])
            if phase.get("gap"):
                print("    gap", phase["gap"])
        for side in report["sides"]:
            claim_events.describe_side(side)
        for pair in report["pairs"]:
            claim_events.describe_pair(pair)
        for item in report.get("reassessments", []):
            claim_events.describe_reassessment(item)
