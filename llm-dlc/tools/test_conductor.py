#!/usr/bin/env python3
"""Tests for conductor.py: the events a moonshot loop asks its conductor about, and the verdicts that answer them.
Run: python3 llm-dlc/tools/test_conductor.py"""
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from factory.briefs import conductor
import decisions
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


def call(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        status = conductor.main([str(a) for a in argv])
    return status, out.getvalue(), err.getvalue()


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
        import threading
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
        for line, left in (("stop", True), ("-1", True), ("0", False), ("stop", True), ("+1", False)):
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
        import threading
        answer = threading.Timer(0.5, lambda: conductor.cmd_decide(self.dir, 1, "waiting", "its last proof  is queued"))
        answer.start()
        status, out, _ = call("ask", self.dir, "cycle", "--answers", "finished,continue,waiting", "--wait", 30,
                              "cycle=3", "item=007")
        answer.join()
        self.assertEqual((status, out.splitlines()[-1]), (0, "waiting\tits last proof is queued"))  # decide printed too
        asked = conductor.read_events(self.dir)[0]
        self.assertEqual((asked["cycle"], asked["item"]), (3, "007"), "an item stays text")
        self.assertEqual(call("ask", self.dir, "example", "--answers", "continue,stop", "--wait", 0.2)[1], "none\n")

    def test_a_note_asks_nothing(self):
        call("note", self.dir, "cycle-start", "cycle=1", "item=901")
        self.assertIsNone(conductor.pending(self.dir))
        self.assertEqual(conductor.read_events(self.dir)[0]["type"], "cycle-start")

    def test_commands_cannot_be_taken_while_an_append_is_open(self):
        import threading
        from concurrent.futures import ThreadPoolExecutor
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


if __name__ == "__main__":
    unittest.main()
