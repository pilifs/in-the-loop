"""Observe template EOF and form membership on the retained setup JARs, then qualify the paired calls."""
import os
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path.cwd().resolve()
CASE = Path(__file__).resolve().parents[2]
PUBLIC = CASE / "public"
sys.path[:0] = [str(ROOT / "llm-dlc/tools"), str(ROOT / "jobs"), str(ROOT / "examples/tools")]

import case_helpers
import classpath
from project_environment import admission
from project_evidence import job_setup, load, registered_plan, route_task, work_key, write
from project_review import finite
from targets import public_comparison as public, runtime_jdk, upgrade_replay

SIDES = public.SIDES
sha = upgrade_replay.sha


def checked_files(files):
    found = {}
    for name, expected in files.items():
        actual = sha(ROOT / name)
        if actual != expected:
            raise ValueError(f"{name}: expected {expected}, found {actual}")
        found[name] = actual
    return found


def original_deployment(task, inventory, runtime, revisions, cache):
    setup = inventory["setup"]
    receipt = load(ROOT / task["receipt"])
    if (receipt["key"] != setup["readinessKey"] or receipt["bundle"]["digest"] != setup["bundle"]
            or receipt["resolvedBy"]["job"] != setup["resolutionJob"] or task["job"] != setup["taskJob"]):
        raise ValueError("the original deployment and setup job identities differ")
    offline = receipt["offline"]
    original = Path(offline["log"]).parent / f"out-{offline['round']}"
    document = classpath.written(receipt, setup["module"])
    order = runtime["deployments"]["pins"]["classpath"]
    if document["classpath"] != order or document["sha256"] != runtime["sha256"]:
        raise ValueError("the frozen runtime differs from the receipt's module and dependency order")
    files = {}
    paths = {}
    for side in SIDES:
        manifest = original / f"artifacts-{side}.json"
        expected = inventory["sides"][side]
        files[str(manifest)] = expected["artifactInventoryOutput"]["sha256"]
        artifact = load(manifest)
        if artifact["revision"] != revisions[side] or artifact["case"] != setup["case"]:
            raise ValueError(f"{side}: original build inventory belongs to another revision or case")
        rows = document["sides"][side]
        observed_order = [{"file": row["file"], "sha256": row["sha256"]} for row in rows]
        if observed_order != expected["orderedClasspath"]:
            raise ValueError(f"{side}: deployment inventory differs from the receipt")
        paths[side] = []
        for row in rows:
            source = (original / "artifacts" / row["file"] if row["kind"] == "own"
                      else Path(receipt["bundle"]["path"]) / row["bundle"])
            files[str(source)] = row["sha256"]
            paths[side].append({"source": str(source), "file": row["file"], "sha256": row["sha256"]})
    checked_files(files)
    laid = classpath.laid(document, original / "artifacts", Path(receipt["bundle"]["path"]) / "m2", cache)
    for side in SIDES:
        for row in laid["bound"][side]:
            if row["boundBy"] != "archive" or row["sha256"] != runtime["sha256"][row["file"]]:
                raise ValueError(f"{side}: expected the complete original archive at {row['file']}")
    return paths, files


def parser_call(question, side, jdk, classes, cache, runtime, trial, plan, execution):
    trial.mkdir(parents=True)
    deploy = runtime["deployments"]["pins"]
    order = deploy["classpath"][side]
    indices = public.call_providers(question, deploy)
    providers = {name: cache / order[index] for name, index in indices.items()}
    sources = {"PublicCaller": classes, **providers}
    expected = question["preparedClasses"][side]
    prepared = {name: (source, expected[name]) for name, source in sources.items()}
    bindings = {}
    cp = os.pathsep.join(map(str, [classes, *(cache / entry for entry in order)]))
    row = {"side": side, "id": question["id"]}
    try:
        row["outcome"] = public.observe(jdk, cp, trial, "PublicCaller", question["args"], providers,
                                        label=f"{side} {question['id']}", prepared=prepared, bindings=bindings)
        for name, index in indices.items():
            bindings[name]["classpathEntry"] = order[index]
    except public.BindingMismatch as exc:
        row["bindingBlocker"] = str(exc)
        row["outcome"] = upgrade_replay.typed_outcome((trial / "observed").read_text().splitlines())
    row["classBindings"] = bindings
    deployed = {"callerClasses": public.class_digests(classes), "observations": [row]}
    answer = finite(CASE, {"claim": row["id"], "side": side, "outcome": row["outcome"]}, plan,
                    execution, {"deployments": {"pins": deployed}}, runtime)
    loaded = upgrade_replay.class_origins((trial / "loaded").read_text())
    return {**row, "args": question["args"], "expected": question["expected"][side],
            "loadedOrigins": {name: sorted(str(p) for p in loaded.get(name, set())) for name in sources},
            "callerSha256": deployed["callerClasses"]["PublicCaller.class"],
            "qualification": {key: answer[key] for key in ("kind", "conclusion", "blocker") if key in answer}}


def direct_and_control(out, work, plan, questions, execution, cache, runtime, jdk, originals, frozen):
    compiler_cp = os.pathsep.join(str(cache / n) for n in runtime["deployments"]["pins"]["classpath"]["fix"])
    source = PUBLIC / "caller/PublicCaller.java"
    original = work / "original-caller"
    public.compile_java(jdk, compiler_cp, original, [upgrade_replay.LAUNCHER, source], ["-parameters"])
    first = plan["firstIntendedJob"]
    primary, control = first["primary"], first["independentControl"]

    def read(side, ident, classes, trial):
        return parser_call(questions[ident], side, jdk, classes, cache, runtime, work / trial / side / ident,
                           plan, execution)

    first_calls = []
    for side in SIDES:
        for ident in (primary, control):
            first_calls.append(read(side, ident, original, "first"))
            write(out / "first-template-eof.json", {"job": execution["job"], "registrationSha256": frozen,
                  "planSha256": execution["planSha256"], "deployment": "retained-deployment.json",
                  "primary": primary, "independentControl": control, "calls": first_calls})

    private = work / "private-caller"
    shutil.copytree(original, private)
    altered = work / "without-debug-information"
    public.compile_java(jdk, compiler_cp, altered, [source], ["-parameters", "-g:none"])
    member = "PublicCaller.class"
    ordinary_sha = sha(original / member)
    substitute_sha = sha(altered / member)
    affected = "fix"
    receipt = {"job": execution["job"], "registrationSha256": frozen, "side": affected, "claim": primary,
               "firstCalls": "first-template-eof.json", "originalCallerSha256": ordinary_sha,
               "substituteCallerSha256": substitute_sha, "sourceSha256": sha(source),
               "compilerOptions": ["-parameters", "-g:none"], "restoredCalls": []}
    path = out / "matching-return-control.json"
    try:
        shutil.copyfile(altered / member, private / member)
        substitute = read(affected, primary, private, "intervention")
        receipt["substituteCall"] = substitute
    finally:
        shutil.copyfile(original / member, private / member)
        receipt["restoredCallerSha256"] = sha(private / member)
        write(path, receipt)
    for side in SIDES:
        for ident in (primary, control):
            receipt["restoredCalls"].append(read(side, ident, private, "restored"))
            write(path, receipt)
    before = next(row for row in first_calls if row["side"] == affected and row["id"] == primary)
    reason = substitute["qualification"].get("blocker", "")
    receipt["checks"] = {
        "distinctBytes": ordinary_sha != substitute_sha == substitute["callerSha256"],
        "matchingTypedReturn": substitute["outcome"] == before["outcome"] == before["expected"],
        "ordinaryCheckerWithheld": (substitute["qualification"]["conclusion"] == "open" and
                                    all(term in reason for term in ("PublicCaller", ordinary_sha, substitute_sha))),
        "restoredOriginal": receipt["restoredCallerSha256"] == ordinary_sha,
        "originalsQualified": all(row["qualification"]["conclusion"] == "matched"
                                  for row in [*first_calls, *receipt["restoredCalls"]])}
    receipt["integrityAfterRestore"] = checked_files(originals)
    receipt["passed"] = all(receipt["checks"].values())
    write(path, receipt)
    return first_calls


def run(out, work, plan, pair, handoff, frozen, execution):
    role_gate = admission(ROOT, pair, plan, handoff)
    execution["roleAdmission"] = role_gate
    if role_gate["blocked"]:
        raise ValueError(f"withheld at role admission: {role_gate['blocked']}")
    checked_files(frozen["inputs"])
    runtime = load(PUBLIC / "runtime.json")
    inventory = load(ROOT / frozen["deploymentInventory"])
    cache = work / "archives"
    paths, originals = original_deployment(route_task(plan, handoff), inventory, runtime, plan["revisions"], cache)
    jdk = Path(handoff["jdk"]["path"]).expanduser()
    jdk_sha, _, _ = job_setup.readiness.read_digest(jdk)
    if jdk_sha != handoff["jdk"]["treeSha256"] or sha(jdk / "release") != runtime["jdkReleaseSha256"]:
        raise ValueError("the installed observation JDK differs from the locked JDK")
    release = runtime_jdk.release(jdk)
    frozen_sha = sha(CASE / "first-registration.json")
    write(out / "retained-deployment.json", {"job": execution["job"], "registrationSha256": frozen_sha,
          "revisions": plan["revisions"], "task": inventory["setup"], "orderedClasspath": paths,
          "jdk": {**release, "treeSha256": jdk_sha, "releaseSha256": sha(jdk / "release")},
          "roleAdmission": role_gate, "originalFiles": originals})
    execution["classpath"] = {"pins": {side: [{"file": row["file"], "sha256": row["sha256"]} for row in rows]
                                       for side, rows in paths.items()}}
    execution["jdk"] = release["JAVA_VERSION"]
    questions = {q["id"]: q for q in load(PUBLIC / "comparison.json")["questions"]}
    first = direct_and_control(out, work, plan, questions, execution, cache, runtime, jdk,
                               {**originals, **frozen["inputs"], str(CASE / "first-registration.json"): frozen_sha},
                               frozen_sha)

    os.environ.update(PUBLIC_COMPARISON_CACHE=str(cache), PUBLIC_COMPARISON_JDK=str(jdk), JAVA_HOME=str(jdk),
                      PATH=str(jdk / "bin") + os.pathsep + os.environ["PATH"])
    registered = work / "histories"
    shutil.copytree(PUBLIC / "caller", registered / "caller")
    for name in ("comparison.json", "runtime.json"):
        shutil.copyfile(PUBLIC / name, registered / name)
    measured = public.replay(registered, record=True, authored=True)
    shutil.copyfile(registered / "observations.json", out / "observations.json")
    shutil.copyfile(registered / "runtime.json", out / "runtime.json")
    rows = measured["deployments"]["pins"]["observations"]
    execution["observations"] = "observations.json"
    execution["rows"] = [{"claim": r["id"], "kind": "finite", "side": r["side"], "outcome": r["outcome"]} for r in rows]
    for early in first:
        repeated = next(r for r in rows if (r["side"], r["id"]) == (early["side"], early["id"]))
        if (early["outcome"] != repeated["outcome"] or early.get("bindingBlocker") != repeated.get("bindingBlocker")
                or {n: b["sha256"] for n, b in early["classBindings"].items()} !=
                   {n: b["sha256"] for n, b in repeated["classBindings"].items()}):
            raise ValueError(f"{early['side']} {early['id']}: first call and independent replay differ")
    for name, histories in frozen["properties"].items():
        write(out / (name + ".json"), {"job": execution["job"], "registrationSha256": frozen_sha,
              "observationsSha256": sha(out / "observations.json"), "deployment": "retained-deployment.json",
              "calls": [r for r in rows if r["id"] in histories]})

    trace = case_helpers.load(ROOT / "verification/experiments/java-pr-fast-follow/measure.py").trace
    trace(CASE, cache, runtime, jdk, out, work)
    if not (out / "change-plan/result.json").is_file():
        stop = load(out / "change-plan/first-stop.json")
        write(out / "first-stop.json", stop)
        execution["blocker"] = stop["operation"] + ": " + stop["diagnostic"]


if __name__ == "__main__":
    job = os.environ["VERIFY_JOB_ID"]
    pair = load(CASE / "comparison.json")
    plan = registered_plan(CASE, pair)
    handoff = load(CASE / "handoff.json")
    frozen = load(CASE / "first-registration.json")
    out = CASE / "runs" / job
    out.mkdir(parents=True, exist_ok=False)
    execution = {"schema": "project-execution/v1", "url": plan["url"], "revisions": plan["revisions"],
                 "job": job, "planSha256": sha(CASE / "plan.json"), "handoffSha256": sha(CASE / "handoff.json"),
                 "rows": []}
    try:
        if (job != frozen["intendedJob"] or work_key(ROOT, CASE) != sys.argv[1]
                or frozen["workKey"] != sys.argv[1] or sha(ROOT / frozen["jobSpec"]) != frozen["jobSpecSha256"]):
            raise ValueError("the admitted job or its ordered project inputs differ from registration")
        with tempfile.TemporaryDirectory(dir=out, prefix="private-template-call-") as private:
            run(out, Path(private), plan, pair, handoff, frozen, execution)
    except Exception as exc:
        execution["blocker"] = str(exc)
        write(out / "first-stop.json", {"job": job, "operation": "execute the registered template caller and controls",
                                        "diagnostic": str(exc)})
        raise
    finally:
        write(out / "execution.json", execution)
