#!/usr/bin/env python3
"""The replays of in-the-loop-proof-workflow-operations that concern the queue and its dispatcher, on stand-ins
(llm-dlc/tools/test_wave_operations.py's `Wave`: runs that end on a clock, a runner whose jobs the replay moves,
commits that are recorded and not made) and, read-only, on a copy of the real queue.

  python3 verification/experiments/proof-workflow-operations/replay.py wave       an unattended wave of four, twice
  python3 verification/experiments/proof-workflow-operations/replay.py blocks     a block, a return, a hold, a refusal
  python3 verification/experiments/proof-workflow-operations/replay.py waiting    phases that wait on their jobs
  python3 verification/experiments/proof-workflow-operations/replay.py real-list [--queue FILE]
        what the real queue would give after this lands: its file is copied to a temporary folder first and only
        the copy is read and changed; the records are this checkout's. Nothing of a case is run.
  python3 verification/experiments/proof-workflow-operations/replay.py all        the four, into results/

No model is called, no job is submitted, no run is started, and nothing is written outside a temporary folder and
this folder's results/. Counts and names only.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
import brief_queue as queue  # noqa: E402
import dead_letter  # noqa: E402
import proof_line as line  # noqa: E402
import test_wave_operations as standins  # noqa: E402

RESULTS = Path(__file__).resolve().parent / "results"
REAL_QUEUE = Path("/home/filip/code/in-the-loop/llm-dlc/loop-summaries/queue.json")
HELD = "ad6115c77bb86fd11ec80cfede8f40e28d18c2b85136911bbda5c0925ae451c4"
WITHDRAWN = (("pr-spring-framewo-37234-7a405fbcacf2-brief", "be723e4fd16a35f5f4ab6229b24cf5f654e7047d50e9b8a174587b56078d98b8"),
             ("pr-jsoup-2595-a2efbe9387fa-brief", "f4b7b5e3445718c919481505ce8b69480436ddbe0f1cde97dc8665699587423d"),
             ("pr-resilience4j-2510-508c5babb80c-brief", "3f3b620ab1d9dcb1695e63a50e47d83ec2d16565477e6b10932b182ec3b921cd"))


class Stage(unittest.TestCase):
    """Something for the stand-ins to hang their temporary folders and patches on."""

    def runTest(self):
        pass


@contextlib.contextmanager
def stage():
    case = Stage()
    try:
        yield case
    finally:
        case.doCleanups()


def a_wave(case, **policy) -> dict:
    wave = standins.Wave(case, generate=2, setup=2, domain=2, sessions=4, **policy)
    for i in range(4):
        wave.case(i)
    reports = wave.run()
    ledger = wave.data["assemblyLedger"]
    refused = [r["next"] for r in reports if "exhausted" in r.get("next", "")]
    return {"limits": {k: wave.data["assembly"][k] for k in ("maxSpendCents", "maxStarts", "limitScope")},
            "entries": len(wave.data["entries"]), "done": sum(e["state"] == "done" for e in wave.data["entries"]),
            "phasesStarted": len(wave.starts), "phasesLandedByTheDispatcher": len(wave.lands),
            "reviewsPublished": sum(1 for name, due in wave.calls if due == "checkpoint" and name.endswith("-brief")),
            "callsThatNamedARun": 0, "pollsThatAskedTheWatcher": sum(1 for r in reports if r.get("attention") or r.get("refusedLandings")),
            "refusedForALimit": len(refused), "ledger": {"starts": ledger["starts"], "chargedCents": sum(ledger["charges"].values()),
                                                         "reportedCents": reports[-1]["spend"]["reportedCents"], "waves": ledger["waves"]},
            "peakAtWork": {k: wave.peak[k] for k in ("generate", "setup", "domain", "sessions")}, "clockAtRest": wave.clock}


def cmd_wave() -> dict:
    with stage() as case:
        scoped = a_wave(case, maxSpendCents=40000, maxStarts=13)
    with stage() as case:
        unlimited = a_wave(case, maxSpendCents="unlimited", maxStarts="unlimited")
    with stage() as case:   # the same limits, held against the ledger's lifetime as before: a second wave is refused
        old = standins.Wave(case, maxSpendCents=11000, maxStarts=3, limitScope="lifetime")
        old.case(0)
        old.run()
        old.case(1)
        again = old.run()
        new = standins.Wave(case, maxSpendCents=11000, maxStarts=3)
        new.case(0)
        new.run()
        new.case(1)
        new.run()
    return {"limitsScopedToTheWave": scoped, "bothLimitsUnlimited": unlimited,
            "aSecondWaveUnderTheSameLimits": {"lifetime": {"secondWaveStarts": len(old.starts) - 3, "said": again[-1].get("next")},
                                              "wave": {"secondWaveStarts": len(new.starts) - 3, "done": new.states()["c1-brief"]}}}


def cmd_blocks() -> dict:
    out = {}
    with stage() as case:
        wave = standins.Wave(case)
        blocked, other = wave.case(0), wave.case(1)
        wave.frozen_routing(blocked)
        wave.gate[other["project"]] = "its setup served the plan's task under another name"
        wave.brief("the-brief-behind")
        wave.run()
        out["blocked"] = {"deadLettered": [{"name": r["name"], "kind": r["blocker"]["kind"], "step": r["blocker"]["step"], "state": r["state"]}
                                           for r in dead_letter.rows(wave.root, wave.data)],
                          "projectEntriesLeftBeforeTheBrief": len(line.prefix(wave.data["entries"])),
                          "theBriefBehindIsNowFirst": next(e["name"] for e in wave.data["entries"] if e["state"] not in ("done", "removed"))}
        wave.hand_off(other["project"], passed=True)
        wave.landing("the-commit-that-unblocked-it")
        report = wave.poll()
        wave.run()
        out["unblocked"] = {"returned": [{"name": u["name"], "unblockedBy": u["unblockedBy"]} for u in report.get("unblocked", [])],
                            "thenDone": wave.states().get("c1-brief"), "setupRunAgain": wave.calls.count(("c1-brief", "setup-start")) - 1,
                            "stillSetAside": [r["name"] for r in dead_letter.rows(wave.root, wave.data)]}
    with stage() as case:
        wave = standins.Wave(case)
        e = wave.case(1, submission={"batch": "b" * 64, "position": 1})
        wave.gate[e["project"]] = "blocked"
        (wave.root / dead_letter.HOLDS).parent.mkdir(parents=True)
        (wave.root / dead_letter.HOLDS).write_text(json.dumps({"batches": {"b" * 64: {"reason": "a study freezes its ledger first"}}}))
        wave.run()
        wave.hand_off(e["project"], passed=True)
        wave.landing("a-fix")
        out["held"] = {"returnedWhileHeld": len(wave.poll().get("unblocked", [])),
                       "stillInTheList": [r["name"] for r in dead_letter.rows(wave.root, wave.data)]}
    with stage() as case:
        wave = standins.Wave(case, generate=1, sessions=1)
        wave.case(0), wave.case(1)
        wave.refuse["c0", "generate-land"] = "c0-generate cannot land llm-dlc/allowlist.json directly"
        wave.poll()
        wave.clock = wave.ends["c0-generate"]
        report = wave.poll()
        phase = wave.data["assemblyLedger"]["phases"]["c0-generate"]
        out["refusedLanding"] = {"refused": [r["run"] for r in report["refusedLandings"]], "slotsHeldAfterTheSameCall": sorted(wave.reserved),
                                 "phase": {k: phase.get(k) for k in ("open", "awaiting", "reportedCents", "reservedCents")},
                                 "chargedCents": wave.data["assemblyLedger"]["charges"]["c0-generate"]}
    return out


def cmd_waiting() -> dict:
    out = {}
    with stage() as case:
        wave = standins.Wave(case, generate=1, setup=1, domain=1, sessions=3, high=2, low=1)
        for i in range(3):
            wave.case(i)
        wave.submits = {"c0-brief-setup": ["job-a", "job-b"], "c1-brief": ["job-c"]}
        seen = {"waiting": 0, "startedWhileAnotherWaited": 0}

        def each(w):
            waiting = [e for e in w.data["entries"] if e.get("waiting")]
            seen["waiting"] = max(seen["waiting"], len(waiting))
            for run in list(w.out):
                if w.out[run] and w.ends.get(run, 0) + 4 <= w.clock:   # its jobs return four ticks after its turn ended
                    w.out[run], w.back[run] = [], ["returned"]
        reports = wave.run(each=each)
        out["stagesGoOn"] = {"done": sum(e["state"] == "done" for e in wave.data["entries"]), "of": len(wave.data["entries"]),
                             "continuations": [run for _, run in wave.continued], "peakAtWork": {k: wave.peak[k] for k in ("generate", "setup", "domain", "sessions")},
                             "limits": {k: wave.data["assembly"][k] for k in ("generate", "setup", "domain", "sessions")},
                             "peakCasesInFlight": wave.peak["inFlight"], "phasesSeenWaitingAtOnce": seen["waiting"]}
    with stage() as case:
        wave = standins.Wave(case, generate=3, setup=3, domain=3, sessions=6, high=10, low=1, projectShare=10, inFlight=2)
        for i in range(4):
            wave.case(i)
        wave.submits = {f"c{i}-generate": [f"job-{i}"] for i in range(4)}
        first = wave.poll()
        wave.clock = 2
        second = wave.poll()
        wave.data["assembly"]["generate"] = 1
        for run in ("c0-generate", "c1-generate"):
            wave.out[run], wave.back[run] = [], ["job"]
        wave.poll()
        out["theCap"] = {"inFlight": 2, "casesOpened": len(wave.starts), "said": first["next"],
                         "runningSlotsFreeAndNothingNew": {"waiting": sorted(second["waiting"]), "started": len(wave.starts), "said": second["next"]},
                         "twoWaitsEndWithOneSlot": {"continuedAtOnce": len(wave.continued), "limit": 1}}
        wave.data["assembly"]["generate"] = 3
        wave.submits = {}
        wave.run()
        out["theCap"]["peakCasesInFlight"] = wave.peak["inFlight"]
        out["theCap"]["done"] = sum(e["state"] == "done" for e in wave.data["entries"])
    return out


def cmd_real_list(source: Path) -> dict:
    """The real queue's file is copied, and only the copy is read and changed. `brief_queue.QUEUE` is pointed at the
    copy; the records the checks read are this checkout's own."""
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "queue.json"
        shutil.copy(source, copy)
        before = copy.read_bytes()
        queue.QUEUE = str(copy)
        queue.LOG = str(Path(tmp) / "queue.jsonl")
        queue.commit = lambda *a, **k: None
        would = queue.cmd_blocked(ROOT)
        reopen = []
        for name, generation in WITHDRAWN:
            d = queue.cmd_reopen(ROOT, name, generation, True)
            reopen.append({"name": name, "returnsTo": d["returnsTo"], "blocker": (d.get("blocker") or {}).get("why"),
                           "held": (d.get("held") or {}).get("scope"), "heldBatch": ((d.get("held") or {}).get("batch") or "")[:12],
                           "state": d["state"], "nextStep": d["nextStep"], "landedKept": [x["phase"] for x in d["landedKept"]],
                           "stepsNotTakenAgain": d["stepsNotTakenAgain"]})
        assert copy.read_bytes() == before, "a dry run changed the copy"
        # What the first `next` of the landed code does with the entries it finds blocked: on the copy, with the
        # event it would write kept out of this checkout.
        with queue.locked(ROOT) as data:
            for row in would:
                entry = next(e for e in data["entries"] if e["name"] == row["name"])
                dead_letter.put(ROOT, data, entry, row["blocker"], commit=queue.line(ROOT), at=queue.now())
        shown = io.StringIO()
        with contextlib.redirect_stdout(shown), contextlib.redirect_stderr(io.StringIO()):
            data = queue.read(ROOT)
            rows = dead_letter.rows(ROOT, data)
            print(f"dead-letter list ({len(rows)}): blocked entries set aside so that the queue moves on; `release NAME` asks one again, `hold NAME` keeps one there")
            for row in rows:
                print(f"  - {dead_letter.line_of(row)}")
            for batch, hold in dead_letter.holds(ROOT).items():
                print(f"held batch {batch[:12]}: its entries stay in the dead-letter list ({hold.get('reason')})")
        live = [e for e in data["entries"] if e["state"] not in ("done", "removed")]
        return {"queueReadFrom": str(source), "entries": len(data["entries"]) + len(rows),
                "wouldBeSetAsideByTheFirstNext": [{"name": r["name"], "step": r["nextStep"], "blocker": r["blocker"]["why"], "kind": r["blocker"]["kind"],
                                                  "batch": (r.get("batch") or "")[:12], "held": bool(r.get("wouldBeHeld"))} for r in would],
                "reopenDryRun": reopen, "heldBatch": HELD[:12], "theListAsTheQueueGivesIt": shown.getvalue().splitlines(),
                "firstEntryLeftInTheQueue": live[0]["name"] if live else None, "projectEntriesBeforeIt": len(line.prefix(data["entries"]))}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("what", choices=("wave", "blocks", "waiting", "real-list", "all"))
    ap.add_argument("--queue", type=Path, default=REAL_QUEUE)
    args = ap.parse_args()
    todo = ("wave", "blocks", "waiting", "real-list") if args.what == "all" else (args.what,)
    for what in todo:
        result = {"wave": cmd_wave, "blocks": cmd_blocks, "waiting": cmd_waiting, "real-list": lambda: cmd_real_list(args.queue)}[what]()
        if args.what == "all":
            RESULTS.mkdir(exist_ok=True)
            (RESULTS / f"{what}.json").write_text(json.dumps(result, indent=1) + "\n")
            print(f"{what}: written to {RESULTS / (what + '.json')}")
        else:
            print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
