"""Replay the consumer that setup installed, on both of its Maven profile settings."""
import base64
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

CASE = Path(__file__).resolve().parents[2]
PUBLIC = CASE / "public"
ROOT = Path.cwd()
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


def effective_dependencies(path):
    ns = {"m": "http://maven.apache.org/POM/4.0.0"}
    return [{k: dep.findtext("m:" + k, namespaces=ns) for k in ("groupId", "artifactId", "version", "scope", "optional")}
            for dep in ElementTree.parse(path).findall("m:dependencies/m:dependency", ns)
            if dep.findtext("m:artifactId", namespaces=ns) in ("commons-lang3", "commons-io")]


def stage(plan, handoff, task, runtime, spec, work, out):
    receipt = load(ROOT / task["receipt"])
    description = receipt["operation"]["describes"]
    require(os.environ["ITL_READINESS_KEY"] == task["receiptKey"] == receipt["key"] and
            description["revisions"] == plan["revisions"] == handoff["revisions"], "wrong readiness view or pins")
    for field in ("step", "consumer"):
        require(digest((ROOT / description[field]).read_bytes()) == description[field + "Sha256"],
                f"the registered {field} differs from setup")
    collector = evidence.JobOutput(ROOT, task["job"])
    require(digest(collector.raw) == task["jobReceiptSha256"], "the task collector receipt changed")
    seal = {r["path"]: r["sha256"] for r in receipt["offline"]["outputs"]}
    jars, build, cache = work / "jars", work / "build", work / "classpath"
    env = {**os.environ, "CASE_JARS_TO": str(jars), "ITL_READINESS_OUT": str(build)}
    for step in receipt["operation"]["task"]["steps"]:
        subprocess.run(["bash", "-eu", "-o", "pipefail", "-c", step["run"]], env=env, check=True)

    bound = {name: {} for name in runtime["deployments"]}
    jar_bindings, graphs, inputs = {}, {}, {}
    for side, revision in plan["revisions"].items():
        installed = load(build / f"imaging-{side}.json")
        inventory = next(o["contents"] for o in task["outputs"] if o["contents"]["step"] == side)
        main, = inventory["jars"]
        require(installed["door"] and installed["revision"] == revision and
                installed["tree"] == load(CASE / "routing.json")["trees"][side] and
                installed["jdk"]["releaseSha256"] == runtime["jdkReleaseSha256"] and
                all(r["exit"] == 0 for r in installed["runs"]), f"{side} build differs from the prepared pin")
        require(installed["installed"]["jarIsPackaged"] and installed["installed"]["pomIsPinPom"] and
                digest((jars / side / "main" / main["name"]).read_bytes()) == main["sha256"] and
                digest((jars / side / "main" / Path(main["name"]).with_suffix(".pom")).read_bytes()) ==
                inventory["installedPom"]["sha256"], f"{side} installed POM or main JAR differs from setup")
        model = build / f"effective-pom-{side}.xml"
        inputs[side] = {k: installed[k] for k in ("revision", "tree", "maven", "jdk", "installed", "consumerPomSha256")}
        inputs[side].update(effectivePomSha256=digest(model.read_bytes()), effectiveDependencies=effective_dependencies(model),
                            preparedEffectivePomSha256=seal[model.name], deployments={})
        for view, deployment in runtime["deployments"].items():
            label = f"{side}-{view}"
            name = f"consumer-{label}.json"
            saved = next(p for p in collector.outputs if Path(p).name == name)
            earlier = json.loads(collector.output(saved))
            fresh = load(build / name)
            # The raw plugin output contains the private repository's per-run absolute path.
            fields = ("entries", "tree", "flags", "setting", "goal", "argument", "consumerPomSha256")
            require(all(fresh[k] == earlier[k] for k in fields) and fresh["setting"] == view and
                    fresh["consumerPomSha256"] == description["consumerSha256"], f"{label} differs from the setup collector")
            path, tree, profiles = (build / f"{prefix}-{label}.txt" for prefix in ("classpath", "tree", "consumer-profiles"))
            for f in (path, tree, profiles):
                require(digest(f.read_bytes()) == seal[f.name], f"{f.name} differs from offline setup")
            active = [line.split()[1] for line in profiles.read_text().splitlines() if line.strip().startswith("- ")]
            expected_profiles = ["manage-lang"] if view == "managed" else []
            require(active == expected_profiles and fresh["flags"] == ["-P" + p for p in expected_profiles],
                    f"{label} consumer profile activation differs")
            entries = fresh["entries"]
            require(path.read_text().strip().split(os.pathsep) == [e["path"] for e in entries] and
                    tree.read_text().splitlines() == fresh["tree"] and entries[0]["sha256"] == main["sha256"],
                    f"{label} classpath, tree or SNAPSHOT differs")
            selected = []
            for line in fresh["tree"][1:]:
                group, artifact, kind, version, scope = line.split()[-1].split(":")
                require(kind == "jar" and scope in ("compile", "runtime"), f"unexpected runtime edge {line}")
                selected.append(f"{group}:{artifact}:{version}")
            order = deployment["classpath"][side]
            require(len(entries) == len(order) and sorted(selected) == sorted(e["coordinates"] for e in entries),
                    f"{label} tree and ordered artifacts disagree")
            fingerprint = digest(",".join(e["sha256"] for e in entries).encode("ascii"))
            require(graphs.setdefault(fingerprint, ",".join(selected)) == ",".join(selected), "ambiguous tree for classpath")
            bound[view][side] = []
            for i, (row, item) in enumerate(zip(entries, order, strict=True)):
                source = jars / side / view / f"{i:03d}-{row['file']}"
                sha = row["sha256"]
                require(i == row["index"] and item == f"{side}/{view}/{row['file']}" and
                        digest(source.read_bytes()) == runtime["sha256"][item] == sha, f"{label} entry {i} differs")
                require(jar_bindings.setdefault(sha, row["coordinates"]) == row["coordinates"], "ambiguous JAR identity")
                target = cache / item
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
                bound[view][side].append({"file": item, "sha256": sha})
            inputs[side]["deployments"][view] = {**{k: fresh[k] for k in fields}, "activeProfiles": active,
                "setupCollectorSha256": collector.outputs[saved]["sha256"], "classpathSha256": seal[path.name],
                "treeSha256": seal[tree.name], "profilesSha256": seal[profiles.name]}
    args = ["jar:" + sha + "=" + gav for sha, gav in sorted(jar_bindings.items())]
    args += ["graph:" + key + "=" + gavs for key, gavs in sorted(graphs.items())]
    require(all(q["args"][2:] == args for q in spec["questions"]), "caller bindings differ from the live Maven graphs")
    write(out / "maven-inputs.json", inputs)
    return cache, bound


def capture(cache, runtime, spec, measured, jdk, work, out):
    """Repeat each observation and retain the input URLs, resource sequence and defining code source."""
    classes = work / "capture-classes"
    public.compile_java(jdk, "", classes, [upgrade_replay.LAUNCHER, PUBLIC / "caller/PublicCaller.java"], ["-parameters"])
    records = []
    for q in spec["questions"]:
        view = q["deployment"]
        observed = measured["deployments"][view]
        require(public.class_digests(classes) == observed["callerClasses"], "different caller bytecode in provider readback")
        for side, order in runtime["deployments"][view]["classpath"].items():
            jars = [cache / item for item in order]
            trial = work / "captures" / q["id"] / side
            trial.mkdir(parents=True)
            origins = {name: jars[i] for name, i in runtime["deployments"][view]["providers"].items()}
            result = public.observe(jdk, os.pathsep.join(map(str, [classes, *jars])), trial, "PublicCaller",
                                    q["args"], origins, label=f"{side} {q['id']}", expected={"stdoutBytes": ""})
            lines = base64.b64decode(result.pop("stdoutBytes")).decode().splitlines()
            previous = next(r for r in observed["observations"] if r["id"] == q["id"] and r["side"] == side)
            require(previous["outcome"] == result, "repeat with provider readback differs")
            urls, lookups = [], {}
            for line in lines:
                event, name, *rest = line.split("\t")
                if event == "input":
                    urls.append({"url": name, "sha256": rest[0]})
                    continue
                lookup = lookups.setdefault(name, {"resources": []})
                if event == "resolved":
                    lookup["selected"], = rest
                else:
                    url, sha, gav = rest
                    item = {"url": url, "sha256": sha, "coordinate": gav}
                    if event == "resource":
                        lookup["resources"].append(item)
                    elif event == "defined":
                        lookup["codeSource"] = item
                    else:
                        raise ValueError("unknown provider event " + event)
            require([Path(unquote(urlsplit(r["url"]).path)) for r in urls] == jars and
                    [r["sha256"] for r in urls] == [runtime["sha256"][item] for item in order],
                    "isolated loader inputs differ from the Maven classpath")
            records.append({"id": q["id"], "side": side, "deployment": view, "input": q["args"][:2],
                            "loaderUrls": urls, "lookups": lookups, "outcome": result})
    write(out / "provider-readbacks.json", records)


def qualify(plan, spec, runtime, bound, measured, cache, jdk, work, out, job):
    registration = plan["changePlans"]
    for path, sha in registration["inputs"].items():
        require(digest((ROOT / path).read_bytes()) == sha, f"change-plan input differs: {path}")
    trace = runpy.run_path(str(ROOT / "verification/experiments/java-pr-fast-follow/measure.py"))["trace"]
    answers = {}
    for view in registration["deployments"]:
        launch = runtime["deployments"][view]
        selected = {**spec, "questions": [q for q in spec["questions"] if q["deployment"] == view]}
        folder = work / "change-plans" / view
        write(folder / "public/comparison.json", selected)
        shutil.copytree(PUBLIC / "caller", folder / "public/caller")
        scratch = folder / "work"
        scratch.mkdir()
        first = "run the registered application change plan on " + view
        result = out / view / "change-plan/result.json"
        try:
            # The baseline operand is the upgraded Lang JAR. Management keeps Lang fixed, so track Imaging there.
            prefix, binary = (("commons-lang3-", "org.apache.commons.lang3.StringUtils") if view == "baseline" else
                              ("commons-imaging-", "org.apache.commons.imaging.Imaging"))
            positions = [[i for i, item in enumerate(order) if Path(item).name.startswith(prefix)]
                         for order in launch["classpath"].values()]
            require(len(positions[0]) == 1 and positions[0] == positions[1], f"ambiguous {view} change-plan operand")
            operand = {**launch, "providers": {binary: positions[0][0]}}
            trace(folder, cache, {**runtime, "deployments": {"pins": operand}}, jdk, out / view, scratch)
            if not result.is_file():
                stop = result.with_name("first-stop.json")
                answers[view] = {**load(stop), "receipt": str(stop.relative_to(CASE))}
                continue
            first = "bind the change-plan caller bytes and both readbacks to the independent JVMs"
            measured_view = measured["deployments"][view]
            classes = {n: sha for n, sha in measured_view["callerClasses"].items() if n != "UpgradeObservation.class"}
            require(public.jar_classes(scratch / "client.jar") == classes, "change-plan caller bytecode differs")
            answers[view] = project_review.paired_claims(ROOT, result, CASE, plan,
                {"job": job, "classpath": {"pins": bound[view]}}, {"deployments": {"pins": measured_view}}, selected)
        except (ValueError, OSError, KeyError, subprocess.SubprocessError) as exc:
            stop = result.with_name("qualification-stop.json")
            write(stop, {"operation": first, "reason": str(exc)})
            answers[view] = {**load(stop), "receipt": str(stop.relative_to(CASE))}
    write(out / "change-plans.json", answers)


def main():
    pair = load(CASE / "comparison.json")
    plan = evidence.registered_plan(CASE, pair)
    handoff = load(CASE / "handoff.json")
    require(evidence.work_key(ROOT, CASE) == sys.argv[1] and
            digest((ROOT / handoff["lock"]).read_bytes()) == handoff["lockSha256"], "work key or input lock changed")
    task = next(t for t in handoff["tasks"] if t["task"] == plan["route"]["setupTask"])
    job = os.environ["VERIFY_JOB_ID"]
    out = CASE / "runs" / job
    out.mkdir(parents=True, exist_ok=False)
    record = {"schema": "project-execution/v1", "url": pair["url"], "revisions": plan["revisions"], "job": job,
              "planSha256": digest((CASE / "plan.json").read_bytes()), "handoffSha256": digest((CASE / "handoff.json").read_bytes()), "rows": []}
    operation = "admit the five original questions and their toolchains"
    try:
        gate = project_environment.admission(ROOT, pair, plan, handoff)
        record["roleAdmission"] = gate
        require(not gate["blocked"] and set(plan["changePlans"]["requiresRoles"]) <= gate["prepared"].keys(),
                "a question or required environment was withheld")
        runtime, spec = evidence.pinned_runtime(ROOT, plan), load(PUBLIC / "comparison.json")
        jdk = Path(handoff["jdk"]["path"]).expanduser()
        with tempfile.TemporaryDirectory(prefix="imaging-558-") as tmp:
            work = Path(tmp)
            operation = "reproduce the two Maven installations and both downstream graphs behind the closed door"
            cache, bound = stage(plan, handoff, task, runtime, spec, work, out)
            os.environ.update(PUBLIC_COMPARISON_CACHE=str(cache), PUBLIC_COMPARISON_JDK=str(jdk), JAVA_HOME=str(jdk),
                              PATH=str(jdk / "bin") + os.pathsep + os.environ["PATH"])
            trial = work / "public"
            shutil.copytree(PUBLIC, trial, ignore=shutil.ignore_patterns("adapter"))
            operation = "measure the five histories on their original JVM classpaths"
            measured = public.replay(trial, record=True, authored=True)
            write(out / "runtime.json", runtime)
            write(out / "observations.json", measured)
            record.update(classpath=bound, observations="observations.json", jdk=gate["prepared"]["observation"]["resolved"]["version"])
            record["rows"] = [{"claim": r["id"], "kind": "finite", "side": r["side"], "outcome": r["outcome"]}
                              for deployment in measured["deployments"].values() for r in deployment["observations"]]
            operation = "read back the ordered class resources and defining JARs"
            capture(cache, runtime, spec, measured, jdk, work, out)
            operation = "check the named deployment pairs with the application change plan"
            qualify(plan, spec, runtime, bound, measured, cache, jdk, work, out, job)
    except Exception as exc:
        record["blocker"] = f"{operation}: {exc}"
        write(out / "first-stop.json", {"operation": operation, "reason": str(exc)})
        raise
    finally:
        write(out / "execution.json", record)


if __name__ == "__main__":
    main()
