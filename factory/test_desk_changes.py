"""Compare actual desk renderings of invented journal and writer positions."""
from dataclasses import replace
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import run
from factory.base.refs import key
from factory.commands import pairs as commands
from factory.rules import desk_changes, pairs
from factory.services import pair_evidence

BASE, REV, LINE, JOURNAL = (c * 40 for c in "abcd")


class Board:
    def __init__(self):
        self.events, self.bindings = [], {}

    def pair(self, name):
        ids = []
        for role in ("worker", "reviewer"):
            seat = name + "-" + role[0]
            member = key(["assignment", seat, "map", name])
            self.bindings[member] = pairs.Binding(member, True, 1, seat, active_generation=1)
            self.add(member, "PairAssigned", member, seat=seat, role=role, team="map", round=name)
            ids.append(member)
        return ids

    def add(self, member, kind, identity=None, **fields):
        seq = len(self.events) + 1
        self.events.append(pairs.Fact(seq, identity or key([member, seq]), kind, member, at=seq,
                                      actor=self.bindings[member].owner, **fields))

    def report(self, member, state):
        self.add(member, "PairHandoff", state=state, base=BASE, revision=REV, phase="patch", report=True)

    def close(self, member):
        self.add(member, "PairHandoff", key(["closed", member]), state="closed", phase="done")
        self.bindings[member] = pairs.Binding(member, False)

    def read(self, inclusion="outside", *, failed=False, lost=False, hold=False, clock=100, line=LINE):
        head = key([[e.id for e in self.events], [b.generation for b in self.bindings.values()]])
        cut = pairs.Journal("1"*32, head, len(self.events), tuple(self.events), tuple(self.bindings.values()))
        if lost:
            cut = pairs.Journal("1"*32, "", 0, problem="journal-unavailable")
        writer = pairs.Writer(line, JOURNAL, (pairs.Inclusion(REV, inclusion),))
        if failed:
            writer = pairs.Writer("", "", problem="writer-unavailable")
        return pairs.evaluate(cut, writer, clock, landing_hold=hold)


def changes(a, b):
    return desk_changes.compare(a, b)


class Comparison(unittest.TestCase):
    def test_later_review_hold_writer_gap_recovery_and_earlier_input(self):
        b = Board()
        w, r = b.pair("one")
        b.report(w, "handoff")
        waiting = b.read()
        b.report(r, "reviewed")
        ready = b.read()
        delta = changes(waiting, ready)
        self.assertEqual(delta["counts"], {"new": 1, "no-longer-observed": 1})
        self.assertEqual(delta["rounds"][0]["after"]["review"], "observed-match")
        hold = changes(ready, b.read(hold=True))
        self.assertEqual(hold["counts"], {"changed": 1})
        self.assertEqual(hold["after"]["landingWait"], "landing-hold")
        self.assertEqual(hold["actions"][0]["after"]["group"], "landing-hold")
        gap = b.read(failed=True)
        missing = changes(ready, gap)
        self.assertTrue(missing["partial"])
        self.assertEqual(missing["counts"], {"unverified": 1, "new": 1})
        restored = changes(gap, ready)
        self.assertEqual(restored["after"]["gaps"], [])
        self.assertEqual(restored["clearedGaps"], missing["addedGaps"])
        self.assertIn("writer-unavailable", restored["clearedGaps"])
        reverse = changes(ready, waiting)
        self.assertEqual(reverse["workOrder"], "reversed")
        self.assertTrue(reverse["partial"])
        self.assertNotIn("closed", reverse["counts"])

    def test_partial_close_group_member_swap_and_complete_close(self):
        b = Board()
        w, r = b.pair("one")
        b.report(w, "handoff")
        before = b.read("indirect")
        b.close(r)
        replacement = b.pair("two")
        b.close(replacement[1])
        b.report(replacement[0], "handoff")
        after = b.read("indirect")
        for side in (before, after):
            self.assertEqual(len(side["comingUp"]["rows"][0]["members"]), 2)
        delta = changes(before, after)
        group, = delta["groups"]
        self.assertEqual((len(group["added"]), len(group["removed"])), (1, 1))
        closed = {p["assignment"] for row in delta["rounds"] for p in row["after"]["seats"].values()
                  if p["cleanup"] == "closed"}
        self.assertEqual(closed, {r, replacement[1]})
        observed = {a["subject"] for row in after["rounds"] for a in row["actions"]}
        self.assertEqual(observed, set(group["after"]["members"]))
        self.assertFalse(any(x["status"] == "closed" for x in delta["rounds"]))
        self.assertEqual(delta["counts"]["closed"], 1)
        b.close(w)
        last = changes(after, b.read("indirect"))
        self.assertEqual([x["after"]["round"] for x in last["rounds"] if x["status"] == "closed"], ["one"])
        # A fork with an incompatible prefix cannot establish a close on this history.
        b.events[2] = replace(b.events[2], phase="different")
        fork = changes(after, b.read("indirect"))
        self.assertEqual(fork["workOrder"], "inconsistent-history")
        self.assertIn("unverified", fork["counts"])
        self.assertNotIn("closed", fork["counts"])

    def test_loss_of_binding_preserves_the_earlier_check_and_returns_do_not_disappear(self):
        b = Board()
        w, r = b.pair("one")
        b.report(w, "handoff")
        b.add(r, "PairBoundary", point="stop")
        b.add(r, "PairAdvice", point="checkpoint")
        b.bindings[r] = replace(b.bindings[r], held=(b.events[-1].id,))
        before = b.read()
        del b.bindings[r]
        lost = b.read()
        result = changes(before, lost)
        self.assertEqual(result["after"]["roster"], "unknown")
        self.assertEqual({a["before"]["reason"] for a in result["actions"] if a["status"] == "unverified"},
                         {"review", "check-return"})
        self.assertIn("check-holding", {a["after"]["reason"] for a in result["actions"] if a["after"]})

    def test_replacement_without_an_event_and_disappearance_are_not_resolution(self):
        b = Board()
        w, r = b.pair("one")
        b.report(w, "handoff")
        first = b.read()
        b.bindings[r] = replace(b.bindings[r], owner="other", generation=2, active_generation=2)
        delta = changes(first, b.read())
        self.assertEqual(delta["workOrder"], "different-head-at-same-sequence")
        self.assertIn("owner-changed", [s["status"] for s in delta["rounds"][0]["seats"]])
        self.assertEqual(delta["counts"]["unverified"], 1)
        for new in [b.read(lost=True), Board().read()]:
            gap = changes(first, new)
            self.assertTrue(gap["lostCoverage"])
            self.assertEqual(gap["counts"], {"unverified": 1})
            self.assertEqual(gap["rounds"][0]["status"], "no-longer-observed")

    def test_clock_line_and_repeated_report_quiet_even_with_many_open_checks(self):
        b = Board()
        for n in range(49):
            w, r = b.pair(str(n))
            b.report(w, "handoff")
        before = b.read()
        for other in (before, b.read(clock=9000, line="a"*40)):
            result = changes(before, other)
            self.assertEqual(result["counts"], {"still-open": 49})
            self.assertEqual(result["groups"], [])
        b.report(w, "handoff")
        self.assertEqual(changes(before, b.read())["counts"], {"still-open": 49})
        b.report(r, "reviewed")
        after = b.read()
        result = changes(before, after)
        answer = commands.change_lines(result)
        self.assertIn("48 unchanged open", run.render(answer))
        self.assertIn("48-r", run.render(answer))
        full = run.render(answer, full=True)
        subjects = {a["subject"] for row in after["rounds"] for a in row["actions"]}
        self.assertEqual({a["subject"] for a in result["actions"] if a["after"]}, subjects)
        for identity in subjects:
            self.assertIn(identity, full)


class Interface(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.a, self.b = self.path / "a", self.path / "b"
        self.board = Board()
        w, _ = self.board.pair("one")
        self.board.report(w, "handoff")
        self.write(self.a, self.board.read())

    def write(self, path, body):
        path.write_text(body if isinstance(body, str) else json.dumps(body))
        path.chmod(0o600)

    def invoke(self):
        output = []
        with patch.object(pair_evidence, "read", side_effect=AssertionError), \
                patch("factory.services.pairs.Pairs", side_effect=AssertionError):
            result = run.run(["pairs", "changes", str(self.a), str(self.b), "--json"],
                             out=output.append, err=output.append)
        return result, output[0]

    def test_offline_only_and_no_private_input_in_errors(self):
        self.write(self.b, self.board.read())
        code, answer = self.invoke()
        self.assertEqual(code, 0, answer)
        self.assertEqual(json.loads(answer)["counts"], {"still-open": 1})
        self.write(self.b, self.board.read(failed=True))
        self.assertEqual(self.invoke()[0], 3)
        for bad in ('{"bad":1,"bad":2}', '{"bad":NaN}', '['*1300+']'*1300,
                    {"schema": "other"}, dict(self.board.read(), policy="other")):
            self.write(self.b, bad)
            self.assertEqual(self.invoke()[0], 2)
        for mutate in ("repository", "duplicate", "name", "prose", "bool", "membership", "close", "gap"):
            d = self.board.read()
            row = d["rounds"][0]
            if mutate == "repository":
                d["cut"]["repository"] = "2"*32
            if mutate == "duplicate":
                row["actions"].append(row["actions"][0])
            if mutate == "name":
                row["team"] = "PRIVATE\n\x1b[31m"
            if mutate == "prose":
                row["actions"][0]["next"] = "PRIVATE " + "x"*100000
            if mutate == "bool":
                row["seats"][0]["generation"] = True
            if mutate == "membership":
                d["comingUp"]["rows"][0]["members"].clear()
            if mutate == "close":
                row["seats"][0]["cleanup"] = "closed"
            if mutate == "gap":
                d["coverage"]["roster"] = "unknown"
            self.write(self.b, d)
            code, text = self.invoke()
            self.assertEqual(code, 2, mutate)
            self.assertNotIn("PRIVATE", text)
            self.assertNotIn(str(self.path), text)

    def test_nonregular_files_and_readable_by_others_are_refused(self):
        self.b.symlink_to(self.a)
        self.assertEqual(self.invoke()[0], 2)
        self.b.unlink()
        os.mkfifo(self.b, 0o600)
        self.assertEqual(self.invoke()[0], 2)
        self.b.unlink()
        self.assertEqual(self.invoke()[0], 2)
        self.write(self.b, self.board.read())
        self.b.chmod(0o644)
        self.assertEqual(self.invoke()[0], 2)
