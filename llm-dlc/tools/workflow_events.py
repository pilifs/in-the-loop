"""Read a retained merge assessment. Only the frozen sources can answer here."""
import json

from factory_events import digest, fields, job_result, key, merge


def membership(case):
    import merge_intake
    import rounds
    link = dict(case.pair.get("mergeIntake") or {})
    if not link:
        raise ValueError("no merge wave recorded for this comparison. Use import-java without --workflow")
    parent, wave = link.pop("wave")
    slot = link.pop("slot")
    merge_intake.checked_link(link)
    if not rounds.KEY.fullmatch(parent) or not rounds.ROUND.fullmatch(wave):
        raise ValueError("invalid merge wave")
    plan = rounds.read_declaration(case.root, parent, wave)
    if not plan or (plan["parent"], plan["round"]) != (parent, wave):
        raise ValueError("missing matching round declaration")
    member = next((m for m in rounds.memberships(plan) if m["slot"] == slot), None)
    pins = dict(parent=case.pair["before"], fix=case.pair["after"])
    if (not member or member.get("mergeIntake") != link or member["operation"] != "delegate"
            or member["url"] != case.pair["url"] or member["assessment"] != case.pair.get("assessment")
            or member["revisions"] != pins or case.handoff["revisions"] != pins or case.handoff["url"] != member["url"]):
        raise ValueError("case does not match a delegated comparison")
    path = rounds.folder(parent, wave) / "members" / (slot + ".json")
    raw = merge_intake.local(case.root, path).read_bytes()
    record = json.loads(raw)
    expected = rounds.membership_record(plan, member, dict(name=case.pair["entry"], project=case.path),
                                       family=record["family"], admitted=record["admitted"])
    if ("refused" in record or not record.get("entry") or any(record.get(k) != v for k, v in expected.items())):
        raise ValueError("no matching admitted membership for this entry and case")
    return record, digest(raw)


def source_review(case, record):
    """A synchronous source handoff can predate the round that linked it."""
    import project_review
    linked = record["existingIntake"]
    publication = linked["publication"]
    admission = json.loads((case.directory / "admission.json").read_bytes())
    if not (linked["case"] == admission["case"] == case.path and linked["entry"] == record["entry"]
            and linked["subscription"] == record["mergeIntake"]["subscription"]
            and linked["generation"] == admission["generation"] and admission["assessment"] == case.pair["assessment"]
            and admission["handoff"] == "source-handoff" and case.report["evidenceClass"] == "pinned-source"
            and admission["newProofJobs"] == admission["newSetupTasks"] == linked["newStarts"] == 0
            and case.report["claims"] == case.report["attempts"] == case.handoff["tasks"] == []
            and publication["review"] == case.path + "/review.json"
            and publication["reviewSha256"] == linked["sourceReviewSha256"] == case.review_pin
            and project_review.matches_source_handoff(case.pair, case.report, admission, case.handoff,
                                                      case.plan, case.force["planSha256"])):
        raise ValueError("source handoff differs from the linked publication")
    return dict(generation=linked["generation"], newStarts=0, **fields(publication, "commit review reviewSha256"))


def intake(group, case):
    import merge_intake
    record, pin = membership(case)
    link = record["mergeIntake"]
    request = merge_intake.registration(case.root, link)
    if (request["parent"], str(request["round"])) != (record["parent"], record["round"]):
        raise ValueError("wrong wave registration")
    position = next((p for p in request["positions"] if p["position"] == record["position"]), None)
    if not position:
        raise ValueError("registration lacks this position")
    repo = position["repository"]
    source = request["sources"][repo]
    events, roster = merge_intake.frozen_snapshot(case.root, source, request["at"])
    # select reopens only the pinned provider tapes. reopen would also consult the live gate.
    origin, pair = merge_intake.select(case.root, request, position, {repo: roster})
    names = "url kind before after method submittedHead targetTip"
    if any(link[k] != v for k, v in origin.items()) or fields(pair, names) != fields(case.pair, names):
        raise ValueError("registration selects a different discovery or revision pair")
    prior = None
    for e in events:
        if e["kind"] != "MergeObserved" or e["aggregate"] != link["merge"]:
            continue
        if e["supersedes"] != prior:
            raise ValueError("disconnected discovery history")
        observed = merge(group, e)
        if e["id"] == link["observation"]:
            break
        prior = e["id"]
    else:
        raise ValueError("missing selected observation")
    selected = group.add("merge-intake", key(link["sha256"], record["position"]), "MergeSelected",
                         dict(**link, position=record["position"], snapshot=source["digest"]), observed, at=request["at"])
    admitted = record["admitted"]
    allowed = "client model effort session handover handoverCompactAt proofMode generate generateClient generateEffort generateKind generateSession generateCompactAt setup setupClient setupEffort"
    settings = {stage: fields(values, allowed) for stage, values in admitted.get("settings", {}).items()
                if stage in ("generate", "setup", "domain")}
    existing = source_review(case, record) if "existingIntake" in record else None
    return group.add("rounds", key(record["parent"], record["round"], record["slot"]), "RoundMemberAdmitted",
                     dict(**fields(record, "case entry parent round slot position assessment attempt planSha256 requested"),
                          existing=existing, membershipSha256=pin, requestedSettings=record.get("settings"), settings=settings,
                          **fields(admitted, "line epoch")), selected, at=admitted["at"])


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
            prior = group.add("assembly", row["start"], "PhaseStarted",
                              dict(**fields(row, "case generation run stage start toolRevision"),
                                   startSha256=phases.event_key(start)), prior)
            refs.append(group.add("assembly", key(prior, data, sources), "PhaseInputsChecked", data, prior, *sources))
            if row["finish"]:
                refs.append(group.add("assembly", row["finish"], "PhaseFinished",
                                      fields(row, "case generation run stage finish"), prior))
    return refs


def observe(group, case, *, tree=None):
    """Add a join at this cut. A prior import of Java evidence stays byte-for-byte valid."""
    claims = case.register(group)
    reviewed = case.collect(group)
    admitted = intake(group, case)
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
        discovery = by_id[selected["inputs"][0]]
        if (selected["source"] != "merge-intake" or selected["kind"] != "MergeSelected"
                or discovery["source"] != "discovery/" + selected["data"]["subscription"]
                or discovery["key"] != selected["data"]["observation"]):
            raise ValueError("assessment lacks its selected discovery")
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
                            discovery=discovery["id"], admission=admitted["data"], phases=stages, sides=sides, pairs=pairs))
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
