"""Register the next merge in each historical window using the landed subject ratings."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
import merge_project
import merge_wave_view
import proof_line
from merge_provider import utc


def asset(name, role):
    path = HERE / name
    return {"path": str(path.relative_to(ROOT)), "role": role, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def register(survey, assessment, ordinal, snapshot, reservation):
    positions = []
    withheld = []
    for name, repo in assessment["repositories"].items():
        rows = sorted(repo["rows"], key=lambda row: (row["mergedAt"], row["number"]))
        row = rows[ordinal - 1]
        executable = [s for s in row["subjects"] if s["disposition"] in ("build-proof", "focused")]
        if not row.get("assessment", {}).get("complete") or not executable:
            withheld.append({"identity": row["identity"], "observation": row["observation"],
                             "blocker": row["firstBlocker"] or row["nextAction"]})
            continue
        subject = max(executable, key=lambda s: merge_project.LEVELS.index(s["rating"]["level"]))
        rating = subject["rating"]
        if rating["policy"] != merge_project.RULE:
            raise ValueError("the subject rating is from another effort policy")
        effort = rating["effort"]
        settings = {"generate": {"client": "codex", "model": "gpt-6.2-astra", "effort": effort["generate"]},
                    "setup": {"model": "claude-opus-5-5", "effort": effort["setup"]},
                    "domain": {"client": "codex", "model": "gpt-6.2-astra", "effort": effort["domain"], "session": "fresh"}}
        positions.append({"repository": name, "position": f"{name}-{row['number']}", "number": row["number"],
                          "pool": "evaluation", "members": [{"view": "case-only"}],
                          "question": subject["question"], "control": "Select an independent, preserved public behavior from the pinned change.",
                          "scope": "Register a public caller and its preservation control before measuring the two original deployments. Attempt the routine formal route and record its first result on each revision.",
                          "settings": settings, "subject": subject["id"], "assessment": row["assessment"]["id"],
                          "effortBasis": {"generate": rating["factor"], "setup": subject["needsOnBothSides"],
                                          "domain": rating["reconsiderWhen"]}})
    if not positions:
        raise ValueError(f"no complete executable assessment in this cohort: {withheld}")
    return {**survey, "round": str(ordinal), "positions": positions, "withheldAtRegistration": withheld,
            "requires": [] if ordinal == 1 else ["1"],
            "decision": "Follow the next merge by merge time in each repository from its assessed source changes to the published review.",
            "accepts": "Keep original pins, caller selection, deployment bindings, preservation controls, per-side grades, costs and first blockers. Freeze case outputs before comparison with the evaluator's expectations.",
            "policy": {"budget": "park"},
            "allowanceCents": {**survey["allowanceCents"], "evaluation": len(positions) * sum(reservation.values())},
            "phaseReservationsCents": reservation,
            "views": {"case-only": {"mode": "blind", "snapshot": snapshot, "narrow": True,
                                    "assets": [asset("review-protocol.md", "hint")]}}}


def include_handoff_repair(wave):
    repair = json.loads((HERE / "pin-history-repair.json").read_bytes())
    first = repair["firstAttempt"]
    receipt, _, _ = merge_wave_view.read_seal(ROOT, Path(first["seal"]), wave["parent"])
    member, = [m for m in receipt["members"] if m["mergeIntake"]["observation"] == repair["observation"]]
    if member["outcome"]["state"] != "blocked" or member["outcome"]["why"] != first["refusal"]:
        raise ValueError("the verified handoff must name its original blocked membership")
    previous = json.loads((ROOT / member["mergeIntake"]["path"]).read_bytes())
    position = next(p for p in previous["positions"] if p["position"] == member["position"])
    common = wave["views"]["case-only"]
    common["assets"].append(asset("qualification.md", "hint"))
    wave["views"]["recovered-handoff"] = {
        **common, "mode": "assisted-assets",
        "assets": [*common["assets"], asset("pin-history-handoff.md", "hint"), asset("pin-history-repair.json", "receipt")]}
    wave["positions"].append({
        **position, "members": [{"view": "recovered-handoff", "attempt": "reassessment", "assessment": "recovered-handoff",
                                 "of": {"round": receipt["round"], "slot": member["slot"]}, "repairInformed": True,
                                 "reason": "The pin history reader now reproduces the original input lock and both ready tasks.",
                                 "changedInputs": ["Collector-backed handoff replay on the same two upstream revisions."]}]})
    wave["allowanceCents"]["evaluation"] = len(wave["positions"]) * sum(wave["phaseReservationsCents"].values())
    wave["decision"] = ("Assess the second merge in each repository, measure which prepared artifacts its caller uses, "
                        "and follow the separately named recovered handoff to a review.")


def focused_reassessments(survey, reservation):
    import effort_policy

    family = Path("llm-dlc/loops/rounds") / survey["parent"]
    keys = {"jackson-1772": "empty-builder", "text-770": "single-character", "text-768": "recording-matcher",
            "json-1083": "fragment-spelling", "json-1078": "slash-control"}
    originals, latest, held = {}, {}, set()
    for n in ("1", "2"):
        result, = (ROOT / family / n / "results").glob("*.json")
        seal, _, _ = merge_wave_view.read_seal(ROOT, result.relative_to(ROOT), survey["parent"])
        for member in seal["members"]:
            pos = member["position"]
            if member["attempt"] == "first":
                originals[pos] = (seal["round"], member)
            if member["outcome"]["state"] == "held-by-policy":
                held.add(pos)
            if member["outcome"].get("evidence"):
                latest[pos] = member
    if set(keys) & held or set(keys) - latest.keys():
        raise ValueError("each focus needs a released prior review and an eligible position")
    source = json.loads((HERE / "wave-1.json").read_bytes())
    cfg = effort_policy.for_request(ROOT)
    config = cfg["configRef"]
    views, positions = {}, []
    for pos, key in keys.items():
        n, original = originals[pos]
        registration = json.loads((ROOT / original["mergeIntake"]["path"]).read_bytes())
        previous = next(p for p in registration["positions"] if p["position"] == pos)
        previous = {k: v for k, v in previous.items() if k != "settings"}
        evidence = latest[pos]["outcome"]["evidence"]
        review = Path(evidence["review"])
        if hashlib.sha256((ROOT / review).read_bytes()).hexdigest() != evidence["reviewSha256"]:
            raise ValueError(f"the prior review for {pos} differs from its seal")
        case = review.parent
        hint = f"focused/{key}.md"
        roles = {case / "review.md": "previous-report", case / "evidence-notes.md": "receipt",
                 case / "plan.json": "registration", case / "public/runtime.json": "registration",
                 case / "public/comparison.json": "registration", case / "public/caller/PublicCaller.java": "caller"}
        # The qualifier reopens the readiness producer's receipt even in a narrowed checkout.
        setup = json.loads((ROOT / case / "handoff.json").read_bytes())
        for task in setup["tasks"]:
            receipt = json.loads((ROOT / task["receipt"]).read_bytes())
            job = receipt["resolvedBy"]["job"]
            path = Path("verification/results") / job[:4] / job[4:6] / job[6:8] / job / "result.json"
            roles[path] = "receipt"
        views[key] = {"mode": "assisted-assets", "narrow": True, "snapshot": source["views"]["case-only"]["snapshot"],
                      "assets": [asset(hint, "hint"), asset("qualification.md", "hint"),
                                 *[asset(ROOT / path, role) for path, role in roles.items()]]}
        title = (HERE / hint).read_text().splitlines()[0].removeprefix("# ")
        positions.append({**previous, "question": title, "tier": "transfer",
                          "scope": "Register the focused questions before measurement and qualify the bounded predicate on the original deployment.",
                          "control": "Preregister and measure the independent preservation control in the supplied case note on each revision.",
                          "effortBasis": {"generate": "Adapt a sealed caller and its upstream fixture to the narrower question.",
                                          "setup": "Verify the same prepared inputs and case-specific deployment.",
                                          "domain": "Bind fresh original-JVM observations and independently qualify the bounded claim."},
                          "members": [{"view": key, "attempt": "reassessment", "assessment": key,
                                       "of": {"round": n, "slot": original["slot"]}, "repairInformed": True,
                                       "reason": title + ".",
                                       "changedInputs": [str(HERE.relative_to(ROOT) / hint),
                                                         f"Prior published evidence {evidence['reviewSha256']} from {latest[pos]['slot']}."]}]})
    return {**survey, "round": "3", "requires": ["1", "2"], "views": views, "positions": positions,
            "decision": "Can focused public calls close the remaining fixture and preservation questions and independently qualify the fix-side candidates?",
            "accepts": "Retain each prior seal, one case owner per merge, per-revision grades, original class and archive bindings, costs and the first remaining operation.",
            "policy": {"budget": "park"}, "phaseReservationsCents": reservation,
            "effortPolicy": {"policy": cfg["policy"], "config": config["path"], "sha256": config["sha256"]},
            "allowanceCents": {**survey["allowanceCents"], "evaluation": len(positions) * sum(reservation.values())}}


def registration_reassessments(survey, reservation):
    import effort_policy
    import merge_intake

    family = Path("llm-dlc/loops/rounds") / survey["parent"]
    seals = [merge_wave_view.read_seal(ROOT, next((family / n / "results").glob("*.json")), survey["parent"])[0]
             for n in ("1", "2", "3")]
    held = {m["mergeIntake"]["merge"] for s in seals for m in s["members"] if m["outcome"]["state"] == "held-by-policy"}
    last = seals[-1]
    repair = json.loads((HERE / "registration-repair.json").read_bytes())
    replays = {r["slot"]: r for r in repair["replays"]}
    stops = {m["slot"]: m for m in last["members"] if m["outcome"]["state"] == "blocked"}
    if last["sealSha256"] != repair["seal"] or not stops or set(stops) != set(replays):
        raise ValueError("the registration replays must identify the blocked memberships of the third seal")

    positions, views = [], {}
    for slot, m in stops.items():
        replay = replays[slot]
        if m["mergeIntake"]["merge"] in held or replay["sealedStop"] != m["outcome"]["why"] or not replay["eligible"]:
            raise ValueError("a successor needs a released subject and a reproduced change in eligibility")
        prior = merge_intake.registration(ROOT, m["mergeIntake"])
        position, = [p for p in prior["positions"] if p["position"] == m["position"]]
        key = m["assessment"] + "-registered"
        hint = asset(f"recovery/{m['assessment']}.md", "hint")
        previous_view = prior["views"][m["requested"]["view"]]
        paths = {a["path"]: a for a in previous_view["assets"]}
        def add(path, role):
            item = asset(ROOT / path, role)
            paths[item["path"]] = item

        add(Path(m["case"]) / "plan.json", "registration")
        if paths[m["case"] + "/plan.json"]["sha256"] != replay["planSha256"]:
            raise ValueError("the unanswered plan changed after the seal")
        setup = json.loads((ROOT / replay["setup"]["request"]).read_bytes())
        case, = setup["cases"]
        if case["revisions"] != replay["revisions"] or case["pullRequest"].lower() != m["url"]:
            raise ValueError("only this PR's single-case setup inputs belong in its view")
        routing = setup["routingIndex"]
        add(routing["path"], "registration")
        if paths[routing["path"]]["sha256"] != routing["sha256"]:
            raise ValueError("the original setup routing index differs from the request")
        for name in (setup["batch"] + "-pin", setup["batch"]):
            mapping = Path("verification/batches") / (name + ".json")
            add(mapping, "receipt")
            for path in sorted((ROOT / mapping.parent / "history" / name / "views").glob("*.json")):
                add(path, "receipt")
            for row in json.loads((ROOT / mapping).read_bytes())["rows"].values():
                for attempt in row["history"]:
                    job = attempt["job"]
                    day = Path(job[:4]) / job[4:6] / job[6:8]
                    add(Path("verification/jobs") / day / (job + ".json"), "registration")
                    add(Path("verification/results") / day / job / "result.json", "receipt")
        paths[hint["path"]] = hint
        views[key] = {**previous_view, "assets": list(paths.values())}
        positions.append({**position, "members": [{"view": key, "attempt": "reassessment", "assessment": key,
                          "of": {"round": last["round"], "slot": slot}, "repairInformed": True,
                          "reason": f"The registration replay admitted all {len(replay['eligible'])} previously unexecuted claims against the original setup.",
                          "changedInputs": [hint["path"], f"Sealed plan SHA-256 {replay['planSha256']}.",
                                            "The earlier registration, its case-specific routing index, batch maps and collectors are allocated."]}],
                          "scope": "Check the repaired registration before setup. Exercise the public fixture and its preservation control on both revisions, then qualify the bounded target or record its first unsupported operation."})
    config = effort_policy.for_request(ROOT)
    return {**survey, "round": "4", "requires": [s["round"] for s in seals], "positions": positions, "views": views,
            "decision": "Do the three admitted registration repairs reach the original JVM fixtures and a qualified fix-side verdict?",
            "accepts": "Account for the two original pins, actual caller and control bytes, checker result, qualified target or first stop, unchanged setup owner, and fresh work under each named successor.",
            "effortPolicy": {"policy": config["policy"], "config": config["configRef"]["path"], "sha256": config["configRef"]["sha256"]},
            "policy": {"budget": "park"}, "phaseReservationsCents": reservation,
            "allowanceCents": {**survey["allowanceCents"], "evaluation": len(positions) * sum(reservation.values())}}


def packaged_caller_reassessment(survey, reservation):
    import effort_policy
    import merge_intake
    from project_evidence import JobOutput

    family = Path("llm-dlc/loops/rounds") / survey["parent"]
    result, = (family / "4/results").glob("*.json")
    seal, _, line = merge_wave_view.read_seal(ROOT, result, survey["parent"])
    record = json.loads((HERE / "registration-evidence.json").read_bytes())
    row, = [r for r in record["members"] if r["failedTargetJobs"]]
    member, = [m for m in seal["members"] if m["slot"] == row["slot"]]
    if not (record["seal"] == seal["sealSha256"] and member["outcome"]["state"] == "reported"
            and row["publication"] == member["outcome"]["evidence"]
            and row["failedTargetJobs"]["fix"]["localTargetStatus"] == "established"
            and row["formal"]["sides"]["fix"]["qualifiedTarget"] is None):
        raise ValueError("a packaged-caller replay needs the sealed publication and the stopped landed target")
    prior = merge_intake.registration(ROOT, member["mergeIntake"])
    position, = [p for p in prior["positions"] if p["position"] == member["position"]]
    previous = prior["views"][member["assessment"]]
    case = Path(member["case"])
    key = "packaged-caller-qualification"
    hint = asset("recovery/packaged-caller.md", "hint")
    assets = {a["path"]: a for a in previous["assets"] if a["path"].startswith(
              ("verification/jobs/", "verification/results/", "verification/batches/")) or a["path"].endswith(".routing.json")}

    def add(path, role):
        item = asset(ROOT / path, role)
        assets[item["path"]] = item
        return item["sha256"]

    for path, role in (("plan.json", "registration"), ("caller-target.json", "registration"),
                       ("handoff.json", "receipt"), ("review.md", "previous-report"), ("evidence-notes.md", "receipt"),
                       ("public/comparison.json", "registration"), ("public/runtime.json", "registration")):
        add(case / path, role)
    anchor = json.loads((ROOT / case / "caller-target.json").read_bytes())
    for name, sha in anchor["targetInputs"].items():
        if add(case / "public" / name, "caller" if name.startswith("caller/") else "registration") != sha:
            raise ValueError(f"the sibling's registered target input differs: {name}")
    for item in anchor["previousReceipts"].values():
        if add(case / item["path"], "receipt") != item["sha256"]:
            raise ValueError("the first native receipt differs from the sibling registration")
    for task in json.loads((ROOT / case / "handoff.json").read_bytes())["tasks"]:
        job = JobOutput(ROOT, task["job"], {"where": "other-head", "commit": line})
        if add(job.directory / "result.json", "receipt") != task["jobReceiptSha256"]:
            raise ValueError("the setup producer's collector receipt changed")
        ready = json.loads((ROOT / task["receipt"]).read_bytes())
        resolver = JobOutput(ROOT, ready["resolvedBy"]["job"], {"where": "other-head", "commit": line})
        if add(task["receipt"], "receipt") != hashlib.sha256(resolver.output(task["receipt"])).hexdigest():
            raise ValueError("the readiness receipt differs from its resolver")
        add(resolver.directory / "result.json", "receipt")
        # Allocate only the files the collector needs for this case's inventories, including a patch
        # when the producer's output exists only as a hunk in that patch.
        for output in task["outputs"]:
            name = output["path"]
            if hashlib.sha256(job.output(name)).hexdigest() != output["sha256"]:
                raise ValueError(f"the handoff and collector disagree on {name}")
            for path in (job.directory / "outputs" / name, Path(name)):
                if (ROOT / path).is_file() and hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == output["sha256"]:
                    add(path, "receipt")
                    break
            else:
                add(job.directory / (job.receipt.get("changesDiff") or "changes.diff"), "receipt")
    assets[hint["path"]] = hint
    view = {**previous, "assets": list(assets.values())}
    arm = {"view": key, "attempt": "reassessment", "assessment": key, "of": {"round": "4", "slot": member["slot"]},
           "repairInformed": True, "reason": "The first checker now records package-relative caller identities for the independent target.",
           "changedInputs": [hint["path"], f"Sealed predecessor review {row['publication']['reviewSha256']}.",
                             "The sibling caller, target inputs and the collector bytes of its original setup inventories are allocated."]}
    position = {**position, "members": [arm], "question": "Can the packaged singleton caller qualify the fix-side edit-distance result?",
                "control": "Observe the ASCII equal and unequal scores independently on each revision.",
                "scope": "Exercise the repaired caller inventory on the same pins, source, guard and bounds. Publish the independent target through its ordinary receipt checks."}
    config = effort_policy.for_request(ROOT)
    return {**survey, "round": "5", "requires": ["1", "2", "3", "4"], "positions": [position], "views": {key: view},
            "decision": "Does recording the packaged caller by its full JAR member name let the independent target qualify the landed singleton score?",
            "accepts": "Keep the sealed predecessor, bind both fresh native receipts to the original deployments, and report the published verdicts, independent JVM controls and first remaining operation.",
            "effortPolicy": {"policy": config["policy"], "config": config["configRef"]["path"], "sha256": config["configRef"]["sha256"]},
            "policy": {"budget": "park"}, "phaseReservationsCents": reservation,
            "allowanceCents": {**survey["allowanceCents"], "evaluation": sum(reservation.values())}}



if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ordinal", type=int, choices=(1, 2, 3, 4, 5))
    args = parser.parse_args()
    destination = HERE / f"wave-{args.ordinal}.json"
    if destination.exists():
        parser.error(f"the wave is already frozen at {destination}")
    base = json.loads((HERE / "survey.json").read_bytes())
    base["at"] = utc()
    snapshot = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    policy = json.loads(subprocess.check_output(
        [sys.executable, str(ROOT / "llm-dlc/tools/brief_queue.py"), "assembly"], cwd=ROOT))["policy"]
    reserved = {stage: proof_line.reservation(policy, stage) for stage in ("generate", "setup", "domain")}
    if args.ordinal == 5:
        wave = packaged_caller_reassessment(base, reserved)
    elif args.ordinal == 4:
        wave = registration_reassessments(base, reserved)
    elif args.ordinal == 3:
        wave = focused_reassessments(base, reserved)
    else:
        wave = register(base, merge_project.survey(ROOT, base), args.ordinal, snapshot, reserved)
        if args.ordinal == 2:
            include_handoff_repair(wave)
    destination.write_text(json.dumps(wave, indent=2) + "\n")
