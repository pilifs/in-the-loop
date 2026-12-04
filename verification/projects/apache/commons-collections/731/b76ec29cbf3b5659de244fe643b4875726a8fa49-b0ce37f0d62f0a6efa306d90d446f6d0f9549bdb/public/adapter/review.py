"""Run the two registered #731 deployments on the archives from its closed Maven door."""
import base64
import os
from pathlib import Path
import runpy
import shutil
import sys
import tempfile
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile

ROOT = Path.cwd()
CASE = Path(__file__).resolve().parents[2]
PUBLIC = CASE / "public"
FOLLOW = ROOT / "verification/experiments/java-pr-fast-follow"
sys.path[:0] = [str(ROOT / p) for p in ("llm-dlc/tools", "jobs", "examples/tools")]
import classpath
import project_environment
import project_evidence as evidence
import project_review
import project_worker
from targets import public_comparison as public
from targets import upgrade_replay

load, write, digest = evidence.load, evidence.write, evidence.digest


def require(condition, message):
    if not condition:
        raise ValueError(message)


def stage(handoff, tasks, runtime, work, out):
    task = tasks["attached-test-jar"]
    receipt = classpath.receipt_at(task["receipt"])
    operation = receipt["operation"]["describes"]
    require(os.environ["ITL_READINESS_KEY"] == receipt["key"] == task["receiptKey"]
            and operation["revisions"] == handoff["revisions"], "different setup operation or pins")
    require(digest((ROOT / operation["step"]).read_bytes()) == operation["stepSha256"],
            "classifier build step differs from its receipt")
    kept = work / "jars"
    try:
        project_worker.rebuilt(handoff, task, work)
    except FileNotFoundError as exc:
        # The shared worker reads SIDE/NAME. This task packages SIDE/main/NAME and SIDE/tests/NAME.
        missing = Path(exc.filename)
        layouts = {kept / side / jar["name"]: kept / side / jar["role"] / jar["name"]
                   for side, jars in evidence.original_jars(handoff, task).items() for jar in jars}
        if missing not in layouts or not layouts[missing].is_file():
            raise
        write(out / "first-stop.json", {"operation": "project_worker.rebuilt: open the staged original JAR for its digest",
              "exception": type(exc).__name__, "requested": str(missing.relative_to(work)),
              "staged": str(layouts[missing].relative_to(work)), "readiness": task["receiptKey"],
              "recovery": "Use the classifier layout from this setup step and verify every staged file by SHA-256."})

    cache = work / "classpath"
    public_scope = classpath.written(classpath.receipt_at(tasks["caller-runtime"]["receipt"]), ".")
    require(public_scope["classpath"] == runtime["deployments"]["pins"]["classpath"]
            and all(runtime["sha256"][p] == sha for p, sha in public_scope["sha256"].items()),
            "public launch differs from caller-runtime's ordered scope")
    sealed = {item["path"]: item["sha256"] for item in receipt["offline"]["outputs"]}
    for output in task["outputs"]:
        baseline = output["contents"]
        side = baseline["step"]
        actual = load(work / "build" / f"artifacts-{side}.json")
        for key in ("case", "step", "revision", "tree", "jdk", "maven", "jars", "classpath"):
            require(actual[key] == baseline[key], f"{side} {key} differs from the setup collector inventory")
        require(actual["revision"] == handoff["revisions"][side] and actual["door"], "wrong pin or Maven view")
        emitted = f"classpath-{side}-test.txt"
        require(digest((work / "build" / emitted).read_bytes()) == sealed[emitted],
                f"{side} test dependency order differs from the offline receipt")
        jars = {row["role"]: row for row in baseline["jars"]}
        files = {}
        for role in ("tests", "main"):
            row = jars[role]
            files[f"{side}/{row['name']}"] = kept / side / role / row["name"]
        for index, row in enumerate(baseline["classpath"]):
            require(index == row["index"], "Maven dependency indices are out of order")
            files["dependencies/" + row["file"]] = kept / side / "test" / f"{index:03d}-{row['file']}"
        require(list(files) == runtime["deployments"]["attached-tests"]["classpath"][side],
                f"{side} classifier launch differs from the registered order")
        for name, src in files.items():
            require(digest(src.read_bytes()) == runtime["sha256"][name], f"{side} staged bytes differ for {name}")
            dest = cache / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists():
                shutil.copyfile(src, dest)
    return cache


def record_lookups(cache, runtime, spec, measured, jdk, work, out):
    launch = runtime["deployments"]["attached-tests"]
    binary, index = next(iter(launch["providers"].items()))
    entry = binary.replace(".", "/") + ".class"
    view = measured["deployments"]["attached-tests"]
    classes = work / "lookup-classes"
    jars = [cache / name for name in launch["classpath"]["fix"]]
    public.compile_java(jdk, os.pathsep.join(map(str, jars)), classes,
                        [upgrade_replay.LAUNCHER, PUBLIC / "caller/PublicCaller.java"], ["-parameters"])
    require(public.class_digests(classes) == view["callerClasses"], "different caller for archive provenance")
    questions = {q["id"]: q for q in spec["questions"]}
    records = []
    for row in view["observations"]:
        side, ident = row["side"], row["id"]
        order = launch["classpath"][side]
        provider = cache / order[index]
        trial = work / "lookups" / side / ident
        trial.mkdir(parents=True)
        args = questions[ident]["args"]
        actual = public.observe(jdk, os.pathsep.join([str(classes), *(str(cache / n) for n in order)]),
                                trial, "PublicCaller", args, {binary: provider}, label=f"{side} {ident} lookup",
                                expected={"stdoutBytes": ""})
        lines = base64.b64decode(actual.pop("stdoutBytes")).decode().splitlines()
        require(actual == row["outcome"] and len(lines) == len(args) - 1, "lookup or its readback differs")
        with ZipFile(provider) as archive:
            member_hash = digest(archive.read(entry))
        for name, line in zip(args[1:], lines, strict=True):
            source, member, method, status = line.split("\t")
            url = urlsplit(source)
            require(url.scheme == "file" and Path(unquote(url.path)) == provider and member == entry and method == name,
                    "loaded test class or method differs from the registered lookup")
            records.append({"side": side, "revision": spec["revisions"][side], "claim": ident, "method": method,
                            "status": status, "codeSource": source, "testJar": order[index],
                            "jarSha256": runtime["sha256"][order[index]], "entry": member, "entrySha256": member_hash})
    write(out / "archive-lookups.json", records)


def qualify_plans(cache, runtime, spec, plan, observed, record, jdk, work, out):
    registration = plan["changePlans"]
    for path, sha in registration["inputs"].items():
        require(digest((ROOT / path).read_bytes()) == sha, "change-plan input changed: " + path)
    trace = runpy.run_path(str(FOLLOW / "measure.py"))["trace"]
    results = {}
    for name in registration["deployments"]:
        launch = runtime["deployments"][name]
        selected = {**spec, "questions": [q for q in spec["questions"] if q["deployment"] == name]}
        folder = work / "plans" / name
        write(folder / "public/comparison.json", selected)
        shutil.copytree(PUBLIC / "caller", folder / "public/caller")
        scratch = folder / "work"
        scratch.mkdir()
        result = out / name / "change-plan/result.json"
        operation = "run the application change plan on this deployment"
        try:
            trace(folder, cache, {**runtime, "deployments": {"pins": launch}}, jdk, out / name, scratch)
            if not result.is_file():
                stop = result.with_name("first-stop.json")
                results[name] = {**load(stop), "receipt": str(stop.relative_to(CASE))}
                continue
            operation = "check the paired caller bytecode, artifact order and readbacks against the independent JVMs"
            view = observed["deployments"][name]
            caller = {n: sha for n, sha in view["callerClasses"].items() if n != "UpgradeObservation.class"}
            require(public.jar_classes(scratch / "client.jar") == caller, "change-plan caller bytecode differs")
            results[name] = project_review.paired_claims(ROOT, result, CASE, plan,
                    {"job": record["job"], "classpath": {"pins": record["classpath"][name]}},
                    {"deployments": {"pins": view}}, registration=selected)
        except (OSError, KeyError, ValueError, RuntimeError) as exc:
            stop = result.with_name("qualification-stop.json")
            write(stop, {"operation": operation, "reason": str(exc)})
            results[name] = {**load(stop), "receipt": str(stop.relative_to(CASE))}
    write(out / "change-plans.json", results)


def main():
    handoff = load(CASE / "handoff.json")
    pair = load(CASE / "comparison.json")
    plan = evidence.registered_plan(CASE, pair)
    require(evidence.work_key(ROOT, CASE) == sys.argv[1], "registered worker inputs changed")
    job = os.environ["VERIFY_JOB_ID"]
    out = CASE / "runs" / job
    out.mkdir(parents=True, exist_ok=False)
    record = {"schema": "project-execution/v1", "job": job, "url": pair["url"], "revisions": plan["revisions"],
              "planSha256": digest((CASE / "plan.json").read_bytes()),
              "handoffSha256": digest((CASE / "handoff.json").read_bytes()), "rows": []}
    operation = "bind the roles, original artifacts and registered controls"
    try:
        gate = project_environment.admission(ROOT, pair, plan, handoff)
        record["roleAdmission"] = gate
        require(not gate["blocked"] and all(r in gate["prepared"] for r in plan["changePlans"]["requiresRoles"]),
                "a registered environment was withheld")
        runtime = evidence.pinned_runtime(ROOT, plan)
        spec = load(PUBLIC / "comparison.json")
        tasks = {t["task"]: t for t in handoff["tasks"]}
        with tempfile.TemporaryDirectory(prefix="pr731-") as scratch:
            work = Path(scratch)
            operation = "stage the original main and attached test JARs and the two setup classpaths"
            cache = stage(handoff, tasks, runtime, work, out)
            jdk = Path(handoff["jdk"]["path"]).expanduser()
            os.environ.update(PUBLIC_COMPARISON_CACHE=str(cache), PUBLIC_COMPARISON_JDK=str(jdk),
                              JAVA_HOME=str(jdk), PATH=str(jdk / "bin") + os.pathsep + os.environ["PATH"])
            operation = "execute the seven registered histories on both original deployments"
            trial = work / "public"
            shutil.copytree(PUBLIC, trial, ignore=shutil.ignore_patterns("adapter"))
            observed = public.replay(trial, record=True, authored=True)
            write(out / "observations.json", observed)
            write(out / "runtime.json", runtime)
            bound = {name: {side: [{"file": n, "sha256": runtime["sha256"][n]} for n in order]
                            for side, order in launch["classpath"].items()}
                     for name, launch in runtime["deployments"].items()}
            record.update(classpath=bound, observations="observations.json", jdk=gate["prepared"]["observation"]["resolved"])
            record["rows"] = [{"claim": r["id"], "side": r["side"], "kind": "finite", "outcome": r["outcome"]}
                              for view in observed["deployments"].values() for r in view["observations"]]
            operation = "record the archive entry, method annotation and defining code source for each lookup"
            record_lookups(cache, runtime, spec, observed, jdk, work, out)
            operation = "qualify the two enumerated change plans"
            qualify_plans(cache, runtime, spec, plan, observed, record, jdk, work, out)
    except Exception as exc:
        record["blocker"] = f"{operation}: {exc}"
        stop = "execution-stop.json" if (out / "first-stop.json").exists() else "first-stop.json"
        write(out / stop, {"operation": operation, "reason": str(exc)})
        raise
    finally:
        write(out / "execution.json", record)


if __name__ == "__main__":
    main()
