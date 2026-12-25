#!/usr/bin/env python3
"""Tests of where a turn's time went (session_costs.py: call_kind, split_of, TurnClock, split_total), of the phases
that cost more than twice their batch's median (costly_phases), and of the two places a split is measured: the
loop's display, as a Claude Code turn's events arrive, and a session's log, after the fact (tool_time.turn_split,
which the Codex binding reads its thread's log with).

Run: python3 llm-dlc/tools/test_turn_split.py

Every transcript here is made up, and every clock but the display's is a stand-in. Nothing is written in the
checkout: the display runs in a temporary folder that holds a copy of the two files it reads.
"""
from __future__ import annotations

import json
import os
import select
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from factory import copies  # noqa: E402
from factory.briefs import session_costs as costs  # noqa: E402
from factory.briefs import tool_time  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Clock:
    """A clock a test moves by hand."""

    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now

    def after(self, seconds):
        self.now += seconds


def use(call, name, command=None, **given):
    return {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": call, "name": name,
                                                           "input": {**({"command": command} if command is not None else {}), **given}}]}}


def result(call, text=""):
    return {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": call, "content": text}]}}


# What each command is for a turn's split. test_tool_time.py reads them too.
KINDS = {
    "python3 lib/tools/test_costs.py run --changed": "tests",
    "python3 factory test run --slow": "tests",
    "cd repo && python3 -B factory change check --from base": "tests",
    "python3 factory --json job list": "jobs",
    "python3 factory job wait --batch sample": "jobs",
    "python3 ../checkout/factory job show j": "jobs",
    "python3 factory job list && python3 factory test run": "tests",
    "python3 factory test run --help": "other",
    "python3 factory job submit manifest.json": "other",
    "python3 factory run wait example": "other",
    "echo python3 factory test run": "other",
    "env -u CODEX_THREAD_ID python3 lib/tools/test_costs.py run --changed": "tests",
    "cd llm-dlc/tools && python3 test_brief_queue.py": "tests",
    "python3 -m unittest test_landing": "tests",
    "cargo +nightly test -p lib": "tests",
    "python3 examples/tools/validate_example.py 290 --replay": "tests",
    "python3 jobs/pipeline.py wait --batch b --timeout 55 --json": "jobs",
    "python3 jobs/pipeline.py view 20261204-1 | jq .": "jobs",
    "python3 llm-dlc/tools/single_run.py jobs pr-x --timeout 600": "jobs",
    "until [ -f verification/results/2026/12/04/x/result.json ]; do sleep 20; done": "jobs",
    "sleep 45": "sleep",
    # Reading a test file is not running it, and a wait of the watcher's own is not a wait on jobs.
    "sed -n '1,40p' lib/tools/test_costs.py": "other",
    "rg -n 'def run_' llm-dlc/tools/test_brief_queue.py": "other",
    "sed -n 1,80p lib/tools/default_run.py": "other",
    # A build that says it skips its tests runs none; one that names a test goal does.
    "mvn -q -Dmaven.test.skip=true package": "other",
    "./mvnw -o -q -Dtest=ParserTest test": "tests",
    "./gradlew --offline :core:check -x javadoc": "tests",
    "python3 lib/tools/default_run.py after-merge": "tests",
    "python3 llm-dlc/tools/single_run.py wait pr-x": "other",
    "python3 jobs/pipeline.py submit --manifest m.json": "other",
    # A test file can be started by its path. As a word of another command it is only named.
    "./test_x.py": "tests",
    "cd llm-dlc/tools && PYTHONWARNINGS=error timeout 60 ./test_x.py -v": "tests",
    "make\n~/checkout/llm-dlc/tools/test_x.py": "tests",
    "cat ./test_x.py": "other",
    "git add \\\n  ./test_x.py": "other",
    # Both a test run and a look at the queue: a test run.
    "python3 test_job_times.py && python3 jobs/pipeline.py status": "tests",
}


class WhatACallIs(unittest.TestCase):
    def test_a_test_run_a_look_at_the_queue_a_bare_sleep_and_the_rest(self):
        for command, kind in KINDS.items():
            self.assertEqual(costs.call_kind("Bash", command), kind, command)
        self.assertEqual(costs.call_kind("sleep", None), "sleep")           # Codex's own sleep, which has no command
        self.assertEqual(costs.call_kind("Edit", None), "other")

    def test_a_command_that_comes_as_a_list_is_what_its_text_would_be(self):
        for command, kind in KINDS.items():
            for shell in (["bash", "-lc"], ["/bin/sh", "-e", "-c"]):
                self.assertEqual(costs.call_kind("Bash", [*shell, command]), kind, command)
        for command, kind in ((["python3", "-B", "test_x.py"], "tests"), (["./test_x.py"], "tests"), (["cat", "./test_x.py"], "other"),
                              (["python3", "factory", "job", "list"], "jobs"), (["sleep", "30"], "sleep"), ([], "other"), (["ls", 7], "other"), (7, "other")):
            for tool in ("Bash", "mcp__made_up__run"):  # another tool can mean something else by it
                self.assertEqual(costs.call_kind(tool, command), kind, (tool, command))
        self.assertEqual(costs.call_kind("Monitor", "until python3 jobs/pipeline.py status | grep -q passed; do sleep 30; done"), "jobs")


class TheSplit(unittest.TestCase):
    def test_the_three_figures_add_up_to_the_turn_and_each_moment_is_counted_once(self):
        calls = [
            {"kind": "tests", "start": 10, "end": 110},          # 100 s of tests
            {"kind": "jobs", "start": 60, "end": 160},           # a look at the queue beside them: 50 s are the tests', 50 its own
            {"kind": "other", "start": 150, "end": 200},         # an edit beside the wait and after it: the rest
            {"kind": "jobs", "start": 300, "end": 330},
            {"kind": "sleep", "start": 330, "end": 375},         # a sleep after a look at the queue is a wait on it
            {"kind": "tests", "start": 400, "end": 420},
            {"kind": "sleep", "start": 420, "end": 430},         # and after a test run, the tests'
        ]
        split = costs.split_of(calls, 0, 600)
        self.assertEqual((split["turnSeconds"], split["testsSeconds"], split["jobWaitSeconds"], split["restSeconds"]), (600.0, 130.0, 125.0, 345.0))
        self.assertEqual(split["testsSeconds"] + split["jobWaitSeconds"] + split["restSeconds"], split["turnSeconds"])
        self.assertEqual(split["calls"], {"tests": 2, "jobWaits": 2})
        self.assertNotIn("inBackground", split)
        self.assertEqual(split["schema"], "turn-split/v1")

    def test_a_sleep_before_anything_was_asked_of_tests_or_jobs_is_the_rest(self):
        split = costs.split_of([{"kind": "sleep", "start": 5, "end": 50}, {"kind": "other", "start": 50, "end": 60}], 0, 100)
        self.assertEqual((split["testsSeconds"], split["jobWaitSeconds"], split["restSeconds"]), (0.0, 0.0, 100.0))

    def test_a_call_outside_the_turn_is_cut_to_it_and_one_still_open_ends_with_the_turn(self):
        calls = [{"kind": "tests", "start": -50, "end": 20}, {"kind": "jobs", "start": 80, "end": None}, {"kind": "tests", "start": 200, "end": 300}]
        split = costs.split_of(calls, 0, 100)
        self.assertEqual((split["testsSeconds"], split["jobWaitSeconds"], split["restSeconds"]), (20.0, 20.0, 60.0))

    def test_a_command_in_the_background_counts_only_while_nothing_runs_in_the_foreground(self):
        calls = [
            {"kind": "jobs", "start": 0, "end": 100, "background": True},      # an until loop on a result, started and left
            {"kind": "other", "start": 20, "end": 50},                          # the turn works on meanwhile: not a wait
            {"kind": "tests", "start": 60, "end": 70},
        ]
        split = costs.split_of(calls, 0, 120)
        self.assertEqual((split["testsSeconds"], split["jobWaitSeconds"], split["restSeconds"]), (10.0, 60.0, 50.0))
        self.assertEqual(split["inBackground"], {"testsSeconds": 0.0, "jobWaitSeconds": 60.0})

    def test_spans_less_spans_leave_exactly_the_moments_of_the_first_alone(self):
        def spans(seconds):
            """The seconds of a set as merged spans."""
            return [(at, next(end for end in range(at + 1, 9) if end not in seconds)) for at in sorted(seconds) if at - 1 not in seconds]
        sets = [{at for at in range(6) if mask >> at & 1} for mask in range(64)]
        for one in sets:
            for other in sets:
                self.assertEqual(costs._minus(spans(one), spans(other)), spans(one - other))

    def test_many_spans_are_subtracted_in_one_pass(self):
        compared = []

        class Second(int):
            def __lt__(self, other):
                compared.append(1)
                return int(self) < int(other)

            def __gt__(self, other):
                compared.append(1)
                return int(self) > int(other)

            __le__, __ge__ = (lambda self, other: not self > other), (lambda self, other: not self < other)

        def every(step, start, end):
            return [(Second(at + start), Second(at + end)) for at in range(0, 200 * step, step)]
        # Each second one lies inside a first one, reaches into the next, or lies between two.
        for name, taken, left in (("inside", every(10, 4, 6), 400), ("across", every(10, 7, 12), 200), ("between", every(10, 8, 10), 200)):
            compared.clear()
            self.assertEqual(len(costs._minus(every(10, 0, 8), taken)), left, name)
            self.assertLess(len(compared), 10 * 400, name)

    def test_a_run_adds_its_measured_turns_up_and_says_how_many_were_not_measured(self):
        a = costs.split_of([{"kind": "tests", "start": 0, "end": 30}], 0, 100)
        b = costs.split_of([{"kind": "jobs", "start": 0, "end": 40}], 0, 50)
        rows = [{"split": a}, {"split": b}, {"turnUsd": 1.0}, {"split": {"schema": "another"}}]
        total = costs.split_total(rows)
        self.assertEqual(total, {"turnSeconds": 150.0, "testsSeconds": 30.0, "jobWaitSeconds": 40.0, "restSeconds": 80.0,
                                 "measuredTurns": 2, "unmeasuredTurns": 2})
        self.assertIsNone(costs.split_total([{"turnUsd": 1.0}]))            # none measured: no figures, not zeros
        self.assertEqual(costs.split_said(total), "2.5 min: 0.5 in tests, 0.7 waiting on jobs, 1.3 the rest (2 turn(s) not measured)")
        self.assertEqual(costs.split_said(None), "where its time went was not measured")


class TheDisplaysClock(unittest.TestCase):
    def test_a_call_runs_from_its_tool_use_to_its_tool_result_by_the_clock_of_whoever_watches(self):
        clock = Clock()
        watch = costs.TurnClock(clock)
        clock.after(5)
        watch.see(use("t1", "Bash", "python3 lib/tools/test_costs.py run --changed"))
        clock.after(630)
        watch.see(result("t1"))
        clock.after(100)                                                    # the model, and a commit
        watch.see(use("w1", "Bash", "python3 jobs/pipeline.py wait --batch b --timeout 55 --json"))
        clock.after(55)
        watch.see(result("w1"))
        watch.see(use("s1", "Bash", "sleep 45"))
        clock.after(45)
        watch.see(result("s1"))
        watch.see({"type": "assistant", "parent_tool_use_id": "agent-1",     # a subagent's own test run is not the turn's
                   "message": {"content": [{"type": "tool_use", "id": "sub", "name": "Bash", "input": {"command": "python3 test_x.py"}}]}})
        clock.after(65)
        split = watch.split()
        self.assertEqual((split["turnSeconds"], split["testsSeconds"], split["jobWaitSeconds"], split["restSeconds"]), (900.0, 630.0, 100.0, 170.0))
        self.assertEqual(split["calls"], {"tests": 1, "jobWaits": 1})
        self.assertIn("display", split["source"])

    def test_a_wait_in_the_background_ends_with_its_tasks_notification(self):
        clock = Clock()
        watch = costs.TurnClock(clock)
        watch.see(use("b1", "Bash", "until [ -f verification/results/x/result.json ]; do sleep 20; done", run_in_background=True))
        clock.after(1)
        watch.see(result("b1", "Command running in background with ID: bash_7"))      # it has started, and has not ended
        clock.after(299)
        watch.see({"type": "system", "subtype": "task_notification", "task_id": "bash_7", "status": "completed"})
        clock.after(100)
        split = watch.split()
        self.assertEqual((split["jobWaitSeconds"], split["restSeconds"]), (300.0, 100.0))
        self.assertEqual(split["inBackground"]["jobWaitSeconds"], 300.0)

    def test_a_second_result_counts_only_what_came_after_the_first(self):
        # A turn of 900 s with results after 600 s and at its end was recorded as 600 + 900 = 1,500 s until 2026-12-24.
        clock = Clock()
        watch = costs.TurnClock(clock)
        watch.see(use("t1", "Bash", "python3 lib/tools/test_costs.py run --changed"))
        watch.see(use("b1", "Bash", "until [ -f verification/results/x/result.json ]; do sleep 20; done", run_in_background=True))
        watch.see(result("b1", "Command running in background with ID: bash_7"))
        clock.after(400)
        watch.see(result("t1"))
        clock.after(200)
        first = watch.split()
        watch.restart()
        clock.after(100)
        watch.see({"type": "system", "subtype": "task_notification", "task_id": "bash_7", "status": "completed"})
        clock.after(200)
        second = watch.split()
        keys = ("turnSeconds", "testsSeconds", "jobWaitSeconds", "restSeconds")
        self.assertEqual([first[key] for key in keys], [600.0, 400.0, 200.0, 0.0])
        self.assertEqual([second[key] for key in keys], [300.0, 0.0, 100.0, 200.0])      # the wait went on, and nothing twice
        self.assertEqual(second["calls"], {"tests": 0, "jobWaits": 1})
        self.assertEqual(costs.split_total([{"split": first}, {"split": second}])["turnSeconds"], 900.0)

    def test_what_the_clock_cannot_read_changes_nothing(self):
        watch = costs.TurnClock(Clock())
        for event in ({"type": "assistant"}, {"type": "user", "message": {"content": "a plain text"}}, {"type": "system"}, {},
                      {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "never-started"}]}}):
            watch.see(event)
        self.assertEqual(watch.split()["restSeconds"], watch.split()["turnSeconds"])


class TheRowOfATurn(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="turn-split-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        for name, value in (("AGENT_CLIENT_STATE", str(self.tmp / "sessions")), ("CLAUDE_CONFIG_DIR", str(self.tmp / "claude"))):
            before = os.environ.get(name)
            os.environ[name] = value
            self.addCleanup(lambda n=name, b=before: os.environ.pop(n, None) if b is None else os.environ.__setitem__(n, b))

    def test_the_split_is_kept_beside_the_cost_and_a_turn_nobody_watched_has_none(self):
        split = costs.split_of([{"kind": "tests", "start": 0, "end": 30}], 0, 100)
        watched = {"type": "result", "session_id": "made-up-session", "total_cost_usd": 1.25, "duration_ms": 100000, "uuid": "one"}
        row = costs.account(self.tmp, watched, run_dir=self.tmp / "run", fresh=True, kind="cycle", cycle=1, split=split)
        self.assertEqual(row["split"]["testsSeconds"], 30.0)
        self.assertEqual(costs.account(self.tmp, watched, run_dir=self.tmp / "run", kind="cycle", cycle=1), row)   # found again, split and all
        unwatched = {"type": "result", "session_id": "made-up-session", "total_cost_usd": 2.0, "duration_ms": 5000, "uuid": "two"}
        self.assertNotIn("split", costs.account(self.tmp, unwatched, run_dir=self.tmp / "run", kind="cycle", cycle=2))
        spent = costs.spent(self.tmp / "run")
        self.assertEqual((spent["turns"], spent["cents"]), (2, 200))
        self.assertEqual(spent["split"], {"turnSeconds": 100.0, "testsSeconds": 30.0, "jobWaitSeconds": 0.0, "restSeconds": 70.0,
                                          "measuredTurns": 1, "unmeasuredTurns": 1})

    def test_a_split_the_client_read_off_its_own_log_stands_and_a_thing_that_is_no_split_is_left_out(self):
        own = costs.split_of([{"kind": "jobs", "start": 0, "end": 40}], 0, 50, "log")
        event = {"type": "result", "session_id": "made-up-thread", "client": "codex", "turn_cost_usd": 0.5, "total_cost_usd": 0.5, "split": own}
        row = costs.account(self.tmp, event, run_dir=self.tmp / "run", split=costs.split_of([], 0, 1))
        self.assertEqual((row["split"]["jobWaitSeconds"], row["split"]["source"]), (40.0, "the times in the session's own log"))
        other = {"type": "result", "session_id": "made-up-thread", "client": "codex", "turn_cost_usd": 0.5, "uuid": "three"}
        self.assertNotIn("split", costs.account(self.tmp, other, run_dir=self.tmp / "run", split={"testsSeconds": 9}))


class AfterTheFactFromALog(unittest.TestCase):
    def log(self):
        """A made-up session in the form the stored logs have: a test run, then a look at the queue and a sleep."""
        def at(seconds):
            return f"2026-12-04T10:{seconds // 60:02d}:{seconds % 60:02d}.000Z"

        def call(n, command, start, end):
            return [{"type": "assistant", "timestamp": at(start), "message": {"id": f"m{n}", "content": [
                        {"type": "tool_use", "id": f"c{n}", "name": "Bash", "input": {"command": command}}]}},
                    {"type": "user", "timestamp": at(end), "message": {"content": [{"type": "tool_result", "tool_use_id": f"c{n}", "content": "done"}]}}]

        return [*call(1, "python3 lib/tools/test_costs.py run --changed", 60, 660), *call(2, "python3 jobs/pipeline.py view x", 700, 755),
                *call(3, "sleep 45", 760, 805), *call(4, "sed -n 1,9p jobs/pipeline.py", 810, 811)]

    def test_a_turn_nobody_measured_is_read_off_its_log_between_its_start_and_its_end(self):
        split = tool_time.turn_split(self.log(), "2026-12-04T10:00:00Z", "2026-12-04T10:15:00Z")
        self.assertEqual((split["turnSeconds"], split["testsSeconds"], split["jobWaitSeconds"], split["restSeconds"]), (900.0, 600.0, 100.0, 200.0))
        self.assertIn("log", split["source"])
        only_the_wait = tool_time.turn_split(self.log(), "2026-12-04T10:11:30Z", "2026-12-04T10:13:30Z")
        self.assertEqual((only_the_wait["testsSeconds"], only_the_wait["jobWaitSeconds"]), (0.0, 100.0))
        self.assertIsNone(tool_time.turn_split(self.log(), "2026-12-04T11:00:00Z", "2026-12-04T11:10:00Z"))   # no call there: not measured


class TheDisplayMeasuresATurn(unittest.TestCase):
    """The loop's display itself (loop-common.sh, show_progress), fed a made-up turn: the row it records carries the
    split, measured by its own clock."""

    @cost("tool")
    def test_the_row_the_display_records_says_where_the_turns_time_went(self):
        tmp = Path(tempfile.mkdtemp(prefix="turn-split-display-"))
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        (tmp / "llm-dlc/tools").mkdir(parents=True)
        for name in ("loop-common.sh", "session_costs.py"):
            shutil.copy(HERE / name, tmp / "llm-dlc/tools" / name)
        copies.bring(tmp)
        run = tmp / "run"
        events = [use("t1", "Bash", "python3 lib/tools/test_costs.py run --changed"), 0.6, result("t1"),
                  use("w1", "Bash", "python3 jobs/pipeline.py wait --batch b"), 0.4, result("w1"), 0.3,
                  {"type": "result", "subtype": "success", "session_id": "made-up-display-session", "num_turns": 2, "duration_ms": 1300,
                   "total_cost_usd": 0.75, "uuid": "one"}, 0.4,
                  {"type": "result", "subtype": "success", "session_id": "made-up-display-session", "num_turns": 1, "duration_ms": 400,
                   "total_cost_usd": 1.0, "uuid": "two"}]
        env = {k: v for k, v in os.environ.items() if not k.startswith(("LOOP_", "FEATURE_LOOP_"))}
        env.update(LOOP_CONDUCTOR=str(run), LOOP_TURN_SESSION="made-up-display-session", LOOP_TURN_CLIENT="claude", LOOP_TURN_FRESH="1",
                   LOOP_TURN_KIND="cycle", LOOP_WATCH_CYCLE="1", AGENT_CLIENT_STATE=str(tmp / "sessions"), CLAUDE_CONFIG_DIR=str(tmp / "claude"))
        with subprocess.Popen(["bash", "-c", "source llm-dlc/tools/loop-common.sh; show_progress"], cwd=tmp, env=env,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as display:
            try:
                for event in events:
                    if isinstance(event, float):
                        time.sleep(event)
                        continue
                    print(json.dumps(event), file=display.stdin, flush=True)
                    if event["type"] == "assistant":
                        # Start the simulated work only after the display's clock has seen the call.
                        self.assertTrue(select.select([display.stdout], [], [], 15)[0], "display did not show the call")
                        self.assertIn("Bash:", display.stdout.readline())
                shown, errors = display.communicate(timeout=30)
            finally:
                if display.poll() is None:
                    display.kill()
        self.assertEqual(display.returncode, 0, errors)
        self.assertIn("turn done: success, 2 steps", shown)
        self.assertIn("$0.75 this turn", shown)
        rows = costs.rows_of(costs.journal_path(run))
        self.assertEqual(len(rows), 2)
        # The second result is a row of its own, and its clock starts where the first row ends.
        self.assertEqual((rows[1]["split"]["testsSeconds"], rows[1]["split"]["calls"]["tests"]), (0.0, 0))
        self.assertLess(rows[1]["split"]["turnSeconds"], rows[0]["split"]["turnSeconds"])
        split = rows[0]["split"]
        self.assertGreaterEqual(split["testsSeconds"], 0.5)
        self.assertGreaterEqual(split["jobWaitSeconds"], 0.3)
        self.assertLess(split["testsSeconds"] + split["jobWaitSeconds"], split["turnSeconds"])
        self.assertAlmostEqual(split["testsSeconds"] + split["jobWaitSeconds"] + split["restSeconds"], split["turnSeconds"], places=1)
        self.assertEqual(split["calls"], {"tests": 1, "jobWaits": 1})
        self.assertFalse((tmp / "llm-dlc/tools/__pycache__").exists())      # the display leaves nothing in the working copy


if __name__ == "__main__":
    unittest.main()
