"""Run the project worker and the case's release-boundary readbacks against one prepared deployment."""
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path.cwd()
PUBLIC = Path(__file__).resolve().parents[1]
CASE = PUBLIC.parent
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
import case_helpers
import project_environment
from project_evidence import digest, load, registered_plan, route_task, work_key, write
from project_worker import run_public
from targets import public_comparison


def original_sites(plan, runtime, cache, jdk, out):
    classes = plan["registration"]["strictBindings"]["classSha256"]
    listing = {}
    for side, paths in runtime["deployments"]["pins"]["classpath"].items():
        jars = [cache / name for name in paths]
        cp = os.pathsep.join(map(str, jars))
        with zipfile.ZipFile(jars[0]) as jar:
            sha = digest(jar.read("tools/jackson/core/util/BufferRecycler.class"))
        if sha != classes[side]:
            raise ValueError(f"different original BufferRecycler class on {side}")
        data = subprocess.check_output([jdk / "bin/javap", "-classpath", cp, "-p", "-s", "-c", "-l",
                                        "tools.jackson.core.util.BufferRecycler"])
        (out / f"BufferRecycler-{side}.javap").write_bytes(data)
        listing[side] = {"revision": plan["revisions"][side], "classSha256": sha,
                         "classpath": [{"file": n, "sha256": digest((cache / n).read_bytes())} for n in paths],
                         "listingSha256": digest(data)}
    jdk_code = subprocess.check_output([jdk / "bin/javap", "-p", "-s", "-c", "java.lang.invoke.VarHandleReferences$Array"])
    (out / "JDK-array.javap").write_bytes(jdk_code)
    write(out / "sites.json", {"jdkReleaseSha256": digest((jdk / "release").read_bytes()),
                               "arrayAccessorListingSha256": digest(jdk_code), "sides": listing})


def schedules(jdk, classes, cps, out):
    readback = case_helpers.load(PUBLIC / "adapter/permission_readback.py")
    folder = out / "schedules"
    folder.mkdir()
    rows = []
    for side in ("fix", "parent"):
        combinations = (itertools.product((True, False), ("L", "R"), ("after", "second-first", "both-first"))
                        if side == "fix" else ((same, "L", "after") for same in (True, False)))
        for same, first, order in combinations:
            second = "R" if first == "L" else "L"
            # In each doubly pending schedule run one throwing path as well as the ordinary exits.
            exits = ("none", second if order == "second-first" else first) if order != "after" else ("none",)
            for throwing in exits:
                ident = f"{side}-{'same' if same else 'distinct'}-{first}-{order}-{throwing}"
                trace = folder / (ident + ".txt")
                cmd = [jdk / "bin/java", "-Xmx160m", "-cp", str(classes) + os.pathsep + cps[side], "PoolSchedule",
                       str(same).lower(), order, first, throwing, trace]
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=35)
                if proc.returncode:
                    raise ValueError(f"{ident} JVM scheduling operation: {proc.stderr[-2000:]}")
                record = readback.check(trace, first=first, same=same, order=order, throwing=throwing)
                row = {"id": ident, "trace": trace.name, "sha256": digest(trace.read_bytes()), **record}
                if same and side == "fix":
                    try:
                        readback.check(trace, first=first, same=same, order=order, throwing=throwing,
                                       attributed=[3 - m for m in record["entries"]])
                    except ValueError as error:
                        if "attributed" not in str(error):
                            raise
                        row["markSwapRejected"] = str(error)
                    else:
                        raise ValueError("substituting the other installation of A passed with the identical public log")
                rows.append(row)
                write(folder / "index.json", {"complete": False, "schedules": rows})
    write(folder / "index.json", {"complete": True, "schedules": rows})


def strict_attempt(plan, jdk, classes, cp, out, execution):
    spec = next(q for q in plan["claims"] if q["id"] == "q8")["strictAttempt"]
    bounds = spec["bounds"]
    samples = {}
    for mode in (0, 1):
        measured = subprocess.check_output([jdk / "bin/java", "-cp", str(classes) + os.pathsep + cp,
                                            "PoolPrefix", str(mode)], timeout=15, text=True).strip()
        samples[str(mode)] = measured
    argv = [os.environ["JVMCONTRACT"], "prove", spec["entry"], "--classes", str(classes), "--classpath", cp,
            "--engine", "native", "--gaps", "strict", "--assume", spec["assume"], "--assert", spec["assert"],
            "--timeout", str(bounds["seconds"]), "--unwind", str(bounds["unwind"]),
            "--max-array-length", str(bounds["maxArrayLength"]), "--json"]
    stopped = subprocess.run(argv, capture_output=True, text=True, timeout=bounds["seconds"] + 45)
    try:
        verdicts = json.loads(stopped.stdout)
    except ValueError:
        verdicts = []
    first = verdicts[0] if isinstance(verdicts, list) and verdicts else {}
    native = first.get("problem") or first.get("reason") or stopped.stderr.strip() or str(first.get("verdict", "no verdict"))
    name = "strict-fix.json"
    write(out / name, {"claim": "q8", "side": "fix", "entry": spec["entry"], "bounds": bounds, "argv": argv,
                       "classpath": execution["classpath"]["pins"]["fix"], "jdkReleaseSha256": digest((jdk / "release").read_bytes()),
                       "callerClasses": public_comparison.class_digests(classes), "jvmReadbacks": samples,
                       "exitCode": stopped.returncode, "verdicts": verdicts, "stdout": stopped.stdout, "stderr": stopped.stderr,
                       "firstOperation": native})
    first_edge = ("L holds the exchanged reference on the operand stack before releaseToPool PC 15. "
                  "No checked two-frame successor covers R's withPool PC 18 from every such prefix.")
    execution["rows"].append({"claim": "q8", "side": "fix", "kind": "open",
                              "blocker": first_edge + " Strict two-actor attempt: " + str(native)[:850],
                              "receipt": str((out / name).relative_to(CASE))})


def main(seal):
    pair = load(CASE / "comparison.json")
    plan = registered_plan(CASE, pair)
    handoff = load(CASE / "handoff.json")
    task = route_task(plan, handoff)
    if (work_key(ROOT, CASE) != seal or handoff["revisions"] != plan["revisions"]
            or digest((ROOT / handoff["lock"]).read_bytes()) != handoff["lockSha256"]
            or os.environ["ITL_READINESS_KEY"] != task["receiptKey"]):
        raise ValueError("the registered sources, setup, task or deployment changed")
    gate = project_environment.admission(ROOT, pair, plan, handoff)
    case_helpers.refuse_ambiguous(ROOT, CASE)
    if gate["blocked"]:
        raise ValueError(str(gate["blocked"]))
    job = os.environ["VERIFY_JOB_ID"]
    out = CASE / "runs" / job
    out.mkdir(parents=True, exist_ok=False)
    execution = {"schema": "project-execution/v1", "url": plan["url"], "revisions": plan["revisions"], "job": job,
                 "planSha256": digest((CASE / "plan.json").read_bytes()), "handoffSha256": digest((CASE / "handoff.json").read_bytes()),
                 "roleAdmission": gate, "rows": []}
    operation = "Measure the registered original-JVM callers and controlled schedules"
    try:
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            jdk = Path(handoff["jdk"]["path"]).expanduser()
            os.environ.update(JAVA_HOME=str(jdk), PATH=str(jdk / "bin") + os.pathsep + os.environ["PATH"])
            run_public(plan, handoff, task, PUBLIC, out, work, execution)
            cache = work / "classpath"
            runtime = load(out / "runtime.json")
            cps = {s: os.pathsep.join(str(cache / row["file"]) for row in rows)
                   for s, rows in execution["classpath"]["pins"].items()}
            operation = "Bind the two original BufferRecycler classes and the JDK accessors"
            original_sites(plan, runtime, cache, jdk, out)
            classes = work / "schedule-classes"
            public_comparison.compile_java(jdk, cps["fix"], classes, sorted((PUBLIC / "caller").glob("*.java")), ["-parameters"])
            observed = load(out / "observations.json")["deployments"]["pins"]["callerClasses"]
            authored = {n: sha for n, sha in observed.items() if n != "UpgradeObservation.class"}
            if public_comparison.class_digests(classes) != authored:
                raise ValueError("the debugger and the original JVM used different caller classes")
            bridge = subprocess.check_output([jdk / "bin/javap", "-classpath", str(classes), "-c", "-s", "-l", "PoolFixture$Pool"])
            (out / "Pool-callback.javap").write_bytes(bridge)
            operation = "Attempt the strict two-actor projection on the fixed original"
            strict_attempt(plan, jdk, classes, cps["fix"], out, execution)
            operation = "Qualify each paired caller through the application change plan"
            measure = case_helpers.load(ROOT / "verification/experiments/java-pr-fast-follow/measure.py")
            measure.trace(CASE, cache, runtime, jdk, out, work)
            if not (out / "change-plan/result.json").is_file():
                raise ValueError(load(out / "change-plan/first-stop.json")["diagnostic"])
            if public_comparison.jar_classes(work / "client.jar") != authored:
                raise ValueError("the change plan used different caller classes")
            operation = "Reconcile the recorded instruction cut, original locals, callback entries and both exits"
            schedules(jdk, classes, cps, out)
    except Exception as exc:
        execution["blocker"] = operation + ". " + str(exc)
        write(out / "first-stop.json", {"operation": operation, "diagnostic": str(exc)})
        raise
    finally:
        write(out / "execution.json", execution)


if __name__ == "__main__":
    main(sys.argv[1])
