"""Render this campaign's roster from existing batch maps and admitted outputs, to stdout only."""
import json
from pathlib import Path
import sys
import tempfile

from backlog23_reopen import HERE, INDEX, ROOT, PRODUCT, check, counts, digest, read, rows
import result_inputs

START = ("backlog-23-product", "backlog-23-numbered-pin", "backlog-23-solver", "backlog-23-stage2",
         "backlog-23-numbered", "backlog-23-mirrors")


def job_row(authority, job, batch, key, work, extra):
    pin, = result_inputs.pins(ROOT,[job])
    folder,raw = result_inputs.verified(authority,pin)
    r = json.loads(raw)
    record = dict(**pin,path=folder,batch=batch,row=key,source=r["sourceCommit"],status=r["status"],
                  specification=r["job"]["path"],limits=r["limits"],runner=r["runner"]["code"],host=r["runner"]["host"],
                  wallSeconds=r["wallSeconds"],preparation=r.get("preparationSeconds"),steps=r["usage"],
                  attention=r["attention"],start=r["startedAt"],end=r["finishedAt"])
    if r["status"]!="passed":
        record["firstBlocker"]=str(r["attention"])[:520]
    record.update(extra)
    record["outputs"]={o["path"]:o["sha256"] for o in r["outputs"] if o["path"].endswith(
        ("/summary.json","/execution.json","/observations.json","/control.json","/checked-product.txt",
         "/edges.json","/grid.json"))}
    measurements={}
    if record["outputs"]:
        result_inputs.export(ROOT,record["source"],work,[pin])
        base=work/folder/"outputs"
        if r["status"]=="passed":
            measurements=dict(rows(r,base))
        if measurements:
            record["measurements"]=list(measurements)
        for path in record["outputs"]:
            if path.endswith("/observations.json"):
                data=read(base/path)
                if "deployments" in data:
                    history=[x for d in data["deployments"].values() for x in d["observations"]]
                    record["histories"]=len(history)
                    record["mismatches"]=[x["id"]+"-"+x["side"] for x in history if x.get("prediction")!="matched"]
            if path.endswith("/control.json") and key=="decoder-control":
                record["control"]=read(base/path)["totals"]
            if path.endswith("/grid.json"):
                table=read(base/path)
                check(len(table)==84 and {r["code"] for r in table}==set(range(84)),path)
                record.setdefault("gridErrors",{})[Path(path).parent.name]=[
                    sum(r["bits"][i]!=r["expected"][i] for r in table) for i in range(4)]
            if path.endswith("/edges.json"):
                edges=read(base/path)
                check(len(edges)==49,path)
                record.setdefault("edges",{})[Path(path).parent.name]=dict(total=len(edges),
                    printMismatches=sum((x["expected"]!=x["text"] if x["expected"]!="ArithmeticException" else
                                       x["phase"]!="print" or x["detail"][0]!="java.lang.ArithmeticException") for x in edges),
                    parsed=sum(x["parsed"] for x in edges))
    return record,measurements


def collate(work):
    index=read(INDEX)
    cards={p["id"]:p for p in index["positions"]}
    plans=list(START)
    for card,p in cards.items():
        if "projectAssessment" in p:
            case=ROOT/p["projectAssessment"]
            entry=read(case/"comparison.json")["entry"]
            name=entry+"-proof"
            if (ROOT/"verification/batches"/(name+".json")).exists():
                plans.append(name)
                p["publicJob"]=read(ROOT/"verification/batches"/(name+".json"))["rows"]["review"]["current"]
        if p["stage"]==3:
            p["manifest"]=str(HERE.relative_to(ROOT)/("wave-"+p["wave"].lower()+".manifest.json"))
        p.pop("measurement",None)
    for wave in ("a","b"):
        name="backlog-23-wave-"+wave
        if (ROOT/"verification/batches"/(name+".json")).exists():
            plans.append(name)
    checked,waiting={},[]
    authority=result_inputs.Authority(ROOT)
    for name in plans:
        source=read(ROOT/"verification/batches"/(name+".json"))
        for key,row in source["rows"].items():
            for old in row["history"]:
                job=old["job"]
                before=index["jobs"].get(job,{})
                extras={k:before[k] for k in ("retryOf","delta","firstBlocker") if k in before}
                try:
                    record,results=job_row(authority,job,name,key,work,extras)
                except ValueError as exc:
                    if "has no collected result" not in str(exc) or before:
                        raise
                    waiting.append(dict(job=job,batch=name,row=key))
                    continue
                if before:
                    check(record["receiptSha256"]==before["receiptSha256"],job+" was replaced")
                checked[job]=record
                for card,measurement in results.items():
                    check("measurement" not in cards[card],card+" has two attempts. Reconcile before scoring.")
                    cards[card]["measurement"]=measurement
    index.update(jobs=checked,outstanding=waiting,product=PRODUCT)
    index["totals"]={g:counts(index["positions"],g) for g in "RGS"}
    return index


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(collate(Path(tmp)),indent=2))
