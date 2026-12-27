"""Invented session events. No service, production journal, identity or log input."""
from copy import deepcopy
import hashlib
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.services import session_events as cuts


def ref(n):
    return f"{n:032x}"


REPO, REVISION = ref(500), "a" * 40
WHEN = "2026-12-27T00:00:00.000Z"
VISIBLE = b"made up\n"
DIGEST = hashlib.sha256(VISIBLE).hexdigest()


def say(n, kind, **facts):
    return cuts.event(kind, ref(n), repo=REPO, occurred=WHEN, actor={"kind": "unknown"}, **facts)


def turn(n, stream, boundary=1, generation=1, **prior):
    return [say(n, "CutObserved", stream=ref(stream), generation=generation, source=ref(1000 + n),
                boundary=boundary, **prior),
            say(n + 1, "CutSealed", observation=ref(n), normalizer=ref(201), redaction=ref(202),
                decisions=ref(203), length=len(VISIBLE), digest=DIGEST)]


def association():
    pins = [dict(cut=ref(2), activity=ref(41), basis="ambiguous", authors=[ref(61), ref(62)]),
            dict(cut=ref(4), childOf=ref(2), activity=ref(42), basis="unknown", authors=[])]
    return [*turn(1, 11), *turn(3, 12), say(5, "CutBindingPrepared", revision=REVISION, change=ref(40),
                                           attempt=ref(31), pins=pins),
            say(6, "CutGitObserved", revision=REVISION, attempt=ref(31), landing="c"*40, line="b"*40, outcome="accepted")]


class SessionEvents(unittest.TestCase):
    def test_git_outcomes_in_either_order_recover_exact_pins_and_keep_ambiguity(self):
        rows = association()
        join, = cuts.replay(REPO, rows).joins()
        rows[-2:] = reversed(rows[-2:])
        before = cuts.replay(REPO, rows)
        self.assertEqual(list(before.joins()), [join])
        with self.assertRaises(cuts.Gap):
            before.required(REVISION)
        view = cuts.replay(REPO, [*rows, join, join, *turn(7, 11, 2, previous=ref(2))])
        self.assertEqual(view.heads, {ref(11): ref(8), ref(12): ref(4)})
        self.assertFalse(list(view.joins()))
        a, b = view.required(REVISION)["pins"]
        self.assertEqual((a["cut"], b["cut"], b["childOf"]), (ref(2), ref(4), ref(2)))
        self.assertEqual((a["basis"], a["authors"], b["authors"]), ("ambiguous", [ref(61), ref(62)], []))
        self.assertEqual(view.cut(a["cut"])["digest"], view.cut(b["cut"])["digest"])
        self.assertNotEqual(view.cut(a["cut"])["source"], view.cut(b["cut"])["source"])
        rows[-2]["data"]["outcome"] = "refused"
        self.assertFalse(list(cuts.replay(REPO, rows).joins()))
        with self.assertRaises(cuts.Invalid):
            cuts.replay(REPO, [*rows, join])
        rows[-2]["data"]["revision"] = "d"*40
        with self.assertRaises(cuts.Conflict):
            cuts.replay(REPO, rows)

    def test_gaps_stop_a_seal_and_stale_writers_cannot_move_the_head(self):
        old = turn(1, 11)
        next_turn = turn(3, 11, 2, previous=ref(2))
        with self.assertRaises(cuts.Gap):
            cuts.replay(REPO, next_turn)
        gap = say(9, "CutGap", stream=ref(11), generation=1, reason="unreadable", previous=ref(2))
        missing = [*old, next_turn[0], gap]
        self.assertEqual(cuts.replay(REPO, missing).gaps, {ref(11): ref(9)})
        with self.assertRaises(cuts.Gap):
            cuts.replay(REPO, [*missing, next_turn[1]])
        successor = turn(5, 11, generation=2, previous=ref(2))
        self.assertFalse(cuts.replay(REPO, [*missing, *successor]).gaps)
        with self.assertRaises(cuts.Conflict):
            cuts.replay(REPO, [*old, *next_turn, *successor])
        with self.assertRaises(cuts.Conflict):
            cuts.replay(REPO, [*old, *turn(3, 11, 1, previous=ref(2))])

    def test_closed_fields_exact_envelopes_and_no_previous_body_in_a_turn(self):
        rows = association()
        for where, change in [(0, {"body": "invented"}), (0, {"stream": "unapproved"}),
                              (1, {"length": True}), (4, {"path": "private"}), (5, {"reason": "invented"})]:
            copy = deepcopy(rows)
            copy[where]["data"].update(change)
            with self.assertRaises(cuts.Invalid):
                cuts.replay(REPO, copy)
        for change in [dict(actor={"kind": "person"}), dict(inputs=[]), dict(version=True), dict(extra="unknown")]:
            with self.assertRaises(cuts.Invalid):
                cuts.replay(REPO, [rows[0], dict(rows[1], **change)])
        with self.assertRaises(cuts.Conflict):
            cuts.replay(REPO, [*rows, dict(rows[0], occurred="2026-12-27T00:00:01.000Z")])
        many = [r for i in range(80) for r in turn(100+i*2, 11, 2+i, previous=ref(99+i*2 if i else 2))]
        view = cuts.replay(REPO, [*rows[:2], *many])
        self.assertEqual(view.heads[ref(11)], ref(259))
        self.assertLess(len(cuts._encode(many[-2:])) - len(cuts._encode(many[:2])), 4)
