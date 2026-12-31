"""The client alone, with recorded answers in place of the program."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

import itl_work
from itl_work import Conflict, Invalid, Refused, Unavailable, Unrecorded, Work


class Client(unittest.TestCase):
    def work(self, *answers, **options):
        """Give each call the next answer, and keep what it was asked."""
        self.calls, answers = [], list(answers)

        def run(args, text, directory, timeout):
            self.calls.append((args[1:], text))
            answer = answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer

        return Work(run=run, wait=0, **options)

    def test_changes_leave_out_what_was_not_given(self):
        self.assertEqual(itl_work.claim("c", 5), {"claim": {"consumer": "c", "seconds": 5}})
        self.assertEqual(itl_work.answer("x", "started", states=["recorded"]),
                         {"answer": {"command": "x", "state": "started", "from": ["recorded"]}})
        self.assertEqual(itl_work.settle("c", "e", "r", "retry", "why", after=2)["settle"],
                         {"consumer": "c", "event": "e", "claim": "r", "outcome": "retry", "note": "why", "after": 2})
        self.assertEqual(itl_work.record("e", "Note", 2, "i", actor=itl_work.UNKNOWN, inputs=("a", itl_work.there("j", "b"))),
                         {"record": {"id": "e", "kind": "Note", "version": 2, "item": "i", "actor": {"kind": "unknown"},
                                     "inputs": ["a", {"in": "j", "id": "b"}]}})
        for still in ({"item": "i", "generation": 0}, {"name": "n", "generation": 1}, {"command": "x", "state": ["recorded"]},
                      {"keys": {"run": "r"}, "after": 0}):
            self.assertEqual(itl_work.check(**still)["check"], still)
        self.assertEqual(itl_work.check(event="e", consumer="c", state=["retry"], tries=2)["check"], {"event": "e", "consumer": "c", "state": ["retry"], "try": 2})
        with self.assertRaises(TypeError):
            itl_work.record("e", "Note", 1, "i")  # Who did it and what it is based on are never left out by accident.

    def test_a_time_has_one_form(self):
        moment = datetime(2026, 12, 23, 5, 33, 20, 125999, timezone(timedelta(hours=2)))
        self.assertEqual(itl_work.utc(moment), "2026-12-23T03:33:20.125Z")
        with self.assertRaises(Invalid):
            itl_work.utc(datetime(2026, 12, 23))  # noqa: DTZ001  The missing zone is the case.

    def test_an_unknown_outcome_is_repeated_with_the_same_request(self):
        reply = {"request": "r", "head": "h", "repeated": True, "replies": [{"changed": True}]}
        done = (0, json.dumps(reply).encode(), "itl: warning: slow disk\n")
        work = self.work((7, b"", "itl: busy. Repeat with --id r\n"), (-9, b"", ""), (0, b'{"replies":', ""), done, by=itl_work.service("me"), code="v1", attempts=4)
        self.assertEqual(work.one(itl_work.PAUSE, id="r"), {"changed": True})
        self.assertEqual(len({text for _, text in self.calls}), 1)
        sent = json.loads(self.calls[0][1])
        self.assertEqual((sent["by"], sent["code"]), ({"kind": "service", "id": "me", "known": "process"}, "v1"))
        for bad in (None, {}, {**reply, "request": "other"}, {**reply, "head": None},
                    {**reply, "replies": []}, {**reply, "replies": [{}]}, {**reply, "repeated": "no"}):
            with self.subTest(reply=bad):
                work = self.work((0, json.dumps(bad).encode(), ""), done)
                self.assertEqual(work.apply(itl_work.PAUSE, id="r"), reply)
                self.assertEqual(self.calls[0], self.calls[1])
        # An unavailable retry cannot settle what happened on the first attempt.
        work = self.work(subprocess.TimeoutExpired("itl", 1), FileNotFoundError("itl"))
        with self.assertRaises(Unrecorded) as caught:
            work.apply(itl_work.PAUSE)
        self.assertEqual(caught.exception.request, json.loads(self.calls[0][1]))
        self.assertTrue(caught.exception.request["id"])
        work = self.work(*[subprocess.TimeoutExpired("itl", 1)] * 2, attempts=2)
        with self.assertRaises(Unrecorded) as caught:
            work.apply(itl_work.PAUSE, id="r")
        self.assertEqual(caught.exception.request, {"id": "r", "changes": [{"pause": {}}]})

    def test_a_list_says_what_was_asked_for(self):
        page = (0, b'{"events":[],"after":null}', "")
        work = self.work(page, page)
        self.assertEqual(list(work.events(consumer="c", state=["retry", "blocked"], newest=True, data=False, run="r")), [])
        self.assertEqual(self.calls[0][0], ["work", "list", "--consumer", "c", "--state", "retry,blocked", "--newest", "--no-data", "--key", "run=r", "--limit", "500"])
        self.assertEqual(list(work.events(command_state="recorded", limit=3)), [])
        self.assertEqual(self.calls[1][0], ["work", "list", "--command-state", "recorded", "--limit", "3"])
        with self.assertRaises(Invalid):
            list(work.events(run=None))

    def test_every_other_failure_raises_at_once(self):
        for attempts in (0, -1, 1.5):
            with self.assertRaises(ValueError):
                self.work(attempts=attempts)
        for code, kind in ((2, Unavailable), (3, Invalid), (5, Conflict), (6, Refused)):
            with self.subTest(code), self.assertRaises(kind) as caught:
                self.work((code, b"", "itl: leaseLost: claim r is gone\n")).apply(itl_work.PAUSE)
            self.assertEqual(str(caught.exception), "leaseLost: claim r is gone")
        self.assertEqual(caught.exception.reason, "leaseLost")
        with self.assertRaises(Unavailable):
            self.work(FileNotFoundError("itl")).status()
        # An explicit empty ID must reach validation, never become a fresh request.
        with self.assertRaises(Invalid):
            self.work((3, b"", "invalid ID")).apply(itl_work.PAUSE, id="")
        self.assertEqual(json.loads(self.calls[0][1])["id"], "")
        cycle = []
        cycle.append(cycle)
        for value in ({1: 2}, float("nan"), {"a": [{None: 1}]}, object(), cycle):
            with self.assertRaises(Invalid):
                self.work().apply(itl_work.put("n", value, 0))

    def test_an_older_program_gets_each_request_in_a_command_of_its_own(self):
        def answer(id):
            return 0, json.dumps({"request": id, "head": "h", "repeated": False, "replies": [{"changed": True}]}).encode(), ""

        with tempfile.TemporaryDirectory() as folder:
            program = Path(folder) / "itl"
            program.write_text("#!/bin/sh\necho 'itl: apply reads its request from stdin. See itl work --help' >&2\nexit 2\n")
            program.chmod(0o755)
            with self.work(answer("a"), answer("b"), program=str(program)).writer() as writer:
                # The first request does not fit into the pipe, so the program has ended before all of it was written.
                writer.apply(itl_work.put("name", "x" * 100_000, 0), id="a")
                writer.apply(itl_work.PAUSE, id="b")
        self.assertEqual([words for words, _ in self.calls], [["work", "apply"]] * 2)

    def test_a_streaming_writer_drains_warnings_allows_no_timeout_and_recovers_from_bad_output(self):
        import sys
        script = """
import json, pathlib, signal, sys
# The request and the warnings may each fill a pipe before the other side reads.
signal.alarm(5)
sys.stderr.write("warning" * 50000 + "\\n")
sys.stderr.flush()
signal.alarm(0)
marker = pathlib.Path(sys.argv[0]).with_name("bad-once")
for line in sys.stdin:
    req = json.loads(line)
    rid = req["id"]
    if rid == "warn":
        for i in range(2000):
            print(f"itl: warning: slow disk {i:04d} " + "x" * 40, file=sys.stderr)
        sys.stderr.flush()
    if rid == "bad" and not marker.exists():
        marker.touch()
        print("not-json", flush=True)
        continue
    if rid in ("mismatch", "partial", "refused", "invalid", "unknown"):
        error = {"error": "stateMoved: retry later", "request": "another" if rid == "mismatch" else rid}
        if rid in ("invalid", "unknown"):
            error["request"] = None
        if rid != "partial":
            error["status"] = 3 if rid == "invalid" else 6
        print(json.dumps(error), flush=True)
        continue
    if rid == "crash":
        print("itl: damaged journal", file=sys.stderr)
        sys.exit(2)
    print(json.dumps({"request": rid, "head": "h", "repeated": False, "replies": [{"changed": True}]}), flush=True)
"""
        with tempfile.TemporaryDirectory() as folder:
            program = Path(folder) / "itl"
            program.write_text(f"#!{sys.executable}\n{script}")
            program.chmod(0o755)
            with Work(folder, program=str(program), timeout=None, attempts=2, wait=0).writer() as writer:
                self.assertEqual(writer.apply(itl_work.put("name", "x" * 500000, 0), id="first")["request"], "first")
                self.assertEqual(writer.apply(itl_work.PAUSE, id="warn")["request"], "warn")
                self.assertEqual(writer.apply(itl_work.PAUSE, id="bad")["request"], "bad")
                with self.assertRaises(Invalid):
                    writer.apply(itl_work.put("name", "\ud800", 0), id="invalid")
                for rid in ("mismatch", "partial", "unknown"):
                    with self.assertRaises(Unrecorded) as caught:
                        writer.apply(itl_work.PAUSE, id=rid)
                    self.assertEqual(caught.exception.request["id"], rid)
                with self.assertRaises(Refused) as caught:
                    writer.apply(itl_work.PAUSE, id="refused")
                self.assertEqual(caught.exception.reason, "stateMoved")
                with self.assertRaises(Unavailable) as caught:
                    writer.apply(itl_work.PAUSE, id="crash")
                self.assertEqual(str(caught.exception), "damaged journal")

    def test_pages_are_joined_and_a_missing_event_is_none(self):
        pages = [(0, json.dumps({"events": [1, 2], "after": 2}).encode(), ""), (0, b'{"events":[3],"after":null}', "")]
        work = self.work(*pages)
        self.assertEqual(list(work.events(consumer="c", run="a")), [1, 2, 3])
        self.assertEqual(self.calls[1][0], ["work", "list", "--consumer", "c", "--key", "run=a", "--limit", "500", "--after", "2"])
        self.assertIsNone(self.work((6, b"", "itl: unknown: no event e\n")).show("e"))


if __name__ == "__main__":
    unittest.main()
