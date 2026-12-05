"""Recheck example 341's five original positive obligations from their sealed leaf evidence."""

import copy
import json
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
STUDY = HERE.parent / "formal-verification-opportunities"
sys.path.insert(0, str(STUDY))
from review import historical_scalar
from methods import expected_cells
from measure import ROOT, read, sha
from targets import stream_evidence, workflow
import proof_coverage


def refusal(operation):
    try:
        operation()
    except ValueError as error:
        return str(error)
    raise ValueError("the changed evidence was accepted")


def check():
    registration = read(STUDY / "registration.json")
    jobs = read(STUDY / "collected.json")["jobs"]
    cells = expected_cells("341")
    domain = tuple(range(cells[-1]["hi"]))
    if domain != tuple(range(5578)):
        raise ValueError("the original selector denominator changed")
    claims = {c["id"]: c for c in registration["claims"] if c["example"] == "341" and c["id"] != "units-separate"}
    checkout = read(HERE / "first-read.json")
    previous_file = STUDY / "comparison.json"
    if sha(previous_file) != checkout["evidence"][str(previous_file.relative_to(ROOT))]:
        raise ValueError("the initial published comparison changed")
    previous = read(previous_file)["claims"]
    output, challenges = {}, {}
    for name, claim in claims.items():
        scalar = historical_scalar(claim, registration)
        old = previous[name]["historicalScalar"]
        if not scalar or (scalar["sha256"], scalar["record"]) != (old["sha256"], old["record"]):
            raise ValueError(f"{name} lost its original scalar receipt")
        scalar_ids = scalar["selectors"]
        proof_coverage.index_cover(range(4, 12), scalar_ids, int)
        proved = set(scalar_ids)
        receipts = []
        binding = None
        for job in jobs:
            if job["arm"] != "ranges" or job["task"] != name or job["status"] != "passed":
                continue
            _, attempt, files = stream_evidence.read_attempt(ROOT, STUDY, job, claim, registration)
            identity = workflow.canonical_digest(attempt["binding"])
            if binding is not None and identity != binding:
                raise ValueError(f"{name} cannot pool different deployment or claim bindings")
            binding = identity
            replay = stream_evidence.ranges(attempt, claim, files, cells)
            open_cells = {(c["lo"], c["hi"]) for c in replay["residual"]}
            closed = [c for c in cells if (c["lo"], c["hi"]) not in open_cells]
            checked = {s for c in closed for s in range(c["lo"], c["hi"])}
            if replay["admitted"] != len(domain) or len(checked) != replay["provedSelectors"]:
                raise ValueError("range receipts disagree with the selector denominator")
            proved.update(checked)
            receipts.append({"job": job["job"], "collector": job["collector"], "resultSha256": job["receiptSha256"],
                             "packSha256": job["packSha256"], "selectors": len(checked)})
            if name == "units-stream" and job["trial"] == "first":
                challenges["deleted-scalar"] = refusal(
                    lambda: proof_coverage.index_cover(range(4, 12), scalar_ids[1:], int))
                changed = copy.deepcopy(attempt)
                a, b = [c for c in closed if c["hi"]-c["lo"] == 1][:2]
                leaves = {(c["lo"], c["hi"]): i for i, c in enumerate(changed["leaves"])}
                victim, donor = leaves[a["lo"], a["hi"]], leaves[b["lo"], b["hi"]]
                changed["leaves"][victim] = changed["leaves"][donor]
                challenges["compensating-passing-range"] = refusal(
                    lambda: stream_evidence.ranges(changed, claim, files, cells))
                challenges["units-as-eof"] = refusal(
                    lambda: stream_evidence.read_attempt(ROOT, STUDY, job, claims["eof-stream"], registration))
        missing = next(s for s in domain if s not in proved)
        if missing != previous[name]["firstOpenAcrossReceipts"]["selector"] or not receipts:
            raise ValueError(f"{name} residual differs from the original receipts")
        output[name] = {"denominator": len(domain), "strictSelectors": len(proved), "firstResidual": missing,
                        "bindingSha256": binding, "historicalScalar": {"path": scalar["record"], "sha256": scalar["sha256"]},
                        "rangeReceipts": receipts}
    if set(challenges) != {"deleted-scalar", "compensating-passing-range", "units-as-eof"}:
        raise ValueError("missing coverage falsifier")
    return {"schema": "utf8-selector-coverage-recheck/v1", "registrationSha256": sha(STUDY / "registration.json"),
            "claims": output, "refusals": challenges}


if __name__ == "__main__":
    print(json.dumps(check(), indent=2))
