"""The review job of Pulsar #25988's reassessment `schedule-cover-1`: the nine registered caller histories on both
original managed-ledger archives, then every schedule of two eviction triggers.

Step one is the ordinary public comparison (`project_worker.run_public`): the two pins are rebuilt from the setup's
bundle, bound to its receipt, and each history of `public/comparison.json` runs in a JVM of its own on each side.
The caller and its histories are the first review's, byte for byte.

Step two gives the same rebuilt archives to the schedule explorer (`examples/tools/targets/schedule_explorer.py`,
called as it landed), once a claim and side, one exploration after the other:

- T2.12, `NoEvictionBelowThreshold`: two triggers at 97 bytes, below the threshold (the control);
- T2.9, `OneEvictionForTwoTriggers`: two triggers at 99 bytes, above it, with an empty marker;
- T2.13, `OneEvictionForTwoInserts`: two public one-byte inserts at 99 bytes.

Each scenario is a class under `public/scenario/`, registered by digest in `schedule-cover.json`, which the plan
pins, with each side's run limit (`runLimits`; the explorer's own is 20,000). The side's own archives (the six
jars the setup built at that pin) are marked `original`, the rest of the class path `dependency`. An exploration
that wrote a receipt gets a `schedule-cover` row, which the publisher reads again with the independent checker;
one that wrote none gets an open row with the reason. T2.10, the induction, gets an open row a side that says
what this route does not do.

Beside each receipt this step keeps, as its own records and no part of the explorer's:

- `check.json`: the independent checker's summary of the records against the registered observations, and for
  the two trigger scenarios the installer check: in every explored run, the actors that entered the original
  `triggerEvictionToMakeSpace` (reached only after a successful update of the marker) are the submitters the
  scenario's recorder reports, and the order in which the actors left the recorder's lock is the order it reports;
- `witness.txt` and `witness-replays.json`, where the exploration reached an observation outside the allowed ones:
  the schedule as lines, and what two further runs of that same schedule gave. The explorer runs a first schedule a
  second time itself only when its search completed, so this step asks its controller for the two runs in every
  case and says in the record whether the receipt holds a replay of its own;
- where the explorer stopped because a run did not repeat the instructions of the run it continues, further runs
  of the first schedule (six at most) until one executes other instructions, and the first transition at which it
  differs (in `check.json`).

Nothing here decides a claim, and no class of Pulsar or the JDK is replaced, rewritten or summarized. The
explorer's `build/` folders (its compiled controller and launcher and the compiled scenario) are removed once their
digests are in `classpath.json`.

    python3 review_one_eviction_schedules.py WORK_KEY     as a verification job, on the readiness receipt of the plan's task
"""
import gzip
import json
import os
import re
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

ORDER = [("T2.12", "fix"), ("T2.9", "fix"), ("T2.13", "fix"), ("T2.12", "parent"), ("T2.13", "parent"), ("T2.9", "parent")]
DEFAULT_RUN_LIMIT = 20000
MANAGER = "org.apache.bookkeeper.mledger.impl.cache.RangeEntryCacheManagerImpl"
SHOWN = ("org.apache.bookkeeper.mledger", "java.util.concurrent.atomic.AtomicReference")
MONITOREXIT = 0xc3
SCHEMA = "pulsar-25988-schedule-check/v1"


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


def line_of(explorer, position, event):
    return (f"{position:5d}  actor {event['a']}  {event['at']}  {explorer.MNEMONICS.get(event['op'], hex(event['op']))}"
            + (f"  {json.dumps(event['fp'])}" if event["fp"] else "") + (f"  ({event['note']})" if event.get("note") else ""))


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


def replay_outside(controller, explorer, folder, receipt, records, outside, claim):
    """The first schedule of each observation outside the allowed ones, as lines and run twice more."""
    explored = [r for r in records if "replayOf" not in r]
    in_receipt = {r["replayOf"] for r in records if "replayOf" in r}
    lines, replays = [], []
    for key in outside:
        terminal = next(t for t in receipt["terminals"] if t["observation"] + " | " + t["ends"] == key)
        first = explored[terminal["first"]]
        rows = explorer.witness(folder, key, only=SHOWN)
        lines += [f"# {key}: run {terminal['first']} of the exploration, {len(first['events'])} transitions, {len(rows)} of them in {' or '.join(SHOWN)}",
                  *rows, ""]
        replays.append({"terminal": key, "run": terminal["first"], "transitions": len(first["events"]),
                        "scheduleSha256": digest(json.dumps(first["choices"]).encode()),
                        "replayedByTheExplorationItself": terminal["first"] in in_receipt, "replaysByThisStep": controller.twice(first)})
    (folder / "witness.txt").write_text("\n".join(lines) + "\n")
    write(folder / "witness-replays.json", {"schema": "pulsar-25988-witness-replays/v1", "claim": claim, "scenario": receipt["scenario"], "replays": replays})
    return replays


def installer_check(records, scenario):
    """In each explored run: who entered the original submission method, who took the recorder's lock, and what the recorder reported."""
    names = {0: "A", 1: "B"}
    enters, lock = f"{MANAGER}.triggerEvictionToMakeSpace(", f"{scenario}$Recorder.execute("
    checked, differing = 0, []
    for index, record in enumerate(r for r in records if "replayOf" not in r):
        reported = re.search(r"jobs=\[([^\]]*)\]", record["terminal"].get("observation") or "")
        if record["terminal"]["kind"] == "refused" or not reported:
            continue
        installers, admitted = [], []
        for event in record["events"]:
            if event["at"].startswith(enters) and names[event["a"]] not in installers:
                installers.append(names[event["a"]])
            if event["at"].startswith(lock) and event["op"] == MONITOREXIT:
                admitted.append(names[event["a"]])
        jobs = [name for name in reported.group(1).split(",") if name]
        checked += 1
        if sorted(installers) != sorted(jobs) or admitted != jobs:
            differing.append({"run": index, "enteredSubmission": installers, "leftTheRecordersLock": admitted, "reported": jobs})
    return {"what": f"Per explored run: the actors with a transition in {MANAGER}.triggerEvictionToMakeSpace, reached only after a successful update "
                    "of the marker; the actors in the order of their monitorexit in the scenario recorder's execute, one a submission (a monitorenter is "
                    "logged once more when it had to wait); and jobs=[...] of the observation.",
            "runsChecked": checked, "runsThatDiffer": differing}


def explore_one(explorer, checker, jdk, question, sources, entries, folder, limit):
    """One claim on one side. Returns the facts this step records of it; the receipt and the records are the explorer's."""
    side, started = folder.name, time.monotonic()

    def progress(runs, transitions):
        print(f"  {question['claim']} {side}: {runs} runs, {transitions} transitions, {round(time.monotonic() - started)} s", flush=True)

    receipt = explorer.explore_case(jdk, sources, question["scenario"]["class"], question["actors"], entries, folder, max_runs=limit, progress=progress)
    records = records_of(folder, receipt)
    summary = checker.verify(receipt, records, allowed=question["allowed"])
    facts = {"verdict": summary["verdict"], "predicted": question["expected"][side], "complete": summary["complete"], "runs": summary["runs"],
             "transitions": summary["transitions"], "instructions": summary["instructions"], "longestRun": receipt.get("longestRun"),
             "terminals": summary["terminals"], "outside": summary.get("outside", []), "firstStop": summary.get("open"), "runLimit": limit,
             "raceObligations": summary.get("raceObligations"), "ranWhole": receipt.get("ranWhole") or {},
             "clockReads": sum(r.get("timeReads") or 0 for r in records if "replayOf" not in r),
             "replaysInReceipt": len(receipt.get("replays") or []), "recordsBytes": (folder / receipt["records"]["file"]).stat().st_size,
             "scenarioSha256": digest(sources[0].read_bytes()), "scenarioLines": len(sources[0].read_text().splitlines()),
             "explorerSeconds": receipt.get("seconds")}
    if question.get("installerCheck"):
        facts["installerCheck"] = installer_check(records, question["scenario"]["class"])
    if facts["outside"]:
        controller = Controller(explorer, jdk, folder, receipt["scenario"], receipt["actors"])
        facts["witnessReplays"] = replay_outside(controller, explorer, folder, receipt, records, facts["outside"], question["claim"])
    facts["wallSeconds"] = round(time.monotonic() - started, 1)
    write(folder / "check.json", {"schema": SCHEMA, "claim": question["claim"], "side": side, "allowed": question["allowed"], **facts})
    return facts


def not_repeated(explorer, jdk, question, folder, attempts=6):
    """Where the explorer stopped because a run did not repeat the run it continues: the first schedule again, up to
    `attempts` times, until a run executes other instructions than the first run did, and the first difference."""
    with gzip.open(folder / "runs.jsonl.gz", "rt") as lines:
        first = json.loads(lines.readline())
    controller = Controller(explorer, jdk, folder, question["scenario"]["class"], question["actors"])
    a, agreed = first["events"], 0
    for attempt in range(1, attempts + 1):
        again = controller.run(first["choices"])
        b = again["events"]
        same = next((n for n, (x, y) in enumerate(zip(a, b)) if (x["a"], x["at"], x["op"]) != (y["a"], y["at"], y["op"])), min(len(a), len(b)))
        if same < max(len(a), len(b)):
            break
        agreed += 1
    else:
        return {"firstRun": {"transitions": len(a), "observation": first["terminal"].get("observation")}, "furtherRunsThatRepeatedIt": agreed,
                "difference": None}
    return {"firstRun": {"transitions": len(a), "observation": first["terminal"].get("observation"), "ends": first["terminal"].get("ends"),
                         "clockReads": first.get("timeReads")},
            "furtherRunsThatRepeatedIt": agreed,
            "differingRun": {"transitions": len(b), "kind": again["terminal"]["kind"], "observation": again["terminal"].get("observation"),
                             "why": again["terminal"].get("why")},
            "sameInstructionsForTheFirst": same,
            "before": [line_of(explorer, n, a[n]) for n in range(max(0, same - 3), same)],
            "firstRunThen": [line_of(explorer, n, a[n]) for n in range(same, min(len(a), same + 2))],
            "differingRunThen": [line_of(explorer, n, b[n]) for n in range(same, min(len(b), same + 2))]}


def one_row(explorer, checker, jdk, question, classpath, laid, folder, relative):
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
        limit = question.get("runLimits", {}).get(side, DEFAULT_RUN_LIMIT)
        print(f"exploring {claim} ({question['scenario']['class']}) on the {side} archives, at most {limit} runs", flush=True)
        facts = explore_one(explorer, checker, jdk, question, sources, entries, folder, limit)
        row = {"claim": claim, "side": side, "kind": "schedule-cover", "receipt": f"{relative}/receipt.json"}
    except Exception as error:  # the JVM observations of step one, and the other explorations, stand whatever happens to this one
        facts = {"verdict": "open", "predicted": question["expected"][side], "harnessFailure": f"{type(error).__name__}: {str(error)[-1500:]}"}
        text = (f"First stop, `harness`: the exploration of `{question['scenario']['class']}` on this side wrote no receipt. {facts['harnessFailure']}")
        if "did not repeat the instructions" in str(error):
            try:
                facts["notRepeated"] = found = not_repeated(explorer, jdk, question, folder)
                if found.get("sameInstructionsForTheFirst") is not None:
                    at = (found["firstRunThen"] or found["differingRunThen"] or ["? ? ? the end of a run"])[0].split()
                    text += (f". The first schedule, run again by the explorer's controller, executed the same instructions for "
                             f"{found['sameInstructionsForTheFirst']} transitions and then other ones, from `{at[3]}` on.")
            except Exception as second:
                facts["notRepeatedFailure"] = f"{type(second).__name__}: {str(second)[-600:]}"
        write(folder / "check.json", {"schema": SCHEMA, "claim": claim, "side": side, **facts})
        row = {"claim": claim, "side": side, "kind": "open", "receipt": f"{relative}/check.json", "blocker": text}
    finally:
        shutil.rmtree(folder / "build", ignore_errors=True)
    print(f"  {claim} {side}: {json.dumps({k: facts.get(k) for k in ('verdict', 'complete', 'runs', 'transitions', 'outside', 'firstStop', 'harnessFailure')})[:900]}",
          flush=True)
    return row, facts


def induction_rows(plan, out, job):
    """T2.10 stays an induction row: this route produces no certificate, and the record says what it leaves open."""
    record = {"schema": "pulsar-25988-induction-open/v1", "claim": "T2.10", "route": "none in this assessment",
              "why": "The schedule explorer covers one initial state and one call an actor: one eviction epoch of two callers. It is exhaustive "
                     "sequentially consistent coverage of original bytecode for that state, and no induction over epochs. No checked certificate "
                     "was produced and no per-epoch invariant was checked against the original transitions.",
              "boundsRemoved": {"history": False, "actors": False},
              "firstAttempt": plan["evidence"]["firstAttempt"]}
    write(out / "induction-open.json", record)
    text = ("No induction was attempted in this reassessment, and no certificate exists. Its route, the schedule explorer, covers one initial state "
            "and one call an actor, which is one eviction epoch of two callers: the T2.9 cover removes neither the history bound nor the actor bound. "
            "The first review's first stop for this row stands (the frozen routes refused the conditional update of `triggerEvictionWhenNeeded`).")
    return [{"claim": "T2.10", "side": side, "kind": "open", "blocker": text, "receipt": f"runs/{job}/induction-open.json"} for side in ("parent", "fix")]


def schedule_rows(plan, handoff, classpath, laid, out, job):
    """One row a claim and side, in ORDER, and `schedule-cover-summary.json` with what each exploration gave."""
    from targets import schedule_explorer as explorer
    import schedule_cover as checker
    pin = plan["route"]["scheduleCover"]
    if digest((CASE / pin["path"]).read_bytes()) != pin["sha256"]:
        raise ValueError("the schedule-cover question is not the file the plan registers")
    questions = {entry["claim"]: entry for entry in load(CASE / pin["path"])["claims"]}
    jdk = Path(handoff["jdk"]["path"]).expanduser()
    started, done = time.monotonic(), {}
    for claim, side in ORDER:
        relative = f"runs/{job}/schedule-cover/{claim}/{side}"
        done[(claim, side)] = one_row(explorer, checker, jdk, questions[claim], classpath[side], laid, CASE / relative, relative)
    write(out / "schedule-cover-summary.json", {
        "schema": "pulsar-25988-schedule-summary/v1", "order": [f"{claim}/{side}" for claim, side in ORDER],
        "explorations": {f"{claim}/{side}": done[(claim, side)][1] for claim, side in ORDER},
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
        with tempfile.TemporaryDirectory(prefix="pulsar-25988-") as tmp:
            work = Path(tmp)
            operation = "Run the registered histories on both original managed-ledger archives"
            run_public(plan, handoff, task, PUBLIC, out, work, execution)
            operation = "Explore every schedule of the registered scenarios on the same archives"
            execution["rows"] += schedule_rows(plan, handoff, execution["classpath"]["pins"], work / "classpath", out, job)
            execution["rows"] += induction_rows(plan, out, job)
            execution["scheduleCoverage"] = "schedule-cover-summary.json"
    except Exception as error:
        execution["blocker"] = f"{operation}. {error}"
        raise
    finally:
        write(out / "execution.json", execution)
    print(json.dumps({"job": job, "rows": len(execution["rows"]), "measurement": execution.get("measurement")}, indent=1)[:2000])


if __name__ == "__main__":
    review()
