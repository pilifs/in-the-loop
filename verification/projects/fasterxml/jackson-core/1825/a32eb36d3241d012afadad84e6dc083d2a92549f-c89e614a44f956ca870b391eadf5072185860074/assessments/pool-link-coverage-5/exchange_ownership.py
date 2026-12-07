"""Queued change-plan and conditional proof of the installation taken by the repaired Jackson exchange."""
from dataclasses import asdict
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZipInfo

ROOT = Path.cwd()
CASE = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / "llm-dlc/tools"), str(ROOT / "examples/tools"), str(ROOT / "lib/python")]
import case_helpers
from project_environment import admission
from project_evidence import digest, load, registered_plan, route_task, within, write
from project_review import paired_claims
from targets import class_binding, frame_transfer as jvm, runtime_jar


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def historical(previous, plan, question, out, execution):
    reg = plan["registration"]
    old = load(previous.bound(reg["predecessor"]["plan"]))
    require(old["registration"]["finiteCallerEvidence"] == reg["finiteCallerEvidence"], "different finite caller evidence")
    collected = previous.collection_outputs(question["historicalCollections"])
    previous.historical(old, out, execution, collected)
    answers = paired_claims(ROOT, out / "change-plan/result.json", CASE, plan, execution, load(out / "observations.json"))
    actual = {(r["claim"], r["side"]): r["outcome"] for r in execution["rows"]}
    old_claims = {c["id"]: c for c in old["claims"]}
    for claim in plan["claims"]:
        if "historicalComparison" not in claim:
            continue
        ident = claim["id"]
        for key in ("role", "control", "historicalComparison", "expected"):
            require(claim[key] == old_claims[ident][key], f"different {key} for {ident}")
        require(answers[ident]["status"] == "established" and
                all(actual[ident, side] == value for side, value in claim["expected"].items()),
                "open original change-plan or caller control for " + ident)
    return collected


def return_types(question, deployment, work, jdk, out):
    classes = work / "caller"
    classes.mkdir()
    jar, dep = deployment["launchOrder"]["fix"]
    archive = work / "jars/fix" / Path(jar["file"]).name
    dependency = archive.parent / "runtime" / Path(dep["file"]).name
    if not dependency.is_file():
        dependency = next(path for path in Path(os.environ["ITL_READINESS_M2"]).rglob(dependency.name)
                          if digest(path.read_bytes()) == dep["sha256"])
    require([digest(p.read_bytes()) for p in (archive, dependency)] == [jar["sha256"], dep["sha256"]],
            "the loader probe must use the registered original runtime order")
    fixture = within(ROOT, question["loader"]["fixture"]["path"])
    runtime = os.pathsep.join(map(str, (archive, dependency)))
    subprocess.run([jdk / "bin/javac", "-proc:none", "-cp", runtime, "-d", classes,
                    fixture, CASE / "PoolReturnType.java"], check=True)
    ran = subprocess.run([jdk / "bin/java", "-cp", runtime + os.pathsep + str(classes), "PoolReturnType",
                          archive, classes], check=True, stdout=subprocess.PIPE)
    (out / "jvm-return-types.txt").write_bytes(ran.stdout)
    rows = dict(line.split("=", 1) for line in ran.stdout.decode().splitlines())
    target = question["loader"]["interface"]
    owner = question["owner"]
    pool = question["loader"]["concretePool"]
    original = {owner: class_binding.read(archive, owner), target: class_binding.read(archive, target),
                pool: (classes / (pool + ".class")).read_bytes()}
    for name, key in ((owner, "receiver"), (target, "returnType"), (pool, "poolClass")):
        require(original[name] and rows[key].split() == [name.replace("/", "."), digest(original[name])],
                "the loader selected different bytes for " + name)
    require(runtime_jar.class_flags(original[target]) & 0x0200 and target in runtime_jar.interfaces(original[pool])
            and rows["loader"] == question["loader"]["appLoader"] and rows["distinct"] == "true"
            and rows["empty"] == "silent", "the declaring loader, interface or identities differ")
    compatible = frozenset(name for name in ("A", "B") if rows["return" + name] == name + "(r,false)")
    require(compatible == {"A", "B"}, "a non-null returned pool lacks the original JVM cast and delivery control")
    with ZipFile(out / "return-classes.zip", "w") as saved:
        for name, data in original.items():
            saved.writestr(ZipInfo(name + ".class"), data)
    return original[owner], jvm.ReturnCast("L" + target + ";", compatible)


def run(seal):
    qfile = CASE / "exchange-question.json"
    require(digest(qfile.read_bytes()) == seal, "different exchange registration")
    question = load(qfile)
    previous = case_helpers.load(CASE.with_name("pool-link-coverage-4") / "detached_installation.py")
    for ref in question["proofInputs"]:
        previous.bound(ref)
    plan = registered_plan(CASE, load(CASE / "comparison.json"))
    handoff = load(previous.bound(question["handoff"]))
    require(previous.bound(question["plan"]) == CASE / "plan.json" and plan["revisions"] == handoff["revisions"]
            == question["revisions"] and handoff["lockSha256"] == digest((ROOT / handoff["lock"]).read_bytes()),
            "the original registration, handoff or lock differs")
    gate = admission(ROOT, load(CASE / "comparison.json"), plan, handoff)
    task = route_task(plan, handoff)
    reg = plan["registration"]
    require(not gate["blocked"] and gate["eligible"] == [c["id"] for c in plan["claims"]]
            and os.environ["ITL_READINESS_KEY"] == reg["deployment"]["readinessSha256"] == task["receiptKey"],
            "a registered role, control or readiness input is missing")
    out = CASE / "runs" / os.environ["VERIFY_JOB_ID"]
    out.mkdir(parents=True, exist_ok=False)
    execution = {"schema": "project-execution/v1", "url": plan["url"], "revisions": plan["revisions"], "job": out.name,
                 "planSha256": question["plan"]["sha256"], "handoffSha256": question["handoff"]["sha256"],
                 "roleAdmission": gate, "rows": []}
    operation = "Requalify the registered original caller comparisons and unchanged controls"
    try:
        collected = historical(previous, plan, question, out, execution)
        operation = "Bind the shipped exchange, store, peer CAS and original JDK accessors"
        jdk = Path(handoff["jdk"]["path"]).expanduser()
        os.environ.update(JAVA_HOME=str(jdk), PATH=str(jdk / "bin") + os.pathsep + os.environ["PATH"])
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            store, cas, binding = previous.original_sites(question, reg["deployment"], handoff, task, jdk, work, execution)
            operation = "Resolve the narrowed exchange return for A and B in the defining Jackson loader"
            data, cast = return_types(question, reg["deployment"], work, jdk, out)
            site = question["release"]
            exchange = jvm.instruction(data, site["method"], site["descriptor"], site["exchange"])
        require(asdict(exchange) == binding["classInstructions"][0], "the JVM selected a different sending class")
        binding["returnClassesSha256"] = digest((out / "return-classes.zip").read_bytes())
        binding["loaderObservationSha256"] = digest((out / "jvm-return-types.txt").read_bytes())
        write(out / "original-bindings.json", binding)
        operation = "Check every enabled frame successor, return origin and permission edge from the two call sites"
        model = reg["abstractModel"]
        dump = previous.bound(model["states"])
        model_receipt = load(previous.bound(model["result"]))
        frames = case_helpers.load(CASE / "installation_origin.py")
        graph = case_helpers.load(CASE.with_name("pool-link-coverage-4") / "pool_frames.py").model_edges(dump.read_text())
        cover = model_receipt["exploration"]["successorCover"]
        require(cover["implementationSides"] == [] and cover["semanticStates"] == 160 and len(graph)
                == cover["enabledTransitions"] == 656 and model_receipt["exitCode"] == 0
                and all(collected[model[k]["path"]] == model_receipt["job"] for k in ("states", "result")),
                "the permission graph lacks its original collected states or labelled transitions")
        cases = frames.certificate(question, (exchange, store, cas), cast, graph)
        stop = reg["wholeCallerStop"]
        require("Thread.<init>" in load(previous.bound(stop))["firstOperation"], "different strict public-entry stop")
        packet = {"schema": "conditional-frame-transfer/v2", "claim": question["question"], "status": "established",
                  "scope": question["scope"], "implementationSides": ["fix"], "callerWideProof": False,
                  "arbitraryJavaScheduleCount": None, "job": out.name, "sourceCommit": os.environ["VERIFY_SOURCE_COMMIT"],
                  "questionSha256": seal, "planSha256": execution["planSha256"], "revisions": plan["revisions"],
                  "bindingsSha256": digest((out / "original-bindings.json").read_bytes()), "model": model["result"],
                  "modelStates": model["states"], "historical": execution["historicalMeasurements"], "cases": cases,
                  "entry": question["entry"], "firstOutside": binding["firstOutside"],
                  "firstPublicEntryStop": stop, "open": question["exclusions"]}
        write(out / "frame-transfer.json", packet)
        receipt = str(out.relative_to(CASE) / "frame-transfer.json")
        execution["rows"].extend([
            {"claim": "q9", "side": "parent", "kind": "historical comparison only",
             "blocker": "The original caller uses separate read and clear operations. Q1–Q5 retain its paired observations."},
            {"claim": "q9", "side": "fix", "kind": "public-entry derivation", "receipt": receipt,
             "conditionalTransfer": {"status": "established", "scope": packet["scope"], "receipt": receipt},
             "blocker": "The original public caller reaches Thread.<init>()V before the registered two-frame entry."}])
    except Exception as exc:
        execution["blocker"] = f"{operation}. {exc}"
        write(out / "first-stop.json", {"operation": operation, "diagnostic": str(exc)})
        raise
    finally:
        write(out / "execution.json", execution)


if __name__ == "__main__":
    run(sys.argv[1])
