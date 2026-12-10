"""Qualify the registered view-removal histories with the change-plan verifier and the first job's JVM controls."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path.cwd()
CASE = Path(__file__).resolve().parents[2]
PUBLIC = CASE / "public"
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
from project_evidence import digest, load, registered_plan, route_task, work_key, write
from project_environment import admission
from project_worker import rebuilt
import project_reuse
from targets import change_plan, public_comparison

PROBE = ROOT / "verification/experiments/java-pr-fast-follow/UpgradeProbe.java"
FIRST_RECEIPT = "364557a903cfaaa949d1b9f8a3cd2a9305aa4f02900c3eda9d60493ca41aec54"


def first_outputs():
    raw = (CASE / "first-attempt/collector.json").read_bytes()
    receipt = json.loads(raw)
    if digest(raw) != FIRST_RECEIPT or receipt["fulfillment"]["state"] != "fulfilled" or receipt["status"] != "passed":
        raise ValueError("The first JVM job needs its original fulfilled collector receipt")
    outputs = {r["path"]: r for r in receipt["outputs"]}

    def read(job, name):
        if job != receipt["id"] or name not in outputs:
            raise ValueError("The first collector did not record this output")
        data = (ROOT / name).read_bytes()
        if len(data) != outputs[name]["bytes"] or digest(data) != outputs[name]["sha256"]:
            raise ValueError(f"First job output differs from its collector receipt: {name}")
        return data, FIRST_RECEIPT

    return read


def deployment_files(handoff, task, work, runtime):
    kept, _, changes = rebuilt(handoff, task, work, fresh=True)
    if changes:
        raise ValueError("The qualification requires the exact original JAR digests from the first run")
    paths, order = {}, {}
    for side, names in runtime["deployments"]["pins"]["classpath"].items():
        product, dependency = names
        files = [kept / product, Path(os.environ["ITL_READINESS_M2"]) / "commons-codec/commons-codec/1.22.0" / Path(dependency).name]
        ordered = [{"file": n, "sha256": digest(p.read_bytes())} for n, p in zip(names, files, strict=True)]
        if any(row["sha256"] != runtime["sha256"][row["file"]] for row in ordered):
            raise ValueError(f"The {side} classpath differs from the registered deployment")
        paths[side], order[side] = files, ordered
    return paths, {"pins": order}


def qualify_histories(work, out, plan, public, jdk, runtime, files, observed):
    caller = PUBLIC / "caller/PublicCaller.java"
    launches = {}
    operands = {}
    for side, paths in files.items():
        classes = work / f"caller-{side}"
        public_comparison.compile_java(jdk, os.pathsep.join(map(str, paths)), classes, [caller])
        caller_hash = digest((classes / "PublicCaller.class").read_bytes())
        if caller_hash != observed["deployments"]["pins"]["callerClassesBySide"][side]["PublicCaller.class"]:
            raise ValueError(f"Change-plan caller differs from the {side} JVM caller")
        client = work / f"caller-{side}.jar"
        with zipfile.ZipFile(client, "w") as jar:
            jar.writestr(zipfile.ZipInfo("PublicCaller.class"), (classes / "PublicCaller.class").read_bytes())
        launches[side] = work / f"{side}-launch.json"
        operands[side] = digest(paths[0].read_bytes())
        write(launches[side], {"commit": plan["revisions"][side], "jdkReleaseSha256": runtime["jdkReleaseSha256"],
              "sourceSha256": digest(caller.read_bytes()), "scope": "The separately compiled public caller, original multiset JAR and Commons Codec in registered order.",
              "classpath": [{"file": str(client), "sha256": digest(client.read_bytes()), "role": "client"}] +
                           [{"file": str(p), "sha256": digest(p.read_bytes())} for p in paths]})
    roles = {c["id"]: c["role"] for c in plan["claims"]}
    workflows = []
    for row in public["questions"]:
        name = row["id"]
        prior, landed = (row["expected"][s] for s in ("parent", "fix"))
        path = work / f"{name}-scope.json"
        write(path, {"entry": "PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;", "probeClass": "UpgradeProbe",
                     "observer": row["history"], "basis": row["basis"], "cases": [{"args": row["args"], "expected": prior}]})
        changes = [] if prior == landed else [{"input": 0, "expectedNew": landed}]
        workflows.append(change_plan.workflow_row(name, path.name, PROBE, [row["history"]], changes,
                                                 cohort="control" if roles[name] == "Control" else "registered"))
    requested = work / "view-removal-workflows.json"
    write(requested, {"schema": "caller-workflows/v1", "change": plan["url"], "workflows": workflows})
    dest = out / "change-plan/result.json"
    dest.parent.mkdir()
    env = {**os.environ, "JAVA_HOME": str(jdk), "PATH": str(jdk / "bin") + os.pathsep + os.environ["PATH"]}
    command = [sys.executable, ROOT / "examples/tools/build.py", "--change-plan", "upgrade", "--before", launches["parent"],
               "--after", launches["fix"], "--jdk", jdk, "--old-dependency", operands["parent"],
               "--new-dependency", operands["fix"], "--checker", os.environ["JVMCONTRACT"], "--supplied-only",
               "--run", "--seconds", "80", "--workflows", requested, "--output", dest]
    subprocess.run(command, env=env, check=True)
    change_plan.saved_bindings(load(dest), dest.parent)
    # The installed bytes are already identified by the launch records. Keep only the verifier's evidence.
    layouts = dest.parent / "deployment-layouts"
    if layouts.is_dir():
        shutil.rmtree(layouts)


def main():
    pair = load(CASE / "comparison.json")
    plan = registered_plan(CASE, pair)
    handoff = load(CASE / "handoff.json")
    runtime = load(PUBLIC / "runtime.json")
    public = load(PUBLIC / "comparison.json")
    task = route_task(plan, handoff)
    if (work_key(ROOT, CASE) != sys.argv[1] or task["receiptKey"] != os.environ["ITL_READINESS_KEY"]
            or digest((ROOT / handoff["lock"]).read_bytes()) != handoff["lockSha256"] or plan["revisions"] != handoff["revisions"]):
        raise ValueError("Qualification inputs differ from the plan, input lock or readiness view")
    job = os.environ["VERIFY_JOB_ID"]
    out = CASE / "runs" / job
    out.mkdir(parents=True, exist_ok=False)
    gate = admission(ROOT, pair, plan, handoff)
    result = {"schema": "project-execution/v1", "job": job, "url": plan["url"], "revisions": plan["revisions"],
              "planSha256": digest((CASE / "plan.json").read_bytes()), "handoffSha256": digest((CASE / "handoff.json").read_bytes()),
              "roleAdmission": gate, "rows": []}
    operation = "Reopen the admitted runtime histories on the original ordered deployment"
    try:
        if set(gate["eligible"]) != {q["id"] for q in public["questions"]}:
            raise ValueError("The public histories differ from role admission")
        write(out / "selected-comparison.json", public)
        with tempfile.TemporaryDirectory(prefix="multiset-view-order-") as tmp:
            work = Path(tmp)
            files, order = deployment_files(handoff, task, work, runtime)
            jdk = Path(handoff["jdk"]["path"]).expanduser()
            release = digest((jdk / "release").read_bytes())
            if release != runtime["jdkReleaseSha256"]:
                raise ValueError("The observation JDK release differs")
            write(out / "runtime.json", runtime)
            operation = "Verify the first job's original observations, controls and class bindings"
            fields = project_reuse.fields(ROOT, result, handoff, release, order, PUBLIC)

            def require_first_observations():
                raise ValueError("The first collected job does not match this measurement key")

            observations, result["measurement"] = project_reuse.observed(
                ROOT, CASE, job, PUBLIC, out, fields, require_first_observations, read=first_outputs())
            result.update(classpath=order, observations="observations.json", jdk=plan["environments"]["observation"]["version"])
            result["rows"] = [{"claim": r["id"], "kind": "finite", "side": r["side"], "outcome": r["outcome"]}
                              for r in observations["deployments"]["pins"]["observations"]]
            operation = "Qualify the six registered view-removal and reader histories on the application change-plan route"
            qualify_histories(work, out, plan, public, jdk, runtime, files, observations)
            for ident, reason in gate["blocked"].items():
                result["rows"].extend({"claim": ident, "side": s, "kind": "open", "blocker": reason} for s in plan["revisions"])
    except Exception as exc:
        write(out / "first-stop.json", {"operation": operation, "reason": str(exc)})
        result["blocker"] = f"{operation}. {exc}"
        raise
    finally:
        write(out / "execution.json", result)


if __name__ == "__main__":
    main()
