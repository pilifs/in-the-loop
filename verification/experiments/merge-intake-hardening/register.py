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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ordinal", type=int, choices=(1, 2))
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
    wave = register(base, merge_project.survey(ROOT, base), args.ordinal, snapshot, reserved)
    if args.ordinal == 2:
        include_handoff_repair(wave)
    destination.write_text(json.dumps(wave, indent=2) + "\n")
