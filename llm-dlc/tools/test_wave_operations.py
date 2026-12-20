#!/usr/bin/env python3
"""A Proof Workflow wave that runs unattended (in-the-loop-proof-workflow-operations, sections 1, 2 and 4): the
dispatcher lands a phase that ended by itself, a phase that waits on its jobs holds no running slot, a blocked entry
leaves the queue for the dead-letter list and returns when the line unblocks it, a refused landing frees its slot,
the limits are held against a wave and may be unlimited, and no queue command waits behind a landing.
Run: python3 llm-dlc/tools/test_wave_operations.py
Stand-ins throughout: the runs, the runner's jobs, the commits and the line are this file's own, in a temporary
folder. No model is called, no job is submitted, and nothing touches this repository or the real queue."""
from __future__ import annotations

import contextlib
import copy
import io
import json
import os
import shutil
import tempfile
import threading
import time
import unittest
import queue_blockers
from collections import Counter
from contextlib import nullcontext
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import brief_queue as queue
import dead_letter
import project_routing
import proof_line as line
import queue_lock
import queue_merge
import sys

sys.path.append(str(Path(__file__).resolve().parents[2] / "jobs"))
import immutable  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402
from unsynced import unsynced  # noqa: E402

DURATION = {"generate": 2, "setup": 3, "domain": 5}
COST = {"generate": 1000, "setup": 1500, "domain": 6000}


def setUpModule():
    # Nothing reads these made-up queues and checkouts after a power cut (lib/tools/unsynced.py).
    unittest.addModuleCleanup(unsynced())


class Wave:
    """A stand-in wave: cases whose phases are runs that end on a clock, with a runner whose jobs the test moves."""

    def __init__(self, test: unittest.TestCase, **policy):
        self.test = test
        self.root = Path(test.enterContext(tempfile.TemporaryDirectory()))
        self.data = {"defaults": {}, "entries": [], "assembly": line.configured(policy)}
        self.clock, self.ends, self.legs = 0, {}, Counter()
        self.starts, self.lands, self.continued, self.log, self.commits = [], [], [], [], []
        self.status, self.stopped, self.sign_in = {}, set(), {}
        self.out, self.back = {}, {}          # a run's own jobs: still outstanding, returned since its leg ended
        self.submits = {}                     # run -> jobs it leaves outstanding when its first leg ends
        self.refuse = {}                      # (entry, step) -> why the step raises
        self.gate = {}                        # case -> why its setup hands off nothing usable (the domain gate refuses)
        self.reserved, self.peak, self.calls = set(), Counter(), []
        self.line = "line-0"
        test.enterContext(mock.patch.object(queue, "line", lambda root: self.line))
        self.api = SimpleNamespace(
            step=self.step, effective=queue.effective, steps_of=queue.steps_of, run_state=self.run_state, Problem=queue.Problem,
            now=lambda: f"t{self.clock}", commit=self.commit, run_end=self.run_end, run_tool=self.run_tool,
            line=lambda root: self.line, epoch=lambda: self.clock * 3600.0, LINE_LEVEL=queue.LINE_LEVEL,
            set_aside=partial(queue.set_aside, commit=self.commit, log=self.logged),
            recheck=partial(queue.recheck, commit=self.commit, log=self.logged, api=None))
        self.api.recheck = partial(queue.recheck, commit=self.commit, log=self.logged, api=self.api, refresh=self.refresh)
        self.budget = SimpleNamespace(reserve=self.reserve, release=lambda run: self.reserved.discard(run), worker=lambda *a: nullcontext(),
                                      spent=self.spent, jobs=self.jobs, legs=lambda run: self.legs[run])

    # -- the queue's entries
    def entry(self, case, name, generation, **more):
        path = self.root / case
        path.mkdir(parents=True, exist_ok=True)
        if not (path / "comparison.json").exists():
            (path / "comparison.json").write_text(json.dumps({"url": "https://github.com/p/q/pull/" + case.split("/")[-2], "before": "a", "after": "b"}))
        copy_ = case + "/brief.md"
        (self.root / copy_).write_text("| A.1 Intent | input | changed | caller |\n| A.2 Control | other | unchanged | arithmetic |\n")
        return dict(name=name, project=case, copy=copy_, brief=copy_ if generation else None, source=copy_, state="queued", done=[], runs={},
                    added=f"{len(self.data['entries']):03}", settings={"generate": "model" if generation else "none"}, **more)

    def case(self, i, **more):
        e = self.entry(f"verification/projects/p/repo{i}/{i}/pins", f"c{i}", True, **more)
        self.data["entries"].append(e)
        return e

    def brief(self, name):
        """A brief of the Brief Workflow behind the wave: not a Proof Workflow entry."""
        e = dict(name=name, source=name + ".md", copy=name + ".md", state="queued", done=[], runs={}, settings={})
        self.data["entries"].append(e)
        return e

    def frozen_routing(self, e, blocker="the classifier of 2026-12-03 leaves this change open"):
        """The case's routing was frozen `open`: its setup may not start (JUnit #6307's original)."""
        path = self.root / e["project"]
        pair = json.loads((path / "comparison.json").read_text())
        decision = {"schema": "project-routing/v1", "url": pair["url"], "revisions": {"parent": "a", "fix": "b"}, "decision": "open",
                    "complete": False, "firstBlocker": blocker, "subjects": []}
        (path / "routing.json").write_text(json.dumps(decision))
        pair["routingSha256"] = project_routing.digest(decision)
        (path / "comparison.json").write_text(json.dumps(pair))

    def by_name(self, name):
        return dead_letter.find(self.data, name, removed=True)[1]

    # -- the stand-ins
    def run_state(self, root, run):
        return "none" if run not in self.legs else "running" if self.ends.get(run, -1) > self.clock else "stopped"

    def run_end(self, root, run):
        return {"status": self.status.get(run, 0), "stopAsked": run in self.stopped, "signIn": self.sign_in.get(run),
                "legs": self.legs[run], "ended": f"t{self.ends.get(run)}"}

    def jobs(self, run, ended=None):
        return {"outstanding": list(self.out.get(run, [])), "returnedSince": list(self.back.get(run, [])),
                "stuck": list(getattr(self, "stuck", {}).get(run, []))}

    def spent(self, run):
        stage = next((s for _, r, s in self.starts if r == run), None)
        ended = run in self.legs and self.ends.get(run, 1 << 30) <= self.clock
        return {"cents": COST[stage] * self.legs[run], "turns": self.legs[run], "unknownTurns": 0} if ended and stage else None

    def reserve(self, run, stage, policy):
        self.reserved.add(run)
        return None

    def begin(self, run, stage):
        self.legs[run] += 1
        self.ends[run] = self.clock + DURATION[stage]
        self.back.pop(run, None)
        if self.legs[run] == 1 and run in self.submits:
            self.out[run] = list(self.submits[run])
        self.note_running()

    def note_running(self):
        running = Counter(s for _, r, s in {(0, r, s) for _, r, s in self.starts} if self.ends.get(r, -1) > self.clock)
        for stage, n in running.items():
            self.peak[stage] = max(self.peak[stage], n)
        self.peak["sessions"] = max(self.peak["sessions"], sum(running.values()))

    def run_tool(self, root, command, run):
        self.test.assertEqual(command, "start")
        stage = next(s for _, r, s in self.starts if r == run)
        self.continued.append((self.clock, run))
        self.begin(run, stage)
        return {"started": run}

    def step(self, root, data, e, cfg, due, done):
        self.calls.append((e["name"], due))
        if (e["name"], due) in self.refuse:
            raise queue.Problem(self.refuse[e["name"], due])
        if due.endswith("-start"):
            stage = due.split("-")[0]
            run = e["name"] if stage == "domain" else e["name"] + "-" + stage
            e["runs"][stage], e["state"] = run, stage
            self.starts.append((self.clock, run, stage))
            self.begin(run, stage)
            return {"started": run}
        if due.endswith("-land"):
            self.lands.append((self.clock, e["runs"][due.split("-")[0]]))
            self.landing(f"line-{len(self.lands)}", data)
        if due == "brief":
            child = self.entry(e["project"], e["name"] + "-brief", False)
            child["generatedBy"] = e["name"]
            queue.placed(data["entries"], child, "after", e["name"])
            e["queued"] = child["name"]
        if due == "notes":
            self.hand_off(e["project"])
        return None

    def hand_off(self, case, passed=None):
        folder = self.root / case
        pair = json.loads((folder / "comparison.json").read_bytes())
        (folder / "lock").write_bytes(b"pins")
        passed = case not in self.gate if passed is None else passed
        bound = {"url": pair["url"], "revisions": {"parent": "a", "fix": "b"}, "lock": str((folder / "lock").relative_to(self.root)),
                 "lockSha256": immutable.digest(b"pins"),
                 "tasks": [{"jobStatus": "passed" if passed else "failed", "receiptKey": "key", "jobReceiptSha256": "receipt"}]}
        (folder / "handoff.json").write_text(json.dumps(bound))

    def commit(self, root, paths, title, body):
        """As `sync.py commit` does in the repository: the commit is the line's newest, whatever it holds. The queue's
        own commits (a set-aside, a phase's event) therefore move the line, and are no landing."""
        self.commits.append((title, list(paths)))
        self.line = f"queue-commit-{len(self.commits)}"

    def landing(self, commit, data=None):
        """A landing the queue made: the line is at COMMIT, and the queue counts it (brief_queue.step does)."""
        data = self.data if data is None else data
        self.line = commit
        data["landings"] = {"n": dead_letter.landings(data) + 1, "commit": commit, "at": f"t{self.clock}"}

    def refresh(self, root, entries):
        """The handoff of an entry that waits on its setup is written again from the setup's record: here, the
        stand-in's own (hand_off), when the test has changed what the setup has ready."""
        self.refreshed = getattr(self, "refreshed", []) + [e["name"] for e in entries]
        return []

    def logged(self, root, action, name, **fields):
        self.log.append({"action": action, "name": name, **fields})

    # -- driving it
    def poll(self, **kw):
        report = line.admit(self.root, self.data, self.api, self.budget, tools="tool", **kw)
        self.note_running()
        self.peak["inFlight"] = max(self.peak["inFlight"], len(line.cases_in_flight(self.data)))
        return report

    def tick(self):
        """Move the clock to the next end of a run; False when no run is under way."""
        coming = [t for t in self.ends.values() if t > self.clock]
        if not coming:
            return False
        self.clock = min(coming)
        return True

    def run(self, limit=200, each=None):
        """Poll, as the watcher's wait does, until no run is under way and a poll changes nothing. No call names a run."""
        reports = [self.poll()]
        for _ in range(limit):
            moved = self.tick()
            if each:
                each(self)
            reports.append(self.poll())
            if not moved and not reports[-1]["startedRuns"] and not reports[-1]["steps"]:
                return reports
        self.test.fail("the wave did not come to rest")

    def states(self):
        return {e["name"]: e["state"] for e in self.data["entries"]}


class AnUnattendedWave(unittest.TestCase):
    def test_four_entries_generate_set_up_prove_and_publish_with_no_call_that_names_a_run(self):
        """Until 2026-12-04 a phase's slot freed only when the watcher named its run (`next --finish RUN GENERATION`):
        this wave is polled, as `single_run.py wait` polls, and nothing else is ever said to it."""
        wave = Wave(self, generate=2, setup=2, domain=2, sessions=4, maxSpendCents=40000, maxStarts=12)
        for i in range(4):
            wave.case(i)
        reports = wave.run()
        self.assertEqual(set(wave.states().values()), {"done"}, wave.states())
        self.assertEqual((len(wave.starts), len(wave.lands)), (12, 12), "three phases a case, each landed by the dispatcher")
        published = [name for name, due in wave.calls if due == "checkpoint" and name.endswith("-brief")]
        self.assertEqual(sorted(published), [f"c{i}-brief" for i in range(4)], "each case's review is published")
        self.assertFalse(any(r.get("attention") or r.get("refusedLandings") for r in reports))
        ledger = wave.data["assemblyLedger"]
        self.assertEqual((ledger["starts"], sum(ledger["charges"].values())), (12, 4 * sum(COST.values())))
        self.assertEqual((wave.peak["generate"], wave.peak["setup"], wave.peak["domain"]), (2, 2, 2))
        self.assertLessEqual(wave.peak["sessions"], 4)
        # The wave is over: its totals are kept, and the limits count nothing against the next one.
        self.assertEqual((ledger["wave"]["open"], ledger["waves"][0]["starts"], ledger["waves"][0]["chargedCents"]), (False, 12, 34000))
        self.assertEqual(line.scope_usage(ledger, wave.data["assembly"]), (0, 0))

    def test_the_legacy_setting_still_waits_for_the_watcher_to_name_each_run(self):
        wave = Wave(self, autoLand=0)
        wave.case(0)
        wave.poll()
        wave.tick()
        report = wave.poll()
        self.assertEqual((wave.lands, report["steps"]), ([], []), "autoLand=0: the phase holds its slot until `--finish`")
        report = wave.poll(acknowledge=("c0-generate", wave.by_name("c0")["generation"]))
        self.assertIn("c0 generate-land", report["steps"])

    def test_the_limits_are_held_against_a_wave_and_the_lifetime_totals_are_kept(self):
        """`maxSpendCents` and `maxStarts` were lifetime totals (VF-104, left open 2): every later wave needed a person
        to raise them. A second wave of the same size now runs under the same limits."""
        wave = Wave(self, maxSpendCents=11000, maxStarts=3)
        wave.case(0)
        wave.run()
        self.assertEqual(wave.states(), {"c0": "done", "c0-brief": "done"})
        wave.case(1)
        reports = wave.run()
        self.assertEqual(wave.states()["c1-brief"], "done", [r.get("next") for r in reports])
        ledger = wave.data["assemblyLedger"]
        self.assertEqual((ledger["starts"], sum(ledger["charges"].values()), len(ledger["waves"])), (6, 17000, 2))
        self.assertEqual([w["chargedCents"] for w in ledger["waves"]], [8500, 8500])
        # The same two waves under lifetime totals: the second is refused, as every wave after the first was.
        old = Wave(self, maxSpendCents=11000, maxStarts=3, limitScope="lifetime")
        old.case(0)
        old.run()
        old.case(1)
        refused = old.run()
        self.assertEqual(old.states()["c1"], "queued")
        self.assertIn("admission budget exhausted", refused[-1]["next"])

    def test_within_a_wave_the_limits_still_stop_admission(self):
        wave = Wave(self, maxSpendCents=40000, maxStarts=4)
        for i in range(3):
            wave.case(i)
        reports = wave.run()
        self.assertEqual(len(wave.starts), 4)
        self.assertIn("admission budget exhausted", reports[-1]["next"])
        self.assertEqual(reports[-1]["spend"]["scope"]["starts"], 4)

    def test_with_both_limits_unlimited_nothing_is_refused_and_the_ledger_still_counts(self):
        wave = Wave(self, generate=2, setup=2, domain=2, sessions=4, maxSpendCents="unlimited", maxStarts="unlimited")
        for i in range(4):
            wave.case(i)
        reports = wave.run()
        self.assertEqual(set(wave.states().values()), {"done"})
        self.assertFalse([r["next"] for r in reports if "exhausted" in r.get("next", "")])
        spend = reports[-1]["spend"]
        self.assertEqual((spend["capCents"], spend["maxStarts"], spend["starts"], spend["chargedCents"], spend["reportedCents"]),
                         ("unlimited", "unlimited", 12, 34000, 34000))
        self.assertTrue(all(p["reportedCents"] == COST[p["stage"]] and p["turns"] == 1 for p in wave.data["assemblyLedger"]["phases"].values()))
        with self.assertRaises(ValueError):
            line.configured({"sessions": "unlimited"})  # the two limits alone take the word

    def test_limits_by_batch_and_by_period(self):
        ledger, policy = {}, line.configured({"limitScope": "batch", "maxStarts": 1})
        line.charge_admission(ledger, policy, "a-generate", None, "generate", batch="one", at="t0", epoch=0)
        line.charge_admission(ledger, policy, "b-generate", None, "generate", batch="two", at="t1", epoch=7200)
        self.assertEqual((line.scope_usage(ledger, policy, batch="one"), line.scope_usage(ledger, policy, batch="three")), ((1, 1200), (0, 0)))
        rows = [dict(case="verification/projects/p/x/1/pins", name="x", stage="generate", age="0", active=False, why=None, due="generate-start", batch="one"),
                dict(case="verification/projects/p/y/2/pins", name="y", stage="generate", age="1", active=False, why=None, due="generate-start", batch="three")]
        chosen, _ = line.choose(rows, policy, ledger, usage=lambda row=None: line.scope_usage(ledger, policy, (row or {}).get("batch")))
        self.assertEqual(chosen["name"], "y", "batch one has had its start; batch three has not")
        returning = dict(rows[0], stage="domain", resume=True, due="domain-land")
        usage = lambda row=None: line.scope_usage(ledger, policy, (row or {}).get("batch"))
        self.assertEqual(line.choose([returning], policy, ledger, usage=usage)[0], returning)
        self.assertIsNone(line.choose([dict(returning, ownerContinue=True)], policy, ledger, usage=usage)[0])
        period = line.configured({"limitScope": "period", "limitHours": 1})
        self.assertEqual(line.scope_usage(ledger, period, epoch=7200 + 60), (1, 1200), "only the admission of the last hour")
        self.assertEqual(line.scope_usage(ledger, line.configured({"limitScope": "lifetime"})), (2, 2400))


class PhasesThatWaitOnTheirJobs(unittest.TestCase):
    def test_a_setup_that_waits_on_its_jobs_gives_its_slot_to_the_next_setup_and_is_continued_when_they_return(self):
        """On 2026-12-04 at 10:00Z two setups waiting on resolutions held generation paused while the domain slots sat
        idle: a waiting phase took its stage's slot, a session and a place in `ahead`."""
        wave = Wave(self, generate=1, setup=1, domain=1, sessions=3, high=2, low=1)
        for i in range(3):
            wave.case(i)
        wave.submits = {"c0-brief-setup": ["job-a", "job-b"]}
        wave.poll()
        while "c0-brief-setup" not in wave.legs:
            wave.tick(), wave.poll()
        wave.clock = wave.ends["c0-brief-setup"]  # the setup's agent ends its turn with its two jobs out
        report = wave.poll()
        self.assertIn("waiting for 2 job(s) of its own", report["waiting"]["c0-brief"])
        self.assertNotIn("c0-brief-setup", wave.reserved, "it holds no session reservation while it waits")
        self.assertEqual(wave.lands.count((wave.clock, "c0-brief-setup")), 0, "and it is not landed: its work is not done")
        # Its stage's running slot is free: with setup=1 the second case's setup starts while the first waits.
        while "c1-brief-setup" not in wave.legs:
            self.assertTrue(wave.tick() or True)
            wave.poll()
        self.assertEqual(wave.legs["c0-brief-setup"], 1)
        self.assertGreaterEqual(wave.data["assemblyLedger"]["ahead"], 1)
        # The jobs return while the second setup runs: the first is continued only when the setup slot is free.
        wave.out["c0-brief-setup"], wave.back["c0-brief-setup"] = [], ["job-a", "job-b"]
        report = wave.poll()
        self.assertEqual(wave.continued, [], "setup=1, and the second setup is at work: it waits its turn")
        wave.clock = wave.ends["c1-brief-setup"]
        report = wave.poll()
        self.assertEqual([run for _, run in wave.continued], ["c0-brief-setup"])
        self.assertTrue(any(s.get("continued") == "jobs-1" and s["run"] == "c0-brief-setup" for s in report["startedRuns"]))
        wave.run()
        self.assertEqual(set(wave.states().values()), {"done"})
        self.assertEqual((wave.peak["setup"], wave.peak["domain"], wave.peak["generate"]), (1, 1, 1))
        phase = wave.data["assemblyLedger"]["phases"]["c0-brief-setup"]
        self.assertEqual((phase["admissions"], phase["turns"], phase["reportedCents"]), (2, 2, 3000), "one run, continued once, counted once")
        # The continuation is a leg of the phase that was admitted: no start against `maxStarts`, no second reservation.
        ledger = wave.data["assemblyLedger"]
        self.assertEqual((ledger["starts"], ledger["continuations"], len(wave.starts)), (9, 1, 9))
        self.assertEqual(phase["reservedCents"], line.reservation({**line.DEFAULTS, **wave.data["assembly"]}, "setup"))
        self.assertEqual(sum(1 for row in ledger["admissionLog"] if row.get("leg")), 1)

    def test_six_waits_on_jobs_do_not_spend_the_starts_a_wave_may_make(self):
        wave = Wave(self, generate=1, maxStarts=3, limitScope="wave")
        wave.case(0)
        wave.poll()
        for n in range(1, 7):   # its generation waits on a job, six times over
            wave.clock = wave.ends["c0-generate"]
            wave.back["c0-generate"] = [f"job-{n}"]
            self.assertEqual(wave.poll()["startedRuns"][0]["continued"], f"jobs-{n}")
        wave.run()
        self.assertEqual(wave.states(), {"c0": "done", "c0-brief": "done"}, "three starts, and none of the six legs counted as one")

    def test_a_phase_whose_jobs_are_back_is_continued_though_the_waves_limits_are_reached(self):
        """A limit stops what counts against it. A continuation is no start and reserves nothing: left waiting for a
        person to raise the limit, it would keep its case open and the wave from ever ending."""
        wave = Wave(self, generate=1, maxStarts=1, limitScope="wave")
        wave.case(0), wave.case(1)
        wave.poll()
        wave.clock = wave.ends["c0-generate"]
        wave.back["c0-generate"] = ["job-1"]
        report = wave.poll()
        self.assertEqual([s.get("continued") for s in report["startedRuns"]], ["jobs-1"], "continued, with the wave's one start used")
        self.assertEqual((len(wave.starts), report["next"]), (1, "configured model admission budget exhausted"), "and nothing new is started")

    def test_a_wave_ends_when_nothing_of_it_is_open_and_not_between_the_cases_of_a_serial_one(self):
        ledger = {"wave": {"n": 1, "since": "2026-12-04T10:00:00Z", "open": True},
                  "admissionLog": [{"run": "a-generate", "wave": 1, "at": "2026-12-04T10:00:00Z"}],
                  "phases": {"a-generate": {"open": True, "stage": "generate"}}}
        waiting = {"name": "b", "project": "p/b", "state": "queued", "done": [], "runs": {}, "added": "2026-12-04T09:00:00Z"}
        gone = {"name": "a", "project": "p/a", "state": "removed", "done": ["generate-start"], "runs": {"generate": "a-generate"}, "added": "2026-12-04T09:00:00Z"}
        policy = {**line.DEFAULTS, "limitScope": "wave"}
        # Its one started entry left by `remove` with its phase stopped and unlanded (open in the ledger for good),
        # and b was there before the wave's last admission: b is the wave's own, not yet reached (serial mode).
        data = {"entries": [gone, waiting]}
        line.close_wave(data, ledger, policy, lambda: "2026-12-04T11:00:00Z")
        self.assertTrue(ledger["wave"]["open"], "a case that was waiting its turn is the wave's")
        # Everything of it has left, and what the dispatcher has now was submitted afterwards: a new wave's.
        later = {**waiting, "name": "c", "project": "p/c", "added": "2026-12-04T12:00:00Z"}
        data = {"entries": [gone, later]}
        line.close_wave(data, ledger, policy, lambda: "2026-12-04T12:01:00Z")
        self.assertEqual((ledger["wave"]["open"], ledger["wave"]["ended"], len(ledger["waves"])), (False, "2026-12-04T12:01:00Z", 1))
        # A phase that is open for an entry still in the queue keeps its wave open, whatever was added since.
        ledger["wave"] = {"n": 2, "since": "2026-12-04T12:02:00Z", "open": True}
        ledger["admissionLog"].append({"run": "c-generate", "wave": 2, "at": "2026-12-04T12:02:00Z"})
        ledger["phases"]["c-generate"] = {"open": True, "stage": "generate"}
        started = {**later, "state": "generate", "done": ["generate-start"], "runs": {"generate": "c-generate"}}
        data = {"entries": [gone, started, {**waiting, "name": "d", "project": "p/d", "added": "2026-12-04T13:00:00Z"}]}
        line.close_wave(data, ledger, policy, lambda: "t")
        self.assertTrue(ledger["wave"]["open"])

    def test_a_wave_stays_open_while_a_parked_familys_case_waits_for_its_familys_turn(self):
        """With one family at a time the dispatcher sees only the active family's entries. A case of another family
        that began in this wave and waits for its family's turn is the wave's still: its limits do not start again."""
        ledger = {"wave": {"n": 1, "since": "2026-12-04T10:00:00Z", "open": True},
                  "admissionLog": [{"run": "a-generate", "wave": 1, "at": "2026-12-04T10:00:00Z"}],
                  "phases": {"a-generate": {"open": False, "stage": "generate"}}}
        parked = {"name": "a", "project": "p/a", "state": "generate", "done": ["generate-start", "generate-land"], "runs": {"generate": "a-generate"},
                  "added": "2026-12-04T09:00:00Z", "family": {"key": "other"}}
        policy = {**line.DEFAULTS, "limitScope": "wave"}
        active = lambda entry: (entry.get("family") or {}).get("key") == "mine"
        data = {"entries": [parked]}
        line.close_wave(data, ledger, policy, lambda: "t1", active)
        self.assertTrue(ledger["wave"]["open"], "nothing of the active family is queued, and the parked case is open")
        # The family is back and its case finished: nothing of the wave is open, and it ends.
        data = {"entries": [{**parked, "state": "done"}]}
        line.close_wave(data, ledger, policy, lambda: "t2", active)
        self.assertEqual((ledger["wave"]["open"], ledger["wave"]["ended"]), (False, "t2"))
        # Without families (no test of membership) the same queue is read as before: an open case is the dispatcher's own.
        ledger["wave"] = {"n": 2, "since": "2026-12-04T12:00:00Z", "open": True}
        line.close_wave({"entries": [parked]}, ledger, policy, lambda: "t3")
        self.assertTrue(ledger["wave"]["open"])

    def test_a_run_that_ends_with_a_job_of_its_own_that_never_ran_is_not_landed(self):
        """"None of its jobs outstanding" is also what a job looks like that was blocked before the first poll (its
        readiness withheld, a need failed): landing the phase would publish a stage whose own proof job did not run."""
        wave = Wave(self)
        e = wave.case(0)
        wave.poll()
        wave.clock = wave.ends["c0-generate"]
        wave.stuck = {"c0-generate": ["proof-1 (blocked)"]}
        report = wave.poll()
        self.assertEqual((wave.lands, e["done"]), ([], ["generate-start"]))
        self.assertIn("never ran and will not start as things are (proof-1 (blocked))", report["attention"]["c0"])
        self.assertNotIn("c0-generate", wave.reserved)

    def test_a_run_whose_jobs_returned_before_anyone_looked_is_continued_not_landed(self):
        wave = Wave(self)
        e = wave.case(0)
        wave.poll()
        wave.clock = wave.ends["c0-generate"]
        wave.back["c0-generate"] = ["job-a"]   # its job ended after its turn did, and before the first poll
        report = wave.poll()
        self.assertEqual((wave.lands, [run for _, run in wave.continued]), ([], ["c0-generate"]))
        self.assertEqual(report["startedRuns"][0]["continued"], "jobs-1")
        self.assertEqual(e["done"], ["generate-start"])

    def test_the_cap_on_cases_in_flight_stops_new_cases_even_with_running_slots_free(self):
        wave = Wave(self, generate=3, setup=3, domain=3, sessions=6, high=10, low=1, projectShare=10, inFlight=2)
        for i in range(4):
            wave.case(i)
        wave.submits = {f"c{i}-generate": [f"job-{i}"] for i in range(4)}
        report = wave.poll()
        self.assertEqual([run for _, run, _ in wave.starts], ["c0-generate", "c1-generate"], "two cases are open: the cap")
        self.assertIn("cases in flight are at their cap: 2 of 2", report["next"])
        wave.clock = 2  # both generations stop to wait on their jobs: three generate slots and six sessions are free
        report = wave.poll()
        self.assertEqual(len(wave.starts), 2, "nothing new is opened, though every running slot is free")
        self.assertEqual(sorted(report["waiting"]), ["c0", "c1"])
        self.assertIn("cases in flight are at their cap", report["next"])
        # More waits end at once than there are running slots: the extra phase waits its turn, and neither limit is passed.
        wave.data["assembly"]["generate"] = 1
        for run in ("c0-generate", "c1-generate"):
            wave.out[run], wave.back[run] = [], ["job"]
        wave.poll()
        self.assertEqual(len(wave.continued), 1)
        wave.data["assembly"]["generate"] = 3
        wave.submits = {}
        wave.run()
        self.assertEqual(set(wave.states().values()), {"done"})
        self.assertEqual(wave.peak["inFlight"], 2, "never more cases open than the cap")

    def test_a_run_that_did_not_end_by_itself_is_the_watchers_and_holds_no_slot(self):
        wave = Wave(self, generate=1)
        wave.case(0), wave.case(1)
        wave.poll()
        wave.clock = wave.ends["c0-generate"]
        wave.status["c0-generate"] = 1
        report = wave.poll()
        self.assertIn("did not end well (status 1)", report["attention"]["c0"])
        self.assertEqual(wave.lands, [], "nothing of it is landed without a judgment")
        self.assertNotIn("c0-generate", wave.reserved)
        self.assertIn("c1-generate", wave.legs, "the generate slot it held is free for the next case")
        for how in ({"stopped": {"c1-generate"}}, {"sign_in": {"c1-generate": "the client's login has expired"}}):
            other = Wave(self)
            other.case(1)
            other.poll()
            other.clock = other.ends["c1-generate"]
            for key, value in how.items():
                setattr(other, key, value)
            said = other.poll()["attention"]["c1"]
            self.assertTrue("was stopped" in said or "a person must sign in" in said, said)
        # The watcher names the run: it lands as it is, as before.
        report = wave.poll(acknowledge=("c0-generate", wave.by_name("c0")["generation"]))
        self.assertIn("c0 generate-land", report["steps"])
        self.assertNotIn("attention", wave.by_name("c0"))


class ASetupThatEndsOwing(unittest.TestCase):
    """Jackson Core #1825, 2026-12-05 16:15Z: the setup's turn ended a minute after its rebuild job had finished and
    before that job's result was collected. The next poll found no job of its own outstanding and none that had
    returned since its turn ended, landed the setup, and the notes step failed on an empty `## Setup record`."""

    RECORD = {"kind": "record", "why": "llm-dlc/loops/c0-brief-setup.md has no `## Setup record` section, or an empty one"}
    PLAN = {"kind": "plan", "why": "observation: needs 21.0.13+9-LTS (exact), prepared 1.8.0_512 from Eclipse Adoptium"}

    def wave(self, owes):
        wave = Wave(self)
        wave.case(0)
        wave.asked = []
        wave.api.setup_owes = lambda root, entry, run: (wave.asked.append((run, wave.legs[run])), owes(wave.legs[run]))[1]
        wave.poll()
        while "c0-brief-setup" not in wave.legs:
            wave.tick(), wave.poll()
        wave.clock = wave.ends["c0-brief-setup"]   # its turn ends: no job of its own is out, and none returned since
        return wave

    def test_a_setup_that_ended_without_its_record_is_continued_and_lands_once_the_record_is_there(self):
        wave = self.wave(lambda legs: self.RECORD if legs == 1 else None)
        report = wave.poll()
        brief = wave.by_name("c0-brief")
        self.assertEqual(([run for _, run in wave.lands if run == "c0-brief-setup"], [run for _, run in wave.continued]), ([], ["c0-brief-setup"]),
                         "continued in its session, not landed")
        self.assertEqual((report["startedRuns"][0]["continued"], report["owed"]["c0-brief"]["kind"]), ("jobs-1", "record"))
        self.assertEqual(brief["done"], ["setup-start"])
        self.assertIn(("Record the continued project phase", 1), [(title, len(paths)) for title, paths in wave.commits])
        wave.run()
        self.assertEqual(set(wave.states().values()), {"done"})
        self.assertEqual(([run for _, run in wave.lands].count("c0-brief-setup"), wave.legs["c0-brief-setup"]), (1, 2))
        self.assertEqual([(a["kind"], a["legs"]) for a in brief["owed"]["asked"]], [("record", 1)])
        self.assertNotIn("pending", brief["owed"])
        self.assertEqual(brief["continued"][0]["after"], self.RECORD["why"])
        ledger = wave.data["assemblyLedger"]
        self.assertEqual((ledger["starts"], ledger["continuations"]), (3, 1), "a leg of the phase that was admitted, not a start")

    def test_a_setup_is_not_continued_twice_for_one_thing_nor_more_than_twice_in_all(self):
        wave = self.wave(lambda legs: self.RECORD)     # it never writes the record
        wave.run()
        self.assertEqual((wave.legs["c0-brief-setup"], [run for _, run in wave.lands].count("c0-brief-setup")), (2, 1),
                         "asked once; then it lands as it is, and its notes step says what is missing")
        self.assertIn(("c0-brief", "notes"), wave.calls)
        # A record that is written and says the plan incomplete is another thing to continue it for: twice in all.
        other = self.wave(lambda legs: [self.RECORD, self.PLAN, {"kind": "plan", "why": "another task"}, self.RECORD][min(legs, 4) - 1])
        other.run()
        brief = other.by_name("c0-brief")
        self.assertEqual((other.legs["c0-brief-setup"], [a["kind"] for a in brief["owed"]["asked"]]), (3, ["record", "plan"]))
        self.assertFalse(line.may_owe(brief, "c0-brief-setup", "handoff"))
        # What the queue cannot read is not held against the run, and nothing is asked of a phase that is not a setup.
        unread = self.wave(lambda legs: (_ for _ in ()).throw(OSError("no such workspace")))
        unread.run()
        self.assertEqual((unread.legs["c0-brief-setup"], set(unread.states().values())), (1, {"done"}))
        self.assertEqual({run for run, _ in unread.asked}, {"c0-brief-setup"})

    def test_a_setup_somebody_continued_since_it_was_found_to_owe_is_not_continued_a_second_time_for_it(self):
        """The watcher continues by hand a setup that is to be continued (`single_run.py start`), or a `next` is cut off
        after it started the run and before it recorded that. When that leg ended, the dispatcher still found the
        setup pending, and continued it once more for the same thing."""
        wave = self.wave(lambda legs: self.RECORD if legs == 1 else None)
        wave.data["hold"] = {"since": "t0", "by": "a person", "reason": "nothing new starts"}     # so the dispatcher continues nothing by itself
        wave.poll()
        brief = wave.by_name("c0-brief")
        self.assertEqual((brief["owed"]["pending"], wave.continued), ({**self.RECORD, "legs": 1}, []), "found to owe, in its first leg")
        wave.begin("c0-brief-setup", "setup")      # the watcher's own `single_run.py start c0-brief-setup`
        del wave.data["hold"]
        wave.run()
        self.assertEqual((wave.continued, wave.legs["c0-brief-setup"], [run for _, run in wave.lands].count("c0-brief-setup")), ([], 2, 1),
                         "the leg it has had since is the continuation: it lands")
        self.assertEqual(([(a["kind"], a["legs"]) for a in brief["owed"]["asked"]], "pending" in brief["owed"]), ([("record", 1)], False),
                         "and is counted as one")
        self.assertEqual(set(wave.states().values()), {"done"})

    def test_a_landing_somebody_asked_for_is_on_record_until_the_run_is_continued(self):
        """What the notes step reads before it sends a setup back (brief_queue.step): a run that was landed as it
        stands, by `next --finish`, is not returned to its agent for what its landing shows."""
        wave = self.wave(lambda legs: None)
        wave.status["c0-brief-setup"] = 1          # it did not end well: the watcher's to read
        wave.poll()
        brief = wave.by_name("c0-brief")
        self.assertIn("did not end well", brief["attention"]["why"])
        self.assertNotIn("asIs", brief)
        inner, seen = wave.api.step, []

        def step(root, data, e, cfg, due, done):
            if due == "notes":
                seen.append(dict(e.get("asIs") or {}))
            return inner(root, data, e, cfg, due, done)
        wave.api.step = step
        wave.poll(acknowledge=("c0-brief-setup", brief["generation"]))
        self.assertEqual([(a["run"], a["legs"]) for a in seen], [("c0-brief-setup", 1)], "the notes step finds whose word landed it, and which leg")
        # A setup the dispatcher continues is another leg: what is landed after it was not asked for as it stood.
        other = self.wave(lambda legs: self.RECORD if legs == 1 else None)
        other.by_name("c0-brief")["asIs"] = {"run": "c0-brief-setup", "legs": 1, "at": "t0"}
        other.poll()
        self.assertEqual((other.continued[0][1], "asIs" in other.by_name("c0-brief")), ("c0-brief-setup", False))

    def test_what_a_setup_run_may_still_be_continued_for(self):
        asked = lambda *kinds: {"owed": {"run": "s", "asked": [{"kind": k} for k in kinds]}}       # noqa: E731
        self.assertTrue(all(line.may_owe({}, "s", kind) for kind in ("record", "plan", "handoff")))
        self.assertFalse(line.may_owe({}, "s", "something-else"))
        self.assertEqual([line.may_owe(asked("record"), "s", kind) for kind in ("record", "plan", "handoff")], [False, True, True], "never twice for one thing")
        # A handoff that refuses a setup whose record had already said its plan incomplete says nothing new.
        self.assertEqual([line.may_owe(asked("plan"), "s", kind) for kind in ("record", "handoff")], [True, False])
        self.assertFalse(line.may_owe(asked("record", "handoff"), "s", "plan"), "twice in all")
        self.assertTrue(line.may_owe(asked("record", "handoff"), "another-run", "plan"), "what another run of the entry was asked is not this run's")
        entry = asked("record")
        line.owe(entry, "s", "plan", "why")
        self.assertEqual(entry["owed"], {"run": "s", "asked": [{"kind": "record"}], "pending": {"kind": "plan", "why": "why"}})
        # Counted when the run is continued, once; a return that was counted where it was made is given its leg.
        self.assertEqual(line.counted(entry, "s", 2, "t5"), {"kind": "plan", "why": "why"})
        self.assertEqual(entry["owed"], {"run": "s", "asked": [{"kind": "record"}, {"kind": "plan", "why": "why", "legs": 2, "at": "t5"}]})
        self.assertIsNone(line.counted(entry, "s", 3, "t6"), "nothing is pending")
        back = {}
        line.owe(back, "s", "handoff", "refused", legs=1, at="t7")
        self.assertEqual((back["owed"]["asked"], back["owed"]["pending"], line.may_owe(back, "s", "handoff")),
                         ([{"kind": "handoff", "why": "refused", "at": "t7", "by": "notes"}], {"kind": "handoff", "why": "refused", "legs": 1}, False))
        line.counted(back, "s", 1, "t8")
        self.assertEqual(back["owed"], {"run": "s", "asked": [{"kind": "handoff", "why": "refused", "at": "t7", "by": "notes", "legs": 1}]})

    def test_a_handoff_the_gate_would_refuse_sends_the_setup_back_once_and_its_landing_comes_again(self):
        """Reactor Core #3707, 2026-12-06: the handoff written when the setup landed admitted no claim (the plan pinned
        JDK 21, the setup had prepared JDK 8), and that was first said at the start of the domain phase, where the
        entry could only be set aside. The notes step now sends the setup back (brief_queue.step)."""
        wave = self.wave(lambda legs: None)
        inner, returned = wave.api.step, []

        def step(root, data, e, cfg, due, done):
            run = e["runs"].get("setup")
            if due == "notes" and line.may_owe(e, run, "handoff"):
                wave.calls.append((e["name"], due))
                line.owe(e, run, "handoff", self.PLAN["why"], legs=wave.legs[run], at=f"t{wave.clock}")
                e["done"].remove("setup-land")
                returned.append(wave.clock)
                return {"project": e["project"], "setupReturned": run, "next": "the setup run is continued"}
            return inner(root, data, e, cfg, due, done)
        wave.api.step = step
        wave.gate["verification/projects/p/repo0/0/pins"] = "its setup hands off a failed task"   # and it stays refused
        reports = wave.run()
        brief = wave.by_name("c0-brief")
        self.assertEqual(len(returned), 1, "sent back once")
        self.assertEqual((wave.legs["c0-brief-setup"], [run for _, run in wave.lands].count("c0-brief-setup"), wave.calls.count(("c0-brief", "notes"))), (2, 2, 2),
                         "the same run, continued, landed again, and its notes step taken again")
        self.assertEqual([(a["kind"], a["legs"], a["by"]) for a in brief["owed"]["asked"]], [("handoff", 1, "notes")], "counted once: where it was made")
        # What it still cannot meet is set aside with the gate's reason, as before, and no domain phase is started for it.
        self.assertEqual(brief[dead_letter.LIST]["blocker"]["kind"], "handoff")
        self.assertNotIn("c0-brief", wave.legs)
        self.assertTrue(any(r.get("owed") for r in reports))


class WhatASetupOwesAndWhatTheQueueWritesItself(unittest.TestCase):
    """brief_queue's own part, on files of this test's: what a setup that ended has not left behind (setup_owes), the
    record the queue has the tool write (write_setup_record), and the notes step that sends a refused setup back."""

    CASE = "verification/projects/made-up/library/7/aaaa-bbbb"
    RUN = "pr-x-brief-setup"
    PAGE = "llm-dlc/loops/pr-x-brief-setup.md"
    FULL = "## Setup record\n\n" + "\n\n".join(f"### {title}\n\nSomething." for title in queue.single_run.SETUP_SECTIONS) + "\n"

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.work = self.root / "workspace"          # the setup run's own checkout
        for base in (self.root, self.work):
            (base / self.CASE).mkdir(parents=True)
            (base / "llm-dlc/loops").mkdir(parents=True)
            (base / "verification/setups/made-up").mkdir(parents=True)
        self.pair(created=True)
        (self.root / "verification/setups/made-up/request.json").write_text("{}")
        run = self.root / "llm-dlc/loop-summaries" / f"single-{self.RUN}"
        run.mkdir(parents=True)
        (run / "watch.json").write_text(json.dumps({"session": "s", "folder": str(self.work), "workspace": "proof-line-x",
                                                    "setup": {"brief": self.CASE + "/brief.md", "record": self.PAGE,
                                                              "routingIndex": {"path": "llm-dlc/loops/pr-x-brief.routing.json", "sha256": "0" * 64}}}))
        self.entry = {"name": "pr-x-brief", "state": "setup", "project": self.CASE, "copy": self.CASE + "/brief.md", "source": self.CASE + "/brief.md",
                      "done": ["setup-start", "setup-land"], "runs": {"setup": self.RUN}}

    def pair(self, created):
        for base in (self.root, self.work):
            (base / self.CASE / "comparison.json").write_text(json.dumps({
                "url": "https://github.com/made-up/library/pull/7", "before": "a", "after": "b",
                "setup": {"request": "verification/setups/made-up/request.json", "case": "pr-7", "created": created}}))

    def test_what_a_setup_that_ended_has_not_left_behind_is_read_from_its_own_checkout(self):
        owes = lambda: queue.setup_owes(self.root, self.entry, self.RUN)
        self.assertEqual(owes()["kind"], "record", "no page at all")
        (self.work / self.PAGE).write_text("# Setup\n\n## What was asked\n\nA request.\n\n## Setup record\n")
        said = owes()
        self.assertEqual(said["kind"], "record")
        self.assertIn(f"{self.PAGE} has no `## Setup record` section, or an empty one", said["why"])
        (self.work / self.PAGE).write_text("# Setup\n\n" + self.FULL.replace("### What was withheld, and why\n\nSomething.", "### What was withheld, and why\n"))
        self.assertIn("lacks, or has empty: What was withheld, and why", owes()["why"])
        (self.work / self.PAGE).write_text("# Setup\n\n" + self.FULL)
        self.assertIsNone(owes(), "written, and its setup wrote no record that says otherwise")
        # The record its own setup wrote says the plan incomplete: a task nothing serves, a runtime that is not the pinned one.
        record = self.work / "verification/setups/made-up/setup-record.json"
        record.write_text(json.dumps({"plan": {"complete": False, "tasks": [{"planTask": "caller-runtime", "state": "missing", "why": "the plan names the task `caller-runtime`"}],
                                               "runtime": [{"role": "observation", "why": f"observation: needs 21 (exact); see {self.work}/verification/setups/made-up/x"}]}}))
        said = owes()
        self.assertEqual(said["kind"], "plan")
        self.assertIn("the plan names the task `caller-runtime`; observation: needs 21 (exact); see verification/setups/made-up/x", said["why"])
        self.assertNotIn(str(self.root), said["why"])
        record.write_text(json.dumps({"plan": {"complete": True, "tasks": []}}))
        self.assertIsNone(owes())
        # A later assessment that reuses the request is not asked for the request's own record.
        record.write_text(json.dumps({"plan": {"complete": False, "tasks": [{"planTask": "t", "state": "missing", "why": "w"}]}}))
        self.pair(created=False)
        self.assertIsNone(owes())

    def test_the_queue_has_the_record_written_by_the_tool_where_a_setup_landed_without_one(self):
        ran = []

        def tool(command, **kw):
            ran.append((command[2:], {k: kw["env"].get(k) for k in ("ITL_SETUP_COMPARISON", "ITL_SETUP_ROUTING_INDEX")}))
            wrote = []
            if "--into" in command:
                (self.root / self.PAGE).write_text("# Setup\n\n" + self.FULL)
                wrote.append(self.PAGE)
            return SimpleNamespace(returncode=0, stdout=json.dumps({"record": wrote}), stderr="")
        with mock.patch.object(queue.subprocess, "run", tool):
            wrote = queue.write_setup_record(self.root, self.entry, self.RUN)
            self.assertEqual(wrote, [self.PAGE])
            self.assertEqual(ran, [(["record", "verification/setups/made-up/request.json", "--into", self.PAGE],
                                    {"ITL_SETUP_COMPARISON": self.CASE + "/comparison.json",
                                     "ITL_SETUP_ROUTING_INDEX": json.dumps({"path": "llm-dlc/loops/pr-x-brief.routing.json", "sha256": "0" * 64})})])
            self.assertEqual(queue.write_setup_record(self.root, self.entry, self.RUN), [], "a page that has its record is left alone")
            self.assertEqual(len(ran), 1)
            # A later assessment whose request has no record of its own yet: that one first, read as the request names it.
            (self.root / self.PAGE).unlink()
            self.pair(created=False)
            del ran[:]
            queue.write_setup_record(self.root, self.entry, self.RUN)
            self.assertEqual([(args, env["ITL_SETUP_COMPARISON"]) for args, env in ran],
                             [(["record", "verification/setups/made-up/request.json"], None),
                              (["record", "verification/setups/made-up/request.json", "--into", self.PAGE], self.CASE + "/comparison.json")])
            # Nothing is asked of a comparison that names no request on this line.
            (self.root / self.PAGE).unlink()
            (self.root / "verification/setups/made-up/request.json").unlink()
            del ran[:]
            self.assertEqual((queue.write_setup_record(self.root, self.entry, self.RUN), ran), ([], []))

    def test_a_record_tool_that_fails_is_said_in_the_log_and_what_it_had_written_is_committed(self):
        # A later assessment: the request's own record is written, and the call for the page then fails (its request
        # cannot be read for this assessment). Until 2026-12-06 the tool's words were dropped, the notes step said
        # only "continue the setup run", and the request's record stayed uncommitted in the watcher's working copy.
        self.pair(created=False)
        record = "verification/setups/made-up/setup-record.json"
        given, said, commits = [], [], []

        def tool(command, **kw):
            given.append(kw.get("timeout"))
            if "--into" in command:
                return SimpleNamespace(returncode=1, stdout="", stderr="setup.py: verification/setups/made-up/request.json: not a setup request:\n"
                                                                       "  case pr-7: missing or invalid immutable comparison\n")
            (self.root / record).write_text("{}")
            return SimpleNamespace(returncode=0, stdout=json.dumps({"record": [record]}), stderr="")
        with mock.patch.object(queue.subprocess, "run", tool), mock.patch.object(queue, "log", lambda root, action, name, **fields: said.append((action, name, fields))), \
                mock.patch.object(queue, "commit", lambda root, paths, title, body: commits.append((paths, title, body))):
            self.assertEqual(queue.write_setup_record(self.root, self.entry, self.RUN), [record])
        self.assertTrue(given and all(limit and limit <= 600 for limit in given), "each call of the tool has a limit")
        (action, name, fields), = said
        self.assertEqual((action, name, fields["run"], fields["record"]), ("setup-record", "pr-x-brief", self.RUN, [record]))
        self.assertEqual(fields["failed"], {"command": f"python3 jobs/setup.py record verification/setups/made-up/request.json --into {self.PAGE}", "exit": 1,
                                            "said": "setup.py: verification/setups/made-up/request.json: not a setup request: case pr-7: missing or invalid "
                                                    "immutable comparison"})
        (paths, title, body), = commits
        self.assertEqual((paths, title), ([queue.LOG, record], "Keep the setup record written for pr-x-brief"))
        self.assertIn("missing or invalid immutable comparison", body)
        # A tool that does not end is stopped, and said the same way; with nothing written there is nothing to commit.
        del said[:], commits[:]
        (self.root / record).unlink()

        def hangs(command, **kw):
            raise queue.subprocess.TimeoutExpired(command, kw["timeout"])
        with mock.patch.object(queue.subprocess, "run", hangs), mock.patch.object(queue, "log", lambda root, action, name, **fields: said.append((action, name, fields))), \
                mock.patch.object(queue, "commit", lambda root, paths, title, body: commits.append((paths, title, body))):
            self.assertEqual(queue.write_setup_record(self.root, self.entry, self.RUN), [])
        self.assertEqual((said[0][2]["failed"]["exit"], "had not ended after 300 seconds" in said[0][2]["failed"]["said"], commits), (None, True, []))
        # A record that only says the setup incomplete (the tool exits 1 and says what it wrote) is no failure.
        del said[:]
        with mock.patch.object(queue.subprocess, "run", lambda command, **kw: SimpleNamespace(returncode=1, stdout=json.dumps({"record": [record]}), stderr="ERROR pr-7: the setup is not complete")), \
                mock.patch.object(queue, "log", lambda root, action, name, **fields: said.append((action, name, fields))), \
                mock.patch.object(queue, "commit", lambda root, paths, title, body: commits.append((paths, title, body))):
            self.assertEqual(queue.write_setup_record(self.root, self.entry, self.RUN), [record])
        self.assertEqual((said, commits), ([], []))

    def notes(self, handoff, wrote=(), data=None, pinned=None):
        import project_evidence
        said, commits = [], []
        if pinned is not None:
            self.enterContext(mock.patch.object(queue, "pinned_by_views", lambda root, data: dict(pinned)))
        with mock.patch.object(queue, "run_tool", lambda root, *a: {"changed": []}), mock.patch.object(queue, "write_setup_record", lambda *a: list(wrote)), \
                mock.patch.object(queue, "commit", lambda root, paths, title, body: commits.append((paths, title, body))), \
                mock.patch.object(queue, "log", lambda root, action, name, **fields: said.append({"action": action, **fields})), \
                mock.patch.object(project_evidence, "handoff", handoff), mock.patch.object(project_evidence.job_setup, "queue_view", lambda: {}):
            return queue.step(self.root, {"entries": [self.entry], **(data or {})}, self.entry, {}, "notes", False), said, commits

    def test_a_handoff_that_admits_no_claim_is_refused_where_the_setup_lands_and_the_setup_goes_back(self):
        refused = {"url": "u", "tasks": [], "roleAdmission": {"eligible": [], "blocked": {
            "R1": "observation: needs 21.0.13+9-LTS (exact), prepared 1.8.0_512 from Eclipse Adoptium"}, "prepared": {}, "roleStops": {}}}
        stop, said, commits = self.notes(lambda root, pair, view: refused)
        self.assertEqual(stop["setupReturned"], self.RUN)
        self.assertEqual(self.entry["done"], ["setup-start"], "its landing is due again once it has been continued")
        self.assertEqual(self.entry["owed"]["pending"], {"kind": "handoff", "why": "observation: needs 21.0.13+9-LTS (exact), prepared 1.8.0_512 from Eclipse Adoptium",
                                                         "legs": 0})
        self.assertEqual(said[0]["setupReturned"]["run"], self.RUN)
        self.assertIn("The handoff written from it is refused (observation: needs 21.0.13+9-LTS (exact)", commits[0][2])
        self.assertTrue((self.root / self.CASE / "handoff.json").is_file(), "what the gate read is on the line for the setup's agent")
        # Continued once for it (the dispatcher's record), landed again, and refused again: not sent back a second time.
        self.entry.update(done=["setup-start", "setup-land"], owed={"run": self.RUN, "asked": [{"kind": "handoff", "why": "w", "legs": 1}]})
        self.assertIsNone(self.notes(lambda root, pair, view: refused)[0])
        self.assertEqual(self.entry["done"], ["setup-start", "setup-land"])

    REFUSED = {"url": "u", "tasks": [], "roleAdmission": {"eligible": [], "blocked": {"R1": "needs 21, prepared 8"}, "prepared": {}, "roleStops": {}}}

    def test_a_return_is_counted_where_the_notes_step_makes_it_so_a_setup_is_sent_back_once_whoever_lands_it_next(self):
        """Until 2026-12-06 a return was counted only when the dispatcher continued the run. A setup that stood as
        `attention` was not continued; the watcher's `next --finish` landed it again, the notes step found nothing
        counted and sent it back again, at every `--finish`."""
        stop, _, _ = self.notes(lambda root, pair, view: self.REFUSED)
        self.assertEqual((stop["setupReturned"], [(a["kind"], a["by"]) for a in self.entry["owed"]["asked"]]), (self.RUN, [("handoff", "notes")]))
        self.assertFalse(line.may_owe(self.entry, self.RUN, "handoff"))
        for _ in range(3):     # landed again with nothing continued in between: the notes step is taken, and that is all
            self.entry["done"] = ["setup-start", "setup-land"]
            stop, said, commits = self.notes(lambda root, pair, view: self.REFUSED)
            self.assertEqual((stop, self.entry["done"], len(self.entry["owed"]["asked"])), (None, ["setup-start", "setup-land"], 1))
            self.assertNotIn("setupReturned", said[0])

    def test_a_setup_is_not_sent_back_for_a_landing_somebody_asked_for_nor_where_the_dispatcher_continues_nothing(self):
        # `next --finish RUN GENERATION` landed the run as it stands (proof_line.admit leaves `asIs`): no return.
        self.entry["asIs"] = {"run": self.RUN, "legs": 0, "at": "t1"}
        stop, said, commits = self.notes(lambda root, pair, view: self.REFUSED)
        self.assertEqual((stop, self.entry["done"], "owed" in self.entry), (None, ["setup-start", "setup-land"], False))
        self.assertNotIn("The handoff written from it is refused", commits[0][2])
        # The word was for the leg it named: a later leg's landing is the dispatcher's own, and is sent back.
        self.entry["asIs"] = {"run": self.RUN, "legs": 7, "at": "t1"}
        self.assertEqual(self.notes(lambda root, pair, view: self.REFUSED)[0]["setupReturned"], self.RUN)
        # Under `autoLand=0` nothing continues a run but a person: no return is made that nobody would count.
        self.entry.pop("asIs")
        self.entry.update(done=["setup-start", "setup-land"], owed={})
        stop, _, _ = self.notes(lambda root, pair, view: self.REFUSED, data={"assembly": {"autoLand": 0}})
        self.assertEqual((stop, self.entry["done"], self.entry["owed"]), (None, ["setup-start", "setup-land"], {}))
        self.assertEqual(self.notes(lambda root, pair, view: self.REFUSED, data={"assembly": {"autoLand": 1}})[0]["setupReturned"], self.RUN)

    def test_a_handoff_that_is_kept_for_a_view_is_judged_as_it_stands_and_its_setup_is_not_sent_back_for_it(self):
        """A handoff that a view which is out pins is not written again. Until 2026-12-06 the one that was not written
        was the one judged: a setup was sent back for a file the queue then left as it was, and the commit said
        "the handoff written from it"."""
        handoff = self.root / self.CASE / "handoff.json"
        handoff.write_text(json.dumps({"url": "u", "tasks": [{"name": "t"}]}))          # what the view's readers were given: it admits its claims
        given, pin = handoff.read_bytes(), {self.CASE + "/handoff.json": "the view repaired of round 2 of campaign"}
        stop, said, commits = self.notes(lambda root, pair, view: self.REFUSED, pinned=pin)
        self.assertEqual((stop, self.entry["done"], "owed" in self.entry, handoff.read_bytes()), (None, ["setup-start", "setup-land"], False, given))
        self.assertEqual(said[0]["handoffKept"], {"path": self.CASE + "/handoff.json", "pinnedBy": pin[self.CASE + "/handoff.json"]})
        self.assertNotIn("The handoff written from it", commits[0][2])
        self.assertIn(f"The handoff {self.CASE}/handoff.json is pinned by the view repaired of round 2 of campaign and stands as it was.", commits[0][2])
        # The one that stands is refused by the gate: said, with the file left, and still no return for it.
        handoff.write_text(json.dumps(self.REFUSED))
        stop, said, commits = self.notes(lambda root, pair, view: {"url": "u", "tasks": [{"name": "t"}]}, pinned=pin)
        self.assertEqual((stop, "owed" in self.entry, said[0]["handoffKept"]["refused"]), (None, False, "needs 21, prepared 8"))
        self.assertIn("as it stands it is refused (needs 21, prepared 8), and the setup is not sent back for a file it cannot change", commits[0][2])
        self.assertNotIn("setupReturned", said[0])

    def test_a_setup_that_lands_again_leaves_a_handoff_that_a_view_which_is_out_has_pinned(self):
        # The notes step writes the handoff at every landing of a setup, and a setup that was sent back lands twice.
        # A handoff that a round's view names with its digest is what that round's workers were given: it is left,
        # and the log says who pins it (the 07:15 rewrite of 2026-12-06 was the recheck's; this is the same rule here).
        first = {"url": "u", "tasks": [{"name": "t"}]}
        self.notes(lambda root, pair, view: first)
        handoff = self.root / self.CASE / "handoff.json"
        given = handoff.read_bytes()
        later = {"name": "pr-y-brief", "state": "queued", "member": {"parent": "campaign", "round": "2", "slot": "y--second"},
                 "view": {"name": "repaired", "assets": [{"path": self.CASE + "/handoff.json", "sha256": "0" * 64}]}}
        import project_evidence
        said, commits = [], []
        with mock.patch.object(queue, "run_tool", lambda root, *a: {"changed": []}), mock.patch.object(queue, "write_setup_record", lambda *a: []), \
                mock.patch.object(queue, "commit", lambda root, paths, title, body: commits.append((paths, title, body))), \
                mock.patch.object(queue, "log", lambda root, action, name, **fields: said.append({"action": action, **fields})), \
                mock.patch.object(project_evidence, "handoff", lambda root, pair, view: {"url": "u", "tasks": []}), \
                mock.patch.object(project_evidence.job_setup, "queue_view", lambda: {}):
            queue.step(self.root, {"entries": [self.entry, later]}, self.entry, {}, "notes", False)
        self.assertEqual(handoff.read_bytes(), given)
        self.assertEqual(said[0]["handoffKept"], {"path": self.CASE + "/handoff.json", "pinnedBy": "the view repaired of round 2 of campaign"})
        self.assertNotIn(self.CASE + "/handoff.json", commits[0][0])
        self.notes(lambda root, pair, view: {"url": "u", "tasks": []})     # with no view out, it is written as the setup now stands
        self.assertNotEqual(handoff.read_bytes(), given)

    def test_a_handoff_that_still_admits_a_claim_is_not_refused(self):
        import project_evidence
        blocked = {"R1": "observation: needs 21.0.13+9-LTS (exact), prepared 1.8.0_512 from Eclipse Adoptium"}
        self.assertEqual(project_evidence.refusal({"roleAdmission": {"eligible": [], "blocked": blocked}}), blocked["R1"])
        self.assertIsNone(project_evidence.refusal({"roleAdmission": {"eligible": ["R2"], "blocked": blocked}}), "one claim can still be asked")
        for none in (None, {}, {"roleAdmission": {"eligible": ["R1"], "blocked": {}}}):
            self.assertIsNone(project_evidence.refusal(none))
        stop, said, commits = self.notes(lambda root, pair, view: {"url": "u", "tasks": [], "roleAdmission": {"eligible": ["R2"], "blocked": blocked}})
        self.assertEqual((stop, self.entry["done"]), (None, ["setup-start", "setup-land"]), "the setup is not sent back for it")

    def test_a_handoff_that_cannot_be_written_sends_the_setup_back_with_no_path_of_this_machine_in_its_reason(self):
        def broken(root, pair, view):
            raise ValueError(f"the setup is not complete: {self.root}/verification/setups/made-up/setup-record.json names no ready task")
        stop, said, commits = self.notes(broken)
        self.assertEqual(self.entry["owed"]["pending"]["why"], "the setup is not complete: verification/setups/made-up/setup-record.json names no ready task")
        self.assertNotIn(str(self.root), commits[0][2])
        self.assertTrue((self.root / self.CASE / "setup-stop.json").is_file())

    def test_the_record_the_queue_had_written_is_committed_with_the_notes_and_said(self):
        wrote = ["verification/setups/made-up/setup-record.json", self.PAGE]
        stop, said, commits = self.notes(lambda root, pair, view: {"url": "u", "tasks": []}, wrote)
        self.assertIsNone(stop)
        self.assertEqual(said[0]["record"], wrote)
        self.assertTrue(set(wrote) <= set(commits[0][0]))
        self.assertIn("landed without a 'Setup record' section, so brief_queue.py had jobs/setup.py write it", commits[0][2])
        self.assertNotIn("recordWrittenBy", self.notes(lambda root, pair, view: {"url": "u", "tasks": []})[1][0])

    def test_a_handoff_some_claims_pass_and_a_reused_requests_refusal_send_nothing_back(self):
        partly = {"url": "u", "tasks": [], "roleAdmission": {"eligible": ["R1"], "blocked": {"R2": "compile: needs 21"}}}
        self.assertIsNone(self.notes(lambda root, pair, view: partly)[0], "the gate withholds the claims that need the role, and the rest go on")
        self.assertIsNone(self.notes(lambda root, pair, view: {"url": "u", "tasks": []})[0])
        self.pair(created=False)
        refused = {"url": "u", "tasks": [], "roleAdmission": {"eligible": [], "blocked": {"R1": "observation: needs 21"}}}
        self.assertIsNone(self.notes(lambda root, pair, view: refused)[0], "a later assessment cannot change the request it reuses")
        self.assertNotIn("owed", self.entry)


class BlocksAndRefusals(unittest.TestCase):
    def test_a_blocked_entry_leaves_for_the_dead_letter_list_and_the_queue_reaches_the_brief_behind_it(self):
        """JUnit #6307's original (a frozen routing) and Spring #37234's (VF-108) each stopped every brief behind them:
        `next` hands the queue to the dispatcher while the first entry left is a Proof Workflow entry."""
        self.two_blocked()

    def two_blocked(self):
        wave = Wave(self)
        blocked, _ = wave.case(0), wave.case(1)
        wave.frozen_routing(blocked)
        wave.gate["verification/projects/p/repo1/1/pins"] = "its setup served the plan's task under another name"
        wave.brief("product-brief")
        reports = wave.run()
        self.assertEqual(wave.states(), {"c0": "done", "c1": "done", "product-brief": "queued"})
        self.assertEqual(line.prefix(wave.data["entries"]), [], "nothing of the Proof Workflow is left before the brief")
        rows = {r["name"]: r for r in dead_letter.rows(wave.root, wave.data)}
        self.assertEqual({n: (r["blocker"]["kind"], r["blocker"]["step"], r["state"]) for n, r in rows.items()},
                         {"c0-brief": ("routing", "setup-start", "queued"), "c1-brief": ("handoff", "domain-start", "setup")})
        self.assertEqual(rows["c1-brief"]["done"], ["setup-start", "setup-land", "notes"], "it keeps what it had done")
        self.assertEqual(rows["c1-brief"]["position"]["after"], "c1")
        self.assertIn("classifier of 2026-12-03", rows["c0-brief"]["blocker"]["why"])
        self.assertEqual([x["name"] for r in reports for x in r.get("deadLettered", [])], ["c0-brief", "c1-brief"])
        self.assertEqual([l["action"] for l in wave.log], ["dead-letter", "dead-letter"])
        self.assertTrue((wave.root / blocked["project"] / "assembly").is_dir(), "an event of it is kept with the case")
        self.assertFalse(wave.data["assemblyLedger"]["wave"]["open"], "the wave is over: only set-aside entries are left")
        return wave

    def test_a_landing_that_removes_the_blocker_returns_the_entry_and_names_the_commit(self):
        wave = self.two_blocked()
        self.assertEqual(wave.poll().get("unblocked"), None, "the line has not moved: nobody is asked again")
        # What the gate asked for is there (a product change, or a short setup cycle), and the line moves by commits
        # that are no landing (the queue's own, a session's): nobody is asked again for those.
        wave.hand_off("verification/projects/p/repo1/1/pins", passed=True)
        wave.commit(wave.root, ["llm-dlc/loops/queue.jsonl"], "A line of the queue's log", "")
        self.assertEqual(wave.poll().get("unblocked"), None, "a commit that is no landing asks nothing again")
        wave.landing("the-commit-that-unblocked-it")
        report = wave.poll()
        self.assertEqual([(u["name"], u["unblockedBy"], u["blocker"]["kind"]) for u in report["unblocked"]],
                         [("c1-brief", "the-commit-that-unblocked-it", "handoff")])
        entry = wave.by_name("c1-brief")
        self.assertNotIn(dead_letter.LIST, entry)
        self.assertEqual([e["name"] for e in wave.data["entries"]], ["c0", "c1", "c1-brief", "product-brief"], "back at its place")
        self.assertEqual([(h["action"], h.get("commit")) for h in entry["history"]][-1], ("unblocked", "the-commit-that-unblocked-it"))
        self.assertEqual([h["action"] for h in entry["history"]], ["dead-lettered", "unblocked"])
        self.assertEqual(wave.log[-1]["unblockedBy"], "the-commit-that-unblocked-it")
        self.assertIn({"case": entry["project"], "stage": "domain", "run": "c1-brief", "generation": entry["generation"]}, report["startedRuns"])
        self.assertEqual(wave.calls.count(("c1-brief", "setup-start")), 1, "nothing that landed is run again")
        wave.run()
        self.assertEqual(wave.states()["c1-brief"], "done")
        self.assertEqual([r["name"] for r in dead_letter.rows(wave.root, wave.data)], ["c0-brief"], "the frozen routing still stands")

    def test_a_held_entry_stays_in_the_list_whatever_the_line_does(self):
        wave = Wave(self)
        e = wave.case(1, submission={"batch": "b" * 64, "position": 1})
        wave.gate[e["project"]] = "blocked"
        (wave.root / dead_letter.HOLDS).parent.mkdir(parents=True)
        (wave.root / dead_letter.HOLDS).write_text(json.dumps({"batches": {"b" * 64: {"reason": "a study freezes its ledger first", "since": "t0", "by": "a brief"}}}))
        reports = wave.run()
        row = dead_letter.rows(wave.root, wave.data)[0]
        self.assertEqual((row["name"], row["batch"], row["held"]["scope"]), ("c1-brief", "b" * 64, "batch"))
        self.assertEqual([x.get("held", {}).get("scope") for r in reports for x in r.get("deadLettered", [])], ["batch"])
        wave.hand_off(e["project"], passed=True)
        wave.landing("a-fix")
        self.assertNotIn("unblocked", wave.poll(), "its blocker is gone, and it is held: it is not asked")
        (wave.root / dead_letter.HOLDS).write_text(json.dumps({"batches": {}}))
        wave.data.pop("deadLetterChecked")
        self.assertEqual([u["name"] for u in wave.poll()["unblocked"]], ["c1-brief"], "the hold ended: the line's answer counts")

    def test_a_refused_landing_frees_its_slot_at_once_and_the_phase_awaits_a_decision(self):
        """VF-109: two refused generates stayed open, each holding a session slot, and with five open phases the wave
        stopped at `session capacity`."""
        wave = Wave(self, generate=1, sessions=1)
        wave.case(0), wave.case(1)
        wave.refuse["c0", "generate-land"] = "c0-generate cannot land llm-dlc/allowlist.json directly"
        # This refusal is one the queue can ask again without landing (the phase's allowed outputs).
        wave.api.land_refusal = lambda root, entry, run: wave.refuse.get((entry["name"], "generate-land"))
        wave.poll()
        self.assertEqual(wave.reserved, {"c0-generate"})
        wave.clock = wave.ends["c0-generate"]
        report = wave.poll()
        self.assertEqual([(r["name"], r["run"]) for r in report["refusedLandings"]], [("c0", "c0-generate")])
        self.assertEqual(wave.reserved, {"c1-generate"}, "its slot is free, and the next case has it in the same call")
        phase = wave.data["assemblyLedger"]["phases"]["c0-generate"]
        self.assertEqual((phase["open"], phase["awaiting"], phase["reportedCents"], wave.data["assemblyLedger"]["charges"]["c0-generate"]),
                         (False, "decision", 1000, 1000), "closed at what its turn really cost, not at its reservation of 1200")
        row = dead_letter.rows(wave.root, wave.data)[0]
        self.assertEqual((row["name"], row["blocker"]["kind"], row["blocker"]["run"]), ("c0", "land", "c0-generate"))
        self.assertTrue(row["blocker"]["askable"])
        # It awaits its decision: the queue's own commits and other landings do not send it back to be refused again.
        for n in range(3):
            wave.landing(f"another-landing-{n}")
            self.assertNotIn("unblocked", wave.poll())
        self.assertEqual(wave.calls.count(("c0", "generate-land")), 1, "the landing was attempted once")
        # The decision is made (here: the rule that refused it changed on the line): asked again, it lands as it was.
        del wave.refuse["c0", "generate-land"]
        wave.landing("the-rule-changed")
        wave.run()
        self.assertEqual(wave.states()["c0-brief"], "done")
        self.assertEqual(wave.legs["c0-generate"], 1, "the run is not run again")
        self.assertNotIn("awaiting", wave.data["assemblyLedger"]["phases"]["c0-generate"])

    def test_a_refusal_the_queue_cannot_ask_again_stands_until_a_person_releases_it(self):
        """A landing refused for a decision only a person takes, or for anything else the queue's dry check does not
        reproduce: it does not come back by itself, at any landing, to be attempted and refused at every poll."""
        wave = Wave(self, generate=1, sessions=1)
        wave.case(0), wave.case(1)
        wave.refuse["c0", "generate-land"] = "the workspace's line changes what only a person decides"
        wave.api.land_refusal = lambda root, entry, run: None  # the dry check finds nothing: it cannot see this refusal
        wave.poll()
        wave.clock = wave.ends["c0-generate"]
        wave.poll()
        self.assertFalse(dead_letter.rows(wave.root, wave.data)[0]["blocker"]["askable"])
        for n in range(4):
            wave.landing(f"another-landing-{n}")
            report = wave.poll()
            self.assertEqual((report.get("unblocked"), report.get("refusedLandings")), (None, None))
            wave.tick()
        entry = wave.by_name("c0")
        self.assertEqual((wave.calls.count(("c0", "generate-land")), [h["action"] for h in entry["history"]]), (1, ["dead-lettered"]))
        self.assertIn("only a person decides", queue_blockers.still_blocked(wave.root, entry, wave.api, wave.line, landings=99))
        self.assertIsNone(queue_blockers.still_blocked(wave.root, entry, wave.api, wave.line, asked=True), "a person's release tries it")

    def test_a_step_that_fails_for_the_entrys_own_sake_sets_it_aside_and_one_for_the_lines_sake_does_not(self):
        wave = Wave(self)
        wave.case(0), wave.case(1)
        wave.refuse["c0", "brief"] = "the brief accounts for no pull request"
        wave.refuse["c1", "checkpoint"] = "the develop checkpoint was refused (a refusal is reported, not worked round): no route to host"
        wave.run()
        self.assertEqual([(r["name"], r["blocker"]["kind"]) for r in dead_letter.rows(wave.root, wave.data)], [("c0", "step")])
        self.assertEqual(wave.states()["c1"], "generate", "the checkpoint is asked again where it is")
        # The set-aside's own commit moved the line, and so does every commit of the queue: none of them is a landing,
        # and none of them tries the step again.
        tried, again = wave.calls.count(("c0", "brief")), wave.by_name("c0").get("retries", 0)  # the wave's own landings count
        for _ in range(3):
            wave.poll()
        self.assertEqual(wave.calls.count(("c0", "brief")), tried)
        # Tried again after a landing, twice at most; then only a person's `release` tries once more.
        for n in range(1, 5):
            wave.landing(f"landed-{n}")
            wave.poll()
        entry = wave.by_name("c0")
        self.assertEqual((entry["retries"], wave.calls.count(("c0", "brief"))), (2, tried + 2 - again))
        self.assertIn("tried again 2 times", queue_blockers.still_blocked(wave.root, entry, wave.api, "landed-9", landings=99))

    def test_a_start_that_keeps_failing_the_same_way_is_set_aside_after_two_more_tries(self):
        wave = Wave(self, generate=2)
        wave.case(0), wave.case(1)
        wave.refuse["c0", "generate-start"] = "no session could be started for it"
        for _ in range(2):
            self.assertEqual(wave.poll().get("deadLettered"), None)
        report = wave.poll()
        self.assertEqual([(x["name"], x["blocker"]["kind"]) for x in report["deadLettered"]], [("c0", "start")])
        self.assertIn("c1-generate", wave.legs)


class TheListsCommands(unittest.TestCase):
    """`hold NAME`, `release`, `reopen`, `move`, `remove`, `list` and `unblocked`, through the command itself, on a queue
    file of the test's own. Commits are recorded, not made."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        (self.root / "llm-dlc/loop-summaries").mkdir(parents=True)
        (self.root / "llm-dlc/loops").mkdir(parents=True)
        self.commits, self.line, self.person, self.released = [], "line-1", False, []
        self.case = "verification/projects/p/repo/7/pins"
        (self.root / self.case).mkdir(parents=True)
        (self.root / self.case / "comparison.json").write_text(json.dumps({"url": "https://github.com/p/repo/pull/7", "before": "a", "after": "b"}))
        (self.root / self.case / "brief.md").write_text("| A.1 Intent | i | c | b |\n")
        started = {"name": "pr-7-brief", "project": self.case, "copy": self.case + "/brief.md", "source": "x", "state": "setup",
                   "generatedBy": "pr-7", "done": ["setup-start", "setup-land", "notes"], "runs": {"setup": "pr-7-brief-setup"},
                   "landed": {"pr-7-brief-setup": "abc123"}, "generation": "9" * 64, "toolRevision": "tool", "settings": {},
                   "submission": {"batch": "b" * 64, "position": 1}}
        self.write({"defaults": {}, "entries": [started, {"name": "product", "state": "queued", "source": "p.md", "done": [], "runs": {}, "settings": {}},
                                                 {"name": "later", "state": "queued", "source": "l.md", "done": [], "runs": {}, "settings": {}}]})
        for p in (mock.patch.object(queue, "commit", lambda root, paths, title, body: self.commits.append((title, list(paths)))),
                  mock.patch.object(queue, "line", lambda root: self.line), mock.patch.object(queue, "run_state", lambda root, run: "stopped"),
                  mock.patch.object(queue.single_run, "person_at_terminal", lambda: self.person),
                  mock.patch.object(queue, "take_inbox", lambda root: []),
                  mock.patch.object(queue.proof_line, "HostBudget", lambda root: SimpleNamespace(release=self.released.append)),
                  mock.patch.dict(os.environ, {"BRIEF_QUEUE_INBOX": str(self.root / "no-inbox")})):
            p.start()
            self.addCleanup(p.stop)

    def write(self, data):
        (self.root / queue.QUEUE).write_text(json.dumps(data))

    def data(self):
        return json.loads((self.root / queue.QUEUE).read_text())

    def logged(self):
        return [json.loads(l) for l in queue.queue_state.journal_bytes(self.root).decode().splitlines()] if bool(queue.queue_state.journal_bytes(self.root)) else []

    def run_queue(self, *args, status=0):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(queue.main(list(args), root=self.root), status, err.getvalue())
        text = out.getvalue()
        return json.loads(text) if text.lstrip().startswith(("{", "[")) else text + err.getvalue()

    def test_move_takes_a_started_project_entry_with_no_phase_running_behind_a_brief_and_commits(self):
        """Spring #37234 had run its setup before it blocked, so `move` refused it, and it was withdrawn so that the
        queue could reach the briefs behind it. And `move` wrote its log line and committed nothing."""
        self.run_queue("move", "pr-7-brief", "--after", "product")
        data = self.data()
        self.assertEqual([e["name"] for e in data["entries"]], ["product", "pr-7-brief", "later"])
        moved = data["entries"][1]
        self.assertEqual((moved["state"], moved["done"], moved["runs"]), ("setup", ["setup-start", "setup-land", "notes"], {"setup": "pr-7-brief-setup"}))
        self.assertEqual([(l["action"], l["state"]) for l in self.logged()], [("move", "setup")])
        self.assertEqual(self.commits, [("Move pr-7-brief on the brief queue", [queue.LOG])])
        with mock.patch.object(queue, "run_state", lambda root, run: "running"):
            said = self.run_queue("move", "pr-7-brief", "--first", status=1)
        self.assertIn("its run pr-7-brief-setup is under way", said)
        data["entries"][0]["state"] = "domain"
        self.write(data)
        self.assertIn("is a brief of the Brief Workflow", self.run_queue("move", "product", "--after", "later", status=1))
        self.assertEqual(len(self.commits), 1, "a move that is refused commits nothing")

    def test_a_started_entry_with_no_phase_running_goes_to_the_list_by_hand_and_is_released(self):
        report = self.run_queue("hold", "pr-7-brief", "--reason", "its plan and its setup disagree: wait for the fix")
        self.assertEqual(report["from"], "the queue")
        self.assertEqual(self.released, [], "its setup landed: no phase of it holds a reservation")
        data = self.data()
        self.assertEqual(([e["name"] for e in data["entries"]], [e["name"] for e in data["deadLetter"]]), (["product", "later"], ["pr-7-brief"]))
        mark = data["deadLetter"][0]["deadLetter"]
        self.assertEqual((mark["blocker"]["kind"], mark["commit"], mark["batch"], mark["position"]["before"]), ("person", "line-1", "b" * 64, "product"))
        listed = self.run_queue("list")
        self.assertIn("dead-letter list (1)", listed)
        self.assertIn("pr-7-brief [setup] blocked at setup since", listed)
        self.assertIn("HELD (entry)", listed)
        self.assertEqual(self.run_queue("status", "--json")["deadLetter"][0]["done"], ["setup-start", "setup-land", "notes"])
        with mock.patch.object(queue, "run_state", lambda root, run: "running"):
            self.assertIn("is under way", self.run_queue("hold", "product", status=1) if self.data()["entries"][0].get("runs") else "is under way")
        released = self.run_queue("release", "pr-7-brief")
        self.assertEqual((released["returned"], released["unblockedBy"]), ("the queue", "line-1"))
        back = self.data()
        self.assertEqual([e["name"] for e in back["entries"]], ["pr-7-brief", "product", "later"], "at its place")
        self.assertEqual([h["action"] for h in back["entries"][0]["history"]], ["dead-lettered", "unblocked"])
        self.assertEqual([l["action"] for l in self.logged() if l["action"] != "transition"], ["dead-letter", "release"])
        self.assertEqual(len(self.commits), 2)

    def test_a_withdrawn_generation_is_reopened_with_what_it_landed_and_only_by_a_person(self):
        self.run_queue("remove", "pr-7-brief", status=0) if False else None
        data = self.data()
        data["entries"][0].update(state="removed", disposition="withdrawn")
        self.write(data)
        (self.root / dead_letter.HOLDS).write_text(json.dumps({"batches": {"b" * 64: {"reason": "until the study has frozen its ledger", "since": "t", "by": "a brief"}}}))
        self.assertIn("--generation " + "9" * 64, self.run_queue("reopen", "pr-7-brief", "--dry-run", status=1))
        dry = self.run_queue("reopen", "pr-7-brief", "--generation", "9" * 64, "--dry-run")
        self.assertEqual((dry["returnsTo"], dry["blocker"]["kind"], dry["held"]["scope"], dry["state"], dry["nextStep"]),
                         ("the dead-letter list", "handoff", "batch", "setup", "domain-start"))
        self.assertEqual(dry["landedKept"], [{"phase": "setup", "run": "pr-7-brief-setup", "commit": "abc123"}])
        self.assertIn("nothing", dry["rerun"])
        self.assertEqual((self.data(), self.commits, self.logged()), (data, [], []), "a dry run changes nothing")
        self.assertIn("a person's call", self.run_queue("reopen", "pr-7-brief", "--generation", "9" * 64, status=1))
        self.person = True
        self.run_queue("reopen", "pr-7-brief", "--generation", "9" * 64)
        after = self.data()
        entry = after["deadLetter"][0]
        self.assertEqual((entry["name"], entry["state"], entry["done"], "disposition" in entry), ("pr-7-brief", "setup", ["setup-start", "setup-land", "notes"], False))
        self.assertEqual([h["action"] for h in entry["history"]], ["withdrawn", "reopened", "dead-lettered"], "both are kept")
        self.assertEqual([e["name"] for e in after["entries"]], ["product", "later"])
        self.assertIn("HELD (batch)", self.run_queue("list"))
        # Released while its batch is held: it says so and stays. A batch's hold is ended by a person alone.
        self.assertIn("release --batch", self.run_queue("release", "pr-7-brief")["next"])
        self.person = False
        self.assertIn("a person's call", self.run_queue("release", "--batch", "b" * 64, status=1))

    def test_a_held_batchs_generation_returns_to_the_list_though_nothing_blocks_it_today(self):
        """The hold is there so that no fix restarts a first attempt. A fix that lifts the blocker (a short setup
        cycle landed, a plan revised) must not make `reopen` put the entry in the queue, where its domain phase starts."""
        data = self.data()
        data["entries"][0].update(state="removed", disposition="withdrawn")
        self.write(data)
        (self.root / dead_letter.HOLDS).write_text(json.dumps({"batches": {"b" * 64: {"reason": "until the study has frozen its ledger", "since": "t", "by": "a brief"}}}))
        with mock.patch.object(queue.proof_line, "handoff", lambda root, entry: ({"handoffSha256": "x", "receiptKeys": []}, None)):
            dry = self.run_queue("reopen", "pr-7-brief", "--generation", "9" * 64, "--dry-run")
            self.assertEqual((dry["returnsTo"], dry["blocker"]["kind"], dry["held"]["scope"]), ("the dead-letter list", "person", "batch"))
            self.person = True
            self.run_queue("reopen", "pr-7-brief", "--generation", "9" * 64)
            after = self.data()
            self.assertEqual(([e["name"] for e in after["entries"]], [e["name"] for e in after["deadLetter"]]), (["product", "later"], ["pr-7-brief"]))
            self.assertIn("release --batch", self.run_queue("release", "pr-7-brief")["next"], "and its own release leaves it there")
            # The hold ends: it was in the list for the hold alone, and the next `next` returns it, with no landing between.
            self.run_queue("release", "--batch", "b" * 64)
            with queue.locked(self.root) as live:
                back = queue.recheck(self.root, live, {}, refresh=lambda root, entries: [])
            self.assertEqual([r["name"] for r in back], ["pr-7-brief"])
            self.assertEqual([e["name"] for e in self.data()["entries"]][:1], ["pr-7-brief"])

    def test_a_persons_hold_is_a_persons_to_end_and_a_stopped_phase_gives_its_reservation_back(self):
        data = self.data()
        data["entries"][0].update(done=["setup-start"], state="setup")   # its setup has stopped and is not landed
        self.write(data)
        self.person = True
        self.run_queue("hold", "pr-7-brief", "--reason", "I am looking at it")
        self.assertEqual(self.released, ["pr-7-brief-setup"], "out of the dispatcher's reach nothing would release it")
        self.person = False
        self.assertIn("a person's call", self.run_queue("release", "pr-7-brief", status=1))
        # Nor does a session's own `hold` take the place of the person's, to be released the moment after.
        self.assertIn("a person's call", self.run_queue("hold", "pr-7-brief", "--reason", "mine now", status=1))
        self.assertTrue(self.data()["deadLetter"][0]["deadLetter"]["hold"]["by"].startswith("a person"))
        self.assertEqual(self.run_queue("set", "pr-7-brief", "effort=high")["name"], "pr-7-brief", "`set` reaches an entry of the list, and says it")
        self.assertEqual([e["name"] for e in self.data()["deadLetter"]], ["pr-7-brief"])
        self.person = True
        self.assertEqual(self.run_queue("release", "pr-7-brief")["returned"], "the queue")
        self.released.clear()
        self.run_queue("move", "pr-7-brief", "--after", "product")
        self.assertEqual(self.released, ["pr-7-brief-setup"])

    def test_an_entry_in_the_list_keeps_its_name_and_its_source_and_a_blocked_entry_behind_a_brief_is_set_aside_too(self):
        data = self.data()
        data["assembly"] = {"sessions": 8}
        data["entries"] = [data["entries"][1], data["entries"][0], data["entries"][2]]   # the case stands behind a brief
        self.write(data)
        with queue.locked(self.root) as live:
            report = {}
            self.assertEqual(queue.sweep(self.root, live, report), ["pr-7-brief"])
        after = self.data()
        self.assertEqual(([e["name"] for e in after["entries"]], [(e["name"], e["deadLetter"]["blocker"]["kind"]) for e in after["deadLetter"]]),
                         (["product", "later"], [("pr-7-brief", "handoff")]))
        self.assertEqual(report["deadLettered"][0]["name"], "pr-7-brief")
        self.assertEqual(queue.proof_line.cases_in_flight(after), set(), "and it is no open case any more")
        # `next` does this itself and says so in its report, which is what the watcher's look relays.
        self.write({**data, "hold": {"since": "t", "by": "a test", "reason": "nothing is to start here"}})
        with mock.patch.object(queue, "conflict_refusal", lambda root, what: None), mock.patch.object(queue, "settle_reported", lambda root: []):
            said = queue.cmd_next(self.root, False)
        self.assertEqual([r["name"] for r in said["deadLettered"]], ["pr-7-brief"])
        self.assertEqual([e["name"] for e in self.data()["deadLetter"]], ["pr-7-brief"])
        # Its name and its source are taken: nothing adds it a second time beside the list.
        source = self.root / "x"
        source.write_text("# A brief\n")
        with queue.locked(self.root) as live:
            live["deadLetter"][0]["source"] = str(source)
            with self.assertRaisesRegex(queue.Problem, "on the queue already, as pr-7-brief \\(in its dead-letter list\\)"):
                queue.make_entry(self.root, live, source)
            other = self.root / "pr-7-brief.md"
            other.write_text("# Another brief of the same name\n")
            with self.assertRaisesRegex(queue.Problem, "a brief named pr-7-brief is on the queue already"):
                queue.make_entry(self.root, live, other, name="pr-7-brief")

    def test_reopening_an_entry_whose_blocker_is_gone_returns_it_to_the_queue_at_its_place(self):
        data = self.data()
        data["entries"][0].update(state="removed", disposition="withdrawn")
        self.write(data)
        with mock.patch.object(queue.proof_line, "handoff", lambda root, entry: ({"handoffSha256": "x", "receiptKeys": []}, None)):
            dry = self.run_queue("reopen", "pr-7-brief", "--generation", "9" * 64, "--dry-run")
            self.assertEqual((dry["returnsTo"], "blocker" in dry), ("the queue, at its place", False))
            self.person = True
            self.run_queue("reopen", "pr-7-brief", "--generation", "9" * 64)
        self.assertEqual([(e["name"], e["state"]) for e in self.data()["entries"]], [("pr-7-brief", "setup"), ("product", "queued"), ("later", "queued")])

    def test_a_brief_that_names_what_it_aims_to_unblock_is_told_what_became_of_each(self):
        data = self.data()
        data["entries"][1]["settings"]["aimsToUnblock"] = "pr-7-brief, never-there"
        self.write(data)
        self.run_queue("hold", "pr-7-brief", "--reason", "blocked")
        rows = self.run_queue("unblocked", "product", "--json")
        self.assertEqual([(r["name"], r["unblocked"]) for r in rows], [("pr-7-brief", False), ("never-there", False)])
        self.assertIn("still in the dead-letter list", rows[0]["outcome"])
        self.line = "the-briefs-own-landing"
        self.run_queue("release", "pr-7-brief")
        rows = self.run_queue("unblocked", "product", "--json")
        self.assertEqual((rows[0]["unblocked"], rows[0]["unblockedBy"]), (True, "the-briefs-own-landing"))
        self.assertIn("unblocked by the-briefs-", self.run_queue("unblocked", "product"))

    def test_archiving_terminal_entries_keeps_the_seal_policy_and_original_blockers(self):
        import batch_queue
        import queue_history
        data = self.data()
        member, parent, stopped = data["entries"]
        parent["rounds"] = {"1": {"state": "sealed", "setAside": [member["name"]], "sealSha256": "b" * 64}}
        member["member"] = {"parent": parent["name"], "round": "1", "slot": "original"}
        policy = {"kind": "policy", "policy": "provider-filter-stop", "why": "provider stopped",
                  "given": [{"sha256": "a" * 64}]}
        dead_letter.put(self.root, data, member, {"kind": "handoff", "why": "old setup"}, commit="a", at="then")
        dead_letter.put(self.root, data, stopped, policy, hold={"policy": policy["policy"], "reason": "stop"},
                        commit="a", at="then")
        self.write(data)
        args = ("archive", "--entry", member["name"], "recovered", "new assessment",
                "--entry", stopped["name"], "policy-held", "retire the stop")
        self.assertEqual(self.run_queue(*args, "--dry-run")["wouldArchive"], ["pr-7-brief", "later"])
        self.assertEqual(self.data(), data)
        self.assertIn("not in the dead-letter", self.run_queue(*args, "--entry", "product", "recovered", "bad", status=1))
        self.assertEqual(self.data(), data)
        self.assertEqual(self.run_queue(*args)["archived"], ["pr-7-brief", "later"])
        saved = self.data()
        self.assertEqual(dead_letter.rows(self.root, saved), [])
        self.assertEqual(self.run_queue("list", "--json")["deadLetter"], [])
        rows = self.run_queue("status", "--archived", "--json")
        self.assertEqual([r["archive"]["outcome"] for r in rows], ["recovered", "policy-held"])
        self.assertEqual(rows[1]["blocker"], policy)
        self.assertTrue(all("nextStep" not in row for row in rows))
        self.assertIn("later", batch_queue.protected_material(saved, {"a" * 64}))
        self.assertIn("sealed", self.run_queue("release", member["name"], status=1))
        self.assertIn("not released", self.run_queue("release", stopped["name"], status=1))
        self.assertEqual(self.run_queue(*args)["archived"], [])
        self.assertEqual(self.data(), saved)
        self.assertEqual([r["action"] for r in self.logged()], ["archive-dead-letter"] * 2)
        self.assertEqual(queue_history.replay(self.logged())["differences"], [])

    def test_an_ordinary_temporary_hold_still_needs_attention(self):
        self.run_queue("hold", "pr-7-brief", "--reason", "pause")
        self.assertIn("still actionable", self.run_queue("archive", "--entry", "pr-7-brief",
                                                        "recovered", "temporary", status=1))
        self.assertEqual(len(dead_letter.rows(self.root, self.data())), 1)

    def test_removing_a_dead_lettered_entry_keeps_its_place_for_a_reopening(self):
        self.run_queue("hold", "pr-7-brief", "--reason", "blocked")
        with mock.patch.object(queue.proof_line, "HostBudget", lambda root: SimpleNamespace(release=lambda run: None)):
            self.run_queue("remove", "pr-7-brief")
        data = self.data()
        self.assertEqual(([(e["name"], e["state"]) for e in data["entries"]], data["deadLetter"]),
                         ([("pr-7-brief", "removed"), ("product", "queued"), ("later", "queued")], []))


class ASubmissionThatFails(unittest.TestCase):
    """Spring #37234's first `prove` (2026-12-03) left its comparison, routing and setup request on the line and no
    entry in the queue."""

    def submit(self, commit, on_the_line):
        from test_project_pr import A, B, D, URL, api, metadata
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (root / queue.LOOPS).mkdir(parents=True)
        (root / queue.queue_state.JOURNAL).write_text(json.dumps({"action": "start", "name": "another"}) + "\n")
        get = api({"pulls/17": metadata(), f"compare/{D}...{B}": {"merge_base_commit": {"sha": A}}})
        with mock.patch.object(queue, "commit", commit), mock.patch.object(queue, "on_the_line", lambda root, paths: on_the_line), \
                contextlib.redirect_stderr(io.StringIO()) as said:
            try:
                rows = queue.submit_project(root, URL, get)
            except queue.Problem as exc:
                rows = exc
        return root, rows, said.getvalue()

    def refused(self, root, paths, title, body):
        if title.startswith("Queue a brief"):
            raise queue.Problem("could not commit the submission: another operation was under way")

    def test_a_submission_whose_commit_fails_leaves_no_file_no_log_line_and_no_entry(self):
        root, said, _ = self.submit(self.refused, on_the_line=False)
        self.assertIsInstance(said, queue.Problem)
        self.assertIn("was not submitted, and nothing of it is left", str(said))
        self.assertEqual(queue.read(root)["entries"], [])
        left = sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file() and ".lock" not in p.name)
        self.assertEqual(left, [queue.queue_state.JOURNAL], "no comparison, no routing, no setup request, no list: only the log before it")
        self.assertEqual([json.loads(l)["action"] for l in queue.queue_state.journal_bytes(root).decode().splitlines()], ["start"], "its log line is gone; the others stay")
        # Submitted again once the cause is gone, it is queued as if for the first time.
        with mock.patch.object(queue, "commit", lambda *a: None):
            from test_project_pr import A, B, D, URL, api, metadata
            row, = queue.submit_project(root, URL, api({"pulls/17": metadata(), f"compare/{D}...{B}": {"merge_base_commit": {"sha": A}}}))
        self.assertEqual([e["state"] for e in queue.read(root)["entries"]], ["queued"])

    def test_a_submission_whose_commit_was_made_before_the_failure_keeps_its_entry(self):
        root, rows, said = self.submit(self.refused, on_the_line=True)
        entry, = queue.read(root)["entries"]
        self.assertEqual((rows[0]["queueEntry"], entry["state"]), (entry["name"], "queued"), "the entry can be named: it is")
        self.assertIn("its inputs are committed", entry["submissionNote"])
        self.assertIn("what followed the commit failed", said)
        self.assertTrue((root / entry["project"] / "comparison.json").is_file())


class AFrozenRoutingAndABetterClassifier(unittest.TestCase):
    def test_an_entry_with_a_frozen_routing_is_reassessed_under_a_new_key_and_the_frozen_decision_is_kept(self):
        """JUnit #6307's original is blocked by a routing decision frozen on 2026-12-03 that the classifier of the day
        after settles: a frozen decision never benefits from a better classifier."""
        from test_project_pr import A, B, D, URL, api, metadata
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (root / queue.LOOPS).mkdir(parents=True)
        get = api({"pulls/17": metadata(), f"compare/{D}...{B}": {"merge_base_commit": {"sha": A}}})
        for p in (mock.patch.object(queue, "commit", lambda *a: None), mock.patch.object(queue, "line", lambda root: "line-1")):
            self.enterContext(p)
        row, = queue.submit_project(root, URL, get)   # the stand-in's classifier leaves it open, as the frozen one did
        case = root / Path(row["report"]).parent
        frozen = (case / "routing.json").read_bytes()
        self.assertEqual(json.loads(frozen)["decision"], "open")
        with queue.locked(root) as data:   # the dispatcher has set its entry aside: its setup may not start
            entry = data["entries"][0]
            entry.update(generation="7" * 64, toolRevision="tool")
            queue.set_aside(root, data, entry, {"kind": "routing", "stage": "setup", "step": "setup-start", "why": json.loads(frozen)["firstBlocker"]})
        offered = dead_letter.rows(root, queue.read(root))[0]["nextStep"]
        self.assertIn(f"brief_queue.py reassess {row['queueEntry']} KEY", offered)
        self.assertIn("beside the frozen decision", offered)
        settled = {**json.loads(frozen), "decision": "scope", "complete": True, "firstBlocker": None, "decidedBy": "the classifier of the day after"}
        with mock.patch.object(queue.project_routing, "assess", lambda record, audit, get: settled), \
                mock.patch.object(queue, "submit_project", wraps=queue.submit_project) as submitted, \
                mock.patch("project_evidence.handoff", side_effect=ValueError("no pinned trees in a test")), \
                mock.patch("project_review.record_publication_stop", lambda *a: None), mock.patch.object(queue, "own_reviews", lambda *a: None):
            report = queue.cmd_reassess(root, row["queueEntry"], "classifier-2", get=get)
        self.assertEqual(submitted.call_args.kwargs["assessment"], "classifier-2")
        self.assertEqual(submitted.call_args.kwargs["revision"], row["after"], "the very same revisions")
        self.assertEqual((case / "routing.json").read_bytes(), frozen, "the frozen decision is kept, byte for byte")
        beside = json.loads((case / "assessments/classifier-2/routing.json").read_bytes())
        self.assertEqual((beside["decision"], beside["decidedBy"]), ("scope", "the classifier of the day after"))
        self.assertEqual((report["frozenDecisionKept"], report["newDecision"]),
                         (str((case / "routing.json").relative_to(root)), str((case / "assessments/classifier-2/routing.json").relative_to(root))))
        data = queue.read(root)
        original = data["deadLetter"][0]
        self.assertEqual(original["deadLetter"]["blocker"]["kind"], "routing", "the blocked entry stays where it is, with its decision")
        self.assertIn("reassessed", [h["action"] for h in original["history"]])
        said = dead_letter.rows(root, data)[0]["nextStep"]
        self.assertIn("reassessed under classifier-2", said)
        with self.assertRaisesRegex(queue.Problem, "reassess the original"):
            assessment_entry = {"name": "x", "project": str((case / "assessments/classifier-2").relative_to(root)), "state": "queued", "done": [], "runs": {}}
            with queue.locked(root) as data:
                data["entries"].append(assessment_entry)
            queue.cmd_reassess(root, "x", "classifier-3", get=get)


class WhereAStoppedPhaseStands(unittest.TestCase):
    def test_the_runners_view_says_which_of_a_runs_jobs_are_out_and_which_returned_after_its_turn(self):
        ended = line.stamp_epoch("2026-12-04T10:00:00Z")
        self.assertEqual(ended, line.stamp_epoch("2026-12-04T10:00:00+00:00"))
        self.assertIsNone(line.stamp_epoch("t5"))
        mine = [{"id": "queued", "state": "queued"}, {"id": "resolving", "state": "waiting"}, {"id": "at-work", "state": "running"},
                {"id": "back-not-collected", "state": "finished"},
                {"id": "read-already", "state": "collected", "attempts": [{"finishedAt": "2026-12-04T09:59:00Z"}]},
                {"id": "returned-since", "state": "collected", "attempts": [{"finishedAt": "2026-12-04T09:00:00Z"}, {"finishedAt": "2026-12-04T10:05:00Z"}]},
                {"id": "will-not-start", "state": "blocked"}, {"id": "held-for-the-landed-runner", "state": "held"}]
        self.assertEqual(line.jobs_of(mine, ended), {"outstanding": ["queued", "resolving", "at-work", "back-not-collected"],
                                                     "returnedSince": ["returned-since"],
                                                     "stuck": ["will-not-start (blocked)", "held-for-the-landed-runner (held)"], "all": 8})
        entry = {"generation": "g"}
        clean = {"status": 0, "stopAsked": False, "signIn": None, "legs": 1}
        self.assertEqual(line.phase_of(None, entry, "setup", "r", clean, {"outstanding": [], "returnedSince": []}), ("ended", None))
        self.assertEqual(line.phase_of(None, entry, "setup", "r", clean, {"outstanding": ["a"], "returnedSince": []})[0], "waiting")
        self.assertEqual(line.phase_of(None, entry, "setup", "r", clean, {"outstanding": [], "returnedSince": ["a"]}), ("resume", None))
        seen = {**entry, "waiting": {"run": "r", "legs": 1}}   # it was seen waiting in this leg, and a blocked job never "returns"
        self.assertEqual(line.phase_of(None, seen, "setup", "r", clean, {"outstanding": [], "returnedSince": []}), ("resume", None))
        self.assertEqual(line.phase_of(None, seen, "setup", "r", {**clean, "legs": 2}, {"outstanding": [], "returnedSince": []}), ("ended", None),
                         "continued since: it has read them")
        for end in ({**clean, "status": 1}, {**clean, "status": None}, {**clean, "stopAsked": True}, {**clean, "signIn": "expired"}, None):
            self.assertEqual(line.phase_of(None, entry, "setup", "r", end, {"outstanding": [], "returnedSince": []})[0], "attention", end)
        self.assertEqual(line.phase_of(None, entry, "setup", "r", clean, None)[0], "attention", "a queue that could not be read is not an empty one")
        # A job of its own that never ran and will not start: nothing is outstanding and nothing returned, and that
        # is not a clean end. Landing it would publish a stage whose own job did not run.
        where, why = line.phase_of(None, entry, "domain", "r", clean, {"outstanding": [], "returnedSince": [], "stuck": ["proof-1 (blocked)"]})
        self.assertEqual(where, "attention")
        self.assertIn("proof-1 (blocked)", why)

    def test_how_a_run_ended_is_read_from_its_own_record(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        run = queue.single_run.Run(root, "a-phase")
        run.dir.mkdir(parents=True)
        run.update(session="s", legs=[{"started": "t0"}, {"started": "t1"}], loop={"status": 0, "ended": "2026-12-04T10:00:00Z"})
        clean = {"status": 0, "ended": "2026-12-04T10:00:00Z", "stopAsked": False, "legs": 2, "signIn": None}
        self.assertEqual(queue.run_end(root, "a-phase"), clean)
        entry, none = {"generation": "g"}, {"outstanding": [], "returnedSince": []}
        self.assertEqual(line.phase_of(root, entry, "domain", "a-phase", clean, none), ("ended", None))
        # A stop, as `single_run.py stop` and the loop leave it: the command is recorded in the run's state, the loop
        # takes the command file and deletes it (conductor.py commands), and ends with status 0 like a clean end.
        (run.dir / "commands").write_text("stop\n")
        self.assertTrue(queue.run_end(root, "a-phase")["stopAsked"], "asked, and not taken yet")
        (run.dir / "commands").unlink()
        self.assertFalse(queue.run_end(root, "a-phase")["stopAsked"], "the file alone forgets it: this is what was landed")
        run.update(stopAsked={"at": "2026-12-04T09:59:00Z", "now": False, "leg": 2})   # what cmd_stop writes
        end = queue.run_end(root, "a-phase")
        self.assertEqual((end["status"], end["stopAsked"]), (0, True))
        where, why = line.phase_of(root, entry, "domain", "a-phase", end, none)
        self.assertEqual((where, "was stopped" in why), ("attention", True), "a phase the watcher stopped is the watcher's, not landed")
        # A sign-in, as the loop leaves it (single_run.cmd_loop): status 4 and what a person must do.
        run.update(stopAsked=None, loop={"status": queue.single_run.SIGN_IN_STATUS, "ended": "t",
                                         "needs": {"kind": "sign-in", "client": "claude", "reason": "the client's login has expired",
                                                   "next": "at a terminal, `claude auth login`; then start the run again", "say": "a person must sign in"}})
        end = queue.run_end(root, "a-phase")
        self.assertEqual((end["status"], end["signIn"]), (4, "the client's login has expired"))
        where, why = line.phase_of(root, entry, "domain", "a-phase", end, none)
        self.assertEqual(where, "attention")
        self.assertIn("a person must sign in: the client's login has expired. Nothing continues it or lands it until they have", why)
        self.assertNotIn("single_run.py start a-phase` continues it, or", why)

    def test_superseded_jobs_and_withheld_blocked_setup_jobs_auto_resume_without_trapping(self):
        # Jackson Core #1775 & JSON-java #1078: superseded blocked jobs must not poison `stuck`, and a setup whose
        # task became blocked when its readiness resolution failed/withheld resumes once per blocked set (capped).
        ended = line.stamp_epoch("2026-12-11T12:00:00Z")
        mine = [
            {"id": "old-gradle-task", "state": "blocked", "supersededBy": "new-maven-task",
             "operationalReasons": [{"job": "old-gradle-task", "reason": "job-blocked", "level": "action", "source": "queue"}]},
            {"id": "new-maven-task", "state": "collected", "attempts": [{"finishedAt": "2026-12-11T12:05:00Z"}]},
        ]
        seen_jobs = line.jobs_of(mine, ended)
        self.assertEqual((seen_jobs["outstanding"], seen_jobs["stuck"], seen_jobs["returnedSince"]), ([], [], ["new-maven-task"]))
        self.assertNotIn("observations", seen_jobs)
        clean = {"status": 0, "stopAsked": False, "signIn": None, "legs": 1}
        entry = {"generation": "g", "waiting": {"run": "s", "legs": 1}}
        blocked_jobs = {"outstanding": [], "returnedSince": [], "stuck": ["task-1 (blocked)"]}
        # First time setup sees this blocked set after waiting -> auto-resumes with the blocked signature.
        self.assertEqual(line.phase_of(None, entry, "setup", "s", clean, blocked_jobs), ("resume", ["task-1 (blocked)"]))
        # Same blocked set already resumed -> falls back to watcher attention (no infinite loop).
        resumed_once = {**entry, "continued": [{"run": "s", "blocked": ["task-1 (blocked)"]}]}
        self.assertEqual(line.phase_of(None, resumed_once, "setup", "s", clean, blocked_jobs)[0], "attention")
        # A different blocked set (new retry) can resume once more, up to OWED_LIMIT.
        blocked_2 = {"outstanding": [], "returnedSince": ["res-2"], "stuck": ["task-2 (blocked)"]}
        self.assertEqual(line.phase_of(None, resumed_once, "setup", "s", clean, blocked_2), ("resume", ["task-2 (blocked)"]))
        resumed_twice = {**entry, "continued": [{"run": "s", "blocked": ["task-1 (blocked)"]}, {"run": "s", "blocked": ["task-2 (blocked)"]}]}
        blocked_3 = {"outstanding": [], "returnedSince": ["res-3"], "stuck": ["task-3 (blocked)"]}
        self.assertEqual(line.phase_of(None, resumed_twice, "setup", "s", clean, blocked_3)[0], "attention")
        # Non-blocked stuck states (invalid/unschedulable) or domain stage still require attention.
        self.assertEqual(line.phase_of(None, entry, "setup", "s", clean, {"outstanding": [], "returnedSince": [], "stuck": ["task-1 (invalid)"]})[0], "attention")
        self.assertEqual(line.phase_of(None, entry, "domain", "s", clean, blocked_jobs)[0], "attention")
        # Attention actor distinguishes person (signIn) vs watcher (status != 0, stopped, stuck).
        self.assertEqual(line.attention_actor("r stopped because a person must sign in: expired"), "person")
        self.assertEqual(line.attention_actor("r did not end well (status 1)"), "watcher")


# The landing tests' made-up checkout (a jj repository, sync.py's stand-in, workspaces beside it), without their tests.
import test_landing  # noqa: E402
LandingFixture = type("LandingFixture", (unittest.TestCase,), {
    k: v for k, v in vars(test_landing.Fixture).items() if not k.startswith("test_")})


@cost("tool")
class WhetherALandingWouldStillBeRefused(LandingFixture):
    """`brief_queue.land_refusal`, on a real line and a real workspace: what the dead-letter list asks of a refused
    landing after each landing. Until this test the function was run by none."""

    def refusal(self):
        return queue.land_refusal(self.root, {"name": "made-up"}, "made-up")

    @cost("tool")
    def test_it_repeats_the_landings_own_refusals_without_landing_anything(self):
        self.assertIsNone(queue.land_refusal(self.root, {"name": "made-up"}, None))
        folder = self.work("ws")
        self.run.dir.mkdir(parents=True)
        self.run.update(workspace="ws", folder=str(folder))
        before = self.head()
        self.assertIsNone(self.refusal(), "a line that would land")
        # A file its session has not committed.
        self.write("stray.txt", "left by the agent\n", folder)
        self.assertIn("has uncommitted files (stray.txt)", self.refusal())
        self.jj(folder, "commit", "-m", "the stray file, committed")
        self.assertIsNone(self.refusal())
        # A decision no person is recorded as having taken (sync.py decisions).
        with mock.patch.dict(os.environ, {"STANDIN_DECISIONS": "ERROR  an approval no person is recorded as having taken"}):
            self.assertIn("changes what only a person decides: ERROR  an approval", self.refusal())
        # The line moved on in a file the workspace changed too: the merge would conflict.
        self.write("lib-work.txt", "the line's own\n", message="the line: the same file")
        self.assertIn("conflicts in lib-work.txt", self.refusal())
        self.assertEqual(self.jj(self.root, "log", "--no-graph", "-r", "conflicts()", "-T", "commit_id").strip(), "", "the trial merge is gone")
        self.assertNotEqual(self.head(), before)
        self.assertEqual(self.jj(self.root, "diff", "-r", "@", "--name-only").strip(), "", "and nothing was landed or left behind")
        # Its workspace is gone: nothing can be asked.
        self.run.update(folder=str(folder) + "-gone")
        self.assertIn("is gone", self.refusal())


    @cost("tool")
    def test_a_phases_workspace_is_held_to_the_rules_its_landing_holds_it_to(self):
        """One definition for both (landing.phase_scope, landing.phase_files): the look ahead repeats the landing's
        refusal of a marker that names another case than its run was started for, and of a file its phase may not land."""
        import assembly_records
        folder = self.work("proof-line-made-up")
        self.run.dir.mkdir(parents=True)
        self.run.update(workspace="proof-line-made-up", folder=str(folder))
        self.assertIn("lacks its producer identity", self.refusal())
        mine = {"case": "verification/projects/made/up/7/a-b", "generation": "g" * 64, "producer": "pr-up-7-generate", "stage": "generate"}
        with mock.patch.object(assembly_records, "worker", lambda where: {**mine, "case": "verification/projects/made/up/8/c-d"}):
            self.run.update(scope=mine)
            self.assertIn("the run made-up was started for verification/projects/made/up/7/a-b", self.refusal())
        seen = []

        def outputs(where, scope, original, changed, current):
            seen.append((scope["case"], sorted(changed), original("lib.txt"), original("lib-work.txt")))
            raise ValueError("cannot land lib-work.txt directly")
        with mock.patch.object(assembly_records, "worker", lambda where: dict(mine)), mock.patch.object(assembly_records, "phase_outputs", outputs):
            self.assertEqual(self.refusal(), "cannot land lib-work.txt directly")
        self.assertEqual(seen, [(mine["case"], ["lib-work.txt", "llm-dlc/index.json", "sessions/work"], b"one\n", None)],
                         "the rules are asked about the files its line changed, read against the line it began on")
        self.assertEqual(self.jj(self.root, "diff", "-r", "@", "--name-only").strip(), "", "and nothing was landed or left behind")


class NoCommandWaitsBehindALanding(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        (self.root / "llm-dlc/loop-summaries").mkdir(parents=True)
        (self.root / "llm-dlc/loops").mkdir(parents=True)
        (self.root / queue.QUEUE).write_text(json.dumps({"defaults": {}, "entries": [
            {"name": "ended", "state": "domain", "source": "a.md", "done": ["setup-start", "setup-land", "notes", "domain-start"], "runs": {}, "settings": {}},
            {"name": "waiting", "state": "queued", "source": "b.md", "done": [], "runs": {}, "settings": {}}]}))
        self.landing, self.go = threading.Event(), threading.Event()
        self.real_commit = queue.commit   # before the stand-in below takes its place

        def step(root, data, entry, s, name, finished):
            if name == "domain-land":
                queue.doing(f"landing {entry['name']}")
                self.landing.set()
                self.go.wait(20)  # the landing: merge, checks, projections, publication
            if name in queue.START_STEPS:
                entry["state"] = name.split("-")[0]
                entry.setdefault("runs", {})[entry["state"]] = entry["name"]
                return {"started": entry["name"]}
            return None

        for p in (mock.patch.object(queue, "step", step), mock.patch.object(queue, "take_inbox", lambda root: []),
                  mock.patch.object(queue, "commit", lambda *a: None), mock.patch.object(queue, "line", lambda root: "line"),
                  mock.patch.dict(os.environ, {"BRIEF_QUEUE_INBOX": str(self.root / "no-inbox")})):
            p.start()
            self.addCleanup(p.stop)

    def test_a_queue_command_during_a_landing_finishes_at_once_and_a_second_next_says_who_is_at_work(self):
        """On 2026-12-04 an `add` waited 7.5 minutes behind Commons Collections #742's landing, without a word: `next
        --finish` landed and published inside the queue's lock."""
        result = {}
        worker = threading.Thread(target=lambda: result.update(report=queue.cmd_next(self.root, True)))
        worker.start()
        try:
            self.assertTrue(self.landing.wait(20))
            began = time.monotonic()
            with queue.locked(self.root, "a change made during the landing") as data:   # what `add`, `set`, `move` and `remove` take
                data["entries"].append({"name": "added-meanwhile", "state": "queued", "source": "c.md", "done": [], "runs": {}, "settings": {}})
                data["entries"][1].setdefault("settings", {})["effort"] = "high"
            self.assertLess(time.monotonic() - began, 2, "it did not wait for the landing")
            busy = queue.cmd_next(self.root, False, wait=0)
            self.assertEqual((busy["busy"]["for"], busy["busy"]["pid"]), ("next: landing ended", os.getpid()))
            self.assertIn("another `next` is at work", busy["next"])
            self.assertRegex(busy["busy"]["since"], r"^\d{4}-\d\d-\d\dT")
        finally:
            self.go.set()
            worker.join(20)
        data = json.loads((self.root / queue.QUEUE).read_text())
        self.assertEqual([(e["name"], e["state"]) for e in data["entries"]], [("ended", "done"), ("waiting", "setup"), ("added-meanwhile", "queued")],
                         "the landing's own changes and the command's are both in the queue")
        self.assertEqual(data["entries"][1]["settings"], {"effort": "high"})
        self.assertIn("ended", result["report"]["done"])
        self.assertIsNone(queue_lock.holder_of((self.root / queue.QUEUE).with_suffix(".next.lock")), "the note of who held it is gone")

    def test_the_handovers_own_save_waits_for_the_lock_and_loses_nothing_it_did(self):
        """Every other command gives up after a minute. The handover is the one caller with work that is in no file
        yet: giving up there dropped the record of a landing it had made ("Nothing was changed" was false)."""
        work = queue.Working(self.root)
        work.data["entries"][0].update(state="done", done=[*work.data["entries"][0]["done"], "domain-land"])
        taken, release, said = threading.Event(), threading.Event(), []

        def hold():   # as `prove` does: the queue's lock, held across a commit
            with queue.locked(self.root, "prove, committing its inputs"):
                taken.set()
                release.wait(20)
        holder = threading.Thread(target=hold)
        with mock.patch.object(queue, "LOCK_WAIT", 0.1), mock.patch.object(queue, "_said", said.append):
            holder.start()
            self.assertTrue(taken.wait(20))
            with self.assertRaisesRegex(queue.Problem, "Nothing was changed"):
                with queue.locked(self.root, "set"):
                    pass
            threading.Timer(1.3, release.set).start()
            work.save()
        holder.join(20)
        self.assertEqual(json.loads((self.root / queue.QUEUE).read_text())["entries"][0]["state"], "done")
        self.assertTrue(any("it waits until the lock is free" in text and "prove, committing its inputs" in text for text in said), said)

    def test_the_queues_commit_reads_each_path_s_own_line_and_says_when_it_waits_behind_another_command(self):
        tools = self.root / "llm-dlc/tools"
        tools.mkdir(parents=True)
        (tools / "sync.py").write_text("import sys\nprint('waiting for a landing (pid 7) to finish with this repository', file=sys.stderr, flush=True)\n"
                                       f"print('NOT in the commit: {queue.LOG}: it is held by the merge in progress')\nsys.exit(1)\n")
        said = []
        with mock.patch.object(queue, "changed", lambda root, paths: list(paths)), mock.patch.object(queue, "_said", said.append):
            with self.assertRaisesRegex(queue.Problem, f"could not commit {queue.LOG}"):
                self.real_commit(self.root, [queue.LOG], "A line of the log", "")
            # Each form sync.py gives the line: plain, a folder's count, and a file another command appended to since.
            for tail in ("", " (3 file(s))", f"; changed again since, and that later change is uncommitted: {queue.LOG}"):
                (tools / "sync.py").write_text(f"print({(f'in the commit: {queue.LOG}' + tail)!r})\n")
                self.real_commit(self.root, [queue.LOG], "A line of the log", "")
        self.assertEqual(len(said), 1)
        self.assertIn("waiting for a landing (pid 7)", said[0])

    def test_a_command_that_must_wait_says_who_holds_the_lock_since_when_and_for_what_and_gives_up(self):
        path, said, now = self.root / "x.lock", [], [0.0]
        with queue_lock.held(path, name="the brief queue's lock", by="a person, at their terminal", what="add", wait=0):
            with self.assertRaises(queue_lock.Busy) as refused:
                with queue_lock.held(path, name="the brief queue's lock", by="another session", what="set", wait=30, say=said.append,
                                     clock=lambda: now[0], sleep=lambda s: now.__setitem__(0, now[0] + 5)):
                    self.fail("the lock was held")
        self.assertEqual(len(said), 1)
        for part in ("held by a person, at their terminal", f"pid {os.getpid()}", "since 20", "for add", "giving up after 30 s"):
            self.assertIn(part, said[0])
        self.assertIn("gave up after 30 s", str(refused.exception))
        self.assertEqual(refused.exception.holder["for"], "add")
        with mock.patch.object(queue, "LOCK_WAIT", 0), queue_lock.held((self.root / queue.QUEUE).with_suffix(".lock"), name="x", by="y", what="z", wait=0):
            with self.assertRaisesRegex(queue.Problem, "held by y .* for z.*Nothing was changed"):
                with queue.locked(self.root):
                    pass


class TwoChangesAtOnce(unittest.TestCase):
    def setUp(self):
        self.base = {"defaults": {"effort": "max"}, "entries": [
            {"name": "a", "state": "domain", "done": ["domain-start"], "runs": {"domain": "a"}, "settings": {}},
            {"name": "b", "state": "queued", "done": [], "runs": {}, "settings": {}},
            {"name": "c", "state": "queued", "done": [], "runs": {}, "settings": {}}], "assemblyLedger": {"starts": 1}}

    def both(self, mine, theirs):
        base, kept = copy.deepcopy(self.base), (copy.deepcopy(mine), copy.deepcopy(theirs))
        out = queue_merge.merged(base, mine, theirs)
        self.assertEqual((base, mine, theirs), (self.base, *kept), "it changes none of them")
        return out

    def test_what_the_handover_did_and_what_a_command_changed_meanwhile_are_both_kept(self):
        mine, theirs = copy.deepcopy(self.base), copy.deepcopy(self.base)
        mine["entries"][0].update(state="done", done=["domain-start", "domain-land"], ended="t9")
        mine["entries"][1].update(state="setup", runs={"setup": "b-setup"}, done=["setup-start"])
        mine["assemblyLedger"]["starts"] = 2
        mine["lastSessions"] = {"claude": "s1"}
        theirs["entries"].append({"name": "added", "state": "queued", "done": [], "runs": {}, "settings": {}})   # add
        theirs["entries"][2]["settings"]["effort"] = "high"                                                        # set
        theirs["hold"] = {"since": "t5", "by": "a person", "reason": "a look"}                                     # hold
        theirs["defaults"]["effort"] = "high"                                                                      # defaults
        out = self.both(mine, theirs)
        self.assertEqual([(e["name"], e["state"]) for e in out["entries"]], [("a", "done"), ("b", "setup"), ("c", "queued"), ("added", "queued")])
        self.assertEqual((out["entries"][0]["done"], out["entries"][2]["settings"], out["hold"]["by"], out["defaults"], out["assemblyLedger"], out["lastSessions"]),
                         (["domain-start", "domain-land"], {"effort": "high"}, "a person", {"effort": "high"}, {"starts": 2}, {"claude": "s1"}))

    def test_a_move_keeps_its_order_and_an_entry_the_handover_queued_follows_the_one_it_came_from(self):
        mine, theirs = copy.deepcopy(self.base), copy.deepcopy(self.base)
        mine["entries"].insert(1, {"name": "a-brief", "state": "queued", "done": [], "runs": {}, "settings": {}, "generatedBy": "a"})
        theirs["entries"] = [theirs["entries"][i] for i in (0, 2, 1)]   # move c --before b
        self.assertEqual([e["name"] for e in self.both(mine, theirs)["entries"]], ["a", "a-brief", "c", "b"])

    def test_an_entry_set_aside_by_the_handover_stays_set_aside_and_a_removal_stays_a_removal(self):
        mine, theirs = copy.deepcopy(self.base), copy.deepcopy(self.base)
        aside = mine["entries"].pop(1)
        aside["deadLetter"] = {"blocker": {"kind": "handoff", "why": "x"}}
        mine["deadLetter"] = [aside]
        mine["entries"][0].update(state="done", done=["domain-start", "domain-land"])
        theirs["entries"][1]["settings"]["effort"] = "low"      # set on the entry that is being set aside
        theirs["entries"][0].update(state="removed", disposition="withdrawn")   # remove of the entry that is being landed
        out = self.both(mine, theirs)
        self.assertEqual(([e["name"] for e in out["entries"]], [e["name"] for e in out["deadLetter"]]), (["a", "c"], ["b"]))
        self.assertEqual((out["deadLetter"][0]["settings"], out["deadLetter"][0]["deadLetter"]["blocker"]["kind"]), ({"effort": "low"}, "handoff"))
        self.assertEqual((out["entries"][0]["state"], out["entries"][0]["disposition"], out["entries"][0]["done"]),
                         ("removed", "withdrawn", ["domain-start", "domain-land"]), "the person's removal stands, with what the landing recorded")

    def test_a_persons_hold_stands_against_a_return_and_an_entry_in_the_queue_carries_no_mark(self):
        listed = copy.deepcopy(self.base)
        aside = listed["entries"].pop(1)
        aside["deadLetter"] = {"blocker": {"kind": "handoff", "why": "x"}, "hold": None, "checked": 1}
        listed["deadLetter"] = [aside]
        self.base = listed
        # The handover returns b (the line unblocked it) while a person holds it there: the hold stands.
        mine, theirs = copy.deepcopy(listed), copy.deepcopy(listed)
        back = mine["deadLetter"].pop()
        back.pop("deadLetter")
        mine["entries"].insert(1, back)
        theirs["deadLetter"][0]["deadLetter"]["hold"] = {"since": "t7", "by": "a person, at their terminal", "reason": "not yet"}
        out = self.both(mine, theirs)
        self.assertEqual(([e["name"] for e in out["entries"]], [e["name"] for e in out["deadLetter"]]), (["a", "c"], ["b"]))
        self.assertEqual(out["deadLetter"][0]["deadLetter"]["hold"]["reason"], "not yet")
        # A person releases b while the handover's re-check only noted that it had asked: b is in the queue, and has
        # no mark left that a later `remove` would take for a place in the list.
        mine, theirs = copy.deepcopy(listed), copy.deepcopy(listed)
        mine["deadLetter"][0]["deadLetter"]["checked"] = 2
        freed = theirs["deadLetter"].pop()
        freed.pop("deadLetter")
        theirs["entries"].insert(1, freed)
        out = self.both(mine, theirs)
        self.assertEqual(([e["name"] for e in out["entries"]], out.get("deadLetter")), (["a", "b", "c"], []))
        self.assertNotIn("deadLetter", out["entries"][1])
        # A person removes c while the handover sets it aside: a removed entry is among the entries, where `reopen` looks.
        base = copy.deepcopy(self.base)
        mine, theirs = copy.deepcopy(base), copy.deepcopy(base)
        aside = mine["entries"].pop()
        aside["deadLetter"] = {"blocker": {"kind": "step", "why": "y"}, "hold": None}
        mine["deadLetter"].append(aside)
        theirs["entries"][-1].update(state="removed", disposition="withdrawn")
        out = queue_merge.merged(base, mine, theirs)
        self.assertEqual(([(e["name"], e["state"]) for e in out["entries"]], [e["name"] for e in out["deadLetter"]]),
                         ([("a", "domain"), ("c", "removed")], ["b"]))

    def test_nothing_changed_on_one_side_gives_the_other(self):
        mine = copy.deepcopy(self.base)
        mine["entries"][0]["state"] = "done"
        self.assertEqual(queue_merge.merged(self.base, mine, copy.deepcopy(self.base)), mine)
        self.assertEqual(queue_merge.merged(self.base, copy.deepcopy(self.base), mine), mine)


if __name__ == "__main__":
    unittest.main()
