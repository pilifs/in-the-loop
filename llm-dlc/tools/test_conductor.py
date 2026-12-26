#!/usr/bin/env python3
"""Tests for conductor.py: the events a moonshot loop asks its conductor about, and the verdicts that answer them.
Run: python3 llm-dlc/tools/test_conductor.py"""
import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

from factory.briefs import compaction_watch, conductor
import decisions
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402
from child_processes import until  # noqa: E402


def call(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        status = conductor.main([str(a) for a in argv])
    return status, out.getvalue(), err.getvalue()


@contextlib.contextmanager
def slow_answers():
    """ANSWER(directory, n, verdict, reason) starts an answer in a thread and returns when it is about to be published. That
    goes on once another caller waits for the lock, or once THROUGH() says that the other one got past it without waiting.
    A wait that never ends fails after 5 seconds, one for a lock too."""
    about, other, flock = threading.Event(), threading.Event(), conductor.fcntl.flock

    def publish():
        about.set()
        until(other.is_set, seconds=5)

    def lock(file, how):
        def taken():
            with contextlib.suppress(BlockingIOError):
                flock(file, how | conductor.fcntl.LOCK_NB)
                return True
        if about.is_set():
            other.set()
        until(taken, seconds=5)

    def answer(*args):
        running = pool.submit(conductor.cmd_decide, *args, first=publish)
        until(about.is_set, seconds=5)
        return running
    with mock.patch.object(conductor.fcntl, "flock", lock), ThreadPoolExecutor(1) as pool:
        yield answer, other.set


class ConductorTest(unittest.TestCase):
    def send(self, *lines):
        """What the watcher's `cycles` and `stop` do: single_run.py appends under the same lock."""
        for line in lines:
            with conductor.command_lock(self.dir):
                conductor.publish_locked(self.dir, line)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name) / "run"

    def ask(self, seconds=600, **more):
        return conductor.append_event(self.dir, type="compaction", cycle=1, item="901", needsVerdict=True,
                                      deadline=time.time() + seconds, **more)

    def test_events_are_numbered_in_the_order_they_were_added(self):
        self.assertEqual([self.ask()["n"], self.ask()["n"]], [1, 2])
        self.assertEqual([e["n"] for e in conductor.read_events(self.dir)], [1, 2])
        with (self.dir / conductor.EVENTS).open("a") as stream:
            stream.write('{"type":"decided","n":3,"basis":')
        self.assertEqual([self.ask()["n"], self.ask()["n"]], [3, 4])
        self.assertEqual([e["n"] for e in conductor.read_events(self.dir)], [1, 2, 3, 4])

    def test_events_added_at_once_each_get_a_number_of_their_own(self):
        # two loops that share a directory and end together each ask their watcher
        read, start = conductor.read_events, threading.Barrier(8)

        def slow(directory):  # the gap between counting the events and writing one, made wide
            events = read(directory)
            time.sleep(0.02)
            return events

        def add():
            start.wait()
            self.ask()
        threads = [threading.Thread(target=add) for _ in range(8)]
        with mock.patch.object(conductor, "read_events", slow):
            for t in threads:
                t.start()
            for t in threads:
                t.join()
        self.assertEqual(sorted(e["n"] for e in conductor.read_events(self.dir)), list(range(1, 9)))

    def test_the_event_that_needs_a_verdict_is_pending_and_one_that_needs_none_is_not(self):
        conductor.append_event(self.dir, type="compaction", cycle=1, needsVerdict=False)
        self.assertIsNone(conductor.pending(self.dir))
        self.ask(tokens=600000)
        event = conductor.pending(self.dir)
        self.assertEqual((event["n"], event["tokens"], conductor.answers(event)), (2, 600000, ("continue", "stop")))

    def test_a_verdict_answers_its_event_once(self):
        self.ask()
        self.assertEqual(call("decide", self.dir, 1, "continue", "--reason", "three  commits\nsince the cycle began")[0], 0)
        self.assertEqual(conductor.read_verdict(self.dir, 1)["reason"], "three commits since the cycle began")
        self.assertEqual(call("decide", self.dir, 1, "stop", "--reason", "changed my mind")[0], 2)
        self.assertEqual(conductor.read_verdict(self.dir, 1)["verdict"], "continue")
        self.assertIsNone(conductor.pending(self.dir))  # answered: nothing left to judge

    def test_an_event_that_asks_for_nothing_takes_no_verdict(self):
        conductor.append_event(self.dir, type="compaction", cycle=1, needsVerdict=False)
        self.assertEqual(call("decide", self.dir, 1, "stop", "--reason", "x")[0], 2)
        self.assertEqual(call("decide", self.dir, 7, "stop", "--reason", "x")[0], 2)

    def test_a_question_taken_back_is_no_longer_waited_for(self):
        self.ask()
        conductor.append_event(self.dir, type="withdrawn", event=1)
        self.assertIsNone(conductor.pending(self.dir))

    def test_an_event_past_its_deadline_is_no_longer_waited_for_and_a_late_verdict_says_so(self):
        self.ask(seconds=-1)
        self.assertIsNone(conductor.pending(self.dir))
        status, out, _ = call("decide", self.dir, 1, "continue", "--reason", "late")
        self.assertEqual(status, 0)
        self.assertIn("after its deadline", out)

    def test_only_a_question_that_is_open_costs_a_look_for_its_answer(self):
        self.dir.mkdir()
        (self.dir / conductor.EVENTS).write_text("".join(json.dumps({"n": n, "needsVerdict": True, "deadline": n}) + "\n" for n in range(1, 1004)))
        for answered, seconds, found, looks in ((0, 0, 1001, [1001]), (1001, 0, 1002, [1001, 1002]), (0, 1, None, [1001, 1002, 1003])):
            clock, looked = [1000], []

            def look(directory, n):
                looked.append(n)
                clock[0] += seconds
                return {"verdict": "stop"} if n == answered else None
            with self.subTest(answered=answered, seconds=seconds), mock.patch.object(conductor, "read_verdict", look), \
                    mock.patch.object(conductor.time, "time", lambda: clock[0]):
                self.assertEqual(((conductor.pending(self.dir) or {}).get("n"), looked), (found, looks))

    def test_the_loop_s_end_is_reported_once(self):
        conductor.append_event(self.dir, type="ended", status=1, record="llm-dlc/loop-summaries/made-up.md")
        event = conductor.pending(self.dir)
        self.assertEqual((event["type"], event["status"]), ("ended", 1))
        (self.dir / "ended.seen").write_text("told\n")  # what `single_run.py wait` leaves once it has said so
        self.assertIsNone(conductor.pending(self.dir))

    def test_a_half_written_line_is_skipped(self):
        self.ask()
        with open(self.dir / conductor.EVENTS, "a") as f:
            f.write('{"n": 2, "type": "compac')
        self.assertEqual(len(conductor.read_events(self.dir)), 1)

    def test_only_a_count_above_zero_or_no_limit_allows_another_cycle(self):
        more = ("+", "+1", "+ 1", "+01", "1", "01", "=1", "=10", "inf")
        others = ("0", "=0", "00", "=00", "+0", "+00", "+ 0", "-", "-0", "-1", "- 1", "-10", "stop", "?", "", "information")
        self.assertEqual([line for line in (*more, *others) if conductor.allows_more(line)], list(more))

    @cost("tool")
    def test_a_stop_is_given_once_a_cycle_to_the_run_s_own_agent_and_its_hook_starts_nothing_before(self):
        run = self.dir / "it's here"
        run.mkdir(parents=True)
        hooks = conductor.stop_hook(self.dir / "no-such-tool.py", run)["hooks"]
        command, = {hook["command"] for groups in hooks.values() for group in groups for hook in group["hooks"]}
        look = lambda: subprocess.run(command, shell=True, capture_output=True).returncode
        self.assertEqual(look(), 0)
        conductor.publish_locked(run, "stop")
        self.assertNotEqual(look(), 0, "only now it asks the tool, which isn't there")
        self.assertIsNone(conductor.give_stop(run, {"agent_id": "a helper"}))
        self.assertEqual(conductor.give_stop(run, {}), {"decision": "block", "reason": conductor.STOPPING})
        conductor.publish_locked(run, "stop")
        self.assertIsNone(conductor.give_stop(run, {}), "it knows")
        self.assertEqual(look(), 0)
        (run / conductor.GIVEN).unlink()  # the loop ends the cycle
        for line, left in (("stop", True), ("-1", True), ("0", True), ("+0", True), ("+1", False)):
            conductor.publish_locked(run, line)
            self.assertEqual((run / conductor.STOP).exists(), left, line)
        self.assertIsNone(conductor.give_stop(run, {}), "taken back")
    def test_a_question_takes_only_its_own_answers(self):
        conductor.append_event(self.dir, type="cycle", item="007", needsVerdict=True, deadline=time.time() + 600,
                               answers=["finished", "continue", "waiting"])
        self.assertEqual(conductor.answers(conductor.pending(self.dir)), ("finished", "continue", "waiting"))
        status, _, err = call("decide", self.dir, 1, "stop", "--reason", "made up")
        self.assertEqual(status, 2)
        self.assertIn("takes finished or continue or waiting, not stop", err)
        self.assertEqual(call("decide", self.dir, 1, "waiting", "--reason", "its last proof is queued")[0], 0)
        self.ask()  # a compaction names no answers: continue or stop
        self.assertEqual(call("decide", self.dir, 2, "finished", "--reason", "made up")[0], 2)

    def test_ask_prints_the_verdict_and_its_reason_or_none_after_the_deadline(self):
        answer = threading.Timer(0.5, lambda: conductor.cmd_decide(self.dir, 1, "waiting", "its last proof  is queued"))
        answer.start()
        status, out, _ = call("ask", self.dir, "cycle", "--answers", "finished,continue,waiting", "--wait", 30,
                              "cycle=3", "item=007")
        answer.join()
        self.assertEqual((status, out.splitlines()[-1]), (0, "waiting\tits last proof is queued"))  # decide printed too
        asked = conductor.read_events(self.dir)[0]
        self.assertEqual((asked["cycle"], asked["item"]), (3, "007"), "an item stays text")
        self.assertEqual(call("ask", self.dir, "example", "--answers", "continue,stop", "--wait", 0.2)[1], "none\n")

    def test_at_the_deadline_an_answer_counts_by_when_it_was_checked_not_by_when_it_is_published(self):
        for n, (late, says) in enumerate(((False, "stop\tso it is"), (True, "none")), 1):
            with self.subTest(late=late), slow_answers() as (answer, through), contextlib.redirect_stdout(io.StringIO()):
                clock, answers = [1e9], []

                def sleep(seconds):  # the loop's. Its next look comes after the deadline
                    if late:
                        clock[0] += 60.002
                        answers.append(conductor.cmd_decide(self.dir, n, "stop", "so it is"))
                    else:
                        answers.append(answer(self.dir, n, "stop", "so it is").result)
                        clock[0] += 60
                with mock.patch.object(conductor, "time", types.SimpleNamespace(time=lambda: clock[0], sleep=sleep)):
                    said = call("ask", self.dir, "run", "--answers", "continue,stop", "--wait", 60)[1].splitlines()
                    through()
                    self.assertEqual([a if late else a(5) for a in answers], [0])
                self.assertIn(says, said)
                self.assertEqual(any("after its deadline" in line for line in said), late)

    def test_a_note_asks_nothing(self):
        call("note", self.dir, "cycle-start", "cycle=1", "item=901")
        self.assertIsNone(conductor.pending(self.dir))
        self.assertEqual(conductor.read_events(self.dir)[0]["type"], "cycle-start")

    def test_commands_cannot_be_taken_while_an_append_is_open(self):
        opened, resume, reading = threading.Event(), threading.Event(), threading.Event()

        def pause(path, *args, **kwargs):
            f = open(path, *args, **kwargs)
            if path == self.dir / "commands":
                opened.set()
                resume.wait(5)
            return f

        def take():
            reading.set()
            return conductor.cmd_commands(self.dir, 0)

        with mock.patch.object(conductor, "open", pause, create=True), ThreadPoolExecutor(3) as pool, \
                contextlib.redirect_stdout(io.StringIO()) as out:
            writing = pool.submit(self.send, "stop")
            try:
                self.assertTrue(opened.wait(2))
                readers = [pool.submit(take) for _ in range(2)]
                self.assertTrue(reading.wait(2))
                # Neither reader may unlink the file under the publisher.
                self.assertFalse(any(f.done() for f in readers))
            finally:
                resume.set()
            writing.result()
            # One reader takes the line. The other finds it taken and not acknowledged yet.
            taken = [r.exception() for r in readers]
            self.assertEqual(sorted(type(e).__name__ for e in taken), ["NoneType", "SystemExit"])
            self.assertEqual(out.getvalue().splitlines()[1:], ["stop"])

    def test_a_taken_batch_is_not_replayed_if_the_loop_dies_before_acknowledging(self):
        self.send("stop", "+2")
        watch = self.dir / "watch.json"
        watch.write_text(json.dumps(dict(legs=[{}])))
        token, *lines = call("commands", self.dir, "--leg", 1)[1].splitlines()
        self.assertEqual(lines, ["stop", "+2"])
        pending = self.dir / f"commands.1.{token}.pending"
        # Death before applying and a lost reply after applying are
        # indistinguishable. Replaying +2 could increase the count twice.
        self.send("stop")
        with self.assertRaisesRegex(SystemExit, "no acknowledgement"):
            call("commands", self.dir, "--leg", 1)
        self.assertEqual(pending.read_text(), "stop\n+2\n")
        self.assertEqual((self.dir / "commands").read_text(), "stop\n")
        self.assertEqual(call("commands", self.dir, "--leg", 1, "--ack", token, 2)[0], 0)
        self.assertEqual(pending.with_suffix(".applied-2").read_text(), "stop\n+2\n")
        second, line = call("commands", self.dir, "--leg", 1)[1].splitlines()
        self.assertEqual(line, "stop")
        watch.write_text(json.dumps(dict(legs=[{}, {}])))
        with self.assertRaisesRegex(SystemExit, "different run leg"):
            call("commands", self.dir, "--leg", 1, "--ack", second, 0)
        self.assertEqual(call("commands", self.dir, "--leg", 2)[1], "")
        self.assertTrue((self.dir / f"commands.1.{second}.pending").exists())
        with self.assertRaisesRegex(SystemExit, "no pending receipt"):
            call("commands", self.dir, "--leg", 2, "--ack", "999", 0)
        watch.unlink()
        with self.assertRaisesRegex(SystemExit, "different run leg"):
            call("commands", self.dir, "--leg", 1)
        self.send("   ")
        self.assertFalse((self.dir / "commands").exists())


class DecisionRecordTest(unittest.TestCase):
    """A verdict is also a decision: in a checkout, it goes into the run's decision record (decisions.py)."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.checkout = Path(tmp.name).resolve() / "checkout"
        self.dir = self.checkout / "llm-dlc/loop-summaries/prove-change"
        self.records = self.checkout / "llm-dlc/decisions"
        (self.checkout / "examples/901-made-up").mkdir(parents=True)
        self.start = conductor.append_event(self.dir, type="cycle-start", cycle=1, item="901")

    def ask(self, seconds=600):
        return conductor.append_event(self.dir, type="cycle", cycle=1, item="901", needsVerdict=True,
                                      answers=["finished", "continue", "waiting"], deadline=time.time() + seconds)["n"]

    def test_a_verdict_in_time_is_a_decision_the_user_can_review_afterwards(self):
        status, out, err = call("decide", self.dir, self.ask(), "finished", "--reason", "every claim has its answer")
        self.assertEqual((status, err), (0, ""))
        self.assertIn("recorded as prove-change-D001", out)
        d = decisions.fold(decisions.read("prove-change", self.records))["prove-change-D001"]
        self.assertEqual((d["state"], d["decision"]["option"], d["decision"]["by"], d["review"]["state"]),
                         ("decided", "finished", "conductor", "unreviewed"))
        self.assertEqual((d["run"], d["context"]["files"], [o["id"] for o in d["options"]]),
                         (self.start["time"], ["examples/901-made-up"], ["finished", "continue", "waiting"]))
        self.assertIn("example 901", d["asked"]["question"])
        self.assertEqual(decisions.problems(self.records), [])
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(decisions.main(["review", "overturn", "prove-change-D001", "--note", "one claim is still open"],
                                            root=self.records), 0)
        self.assertEqual(decisions.problems(self.records), [])
        self.assertEqual(conductor.read_verdict(self.dir, 2)["verdict"], "finished", "the verdict's file is as it was")

    def test_a_verdict_of_medium_confidence_is_flagged_and_each_verdict_gets_its_own_number(self):
        call("decide", self.dir, self.ask(), "continue", "--reason", "a claim is open")
        self.assertIn("recorded as prove-change-D002",
                      call("decide", self.dir, self.ask(), "waiting", "--reason", "its proof is queued", "--confidence", "medium")[1])
        d = decisions.fold(decisions.read("prove-change", self.records))["prove-change-D002"]
        self.assertEqual(d["review"], {"state": "flagged", "why": "medium-confidence"})

    def test_of_two_answers_at_once_one_counts_and_the_other_is_told_which(self):
        for wins, loses, broken in (("continue", "finished", None), ("finished", "continue", OSError("disk full"))):
            with self.subTest(wins=wins), slow_answers() as (answer, through), contextlib.redirect_stdout(io.StringIO()), \
                    contextlib.redirect_stderr(io.StringIO()) as err, \
                    mock.patch.object(conductor, "record_decision", side_effect=broken, wraps=conductor.record_decision) as record:
                n = self.ask()
                first = answer(self.dir, n, wins, "came first")
                second = conductor.cmd_decide(self.dir, n, loses, "came second")
                through()
                self.assertEqual((first.result(5), second), (0, 2))
                self.assertIn(f"event {n} already has its verdict: {wins}", err.getvalue())
                self.assertEqual([c.args[1:4] for c in record.call_args_list], [(conductor.numbered(self.dir, n), wins, "came first")])
                verdict = conductor.read_verdict(self.dir, n)
                self.assertEqual((verdict["verdict"], verdict["reason"]), (wins, "came first"))
                self.assertEqual(list(self.dir.glob("*.tmp")), [])
        made = decisions.fold(decisions.read("prove-change", self.records))
        self.assertEqual([d["decision"]["option"] for d in made.values()], ["continue"], "the second record failed, and its verdict stands")

    def test_a_late_verdict_decided_nothing_and_is_not_recorded(self):
        self.assertEqual(call("decide", self.dir, self.ask(seconds=-1), "finished", "--reason", "too late")[0], 0)
        self.assertEqual(decisions.record_names(self.records), [])

    def test_an_unsaved_assessment_or_row_leaves_the_verdict_and_receipt_in_place(self):
        n = self.ask()
        broken = {}
        broken["cycle"] = broken
        with contextlib.redirect_stderr(io.StringIO()):
            conductor.keep_assessment(self.dir, n, broken)
        with mock.patch.object(conductor.decided, "save", side_effect=OSError("disk full")):
            status, out, err = call("decide", self.dir, n, "continue", "--reason", "still moving")
        self.assertEqual((status, conductor.read_verdict(self.dir, n)["verdict"]), (0, "continue"))
        self.assertIn("recorded as prove-change-D001", out)
        self.assertIn("what it looked at was not saved", err)

    def test_a_record_that_cant_be_written_does_not_hold_the_verdict_back(self):
        self.records.parent.mkdir(parents=True, exist_ok=True)
        self.records.write_text("a file where the records' folder would be")
        status, _, err = call("decide", self.dir, self.ask(), "finished", "--reason", "done")
        self.assertEqual(status, 0)
        self.assertIn("the verdict stands", err)
        self.assertEqual(conductor.read_verdict(self.dir, 2)["verdict"], "finished")

    def test_a_run_directory_outside_a_checkout_has_no_record(self):
        self.assertIsNone(conductor.decision_record(self.checkout / "run"))



class Compactions(unittest.TestCase):
    """The watch over a turn that compacts, without a loop."""

    def setUp(self):
        self.dir = Path(self.enterContext(tempfile.TemporaryDirectory())) / "single-one"
        self.dir.mkdir()
        self.enterContext(mock.patch.object(compaction_watch, "LOOK", 0.005))
        self.commit = self.enterContext(mock.patch.object(compaction_watch.scratch_newer, "last_commit"))
        self.commit.return_value = {"change": "a", "at": 0}
        self.files = {f"LOOP_WATCH_{name}": str(self.dir / name) for name in ("NOTES", "MARK", "PID")}
        self.history = mock.Mock()
        self.copied = self.enterContext(mock.patch.object(compaction_watch.scratch_copy, "now"))

    def watch(self, **environ):
        watch = compaction_watch.Watch(self.dir, "a", lambda text: None, self.history, {**self.files, **environ})
        self.addCleanup(watch.turn_ended)
        return watch

    def ask(self, watch, answer=None, trigger="auto"):
        """One compaction. Its question, answered with ANSWER, or None if it asked nothing."""
        before, waiter = len(conductor.read_events(self.dir)), watch.waiter
        watch.compacted(trigger, 600000, " at 600000 tokens", 7)
        until = time.time() + 2
        while watch.waiter is not waiter and len(conductor.read_events(self.dir)) == before and time.time() < until:
            time.sleep(0.001)
        asked, = conductor.read_events(self.dir)[before:] or [None]
        if asked and answer:
            conductor.verdict_path(self.dir, asked["n"]).write_text(json.dumps({"verdict": answer, "reason": "so it is"}))
            watch.waiter.join(2)
        return asked

    def test_every_compaction_asks_and_says_when_the_work_was_last_committed(self):
        watch, at = self.watch(), time.time() - 7500
        self.assertIsNone(self.ask(watch, trigger="manual"))
        for commit, since, says in (({"change": "a", "at": at}, False, "No commit since the cycle began. The last one is 2 h 05 min old"),
                                    ({"change": "b", "at": at}, True, "It has committed since the last question, last 2 h 05 min ago"),
                                    ({"change": "b", "at": at}, False, "No commit since the last question"),
                                    (None, None, "The last commit couldn't be read"),
                                    ({"change": "c", "at": at}, True, "It has committed since the last question")):
            self.commit.return_value = commit
            asked = self.ask(watch, "continue")
            self.assertEqual((asked["commitSince"], asked["topLevelToolCalls"]), (since, 7))
            self.assertIn(says, asked["question"])
            self.assertNotIn("scratch", asked["question"])
        self.assertEqual(Path(self.files["LOOP_WATCH_NOTES"]).read_text().splitlines()[:2],
                         ["compacted with no commit at 600000 tokens; the conductor let the turn go on: so it is",
                          "compacted after a commit at 600000 tokens; the conductor let the turn go on: so it is"])
        with mock.patch.object(compaction_watch.scratch_copy, "newer",
                               return_value=[{"folder": "dev", "lines": 1200, "files": 3, "changed": "2026-12-25T10:00:00Z"}]):
            self.assertIn("newer than its last commit: dev (1,200 lines, changed ", self.ask(watch)["question"])
        self.assertIsNone(self.ask(watch), "one question is open")
        watch.turn_ended()
        self.assertEqual(self.copied.call_args_list, [mock.call(self.dir, "a compaction")] * 7, "the scratch is copied each time")
        self.assertEqual(conductor.read_events(self.dir)[-1]["type"], "withdrawn")
        self.assertEqual([call.args[2] for call in self.history.question.call_args_list], [False, True, False, None, True, False])
        self.assertEqual([call.args[1] for call in self.history.decision.call_args_list], ["continue"] * 5 + ["withdrawn"])

    def test_a_compaction_asks_after_its_copy_and_leaves_a_stop_that_stands(self):
        order, said = [], []
        self.copied.side_effect = lambda *args: order.append([e["type"] for e in conductor.read_events(self.dir)]) or "made up: no copy"
        conductor.publish_locked(self.dir, "stop")
        watch = compaction_watch.Watch(self.dir, "a", said.append, None, {**self.files, "LOOP_WATCH_STOP": "yes"})
        for answer, commit, since in (("continue", "a", False), (None, "b", True), ("continue", "b", False)):  # only the second comes after a commit
            watch.patience, self.commit.return_value = 900 if answer else 0, {"change": commit, "at": 0}
            asked = self.ask(watch, answer)
            self.assertEqual((asked["type"], asked["commitSince"]), ("compaction", since), "a failed copy keeps nobody from asking")
            watch.waiter.join(2)
            self.assertFalse(watch.waiter.is_alive())
            self.assertTrue((self.dir / conductor.STOP).exists(), "neither `continue` nor silence takes it back")
        self.assertEqual(order, [[], ["compaction"], ["compaction"] * 2], "each copy comes before its question")
        self.assertEqual(said.count("made up: no copy"), 3)

    def test_only_a_turn_that_can_not_be_told_is_ended_by_a_stop(self):
        mark, pid = Path(self.files["LOOP_WATCH_MARK"]), Path(self.files["LOOP_WATCH_PID"])
        with mock.patch.object(compaction_watch, "tree", side_effect=lambda pid: [pid]), mock.patch.object(compaction_watch.os, "kill") as kill:
            pid.write_text("4000000\n")
            self.assertTrue(self.ask(self.watch(LOOP_WATCH_STOP="yes"), "stop")["takesStop"])
            self.assertFalse(mark.exists() or kill.called, "its agent is told, and the loop ends as after any last cycle")
            self.ask(self.watch(), "stop")
            kill.assert_called_once_with(4000000, compaction_watch.signal.SIGTERM)
            self.assertIn("and the conductor said stop: so it is", mark.read_text())
            kill.reset_mock(), mark.unlink()
            late, event = self.watch(), conductor.read_events(self.dir)[-1]  # its answer and the end of the turn come together
            late.over.set()
            late._settle(event, "compacted", None)
            self.assertTrue(mark.exists() and not kill.called, "over already, but the loop still stops")

    def test_the_replay_reads_what_the_loop_logs_now_and_what_it_logged_before(self):
        spec = importlib.util.spec_from_file_location("compactions", Path(__file__).parents[2] / "replays/compactions/component.py")
        spec.loader.exec_module(replay := importlib.util.module_from_spec(spec))
        lines = ["cycle 1: the instruction is made up"]
        for said in ("", "compacted with no commit at 9 tokens", "compacted after a commit at 9 tokens", "compacted at 9 tokens"):
            lines += ["compacted (auto) at 9 tokens"] + ([f"{said}: asking the conductor (event 2), for up to 900 s", "the conductor says stop: x"] if said else [])
        log = "".join(f"[2026-12-25 12:00:{n:02d}] {line}\n" for n, line in enumerate([*lines, "cycle 1: committed"]))
        (_, turn, recorded), = replay.turns("made-up", log)
        self.assertEqual([row["committed"] for row in turn["compactions"]], [True, False, True, None])
        self.assertEqual(recorded, {"asks": [False, True, True, True]})

    def test_silence_lets_the_turn_go_on(self):
        watch = self.watch(FEATURE_LOOP_CONDUCTOR_WAIT="0")
        watch.compacted("auto", 600000, "", 7, boundary="first")
        watch.waiter.join(5)
        self.assertFalse(watch.waiter.is_alive())
        self.assertFalse(watch.over.is_set())
        self.history.decision.assert_called_once_with(self.history.question.return_value, "timeout-continue")
        self.assertEqual([e["type"] for e in conductor.read_events(self.dir)], ["compaction"])
        late = conductor.append_event(self.dir, type="compaction", needsVerdict=True, deadline=time.time() - 1)
        self.assertEqual(call("decide", self.dir, late["n"], "stop", "--reason", "too late")[0], 0)
        watch._settle(late, "compacted", None)
        self.assertTrue(Path(self.files["LOOP_WATCH_NOTES"]).exists())
        self.assertEqual(Path(self.files["LOOP_WATCH_NOTES"]).read_text().count("no verdict came from the conductor"), 2)
        self.assertFalse(Path(self.files["LOOP_WATCH_MARK"]).exists())
        self.assertEqual([call.args[1] for call in self.history.decision.call_args_list], ["timeout-continue"] * 2)

    def test_turn_end_uses_the_final_locked_answer_or_withdraws_the_question(self):
        import fcntl

        read, append = conductor.read_verdict, conductor.append_event
        for written, expected in ((99, "stop"), (100, "withdrawn"), (None, "withdrawn")):
            event = append(self.dir, type="compaction", needsVerdict=True, deadline=100)
            watch = self.watch(LOOP_WATCH_STOP="yes")
            watch.over.set()
            seen = []

            def locked():
                with (self.dir / "commands.lock").open("a") as other:
                    self.assertRaises(BlockingIOError, fcntl.flock, other, fcntl.LOCK_EX | fcntl.LOCK_NB)

            def observe(directory, n, *deadline):
                if seen:
                    locked()
                seen.append(deadline)
                answer = read(directory, n, *deadline)
                if len(seen) == 1 and written is not None:
                    # The first read missed an answer accepted just before the final look.
                    with (directory / "commands.lock").open("a") as writer:
                        fcntl.flock(writer, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        path = conductor.verdict_path(directory, n)
                        path.write_text(json.dumps(dict(verdict="stop", reason="done")))
                        os.utime(path, (written, written))
                return answer

            def withdraw(*args, **kwargs):
                locked()
                return append(*args, **kwargs)

            with self.subTest(written=written), mock.patch.object(conductor, "read_verdict", observe), \
                    mock.patch.object(conductor, "append_event", withdraw):
                watch._settle(event, "compacted", event["n"])
                self.assertEqual(seen, [(), (100,)])
                self.history.decision.assert_called_with(event["n"], expected)
                withdrawals = [e["event"] for e in conductor.read_events(self.dir)[event["n"]:] if e["type"] == "withdrawn"]
                self.assertEqual(withdrawals, [event["n"]] if expected == "withdrawn" else [])
                self.assertFalse(Path(self.files["LOOP_WATCH_MARK"]).exists())


if __name__ == "__main__":
    unittest.main()
