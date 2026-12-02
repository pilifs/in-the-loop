"""Present real, differently qualified inputs to the same admission gate the worker uses."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0,str(ROOT/"llm-dlc/tools"))
from project_evidence import digest, load, write
from project_environment import qualify
from project_pr import Problem


def case(number, repository="google/guava"):
    return next((ROOT/"verification/projects"/repository/number).glob("*/comparison.json")).parent


def refusal(pair, req, handover):
    try:
        qualify(ROOT,pair,req,handover)
    except Problem as exc:
        return {"requestedQualification":"refused","firstOperation":str(exc),"dependentProofJobsAdmitted":0}
    raise ValueError("the admission gate accepted the mismatched environment")


def main():
    spec = load(HERE/"control-request.json")
    if digest((HERE/"control-request.json").read_bytes()) != sys.argv[1] or digest(Path(__file__).read_bytes()) != spec["workerSha256"]:
        raise ValueError("the control worker differs from its registered source")
    study = case("8921")
    req = load(study/"assessments/routing-1/observation-request.json")
    handoff = load(study/"handoff.json")
    ordinary = case("8920")
    another = load(ordinary/"handoff.json")
    other_request = load(ordinary/"assessments/routing-1/observation-request.json")
    original = load(study/"comparison.json")
    ordinary_lock = load(ROOT/other_request["originalLock"])
    other_jdk = next(t for t in ordinary_lock["entries"] if t.get("release",{}).get("JAVA_RUNTIME_VERSION") == spec["wrongJdk"]["presented"])
    presented = {**handoff,"jdk":{"id":other_jdk["id"],"path":other_jdk["path"],"treeSha256":other_jdk["tree"]["sha256"]},
                 "lock":other_request["originalLock"],"lockSha256":another["lockSha256"]}
    wrong_jdk = refusal(original,req,presented)
    wrong_jdk.update(requested=spec["wrongJdk"]["requested"],presented=other_jdk["release"]["JAVA_RUNTIME_VERSION"])
    if wrong_jdk["presented"] not in wrong_jdk["firstOperation"]:
        raise ValueError("the refusal did not measure the registered JDK substitution")
    files = load(case("8919")/"public/inputs.json")["files"]["parent"]
    artifact = next(a for a in files if a["sha256"] == spec["wrongFlavor"]["sha256"])
    jar = Path(artifact["source"]).expanduser()
    if digest(jar.read_bytes()) != artifact["sha256"]:
        raise ValueError("the wrong-flavor diagnostic did not get its registered same-revision JAR")
    jdk = Path(another["jdk"]["path"]).expanduser()
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        java = work/"FlavorControl.java"
        java.write_text('import com.google.common.collect.ImmutableListMultimap; public class FlavorControl {'
                        ' public static void main(String[] args) { System.out.println(ImmutableListMultimap.of("A",1).get("A")); }}')
        subprocess.run([jdk/"bin/javac","-proc:none","-cp",jar,"-d",work,java],check=True,timeout=30)
        value = subprocess.check_output([jdk/"bin/java","-Xmx64m","-cp",str(work)+os.pathsep+str(jar),"FlavorControl"],
                                         text=True,timeout=30).strip()
    if value != spec["wrongFlavor"]["prediction"]:
        raise ValueError("the diagnostic public parity control failed")
    # Present the observed artifact as the candidate for the requested landed-side role.
    required = other_request["environments"]["observation"]
    candidates = json.loads(json.dumps(another))
    candidates["lock"] = other_request["originalLock"]
    task = next(t for t in candidates["tasks"] if t["task"] == required["task"])
    for entry in task["outputs"]:
        manifest = entry["contents"]
        if manifest.get("step") == "fix" and "jars" in manifest:
            manifest["jars"] = [{"name":jar.name,"sha256":artifact["sha256"]}]
    wrong_flavor = refusal(load(ordinary/"comparison.json"),other_request,candidates)
    wrong_flavor.update({"observed":value,"originalCommit":spec["wrongFlavor"]["commit"],"jdk":another["jdk"]["id"],
                         "presentedJar":jar.name,"sha256":artifact["sha256"]})
    ka = case("24425","apache/kafka")
    q = next(c for c in load(ka/"review.json")["claims"] if c["id"] == "q6")
    if "paired" in q or any(s.get("kind") != "open" for s in q["sides"].values()):
        raise ValueError("the original question no longer has the registered evidence gap")
    # The baseline never supplied this readback. Withholding it leaves the original obligation open.
    results = {"job":os.environ["VERIFY_JOB_ID"],"wrongObservationJdk":wrong_jdk,
        "wrongFlavorWithPassingPublicResult":wrong_flavor,"leaseReadback":{"status":"open","originalQuestion":"q6",
        "observedGeneration":None,"firstOperation":q["sides"]["parent"]["blocker"]}}
    write(HERE/"controls"/os.environ["VERIFY_JOB_ID"]/"result.json",results)


if __name__ == "__main__":
    main()
