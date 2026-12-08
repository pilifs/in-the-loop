"""The review job of Hadoop #8518: the registered histories on both original hadoop-common archives, then T4.7.

Step one is the ordinary public comparison (`project_worker.run_public`): the two pins are rebuilt from the setup's
bundle, bound to its receipt, and each history of `public/comparison.json` runs in a JVM of its own on each side.
Step two gives the frozen monitor route the helper class of the same rebuilt archives
(`larger_zero_buffer_coverage.py`) and writes, for each side, what the route answered. T4.7 gets one row a side:
open at the route's first stop, or the harness's reason when the attempt itself failed. Two records are kept beside
them: that the landed test the caller compiles is the pinned blob, unchanged, and what the project's own test run of
this job's rebuild reported. Nothing here decides a claim.

    python3 review_larger_zero_buffer.py WORK_KEY     as a verification job, on the readiness receipt of the plan's task
"""
import hashlib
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

CLAIM = "T4.7"
BASELINE = ROOT / "verification/experiments/concurrency-transfer-10/frozen-baseline.json"
LANDED_TEST = "hadoop-common-project/hadoop-common/src/test/java/org/apache/hadoop/io/erasurecode/rawcoder/TestCoderUtil.java"
TEST_COPY = PUBLIC / "caller/org/apache/hadoop/io/erasurecode/rawcoder/TestCoderUtil.java"


def landed_test_source(out):
    """The test T4.6 runs is the landing's own file: the copy the caller compiles has the blob id the routing pins."""
    routing = load(CASE / "routing.json")
    pinned = next(f["blob"] for row in routing["rows"] for f in row["files"] if f["side"] == "fix" and f["path"] == LANDED_TEST)
    data = TEST_COPY.read_bytes()
    blob = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
    write(out / "landed-test-source.json", {"claim": "T4.6", "path": LANDED_TEST, "revision": routing["revisions"]["fix"], "pinnedBlob": pinned,
                                            "copy": str(TEST_COPY.relative_to(CASE)), "copyBlob": blob, "copySha256": digest(data), "unchanged": blob == pinned})
    if blob != pinned:
        raise ValueError("the landed test the caller compiles is not the blob the routing pins")


def project_test_runs(build, out):
    """What the task's own steps, run again by this job, reported for the landed test class under the project's runner."""
    kept = {}
    for side in ("fix", "parent"):
        report = build / f"tests-{side}.json"
        if report.is_file():
            record = load(report)
            kept[side] = {k: record.get(k) for k in ("revision", "step", "landedClasses", "tests", "failures", "errors", "skipped", "failing", "buildExit")}
    if kept:
        write(out / "landed-test-by-project-runner.json", {"claim": "T4.6", "what": "the setup task's steps as this job ran them again: the landed test "
              "class at the landing, and the test class as the parent holds it at the parent", "sides": kept})


def coverage_rows(plan, handoff, jars, out, job):
    """One row a side for T4.7, from what the frozen route answered on that side's original helper class."""
    coverage = case_helpers.load(PUBLIC / "adapter/larger_zero_buffer_coverage.py")
    baseline = load(BASELINE)
    jdk = Path(handoff["jdk"]["path"]).expanduser()
    folder = out / "larger-zero-buffer-coverage"
    folder.mkdir()
    rows, stops = [], {}
    for side in ("parent", "fix"):
        receipt = f"runs/{job}/larger-zero-buffer-coverage/{side}.json"
        started = time.monotonic()
        try:
            (jar,) = sorted((jars / side).glob("hadoop-common-*.jar"))
            record = coverage.attempt(jar, jdk, folder / f"{side}.javap.txt")
            if record["classSha256"] != plan["evidence"]["classSha256"][side]:
                raise ValueError(f"the rebuilt {side} archive holds another CoderUtil than the plan registers")
            record.update(side=side, revision=plan["revisions"][side], baseline=baseline["frozenAt"]["commit"],
                          frozenFilesAtBaseline={name: baseline["files"].get(name) == sha for name, sha in record["frozenFiles"].items()
                                                 if name in baseline["files"]},
                          coverage={"states": 0, "transitions": 0, "schedules": 0, "witness": None},
                          wallSeconds=round(time.monotonic() - started, 3), peakProcessKiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
            if not all(record["frozenFilesAtBaseline"].values()):
                raise ValueError("a file of the frozen route differs from the registered baseline")
            write(folder / f"{side}.json", record)
            stop, past, reading = record["firstStop"], record["program"]["explorationPastAdmission"], record["entryReading"]
            if stop is None:
                raise ValueError("the frozen route admitted the entry: its exploration is the next step and is not written here")
            other = record["entryAdmission"]["synchronized-map"]["reason"]
            blocker = (f"First stop, `{stop['class']}`: the frozen monitor route (`{record['route']}`) does not admit the entry `{record['entry']}`. "
                       f"Its counter model answers \"{stop['reason']}\" and its other model \"{other}\". No schedule was covered and no witness produced "
                       "(0 states, 0 transitions). ")
            if not past["admitted"] and "bytecodeIndex" in past:
                blocker += (f"With admission set aside, as a diagnostic that reaches no verdict, the route's stepper first refuses bytecode index {past['bytecodeIndex']} of "
                            f"`{stop['method']}`, `{past['instruction']} {past['operand']}`: \"{past['stepperReason']}\". Asked about each instruction alone it "
                            f"steps {reading['admittedAlone']} of {reading['count']}; ")
                enters = [r for r in reading["refusedAlone"] if r["instruction"] == "monitorenter"]
                if enters:
                    blocker += f"the class monitor at index {enters[0]['bytecodeIndex']} answers \"{enters[0]['reason']}\". "
            memory = record["memoryModelRoute"]
            if not memory["admitted"]:
                blocker += f"The read-source route (`{memory['route']}`) answers \"{memory['reason']}\", so the plain read outside the monitor has no memory-model evidence."
            stops[side] = {"class": stop["class"], "owner": stop["owner"], "method": stop["method"], "reason": stop["reason"], "receipt": receipt,
                           "firstRefusedInstruction": {k: past.get(k) for k in ("bytecodeIndex", "instruction", "operand", "stepperReason")},
                           "steppedAlone": f"{reading['admittedAlone']} of {reading['count']}", "memoryModelRoute": memory.get("reason")}
        except Exception as error:  # the JVM observations of step one stand whatever happens to this attempt
            blocker = f"First stop, `harness`: the attempt to give the frozen monitor route this side's helper class failed. {type(error).__name__}: {error}"
            write(folder / f"{side}.json", {"schema": "larger-zero-buffer-coverage/v1", "claim": CLAIM, "side": side, "harnessFailure": f"{type(error).__name__}: {error}"})
            stops[side] = {"class": "harness", "reason": str(error), "receipt": receipt}
        rows.append({"claim": CLAIM, "side": side, "kind": "open", "blocker": blocker, "receipt": receipt})
    write(out / "first-stop.json", {"claim": CLAIM, "operation": "Cover every schedule of two getEmptyChunk(int) calls on the original helper class with the frozen monitor route",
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
        operation = "Check that the landed test the caller compiles is the pinned blob"
        landed_test_source(out)
        with tempfile.TemporaryDirectory(prefix="hadoop-8518-") as tmp:
            work = Path(tmp)
            operation = "Run the registered histories on both original hadoop-common archives"
            run_public(plan, handoff, task, PUBLIC, out, work, execution)
            project_test_runs(work / "build", out)
            operation = "Give the frozen monitor route the original helper class of each side"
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
