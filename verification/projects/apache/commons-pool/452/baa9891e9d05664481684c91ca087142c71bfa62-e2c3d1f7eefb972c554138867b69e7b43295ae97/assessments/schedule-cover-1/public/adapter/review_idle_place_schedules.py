"""The review job of Commons Pool #452's reassessment `schedule-cover-1`: the registered histories on both original
pool archives, then every schedule of two addObject() calls at three idle limits.

Step one is the ordinary public comparison (`project_worker.run_public`): the two pins are rebuilt from the setup's
bundle, bound to its receipt, and each history of `public/comparison.json` runs in a JVM of its own on each side.

Step two gives the same rebuilt archives to the schedule explorer (`examples/tools/targets/schedule_explorer.py`,
called as it landed), once a claim and side: T1.16 (no idle place), T1.17 (no idle limit) and T1.12 (one idle place).
Each claim has a scenario class of its own under `public/scenario/`, registered by digest in `schedule-cover.json`,
which the plan pins, and each side its registered run limit (`runLimits`; the explorer's own is 20,000). The three
explorations of the landed archive run first, one after the other; the three of the parent then run side by side,
each with its own JVMs and its own folder. An exploration that wrote a receipt gets a `schedule-cover` row, which
the publisher reads again with the independent checker; one that wrote none gets an open row with the reason.

Beside each receipt this step keeps, as its own records and no part of the explorer's:

- `check.json`: the independent checker's summary of the records against the registered observations, and for
  T1.17's parent the registered second reading against the single observation "created=0 idle=0 fifo=[]";
- `witness.txt` and `witness-replays.json`, where the exploration reached an observation outside the allowed ones:
  the schedule as lines, and what two further runs of that same schedule gave. The explorer runs a first schedule a
  second time itself only when its search completed, so this step asks its controller for the two runs in every
  case and says in the record whether the receipt holds a replay of its own;
- `first-level-requests.json` and `first-level-runs.jsonl.gz`, where the exploration stopped at its run limit: a
  diagnostic that decides nothing and is no row. The explorer's search takes the deepest open backtrack request
  first. Here each request its own race analysis (`requests`) reads from the first run is run once by its
  controller (`one_run`), shallowest first, and a request that ends outside the allowed observations in a way the
  exploration itself had not reached is run twice more (`first-level-outside.txt` has the shallowest such schedule
  as lines). It says which observations lie one request away from the first run, in an order the explorer as landed
  does not take.

Nothing here decides a claim, and no class of the pool or the JDK is replaced, rewritten or summarized. The
explorer's `build/` folders (its compiled controller and launcher and the compiled scenario) are removed once their
digests are in `classpath.json`.

    python3 review_idle_place_schedules.py WORK_KEY     as a verification job, on the readiness receipt of the plan's task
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
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))

import case_helpers  # noqa: E402
import project_environment  # noqa: E402
from project_evidence import digest, load, registered_plan, work_key, write  # noqa: E402
from project_worker import run_public  # noqa: E402

ORDER = [("T1.16", "fix"), ("T1.17", "fix"), ("T1.12", "fix"), ("T1.16", "parent"), ("T1.17", "parent"), ("T1.12", "parent")]
DEFAULT_RUN_LIMIT = 20000
POOL = "org.apache.commons.pool2"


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


def lines_of(explorer, record):
    """A run as lines, in the form of the explorer's `witness`: the transitions in the pool's classes, and every one with a footprint."""
    return [f"{position:5d}  actor {event['a']}  {event['at']}  {explorer.MNEMONICS.get(event['op'], hex(event['op']))}"
            + (f"  {json.dumps(event['fp'])}" if event["fp"] else "") + (f"  ({event['note']})" if event.get("note") else "")
            for position, event in enumerate(record["events"]) if event["at"].startswith(POOL) or event["fp"]]


class Controller:
    """The explorer's own controller on the class path one exploration ran on, for single runs of a given schedule."""

    def __init__(self, explorer, jdk, folder, receipt, question):
        self.explorer, self.jdk, self.folder, self.receipt, self.question = explorer, jdk, folder, receipt, question
        self.classpath = os.pathsep.join([str(folder / "build/launcher"), str(folder / "build/scenario"),
                                          *(entry["file"] for entry in load(folder / "classpath.json") if entry["role"] != "scenario")])
        self.count = 0

    def run(self, schedule):
        self.count += 1
        target = self.folder / f"single-run-{self.count}.json"
        record = self.explorer.one_run(self.jdk, self.folder / "build/controller", self.classpath, self.receipt["scenario"], self.receipt["actors"],
                                       schedule, target, timed_waits=self.question.get("timedWaits"))
        target.unlink(missing_ok=True)
        Path(str(target) + ".jvm.txt").unlink(missing_ok=True)
        return record

    def twice(self, first):
        """Two further runs of a run's own choices, and whether each repeated it."""
        return [{"attempt": attempt, "sameChoicesInstructionsAndObservation": same_run(first, again), "observation": again["terminal"].get("observation"),
                 "ends": again["terminal"].get("ends"), "kind": again["terminal"]["kind"], "transitions": len(again["events"]),
                 "clockReads": again.get("timeReads")}
                for attempt, again in ((n, self.run(first["choices"])) for n in (1, 2))]


def replay_outside(controller, explorer, folder, receipt, records, outside):
    """The first schedule of each observation outside the allowed ones, as lines and run twice more."""
    explored = [r for r in records if "replayOf" not in r]
    in_receipt = {r["replayOf"] for r in records if "replayOf" in r}
    lines, replays = [], []
    for key in outside:
        terminal = next(t for t in receipt["terminals"] if t["observation"] + " | " + t["ends"] == key)
        first = explored[terminal["first"]]
        rows = explorer.witness(folder, key, only=(POOL,))
        lines += [f"# {key}: run {terminal['first']} of the exploration, {len(first['events'])} transitions, {len(rows)} of them in {POOL}", *rows, ""]
        replays.append({"terminal": key, "run": terminal["first"], "transitions": len(first["events"]),
                        "scheduleSha256": digest(json.dumps(first["choices"]).encode()),
                        "replayedByTheExplorationItself": terminal["first"] in in_receipt, "replaysByThisStep": controller.twice(first)})
    (folder / "witness.txt").write_text("\n".join(lines) + "\n")
    write(folder / "witness-replays.json", {"schema": "pool-452-witness-replays/v1", "claim": controller.question["claim"],
                                            "scenario": receipt["scenario"], "replays": replays})
    return replays


def first_level(controller, explorer, folder, receipt, records, question, seen):
    """Each backtrack request the explorer reads from its first run, run once; an unseen outside observation twice more."""
    first = records[0]
    asked = sorted({(position, actor) for position, wanted, every in explorer.requests(first["events"], receipt["actors"])
                    for actor in (wanted if every else wanted[:1])})
    rows, lines = [], []
    with gzip.open(folder / "first-level-runs.jsonl.gz", "wt") as kept:
        for position, actor in asked:
            record = controller.run(first["choices"][:position] + [actor])
            kept.write(json.dumps({**record, "firstLevelRequest": [position, actor]}, separators=(",", ":")) + "\n")
            at = first["events"][position]
            observation = record["terminal"].get("observation")
            row = {"position": position, "actor": actor, "racesWith": {"actor": at["a"], "at": at["at"], "footprint": at["fp"]},
                   "kind": record["terminal"]["kind"], "observation": observation, "ends": record["terminal"].get("ends"),
                   "transitions": len(record["events"]), "ranWhole": len(record.get("bundles") or []), "clockReads": record.get("timeReads"),
                   "allowed": observation in question["allowed"], "reachedByTheExploration": ending(record) in seen}
            if record["terminal"]["kind"] != "refused" and not row["allowed"] and not row["reachedByTheExploration"]:
                row["replays"] = controller.twice(record)
                if not lines:       # one schedule as lines, the shallowest; every directed run is whole in first-level-runs.jsonl.gz
                    shown = lines_of(explorer, record)
                    lines += [f"# request at position {position} for actor {actor}: {ending(record)}, {len(record['events'])} transitions, "
                              f"{len(shown)} of them in {POOL} or with a footprint", *shown, ""]
            elif record["terminal"]["kind"] == "refused":
                row["refusal"] = {k: record["terminal"].get(k) for k in ("class", "at", "why")}
            rows.append(row)
    if lines:
        (folder / "first-level-outside.txt").write_text("\n".join(lines) + "\n")
    write(folder / "first-level-requests.json", {
        "schema": "pool-452-first-level-requests/v1", "claim": question["claim"], "scenario": receipt["scenario"],
        "what": "Each backtrack request the explorer's race analysis reads from run 0, run once by its controller, shallowest first. "
                "A diagnostic: the explorer's own search takes the deepest open request first, and these runs are no part of its records.",
        "requests": rows})
    return rows


def explore_one(explorer, checker, jdk, question, entries, folder, limit, extra_check):
    """One claim on one side. Returns the facts this step records of it; the receipt and the records are the explorer's."""
    source = CASE / question["scenario"]["source"]
    side, started = folder.name, time.monotonic()

    def progress(runs, transitions):
        print(f"  {question['claim']} {side}: {runs} runs, {transitions} transitions, {round(time.monotonic() - started)} s", flush=True)

    receipt = explorer.explore_case(jdk, [source], question["scenario"]["class"], question["actors"], entries, folder,
                                    max_runs=limit, timed_waits=question.get("timedWaits"), progress=progress)
    records = records_of(folder, receipt)
    summary = checker.verify(receipt, records, allowed=question["allowed"])
    facts = {"verdict": summary["verdict"], "predicted": question["expected"][side], "complete": summary["complete"], "runs": summary["runs"],
             "transitions": summary["transitions"], "instructions": summary["instructions"], "longestRun": receipt.get("longestRun"),
             "terminals": summary["terminals"], "outside": summary.get("outside", []), "firstStop": summary.get("open"), "runLimit": limit,
             "raceObligations": summary.get("raceObligations"), "ranWhole": receipt.get("ranWhole") or {},
             "clockReads": sum(r.get("timeReads") or 0 for r in records if "replayOf" not in r),
             "replaysInReceipt": len(receipt.get("replays") or []), "recordsBytes": (folder / receipt["records"]["file"]).stat().st_size,
             "scenarioSha256": digest(source.read_bytes()), "scenarioLines": len(source.read_text().splitlines()),
             "explorerSeconds": receipt.get("seconds")}
    if extra_check:
        second = checker.verify(receipt, records, allowed=extra_check["allowed"])
        facts["additionalCheck"] = {"allowed": extra_check["allowed"], "expected": extra_check["expected"], "verdict": second["verdict"],
                                    "complete": second["complete"], "outside": second.get("outside", []),
                                    "raceObligations": second.get("raceObligations")}
    controller = Controller(explorer, jdk, folder, receipt, question)
    if facts["outside"]:
        facts["witnessReplays"] = replay_outside(controller, explorer, folder, receipt, records, facts["outside"])
    if receipt.get("stopped"):
        seen = {t["terminal"] for t in summary["terminals"]}
        facts["firstLevelRequests"] = first_level(controller, explorer, folder, receipt, records, question, seen)
    facts["wallSeconds"] = round(time.monotonic() - started, 1)
    write(folder / "check.json", {"schema": "pool-452-schedule-check/v1", "claim": question["claim"], "side": side, "allowed": question["allowed"], **facts})
    return facts


def one_row(explorer, checker, jdk, question, classpath, laid, folder, relative):
    """The row of one claim and side, with the facts recorded of it. A failure here leaves every other row as it is."""
    claim, side = question["claim"], folder.name
    folder.mkdir(parents=True)
    try:
        if digest((CASE / question["scenario"]["source"]).read_bytes()) != question["scenario"]["sha256"]:
            raise ValueError("the scenario's source is not the registered one")
        entries = [{"file": str(laid / item["file"]), "role": "original" if index == 0 else "dependency"} for index, item in enumerate(classpath)]
        if any(digest(Path(entry["file"]).read_bytes()) != item["sha256"] for entry, item in zip(entries, classpath)):
            raise ValueError("a class path entry is not the archive the public comparison ran")
        print(f"exploring {claim} on the {side} archive ({Path(entries[0]['file']).name}), at most "
              f"{question.get('runLimits', {}).get(side, DEFAULT_RUN_LIMIT)} runs", flush=True)
        facts = explore_one(explorer, checker, jdk, question, entries, folder, question.get("runLimits", {}).get(side, DEFAULT_RUN_LIMIT),
                            question.get("additionalParentCheck") if side == "parent" else None)
        row = {"claim": claim, "side": side, "kind": "schedule-cover", "receipt": f"{relative}/receipt.json"}
    except Exception as error:  # the JVM observations of step one, and the other explorations, stand whatever happens to this one
        facts = {"verdict": "open", "harnessFailure": f"{type(error).__name__}: {str(error)[-1500:]}"}
        write(folder / "check.json", {"schema": "pool-452-schedule-check/v1", "claim": claim, "side": side, **facts})
        row = {"claim": claim, "side": side, "kind": "open", "receipt": f"{relative}/check.json",
               "blocker": f"First stop, `harness`: the exploration of `{question['scenario']['class']}` on this side wrote no receipt. {facts['harnessFailure']}"}
    finally:
        shutil.rmtree(folder / "build", ignore_errors=True)
    print(f"  {claim} {side}: {json.dumps({k: facts.get(k) for k in ('verdict', 'complete', 'runs', 'transitions', 'outside', 'firstStop', 'harnessFailure')})[:900]}", flush=True)
    return row, facts


def schedule_rows(plan, handoff, classpath, laid, out, job):
    """One row a claim and side, in ORDER, and `schedule-cover-summary.json` with what each exploration gave."""
    from targets import schedule_explorer as explorer
    import schedule_cover as checker
    pin = plan["route"]["scheduleCover"]
    if digest((CASE / pin["path"]).read_bytes()) != pin["sha256"]:
        raise ValueError("the schedule-cover question is not the file the plan registers")
    questions = {entry["claim"]: entry for entry in load(CASE / pin["path"])["claims"]}
    jdk = Path(handoff["jdk"]["path"]).expanduser()
    started = time.monotonic()

    def work(pair):
        claim, side = pair
        relative = f"runs/{job}/schedule-cover/{claim}/{side}"
        return one_row(explorer, checker, jdk, questions[claim], classpath[side], laid, CASE / relative, relative)

    done = {pair: work(pair) for pair in ORDER if pair[1] == "fix"}
    rest = [pair for pair in ORDER if pair[1] != "fix"]
    with ThreadPoolExecutor(max_workers=len(rest)) as side_by_side:
        done.update(zip(rest, side_by_side.map(work, rest)))
    write(out / "schedule-cover-summary.json", {
        "schema": "pool-452-schedule-summary/v1", "order": [f"{claim}/{side}" for claim, side in ORDER],
        "sideBySide": [f"{claim}/{side}" for claim, side in rest], "explorations": {f"{claim}/{side}": done[(claim, side)][1] for claim, side in ORDER},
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
        with tempfile.TemporaryDirectory(prefix="pool-452-") as tmp:
            work = Path(tmp)
            operation = "Run the registered histories on both original pool archives"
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
