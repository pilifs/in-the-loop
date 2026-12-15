"""The review job of Commons Pool #452's reassessment `schedule-cover-2`: the sixteen registered caller histories on
both original pool archives, then the schedule explorations of two addObject() calls at three idle limits on assessor
version 3.

Step one is the ordinary public comparison (`project_worker.run_public`): the two pins are rebuilt from the setup's
bundle, bound to its receipt, and each history of `public/comparison.json` runs in a JVM of its own on each side.

Step two gives the same rebuilt archives to the schedule explorer (`examples/tools/targets/schedule_explorer.py`,
assessor version 3, frozen at `daca331e46`), once a claim and side: T1.16 (no idle place), T1.17 (no idle limit) and
T1.12 (one idle place). Each claim uses Round 2's scenario class byte for byte under `public/scenario/`, registered by
digest in `schedule-cover.json`, which the plan pins, with each side's preregistered run limit (`runLimits`). The three
explorations of the landed archive run first, one after the other; the three of the parent then run side by side, each
with its own JVMs and its own folder. An exploration that wrote a receipt gets a `schedule-cover` row, which the
publisher reads again with the independent checker (`lib/python/schedule_cover.py`); one that wrote none gets an open
row with the reason.

Because assessor version 3 runs each newly discovered backtrack request on arrival and replays the first schedule of
each terminal observation a second time even after a run-limit stop, this step runs no first-level diagnostic and no
manual replays of its own. Beside each receipt it keeps `check.json` (read from the explorer's own receipt and run
records alone) and, where an outside observation was reached, `witness.txt` from `schedule_explorer.witness`.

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
for extra in (ROOT / "llm-dlc/tools", ROOT / "examples/tools", ROOT / "lib/python"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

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


def search_progress(explorer, explored):
    """Pure readback of how the explorer's own runs diverged from run 0 (no extra JVM runs)."""
    if not explored:
        return {}
    first = explored[0]
    asked = sorted({(pos, actor) for pos, wanted, every in explorer.requests(first["events"], 2)
                    for actor in (wanted if every else wanted[:1])})
    by_divergence = {}
    for idx, rec in enumerate(explored[1:], 1):
        choices = rec.get("choices") or []
        base_choices = first.get("choices") or []
        div = next((i for i, (a, b) in enumerate(zip(base_choices, choices)) if a != b), None)
        key = str(div) if div is not None else "same"
        row = by_divergence.setdefault(key, {"runs": 0, "firstRun": idx, "observations": {}})
        row["runs"] += 1
        obs = rec["terminal"].get("observation", "") + " | " + rec["terminal"].get("ends", "")
        row["observations"][obs] = row["observations"].get(obs, 0) + 1
    return {
        "firstLevelRequestsOfRun0": [{"position": p, "actor": a} for p, a in asked],
        "runsByFirstDivergenceFromRun0": by_divergence,
    }


def outside_witnesses(explorer, folder, receipt, records, outside):
    """Read the explorer's own witness and second-run replay record for each outside terminal (no extra JVM runs)."""
    explored = [r for r in records if "replayOf" not in r]
    replays_by_key = {r["terminal"]: r for r in receipt.get("replays") or []}
    replay_records = {r["replayOf"]: r for r in records if "replayOf" in r}
    lines, witnesses = [], []
    for key in outside:
        terminal = next(t for t in receipt["terminals"] if t["observation"] + " | " + t["ends"] == key)
        first_idx = terminal["first"]
        first = explored[first_idx]
        rows = explorer.witness(folder, key, only=(POOL,))
        lines += [f"# {key}: run {first_idx} of the exploration, {len(first['events'])} transitions, {len(rows)} of them in {POOL}", *rows, ""]
        rep = replays_by_key.get(key)
        rep_rec = replay_records.get(first_idx)
        same_events = (
            rep_rec is not None
            and [(e["a"], e["at"], e["op"]) for e in first["events"]] == [(e["a"], e["at"], e["op"]) for e in rep_rec["events"]]
        )
        witnesses.append({
            "terminal": key,
            "firstRun": first_idx,
            "runsReachingIt": terminal["runs"],
            "transitions": len(first["events"]),
            "poolTransitionsInWitness": len(rows),
            "scheduleSha256": digest(json.dumps(first["choices"]).encode()),
            "replayedByTheExplorationItself": bool(rep and rep.get("of") == first_idx and rep.get("repeated") is True),
            "replaySameInstructions": same_events,
        })
    if lines:
        (folder / "witness.txt").write_text("\n".join(lines) + "\n")
    return witnesses


def explore_one(explorer, checker, jdk, question, entries, folder, limit, extra_check):
    """One claim on one side. Returns the facts this step records of it; the receipt and the records are the explorer's."""
    source = CASE / question["scenario"]["source"]
    side, started = folder.name, time.monotonic()

    def progress(runs, transitions):
        print(f"  {question['claim']} {side}: {runs} runs, {transitions} transitions, {round(time.monotonic() - started)} s", flush=True)

    receipt = explorer.explore_case(jdk, [source], question["scenario"]["class"], question["actors"], entries, folder,
                                    max_runs=limit, timed_waits=question.get("timedWaits"), progress=progress)
    records = records_of(folder, receipt)
    explored = [r for r in records if "replayOf" not in r]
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
        "clockReads": sum(r.get("timeReads") or 0 for r in explored),
        "replaysInReceipt": [
            {"terminal": r["terminal"], "of": r["of"], "repeated": r["repeated"]}
            for r in receipt.get("replays") or []
        ],
        "recordsBytes": (folder / receipt["records"]["file"]).stat().st_size,
        "controllerSha256": receipt["sources"]["ScheduleController.java"],
        "mainSha256": receipt["sources"]["ScheduleMain.java"],
        "explorerSha256": receipt["explorer"],
        "scenarioSha256": digest(source.read_bytes()),
        "scenarioLines": len(source.read_text().splitlines()),
        "explorerSeconds": receipt.get("seconds"),
    }
    if extra_check:
        second = checker.verify(receipt, records, allowed=extra_check["allowed"])
        facts["additionalCheck"] = {
            "allowed": extra_check["allowed"],
            "expected": extra_check["expected"],
            "verdict": second["verdict"],
            "complete": second["complete"],
            "outside": second.get("outside", []),
            "raceObligations": second.get("raceObligations"),
        }
    if facts["outside"]:
        facts["outsideWitnesses"] = outside_witnesses(explorer, folder, receipt, records, facts["outside"])
    if receipt.get("stopped"):
        facts["searchProgress"] = search_progress(explorer, explored)
    facts["wallSeconds"] = round(time.monotonic() - started, 1)
    write(folder / "check.json", {
        "schema": "pool-452-schedule-check/v2",
        "assessorVersion": 3,
        "claim": question["claim"],
        "side": side,
        "allowed": question["allowed"],
        **facts,
    })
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
        limit = question.get("runLimits", {}).get(side, DEFAULT_RUN_LIMIT)
        print(f"exploring {claim} on the {side} archive ({Path(entries[0]['file']).name}), at most {limit} runs", flush=True)
        facts = explore_one(explorer, checker, jdk, question, entries, folder, limit,
                            question.get("additionalParentCheck") if side == "parent" else None)
        row = {"claim": claim, "side": side, "kind": "schedule-cover", "receipt": f"{relative}/receipt.json"}
    except Exception as error:
        facts = {"verdict": "open", "harnessFailure": f"{type(error).__name__}: {str(error)[-1500:]}"}
        write(folder / "check.json", {"schema": "pool-452-schedule-check/v2", "assessorVersion": 3, "claim": claim, "side": side, **facts})
        row = {"claim": claim, "side": side, "kind": "open", "receipt": f"{relative}/check.json",
               "blocker": f"First stop, `harness`: the exploration of `{question['scenario']['class']}` on this side wrote no receipt. {facts['harnessFailure']}"}
    finally:
        shutil.rmtree(folder / "build", ignore_errors=True)
    print(f"  {claim} {side}: {json.dumps({k: facts.get(k) for k in ('verdict', 'complete', 'runs', 'transitions', 'outside', 'firstStop', 'stopped', 'harnessFailure')})[:900]}", flush=True)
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
        "schema": "pool-452-schedule-summary/v2",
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
