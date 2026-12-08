"""The review job of JUnit #6261: the registered histories on both original junit-platform-engine archives, then T6.8.

Step one is the ordinary public comparison (`project_worker.run_public`): the two pins are rebuilt from the setup's
bundle, bound to its receipt, and each history of `public/comparison.json` runs in a JVM of its own on each side.
Step two gives the frozen library the store's classes of the same rebuilt archives (`pending_value_coverage.py`) and
writes for each side what its routes answered. T6.8 (every path of the one actor's call whose creator asks again)
gets one row a side: open at the route's first stop, or the harness's reason when the attempt itself failed. Nothing
here decides a claim.

    python3 review_pending_value.py WORK_KEY     as a verification job, on the readiness receipt of the plan's task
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

CLAIM = "T6.8"
OPERATION = "Cover every path of one computeIfAbsent whose creator asks for the same key on the original store classes with the frozen library"
BASELINE = ROOT / "verification/experiments/concurrency-transfer-10/frozen-baseline.json"


def blocker(record):
    """The first stop of T6.8 on one side, in words, from what the frozen routes answered."""
    stops, frame = record["firstStop"], record["frameRoute"]
    head, wait, reject, guard = stops["first"], stops["taskWait"], stops["rejection"], stops["guard"]
    if head is None or wait is None:
        raise ValueError("a frozen route took the first registered step of T6.8: the cover is the next step and is not written here")
    refused = frame["firstRefusedFromEntry"]
    monitor = record["monitorRoute"]["entryAdmission"]["counter"]["reason"]
    callback = record["callbackRoute"]
    text = (f"First stop, `{head['class']}`: `{head['member']}` at bytecode index {head['bytecodeIndex']} of `{head['method'].split('(')[0]}`, the outer "
            f"call's {head['step']}, which the entry `computeIfAbsent` reaches through its `{head['reachedThrough']['instruction']}` at index "
            f"{head['reachedThrough']['bytecodeIndex']}. The frozen compiled-interval route (`{frame['route']}`) answers \"{head['reason']}\": it steps a "
            "store to a private local and the compare-and-set and exchange of an `Object[]` element through a VarHandle, and no method of "
            f"`ConcurrentMap`, whose object here is a `ConcurrentHashMap`. Of the {sum(frame['instructions'].values())} instructions of the {len(frame['methods'])} methods on the call's path it steps "
            f"{sum(frame['stepped'].values())}; from the entry it first refuses bytecode index {refused['bytecodeIndex']} (`{refused['instruction']}`). "
            f"The wait the claim is about is `{wait['member']}` at index {wait['bytecodeIndex']} of `DeferredSupplier.{wait['method'].split('(')[0]}` "
            f"(`{wait['class']}`): the library has no blocked actor and no wait-for edge outside its checker's own graphs, and no summary of `FutureTask`. ")
    if reject is not None:
        text += (f"The guard the change adds starts at the `{guard['instruction']}` of the supplier's runner at index {guard['bytecodeIndex']} of "
                 f"`rejectSimpleDeadlock` (`{guard['class']}`), and its rejection is `{reject['member']}` at index {reject['bytecodeIndex']} (`{reject['class']}`): "
                 "the throw and its unwinding through the creator have no compiled step. ")
    else:
        text += "This revision's supplier declares no `rejectSimpleDeadlock` and no runner field: there is no guard to step. "
    text += (f"The monitor route does not admit the entry (\"{monitor}\"), and the callback binding refuses the method that calls the creator "
             f"(\"{callback['callerAdmission'].get('reason')}\"). No path was covered and no witness produced (0 states, 0 transitions).")
    return text, {**head, "taskWait": wait, "rejection": reject, "guard": guard, "firstRefusedFromEntry": refused}


def coverage_rows(plan, handoff, jars, out, job):
    """One row a side for T6.8, from what the frozen routes answered on that side's original classes."""
    coverage = case_helpers.load(PUBLIC / "adapter/pending_value_coverage.py")
    baseline = load(BASELINE)
    jdk = Path(handoff["jdk"]["path"]).expanduser()
    folder = out / "pending-value-coverage"
    folder.mkdir()
    name = Path(plan["evidence"]["runtimeOrder"][0]).name
    rows, stops = [], {}
    for side in ("parent", "fix"):
        receipt = f"runs/{job}/pending-value-coverage/{side}.json"
        started = time.monotonic()
        try:
            record = coverage.attempt(jars / side / name, jdk, folder / f"{side}.javap.txt")
            for member, registered in plan["evidence"]["engineMembers"].items():
                if registered[side] != record["classSha256"][member]:
                    raise ValueError(f"the rebuilt {side} archive holds another {member} than the plan registers")
            record.update(side=side, revision=plan["revisions"][side],
                          baseline=baseline["frozenAt"]["commit"] if isinstance(baseline.get("frozenAt"), dict) else baseline.get("frozenAt"),
                          frozenFilesAtBaseline={file: baseline["files"].get(file) == sha for file, sha in record["frozenFiles"].items()
                                                 if file in baseline.get("files", {})},
                          wallSeconds=round(time.monotonic() - started, 3), peakProcessKiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
            if not all(record["frozenFilesAtBaseline"].values()):
                raise ValueError("a file of the frozen routes differs from the registered baseline")
            write(folder / f"{side}.json", record)
            text, stop = blocker(record)
            stops[side] = {**stop, "receipt": receipt}
        except Exception as error:  # the JVM observations of step one stand whatever happens to this attempt
            text = f"First stop, `harness`: the attempt to give the frozen library this side's store classes failed. {type(error).__name__}: {error}"
            write(folder / f"{side}.json", {"schema": "pending-value-coverage/v1", "claims": [CLAIM], "side": side, "harnessFailure": f"{type(error).__name__}: {error}"})
            stops[side] = {"class": "harness", "reason": str(error), "receipt": receipt}
        rows.append({"claim": CLAIM, "side": side, "kind": "open", "blocker": text, "receipt": receipt})
    write(out / "first-stop.json", {"claims": [{"claim": CLAIM, "operation": OPERATION, "sides": stops}]})
    return rows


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
        with tempfile.TemporaryDirectory(prefix="junit-6261-") as tmp:
            work = Path(tmp)
            operation = "Run the registered histories on both original junit-platform-engine archives"
            run_public(plan, handoff, task, PUBLIC, out, work, execution)
            operation = "Give the frozen library the original store classes of each side"
            execution["rows"] += coverage_rows(plan, handoff, work / "classpath", out, job)
            execution["scheduleCoverage"] = "first-stop.json"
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
