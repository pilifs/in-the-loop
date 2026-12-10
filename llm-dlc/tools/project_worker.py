"""Execute a registered project plan inside a verification job, keeping new receipts and the first stop."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

from project_evidence import ROOT, compare_members, describe_members, digest, exhausted_unwinding, load, original_jars, pinned_runtime, route_task, staged_path, target_side, verify_public_runtime, within, work_key, write
from project_pr import Problem, folder

sys.path.insert(0, str(ROOT / "jobs"))
import archives  # noqa: E402

sys.path.insert(0, str(ROOT / "examples/tools"))
from targets import interfaces, public_comparison, route, runtime_maven


def rebuilt_jar(path, setup, actual, fresh):
    with zipfile.ZipFile(path) as jar:
        members = {}
        for member in jar.infolist():
            if member.filename in members:
                raise Problem(f"duplicate member in {path.name}: {member.filename}")
            with jar.open(member) as contents:
                members[member.filename] = hashlib.file_digest(contents, "sha256").hexdigest()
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


def scoped(runtime, task, jars, result=None):
    """A caller's runtime whose deployments take their class path from the task's readiness receipt, written out.

    A deployment of `runtime.json` may say `"classpath": {"receipt": {"module": MODULE}}` (or `"modules": [...]`, each
    module's own jar and scope in turn: what one leaves to its host as `provided`, another brings) in place of a list of jars
    for each side: the class path is then the module's resolved runtime scope as the receipt of the task records it
    (jobs/classpath.py): its own jar, its sibling modules' jars at the same revision, and its dependencies in the
    build's order. Anything beside that scope is declared with its reason (`without`, `replace`, `extra`) and is
    recorded with the run. Six observations of Tika #3543 threw NoClassDefFoundError over a hand-written list that
    left out a jar the sealed bundle held, and Caffeine #2010's list lacked its sibling module (2026-12-02, -03).
    A jar the task built is named by the digest of the task's own inventory, as a hand-written list names it; the
    receipt's record of the same archive must be that build, by its bytes or its entries."""
    asked = {name: d["classpath"]["receipt"] for name, d in ((runtime or {}).get("deployments") or {}).items()
             if isinstance(d.get("classpath"), dict) and "receipt" in d["classpath"]}
    if not asked:
        return runtime
    import classpath as scopes
    runtime = json.loads(json.dumps(runtime))
    try:
        receipt = scopes.receipt_at(str(ROOT / task["receipt"]) if (ROOT / str(task.get("receipt"))).is_file() else task["receiptKey"])
        for name, spec in asked.items():
            document = scopes.written(receipt, spec.get("modules") or spec["module"], without=[tuple(x) for x in spec.get("without") or []],
                                      replace=[tuple(x) for x in spec.get("replace") or []], extra=[tuple(x) for x in spec.get("extra") or []])
            for side, rows in document["sides"].items():
                products = {row["name"]: row for row in jars[side]}
                for row in rows:
                    if row["kind"] in ("own", "sibling"):
                        mine = products.get(Path(row["file"]).name)
                        if mine is None or archives.bound(row, mine) is None:
                            raise Problem(f"the task's inventory of the {side} does not hold {row['file']} as its receipt records it")
                    elif runtime["sha256"].setdefault(row["file"], row["sha256"]) != row["sha256"]:
                        raise Problem(f"the runtime names {row['file']} by another digest than the receipt's scope")
            runtime["deployments"][name]["classpath"] = document["classpath"]
            if result is not None:
                result.setdefault("classpathFrom", {})[name] = {"receipt": document["receipt"], "module": document["module"],
                                                                **({"modules": document["modules"]} if document.get("modules") else {}), "exceptions": document["exceptions"]}
    except scopes.Problem as e:
        raise Problem(str(e)) from None
    return runtime


def held_trees(task):
    """The Maven-layout trees the task's operation holds at its door: rebuilt inputs, which no bundle has."""
    path = ROOT / str(task.get("operation"))
    operation = load(path) if path.is_file() else {}
    return [Path(row["read"]).expanduser() for row in (operation.get("door") or {}).get("held") or [] if row.get("read")]


def rebuilt(handoff, task, work, fresh=False):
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
        kept, _, _ = rebuilt(handoff, task, work)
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


def run_public(plan, handoff, task, asset, out, work, result):
    from targets import runtime_jdk
    registered = scoped(pinned_runtime(ROOT, plan), task, original_jars(handoff, task))
    manifests = {o["contents"].get("step") for o in task["outputs"] if "jars" in o["contents"]}
    kept, jars, changes = rebuilt(handoff, task, work, plan["route"].get("attestFreshBuild", manifests == {"parent", "fix"}))
    if changes:
        write(out / "fresh-builds.json", changes)
        result["freshBuilds"] = "fresh-builds.json"
    case = work / "public"
    for folder_name in ("caller", "fixtures", "adapters"):
        if (asset / folder_name).is_dir():
            shutil.copytree(asset / folder_name, case / folder_name)
    comparison = load(asset / "comparison.json")
    if comparison["revisions"] != handoff["revisions"] or comparison["source"].lower() != handoff["url"]:
        raise Problem("public caller registration belongs to a different comparison")
    if result.get("roleAdmission",{}).get("blocked"):
        eligible = set(result["roleAdmission"]["eligible"])
        comparison["questions"] = [q for q in comparison["questions"] if q["id"] in eligible]
        write(out/"selected-comparison.json", comparison)
    write(case / "comparison.json", comparison)
    jdk = Path(handoff["jdk"]["path"]).expanduser()
    release = digest((jdk / "release").read_bytes())
    if (asset / "runtime.json").exists():
        runtime = scoped(load(asset / "runtime.json"), task, jars, result)
        if runtime["jdkReleaseSha256"] != release:
            raise Problem("the project caller and setup selected different JDKs")
    elif plan["route"].get("module"):
        # No list written by hand: the class path of the module the route names, from the task's receipt.
        runtime = scoped({"cache": "prepared", "jdk": jdk.name, "jdkReleaseSha256": release, "sha256": {},
                          "deployments": {"pins": {"classpath": {"receipt": {"module": plan["route"]["module"]}},
                                                   "providers": {plan["route"]["provider"]: 0}}}}, task, jars, result)
    else:
        if any(len(rows) != 1 for rows in jars.values()):
            raise Problem("recover the original dependency order from the build task: name the module in the route (`module`) where its task kept "
                          "a runtime closure, or say `\"classpath\": {\"receipt\": {\"module\": MODULE}}` in the caller's runtime.json")
        runtime = {"cache": "prepared", "jdk": jdk.name, "jdkReleaseSha256": release, "sha256": {},
                   "deployments": {"pins": {"classpath": {s: [f"{s}/{v[0]['name']}"] for s,v in jars.items()},
                                            "providers": {plan["route"]["provider"]: 0}}}}
    cache = work / "classpath"
    bound = {}
    for name, deployment in runtime["deployments"].items():
        bound[name] = {}
        for side, order in deployment["classpath"].items():
            products = {row["name"]: row["sha256"] for row in jars[side]}
            bound[name][side] = []
            for item in order:
                path = Path(item)
                if path.is_absolute() or ".." in path.parts:
                    raise Problem("invalid original classpath entry")
                expected = products.get(path.name)
                if expected:
                    source = kept / side / path.name
                else:
                    expected = runtime["sha256"][item]
                    m2 = Path(os.environ["ITL_READINESS_M2"])
                    retained = kept / side / "runtime" / path.name
                    source = retained if retained.is_file() and digest(retained.read_bytes()) == expected else next(
                        (p for p in m2.rglob(path.name) if digest(p.read_bytes()) == expected), None)
                    if not source:
                        # A rebuilt input is no file of the bundle: the receipt's scope records it with no place there
                        # ("bundle": null), and the build read it at its door from a tree the operation holds and lists
                        # under `reads` with its digest. The entry is still taken by its registered digest alone.
                        source = next((p for tree in held_trees(task) for p in sorted(tree.rglob(path.name))
                                       if p.is_file() and digest(p.read_bytes()) == expected), None)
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
                             "jvmReadbacks": samples, "callerClassSha256": {p.name: digest(p.read_bytes()) for p in classes.rglob("*.class")},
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
        with zipfile.ZipFile(caller) as jar:
            classes = {n: digest(jar.read(n)) for n in jar.namelist() if n.endswith(".class")}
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
        if pair.get("routingSha256"):
            from project_environment import admission
            gate = admission(ROOT, pair, plan, handoff)
            result["roleAdmission"] = gate
            if not gate["eligible"]:
                raise Problem(next(iter(gate["blocked"].values()), "all registered questions are blocked"))
            plan = {**plan,"claims":[q for q in plan["claims"] if q["id"] in gate["eligible"]]}
        with tempfile.TemporaryDirectory(prefix="project-proof-") as tmp:
            worker = {"numbered-target": run_targets, "public-comparison": run_public}[plan["route"]["kind"]]
            worker(plan, handoff, task, asset, out, Path(tmp), result)
            for ident, reason in result.get("roleAdmission",{}).get("blocked",{}).items():
                result["rows"].extend({"claim":ident,"side":side,"kind":"open","blocker":reason} for side in revisions)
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
