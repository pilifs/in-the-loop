"""Decision controls. The workshop exercises actual collection, signing, Work and the disposable bundle."""
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.python import itl_work as itl
from factory.base.problem import Problem
from factory.base.refs import key
from factory.services import queue_authority as authority
from factory.services.dispatch_queue import _lines
from factory.services.pair_dispatch import CONTROL


class Assignment(unittest.TestCase):
    def setUp(self):
        self.rid, self.batch, self.window = map(key, ("receipt", "batch", "window"))
        self.slots = {}
        self.work = Mock()
        self.work.value.side_effect = lambda name: self.slots.get(name, (None, 0))
        self.work.ask.return_value = dict(answers=[dict(paused=False, generation=1)])
        self.origin = dict(name="Sketch", owner=key("owner"))
        self.d = SimpleNamespace(work=self.work, clock=lambda: 70, scope=key("scope"))
        self.gate = SimpleNamespace(work=self.work, d=self.d, context=key("context"))
        self.terms = dict(context=self.gate.context, scope=self.d.scope, origin=self.origin, start=50,
                          until=120, control=0, journal=1, window=None, generation=0, route="once")
        self.state = SimpleNamespace(disabled=False, fixed_only=False, history={self.rid: dict(action="queue")},
                                     receipts={self.rid: dict(authority=self.terms)})
        self.gate.verifier = SimpleNamespace(log=SimpleNamespace(read=lambda: (self.state, key("cut"))))
        self.enterContext(patch.object(authority.permission, "origin", return_value=(self.origin, {}, {})))

    def test_exact_lines_only_and_no_link_expansion(self):
        raw = "/invented/domain.md"
        self.assertEqual(_lines(["e2", raw, key(1), "e1", raw]), f"e2 {raw} {key(1)}\ne1 {raw}")
        for words in ([], ["e1"], ["e1", raw, "extra"], ["e1", raw + "\ne2 other"]):
            self.assertRaises(Problem, _lines, words)

    def test_personal_selection_does_not_survive_a_window_or_restart_of_authority(self):
        with (patch.object(authority, "enrolled", return_value=self.gate),
              patch.object(authority.blanket, "targets", return_value=({}, [])),
              patch.object(authority.blanket, "active"),
              patch.object(authority.blanket, "verify", return_value={"start": 1, "until": 99, "number": "B1",
                           "seats": {}, "limits": {"messages": 60}})):
            self.assertEqual(authority.selection(self.d, 50, 1, None)["route"], "once")
            with patch.dict(self.slots, {authority.blanket.GRANT: (self.window, 1)}):
                with self.assertRaisesRegex(Problem, "fixed window"):
                    authority.selection(self.d, 50, 1, None)
            with patch.dict(self.slots, {authority.blanket.GRANT: (None, 2)}):
                with self.assertRaisesRegex(Problem, "earlier window closed"):
                    authority.selection(self.d, 50, 1, None)

        def verify():
            return authority.live(self.gate, self.state, self.rid)
        self.assertEqual(verify(), self.terms)
        for name, marker in ((CONTROL, (None, 2)), (CONTROL, (True, 1)), (authority.blanket.GRANT, (self.window, 1)),
                             (authority.blanket.GRANT, (None, 2))):
            with patch.dict(self.slots, {name: marker}):
                self.assertRaises(Problem, verify)
        with patch.object(self.state, "fixed_only", True):
            self.assertRaises(Problem, verify)
        with patch.dict(self.state.history[self.rid], action="submit"):
            self.assertRaises(Problem, verify)
        for wrong in (dict(until=70), dict(start=71), dict(scope=key(3)), dict(context=key(4)), dict(journal=2)):
            with patch.dict(self.terms, wrong):
                self.assertRaises(Problem, verify)

    def test_one_claim_per_q_and_no_route_switch(self):
        team, q = "Ash", "Q2"
        unit = dict(team=team, queue=q, spec=dict(selection=self.rid), round="Ash-q2")
        m = dict(selection=self.rid, sections=[{}], expires=self.terms["until"])
        def issue():
            return authority.issue(self.gate, unit, m, self.batch)
        def collect():
            return authority.delivery(self.gate, unit, m, self.batch, "read")
        with (patch.object(authority, "available", return_value=dict(answers=[{}])),
              patch.object(authority, "previous", return_value=0)):
            changes = issue()
            for marker in (authority.once(q), authority.history.taken(q), authority.occupied(team)):
                self.assertIn(itl.put(marker, self.batch, 0), changes)
                self.slots[marker] = self.batch, 1
            self.assertRaises(Problem, issue)
            self.assertIn(itl.check(name=authority.once(q), generation=1), collect())
            for marker in (authority.once(q), authority.history.taken(q), authority.occupied(team), authority.pause(team)):
                with patch.dict(self.slots, {marker: (key("another"), 2)}):
                    self.assertRaises(Problem, collect)
            for wrong in (dict(selection=key("other")), dict(expires=121), dict(sections=[{}, {}])):
                with patch.dict(m, wrong):
                    self.assertRaises(Problem, collect)
            del m["selection"]
            self.assertRaises(Problem, collect)

    def test_selected_identity_and_claimed_team_must_both_match(self):
        from factory.services import dispatch_installation, dispatch_queue
        with (patch.object(authority, "enrolled", return_value=self.gate),
              patch.object(dispatch_installation, "connect", return_value=self.d),
              patch.object(dispatch_queue, "recipient_actor", return_value={"name": "not-the-desk"}),
              patch.object(sys, "stderr") as error):
            with self.assertRaisesRegex(Problem, "actions advisor"):
                dispatch_queue.assign(self.d, {"name": "not-the-desk"}, self.rid)
            self.assertEqual(dispatch_queue.desk_command(["assign", "--pause", "Ash"]), 1)
            self.assertIn("actions advisor", str(error.write.call_args_list))
            self.work.apply.assert_not_called()
        seats = {role: dict(team="Ash", role=role, owner=key(role)) for role in ("worker", "reviewer")}
        terms = dict(self.terms, seats=seats)
        entries = [(dict(s, name=name), None, {}) for name, s in seats.items()]
        self.d.programs = Mock()
        with patch.object(authority, "roster", return_value=(entries, "snapshot")):
            self.assertEqual(authority.available(self.d, terms, "Ash"), "snapshot")
            with patch.dict(self.slots, {authority.pause("Ash"): (True, 1)}):
                self.assertRaisesRegex(Problem, "paused", authority.available, self.d, terms, "Ash")
            self.assertRaises(Problem, authority.available, self.d, terms, "Elm")
            with patch.dict(entries[0][0], owner=key("replacement")):
                self.assertRaises(Problem, authority.available, self.d, terms, "Ash")
            self.slots["pairs/active/worker"] = key("another"), 1
            self.assertRaises(Problem, authority.available, self.d, terms, "Ash")

    def test_prefer_a_free_pair_over_a_team_already_at_its_round_limit(self):
        from factory.rules import blanket
        from factory.services import dispatch_queue
        terms = dict(self.terms, window=self.window)
        grant = dict(limits=blanket.LIMITS)
        earlier = [[dict(team="Birch", source=f"queue Q{i}", category="queue")] for i in range(3)]
        capacity = grant, ({}, None, {}, earlier)
        with (patch.object(authority, "available"), patch.object(authority, "previous"),
              patch.object(authority, "seats_for", return_value={})):
            with self.assertRaisesRegex(Problem, "round limit"):
                dispatch_queue._free(self.d, terms, "Birch", capacity)
            dispatch_queue._free(self.d, terms, "Ash", capacity)
