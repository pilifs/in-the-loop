#!/usr/bin/env python3
"""Tests for landing_timing.py: where a landing attempt spent its time, kept with the run.
Run: python3 llm-dlc/tools/test_landing_timing.py

The clock is made up and moves only when the test says: in the unit tests by hand, and in the landings of the
made-up checkout (test_landing.py's) by a price for each command a landing runs, so that the slow one is known."""
from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import landing
import landing_timing as timing
import run_common
import test_landing as base  # imported whole: its test classes are not collected a second time here

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Clock:
    def __init__(self, t: float = 1000.0):
        self.t = t

    def __call__(self) -> float:
        return self.t


# What each command a landing runs costs on the made-up clock, in seconds: the render is the 942 s seen on
# 2026-12-04, and everything else is small and distinct enough to be told apart in the record.
RENDER, LISTING, DECISIONS, REGENERATE, COMMIT, ADOPT, JJ, GIT = 942.0, 0.25, 2.0, 5.0, 7.0, 3.0, 1.0, 0.5


def price(argv) -> float:
    argv = [str(a) for a in argv]
    if argv[0] == "jj":
        return JJ
    if argv[0] == "git":
        return GIT
    if any(a.endswith("script_inventory.py") for a in argv) and "--write" in argv:
        return RENDER
    if "-c" in argv:
        return LISTING
    if any(a.endswith("sync.py") for a in argv):
        return {"decisions": DECISIONS, "regenerate": REGENERATE, "commit": COMMIT, "adopt-logs": ADOPT}[argv[2]]
    return 0.0


@contextlib.contextmanager
def made_up_time(clock: Clock):
    """The module's clock is CLOCK, and every command run meanwhile moves it by its price, after it ran."""
    real = subprocess.run

    def run(argv, *args, **kwargs):
        done = real(argv, *args, **kwargs)
        clock.t += price(argv)
        return done

    with mock.patch.object(timing, "monotonic", clock), mock.patch.object(timing, "wall", lambda: "2026-12-04T10:00:00Z"), \
            mock.patch.object(subprocess, "run", run):
        yield


def accounted(record: dict) -> tuple[float, float]:
    """The seconds of an attempt's stages under the writer plus what no stage accounts for there, and the same
    outside it: what must equal the two elapsed times."""
    under = sum(s.get("seconds", 0.0) for s in record["stages"] if s["where"] == "writer")
    outside = sum(s.get("seconds", 0.0) for s in record["stages"] if s["where"] != "writer")
    return (under + (record["overhead"]["underWriterSeconds"] or 0.0), outside + record["overhead"]["outsideWriterSeconds"])


class AnAttemptsRecord(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name) / "single-made-up"
        self.clock = Clock()
        self.patches = [mock.patch.object(timing, "monotonic", self.clock), mock.patch.object(timing, "wall", lambda: "2026-12-04T10:00:00Z")]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def spend(self, seconds: float) -> None:
        self.clock.t += seconds

    def test_each_interval_is_counted_once_and_what_no_stage_holds_is_said(self):
        with timing.attempt(self.dir, run="made-up", workspace="ws", phase={"entry": "pr-made-up", "stage": "domain"}) as a:
            with a.stage("commits", "watcher-decisions"):
                self.spend(4)
            self.spend(1)                       # before the writer, in no stage
            a.asks()
            self.spend(30)                      # another landing holds the writer
            a.holds()
            self.spend(2)                       # under the writer, in no stage
            with a.stage("merge", "merge"):
                self.spend(3)
                with timing.stage(timing.WAITS, "sync-lock"):   # inside the merge: the merge's clock stops meanwhile
                    self.spend(8)
                self.spend(5)
            with a.stage("projections", "script-inventory"):
                self.spend(942)
            with a.stage("projections", "trace-files"):
                self.spend(6)
            a.skip("commits", "merge", "the line moved forward: nothing was merged")
            a.note_landed("moved forward")
            a.released()
            with a.stage("publication", "develop-checkpoint"):
                self.spend(11)
        record = a.record
        self.assertEqual((record["outcome"], record["run"], record["workspace"], record["phase"]),
                         ("landed", "made-up", "ws", {"entry": "pr-made-up", "stage": "domain"}))
        self.assertEqual((record["waitingForWriterSeconds"], record["underWriterSeconds"], record["outsideWriterSeconds"]),
                         (30.0, 966.0, 16.0))
        self.assertEqual(self.clock.t - 1000.0, 30.0 + 966.0 + 16.0)  # the three add up to the whole attempt
        kinds = record["byKind"]
        self.assertEqual(kinds["merge"], {"state": "measured", "seconds": 8.0, "stages": {"merge": 8.0}})  # 3 + 5: not the 8 it waited
        self.assertEqual(kinds["waits"]["stages"], {"sync-lock": 8.0})
        self.assertEqual(kinds["projections"], {"state": "measured", "seconds": 948.0, "stages": {"script-inventory": 942.0, "trace-files": 6.0}})
        self.assertEqual(kinds["commits"]["stages"], {"watcher-decisions": 4.0})  # one of its two stages ran
        self.assertEqual(kinds["publication"]["stages"], {"develop-checkpoint": 11.0})
        self.assertEqual(kinds["checks"], {"state": "not measured"})  # it ended, and nothing timed a check: a gap, said as one
        self.assertEqual(record["overhead"], {"underWriterSeconds": 2.0, "outsideWriterSeconds": 1.0})
        self.assertEqual(accounted(record), (966.0, 16.0))
        self.assertEqual(record["slowest"], {"kind": "projections", "name": "script-inventory", "where": "writer", "seconds": 942.0})
        self.assertEqual([s["where"] for s in record["stages"] if s["name"] in ("watcher-decisions", "merge", "develop-checkpoint")],
                         ["before", "writer", "writer", "after"])  # the skipped merge commit is a row of its own
        # It is kept with the run, one line an attempt.
        self.assertEqual(timing.lines(self.dir), [{k: v for k, v in record.items() if k != "file"}])
        self.assertEqual(record["file"], str(self.dir / timing.FILE))

    def test_a_skipped_stage_a_stage_not_reached_and_one_nothing_measured_are_three_things(self):
        with self.assertRaises(run_common.Problem):
            with timing.attempt(self.dir, run="made-up") as a:
                a.asks()
                a.holds()
                a.skip("projections", "test-costs", "not a Proof Workflow phase's workspace")
                with a.stage("checks", "decisions"):
                    self.spend(2.5)
                    raise run_common.Problem("the line is not landed: it changes what only a person decides")
        record = a.record
        self.assertEqual(record["outcome"], "refused")
        self.assertEqual(record["byKind"]["projections"], {"state": "skipped", "why": "not a Proof Workflow phase's workspace"})
        self.assertEqual(record["byKind"]["checks"], {"state": "measured", "seconds": 2.5, "stages": {"decisions": 2.5}})
        for kind in ("merge", "publication", "commits"):
            self.assertEqual(record["byKind"][kind], {"state": "not reached"}, kind)
        self.assertEqual(record["stopped"], {"kind": "checks", "name": "decisions", "where": "writer",
                                             "problem": "the line is not landed: it changes what only a person decides"})
        self.assertEqual([s["state"] for s in record["stages"]], ["skipped", "stopped"])  # its partial time is kept
        self.assertEqual((record["underWriterSeconds"], accounted(record)[0]), (2.5, 2.5))
        # An attempt that ends with a kind never timed and never skipped says "not measured", never 0 seconds.
        with timing.attempt(self.dir, run="made-up") as b:
            b.note_landed("nothing to land: the line already has it")
        self.assertEqual((b.record["outcome"], b.record["byKind"]["merge"], b.record["underWriterSeconds"]),
                         ("nothing-to-land", {"state": "not measured"}, None))

    def test_a_problem_after_the_source_landed_is_an_incomplete_landing_and_an_error_is_no_refusal(self):
        with self.assertRaises(run_common.Problem):
            with timing.attempt(self.dir, run="made-up") as a:
                a.asks()
                a.holds()
                a.note_landed("merged")
                with a.stage("projections", "script-inventory"):
                    self.spend(65)
                    raise run_common.Problem("source landed, the script inventory is still due")
        self.assertEqual((a.record["outcome"], a.record["stopped"]["name"], a.record["byKind"]["projections"]["seconds"]),
                         ("landed-incomplete", "script-inventory", 65.0))
        with self.assertRaises(KeyError):
            with timing.attempt(self.dir, run="made-up") as b:
                with b.stage("merge", "merge"):
                    raise KeyError("a bug, not a refusal")
        self.assertEqual(b.record["outcome"], "failed")
        # A stage whose problem its caller handled stays marked, and the attempt is not called stopped for it.
        with timing.attempt(self.dir, run="made-up") as c:
            with contextlib.suppress(ValueError):
                with c.stage("checks", "optional"):
                    raise ValueError("handled by the caller")
            c.note_landed("merged")
        self.assertEqual((c.record["outcome"], c.record.get("stopped"), c.record["stages"][0]["state"]), ("landed", None, "stopped"))

    def test_a_later_steps_work_is_added_to_the_attempt_it_follows_and_a_set_of_attempts_names_its_slowest_stage(self):
        with timing.attempt(self.dir, run="made-up", phase={"entry": "pr-made-up", "stage": "domain"}) as a:
            a.asks()
            a.holds()
            with a.stage("publication", "adopt-logs"):
                self.spend(3)
            a.note_landed("merged")
        with timing.attempt(self.dir, run="made-up", following=True) as later:   # the checkpoint step, in a later call
            with later.stage("publication", "develop-checkpoint"):
                self.spend(9)
            with later.stage("commits", "review"):
                self.spend(7)
            self.spend(1)
        self.assertEqual((later.id, later.record["continues"], later.record["outcome"]), (a.id, True, "continued"))
        other = Path(self.tmp.name) / "single-other"
        with self.assertRaises(run_common.Problem):
            with timing.attempt(other, run="other") as b:
                b.asks()
                self.spend(40)
                b.holds()
                with b.stage("checks", "phase-outputs"):
                    self.spend(1)
                    raise run_common.Problem("an undeclared output")
        with (self.dir / timing.FILE).open("a") as f:
            f.write('{"schema": "landing-attempt/v1", "attempt": "cut off by a cra')  # no attempt
        folded = timing.read(self.dir)
        self.assertEqual(len(folded), 1)
        one = folded[0]
        self.assertEqual((one["outcome"], one["continued"], one["phase"]["entry"]), ("landed", 1, "pr-made-up"))
        self.assertEqual(one["byKind"]["publication"], {"state": "measured", "seconds": 12.0, "stages": {"adopt-logs": 3.0, "develop-checkpoint": 9.0}})
        self.assertEqual(one["byKind"]["commits"]["stages"], {"review": 7.0})
        self.assertEqual((one["underWriterSeconds"], one["outsideWriterSeconds"], one["overhead"]["outsideWriterSeconds"]), (3.0, 17.0, 1.0))
        self.assertEqual(one["slowest"]["name"], "develop-checkpoint")
        whole = timing.across([*folded, *timing.read(other)])
        self.assertEqual((whole["attempts"], whole["outcomes"]), (2, {"landed": 1, "refused": 1}))
        self.assertEqual(whole["waitingForWriterSeconds"], 40.0)
        self.assertEqual(whole["byKind"]["publication"], {"seconds": 12.0, "measuredIn": 1, "not_reached": 1})
        self.assertEqual(whole["slowestStage"], {"kind": "publication", "name": "develop-checkpoint", "where": "after", "seconds": 9.0,
                                                 "run": "made-up", "attempt": a.id})
        self.assertEqual(whole["longestUnderWriter"], {"run": "made-up", "attempt": a.id, "seconds": 3.0})

    def test_a_record_that_cannot_be_kept_fails_nothing_and_is_said(self):
        blocked = Path(self.tmp.name) / "a-file"
        blocked.write_text("not a folder\n")
        with timing.attempt(blocked / "single-made-up", run="made-up") as a:
            a.note_landed("merged")
        self.assertIn("could not be kept", a.record["recordProblem"])
        self.assertNotIn("file", a.record)
        # A line with the schema's name and without a field (other code's, a hand's) is no attempt: the step that
        # follows a landing reads the last one, and went down on it with a KeyError.
        short = Path(self.tmp.name) / "single-short"
        short.mkdir()
        (short / timing.FILE).write_text("".join(json.dumps({"schema": timing.SCHEMA, "attempt": "abc", "outcome": "landed", **more}) + "\n"
                                                 for more in ({}, {"continues": True, "stages": [{}], "byKind": {}})))
        self.assertEqual((timing.lines(short), timing.read(short)), ([], []))
        with timing.attempt(short, run="made-up", following=True) as later:
            with later.stage("publication", "develop-checkpoint"):
                pass
        self.assertEqual((bool(later.record.get("continues")), len(timing.read(short))), (False, 1), "a new attempt's line, and the step went on")
        # With no attempt open, a stage is nothing at all: landing.py's functions are also called alone.
        with timing.stage("merge", "merge") as s:
            s.rename("move-forward")
        timing.skip("commits", "merge", "nothing was merged")
        self.assertIsNone(timing.active())

    def test_two_threads_asking_for_the_writer_each_keep_their_own_record(self):
        import threading
        inside, done = threading.Event(), threading.Event()
        seen = {}

        def other():
            with timing.attempt(self.dir.parent / "single-other", run="other") as b:
                seen["other"] = b
                inside.set()
                done.wait(5)

        with timing.attempt(self.dir, run="made-up") as a:
            thread = threading.Thread(target=other)
            thread.start()
            self.assertTrue(inside.wait(5))
            self.assertIs(timing.active(), a)       # not the other thread's
            done.set()
            thread.join(5)
        self.assertEqual((a.record["run"], seen["other"].record["run"]), ("made-up", "other"))


@cost("tool")
class ALandingsTime(base.Fixture):
    """Landings of the made-up checkout, with its inventory tool, on the made-up clock."""
    FILES = base.TheScriptInventory.FILES

    def setUp(self):
        super().setUp()
        os.environ.pop("STANDIN_RENDER", None)
        subprocess.run([sys.executable, "jobs/script_inventory.py", "--write"], cwd=self.root, check=True, capture_output=True)
        self.jj(self.root, "commit", "-m", "base: the inventory of the two scripts there are")
        self.clock = Clock()

    def scripted(self, name: str) -> None:
        folder = self.work(name)
        self.write(f"verification/made-up/{name}.sh", "#!/bin/sh\necho probe\n", folder, "the run's own script")

    @cost("tool")
    def test_a_slow_projection_is_named_and_a_refused_retry_that_waited_keeps_its_partial_timing(self):
        self.scripted("ws")
        self.write("lib.txt", "two\n", message="the line moves: the landing is a merge")
        with made_up_time(self.clock):
            started = self.clock.t
            out = landing.land(self.run, "ws", base.MESSAGE)
            spent = self.clock.t - started
        self.assertIn("merged", out["landed"])
        said = out["timing"]
        self.assertEqual((said["outcome"], said["waitingForWriterSeconds"]), ("landed", 0.0))
        # The whole attempt is accounted for: what the clock moved by is the time under the writer, and that is the
        # stages plus what no stage holds.
        self.assertEqual(said["underWriterSeconds"] + said["outsideWriterSeconds"], spent)
        record = timing.read(self.run.dir)[0]
        self.assertEqual((record["run"], record["workspace"], record["attempt"]), ("made-up", "ws", said["attempt"]))
        self.assertEqual(accounted(record)[0], record["underWriterSeconds"])
        # Each projection by name: the render (942 s, and one question of jj after it) is the slow one.
        self.assertEqual(record["byKind"]["projections"]["stages"],
                         {"trace-files": JJ + REGENERATE + JJ, "script-inventory-listing": LISTING + JJ, "script-inventory": RENDER + JJ,
                          "review-candidates": 0.0, "finding-numbers": 0.0})
        self.assertEqual(said["slowest"], {"kind": "projections", "name": "script-inventory", "where": "writer", "seconds": RENDER + JJ})
        self.assertEqual(record["byKind"]["commits"]["stages"], {"merge": COMMIT, "script-inventory": COMMIT})
        self.assertEqual(record["byKind"]["checks"]["stages"]["decisions"], DECISIONS)
        self.assertEqual(record["byKind"]["publication"]["stages"], {"adopt-logs": ADOPT})
        self.assertEqual(set(record["byKind"]["merge"]["stages"]), {"merge", "return-others-files"})
        skipped = {(s["kind"], s["name"]): s["why"] for s in record["stages"] if s["state"] == "skipped"}
        self.assertEqual(set(skipped), {("checks", "phase-outputs"), ("projections", "test-costs")})  # not this workspace's work
        self.assertGreater(record["overhead"]["underWriterSeconds"], 0)  # the landed commit's name, asked outside every stage
        self.assertLess(record["overhead"]["underWriterSeconds"], 3 * JJ)

        # A second attempt: another landing holds the writer for 30 s, and this one is refused in its checks.
        self.scripted("other")
        real_writer = landing.writer

        @contextlib.contextmanager
        def held_by_another(root):
            self.clock.t += 30.0
            with real_writer(root):
                yield

        before = self.head()
        with made_up_time(self.clock), mock.patch.object(landing, "writer", held_by_another), \
                mock.patch.dict(os.environ, {"STANDIN_DECISIONS": "allowlist.json: a decision in the file that no person took"}):
            with self.assertRaises(run_common.Problem):
                landing.land(self.run, "other", base.MESSAGE)
        self.assertEqual(self.head(), before)
        first, second = timing.read(self.run.dir)
        self.assertEqual((second["outcome"], second["workspace"], second["waitingForWriterSeconds"]), ("refused", "other", 30.0))
        self.assertEqual((second["stopped"]["kind"], second["stopped"]["name"]), ("checks", "decisions"))
        self.assertIn("it changes what only a person decides", second["stopped"]["problem"])
        self.assertEqual(second["byKind"]["checks"]["stages"]["decisions"], DECISIONS)  # the time it had spent when it stopped
        self.assertEqual({k: v["state"] for k, v in second["byKind"].items() if k != "checks"},
                         {"merge": "not reached", "projections": "not reached", "publication": "not reached", "commits": "not reached"})
        self.assertEqual(accounted(second)[0], second["underWriterSeconds"])
        self.assertLess(second["underWriterSeconds"], 10)  # the wait is not in it
        # Across the two, the reader names the slowest stage, and the report says it in words.
        whole = timing.across([first, second])
        self.assertEqual((whole["slowestStage"]["name"], whole["slowestStage"]["seconds"], whole["waitingForWriterSeconds"]),
                         ("script-inventory", RENDER + JJ, 30.0))
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            self.assertEqual(timing.main(["made-up"], root=self.root), 0)
        self.assertIn("slowest stage: projections/script-inventory 943.0s, in made-up", said.getvalue())
        self.assertIn("refused; waited 30.0s for the writer", said.getvalue())
        self.assertIn("stopped in checks/decisions", said.getvalue())
        with contextlib.redirect_stdout(io.StringIO()) as data:
            timing.main(["--json"], root=self.root)
        self.assertEqual([a["outcome"] for a in json.loads(data.getvalue())["attempts"]], ["landed", "refused"])

    @cost("tool")
    def test_a_move_forward_and_a_landing_with_nothing_to_land_say_what_they_skipped(self):
        self.work("plain")
        with made_up_time(self.clock):
            forward = landing.land(self.run, "plain", base.MESSAGE)["timing"]
            again = landing.land(self.run, "plain", base.MESSAGE)["timing"]
        self.assertEqual((forward["outcome"], again["outcome"]), ("landed", "nothing-to-land"))
        first, second = timing.read(self.run.dir)
        self.assertEqual(set(first["byKind"]["merge"]["stages"]), {"move-forward"})
        self.assertEqual(first["byKind"]["commits"]["state"], "skipped")  # no merge to commit, no script added or removed
        self.assertEqual(first["byKind"]["projections"]["stages"], {"script-inventory-listing": LISTING + JJ, "review-candidates": 0.0, "finding-numbers": 0.0})
        self.assertEqual(second["byKind"]["merge"], {"state": "skipped", "why": "nothing to land: the line already has it"})
        self.assertIn("what-to-land", second["byKind"]["checks"]["stages"])
        self.assertEqual(accounted(second)[0], second["underWriterSeconds"])

    @cost("tool")
    def test_the_queues_step_opens_the_record_and_the_landing_inside_it_is_the_same_attempt(self):
        self.work("ws")
        with made_up_time(self.clock):
            with timing.attempt(self.run.dir, run="made-up", phase={"entry": "pr-made-up", "stage": "setup"}) as attempt:
                with attempt.stage("commits", "watcher-decisions"):
                    self.clock.t += 4.0
                out = landing.land(self.run, "ws", base.MESSAGE)
                with attempt.stage("commits", "phase-event"):
                    self.clock.t += 6.0
        self.assertEqual(out["timing"]["attempt"], attempt.id)
        self.assertEqual(len(timing.lines(self.run.dir)), 1)  # one record, not one of the queue's and one of the landing's
        record = attempt.record
        self.assertEqual((record["outcome"], record["phase"], record["workspace"]),
                         ("landed", {"entry": "pr-made-up", "stage": "setup"}, "ws"))
        self.assertEqual({s["name"]: s["where"] for s in record["stages"] if s["kind"] == "commits" and s["state"] == "measured"},
                         {"watcher-decisions": "before", "phase-event": "after"})
        self.assertEqual((record["outsideWriterSeconds"], record["overhead"]["outsideWriterSeconds"]), (10.0, 0.0))
        self.assertEqual(accounted(record), (record["underWriterSeconds"], 10.0))


if __name__ == "__main__":
    unittest.main()
