"""Render this campaign's roster from existing batch maps and admitted outputs, to stdout only."""
import json
from pathlib import Path
import tempfile

from backlog23_reopen import HERE, INDEX, ROOT, PRODUCT, blockers, check, counts, digest, read, rows, costs, wildcard
import result_inputs

START = ("backlog-23-product", "backlog-23-numbered-pin", "backlog-23-solver", "backlog-23-stage2",
         "backlog-23-numbered", "backlog-23-mirrors", "backlog-23-supplement")


def staged_reviews(cards, jobs):
    """Keep publisher digests when the review is still staged on the producer's machine."""
    by_key = {p["key"]:p for p in cards.values() if "publicJob" in p}
    for path in (ROOT/"verification/.state/staged-reviews").glob("*/receipt.json"):
        stage = read(path)
        manifest = stage["manifest"]
        p = by_key.get(manifest.get("assessment"))
        if not p or p["publicJob"] not in jobs:
            continue
        job = p["publicJob"]
        if job not in manifest["receipts"]:
            continue
        check(jobs[job]["receiptSha256"] == manifest["receipts"][job]["receipt"], path)
        report = ROOT/stage["report"]
        check(report.parent.relative_to(path.parent).as_posix() == p["projectAssessment"], path)
        for name,sha in manifest["files"].items():
            check(digest(report.parent/name)==sha, name)
        review = read(report.with_suffix(".json"))
        check(review["revisions"] == p["pins"], report)
        p["publisher"] = dict(state=stage["state"], staged=path.parent.name,
                              prepared=stage["prepared"], canonical=stage["canonicalCommit"],
                              report=p["projectAssessment"]+"/review.md", reviewSha256=manifest["files"]["review.json"],
                              registration=manifest["registration"], findings=[x["id"] for x in review["findings"]])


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
    record["specSha256"]=r["job"]["sha256"]
    record["queueSeconds"]=(r.get("timing",{}).get("queueWait") or {}).get("seconds")
    record["readiness"]=[x["key"] for x in r.get("readiness") or []]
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
                    record["mismatches"]=[x["id"]+"-"+x["side"] for x in history if x.get("prediction")=="refuted"]
                    blocked=[x for x in history if x.get("bindingBlocker")]
                    if blocked:
                        record["unassessed"]=[x["id"]+"-"+x["side"] for x in blocked]
                        record["firstBlocker"]=blocked[0]["bindingBlocker"]
            if path.endswith("/control.json") and key=="decoder-control":
                record["control"]=read(base/path)["totals"]
            if path.endswith("/control.json") and key=="wildcard-readback" and r["status"]=="passed":
                record["wildcard"]=wildcard(base/path)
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
    public_waves={}
    for card,p in cards.items():
        if "projectAssessment" in p:
            case=ROOT/p["projectAssessment"]
            entry=read(case/"comparison.json")["entry"]
            name=entry+"-proof"
            if (ROOT/"verification/batches"/(name+".json")).exists():
                plans.append(name)
                public_waves[name]=p["wave"]
                review=read(ROOT/"verification/batches"/(name+".json"))["rows"]["review"]
                p["publicJob"]=review["current"]
                if len(review["history"])>1:
                    p["priorPublicJobs"]=[x["job"] for x in review["history"] if x["job"]!=review["current"]]
        if p["stage"]==3:
            p["manifest"]=str(HERE.relative_to(ROOT)/("wave-"+p["wave"].lower()+".manifest.json"))
        p.pop("measurement",None)
        p.pop("priorMeasurements",None)
        p.pop("inspect",None)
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
                record["wave"]=cards[key]["wave"] if key in cards else public_waves.get(name)
                if name=="pr-agrona-385-99503f3704d0-proof" and job==row["current"]:
                    record.update(retryOf=cards["S11"]["priorPublicJobs"][0],
                                  delta="Bind the extended caller class only. Same 32 predictions, retained provider bytes and JDK.")
                checked[job]=record
                for card,measurement in results.items():
                    if "measurement" in cards[card]:
                        prior=cards[card]["measurement"]
                        check(card=="G01" and name=="backlog-23-supplement" and
                              all(not c["attempted"] for c in prior["obligations"]), card+" has competing measurements")
                        cards[card]["priorMeasurements"]=[prior]
                        record.update(retryOf=prior["job"],delta="Resolve the missing parent POM and build dependencies via the closed Maven mirror.")

                    cards[card]["measurement"]=measurement
                    cards[card]["inspect"]="python3 jobs/pipeline.py view "+job
    for row in read(ROOT/"verification/setups/backlog-23-numbered/tasks.manifest.json")["rows"]:
        key=row["override"]["needs"][0]["readiness"]
        path="verification/readiness/receipts/"+key+".json"
        found=authority.command("cat-file","blob",authority.ref(result_inputs.LINE)+":"+path)
        if found.returncode:
            check(any(p["row"]==row["row"] for p in waiting), path)
            continue
        receipt=json.loads(found.stdout)
        check(receipt["key"]==key,path)
        job=receipt["resolvedBy"]["job"]
        extra=dict(operation=key, level=receipt["level"], state=receipt["state"])
        checked[job],_=job_row(authority,job,"resolutions",row["row"],work,extra)
    check(set(index["jobs"]) <= set(checked), "lost prior job")
    staged_reviews(cards,checked)
    for card in cards.values():
        if "publisher" in card:
            card["publisher"] = card.pop("publisher")
    index.update(jobs=checked,outstanding=waiting,product=PRODUCT,costs=costs(checked),
                 unresolved=blockers(index["positions"]))
    index["totals"]={g:counts(index["positions"],g) for g in "RGS"}
    return index


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(collate(Path(tmp)),indent=2))
