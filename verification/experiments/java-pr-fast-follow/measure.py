"""Run the registered public caller and its change plan on a receipt-bound pair, as a job."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "llm-dlc/tools"), str(ROOT / "examples/tools")]
from project_evidence import digest, job_setup, load, original_jars, write
from targets import change_plan, public_comparison

ENTRY = "PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;"


def prepare(directory, work, handoff, task):
    """Restore exactly the JAR bytes identified at registration. No resolver or build runs."""
    registration = load(directory / "public/runtime.json")
    inputs = load(directory / "public/inputs.json")
    receipt = load(ROOT / task["receipt"])
    if receipt["key"] != task["receiptKey"] or receipt["state"] != "ready":
        raise ValueError("the original task readiness no longer matches")
    if digest((ROOT / handoff["lock"]).read_bytes()) != handoff["lockSha256"]:
        raise ValueError("the comparison input lock changed")
    extra = inputs.get("runtimeReceipt")
    if extra:
        public = ROOT / extra["receipt"]
        source = public if public.is_file() else Path.home() / ".cache/in-the-loop/readiness/receipts" / (extra["key"] + ".json")
        if digest(source.read_bytes()) != extra["sha256"]:
            raise ValueError("the additional runtime receipt has changed")
        receipt = load(source)
        why = job_setup.shows_ready(receipt, extra["key"], "builds")
        subject = receipt["operation"]["describes"]
        if (why or receipt["resolvedBy"]["job"] != extra["job"] or subject["revisions"] != handoff["revisions"]
                or subject["case"] != handoff["setup"]["case"]):
            raise ValueError("additional runtime is not qualified on the same comparison: " + str(why))
    changes = []
    cache = work / "runtime"
    jars = original_jars(handoff, task)
    for side in ("parent", "fix"):
        source = inputs["offline"][side]
        folder = Path(source["root"]).expanduser()
        manifest = folder / source["manifest"]
        seal = next(item for item in receipt["offline"]["outputs"] if item["path"] == source["manifest"])
        if digest(manifest.read_bytes()) != seal["sha256"]:
            raise ValueError("retained offline inventory differs from the recorded task output")
        artifact = load(manifest)
        if (artifact["revision"] != handoff["revisions"][side] or artifact["case"] != handoff["setup"]["case"]):
            raise ValueError("retained runtime belongs to a different case or revision")
        producer = {row["name"]: row for row in artifact["jars"]}
        original = {row["name"]: row for row in jars[side]}
        for row in inputs["files"][side]:
            dest = cache / row["path"]
            if dest.exists():
                if digest(dest.read_bytes()) != row["sha256"]:
                    raise ValueError("ambiguous deployment path " + row["path"])
                continue
            file = Path(row["source"]).expanduser()
            if row["kind"] in ("original", "runtime companion"):
                if producer[file.name]["sha256"] != row["sha256"]:
                    raise ValueError("JAR does not match original offline result")
                if row["kind"] == "original":
                    if file.name not in original:
                        raise ValueError("JAR missing from original build manifest")
                    prior = original[file.name]
                    if prior["sha256"] != row["sha256"]:
                        classes = prior["changedClasses"]
                        with zipfile.ZipFile(file) as jar:
                            if not classes or any(digest(jar.read(n)) != sha for n, sha in classes.items()):
                                raise ValueError("original changed class differs between the two exact-pin builds")
                        changes.append({"side": side, "jar": file.name, "setupSha256": prior["sha256"],
                                        "executedSha256": row["sha256"], "changedClasses": classes})
            if digest(file.read_bytes()) != registration["sha256"][row["path"]] or row["sha256"] != registration["sha256"][row["path"]]:
                raise ValueError(f"changed {side} deployment input {file.name}")
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, dest)
    return cache, registration, changes


def trace(directory, cache, runtime, jdk, out, work):
    """Qualify each finite before/after prediction under the public caller's original binary."""
    public = directory / "public"
    spec = load(public / "comparison.json")
    launch = runtime["deployments"]["pins"]
    caller = work / "client.jar"
    classes = work / "classes"
    compile_cp = os.pathsep.join(str(cache / f) for f in launch["classpath"]["fix"])
    sources = sorted((public / "caller").rglob("*.java"))
    public_comparison.compile_java(jdk, compile_cp, classes, sources, ["-parameters"])
    with zipfile.ZipFile(caller, "w") as jar:
        for path in sorted(classes.rglob("*.class")):
            info = zipfile.ZipInfo(path.relative_to(classes).as_posix())
            jar.writestr(info, path.read_bytes())
    original = {}
    operands = {}
    for side in ("parent", "fix"):
        cp = launch["classpath"][side]
        original[side] = work / f"{side}.json"
        provider = next(iter(launch["providers"].values()))
        operands[side] = runtime["sha256"][cp[provider]]
        write(original[side], {"commit": spec["revisions"][side], "jdkReleaseSha256": runtime["jdkReleaseSha256"],
            "sourceSha256": digest(b"".join(p.read_bytes() for p in sources)),
            "scope": "Same compiled project caller and the registered original runtime for this revision.",
            "classpath": [{"file": str(caller), "sha256": digest(caller.read_bytes()), "role": "client"}] +
                         [{"file": str(cache / n), "sha256": runtime["sha256"][n]} for n in cp]})
    workflows = []
    for row in spec["questions"]:
        name = row["id"]
        scope = work / f"scope-{name}.json"
        old, new = [row["expected"][side] for side in ("parent", "fix")]
        write(scope, {"entry": ENTRY, "probeClass": "UpgradeProbe", "observer": row["history"],
                      "basis": row["basis"], "cases": [{"args": row["args"], "expected": old}]})
        changes = [] if old == new else [{"input": 0, "expectedNew": new}]
        workflows.append(change_plan.workflow_row(name, scope.name, HERE / "UpgradeProbe.java",
            ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.",
             row["history"]], changes, cohort="control" if row["role"] == "Control" else "registered"))
    frozen = work / "workflows.json"
    write(frozen, {"schema": "caller-workflows/v1", "change": spec["source"], "workflows": workflows})
    report = out / "change-plan/result.json"
    report.parent.mkdir(parents=True, exist_ok=True)
    argv = [sys.executable, str(ROOT / "examples/tools/build.py"), "--change-plan", "upgrade",
            "--before", str(original["parent"]), "--after", str(original["fix"]), "--jdk", str(jdk),
            "--old-dependency", operands["parent"], "--new-dependency", operands["fix"],
            "--checker", os.environ["JVMCONTRACT"], "--supplied-only", "--run", "--seconds", "80",
            "--workflows", str(frozen), "--output", str(report)]
    done = subprocess.run(argv, capture_output=True, text=True)
    if done.returncode or not report.is_file():
        write(out / "change-plan/first-stop.json", {"operation": "run the registered application change plan",
            "exitCode": done.returncode, "diagnostic": (done.stderr or done.stdout)[-2400:]})
        return
    plan = load(report)
    print("change-plan", [(row["id"], row["status"]) for row in plan["claims"]], flush=True)
    # The product also caches a materialized deployment layout here. Only its evidence is a job output.
    shutil.rmtree(report.parent / "deployment-layouts", ignore_errors=True)


def main():
    directory = ROOT / sys.argv[1]
    frozen = [HERE / "measure.py", HERE / "UpgradeProbe.java", directory / "plan.json",
              directory / "public/caller/PublicCaller.java", directory / "public/runtime.json",
              directory / "public/inputs.json", directory / "public/comparison.json", directory / "handoff.json"]
    plan = load(directory / "plan.json")
    if plan["route"].get("formalAttempt"):
        frozen.append(ROOT / "llm-dlc/tools/project_worker.py")
    if hashlib.sha256("".join(digest(p.read_bytes()) for p in frozen).encode()).hexdigest() != sys.argv[2]:
        raise ValueError("the job source differs from its registered caller, worker or inputs")
    job = os.environ["VERIFY_JOB_ID"]
    pair = load(directory / "comparison.json")
    handoff = load(directory / "handoff.json")
    assert pair["url"] == plan["url"] == handoff["url"]
    assert {"parent": pair["before"], "fix": pair["after"]} == handoff["revisions"] == plan["revisions"]
    task = next(t for t in handoff["tasks"] if t["task"] == plan["route"]["setupTask"])
    out = directory / "runs" / job
    out.mkdir(parents=True, exist_ok=False)
    result = {"schema": "project-execution/v1", "url": plan["url"], "revisions": plan["revisions"], "job": job,
              "planSha256": digest((directory / "plan.json").read_bytes()), "handoffSha256": digest((directory / "handoff.json").read_bytes()), "rows": []}
    operation = "bind the original ordered classpaths to the readiness and setup receipts"
    try:
        with tempfile.TemporaryDirectory(prefix="fast-follow-job-") as tmp:
            work = Path(tmp)
            cache, runtime, changes = prepare(directory, work, handoff, task)
            if changes:
                write(out / "fresh-builds.json", changes)
                result["freshBuilds"] = "fresh-builds.json"
            jdk = Path(handoff["jdk"]["path"]).expanduser()
            os.environ.update(PUBLIC_COMPARISON_CACHE=str(cache), PUBLIC_COMPARISON_JDK=str(jdk), JAVA_HOME=str(jdk),
                              PATH=str(jdk / "bin") + os.pathsep + os.environ["PATH"])
            public = directory / "public"
            operation = "compile the public caller and read its registered observations on both original JVMs"
            trial = work / "registered"
            shutil.copytree(public, trial)
            measured = public_comparison.replay(trial, record=True, authored=True)
            write(out / "runtime.json", runtime)
            write(out / "observations.json", measured)
            order = {s: [{"file": p, "sha256": runtime["sha256"][p]} for p in cp] for s,cp in runtime["deployments"]["pins"]["classpath"].items()}
            result.update(classpath={"pins":order}, observations="observations.json")
            result["rows"] = [{"claim": r["id"], "kind": "finite", "side": r["side"], "outcome": r["outcome"]} for r in measured["deployments"]["pins"]["observations"]]
            operation = "qualify the bounded comparison through the application change-plan route"
            trace(directory, cache, runtime, jdk, out, work)
            if spec := plan["route"].get("formalAttempt"):
                from project_worker import run_native_attempt
                operation = "check the registered symbolic obligation on both original runtimes"
                run_native_attempt(spec, public, jdk, cache, order, work, out, result)
    except Exception as exc:
        result["blocker"] = f"{operation}: {exc}"
        write(out / "first-stop.json", {"operation": operation, "reason": str(exc)})
        if not result["rows"]:
            raise
    finally:
        write(out / "execution.json", result)

if __name__ == "__main__":
    main()
