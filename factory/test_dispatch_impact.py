"""Private replacement views and confirmation races in disposable dispatchers."""
from copy import deepcopy
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "lib/tools")]
from cost_tier import cost
from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import blanket as policy
from factory.services import dispatch_blanket as window, dispatch_blanket_limits as limits
from factory.services import dispatch_groups as groups, dispatch_impact as impact, dispatch_permission as permission
from factory.services.pair_dispatch import CONTROL, roster, slot
from factory.test_dispatch_groups import DispatchFixture


class Evidence(DispatchFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.work = self.d.work
        self.pin = key("old")
        self.grant = dict(scope=self.d.scope, generation=1, control=0, number="B1", until=250, hold=True)
        self.values[window.GRANT] = self.pin, 1
        self.values[window.window("B1")] = self.pin, 1
        self.enterContext(patch.object(window, "verify", return_value=self.grant))
        self.docs = {}
        self.template = self.desk.manifest(self.batch)
        self.template.pop("chat")
        self.template["blanket"] = dict(grant=self.pin, until=250, hold=True)
        self.template["group"]["checked"] = dict(sections=[dict(category="queue", team="Birch", round="Birch-q1")])
        self.desk.manifest.side_effect = self.docs.__getitem__
        self.work.events.side_effect = self.approvals

    def approvals(self, *, kind, grant, data):
        self.assertEqual((kind, grant, data), (policy.APPROVAL, self.pin, False))
        return (dict(event=dict(id=batch)) for batch in self.docs)

    def add(self, state="pending", *, expired=False):
        i = len(self.docs) + 1
        batch, delivery = key(["approval", i]), key(["delivery", i])
        doc = self.docs[batch] = deepcopy(self.template)
        doc.update(draft=key(["draft", i]), expires=149 if expired else 300)
        doc["group"]["number"] = i
        doc["recipients"][0]["delivery"] = delivery
        row = self.records[delivery] = deepcopy(self.records[self.ref])
        row["event"].update(id=delivery, inputs=[batch], item="dispatch/" + delivery)
        row["event"]["data"].update(batch=batch, manifest=key(doc))
        row["command"].update(state=state)
        self.values[slot(doc["draft"])] = (batch, 2)
        self.values[limits.lock(self.pin, "serial")] = i, i
        if state not in ("pending", "withdrawn"):
            result = "acknowledged" if state == "completed" else state
            answer = key(["receipt", delivery, result])
            row["command"]["answer"] = answer
            receipt = dict(id=answer, kind="DispatchReceipt", actor=self.actor, inputs=[delivery],
                           data=dict(delivery=delivery, result=result))
            self.records[answer] = dict(event=receipt)
        return delivery

    def view(self):
        return impact.inspect(self.d, self.pin)

    def test_exact_states_expiry_held_conditions_and_prior_offers(self):
        states = list(impact.STATES)
        ids = [self.add(state) for state in states]
        expired = self.add(expired=True)
        with patch.object(impact.line, "missing", return_value=["a" * 40]):
            before = self.view()
        self.assertFalse(before.gaps)
        self.assertEqual([r.identity for r in before.deliveries], ids + [expired])
        self.assertEqual([r.state for r in before.deliveries[:-1]], states)
        text = "\n".join(before.lines(opening=True))
        for phrase in ("1 pending deliveries", "waiting for landing " + "a" * 40, "client accepted",
                       "outcome uncertain", "outcome unknown", "acknowledged", "landing hold survives",
                       "withdrawn", "delivery expired", "prior attempt survives", "fresh request needed"):
            self.assertIn(phrase, text)
        self.assertNotIn("Blue.", text)
        self.values[window.GRANT] = key("new"), 2
        after = self.view()
        self.assertEqual([row.identity for row in after.deliveries if "window ended" in row.effect], [ids[0]])
        self.assertIn("read retained", after.deliveries[5].effect)
        self.assertIn("acknowledgment retained", after.deliveries[6].effect)
        self.work.apply.assert_not_called()

    def test_large_window_has_complete_stable_drill_down_and_distinct_ids(self):
        ids = [self.add() for _ in range(61)]
        result = self.view()
        self.assertFalse(result.gaps)
        rows = [s for page in range(1, 7) for s in result.lines(page) if " / 1 · Birch-W" in s]
        self.assertEqual([row.split()[-1] for row in rows], ids)
        self.assertIn("61 pending deliveries", "\n".join(result.lines(6)))
        stamp = next(row for row in result.lines() if row.startswith("View "))
        self.assertIn(stamp, result.lines(6))
        self.values[window.GRANT] = key("new"), 2
        self.assertNotIn(stamp, self.view().lines(6))
        with self.assertRaises(Problem):
            result.lines(7)
        with self.assertRaises(Problem):
            impact.report(self.desk, self.actor, "B1", 1)
        self.work.apply.assert_not_called()

    def test_bad_receipt_private_error_or_moving_evidence_never_means_zero(self):
        bad = self.add("completed")
        ok = self.add()
        self.records[self.records[bad]["command"]["answer"]]["event"]["actor"] = itl.agent("codex", "other")
        result = self.view()
        self.assertTrue(result.gaps)
        self.assertEqual([r.identity for r in result.deliveries], [ok])
        ask = self.work.ask.side_effect
        with patch.object(self.work, "ask", side_effect=lambda *qs: dict(ask(*qs), head=key(self.work.ask.call_count))):
            self.assertIn("journal paused or changed", "\n".join(self.view().lines()))
        with patch.object(impact.Deliveries, "manifest", side_effect=Problem("private detail")):
            text = "\n".join(self.view().lines())
            self.assertIn("INCOMPLETE", text)
            for hidden in (ok, bad, "private detail", "Blue."):
                self.assertNotIn(hidden, text)
        self.work.apply.assert_not_called()

    def test_owner_change_and_movement_remain_visible_without_an_inherited_delivery(self):
        self.add()
        self.values["pairs/moving/Birch-W"] = key("move"), 1
        self.assertIn("workspace moving", "\n".join(self.view().lines()))
        self.values["pairs/owner/Birch-W"] = pairing.session(itl.agent("codex", "new")), 2
        self.assertIn("recipient changed", "\n".join(self.view().lines()))
        self.work.apply.assert_not_called()

    # guards: esc-7d4c2145d7544072a51c5199a724fa2e
    def test_stopped_dispatch_and_changed_workspace_are_known_facts(self):
        data = self.records[key("assigned")]["event"]["data"]
        data.update(workspace="trial", folder=key("original home"))
        home, workspace = "pairs/home/Birch-W", "pairs/workspace/trial"
        self.values[home] = data["folder"], 1
        self.values[workspace] = "Birch-W", 1
        self.template["recipients"][0].update(roster(self.work, ["Birch-W"])[0][0][0])
        delivery = self.add()
        self.assertFalse(self.view().deliveries[0].recipient)
        for name, value in ((CONTROL, True), (home, key("new home")), (workspace, "Elsewhere")):
            with self.subTest(name), patch.dict(self.values, {name: (value, 2)}):
                result = self.view()
                self.assertFalse(result.gaps)
                self.assertEqual(result.deliveries[0].identity, delivery)
                if name == CONTROL:
                    self.assertEqual(result.status, "stopped")
                else:
                    self.assertIn("assignment changed", result.deliveries[0].recipient)
        self.records.pop(key("assigned"))
        self.assertIn("recipient evidence unavailable", self.view().gaps)
        self.work.apply.assert_not_called()


@cost("tool")
class Confirm(unittest.TestCase):
    def setUp(self):
        from factory.services.planning_dispatch_lab import rehearsal
        self.t = t = self.enterContext(rehearsal())
        root = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=t.journal.root,
                                       env=t.journal.env, text=True, timeout=4)
        self.assertEqual(Path(root.strip()), t.journal.root)
        self.enterContext(patch.object(type(t.d.programs), "queue", side_effect=AssertionError("client call")))
        t.close("Birch-W", "Birch-R")
        handle = t.accepted()
        self.book = t.list(t.gate.plan(handle))
        t.authorize("blanket", self.book, hold=True)
        grant, self.pin = window.current(t.d)
        group = t.group(t.packet(t.gate.plan(handle, book=self.book)))
        doc = groups.frozen(t.d, group)[1][0]
        batch = window.release_one(t.d, t.advisor, doc, grant, self.pin)
        self.a, self.b = t.desk.manifest(batch)["recipients"]

    @cost("tool")
    def test_ack_during_signing_demands_a_fresh_preview_then_keeps_the_read_and_hold(self):
        t, first, other = self.t, self.a["delivery"], self.b["delivery"]
        actor = t.actors[self.a["name"]]
        t.desk.read(first, actor)
        signed = permission.signed

        def change(*args):
            result = signed(*args)
            t.desk.read(first, actor, acknowledge=True)
            return result

        with patch.object(permission, "signed", side_effect=change), self.assertRaisesRegex(Problem, "changed"):
            t.authorize("blanket", self.book)
        self.assertEqual(t.d.work.value(window.GRANT), (self.pin, 1))
        before = impact.inspect(t.d, self.pin)
        self.assertEqual([r.identity for r in before.deliveries if r.pending], [other])
        t.authorize("blanket", self.book)
        after = impact.inspect(t.d, self.pin)
        self.assertEqual(after.status, "closed or replaced")
        self.assertIn("landing hold survives", "\n".join(after.lines()))
        self.assertIn("Already acknowledged", t.desk.read(first, actor, with_receipt=True))
        with self.assertRaises(Problem):
            t.desk.read(other, t.actors[self.b["name"]])
        self.assertEqual(len(list(t.d.work.events(kind="DispatchReceipt"))), 2)

    @cost("tool")
    def test_intake_checks_unread_offers_and_the_final_head_fences_a_late_read(self):
        t, first, other = self.t, self.a["delivery"], self.b["delivery"]
        t.desk.queue(first, lambda notice: True)
        snapshot = impact.inspect(t.d, self.pin)
        self.assertIn("ends on replacement", snapshot.deliveries[0].effect)
        apply = t.d.work.apply

        def late(*changes, **options):
            if any(row.get("put", {}).get("name") == window.GRANT for row in changes):
                self.assertTrue(options["expect"])
                t.desk.read(other, t.actors[self.b["name"]])
            return apply(*changes, **options)

        with patch.object(t.d.work, "apply", side_effect=late), self.assertRaisesRegex(Problem, "changed"):
            t.authorize("blanket", self.book)
        self.assertEqual(t.d.work.value(window.GRANT), (self.pin, 1))
        t.authorize("blanket", self.book)
        with self.assertRaises(Problem):
            t.desk.read(first, t.actors[self.a["name"]])
        self.assertIn("read retained", impact.inspect(t.d, self.pin).deliveries[1].effect)
        self.assertEqual(len(list(t.d.work.events(kind="DispatchReceipt"))), 3)


if __name__ == "__main__":
    unittest.main()
