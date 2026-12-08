"""The review job of Vert.x #6112: the registered histories on both original vertx-core archives, then T5.7 to T5.9.

Step one is the ordinary public comparison (`project_worker.run_public`): the two pins are rebuilt from the setup's
bundle, bound to its receipt, and each history of `public/comparison.json` runs in a JVM of its own on each side.
Step two gives the frozen library the pool class of the same rebuilt archives, in both bindings
(`published_link_coverage.py`), and writes for each side what its routes answered. T5.7 (every schedule of the
ordinary class), T5.8 (the same on the Java 21 class) and T5.9 (the memory-model qualification) get one row a side
each: open at the route's first stop, or the harness's reason when the attempt itself failed. Nothing here decides
a claim.

    python3 review_published_link.py WORK_KEY     as a verification job, on the readiness receipt of the plan's task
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

CLAIMS = {"T5.7": ("ordinary", "Cover every schedule of one releasePooled and one acquirePooled on the original ordinary pool class with the frozen library"),
          "T5.8": ("v3", "Cover every schedule of one releasePooled and one acquirePooled on the original Java 21 pool class with the frozen library"),
          "T5.9": ("ordinary", "Qualify the plain link store before the publishing compare-and-set under the Java memory model with the frozen library")}
MEMBERS = {"ordinary": "Jackson 2", "v3": "Jackson 3"}
BASELINE = ROOT / "verification/experiments/concurrency-transfer-10/frozen-baseline.json"


def blocker(claim, record):
    """The first stop of one claim on one side, in words, from what the frozen routes answered."""
    stops, frame = record["firstStop"], record["frameRoute"]
    release, acquire = record["entries"]["release"], record["entries"]["acquire"]
    if stops["release"] is None or stops["acquire"] is None or record["memoryModelRoute"]["admitted"]:
        raise ValueError(f"a frozen route took the first registered step of {claim}: the cover is the next step and is not written here")
    head, select, store, read = stops["release"], stops["acquire"], stops["linkStore"], stops["linkRead"]
    if claim == "T5.9":
        memory = record["memoryModelRoute"]
        publish = next(r for r in record["domainSteps"] if r["step"] == "publishing compare-and-set")
        return (f"First stop, `memory`: the frozen read-source route (`{memory['route']}`), the one frozen route that derives a happens-before order between a "
                f"volatile read and a plain read, answers \"{memory['reason']}\" for `{record['class']}` with the entries `{release}` and `{acquire}`: the pool "
                "implements `RecyclerPool` and is not final, and the route has no step for a cell of an `AtomicReferenceArray` or for a plain field of another "
                f"object. The accesses the claim binds are refused by the compiled-interval route as well: the publishing compare-and-set (`{publish['member']}` "
                f"at bytecode index {publish['bytecodeIndex']} of the release, `{publish['class']}`), the plain store of the new head's link (`putfield` at index "
                f"{store['bytecodeIndex']} of the release, `{store['class']}`) and the plain read of the head's link (`getfield` at index {read['bytecodeIndex']} of "
                "the acquire). No read-source set was enumerated and no race check ran, so nothing is qualified under the Java memory model for this revision."), \
            {"class": "memory", "owner": record["class"], "route": memory["route"], "reason": memory["reason"], "entries": [release, acquire],
             "publishingCompareAndSet": {k: publish[k] for k in ("method", "bytecodeIndex", "member", "class", "reason")}, "linkStore": store, "linkRead": read}
    monitor = record["monitorRoute"]["entryAdmission"][release]["counter"]["reason"]
    text = (f"First stop, `{head['class']}`: `{head['member']}` at bytecode index {head['bytecodeIndex']} of `{head['method']}`, the release's {head['step']}. "
            f"The frozen compiled-interval route (`{frame['route']}`) answers \"{head['reason']}\": it steps a store to a private local and the compare-and-set "
            "and exchange of an `Object[]` element through a VarHandle, and no method of `AtomicReferenceArray`. "
            f"Of the {frame['instructions'][release]} instructions of the release it steps {frame['stepped'][release]} and of the "
            f"{frame['instructions'][acquire]} of the acquire {frame['stepped'][acquire]}; from each entry it first refuses bytecode index "
            f"{frame['firstRefusedFromEntry'][release]['bytecodeIndex']} (`{frame['firstRefusedFromEntry'][release]['instruction']}`, "
            f"`{frame['firstRefusedFromEntry'][acquire]['instruction']}`). The acquire's first registered step is the {select['step']}, `{select['member']}` at "
            f"index {select['bytecodeIndex']} (`{select['class']}`), and its head read is the same `AtomicReferenceArray.get`. The plain store of the new "
            f"head's link, the step the change moves, is the `putfield` at index {store['bytecodeIndex']} of the release (`{store['class']}`): the route's one "
            f"store is a private local, not a field of a shared node. The monitor route does not admit either entry (\"{monitor}\"), and the public-entry "
            f"binding refuses the acquire (\"{record['publicEntry'].get('reason')}\"). No schedule was covered and no witness produced (0 states, 0 transitions).")
    return text, {**head, "acquire": select, "linkStore": store, "firstRefusedFromEntry": frame["firstRefusedFromEntry"]}


def coverage_rows(plan, handoff, jars, out, job):
    """One row a side for T5.7, T5.8 and T5.9, from what the frozen routes answered on that side's original classes."""
    coverage = case_helpers.load(PUBLIC / "adapter/published_link_coverage.py")
    baseline = load(BASELINE)
    jdk = Path(handoff["jdk"]["path"]).expanduser()
    folder = out / "published-link-coverage"
    folder.mkdir()
    rows, stops = [], {claim: {} for claim in CLAIMS}
    for side in ("parent", "fix"):
        (name,) = plan["environments"]["observation"]["artifacts"][side]
        for binding in ("ordinary", "v3"):
            receipt = f"runs/{job}/published-link-coverage/{side}.{binding}.json"
            mine = [claim for claim, (bound, _) in CLAIMS.items() if bound == binding]
            started = time.monotonic()
            try:
                record = coverage.attempt(jars / side / name, jdk, binding, folder / f"{side}.{binding}.javap.txt")
                registered = plan["evidence"]["classMembersSha256"][MEMBERS[binding]]
                if (registered[record["archiveEntry"]][side] != record["classSha256"]
                        or registered[record["archiveEntry"].replace(".class", "$Node.class")][side] != record["nodeClassSha256"]):
                    raise ValueError(f"the rebuilt {side} archive holds another {binding} pool class or node than the plan registers")
                record.update(side=side, revision=plan["revisions"][side],
                              baseline=baseline["frozenAt"]["commit"] if isinstance(baseline.get("frozenAt"), dict) else baseline.get("frozenAt"),
                              frozenFilesAtBaseline={name: baseline["files"].get(name) == sha for name, sha in record["frozenFiles"].items()
                                                     if name in baseline.get("files", {})},
                              wallSeconds=round(time.monotonic() - started, 3), peakProcessKiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
                if not all(record["frozenFilesAtBaseline"].values()):
                    raise ValueError("a file of the frozen routes differs from the registered baseline")
                write(folder / f"{side}.{binding}.json", record)
                for claim in mine:
                    text, stop = blocker(claim, record)
                    stops[claim][side] = {**stop, "receipt": receipt}
                    rows.append({"claim": claim, "side": side, "kind": "open", "blocker": text, "receipt": receipt})
            except Exception as error:  # the JVM observations of step one stand whatever happens to this attempt
                text = f"First stop, `harness`: the attempt to give the frozen library this side's {binding} pool class failed. {type(error).__name__}: {error}"
                write(folder / f"{side}.{binding}.json", {"schema": "published-link-coverage/v1", "claims": mine, "side": side, "binding": binding,
                                                          "harnessFailure": f"{type(error).__name__}: {error}"})
                for claim in mine:
                    stops[claim][side] = {"class": "harness", "reason": str(error), "receipt": receipt}
                    rows.append({"claim": claim, "side": side, "kind": "open", "blocker": text, "receipt": receipt})
    rows.sort(key=lambda row: (row["claim"], row["side"] != "parent"))
    write(out / "first-stop.json", {"claims": [{"claim": claim, "binding": CLAIMS[claim][0], "operation": CLAIMS[claim][1], "sides": stops[claim]} for claim in CLAIMS]})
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
        with tempfile.TemporaryDirectory(prefix="vertx-6112-") as tmp:
            work = Path(tmp)
            operation = "Run the twenty registered histories on both original vertx-core archives"
            run_public(plan, handoff, task, PUBLIC, out, work, execution)
            operation = "Give the frozen library the original pool classes of each side"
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
