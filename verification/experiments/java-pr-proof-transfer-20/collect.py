"""Read collected job receipts and copy only digest-checked case observations into the study."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from deployment import HERE, ROOT
sys.path.insert(0, str(ROOT/"llm-dlc/tools"))
from project_evidence import JobOutput
from project_pr import Problem


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value,indent=2,ensure_ascii=False)+"\n")


def hash_bytes(data):
    return hashlib.sha256(data).hexdigest()


def collect(roots):
    groups = {}
    for manifest in sorted(HERE.glob("*.manifest.json")):
        plan = json.loads(manifest.read_bytes())
        batch = json.loads((ROOT/"verification/batches"/(plan["batch"]+".json")).read_bytes())
        group = plan["batch"].removeprefix("java-pr-proof-transfer-20-")
        rows = groups[group] = []
        for item in plan["rows"]:
            label = item["row"]; position = int(label.split("-")[-1])
            for history in batch["rows"][label]["history"]:
                ident = history["job"]
                state = {"position":position,"job":ident,"status":"awaiting collector"}
                rows.append(state)
                tail=Path("verification/results")/ident[:4]/ident[4:6]/ident[6:8]/ident
                home = next((base for base in roots if (base/tail/"result.json").is_file()),None)
                if home is None: continue
                job = JobOutput(home,ident)
                record = job.receipt
                usage = record.get("usage") or {}
                state.update(status=record["status"],source=record["sourceCommit"],collector=str(tail/"result.json"),
                             collectorSha256=hash_bytes(job.raw),finishedAt=record["finishedAt"],startedAt=record["startedAt"],
                             fulfillment=(record.get("fulfillment") or {}).get("state"),wallSeconds=usage.get("wallSeconds"),
                             cpuSeconds=usage.get("cpuSeconds"),peakMemoryBytes=usage.get("peakMemoryBytes"),
                             submittedAt=(record["job"]["spec"].get("submitted") or {}).get("at"))
                state["requestedResources"]=record["job"]["spec"].get("resources")
                state["runnerLimits"]=record.get("limits")
                source_time = subprocess.run(["git","show","-s","--format=%cI",record["sourceCommit"]],
                                             cwd=ROOT,capture_output=True,text=True)
                state["sourceCommittedAt"] = source_time.stdout.strip() if source_time.returncode == 0 else None
                candidates = [n for n in job.outputs if n.endswith("/"+ident+"/result.json")]
                if not candidates:
                    state["firstFailedOperation"] = record.get("summary")
                    continue
                if len(candidates)!=1:raise ValueError("ambiguous output for "+ident)
                rel = candidates[0]; target=ROOT/rel
                if not target.is_relative_to(HERE/"measurements"): raise ValueError("result is outside the campaign")
                raw=job.output(rel); obj=json.loads(raw)
                if obj["job"] != ident or obj["position"]!=position: raise ValueError("wrong measured job or position")
                if group not in ("assurance","calibration"):
                    register=Path(item["override"]["steps"][0]["run"].split()[-2])
                    regraw=subprocess.check_output(["git","show",record["sourceCommit"]+":"+str(register)],cwd=ROOT)
                    spec=json.loads(regraw)
                    if (hash_bytes(regraw),spec["statementSha256"],spec["sourceSha256"]) != (
                            obj["registrationSha256"],obj["statementSha256"],obj["sourceSha256"]):
                        raise ValueError("observer and statement identity differs: "+ident)
                    if {s:r["revision"] for s,r in obj["sides"].items()}!={"parent":spec["parent"],"fix":spec["merge"]}:
                        raise ValueError("reported sides differ from the registration")
                    state["stages"]={s:r["stage"] for s,r in obj["sides"].items()}
                    state["stops"]={s:r["firstFailedOperation"] for s,r in obj["sides"].items() if r.get("firstFailedOperation")}
                if target.exists() and target.read_bytes()!=raw: raise ValueError("retained output changed: "+str(target))
                target.parent.mkdir(parents=True,exist_ok=True)
                if not target.exists():target.write_bytes(raw)
                state["measurement"]=rel;state["measurementSha256"]=hash_bytes(raw)
    return groups


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collector",type=Path,action="append",default=[])
    parser.add_argument("--require-settled",action="store_true")
    args=parser.parse_args()
    data=collect([ROOT,*args.collector])
    write(HERE/"jobs.json",data)
    from collections import Counter
    for group,rows in data.items(): print(group, dict(Counter(r["status"] for r in rows)))
    sys.exit(int(args.require_settled and any(r["status"]=="awaiting collector" for rows in data.values() for r in rows)))
