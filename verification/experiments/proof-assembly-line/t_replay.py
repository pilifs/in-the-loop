"""Replay the eight first-pass resolutions against the ten pinned Spring Boot pairs."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.append(str(ROOT / "llm-dlc/tools"))
import proof_line

KEYS = {"T01":"124e28c83817","T02":"f8edd86766f3","T04":"7c90bd1e6c48","T05":"1e015abb7d98",
        "T06":"f6c072aecbbf","T07":"3cc3ec92999c","T08":"d309f386a818","T10":"0c086776ae79"}


def replay(root):
    lock=json.loads((root/"verification/setups/proof-assembly-line/input-lock.json").read_bytes())
    pairs={}
    for entry in lock["entries"]:
        if entry["kind"]=="revision":
            for c in entry["cases"]:
                pairs.setdefault(c["case"],{})[c["as"]]=entry["commit"]
    rows=[];results=[]
    for i,(case,pair) in enumerate(sorted(pairs.items())):
        receipt=None
        if case in KEYS:
            candidates=sorted((root/"verification/results/2026/11/29").glob("*resolve-"+KEYS[case]+"-*/result.json"))
            receipt=json.loads(candidates[0].read_bytes())
            operation_path=next((root/"verification/readiness").glob(KEYS[case]+"*.json"))
            operation=json.loads(operation_path.read_bytes())
            if operation["describes"]["revisions"]!=pair:
                raise ValueError(f"{case}: first readiness belongs to another revision pair")
        status="never-started" if not receipt else "ready" if receipt["status"]=="passed" else "blocked"
        rows.append(dict(name=case,case="verification/projects/spring-projects/spring-boot/"+case, stage="domain",
                         active=False,age=i,why=None if status=="ready" else status))
        results.append(dict(case=case,pins=pair,disposition=status,receipt=receipt["id"] if receipt else None))
    ledger={};policy=proof_line.configured({"high":2,"low":0})
    first,_=proof_line.choose(rows,policy,ledger)
    if first["name"]!="T04" or not ledger["paused"]:
        raise AssertionError("T04 must pass the blocked first cases while the ready buffer is full")
    rows.append(dict(name="late prerequisite",case=rows[0]["case"],stage="setup",active=False,age=20,why=None,unblocks=True))
    unblock,_=proof_line.choose(rows,policy,ledger)
    assert unblock["name"]=="late prerequisite"
    return {"inputLock":lock["state"],"submitted":len(results),"cases":results,"firstReadyProof":first["name"],
            "T10":next(r["disposition"] for r in results if r["case"]=="T10"),
            "readyBuffer":ledger["ready"],"speculationPaused":ledger["paused"],"nextWithParkedProof":unblock["name"]}


if __name__=="__main__":
    print(json.dumps(replay(ROOT),indent=2))
