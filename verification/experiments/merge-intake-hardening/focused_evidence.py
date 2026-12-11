"""Reopen Round 3's focused reviews, accepted targets, original setup owners and unanswered registrations."""
import json
import tempfile
from collections import Counter
from pathlib import Path

import pair_evidence as pe
import project_review
import review_preparation


def replay_review(case, line, pair, published):
    """Requalify the existing collector outputs in a private case directory, including the target's original JVM oracle."""
    view = {"jobs": [{"id": a["job"], "state": a["state"], "result": {"where": "other-head", "commit": line}}
                     for a in published["attempts"]]}
    with tempfile.TemporaryDirectory(prefix="intake-review-") as directory:
        root = Path(directory)
        review_preparation.localize(pe.ROOT, root, case, directory=True)
        with review_preparation.reading(root, pe.ROOT, repository=pe.ROOT):
            replay = project_review.collect(root, pair, view)
    if replay["state"] != "reported" or replay["claims"] != published["claims"]:
        raise ValueError(f"the collected results do not reproduce the published claims of {case}")
    return replay


def freeze():
    first = pe.document("HEAD", pe.EXPERIMENT / "first-setups.json")
    pairs = pe.document("HEAD", pe.EXPERIMENT / "pair-evidence.json")
    path, = (pe.ROUNDS / "3/results").glob("*.json")
    seal, declared, line = pe.reader.read_seal(pe.ROOT, path, pe.ROUNDS.name)
    previous = dict(pairs["latestAssessmentGrades"])
    original_owners = dict(first["sourceSetup"])
    original_cases = {}
    for n in ("1", "2"):
        prior_path, = (pe.ROUNDS / n / "results").glob("*.json")
        prior, _, source = pe.reader.read_seal(pe.ROOT, prior_path, pe.ROUNDS.name)
        if prior["sealSha256"] != pairs["seals"][int(n) - 1]:
            raise ValueError("pair evidence names another round")
        for m in prior["members"]:
            if m["attempt"] == "first":
                case = Path(m["case"])
                pair = pe.document(source, case / "comparison.json")
                root = Path(pair["setup"]["record"]).parent
                files = [root / f for f in ("request.json", "setup-record.json", "setup-record.md", "input-lock.json")]
                original_owners.update(pe.files_at(source, files))
                original_cases[m["mergeIntake"]["merge"]] = (case, pair["setup"])
    historical = {p: digest for m in first["members"] + pairs["members"] for p, digest in m["caseFiles"].items()}
    if not (len(original_cases) == 6 and pe.files_at(line, historical) == historical
            and pe.files_at(line, original_owners) == original_owners):
        raise ValueError("an original case, setup or sealed assessment changed by Round 3")

    latest = dict(previous)
    fix_proven = set()
    attempted, last_round, members = dict(previous), {}, []
    for declared_member, m in zip(declared, seal["members"], strict=True):
        case = Path(m["case"])
        identity = m["mergeIntake"]["merge"]
        original, owner = original_cases[identity]
        pair = pe.document(line, case / "comparison.json")
        if case != original / "assessments" / m["assessment"] or pair["setup"] != {**owner, "created": False}:
            raise ValueError("the assessment did not use the original comparison and setup owner")
        grades = pe.grades(m, line)
        attempted[identity] = last_round[identity] = grades
        row = {"slot": m["slot"], "of": declared_member["of"], "case": str(case), "identity": identity,
               "outcome": m["outcome"]["state"], "revisions": {"parent": pair["before"], "fix": pair["after"]},
               "planSha256": pe.sha(pe.read(line, case / "plan.json")), "grades": grades, "setup": pair["setup"],
               "exposureAlerts": dict(Counter(x["kind"] for x in m["exposures"]))}
        if evidence := m["outcome"].get("evidence"):
            published = pe.document(line, evidence["review"])
            replay = replay_review(case, line, pair, published)
            jobs = [pe.collector(line, case, a) for a in replay["attempts"]]
            for job in jobs:
                if pe.files_at(job["source"], original_owners) != original_owners:
                    raise ValueError("a shared owner differed before member publication")
            setup = pe.baseline.preparation(line, pe.document(line, owner["record"]))
            provider = pe.document(line, case / "plan.json")["route"]["provider"]
            strict = {claim["id"]: {side: result["targetQualification"] for side, result in claim["sides"].items()
                                    if result.get("targetQualification")} for claim in replay["claims"]}
            row.update(publication=evidence, claimsReproduced=True, collectors=jobs,
                       bindings=pe.deployment_bindings(line, case, replay, setup, provider),
                       originalOwnersUnchangedAtJobSources=True, qualifiedTargets={k:v for k,v in strict.items() if v},
                       supersededJobs={a["job"]: {"planRevision": a["gradedAgainst"]["revision"],
                                                 "finiteRows": len(a["gradedAgainst"]["rows"])}
                                       for a in replay["attempts"] if a.get("gradedAgainst")})
            if any(c["role"].lower() not in ("control", "preservation")
                   and strict[c["id"]].get("fix", {}).get("status") == "established" for c in replay["claims"]):
                fix_proven.add(identity)
            latest[identity] = grades
        else:
            row["blocker"] = {k: m["outcome"][k] for k in ("stage", "blocker", "why")}
        members.append(row)
    return {"schema": "merge-intake-focused-readback/v1", "seal": seal["sealSha256"], "line": line,
            "previousSeals": pairs["seals"], "originalSetupFiles": original_owners, "priorCaseFiles": historical,
            "originalOwnersAndPriorCaseFilesUnchanged": True, "originalOwners": len(original_cases),
            "firstAttemptTotals": pairs["firstAttemptTotals"], "throughRound2Totals": pe.tally(previous),
            "round3OnlyTotals": pe.tally(last_round), "latestAttemptTotals": pe.tally(attempted),
            "latestPublicationOrOriginalHoldTotals": pe.tally(latest),
            "qualifiedFixPRs": sorted(fix_proven),
            "members": members}


if __name__ == "__main__":
    print(json.dumps(freeze(), indent=2))
