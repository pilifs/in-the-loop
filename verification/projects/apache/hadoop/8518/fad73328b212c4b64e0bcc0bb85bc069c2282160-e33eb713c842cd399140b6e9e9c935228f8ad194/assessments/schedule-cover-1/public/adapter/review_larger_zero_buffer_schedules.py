"""The review job of Hadoop #8518's reassessment `schedule-cover-1`: the eleven registered caller histories on both
original hadoop-common archives, then every schedule of two zero-buffer requests.

Step one is the ordinary public comparison (`project_worker.run_public`): the two pins are rebuilt from the setup's
bundle, bound to its receipt, and each history of `public/comparison.json` runs in a JVM of its own on each side.
The caller and its histories are the first review's, byte for byte. As there, two records are kept beside them:
that the landed test the caller compiles for T4.6 is the pinned blob, and what the project's own test run of this
job's rebuild reported.

Step two gives the same rebuilt archives to the schedule explorer (`examples/tools/targets/schedule_explorer.py`,
called as it landed), once a claim and side, one exploration after the other. Each actor makes one call to the
original `CoderUtil.getEmptyChunk(int)` from the class's own 4,096-byte cache:

- T4.14, `EqualRequestsGetEqualArrays`: both ask for 4,097 bytes (the equal-size control);
- T4.13, `SmallerOwnerLeavesLargerCache`: the 4,097-byte caller owns the class monitor around its call and the
  8,194-byte caller calls normally (the reversed-order control);
- T4.7, `LargerCacheKeptByTwoRequests`: one asks for 8,194 bytes and the other for 4,097, with no gate.

Each scenario is a class under `public/scenario/`, registered by digest in `schedule-cover.json`, which the plan
pins. The side's own archives (the three jars the setup built at that pin) are marked `original`, the rest of the
class path `dependency`, and the helper class inside the side's hadoop-common archive must have the digest the plan
registers for that side. An exploration that wrote a receipt gets a `schedule-cover` row, which the publisher reads
again with the independent checker; one that wrote none gets an open row with the reason.

Beside each receipt this step keeps, as its own records and no part of the explorer's:

- `check.json`: the independent checker's summary of the records against the registered observations; the
  registered terminal observations against the ones reached; and the store check: for every explored run, which
  actor stored an array into the cache and in which order (each actor stores an array of the size it asks for),
  whether a smaller array was stored after a larger one, whether the final capacity is the size of the last store,
  and whether an actor's own call returned fewer bytes than it asked for. For T4.13 also the monitor-order check:
  which actor took the class monitor first, and whether the other was blocked on it meanwhile;
- `witness.txt` and `witness-replays.json`, where the exploration reached an observation outside the allowed ones:
  the schedule as lines, whether the explorer's own receipt holds a second run of it, and what two further runs of
  that schedule by the explorer's controller gave.

Three controls of the evidence itself are run for T4.7 and recorded in `evidence-controls.json`. They decide no
claim and give no row:

- swapped labels: the landed side's records, read by the independent checker against the allowed observations with
  the two actors' lengths exchanged;
- a dropped order: the landed side's records without the runs that take the other actor at the first place where
  the search branched, with the receipt's counts made to fit, given to the independent checker;
- a repairing read: `RepairingReadHidesShrunkCache`, the same two actors with an observer that calls the helper
  once more before it reads the capacity, explored on the parent archives and compared schedule by schedule with
  T4.7's parent exploration.

For T4.13 one directed history is run twice with the explorer's controller on each side and kept in
`directed-history.json`: the smaller caller takes the class monitor, then the larger caller runs until it is blocked
on that monitor inside the helper, before the smaller caller has called the helper. It is a finite run, no cover.

Nothing here decides a claim, and no class of Hadoop or the JDK is replaced, rewritten or summarized. The
explorer's `build/` folders (its compiled controller and launcher and the compiled scenario) are removed once their
digests are in `classpath.json`.

    python3 review_larger_zero_buffer_schedules.py WORK_KEY     as a verification job, on the readiness receipt of the plan's task
"""
import gzip
import hashlib
import json
import os
import resource
import shutil
import sys
import tempfile
import time
import zipfile
from collections import Counter
from pathlib import Path

ROOT = Path.cwd()
CASE = Path(__file__).resolve().parents[2]
PUBLIC = CASE / "public"
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))

import case_helpers  # noqa: E402
import project_environment  # noqa: E402
from project_evidence import digest, load, registered_plan, work_key, write  # noqa: E402
from project_worker import run_public  # noqa: E402

ORDER = [("T4.14", "fix"), ("T4.13", "fix"), ("T4.7", "fix"), ("T4.14", "parent"), ("T4.13", "parent"), ("T4.7", "parent")]
DEFAULT_RUN_LIMIT = 20000
HELPER = "org.apache.hadoop.io.erasurecode.rawcoder.CoderUtil"
CACHE = HELPER + ".emptyChunk"
CALL = HELPER + ".getEmptyChunk("
SHOWN = (HELPER,)
PUTSTATIC, MONITORENTER, MONITOREXIT = 0xb3, 0xc2, 0xc3
INITIAL = 4096
SCHEMA = "hadoop-8518-schedule-check/v1"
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


def records_of(folder, receipt):
    with gzip.open(folder / receipt["records"]["file"], "rt") as lines:
        return [json.loads(line) for line in lines]


def explored_of(records):
    return [record for record in records if "replayOf" not in record]


def ending(record):
    end = record["terminal"]
    return end.get("observation", "") + " | " + end.get("ends", "")


def same_run(a, b):
    """Two runs took the same choices, executed the same instructions and ended in the same observation."""
    key = lambda record: [(e["a"], e["at"], e["op"]) for e in record["events"]]  # noqa: E731
    return a["choices"] == b["choices"] and key(a) == key(b) and ending(a) == ending(b)


class Controller:
    """The explorer's own controller on the class path one exploration ran on, for single runs of a given schedule."""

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

    def twice(self, first):
        """Two further runs of a run's own choices, and whether each repeated it."""
        return [{"attempt": attempt, "sameChoicesInstructionsAndObservation": same_run(first, again), "observation": again["terminal"].get("observation"),
                 "ends": again["terminal"].get("ends"), "kind": again["terminal"]["kind"], "transitions": len(again["events"]),
                 "clockReads": again.get("timeReads")}
                for attempt, again in ((n, self.run(first["choices"])) for n in (1, 2))]


def replay_outside(controller, explorer, folder, receipt, records, outside, question):
    """The first schedule of each observation outside the allowed ones, as lines and run twice more."""
    explored = explored_of(records)
    own = {entry["of"]: entry for entry in receipt.get("replays") or []}
    kinds = {row["observation"]: name for name, row in (question.get("witnesses") or {}).items()}
    lines, replays = [], []
    for key in outside:
        terminal = next(t for t in receipt["terminals"] if t["observation"] + " | " + t["ends"] == key)
        first = explored[terminal["first"]]
        rows = explorer.witness(folder, key, only=SHOWN)
        lines += [f"# {key}: run {terminal['first']} of the exploration, {len(first['events'])} transitions, {len(rows)} of them in {HELPER}",
                  *rows, ""]
        replays.append({"terminal": key, "witnessOf": kinds.get(terminal["observation"]), "run": terminal["first"], "transitions": len(first["events"]),
                        "runsEndingHere": terminal["runs"], "scheduleSha256": digest(json.dumps(first["choices"]).encode()),
                        "replayedByTheExplorationItself": bool(own.get(terminal["first"], {}).get("repeated")),
                        "replaysByThisStep": controller.twice(first)})
    (folder / "witness.txt").write_text("\n".join(lines) + "\n")
    write(folder / "witness-replays.json", {"schema": "hadoop-8518-witness-replays/v1", "claim": question["claim"], "scenario": receipt["scenario"],
                                            "replays": replays})
    return replays


def stores_of(record, sizes):
    """The sizes of the arrays stored into the cache in one run, in order: each actor stores an array of the size it asks for."""
    return [sizes[event["a"]] for event in record["events"]
            if event["op"] == PUTSTATIC and any(entry[:2] == ["s", CACHE] for entry in event["fp"])]


def store_check(records, question):
    """Per explored run: the stores into the cache in order, the lengths the actors' calls returned and the final capacity."""
    sizes = {int(actor): size for actor, size in question["requests"].items()}
    shapes, decreasing, short, not_last, larger_after_decrease, unread = Counter(), [], [], [], [], []
    for index, record in enumerate(explored_of(records)):
        fields = (record["terminal"].get("observation") or "").split(",")
        if record["terminal"]["kind"] != "complete" or len(fields) != 3 or not all(field.isdigit() for field in fields):
            unread.append(index)
            continue
        returned, final = [int(fields[0]), int(fields[1])], int(fields[2])
        stores = stores_of(record, sizes)
        shapes[f"stores={stores} observation={record['terminal']['observation']}"] += 1
        fell = any(later < earlier for earlier, later in zip(stores, stores[1:]))
        if fell:
            decreasing.append(index)
            if final != min(stores):
                larger_after_decrease.append(index)
        if final != (stores[-1] if stores else INITIAL):
            not_last.append(index)
        if any(returned[actor] < sizes[actor] for actor in sizes):
            short.append({"run": index, "actors": [actor for actor in sizes if returned[actor] < sizes[actor]], "observation": record["terminal"]["observation"]})
    listed = lambda runs: {"runs": len(runs), "first": runs[0] if runs else None}  # noqa: E731
    return {"what": f"Per explored run: the putstatic transitions on {CACHE} in order, each read as the size its actor asks for "
                    f"(actor 0: {sizes[0]}, actor 1: {sizes[1]}); the observation's first two numbers as what actor 0's and actor 1's own call returned, "
                    "and its third as the final capacity.",
            "runsByStoresAndObservation": dict(sorted(shapes.items())),
            "runsWithASmallerArrayStoredAfterALarger": listed(decreasing),
            "runsWhereAnActorGotFewerBytesThanItAsked": {"runs": len(short), "first": short[0] if short else None},
            "runsWhoseFinalCapacityIsNotTheLastStore": listed(not_last),
            "runsWithADecreasingStoreAndAFinalCapacityAboveTheSmallerStore": listed(larger_after_decrease),
            "runsNotRead": unread}


def monitor_order_check(records, question):
    """T4.13, per explored run: which actor took the class monitor first, and whether the other was blocked on it meanwhile."""
    outer = question["scenario"]["class"] + ".actor0("
    shapes, contended, differing = Counter(), [], []
    for index, record in enumerate(explored_of(records)):
        events = record["events"]
        took = lambda actor, prefix: next((n for n, e in enumerate(events) if e["a"] == actor and e["op"] == MONITORENTER  # noqa: E731
                                           and e["at"].startswith(prefix) and e["fp"] and e["fp"][0][2] == "acq"), None)
        smaller, larger = took(0, outer), took(1, CALL)
        released = next((n for n, e in enumerate(events) if e["a"] == 0 and e["op"] == MONITOREXIT and e["at"].startswith(outer)), None)
        called = next((n for n, e in enumerate(events) if e["a"] == 0 and e["at"].startswith(CALL)), None)
        if None in (smaller, larger, released, called):
            differing.append({"run": index, "why": "a monitor transition of the scenario was not found"})
            continue
        waits = [n for n, e in enumerate(events) if e["a"] == 1 and e.get("note") == "blocked" and e["at"].startswith(CALL) and smaller < n < released]
        own_waits = [n for n, e in enumerate(events) if e["a"] == 0 and e.get("note") == "blocked" and e["at"].startswith(outer)]
        first = "smaller" if smaller < larger else "larger"
        observation = record["terminal"].get("observation")
        shape = (f"first={first} largerBlockedInTheHelper={bool(waits)} beforeTheSmallerCallersCall={bool(waits and waits[0] < called)} "
                 f"smallerBlockedAtItsOuterMonitor={bool(own_waits)} observation={observation}")
        shapes[shape] += 1
        if first == "smaller" and waits:
            contended.append(index)
        if observation != question["monitorOrder"]["observationByFirstOwner"][first]:
            differing.append({"run": index, "first": first, "observation": observation})
    return {"what": "Per explored run: the first monitorenter that acquired the class monitor in the smaller caller's own frame (actor 0, around its call) "
                    f"and in the larger caller's frame of {HELPER}.getEmptyChunk (actor 1); a monitorenter of actor 1 there that the controller notes as "
                    "blocked between actor 0's acquisition and its release; and the observation.",
            "runsByOrderAndObservation": dict(sorted(shapes.items())),
            "contendedSmallerFirstRuns": {"runs": len(contended), "first": contended[0] if contended else None},
            "runsWhoseObservationIsNotTheOneOfTheirOrder": differing}


def directed_history(controller, question):
    """T4.13: the smaller caller takes the class monitor, then the larger caller runs until it is blocked on it in the helper."""
    asked = question["directedHistory"]
    outer = question["scenario"]["class"] + ".actor0("
    runs = []
    for attempt in (1, 2):
        record = controller.run(asked["schedule"])
        events = record["events"]
        position = lambda test: next((n for n, e in enumerate(events) if test(e)), None)  # noqa: E731
        took = position(lambda e: e["a"] == 0 and e["op"] == MONITORENTER and e["at"].startswith(outer) and e["fp"] and e["fp"][0][2] == "acq")
        blocked = position(lambda e: e["a"] == 1 and e.get("note") == "blocked" and e["at"].startswith(CALL))
        called = position(lambda e: e["a"] == 0 and e["at"].startswith(CALL))
        released = position(lambda e: e["a"] == 0 and e["op"] == MONITOREXIT and e["at"].startswith(outer))
        entered = position(lambda e: e["a"] == 1 and e.get("note") == "entered" and e["at"].startswith(CALL))
        order = [took, blocked, called, released, entered]
        runs.append({"attempt": attempt, "given": record["given"], "transitions": len(events), "kind": record["terminal"]["kind"],
                     "observation": record["terminal"].get("observation"),
                     "positions": {"smallerTakesTheClassMonitor": took, "largerBlockedOnItInTheHelper": blocked, "smallerFirstInTheHelper": called,
                                   "smallerReleasesTheClassMonitor": released, "largerEntersTheMonitor": entered},
                     "inTheAskedOrder": None not in order and order == sorted(order), "choicesSha256": digest(json.dumps(record["choices"]).encode())})
    return {"what": asked["what"], "schedule": asked["schedule"], "expected": asked["expected"], "runs": runs,
            "asExpected": all(run["inTheAskedOrder"] and run["observation"] == asked["expected"] for run in runs)
                          and runs[0]["choicesSha256"] == runs[1]["choicesSha256"]}


def swapped_labels(checker, receipt, records, question):
    """The checker's verdict on the same records when the two actors' lengths are read the other way round."""
    swapped = [",".join((b, a, final)) for a, b, final in (item.split(",") for item in question["allowed"])]
    summary = checker.verify(receipt, records, allowed=swapped)
    return {"what": "The independent checker on the landed side's records, with the two actors' lengths exchanged in each allowed observation.",
            "allowedWithSwappedLabels": swapped, "verdict": summary["verdict"], "outside": summary.get("outside", []),
            "expected": question["evidenceControls"]["swappedLabels"]["expected"],
            "asExpected": summary["verdict"] == question["evidenceControls"]["swappedLabels"]["expected"]}


def dropped_order(checker, receipt, records, question):
    """The checker on the records without the runs that take the other actor where the search first branched."""
    explored = explored_of(records)
    first = explored[0]["choices"]
    leaves = [next((n for n, (x, y) in enumerate(zip(run["choices"], first)) if x != y), None) for run in explored[1:]]
    position = min(n for n in leaves if n is not None)
    dropped = {i for i, run in enumerate(explored) if run["choices"][:position] == first[:position] and run["choices"][position] != first[position]}
    renumber = {old: new for new, old in enumerate(i for i in range(len(explored)) if i not in dropped)}
    kept = [run for i, run in enumerate(explored) if i not in dropped]
    replays = [{**run, "replayOf": renumber[run["replayOf"]]} for run in records if "replayOf" in run and run["replayOf"] in renumber]
    terminals = {}
    for run in kept:
        end = run["terminal"]
        terminals.setdefault(ending(run), {"observation": end["observation"], "ends": end["ends"], "kind": end["kind"], "runs": 0})["runs"] += 1
    shortened = {**receipt, "runs": len(kept), "transitions": sum(len(run["events"]) for run in kept), "terminals": list(terminals.values())}
    try:
        summary = checker.verify(shortened, kept + replays, allowed=question["allowed"])
        answer = {"refused": None, "verdict": summary["verdict"], "complete": summary["complete"]}
    except ValueError as refusal:
        answer = {"refused": str(refusal), "verdict": None, "complete": None}
    asked = question["evidenceControls"]["droppedOrder"]["expected"]
    return {"what": "The independent checker on the landed side's records without every run that takes the other actor at the first position where "
                    "a later run leaves the first run, with the receipt's run count, transition count and terminal list made to fit what is left.",
            "position": position, "actorOfTheFirstRunThere": first[position], "runsDropped": len(dropped), "runsKept": len(kept),
            "observationsLeft": sorted(t["observation"] for t in terminals.values()), **answer, "expected": asked,
            "asExpected": (answer["refused"] is not None) == (asked == "refused")}


def repairing_read(explorer, checker, jdk, question, entries, folder, primary):
    """The observer control on the parent archives, compared schedule by schedule with T4.7's parent exploration."""
    asked = question["evidenceControls"]["repairingRead"]
    sources = [CASE / asked["scenario"]["source"], *(CASE / extra["source"] for extra in question.get("with", []))]
    if digest(sources[0].read_bytes()) != asked["scenario"]["sha256"]:
        raise ValueError("the observer control's source is not the registered one")
    folder.mkdir(parents=True)
    try:
        receipt = explorer.explore_case(jdk, sources, asked["scenario"]["class"], question["actors"], entries, folder, max_runs=DEFAULT_RUN_LIMIT)
    finally:
        shutil.rmtree(folder / "build", ignore_errors=True)
    records = records_of(folder, receipt)
    summary = checker.verify(receipt, records, allowed=question["allowed"])
    theirs = {tuple(run["choices"]): run["terminal"].get("observation") for run in explored_of(records)}
    pairs = Counter()
    for run in explored_of(primary):
        pairs[f"{run['terminal'].get('observation')} -> {theirs.get(tuple(run['choices']), 'no run of this schedule')}"] += 1
    reached = sorted(t["terminal"].split(" | ")[0] for t in summary["terminals"])
    return {"what": "RepairingReadHidesShrunkCache on the parent archives: the actors of T4.7 with an observer that calls the helper for 8,194 bytes once "
                    "more before it reads the capacity. Each run of T4.7's parent exploration is paired with the run of the same schedule here.",
            "scenario": asked["scenario"], "complete": summary["complete"], "runs": summary["runs"], "transitions": summary["transitions"],
            "instructions": summary["instructions"], "observationsReached": reached, "expectedObservations": sorted(asked["expectedObservations"]),
            "verdictAgainstT4.7sAllowedObservations": summary["verdict"], "outside": summary.get("outside", []),
            "passiveReadThenRepairingReadBySchedule": dict(sorted(pairs.items())), "expectedPairs": asked["expectedPairs"],
            "asExpected": summary["complete"] and reached == sorted(asked["expectedObservations"]) and sorted(pairs) == sorted(asked["expectedPairs"]),
            "receipt": str((folder / "receipt.json").relative_to(CASE)), "ranWhole": receipt.get("ranWhole") or {}, "explorerSeconds": receipt.get("seconds")}


def explore_one(explorer, checker, jdk, question, sources, entries, folder, limit):
    """One claim on one side. Returns the facts this step records of it and its records; the receipt and the records are the explorer's."""
    side, started = folder.name, time.monotonic()

    def progress(runs, transitions):
        print(f"  {question['claim']} {side}: {runs} runs, {transitions} transitions, {round(time.monotonic() - started)} s", flush=True)

    receipt = explorer.explore_case(jdk, sources, question["scenario"]["class"], question["actors"], entries, folder, max_runs=limit, progress=progress)
    records = records_of(folder, receipt)
    summary = checker.verify(receipt, records, allowed=question["allowed"])
    reached = sorted(t["terminal"].split(" | ")[0] for t in summary["terminals"])
    facts = {"verdict": summary["verdict"], "predicted": question["expected"][side], "complete": summary["complete"], "runs": summary["runs"],
             "transitions": summary["transitions"], "instructions": summary["instructions"], "longestRun": receipt.get("longestRun"),
             "terminals": summary["terminals"], "outside": summary.get("outside", []), "firstStop": summary.get("open"), "runLimit": limit,
             "observationsReached": reached, "observationsPredicted": sorted(question["predictedObservations"][side]),
             "reachedAsPredicted": summary["complete"] and reached == sorted(question["predictedObservations"][side]),
             "raceObligations": summary.get("raceObligations"), "ranWhole": receipt.get("ranWhole") or {},
             "clockReads": sum(r.get("timeReads") or 0 for r in explored_of(records)),
             "replaysInReceipt": len(receipt.get("replays") or []), "recordsBytes": (folder / receipt["records"]["file"]).stat().st_size,
             "scenarioSha256": digest(sources[0].read_bytes()), "scenarioLines": len(sources[0].read_text().splitlines()),
             "explorerSeconds": receipt.get("seconds"), "storeCheck": store_check(records, question)}
    controller = Controller(explorer, jdk, folder, receipt["scenario"], receipt["actors"])
    if question.get("monitorOrder"):
        facts["monitorOrderCheck"] = monitor_order_check(records, question)
    if question.get("directedHistory"):
        facts["directedHistory"] = directed_history(controller, question)
        write(folder / "directed-history.json", {"schema": "hadoop-8518-directed-history/v1", "claim": question["claim"], "side": side,
                                                 "scenario": receipt["scenario"], **facts["directedHistory"]})
    if facts["outside"]:
        facts["witnessReplays"] = replay_outside(controller, explorer, folder, receipt, records, facts["outside"], question)
    facts["wallSeconds"] = round(time.monotonic() - started, 1)
    write(folder / "check.json", {"schema": SCHEMA, "claim": question["claim"], "side": side, "allowed": question["allowed"], **facts})
    return facts, receipt, records


def helper_class(archive):
    with zipfile.ZipFile(archive) as jar:
        return digest(jar.read(HELPER.replace(".", "/") + ".class"))


def one_row(explorer, checker, jdk, plan, question, classpath, laid, folder, relative, kept):
    """The row of one claim and side, with the facts recorded of it. A failure here leaves every other row as it is."""
    claim, side = question["claim"], folder.name
    folder.mkdir(parents=True)
    try:
        sources = [CASE / question["scenario"]["source"], *(CASE / extra["source"] for extra in question.get("with", []))]
        registered = [question["scenario"]["sha256"], *(extra["sha256"] for extra in question.get("with", []))]
        if [digest(source.read_bytes()) for source in sources] != registered:
            raise ValueError("a source of the scenario is not the registered one")
        entries = [{"file": str(laid / item["file"]), "role": "original" if item["file"].startswith(side + "/") else "dependency"} for item in classpath]
        if any(digest(Path(entry["file"]).read_bytes()) != item["sha256"] for entry, item in zip(entries, classpath)):
            raise ValueError("a class path entry is not the archive the public comparison ran")
        (archive,) = [entry["file"] for entry in entries if entry["role"] == "original" and Path(entry["file"]).name.startswith("hadoop-common-")]
        helper = helper_class(archive)
        if helper != plan["evidence"]["classSha256"][side]:
            raise ValueError(f"the {side} archive holds another CoderUtil than the plan registers for that side")
        limit = question.get("runLimits", {}).get(side, DEFAULT_RUN_LIMIT)
        print(f"exploring {claim} ({question['scenario']['class']}) on the {side} archives, at most {limit} runs", flush=True)
        facts, receipt, records = explore_one(explorer, checker, jdk, question, sources, entries, folder, limit)
        facts["helperClassSha256"] = helper
        kept[(claim, side)] = (receipt, records, entries)
        row = {"claim": claim, "side": side, "kind": "schedule-cover", "receipt": f"{relative}/receipt.json"}
    except Exception as error:  # the JVM observations of step one, and the other explorations, stand whatever happens to this one
        facts = {"verdict": "open", "predicted": question["expected"][side], "harnessFailure": f"{type(error).__name__}: {str(error)[-1500:]}"}
        write(folder / "check.json", {"schema": SCHEMA, "claim": claim, "side": side, **facts})
        row = {"claim": claim, "side": side, "kind": "open", "receipt": f"{relative}/check.json",
               "blocker": f"First stop, `harness`: the exploration of `{question['scenario']['class']}` on this side wrote no receipt. {facts['harnessFailure']}"}
    finally:
        shutil.rmtree(folder / "build", ignore_errors=True)
    print(f"  {claim} {side}: {json.dumps({k: facts.get(k) for k in ('verdict', 'complete', 'runs', 'transitions', 'outside', 'firstStop', 'harnessFailure')})[:900]}",
          flush=True)
    return row, facts


def evidence_controls(explorer, checker, jdk, question, kept, out, job):
    """The three controls of T4.7's evidence. Each is tried by itself: one that fails says so and leaves the others."""
    controls = {}

    def tried(name, control):
        try:
            controls[name] = control()
        except Exception as error:
            controls[name] = {"harnessFailure": f"{type(error).__name__}: {str(error)[-1200:]}", "asExpected": False}

    if ("T4.7", "fix") in kept:
        receipt, records, _ = kept[("T4.7", "fix")]
        tried("swappedLabels", lambda: swapped_labels(checker, receipt, records, question))
        tried("droppedOrder", lambda: dropped_order(checker, receipt, records, question))
    if ("T4.7", "parent") in kept:
        _, records, entries = kept[("T4.7", "parent")]
        folder = CASE / f"runs/{job}/schedule-cover/T4.7/observer-control-parent"
        tried("repairingRead", lambda: repairing_read(explorer, checker, jdk, question, entries, folder, records))
    record = {"schema": "hadoop-8518-evidence-controls/v1", "claim": "T4.7", "decides": "no claim and no row", "controls": controls,
              "allAsExpected": len(controls) == 3 and all(control.get("asExpected") for control in controls.values())}
    write(out / "evidence-controls.json", record)
    return record


def schedule_rows(plan, handoff, classpath, laid, out, job):
    """One row a claim and side, in ORDER, and `schedule-cover-summary.json` with what each exploration gave."""
    from targets import schedule_explorer as explorer
    import schedule_cover as checker
    pin = plan["route"]["scheduleCover"]
    if digest((CASE / pin["path"]).read_bytes()) != pin["sha256"]:
        raise ValueError("the schedule-cover question is not the file the plan registers")
    questions = {entry["claim"]: entry for entry in load(CASE / pin["path"])["claims"]}
    jdk = Path(handoff["jdk"]["path"]).expanduser()
    started, done, kept = time.monotonic(), {}, {}
    for claim, side in ORDER:
        relative = f"runs/{job}/schedule-cover/{claim}/{side}"
        done[(claim, side)] = one_row(explorer, checker, jdk, plan, questions[claim], classpath[side], laid, CASE / relative, relative, kept)
    controls = evidence_controls(explorer, checker, jdk, questions["T4.7"], kept, out, job)
    print(f"  evidence controls: {json.dumps({name: control.get('asExpected') for name, control in controls['controls'].items()})}", flush=True)
    write(out / "schedule-cover-summary.json", {
        "schema": "hadoop-8518-schedule-summary/v1", "order": [f"{claim}/{side}" for claim, side in ORDER],
        "explorations": {f"{claim}/{side}": done[(claim, side)][1] for claim, side in ORDER},
        "evidenceControls": "evidence-controls.json", "evidenceControlsAsExpected": controls["allAsExpected"],
        "wallSeconds": round(time.monotonic() - started, 1), "peakChildProcessKiB": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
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
        operation = "Check that the landed test the caller compiles is the pinned blob"
        landed_test_source(out)
        with tempfile.TemporaryDirectory(prefix="hadoop-8518-") as tmp:
            work = Path(tmp)
            operation = "Run the registered histories on both original hadoop-common archives"
            run_public(plan, handoff, task, PUBLIC, out, work, execution)
            project_test_runs(work / "build", out)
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
