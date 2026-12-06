"""Queued change-plan readback and conditional frame proof on the prepared Jackson deployment."""
from dataclasses import asdict
import hashlib
import os
from pathlib import Path
import sys
import tempfile
import zipfile

ROOT = Path.cwd()
CASE = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / "llm-dlc/tools"), str(ROOT / "examples/tools"), str(ROOT / "lib/python")]
import case_helpers
from project_environment import admission
from project_evidence import digest, load, registered_plan, route_task, within, write
from project_review import paired_claims
from project_worker import rebuilt
from targets import class_binding, frame_transfer as jvm


def require(value, reason):
    if not value:
        raise ValueError(reason)


def bound(record):
    path = within(ROOT, record["path"])
    require(digest(path.read_bytes()) == record["sha256"], "digest differs for " + record["path"])
    return path


def collection_outputs(records):
    """Require agreement of both original collector records before importing an output."""
    outputs = {}
    for job, paths in records.items():
        manifest = load(bound(paths["manifest"]))
        receipt = load(bound(paths["receipt"]))
        require(manifest["job"] == receipt["id"] == job and manifest["status"] == receipt["status"] == "passed"
                and manifest["source"] == receipt["sourceCommit"] and receipt["fulfillment"]["state"] == "fulfilled"
                and manifest["receiptSha256"] == paths["receipt"]["sha256"], "unqualified collector " + job)
        registered = {o["path"]: o for o in receipt["outputs"]}
        for row in manifest["outputs"]:
            name = row["path"]
            fact = registered[name]
            path = within(ROOT, name)
            data = path.read_bytes()
            require(name not in outputs and digest(data) == row["sha256"] == fact["sha256"]
                    and len(data) == fact["bytes"], "collector output differs: " + name)
            outputs[name] = job
    return outputs


def historical(plan, out, execution, collected):
    registration = plan["registration"]
    finite = registration["finiteCallerEvidence"]
    previous = load(bound(finite["execution"]))
    require(previous["revisions"] == plan["revisions"] and previous["url"] == plan["url"]
            and previous["planSha256"] == registration["predecessor"]["plan"]["sha256"],
            "the earlier change plan ran on another registration")
    old = bound(finite["observations"]).parent
    old_job = previous["job"]
    for file in (old / "runtime.json", old / "observations.json", *sorted((old / "change-plan").rglob("*"))):
        if file.is_dir():
            continue
        require(collected.get(str(file.relative_to(ROOT))) == old_job, "uncollected change-plan input " + file.name)
        dest = out / file.relative_to(old)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(file.read_bytes())
    bound(finite["pairedComparisons"])
    observations = load(out / "observations.json")
    require(digest((out / "runtime.json").read_bytes()) == observations["runtimeSha256"], "runtime digest differs")
    execution.update(classpath=previous["classpath"], observations="observations.json", jdk=previous["jdk"],
                     historicalMeasurements={"job": old_job, "source": "aefdd5ae4a2f6f8137d9aad46012f475da818d9b",
                                             "observations": finite["observations"], "changePlan": finite["pairedComparisons"]})
    answers = paired_claims(ROOT, out / "change-plan/result.json", CASE, plan, execution, observations)
    actual = {(r["id"], r["side"]): r["outcome"] for r in observations["deployments"]["pins"]["observations"]}
    old_rows = {(r["claim"], r["side"]): r for r in previous["rows"] if r["kind"] == "finite"}
    for claim in plan["claims"]:
        if "historicalComparison" not in claim:
            continue
        ident = claim["id"]
        evidence = bound(claim["historicalComparison"]["pairedReceipt"])
        require(collected[str(evidence.relative_to(ROOT))] == old_job and answers[ident]["status"] == "established",
                "the caller change-plan or independent receipt is open for " + ident)
        for side, expected in claim["expected"].items():
            row = old_rows[ident, side]
            require(actual[ident, side] == row["outcome"] == expected, f"{ident} disagrees on {side}")
            execution["rows"].append(row)
    return old_job


def original_sites(question, deployment, handoff, task, jdk, work, execution):
    kept, _, changed = rebuilt(handoff, task, work, fresh=True)
    require(not changed, "the prepared build yielded archives outside the exact registered digests")
    known_sites = load(bound(deployment["instructionSites"]))
    prior = load(bound(deployment["qualifiedBindings"]))
    strict = load(bound(deployment["qualifiedExchange"]))["conclusion"]
    require(strict["status"] == "established" and strict["vacuous"] is False, "missing original one-release qualification")
    readback = prior["jvmReadback"]
    require(readback["handleClass"] == "java.lang.invoke.VarHandleReferences$Array"
            and readback["length"] == str(question["array"]["length"]) and readback["index"] == str(question["array"]["index"])
            and readback["arrayType"] == "[Ljava.lang.Object;" and readback["priorIsA"] == "true"
            and readback["sameArray"] == "true" and readback["sameIndex"] == "true", "different JVM array coordinates")
    classes = {}
    for side, order in deployment["launchOrder"].items():
        require(execution["classpath"]["pins"][side] == [{k: r[k] for k in ("file", "sha256")} for r in order]
                == known_sites["sides"][side]["classpath"], "the historical launch order differs")
        for index, row in enumerate(order):
            name = Path(row["file"]).name
            jar = kept / side / name if index == 0 else kept / side / "runtime" / name
            if index and not jar.is_file():
                candidates = Path(os.environ["ITL_READINESS_M2"]).rglob(name)
                jar = next(p for p in candidates if digest(p.read_bytes()) == row["sha256"])
            require(digest(jar.read_bytes()) == row["sha256"], "different runtime archive on " + side)
            if index == 0:
                data = class_binding.read(jar, question["owner"])
                require(data and digest(data) == known_sites["sides"][side]["classSha256"] == deployment["classSha256"][side]
                        and known_sites["sides"][side]["revision"] == question["revisions"][side], "different defining class")
                classes[side] = data
    contract = load(bound(deployment["atomicContract"]))
    require(known_sites["jdkReleaseSha256"] == digest((jdk / "release").read_bytes()), "different JDK release")
    with zipfile.ZipFile(jdk / "jmods/java.base.jmod") as image:
        bootstrap = hashlib.sha256()
        for name in contract["bootstrapClasses"]:
            bootstrap.update(image.read("classes/" + name + ".class"))
        accessor = image.read("classes/" + contract["declaringAccessorClass"] + ".class")
    require(bootstrap.hexdigest() == contract["bootstrapClassesSha256"] == prior["bootstrapClassesSha256"],
            "the JDK bootstrap classes differ from the qualified array accessor")
    atomics = {}
    for mode in contract["accessModes"]:
        if mode["mode"] in ("getAndSet", "compareAndSet"):
            site = jvm.instruction(accessor, mode["mode"], mode["bootstrapDescriptor"], mode["pc"])
            require(site.opcode == 0xb6 and site.member == (mode["intrinsicOwner"], mode["intrinsic"], mode["intrinsicDescriptor"]),
                    "unbound atomic accessor " + mode["mode"])
            atomics[mode["mode"]] = asdict(site)
    require(set(atomics) == {"compareAndSet", "getAndSet"}, "missing qualified atomic mode")
    data = classes["fix"]
    def site(method, point):
        config = question[method]
        return jvm.instruction(data, config["method"], config["descriptor"], config[point])
    exchange, store, cas = site("release", "exchange"), site("release", "store"), site("link", "cas")
    load_local, branch = site("release", "exit"), site("link", "exit")
    require(exchange.opcode == 0xb6 and exchange.member == (jvm.VH, "getAndSet",
            "([Ljava/lang/Object;ILjava/lang/Object;)Ltools/jackson/core/util/RecyclerPool;")
            and exchange.following == store.pc and store.opcode == 0x4c and store.following == load_local.pc
            and cas.member == (jvm.VH, "compareAndSet", jvm.OBJECT_CAS) and cas.opcode == 0xb6 and cas.following == branch.pc
            and load_local.opcode == 0x2b and branch.opcode == 0x9a, "fixed method, instruction, signature or exit differs")
    return store, cas, {"classSha256": deployment["classSha256"], "launchOrder": deployment["launchOrder"],
                        "jdk": handoff["jdk"], "bootstrapSha256": bootstrap.hexdigest(), "accessors": atomics,
                        "classInstructions": [asdict(s) for s in (exchange, store, load_local, cas, branch)],
                        "jvmCoordinates": readback, "qualifiedExchange": deployment["qualifiedExchange"],
                        "firstOutside": {"release": "PC 16 loads local 1", "link": "PC 21 branches on CAS success"}}


def run(seal):
    qpath = CASE / "frame-question.json"
    require(digest(qpath.read_bytes()) == seal, "frame registration digest differs")
    question = load(qpath)
    for record in question["proofInputs"]:
        bound(record)
    pair = load(CASE / "comparison.json")
    plan = registered_plan(CASE, pair)
    handoff = load(bound(question["handoff"]))
    require(bound(question["plan"]) == CASE / "plan.json" and plan["revisions"] == handoff["revisions"] == question["revisions"]
            and handoff["lockSha256"] == digest((ROOT / handoff["lock"]).read_bytes()), "comparison, plan or lock changed")
    gate = admission(ROOT, pair, plan, handoff)
    require(not gate["blocked"] and gate["eligible"] == [c["id"] for c in plan["claims"]], "claim or control withheld")
    task = route_task(plan, handoff)
    require(os.environ["ITL_READINESS_KEY"] == task["receiptKey"] == plan["registration"]["deployment"]["readinessSha256"],
            "the caller task is not mounted on this job")
    out = CASE / "runs" / os.environ["VERIFY_JOB_ID"]
    out.mkdir(parents=True, exist_ok=False)
    execution = {"schema": "project-execution/v1", "url": plan["url"], "revisions": plan["revisions"],
                 "job": out.name, "planSha256": question["plan"]["sha256"], "handoffSha256": question["handoff"]["sha256"],
                 "roleAdmission": gate, "rows": []}
    operation = "Verify the earlier collector outputs and paired caller controls at both original revisions"
    try:
        collected = collection_outputs(question["historicalCollections"])
        historical(plan, out, execution, collected)
        operation = "Bind the fixed instruction boundaries and qualified JDK accessors on the prepared original deployment"
        reg = plan["registration"]
        jdk = Path(handoff["jdk"]["path"]).expanduser()
        os.environ.update(JAVA_HOME=str(jdk), PATH=str(jdk / "bin") + os.pathsep + os.environ["PATH"])
        with tempfile.TemporaryDirectory() as temp:
            store, cas, binding = original_sites(question, reg["deployment"], handoff, task, jdk, Path(temp), execution)
        write(out / "original-bindings.json", binding)
        operation = "Check every frame-pair successor and each selected installation against the collected permission edges"
        model = reg["abstractModel"]
        result = load(bound(model["result"]))
        dump = bound(model["states"])
        frames = case_helpers.load(CASE / "pool_frames.py")
        graph = frames.model_edges(dump.read_text())
        cover = result["exploration"]["successorCover"]
        require(result["exitCode"] == 0 and cover["implementationSides"] == [] and cover["semanticStates"] == 160
                and len(graph) == cover["enabledTransitions"] == 656 and collected[model["states"]["path"]] == result["job"]
                and collected[model["result"]["path"]] == result["job"], "the collected model relation is incomplete")
        histories = frames.certificate(question, store, cas, graph)
        receipt = {"schema": "conditional-frame-transfer/v1", "claim": "q8-local", "status": "established",
                   "scope": "two compiled steps from the registered post-exchange entry, sequentially consistent",
                   "implementationSides": ["fix"], "callerWideProof": False, "arbitraryJavaScheduleCount": None,
                   "job": out.name, "sourceCommit": os.environ["VERIFY_SOURCE_COMMIT"], "questionSha256": seal,
                   "planSha256": execution["planSha256"], "revisions": plan["revisions"],
                   "bindingsSha256": digest((out / "original-bindings.json").read_bytes()),
                   "model": model["result"], "modelStates": model["states"], "historical": execution["historicalMeasurements"],
                   "cases": histories, "entry": question["entry"], "firstOutside": binding["firstOutside"],
                   "firstPublicEntryStop": reg["wholeCallerStop"], "open": question["exclusions"]}
        write(out / "frame-transfer.json", receipt)
        stop = reg["wholeCallerStop"]
        require("Thread.<init>" in load(bound(stop))["firstOperation"], "the registered public startup stop differs")
        rel = out.relative_to(CASE)
        execution["rows"] += [
            {"claim": "q8-local", "side": "parent", "kind": "historical comparison only",
             "blocker": "The parent uses a separate load and clear. Its Q1 and Q5 paired receipts cover its original caller."},
            {"claim": "q8-local", "side": "fix", "kind": "public-entry derivation", "receipt": str(rel / "frame-transfer.json"),
             "conditionalTransfer": {"status": "established", "scope": receipt["scope"], "receipt": str(rel / "frame-transfer.json")},
             "blocker": "The conditional compiled transfer is established at the two registered PCs. Reaching its entry "
                        "from the original two-actor caller remains open at Thread.<init>()V. [Domains and controls](evidence-notes.md)."}]
    except Exception as exc:
        execution["blocker"] = operation + ". " + str(exc)
        write(out / "first-stop.json", {"operation": operation, "diagnostic": str(exc)})
        raise
    finally:
        write(out / "execution.json", execution)


if __name__ == "__main__":
    run(sys.argv[1])
