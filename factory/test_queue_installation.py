"""The queue's protected reader. Synthetic pins, journal answers and sessions only."""
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.python import itl_work as itl
from factory import ROOT, dispatch_bundle
from factory.base import layout
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules.pair_dispatch import canonical
from factory.services import dispatch_clients, dispatch_installation, queue_installation as queue
from factory.services.dispatch_signing import Verifier


class Installation(unittest.TestCase):
    def setUp(self):
        self.top = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="pair-message-"))).resolve()
        (self.top / "planning").mkdir()
        repo = self.top / "git"
        scope = key(["trial", str(repo)])
        public, desk = ("ssh-ed25519 " + letter * 56 for letter in ("x", "y"))
        self.service = SimpleNamespace(work=itl.Work(repo), vault=SimpleNamespace(folder=self.top / "private"),
                                       verifier=Verifier(public, True), scope=scope)
        self.trial = dict(scope=scope, public=public, sessions=[["Ash-W", "codex", "invented"]],
                          queue=dict(format=queue.VERSION, repository=key("repository"), desk=desk, controlled=False,
                                     baseline=key("new")))
        self.selected = self.enterContext(patch.object(queue.QueueJournal, "value", return_value=(key(self.trial), 1)))

    def test_reopen_needs_the_same_installation_and_enrollment_generation(self):
        first = queue.connect(self.service, self.trial)
        self.assertNotEqual(self.service.scope, first.scope)
        self.assertEqual(first.scope, queue.connect(self.service, self.trial).scope)
        self.assertFalse(first.work.intake_gate.legacy)
        self.assertNotEqual(first.work.pins["operator"].namespace, first.verifier.namespace)
        self.assertNotEqual(first.work.pins["desk"].public, first.verifier.public)
        for change in (dict(sessions=[]), dict(queue=dict(self.trial["queue"], repository=key("other"))),
                       dict(queue=dict(self.trial["queue"], desk=self.trial["public"]))):
            self.assertRaises(Problem, queue.connect, self.service, dict(self.trial, **change))
        for marker in ((None, 0), (key(self.trial), 2), (key("different"), 1)):
            self.selected.return_value = marker
            self.assertRaises(Problem, queue.connect, self.service, self.trial)

    def test_an_enrolled_trial_cannot_reopen_with_the_reader_missing(self):
        self.service.work.value = lambda name: (key(self.trial), 1)
        with patch("factory.services.dispatch_lab.connect", return_value=self.service):
            self.assertRaisesRegex(Problem, "missing the enrolled", dispatch_installation.connect)
        work = queue.QueueJournal(self.service, self.trial)
        with self.assertRaises(Problem):
            _ = work.intake_gate
        self.assertRaises(Problem, work.enroll, SimpleNamespace(work=self.service.work))

    def test_enrollment_is_guarded_in_the_same_write(self):
        work = queue.connect(self.service, self.trial).work
        effect = itl.put("trial/marker", "present", 0)
        guard = itl.check(name=queue.ENROLLMENT, generation=1)
        with patch.object(itl.Work, "send", return_value=dict(replies=[{}, {"changed": True}])) as send:
            self.assertEqual(work.apply(effect)["replies"], [{"changed": True}])
            self.assertEqual(send.call_args.args[0]["changes"], [guard, effect])
            self.selected.return_value = (None, 2)
            self.assertRaises(Problem, work.apply, effect)
            send.assert_called_once()

    def test_simulated_programs_accept_only_the_enrolled_actor_and_never_run_clients(self):
        d = queue.connect(self.service, self.trial)
        actor = itl.agent("codex", "invented")
        notice = SimpleNamespace(route="queue", name="Ash-W")
        with patch.object(dispatch_clients, "binary", side_effect=AssertionError("looked for a real client")):
            self.assertTrue(d.programs.ready())
            self.assertTrue(d.programs.queue(d, actor, notice))
            self.assertRaises(Problem, d.programs.queue, d, itl.agent("codex", "replacement"), notice)
            self.assertRaises(Problem, d.programs.queue, d, actor, SimpleNamespace(route="queue", name="Elm-W"))

    def test_an_agent_or_a_changed_panel_cannot_request_the_operator_signature(self):
        d = queue.connect(self.service, self.trial)
        screen = d.work.intake_gate.operator._terminal
        preview = canonical(dict(document=dict(action="submit"))).decode("ascii")
        with patch.object(queue.dispatch_signing, "protected_sign", side_effect=AssertionError("unexpected signature")):
            with patch.object(queue.dispatch_approval, "foreground", side_effect=Problem("no operator")):
                self.assertRaises(Problem, screen.show, preview)
            with patch.object(queue.dispatch_approval, "foreground"), patch.object(queue.dispatch_approval, "display"):
                screen.show(preview)
                self.assertRaises(Problem, screen.confirm, preview, canonical(dict(action="queue")))
        self.assertRaises(Problem, d.work.intake_gate.sign_assignment, canonical(dict(action="queue")))

    def test_only_the_reader_and_rules_ship_with_the_bundle(self):
        self.assertIn("factory/services/queue_installation", dispatch_bundle.MODULES)
        self.assertIn("factory/services/selection_ledger", dispatch_bundle.MODULES)
        shipped = {*dispatch_bundle.MODULES, *dispatch_bundle.members(lambda name: (ROOT / name).read_bytes() if (ROOT / name).is_file() else None)}
        for name in ("queue_trial", "selection_fixture", "campaign_fixture", "planning_dispatch_lab"):
            for place in layout.places(f"factory/services/{name}.py"):    # the bundle brings a moved module under both names
                self.assertNotIn(place.removesuffix(".py"), shipped)

    def test_preparation_fences_cached_reads_and_never_reuses_them_across_writes(self):
        work = queue.connect(self.service, self.trial).work
        head = key("before")
        sample = {"value": "old", "generation": 1}
        def read(_, command, *args, **kwargs):
            if command == "ask":
                return dict(head=head)
            return dict(sample)
        with (patch.object(itl.Work, "_call", read),
              patch.object(itl.Work, "send", return_value=dict(replies=[{}, {}])) as send,
              work.preparing()):
            self.assertEqual(work._call("show", "--name", "slot")["value"], "old")
            sample["value"] = "new"
            self.assertEqual(work._call("show", "--name", "slot")["value"], "old")
            with self.assertRaises(itl.Refused):
                work.apply(itl.put("other", 1, 0), expect=key("different"))
            send.assert_not_called()
            self.assertEqual(work._call("show", "--name", "slot")["value"], "new")
            work.apply(itl.put("other", 1, 0))
            self.assertEqual(send.call_args.args[0]["expect"], head)
            sample["value"] = "after"
            self.assertEqual(work._call("show", "--name", "slot")["value"], "after")
