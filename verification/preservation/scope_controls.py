"""Keep weaker projections, unobserved effects and vacuous complements out of preservation counts."""
import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"examples/tools"))
from targets import change_evidence, change_inventory, preservation_experiment, preservation_routes, preservation_scope

HERE=Path(__file__).resolve().parent


def load(path):
    return json.loads(path.read_bytes())


def historical(number):
    file=next((ROOT/"examples").glob(number+"-*/result.json"))
    return load(file),{"file":str(file.relative_to(ROOT)),"sha256":change_inventory.file_digest(file)}


def run():
    grants={}
    for number in ("007","008","144"):
        raw,ref=historical(number)
        if number=="144":
            vacuity=raw["evidence"]["stated"]["vacuity"]
            if not raw["conclusion"]["vacuous"] or vacuity["status"]!="vacuous":
                raise ValueError("144 lost the excluded-domain control")
            grants[number]={"record":ref,"original":raw["conclusion"]["status"],"preservationCredit":False,"reason":vacuity["text"]}
        else:
            expected="verified" if number=="007" else "violation"
            if raw["verdict"]!=expected:
                raise ValueError("scoped comparison changed")
            grants[number]={"record":ref,"original":raw["verdict"],"witness":next(iter(raw.get("counterexamples") or []),None),
                            "scope":"legacy whole-input exclusion of the eight-seat tier; historical JBMC receipt"}
    weak=[]
    for number,fields,tests in (
            ("197",["right root"],[("identity","clone the shared argument"),("observable",["left root"]),("bounds",{"maxLength":1})]),
            ("314",["destination"],[("exit","normal returns only"),("identity","a fresh destination")])):
        plan=load(HERE/"cases"/number/"plan.json")
        node=next(n for n in plan["claims"] if n["preservationSpecification"]["fields"]==fields)
        rec=load(HERE/"cases"/number/node["receipt"]["path"])
        original=preservation_experiment.statement(rec,node["preservationSpecification"])
        for field,value in tests:
            checked=preservation_scope.qualify(original,{**original,field:value},"established",evidence=node["receipt"],vacuity="non-vacuous")
            if checked["status"]!="open":
                raise ValueError("weaker observed semantics got preservation credit")
            weak.append({"example":number,"change":field,"offered":value,"status":"open","why":checked["firstBlocker"]})
    msg=load(ROOT/"verification/restart-exception-message-policy.json")
    if msg["profiles"]["default"]["policyRejections"]==0 or msg["profiles"]["fullExceptions"]["policyRejections"]!=0:
        raise ValueError("JDK launch policy control changed")
    dbfile=next((ROOT/"examples").glob("457-*/observations.json"))
    db=load(dbfile)["deployments"]["pins"]
    planted=load(HERE/"controls.json")["counting"]["scopedAssessment"]
    request={"observations":[{"kind":"result"},{"kind":"effect","call":"java.util.function.IntConsumer#accept(I)V"}],
             "allowedChange":{"fieldChanges":planted["decisions"]},"bounds":{}}
    routes=[preservation_routes.dispatch(request,"fixture.Methods#c(ILjava/util/function/IntConsumer;)I",route,engine)
            for route in ("ordinary equivalence","generic paired execution","explicit array roots") for engine in ("native","jbmc")]
    if any(r["status"]!="unsupported" for r in routes) or planted["claims"][-1]["status"]!="refuted":
        raise ValueError("the scoped sibling effect received credit from an unsupported checker")
    return {"legacyScopes":grants,"scopedSibling":{"finiteJvm":planted["claims"],"checkerRoutes":routes},"refusedWeakerEvidence":weak,
            "exceptionMessages":{"record":"verification/restart-exception-message-policy.json",
              "JDK":msg["jdk"]["version"],"exactMessage":msg["expectedMessage"],
              "rejections":{k:v["policyRejections"] for k,v in msg["profiles"].items()},
              "condition":"exception messages require a recorded JDK and launch policy"},
            "durableRows":{"record":str(dbfile.relative_to(ROOT)),"sha256":change_inventory.file_digest(dbfile),
                           "caller":db["callerClasses"],"required":"a new physical MySQL connection reading the actual committed rows",
                           "attemptedSql":"insufficient for the durable observation"}}


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    change_evidence.write_json(args.output,run())
