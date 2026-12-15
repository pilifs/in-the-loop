"""The review job of JUnit #6261's reassessment `schedule-cover-2`: the thirteen registered store histories on both
original junit-platform-engine archives, then the schedule explorations of a creator that asks for its own value (T6.8)
and of a second requester (T6.15) on assessor version 3.

Step one is the ordinary public comparison (`project_worker.run_public`): the two pins are rebuilt from the setup's
bundle, bound to its receipt, and each history of `public/comparison.json` runs in a JVM of its own on each side. The
caller and its histories are Round 1's and Round 2's, byte for byte.

Step two gives the same rebuilt archives to the schedule explorer (`examples/tools/targets/schedule_explorer.py`,
assessor version 3, frozen at `daca331e46`), once a claim and side:

- T6.8, `OwnValueRequestRejectedBeforeWaiting`: one actor whose creator asks the store for the key it is creating
  (preregistered limit 20,000 runs a side);
- T6.15, `SecondRequesterReceivesTheCreatedValue`: a creator and a second requester let in from inside the creator
  (preregistered limit 300 runs a side, explored side by side).

No diagnostic with another controller is run: the registered native effect behind `MethodHandle.linkTo*` is now part
of the landed shared controller. Beside each receipt this step keeps `check.json` (read from the explorer's own receipt
and run records alone, with zero extra JVM runs): the independent checker's summary; where the controller refused (if
any remaining unsupported instruction or transition-budget stop is met); for T6.8, whether the guard threw before any
wait on the fix and whether the blocked terminal on the parent parks the actor on a `FutureTask` running on its own
stack; and for T6.15, return orders, `FutureTask.outcome` publication order, and any explored runs in which B parked
on A's `FutureTask` and resumed after `finishCompletion`.

    python3 review_own_value_request_schedules.py WORK_KEY     as a verification job, on the readiness receipt of the plan's task
"""
import gzip
import json
import os
import resource
import shutil
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path.cwd()
CASE = Path(__file__).resolve().parents[2]
PUBLIC = CASE / "public"
for extra in (ROOT / "llm-dlc/tools", ROOT / "examples/tools", ROOT / "lib/python"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

import case_helpers  # noqa: E402
import project_environment  # noqa: E402
from project_evidence import digest, load, registered_plan, work_key, write  # noqa: E402
from project_worker import run_public  # noqa: E402

ORDER = [("T6.8", "fix"), ("T6.8", "parent"), ("T6.15", "fix"), ("T6.15", "parent")]
DEFAULT_RUN_LIMIT = 20000
STORE = "org.junit.platform.engine.support.store.NamespacedHierarchicalStore"
SUPPLIER = STORE + "$DeferredSupplier"
TASK = "java.util.concurrent.FutureTask"
SHOWN = ("org.junit.platform.engine.support.store", "org.junit.platform.commons.util.Preconditions", TASK, "java.util.concurrent.locks.LockSupport")
ATHROW, ARETURN = 0xbf, 0xb0
SCHEMA = "junit-6261-schedule-check/v2"
NAMES = {0: "A", 1: "B"}


def records_of(folder, receipt):
    with gzip.open(folder / receipt["records"]["file"], "rt") as lines:
        return [json.loads(line) for line in lines]


def method_of(at):
    """`Class.method` of an instruction's place, without descriptor and index."""
    return at.split("(", 1)[0]


def positions(events, actor, method):
    return [n for n, e in enumerate(events) if e["a"] == actor and method_of(e["at"]) == method]


def touched(event, kind, name, mode=None):
    """The objects whose field `name` this transition touched (a footprint entry is [kind, object, field, mode])."""
    return [fp[1] for fp in event["fp"] if fp[0] == kind and len(fp) > 3 and fp[2] == name and (mode is None or mode in fp[3])]


def refused_at(records, refusal, scenario):
    """Where the actor stood when the controller refused: the last instruction it executed in the scenario, store, map, and FutureTask."""
    explored = [r for r in records if "replayOf" not in r]
    record = explored[refusal["run"]]
    events = record["events"]
    actor = events[-1]["a"] if events else None
    mine = [e for e in events if e["a"] == actor]

    def last(prefix):
        return next((e["at"] for e in reversed(mine) if e["at"].startswith(prefix)), None)

    return {
        "class": refusal.get("class"),
        "at": refusal.get("at"),
        "why": refusal.get("why"),
        "run": refusal["run"],
        "transitions": len(events),
        "instructions": sum(record.get("steps") or []),
        "actor": NAMES.get(actor, actor),
        "lastInstructionOfTheScenario": last(scenario),
        "lastInstructionOfTheStore": last("org.junit.platform.engine.support.store."),
        "lastInstructionOfTheMap": last("java.util.concurrent.ConcurrentHashMap."),
        "lastInstructionOfFutureTask": last("java.util.concurrent.FutureTask."),
    }


def guard_check(records):
    """T6.8, per run that ended: where the guard threw, and whether any wait came before it."""
    checked, differing, rejected, first = 0, [], 0, None
    for index, record in enumerate(r for r in records if "replayOf" not in r):
        if record["terminal"]["kind"] != "complete":
            continue
        events = record["events"]
        checked += 1
        throws = [n for n in positions(events, 0, "org.junit.platform.commons.util.Preconditions.condition") if events[n]["op"] == ATHROW]
        guards = positions(events, 0, SUPPLIER + ".rejectSimpleDeadlock")
        gets, awaits = positions(events, 0, TASK + ".get"), positions(events, 0, TASK + ".awaitDone")
        parks = [n for n, e in enumerate(events) if any(fp[0] == "p" and fp[-1] == "park" for fp in e["fp"])]
        row = {"run": index, "guardEntered": guards[:1], "guardThrew": throws[:1], "firstFutureTaskGet": gets[:1],
               "instructionsOfAwaitDone": len(awaits), "parks": len(parks)}
        if throws and guards and guards[0] < throws[0] and not awaits and not parks and (not gets or gets[0] > throws[0]):
            rejected += 1
        else:
            differing.append(row)
        first = first or row
    return {
        "what": "Per run that ended: the position of the first instruction of DeferredSupplier.rejectSimpleDeadlock, of the athrow in "
                "Preconditions.condition and of the first instruction of FutureTask.get; the instructions executed in FutureTask.awaitDone; "
                "the parks. Rejected before any wait: the guard was entered and threw, FutureTask.get was first entered after the throw, "
                "and the actor executed nothing of awaitDone and never parked.",
        "runsChecked": checked,
        "rejectedBeforeAnyWait": rejected,
        "runsThatDiffer": differing,
        "firstRunChecked": first,
    }


def self_wait(receipt):
    """T6.8, per blocked terminal: what the actor is parked on, and whether that object is running on its own stack."""
    found = []
    for terminal in receipt["terminals"]:
        for waiting in terminal.get("waiting") or []:
            frames = waiting.get("frames") or []
            running = [this for where, this in frames if where.startswith(TASK + ".run()V")]
            awaiting = [this for where, this in frames if where.startswith(TASK + ".awaitDone(")]
            found.append({
                "terminal": terminal["observation"] + " | " + terminal["ends"],
                "run": terminal["first"],
                "actor": NAMES.get(waiting["actor"]),
                "on": waiting.get("on"),
                "at": waiting.get("at"),
                "blockerType": waiting.get("type"),
                "blockerIsTheTaskItAwaits": waiting.get("object") is not None and awaiting == [waiting.get("object")],
                "blockerIsATaskRunningOnItsOwnStack": waiting.get("object") is not None and waiting.get("object") in running,
                "frameCount": len(frames),
                "frames": [method_of(where) for where, _ in frames],
            })
    return found


def return_order(records):
    """T6.15, per run that ended: who returned from the store's computeIfAbsent first, and whether the outcome was stored before."""
    orders, late, checked = {}, [], 0
    for index, record in enumerate(r for r in records if "replayOf" not in r):
        if record["terminal"]["kind"] != "complete":
            continue
        events = record["events"]
        returns = {actor: [n for n in positions(events, actor, STORE + ".computeIfAbsent") if events[n]["op"] == ARETURN] for actor in (0, 1)}
        stored = [n for n, e in enumerate(events) if touched(e, "f", TASK + ".outcome", "w")]
        if not returns[0] or not returns[1]:
            late.append({"run": index, "why": "a return of the store's method is missing from the record"})
            continue
        checked += 1
        first = "A,B" if returns[0][-1] < returns[1][-1] else "B,A"
        orders[first] = orders.get(first, 0) + 1
        if not stored or stored[0] > min(returns[0][-1], returns[1][-1]):
            late.append({"run": index, "outcomeStoredAt": stored[:1], "returns": {NAMES[a]: returns[a][-1] for a in (0, 1)}})
    return {
        "what": "Per run that ended: the order of each actor's last areturn of NamespacedHierarchicalStore.computeIfAbsent, and whether the "
                "first store to FutureTask.outcome precedes both.",
        "runsChecked": checked,
        "returnOrders": orders,
        "runsThatDiffer": late,
    }


def explored_product_waits(records):
    """T6.15, pure readback of explored runs: whether the explorer's own search reached schedules where B parked on A's FutureTask and resumed."""
    count, first_witness = 0, None
    for index, record in enumerate(r for r in records if "replayOf" not in r):
        if record["terminal"]["kind"] != "complete":
            continue
        events = record["events"]
        parks = [
            n for n, e in enumerate(events)
            if e["a"] == 1
            and e["at"].startswith("java.util.concurrent.locks.LockSupport.park(Ljava/lang/Object;)V")
            and any(fp[0] == "p" and fp[-1] == "park" for fp in e["fp"])
        ]
        if not parks:
            continue
        task = next(
            (touched(e, "f", TASK + ".state")[0] for e in reversed(events[:parks[0]])
             if e["a"] == 1 and method_of(e["at"]) == TASK + ".awaitDone" and touched(e, "f", TASK + ".state")),
            None,
        )
        if not task:
            continue
        ran = sorted({NAMES[e["a"]] for e in events if method_of(e["at"]) == TASK + ".run" and any(len(fp) > 1 and fp[1] == task for fp in e["fp"])})
        stored = [n for n, e in enumerate(events) if task in touched(e, "f", TASK + ".outcome", "w")]
        wakes = [n for n, e in enumerate(events) if e["a"] == 0 and any(fp[0] == "p" and fp[-1] == "unpark" for fp in e["fp"])]
        finishing = positions(events, 0, TASK + ".finishCompletion")
        returns_b = [n for n in positions(events, 1, STORE + ".computeIfAbsent") if events[n]["op"] == ARETURN][-1:]
        stood = max((n for n in range(parks[0]) if events[n]["a"] == 1), default=None)
        if (ran == ["A"] and stood is not None and stored and wakes and returns_b and finishing
                and stood < stored[0] < wakes[-1] < parks[0] < returns_b[0] and finishing[0] < wakes[-1]):
            count += 1
            if first_witness is None:
                first_witness = {
                    "run": index,
                    "transitions": len(events),
                    "stoodAfterTransition": stood,
                    "outcomeStoredAt": stored[0],
                    "unparkAt": wakes[-1],
                    "parkEndedAt": parks[0],
                    "bReturnedAt": returns_b[0],
                }
    return {"runsWithTransientProductWait": count, "firstRun": first_witness}


def explore_one(explorer, checker, jdk, question, sources, entries, folder, limit):
    """One claim on one side. Returns the facts this step records of it; the receipt and the records are the explorer's."""
    side, started, claim = folder.name, time.monotonic(), question["claim"]

    def progress(runs, transitions):
        print(f"  {claim} {side}: {runs} runs, {transitions} transitions, {round(time.monotonic() - started)} s", flush=True)

    receipt = explorer.explore_case(jdk, sources, question["scenario"]["class"], question["actors"], entries, folder, max_runs=limit, progress=progress)
    records = records_of(folder, receipt)
    summary = checker.verify(receipt, records, allowed=question["allowed"])
    facts = {
        "verdict": summary["verdict"],
        "predicted": question["expected"][side],
        "complete": summary["complete"],
        "runs": summary["runs"],
        "transitions": summary["transitions"],
        "instructions": summary["instructions"],
        "longestRun": receipt.get("longestRun"),
        "terminals": summary["terminals"],
        "outside": summary.get("outside", []),
        "firstStop": summary.get("open"),
        "stopped": receipt.get("stopped"),
        "refusal": receipt.get("refusal"),
        "runLimit": limit,
        "raceObligations": summary.get("raceObligations"),
        "ranWhole": receipt.get("ranWhole") or {},
        "clockReads": sum(r.get("timeReads") or 0 for r in records if "replayOf" not in r),
        "replaysInReceipt": [{"terminal": r["terminal"], "of": r["of"], "repeated": r["repeated"]} for r in receipt.get("replays") or []],
        "recordsBytes": (folder / receipt["records"]["file"]).stat().st_size,
        "controllerSha256": receipt["sources"]["ScheduleController.java"],
        "mainSha256": receipt["sources"]["ScheduleMain.java"],
        "explorerSha256": receipt["explorer"],
        "scenarioSha256": digest(sources[0].read_bytes()),
        "scenarioLines": len(sources[0].read_text().splitlines()),
        "explorerSeconds": receipt.get("seconds"),
    }
    if receipt.get("refusal"):
        facts["refusedAt"] = refused_at(records, receipt["refusal"], question["scenario"]["class"])
    if claim == "T6.8":
        facts["guardCheck"] = guard_check(records)
        facts["blockedTerminals"] = self_wait(receipt)
    else:
        facts["returnOrder"] = return_order(records)
        facts["productWaits"] = explored_product_waits(records)
    for key in facts["outside"]:
        rows = explorer.witness(folder, key, only=(*SHOWN, question["scenario"]["class"]))
        with (folder / "witness.txt").open("a") as lines:
            lines.write(f"# {key}: the first schedule that reached it, {len(rows)} of its transitions (the scenario, the store, Preconditions, "
                        f"FutureTask and LockSupport)\n" + "\n".join(rows) + "\n\n")
    facts["wallSeconds"] = round(time.monotonic() - started, 1)
    return facts


def one_row(explorer, checker, jdk, question, classpath, laid, folder, relative, limit):
    """One claim and side: the row and the facts recorded of it. A failure here leaves every other exploration as it is."""
    claim, side = question["claim"], folder.name
    folder.mkdir(parents=True)
    facts = {}
    try:
        source = CASE / question["scenario"]["source"]
        if digest(source.read_bytes()) != question["scenario"]["sha256"]:
            raise ValueError("the scenario's source is not the registered one")
        entries = [{"file": str(laid / item["file"]), "role": "original" if item["file"].startswith(side + "/") else "dependency"} for item in classpath]
        if any(digest(Path(entry["file"]).read_bytes()) != item["sha256"] for entry, item in zip(entries, classpath)):
            raise ValueError("a class path entry is not the archive the public comparison ran")
        print(f"exploring {claim} ({question['scenario']['class']}) on the {side} archives, at most {limit} runs", flush=True)
        facts = explore_one(explorer, checker, jdk, question, [source], entries, folder, limit)
        row = {"claim": claim, "side": side, "kind": "schedule-cover", "receipt": f"{relative}/receipt.json"}
    except Exception as error:
        facts = {**facts, "verdict": "open", "predicted": question["expected"][side], "harnessFailure": f"{type(error).__name__}: {str(error)[-1500:]}"}
        row = {"claim": claim, "side": side, "kind": "open", "receipt": f"{relative}/check.json",
               "blocker": f"First stop, `harness`: the exploration of `{question['scenario']['class']}` on this side wrote no receipt. {facts['harnessFailure']}"}
    finally:
        shutil.rmtree(folder / "build", ignore_errors=True)
    write(folder / "check.json", {"schema": SCHEMA, "assessorVersion": 3, "claim": claim, "side": side, "allowed": question["allowed"], **facts})
    print(f"  {claim} {side}: {json.dumps({k: facts.get(k) for k in ('verdict', 'complete', 'runs', 'transitions', 'outside', 'firstStop', 'stopped', 'harnessFailure')})[:900]}",
          flush=True)
    return row, facts


def schedule_rows(plan, handoff, classpath, laid, out, job):
    """One row a claim and side, in ORDER (T6.8 serially, T6.15 side by side), and `schedule-cover-summary.json`."""
    from targets import schedule_explorer as explorer
    import schedule_cover as checker
    pin = plan["route"]["scheduleCover"]
    if digest((CASE / pin["path"]).read_bytes()) != pin["sha256"]:
        raise ValueError("the schedule-cover question is not the file the plan registers")
    registered = load(CASE / pin["path"])
    questions = {entry["claim"]: entry for entry in registered["claims"]}
    jdk = Path(handoff["jdk"]["path"]).expanduser()
    started = time.monotonic()

    def work(pair):
        claim, side = pair
        relative = f"runs/{job}/schedule-cover/{claim}/{side}"
        limit = questions[claim].get("runLimits", {}).get(side, DEFAULT_RUN_LIMIT)
        return one_row(explorer, checker, jdk, questions[claim], classpath[side], laid, CASE / relative, relative, limit)

    done = {pair: work(pair) for pair in ORDER if pair[0] == "T6.8"}
    rest = [pair for pair in ORDER if pair[0] != "T6.8"]
    with ThreadPoolExecutor(max_workers=len(rest)) as side_by_side:
        done.update(zip(rest, side_by_side.map(work, rest)))

    write(out / "schedule-cover-summary.json", {
        "schema": "junit-6261-schedule-summary/v2",
        "assessorVersion": 3,
        "order": [f"{claim}/{side}" for claim, side in ORDER],
        "sideBySide": [f"{claim}/{side}" for claim, side in rest],
        "explorations": {f"{claim}/{side}": done[(claim, side)][1] for claim, side in ORDER},
        "wallSeconds": round(time.monotonic() - started, 1),
        "peakChildProcessKiB": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
        "stepLines": len(Path(__file__).read_text().splitlines()),
    })
    return [done[pair][0] for pair in ORDER]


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
            operation = "Explore every schedule of the registered scenarios on the same archives"
            execution["rows"] += schedule_rows(plan, handoff, execution["classpath"]["pins"], work / "classpath", out, job)
            execution["scheduleCoverage"] = "schedule-cover-summary.json"
    except Exception as error:
        execution["blocker"] = f"{operation}. {error}"
        raise
    finally:
        write(out / "execution.json", execution)
    print(json.dumps({"job": job, "rows": len(execution["rows"]), "measurement": execution.get("measurement")}, indent=1)[:2000])


if __name__ == "__main__":
    review()
