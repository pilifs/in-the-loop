#!/usr/bin/env python3
"""Assess a reconciled project population at a frozen watermark and render its evidence."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess

import earlier_work
import effort_policy
import merge_intake
import merge_portfolio
from merge_provider import digest, instant, save, utc
import project_pr
import project_routing

RULE = effort_policy.POLICY
LEVELS = effort_policy.LEVELS
CONSEQUENCE = {
    "documentation": "low",
    "repository-test": "low",
    "workflow-reference": "low",
    "repository-metadata": "low",
    "ci-build": "medium",
    "published-test-tooling": "medium",
    "shipped-resource": "medium",
    "benchmark": "medium",
    "shipped-runtime": "high",
    "runtime-deployment": "high",
    "unresolved": "high",
}
NAMESPACE_MATCHES = ("exact-file", "provider-class", "entry-class")


def release_family(branch):
    if not isinstance(branch, str) or not branch:
        return None
    major = branch.split(".", 1)[0]
    return f"{major}.x" if major.isdigit() else None


def age(start, end):
    return max(0, int((instant(end) - instant(start)).total_seconds()))


def retained(root, ref, row):
    """Import the exact historical publication. Its qualified scope stays with that publication."""
    if ref["pair"] != row["comparison"]:
        return {"path": ref["path"], "state": "different comparison"}
    process = subprocess.run(["git", "-C", str(root), "show", ref["sourceRevision"] + ":" + ref["path"]],
                             capture_output=True)
    if process.returncode or hashlib.sha256(process.stdout).hexdigest() != ref["sha256"]:
        return {"path": ref["path"], "state": "publication bytes unavailable or changed"}
    review = json.loads(process.stdout)
    pins = {"parent": row["comparison"][0], "fix": row["comparison"][1]}
    if (review.get("revisions") != pins or project_pr.canonical(review["url"]) != project_pr.canonical(row["locator"])
            or review.get("state") != "reported"):
        return {"path": ref["path"], "state": "publication identity differs"}
    counts = Counter()
    obligations = []
    for claim in review.get("claims", []):
        sides = claim.get("sides", {})
        for side in ("parent", "fix"):
            s = sides.get(side, {})
            counts[side + "/" + s.get("kind", "open")] += 1
        obligations.append({"id": claim.get("id"), "role": claim.get("role"),
                            "sides": {side: s.get("kind", "open") for side, s in sides.items()}})
    finite_only = all(s.split("/", 1)[1] in ("open", "finite original JVM") for s in counts)
    return {"path": ref["path"], "sha256": ref["sha256"], "revision": ref["sourceRevision"], "cohort": ref["cohort"],
            "state": "imported", "assessment": review.get("assessment"), "sideEvidence": dict(counts), "claims": obligations,
            "producers": [a["job"] for a in review.get("attempts", []) if a.get("job")],
            "checkerRecheck": ("no strict bytecode grade claimed by this import; the recorded JVM producer owns its finite observations"
                               if finite_only else "withheld pending a type-specific recheck of the producing receipt and its scope")}


def _compatible_family(record, target_family, target_branch):
    families = record.get("artifactReleaseFamilies") or []
    if target_family:
        return target_family in families
    if not families:
        return True
    if target_branch and record.get("branch") == target_branch:
        return True
    return len(families) == 1


def _compatible_route(record, method):
    route_kind = record.get("routeKind")
    if method in ("original-jvm", "artifact-check"):
        return route_kind in ("public-comparison", "numbered-target")
    return False


def rating(subject, prior=None, *, context=None, policy_cfg=None, root=None):
    """Rate one classified subject from proof fit, cutoff-bound earlier work, experience, confidence, and consequence."""
    base_root = Path(root) if root is not None else merge_intake.ROOT
    cfg = policy_cfg or effort_policy.load_config(base_root)
    ctx = dict(context) if context is not None else {
        "imports": prior if isinstance(prior, list) else [],
        "priorRecords": [],
        "catalogExamples": [],
        "profileAtCutoff": None,
        "pin": None,
        "number": None,
        "branch": None,
        "releaseFamily": None,
        "cutoffRevision": None,
        "evidenceCutoff": None,
        "override": None,
    }
    kind = subject["subject"]
    method = subject["method"]
    decision = subject["decision"]
    consequence_level = CONSEQUENCE.get(kind, "high")
    prior_records = ctx.get("priorRecords") or []
    imports = ctx.get("imports") or []
    catalog_examples = ctx.get("catalogExamples") or []
    pin = ctx.get("pin")
    number = ctx.get("number")
    branch = ctx.get("branch")
    target_family = ctx.get("releaseFamily") if "releaseFamily" in ctx else release_family(branch)
    profile_at_cutoff = bool(ctx.get("profileAtCutoff"))

    files = subject.get("files") or []
    java_files = sorted({f["path"] for f in files if f.get("path", "").endswith(".java")})
    java_stems = sorted({Path(p).stem for p in java_files})
    modules = sorted({f["module"]["id"] for f in files if (f.get("module") or {}).get("id")})
    module_set = set(modules)

    exact = [r for r in prior_records if pin and r.get("pin") == pin and r.get("number") == number]
    exact_stopped = [r for r in exact if r.get("stopped")]
    exact_qualified = [r for r in exact if not r.get("stopped") and r.get("readbackQualified")]

    namespace_matches = []
    cross_namespace_matches = []
    for r in prior_records:
        if r in exact:
            continue
        match_kinds = {earlier_work.matches_subject_file(r, p) for p in java_files} - {None}
        if match_kinds & set(NAMESPACE_MATCHES):
            namespace_matches.append(r)
        elif "component-name" in match_kinds:
            cross_namespace_matches.append(r)

    component_stopped = [r for r in namespace_matches if r.get("stopped")]
    component_qualified = [
        r for r in namespace_matches
        if not r.get("stopped")
        and r.get("readbackQualified")
        and (not module_set or bool(module_set & set(r.get("modules") or [])))
        and _compatible_family(r, target_family, branch)
        and _compatible_route(r, method)
    ]
    covered_files = {
        p for p in java_files
        if any(earlier_work.matches_subject_file(r, p) in NAMESPACE_MATCHES for r in component_qualified)
    }
    full_component_coverage = bool(java_files) and set(java_files) <= covered_files

    catalog_matches = [
        ex for ex in catalog_examples
        if any(earlier_work.names_file(ex.get("symbol"), p) for p in java_files)
    ]

    module_records = [r for r in prior_records if module_set & set(r.get("modules") or [])] if module_set else []
    module_qualified = sum(1 for r in module_records if not r.get("stopped") and r.get("readbackQualified"))
    module_stopped = sum(1 for r in module_records if r.get("stopped"))
    family_records = [r for r in prior_records if target_family and target_family in (r.get("artifactReleaseFamilies") or [])]
    family_qualified = sum(1 for r in family_records if not r.get("stopped") and r.get("readbackQualified"))
    family_stopped = sum(1 for r in family_records if r.get("stopped"))
    repo_qualified = sum(1 for r in prior_records if not r.get("stopped") and r.get("readbackQualified"))
    repo_stopped = sum(1 for r in prior_records if r.get("stopped"))
    jdk_matches = sum(1 for r in (module_records or prior_records) if r.get("jdkTree"))
    related_records = exact or namespace_matches or cross_namespace_matches
    open_obligations_count = sum(r.get("openClaims", 0) for r in related_records)

    unresolved_obligations = []
    if decision == "open":
        unresolved_obligations.append("The pinned inventory has an unresolved consumer.")
    if subject.get("packagingToInspect"):
        unresolved_obligations.append(f"Packaging declaration {subject['packagingToInspect'].get('path')} could not be parsed.")
    if method == "benchmark":
        unresolved_obligations.append("A JMH benchmark requires a separate measurement protocol and baseline.")
    elif method == "controlled-schedule":
        unresolved_obligations.append("An explicitly classified schedule subject requires a concurrency invariant and schedule model.")
    if exact_stopped:
        unresolved_obligations.append(f"{len(exact_stopped)} earlier attempt(s) on this comparison stopped or recorded a blocker.")
    elif component_stopped and not component_qualified and not exact_qualified:
        unresolved_obligations.append(f"{len(component_stopped)} earlier attempt(s) on the same component stopped without a qualified readback.")
    elif module_records and module_stopped > 0 and module_qualified == 0:
        unresolved_obligations.append(
            f"All {module_stopped} prior attempt(s) on module {', '.join(modules)} stopped without a qualified review."
        )

    # Confidence from proof fit, precedent strength, and project experience.
    if decision == "scope":
        confidence = "high"
    elif decision == "open" or subject.get("packagingToInspect"):
        confidence = "low"
    elif method == "benchmark":
        confidence = "medium" if (module_qualified > 0 and not exact_stopped) else "low"
    elif method == "controlled-schedule":
        confidence = "low"
    elif exact_stopped or (component_stopped and not component_qualified and not exact_qualified):
        confidence = "low"
    elif module_records and module_stopped > 0 and module_qualified == 0:
        confidence = "low"
    elif exact_qualified or full_component_coverage:
        confidence = "high"
    elif (namespace_matches or cross_namespace_matches or module_qualified > 0
          or family_qualified > 0 or profile_at_cutoff or catalog_matches):
        confidence = "medium"
    else:
        confidence = "low"

    # Tier assignment weighing proof fit, earlier proofs, earlier stops, confidence, and consequence.
    if decision == "scope":
        level = "scope"
        why = "The changed consumer and both source blobs are identified from pinned source alone."
        closest_mismatch = "none (settled from pinned source and packaging alone)"
        reconsider = "The effective packaging or executing consumer differs."
    elif decision == "open" or subject.get("packagingToInspect"):
        level = "novel"
        why = unresolved_obligations[0]
        closest_mismatch = "unresolved consumer or packaging in the pinned inventory"
        reconsider = "A complete pinned inventory or packaging receipt resolves the consumer."
    elif method in ("benchmark", "controlled-schedule"):
        level = "novel"
        why = unresolved_obligations[0]
        closest_mismatch = "separate measurement protocol or schedule obligation outside routine replay"
        reconsider = "A registered measurement protocol, baseline or schedule invariant qualifies a cheaper next phase."
    elif exact_stopped:
        level = "novel"
        stop_detail = exact_stopped[-1].get("firstBlocker") or exact_stopped[-1].get("state")
        why = f"Earlier attempt(s) on PR #{number} stopped ({stop_detail}); escalate until the blocker is resolved."
        closest_mismatch = f"earlier stop on PR #{number}: {stop_detail}"
        reconsider = "A passing setup handoff and qualified readback clear the recorded first stop."
    elif component_stopped and not component_qualified and not exact_qualified:
        level = "novel"
        stop_detail = component_stopped[-1].get("firstBlocker") or component_stopped[-1].get("state")
        why = f"Earlier attempt(s) on the same component ({component_stopped[-1]['case']}) stopped without a qualified readback."
        closest_mismatch = f"earlier component stop ({component_stopped[-1]['case']}): {stop_detail}"
        reconsider = "A qualified component review clears the prior stop."
    elif consequence_level == "high" and confidence == "low" and module_stopped > 0 and module_qualified == 0:
        level = "novel"
        why = (f"High-consequence subject on module {', '.join(modules)} with weak evidence: "
               f"all {module_stopped} prior attempt(s) stopped without a qualified review.")
        closest_mismatch = f"module {', '.join(modules)} has {module_stopped} stopped attempt(s) and 0 qualified reviews"
        reconsider = "A qualified module review and passing setup establish a working baseline."
    elif consequence_level == "high" and confidence == "low" and kind == "runtime-deployment":
        level = "novel"
        why = "High-consequence runtime deployment change with no prior qualified module review or build profile at cutoff."
        closest_mismatch = "downstream runtime deployment change with no indexed module baseline"
        reconsider = "A qualified deployment check or build profile establishes the downstream classpath baseline."
    elif exact_qualified:
        level = "routine"
        cited = exact_qualified[-1]["case"]
        why = f"Indexed exact review ({cited}) qualified the predicate, caller, original artifacts and readback."
        closest_mismatch = "none (exact comparison, setup, caller and readback qualified)"
        reconsider = "A different predicate, caller history, artifact, classpath order, JDK or control is requested."
    elif full_component_coverage:
        level = "routine"
        cited = ", ".join(r["case"] for r in component_qualified[:2])
        why = (f"Indexed same-family review ({cited}) matches module, release family, component, setup, caller and readback.")
        closest_mismatch = "different PR/pins; same module, release family, component and qualified readback match"
        reconsider = "The diff introduces an uncovered caller path, deployment change, control failure or setup stop."
    else:
        level = "transfer"
        diff_family_qual = [
            r for r in (namespace_matches + cross_namespace_matches)
            if not r.get("stopped") and r.get("readbackQualified") and not _compatible_family(r, target_family, branch)
        ]
        cross_ns_qual = [
            r for r in cross_namespace_matches
            if not r.get("stopped") and r.get("readbackQualified")
        ]
        if diff_family_qual or cross_ns_qual:
            sample = (diff_family_qual or cross_ns_qual)[0]
            fams = ", ".join(sample.get("artifactReleaseFamilies") or ["unrecorded"])
            closest_mismatch = (
                f"precedent PR #{sample['number']} ({fams}) differs in release family or namespace from "
                f"{target_family or branch or 'target'}"
            )
            why = f"Qualified precedent exists on PR #{sample['number']} ({fams}), but namespace, artifacts and controls must be requalified for {target_family or branch or 'this target'}."
        elif covered_files:
            uncovered = sorted({Path(p).stem for p in java_files if p not in covered_files})
            closest_mismatch = f"qualified precedent covers {len(covered_files)}/{len(java_files)} file(s); {', '.join(uncovered)} unindexed"
            why = f"Qualified precedent covers part of this subject, but {', '.join(uncovered)} has no indexed readback; requalify caller and controls."
        elif namespace_matches or cross_namespace_matches:
            closest_mismatch = "indexed component review lacks a complete two-sided original-deployment readback and control"
            why = "An earlier review touched this component, but its setup, original deployment or two-sided readback did not qualify."
        elif module_qualified > 0:
            closest_mismatch = (
                f"module {', '.join(modules)} has {module_qualified} qualified review(s), "
                f"but {', '.join(java_stems) or kind} has no indexed readback"
            )
            why = f"Module {', '.join(modules)} has {module_qualified} qualified review(s), but this subject's caller and controls are unindexed."
        elif catalog_matches:
            closest_mismatch = f"catalog example {catalog_matches[0]['folder']} matches component, but no cutoff project readback is indexed"
            why = f"Catalog example {catalog_matches[0]['folder']} provides a starting shape, but original deployments and controls must be qualified."
        elif profile_at_cutoff:
            closest_mismatch = "build profile is indexed at cutoff, but no prior qualified review exists for this module"
            why = "A build profile is indexed at cutoff, but no qualified earlier review covers this subject yet."
        else:
            closest_mismatch = "no indexed prior review or build profile for this repository/module at cutoff"
            why = "Credible executable route, but no prior qualified review or build profile is indexed for this subject at cutoff."
        reconsider = "A receipt binds the predicate, caller history, both artifacts, observation, route, bounds and independent controls, or a stop raises unknowns."

    resolved = effort_policy.resolve_tier(base_root, cfg, level, override=ctx.get("override"))
    experience = {
        "cutoffRevision": ctx.get("cutoffRevision"),
        "evidenceCutoff": ctx.get("evidenceCutoff"),
        "repository": {"attempts": len(prior_records), "qualified": repo_qualified, "stopped": repo_stopped},
        "module": {"names": modules, "attempts": len(module_records), "qualified": module_qualified, "stopped": module_stopped},
        "component": {
            "names": java_stems,
            "attempts": len(namespace_matches) + len(cross_namespace_matches),
            "qualified": len(component_qualified),
            "stopped": len(component_stopped),
            "coveredFiles": len(covered_files),
            "totalFiles": len(java_files),
        },
        "releaseFamily": {"name": target_family, "attempts": len(family_records), "qualified": family_qualified, "stopped": family_stopped},
        "buildProfileAtCutoff": profile_at_cutoff,
        "jdkMatches": jdk_matches,
        "openObligations": open_obligations_count,
        "exactImportedReviews": sum(1 for i in imports if i.get("state") == "imported"),
        "closestMismatch": closest_mismatch,
    }
    precedent_basis = {
        "exactQualified": [r["case"] for r in exact_qualified],
        "exactStopped": [r["case"] for r in exact_stopped],
        "componentQualified": [r["case"] for r in component_qualified],
        "componentStopped": [r["case"] for r in component_stopped],
        "crossNamespaceMatches": [r["case"] for r in cross_namespace_matches],
        "catalogExamples": [ex["folder"] for ex in catalog_matches],
    }
    return {
        "policy": cfg["policy"],
        "policyConfig": cfg["configRef"],
        "level": resolved["level"],
        "policyLevel": resolved["policyLevel"],
        "confidence": confidence,
        "consequenceLevel": consequence_level,
        "consequence": f"Incorrect qualification would overstate evidence for {subject['consumer']}.",
        "factor": why,
        "unresolvedObligations": unresolved_obligations,
        "projectExperience": experience,
        "precedentBasis": precedent_basis,
        "effort": resolved["effort"],
        "policyEffort": resolved["policyEffort"],
        "invocations": resolved["invocations"],
        **({"override": resolved["override"]} if resolved["override"] else {}),
        "reconsiderWhen": reconsider,
    }


def assess(root, row, roster, request, selected, previous, assessed_at, *, prior_index=None, policy_cfg=None, repo_name=None):
    cfg = policy_cfg or effort_policy.for_request(root, request)
    policy_name = cfg["policy"]
    merged = row["mergedAt"]
    result = {"identity": row["identity"], "number": row["number"], "branch": row["baseBranch"], "mergedAt": merged,
              "enrollment": roster["enrollmentReceipt"], "observation": row["receipt"], "previousObservation": row["supersedes"],
              "discoveredAt": row["discoveredAt"], "mergeToReceiptSeconds": age(merged, row["discoveredAt"]),
              "pin": row["comparison"], "disposition": row["consumerDisposition"], "operatingState": "waiting for assessment",
              "subjects": [], "imports": [], "attempts": [], "firstBlocker": None, "publication": None,
              "cost": {"settledUsd": 0, "reservedUsd": 0, "unknownTurns": 0, "basis": "no new case execution at this assessment"},
              "requestedEffort": None, "effectiveEffort": None, "evidenceCutoff": request["at"]}
    if row["reservations"]:
        result.update(operatingState="reserved", nextAction="Wait for the prospective protocol to freeze.")
        return result
    shadow_check = request.get("shadowChecks", {}).get(row["identity"])
    result.update(title=row["title"], exposure=row["exposure"], disclosed=bool(selected or shadow_check),
                  selectedPosition=selected["position"] if selected else None)
    if shadow_check:
        result["registration"] = shadow_check
    if not row["pin"]:
        result.update(operatingState="blocked", firstBlocker=row["blocker"], nextAction="Recover a complete matching aggregate or independently verified predecessor.")
        return result
    pair = {"url": project_pr.canonical(row["locator"]), **row["pin"]}
    result["comparison"] = digest([pair["url"], pair["before"], pair["after"]])
    if merge_intake.ADVISORY.search(row["title"]):
        mirror = project_routing.mirror_for(pair)
        listing = project_routing.git(mirror, "diff", "--name-only", "-z", pair["before"], pair["after"], "--",
                                      required=False) if mirror else None
        result.update(operatingState="assessed-only", nextAction="Maintainer advisory review and verification of the published fix.",
                      assessment={"id": digest([row["receipt"], policy_name, "maintainer-advisory"]), "policy": policy_name,
                                  "route": "advisory metadata", "complete": listing is not None,
                                  "changedFiles": listing.count(b"\0") if listing is not None else None},
                      subjects=[{"kind": "published advisory", "consumer": "project maintainers", "method": "advisory metadata"}])
        return result
    imports = [retained(root, ref, row) for ref in row["reviews"]]
    result["imports"] = imports
    result["attempts"] = sorted({job for old in imports for job in old.get("producers", [])})
    routing = project_routing.assess(pair)
    result["assessment"] = {"id": digest([row["receipt"], policy_name, cfg["configRef"]["effectiveSha256"], project_routing.digest(routing)]),
                            "policy": policy_name, "policyConfigSha256": cfg["configRef"]["effectiveSha256"],
                            "revisions": routing["revisions"], "trees": routing["trees"], "complete": routing["complete"],
                            "routingSha256": project_routing.digest(routing), "changedFiles": routing["changedFiles"],
                            "receiptToAssessmentSeconds": age(row["discoveredAt"], assessed_at)}
    if not routing["complete"]:
        result.update(operatingState="blocked", firstBlocker={"stage": "inventory", "reason": routing["firstBlocker"]},
                      nextAction="Source preparation must recover the two named Git trees and classify their complete difference.")
        return result
    numbers = [r for r in previous if r["number"] == row["number"]]
    prior_records = (prior_index or {}).get("records") or []
    catalog_examples = (prior_index or {}).get("catalogExamples") or []
    profile_at_cutoff = (prior_index or {}).get("profileAtCutoff")
    repo_key = roster["currentName"].lower()
    has_executable = any(s["decision"] != "scope" for s in routing["rows"])
    for subject in routing["rows"]:
        materials = [{k: f[k] for k in ("side", "path", "blob", "module") if k in f} for f in subject["files"]]
        subject_override = effort_policy.match_override(
            cfg, repo_name=repo_name, repo_key=repo_key, identity=row["identity"],
            number=row["number"], position=selected["position"] if selected else None, subject_id=subject["id"],
        )
        # Keep PR-level overrides scoped to executable subjects unless the PR is scope-only or the override names this subject id.
        if subject_override and subject["decision"] == "scope" and has_executable:
            direct_subject = any(subject["id"].lower() in t.lower() for t in subject_override.get("targets") or [])
            if not direct_subject:
                subject_override = None
        ctx = {
            "repository": repo_key,
            "number": row["number"],
            "branch": row["baseBranch"],
            "releaseFamily": release_family(row["baseBranch"]),
            "pin": row["comparison"],
            "imports": imports,
            "priorRecords": prior_records,
            "catalogExamples": catalog_examples,
            "profileAtCutoff": profile_at_cutoff,
            "cutoffRevision": request["historyRevision"],
            "evidenceCutoff": request["at"],
            "override": subject_override,
        }
        rated = rating(subject, context=ctx, policy_cfg=cfg, root=root)
        result["subjects"].append({"id": subject["id"], "kind": subject["subject"], "consumer": subject["consumer"],
                                   "method": subject["method"], "disposition": subject["decision"],
                                   "question": subject["question"], "needsOnBothSides": subject["minimumInput"],
                                   "basis": subject["rationale"], "files": materials,
                                   **{k: subject[k] for k in ("actionReferences", "changedDocumentation", "sourceChecks", "packagingToInspect") if k in subject},
                                   "rating": rated})
    highest = max((s["rating"] for s in result["subjects"]), key=lambda r: LEVELS.index(r["level"]))
    result["indexedHistory"] = {"repositoryComparisons": len(previous), "samePRComparisons": len(numbers),
                                "samePRNamedAssessments": sum(len(r["assessments"]) for r in numbers),
                                "cutoffRevision": request["historyRevision"], "exactPublishedImports": len(imports),
                                "qualifiedReviews": sum(1 for r in prior_records if not r.get("stopped") and r.get("readbackQualified")),
                                "stoppedAttempts": sum(1 for r in prior_records if r.get("stopped")),
                                "closestMismatch": highest["projectExperience"]["closestMismatch"]}
    eligible = any(s["disposition"] in ("focused", "build-proof") for s in result["subjects"])
    result.update(rating=highest["level"], behaviorCandidate=eligible, operatingState="assessed-only", nextAction=(
        "Keep shadow assessment and its cost estimate." if row["consumerDisposition"] == "shadow" else
        "Select a bounded registration and an allowance before dispatch." if eligible else "Publish the qualified source disposition when selected."))
    positions = selected if isinstance(selected, list) else ([selected] if selected else [])
    if positions:
        primary = positions[0]
        result.update(registration={k: primary[k] for k in ("question", "control", "scope", "pool")},
                      requestedEffort=primary.get("settings"), nextAction="Read the ordinary round membership and its publication receipt.")
        if len(positions) > 1:
            result["registrations"] = [{k: p[k] for k in ("position", "arm", "question", "control", "scope", "pool") if k in p} for p in positions]
            result["requestedEffortByPosition"] = {p["position"]: p.get("settings") for p in positions}
        if all(all(m.get("operation") == "observe" for m in p.get("members") or [{}]) for p in positions):
            result["operatingState"] = "published" if any(x.get("state") == "imported" for x in imports) else "blocked"
        else:
            result["operatingState"] = "waiting for capacity"
    if any(i.get("state") == "imported" for i in imports):
        result["publication"] = [{"path": i["path"], "sha256": i["sha256"], "revision": i["revision"]} for i in imports if i["state"] == "imported"]
        if not selected and row["consumerDisposition"] == "ready-for-assessment":
            result.update(operatingState="published", nextAction="Follow the imported scope and retain unanswered subjects for reassessment.")
    return result


def survey(root, request, *, config_path=None, cli_overrides=None):
    policy_cfg = effort_policy.for_request(root, request, config_path=config_path, cli_overrides=cli_overrides)
    repositories = {}
    started = utc()
    with ThreadPoolExecutor(max_workers=3) as pool:
        for name, source in request["sources"].items():
            roster = merge_intake.snapshot(root, source, request["at"])
            selected = {}
            for p in request["positions"]:
                if p["repository"] == name:
                    selected.setdefault(p["number"], []).append(p)
            history = earlier_work.comparison_index(root, roster["currentName"].lower(), request["historyRevision"])
            prior = merge_portfolio.prior_index(root, roster["currentName"], roster["rows"], request["historyRevision"],
                                                registrations=history)
            rows = list(pool.map(
                lambda row: assess(root, row, roster, request, selected.get(row["number"]), history, started,
                                   prior_index=prior, policy_cfg=policy_cfg, repo_name=name),
                roster["rows"],
            ))
            states = dict(Counter(r["operatingState"] for r in rows))
            repos = {"repository": roster["currentName"], "frontier": roster["lastCompleteFrontier"],
                     "updateWatermark": roster["updateWatermark"], "population": len(rows),
                     "completeInventories": sum(bool(r.get("assessment", {}).get("complete")) for r in rows),
                     "states": states, "eligibleCandidates": sum(bool(r.get("behaviorCandidate")) for r in rows),
                     "ageOfOldestUnfinishedMergeSeconds": max((age(r["mergedAt"], request["at"]) for r in rows if r["operatingState"] != "published"), default=None),
                     "rows": rows}
            merge_portfolio.attach_precedents(repos, prior)
            repositories[name] = repos
    return {"schema": "merge-project-view/v1", "policy": policy_cfg["policy"], "policyConfig": policy_cfg["configRef"],
            "asOf": request["at"], "assessmentStartedAt": started,
            "assessmentFinishedAt": utc(), "watermark": request["watermark"],
            "prospectiveSelection": request["evaluationWindow"], "stage": "first assessment before wave release",
            "waveSharesCents": request["allowanceCents"], "repositories": repositories}


def wave_table(repo, output):
    coverage = repo["waveYield"]
    counts = coverage["claims"]
    lines = [f"The latest wave assessments have paired formal results for {coverage['pairedFormalPRs']}/{coverage['allMerges']} "
             f"merges and {coverage['eligiblePairedFormalPRs']}/{coverage['eligibleMerges']} eligible merges. "
             f"They contain {counts['finiteOnly']} finite-only claims, {counts['boundedFormal']} bounded formal claims, "
             f"{counts['refuted']} refuted claims and {counts['open']} open claims.", ""]
    if "fixSideProofPRs" in coverage:
        lines.extend([f"A qualified fix-side proof covers a non-control claim in "
                      f"{coverage['fixSideProofPRs']}/{coverage['allMerges']} merges.", ""])
    checks = coverage.get("openChecksByRevision", {})
    if any(checks.values()):
        lines.extend([f"The parent has {checks['parent']} open formal checks and the landed revision has {checks['fix']}. "
                      "A claim with finite JVM observations can also have an open formal check.", ""])
    if not any(row.get("waveHistory") for row in repo["rows"]):
        return lines
    lines.extend(["| PR | Round disposition | Generation / setup / domain effort | Cited jobs | Evidence | Settled USD |",
                  "| --- | --- | --- | ---: | --- | ---: |"])
    for row in repo["rows"]:
        for item in row.get("waveHistory", []):
            report = item["publication"]
            phases = {p["phase"]: p["invocation"]["effort"] for p in item["phases"]}
            efforts = " / ".join(phases.get(stage, "—") for stage in ("generate", "setup", "domain"))
            evidence = "policy disposition" if item["state"] == "held-by-policy" else "awaiting publication"
            if report:
                link = os.path.relpath(merge_intake.ROOT / report["path"], output.parent) if output else report["path"]
                evidence = f"[{report['basis']}]({link})"
            usd = sum(p["usage"].get("actualUsd", 0) for p in item["phases"] if p["chargedHere"])
            lines.append(f"| #{row['number']} | {item['round']} · {item['state']} | {efforts} | "
                         f"{len(report['attempts']) if report else '—'} | {evidence} | {usd:.6f} |")
    return [*lines, ""]


def markdown(view, output=None):
    timing = f"First assessments completed {view['assessmentFinishedAt']}."
    separate_frontiers = isinstance(view["watermark"], dict)
    if not separate_frontiers:
        timing += f" Merge coverage through {view['watermark']}."
    lines = ["# Merged PR project view", "", timing, "", view["prospectiveSelection"], ""]
    if current := view.get("activeWave"):
        lines.extend([f"Active round {current['round']} at watcher revision `{current['revision']}`. "
                      f"Usage settles with its round receipt.", ""])
    if view.get("waves"):
        lines.extend([f"Publication and spending through {view['asOf']}.", "",
                      "| Round | Sealed outcomes | Executions | Turns | Settled USD | Outstanding USD |",
                      "| --- | --- | ---: | ---: | ---: | ---: |"])
        for wave in view["waves"]:
            totals = wave["costs"]
            outcomes = ", ".join(f"{n} {state}" for state, n in wave["denominator"]["byOutcome"].items())
            lines.append(f"| {wave['round']} | {outcomes} | {totals['executions']} | {totals['turns']} | "
                         f"{totals['actualUsd']:.6f} | {totals['reservedUsd']:.2f} |")
        lines.append("")
    for repo in view["repositories"].values():
        lines.extend([f"## {repo['repository']}", ""])
        if separate_frontiers:
            lines.extend([f"Merge coverage through {repo['frontier']}.", ""])
        lines.extend([
                      f"{repo['completeInventories']} complete pinned inventories across {repo['population']} merged pull requests.",
                      "", *(wave_table(repo, output) if view.get("waves") else []),
                      "| PR | Branch | Pinned range | State | Subjects | Requested generation / domain | Published evidence · cited jobs | Settled USD | First blocker or next action |",
                      "| --- | --- | --- | --- | --- | --- | --- | ---: | --- |"])
        for row in repo["rows"]:
            backlog = row.get("backlog")
            reason = (f"{backlog['owner']} · {backlog['reason']} {backlog['nextAction']}" if backlog else
                      (row.get("policyHold") or row.get("firstBlocker") or {}).get("reason") or row["nextAction"])
            reason = " ".join(reason.splitlines())
            kinds = ", ".join(s["kind"] for s in row["subjects"])
            pin = " → ".join(x[:10] for x in row["pin"]) if row["pin"] else "open"
            settings = row["requestedEffort"] or {}
            efforts = " / ".join(settings[k]["effort"] for k in ("generate", "domain") if k in settings)
            usd = row["cost"].get("settledUsd")
            price = "unsettled" if usd is None else f"{usd:.6f}"
            links = []
            for pub in row.get("publication") or []:
                href = os.path.relpath(merge_intake.ROOT / pub["path"], output.parent) if output else pub["path"]
                label = "import" if not row.get("waveHistory") or row["waveHistory"][-1]["operation"] == "observe" else "review"
                links.append(f"[{label}]({href})")
            evidence = ", ".join(links) or "—"
            lines.append(f"| [#{row['number']}](https://github.com/{repo['repository']}/pull/{row['number']}) | {row['branch']} | "
                         f"{pin} | {row['operatingState']} | {kinds or 'pending'} | {efforts or '—'} | {evidence} · {len(row['attempts'])} | {price} | {reason.replace('|', '/')} |")
        lines.append("")
        if rates := repo.get("shadowEstimate"):
            lines.extend([f"Shadow planning covers {rates['pricedRows']} of {rates['rows']} rows at a conditional "
                          f"${rates['conditionalSubtotalUsd']:.2f}. Actual shadow spend was ${rates['actualUsd']:.2f}. "
                          f"{rates['basis']}", "",
                          "| Bounded operation | Merges | Observed Core cases | Conditional USD |",
                          "| --- | ---: | ---: | ---: |"])
            for route, rate in rates["routes"].items():
                price = "unpriced" if rate["conditionalUsd"] is None else f"{rate['conditionalUsd']:.2f}"
                lines.append(f"| {route} | {rate['merges']} | {len(rate['sample'])} | {price} |")
            lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("registration", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--initial-view", type=Path, help="committed first assessment of the same merge population")
    parser.add_argument("--round-result", type=Path, action="append", default=[], help="sealed round receipt, earliest first")
    parser.add_argument("--active-wave", type=Path, help="registered, unsealed watcher wave at the same census frontier")
    parser.add_argument("--watcher-revision", help="read its published memberships and transitions at this Git revision (default HEAD)")
    parser.add_argument("--effort-config", type=Path, help="project effort-policy JSON config (default llm-dlc/effort-policy.json)")
    parser.add_argument("--override", action="append", default=[],
                        help="per-work effort override (TARGET:KEY=VAL[,...][:REASON], JSON object, or @file.json)")
    args = parser.parse_args()
    if bool(args.initial_view) != bool(args.round_result or args.active_wave) or (args.watcher_revision and not args.active_wave):
        parser.error("supply the initial view with a sealed result or active wave; a watcher revision requires an active wave")
    if (args.effort_config or args.override) and (args.round_result or args.active_wave):
        parser.error("--effort-config and --override apply to first assessment surveys, not settled wave readbacks")
    if args.round_result or args.active_wave:
        import merge_wave_view
        try:
            doc = merge_wave_view.settled_view(merge_intake.ROOT, args.registration, args.initial_view, args.round_result,
                                              active=args.active_wave, revision=args.watcher_revision or "HEAD")
        except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as exc:
            parser.exit(2, f"merge project: {exc}\n")
    else:
        try:
            doc = survey(merge_intake.ROOT, json.loads(args.registration.read_bytes()),
                         config_path=args.effort_config, cli_overrides=args.override)
        except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as exc:
            parser.exit(2, f"merge project: {exc}\n")
    save(args.output.with_suffix(".json"), doc)
    project_pr.atomic_text(args.output.with_suffix(".md"), markdown(doc, args.output))
    print(json.dumps({name: {k: v for k, v in repo.items() if k not in ("rows", "priorAttempts")} for name, repo in doc["repositories"].items()}, indent=2))


if __name__ == "__main__":
    main()
