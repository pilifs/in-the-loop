"""Verify the shared collector's committed job, receipt and output bytes without moving either checkout."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
PREFIXES=("20261129-035222-read-durable","20261129-035222-replay-retrofit","20261129-041249-check-all",
          "20261129-041302-repeat-public-wire","20261129-042341-independently","20261129-042341-run-exceptional",
          "20261129-044357-check-preservation","20261129-045105-select-external",
          "20261129-052436-verify-live-preservation")


def git(repo,*args):
    return subprocess.check_output(["git",*args],cwd=repo)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def collect(repo,extra,retain=False):
    head=subprocess.check_output(["jj","--ignore-working-copy","log","--no-graph","-r","@-","-T","commit_id"],cwd=repo,text=True).strip()
    evidence=[]
    for prefix in (*PREFIXES,*extra):
        job,=sorted((ROOT/"verification/jobs/2026/11/29").glob(prefix+"*.json"))
        result="verification/results/2026/11/29/"+job.stem+"/result.json"
        commit=git(repo,"log","-1","--format=%H",head,"--",result).decode().strip()
        if not commit:
            raise ValueError("no collected result for "+job.stem)
        data=git(repo,"show",commit+":"+result)
        r=json.loads(data)
        spec=git(repo,"show",r["sourceCommit"]+":"+r["job"]["path"])
        if (sha(json.dumps(json.loads(spec),sort_keys=True).encode())!=r["job"]["sha256"] or
                json.loads(spec)!=r["job"]["spec"] or r["id"]!=job.stem):
            raise ValueError("collected receipt does not match its immutable job")
        row={"id":job.stem,"status":r["status"],"execution":r["execution"],"fulfillment":r["fulfillment"],
             "source":r["sourceCommit"],"collector":commit,"result":result,"sha256":sha(data),"wallSeconds":r["wallSeconds"],"summary":r["summary"],"outputs":[]}
        for output in r["outputs"]:
            content=git(repo,"show",commit+":"+output["path"])
            if len(content)!=output["bytes"] or sha(content)!=output["sha256"]:
                raise ValueError("original output differs from its receipt")
            row["outputs"].append({k:output[k] for k in ("path","bytes","sha256")})
            if retain and output["path"] in ("verification/preservation/release-gate.json","verification/preservation/external-live.json",
                                             "verification/preservation/review-follow-up.json"):
                file=ROOT/output["path"]
                if file.is_file() and file.read_bytes()!=content:
                    raise ValueError("the retained result already has different bytes")
                if not file.exists():
                    file.write_bytes(content)
            if output["path"].endswith("/wire/summary.json"):
                matrix=json.loads(content)["matrix"]
                row["wire"]=[{"scenario":x["scenario"],"matchedClean":x["cleanEquivalent"],
                             "outcomes":{k:{"status":v["status"],"inputs":v["covered"]} for k,v in x["outcomes"].items()}}
                             for x in matrix]
                if len(matrix)!=6 or not all(x["cleanEquivalent"] for x in matrix):
                    raise ValueError("Wire failed an independent clean control")
            if "checked-routes/" in output["path"]:
                wire=json.loads(content)
                row.setdefault("routes",{})[Path(output["path"]).stem]={"verdict":wire["verdict"],
                            "observations":wire["stated"]["observations"],"bounds":wire["stated"]["bounds"],
                            "replay":wire.get("replay")}
        evidence.append(row)
    return evidence


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--collector",type=Path,required=True)
    ap.add_argument("--retain",action="store_true",help="retain the final release evidence files after verifying their digests")
    ap.add_argument("--extra",action="append",default=[])
    ap.add_argument("--output",type=Path)
    args=ap.parse_args()
    records=collect(args.collector,args.extra,args.retain)
    if args.output:
        args.output.write_text(json.dumps(records,indent=2)+"\n")
    print(f"{len(records)} independent job records, {sum(len(r['outputs']) for r in records)} verified outputs")
