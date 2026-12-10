"""Measure the missing class-load observation on a previously registered original-JVM caller."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
STUDY = HERE.parent / "java-pr-proof-transfer-20"
sys.path[:0] = [str(STUDY), str(ROOT / "llm-dlc/tools"), str(ROOT / "examples/tools")]
import deployment
import project_call_path
from targets import public_comparison, upgrade_replay


def run(case, work):
    request = json.loads((case / "launch.json").read_bytes())
    pair = json.loads((case / "comparison.json").read_bytes())
    gate = project_call_path.preflight(ROOT, request, pair)
    task = ROOT / request["task"]["path"]
    spec = json.loads(task.read_bytes())
    source = STUDY / spec["source"]
    if deployment.sha(task) != request["task"]["sha256"] or deployment.sha(source) != spec["sourceSha256"]:
        raise ValueError("the source caller differs from its archived registration")
    n = spec["position"]
    jdk, release = deployment.stock_jdk(deployment.INPUTS[n-1])
    if release != request["jdk"]:
        raise ValueError("the pinned JDK differs")
    paths = {}
    for side in public_comparison.SIDES:
        paths[side], archives = deployment.original_archives(spec["receipt"],side,n,spec["modules"],spec.get("auxiliary"))
        if archives != request["deployments"][side]:
            raise ValueError(f"{side}: the ordered deployment differs from the registration")
    classes = work / "caller"
    classes.mkdir()
    subprocess.run([jdk/"bin/javac","-proc:none","-g","-parameters","--release",str(spec.get("release",17)),
                    "-cp",os.pathsep.join(map(str,paths["fix"])),"-d",classes,source], check=True,timeout=40)
    if public_comparison.class_digests(classes) != request["callerClasses"]:
        raise ValueError("the separately compiled caller differs from the archived measurement")
    out = {"schema":"bound-caller-observation/v1", "job":os.environ["VERIFY_JOB_ID"],
           "registrationSha256":deployment.sha(case/"launch.json"),"admission":gate,"callerStarted":False,"sides":{}}
    for side, order in paths.items():
        log = work / (side+".classlog")
        cp = os.pathsep.join(map(str,[classes,*order]))
        proc = subprocess.run([jdk/"bin/java", "-XX:-UsePerfData", "-Xmx384m", f"-Xlog:class+load=info:file={log}",
                               *spec.get("options", ["-ea"]), "-cp",cp,spec["class"]], text=True,
                              capture_output=True,check=True,timeout=60,cwd=work)
        out["callerStarted"] = True
        loaded = upgrade_replay.class_origins(log.read_text())
        prepared = {cls:(order[row["index"]],row["sha256"]) for cls,row in request["providers"][side].items()}
        prepared[spec["class"]] = (classes, request["callerClasses"][spec["class"].replace(".","/")+".class"])
        bindings = public_comparison.reached_classes(loaded,prepared)
        facts = {}
        for line in proc.stdout.splitlines():
            key, sep, value = line.partition("=")
            if not sep or key in facts:
                raise ValueError(f"{side}: invalid or duplicate observer field {key}")
            facts[key] = value
        out["sides"][side] = {"revision":request["revisions"][side],"fields":facts,"bindings":bindings,
                              "deployment":request["deployments"][side],"callerClasses":request["callerClasses"]}
    return out


if __name__ == "__main__":
    case = ROOT / sys.argv[1]
    with tempfile.TemporaryDirectory() as tmp:
        record = run(case, Path(tmp))
    out = case/"runs"/record["job"]/"launch.json"
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(record,indent=2)+"\n")
    print("Both registered original-JVM calls returned. Bound classes and consumer readbacks are in",out.relative_to(ROOT))
