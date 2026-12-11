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
import proof_line
from merge_provider import utc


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
    protocol = HERE / "review-protocol.md"
    return {**survey, "round": str(ordinal), "positions": positions, "withheldAtRegistration": withheld,
            "requires": [] if ordinal == 1 else ["1"],
            "decision": "Follow the next merge by merge time in each repository from its assessed source changes to the published review.",
            "accepts": "Keep original pins, caller selection, deployment bindings, preservation controls, per-side grades, costs and first blockers. Freeze case outputs before comparison with the evaluator's expectations.",
            "policy": {"budget": "park"},
            "allowanceCents": {**survey["allowanceCents"], "evaluation": len(positions) * sum(reservation.values())},
            "phaseReservationsCents": reservation,
            "views": {"case-only": {"mode": "blind", "snapshot": snapshot, "narrow": True,
                                    "assets": [{"path": str(protocol.relative_to(ROOT)), "role": "hint",
                                                "sha256": hashlib.sha256(protocol.read_bytes()).hexdigest()}]}}}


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
    destination.write_text(json.dumps(wave, indent=2) + "\n")
