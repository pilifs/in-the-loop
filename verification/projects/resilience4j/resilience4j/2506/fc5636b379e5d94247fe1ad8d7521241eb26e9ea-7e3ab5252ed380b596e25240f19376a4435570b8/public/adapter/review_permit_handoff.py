"""The review job of Resilience4j #2506: the registered histories on both original bulkhead archives, then X4.6.

Step one is the ordinary public comparison (`project_worker.run_public`): the two pins are rebuilt from the setup's
bundle, bound to its receipt, and each history of `public/comparison.json` runs in a JVM of its own on each side it is
registered for. Step two gives the frozen library the bulkhead's classes of the rebuilt fix archive
(`permit_handoff_coverage.py`) and writes what its routes answered. X4.6 (every interleaving of W1's cancel and the
holder's release) gets one row on the fix: open at the route's first stop, or the harness's reason when the attempt
itself failed. Step three reads the rebuilt parent archive for the entry the other claims need: a claim registered
for the fix alone gets a parent row that says the entry is absent there, with that reading as its receipt. Nothing
here decides a claim.

    python3 review_permit_handoff.py WORK_KEY     as a verification job, on the readiness receipt of the plan's task
"""
import json
import os
import resource
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path.cwd()
CASE = Path(__file__).resolve().parents[2]
PUBLIC = CASE / "public"
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))

import case_helpers  # noqa: E402
import project_environment  # noqa: E402
from project_evidence import digest, load, registered_plan, work_key, write  # noqa: E402
from project_worker import run_public  # noqa: E402

CLAIM = "X4.6"
OPERATION = "Cover every interleaving of W1.cancel(false) and the holder's releasePermission() on the original bulkhead classes with the frozen library"
BASELINE = ROOT / "verification/experiments/concurrency-transfer-10/frozen-baseline.json"
BULKHEAD = "io/github/resilience4j/bulkhead/Bulkhead"
SEMAPHORE = "io/github/resilience4j/bulkhead/internal/SemaphoreBulkhead"


def blocker(record):
    """The first stop of X4.6 on the fix, in words, from what the frozen routes answered."""
    stops, frame = record["firstStop"], record["frameRoute"]
    holder, canceller, expiry, lost = stops["holder"], stops["canceller"], stops["expiry"], stops["reservedPermitReturn"]
    if holder is None or canceller is None or lost is None:
        raise ValueError("a frozen route took a registered step of X4.6: the cover is the next step and is not written here")
    refused = frame["firstRefusedFromEntry"]
    admission = record["monitorRoute"]["entryAdmission"]
    name = lambda stop: stop["method"].split("(")[0]
    text = (f"First stop, `{holder['class']}`: `{holder['member']}` at bytecode index {holder['bytecodeIndex']} of `SemaphoreBulkhead.{name(holder)}`, "
            f"{holder['step']}, the first registered step of the holder. The frozen compiled-interval route (`{frame['route']}`) answers "
            f"\"{holder['reason']}\": it steps a store to a private local and the compare-and-set and exchange of an `Object[]` element through a "
            "VarHandle, and no method of `Semaphore`, `ConcurrentLinkedQueue`, `AtomicInteger` or `CompletableFuture`. The other actor stops at its first "
            f"registered step as well: `{canceller['member']}` at index {canceller['bytecodeIndex']} of `PendingPermission.{name(canceller)}` "
            f"(`{canceller['class']}`), {canceller['step']}. Of the {sum(frame['instructions'].values())} instructions of the {len(frame['methods'])} methods on "
            f"the three actors' paths the route steps {sum(frame['stepped'].values())}; from the holder's entry it first refuses bytecode index "
            f"{refused['holder']['bytecodeIndex']} (`{refused['holder']['instruction']}`). The instruction X4.7's diagnostic class leaves out is "
            f"`{lost['member']}` at index {lost['bytecodeIndex']} of `{name(lost)}` (`{lost['class']}`), {lost['step']}: the route has no step that "
            "could tell a drain with it from a drain without it, so the same route does not distinguish X4.7 either. ")
    if expiry is not None:
        text += (f"X4.4's third actor stops at `{expiry['member']}` at index {expiry['bytecodeIndex']} of `{name(expiry)}` (`{expiry['class']}`), "
                 f"{expiry['step']}. ")
    text += (f"The monitor route does not admit either entry (\"{admission['holder']['counter']['reason']}\"; "
             f"\"{admission['canceller']['counter']['reason']}\"). No interleaving was covered and no witness produced (0 states, 0 transitions).")
    return text, {**holder, "canceller": canceller, "expiry": expiry, "reservedPermitReturn": lost, "firstRefusedFromEntry": refused}


def coverage_row(plan, handoff, jars, out, job, name):
    """One row for X4.6 on the fix, from what the frozen routes answered on its original classes."""
    coverage = case_helpers.load(PUBLIC / "adapter/permit_handoff_coverage.py")
    baseline = load(BASELINE)
    jdk = Path(handoff["jdk"]["path"]).expanduser()
    folder = out / "permit-handoff-coverage"
    folder.mkdir()
    receipt = f"runs/{job}/permit-handoff-coverage/fix.json"
    started = time.monotonic()
    try:
        record = coverage.attempt(jars / "fix" / name, jdk, folder / "fix.javap.txt")
        for member, registered in plan["evidence"]["bulkheadMembers"].items():
            if member in record["classSha256"] and registered["fix"] != record["classSha256"][member]:
                raise ValueError(f"the rebuilt fix archive holds another {member} than the plan registers")
        record.update(side="fix", revision=plan["revisions"]["fix"],
                      baseline=baseline["frozenAt"]["commit"] if isinstance(baseline.get("frozenAt"), dict) else baseline.get("frozenAt"),
                      frozenFilesAtBaseline={file: baseline["files"].get(file) == sha for file, sha in record["frozenFiles"].items()
                                             if file in baseline.get("files", {})},
                      wallSeconds=round(time.monotonic() - started, 3), peakProcessKiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        if not all(record["frozenFilesAtBaseline"].values()):
            raise ValueError("a file of the frozen routes differs from the registered baseline")
        write(folder / "fix.json", record)
        text, stop = blocker(record)
        stops = {"fix": {**stop, "receipt": receipt}}
    except Exception as error:  # the JVM observations of step one stand whatever happens to this attempt
        text = f"First stop, `harness`: the attempt to give the frozen library the fix's bulkhead classes failed. {type(error).__name__}: {error}"
        write(folder / "fix.json", {"schema": "permit-handoff-coverage/v1", "claims": [CLAIM], "side": "fix", "harnessFailure": f"{type(error).__name__}: {error}"})
        stops = {"fix": {"class": "harness", "reason": str(error), "receipt": receipt}}
    write(out / "first-stop.json", {"claims": [{"claim": CLAIM, "operation": OPERATION, "sides": stops}]})
    return {"claim": CLAIM, "side": "fix", "kind": "open", "blocker": text, "receipt": receipt}


def parent_rows(plan, jars, out, job, name, measured):
    """A parent row for each claim registered for the fix alone: the entry it needs, read in the rebuilt parent archive."""
    from targets import runtime_jar
    archive = jars / "parent" / name
    declared = {}
    for owner in (BULKHEAD, SEMAPHORE):
        data = runtime_jar.read_class(archive, owner)
        _, bodies, _ = runtime_jar._declarations(data, with_code=True)
        declared[owner] = sorted({key[0] for key in bodies})
    reading = {"schema": "permit-handoff-applicability/v1", "side": "parent", "revision": plan["revisions"]["parent"],
               "archiveSha256": digest(archive.read_bytes()),
               "declaresAcquirePermissionAsync": {owner.replace("/", "."): "acquirePermissionAsync" in names for owner, names in declared.items()},
               "pendingPermissionClass": runtime_jar.read_class(archive, SEMAPHORE + "$PendingPermission") is not None,
               "methods": {owner.replace("/", "."): names for owner, names in declared.items()}}
    receipt = f"runs/{job}/permit-handoff-coverage/parent.json"
    write(out / "permit-handoff-coverage/parent.json", reading)
    if any(reading["declaresAcquirePermissionAsync"].values()) or reading["pendingPermissionClass"]:
        raise ValueError("the rebuilt parent archive declares the asynchronous entry the plan registers as absent")
    text = ("Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no "
            "`SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller.")
    return [{"claim": claim["id"], "side": "parent", "kind": "open", "blocker": text, "receipt": receipt}
            for claim in plan["claims"] if (claim["id"], "parent") not in measured and "parent" not in claim.get("expected", {})]


def review():
    pair = load(CASE / "comparison.json")
    plan = registered_plan(CASE, pair)
    handoff = load(CASE / "handoff.json")
    task = next(row for row in handoff["tasks"] if row["task"] == plan["route"]["setupTask"])
    if (work_key(ROOT, CASE) != sys.argv[1] or handoff["url"] != plan["url"] or handoff["revisions"] != plan["revisions"]
            or digest((ROOT / handoff["lock"]).read_bytes()) != handoff["lockSha256"] or os.environ["ITL_READINESS_KEY"] != task["receiptKey"]):
        raise ValueError("The job inputs differ from the registered comparison or readiness task")
    case_helpers.refuse_ambiguous(ROOT, CASE)
    job = os.environ["VERIFY_JOB_ID"]
    out = CASE / "runs" / job
    out.mkdir(parents=True, exist_ok=False)
    gate = project_environment.admission(ROOT, pair, plan, handoff)
    execution = {"schema": "project-execution/v1", "url": pair["url"], "revisions": plan["revisions"], "job": job,
                 "planSha256": digest((CASE / "plan.json").read_bytes()), "handoffSha256": digest((CASE / "handoff.json").read_bytes()),
                 "roleAdmission": gate, "rows": []}
    operation = "Admit the registered inputs and toolchains"
    try:
        if gate["blocked"]:
            raise ValueError(str(gate["blocked"]))
        with tempfile.TemporaryDirectory(prefix="resilience4j-2506-") as tmp:
            work = Path(tmp)
            operation = "Run the registered histories on both original bulkhead archives"
            run_public(plan, handoff, task, PUBLIC, out, work, execution)
            name = Path(plan["evidence"]["runtimeOrder"][0]).name
            operation = "Give the frozen library the original bulkhead classes of the fix"
            execution["rows"].append(coverage_row(plan, handoff, work / "classpath", out, job, name))
            execution["scheduleCoverage"] = "first-stop.json"
            operation = "Read the parent archive for the asynchronous entry"
            measured = {(row["claim"], row["side"]) for row in execution["rows"]}
            execution["rows"] += parent_rows(plan, work / "classpath", out, job, name, measured)
    except Exception as error:
        execution["blocker"] = f"{operation}. {error}"
        if not (out / "first-stop.json").exists():
            write(out / "first-stop.json", {"operation": operation, "reason": str(error)})
        raise
    finally:
        write(out / "execution.json", execution)
    print(json.dumps({"job": job, "rows": len(execution["rows"]), "measurement": execution.get("measurement")}, indent=1)[:2000])


if __name__ == "__main__":
    review()
