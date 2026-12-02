"""Freeze the follow-up measurements on the historical input lock the original worker actually used."""
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0,str(ROOT/"llm-dlc/tools"))
import project_pr
from project_evidence import digest, load, original_jars, write
from project_environment import qualify

BASELINE = "3689459c9cf0cb66ce599ec590be3684b799155b"
CASES = {"8922","8920","8921","8919","8882","24438","24440"}


def trace_inputs(number):
    if number == "8920":
        base = "com/google/common/collect/"
        return [base + x for x in ("Platform#preservesInsertionOrderOnPutsMapWithExpectedSize(I)Ljava/util/Map;",
                                 "Maps#newLinkedHashMapWithExpectedSize(I)Ljava/util/LinkedHashMap;",
                                 "CompactHashMap#createWithExpectedSize(I)Lcom/google/common/collect/CompactHashMap;")], [["1"],["3"]]
    if number == "8922":
        base = "com/google/common/hash/LittleEndianByteArray"
        return [base+"#load64([BI)J", *[base+"$"+c+"#getLongLittleEndian([BI)J" for c in
               ("VarHandleLittleEndianBytes$1","JavaLittleEndianBytes$1","UnsafeByteArray$1","UnsafeByteArray$2")]], [["1"],["3"]]
    return [], []


def register(pair):
    number = pair["url"].rsplit("/",1)[1]
    original = project_pr.lookup(ROOT,pair["url"],pair["after"])
    case = project_pr.folder(original)
    assessment = case/"assessments/routing-1"
    handoff = load(ROOT/case/"handoff.json")
    plan = load(ROOT/case/"plan.json")
    selected = next(t for t in handoff["tasks"] if t["task"] == plan["route"]["setupTask"])
    original_lock = subprocess.check_output(["git","cat-file","blob",BASELINE+":"+handoff["lock"]],cwd=ROOT)
    if digest(original_lock) != handoff["lockSha256"]:
        raise ValueError("the baseline does not hold the input lock used by the original deployment")
    archived = HERE/"locks"/(digest(original_lock)+".json")
    archived.parent.mkdir(exist_ok=True)
    archived.write_bytes(original_lock)
    handoff["lock"] = str(archived.relative_to(ROOT))
    jdk = next(e for e in json.loads(original_lock)["entries"] if e["id"] == handoff["jdk"]["id"])
    roles = {"observation":{"version":jdk["release"]["JAVA_RUNTIME_VERSION"],"vendor":jdk["release"]["IMPLEMENTOR"],
            "match":"exact","treeSha256":jdk["tree"]["sha256"],"task":selected["task"],"artifacts":{
            side:{a["name"]:a["sha256"] for a in jars} for side,jars in original_jars(handoff,selected).items()}}}
    methods,trials = trace_inputs(number)
    inputs = [ROOT/case/n for n in ("comparison.json","plan.json","handoff.json","public/comparison.json",
                                   "public/runtime.json","public/inputs.json")]
    inputs.extend(sorted((ROOT/case/"public/caller").rglob("*.java")))
    inputs.extend([archived,HERE/"observe.py",HERE.parent/"java-pr-fast-follow/measure.py",ROOT/"llm-dlc/tools/project_environment.py"])
    if methods:
        inputs.extend([ROOT/"examples/tools/targets/java/PublicHistoryAgent.cpp",ROOT/"examples/tools/targets/public_histories.py"])
    registered = load(ROOT/assessment/"comparison.json")
    request = {"schema":"project-routing-observation-request/v1","url":original["url"],"original":str(case),
        "revisions":handoff["revisions"],"routingSha256":registered["routingSha256"],"environments":roles,
        "originalLock":handoff["lock"],"task":selected["task"],"methods":methods,"tracedInputs":trials,
        "scope":"the original caller's frozen finite predictions with the registered independent control",
        "changesEvidence":"Require actual method entry on the original definition and equal traced and uninstrumented results.",
        "inputs":{str(p.relative_to(ROOT)):digest(p.read_bytes()) for p in inputs}}
    qualify(ROOT,original,request,handoff)
    path = ROOT/assessment/"observation-request.json"
    write(path,request)
    name = pair["url"].split("/")[4]+"-"+number
    return {"row":name,"override":{"title":f"Observe {name} on the original deployments after source routing",
        "description":request["scope"],"purpose":"test","workload":"generic","case":registered["entry"],
        "labels":{"capability":["public:jvm"]},"environment":{"network":"none"},"needs":[{"job":selected["job"]}],
        "resources":{"cpus":2,"memory":"3G","duration":"2m","timeout":"10m"},"requires":["java","javac"],
        "steps":[{"name":"Replay the registered caller and verify method origins","phase":"other",
                  "run":f"python3 {HERE.relative_to(ROOT)}/observe.py {assessment} {digest(path.read_bytes())}"}],
        "outputs":[str(assessment/"runs")]}}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only",choices=sorted(CASES),help="refresh one receipt, keeping the other committed job registrations")
    args = parser.parse_args()
    existing_path = HERE/"observations.manifest.json"
    existing = {r["row"]:r for r in load(existing_path)["rows"]} if args.only else {}
    rows = []
    for pair in load(HERE/"pins.json"):
        number = pair["url"].rsplit("/",1)[1]
        if number in CASES:
            row = pair["url"].split("/")[4]+"-"+number
            rows.append(existing[row] if args.only and number != args.only else register(pair))
    write(HERE/"observations.manifest.json",{"schema":"itl-job-batch/v1","batch":"pr-intake-routing-observations",
        "created":"2026-12-02T21:05:00+00:00","title":"Measure admitted finite histories on the original projects",
        "template":{},"rows":rows})
