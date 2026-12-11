"""Describe historical precedents, intake delays and conditional shadow costs at the project's cutoff."""
from collections import Counter, defaultdict
from functools import cache
from pathlib import Path
import json
import re
import statistics
import subprocess

import earlier_work


def _readback_sides(doc):
    counts = Counter()
    deployments = doc.get("deployments") if isinstance(doc, dict) else None
    if isinstance(deployments, dict):
        for entry in deployments.values():
            if isinstance(entry, dict):
                for obs in entry.get("observations") or []:
                    if isinstance(obs, dict) and obs.get("side") in ("parent", "fix"):
                        counts[obs["side"]] += 1
    return dict(counts)


def prior_assessments(root, repo, cutoff, registrations):
    """One entry per original or named registration on this line, including those without a review."""
    def git(*args):
        return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True).stdout

    @cache
    def recorded_setup(path):
        return json.loads(git("show", cutoff + ":" + path))

    branches = {
        tuple(r.get("pin") or r.get("comparison") or ()): (r.get("branch") or r.get("baseBranch"))
        for r in repo.get("rows", [])
        if (r.get("pin") or r.get("comparison"))
    }
    records = []
    for group in registrations:
        for name in [None, *group["assessments"]]:
            path = group["folder"] if name is None else group["folder"] + "/assessments/" + name
            files = {}
            obs_blobs = {}
            prefix = path + "/"
            for raw_line in git("ls-tree", "-rz", cutoff, "--", path).split(b"\0"):
                if not raw_line:
                    continue
                header, full_path = raw_line.decode().split("\t", 1)
                parts = header.split()
                if len(parts) < 3 or parts[1] != "blob" or not full_path.startswith(prefix):
                    continue
                rel = full_path[len(prefix):]
                if "/" not in rel:
                    files[rel] = parts[2]
                elif rel.startswith("runs/") and rel.endswith("/observations.json"):
                    obs_blobs[rel] = parts[2]
            def read(filename):
                return json.loads(git("cat-file", "blob", files[filename])) if filename in files else {}
            pair = read("comparison.json")
            if not pair:
                continue
            review, plan, hand, artifacts = (read(n) for n in ("review.json", "plan.json", "handoff.json", "original-deployment.json"))
            pins = [pair["before"], pair["after"]] if pair.get("before") and pair.get("after") else None
            for obj in (review, plan, hand, artifacts):
                if obj.get("revisions") and (not pins or obj["revisions"] != dict(zip(("parent", "fix"), pins))):
                    raise ValueError(f"historical evidence belongs to another comparison: {path}")
            route = plan.get("route") or {}
            provider = route.get("provider")
            route_kind = route.get("kind")
            entry_text = plan.get("entry") if isinstance(plan.get("entry"), str) else None
            modules, families = set(), set()
            for deployment in artifacts.get("orderedClasspaths", {}).values():
                for jars in deployment.values():
                    for jar in jars:
                        if jar.get("role") == "original":
                            coordinate = re.fullmatch(r"(.+?)-(\d+)\.\d+.*\.jar", Path(jar["file"]).name)
                            if coordinate:
                                modules.add(coordinate[1])
                                families.add(coordinate[2] + ".x")
            routing = read("routing.json")
            runtime = [f for s in routing.get("rows", []) if s.get("subject") == "shipped-runtime" for f in s.get("files", [])]
            routing_files = sorted({f["path"] for s in routing.get("rows", [])
                                    if s.get("decision") != "scope" for f in s.get("files", []) if f.get("path")})
            modules.update(f["module"]["id"] for f in runtime if (f.get("module") or {}).get("id"))
            components = sorted({Path(f["path"]).stem for f in runtime if f["path"].endswith(".java")})
            if not components and provider:
                components = [provider.rsplit(".", 1)[-1]]
            setup = hand.get("setup") or pair.get("setup") or {}
            setup_request = setup.get("request")
            role = hand.get("jdk") or artifacts.get("jdk") or {}
            setup_record = (hand.get("setup") or {}).get("record")
            ready = ([task for task in recorded_setup(setup_record).get("ready", []) if task["case"] == setup["case"]]
                     if setup_record else [])
            profiles = {setting for task in ready for setting in (task.get("template") or {}).get("profile", [])}
            profile = (" + ".join(sorted(profiles)) if profiles else "no named profile in readiness" if ready else None)
            claims = review.get("claims", [])
            side_counts = Counter(side.get("kind", "open") for claim in claims
                                  for side in claim.get("sides", {}).values())
            control_ids = {c.get("id") for c in claims if str(c.get("role", "")).lower() == "control"}
            control_ids |= {c.get("control") for c in claims if c.get("control")}
            def _paired_ok(claim):
                sides = claim.get("sides") or {}
                return all(sides.get(s, {}).get("kind") not in (None, "open") for s in ("parent", "fix"))
            def _paired_formal(claim):
                sides = claim.get("sides") or {}
                return all(sides.get(s, {}).get("kind") not in (None, "open", "finite original JVM") for s in ("parent", "fix"))
            qualified_claims = sum(1 for c in claims if c.get("id") not in control_ids and _paired_ok(c))
            qualified_controls = sum(1 for c in claims if c.get("id") in control_ids and _paired_ok(c))
            open_claims = sum(1 for c in claims if not _paired_ok(c))
            formal_qualified = sum(1 for c in claims if c.get("id") not in control_ids and _paired_formal(c))
            caller_readbacks = []
            for rel, oid in sorted(obs_blobs.items()):
                try:
                    obs_doc = json.loads(git("cat-file", "blob", oid))
                except ValueError:
                    continue
                obs_sides = _readback_sides(obs_doc)
                if obs_sides.get("parent", 0) > 0 and obs_sides.get("fix", 0) > 0:
                    caller_readbacks.append({"path": f"{path}/{rel}", "blob": oid, "sides": obs_sides})
            state = review.get("state", "no published review at cutoff")
            setup_stop = read("setup-stop.json").get("firstBlocker")
            pub_stop = read("first-publication-stop.json").get("firstBlocker")
            first_blocker = review.get("firstBlocker") or pub_stop or (setup_stop if state != "reported" else None) or pair.get("blocker")
            setup_stopped = bool(setup_stop) and state != "reported"
            stopped = (state != "reported") or bool(first_blocker)
            has_deployment = "original-deployment.json" in files and bool(artifacts.get("orderedClasspaths"))
            handoff_passed = bool(hand.get("tasks")) and all(
                t.get("jobStatus") == "passed" and bool(t.get("jobReceiptSha256")) for t in hand.get("tasks", [])
            )
            readback_qualified = (
                state == "reported" and not first_blocker and has_deployment and handoff_passed
                and bool(caller_readbacks) and qualified_claims >= 1 and qualified_controls >= 1
                and bool(provider or entry_text) and route_kind != "pinned-source"
            )
            records.append({"number": group["number"], "assessment": name, "case": path, "pin": pins,
                            "state": state, "firstBlocker": first_blocker,
                            "setupStopBlocker": setup_stop, "setupStopped": setup_stopped, "stopped": stopped,
                            "modules": sorted(modules), "components": components, "provider": provider,
                            "entry": entry_text, "routeKind": route_kind, "routingFiles": routing_files,
                            "branch": branches.get(tuple(pins or [])), "artifactReleaseFamilies": sorted(families),
                            "setupRequest": setup_request, "setupRecord": setup_record, "buildProfile": profile, "jdkTree": role.get("treeSha256"),
                            "hasOriginalDeployment": has_deployment, "handoffPassed": handoff_passed,
                            "callerReadbacks": caller_readbacks, "qualifiedClaims": qualified_claims,
                            "qualifiedControls": qualified_controls, "openClaims": open_claims,
                            "formalQualified": formal_qualified, "readbackQualified": readback_qualified,
                            "sideEvidence": dict(side_counts), "jobs": [a["job"] for a in review.get("attempts", []) if a.get("job")],
                            "evidenceBlobs": {n: files[n] for n in ("plan.json", "review.json", "handoff.json", "original-deployment.json",
                                                                    "routing.json", "first-publication-stop.json", "setup-stop.json") if n in files}})
    return records


def prior_index(root, repo_key, rows, cutoff, registrations=None):
    """Build the full cutoff-bound prior experience index before subject rating."""
    key = repo_key.lower()
    if registrations is None:
        registrations = earlier_work.comparison_index(root, key, cutoff)
    records = prior_assessments(root, {"rows": rows}, cutoff, registrations)
    profile_blob = earlier_work.profile_at(root, key, cutoff)
    catalog_examples = earlier_work.catalog_at(root, key, cutoff)
    def counts(values):
        return dict(sorted(Counter(values).items()))
    summary = {"cutoffRevision": cutoff, "comparisons": len(registrations),
               "registrations": len(records), "named": sum(r["assessment"] is not None for r in records),
               "withOpenSide": sum(r["sideEvidence"].get("open", 0) > 0 for r in records),
               "stopped": sum(bool(r["stopped"]) for r in records),
               "readbackQualified": sum(bool(r["readbackQualified"]) for r in records),
               "buildProfileAtCutoff": profile_blob,
               "byState": counts(r["state"] for r in records),
               "byModule": counts(v for r in records for v in r["modules"] or ["unrecorded"]),
               "byComponent": counts(v for r in records for v in r["components"] or ["unrecorded"]),
               "byReleaseFamily": counts(v for r in records for v in r["artifactReleaseFamilies"] or
                                         ([r["branch"].split(".")[0] + ".x"] if r["branch"] else ["unrecorded"])),
               "byBuildProfile": counts(r["buildProfile"] or "unrecorded" for r in records),
               "byJdkTree": counts(r["jdkTree"] or "unrecorded" for r in records), "records": records}
    return {"records": records, "summary": summary, "profileAtCutoff": profile_blob, "catalogExamples": catalog_examples}


def attach_precedents(repo, index):
    """Attach priorAttempts summary and per-subject precedent links to a repository view."""
    records = index["records"]
    catalog_examples = index.get("catalogExamples") or []
    repo["priorAttempts"] = index["summary"]
    for row in repo["rows"]:
        for subject in row["subjects"]:
            if "rating" not in subject:
                continue
            java_files = sorted({f["path"] for f in subject["files"] if f["path"].endswith(".java")})
            names = {Path(p).stem for p in java_files}
            exact = [r for r in records if r["pin"] == row["pin"] and r["number"] == row["number"]]
            related = [r for r in records if r not in exact and (
                names.intersection(r["components"]) or any(earlier_work.matches_subject_file(r, p) for p in java_files)
            )]
            examples = [ex["folder"] for ex in catalog_examples if any(earlier_work.names_file(ex.get("symbol"), p) for p in java_files)]
            if checks := [c["control"] for c in subject.get("sourceChecks", []) if c.get("control")]:
                subject["controlToRegister"] = " ".join(dict.fromkeys(checks))
            else:
                subject["controlToRegister"] = {
                    "pinned-source": "Compare an unchanged input to the same source consumer on both pins and check the packaging boundary.",
                    "original-jvm": "Freeze an unaffected public history on both original deployments using the same observation JDK.",
                    "artifact-check": "Run an unchanged consuming operation against both packaged artifacts and verify the defining entries.",
                    "controlled-schedule": "Freeze independent ownership and a noncompeting schedule on both deployments.",
                    "benchmark": "Register identical fixtures, an unchanged baseline and the output-preservation control on both pins.",
                }.get(subject["method"], "Identify the consumer before registering its independent preservation control.")
            subject["precedents"] = {"exactRegistrations": [r["case"] for r in exact],
                                     "otherComponentMatches": [r["case"] for r in related],
                                     **({"catalogExamples": examples} if examples else {}),
                                     "scope": ("Reopen this subject's predicate, caller order, original archives, observation, bounds and control from the linked plans and reviews."
                                               if exact or related or examples else "No exact pair or matching Java component in the cutoff index.")}


def history(root, repo, cutoff, registrations=None):
    index = prior_index(root, repo["repository"], repo["rows"], cutoff, registrations=registrations)
    attach_precedents(repo, index)


def timing(values):
    numbers = sorted(x for x in values if x is not None)
    return {"observations": len(numbers), "minSeconds": min(numbers, default=None),
            "medianSeconds": statistics.median(numbers) if numbers else None, "maxSeconds": max(numbers, default=None)}


def timing_and_backlog(repo, as_of, seconds):
    history = [w for r in repo["rows"] for w in r.get("waveHistory", [])]
    repo["timing"] = {"mergeToReceipt": timing(r["mergeToReceiptSeconds"] for r in repo["rows"]),
                      "receiptToAssessment": timing(r.get("assessment", {}).get("receiptToAssessmentSeconds") for r in repo["rows"]),
                      "queueToFirstPaidPhase": timing(w.get("queueToFirstPhaseSeconds") for w in history),
                      "freshCollectionToPublication": timing(w["publication"].get("lastCollectionFinishToPublicationSeconds")
                                                            for w in history if w["phases"] and w["publication"]),
                      "sourceSubmitToQueueCompletion": timing(seconds(o["submittedAt"], o["completedAt"])
                                                              for w in history if (o := (w["publication"] or {}).get("sourceOwner")))}
    for row in repo["rows"]:
        if row["operatingState"] in ("published", "held-by-policy"):
            row.pop("backlog", None)
            continue
        open_subjects = [s for s in row["subjects"] if s.get("disposition") == "open"]
        action = row["nextAction"]
        if row.get("firstBlocker"):
            owner, why = "discovery operator", row["firstBlocker"]["reason"]
        elif any(s["method"] == "advisory metadata" for s in row["subjects"]):
            owner, why = "upstream maintainers", "Maintainer advisory review."
        elif open_subjects:
            owner, why = "project assessor", open_subjects[0]["basis"][0]
            action = open_subjects[0]["needsOnBothSides"]
        elif row["disposition"] == "shadow":
            owner, why = "shadow evaluation owner", "The enrollment admits assessment only."
        elif row["operatingState"] == "assessed-only":
            owner, why = "wave owner", "Outside the bounded commissioning selection."
            if row["branch"].startswith("2.") and row.get("behaviorCandidate"):
                action = "Register the public caller and control, then qualify this 2.x pair's BOM, classpath and observation JDK."
        else:
            owner, why = "watcher", action
        row["backlog"] = {"asOf": as_of, "ageSinceMergeSeconds": seconds(row["mergedAt"], as_of),
                          "owner": owner, "reason": why, "nextAction": action}


def evidence_route(row):
    if any(s["method"] == "advisory metadata" for s in row["subjects"]):
        return "maintainer review"
    if not row.get("assessment", {}).get("complete"):
        return "missing inventory or pin"
    if any(i["state"] == "imported" for i in row["imports"]):
        return "exact import only"
    methods = {s["method"] for s in row["subjects"] if s.get("disposition") != "scope"}
    if not methods:
        return "pinned source"
    if methods == {"original-jvm"}:
        return "finite original JVM"
    return " / ".join(sorted(methods))


def shadow_costs(repositories):
    """Price only an observed comparable operation. Other rows retain an explicit unknown cost."""
    samples = defaultdict(list)
    for repo in repositories.values():
        for row in repo["rows"]:
            for entry in row.get("waveHistory", [])[-1:]:
                report = entry["publication"]
                if not report or entry["state"] not in ("observed", "reported"):
                    continue
                route = evidence_route(row)
                if ((route == "pinned source" and report.get("sourceOwner")) or
                    (route == "exact import only" and entry["operation"] == "observe") or
                    (route == "finite original JVM" and entry["phases"] and report.get("callerReadbacks"))):
                    charges = {p["run"]: p["usage"] for p in entry["phases"]}.values()
                    if not any(c.get("unpriced") or c.get("unknownTurns") for c in charges):
                        samples[route].append({"merge": row["identity"], "actualUsd": round(sum(c["actualUsd"] for c in charges), 6)})
    for repo in repositories.values():
        shadow = [r for r in repo["rows"] if r["disposition"] == "shadow"]
        if not shadow:
            continue
        groups = Counter(evidence_route(r) for r in shadow)
        prices = {}
        for route, count in sorted(groups.items()):
            known = samples.get(route, [])
            unit = statistics.median(s["actualUsd"] for s in known) if known else None
            prices[route] = {"merges": count, "sample": known, "unitUsd": unit,
                             "conditionalUsd": round(count * unit, 6) if unit is not None else None}
        repo["shadowEstimate"] = {"basis": "One equivalent bounded operation per shadow merge, using median settled comparable case cost. An exact import covers only its existing questions. JVM parity requires prior requalification. Other routes are unpriced.",
                                  "rows": len(shadow), "actualUsd": round(sum(r["cost"]["settledUsd"] for r in shadow), 6),
                                  "pricedRows": sum(p["merges"] for p in prices.values() if p["unitUsd"] is not None),
                                  "conditionalSubtotalUsd": round(sum(p["conditionalUsd"] for p in prices.values() if p["conditionalUsd"] is not None), 6),
                                  "routes": prices}


def qualified_replays(repo):
    for row in repo["rows"]:
        for member in reversed(row.get("waveHistory", [])):
            review = member["publication"] or {}
            callers = [c for c in review.get("callerReadbacks", []) if all(c["recordsBySide"].get(side, 0) for side in ("parent", "fix"))]
            if not callers or not any(c["sides"] == dict.fromkeys(("parent", "fix"), "finite original JVM") for c in review["claims"]):
                continue
            row["replayHint"] = {"level": "routine", "scope": "Only the registered finite histories and their original controls on these same deployments.",
                                 "registration": row.get("registration"), "readAt": review["revision"], "reviewSha256": review["sha256"],
                                 "callerReceipts": sorted({c["sha256"] for c in callers}), "deploymentSha256": review["originalDeployment"]["sha256"],
                                 "setupSha256": review["setup"]["sha256"], "suggestedEffort": {"generate": "low", "domain": "low"},
                                 "reconsiderWhen": "A different predicate, artifact, classpath order, JDK, caller, control or bound needs a separate assessment."}
            break
