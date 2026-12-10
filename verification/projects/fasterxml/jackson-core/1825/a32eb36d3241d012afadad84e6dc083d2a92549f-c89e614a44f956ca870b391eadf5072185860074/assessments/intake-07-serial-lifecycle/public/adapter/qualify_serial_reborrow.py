"""Qualify the deque readbacks, or deliver only their historical full-driver boundary."""
import argparse
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path.cwd()
CASE = Path(__file__).resolve().parents[2]
PUBLIC = CASE / "public"
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))

import case_helpers
from project_environment import admission
from project_evidence import digest, load, registered_plan, route_task, within, work_key, write
from project_review import paired_claims
from project_worker import run_public
from targets import class_binding


def check_file(reference):
    path = within(ROOT, reference["path"])
    if digest(path.read_bytes()) != reference["sha256"]:
        raise ValueError(f"registered file changed: {reference['path']}")
    return path


def loaded_originals(report, archive, runtime, cache, task, caller):
    """Resolve every Jackson class the paired tracer saw against the setup's full archive inventory."""
    providers = {}
    histories = {}
    for side, label in (("parent", "old"), ("fix", "new")):
        order = runtime["deployments"]["pins"]["classpath"][side]
        product = order[0]
        jar = cache / product
        manifest = next(row["contents"] for row in task["outputs"] if row["contents"]["step"] == side)
        original = next(row for row in manifest["jars"] if row["name"] == jar.name)
        if digest(jar.read_bytes()) != original["sha256"]:
            raise ValueError(f"{side} archive differs from the registered setup build")
        classes = {}
        for claim in report["claims"]:
            if not claim.get("receipt"):
                continue
            path = archive / claim["receipt"]["path"]
            evidence = load(path)["sides"][label]
            if (evidence["commit"] != manifest["revision"]
                    or evidence["callerClassSha256"] != caller["classSha256"]
                    or evidence["classpath"] != [caller["sha256"], *(runtime["sha256"][p] for p in order)]):
                raise ValueError(f"{claim['id']} {side} ran another caller or deployment")
            names = evidence["loadedDependencyClasses"]
            histories.setdefault(claim["id"], {})[side] = names
            for name in names:
                if name in classes:
                    continue
                internal = name.replace(".", "/")
                data = class_binding.read(jar, internal)
                if data is None or digest(data) != original["members"].get(internal + ".class"):
                    raise ValueError(f"{side} lacks the setup definition of {name}")
                classes[name] = {"entry": internal + ".class", "sha256": digest(data)}
        providers[side] = {"revision": manifest["revision"], "classpath": order, "original": product,
                           "sha256": original["sha256"], "definitions": classes}
    return {"caller": caller, "providers": providers, "loadedPerHistory": histories}


def driver_rows(plan, out):
    """Attach case-owned receipts for the two open sides without executing the historical driver."""
    wider = plan["registration"]["widerDriver"]
    strict = check_file(wider["receipt"])
    first = load(strict)
    if first["entry"] != wider["entry"] or first["firstOperation"] != wider["firstOperation"]:
        raise ValueError("the first stop differs from the original strict receipt")
    local_strict = out / "strict-full-driver-fix.json"
    local_strict.write_bytes(strict.read_bytes())

    previous = load(check_file(wider["previousAssessment"]))
    original = {c["id"]: c for c in previous["claims"]}
    if previous["revisions"] != plan["revisions"]:
        raise ValueError("historical scope belongs to other revisions")
    unresolved = {q: original[q]["sides"]["parent"] for q in ("q10", "q11", "q12")}
    if any(row["kind"] != "open" for row in unresolved.values()):
        raise ValueError("the previous review changed its parent-side scope")
    local_scope = out / "full-driver-parent-scope.json"
    write(local_scope, {"revisions": plan["revisions"], "sourceReview": wider["previousAssessment"],
                        "parentClaims": unresolved, "firstStrictOperationOnFix": first["firstOperation"],
                        "originalStrictReceipt": wider["receipt"]})
    return [{"claim": "exclusive-overlapping-ownership", "kind": "open", "side": side,
             "blocker": reason, "receipt": str(path.relative_to(CASE))}
            for side, path, reason in (
                ("parent", local_scope, "Q10, Q11 and the subsequent deque borrows in Q12 lack a parent schedule cover. The strict landed driver first stopped at java.lang.Thread.<init>()V."),
                ("fix", local_strict, "The landed full-driver check stopped at java.lang.Thread.<init>()V in PoolPrefix$Other.<init>, PC 1."))]


def main(key, driver_only):
    if key != work_key(ROOT, CASE):
        raise ValueError("the registered caller, plan, handoff or worker changed")
    pair = load(CASE / "comparison.json")
    plan = registered_plan(CASE, pair)
    handoff = load(CASE / "handoff.json")
    task = route_task(plan, handoff)
    if (handoff["revisions"] != plan["revisions"] or digest((ROOT / handoff["lock"]).read_bytes()) != handoff["lockSha256"]
            or os.environ["ITL_READINESS_KEY"] != task["receiptKey"]):
        raise ValueError("the qualification needs the original pinned caller-runtime readiness task")
    gate = admission(ROOT, pair, plan, handoff)
    if gate["blocked"]:
        raise ValueError(f"role or control withheld: {gate['blocked']}")
    jdk = Path(handoff["jdk"]["path"]).expanduser()
    os.environ.update(JAVA_HOME=str(jdk), PATH=str(jdk / "bin") + os.pathsep + os.environ["PATH"])
    job = os.environ["VERIFY_JOB_ID"]
    out = CASE / "runs" / job
    out.mkdir(parents=True, exist_ok=False)
    result = {"schema": "project-execution/v1", "url": pair["url"], "revisions": plan["revisions"], "job": job,
              "planSha256": digest((CASE / "plan.json").read_bytes()), "handoffSha256": digest((CASE / "handoff.json").read_bytes()),
              "roleAdmission": gate, "rows": []}
    operation = "Bind the registered caller and the original full-driver first stop"
    try:
        boundaries = driver_rows(plan, out)
        if driver_only:
            result["rows"] = boundaries
            return
        caller = plan["registration"]["caller"]
        check_file(caller)
        check_file(caller["source"])
        with tempfile.TemporaryDirectory(prefix="jackson-serial-return-") as temp:
            work = Path(temp)
            operation = "Bind the serial JVM readbacks to their original ordered runtime"
            run_public(plan, handoff, task, PUBLIC, out, work, result)
            runtime = load(out / "runtime.json")
            observations = load(out / "observations.json")
            operation = "Qualify the enumerated deque histories on the same caller binary"
            measure = case_helpers.load(ROOT / "verification/experiments/java-pr-fast-follow/measure.py")
            measure.trace(CASE, work / "classpath", runtime, jdk, out, work)
            report = out / "change-plan/result.json"
            if not report.is_file():
                raise ValueError(load(report.parent / "first-stop.json")["diagnostic"])
            if digest((work / "client.jar").read_bytes()) != caller["sha256"]:
                raise ValueError("the change-plan caller differs from the separately prepared archive")
            paired_claims(ROOT, report, CASE, plan, result, observations)
            operation = "Bind all Jackson classes reached by the paired histories"
            bindings = loaded_originals(load(report), report.parent, runtime, work / "classpath", task, caller)
            write(out / "serial-ownership-bindings.json", bindings)
        result["rows"].extend(boundaries)
    except Exception as exc:
        result["blocker"] = f"{operation}: {exc}"
        write(out / "first-stop.json", {"operation": operation, "reason": str(exc)})
        raise
    finally:
        write(out / "execution.json", result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work_key")
    parser.add_argument("--driver-receipts-only", action="store_true")
    args = parser.parse_args()
    main(args.work_key, args.driver_receipts_only)
