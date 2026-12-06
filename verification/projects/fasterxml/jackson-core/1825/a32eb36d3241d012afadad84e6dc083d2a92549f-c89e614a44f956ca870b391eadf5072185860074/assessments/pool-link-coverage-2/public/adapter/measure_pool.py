"""Run the six public histories and the fix-only numbered task on the same prepared JARs."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path.cwd().resolve()
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
import case_helpers
import project_worker
from project_environment import admission
from project_evidence import digest, load, registered_plan, route_task, work_key, write
from targets import runtime_maven


def record_sites(out, asset, jdk, cache, runtime, plan, work):
    strict = plan["registration"]["strict"]
    signatures = ROOT / strict["signatures"]
    if digest(signatures.read_bytes()) != strict["signaturesSha256"]:
        raise ValueError("the reference-array qualification changed")
    signature = load(signatures)
    source = {p: digest((ROOT / p).read_bytes()) for p in signature["implementationSha256"]}
    if source != signature["implementationSha256"]:
        raise ValueError("the job source differs from the frozen checker implementation")
    bootstrap = hashlib.sha256()
    with zipfile.ZipFile(jdk / "jmods/java.base.jmod") as jmod:
        for name in signature["bootstrapClasses"]:
            bootstrap.update(jmod.read("classes/" + name + ".class"))
    if bootstrap.hexdigest() != signature["bootstrapClassesSha256"]:
        raise ValueError("the selected JDK differs from the qualified bootstrap classes")
    record = {"implementation": source, "qualifiedSource": strict["source"],
              "jobSource": os.environ.get("VERIFY_SOURCE_COMMIT"), "bootstrapClassesSha256": bootstrap.hexdigest(),
              "checkerSha256": digest(Path(os.environ["JVMCONTRACT"]).read_bytes()), "sides": {}}
    for side, order in runtime["deployments"]["pins"]["classpath"].items():
        paths = [cache / name for name in order]
        cp = os.pathsep.join(map(str, paths))
        with zipfile.ZipFile(paths[0]) as original:
            sha = digest(original.read(strict["classEntry"]))
        if sha != strict["classSha256"][side]:
            raise ValueError("the selected BufferRecycler class differs from its registration")
        listing = subprocess.check_output([jdk / "bin/javap", "-p", "-s", "-c", "-classpath", cp,
                                           plan["route"]["provider"]])
        name = f"BufferRecycler-{side}.javap"
        (out / name).write_bytes(listing)
        record["sides"][side] = {"commit": plan["revisions"][side], "classSha256": sha, "listing": name,
                                 "classpath": [{"file": n, "sha256": runtime["sha256"][n]} for n in order]}
        if side == "fix":
            subprocess.run([jdk / "bin/javac", "-cp", cp, "-d", work, asset / "controls/SlotReadback.java"], check=True)
            raw = subprocess.check_output([jdk / "bin/java", "-cp", str(work) + os.pathsep + cp, "SlotReadback"])
            (out / "slot-readback.stdout").write_bytes(raw)
            record["jvmReadback"] = dict(line.split("=", 1) for line in raw.decode().splitlines())
    accessor = subprocess.check_output([jdk / "bin/javap", "-p", "-c", "-s", "java.lang.invoke.VarHandleReferences$Array"])
    begin = accessor.index(b"  static java.lang.Object getAndSet(")
    (out / "jdk-exchange.javap").write_bytes(accessor[begin:accessor.index(b"\n\n", begin) + 1])
    write(out / "site-bindings.json", record)


def measure(directory, key):
    plan = registered_plan(directory, load(directory / "comparison.json"))
    handoff = load(directory / "handoff.json")
    if work_key(ROOT, directory) != key or digest((ROOT / handoff["lock"]).read_bytes()) != handoff["lockSha256"]:
        raise ValueError("the project job differs from its frozen inputs")
    pair = load(directory / "comparison.json")
    gate = admission(ROOT, pair, plan, handoff)
    if gate["blocked"] or plan["revisions"] != handoff["revisions"]:
        raise ValueError("the exact role-specific comparison is no longer ready")
    asset = ROOT / plan["route"]["asset"]
    target = plan["route"]["numberedTarget"]
    for name, sha in target["inputs"].items():
        if digest((asset / name).read_bytes()) != sha:
            raise ValueError("the registered numbered input changed: " + name)
    job = os.environ["VERIFY_JOB_ID"]
    out = directory / "runs" / job
    out.mkdir(parents=True, exist_ok=False)
    task = route_task(plan, handoff)
    result = {"schema": "project-execution/v1", "url": plan["url"], "revisions": plan["revisions"], "job": job,
              "planSha256": digest((directory / "plan.json").read_bytes()),
              "handoffSha256": digest((directory / "handoff.json").read_bytes()), "roleAdmission": gate, "rows": []}
    operation = "measure the six original-JVM ownership histories"
    try:
        with tempfile.TemporaryDirectory(prefix="pool-link-") as scratch:
            work = Path(scratch)
            project_worker.run_public(plan, handoff, task, asset, out, work, result)
            cache = work / "classpath"
            runtime = load(out / "runtime.json")
            jdk = Path(handoff["jdk"]["path"]).expanduser()
            operation = "bind the shipped exchange and the qualified JDK accessor"
            record_sites(out, asset, jdk, cache, runtime, plan, work)
            operation = "check q7-fix through the numbered target"
            numbered = work / "numbered"
            numbered.mkdir()
            local_asset = shutil.copytree(asset, numbered / "asset")
            runtime_maven.CACHE = numbered / "cache"
            os.environ["TARGETS_CACHE"] = str(runtime_maven.CACHE)
            library = runtime_maven.Cache()
            for name, sha in runtime["sha256"].items():
                library.store(cache / name, sha)
            claim = next(q for q in plan["claims"] if q["id"] == target["claim"])
            project_worker.run_targets({**plan, "claims": [claim]}, handoff, task, local_asset, out, numbered, result)
            operation = "qualify the six pairs through the change plan"
            trace = case_helpers.load(ROOT / "verification/experiments/java-pr-fast-follow/measure.py").trace
            trace(directory, cache, runtime, jdk, out, work)
    except Exception as exc:
        result["blocker"] = f"{operation}: {exc}"
        write(out / "first-stop.json", {"operation": operation, "reason": str(exc)})
        raise
    finally:
        write(out / "execution.json", result)


if __name__ == "__main__":
    measure(Path(sys.argv[1]).resolve(), sys.argv[2])
