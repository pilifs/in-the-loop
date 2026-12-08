"""The review job of Commons Pool #452: the registered histories on both original pool archives, then T1.12.

Step one is the ordinary public comparison (`project_worker.run_public`): the two pins are rebuilt from the setup's
bundle, bound to its receipt, and each of the eleven histories of `public/comparison.json` runs in a JVM of its own
on each side. Step two gives the frozen monitor route the pool class of the same rebuilt archives
(`one_idle_place_coverage.py`) and writes, for each side, what the route answered. T1.12 gets one row a side: open at
the route's first stop, or the harness's reason when the attempt itself failed. Nothing here decides a claim.

    python3 review_idle_place.py WORK_KEY        as a verification job, on the readiness receipt of the plan's task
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

CLAIM = "T1.12"
BASELINE = ROOT / "verification/experiments/concurrency-transfer-10/frozen-baseline.json"


def coverage_rows(plan, handoff, jars, out, job):
    """One row a side for T1.12, from what the frozen route answered on that side's original pool class."""
    coverage = case_helpers.load(PUBLIC / "adapter/one_idle_place_coverage.py")
    baseline = load(BASELINE)
    jdk = Path(handoff["jdk"]["path"]).expanduser()
    folder = out / "one-idle-place-coverage"
    folder.mkdir()
    rows, stops = [], {}
    for side in ("parent", "fix"):
        receipt = f"runs/{job}/one-idle-place-coverage/{side}.json"
        started = time.monotonic()
        try:
            (jar,) = sorted((jars / side).glob("commons-pool2-*.jar"))
            record = coverage.attempt(jar, jdk, folder / f"{side}.javap.txt")
            if record["classSha256"] != plan["evidence"]["classSha256"][side]:
                raise ValueError(f"the rebuilt {side} archive holds another GenericObjectPool than the plan registers")
            record.update(side=side, revision=plan["revisions"][side], baseline=baseline["frozenAt"]["commit"] if isinstance(baseline.get("frozenAt"), dict)
                          else baseline.get("frozenAt"),
                          frozenFilesAtBaseline={name: baseline["files"].get(name) == sha for name, sha in record["frozenFiles"].items()
                                                 if name in baseline["files"]},
                          coverage={"states": 0, "transitions": 0, "schedules": 0, "witness": None},
                          wallSeconds=round(time.monotonic() - started, 3), peakProcessKiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
            if not all(record["frozenFilesAtBaseline"].values()):
                raise ValueError("a file of the frozen route differs from the registered baseline")
            write(folder / f"{side}.json", record)
            stop, past = record["firstStop"], record["program"]["explorationPastAdmission"]
            if stop is None:
                raise ValueError("the frozen route admitted the entry: its exploration is the next step and is not written here")
            other = record["entryAdmission"]["synchronized-map"]["reason"]
            blocker = (f"First stop, `{stop['class']}`: the frozen monitor route (`{record['route']}`) does not admit the entry `{record['entry']}`. "
                       f"Its counter model answers \"{stop['reason']}\" and its other model \"{other}\". No schedule was covered and no witness produced "
                       "(0 states, 0 transitions). ")
            if not past["admitted"] and "bytecodeIndex" in past:
                blocker += (f"With admission set aside, as a diagnostic that reaches no verdict, the route's stepper first refuses bytecode index {past['bytecodeIndex']} of "
                            f"`addObject()V`, `{past['instruction']} {past['operand']}`: \"{past['stepperReason']}\".")
            stops[side] = {"class": stop["class"], "owner": stop["owner"], "method": stop["method"], "reason": stop["reason"], "receipt": receipt,
                           "firstRefusedInstruction": {k: past.get(k) for k in ("bytecodeIndex", "instruction", "operand", "stepperReason")}}
        except Exception as error:  # the JVM observations of step one stand whatever happens to this attempt
            blocker = f"First stop, `harness`: the attempt to give the frozen monitor route this side's pool class failed. {type(error).__name__}: {error}"
            write(folder / f"{side}.json", {"schema": "one-idle-place-coverage/v1", "claim": CLAIM, "side": side, "harnessFailure": f"{type(error).__name__}: {error}"})
            stops[side] = {"class": "harness", "reason": str(error), "receipt": receipt}
        rows.append({"claim": CLAIM, "side": side, "kind": "open", "blocker": blocker, "receipt": receipt})
    write(out / "first-stop.json", {"claim": CLAIM, "operation": "Cover every schedule of two addObject() calls on the original pool class with the frozen monitor route",
                                    "sides": stops})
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
        with tempfile.TemporaryDirectory(prefix="pool-452-") as tmp:
            work = Path(tmp)
            operation = "Run the eleven registered histories on both original pool archives"
            run_public(plan, handoff, task, PUBLIC, out, work, execution)
            operation = "Give the frozen monitor route the original pool class of each side"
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
