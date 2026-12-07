"""Queued change plan and two independent refinement checks of the original repaired public methods."""
import gzip
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
import time
from zipfile import ZipFile

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
CASE = HERE.parents[1]
sys.path[:0] = [str(ROOT / d) for d in ("llm-dlc/tools", "examples/tools", "lib/python")]
import case_helpers
from project_environment import admission
from project_evidence import digest, load, registered_plan, route_task, work_key, write
from project_frame_transfer import permission_graph
from project_review import paired_claims
from project_worker import run_public
from targets import public_comparison


def require(ok, why):
    if not ok:
        raise ValueError(why)


def authenticated(ref):
    raw = (ROOT / ref["path"]).read_bytes()
    require(digest(raw) == ref["sha256"], "changed input " + ref["path"])
    return raw


def original_classes(jdk, work, execution, out, q, steps):
    ordered = execution["classpath"]["pins"]
    classpaths = {s:[work / "classpath" / a["file"] for a in rows] for s, rows in ordered.items()}
    require(ordered == q["classpaths"] and all(digest(f.read_bytes()) == row["sha256"] for s in ordered
            for f, row in zip(classpaths[s], ordered[s])), "different original deployment")
    classes = work / "classes"
    require(public_comparison.class_digests(classes) == q["callerClasses"], "compiled caller changed")
    public_comparison.compile_java(jdk, os.pathsep.join(map(str, [*classpaths["fix"], classes])), classes,
                                   [HERE / "LeafCoordinates.java"], ["-parameters"])
    cp = {s:os.pathsep.join(map(str, [*files, classes])) for s, files in classpaths.items()}
    def java(side, *args):
        return subprocess.check_output([jdk / "bin/java", "-XX:-UsePerfData", "-Xmx160m", "-cp", cp[side], *args],
                                       timeout=45, text=True).splitlines()
    coordinates = java("fix", "LeafCoordinates", str(classpaths["fix"][0]), str(classes))
    observed = dict(s.split("=", 1) for s in coordinates)
    require(observed.pop("coordinates") == "app-loader,bootstrap-array-handle,strong-CAS,clearing-exchange,73,32,guard-33"
            and observed.pop("occupied-exit") == "IllegalStateException|BufferRecycler already linked to pool: pool"
            and observed == q["loadedClasses"], "original class, receiver coordinate, handle or exception changed")
    write(out / "loaded.json", {"classes":observed, "checks":coordinates[-2:], "classpath":ordered,
                               "jdk":q["environment"], "callerClasses":q["callerClasses"]})
    samples = {}
    for side in ("parent", "fix"):
        for name in ("q19", "q20"):
            samples[side, name] = java(side, "LeafObserver", name)
            require(samples[side, name][0] == q["observations"][name][side]["return"], "debugger control changed")
            if name == "q19" and side == "fix":
                require(samples[side, name].count("format=B") == 1 and "format=A" not in samples[side, name],
                        "occupied String.valueOf did not reach the attempted receiver")
    write(out / "typed-entries.json", {s:{name:samples[s,name] for name in ("q19","q20")} for s in ordered})
    originals = {}
    with ZipFile(classpaths["fix"][0]) as jar:
        for owner in (steps.R, steps.POOL, steps.POOL + "$WithPool"):
            originals[owner] = jar.read(owner + ".class")
    originals[steps.LEAF] = (classes / (steps.LEAF + ".class")).read_bytes()
    with ZipFile(jdk / "jmods/java.base.jmod") as jar:
        for owner in (steps.OBJECTS, steps.STR):
            originals[owner] = jar.read("classes/" + owner + ".class")
    require(all(digest(raw) == observed[name.replace("/", ".")] for name, raw in originals.items()),
            "original or bootstrap method differs from the defining loader's class")
    return originals


def main(key, seal):
    pair = load(CASE / "comparison.json")
    plan = registered_plan(CASE, pair)
    handoff = load(CASE / "handoff.json")
    q = json.loads(authenticated(plan["registration"]["historyQuestion"]))
    require(work_key(ROOT, CASE) == key and seal == plan["registration"]["historyQuestion"]["sha256"]
            and q["revisions"] == plan["revisions"] == handoff["revisions"]
            and q["handoffSha256"] == digest((CASE / "handoff.json").read_bytes())
            and digest((ROOT / handoff["lock"]).read_bytes()) == handoff["lockSha256"], "changed registration")
    for ref in [*q["sources"], *plan["registration"]["repairedView"]["assets"]]:
        authenticated(ref)
    gate = admission(ROOT, pair, plan, handoff)
    task = route_task(plan, handoff)
    require(not gate["blocked"] and set(gate["eligible"]) == {c["id"] for c in plan["claims"]}
            and os.environ["ITL_READINESS_KEY"] == task["receiptKey"], "role gate withheld a claim")
    job = os.environ["VERIFY_JOB_ID"]
    out = CASE / "runs" / job
    out.mkdir(parents=True, exist_ok=False)
    execution = {"schema":"project-execution/v1", "job":job, "url":pair["url"], "revisions":q["revisions"],
                 "planSha256":digest((CASE / "plan.json").read_bytes()), "handoffSha256":q["handoffSha256"],
                 "roleAdmission":gate, "rows":[]}
    op = "Bind both pinned JVM deployments and run the four registered public controls"
    try:
        jdk = Path(handoff["jdk"]["path"]).expanduser()
        os.environ.update(JAVA_HOME=str(jdk), PATH=str(jdk / "bin") + os.pathsep + os.environ["PATH"])
        steps = case_helpers.load(HERE / "leaf_steps.py")
        cover = case_helpers.load(HERE / "history_cover.py")
        with tempfile.TemporaryDirectory() as temporary:
            work = Path(temporary)
            run_public(plan, handoff, task, CASE / "public", out, work, execution)
            op = "Qualify the four independent public histories on the project change-plan route"
            measure = case_helpers.load(ROOT / "verification/experiments/java-pr-fast-follow/measure.py")
            measure.trace(CASE, work / "classpath", load(out / "runtime.json"), jdk, out, work)
            results = out / "change-plan/result.json"
            if not results.is_file():
                raise ValueError(load(out / "change-plan/first-stop.json")["diagnostic"])
            answers = paired_claims(ROOT, results, CASE, plan, execution, load(out / "observations.json"))
            require(set(answers) == {"q3","q4","q19","q20"} and all(a["status"] == "established" for a in answers.values()),
                    "one or more of the four independently registered JVM histories did not qualify")
            op = "Recover exact class definitions, array coordinates, typed JDI entries and public exits"
            originals = original_classes(jdk, work, execution, out, q, steps)
        op = "Authenticate the full actor-labelled permission relation"
        commission = case_helpers.load(ROOT / "verification/experiments/concurrency-proof-library/commission.py")
        model_record = json.loads(authenticated(q["model"]))
        _, files = commission.verified_collection(model_record)
        by_name = {f.name:f for f in files.values()}
        model = permission_graph(by_name["states.txt"].read_text(), load(by_name["result.json"])["exploration"]["successorCover"])
        historical = plan["registration"]["finiteCallerEvidence"]["round6Limits"]
        limits = json.loads(authenticated(historical))
        strict = plan["registration"]["wholeCallerStop"]
        authenticated(strict)
        write(out / "prior-scope.json", {"open":limits["predictionsOpen"], "paired":plan["registration"]["finiteCallerEvidence"],
                                         "firstStrictStop":strict, "revisions":q["revisions"]})
        for ident, why in limits["predictionsOpen"].items():
            for side in q["revisions"]:
                execution["rows"].append({"claim":ident,"side":side,"kind":"open","blocker":why,
                                          "receipt":f"runs/{job}/prior-scope.json"})
        for name in ("q18", "q17"):
            mark = time.monotonic()
            spec = q["claims"][name]
            packet = {"schema":"public-slot-history/v1", "claim":name, "job":job, "sourceCommit":os.environ["VERIFY_SOURCE_COMMIT"],
                      "workKey":key, "questionSha256":seal, "planSha256":execution["planSha256"], "revisions":q["revisions"],
                      "implementationSides":["fix"], "roles":q["roles"], "control":spec["control"],
                      "subject":q["subject"], "domain":spec["domain"], "modelReceiptSha256":model_record["receiptSha256"]}
            # A stop in the extra occupied-link path must not obscure the independently registered wave verdict.
            try:
                op = f"Bind {name} to the original instructions and recover every reachable private frame"
                frames, table = steps.transfers(originals, waves=name == "q18")
                raw = json.dumps({"frames":sorted(frames.items()),
                                  "moves":sorted(table.items())}, separators=(",",":")).encode()
                frame_name = name + "-frames.json.gz"
                (out / frame_name).write_bytes(gzip.compress(raw, mtime=0))
                op = f"Check {name}'s original successor cover, public exits, return cycle and alterations"
                result = cover.audit(table, model, name == "q18")
                packet.update(result, status="established", localFrames=len(frames), localSteps=len(table),
                              outputs={n:digest((out / n).read_bytes()) for n in
                                       (frame_name,"loaded.json","typed-entries.json","observations.json","change-plan/result.json")})
            except (ValueError, KeyError, IndexError, TypeError, AssertionError) as exc:
                packet.update(status="open", operation=op, diagnostic=f"{type(exc).__name__}: {exc}")
            packet.update(seconds=round(time.monotonic()-mark, 6),
                          peakProcessKiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
            write(out / (name + "-history.json"), packet)
            relative = f"runs/{job}/{name}-history.json"
            execution["rows"].extend([{"claim":name, "side":"parent", "kind":"outside repaired induction",
                                       "blocker":"The compiled induction is registered on the repaired revision."},
                                      {"claim":name, "side":"fix", "kind":"cyclic compiled history", "receipt":relative,
                                       "historyStatus":packet["status"], **({"blocker":packet["operation"] + ". " + packet["diagnostic"]}
                                                                          if packet["status"] == "open" else {})}])
            print(name, packet["status"], packet.get("coverage", packet.get("diagnostic")), flush=True)
    except Exception as exc:
        execution["blocker"] = op + ". " + str(exc)
        write(out / "first-stop.json", {"operation":op, "diagnostic":str(exc)})
        raise
    finally:
        write(out / "execution.json", execution)


if __name__ == "__main__":
    main(*sys.argv[1:])
