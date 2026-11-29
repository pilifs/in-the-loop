"""Exercise the real planner, its resume path and the ordinary watcher using only 324's return question."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile
from unittest.mock import patch

from campaign import HERE, ROOT, prepared
from targets import change_evidence, change_inventory, change_plan, preservation_experiment, preservation_review


def run(work):
    case=next(c for c in json.loads((HERE/"domains.json").read_bytes()) if c["id"]=="324")
    jdk,paths=prepared(case,work)
    flags=[]
    for s,opt in (("old","--before"),("new","--after")):
        file=work/(s+".jar")
        with zipfile.ZipFile(file,"w") as archive:
            for child in sorted(paths[s][0].rglob("*.class")):
                archive.writestr(zipfile.ZipInfo(child.relative_to(paths[s][0]).as_posix()),child.read_bytes())
        manifest=work/(s+".json")
        change_evidence.write_json(manifest,{"classpath":[{"file":file.name,"sha256":change_inventory.file_digest(file),"role":"client"}]})
        flags.extend([opt,str(manifest)])
    registration=work/"question.json"
    change_evidence.write_json(registration,{"entry":case["entry"],"domain":{"values":[None,0,1,2],"size":4},
                                            "selected":{"name":"value","fields":["return"]}})
    options=["application",*flags,"--jdk",str(jdk),"--entry",case["entry"],"--preserve-domain",str(registration),
             "--cache",str(work/"cache"),"--checker",os.environ.get("JVMCONTRACT",str(ROOT/"lib/target/release/jvmcontract"))]
    def plan(name,extra):
        where=work/(name+".json")
        change_plan.main([*options,*extra,"--output",str(where)])
        return where,json.loads(where.read_bytes())
    preview,p=plan("preview",[])
    previous = json.loads(preview.read_bytes())
    previous["preservation"]["bytecode"]["methods"][0]["checks"] = [{"claim":"obsolete cached projection"}]
    stale = work / "previous.json"
    change_evidence.write_json(stale, previous)
    capture = preservation_experiment.capture
    during = {}
    def read_live_plan(*args, **kwargs):
        path = work / "execution.json"
        live = json.loads(path.read_bytes())
        review = preservation_review.project(live, work)
        during.update(phase=live["executionState"], statuses=[r["status"] for r in review["claims"]],
                      unexamined=review["bytecode"]["unexamined"], ids=[r["id"] for r in review["claims"]])
        return capture(*args, **kwargs)
    with patch.object(preservation_experiment, "capture", read_live_plan):
        measured,m=plan("execution",["--run","--previous",str(stale)])
    final,f=plan("final",["--run","--previous",str(measured)])
    def identities(review):
        return [r["id"] for r in review["preservation"]["claims"]]
    if not (identities(p)==identities(m)==identities(f)) or [n["status"] for n in p["preservation"]["claims"]]!=["pending","pending"]:
        raise ValueError("the same registered questions did not survive planning and execution")
    if during != {"phase":"running", "statuses":["pending","pending"], "unexamined":1, "ids":identities(p)}:
        raise ValueError("the published live plan omitted a question or counted a check before measurement")
    if [n["status"] for n in f["claims"]]!=["established","refuted"] or len(m["delta"]["newlyCheckedMethods"])!=1:
        raise ValueError("the planner did not discover the callback or twice counted a changed method")
    def receipt(report):
        return json.loads((work/report["claims"][0]["receipt"]["path"]).read_bytes())
    if receipt(m)["launches"]!=4 or receipt(f)["launches"]!=0:
        raise ValueError("the ordinary plan failed to reuse exact raw fields")
    decision=work/"decision.json"
    change_evidence.write_json(decision,{"measurement":f["claims"][0]["executionKey"],"fieldChanges":[{
        "inputEquals":0,"field":"callback count","expectedNew":1,"decision":"fixture approval for the present-zero input"}]})
    revised=work/"assessment.json"
    change_plan.main(["assess-fields","--report",str(final),"--decisions",str(decision),"--output",str(revised)])
    assessment=json.loads(revised.read_bytes())
    if len(assessment["claims"][1]["witnesses"])!=2 or len(assessment["prior"][1]["witnesses"])!=3:
        raise ValueError("approval overwrote the original assessment")
    reviewed = preservation_review.project(assessment, work)
    if (reviewed["bytecode"] != f["preservation"]["bytecode"] or
            [c["cohort"] for c in reviewed["claims"]] != ["registered","additional","reviewed"] or
            [w["arguments"] for w in reviewed["claims"][-1]["observations"]] != [1,2]):
        raise ValueError("the reviewed decision lost its source inventory, cohort or remaining witnesses")
    watcher=subprocess.check_output([sys.executable,ROOT/"llm-dlc/tools/single_run.py","summary","preservation","--change-plan",final],text=True)
    if "callback count" not in watcher or "Input 0" not in watcher or "Established [value]" not in watcher:
        raise ValueError("the ordinary watcher lost a selected claim or the unexpected concrete input")
    altered = json.loads(revised.read_bytes())
    altered["claims"][1].update(status="established", witnesses=[])
    if preservation_review.project(altered, work)["claims"][-1]["status"] != "blocked":
        raise ValueError("a changed saved verdict survived independent rescoring")
    measured_file = work / f["claims"][0]["receipt"]["path"]
    held = measured_file.with_suffix(".withheld")
    measured_file.rename(held)
    try:
        missing = preservation_review.project(assessment, work)
        if missing["bytecode"]["unexamined"] != 1 or missing["claims"][-1]["status"] != "blocked":
            raise ValueError("a missing receipt still received original or reviewed credit")
    finally:
        held.rename(measured_file)
    return {"preview":[r["status"] for r in p["preservation"]["claims"]],
            "original":[r["status"] for r in f["claims"]],"stableObligationIds":identities(f)==identities(p),
            "unexaminedToChecked":len(m["delta"]["newlyCheckedMethods"]),"coldJvms":receipt(m)["launches"],
            "duringMeasurement":{k:v for k,v in during.items() if k!="ids"},
            "previousCoverageRecomputed":len(m["delta"]["newlyCheckedMethods"]) == 1,
            "alteredDecision":"blocked", "unexaminedWithReceiptMissing":missing["bytecode"]["unexamined"],
            "warmJvms":receipt(f)["launches"],"originalWitnesses":3,"afterApproval":2,
            "reviewedLocalized":reviewed["bytecode"]["localized"], "reviewedUnexamined":reviewed["bytecode"]["unexamined"],
            "producerInput":{"publicEntry":case["entry"],"selected":["return"],"values":[None,0,1,2]},
            "watcherFirstScreen":watcher.split("### Claims and observations")[0].strip()}


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="preservation-entrypoint-") as tmp:
        change_evidence.write_json(args.output,run(Path(tmp)))
