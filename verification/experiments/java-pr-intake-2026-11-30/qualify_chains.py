"""Qualify the registered Guava chain predicate using the standard target route on its original JARs."""
import importlib.util
import os
from pathlib import Path
import shutil
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "llm-dlc/tools"), str(ROOT / "examples/tools")]
from project_evidence import digest, load, write
from project_pr import folder, run_name
from targets import interfaces, route, runtime_maven


def main(directory, request_sha):
    job = os.environ["VERIFY_JOB_ID"]
    pair, plan, handoff = (load(directory / (name + ".json")) for name in ("comparison", "plan", "handoff"))
    registration = directory / "caller-target.json"
    request = load(registration)
    if (directory != ROOT / folder(pair) or digest(registration.read_bytes()) != request_sha
            or pair["entry"] != run_name(pair)
            or request["resultSchemaSha256"] != digest((ROOT / "examples/schema/result.schema.json").read_bytes())
            or request["workerSha256"] != digest(Path(__file__).read_bytes())
            or request["targetRuntimeSha256"] != digest((ROOT / "examples/tools/targets/runtime.py").read_bytes())
            or request["url"] != pair["url"] or request["revisions"] != handoff["revisions"]
            or request["planSha256"] != digest((directory / "plan.json").read_bytes())
            or request["handoffSha256"] != digest((directory / "handoff.json").read_bytes())):
        raise ValueError("the qualification does not identify the original registered comparison")
    asset = ROOT / plan["route"]["asset"]
    for path, sha in request["targetInputs"].items():
        if digest((asset / path).read_bytes()) != sha:
            raise ValueError("target registration changed: " + path)
    jdk = Path(handoff["jdk"]["path"]).expanduser().resolve()
    os.environ.update(JAVA_HOME=str(jdk), TARGETS_JDK_HOME=str(jdk), PATH=str(jdk / "bin") + os.pathsep + os.environ["PATH"])
    out = directory / "runs" / job
    out.mkdir(parents=True, exist_ok=False)
    result = {"schema": "project-execution/v1", "job": job, "url": pair["url"], "revisions": request["revisions"],
              "planSha256": request["planSha256"], "handoffSha256": request["handoffSha256"],
              "qualificationSha256": request_sha, "rows": []}
    operation = "bind both original Guava archives and the observation JDK"
    try:
        with tempfile.TemporaryDirectory(prefix="guava-chain-") as temp:
            work = Path(temp)
            task = next(t for t in handoff["tasks"] if t["task"] == plan["route"]["setupTask"])
            source = ROOT / "verification/experiments/java-pr-fast-follow/measure.py"
            spec = importlib.util.spec_from_file_location("fast_follow_measure", source)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            material, runtime, _ = module.prepare(directory, work, handoff, task)
            if digest((jdk / "release").read_bytes()) != runtime["jdkReleaseSha256"]:
                raise ValueError("the observation JDK differs from the original")
            # Only the retained digest-checked upstream JARs can enter this private target cache.
            os.environ["TARGETS_CACHE"] = str(work / "cache")
            runtime_maven.CACHE = work / "cache"
            cache = runtime_maven.Cache()
            target = load(asset / "target.json")
            for side, name in request["tasks"].items():
                previous = request["previousReceipts"][side]
                raw = (directory / previous["path"]).read_bytes()
                if digest(raw) != previous["sha256"]:
                    raise ValueError("the first registered strict receipt has changed")
                order = runtime["deployments"]["pins"]["classpath"][side]
                if previous["classpath"] != [{"file": f, "sha256": runtime["sha256"][f]} for f in order]:
                    raise ValueError("the ordered original deployment has changed")
                for f in order:
                    cache.store(material / f, runtime["sha256"][f])
                operation = "qualify " + name + " with its fresh-JVM identity controls and strict checker"
                receipt = route.run(asset, {"id": pair["entry"]}, target, name, work / "target",
                                    checker_seconds=request["seconds"])
                if isinstance(receipt, interfaces.Unsupported):
                    events = asset / "receipts" / name / "executions"
                    if events.is_dir():
                        shutil.copytree(events, out / "receipts" / name / "executions")
                    result.setdefault("unresolvedTargets", []).append({"side": side, "operation": operation,
                                                                      "reason": receipt.diagnostic or receipt.describe()})
                    continue
                execution = receipt.attempt
                save = out / "receipts" / name
                shutil.copytree(asset / "receipts" / name / "executions" / execution, save / "executions" / execution)
                shutil.copytree((asset / receipt.path).parent, save / execution)
                prepared = work / "target" / execution / "prepare" / side
                caller = prepared / (side + ".jar")
                with zipfile.ZipFile(caller) as jar:
                    classes = {i.filename: digest(jar.read(i)) for i in jar.infolist() if i.filename.endswith(".class")}
                if classes != previous["callerClasses"]:
                    raise ValueError("the qualified caller differs from the originally measured caller bytecode")
                row = {"claim": request["claim"], "side": side, "task": name, "kind": "caller-target",
                       "execution": execution, "receipt": "receipts/" + name + "/" + execution + "/result.json",
                       "callerSha256": digest(caller.read_bytes()), "callerClasses": classes}
                result["rows"].append(row)
                print(side, receipt.status, receipt.execution, flush=True)
            if result.get("unresolvedTargets"):
                first = result["unresolvedTargets"][0]
                operation = first["operation"]
                raise ValueError(first["reason"])
    except Exception as error:
        result["blocker"] = f"{operation}: {error}"
        write(out / "first-stop.json", {"operation": operation, "reason": str(error)})
        raise
    finally:
        write(out / "execution.json", result)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), sys.argv[2])
