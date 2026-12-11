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
import merge_intake
import merge_portfolio
from merge_provider import digest, instant, save, utc
import project_pr
import project_routing

RULE = "merged-subject-effort/v1"
LEVELS = ("scope", "routine", "transfer", "novel")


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


def rating(subject, prior):
    kind = subject["subject"]
    if subject["decision"] == "scope":
        level, confidence, why = "scope", "high", "The changed consumer and both source blobs are identified."
    elif subject["method"] in ("controlled-schedule", "benchmark"):
        level, confidence, why = "novel", "medium", "A schedule model or a measurement protocol is a separate obligation."
    elif subject["decision"] == "open":
        level, confidence, why = "novel", "low", "The pinned inventory has an unresolved consumer."
    else:
        level, confidence = "transfer", "medium"
        why = "A candidate must requalify its deployment, caller and controls." if prior else "No exact qualified caller and control are indexed for this subject."
    return {"policy": RULE, "level": level, "confidence": confidence, "factor": why,
            "consequence": f"Incorrect qualification would overstate evidence for {subject['consumer']}.",
            "effort": {"generate": {"scope": None, "routine": "low", "transfer": "medium", "novel": "high"}[level],
                       "setup": None if level == "scope" else "high",
                       "domain": {"scope": None, "routine": "low", "transfer": "high", "novel": "max"}[level]},
            "reconsiderWhen": ("The effective packaging or executing consumer differs." if level == "scope" else
                               "A receipt binds the predicate, caller history, both artifacts, observation, route, bounds and independent controls.")}


def assess(root, row, roster, request, selected, previous, assessed_at):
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
                      assessment={"id": digest([row["receipt"], RULE, "maintainer-advisory"]), "policy": RULE,
                                  "route": "advisory metadata", "complete": listing is not None,
                                  "changedFiles": listing.count(b"\0") if listing is not None else None},
                      subjects=[{"kind": "published advisory", "consumer": "project maintainers", "method": "advisory metadata"}])
        return result
    imports = [retained(root, ref, row) for ref in row["reviews"]]
    result["imports"] = imports
    result["attempts"] = sorted({job for old in imports for job in old.get("producers", [])})
    routing = project_routing.assess(pair)
    result["assessment"] = {"id": digest([row["receipt"], RULE, project_routing.digest(routing)]), "policy": RULE,
                            "revisions": routing["revisions"], "trees": routing["trees"], "complete": routing["complete"],
                            "routingSha256": project_routing.digest(routing), "changedFiles": routing["changedFiles"],
                            "receiptToAssessmentSeconds": age(row["discoveredAt"], assessed_at)}
    if not routing["complete"]:
        result.update(operatingState="blocked", firstBlocker={"stage": "inventory", "reason": routing["firstBlocker"]},
                      nextAction="Source preparation must recover the two named Git trees and classify their complete difference.")
        return result
    numbers = [r for r in previous if r["number"] == row["number"]]
    for subject in routing["rows"]:
        materials = [{k: f[k] for k in ("side", "path", "blob", "module") if k in f} for f in subject["files"]]
        result["subjects"].append({"id": subject["id"], "kind": subject["subject"], "consumer": subject["consumer"],
                                   "method": subject["method"], "disposition": subject["decision"],
                                   "question": subject["question"], "needsOnBothSides": subject["minimumInput"],
                                   "basis": subject["rationale"], "files": materials,
                                   **{k: subject[k] for k in ("actionReferences", "changedDocumentation", "sourceChecks") if k in subject},
                                   "rating": rating(subject, imports)})
    result["indexedHistory"] = {"repositoryComparisons": len(previous), "samePRComparisons": len(numbers),
                                "samePRNamedAssessments": sum(len(r["assessments"]) for r in numbers),
                                "cutoffRevision": request["historyRevision"], "exactPublishedImports": len(imports),
                                "closestMismatch": "the same module alone does not qualify the predicate, original deployment or control"}
    highest = max((s["rating"] for s in result["subjects"]), key=lambda r: LEVELS.index(r["level"]))
    eligible = any(s["disposition"] in ("focused", "build-proof") for s in result["subjects"])
    result.update(rating=highest["level"], behaviorCandidate=eligible, operatingState="assessed-only", nextAction=(
        "Keep shadow assessment and its cost estimate." if row["consumerDisposition"] == "shadow" else
        "Select a bounded registration and an allowance before dispatch." if eligible else "Publish the qualified source disposition when selected."))
    if selected:
        result.update(registration={k: selected[k] for k in ("question", "control", "scope", "pool")},
                      requestedEffort=selected.get("settings"), nextAction="Read the ordinary round membership and its publication receipt.")
        if all(m.get("operation") == "observe" for m in selected.get("members") or [{}]):
            result["operatingState"] = "published" if any(x.get("state") == "imported" for x in imports) else "blocked"
        else:
            result["operatingState"] = "waiting for capacity"
    if any(i.get("state") == "imported" for i in imports):
        result["publication"] = [{"path": i["path"], "sha256": i["sha256"], "revision": i["revision"]} for i in imports if i["state"] == "imported"]
        if not selected and row["consumerDisposition"] == "ready-for-assessment":
            result.update(operatingState="published", nextAction="Follow the imported scope and retain unanswered subjects for reassessment.")
    return result


def survey(root, request):
    repositories = {}
    started = utc()
    with ThreadPoolExecutor(max_workers=3) as pool:
        for name, source in request["sources"].items():
            roster = merge_intake.snapshot(root, source, request["at"])
            selected = {p["number"]: p for p in request["positions"] if p["repository"] == name}
            history = earlier_work.comparison_index(root, roster["currentName"].lower(), request["historyRevision"])
            rows = list(pool.map(lambda row: assess(root, row, roster, request, selected.get(row["number"]), history, started),
                                 roster["rows"]))
            states = dict(Counter(r["operatingState"] for r in rows))
            repos = {"repository": roster["currentName"], "frontier": roster["lastCompleteFrontier"],
                     "updateWatermark": roster["updateWatermark"], "population": len(rows),
                     "completeInventories": sum(bool(r.get("assessment", {}).get("complete")) for r in rows),
                     "states": states, "eligibleCandidates": sum(bool(r.get("behaviorCandidate")) for r in rows),
                     "ageOfOldestUnfinishedMergeSeconds": max((age(r["mergedAt"], request["at"]) for r in rows if r["operatingState"] != "published"), default=None),
                     "rows": rows}
            merge_portfolio.history(root, repos, request["historyRevision"], history)
            repositories[name] = repos
    return {"schema": "merge-project-view/v1", "policy": RULE, "asOf": request["at"], "assessmentStartedAt": started,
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
            evidence = "awaiting publication"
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
                      (row.get("firstBlocker") or {}).get("reason") or row["nextAction"])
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
    args = parser.parse_args()
    if bool(args.initial_view) != bool(args.round_result or args.active_wave) or (args.watcher_revision and not args.active_wave):
        parser.error("supply the initial view with a sealed result or active wave; a watcher revision requires an active wave")
    if args.round_result or args.active_wave:
        import merge_wave_view
        try:
            doc = merge_wave_view.settled_view(merge_intake.ROOT, args.registration, args.initial_view, args.round_result,
                                              active=args.active_wave, revision=args.watcher_revision or "HEAD")
        except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as exc:
            parser.exit(2, f"merge project: {exc}\n")
    else:
        doc = survey(merge_intake.ROOT, json.loads(args.registration.read_bytes()))
    save(args.output.with_suffix(".json"), doc)
    project_pr.atomic_text(args.output.with_suffix(".md"), markdown(doc, args.output))
    print(json.dumps({name: {k: v for k, v in repo.items() if k not in ("rows", "priorAttempts")} for name, repo in doc["repositories"].items()}, indent=2))


if __name__ == "__main__":
    main()
