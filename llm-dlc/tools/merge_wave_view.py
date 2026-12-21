"""Read sealed watcher outcomes and their evidence into a frozen merge census."""
from __future__ import annotations

from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
import subprocess

import merge_intake
import merge_portfolio
import project_pr
import project_review
import project_routing
import proof_line
import rounds


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *map(str, args)], check=True, capture_output=True).stdout


def blob(root, rev, path):
    merge_intake.local(root, path)
    return git(root, "show", f"{rev}:{path}")


def seconds(start, end):
    return int((datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds())


def stamp(raw):
    return hashlib.sha256(raw).hexdigest()


def committed(root, path):
    raw = merge_intake.local(root, path).read_bytes()
    if raw != blob(root, "HEAD", path):
        raise ValueError(f"uncommitted evidence differs from the checkout's revision: {path}")
    return json.loads(raw)


def deployment(root, rev, case, member, review):
    deploy_path = case / review["originalDeployment"]
    raw = blob(root, rev, deploy_path)
    deployed = json.loads(raw)
    hand_path = case / "handoff.json"
    hand_raw = blob(root, rev, hand_path)
    hand = json.loads(hand_raw)
    if (deployed["revisions"] != member["revisions"] or hand["revisions"] != member["revisions"]
            or deployed["inputLockSha256"] != hand["lockSha256"]):
        raise ValueError(f"the original deployments differ from the pinned setup: {case}")
    tasks = []
    for task in hand["tasks"]:
        item = {k: task[k] for k in ("task", "job", "jobReceiptSha256", "receipt", "testsExecuted") if k in task}
        item["sides"] = {}
        for out in task.get("outputs", []):
            contents = out.get("contents", {})
            side = contents.get("step")
            if side in ("parent", "fix") and contents.get("revision") == member["revisions"][side]:
                item["sides"][side] = {"path": out["path"], "sha256": out["sha256"], "revision": contents["revision"]}
        tasks.append(item)
    callers = []
    for attempt in review.get("attempts", []):
        observation_path = case / "runs" / attempt["job"] / "observations.json"
        if not git(root, "ls-tree", rev, "--", observation_path):
            continue
        observed_raw = blob(root, rev, observation_path)
        observed = json.loads(observed_raw)
        for name, evidence in observed.get("deployments", {}).items():
            callers.append({"deployment": name, "job": attempt["job"], "path": str(observation_path),
                            "sha256": stamp(observed_raw), "sources": observed["inputs"], "classes": evidence["callerClasses"],
                            "recordsBySide": dict(Counter(r["side"] for r in evidence["observations"]))})
    plan_path = case / "plan.json"
    first = git(root, "log", "--diff-filter=A", "--format=%H", rev, "--", plan_path).decode().splitlines()[-1]
    plan_raw = blob(root, first, plan_path)
    earliest = json.loads(plan_raw)
    return {"originalDeployment": {"path": str(deploy_path), "sha256": stamp(raw),
                                  "orderedClasspaths": deployed["orderedClasspaths"], "jdk": deployed["jdk"]},
            "setup": {"path": str(hand_path), "sha256": stamp(hand_raw), "lockSha256": hand["lockSha256"], "tasks": tasks,
                      "provenance": hand["setup"]},
            "callerReadbacks": callers, "planSha256": review.get("planSha256"),
            "earliestPlan": {"path": str(plan_path), "revision": first, "sha256": stamp(plan_raw),
                             "roles": earliest.get("environments", {})},
            "qualifiedRoles": review.get("environmentAdmission", {}).get("prepared", {})}


def read_seal(root, path, parent):
    receipt = committed(root, path)
    name = receipt["round"]
    directory = rounds.folder(parent, name)
    if (receipt["schema"] != rounds.RESULTS or receipt["parent"] != parent
            or path != directory / "results" / (receipt["sealSha256"] + ".json")):
        raise ValueError("the round receipt belongs to another family or seal")
    plan = rounds.normalized(committed(root, directory / "declaration.json"))
    members = rounds.memberships(plan)
    outcomes = {m["slot"]: m["outcome"] for m in receipt["members"]}
    if (plan["parent"] != parent or plan["round"] != name or receipt["planSha256"] != plan["planSha256"]
            or [m["slot"] for m in members] != [m["slot"] for m in receipt["members"]]
            or rounds.seal_of(plan, outcomes) != receipt["sealSha256"]):
        raise ValueError("the returned memberships do not reproduce the sealed plan and outcomes")
    ancestry = subprocess.run(["git", "-C", str(root), "merge-base", "--is-ancestor", receipt["line"], "HEAD"],
                              capture_output=True)
    if ancestry.returncode == 0:
        return receipt, members, receipt["line"]
    # A trace attachment can rewrite the commits between release and seal. Only a synchronous
    # source handoff can establish its complete evidence here without the original commit.
    if (receipt["costs"]["executions"] or receipt["costs"]["totals"]["starts"] != 0
            or any(m["operation"] != "delegate" or m["outcome"]["state"] != "reported"
                   or m["outcome"].get("newStarts") != 0 or not m["outcome"].get("evidence") for m in receipt["members"])):
        raise ValueError("the sealed execution line is outside this checkout's ancestry")
    additions = git(root, "log", "--diff-filter=A", "--format=%H", "HEAD", "--", path).decode().splitlines()
    if len(additions) != 1 or json.loads(blob(root, additions[0], path)) != receipt:
        raise ValueError("the exact seal needs one introduction in the landed history")
    parents = git(root, "show", "-s", "--format=%P", additions[0]).decode().split()
    if len(parents) != 1:
        raise ValueError("the seal does not identify a unique landed release")
    return receipt, members, parents[0]


def queue_events(root, line, entry, start, end):
    folder = "llm-dlc/loops/queue-journal"
    dates = [f"{folder}/{d}" for d in git(root, "ls-tree", "--name-only", f"{line}:{folder}").decode().splitlines()
             if start[:10] <= d <= end[:10]]
    if not dates:
        return []
    try:
        result = git(root, "grep", "-l", "-F", "-e", entry, line, "--", *dates)
    except subprocess.CalledProcessError as exc:
        if exc.returncode == 1:
            return []
        raise
    paths = [p.split(":", 1)[1] for p in result.decode().splitlines()]
    return [(p, json.loads(blob(root, line, p))) for p in paths]


def source_owner(root, line, member, outcome, case, origin):
    """Recover a synchronous publication from its independent membership, admission and queue transition."""
    directory = rounds.folder(*origin["wave"])
    record = json.loads(blob(root, line, directory / "members" / (member["slot"] + ".json")))
    link = record["existingIntake"]
    evidence = outcome["evidence"]
    pair = json.loads(blob(root, line, case / "comparison.json"))
    admission = json.loads(blob(root, line, case / "admission.json"))
    handoff = json.loads(blob(root, line, case / "handoff.json"))
    plan = blob(root, line, case / "plan.json")
    raw = blob(root, line, case / "review.json")
    review = json.loads(raw)
    entry = outcome["entry"]
    if not (pair["mergeIntake"] == origin and pair["entry"] == link["entry"] == record["entry"] == entry
            and link["case"] == record["case"] == admission["case"] == str(case)
            and record["mergeIntake"] == member["mergeIntake"] and record["pinned"] == member["revisions"]
            and pair["before"] == member["revisions"]["parent"] and pair["after"] == member["revisions"]["fix"]
            and link["subscription"] == origin["subscription"] and link["publication"] == evidence
            and admission["assessment"] == pair["assessment"] == member["assessment"]
            and admission["generation"] == link["generation"]):
        raise ValueError(f"the source submission differs from its sealed queue owner: {member['slot']}")
    if not (admission["handoff"] == "source-handoff" and review["evidenceClass"] == "pinned-source"
            and admission["newProofJobs"] == admission["newSetupTasks"] == link["newStarts"] == outcome["newStarts"] == 0
            and review["claims"] == review["attempts"] == handoff["tasks"] == []):
        raise ValueError(f"the registered handoff is not a zero-start source publication: {member['slot']}")
    if not (stamp(raw) == link["sourceReviewSha256"] == evidence["reviewSha256"]
            and handoff["revisions"] == member["revisions"] and project_routing.digest(review["routing"]) == pair["routingSha256"]
            and project_review.matches_source_handoff(pair, review, admission, handoff, json.loads(plan), stamp(plan))):
        raise ValueError(f"the landed bytes differ from the sealed source evidence: {member['slot']}")
    completions = []
    for path, event in queue_events(root, line, entry, pair["submittedAt"], record["admitted"]["at"]):
        after = event.get("after") or {}
        if (event.get("name") == entry and event.get("action") == "transition" and after.get("state") == "done"
                and after.get("generation") == link["generation"] and after.get("runs") == {}
                and "source-handoff" in after.get("done", []) and "publish" in after["done"]):
            completions.append((path, event["time"]))
    if len(completions) != 1:
        raise ValueError(f"expected the completed original queue generation for {entry}")
    return {"entry": entry, "generation": link["generation"], "newStarts": 0, "newProofJobs": 0, "newSetupTasks": 0,
            "transition": completions[0][0], "completedAt": completions[0][1], "submittedAt": pair["submittedAt"]}


def publication(root, line, member, outcome, case, origin, *, rewritten=False):
    """Keep a failed round disposition even when its exact project review reached Git."""
    evidence = outcome.get("evidence")
    path = case / "review.json"
    if evidence:
        if evidence["review"] != str(path):
            raise ValueError(f"the round names a different review for {member['slot']}")
        rev = line if rewritten else evidence["commit"]
        if not rewritten:
            git(root, "merge-base", "--is-ancestor", rev, line)
    else:
        if not (outcome.get("blocker") == "land" or outcome["state"] == "refused"):
            return None
        rev = line
        if not git(root, "ls-tree", rev, "--", path):
            return None
        pair = json.loads(blob(root, rev, case / "comparison.json"))
        if pair.get("mergeIntake") != origin:
            return None
    raw = blob(root, rev, path)
    review = json.loads(raw)
    if (review.get("state") != "reported" or review.get("revisions") != member["revisions"]
            or review.get("assessment") != member["assessment"]
            or project_pr.canonical(review["url"]) != project_pr.canonical(member["url"])
            or evidence and stamp(raw) != evidence["reviewSha256"]):
        raise ValueError(f"the retained review does not match {member['slot']}")
    synchronous = evidence and outcome.get("newStarts") == 0 and review.get("sourceEvidence")
    commit, at = (None, None) if rewritten or synchronous else git(
        root, "log", "-1", "--format=%H %cI", rev, "--", path).decode().strip().split()
    claims = []
    qualified = {q["id"]: q for q in review.get("qualifiedQuestions", [])}
    for claim in review.get("claims", []):
        sides = {side: claim["sides"].get(side, {}).get("kind", "open") for side in ("parent", "fix")}
        question = qualified.get(claim["id"], {})
        open_checks = {}
        for side, result in claim["sides"].items():
            target = question.get("formal", {}).get(side, {})
            if target.get("status") in ("open", "unresolved"):
                open_checks[side] = target.get("firstOperation") or question.get("firstOperation")
            elif not target and result.get("formalConclusion") == "open":
                open_checks[side] = result.get("checkerBlocker")
        claims.append({"id": claim["id"], "sides": sides, "verdict": question.get("verdict"), "role": claim.get("role"),
                       "formal": question.get("formal", {}) if member["operation"] == "delegate" else {},
                       "pairedFormal": member["operation"] == "delegate" and bool(question.get("pairedFormal")),
                       **({"openChecks": open_checks} if open_checks else {}),
                       "firstOperation": question.get("firstOperation")})
    attempts = [{k: a[k] for k in ("job", "receiptSha256", "sourceCommit", "status", "finishedAt", "evidence") if k in a}
                for a in review.get("attempts", [])]
    result = {"path": str(path), "revision": rev, "sha256": stamp(raw), "publicationCommit": commit,
              "publishedAt": at, "basis": "sealed membership" if evidence else "same wave's landed review",
              "outcome": review.get("primaryOutcome"), "limitations": review.get("limitation"),
              "claims": claims, "attempts": attempts}
    if rewritten or synchronous:
        owner = source_owner(root, line, member, outcome, case, origin)
        result.update(revision=evidence["commit"], landedTree=git(root, "rev-parse", f"{line}^{{tree}}").decode().strip(),
                      sourceOwner=owner, publishedBy=owner["completedAt"], basis="sealed source digest and original queue completion")
    if attempts and all(a.get("finishedAt") for a in attempts):
        finish = max(a["finishedAt"] for a in attempts)
        result["lastCollectionFinishToPublicationSeconds"] = seconds(finish, at)
    if review.get("sourceEvidence"):
        result["sourceEvidence"] = review["sourceEvidence"]
    if review.get("originalDeployment") and member["operation"] == "delegate":
        result.update(deployment(root, rev, case, member, review))
    return result


def checked_launch(case, member, generation, path, event, decision):
    """Check a single recorded invocation against its original effort decision."""
    stage = event["stage"]
    decision_path = case / "assembly" / generation / f"effort-{stage}.json"
    if (event["intakeEffortReceipt"] != str(decision_path) or event["intakeEffortSha256"] != proof_line.digest(decision)
            or event["generation"] != generation or decision["stage"] != stage
            or decision["revisions"] != member["revisions"] or decision["wave"] != member["mergeIntake"]["sha256"]):
        raise ValueError(f"the {stage} launch and its effort decision disagree: {case}")
    launch = {"run": event["producer"], "phase": stage, "startEvent": path, "effortReceipt": str(decision_path),
              "toolRevision": event.get("toolRevision"), "at": decision["at"], "requested": decision["requested"],
              "invocation": decision["selectedInvocation"], "automaticIncrease": decision["automaticIncrease"],
              "evidence": decision["evidence"], "reason": decision["reason"]}
    if decision.get("policy") and decision["policy"] != "merged-subject-effort/v1":
        launch["policy"] = decision["policy"]
        if "policyConfig" in decision:
            launch["policyConfig"] = decision["policyConfig"]
        if "operatorOverride" in decision:
            launch["operatorOverride"] = decision["operatorOverride"]
        if "override" in decision:
            launch["override"] = decision["override"]
    return launch


def check_run(case, stage, run, launch):
    if launch["run"] != run["run"] or any(run[k] != launch["invocation"][k] for k in ("client", "model")):
        raise ValueError(f"the {stage} launch and its effective invocation disagree: {case}")


def phase_launches(root, line, case, member, generation):
    directory = case / "assembly" / generation
    launches = {}
    for path in git(root, "ls-tree", "-r", "--name-only", line, "--", directory).decode().splitlines():
        if len(Path(path).stem) != 64 or not path.endswith(".json"):
            continue
        event = json.loads(blob(root, line, path))
        if event.get("action") != "start" or not event.get("intakeEffortReceipt"):
            continue
        stage = event["stage"]
        decision_path = directory / f"effort-{stage}.json"
        decision = json.loads(blob(root, line, decision_path))
        launches[stage] = checked_launch(case, member, generation, path, event, decision)
    return launches


def executions(root, line, case, member, outcome, charges):
    effective = outcome.get("effective") or {}
    runs = effective.get("runs", {})
    if not runs:
        return []
    launches = phase_launches(root, line, case, member, effective["generation"])
    rows = []
    for stage, run in runs.items():
        launch = launches[stage]
        check_run(case, stage, run, launch)
        charge = charges[run["run"]]
        if charge["phase"] != stage:
            raise ValueError(f"cost attributed to another phase: {run['run']}")
        rows.append({**run, **launch, "usage": charge})
    return sorted(rows, key=lambda r: r["at"])


def cost(rows):
    measurements = {x["run"]: x for x in rows}.values()
    return {"executions": len(measurements), **{key: round(sum(x.get(key, 0) for x in measurements), 6)
            for key in ("actualUsd", "estimatedUsd", "reservedUsd", "turns", "unknownTurns")},
            "unpricedExecutions": sum(bool(x.get("unpriced")) for x in measurements)}


def policy_hold(row, disposition):
    row.update(operatingState="held-by-policy", firstBlocker=None, nextAction=rounds.POLICY_NOTE,
               policyHold={"policy": disposition["policy"], "stage": disposition.get("stage"),
                           "reason": disposition["why"]})


def apply_round(root, view, request, path):
    receipt, members, line = read_seal(root, path, request["parent"])
    if any(w["round"] == receipt["round"] for w in view["waves"]):
        raise ValueError("the project view already includes this round")
    if view["waves"] and receipt["sealedAt"] < view["asOf"]:
        raise ValueError("supply the sealed rounds in time order")
    registrations = {(m["mergeIntake"]["path"], m["mergeIntake"]["sha256"]) for m in members}
    if len(registrations) != 1:
        raise ValueError("the round does not share a frozen intake registration")
    source, sha = registrations.pop()
    wave = merge_intake.registration(root, {"path": source, "sha256": sha})
    if (wave["watermark"] != view["watermark"] or
            merge_intake.declaration(root, source)["planSha256"] != receipt["planSha256"]):
        raise ValueError("the frozen registration differs from the returned round or its population frontier")
    by_identity = {r["identity"]: r for repo in view["repositories"].values() for r in repo["rows"]}
    charges = {c["run"]: c for c in receipt["costs"]["executions"]}
    previous_runs = {phase["run"] for row in by_identity.values() for item in row.get("waveHistory", []) for phase in item["phases"]}
    assigned = set()
    pools = {p: [] for p in merge_intake.POOLS}
    for m, returned in zip(members, receipt["members"], strict=True):
        link = m["mergeIntake"]
        row = by_identity[link["merge"]]
        if (link != returned.get("mergeIntake") or row["observation"] != link["observation"]
                or row["enrollment"] != link["enrollment"] or row["comparison"] != link["comparison"]
                or row["pin"] != [m["revisions"]["parent"], m["revisions"]["fix"]]):
            raise ValueError(f"membership and census describe different merge observations: {m['slot']}")
        pair = {"url": m["url"], "kind": "landed", "before": row["pin"][0], "after": row["pin"][1]}
        if m["assessment"]:
            pair["assessment"] = m["assessment"]
        case = project_pr.folder(pair)
        if returned.get("case"):
            case = Path(returned["case"])
        elif returned["outcome"].get("evidence"):
            case = Path(returned["outcome"]["evidence"]["review"]).parent
        if case not in (project_pr.folder(pair), project_pr.folder({**pair, "variant": "landed"})):
            raise ValueError(f"the returned case belongs to a different comparison: {case}")
        outcome = returned["outcome"]
        origin = {**link, "wave": [request["parent"], receipt["round"]], "slot": m["slot"]}
        report = publication(root, line, m, outcome, case, origin, rewritten=line != receipt["line"])
        phases = executions(root, line, case, m, outcome, charges)
        for phase in phases:
            phase["chargedHere"] = phase["run"] not in assigned and phase["run"] not in previous_runs
            if phase["chargedHere"]:
                pools[link["pool"]].append(phase["usage"])
            assigned.add(phase["run"])
        history = row.setdefault("waveHistory", [])
        item = {"round": receipt["round"], "seal": receipt["sealSha256"], "slot": m["slot"],
                "attempt": m["attempt"], "assessment": m["assessment"], "operation": m["operation"],
                "pool": link["pool"], "state": outcome["state"], "why": outcome.get("why"),
                "phases": phases, "publication": report, **{k: m[k] for k in ("of", "reason", "repairInformed") if k in m}}
        history.append(item)
        row["effectiveEffort"] = {p["phase"]: p["invocation"] for p in phases}
        row["cost"] = cost([p["usage"] for entry in history for p in entry["phases"] if p["chargedHere"]])
        row["cost"]["settledUsd"] = row["cost"]["actualUsd"]
        row["requestedEffort"] = m.get("settings")
        if phases:
            item["queueToFirstPhaseSeconds"] = seconds(receipt["waited"]["since"], phases[0]["at"])
        if report:
            row["operatingState"] = "published"
            pub_ref = {k: report[k] for k in ("path", "sha256", "revision")}
            existing_pubs = list(row.get("publication") or [])
            if len(history) > 1 and any(h.get("slot") != m["slot"] and h.get("publication") for h in history[:-1]):
                if pub_ref not in existing_pubs:
                    existing_pubs.append(pub_ref)
                row["publication"] = existing_pubs
            else:
                row["publication"] = [pub_ref]
            row["attempts"] = list(dict.fromkeys([*row["attempts"], *(a["job"] for a in report["attempts"])]))
            row["nextAction"] = report["limitations"] or "Read the pinned review and its open obligations."
            row["firstBlocker"] = None
        elif outcome["state"] == "held-by-policy":
            policy_hold(row, outcome)
        else:
            row["operatingState"] = "blocked"
            row["nextAction"] = outcome.get("next") or "Resolve the recorded first blocker before a named reassessment."
        if outcome.get("why") and outcome["state"] != "held-by-policy":
            row["firstBlocker"] = {"stage": outcome.get("blocker") or outcome["state"], "reason": outcome["why"]}
        if len(history) > 1 and len({h["slot"] for h in history}) > 1:
            by_slot = row.setdefault("bySlot", {})
            for h in history:
                by_slot[h["slot"]] = {
                    "round": h["round"], "assessment": h["assessment"], "state": h["state"],
                    "effectiveEffort": {p["phase"]: p["invocation"] for p in h["phases"]},
                    "publication": {k: h["publication"][k] for k in ("path", "sha256", "revision")} if h.get("publication") else None,
                }
            by_slot[m["slot"]]["requestedEffort"] = m.get("settings")
    if assigned != set(charges):
        raise ValueError("the sealed round has executions unaccounted for by its membership")
    elapsed = seconds(receipt["waited"]["since"], receipt["waited"]["until"])
    reported = receipt["denominator"]["byOutcome"].get("reported", 0)
    view["waves"].append({"round": receipt["round"], "seal": receipt["sealSha256"], "receipt": str(path),
                          "line": receipt["line"], "readTree": git(root, "rev-parse", f"{line}^{{tree}}").decode().strip(),
                          "waited": receipt["waited"], "denominator": receipt["denominator"],
                          "registration": {"path": source, "sha256": sha}, "allowanceCents": wave["allowanceCents"],
                          "elapsedSeconds": elapsed, "sealedReportsPerHour": round(3600 * reported / elapsed, 3) if elapsed else None,
                          "costs": receipt["costs"]["totals"], "byPool": {k: cost(v) for k, v in pools.items()},
                          "byPhase": {s: cost([c for c in charges.values() if c["phase"] == s and c["run"] not in previous_runs]) for s in ("generate", "setup", "domain")}})
    view["asOf"] = receipt["sealedAt"]


def yield_counts(repo, *, include_imports):
    sides = {s: Counter() for s in ("parent", "fix")}
    open_checks = Counter()
    grades = Counter()
    paired_prs = set()
    fix_proven = set()
    for row in repo["rows"]:
        history = row.get("waveHistory", [])
        latest = next((h["publication"] for h in reversed(history) if h["publication"]), None)
        if latest:
            claims = latest["claims"]
        elif include_imports:
            claims = [c for old in row["imports"] if old["state"] == "imported" for c in old["claims"]]
        else:
            continue
        for claim in claims:
            open_checks.update(claim.get("openChecks", {}).keys())
            for side, counts in sides.items():
                kind = claim["sides"].get(side, "open")
                if not latest and kind not in ("open", "finite original JVM"):
                    kind = "withheld pending recheck"
                counts[kind] += 1
            kinds = {claim["sides"].get(side, "open") for side in sides}
            if claim.get("pairedFormal"):
                if str(claim["role"]).lower() != "control":
                    paired_prs.add(row["identity"])
                grades["pairedFormal"] += 1
            decided = {s: v for s, v in claim.get("formal", {}).items() if latest and
                       v.get("status") in ("established", "refuted") and v.get("receipt")}
            role = (claim.get("role") or "").lower()
            if decided.get("fix", {}).get("status") == "established" and role not in ("", "control", "preservation"):
                fix_proven.add(row["identity"])
            if any(v["status"] == "established" and v.get("bounds") for v in decided.values()):
                grades["boundedFormal"] += 1
            if kinds == {"finite original JVM"} and not decided:
                grades["finiteOnly"] += 1
            if "open" in kinds or claim.get("verdict") == "open" or claim.get("openChecks"):
                grades["open"] += 1
            if claim.get("verdict") == "refuted":
                grades["refuted"] += 1
    eligible_paired = sum(r["identity"] in paired_prs and bool(r.get("behaviorCandidate")) for r in repo["rows"])
    return {"allMerges": len(repo["rows"]), "eligibleMerges": repo["eligibleCandidates"],
            "pairedFormalPRs": len(paired_prs), "eligiblePairedFormalPRs": eligible_paired, "fixSideProofPRs": len(fix_proven),
            "sides": sides, "claims": {k: grades[k] for k in ("pairedFormal", "boundedFormal", "finiteOnly", "refuted", "open")},
            "openChecksByRevision": {side: open_checks[side] for side in sides},
            "basis": ("latest available wave review per merge; other merges use their exact imported assessments with strict grades withheld"
                      if include_imports else "latest available wave review per merge")}


def check_initial_census(root, request, view):
    if view["watermark"] != request["watermark"] or view["asOf"] != request["at"] or view.get("waves"):
        raise ValueError("use the initial assessment of the same registration and watermark")
    sources = request["sources"]
    if not sources or view["repositories"].keys() != sources.keys():
        raise ValueError("the initial project view must include every registered repository exactly once")
    for name, repo in view["repositories"].items():
        roster = merge_intake.snapshot(root, sources[name], request["at"])
        if (repo["population"] != len(roster["rows"]) or
                [(r["identity"], r["observation"], r["pin"]) for r in repo["rows"]] !=
                [(r["identity"], r["receipt"], r["comparison"]) for r in roster["rows"]]):
            raise ValueError(f"the initial project rows disagree with the frozen discovery export: {name}")
        if repo["frontier"] != roster["lastCompleteFrontier"]:
            raise ValueError(f"the initial project frontier differs from its discovery export: {name}")
    if isinstance(request["watermark"], dict) and request["watermark"] != {
            name: repo["frontier"] for name, repo in view["repositories"].items()}:
        raise ValueError("the registered repository watermarks differ from the confirmed frontiers")


def settled_view(root, registration, initial, paths, *, active=None, revision="HEAD"):
    request = committed(root, registration)
    view = committed(root, initial)
    check_initial_census(root, request, view)
    view.update(waves=[], stage="sealed watcher results", initialView=str(initial))
    for path in paths:
        apply_round(root, view, request, path)
    if active:
        active_round(root, view, active, revision, request["parent"])
    view["usage"] = cost([phase["usage"] for repo in view["repositories"].values() for row in repo["rows"]
                          for item in row.get("waveHistory", []) for phase in item["phases"]])
    for repo in view["repositories"].values():
        rows = repo["rows"]
        repo["states"] = dict(Counter(r["operatingState"] for r in rows))
        unfinished = [r for r in rows if r["operatingState"] not in ("published", "held-by-policy")]
        repo["ageOfOldestUnfinishedMergeSeconds"] = max((seconds(r["mergedAt"], view["asOf"]) for r in unfinished), default=None)
        repo["waveYield"] = yield_counts(repo, include_imports=False)
        repo["populationYield"] = yield_counts(repo, include_imports=True)
        merge_portfolio.history(root, repo, request["historyRevision"])
        merge_portfolio.timing_and_backlog(repo, view["asOf"], seconds)
        merge_portfolio.qualified_replays(repo)
    merge_portfolio.shadow_costs(view["repositories"])
    return view


def active_round(root, view, registration, revision, parent):
    """Project one unsealed watcher cut from its committed memberships and queue transitions."""
    wave = committed(root, registration)
    line = git(root, "rev-parse", "--verify", "--end-of-options", revision + "^{commit}").decode().strip()
    git(root, "merge-base", "--is-ancestor", line, "HEAD")
    for previous in view["waves"]:
        if not git(root, "ls-tree", line, "--", previous["receipt"]):
            raise ValueError("the active cut predates a supplied seal")
    if wave["parent"] != parent or wave["watermark"] != view["watermark"] or json.loads(blob(root, line, registration)) != wave:
        raise ValueError("the open wave must be registered at the requested watcher cut and census frontier")
    directory = rounds.folder(parent, wave["round"])
    if git(root, "ls-tree", line, "--", directory / "results"):
        raise ValueError("this watcher cut already has a sealed result; supply its --round-result")
    declared = merge_intake.declaration(root, str(registration))
    if json.loads(blob(root, line, directory / "declaration.json"))["planSha256"] != declared["planSha256"]:
        raise ValueError("the watcher's open declaration differs from the registered wave")
    at = git(root, "show", "-s", "--format=%cI", line).decode().strip()
    lookup = {row["identity"]: row for repo in view["repositories"].values() for row in repo["rows"]}
    for member in rounds.memberships(declared):
        source = member["mergeIntake"]
        row = lookup[source["merge"]]
        if not (source["comparison"] == row["comparison"] and source["enrollment"] == row["enrollment"]
                and source["observation"] == row["observation"] and row["pin"] == [member["revisions"][s] for s in ("parent", "fix")]):
            raise ValueError(f"open membership differs from its frozen merge: {member['slot']}")
        path = directory / "members" / (member["slot"] + ".json")
        if not git(root, "ls-tree", line, "--", path):
            if not row.get("publication"):
                row.update(operatingState="waiting for capacity", nextAction="Wait for watcher release of this membership.")
            continue
        record = json.loads(blob(root, line, path))
        if record["planSha256"] != declared["planSha256"] or record["mergeIntake"] != source or record["slot"] != member["slot"]:
            raise ValueError("the active membership belongs to another plan")
        active_item = {"round": wave["round"], "slot": member["slot"], "record": str(path), "at": record["admitted"]["at"]}
        if "activeMembership" in row and row["activeMembership"].get("slot") != member["slot"]:
            memberships_by_slot = row.setdefault("activeMemberships", {row["activeMembership"]["slot"]: row["activeMembership"]})
            memberships_by_slot[member["slot"]] = active_item
        elif "activeMemberships" in row:
            row["activeMemberships"][member["slot"]] = active_item
        row["activeMembership"] = active_item
        if refused := record.get("refused"):
            row["activeMembership"].update(disposition="refused", reason=refused["why"])
            row.update(operatingState="blocked", firstBlocker={"stage": "release", "reason": refused["why"]},
                       nextAction="Inspect the watcher refusal and retain this membership for settlement.")
            origin = {**source, "wave": [parent, wave["round"]], "slot": member["slot"]}
            pair = {"url": member["url"], "kind": "landed", "before": row["pin"][0], "after": row["pin"][1]}
            if member["assessment"]:
                pair["assessment"] = member["assessment"]
            for variant in (None, "landed"):
                case = project_pr.folder({**pair, "variant": variant})
                result = publication(root, line, member, {"state": "refused", **refused}, case, origin)
                if result:
                    row.update(operatingState="published", publication=[{k: result[k] for k in ("path", "revision", "sha256")}],
                               nextAction=result["limitations"] or "Read the existing project review.")
                    break
            continue
        if member["operation"] == "observe":
            continue
        if not record.get("case") or not record.get("entry"):
            row.update(operatingState="waiting for assessment", nextAction="Wait for the original case owner.")
            continue
        case = Path(record["case"])
        pair = json.loads(blob(root, line, case / "comparison.json"))
        if (pair["before"] != row["pin"][0] or pair["after"] != row["pin"][1] or pair.get("assessment") != member["assessment"]
                or project_pr.canonical(pair["url"]) != project_pr.canonical(member["url"])):
            raise ValueError("the live watcher case does not own this pair and assessment")
        if not record.get("existingIntake") and pair.get("mergeIntake") != {**source, "wave": [parent, wave["round"]], "slot": member["slot"]}:
            raise ValueError("the active case was registered by another wave")
        entry = record["entry"]
        report_path = case / "review.json"
        report = {}
        if git(root, "ls-tree", line, "--", report_path):
            raw = blob(root, line, report_path)
            report = json.loads(raw)
            if report.get("revisions") != member["revisions"] or report.get("assessment") != member["assessment"] or report.get("url") != pair["url"]:
                raise ValueError("the live review has another pair or assessment")
            row["activeMembership"]["reviewState"] = report.get("state")
            if report.get("state") == "reported":
                row.update(operatingState="published", publication=[{"path": str(report_path), "revision": line, "sha256": stamp(raw)}],
                           nextAction="Follow the published review. The watcher will settle membership and usage.")
            row["attempts"] = list(dict.fromkeys([*row["attempts"], *(a["job"] for a in report.get("attempts", []) if a.get("job"))]))
        events = queue_events(root, line, entry, pair["submittedAt"], at)
        children = {e["name"] for _, e in events if e["action"] == "add" and e.get("generatedBy") == entry and e.get("project") == str(case)}
        transitions = [(p, e) for p, e in events if e["action"] == "transition" and e["name"] in (children or {entry})]
        current = (transitions[-1][1].get("after") or {}) if transitions else {}
        stage = current.get("state")
        active = stage in ("generate", "setup", "domain") and stage + "-start" in current.get("done", []) and stage + "-land" not in current.get("done", [])
        if transitions:
            row["activeMembership"].update(transition=transitions[-1][0], entry=transitions[-1][1]["name"],
                                           generation=current.get("generation"), stage=stage, runs=current.get("runs", {}))
        if current.get("generation") and not record.get("existingIntake"):
            launches = phase_launches(root, line, case, member, current["generation"])
            row["effectiveEffort"] = {k: launch["invocation"] for k, launch in launches.items()}
            row["activeMembership"]["launches"] = launches
        row["requestedEffort"] = member.get("settings")
        row["cost"] = {"settledUsd": None, "reservedUsd": None, "unknownTurns": None, "basis": "active wave usage awaits settlement"}
        if report.get("state") == "reported":
            continue
        stops = [e["blocker"] for _, e in events if e["action"] == "dead-letter" and e["name"] in (children or {entry})]
        if current.get("placement") == "deadLetter" and stops and stops[-1].get("kind") == "policy":
            policy_hold(row, stops[-1])
            row["activeMembership"]["disposition"] = "held-by-policy"
        elif current.get("placement") == "deadLetter" or report.get("state") == "blocked":
            first = (stops[-1].get("why") if stops else None) or report.get("firstBlocker") or "Inspect the dead-lettered queue entry."
            row.update(operatingState="blocked", firstBlocker={"stage": stage, "reason": first},
                       nextAction="Resolve the recorded prerequisite before another assessment.")
        elif report.get("state") == "waiting for jobs" or current.get("waiting") or current.get("parked"):
            row.update(operatingState="waiting for jobs", nextAction="Collect the existing job or readiness receipt.")
        elif active:
            row.update(operatingState="running", nextAction=f"Follow the watcher's {stage} run at this cut.")
        else:
            row.update(operatingState="waiting for capacity", nextAction="Follow the next watcher stage for this generation.")
    view.update(asOf=at, stage="active watcher cut", activeWave={"round": wave["round"], "plan": declared["planSha256"],
                "revision": line, "usage": "settled totals cover sealed rounds only"})
