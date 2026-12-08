"""The review job of Pulsar #25988: the registered histories on both original managed-ledger archives, then T2.9 and T2.10.

Step one is the ordinary public comparison (`project_worker.run_public`): the two pins are rebuilt from the setup's
bundle, bound to its receipt, and each of the eight histories of `public/comparison.json` runs in a JVM of its own on
each side. Step two gives the frozen library the manager class of the same rebuilt archives
(`shared_eviction_coverage.py`) and writes, for each side, what its routes answered. T2.9 and T2.10 get one row a
side each: open at the route's first stop, or the harness's reason when the attempt itself failed. Nothing here
decides a claim.

    python3 review_shared_eviction.py WORK_KEY     as a verification job, on the readiness receipt of the plan's task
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

CLAIMS = {"T2.9": "Cover every schedule of two triggerEvictionWhenNeeded() calls on the original manager class with the frozen library",
          "T2.10": "Check the per-installation ownership rule on the original steps of an eviction epoch with the frozen library"}
BASELINE = ROOT / "verification/experiments/concurrency-transfer-10/frozen-baseline.json"
ARCHIVE = "managed-ledger-*.jar"


def blocker(claim, record):
    """The first stop of one claim on one side, in words, from what the frozen routes answered."""
    stop = record["firstStop"][claim]
    if stop is None:
        raise ValueError(f"the frozen route stepped the first registered step of {claim}: the cover is the next step and is not written here")
    frame, monitor = record["frameRoute"], record["monitorRoute"]["entryAdmission"]
    entry = record["entry"].split("#")[1]
    text = (f"First stop, `{stop['class']}`: `{stop['member']}` at bytecode index {stop['bytecodeIndex']} of `{stop['method']}`, the {stop['step']}. "
            f"The frozen compiled-interval route (`{frame['route']}`) answers \"{stop['reason']}\": it steps a local reference store and the "
            "compare-and-set and exchange of an `Object[]` element through a VarHandle, and no method of a `java.util.concurrent` class. ")
    if claim == "T2.9":
        text += (f"Of the {frame['instructions'][entry]} instructions of the entry it steps {frame['stepped'][entry]}, and from the entry it first refuses "
                 f"bytecode index {frame['firstRefusedFromEntry']['bytecodeIndex']} (`{frame['firstRefusedFromEntry']['instruction']}`). "
                 f"The monitor route does not admit the entry either (\"{monitor['counter']['reason']}\"). "
                 "No schedule was covered and no witness produced (0 states, 0 transitions).")
    else:
        text += ("The per-installation rule (`lib/python/slot_permission.py`, `slot_refinement.py`) checks a concrete successor graph, and none "
                 "can be built from this class while its installation, submission, completion and clearing are refused. No certificate was "
                 "produced, so no bound was removed: neither the history bound nor the actor bound.")
    return text, stop


def coverage_rows(plan, handoff, jars, out, job):
    """One row a side for T2.9 and for T2.10, from what the frozen routes answered on that side's original class."""
    coverage = case_helpers.load(PUBLIC / "adapter/shared_eviction_coverage.py")
    baseline = load(BASELINE)
    jdk = Path(handoff["jdk"]["path"]).expanduser()
    folder = out / "shared-eviction-coverage"
    folder.mkdir()
    rows, stops = [], {claim: {} for claim in CLAIMS}
    for side in ("parent", "fix"):
        receipt = f"runs/{job}/shared-eviction-coverage/{side}.json"
        started = time.monotonic()
        try:
            (jar,) = sorted((jars / side).glob(ARCHIVE))
            record = coverage.attempt(jar, jdk, folder / f"{side}.javap.txt")
            if record["classSha256"] != plan["evidence"]["classSha256"][side]:
                raise ValueError(f"the rebuilt {side} archive holds another RangeEntryCacheManagerImpl than the plan registers")
            record.update(side=side, revision=plan["revisions"][side],
                          baseline=baseline["frozenAt"]["commit"] if isinstance(baseline.get("frozenAt"), dict) else baseline.get("frozenAt"),
                          frozenFilesAtBaseline={name: baseline["files"].get(name) == sha for name, sha in record["frozenFiles"].items()
                                                 if name in baseline.get("files", {})},
                          wallSeconds=round(time.monotonic() - started, 3), peakProcessKiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
            if not all(record["frozenFilesAtBaseline"].values()):
                raise ValueError("a file of the frozen routes differs from the registered baseline")
            write(folder / f"{side}.json", record)
            for claim in CLAIMS:
                text, stop = blocker(claim, record)
                stops[claim][side] = {**stop, "receipt": receipt}
                rows.append({"claim": claim, "side": side, "kind": "open", "blocker": text, "receipt": receipt})
        except Exception as error:  # the JVM observations of step one stand whatever happens to this attempt
            text = f"First stop, `harness`: the attempt to give the frozen library this side's manager class failed. {type(error).__name__}: {error}"
            write(folder / f"{side}.json", {"schema": "shared-eviction-coverage/v1", "claims": list(CLAIMS), "side": side,
                                            "harnessFailure": f"{type(error).__name__}: {error}"})
            for claim in CLAIMS:
                stops[claim][side] = {"class": "harness", "reason": str(error), "receipt": receipt}
                rows.append({"claim": claim, "side": side, "kind": "open", "blocker": text, "receipt": receipt})
    write(out / "first-stop.json", {"claims": [{"claim": claim, "operation": CLAIMS[claim], "sides": stops[claim]} for claim in CLAIMS]})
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
        with tempfile.TemporaryDirectory(prefix="pulsar-25988-") as tmp:
            work = Path(tmp)
            operation = "Run the eight registered histories on both original managed-ledger archives"
            run_public(plan, handoff, task, PUBLIC, out, work, execution)
            operation = "Give the frozen library the original manager class of each side"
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
