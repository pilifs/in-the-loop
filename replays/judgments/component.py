"""What a judged result amounts to. Its record says so, and so does the short judgment that stands for it.

Until 2026-12-23 agents wrote the whole record by hand. Each of those is shortened here to the answers that decide."""
from pathlib import Path

import finding_confirmation
import judged_results
import review_candidates
import upstream_results

WATCH = [judged_results, upstream_results]
ROOT = Path(__file__).parents[2]
OUTCOMES = {"breach": "report", "intended": "intended", "claim-error": "wrong-prediction", "artefact": "own-setup", "unresolved": "open"}


def history():
    rows = {row["id"]: row for row in review_candidates.joined(ROOT)["candidates"]}
    for ident, decision in review_candidates.decisions(ROOT).items():
        if ident in rows and decision.get("assessments"):
            said = decision["assessments"][-1]["proposal"]
            row = {key: rows[ident].get(key) for key in ("kind", "shape", "claim", "pullRequest", "observed")}
            short = shortened(said, row)
            recorded = {key: said[key] for key in ("interpretation", "surface", "origin", *(["upstream"] if said["upstream"] != "unchecked" else []))}
            if short["outcome"] == "open":  # today's word for a result that somebody could read both ways and held back
                recorded["interpretation"] = "unresolved"
            yield ident, {"row": row, "judgment": short}, {**recorded, "status": finding_confirmation.status(said)}


def shortened(said, row):
    harmless = said["impact"] == "not-demonstrated" and said["action"] == "archive"  # as finding_confirmation.status has it
    outcome = OUTCOMES.get(said["interpretation"]) or ("ask" if said["impact"] == "demonstrated" else "harmless" if harmless else "open")
    if said["upstream"] in ("fix-merged", "verified-fixed"):
        outcome = "repaired"
    short = {"claim": row["claim"], "outcome": outcome}
    if said["upstream"] != "unchecked":
        short["upstream"] = {"issues": said["issues"], "fixes": said["fixes"]}
    # An agent gives these only where the two observations alone would say something else.
    usual = judged_results.decided(row, short)
    return {**short, **{key: said[key] for key in ("origin", "surface") if said[key] != usual[key]}}


def public(given):
    """Without what a program returned. Only whether the two sides agree decides anything."""
    seen = given["row"]["observed"] or {}
    first = seen.get("parent")
    return {**given, "row": {**given["row"], "observed": {side: "as before" if value == first else "changed" for side, value in seen.items()}}}


def answer(given):
    fields = judged_results.decided(given["row"], given["judgment"])
    recorded = {**given["row"], "confirmation": {**fields, "revisit": ""}, "needsReview": False, "evidence": {}}
    return {**fields, "status": finding_confirmation.status(fields), "step": upstream_results.step(recorded, given["judgment"], None, None)[0]}
