"""The review job of Vert.x #6112's reassessment `schedule-cover-1`: the twenty registered caller histories on both
original vertx-core archives, then every schedule of one release and one acquire on a one-stripe recycler pool.

Step one is the ordinary public comparison (`project_worker.run_public`): the two pins are rebuilt from the setup's
bundle, bound to its receipt, and each history of `public/comparison.json` runs in a JVM of its own on each side.
The caller and its histories are the first review's, byte for byte.

Step two gives the same rebuilt archives to the schedule explorer (`examples/tools/targets/schedule_explorer.py`,
called as it landed), once a claim and side, one exploration after the other. Actor 0 calls the original
`releasePooled(B)` once and actor 1 the original `acquirePooled()` once, on a `StripedLockFreePool(1)`:

- T5.24, `SoleReleaseKeptOrTakenFromEmptyStack`: the ordinary class, the stack empty (the empty-stack control);
- T5.25, `SoleReleaseKeptOrTakenFromEmptyStackJava21`: the same on the Java 21 class;
- T5.7, `BothRecyclersKeptByReleaseAndAcquire`: the ordinary class, the stack holding A;
- T5.8, `BothRecyclersKeptByReleaseAndAcquireJava21`: the same on the Java 21 class.

Each scenario is a class under `public/scenario/`, registered by digest in `schedule-cover.json`, which the plan
pins. The side's own archives (the two jars the setup built at that pin) are marked `original`, the rest of the
class path `dependency`. Before an exploration the step holds the pool class and its node, as members of the side's
vertx-core archive, to the digests the plan registers for that side and binding, and requires that no other entry
of the class path provides that class. An exploration that wrote a receipt gets a `schedule-cover` row, which the
publisher reads again with the independent checker; one that wrote none gets an open row with the reason.

Beside each receipt this step keeps, as its own records and no part of the explorer's:

- `check.json`: the independent checker's summary of the records against the registered observations; the
  registered terminal observations against the ones reached; whether every run ended with both actors returned; the
  class members bound; and the link-order check. For every explored run that check reads from the record where the
  release stored its new node's link (`putfield` of `Node.next`), where each of its compare-and-sets of the head
  array ran, where the acquire read the link of the release's node (`getfield` of `Node.next` on that object) and
  whether the acquire took that node. It decides no row;
- `witness.txt` and `witness-replays.json`, where the exploration reached an observation outside the allowed ones:
  the schedule as lines, whether the explorer's own receipt holds a second run of it, and what two further runs of
  that schedule by the explorer's controller gave.

Two controls of the evidence are run for T5.7 and for T5.8 and recorded in `evidence-controls.json`. They decide no
claim and give no row:

- a dropped order: the landed side's records without the runs that take the other actor at the first place where
  the search branched, with the receipt's counts made to fit, given to the independent checker;
- the next public acquires: `NextAcquiresReturnTheKeptRecycler` (and its Java 21 twin), the claim's own scenario
  with an observer that calls `acquirePooled()` twice more after reading the chain, explored on each side.

T5.9, the memory-model qualification, gets an open row a side. The explorer runs under sequential consistency only,
so nothing here is evidence under the Java memory model; `memory-model-open.json` says so and carries, from T5.7's
link-order check, the sites of the accesses the claim binds as they were executed.

Nothing here decides a claim, and no class of Vert.x, Jackson or the JDK is replaced, rewritten or summarized. The
explorer's `build/` folders (its compiled controller and launcher and the compiled scenario) are removed once their
digests are in `classpath.json`.

    python3 review_recycler_stack_schedules.py WORK_KEY     as a verification job, on the readiness receipt of the plan's task
"""
import gzip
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

ORDER = [("T5.24", "fix"), ("T5.25", "fix"), ("T5.7", "fix"), ("T5.8", "fix"),
         ("T5.24", "parent"), ("T5.25", "parent"), ("T5.7", "parent"), ("T5.8", "parent")]
CONTROLLED = ("T5.7", "T5.8")
DEFAULT_RUN_LIMIT = 20000
POOLS = {"ordinary": "io.vertx.core.json.jackson.HybridJacksonPool$StripedLockFreePool",
         "java21": "io.vertx.core.json.jackson.v3.HybridJacksonPool$StripedLockFreePool"}
MEMBERS = {"ordinary": ("Jackson 2", ""), "java21": ("Jackson 3", "META-INF/versions/21/")}
ARRAY_ACCESS = "java.lang.invoke.VarHandleReferences$Array"
GETFIELD, PUTFIELD = 0xb4, 0xb5
SCHEMA = "vertx-6112-schedule-check/v1"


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
    pool = POOLS[question["binding"]]
    lines, replays = [], []
    for key in outside:
        terminal = next(t for t in receipt["terminals"] if t["observation"] + " | " + t["ends"] == key)
        first = explored[terminal["first"]]
        rows = explorer.witness(folder, key, only=(pool, ARRAY_ACCESS))
        lines += [f"# {key}: run {terminal['first']} of the exploration, {len(first['events'])} transitions, {len(rows)} of them in {pool}, "
                  f"its node or {ARRAY_ACCESS}", *rows, ""]
        replays.append({"terminal": key, "run": terminal["first"], "transitions": len(first["events"]), "runsEndingHere": terminal["runs"],
                        "scheduleSha256": digest(json.dumps(first["choices"]).encode()),
                        "replayedByTheExplorationItself": bool(own.get(terminal["first"], {}).get("repeated")),
                        "replaysByThisStep": controller.twice(first)})
    (folder / "witness.txt").write_text("\n".join(lines) + "\n")
    write(folder / "witness-replays.json", {"schema": "vertx-6112-witness-replays/v1", "claim": question["claim"], "scenario": receipt["scenario"],
                                            "replays": replays})
    return replays


def link_order_check(records, question, side):
    """Per explored run: where the release stored its node's link and published the node, and what the acquire read of it."""
    pool = POOLS[question["binding"]]
    link, release, acquire = pool + "$Node.next", pool + ".releasePooled(", pool + ".acquirePooled("
    touched = lambda event, mode: [e[1] for e in event["fp"] if e[0] == "f" and e[2] == link and mode in e[3]]  # noqa: E731
    unsafe = lambda event, name: [e[1] for e in event["fp"] if e[0] == "u" and e[2] == name]  # noqa: E731
    shapes, sites, arrays, unread = Counter(), {}, [], []
    before_store, unlinked_publication, before_publication, release_retry, acquire_retry, lost = [], [], [], [], [], []

    def site(role, at):
        sites.setdefault(role, Counter())[at] += 1

    for index, record in enumerate(explored_of(records)):
        events, observation = record["events"], record["terminal"].get("observation")
        stores = [(n, node) for n, e in enumerate(events) if e["a"] == 0 and e["op"] == PUTFIELD and e["at"].startswith(release) for node in touched(e, "w")]
        attempts = [n for n, e in enumerate(events) if e["a"] == 0 and unsafe(e, "compareAndSetReference")]
        reads = [(n, node) for n, e in enumerate(events) if e["a"] == 1 and e["op"] == GETFIELD and e["at"].startswith(acquire) for node in touched(e, "r")]
        pops = [n for n, e in enumerate(events) if e["a"] == 1 and unsafe(e, "compareAndSetReference")]
        taken = [node for e in events if e["a"] == 1 and e["op"] == PUTFIELD and e["at"].startswith(acquire) for node in touched(e, "w")]
        nodes = {node for _, node in stores}
        if record["terminal"]["kind"] != "complete" or len(nodes) != 1 or not attempts:
            unread.append(index)
            continue
        (node,), published = nodes, attempts[-1]
        arrays.append(len({array for e in events for name in ("compareAndSetReference", "getReferenceVolatile") for array in unsafe(e, name)}))
        for n, e in enumerate(events):
            if e["a"] == 0 and e["op"] == PUTFIELD and e["at"].startswith(release) and touched(e, "w"):
                site("the release's plain store of its node's link", e["at"])
            if e["a"] == 1 and e["op"] == GETFIELD and e["at"].startswith(acquire) and touched(e, "r"):
                site("the acquire's plain read of a head node's link", e["at"])
            for name, role in (("compareAndSetReference", "compare-and-set of the head array"), ("getReferenceVolatile", "volatile read of the head array")):
                if unsafe(e, name):
                    owner = "the release's " if e["a"] == 0 else "the acquire's "
                    caller = next(events[m]["at"] for m in range(n, -1, -1) if events[m]["a"] == e["a"] and events[m]["at"].startswith(pool + "."))
                    site(owner + role + ", called at", caller)
                    site(owner + role + ", executed at", e["at"])
        linked_first = all(any(earlier < n < attempt for n, _ in stores) for earlier, attempt in zip([-1, *attempts], attempts))
        early = [n for n, read in reads if read == node and not any(m < n for m, _ in stores)]
        shape = (f"releaseAttempts={len(attempts)} acquireAttempts={len(pops)} linkStoredBeforeEachAttempt={linked_first} "
                 f"acquireReadTheNewNodesLinkBeforeItsStore={bool(early)} acquireTookTheNewNode={node in taken} observation={observation}")
        shapes[shape] += 1
        if early:
            before_store.append(index)
        if not linked_first:
            unlinked_publication.append(index)
        if any(n < published for n, read in reads if read == node):
            before_publication.append(index)
        if len(attempts) > 1:
            release_retry.append(index)
        if len(pops) > 1:
            acquire_retry.append(index)
        if observation == question["linkOrder"]["lossObservation"]:
            lost.append(index)
    listed = lambda runs: {"runs": len(runs), "first": runs[0] if runs else None}  # noqa: E731
    asked, read = question["linkOrder"]["expected"][side], len(explored_of(records)) - len(unread)
    answers = {
        "linkStoredBeforeEveryAttempt": "every run" if not unlinked_publication else "no run" if len(unlinked_publication) == read else "some runs",
        "readsOfTheNewNodesLinkBeforeItsStore": ("none" if not before_store else "exactly the runs that end in the loss observation" if before_store == lost
                                                 else "some, each ending in the loss observation" if set(before_store) <= set(lost) else "other"),
        "releaseRetryReached": bool(release_retry), "acquireRetryReached": bool(acquire_retry)}
    return {"what": f"Per explored run, from its record: actor 0's putfield transitions on {link} in releasePooled (the store of its new node's link), "
                    "each of its compareAndSetReference transitions on the head array (an attempt to publish the node; the last one succeeded, since "
                    f"the release returned), actor 1's getfield transitions on {link} of that same node in acquirePooled, its own "
                    "compareAndSetReference transitions, and whether its putfield of a popped node's link was on that node.",
            "lossObservation": question["linkOrder"]["lossObservation"], "runsByShape": dict(sorted(shapes.items())),
            "runsWhereAnAttemptHadNoLinkStoreBeforeIt": listed(unlinked_publication),
            "runsWhereTheAcquireReadTheNewNodesLinkBeforeItsStore": listed(before_store),
            "runsWhereTheAcquireReadTheNewNodesLinkBeforeItsPublication": listed(before_publication),
            "runsEndingInTheLossObservation": listed(lost),
            "runsWithAReleaseRetry": listed(release_retry), "runsWithAnAcquireRetry": listed(acquire_retry),
            "headArraysTouchedInOneRun": sorted(set(arrays)), "sites": {role: dict(sorted(counts.items())) for role, counts in sorted(sites.items())},
            "runsNotRead": unread, "answers": answers, "expected": asked,
            "asExpected": not unread and not before_publication and set(arrays) == {1} and all(answers[key] == value for key, value in asked.items())}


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


def next_acquires(explorer, checker, jdk, question, side, entries, folder):
    """The observer control on one side: the claim's scenario, then two further public acquires after the chain is read."""
    asked = question["evidenceControls"]["nextPublicAcquires"]
    sources = [CASE / asked["scenario"]["source"], CASE / question["scenario"]["source"]]
    if [digest(source.read_bytes()) for source in sources] != [asked["scenario"]["sha256"], question["scenario"]["sha256"]]:
        raise ValueError("a source of the observer control is not the registered one")
    folder.mkdir(parents=True)
    try:
        receipt = explorer.explore_case(jdk, sources, asked["scenario"]["class"], question["actors"], entries, folder, max_runs=DEFAULT_RUN_LIMIT)
    finally:
        shutil.rmtree(folder / "build", ignore_errors=True)
    records = records_of(folder, receipt)
    summary = checker.verify(receipt, records, allowed=asked["expectedObservations"][side])
    reached = sorted(t["terminal"].split(" | ")[0] for t in summary["terminals"])
    walked = sorted({observation.split(" drain=")[0] for observation in reached})
    return {"scenario": asked["scenario"], "complete": summary["complete"], "runs": summary["runs"], "transitions": summary["transitions"],
            "instructions": summary["instructions"], "observationsReached": reached, "expectedObservations": sorted(asked["expectedObservations"][side]),
            "chainObservationsReached": walked, "runsByObservation": {t["terminal"].split(" | ")[0]: t["runs"] for t in summary["terminals"]},
            "bothActorsReturnedInEveryRun": all(t["terminal"].endswith(" | returned,returned") for t in summary["terminals"]),
            "asExpected": summary["complete"] and reached == sorted(asked["expectedObservations"][side]),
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
    pool, other = POOLS[question["binding"]], POOLS["java21" if question["binding"] == "ordinary" else "ordinary"]
    calls = [all(any(e["a"] == actor and e["at"].startswith(pool + method) for e in record["events"])
                 for actor, method in ((0, ".releasePooled("), (1, ".acquirePooled("))) for record in explored_of(records)]
    strays = sum(1 for record in explored_of(records) for e in record["events"] if e["at"].startswith(other))
    facts = {"verdict": summary["verdict"], "predicted": question["expected"][side], "complete": summary["complete"], "runs": summary["runs"],
             "transitions": summary["transitions"], "instructions": summary["instructions"], "longestRun": receipt.get("longestRun"),
             "terminals": summary["terminals"], "outside": summary.get("outside", []), "firstStop": summary.get("open"), "runLimit": limit,
             "observationsReached": reached, "observationsPredicted": sorted(question["predictedObservations"][side]),
             "reachedAsPredicted": summary["complete"] and reached == sorted(question["predictedObservations"][side]),
             "bothActorsReturnedInEveryRun": all(t["terminal"].endswith(" | returned,returned") for t in summary["terminals"]),
             "everyRunCallsTheBoundPoolClass": all(calls), "transitionsInTheOtherBindingsPoolClass": strays,
             "raceObligations": summary.get("raceObligations"), "ranWhole": receipt.get("ranWhole") or {}, "memoryModel": receipt.get("memoryModel"),
             "clockReads": sum(r.get("timeReads") or 0 for r in explored_of(records)),
             "replaysInReceipt": len(receipt.get("replays") or []), "recordsBytes": (folder / receipt["records"]["file"]).stat().st_size,
             "scenarioSha256": digest(sources[0].read_bytes()), "scenarioLines": len(sources[0].read_text().splitlines()),
             "explorerSeconds": receipt.get("seconds"), "linkOrderCheck": link_order_check(records, question, side)}
    if facts["outside"]:
        controller = Controller(explorer, jdk, folder, receipt["scenario"], receipt["actors"])
        facts["witnessReplays"] = replay_outside(controller, explorer, folder, receipt, records, facts["outside"], question)
    facts["wallSeconds"] = round(time.monotonic() - started, 1)
    return facts, receipt, records


def bound_members(entries, binding, plan, side):
    """The pool class and its node as the side's vertx-core archive holds them, and that nothing else on the class path provides them."""
    label, prefix = MEMBERS[binding]
    registered = plan["evidence"]["classMembersSha256"][label]
    path = POOLS[binding].replace(".", "/")
    pinned = plan["environments"]["observation"]["artifacts"][side]
    (archive,) = [entry["file"] for entry in entries if entry["role"] == "original" and Path(entry["file"]).name in pinned]
    if digest(Path(archive).read_bytes()) != pinned[Path(archive).name]:
        raise ValueError(f"the {side} vertx-core archive is not the one the plan's observation role pins")
    bound, providers = {}, []
    for entry in entries:
        with zipfile.ZipFile(entry["file"]) as jar:
            names = [name for name in jar.namelist() if name.endswith(path + ".class") or name.endswith(path + "$Node.class")]
            providers += [{"archive": Path(entry["file"]).name, "entry": name} for name in names]
            if entry["file"] == archive:
                bound = {name: digest(jar.read(name)) for name in names}
    wanted = {prefix + path + ".class", prefix + path + "$Node.class"}
    if set(bound) != wanted or len(providers) != 2:
        raise ValueError(f"the {binding} pool class and its node are not provided once, by the {side} vertx-core archive, as {sorted(wanted)}: {providers}")
    if any(registered[name][side] != sha for name, sha in bound.items()):
        raise ValueError(f"the {side} archive holds another {binding} pool class or node than the plan registers for that side")
    return {"archive": Path(archive).name, "archiveSha256": pinned[Path(archive).name], "members": bound, "otherProvidersOnTheClassPath": 0}


def one_row(explorer, checker, jdk, plan, question, classpath, laid, folder, relative, kept):
    """The row of one claim and side, with the facts recorded of it. A failure here leaves every other row as it is."""
    claim, side = question["claim"], folder.name
    folder.mkdir(parents=True)
    try:
        sources = [CASE / question["scenario"]["source"]]
        if digest(sources[0].read_bytes()) != question["scenario"]["sha256"]:
            raise ValueError("the scenario's source is not the registered one")
        entries = [{"file": str(laid / item["file"]), "role": "original" if item["file"].startswith(side + "/") else "dependency"} for item in classpath]
        if any(digest(Path(entry["file"]).read_bytes()) != item["sha256"] for entry, item in zip(entries, classpath)):
            raise ValueError("a class path entry is not the archive the public comparison ran")
        members = bound_members(entries, question["binding"], plan, side)
        limit = question.get("runLimits", {}).get(side, DEFAULT_RUN_LIMIT)
        print(f"exploring {claim} ({question['scenario']['class']}) on the {side} archives, at most {limit} runs", flush=True)
        facts, receipt, records = explore_one(explorer, checker, jdk, question, sources, entries, folder, limit)
        facts["boundMembers"] = members
        kept[(claim, side)] = (receipt, records, entries)
        row = {"claim": claim, "side": side, "kind": "schedule-cover", "receipt": f"{relative}/receipt.json"}
    except Exception as error:  # the JVM observations of step one, and the other explorations, stand whatever happens to this one
        facts = {"verdict": "open", "predicted": question["expected"][side], "harnessFailure": f"{type(error).__name__}: {str(error)[-1500:]}"}
        row = {"claim": claim, "side": side, "kind": "open", "receipt": f"{relative}/check.json",
               "blocker": f"First stop, `harness`: the exploration of `{question['scenario']['class']}` on this side wrote no receipt. {facts['harnessFailure']}"}
    finally:
        shutil.rmtree(folder / "build", ignore_errors=True)
    write(folder / "check.json", {"schema": SCHEMA, "claim": claim, "side": side, "binding": question["binding"], "allowed": question["allowed"], **facts})
    print(f"  {claim} {side}: {json.dumps({k: facts.get(k) for k in ('verdict', 'complete', 'runs', 'transitions', 'outside', 'firstStop', 'harnessFailure')})[:900]}",
          flush=True)
    return row, facts


def evidence_controls(explorer, checker, jdk, questions, kept, out, job):
    """The two controls of T5.7's and of T5.8's evidence. Each is tried by itself: one that fails says so and leaves the others."""
    record = {"schema": "vertx-6112-evidence-controls/v1", "decides": "no claim and no row", "claims": {}}
    for claim in CONTROLLED:
        question, controls = questions[claim], {}

        def tried(name, control):
            try:
                controls[name] = control()
            except Exception as error:
                controls[name] = {"harnessFailure": f"{type(error).__name__}: {str(error)[-1200:]}", "asExpected": False}

        if (claim, "fix") in kept:
            receipt, records, _ = kept[(claim, "fix")]
            tried("droppedOrder", lambda: dropped_order(checker, receipt, records, question))
        for side in ("fix", "parent"):
            if (claim, side) in kept:
                entries = kept[(claim, side)][2]
                folder = CASE / f"runs/{job}/schedule-cover/{claim}/next-acquires-{side}"
                tried(f"nextPublicAcquires/{side}", lambda: next_acquires(explorer, checker, jdk, question, side, entries, folder))
        record["claims"][claim] = {"binding": question["binding"], "what": question["evidenceControls"]["nextPublicAcquires"]["what"], "controls": controls,
                                   "allAsExpected": len(controls) == 3 and all(control.get("asExpected") for control in controls.values())}
    record["allAsExpected"] = all(entry["allAsExpected"] for entry in record["claims"].values())
    write(out / "evidence-controls.json", record)
    return record


def memory_model_rows(plan, done, out, job):
    """T5.9 stays a memory-model row: an open row a side, with the sites the explorations executed under sequential consistency."""
    claim = next(row for row in plan["claims"] if row["id"] == "T5.9")
    record = {"schema": "vertx-6112-memory-model-open/v1", "claim": "T5.9", "route": "none in this assessment",
              "why": "The schedule explorer, this assessment's one route, runs the original classes under sequential consistency. It derives no "
                     "happens-before order and enumerates no read source, so a result of it is no evidence under the Java memory model. No other route "
                     "was asked: the first review's read-source route refused the pool's receiver.",
              "predecessor": claim["qualification"], "sides": {}}
    rows = []
    for side in ("parent", "fix"):
        facts = done.get(("T5.7", side), ({}, {}))[1]
        order = facts.get("linkOrderCheck")
        if order:
            record["sides"][side] = {"from": f"runs/{job}/schedule-cover/T5.7/{side}/check.json", "memoryModelOfTheReceipt": facts.get("memoryModel"),
                                     "runs": facts["runs"], "complete": facts["complete"], "sites": order["sites"], "answers": order["answers"],
                                     "runsWhereTheAcquireReadTheNewNodesLinkBeforeItsStore": order["runsWhereTheAcquireReadTheNewNodesLinkBeforeItsStore"],
                                     "runsWhereAnAttemptHadNoLinkStoreBeforeIt": order["runsWhereAnAttemptHadNoLinkStoreBeforeIt"]}
            seen = (f"Under sequential consistency, in the {facts['runs']} explored runs of T5.7 on this revision, the release stored its new node's link "
                    f"before each of its compare-and-sets of the head array in {order['answers']['linkStoredBeforeEveryAttempt']}, and the acquire read "
                    f"that link before its store in {order['runsWhereTheAcquireReadTheNewNodesLinkBeforeItsStore']['runs']} run(s). The sites of those "
                    "accesses, as executed, are in the record.")
        else:
            seen = "T5.7's exploration on this revision gave no link-order check, so no access site is recorded."
        text = ("First stop, `memory`: no route of this assessment derives a happens-before order. The schedule explorer runs the original classes under "
                "sequential consistency only, and the first review's read-source route refused the pool's receiver. " + seen + " That binds the plain "
                "store, the publishing compare-and-set and the plain read to instructions of the original methods; it is no evidence under the Java "
                "memory model, and the qualification stays open on this revision.")
        rows.append({"claim": "T5.9", "side": side, "kind": "open", "blocker": text, "receipt": f"runs/{job}/memory-model-open.json"})
    write(out / "memory-model-open.json", record)
    return rows


def schedule_rows(plan, handoff, classpath, laid, out, job):
    """One row a claim and side, in ORDER, T5.9's open rows, and `schedule-cover-summary.json` with what each exploration gave."""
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
    controls = evidence_controls(explorer, checker, jdk, questions, kept, out, job)
    print(f"  evidence controls: {json.dumps({claim: {name: c.get('asExpected') for name, c in entry['controls'].items()} for claim, entry in controls['claims'].items()})}",
          flush=True)
    memory = memory_model_rows(plan, done, out, job)
    write(out / "schedule-cover-summary.json", {
        "schema": "vertx-6112-schedule-summary/v1", "order": [f"{claim}/{side}" for claim, side in ORDER],
        "explorations": {f"{claim}/{side}": done[(claim, side)][1] for claim, side in ORDER},
        "evidenceControls": "evidence-controls.json", "evidenceControlsAsExpected": controls["allAsExpected"], "memoryModel": "memory-model-open.json",
        "wallSeconds": round(time.monotonic() - started, 1), "peakChildProcessKiB": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
        "stepLines": len(Path(__file__).read_text().splitlines())})
    return [done[pair][0] for pair in ORDER] + memory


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
