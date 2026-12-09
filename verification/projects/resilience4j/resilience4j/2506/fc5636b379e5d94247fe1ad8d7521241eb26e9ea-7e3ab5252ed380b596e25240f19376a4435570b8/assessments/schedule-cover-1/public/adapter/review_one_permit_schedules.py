"""The review job of Resilience4j #2506, reassessment `schedule-cover-1`: the registered histories on both original
bulkhead archives, then every schedule the explorer reaches of the three registered scenarios on the fix's.

Step one is the ordinary public comparison (`project_worker.run_public`) with the first review's caller, unchanged:
both pins are rebuilt from the setup's bundle, bound to its receipt, and each history of `public/comparison.json`
runs in a JVM of its own on each side it is registered for. One line of it is taken out of the rows, as the brief
asks: X4.7's observation holds three subjects in one line (the original class and two recompilations), so it is kept
as `lost-return-finite.json` and X4.7 gets an open row on the fix that says where its control is recorded.

Step two reads the rebuilt parent archive for the asynchronous entry: a claim registered for the fix alone gets a
parent row that says the entry is absent there, with that reading as its receipt.

Step three calls `targets.schedule_explorer.explore_case` once for each claim of `schedule-cover.json` on the fix's
archives of step one, marked `original`, with the JDK the plan's observation role pins, and adds one `schedule-cover`
row a claim. The publisher reads the run records again; nothing here decides a row.

Step four is diagnostics, and none of them is a row:
- the unshaped state: X4.6's two calls from the state as public calls alone make it, on the bulkhead's own scheduler;
- the lost-return control (X4.7): X4.6's scenario explored on the diagnostic class (the fix's source with the return
  of a reserved permit left out for a polled request that lost its grant), the schedule that ends outside the allowed
  observations run twice more, and one directed schedule (H up to its grant decision on W1, then the cancellation
  whole, then H) run twice on the original class, on the unchanged recompilation and on the diagnostic class;
- the registered explorations and the control again with the controller of this case's proposal in place of the
  landed one, compiled from the proposal's blob. The shared explorer is not changed.

    python3 review_one_permit_schedules.py WORK_KEY     as a verification job, on the readiness receipt of the plan's task
"""
import gzip
import hashlib
import json
import os
import resource
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path.cwd()
CASE = Path(__file__).resolve().parents[2]
PUBLIC = CASE / "public"
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))

import case_helpers  # noqa: E402
import project_environment  # noqa: E402
from project_evidence import digest, load, registered_plan, work_key, write  # noqa: E402
from project_worker import run_public  # noqa: E402

SCHEMA = "resilience4j-2506-schedule-check/v1"
BULKHEAD = "io/github/resilience4j/bulkhead/Bulkhead"
SEMAPHORE = "io/github/resilience4j/bulkhead/internal/SemaphoreBulkhead"
SHOWN = ("io.github.resilience4j.bulkhead.internal.SemaphoreBulkhead", "java.util.concurrent.Semaphore", "java.util.concurrent.atomic.AtomicInteger",
         "java.util.concurrent.ConcurrentLinkedQueue.poll", "java.util.concurrent.ConcurrentLinkedQueue.remove")
KEPT_RECORDS = 4 * 1024 * 1024      # a diagnostic's run records are kept when no larger than this, else their digest alone
PARALLEL = 4
CHECKING = threading.Lock()         # one set of run records in memory at a time
RETURNS = ("                if (permission == null || !permission.tryGrant()) {\n"
           "                    semaphore.release();\n"
           "                    continue;\n"
           "                }\n")
LOSES = ("                if (permission == null) {\n"
         "                    semaphore.release();\n"
         "                    continue;\n"
         "                }\n"
         "                if (!permission.tryGrant()) {\n"
         "                    continue;\n"
         "                }\n")


def records_of(folder, receipt):
    with gzip.open(folder / receipt["records"]["file"], "rt") as lines:
        return [json.loads(line) for line in lines]


def ending(record):
    end = record["terminal"]
    return end.get("observation", end.get("kind", "")) + " | " + end.get("ends", "")


def same_run(a, b):
    """Two runs took the same choices, executed the same instructions and ended in the same observation."""
    key = lambda record: [(e["a"], e["at"], e["op"]) for e in record["events"]]  # noqa: E731
    return a["choices"] == b["choices"] and key(a) == key(b) and ending(a) == ending(b)


def untold(entry):
    """A footprint entry for a field whose object the controller was not told."""
    return entry[0] == "F"


def dependence(explorer, records):
    """Why a search is as large as it is, from its own records: for each run, the pairs of transitions of different
    actors that the explorer may not reorder, and how many of those pairs exist only because one side is a field
    access whose object was not told (a field of a hidden class, which a lambda's class is)."""
    pairs, without_object, untold_fields = [], [], {}
    for record in records:
        if "replayOf" in record:
            continue
        by_actor, fields = {}, {}
        for event in record["events"]:
            if event["fp"]:
                by_actor.setdefault(event["a"], []).append((event["fp"], [e for e in event["fp"] if not untold(e)]))
                for entry in event["fp"]:
                    if untold(entry):
                        name = entry[1].split("+0x", 1)[0] + "." + entry[1].rsplit(".", 1)[-1] if "+0x" in entry[1] else entry[1]
                        fields[name] = fields.get(name, 0) + 1
        count = bare = 0
        actors = sorted(by_actor)
        for n, first in enumerate(actors):
            for second in actors[n + 1:]:
                for whole, told in by_actor[first]:
                    for other, other_told in by_actor[second]:
                        if explorer.dependent(whole, other):
                            count += 1
                            if not (told and other_told and explorer.dependent(told, other_told)):
                                bare += 1
        pairs.append(count)
        without_object.append(bare)
        for name, times in fields.items():
            untold_fields[name] = max(untold_fields.get(name, 0), times)
    if not pairs:
        return {}
    return {"dependentPairsARun": {"least": min(pairs), "most": max(pairs)},
            "ofThemOnlyThroughAFieldWithNoObject": {"least": min(without_object), "most": max(without_object)},
            "accessesARunOfFieldsWithNoObject": dict(sorted(untold_fields.items()))}


def expiry_order(records):
    """X4.19: per terminal observation, in how many runs T's store of its returned flag preceded H's read of it."""
    seen = {}
    for record in records:
        if "replayOf" in record:
            continue
        stored = read = None
        for n, event in enumerate(record["events"]):
            for entry in event["fp"]:
                if entry[0] == "f" and str(entry[2]).endswith("$History.expiryReturned"):
                    if "w" in entry[3] and stored is None:
                        stored = n
                    if "r" in entry[3] and read is None:
                        read = n
        key = ending(record)
        row = seen.setdefault(key, {"expiryReturnedBeforeTheReleaseBegan": 0, "releaseBeganFirst": 0, "notBoth": 0})
        row["notBoth" if stored is None or read is None else "expiryReturnedBeforeTheReleaseBegan" if stored < read else "releaseBeganFirst"] += 1
    return seen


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


def explore_one(explorer, checker, jdk, question, sources, entries, folder, limit, keep=None, after=None):
    """One scenario on one class path. Returns the facts this step records of it; the receipt and the records are the
    explorer's. `keep` is the size above which the records are replaced by their digest; `after(folder, receipt,
    records, facts)` adds what a caller reads while the build folder and the records are still there."""
    name, started, scenario = folder.relative_to(folder.parents[2]).as_posix(), time.monotonic(), question["scenario"]["class"]

    def progress(runs, transitions):
        print(f"  {name}: {runs} runs, {transitions} transitions, {round(time.monotonic() - started)} s", flush=True)

    options = {"max_runs": limit, "progress": progress}
    if question.get("timedWaits"):
        options["timed_waits"] = question["timedWaits"]
    receipt = explorer.explore_case(jdk, sources, scenario, question["actors"], entries, folder, **options)
    explored = round(time.monotonic() - started, 1)
    with CHECKING:
        records = records_of(folder, receipt)
        summary = checker.verify(receipt, records, allowed=question["allowed"])
        facts = {"verdict": summary["verdict"], "complete": summary["complete"], "runs": summary["runs"], "transitions": summary["transitions"],
                 "instructions": summary["instructions"], "longestRun": receipt.get("longestRun"), "terminals": summary["terminals"],
                 "outside": summary.get("outside", []), "firstStop": summary.get("open"), "runLimit": limit,
                 "ranWhole": receipt.get("ranWhole") or {}, "clockReads": sum(r.get("timeReads") or 0 for r in records if "replayOf" not in r),
                 "replaysInReceipt": [{"terminal": r["terminal"], "of": r["of"], "repeated": r["repeated"]} for r in receipt.get("replays") or []],
                 "recordsBytes": (folder / receipt["records"]["file"]).stat().st_size, "recordsSha256": receipt["records"]["sha256"],
                 "controllerSha256": receipt["sources"]["ScheduleController.java"], "scenarioSha256": digest(sources[0].read_bytes()),
                 "scenarioLines": len(sources[0].read_text().splitlines()), "explorerSeconds": receipt.get("seconds"), "exploredSeconds": explored,
                 "firstRunOfEachTerminal": {t["observation"]: t["first"] for t in receipt["terminals"]}}
        if "predicted" in question:
            facts["predicted"] = question["predicted"]
        facts["dependence"] = dependence(explorer, records)
        if question["actors"] == 3:
            facts["expiryOrder"] = expiry_order(records)
        for key in facts["outside"]:
            rows = explorer.witness(folder, key, only=(*SHOWN, scenario))
            with (folder / "witness.txt").open("a") as lines:
                lines.write(f"# {key}: the first schedule that reached it, {len(rows)} of its transitions (the scenario, the bulkhead's classes, "
                            f"the semaphore, the request's state and the queue's poll and remove)\n" + "\n".join(rows) + "\n\n")
        if after:
            facts.update(after(folder, receipt, records, facts))
        del records
    if keep is not None and facts["recordsBytes"] > keep:
        (folder / receipt["records"]["file"]).unlink()
        facts["recordsKept"] = False
    facts["wallSeconds"] = round(time.monotonic() - started, 1)
    return facts


def one(explorer, checker, jdk, question, entries, folder, limit, *, row=None, keep=None, after=None):
    """One exploration under `folder`, with `check.json` beside it. A failure here leaves every other exploration as it
    is. Returns (the review's row or None, the facts)."""
    folder.mkdir(parents=True)
    scenario, facts = question["scenario"]["class"], {}
    try:
        source = CASE / question["scenario"]["source"]
        if digest(source.read_bytes()) != question["scenario"]["sha256"]:
            raise ValueError("the scenario's source is not the registered one")
        print(f"exploring {scenario} under {folder.relative_to(CASE)}, at most {limit} runs", flush=True)
        facts = explore_one(explorer, checker, jdk, question, [source], entries, folder, limit, keep, after)
        answer = row and {**row, "kind": "schedule-cover", "receipt": f"{folder.relative_to(CASE).as_posix()}/receipt.json"}
    except Exception as error:  # the JVM observations of step one, and the other explorations, stand whatever happens to this one
        facts = {**facts, "verdict": "open", "harnessFailure": f"{type(error).__name__}: {str(error)[-1500:]}"}
        answer = row and {**row, "kind": "open", "receipt": f"{folder.relative_to(CASE).as_posix()}/check.json",
                          "blocker": f"First stop, `harness`: the exploration of `{scenario}` on this side wrote no receipt. {facts['harnessFailure']}"}
    finally:
        shutil.rmtree(folder / "build", ignore_errors=True)
    write(folder / "check.json", {"schema": SCHEMA, "scenario": scenario, "allowed": question["allowed"], **facts})
    print(f"  {folder.relative_to(CASE)}: "
          f"{json.dumps({k: facts.get(k) for k in ('verdict', 'complete', 'runs', 'transitions', 'outside', 'firstStop', 'harnessFailure')})[:900]}", flush=True)
    return answer, facts


def together(calls):
    """Run explorations side by side: each is a chain of child processes, and its records are read one at a time."""
    with ThreadPoolExecutor(max_workers=PARALLEL) as pool:
        return [future.result() for future in [pool.submit(call) for call in calls]]


def fix_entries(classpath, laid):
    entries = [{"file": str(laid / item["file"]), "role": "original" if item["file"].startswith("fix/") else "dependency"} for item in classpath]
    if any(digest(Path(entry["file"]).read_bytes()) != item["sha256"] for entry, item in zip(entries, classpath)):
        raise ValueError("a class path entry is not the archive the public comparison ran")
    return entries


def subjects(jdk, registered, entries, work):
    """The two recompilations of the fix's own SemaphoreBulkhead.java (the source fixture, held to its git blob id):
    unchanged, and with the one statement changed that returns a reserved permit after a lost grant. Each as an archive
    of its classes; the class digests must be the registered ones."""
    pinned = (PUBLIC / "fixtures/fix-source/SemaphoreBulkhead.java").read_bytes()
    blob = hashlib.sha1(b"blob %d\0" % len(pinned) + pinned).hexdigest()
    if blob != registered["sourceBlob"]:
        raise ValueError(f"the source fixture is blob {blob}, not the registered {registered['sourceBlob']}")
    source = pinned.decode()
    if source.count(RETURNS) != 1:
        raise ValueError("the drain's return of a lost grant is not in the source once")
    made = {}
    for name, text in (("recompiled-unchanged", source), ("lost-reserved-permit", source.replace(RETURNS, LOSES))):
        file = work / name / "src/io/github/resilience4j/bulkhead/internal/SemaphoreBulkhead.java"
        file.parent.mkdir(parents=True)
        file.write_text(text)
        classes = work / name / "classes"
        classes.mkdir()
        done = subprocess.run([str(jdk / "bin/javac"), "-proc:none", "-g", "-nowarn", "-encoding", "UTF-8", "-cp",
                               os.pathsep.join(entry["file"] for entry in entries), "-d", str(classes), str(file)], capture_output=True, text=True)
        if done.returncode:
            raise ValueError(f"javac refused {name}: {done.stderr.strip()[-1200:]}")
        members = {path.relative_to(classes).as_posix(): digest(path.read_bytes()) for path in sorted(classes.rglob("*.class"))}
        if members[SEMAPHORE + ".class"] != registered["classSha256"][name]:
            raise ValueError(f"{name} compiled to another SemaphoreBulkhead.class than the registered one: {members[SEMAPHORE + '.class']}")
        archive = work / f"{name}.jar"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_STORED) as packed:
            for member in sorted(members):
                packed.writestr(zipfile.ZipInfo(member, (1980, 1, 1, 0, 0, 0)), (classes / member).read_bytes())
        made[name] = {"archive": archive, "archiveSha256": digest(archive.read_bytes()), "classSha256": members}
    return made


def directed(explorer, jdk, question, entries, folder):
    """One given schedule, run twice on one class path: H alone up to its compare-and-set of W1's state in the drain
    (the grant decision, with the permit reserved and W1 polled), then the cancellation whole, then H to its end."""
    folder.mkdir(parents=True)
    try:
        source = CASE / question["scenario"]["source"]
        classes = folder / "build/scenario"
        classes.mkdir(parents=True)
        done = subprocess.run([str(jdk / "bin/javac"), "-nowarn", "-d", str(classes), "-cp", os.pathsep.join(e["file"] for e in entries), str(source)],
                              capture_output=True, text=True)
        if done.returncode:
            raise ValueError(f"javac failed on the scenario: {done.stderr.strip()[-800:]}")
        explorer.build(jdk, folder / "build")
        write(folder / "classpath.json", [{"file": e["file"], "sha256": digest(Path(e["file"]).read_bytes()), "role": e["role"]} for e in entries])
        controller = Controller(explorer, jdk, folder, question["scenario"]["class"], question["actors"])
        serial = controller.run([])
        holder = [e for e in serial["events"] if e["a"] == 0]
        decision = next(n for n, e in enumerate(holder) if e["at"].startswith("java.util.concurrent.atomic.AtomicInteger.compareAndSet(II)Z:")
                        and e["fp"] and "compareAndSetInt" in json.dumps(e["fp"])
                        and any(p["at"].startswith(SEMAPHORE.replace("/", ".") + "$PendingPermission.tryGrant()") for p in holder[max(0, n - 6):n]))
        schedule = [0] * decision + [1]
        first, second = controller.run(schedule), controller.run(schedule)
        events = first["events"]
        return {"schedule": f"actor 0 for {decision} transitions, then actor 1 while it can move, then actor 0",
                "holderStoodAt": holder[decision]["at"], "observation": ending(first), "repeated": same_run(first, second),
                "transitions": len(events), "instructions": sum(first.get("steps") or []),
                "cancellationRanBetween": [next(n for n, e in enumerate(events) if e["a"] == 1), max(n for n, e in enumerate(events) if e["a"] == 1)],
                "holderCalledSemaphoreReleaseAfterTheDecision": sum(1 for e in events[decision:] if e["a"] == 0 and e["op"] == 0xb4
                                                                    and e["at"].startswith("java.util.concurrent.Semaphore.release()V:"))}
    except Exception as error:
        return {"failure": f"{type(error).__name__}: {str(error)[-1200:]}"}
    finally:
        shutil.rmtree(folder / "build", ignore_errors=True)


def lost_return_control(explorer, checker, jdk, registered, question, entries, built, base, label):
    """X4.7 with the explorer: X4.6's scenario and allowed observations on the diagnostic class. No row."""
    limit = registered["runLimits"][label]
    mutant = [{"file": str(built["lost-reserved-permit"]["archive"]), "role": "diagnostic"},
              *({"file": e["file"], "role": "dependency"} for e in entries)]
    unchanged = [{"file": str(built["recompiled-unchanged"]["archive"]), "role": "diagnostic"},
                 *({"file": e["file"], "role": "dependency"} for e in entries)]

    def replayed(folder, receipt, records, facts):
        out = []
        controller = Controller(explorer, jdk, folder, question["scenario"]["class"], question["actors"])
        firsts = {t["observation"] + " | " + t["ends"]: t for t in receipt["terminals"]}
        own = [r for r in records if "replayOf" not in r]
        for key in facts["outside"]:
            seen = firsts[key]
            again = [controller.run(seen["schedule"]) for _ in range(2)]
            out.append({"terminal": key, "foundInRun": seen["first"], "scheduleLength": len(seen["schedule"]),
                        "runTwiceMore": [ending(r) for r in again], "allThreeTheSameRun": all(same_run(own[seen["first"]], r) for r in again)})
        return {"outsideReplayedByThisStep": out}

    _, facts = one(explorer, checker, jdk, {**question, "predicted": registered["expected"]}, mutant, base / "lost-reserved-permit", limit,
                   keep=KEPT_RECORDS, after=replayed)
    runs = {"original": directed(explorer, jdk, question, entries, base / "directed/original"),
            "recompiled-unchanged": directed(explorer, jdk, question, unchanged, base / "directed/recompiled-unchanged"),
            "lost-reserved-permit": directed(explorer, jdk, question, mutant, base / "directed/lost-reserved-permit")}
    return {"exploration": facts, "directed": runs, "lostObservation": registered["lostObservation"],
            "explorerFoundTheLostPermit": registered["lostObservation"] in [key.split(" | ")[0] for key in facts.get("outside", [])],
            "directedDistinguishes": (runs["lost-reserved-permit"].get("observation", "").split(" | ")[0] == registered["lostObservation"]
                                      and all(runs[name].get("observation", "").split(" | ")[0] in question["allowed"]
                                              for name in ("original", "recompiled-unchanged")))}


def diagnostics(explorer, checker, jdk, registered, questions, entries, out, job, work):
    """Step four. Nothing here is a row; `schedule-diagnostics.json` holds what each part gave."""
    done, base = {}, CASE / "runs" / job / "diagnostics"
    try:
        built = subjects(jdk, registered["lostReturnControl"], entries, work / "subjects")
        done["subjects"] = {name: {k: v for k, v in row.items() if k != "archive"} for name, row in built.items()}
    except Exception as error:
        built, done["subjects"] = None, {"failure": f"{type(error).__name__}: {str(error)[-1200:]}"}
    primary = questions[registered["lostReturnControl"]["sameQuestion"]]
    unshaped = registered["asPublicCallsMakeIt"]

    def as_public_calls_make_it():
        question = {"scenario": unshaped["scenario"], "actors": unshaped["actors"], "allowed": [], "predicted": unshaped["expectedStop"]}
        return one(explorer, checker, jdk, question, entries, base / "as-public-calls-make-it", 3)[1]

    def control(label, folder):
        if built is None:
            return {"failure": "the subjects were not built"}
        try:
            return lost_return_control(explorer, checker, jdk, registered["lostReturnControl"], primary, entries, built, folder, label)
        except Exception as error:  # the other explorations stand whatever happens to this one
            return {"failure": f"{type(error).__name__}: {str(error)[-1200:]}"}

    landed = together([as_public_calls_make_it, lambda: control("landed", base / "lost-return-control")])
    done["asPublicCallsMakeIt"], done["lostReturnControl"] = landed
    proposed = registered["withProposedController"]
    proposal = CASE / "proposals" / proposed["proposal"]
    blob = proposal / "blobs" / proposed["controllerSha256"]
    listed = {row["path"]: row["sha256"] for row in load(proposal / "proposal.json")["files"]}
    try:
        if listed.get(proposed["controllerPath"]) != proposed["controllerSha256"] or digest(blob.read_bytes()) != proposed["controllerSha256"]:
            raise ValueError("the proposal's controller is not the registered one")
        kept = explorer.SOURCES
        with tempfile.TemporaryDirectory(prefix="resilience4j-2506-proposed-") as temp:
            shutil.copyfile(blob, Path(temp) / "ScheduleController.java")
            shutil.copyfile(kept / "ScheduleMain.java", Path(temp) / "ScheduleMain.java")
            explorer.SOURCES = Path(temp)
            try:
                folder = base / "with-proposed-controller"
                calls = [lambda claim=claim: one(explorer, checker, jdk, {**questions[claim], "predicted": proposed["expected"][claim]}, entries,
                                                 folder / claim, proposed["runLimits"][claim], keep=KEPT_RECORDS)[1] for claim in proposed["claims"]]
                results = together([*calls, lambda: control("withProposedController", folder / "lost-return-control")])
            finally:
                explorer.SOURCES = kept
        done["withProposedController"] = {
            "what": "The registered explorations and the lost-return control again, with the controller of this case's proposal in place of the "
                    "landed one. A diagnostic: no row of the review rests on it and round 2 does not count it.",
            "proposal": proposed["proposal"], "controllerPath": proposed["controllerPath"], "controllerSha256": proposed["controllerSha256"],
            "landedControllerSha256": digest((kept / "ScheduleController.java").read_bytes()), "runLimits": proposed["runLimits"],
            "explorations": dict(zip(proposed["claims"], results)), "lostReturnControl": results[-1]}
    except Exception as error:  # what was measured with the landed controller stands whatever happens here
        done["withProposedController"] = {"failure": f"{type(error).__name__}: {str(error)[-1500:]}"}
    write(out / "schedule-diagnostics.json", {"schema": "resilience4j-2506-schedule-diagnostics/v1", **done})
    return done


def schedule_rows(plan, handoff, classpath, laid, out, job, work):
    """One row a registered claim on the fix, then the diagnostics, and `schedule-cover-summary.json` with what each gave."""
    from targets import schedule_explorer as explorer
    import schedule_cover as checker
    pin = plan["route"]["scheduleCover"]
    if digest((CASE / pin["path"]).read_bytes()) != pin["sha256"]:
        raise ValueError("the schedule-cover question is not the file the plan registers")
    registered = load(CASE / pin["path"])
    questions = {entry["claim"]: entry for entry in registered["claims"]}
    jdk = Path(handoff["jdk"]["path"]).expanduser()
    entries = fix_entries(classpath["fix"], laid)
    started = time.monotonic()
    order = [entry["claim"] for entry in registered["claims"]]
    calls = [lambda claim=claim: one(explorer, checker, jdk, {**questions[claim], "predicted": questions[claim]["expected"]["fix"]}, entries,
                                     CASE / f"runs/{job}/schedule-cover/{claim}/fix", questions[claim]["runLimits"]["fix"],
                                     row={"claim": claim, "side": "fix"}) for claim in order]
    done = dict(zip(order, together(calls)))
    rows_seconds = round(time.monotonic() - started, 1)
    try:
        extra = diagnostics(explorer, checker, jdk, registered["diagnostics"], questions, entries, out, job, work)
        failures = {name: part["failure"] for name, part in extra.items() if isinstance(part, dict) and "failure" in part}
    except Exception as error:  # the rows above stand whatever happens to the diagnostics
        failures = {"diagnostics": f"{type(error).__name__}: {str(error)[-1500:]}"}
        write(out / "schedule-diagnostics.json", {"schema": "resilience4j-2506-schedule-diagnostics/v1", "failure": failures["diagnostics"]})
    write(out / "schedule-cover-summary.json", {
        "schema": "resilience4j-2506-schedule-summary/v1", "order": [f"{claim}/fix" for claim in order],
        "explorations": {f"{claim}/fix": done[claim][1] for claim in order}, "diagnostics": "schedule-diagnostics.json", "diagnosticFailures": failures,
        "rowsWallSeconds": rows_seconds, "wallSeconds": round(time.monotonic() - started, 1), "sideBySide": PARALLEL,
        "peakChildProcessKiB": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss, "peakStepProcessKiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "stepLines": len(Path(__file__).read_text().splitlines())})
    return [done[claim][0] for claim in order]


def without_the_mixed_line(execution, out, job):
    """X4.7's finite observation holds three subjects in one line: keep it whole, and give X4.7 an open row instead."""
    mixed = [row for row in execution["rows"] if row["claim"] == "X4.7"]
    execution["rows"] = [row for row in execution["rows"] if row["claim"] != "X4.7"]
    write(out / "lost-return-finite.json", {
        "schema": "resilience4j-2506-lost-return-finite/v1", "claim": "X4.7",
        "what": "The unchanged caller's observation for X4.7, as it came: one line that holds the original class, the unchanged recompilation and "
                "the diagnostic class. It is kept for provenance and is no row of this review, which takes rows for original archives alone.",
        "rows": mixed, "observations": f"runs/{job}/observations.json"})
    text = ("No row for original archives alone. X4.7 compares the original class with two recompilations of the fix's source, and the caller's "
            f"observation holds the three in one line; that line is kept whole in `runs/{job}/lost-return-finite.json`. What the explorer makes of "
            f"the lost return (X4.6's scenario on the diagnostic class, and one directed schedule on the three subjects) is in "
            f"`runs/{job}/schedule-diagnostics.json` and in `repaired-attempt.json`; X4.6's row is the original's side of it.")
    return [{"claim": "X4.7", "side": "fix", "kind": "open", "blocker": text, "receipt": f"runs/{job}/lost-return-finite.json"}] if mixed else []


def assemble_public_rows(execution, out, job):
    """Replace the mixed observation and retain its bytes before appending the open row."""
    pointer = without_the_mixed_line(execution, out, job)
    execution["rows"] += pointer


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
    receipt = f"runs/{job}/async-entry-on-parent.json"
    write(out / "async-entry-on-parent.json", reading)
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
            assemble_public_rows(execution, out, job)
            for member, registered in plan["evidence"]["bulkheadMembers"].items():
                with zipfile.ZipFile(work / "classpath/fix" / Path(plan["evidence"]["runtimeOrder"][0]).name) as archive:
                    if digest(archive.read(member)) != registered["fix"]:
                        raise ValueError(f"the rebuilt fix archive holds another {member} than the plan registers")
            operation = "Read the parent archive for the asynchronous entry"
            measured = {(row["claim"], row["side"]) for row in execution["rows"]}
            name = Path(plan["evidence"]["runtimeOrder"][0]).name
            absent = parent_rows(plan, work / "classpath", out, job, name, measured)
            operation = "Explore the schedules of the registered scenarios on the fix's archives"
            execution["rows"] += schedule_rows(plan, handoff, execution["classpath"]["pins"], work / "classpath", out, job, work)
            execution["rows"] += absent
            execution["scheduleCoverage"] = "schedule-cover-summary.json"
    except Exception as error:
        execution["blocker"] = f"{operation}. {error}"
        raise
    finally:
        write(out / "execution.json", execution)
    print(json.dumps({"job": job, "rows": len(execution["rows"]), "measurement": execution.get("measurement")}, indent=1)[:2000])


if __name__ == "__main__":
    review()
