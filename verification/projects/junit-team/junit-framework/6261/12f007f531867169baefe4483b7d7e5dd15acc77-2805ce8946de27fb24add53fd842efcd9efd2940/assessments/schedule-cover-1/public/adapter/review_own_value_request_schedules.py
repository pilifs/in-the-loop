"""The review job of JUnit #6261's reassessment `schedule-cover-1`: the thirteen registered store histories on both
original junit-platform-engine archives, then every schedule of a creator that asks for its own value and of a
second requester.

Step one is the ordinary public comparison (`project_worker.run_public`): the two pins are rebuilt from the setup's
bundle, bound to its receipt, and each history of `public/comparison.json` runs in a JVM of its own on each side.
The caller and its histories are the first review's, byte for byte.

Step two gives the same rebuilt archives to the schedule explorer (`examples/tools/targets/schedule_explorer.py`,
called as it landed), once a claim and side:

- T6.8, `OwnValueRequestRejectedBeforeWaiting`: one actor whose creator asks the store for the key it is creating;
- T6.15, `SecondRequesterReceivesTheCreatedValue`: a creator and a second requester let in from inside the creator.

Each scenario is a class under `public/scenario/`, registered by digest in `schedule-cover.json`, which the plan
pins. The side's own archives (the engine and commons jars the setup built at that pin) are marked `original`,
the third class path entry `dependency`. An exploration that wrote a receipt gets a `schedule-cover` row, which the
publisher reads again with the independent checker; one that wrote none gets an open row with the reason.

Beside each receipt this step keeps `check.json`, its own record and no part of the explorer's: the independent
checker's summary against the registered observations; where the controller refused, the run, the transition
count, and the last instruction of the scenario, of the store and of the map before it; and, for runs that ended,
the readings below.

Step three is a registered diagnostic and no row: the same four explorations with the controller of this case's
proposal (`proposals/ID/`, named with its digest in `schedule-cover.json`), which gives a native method that a
method handle's linker calls the effect registered for that method. It answers what the explorer would establish
past its first stop with that one registration. The shared explorer is not changed: the proposal's controller is
compiled from its blob into the exploration's own build folder. Its records lie under `with-proposed-effect/` and
no row of the execution points there. Readings of those runs, from their records:

- for T6.8, per run that ended: whether the guard threw before any instruction of `FutureTask.awaitDone` and
  before the first `FutureTask.get`, and whether the actor ever parked; for a blocked terminal, whether the
  object the actor is parked on is the receiver of a `FutureTask.run` frame on that actor's own stack;
- for T6.15, per run that ended: the order of the two actors' returns from the store's `computeIfAbsent` and
  whether the task's outcome was stored before both; and one directed schedule, run twice by the controller, in
  which the second requester is let in and goes on until it cannot (it parks on the store's task), the creator
  then finishes, and the requester resumes. A park is logged in a run's record when it ends, so the wait is read
  from the transitions between: the requester's last one before, and the creator's for which the record says the
  requester could not move. It is one schedule, not a cover.

Nothing here decides a claim, and no class of JUnit or the JDK is replaced, rewritten or summarized. The
explorer's `build/` folders are removed once their digests are in `classpath.json`.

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
from pathlib import Path

ROOT = Path.cwd()
CASE = Path(__file__).resolve().parents[2]
PUBLIC = CASE / "public"
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))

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
SCHEMA = "junit-6261-schedule-check/v1"
NAMES = {0: "A", 1: "B"}


def records_of(folder, receipt):
    with gzip.open(folder / receipt["records"]["file"], "rt") as lines:
        return [json.loads(line) for line in lines]


def ending(record):
    end = record["terminal"]
    return end.get("observation", "") + " | " + end.get("ends", "")


def same_run(a, b):
    """Two runs took the same choices, executed the same instructions and ended in the same observation."""
    key = lambda record: [(e["a"], e["at"], e["op"]) for e in record["events"]]  # noqa: E731
    return a["choices"] == b["choices"] and key(a) == key(b) and ending(a) == ending(b)


def method_of(at):
    """`Class.method` of an instruction's place, without descriptor and index."""
    return at.split("(", 1)[0]


def positions(events, actor, method):
    return [n for n, e in enumerate(events) if e["a"] == actor and method_of(e["at"]) == method]


def touched(event, kind, name, mode=None):
    """The objects whose field `name` this transition touched (a footprint entry is [kind, object, field, mode])."""
    return [fp[1] for fp in event["fp"] if fp[0] == kind and len(fp) > 3 and fp[2] == name and (mode is None or mode in fp[3])]


class Controller:
    """The controller on the class path one exploration ran on, for single runs of a given schedule."""

    def __init__(self, explorer, jdk, folder, scenario, actors):
        self.explorer, self.jdk, self.folder, self.scenario, self.actors = explorer, jdk, folder, scenario, actors
        self.classpath = os.pathsep.join([str(folder / "build/launcher"), str(folder / "build/scenario"),
                                          *(entry["file"] for entry in load(folder / "classpath.json") if entry["role"] != "scenario")])
        self.count = 0

    def run(self, schedule):
        self.count += 1
        target = self.folder / f"single-run-{self.count}.json"
        record = self.explorer.one_run(self.jdk, self.folder / "build/controller", self.classpath, self.scenario, self.actors, schedule, target)
        target.unlink(missing_ok=True)
        Path(str(target) + ".jvm.txt").unlink(missing_ok=True)
        return record


def refused_at(records, refusal, scenario):
    """Where the actor stood when the controller refused: the last instruction it executed in a method of the
    scenario class itself, in a class of the store and in the map, read from that run's record."""
    record = [r for r in records if "replayOf" not in r][refusal["run"]]
    events = record["events"]
    actor = events[-1]["a"] if events else None
    mine = [e for e in events if e["a"] == actor]

    def last(prefix):
        return next((e["at"] for e in reversed(mine) if e["at"].startswith(prefix)), None)

    return {"run": refusal["run"], "transitions": len(events), "instructions": sum(record.get("steps") or []), "actor": actor,
            "lastInstructionOfTheScenario": last(scenario + "."), "lastInstructionOfTheStore": last("org.junit.platform.engine.support.store."),
            "lastInstructionOfTheMap": last("java.util.concurrent.ConcurrentHashMap.")}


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
    return {"what": "Per run that ended: the position of the first instruction of DeferredSupplier.rejectSimpleDeadlock, of the athrow in "
                    "Preconditions.condition and of the first instruction of FutureTask.get; the instructions executed in FutureTask.awaitDone; "
                    "the parks. Rejected before any wait: the guard was entered and threw, FutureTask.get was first entered after the throw, "
                    "and the actor executed nothing of awaitDone and never parked.",
            "runsChecked": checked, "rejectedBeforeAnyWait": rejected, "runsThatDiffer": differing, "firstRunChecked": first}


def self_wait(receipt):
    """T6.8, per blocked terminal: what the actor is parked on, and whether that object is running on its own stack."""
    found = []
    for terminal in receipt["terminals"]:
        for waiting in terminal.get("waiting") or []:
            frames = waiting.get("frames") or []
            running = [this for where, this in frames if where.startswith(TASK + ".run()V")]
            awaiting = [this for where, this in frames if where.startswith(TASK + ".awaitDone(")]
            found.append({"terminal": terminal["observation"] + " | " + terminal["ends"], "run": terminal["first"], "actor": NAMES.get(waiting["actor"]),
                          "on": waiting.get("on"), "at": waiting.get("at"), "blockerType": waiting.get("type"),
                          "blockerIsTheTaskItAwaits": waiting.get("object") is not None and awaiting == [waiting.get("object")],
                          "blockerIsATaskRunningOnItsOwnStack": waiting.get("object") is not None and waiting.get("object") in running,
                          "frames": [method_of(where) for where, _ in frames]})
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
    return {"what": "Per run that ended: the order of each actor's last areturn of NamespacedHierarchicalStore.computeIfAbsent, and whether the "
                    "first store to FutureTask.outcome precedes both.", "runsChecked": checked, "returnOrders": orders, "runsThatDiffer": late}


def directed_wait(controller, scenario):
    """T6.15, one directed schedule: the creator opens the gate and finds nobody at it, the requester then goes on
    until it cannot, the creator finishes, the requester resumes. Run twice; what its record shows."""
    serial = controller.run([])
    seen = [n for n, e in enumerate(serial["events"]) if e["a"] == 0 and any(fp[0] == "s" and fp[1] == scenario + ".waiting" for fp in e["fp"])]
    if not seen:
        return {"found": False, "why": "the creator's read of the gate's waiting thread is not in the serial run's record"}
    run = controller.run(serial["choices"][:seen[0] + 1] + [1])
    again = controller.run(run["choices"])
    events = run["events"]
    parks = [n for n, e in enumerate(events) if e["a"] == 1 and any(fp[0] == "p" and fp[-1] == "park" for fp in e["fp"])]
    task = None
    if parks:
        task = next((touched(e, "f", TASK + ".state")[0] for e in reversed(events[:parks[0]])
                     if e["a"] == 1 and method_of(e["at"]) == TASK + ".awaitDone" and touched(e, "f", TASK + ".state")), None)
    ran = sorted({NAMES[e["a"]] for e in events if method_of(e["at"]) == TASK + ".run" and any(len(fp) > 1 and fp[1] == task for fp in e["fp"])}) if task else []
    stored = [n for n, e in enumerate(events) if task in touched(e, "f", TASK + ".outcome", "w")]
    wakes = [n for n, e in enumerate(events) if e["a"] == 0 and any(fp[0] == "p" and fp[-1] == "unpark" for fp in e["fp"])]
    finishing = positions(events, 0, TASK + ".finishCompletion")
    returns = {NAMES[actor]: [n for n in positions(events, actor, STORE + ".computeIfAbsent") if events[n]["op"] == ARETURN][-1:] for actor in (0, 1)}
    runner = {"writesByA": [n for n, e in enumerate(events) if e["a"] == 0 and touched(e, "f", SUPPLIER + ".runner", "w")],
              "readsByB": [n for n, e in enumerate(events) if e["a"] == 1 and touched(e, "f", SUPPLIER + ".runner", "r")]}
    # A park is logged when it ends: the requester stood at it from its transition before, and `en` of each later
    # transition says whether it could move.
    stood = max((n for n in range(parks[0]) if events[n]["a"] == 1), default=None) if parks else None
    held = [n for n in range(stood + 1, parks[0]) if 1 not in events[n]["en"]] if stood is not None else []
    ordered = bool(parks and stored and wakes and returns["B"] and stood is not None
                   and stood < stored[0] < wakes[-1] < parks[0] < returns["B"][0] and held == list(range(stood + 1, wakes[-1] + 1)))
    return {"found": True, "what": "One schedule: the creator's transitions up to its read of the gate's waiting thread, then the requester while it "
                                   "can move, then the creator to its end, then the requester. Positions are transitions of that run.",
            "transitions": len(events), "scheduleSha256": digest(json.dumps(run["choices"]).encode()),
            "kind": run["terminal"]["kind"], "observation": run["terminal"].get("observation"), "ends": run["terminal"].get("ends"),
            "requesterParks": [{"at": method_of(events[n]["at"]), "endedAt": n} for n in parks],
            "requesterParkedOnceInLockSupportParkOfAnObject": len(parks) == 1 and events[parks[0]]["at"].startswith("java.util.concurrent.locks.LockSupport.park(Ljava/lang/Object;)V"),
            "requesterStoodAtThePark": {"afterItsTransition": stood, "lastInstructionBefore": method_of(events[stood]["at"]) if stood is not None else None,
                                        "creatorsTransitionsWhileItCouldNotMove": [held[0], held[-1]] if held else None},
            "taskItReadInAwaitDone": task, "thatTaskWasRunBy": ran, "outcomeStoredAt": stored[:1],
            "creatorsUnparks": [{"position": n, "afterFinishCompletionBegan": bool(finishing) and finishing[0] < n} for n in wakes],
            "returnsOfComputeIfAbsent": returns, "suppliersRunnerField": runner,
            "stoodAtTheParkThenOutcomeThenWakeThenParkEndedThenReturn": ordered,
            "secondRunRepeatedIt": same_run(run, again), "clockReads": run.get("timeReads")}


def explore_one(explorer, checker, jdk, question, sources, entries, folder, limit):
    """One claim on one side. Returns the facts this step records of it; the receipt and the records are the explorer's."""
    side, started, claim = folder.name, time.monotonic(), question["claim"]

    def progress(runs, transitions):
        print(f"  {claim} {side}: {runs} runs, {transitions} transitions, {round(time.monotonic() - started)} s", flush=True)

    receipt = explorer.explore_case(jdk, sources, question["scenario"]["class"], question["actors"], entries, folder, max_runs=limit, progress=progress)
    records = records_of(folder, receipt)
    summary = checker.verify(receipt, records, allowed=question["allowed"])
    facts = {"verdict": summary["verdict"], "predicted": question["expected"][side], "complete": summary["complete"], "runs": summary["runs"],
             "transitions": summary["transitions"], "instructions": summary["instructions"], "longestRun": receipt.get("longestRun"),
             "terminals": summary["terminals"], "outside": summary.get("outside", []), "firstStop": summary.get("open"), "runLimit": limit,
             "raceObligations": summary.get("raceObligations"), "ranWhole": receipt.get("ranWhole") or {},
             "clockReads": sum(r.get("timeReads") or 0 for r in records if "replayOf" not in r),
             "replaysInReceipt": [{"terminal": r["terminal"], "of": r["of"], "repeated": r["repeated"]} for r in receipt.get("replays") or []],
             "recordsBytes": (folder / receipt["records"]["file"]).stat().st_size, "controllerSha256": receipt["sources"]["ScheduleController.java"],
             "scenarioSha256": digest(sources[0].read_bytes()), "scenarioLines": len(sources[0].read_text().splitlines()),
             "explorerSeconds": receipt.get("seconds")}
    if receipt.get("refusal"):
        facts["refusedAt"] = refused_at(records, receipt["refusal"], question["scenario"]["class"])
    if claim == "T6.8":
        facts["guardCheck"] = guard_check(records)
        facts["blockedTerminals"] = self_wait(receipt)
    else:
        facts["returnOrder"] = return_order(records)
    for key in facts["outside"]:
        rows = explorer.witness(folder, key, only=(*SHOWN, question["scenario"]["class"]))
        with (folder / "witness.txt").open("a") as lines:
            lines.write(f"# {key}: the first schedule that reached it, {len(rows)} of its transitions (the scenario, the store, Preconditions, "
                        f"FutureTask and LockSupport)\n" + "\n".join(rows) + "\n\n")
    facts["wallSeconds"] = round(time.monotonic() - started, 1)
    return facts


def one_row(explorer, checker, jdk, question, classpath, laid, folder, relative, limit, extra=None):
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
        if extra:
            facts.update(extra(folder, facts))
        row = {"claim": claim, "side": side, "kind": "schedule-cover", "receipt": f"{relative}/receipt.json"}
    except Exception as error:  # the JVM observations of step one, and the other explorations, stand whatever happens to this one
        facts = {**facts, "verdict": "open", "predicted": question["expected"][side], "harnessFailure": f"{type(error).__name__}: {str(error)[-1500:]}"}
        row = {"claim": claim, "side": side, "kind": "open", "receipt": f"{relative}/check.json",
               "blocker": f"First stop, `harness`: the exploration of `{question['scenario']['class']}` on this side wrote no receipt. {facts['harnessFailure']}"}
    finally:
        shutil.rmtree(folder / "build", ignore_errors=True)
    write(folder / "check.json", {"schema": SCHEMA, "claim": claim, "side": side, "allowed": question["allowed"], **facts})
    print(f"  {claim} {side}: {json.dumps({k: facts.get(k) for k in ('verdict', 'complete', 'runs', 'transitions', 'outside', 'firstStop', 'harnessFailure')})[:900]}",
          flush=True)
    return row, facts


def with_proposed_effect(explorer, checker, jdk, registered, questions, classpath, laid, job):
    """Step three: the same explorations with the proposal's controller. No row; `with-proposed-effect.json` holds what they gave."""
    proposal = CASE / "proposals" / registered["proposal"]
    blob = proposal / "blobs" / registered["controllerSha256"]
    listed = {row["path"]: row["sha256"] for row in load(proposal / "proposal.json")["files"]}
    if listed.get(registered["controllerPath"]) != registered["controllerSha256"] or digest(blob.read_bytes()) != registered["controllerSha256"]:
        raise ValueError("the proposal's controller is not the registered one")
    landed, done = explorer.SOURCES, {}
    with tempfile.TemporaryDirectory(prefix="junit-6261-proposed-") as temp:
        shutil.copyfile(blob, Path(temp) / "ScheduleController.java")
        shutil.copyfile(landed / "ScheduleMain.java", Path(temp) / "ScheduleMain.java")
        explorer.SOURCES = Path(temp)
        try:
            for claim, side in ORDER:
                question = questions[claim]
                relative = f"runs/{job}/with-proposed-effect/{claim}/{side}"

                def directed(folder, facts, question=question):
                    if question["claim"] != "T6.15":
                        return {}
                    controller = Controller(explorer, jdk, folder, question["scenario"]["class"], question["actors"])
                    return {"directedWait": directed_wait(controller, question["scenario"]["class"])}

                _, facts = one_row(explorer, checker, jdk, question, classpath[side], laid, CASE / relative, relative,
                                   registered["runLimits"][claim], extra=directed)
                done[f"{claim}/{side}"] = facts
        finally:
            explorer.SOURCES = landed
    return {"what": "The registered explorations again, with the controller of this case's proposal in place of the landed one. A diagnostic: "
                    "no row of the review rests on it and round 2 does not count it.",
            "proposal": registered["proposal"], "controllerPath": registered["controllerPath"], "controllerSha256": registered["controllerSha256"],
            "landedControllerSha256": digest((landed / "ScheduleController.java").read_bytes()), "runLimits": registered["runLimits"],
            "explorations": done}


def schedule_rows(plan, handoff, classpath, laid, out, job):
    """One row a claim and side, in ORDER, then the diagnostic, and `schedule-cover-summary.json` with what each gave."""
    from targets import schedule_explorer as explorer
    import schedule_cover as checker
    pin = plan["route"]["scheduleCover"]
    if digest((CASE / pin["path"]).read_bytes()) != pin["sha256"]:
        raise ValueError("the schedule-cover question is not the file the plan registers")
    registered = load(CASE / pin["path"])
    questions = {entry["claim"]: entry for entry in registered["claims"]}
    jdk = Path(handoff["jdk"]["path"]).expanduser()
    started, done = time.monotonic(), {}
    for claim, side in ORDER:
        relative = f"runs/{job}/schedule-cover/{claim}/{side}"
        done[(claim, side)] = one_row(explorer, checker, jdk, questions[claim], classpath[side], laid, CASE / relative, relative,
                                      questions[claim].get("runLimits", {}).get(side, DEFAULT_RUN_LIMIT))
    rows_seconds = round(time.monotonic() - started, 1)
    try:
        proposed = with_proposed_effect(explorer, checker, jdk, registered["withProposedEffect"], questions, classpath, laid, job)
    except Exception as error:  # the rows above stand whatever happens to the diagnostic
        proposed = {"failure": f"{type(error).__name__}: {str(error)[-1500:]}"}
    write(out / "with-proposed-effect.json", {"schema": "junit-6261-with-proposed-effect/v1", **proposed})
    write(out / "schedule-cover-summary.json", {
        "schema": "junit-6261-schedule-summary/v1", "order": [f"{claim}/{side}" for claim, side in ORDER],
        "explorations": {f"{claim}/{side}": done[(claim, side)][1] for claim, side in ORDER},
        "rowsWallSeconds": rows_seconds, "wallSeconds": round(time.monotonic() - started, 1),
        "peakChildProcessKiB": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
        "stepLines": len(Path(__file__).read_text().splitlines())})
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
