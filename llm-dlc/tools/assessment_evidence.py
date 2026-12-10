"""Pinned original assessment evidence and its outcome rules."""
import json
import re
import subprocess

import project_pr
from project_evidence import digest


def original_bytes(root, revision, path):
    from review_preparation import git_root
    if not re.fullmatch("[a-f0-9]{40}", revision):
        raise project_pr.Problem("evidence reuse needs the full immutable repository commit")
    source = subprocess.run(["git", "-C", str(git_root(root)), "cat-file", "blob", revision + ":" + path.as_posix()],
                            capture_output=True)
    if source.returncode:
        raise project_pr.Problem(f"prior evidence is unavailable at {revision[:12]} in {path}")
    return source.stdout


def baseline(root, pair, revision):
    source_dir = project_pr.folder({k:v for k,v in pair.items() if k != "assessment"})
    def read(name):
        return original_bytes(root, revision, source_dir / name)
    old = json.loads(read("comparison.json"))
    if any(old.get(k) != pair.get(k) for k in ("url", "before", "after", "kind")):
        raise project_pr.Problem("the requested evidence does not belong to both pinned revisions")
    plan, report = read("plan.json"), read("review.json")
    if json.loads(report).get("state") != "reported":
        raise project_pr.Problem("the selected generation has no completed evidence review")
    return source_dir, old, json.loads(plan), json.loads(report), {"commit": revision, "case": str(source_dir),
                      "planSha256": digest(plan), "reviewSha256": digest(report)}


def primary_outcome(questions, covered="established"):
    verdicts = {q["verdict"] for q in questions if q["role"].lower() == "intent"}
    if verdicts == {"established"}:
        return covered
    if verdicts == {"refuted"}:
        return "refuted"
    return "partial" if "established" in verdicts else "open"


def paired_formal(claim, formal):
    if (claim.get("formalRelation") != "same-property" or claim.get("role", "").lower() == "control"
            or set(formal) != {"parent","fix"}):
        return False
    left, right = formal["parent"], formal["fix"]
    return (all(f.get("status") == "established" and f.get("receipt") for f in (left,right))
            and all(k in left and k in right and left[k] == right[k] for k in ("assert","assume","bounds","checkedEntry","jdk"))
            and bool(left["checkedEntry"]) and bool(left["assert"]) and bool(left["bounds"]) and bool(left["jdk"]))

