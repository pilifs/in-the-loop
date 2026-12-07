"""Queued paired public controls and exhaustive conditional callback-entry checks on the original repair."""
from dataclasses import asdict
from io import BytesIO
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZipInfo

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
CASE = HERE.parents[1]
sys.path[:0] = [str(ROOT / d) for d in ("llm-dlc/tools", "examples/tools", "lib/python")]
import case_helpers
import project_callback_entry as oracle
from project_environment import admission
from project_evidence import digest, load, registered_plan, route_task, within, work_key, write
from project_frame_transfer import permission_graph, require
from project_review import paired_claims
from project_worker import run_public
from targets import public_comparison, frame_transfer


def pinned(reference):
    path = within(ROOT, reference["path"])
    require(digest(path.read_bytes()) == reference["sha256"], "different registered input " + str(reference["path"]))
    return path


def binding_inputs(q, plan, jdk):
    old = q["previous"]
    previous = case_helpers.load(CASE.with_name("pool-link-coverage-4") / "detached_installation.py")
    collected = previous.collection_outputs(q["collectors"])
    for name in ("bindings", "classes", "qualification", "loader"):
        require(collected.get(old[name]["path"]) == Path(old[name]["path"]).parent.name, "missing Q9 collector " + name)
    result, binding = (load(pinned(old[k])) for k in ("qualification", "bindings"))
    require(result["status"] == "established" and result["claim"] == "q9" and result["implementationSides"] == ["fix"]
            and result["revisions"] == q["revisions"] and result["bindingsSha256"] == old["bindings"]["sha256"]
            and binding["returnClassesSha256"] == old["classes"]["sha256"]
            and binding["loaderObservationSha256"] == old["loader"]["sha256"]
            and result["planSha256"] == old["sourcePlan"]["sha256"], "Q9 original receipt differs")
    prior = load(pinned(old["sourcePlan"]))["registration"]["deployment"]
    contract = load(pinned(prior["atomicContract"]))
    sites = load(pinned(prior["instructionSites"]))
    require(sites["jdkReleaseSha256"] == digest((jdk / "release").read_bytes()), "different JDK release file")
    with ZipFile(jdk / "jmods/java.base.jmod") as jmod:
        h = hashlib.sha256()
        for name in contract["bootstrapClasses"]:
            h.update(jmod.read("classes/" + name + ".class"))
        accessor = jmod.read("classes/" + contract["declaringAccessorClass"] + ".class")
    require(h.hexdigest() == contract["bootstrapClassesSha256"] == binding["bootstrapSha256"], "different JDK accessor")
    mode, = (x for x in contract["accessModes"] if x["mode"] == "getAndSet")
    site = frame_transfer.instruction(accessor, mode["mode"], mode["bootstrapDescriptor"], mode["pc"])
    require(json.loads(json.dumps(asdict(site))) == binding["accessors"]["getAndSet"], "different atomic instruction")
    for claim in plan["claims"]:
        if claim["id"] in q["controlReceipts"]:
            ref = q["controlReceipts"][claim["id"]]
            control = load(pinned(ref))
            require(ref == claim["historicalComparison"]["pairedReceipt"] and ref["path"] in collected
                    and control["status"] == "preserved" and control["cases"][0]["expected"] == claim["expected"]["parent"],
                    "different historical control " + claim["id"])
    model = q["model"]
    m = load(pinned(model["result"]))
    require(m["exitCode"] == 0 and collected.get(model["states"]["path"]) == m["job"] == collected.get(model["result"]["path"])
            and load(pinned(model["cover"]))["successorCover"] == m["exploration"]["successorCover"],
            "the collected permission graph differs")
    graph = permission_graph(pinned(model["states"]).read_text(), m["exploration"]["successorCover"])
    require(len(graph) == 656, "different model denominator")
    return binding, graph


def observe_types(q, jdk, work, out, execution, predecessor):
    cache = work / "classpath"
    order = execution["classpath"]["pins"]["fix"]
    require(order == [{k: item[k] for k in ("sha256", "file")} for item in predecessor["launchOrder"]["fix"]],
            "different original repair deployment")
    archives = [cache / item["file"] for item in order]
    require(all(digest(p.read_bytes()) == item["sha256"] for p, item in zip(archives, order)), "different loaded archive")
    classes = work / "return-types"
    classes.mkdir()
    classpath = os.pathsep.join(map(str, archives))
    subprocess.run([jdk / "bin/javac", "-proc:none", "-cp", classpath, "-d", classes,
                    CASE / "public/caller/PoolFixture.java", HERE / "PoolTypeClosure.java"], check=True)
    stdout = subprocess.check_output([jdk / "bin/java", "-cp", classpath + os.pathsep + str(classes), "PoolTypeClosure",
                                      archives[0], classes])
    (out / "callback-loader.txt").write_bytes(stdout)
    with ZipFile(pinned(q["previous"]["classes"])) as original, ZipFile(archives[0]) as jar:
        closure = {n[:-6]: original.read(n) for n in original.namelist()}
        require(set(closure) == {q["owner"], q["interface"], q["implementation"]}, "different three-class predecessor")
        for name in (q["owner"], q["interface"]):
            require(closure[name] == jar.read(name + ".class"), "different repair class")
        closure[q["argument"]] = jar.read(q["argument"] + ".class")
        require(closure[q["implementation"]] == (classes / (q["implementation"] + ".class")).read_bytes(),
                "recorder differs from the round-five build")
    with ZipFile(out / "callback-classes.zip", "w") as result:
        for name, data in sorted(closure.items()):
            result.writestr(ZipInfo(name + ".class"), data)
    return closure, stdout


def main(key, seal):
    plan = registered_plan(CASE, load(CASE / "comparison.json"))
    qfile = within(CASE, plan["route"]["frameQuestion"])
    require(work_key(ROOT, CASE) == key and digest(qfile.read_bytes()) == seal, "different caller or registration")
    q = load(qfile)
    handoff = load(pinned(q["handoff"]))
    require(pinned(q["plan"]) == CASE / "plan.json" and q["revisions"] == plan["revisions"] == handoff["revisions"]
            and q["domain"] == plan["registration"]["twoReleaseEntry"]
            and digest((ROOT / handoff["lock"]).read_bytes()) == handoff["lockSha256"], "different plan, handoff or lock")
    for ref in q["frozen"].values():
        pinned(ref)
    pair = load(CASE / "comparison.json")
    gate = admission(ROOT, pair, plan, handoff)
    task = route_task(plan, handoff)
    require(not gate["blocked"] and gate["eligible"] == [c["id"] for c in plan["claims"]]
            and os.environ["ITL_READINESS_KEY"] == task["receiptKey"], "missing toolchain, control or runtime")
    job = os.environ["VERIFY_JOB_ID"]
    out = CASE / "runs" / job
    out.mkdir(parents=True, exist_ok=False)
    execution = {"schema": "project-execution/v1", "job": job, "url": pair["url"], "revisions": q["revisions"],
                 "planSha256": q["plan"]["sha256"], "handoffSha256": q["handoff"]["sha256"], "roleAdmission": gate, "rows": []}
    operation = "Read the pinned collectors, original JDK and unchanged controls"
    try:
        case_helpers.refuse_ambiguous(ROOT, CASE)
        jdk = Path(handoff["jdk"]["path"]).expanduser()
        os.environ.update(JAVA_HOME=str(jdk), PATH=str(jdk / "bin") + os.pathsep + os.environ["PATH"])
        predecessor, graph = binding_inputs(q, plan, jdk)
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            operation = "Observe each registered public control on the two original deployments"
            run_public(plan, handoff, task, CASE / "public", out, work, execution)
            operation = "Qualify the original public observations with their paired change-plan receipts"
            measure = case_helpers.load(ROOT / "verification/experiments/java-pr-fast-follow/measure.py")
            measure.trace(CASE, work / "classpath", load(out / "runtime.json"), jdk, out, work)
            result = out / "change-plan/result.json"
            if not result.is_file():
                raise ValueError(load(out / "change-plan/first-stop.json")["diagnostic"])
            observations = load(out / "observations.json")
            answers = paired_claims(ROOT, result, CASE, plan, execution, observations)
            require(set(answers) == set(q["controls"]["originalJVM"])
                    and all(a["status"] == "established" for a in answers.values()), "a paired public control remains open")
            observed = observations["deployments"]["pins"]["callerClasses"]
            require(public_comparison.jar_classes(work / "client.jar") ==
                    {n: sha for n, sha in observed.items() if n != "UpgradeObservation.class"},
                    "change plan and independent observations used different callers")
            operation = "Resolve all four deployed classes, the recording bridge and the actual recycler argument"
            closure, stdout = observe_types(q, jdk, work, out, execution, predecessor)
        bound = oracle.check_binding(closure, stdout, q, handoff, predecessor)
        operation = "Enumerate both original repaired frames through return or typed entry and check every enabled edge"
        compiled = case_helpers.load(HERE / "callback_paths.py")
        binding = compiled.bind(closure, q)
        cases = {n or "empty": compiled.explore(n, binding) for n in ("A", "B", None)}
        counts = oracle.coverage(cases, graph)
        refused = oracle.corruptions(cases, graph)
        for fault in ("wrong-bridge-target", "inverted-null-branch"):
            refused[fault] = compiled.altered_binding(closure, q, fault)
        require(set(refused) == set(q["controls"]["mutations"]), "an enrolled falsifier was omitted")
        raw = json.dumps(cases, sort_keys=True, separators=(",", ":")).encode()
        (out / "callback-prefixes.json.gz").write_bytes(gzip.compress(raw, mtime=0))
        packet = {"schema": oracle.PROFILE, "job": job, "sourceCommit": os.environ["VERIFY_SOURCE_COMMIT"],
                  "revisions": q["revisions"], "claims": q["claims"], "subject": q["subject"], "scope": q["scope"],
                  "questionSha256": seal, "workKey": key, "planSha256": execution["planSha256"], "entry": q["domain"]["entry"],
                  "publicEntry": q["publicEntry"], "wholeCaller": "open", "javaScheduleDenominator": None,
                  "implementationSides": ["fix"], "binding": bound, "coverage": counts, "refused": refused,
                  "model": q["model"], "unchangedControls": q["independentControls"],
                  "sha256": {n: digest((out / n).read_bytes()) for n in ("callback-prefixes.json.gz", "callback-loader.txt",
                                                                         "callback-classes.zip")},
                  "firstOutside": {"typed": "PoolFixture$Pool.releasePooled(BufferRecycler) PC 0, before the body",
                                   "empty": "original releaseToPool() returned normally at PC 27"}}
        write(out / "callback-entry.json", packet)
        rel = str(out.relative_to(CASE) / "callback-entry.json")
        for ident in q["claims"].values():
            execution["rows"].extend([
                {"claim": ident, "side": "fix", "kind": "conditional compiled interval", "receipt": rel,
                 "conditionalTransfer": {"status": "established", "scope": q["scope"], "receipt": rel}},
                {"claim": ident, "side": "parent", "kind": "outside repaired interval",
                 "blocker": "This compiled interval starts at the repaired atomic exchange."}])
        write(out / "history-scope.json", {"predictionsOpen": q["openHistories"], "narrower": plan["registration"]["finiteRefinements"],
              "publicEntry": q["publicEntry"], "upstreamTests": next(t["receipt"] for t in handoff["tasks"] if t["task"] == "landed-tests")})
        for ident, reason in q["openHistories"].items():
            execution["rows"].extend({"claim": ident, "side": s, "kind": "open", "blocker": reason,
                                      "receipt": str(out.relative_to(CASE) / "history-scope.json")} for s in q["revisions"])
    except Exception as exc:
        execution["blocker"] = operation + ". " + str(exc)
        write(out / "first-stop.json", {"operation": operation, "diagnostic": str(exc)})
        raise
    finally:
        write(out / "execution.json", execution)


if __name__ == "__main__":
    main(*sys.argv[1:])
