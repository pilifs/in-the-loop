"""Run #742's named Maven scopes through the public JVM and application change-plan workers."""
import base64
import json
import runpy
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

CASE = Path(__file__).resolve().parents[2]
PUBLIC = CASE / "public"
ROOT = Path.cwd()
FOLLOW = ROOT / "verification/experiments/java-pr-fast-follow"
sys.path[:0] = [str(ROOT / "llm-dlc/tools"), str(ROOT / "examples/tools")]
import project_environment
import project_evidence as evidence
import project_review
from targets import public_comparison as public
from targets import upgrade_replay

load, write, digest = evidence.load, evidence.write, evidence.digest


def require(condition, message):
    if not condition:
        raise ValueError(message)


def originals(handoff, task, runtime, work, out):
    """Reopen the unchanged setup behind its closed door and check fresh Maven outputs against the collector."""
    receipt = load(ROOT / task["receipt"])
    op = receipt["operation"]
    require(os.environ.get("ITL_READINESS_KEY") == receipt["key"] == task["receiptKey"]
            and op["describes"]["revisions"] == handoff["revisions"], "different readiness view or pins")
    require(digest((ROOT / op["describes"]["step"]).read_bytes()) == op["describes"]["stepSha256"],
            "setup script differs from the readiness operation")
    collector = evidence.JobOutput(ROOT, task["job"])
    require(digest(collector.raw) == task["jobReceiptSha256"], "setup collector receipt changed")
    kept, build, cache = work / "jars", work / "build", work / "classpath"
    env = {**os.environ, "CASE_JARS_TO": str(kept), "ITL_READINESS_OUT": str(build)}
    for step in op["task"]["steps"]:
        subprocess.run(["bash", "-eu", "-o", "pipefail", "-c", step["run"]], env=env, check=True)

    artifacts = evidence.original_jars(handoff, task)
    sealed = {row["path"]: row["sha256"] for row in receipt["offline"]["outputs"]}
    inputs = {}
    bound = {name: {} for name in runtime["deployments"]}
    for side, revision in handoff["revisions"].items():
        output = next(p for p in collector.outputs if Path(p).name == f"scope-{side}.json")
        registered = json.loads(collector.output(output))
        fresh = load(build / f"scope-{side}.json")
        require(fresh["revision"] == revision and registered["revision"] == revision and fresh["door"],
                f"{side} Maven runs must use the registered pin and closed repository door")
        for field in ("case", "tree", "jdk", "maven", "mainJar"):
            require(fresh[field] == registered[field], f"{side} {field} differs from the prepared build")
        require(all(run["exit"] == 0 for run in fresh["runs"]), f"{side} Maven operation failed")
        require(fresh["jdk"]["releaseSha256"] == runtime["jdkReleaseSha256"], "JDK release mismatch")
        main, = artifacts[side]
        name = main["name"]
        main_path = f"{side}/main/{name}"
        files = {main_path: kept / main_path}
        model_path = build / f"effective-pom-{side}.xml"
        profiles = build / f"active-profiles-{side}.txt"
        model = ElementTree.parse(model_path)
        ns = {"m": "http://maven.apache.org/POM/4.0.0"}
        dependencies = [{field: dep.findtext(f"m:{field}", namespaces=ns)
                         for field in ("groupId", "artifactId", "version", "scope", "optional")}
                        for dep in model.findall("m:dependencies/m:dependency", ns)
                        if dep.findtext("m:artifactId", namespaces=ns) in ("commons-lang3", "commons-codec")]
        inputs[side] = {"revision": revision, "tree": fresh["tree"], "setupScopeSha256": collector.outputs[output]["sha256"],
                        "jdk": fresh["jdk"], "maven": fresh["maven"], "mainJar": fresh["mainJar"],
                        "effectivePomSha256": digest(model_path.read_bytes()), "effectiveDependencies": dependencies,
                        "activeProfiles": profiles.read_text(), "activeProfilesSha256": digest(profiles.read_bytes()),
                        "scopes": {}}
        for deployment, launch in runtime["deployments"].items():
            ordered = [main_path]
            if deployment != "main-jar":
                scope = fresh["scopes"][deployment]
                earlier = registered["scopes"][deployment]
                require(all(scope[k] == earlier[k] for k in ("entries", "goal", "argument")),
                        f"{side}/{deployment} dependency identities or order differ from setup")
                emitted = build / f"classpath-{side}-{deployment}.txt"
                require(digest(emitted.read_bytes()) == sealed[emitted.name], "Maven classpath differs from the offline receipt")
                cp = emitted.read_text().strip().split(os.pathsep)
                require(cp == [r["path"] for r in scope["entries"]], "inventory differs from Maven's emitted order")
                for i, row in enumerate(scope["entries"]):
                    require(i == row["index"], "scope rows out of order")
                    item = f"{side}/{deployment}/{row['file']}"
                    require(runtime["sha256"][item] == row["sha256"], "registered dependency digest mismatch")
                    files[item] = kept / side / deployment / f"{i:03d}-{row['file']}"
                    ordered.append(item)
                inputs[side]["scopes"][deployment] = scope
            require(ordered == launch["classpath"][side], f"{side}/{deployment} launch differs from query")
            bound[deployment][side] = [{"file": item, "sha256": runtime["sha256"][item]} for item in ordered]
        require(runtime["sha256"][main_path] == main["sha256"], "unclassified main JAR differs from setup")
        for item, source in files.items():
            require(digest(source.read_bytes()) == runtime["sha256"][item], f"staged bytes differ for {item}")
            dest = cache / item
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, dest)
    write(out / "maven-inputs.json", inputs)
    return cache, bound


def capture_urls(cache, runtime, spec, measured, jdk, work, out):
    """Repeat the readbacks with stdout captured. Keep the actual lookup URLs, code sources and hashes."""
    classes = work / "capture-classes"
    public.compile_java(jdk, "", classes, [upgrade_replay.LAUNCHER, *(PUBLIC / "caller").glob("*.java")], ["-parameters"])
    captures = []
    for q in spec["questions"]:
        view = q["deployment"]
        deploy = runtime["deployments"][view]
        measured_view = measured["deployments"][view]
        require(public.class_digests(classes) == measured_view["callerClasses"], "URL readback uses different bytecode")
        for side, names in deploy["classpath"].items():
            jars = [cache / name for name in names]
            trial = work / "readback" / q["id"] / side
            trial.mkdir(parents=True)
            actual = public.observe(jdk, os.pathsep.join(map(str, [classes, *jars])), trial, "PublicCaller", q["args"],
                                    {cls: jars[i] for cls, i in deploy["providers"].items()},
                                    label=f"{side} {q['id']} URLs", expected={"stdoutBytes": ""})
            lines = base64.b64decode(actual.pop("stdoutBytes")).decode().splitlines()
            previous = next(r for r in measured_view["observations"] if r["id"] == q["id"] and r["side"] == side)
            require(actual == previous["outcome"], f"{side} {q['id']} fresh observation differs")
            roots, lookups = [], {}
            for line in lines:
                event, *fields = line.split("\t")
                if event == "input":
                    roots.append(fields[0])
                    continue
                name, *values = fields
                lookup = lookups.setdefault(name, {"resources": []})
                if event == "missing":
                    lookup["exception"], = values
                else:
                    url, sha, coordinate = values
                    item = {"url": url, "sha256": sha, "coordinate": coordinate}
                    if event == "resource":
                        lookup["resources"].append(item)
                    elif event == "defined":
                        lookup["codeSource"] = item
                    else:
                        raise ValueError("unknown caller readback " + event)
            paths = [Path(unquote(urlsplit(url).path)) for url in roots]
            require(paths == (jars if view == "main-jar" else jars[1:]), "wrong isolated loader URL sequence")
            captures.append({"id": q["id"], "side": side, "deployment": view, "loaderUrls": roots,
                             "lookups": lookups, "outcome": actual})
    write(out / "provider-urls.json", captures)


def change_plans(cache, runtime, spec, plan, measured, bound, job, jdk, work, out):
    """The change-plan command takes one launch pair. Keep each named view's graph, observations and receipts."""
    registration = plan["changePlans"]
    require(registration["deployments"] == list(runtime["deployments"]), "change-plan deployments differ")
    for name, sha in registration["inputs"].items():
        require(digest((ROOT / name).read_bytes()) == sha, f"change-plan input differs: {name}")
    trace = runpy.run_path(str(FOLLOW / "measure.py"))["trace"]
    paired = {}
    for view, launch in runtime["deployments"].items():
        folder = work / "change-plans" / view
        questions = [q for q in spec["questions"] if q["deployment"] == view]
        selected = {**spec, "questions": questions}
        write(folder / "public/comparison.json", selected)
        shutil.copytree(PUBLIC / "caller", folder / "public/caller")
        scratch = folder / "work"
        scratch.mkdir()
        # The tracer uses the Lang JAR as the changed operand for the test lookup. The main JAR supplies
        # the unchanged launcher anchor on the runtime-negative and main-JAR trials.
        operand = launch
        if view == "test":
            positions = [next(i for i, path in enumerate(names) if Path(path).name.startswith("commons-lang3-"))
                         for names in launch["classpath"].values()]
            require(len(set(positions)) == 1, "Lang moved to a different index across the two views")
            operand = {**launch, "providers": {"org.apache.commons.lang3.tuple.Pair": positions[0]}}
        result = out / view / "change-plan/result.json"
        operation = "run the registered application change plan"
        try:
            trace(folder, cache, {**runtime, "deployments": {"pins": operand}}, jdk, out / view, scratch)
            if not result.exists():
                failure = load(result.with_name("first-stop.json"))
                paired[view] = {**failure, "receipt": str(result.with_name("first-stop.json").relative_to(CASE))}
                continue
            operation = "check the change-plan result against this view's original JVM readbacks"
            classes = measured["deployments"][view]["callerClasses"]
            expected_classes = {n: sha for n, sha in classes.items() if n != "UpgradeObservation.class"}
            require(public.jar_classes(scratch / "client.jar") == expected_classes,
                    "change-plan caller bytecode differs from the independent JVM caller")
            # The shared pair verifier calls its one selected launch "pins".
            answers = project_review.paired_claims(ROOT, result, CASE, plan,
                {"job": job, "classpath": {"pins": bound[view]}},
                {"deployments": {"pins": measured["deployments"][view]}}, registration=selected)
            paired[view] = answers
        except (OSError, KeyError, ValueError, subprocess.SubprocessError) as exc:
            stop = result.with_name("qualification-stop.json")
            write(stop, {"operation": operation, "reason": str(exc)})
            paired[view] = {"operation": operation, "receipt": str(stop.relative_to(CASE))}
    write(out / "change-plans.json", paired)


def main():
    pair = load(CASE / "comparison.json")
    plan = evidence.registered_plan(CASE, pair)
    handoff = load(CASE / "handoff.json")
    task = next(row for row in handoff["tasks"] if row["task"] == plan["route"]["setupTask"])
    require(evidence.work_key(ROOT, CASE) == sys.argv[1], "registered caller, worker or setup changed")
    job = os.environ["VERIFY_JOB_ID"]
    out = CASE / "runs" / job
    out.mkdir(parents=True, exist_ok=False)
    record = {"schema": "project-execution/v1", "url": pair["url"], "revisions": plan["revisions"],
              "job": job, "planSha256": digest((CASE / "plan.json").read_bytes()),
              "handoffSha256": digest((CASE / "handoff.json").read_bytes()), "rows": []}
    operation = "bind both role environments to the original setup and routing"
    try:
        gate = project_environment.admission(ROOT, pair, plan, handoff)
        record["roleAdmission"] = gate
        require(not gate["blocked"] and set(gate["eligible"]) == {q["id"] for q in plan["claims"]},
                "role admission withheld a registered question")
        require(all(role in gate["prepared"] for role in plan["changePlans"]["requiresRoles"]),
                "the change-plan role environments were withheld")
        runtime = evidence.pinned_runtime(ROOT, plan)
        spec = load(PUBLIC / "comparison.json")
        with tempfile.TemporaryDirectory(prefix="pr742-") as tmp:
            work = Path(tmp)
            operation = "rebuild and bind the exact Maven scopes and main JARs"
            cache, bound = originals(handoff, task, runtime, work, out)
            jdk = Path(handoff["jdk"]["path"]).expanduser()
            os.environ.update(PUBLIC_COMPARISON_CACHE=str(cache), PUBLIC_COMPARISON_JDK=str(jdk),
                              JAVA_HOME=str(jdk), PATH=str(jdk / "bin") + os.pathsep + os.environ["PATH"])
            operation = "run the four registered caller histories on their named deployments"
            trial = work / "public"
            shutil.copytree(PUBLIC, trial, ignore=shutil.ignore_patterns("adapter"))
            measured = public.replay(trial, record=True, authored=True)
            write(out / "observations.json", measured)
            write(out / "runtime.json", runtime)
            record.update(classpath=bound, observations="observations.json", jdk=gate["prepared"]["observation"]["resolved"]["version"])
            record["rows"] = [{"claim": r["id"], "kind": "finite", "side": r["side"], "outcome": r["outcome"]}
                              for view in measured["deployments"].values() for r in view["observations"]]
            operation = "repeat the lookups and capture their ordered resource URLs and defining JARs"
            capture_urls(cache, runtime, spec, measured, jdk, work, out)
            operation = "qualify each named deployment through the application change plan"
            change_plans(cache, runtime, spec, plan, measured, bound, job, jdk, work, out)
    except Exception as exc:
        record["blocker"] = f"{operation}: {exc}"
        write(out / "first-stop.json", {"operation": operation, "reason": str(exc)})
        raise
    finally:
        write(out / "execution.json", record)


if __name__ == "__main__":
    main()
