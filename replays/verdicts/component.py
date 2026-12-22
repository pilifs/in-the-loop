"""The verdict on each question of a published assessment, and its outcome, as its review recorded them."""
import json
from pathlib import Path
import subprocess

import finite_review
import project_assessment

WATCH = [project_assessment, finite_review]
ROOT = Path(__file__).parents[2]
# Steps that settle verdicts in another way or after live_summary (project_review.render_candidate).
LATER = ("reuse", "sourceEvidence", "consumerEvidence", "firstEvidence", "finiteDomains", "conditionalFrameTransfer",
         "permissionHistories")


def history():
    listed = subprocess.run(["git", "-C", ROOT, "ls-tree", "-r", "--name-only", "HEAD", "--", "verification/projects"],
                            capture_output=True, text=True, check=True).stdout.splitlines()
    for path in (p for p in listed if p.endswith("/review.json")):
        review = json.loads((ROOT / path).read_bytes())
        if {"qualifiedQuestions", "routing"} <= review.keys() and not any(review.get(step) for step in LATER):
            yield path.removeprefix("verification/projects/").removesuffix("/review.json"), \
                {"claims": review["claims"], "routing": review["routing"]}, verdicts(review)


def answer(review):
    return verdicts(project_assessment.live_summary(review, review["routing"]))


def verdicts(review):
    """What was decided. The rest of a question is copied from its claim."""
    return {"outcome": review["primaryOutcome"], "proofs": review["pairedProductProofs"], "questions": {
        q["id"]: {**{k: q[k] for k in ("verdict", "population", "evidenceClass", "expectedRelation", "pairedFormal")},
                  "formal": {side: f["status"] for side, f in q["formal"].items()},
                  "finite": {side: s["finiteVerdict"] for side, s in q["sides"].items() if "finiteVerdict" in s}}
        for q in review["qualifiedQuestions"]}}
