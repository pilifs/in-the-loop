"""Invented signed terms and marker generations. No installed dispatch, signer, journal or clients."""
from contextlib import nullcontext
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.python import itl_work as itl
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import blanket as policy
from factory.services import dispatch_approval as terminal, dispatch_blanket as window, dispatch_blanket_audit as audit
from factory.services import dispatch_ready as ready, dispatch_window as view


class QueueWindow(unittest.TestCase):
    def setUp(self):
        self.actor = itl.agent("claude", "invented-actions")
        self.origin = dict(name="Sketch", role="actions", owner=key("advisor"))
        self.state = SimpleNamespace(fixed_only=False, disabled=False)
        self.fence = itl.check(name="intake/history", generation=7)
        self.gate = SimpleNamespace(queue_enabled=True, context=key("enrollment"),
                                    guards=Mock(return_value=[self.fence]), book=Mock(return_value=[self.fence]),
                                    verifier=Mock())
        self.gate.verifier.log.read.return_value = self.state, key("cut")
        self.d = Mock(scope=key("workshop"))
        self.d.verifier.rehearsal = True
        self.d.clock.return_value = 100
        self.d.work.events.side_effect = lambda **_: iter(())
        self.d.work.ask.return_value = dict(seq=12)
        self.d.work.value.return_value = (None, 0)
        self.desk = SimpleNamespace(d=self.d, work=self.d.work)
        self.enrollment = self.enterContext(patch.object(window, "intake", return_value=self.gate))
        self.enterContext(patch.object(window.permission, "origin", return_value=(self.origin, self.actor, dict(answers=[{}]))))
        self.enterContext(patch.object(window, "targets", return_value=({"Oak": dict(team="oak", client="codex")}, [])))
        self.enterContext(patch.object(window.sources, "tip", return_value="a"*40))
        self.enterContext(patch.object(terminal, "foreground"))
        self.display = self.enterContext(patch.object(terminal, "display"))
        self.enterContext(patch.object(window.permission, "signer", side_effect=lambda *a: nullcontext((Path("trial"), "sample"))))
        self.signed = self.enterContext(patch.object(window.permission, "signed", side_effect=lambda d, grant: key(grant)))

    def opened(self, **options):
        self.display.reset_mock()
        window.authorize(self.d, **options)
        return self.signed.call_args.args[1], self.display.call_args_list[0].args[0]

    def test_opening_signs_the_context_and_preserves_the_initial_list_and_budget(self):
        book = dict(number="L5", origin=self.origin, teams={}, entries={"Q8": dict(title="Map", pairs=["oak"], pages=[])})
        with (patch.object(window.lists, "frozen", return_value=book), patch.object(window.lists, "intact"),
              patch.object(ready, "round_checks", return_value={}),
              patch.object(ready, "entry", return_value=([], "held"))):
            grant, text = self.opened(number="L5", limits=policy.MAXIMUM, collect=True, excluded=["Q8"], hold=True)
        self.assertEqual(policy.ADDITIVE, "pairs.dispatch.blanket/2")
        self.assertNotEqual(policy.FORMAT, grant["format"])
        self.assertEqual((grant["format"], grant["additions"]), (policy.ADDITIVE, self.gate.context))
        self.assertEqual((grant["list"], grant["book"], grant["excluded"]), ("L5", key(book), ["Q8"]))
        self.assertEqual(grant["limits"], dict(policy.LIMITS, messages=1000))
        self.assertEqual(grant["until"] - grant["start"], 12 * 3600)
        self.assertTrue(grant["collectDecisions"] and grant["hold"])
        self.assertIn(self.fence, self.d.work.apply.call_args.args)
        self.assertIn("Q8 · Map · oak · held", text)
        self.assertIn("only editions Filip selects", text)
        self.assertIn("opening list stays frozen", text)
        self.assertIn("1000 messages", text)

    def test_only_an_enabled_and_unrestricted_opening_signs_additions(self):
        grant, text = self.opened()
        self.assertIsNone(grant["list"])
        self.assertIsNone(grant["book"])
        self.assertIn("No starting list", text)
        self.assertEqual(grant["additions"], self.gate.context)
        self.assertIn(self.fence, self.d.work.apply.call_args.args)
        for flag, enabled, restored in [(True, True, False), (False, True, True), (False, False, False)]:
            self.gate.queue_enabled, self.state.fixed_only = enabled, restored
            original, screen = self.opened(fixed=flag)
            self.assertEqual(original["format"], "pairs.dispatch.blanket/1")
            self.assertNotIn("additions", original)
            self.assertIn("Fixed queue", screen)
            self.assertNotIn("Later queue additions", screen)
        self.enrollment.return_value = None
        self.assertEqual(self.opened()[0]["format"], policy.FORMAT)
        self.assertRaises(Problem, self.opened, fixed=1)

    def test_signed_context_cannot_be_downgraded_or_reused_elsewhere(self):
        grant, _ = self.opened()
        pin = key(grant)
        self.d.work.value.return_value = (pin, 1)
        with patch.object(window, "read_signed", return_value=grant) as read:
            self.assertEqual(window.verify(self.d, pin), grant)
            for invalid in (dict(grant, additions=True), dict(grant, format=policy.FORMAT),
                            dict(grant, extra=True), {k: v for k, v in grant.items() if k != "additions"}):
                read.return_value = invalid
                self.assertRaises(Problem, window.verify, self.d, pin, historical=True)
            read.return_value = grant
            self.state.fixed_only = True
            self.assertEqual(window.verify(self.d, pin, historical=True), grant)
            self.gate.context = key("different enrollment")
            self.assertRaises(Problem, window.verify, self.d, pin)
            self.assertRaisesRegex(Problem, "activation", window.active, self.d, pin, grant)
            self.assertEqual(window.verify(self.d, pin, historical=True), grant)
            self.enrollment.return_value = None
            self.assertRaises(Problem, window.verify, self.d, pin)
            self.d.work.value.return_value = (pin, 2)
            self.assertRaises(Problem, window.verify, self.d, pin, historical=True)

    def test_a_repeated_view_has_no_writes_and_only_the_desk_reads_the_queue(self):
        grant, _ = self.opened()
        pin = key(grant)
        self.d.work.reset_mock()
        marker = "Q70 · held · busy"
        overview = Mock(return_value=[marker])
        self.enterContext(patch.dict(sys.modules, {"factory.services.dispatch_queue": SimpleNamespace(overview=overview)}))
        self.enterContext(patch.object(ready, "selected", return_value=({}, [])))
        self.enterContext(patch.object(ready, "outstanding", return_value=[]))
        self.enterContext(patch.object(ready, "permissions", return_value=[]))
        self.enterContext(patch.object(audit, "state", return_value=(False, "expired")))
        self.enterContext(patch.object(audit, "accounting", return_value=["signed", "recipients"]))
        self.enterContext(patch.object(window, "verify", return_value=grant))
        self.enterContext(patch.object(view, "members", return_value=({}, [])))
        self.enterContext(patch.object(view.limits, "inspect", return_value=({}, None, {}, [])))
        self.enterContext(patch.object(view.line, "tip", return_value="a"*40))
        self.d.work.value.side_effect = lambda name: (pin, 1) if name == window.LAST else (None, 0)
        for action, options in ((ready.report, {}), (view.summary, dict(returning=True)), (audit.report, {})):
            self.assertRaises(Problem, action, self.desk, itl.agent("claude", "other"), **options)
            overview.assert_not_called()
            for _ in range(2):
                self.assertIn(marker, action(self.desk, self.actor, **options))
            expected = (None, None) if action == ready.report else (grant, pin)
            overview.assert_called_with(self.d, *expected)
            overview.reset_mock()
        self.gate.queue_enabled = False
        self.assertEqual(window.queued(self.d), [])
        overview.assert_not_called()
        self.d.work.apply.assert_not_called()

    def test_attribution_belongs_only_to_the_selected_section(self):
        part = dict(team="oak", round="oak-q70", source="queue Q70", category="queue", pages=[])
        selected = dict(part, selection=key("receipt"))
        m = dict(blanket=dict(until=200, at=100, hold=True), group=dict(checked=dict(sections=[part, selected])),
                 message="Album", everybody="Read the card.",
                 sections=[dict(members=["W"], text="Blue"), dict(members=["R"], text="Green")])
        first, other = [window.reader(None, m, dict(name=name, delivery="row"), "", []) for name in ("W", "R")]
        self.assertIn("Filip has not read this", first)
        self.assertNotIn(selected["selection"], first)
        self.assertIn("Filip selected the work · main:18 assigned it", other)
        self.assertIn(selected["selection"], other)
        self.assertIn("Landing waits", other)

    def test_one_scan_shares_a_signature_check_but_never_a_hold_decision(self):
        grant, _ = self.opened(hold=True)
        ref = key(grant)
        self.d.work.events.side_effect = lambda **_: iter(dict(event=dict(id=key(i), data=dict(grant=ref))) for i in [1, 2])
        self.d.work.ask.side_effect = [dict(seq=5, answers=[dict(paused=False), {}]),
                                      dict(answers=[dict(paused=False), {}, dict(events=[])])] * 2
        seat = dict(name="Oak", team="oak", role="worker")
        part = dict(team="oak", round="oak-q70", category="queue", selection=key("added"))
        self.desk.manifest = Mock(return_value=dict(recipients=[seat], group=dict(checked=dict(sections=[part]))))
        with (patch.object(window, "verify", return_value=grant) as verify,
              patch.object(audit, "unstarted", return_value=False),
              patch.object(audit, "held", side_effect=[True, False, False, True]) as held):
            self.assertEqual([r["batch"] for r in audit.holds(self.desk)], [key(1)])
            self.assertEqual([r["batch"] for r in audit.holds(self.desk)], [key(2)])
            self.assertEqual((verify.call_count, held.call_count), (2, 4))
