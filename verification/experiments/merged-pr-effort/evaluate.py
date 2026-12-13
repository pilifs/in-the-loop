"""Reconstruct the bounded Core discovery window using the collector's retained GitHub reads."""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import closing
import hashlib
import json
from pathlib import Path

import calibration
import cohort
from cohort import HERE, ROOT
import earlier_work
import effort_policy
import merge_discovery as discovery
import merge_intake
import merge_portfolio
import merge_project
from merge_provider import GitHub, digest, instant
import merge_wave_view
import spend


def reference(path):
    return {"path": str(path.relative_to(ROOT)), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def interval_reads(plan):
    """Restore the exact commissioned prefix, then reproduce the new journal suffix in memory."""
    old = ROOT / cohort.EXPERIMENTS / "continuous-merged-pr-verification/commissioning.json"
    source = json.loads(old.read_bytes())["sources"]["core"]
    original = merge_intake.frozen_events(ROOT, source)
    repo = plan["numericId"]
    start, end = plan["window"]
    previous = plan["priorFrontier"]
    # A later update of an already observed PR invalidated the earlier December interval.
    december = discovery.successful(original, "reconcile")[-1]
    operations = [("poll", "poll", {"since": previous}),
                  ("gap", "reconcile", {"start": previous, "end": start}),
                  ("window", "reconcile", {"start": start, "end": end}),
                  ("earlier", "reconcile", {"start": december["start"], "end": previous})]
    reads = {}
    frozen_at = cohort.git("show", "-s", "--format=%cI", cohort.FREEZE).decode().strip()
    if not instant(plan["registeredAt"]) <= instant(frozen_at) < instant(end):
        raise ValueError("the protocol was not committed before the cutoff")
    last = end
    with closing(discovery.Journal(Path(":memory:"), True)) as journal:
        with journal.ledger.transaction():
            for event in original:
                journal.ledger.insert_event(event, [])
        for name, operation, args in operations:
            path = HERE / "sources" / (name + ".json")
            provider = GitHub(replay=path)
            if instant(provider.started) < instant(last):
                raise ValueError("out-of-order or premature provider read")
            receipt = discovery.run_read(journal, provider, repo, operation, **args)
            if not receipt["complete"]:
                raise ValueError(f"{name} remains open: {receipt.get('reason')}")
            last = receipt["finishedAt"]
            status = discovery.view(journal.events(repo), start, end, last)
            reads[name] = {**reference(path), "receipt": receipt["id"], "through": last,
                           "frontier": status["lastCompleteFrontier"]}
        events = journal.events(repo)
    suffix = events[len(original):]
    # Digest of the live journal's new events, independently read after the four operations.
    if digest(suffix) != "7fb93c15788a386d94136b6902c3f61f814ac5732adff631176b3ca1d7227bc0":
        raise ValueError("the retained reads do not reproduce the live discovery journal")
    views = {name: discovery.view(events, args["start"], args["end"], last)
             for name, operation, args in operations if operation == "reconcile"}
    for view in views.values():
        if (not view["intervalCoverage"]["complete"] or view["lastCompleteFrontier"] != end
                or view["enrollmentReceipt"] != original[0]["id"]):
            raise ValueError("the two independent reads do not establish contiguous coverage")
        for row in view["rows"]:
            if row["comparison"]:
                merge_intake.resolved(ROOT, {"tapes": [reads["poll"], source["tape"]]}, row)
    census = discovery.view(events, original[0]["config"]["start"], end, last)
    return {"enrollment": original[0]["id"], "prefix": reference(old), "prefixLast": original[-1]["id"],
            "prefixEvents": len(original), "reads": reads, "newEvents": len(suffix), "eventsSha256": digest(suffix),
            "asOf": last, "intervals": views, "enrolledMerges": census["population"],
            "frontier": census["lastCompleteFrontier"], "updateWatermark": census["updateWatermark"],
            "nextPollAt": census["nextPollAt"], "openReads": census["openReads"]}


def project(plan, view):
    """Use the normal assessment, eligibility, elapsed-time and publication yield definitions."""
    cut = plan["historyRevision"]
    settings = effort_policy.for_request(ROOT, plan["adaptive"])
    prior = earlier_work.comparison_index(ROOT, cohort.CORE, cut)
    index = merge_portfolio.prior_index(ROOT, cohort.CORE, view["rows"], cut, prior)
    rows = [merge_project.assess(ROOT, r, view, {"at": plan["evidenceCutoff"], "historyRevision": cut},
                                 None, prior, view["asOf"], prior_index=index, policy_cfg=settings, repo_name="core")
            for r in view["rows"]]
    eligible = sum(bool(r.get("behaviorCandidate")) for r in rows)
    result = {"repository": view["currentName"], "population": len(rows), "eligibleCandidates": eligible,
              "rows": rows, "states": dict(Counter(r["operatingState"] for r in rows)),
              "unresolvedEligibility": [r["identity"] for r in rows if not r.get("assessment", {}).get("complete")],
              "priorAttemptsDigest": digest(index["records"]), "asOf": view["asOf"]}
    merge_portfolio.timing_and_backlog(result, view["asOf"], merge_wave_view.seconds)
    result["waveYield"] = merge_wave_view.yield_counts(result, include_imports=False)
    result["populationYield"] = merge_wave_view.yield_counts(result, include_imports=True)
    coverage = {}
    for name, members in (("all", rows), ("behavioral", [r for r in rows if r.get("behaviorCandidate")])):
        count = len(members)
        assessed = sum(bool(r.get("assessment", {}).get("complete")) for r in members)
        paired = result["waveYield"]["pairedFormalPRs" if name == "all" else "eligiblePairedFormalPRs"]
        coverage[name] = {"denominator": count, "assessed": assessed,
                          "assessmentRate": assessed / count if count else None,
                          "pairedFormal": paired, "pairedFormalRate": paired / count if count else None}
    result["coverage"] = coverage
    return result


def frame_for(project_view, disclosures):
    frame = []
    for row in project_view["rows"]:
        exposure = disclosures["exposures"][row["identity"]]["status"]
        candidate = bool(row.get("behaviorCandidate"))
        subjects = row["subjects"]
        narrower = any(s.get("disposition") in ("scope", "open") for s in subjects)
        ambiguous = (not row.get("assessment", {}).get("complete")
                     or any(s.get("disposition") == "open" or s.get("packagingToInspect") for s in subjects)
                     or (narrower and len(subjects) > 1))
        eligible = (candidate and row["disposition"] == "ready-for-assessment"
                    and exposure == "no public hit, isolation pending")
        frame.append({"number": row["number"], "identity": row["identity"], "mergedAt": row["mergedAt"],
                      "pin": row["pin"], "tier": row.get("rating"), "exposure": exposure, "eligible": eligible,
                      "ambiguousOrMixedExclusion": ambiguous,
                      "cheapOrExcluded": not eligible or narrower or row.get("rating") == "routine"})
    return frame


def reconstruct(plan):
    discovery_record = interval_reads(plan)
    roster = discovery_record["intervals"]["window"]
    review = project(plan, roster)
    exposures = cohort.disclosures(plan, review["rows"])
    selected = cohort.sample(plan, frame_for(review, exposures))
    return discovery_record, review, exposures, selected


def study(plan, sample, as_of):
    """The family cost snapshot accounts for absence of work independently of the sampler."""
    path = HERE / "queue-at-cut.json"
    queue = json.loads(path.read_bytes())
    charges = queue["costs"]["cases"]
    if (queue["active"] != plan["parent"] or queue["costs"]["family"] != plan["parent"]
            or instant(queue["at"]) < instant(as_of) or queue["settings"]["members"]["domain"]["session"] != "fresh"):
        raise ValueError("unrelated family, timing or session settings")
    family = cohort.LOOPS + "rounds/" + plan["parent"]
    receipts = cohort.git("ls-tree", "-r", "--name-only", queue["revision"], "--", family)
    if (receipts or queue["rounds"] or any(charges.values()) or sample["selected"]
            or sample["mandatoryAudit"] or sample["additionalAudit"]):
        raise ValueError("nonempty evaluation requires the sealed independent attempts and audit receipts")
    matched = spend.compare(plan, [], [])
    return {"queue": reference(path), "caseSpend": charges, "matched": matched,
            "shortfall": {"pairs": plan["targetPairs"] - matched["measured"],
                          "additionalAudit": plan["additionalAudit"] - len(sample["additionalAudit"])},
            "auditFindings": [], "armObservations": [],
            "interventions": [], "exposure": "No arm, assessor or audit session started.",
            "retentionRate": None, "falseExclusionRate": None, "expansion": "pending",
            "continueFrom": plan["window"][1]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", action="store_true", help="emit only the sampled identities and flags")
    args = parser.parse_args()
    plan = cohort.protocol()
    acquisition, review, exposure, sample = reconstruct(plan)
    if args.sample:
        print(json.dumps(sample, indent=2, sort_keys=True))
        return
    if calibration.replay(plan) != json.loads((HERE / "calibration.json").read_bytes()):
        raise ValueError("historical calibration changed")
    if spend.synthetic(plan) != json.loads((HERE / "synthetic.json").read_bytes()):
        raise ValueError("cost controls changed")
    if exposure != json.loads((HERE / "disclosures.json").read_bytes()):
        raise ValueError("historical or case-specific disclosure index changed")
    if sample["frame"] != json.loads((HERE / "frame.json").read_bytes()):
        raise ValueError("independent frame reconstruction disagrees")
    # Leave the out-of-window comparisons in the census only, away from the sampling frame.
    intervals = {}
    for name, view in acquisition.pop("intervals").items():
        intervals[name] = {key: view[key] for key in (
            "interval", "intervalCoverage", "population", "branches", "unresolvedPins", "pinnedRate", "rosterDigest")}
        intervals[name]["merges"] = [{key: row[key] for key in (
            "identity", "mergedAt", "receipt", "supersedes", "comparison")} for row in view["rows"]]
    result = {"preregistration": cohort.FREEZE, "acquisition": acquisition, "intervals": intervals,
              "project": review, "sample": sample, "study": study(plan, sample, acquisition["asOf"])}
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
