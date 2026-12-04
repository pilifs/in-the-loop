"""Run the registered Allocator and JarFile callers on the two setup-bound builds."""
import os
from pathlib import Path
import runpy
import shutil
import sys
import tempfile
from zipfile import ZipFile

ROOT = Path.cwd()
CASE = Path(__file__).resolve().parents[2]
PUBLIC = CASE / "public"
TRACE = ROOT / "verification/experiments/java-pr-fast-follow/measure.py"
sys.path[:0] = [str(ROOT / p) for p in ("jobs", "llm-dlc/tools", "examples/tools")]
import classpath
import project_environment
import project_evidence as evidence
import project_review
import project_worker
from targets import public_comparison

load, write, digest = evidence.load, evidence.write, evidence.digest


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def stage(handoff, tasks, runtime, work, out):
    task = tasks["attached-test-jar"]
    receipt = classpath.receipt_at(task["receipt"])
    build = receipt["operation"]["describes"]
    require(os.environ["ITL_READINESS_KEY"] == receipt["key"] == task["receiptKey"]
            and build["revisions"] == handoff["revisions"], "classifier readiness or revisions changed")
    require(digest((ROOT / build["step"]).read_bytes()) == build["stepSha256"], "classifier build step changed")
    scope = classpath.written(classpath.receipt_at(tasks["caller-runtime"]["receipt"]), ".")
    for name in ("pins", "documented-property"):
        require(runtime["deployments"][name]["classpath"] == scope["classpath"], "allocator classpath order changed")
    require(all(runtime["sha256"][n] == h for n, h in scope["sha256"].items()), "allocator classpath bytes changed")

    kept = work / "jars"
    originals = evidence.original_jars(handoff, task)
    paths = {kept / side / jar["name"]: kept / side / jar["role"] / jar["name"]
             for side, jars in originals.items() for jar in jars}
    try:
        project_worker.rebuilt(handoff, task, work)
    except FileNotFoundError as exc:
        missing = Path(exc.filename)
        if missing not in paths or not paths[missing].is_file():
            raise
        write(out / "first-stop.json", {
            "operation": "project_worker.rebuilt opened the staged original JAR for its digest",
            "exception": type(exc).__name__, "requested": str(missing.relative_to(work)),
            "staged": str(paths[missing].relative_to(work)), "setupReceipt": task["receipt"],
            "job": os.environ["VERIFY_JOB_ID"],
            "recovery": "Read role-specific paths from the classifier build and verify every selected JAR by SHA-256."
        })

    cache = work / "classpath"
    for output in task["outputs"]:
        original = output["contents"]
        side = original["step"]
        actual = load(work / "build" / f"artifacts-{side}.json")
        require(actual["door"] and actual["revision"] == handoff["revisions"][side], "wrong Maven view or pin")
        for key in ("case", "revision", "tree", "jdk", "maven", "jars", "classpath"):
            require(actual[key] == original[key], f"{side} {key} differs from the collector inventory")
        files = {f"{side}/{j['name']}": paths[kept / side / j["name"]] for j in original["jars"]}
        for dep in actual["classpath"]:
            files["dependencies/" + dep["file"]] = kept / side / "test" / f"{dep['index']:03d}-{dep['file']}"
        tests, = [j for j in original["jars"] if j["role"] == "tests"]
        ordered = [f"{side}/{tests['name']}", *scope["classpath"][side]]
        require(ordered == runtime["deployments"]["attached-tests"]["classpath"][side], "unexpected classifier scope")
        for name in ordered:
            source = files[name]
            require(digest(source.read_bytes()) == runtime["sha256"][name], f"{side} staged bytes differ for {name}")
            dest = cache / name
            if not dest.exists():
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, dest)
    return cache


def archive_lookups(cache, runtime, spec, observations, task, out):
    launch = runtime["deployments"]["attached-tests"]
    entries = {q["id"]: q["args"][1] for q in spec["questions"] if q["deployment"] == "attached-tests"}
    inventories = {o["contents"]["step"]: o["contents"]["jars"] for o in task["outputs"]}
    anchor, index = next(iter(launch["providers"].items()))
    records = []
    for row in observations["deployments"]["attached-tests"]["observations"]:
        side, ident = row["side"], row["id"]
        path = launch["classpath"][side][index]
        tests, = [j for j in inventories[side] if j["role"] == "tests"]
        require(tests["sha256"] == runtime["sha256"][path], "archive provider differs from original classifier")
        entry = entries[ident]
        with ZipFile(cache / path) as jar:
            info = jar.NameToInfo.get(entry)
            member_hash = digest(jar.read(info)) if info is not None else None
        require(member_hash == tests["members"].get(entry), "archive member differs from original inventory")
        records.append({"claim": ident, "side": side, "revision": spec["revisions"][side],
                        "classifier": path, "sha256": tests["sha256"], "provider": anchor, "entry": entry,
                        "memberSha256": member_hash, "jarFileOutcome": row["outcome"], "setupReceipt": task["receipt"]})
    write(out / "archive-lookups.json", records)


def qualify(runtime, spec, plan, cache, jdk, work, out, record, observed):
    for name, expected in plan["changePlans"]["inputs"].items():
        require(digest((ROOT / name).read_bytes()) == expected, f"change-plan input changed: {name}")
    trace = runpy.run_path(str(TRACE))["trace"]
    answers = {}
    for name in plan["changePlans"]["deployments"]:
        selected = {**spec, "questions": [q for q in spec["questions"] if q["deployment"] == name]}
        trial = work / "plans" / name
        write(trial / "public/comparison.json", selected)
        shutil.copytree(PUBLIC / "caller", trial / "public/caller")
        scratch = trial / "work"
        scratch.mkdir()
        result = out / name / "change-plan/result.json"
        operation = "run the registered application change plan"
        try:
            launch = runtime["deployments"][name]
            trace(trial, cache, {**runtime, "deployments": {"pins": launch}}, jdk, out / name, scratch)
            if not result.is_file():
                stop = result.with_name("first-stop.json")
                answers[name] = {**load(stop), "receipt": str(stop.relative_to(CASE))}
                continue
            operation = "qualify caller bytecode, launch order and both readbacks against the independent JVMs"
            view = observed["deployments"][name]
            caller = {f: sha for f, sha in view["callerClasses"].items() if f != "UpgradeObservation.class"}
            require(public_comparison.jar_classes(scratch / "client.jar") == caller, "different caller bytecode")
            answers[name] = project_review.paired_claims(ROOT, result, CASE, plan,
                {"job": record["job"], "classpath": {"pins": record["classpath"][name]}},
                {"deployments": {"pins": view}}, registration=selected)
        except (ValueError, OSError, KeyError, RuntimeError) as exc:
            stop = result.with_name("qualification-stop.json")
            write(stop, {"operation": operation, "reason": str(exc)})
            answers[name] = {**load(stop), "receipt": str(stop.relative_to(CASE))}
    write(out / "change-plans.json", answers)


def main():
    pair = load(CASE / "comparison.json")
    plan = evidence.registered_plan(CASE, pair)
    handoff = load(CASE / "handoff.json")
    require(evidence.work_key(ROOT, CASE) == sys.argv[1], "job registration changed")
    job = os.environ["VERIFY_JOB_ID"]
    out = CASE / "runs" / job
    out.mkdir(parents=True, exist_ok=False)
    record = {"schema": "project-execution/v1", "job": job, "url": pair["url"], "revisions": plan["revisions"],
              "planSha256": digest((CASE / "plan.json").read_bytes()),
              "handoffSha256": digest((CASE / "handoff.json").read_bytes()), "rows": []}
    operation = "bind the original revisions, role-specific tools and controls"
    try:
        spec = load(PUBLIC / "comparison.json")
        require(plan["revisions"] == spec["revisions"] == handoff["revisions"]
                and spec["source"] == handoff["url"] == pair["url"], "wrong public comparison")
        gate = project_environment.admission(ROOT, pair, plan, handoff)
        record["roleAdmission"] = gate
        require(not gate["blocked"] and set(plan["changePlans"]["requiresRoles"]) <= gate["prepared"].keys(),
                "one or more registered environments were withheld")
        runtime = evidence.pinned_runtime(ROOT, plan)
        tasks = {t["task"]: t for t in handoff["tasks"]}
        with tempfile.TemporaryDirectory(prefix="pr551-") as tmp:
            work = Path(tmp)
            operation = "stage receipt-bound classifiers and the ordered allocator classpaths"
            cache = stage(handoff, tasks, runtime, work, out)
            jdk = Path(handoff["jdk"]["path"]).expanduser()
            os.environ.update(PUBLIC_COMPARISON_CACHE=str(cache), PUBLIC_COMPARISON_JDK=str(jdk),
                              JAVA_HOME=str(jdk), PATH=str(jdk / "bin") + os.pathsep + os.environ["PATH"])
            operation = "execute each public history in a fresh JVM"
            trial = work / "public"
            shutil.copytree(PUBLIC, trial, ignore=shutil.ignore_patterns("adapter"))
            observed = public_comparison.replay(trial, record=True, authored=True)
            write(out / "observations.json", observed)
            write(out / "runtime.json", runtime)
            record.update(observations="observations.json", jdk=gate["prepared"]["observation"]["resolved"],
                          classpath={name: {s: [{"file": p, "sha256": runtime["sha256"][p]} for p in order]
                                            for s, order in d["classpath"].items()}
                                     for name, d in runtime["deployments"].items()})
            record["rows"] = [{"claim": r["id"], "side": r["side"], "kind": "finite", "outcome": r["outcome"]}
                              for view in observed["deployments"].values() for r in view["observations"]]
            operation = "bind the JarFile readbacks to the original member inventories"
            archive_lookups(cache, runtime, spec, observed, tasks["attached-test-jar"], out)
            operation = "qualify the three registered deployments through the change-plan route"
            qualify(runtime, spec, plan, cache, jdk, work, out, record, observed)
    except Exception as exc:
        record["blocker"] = f"{operation}: {exc}"
        stop = "execution-stop.json" if (out / "first-stop.json").is_file() else "first-stop.json"
        write(out / stop, {"operation": operation, "reason": str(exc)})
        raise
    finally:
        write(out / "execution.json", record)


if __name__ == "__main__":
    main()
