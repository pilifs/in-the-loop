"""Execute a registered project plan inside a verification job, keeping new receipts and the first stop."""
from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from project_evidence import ROOT, compare_members, describe_members, digest, exhausted_unwinding, load, original_jars, pinned_runtime, route_task, scoped_runtime, staged_path, target_side, verify_public_runtime, within, work_key, write
from project_pr import Problem, folder

sys.path.insert(0, str(ROOT / "jobs"))
import archives  # noqa: E402
import classpath as scopes  # noqa: E402

sys.path.insert(0, str(ROOT / "examples/tools"))
from targets import interfaces, public_comparison, route, runtime_maven


def rebuilt_jar(path, setup, actual, fresh):
    try:
        members = archives.members(path)
    except ValueError as error:
        raise Problem(f"cannot read members of {path.name}: {error}") from error
    delta = compare_members(setup.get("members"), members)
    # A build that is not byte-reproducible gives other bytes for the same classes and resources. Where setup recorded
    # what its archive holds (its entries digest, or every entry), a rebuild with the same entries is the same build
    # at the level of its entries, and is said to be bound there. A changed class or resource is another list of
    # entries, and fails below as before (VF-097 item 14: Kafka #24440's two builds, 2026-12-02).
    if archives.bound(setup, {"sha256": actual, "members": members}) == "entries":
        return {"jar": path.name, "setupSha256": setup["sha256"], "executedSha256": actual, "level": "entries",
                "entries": archives.entries_of(members), "changedClasses": setup.get("changedClasses") or {}, "memberChanges": {}}
    if fresh is None:
        raise Problem(f"the rebuilt {path.name} differs from setup; {describe_members(delta)}")
    if fresh["sha256"] != actual or ("members" in fresh and fresh["members"] != members):
        raise Problem(f"{path.name} differs from its fresh build receipt")
    for name in sorted(set(setup["changedClasses"]) | set(fresh["changedClasses"])):
        expected = setup["changedClasses"].get(name)
        if not expected or expected != fresh["changedClasses"].get(name) or expected != members.get(name):
            raise Problem(f"{path.name} differs from the pinned changed class {name}")
    return {"jar": path.name, "setupSha256": setup["sha256"], "executedSha256": actual, "level": "fresh-build-receipt",
            "changedClasses": setup["changedClasses"], "memberChanges": delta}


def scoped(runtime, task, jars, result=None, *, dependencies=None):
    return scoped_runtime(ROOT, runtime, task, jars, result, dependencies=dependencies, worker=True)


def held_trees(task):
    """The Maven-layout trees the task's operation holds at its door: rebuilt inputs, which no bundle has."""
    path = ROOT / str(task.get("operation"))
    operation = load(path) if path.is_file() else {}
    return [Path(row["read"]).expanduser() for row in (operation.get("door") or {}).get("held") or [] if row.get("read")]


def retained_jars(handoff, task, work):
    """Reuse setup's retained built artifacts tree when mounted and every required JAR matches setup's record by
    exact bytes or entry-level digest (`archives.bound == 'entries'`). Returns None on any mismatch or absence so
    `rebuilt()` falls back to rebuilding from source."""
    raw_dir = os.environ.get("ITL_RETAINED_JARS")
    if not raw_dir:
        return None
    retained_root = Path(raw_dir)
    if not retained_root.is_dir():
        return None
    expected_tree = os.environ.get("ITL_RETAINED_JARS_DIGEST")
    if expected_tree:
        from readiness import read_digest
        if read_digest(retained_root)[0] != expected_tree:
            return None
    jars = deepcopy(original_jars(handoff, task))
    changes = []
    sources = {}
    for side, entries in jars.items():
        side_root = retained_root / side
        if not side_root.is_dir():
            return None
        for row in entries:
            try:
                source = staged_path(side_root, row, task.get("staged"))
            except Problem:
                return None
            if not source.is_file():
                return None
            actual = digest(source.read_bytes())
            if actual != row["sha256"]:
                try:
                    bound = rebuilt_jar(source, row, actual, None)
                except Problem:
                    return None
                changes.append({"side": side, **bound})
                row["sha256"] = actual
            sources[side, row["name"]] = source
    kept = work / "jars"
    for side, entries in jars.items():
        side_dest = kept / side
        side_dest.mkdir(parents=True, exist_ok=True)
        for row in entries:
            shutil.copyfile(sources[side, row["name"]], side_dest / row["name"])
        runtime_dir = retained_root / side / "runtime"
        if runtime_dir.is_dir():
            shutil.copytree(runtime_dir, side_dest / "runtime", dirs_exist_ok=True)
    return kept, jars, changes


def rebuilt(handoff, task, work, fresh=False, *, allow_retained=True, meta=None):
    if allow_retained and (reused := retained_jars(handoff, task, work)) is not None:
        if meta is not None:
            meta["retained"] = True
            meta["retainedDigest"] = os.environ.get("ITL_RETAINED_JARS_DIGEST")
        return reused
    if not os.environ.get("ITL_READINESS_VIEW"):
        from readiness import check_reads
        operation = load(ROOT / task["operation"])
        if operation.get("door") or operation.get("repositories") or operation.get("pinned"):
            raise Problem(f"run the build on its prepared inputs with --needs-readiness {task['operation']}")
        # A source-only task can rebuild the hash-locked jars in the verification job that owns the checker.
        # The source commits and JDK tree are checked again and every resulting JAR must match the setup receipt.
        check_reads(operation)
    request = load(ROOT / handoff["setup"]["request"])
    case = next(c for c in request["cases"] if c["case"] == handoff["setup"]["case"])
    build = next(t for t in case["tasks"] if t["name"] == task["task"])
    kept, out = work / "jars", work / "build"
    out.mkdir()
    env = {**os.environ, "CASE_JARS_TO": str(kept), "ITL_READINESS_OUT": str(out)}
    for step in build["steps"]:
        subprocess.run(["bash", "-eu", "-o", "pipefail", "-c", step["run"]], env=env, cwd=ROOT, check=True)
    jars = original_jars(handoff, task)
    changes = []
    for side, entries in jars.items():
        manifest = load(out / f"artifacts-{side}.json") if fresh else None
        if manifest and (manifest["revision"] != handoff["revisions"][side] or manifest["case"] != case["case"]):
            raise Problem("fresh build manifest identifies the wrong source")
        for row in entries:
            # Where the setup's build left the archive, by what the setup recorded (VF-110); it is then put at the
            # side's folder under its own name, where every reader of this job finds it.
            path, staged = kept / side / row["name"], staged_path(kept / side, row, task.get("staged"))
            if staged != path:
                if not staged.is_file():
                    raise Problem(f"the build left no {row['name']} at {staged.relative_to(kept)}, where the setup's record says its {side} archive is staged")
                shutil.copyfile(staged, path)
            elif not path.is_file():
                raise Problem(f"the build left no {row['name']} for the {side} under {side}/: the setup's record must say where its task stages it "
                              "(`jobs/setup.py staged`)")
            actual = digest(path.read_bytes())
            if actual == row["sha256"]:
                continue
            new = next((j for j in manifest["jars"] if j["name"] == row["name"]), None) if manifest else None
            changes.append({"side": side, **rebuilt_jar(path, row, actual, new)})
            row["sha256"] = actual
    return kept, jars, changes


def run_targets(plan, handoff, task, asset, out, work, result):
    example, target = load(asset / "example.json"), load(asset / "target.json")
    jdk = Path(handoff["jdk"]["path"]).expanduser().resolve()
    if not (jdk / "bin/javac").is_file():
        raise Problem("the pinned setup JDK does not contain its original compiler")
    os.environ.update(JAVA_HOME=str(jdk), TARGETS_JDK_HOME=str(jdk),
                      PATH=str(jdk / "bin") + os.pathsep + os.environ.get("PATH", ""))
    jars = original_jars(handoff, task)
    cache = runtime_maven.Cache()
    if not all(cache.path(a["sha256"]).is_file() for entries in jars.values() for a in entries):
        meta = {}
        kept, _, _ = rebuilt(handoff, task, work, allow_retained=not plan["route"].get("forceRebuild"), meta=meta)
        if meta.get("retained"):
            result["retainedArtifacts"] = {"reused": True, **({"digest": meta["retainedDigest"]} if meta.get("retainedDigest") else {})}
        os.environ["TARGETS_CACHE"] = str(work / "cache")
        runtime_maven.CACHE = work / "cache"
        for side, entries in jars.items():
            for item in entries:
                runtime_maven.Cache().store(kept / side / item["name"], item["sha256"])
    shared = {}
    for claim in plan["claims"]:
        for side, name in claim["tasks"].items():
            commit = handoff["revisions"][side]
            alias = target_side(target, side, commit)
            task_spec = next(t for t in target["tasks"] if t["id"] == name)
            if task_spec.get("revision") != alias:
                raise Problem(f"{name}: the numbered target selects another revision")
            frozen = load(asset / target["preparation"]["capturedBuilds"][alias])
            original = [a["sha256"] for a in frozen["artifacts"] if a["role"] == "original"]
            if not original or not set(original) <= {a["sha256"] for a in jars[side]}:
                raise Problem(f"{name}: selected original bytes differ from the setup receipt")
            prior = set((asset / "receipts" / name / "executions").glob("*"))
            receipt = route.run(asset, example, target, name, work / "proof", shared=shared, checker_seconds=120)
            attempts = set((asset / "receipts" / name / "executions").glob("*")) - prior
            if isinstance(receipt, interfaces.Unsupported) and not attempts:
                result["rows"].append({"claim": claim["id"], "side": side, "task": name, "kind": "open",
                                       "stage": receipt.stage, "blocker": receipt.describe()})
                continue
            if len(attempts) != 1:
                raise Problem(f"{name}: expected one new execution, found {len(attempts)}")
            execution = attempts.pop()
            saved = out / "receipts" / name
            shutil.copytree(execution, saved / "executions" / execution.name)
            row = {"claim": claim["id"], "side": side, "task": name, "execution": execution.name}
            if isinstance(receipt, interfaces.Unsupported):
                row.update(kind="open", blocker=receipt.describe())
            else:
                if receipt.attempt != execution.name:
                    raise Problem(f"{name}: receipt belongs to another execution")
                shutil.copytree((asset / receipt.path).parent, saved / execution.name)
                row.update(kind="target", receipt=f"receipts/{name}/{execution.name}/result.json")
                print(f"{asset.name}: task {name}: {receipt.status} ({receipt.execution}), receipt {row['receipt']}")
            result["rows"].append(row)


def run_public(plan, handoff, task, asset, out, work, result, *, _deployment_context=None, _finite_withheld=False):
    from targets import runtime_jdk
    manifest = pinned_runtime(ROOT, plan)
    runtime = None
    dependencies = {}
    if (asset / "runtime.json").is_file():
        runtime = scoped(manifest if manifest is not None else load(asset / "runtime.json"),
                         task, original_jars(handoff, task), result, dependencies=dependencies)
    registered = deepcopy(runtime) if manifest is not None else None
    manifests = {o["contents"].get("step") for o in task["outputs"] if "jars" in o["contents"]}
    meta = {}
    kept, jars, changes = rebuilt(handoff, task, work, plan["route"].get("attestFreshBuild", manifests == {"parent", "fix"}),
                                  allow_retained=not plan["route"].get("forceRebuild"), meta=meta)
    if meta.get("retained"):
        result["retainedArtifacts"] = {"reused": True, **({"digest": meta["retainedDigest"]} if meta.get("retainedDigest") else {})}
    if changes:
        write(out / "fresh-builds.json", changes)
        result["freshBuilds"] = "fresh-builds.json"
    case = work / "public"
    for folder_name in ("caller", "fixtures", "adapters"):
        if (asset / folder_name).is_dir():
            shutil.copytree(asset / folder_name, case / folder_name)
    case.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(asset / "comparison.json", case / "comparison.json")  # as registered: its digest names it
    comparison = load(asset / "comparison.json")
    if comparison["revisions"] != handoff["revisions"] or comparison["source"].lower() != handoff["url"]:
        raise Problem("public caller registration belongs to a different comparison")
    if not _finite_withheld and result.get("roleAdmission",{}).get("blocked"):
        eligible = set(result["roleAdmission"]["eligible"])
        comparison["questions"] = [q for q in comparison["questions"] if q["id"] in eligible]
        write(out/"selected-comparison.json", comparison)
        write(case / "comparison.json", comparison)
    jdk = Path(handoff["jdk"]["path"]).expanduser()
    release = digest((jdk / "release").read_bytes())
    if runtime is not None:
        if runtime["jdkReleaseSha256"] != release:
            raise Problem("the project caller and setup selected different JDKs")
    elif plan["route"].get("module"):
        # No list written by hand: the class path of the module the route names, from the task's receipt.
        runtime = scoped({"cache": "prepared", "jdk": jdk.name, "jdkReleaseSha256": release, "sha256": {},
                          "deployments": {"pins": {"classpath": {"receipt": {"module": plan["route"]["module"]}},
                                                   "providers": {plan["route"]["provider"]: 0}}}}, task, jars, result,
                         dependencies=dependencies)
    else:
        if any(len(rows) != 1 for rows in jars.values()):
            raise Problem("recover the original dependency order from the build task: name the module in the route (`module`) where its task kept "
                          "a runtime closure, or say `\"classpath\": {\"receipt\": {\"module\": MODULE}}` in the caller's runtime.json")
        runtime = {"cache": "prepared", "jdk": jdk.name, "jdkReleaseSha256": release, "sha256": {},
                   "deployments": {"pins": {"classpath": {s: [f"{s}/{v[0]['name']}"] for s,v in jars.items()},
                                            "providers": {plan["route"]["provider"]: 0}}}}
    cache = work / "classpath"
    bound = {}
    held = held_trees(task)
    view = Path(os.environ["ITL_READINESS_VIEW"]) if os.environ.get("ITL_READINESS_VIEW") else None
    for name, deployment in runtime["deployments"].items():
        bound[name] = {}
        for side, order in deployment["classpath"].items():
            products = {row["name"]: row["sha256"] for row in jars[side]}
            bound[name][side] = []
            for item in order:
                path = Path(item)
                if path.is_absolute() or ".." in path.parts:
                    raise Problem("invalid original classpath entry")
                dependency = dependencies.get((name, side, item))
                expected = products.get(path.name) if dependency is None else None
                if expected:
                    source = kept / side / path.name
                else:
                    expected = runtime["sha256"][item]
                    m2 = Path(os.environ["ITL_READINESS_M2"])
                    entry = dependency or {"file": item, "sha256": expected}
                    source = scopes.dependency(entry, kept / side, m2, view, held)
                    if not source:
                        raise Problem(f"prepare the runtime dependency {path.name} at its registered digest")
                if digest(source.read_bytes()) != expected:
                    raise Problem(f"the classpath bytes differ for {item}")
                dest = cache / path
                dest.parent.mkdir(parents=True, exist_ok=True)
                if dest.exists() and digest(dest.read_bytes()) != expected:
                    raise Problem("two deployments give the same classpath name different contents")
                shutil.copyfile(source, dest)
                runtime["sha256"][item] = expected
                bound[name][side].append({"file": item, "sha256": expected})
    verify_public_runtime(registered, runtime, changes)
    if _deployment_context is not None:
        _deployment_context.update(jdk=jdk, cache=cache, bound=bound, jars=jars, dependencies=dependencies, changes=changes)
    registration = out.parent.parent / "caller-target.json"
    formal = plan["route"].get("formalAttempt")
    if formal and registration.exists() and load(registration).get("schema") == "project-caller-target/v2":
        if formal["claim"] not in result.get("roleAdmission", {}).get("blocked", {}):
            run_caller_targets(registration, formal["claim"], asset, jdk, cache, bound["pins"], out, work, result)
            return
    write(case / "runtime.json", runtime)
    os.environ.update(PUBLIC_COMPARISON_CACHE=str(cache), PUBLIC_COMPARISON_JDK=str(jdk))
    if plan["route"].get("discovery"):
        from targets import project_packet, public_observation
        request = load(ROOT / handoff["setup"]["request"])
        subject = next(c for c in request["cases"] if c["case"] == handoff["setup"]["case"])
        mirror = Path(next(s["mirror"] for s in request["sources"] if s["name"] == subject["source"])).expanduser()
        pair = {"url": plan["url"], "title": plan["summary"], "before": plan["revisions"]["parent"],
                "after": plan["revisions"]["fix"]}
        order = {key: [(cache / a["file"], a["sha256"]) for a in bound["pins"][side]]
                 for key, side in (("old", "parent"), ("new", "fix"))}
        packet, inventory = project_packet.assemble(work / "packet", pair, jdk, mirror, order)
        write(out / "packet.json", packet)
        write(out / "inventory.json", inventory)
        discovered = public_observation.watch(plan["url"], work / "packet", work / "discovery")
        write(out / "discovery.json", discovered)
        result["inventory"] = "inventory.json"
    write(out / "runtime.json", runtime)
    if _finite_withheld:
        # Keep the original, nonempty comparison for validation. No caller ran or supplied observations.
        public_comparison.comparison_plan(case)
        result.update(classpath=bound, jdk=runtime_jdk.release(jdk)["JAVA_VERSION"])
        result["finiteWithheld"] = {"comparisonSha256": digest((asset / "comparison.json").read_bytes()),
                                    "runtimeSha256": digest((out / "runtime.json").read_bytes())}
    else:
        # An earlier attempt's observations stand in for new ones when everything they rest on is unchanged, by the
        # records themselves (project_reuse.py): a repair of the case's adapter alone runs no JVM readback again.
        import project_reuse
        measured, result["measurement"] = project_reuse.observed(
            ROOT, out.parent.parent, result["job"], case, out,
            project_reuse.fields(ROOT, result, handoff, release, bound, case),
            lambda: public_comparison.replay(case, record=True, authored=True),
            why_fresh=project_reuse.unbound(runtime, plan))
        result.update(classpath=bound, observations="observations.json", jdk=runtime_jdk.release(jdk)["JAVA_VERSION"])
        result["rows"] = [{"claim": row["id"], "kind": "finite", "side": row["side"], "outcome": row["outcome"]}
                          for deployment in measured["deployments"].values() for row in deployment["observations"]]
    spec = plan["route"].get("formalAttempt")
    if spec and spec["claim"] not in result.get("roleAdmission",{}).get("blocked",{}):
        import project_formal_predicate
        if project_formal_predicate.is_qualified_predicate(spec):
            project_formal_predicate.run_worker(plan, asset, jdk, cache, bound["pins"], work, out, result)
        else:
            run_native_attempt(spec, asset, jdk, cache, bound["pins"], work, out, result)


# The first strict attempt's bounds. A loop that goes round more often is named in the row with the bound that covers
# it (offered_retry), which a `project-caller-target/v2` registration then takes.
NATIVE_BOUNDS = {"unwind": 32, "maxArrayLength": 96}
# A row's blocker is the checker's reason, cut: long enough for an exhausted unwinding, the gap met past it and the
# bound to run again with.
BLOCKER_CHARS = 1600


def run_native_attempt(spec, asset, jdk, cache, pins, work, out, result, bounds=None):
    """Record the strict checker and independent JVM readbacks on each registered original classpath, at the first
    attempt's bounds (NATIVE_BOUNDS) unless BOUNDS says others: a replay at the bound an earlier receipt offered."""
    bounds = bounds or NATIVE_BOUNDS
    classes = work / "checker-caller"
    classes.mkdir()
    before = os.pathsep.join(str(cache / f["file"]) for f in pins["parent"])
    subprocess.run([jdk / "bin/javac", "-parameters", "-cp", before, "-d", classes,
                    *sorted((asset / "caller").rglob("*.java"))], check=True)
    caller_classes = public_comparison.class_digests(classes)
    for side, cp in pins.items():
        classpath = os.pathsep.join(str(cache / a["file"]) for a in cp)
        samples = []
        if replay := spec.get("replay"):
            for args in replay["inputs"]:
                measured = subprocess.run([jdk / "bin/java", "-cp", str(classes) + os.pathsep + classpath,
                                           replay["main"], *args], text=True, capture_output=True, timeout=15, check=True)
                value = measured.stdout.strip()
                if value not in ("true", "false"):
                    raise Problem("a registered boolean JVM readback returned an unexpected value")
                samples.append({"args": args, "value": value == "true"})
        invocation = [os.environ["JVMCONTRACT"], "prove", spec["entry"], "--classes", str(classes),
                      "--classpath", classpath, "--engine", "native",
                      "--gaps", "strict", "--assume", spec["assume"], "--assert", spec["assert"],
                      "--timeout", str(bounds.get("seconds", 60)), "--unwind", str(bounds["unwind"]),
                      "--max-array-length", str(bounds["maxArrayLength"]), "--json"]
        try:
            run = subprocess.run(invocation, env={**os.environ, "JAVA_HOME": str(jdk),
                       "PATH": str(jdk / "bin") + os.pathsep + os.environ["PATH"]}, capture_output=True,
                                 timeout=bounds.get("seconds", 60) + 40)
            code, stdout, stderr = run.returncode, run.stdout, run.stderr
        except subprocess.TimeoutExpired as exc:
            code, stdout, stderr = None, exc.stdout or b"", (exc.stderr or b"") + f"\nchecker wall-time limit of {bounds.get('seconds', 60) + 40} seconds".encode()
        except OSError as exc:
            code, stdout, stderr = None, b"", f"start the declared checker: {exc}".encode()
        try:
            verdicts = json.loads(stdout)
        except ValueError:
            verdicts = []
        output = f"native-{side}.json"
        write(out / output, {"argv": invocation, "exitCode": code, "verdicts": verdicts,
                             "jvmReadbacks": samples, "callerClassSha256": caller_classes,
                             "classpath": cp, "stdout": stdout.decode(errors="replace"), "stderr": stderr.decode(errors="replace")})
        first = verdicts[0] if isinstance(verdicts, list) and verdicts else {}
        blocker = (first.get("problem") or first.get("reason") or stderr.decode(errors="replace").strip()
                   or f"qualify the checker candidate {first.get('verdict', 'without a verdict')} independently")
        result["rows"].append({"claim": spec["claim"], "side": side, "kind": "open", **offered_retry(first, bounds),
                               "blocker": str(blocker)[:BLOCKER_CHARS], "receipt": f"runs/{result['job']}/{output}"})


def offered_retry(verdict, bounds=None):
    """What a strict run whose unwinding ran out adds to its row: the loops (`exhaustedUnwinding`), and, where every
    one of them has a constant trip count, the bounds a registered retry can take (`offeredBounds`: the unwind that
    covers them, the array bound as it was). The checker's reason, the row's `blocker`, begins with the same loops."""
    loops, unwind = exhausted_unwinding(verdict)
    if not loops:
        return {}
    kept = [{k: loop[k] for k in ("class", "method", "pc", "line", "unwind", "trips", "covering_unwind") if loop.get(k) is not None}
            for loop in loops]
    return {"exhaustedUnwinding": kept,
            **({"offeredBounds": {"unwind": unwind, "maxArrayLength": (bounds or NATIVE_BOUNDS)["maxArrayLength"]}} if unwind else {})}


def run_caller_targets(registration, claim, asset, jdk, cache, pins, out, work, result):
    """Run the registered caller as a standard target, using the original dependency bytes on each side."""
    request = load(registration)
    if (request["claim"] != claim or set(request["tasks"]) != {"parent", "fix"}
            or any(request[k] != result[k] for k in ("url", "revisions", "planSha256", "handoffSha256"))):
        raise Problem("the caller target belongs to another registration")
    for name, sha in request["targetInputs"].items():
        if digest(within(asset, name).read_bytes()) != sha:
            raise Problem("the registered caller target input changed: " + name)
    os.environ.update(JAVA_HOME=str(jdk), TARGETS_JDK_HOME=str(jdk), TARGETS_CACHE=str(work / "target-cache"),
                      PATH=str(jdk / "bin") + os.pathsep + os.environ["PATH"])
    runtime_maven.CACHE = work / "target-cache"
    library_cache = runtime_maven.Cache()
    target = load(asset / "target.json")
    example = {"id": load(registration.with_name("comparison.json"))["entry"]}
    result["qualificationSha256"] = digest(registration.read_bytes())
    for side, name in request["tasks"].items():
        previous = request["previousReceipts"][side]
        if (digest(within(registration.parent, previous["path"]).read_bytes()) != previous["sha256"]
                or pins[side] != previous["classpath"]):
            raise Problem(f"the {side} native receipt or its ordered original JARs changed")
        for item in pins[side]:
            library_cache.store(cache / item["file"], item["sha256"])
        receipt = route.run(asset, example, target, name, work / "target", checker_seconds=request["seconds"])
        saved = out / "receipts" / name
        if isinstance(receipt, interfaces.Unsupported):
            events = asset / "receipts" / name / "executions"
            if events.is_dir():
                shutil.copytree(events, saved / "executions")
            raise Problem(f"{side} caller target: {receipt.describe()}")
        execution = receipt.attempt
        shutil.copytree(asset / "receipts" / name / "executions" / execution, saved / "executions" / execution)
        shutil.copytree((asset / receipt.path).parent, saved / execution)
        caller = work / "target" / execution / "prepare" / side / (side + ".jar")
        classes = public_comparison.jar_classes(caller)
        if classes != previous["callerClasses"]:
            raise Problem(f"the {side} target compiled different caller bytecode")
        result["rows"].append({"claim": claim, "side": side, "task": name, "kind": "caller-target",
                               "execution": execution, "receipt": f"receipts/{name}/{execution}/result.json",
                               "callerSha256": digest(caller.read_bytes()), "callerClasses": classes})


def main(directory):
    pair = load(directory / "comparison.json")
    plan, handoff = (load(directory / f"{stem}.json") for stem in ("plan", "handoff"))
    job = os.environ.get("VERIFY_JOB_ID")
    if not job or directory != ROOT / folder(pair):
        raise Problem("run the project check as a verification job on its registered directory")
    revisions = {"parent": pair["before"], "fix": pair["after"]}
    for document in (plan, handoff):
        if document["url"] != pair["url"] or document["revisions"] != revisions:
            raise Problem("project plan and setup must both match the submitted comparison")
    if digest((ROOT / handoff["lock"]).read_bytes()) != handoff["lockSha256"]:
        raise Problem("the setup input lock has changed")
    asset = (ROOT / plan["route"]["asset"]).resolve()
    if not asset.is_relative_to(ROOT):
        raise Problem("project assets must be inside the checkout")
    task = route_task(plan, handoff)
    if task is None:
        raise Problem(f"the handoff has no task for the plan's `{plan['route'].get('setupTask')}`, by its name or by a mapping the setup recorded")
    out = directory / "runs" / job
    out.mkdir(parents=True, exist_ok=False)
    result = {"schema": "project-execution/v1", "url": pair["url"], "revisions": revisions, "job": job,
              "planSha256": digest((directory / "plan.json").read_bytes()),
              "handoffSha256": digest((directory / "handoff.json").read_bytes()), "rows": []}
    try:
        # Before anything is measured: a later step of this job is often the case's own script, and a helper it
        # imports by a name several files carry fails only once the measurements have run (jsoup #2615, 2026-12-04).
        import case_helpers
        case_helpers.refuse_ambiguous(ROOT, directory)
        import project_schedule_cover
        full_plan = deepcopy(plan)
        worker_schedules = project_schedule_cover.is_worker_execution(full_plan)
        schedule_producers = {}
        if worker_schedules:
            _, schedule_producers = project_schedule_cover.validate_worker_registration(ROOT, directory, full_plan)
        if pair.get("routingSha256"):
            from project_environment import admission
            gate = admission(ROOT, pair, full_plan, handoff, worker=True)
            result["roleAdmission"] = gate
            if not gate["eligible"]:
                raise Problem(next(iter(gate["blocked"].values()), "all registered questions are blocked"))
            plan = {**plan,"claims":[q for q in plan["claims"] if q["id"] in gate["eligible"]]}
        blocked_claims = dict(result.get("roleAdmission", {}).get("blocked", {}))
        eligible_claims = set(result.get("roleAdmission", {}).get("eligible", [q["id"] for q in full_plan["claims"]]))
        with tempfile.TemporaryDirectory(prefix="project-proof-") as tmp:
            if worker_schedules:
                deployment_context = {}
                withheld = project_schedule_cover.all_finite_withheld(schedule_producers, result.get("roleAdmission", {}))
                run_public(plan, handoff, task, asset, out, Path(tmp), result,
                           _deployment_context=deployment_context, _finite_withheld=withheld)
                project_schedule_cover.run_worker_schedules(
                    ROOT, directory, full_plan, eligible_claims, blocked_claims, handoff, deployment_context, out, result
                )
            else:
                worker = {"numbered-target": run_targets, "public-comparison": run_public}[plan["route"]["kind"]]
                worker(plan, handoff, task, asset, out, Path(tmp), result)
            for ident, reason in blocked_claims.items():
                result["rows"].extend({"claim":ident,"side":side,"kind":"open","blocker":reason} for side in revisions)
            if worker_schedules:
                project_schedule_cover.check_execution_completeness(result["rows"], schedule_producers, blocked_claims, revisions)
    except (Problem, ValueError, OSError, KeyError, subprocess.CalledProcessError) as exc:
        result["blocker"] = str(exc)
        raise
    finally:
        write(out / "execution.json", result)


if __name__ == "__main__":
    location = Path(sys.argv[1]).resolve()
    if len(sys.argv) != 3 or work_key(ROOT, location) != sys.argv[2]:
        raise SystemExit("the job's source plan, caller, worker or setup handoff has changed")
    main(location)
