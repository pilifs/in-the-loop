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


def register(pair, linked=None):
    number = pair["url"].rsplit("/",1)[1]
    original = project_pr.lookup(ROOT,pair["url"],pair["after"])
    case = project_pr.folder(original)
    assessment = linked.parents[1] if linked else case/"assessments/routing-1"
    registered = load(ROOT/assessment/"comparison.json")
    if project_pr.folder(registered) != assessment or registered["url"] != pair["url"]:
        raise ValueError("the caller belongs to a different assessment")
    directory = linked or assessment
    handoff = load(ROOT/case/"handoff.json")
    plan = load(ROOT/case/"plan.json")
    selected = next(t for t in handoff["tasks"] if t["task"] == plan["route"]["setupTask"])
    original_lock = subprocess.check_output(["git","cat-file","blob",registered["reuseFrom"]+":"+handoff["lock"]],cwd=ROOT)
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
    methods,trials = ([], []) if linked else trace_inputs(number)
    inputs = [ROOT/case/n for n in ("comparison.json","plan.json","handoff.json","public/runtime.json","public/inputs.json")]
    public = ROOT / (linked or case) / "public"
    inputs.append(public / "comparison.json")
    inputs.extend(sorted(p for subdir in ("caller", "adapters", "fixtures")
                         for p in (public / subdir).rglob("*") if p.is_file()))
    if linked:
        inputs.extend(ROOT / "examples/tools/targets" / n for n in
                      ("public_comparison.py", "upgrade_replay.py", "java/UpgradeObservation.java"))
    inputs.extend([archived,HERE/"observe.py",HERE.parent/"java-pr-fast-follow/measure.py",ROOT/"llm-dlc/tools/project_environment.py"])
    if methods:
        inputs.extend([ROOT/"examples/tools/targets/java/PublicHistoryAgent.cpp",ROOT/"examples/tools/targets/public_histories.py"])
    request = {"schema":"project-routing-observation-request/v1","url":original["url"],"original":str(case),
        "revisions":handoff["revisions"],"routingSha256":registered["routingSha256"],"environments":roles,
        "originalLock":handoff["lock"],"task":selected["task"],"methods":methods,"tracedInputs":trials,
        "scope":"the original caller's frozen finite predictions with the registered independent control",
        "changesEvidence":"Require actual method entry on the original definition and equal traced and uninstrumented results.",
        "inputs":{str(p.relative_to(ROOT)):digest(p.read_bytes()) for p in inputs}}
    if linked:
        from project_observations import linked_questions
        spec = load(public / "comparison.json")
        linked_questions(spec, registered, load(ROOT/assessment/"plan.json"), load(ROOT/assessment/"routing.json"))
        request.update(caller=str(linked), assessment=registered["assessment"], scope=spec["entry"],
                       changesEvidence="Retain both original JVM returns and qualify each narrower question with its independent control.")
    qualify(ROOT,original,request,handoff)
    path = ROOT/directory/"observation-request.json"
    write(path,request)
    name = pair["url"].split("/")[4]+"-"+number
    return {"row":name,"override":{"title":f"Observe {name} on the original deployments after source routing",
        "description":request["scope"],"purpose":"test","workload":"generic","case":registered["entry"],
        "labels":{"capability":["public:jvm"]},"environment":{"network":"none"},"needs":[{"job":selected["job"]}],
        "resources":{"cpus":2,"memory":"3G","duration":"2m","timeout":"10m"},"requires":["java","javac"],
        "steps":[{"name":"Replay the registered caller and verify method origins","phase":"other",
                  "run":f"python3 {HERE.relative_to(ROOT)}/observe.py {directory} {digest(path.read_bytes())}"}],
        "outputs":[str(directory/"runs")]}}


def linked_manifest(path):
    from datetime import datetime, timezone
    folder = path.resolve().relative_to(ROOT)
    project_pr.assessment_key(folder.name)
    if folder.parent.name != "callers":
        raise ValueError("use the named caller directory inside its assessment")
    pair = load(ROOT / folder.parents[1] / "comparison.json")
    row = register(pair, folder)
    batch = pair["entry"] + "-" + folder.name
    manifest = ROOT / folder / "jobs.manifest.json"
    created = load(manifest)["created"] if manifest.is_file() else datetime.now(timezone.utc).isoformat(timespec="seconds")
    write(manifest, {"schema":"itl-job-batch/v1", "batch":batch, "created":created,
                     "title":row["override"]["description"], "template":{}, "rows":[row]})
    write(ROOT / folder / "observation-batch.json", {"batch":batch, "row":row["row"],
          "requestSha256":digest((ROOT / folder / "observation-request.json").read_bytes())})
    print(manifest.relative_to(ROOT))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--only",choices=sorted(CASES),help="refresh one receipt, keeping the other committed job registrations")
    mode.add_argument("--linked-caller",type=Path,help="freeze a case-owned child comparison on its original deployment")
    args = parser.parse_args()
    if args.linked_caller:
        linked_manifest(args.linked_caller)
        sys.exit(0)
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
