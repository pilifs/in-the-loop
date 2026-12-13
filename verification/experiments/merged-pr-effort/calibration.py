"""Retrospective effort choices on the 47 disclosed, pre-generation Core records in brief 07."""
from collections import Counter
import hashlib
import json

from cohort import EXPERIMENTS, ROOT, git, protocol
import effort_policy
import merge_intake
import merge_portfolio
import merge_project
from merge_provider import digest, instant


def replay(plan):
    """Hold the original classifier inputs and historical evidence cut constant across policies."""
    inputs = {}

    def read(name):
        path = EXPERIMENTS + "continuous-merged-pr-verification/" + name + ".json"
        raw = git("show", plan["historyRevision"] + ":" + path)
        inputs[path] = hashlib.sha256(raw).hexdigest()
        return json.loads(raw)

    wave = read("commissioning")
    original = read("initial-view")
    cut = wave["historyRevision"]
    if instant(git("show", "-s", "--format=%cI", cut).decode().strip()) > instant(original["asOf"]):
        raise ValueError("future precedent revision")
    roster = merge_intake.snapshot(ROOT, wave["sources"]["core"], wave["at"])
    rows = original["repositories"]["core"]["rows"]
    merged = {r["identity"]: r for r in roster["rows"]}
    if (len(rows) != len(merged) or {r["identity"] for r in rows} != set(merged)
            or roster["lastCompleteFrontier"] != plan["priorFrontier"] or wave["at"] != original["asOf"]):
        raise ValueError("different disclosed population or cutoff")
    prior = merge_portfolio.prior_index(ROOT, roster["currentName"], roster["rows"], cut)
    configs = {arm: effort_policy.for_request(ROOT, plan[arm]) for arm in ("adaptive", "fixed")}
    effort = {arm: {tier: effort_policy.resolve_tier(ROOT, cfg, tier)["effort"]
                    for tier in effort_policy.LEVELS} for arm, cfg in configs.items()}
    rated = []
    levels = Counter()
    import_counts = Counter()
    changes = []
    for row in rows:
        identity = row["identity"]
        source = merged[identity]
        if (row["observation"] != source["receipt"] or row["pin"] != source["comparison"]
                or row["evidenceCutoff"] != wave["at"]):
            raise ValueError("pre-generation comparison changed")
        context = {"number": row["number"], "branch": row["branch"], "pin": row["pin"],
                   "cutoffRevision": cut, "evidenceCutoff": wave["at"], "priorRecords": prior["records"],
                   "profileAtCutoff": prior["profileAtCutoff"], "catalogExamples": prior["catalogExamples"]}
        subjects = []
        for old in row["subjects"]:
            if old["method"] == "advisory metadata":
                continue
            subject = {"decision": old["disposition"], "subject": old["kind"], "files": old["files"],
                       "consumer": old["consumer"], "method": old["method"],
                       "packagingToInspect": old.get("packagingToInspect")}
            choices = {arm: merge_project.rating(subject, context=context, policy_cfg=cfg, root=ROOT)
                       for arm, cfg in configs.items()}
            adaptive = choices["adaptive"]
            tier = adaptive["level"]
            for arm, result in choices.items():
                if result["level"] != tier or result["effort"] != effort[arm][tier]:
                    raise ValueError("the fixed mapping changed the classification or failed to apply")
            subjects.append({"id": old["id"], "tier": tier, "method": old["method"],
                             "precedents": {k: v for k, v in adaptive["precedentBasis"].items() if v}})
        level = max((s["tier"] for s in subjects), key=effort_policy.LEVELS.index, default=None)
        levels[level or "maintainer"] += 1
        if row.get("rating") != level:
            changes.append(row["number"])
        if level == "routine":
            import_counts["exact" if any(s["precedents"].get("exactQualified") for s in subjects)
                          else "component"] += 1
        rated.append({"identity": identity, "previous": row.get("rating"), "tier": level,
                      "subjects": subjects, "behaviorCandidate": row.get("behaviorCandidate", False)})
    return {"scope": "Disclosed 07 planning inputs at a single historical cutoff. No arm or audit execution.",
            "originalPolicy": original["policy"], "inputs": inputs, "cut": cut, "at": wave["at"],
            "priorRegistrations": len(prior["records"]), "priorDigest": digest(prior["records"]),
            "mapping": effort, "counts": dict(levels), "routineSources": dict(import_counts),
            "changedTier": changes, "rows": rated}


if __name__ == "__main__":
    print(json.dumps(replay(protocol()), sort_keys=True, separators=(",", ":")))
