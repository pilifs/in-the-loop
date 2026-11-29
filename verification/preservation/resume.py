"""Exercise stable raw fields, an empty cache, changed deployments, and new unsupported observation requests."""
import argparse
import json
from pathlib import Path
import tempfile

from campaign import HERE, prepared
from targets import change_evidence, preservation_experiment as observed, preservation_scope


def run(work):
    case=next(c for c in json.loads((HERE/"domains.json").read_bytes()) if c["id"]=="324")
    jdk,all_paths=prepared(case,work)
    paths={s:all_paths[s] for s in ("old","new")}
    jdks={s:jdk for s in paths}
    def measure(cache,domain,context):
        return observed.capture(paths,jdks,case["entry"],domain,work/cache,context=context)
    base=case["domain"]
    first=measure("cache",base,{"model":"original JVM","fixture":"isolated"})
    warm=measure("cache",base,first["basis"]["context"])
    clean=measure("empty",base,first["basis"]["context"])
    if warm["launches"] or clean["launches"]!=4 or warm["measurements"]!=clean["measurements"] or clean["identity"]!=first["identity"]:
        raise ValueError("warm reuse differs from independent fresh executions")
    scores=observed.assess(first["columns"],first["measurements"],case["projections"],first["identity"])
    prior=[row["id"] for row in scores]
    updated=preservation_scope.reassess(first,case["projections"],[{"inputEquals":0,"field":"callback count","expectedNew":1,
            "decision":"fixture review of the callback for the single present-zero input"}],prior=prior)
    if updated["claims"][1]["status"]!="refuted" or len(updated["claims"][1]["witnesses"])!=2:
        raise ValueError("one input approval obscured another input")
    rejected={}
    for field,value in (("getter","another public getter"),("receiverIdentity","clone"),("history",["call","call"])):
        try:
            measure("cache",{**base,field:value},first["basis"]["context"])
        except ValueError as error:
            rejected[field]=str(error)
        else:
            raise ValueError(f"{field} reused an observation that was never made")
    reopened={}
    variations={"input bound":({**base,"values":[None,1],"size":2},first["basis"]["context"]),
                "model":(base,{"model":"new model digest","fixture":"isolated"}),
                "fixture":(base,{"model":"original JVM","fixture":"new fixture digest"})}
    for name,(domain,context) in variations.items():
        changed=measure("cache",domain,context)
        if changed["launches"]!=4 or changed["identity"]==first["identity"]:
            raise ValueError(f"{name} reused stale evidence")
        reopened[name]=changed["launches"]
    (paths["new"][0]/"changed-resource.txt").write_text("different deployment")
    changed=measure("cache",base,first["basis"]["context"])
    if changed["launches"]!=4 or changed["identity"]==first["identity"]:
        raise ValueError("changed provider reused stale evidence")
    reopened["provider bytes"]=changed["launches"]
    return {"coldLaunches":first["launches"],"emptyCacheLaunches":clean["launches"],"warmLaunches":warm["launches"],
            "rescoredWithoutLaunch":updated["id"],"preservedOriginalFindings":len(scores[1]["witnesses"]),
            "remainingAfterApproval":len(updated["claims"][1]["witnesses"]),"unsupported":rejected,
            "newLaunches":reopened,"contextControls":"model and fixture identity substitutions on the in-process caller",
            "retainedReceipt":first["sha256"]}


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--output",type=Path,required=True)
    args=ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="preservation-resume-") as folder:
        change_evidence.write_json(args.output,run(Path(folder)))
