"""Rebuild the archived 197 class identities and import a direct two-root proof at the corresponding graphs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from route_audit import ENTRY, EXAMPLE, ROOT, load, sha
from targets import change_evidence, change_inventory, entry_discovery, preservation_review, preservation_routes


def run(work):
    archived=load(ROOT/"verification/wide-array-checks.json")
    source=next(r for r in archived["rows"] if r["verdict"]=="violation")
    output=ROOT/"verification/wide-array-checks"/source["verifierOutput"]
    if sha(output)!=source["verifierOutputSha256"]:
        raise ValueError("archived checker bytes differ")
    views={}
    launches={}
    bindings={}
    index=entry_discovery.Index()
    for side,revision in (("old","baseline"),("new","alternative")):
        classes=work/revision
        subprocess.run(["javac","-J-XX:-UsePerfData","-proc:none","-parameters","-g","--release","21","-d",classes,EXAMPLE/revision/"arrays/Update.java"],check=True)
        class_sha=sha(classes/"arrays/Update.class")
        if class_sha!=archived["classSha256"][revision]:
            raise ValueError("historical proof was run on different effective bytes")
        provider=change_inventory.file_digest(classes)
        launch={"classpath":[{"sha256":provider}],"clientIndex":0,"jdk":source["statement"]["models"]["jdk"]}
        launch["key"]=change_inventory.digest(launch)
        launches[side]={"production":launch}
        bindings[side]={"graph":launch["key"],"classSha256":class_sha}
        views[side]=index.view([classes],[provider],21)
    inventory=entry_discovery.discover(views)
    plan={"schema":"java-change-plan/v1","change":"197 direct checked observables","launches":launches,"inventory":inventory,"claims":[]}
    claim=load(EXAMPLE/"claims/both-roots.json")
    dispatch=preservation_routes.dispatch(claim,ENTRY,"explicit array roots","jbmc")
    local=work/"source";local.mkdir()
    (local/"out.json").write_bytes(output.read_bytes())
    envelope={"schema":"bound-preservation-proof/v1","entry":ENTRY,"claim":claim,"engine":"jbmc","route":"explicit array roots",
              "bindings":bindings,"requestId":dispatch["id"],"output":{"path":"out.json","sha256":sha(output)}}
    change_evidence.write_json(local/"proof.json",envelope)
    record=preservation_routes.attach(plan,local/"proof.json",work)
    review=preservation_review.project(plan,work)
    if record["status"]!="refuted" or review["bytecode"]["unexamined"]!=0:
        raise ValueError("a qualified direct proof did not reach its changed method")
    first=review["bytecode"]["methods"][0]
    if first["bodyHits"] or first["checks"][0]["tie"]!="direct checker target":
        raise ValueError("a direct proof was presented as a runtime body hit")
    witness = record["actual"]["witness"]
    first_screen = preservation_review.render(review, details=False)
    if not all(witness[k] in first_screen for k in ("input", "before", "after")):
        raise ValueError("the ordinary review lost the direct checker's counterexample")
    launches["new"]["production"]["key"]="another graph"
    stale=preservation_review.project(plan,work)
    if stale["bytecode"]["unexamined"]!=1 or stale["claims"][0]["status"]!="open":
        raise ValueError("the earlier proof was reused on another deployment")
    return {"source":{"file":str(output.relative_to(ROOT)),"sha256":sha(output)},"bindings":bindings,"entry":ENTRY,
            "actual":record["actual"],"directCheck":record["status"],"methodsWithoutCheck":review["bytecode"]["unexamined"],
            "afterGraphChange":stale["claims"][0]["firstBlocker"],"runtimeHits":first["bodyHits"]}


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--output",type=Path,required=True)
    args=ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="direct-proof-binding-") as tmp:
        change_evidence.write_json(args.output,run(Path(tmp)))
