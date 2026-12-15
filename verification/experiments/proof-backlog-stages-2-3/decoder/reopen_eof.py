"""Reopen only the earlier separate decoder range leaves and original scalar bindings."""
from pathlib import Path
import json
import sys

ROOT = Path.cwd()
STUDY = ROOT/"verification/experiments/formal-verification-opportunities"
sys.path.insert(0, str(STUDY))
from review import historical_scalar
from methods import expected_cells
from measure import read, sha
from targets import stream_evidence, workflow


def prior():
    registration = read(STUDY/"registration.json")
    name = "eof-separate"
    cover = read(STUDY.parent/"concurrency-proof-library/utf8-cover.json")
    if sha(STUDY/"registration.json") != cover["registrationSha256"]:
        raise ValueError("different prior guard file")
    claim, = [c for c in registration["claims"] if c["id"] == name]
    ref = cover["claims"][name]
    cells = expected_cells("341")
    if cells[-1] != {"lo":3530, "hi":5578, "label":"f09f9880"*3}:
        raise ValueError("different mask order or residual")
    scalar = historical_scalar(claim,registration)
    if scalar["sha256"] != ref["historicalScalar"]["sha256"] or scalar["selectors"] != list(range(4,12)):
        raise ValueError("different historical scalar")
    proved = set(scalar["selectors"])
    receipts = []
    for job in read(STUDY/"collected.json")["jobs"]:
        if job["arm"]!="ranges" or job["task"]!=name or job["status"]!="passed":
            continue
        _,attempt,files = stream_evidence.read_attempt(ROOT,STUDY,job,claim,registration)
        if workflow.canonical_digest(attempt["binding"]) != ref["bindingSha256"]:
            raise ValueError("different historical deployment")
        replay = stream_evidence.ranges(attempt,claim,files,cells)
        gaps = {(c["lo"],c["hi"]) for c in replay["residual"]}
        earned = {i for c in cells if (c["lo"],c["hi"]) not in gaps for i in range(c["lo"],c["hi"])}
        if len(earned)!=replay["provedSelectors"] or replay["admitted"]!=5578:
            raise ValueError("unaccounted selector")
        proved.update(earned)
        receipts.append(dict(job=job["job"],collector=job["collector"],resultSha256=job["receiptSha256"],
                             packSha256=job["packSha256"],selectors=len(earned)))
    if proved!=set(range(3530)) or receipts!=ref["rangeReceipts"]:
        raise ValueError("unmatched prior coverage")
    return dict(selectors=len(proved), firstResidual=3530, binding=ref["bindingSha256"], receipts=receipts)


if __name__=="__main__":
    print(json.dumps(prior(),indent=2))
