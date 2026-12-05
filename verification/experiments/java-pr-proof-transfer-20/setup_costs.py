"""Count distinct pinned setup attempts, including superseded attempts and failed preparation."""
import argparse
import json
from pathlib import Path
from deployment import ROOT, HERE, INPUTS
from collect import write, hash_bytes


def read(path):
    return json.loads(path.read_bytes())


def report(host):
    jobs, positions = {}, {}
    def add(ident, kind, n):
        if not ident:return
        positions.setdefault(n,set()).add(ident)
        if ident in jobs:return
        row=jobs[ident]={"job":ident,"kind":kind,"status":"no collected result"}
        rel=Path("verification/results")/ident[:4]/ident[4:6]/ident[6:8]/ident/"result.json"
        path=next((r/rel for r in (ROOT,host) if (r/rel).is_file()),None)
        if path is None:return
        data=read(path); u=data.get("usage") or {}
        row.update(status=data["status"],receipt=str(rel),sha256=hash_bytes(path.read_bytes()),
                   startedAt=data["startedAt"],finishedAt=data["finishedAt"],
                   wallSeconds=u.get("wallSeconds"),cpuSeconds=u.get("cpuSeconds"),peakMemoryBytes=u.get("peakMemoryBytes"))
    for pin in INPUTS:
        n=pin["position"]; setup=read(ROOT/pin["setup"]); b=setup["batch"]
        # The campaign setup holds both position 2 and guided positions. One pin job can serve many rows.
        case=next(x["case"] for x in setup["asked"] if (x.get("pullRequest") or "").lower()==pin["url"].lower())
        for suffix in ("-pin",""):
            mapping=ROOT/"verification/batches"/(b+suffix+".json")
            if not mapping.is_file():continue
            rows=read(mapping)["rows"]
            for label,r in rows.items():
                if suffix!="-pin" and not (label==case or label.startswith(case+"-")):continue
                if suffix=="-pin" and (label not in ("pin","inputs") and case not in label):continue
                for attempt in r["history"]:
                    jid=attempt["job"];add(jid,"pin" if suffix else "prepared task",n)
                    spec=next(iter((ROOT/"verification/jobs"/jid[:4]/jid[4:6]/jid[6:8]).glob(jid+".json")),None)
                    if not spec:continue
                    j=read(spec);needed=j.get("needsReadiness") or j.get("readiness") or {}
                    keys=[n["readiness"] for n in j.get("needs",[]) if n.get("readiness")]
                    if isinstance(needed,dict) and needed.get("key"):keys.append(needed["key"])
                    keys.extend(x["key"] for x in setup["ready"]+setup["withheld"] if (x.get("job") or {}).get("id")==jid)
                    for key in set(keys):
                        # A failed resolver keeps its original receipt under the job outputs.
                        for base in (ROOT,host):
                            folder=base/"verification/readiness/receipts"; path=folder/(key+".json")
                            if path.is_file():
                                add((read(path).get("resolvedBy") or {}).get("job"),"readiness",n);break
                        else:
                            for p in (host/"verification/jobs").glob("*/*/*/*-resolve-"+key[:12]+"-*.json"):
                                add(p.stem,"readiness",n)
    return {"method":"Historical pin, resolver and consumer jobs are charged once by ID, including unsuccessful attempts. Links to a shared pin are retained on each participating position. Measurement reuses these inputs warm. The original ordinary pipeline and each later arm can be priced separately with the same shared setup charge.",
            "jobs":jobs, "positions":{str(n):sorted(ids) for n,ids in positions.items()}}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collector",type=Path,default=ROOT)
    args=parser.parse_args(); data=report(args.collector)
    write(HERE/"setup-costs.json",data)
    print(len(data["jobs"]),"distinct setup jobs")
