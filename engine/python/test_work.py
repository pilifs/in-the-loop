"""The client alone, with recorded answers in place of the program."""
import json
import subprocess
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
                         {"answer": {"command": "x", "state": "started", "answer": None, "from": ["recorded"]}})
        self.assertEqual(itl_work.settle("c", "e", "r", "retry", {"n": 1}, after=2)["settle"]["after"], 2)

    def test_an_unknown_outcome_is_repeated_with_the_same_request(self):
        reply = {"request": "r", "head": "h", "repeated": True, "replies": [{"changed": True}]}
        done = (0, json.dumps(reply).encode(), "itl: warning: slow disk\n")
        work = self.work((7, b"", "itl: busy. Repeat with --id r\n"), (-9, b"", ""), (0, b'{"replies":', ""), done, by="me", attempts=4)
        self.assertEqual(work.one(itl_work.PAUSE, id="r"), {"changed": True})
        self.assertEqual(len({text for _, text in self.calls}), 1)
        self.assertEqual(json.loads(self.calls[0][1])["by"], "me")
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

    def test_pages_are_joined_and_a_missing_event_is_none(self):
        pages = [(0, json.dumps({"events": [1, 2], "after": 2}).encode(), ""), (0, b'{"events":[3],"after":null}', "")]
        work = self.work(*pages)
        self.assertEqual(list(work.events(consumer="c", run="a")), [1, 2, 3])
        self.assertEqual(self.calls[1][0], ["work", "list", "--consumer", "c", "--key", "run=a", "--limit", "500", "--after", "2"])
        self.assertIsNone(self.work((6, b"", "itl: unknown: no event e\n")).show("e"))


if __name__ == "__main__":
    unittest.main()
