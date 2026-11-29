"""Original JVM controls for counting changed methods, scoped approval and attempted sends."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"examples/tools"))
from targets import change_evidence, change_inventory, entry_discovery, preservation_review, preservation_scope
from targets import runtime_jdk

FIX=Path(__file__).with_name("fixtures")
JDK=Path.home()/".sdkman/candidates/java/17.0.21.0+9-tem"


def compile_at(where, sources, cp=None):
    where.mkdir()
    args=[JDK/"bin/javac","-J-XX:-UsePerfData","-J-Xmx160m","-g","-parameters","-proc:none","-d",where]
    if cp:
        args+=["-cp",cp]
    subprocess.run([*args,*sources],check=True,timeout=30)


def run_jvm(cp, main):
    run=subprocess.run([JDK/"bin/java","-Xmx128m","-XX:-UsePerfData","-cp",os.pathsep.join(map(str,cp)),main],
                       text=True,capture_output=True,check=True,timeout=10)
    return run.stdout.splitlines(),run.stderr.splitlines()


def counting(root):
    providers={s:root/s for s in ("old","new")}
    for s,d in providers.items():
        compile_at(d,(FIX/s).rglob("*.java"))
    caller=root/"caller"
    compile_at(caller,[FIX/"CountChecks.java"],providers["old"])
    data={}
    views={}
    claims=[]
    ties={}
    hits={}
    for s,d in providers.items():
        a=run_jvm([caller,d],"CountChecks")
        if run_jvm([caller,d],"CountChecks")!=a or a[1]!=["FIXTURE-BODY b(I)I"]*4:
            raise ValueError("fixture lost the four witnessed B body entries")
        rows=list(map(json.loads,a[0]))
        if [r[0] for r in rows]!=[0,1]:
            raise ValueError("the fixture inputs differ")
        data[s]={"rows":rows,"domainSize":2,"replayDigest":change_inventory.digest(rows)}
        views[s]=entry_discovery.Index().view([d],[change_inventory.file_digest(d)],17)
    cols=["input","first return","second return","return","callback count"]
    specs=[{"name":f,"fields":[f]} for f in cols[1:]]
    from targets.preservation_experiment import assess
    basis={"caller":change_inventory.file_digest(caller),"providers":{s:v.hashes for s,v in views.items()},
           "domain":[0,1],"columns":cols,"jdk":change_inventory.jdk_binding(JDK)}
    measurement={"basis":basis,"identity":change_inventory.digest(basis),"columns":cols,
                 "sha256":change_inventory.digest(data),"measurements":data}
    scores=assess(cols,data,specs,measurement["identity"])
    plan={"launches":{s:{"production":{"key":change_inventory.digest(v.hashes),"clientIndex":0}} for s,v in views.items()}}
    inventory=entry_discovery.discover(views)
    entries={e["entry"].split("#")[1][0]:e["entry"] for row in inventory["changedDefinitions"] for e in row["selectors"]}
    for score, letter in zip(scores, "aacc"):
        subject=entries[letter]
        claims.append({"id":score["id"],"name":score["name"],"entry":subject,"profile":"supplied deployments","cohort":"registered"})
        ties.setdefault(subject,[]).append({"claim":score["id"],"observation":score["fields"],"status":score["status"],
            "tie":"original call with returned value or ordered callback readback","measurement":measurement["identity"]})
    hits[entries["b"]]={s:["four instrumented entries"] for s in views}
    checker=Path(os.environ.get("JVMCONTRACT",ROOT/"lib/target/release/jvmcontract"))
    plan["impact"]=change_inventory.impact_links(checker,{s:[d] for s,d in providers.items()},
                                                [(c["name"],c["entry"]) for c in claims])
    if not plan["impact"].get("claims") or not any(r["status"]=="invalidated" for r in plan["impact"]["claims"]):
        raise ValueError("missing static closure invalidation from the original classpaths")
    pair=preservation_review.deployment_pair(plan,inventory)
    reported=preservation_review.method_inventory(plan,inventory,pair,claims,ties,hits)
    if (reported["unexamined"],reported["localized"],reported["onlyStaticOrExecuted"],reported["noEvidence"])!=(2,4,1,1):
        raise ValueError("method coverage counted claims or isolated hits as observable checks")
    # B has five old and seven new instructions. D grows from two to four. A and C have tied checks.
    if reported["unexaminedBodyInstructions"] != {"old":7, "new":11}:
        raise ValueError("the body size included a checked method or counted a repeated claim")
    for row in reported["methods"]:
        for side in row["sides"].values():
            side["origin"].pop("provider",None)
        if row["entry"]==entries["a"]:
            row["remaining"]="caller-owned array post-state"
    decision={"inputEquals":1,"field":"return","expectedNew":2,"decision":"fixture review approving only the return on input 1"}
    scoped=preservation_scope.reassess(measurement,specs,[decision],prior=[r["id"] for r in scores])
    if [r["status"] for r in scoped["claims"]]!=["established","established","established","refuted"]:
        raise ValueError("approving a return hid its sibling callback")
    return {"impact":plan["impact"],"methodInventory":reported,"scopedAssessment":scoped,"measurement":measurement}


def shop_deployments(root):
    fixtures=ROOT/"lib/tests/fixtures"
    src=fixtures/"foundations/after/shop"
    baseline=root/"base"
    support=[fixtures/"spring/org/springframework/kafka/core/KafkaTemplate.java",
             *(fixtures/"spring/org/springframework/web/bind/annotation"/(x+".java") for x in ("PostMapping","RequestParam","RestController"))]
    compile_at(baseline,list(src.glob("*.java"))+support)
    cp={"base":[baseline]}
    for name in ("dropped-effect","duplicated-effect"):
        classes=root/name
        compile_at(classes,[fixtures/"foundations/defects"/name/"shop/QuotesController.java"],baseline)
        cp[name]=[classes,baseline]
    return cp


def shop(root, deployments=None):
    deployments=deployments or shop_deployments(root)
    baseline=deployments["base"][0]
    caller=root/"shop-caller"
    compile_at(caller,[FIX/"ShopCalls.java"],baseline)
    results={}
    for name,files in deployments.items():
        cp=[caller,*files]
        first=run_jvm(cp,"ShopCalls")
        if run_jvm(cp,"ShopCalls")!=first or len(first[0])!=2:
            raise ValueError("attempted send history did not reproduce")
        results[name]=[r.split("|") for r in first[0]]
    base=results["base"]
    if any(rows[0]!=base[0] or [r[:2] for r in rows]!=[r[:2] for r in base] for rows in results.values()):
        raise ValueError("an ordinary shop order or response changed")
    event=base[1][-1]
    if not event or results["dropped-effect"][1][-1]!="" or results["duplicated-effect"][1][-1]!=",".join([event,event]):
        raise ValueError("the shop attempted-send control failed")
    return {"boundary":"modelled KafkaTemplate.send called with topic and payload","caller":change_inventory.file_digest(caller),
            "launches":6,"rows":results}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    with tempfile.TemporaryDirectory(prefix="preservation-controls-") as tmp:
        data={"counting":counting(Path(tmp)),"shop":shop(Path(tmp))}
    change_evidence.write_json(args.output,data)
