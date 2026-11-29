"""Independent scoring. The producer takes none of these tables, outcomes or expected counts as inputs."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"examples/tools"))
from targets import change_evidence, change_inventory, preservation_experiment, preservation_review

CASES=("016","197","314","318","322","324","451","538","539","551")
COUNTS={"016":[3,1],"197":[0,3,21],"314":[0,12],"318":[6,8],"322":[0,8,2],
        "324":[0,3],"451":[0,1],"538":[0,1,0],"539":[0,1],"551":[0,1]}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def check(directory):
    cases={}
    controls=[]
    total_launches=0
    inputs=0
    for name in CASES:
        folder=directory/name
        plan=read(folder/"plan.json")
        result=read(folder/"result.json")
        projected=preservation_review.project(plan,folder)
        require(projected==plan["preservation"],f"{name} saved projection differs from actual receipts")
        ref=plan["claims"][0]["receipt"]
        data=preservation_review.read_receipt(folder,ref)
        require(data and data["sha256"]==change_inventory.digest(data["measurements"]),f"{name} altered measurement")
        specs=[node["preservationSpecification"] for node in plan["claims"]]
        scored=preservation_experiment.assess(data["columns"],data["measurements"],specs,data["identity"])
        require([row["differences"] for row in scored]==COUNTS[name],f"{name} expected projections or counts differ")
        require(all(row.get("assessmentKey",row["claimKey"])==s["id"] for row,s in zip(plan["claims"],scored,strict=True)),f"{name} claim key mismatch")
        rows={side:obs["rows"] for side,obs in data["measurements"].items()}
        byinput={side:{change_inventory.digest(r[0]):r for r in items} for side,items in rows.items()}
        def at(side,input_value):
            return byinput[side][change_inventory.digest(input_value)]
        def clean(label, ok):
            require(ok,f"{name}: clean control raised a finding: {label}")
            controls.append({"case":name,"history":label,"falseFinding":False})
        extra={}
        if name=="324":
            oracle=read(next((ROOT/"examples").glob("324-*/controls/table.json")))
            for r in oracle["cases"]:
                o=at("old",r["input"]["present"])
                require(o[1:]==[r["expected"]["value"],len(r["expected"]["callbacks"])],"324 baseline disagrees with independent oracle")
            clean("empty Optional",at("old",None)==at("new",None))
            proofs={}
            for task in ("value-lazy","value-eager","value-branch"):
                p=sorted((next((ROOT/"examples").glob("324-*"))/"receipts"/task).glob("*/result.json"))[-1]
                j=read(p)
                require(j["conclusion"]["status"]=="established" and not j["conclusion"]["vacuous"],"324 original return proof")
                proofs[task]={"file":str(p.relative_to(ROOT)),"sha256":hashlib.sha256(p.read_bytes()).hexdigest()}
            extra["strictReturnProofs"]=proofs
        elif name=="197":
            def heap(shared):
                return json.dumps([[0],[0],shared],separators=(",",":"))
            require(at("old",heap(True))[3]==[1] and at("new",heap(True))[3]==[0],"197 same-root witness")
            clean("distinct equal-content right roots",at("old",heap(False))[3]==at("new",heap(False))[3])
        elif name=="314":
            require(all(sum(r[1]=="java.lang.ArrayStoreException" for r in items)==25 for items in rows.values()),"314 throws denominator")
            require(at("old",["A",1])[2]==["A","x"] and at("new",["A",1])[2]==["x","x"],"314 prefix on the same destination")
            clean("assignable array",at("old",["A",None])==at("new",["A",None]))
        elif name=="318":
            short=[r[0] for r in rows["old"] if len(r[0])<3]
            clean("all 13 histories shorter than three",len(short)==13 and all(at("old",x)==at("new",x) for x in short))
            a,b=at("old",[0,0,0]),at("new",[0,0,0])
            require(a[1]==b[1] and a[2]!=b[2],"318 same terminal queue with different acknowledgement")
            extra["unexamined"]="histories deeper than three commands"
        elif name=="322":
            clean("same tagged exception categories",all(a[1]==b[1] for a,b in zip(rows["old"],rows["new"],strict=True)))
        elif name=="451":
            clean("fresh polygon and vertex bounds",at("old",False)[-1] and at("new",False)[-1])
            require(not at("old",True)[-1] and not at("new",True)[-1],"451 invariant on both original revisions")
            extra["classifications"]=["pre-existing issue"]
        elif name=="016":
            clean("in-range first doubling",at("old",1)==at("new",1) and at("old",1)[-1])
            require(at("old",63)[-1] and not at("new",63)[-1],"016 independent range contract")
            extra["classifications"]=["regression"]
        elif name=="538":
            for control in ("ordinary","collision"):
                clean(control,at("old",control)==at("new",control))
            require(at("old","reject")[4] and not at("new","reject")[4] and at("new","reject")[5]==8,"538 retained key and retry")
            extra["affectedRevision"]="parent"
        elif name=="539":
            clean("unequal keys",at("old","cc")==at("new","cc"))
            require(at("old","b")[3]==["a","b"] and at("new","b")[3]==["a"] and at("new","b")[4] is None,"539 caller-owned view and rebuild")
            extra["affectedRevision"]="parent"
        elif name=="551":
            clean("ordinary append",at("old",False)==at("new",False))
            require(at("old",True)[1]==at("new",True)[1] and [at(s,True)[2] for s in ("old","new")]==[0,3] and
                    at("old",True)[3]!=at("new",True)[3],"551 cursor or following-write readback")
            extra["affectedRevision"]="parent"
        if (folder/"control.json").is_file():
            record=read(folder/"control.json")
            comparison=preservation_experiment.assess(record["columns"],record["measurements"],specs,record["identity"])
            clean("equivalent implementation",all(r["status"]=="established" for r in comparison))
        n=len(rows["old"])
        inputs+=n
        total_launches+=result["additionalLaunches"]+result["controlLaunches"]
        methods=projected["bytecode"]
        cases[name]={"inputs":n,"disagreements":COUNTS[name],"receipt":ref,"localized":methods["localized"],
                     "withoutTiedCheck":methods["unexamined"],"warmLaunches":result["warmLaunches"],**extra}
    return {"schema":"preservation-scorecard/v1","nature":"masked historical recovery on registered public domains",
            "attempted":len(CASES),"detected":len(cases),"inputHistories":inputs,"jvmLaunches":total_launches,
            "warmLaunches":sum(r["warmLaunches"] for r in cases.values()),"cleanControls":controls,
            "falseFindings":sum(c["falseFinding"] for c in controls),"cases":cases}


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--directory",type=Path,default=Path(__file__).with_name("cases"))
    ap.add_argument("--output",type=Path)
    args=ap.parse_args()
    result=check(args.directory)
    if args.output:
        change_evidence.write_json(args.output,result)
    print(f"{result['detected']}/{result['attempted']} measured; {result['inputHistories']} histories, "
          f"{result['falseFindings']} false findings on {len(result['cleanControls'])} controls")
