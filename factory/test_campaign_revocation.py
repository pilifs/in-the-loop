"""Revocation at the campaign decision points. In-memory journal and stand-in signature verifier only."""
from contextlib import nullcontext
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import campaign_admission as rules
from factory.rules.campaigns import DISPATCHER
from factory.rules.pair_dispatch import decode
from factory.services import campaign_admission as admission, campaigns, dispatch_campaign as channel
from factory.test_campaign_preview import MANAGER, ONE, Snapshot, spec


class Revocation(unittest.TestCase):
    def setUp(self):
        x = self.x = Snapshot([spec(ONE, 1)])
        self.slot = channel.permission_slot("atlas")
        self.c = x.desk.campaigns
        x.work.bind_dispatch(x.d)
        x.d.vault.save = self.save
        x.d.verifier.verify = self.verify
        x.work.apply.side_effect = self.apply

    def save(self, raw):
        ref = key(list(raw))
        self.x.blobs[ref] = raw
        return ref

    def verify(self, raw, proof):
        if proof == b"observed":
            return self.x.verify(raw, proof)
        self.assertEqual(proof, b"invented")
        return decode(raw)

    def apply(self, *changes, **kwargs):
        x = self.x
        for change in changes:
            if "record" in change:
                event = change["record"]
                x.record(event["kind"], event["actor"], event["data"], event["id"], event["inputs"])
                x.rows[-1]["event"]["item"] = event["item"]
            elif "put" in change:
                put = change["put"]
                self.assertEqual(x.value(put["name"])[1], put["expect"])
                x.values[put["name"]] = put["value"], put["expect"] + 1
            else:
                check = change["check"]
                self.assertEqual(x.value(check["name"])[1], check["generation"])

    def revoke(self):
        x = self.x
        return x.desk.commit(x.desk.cancellation("atlas", x.value(self.slot)[0]), b"invented")

    def renew(self):
        x = self.x
        return x.desk.commit(x.desk.prepare("atlas", x.proposal["objective"], x.proposal["work"], until=400), b"invented")

    def resume(self):
        view = self.c.inspect("atlas")
        return self.c.change(DISPATCHER, "atlas", view["head"], view["generation"], "resume", key("resume"))

    def consolidate(self):
        for item in self.c.inspect("atlas")["outstanding"]:
            self.x.decision("settle", item=item)
        self.x.decision("consolidate")

    # guards: esc-00c23685221c41df8530307ce2e35675
    def test_first_permission_at_consolidation_requires_protection_and_resume_if_paused(self):
        x = self.x
        self.assertEqual(x.rows.pop()["event"]["id"], x.grant)
        del x.values[self.slot]
        x.work.campaign_dispatch = None
        self.consolidate()
        self.assertRaises(Problem, channel.execution, x.work, self.c.inspect("atlas"), returning=True)
        protection = campaigns.protection(self.c.inspect("atlas"), "writer")
        with patch.dict(x.values, {protection: (None, 2)}):
            self.assertRaises(Problem, self.renew)
        raw = x.desk.prepare("atlas", x.proposal["objective"], x.proposal["work"], until=400)
        self.assertEqual(decode(raw)["sequence"], 1)
        x.decision("pause")
        self.assertRaises(Problem, x.desk.commit, raw, b"invented")
        ref = self.renew()
        self.assertEqual(x.value(self.slot), (ref, 1))
        self.assertRaises(Problem, channel.execution, x.work, self.c.inspect("atlas"), returning=True)
        self.resume()
        self.assertEqual(channel.execution(x.work, self.c.inspect("atlas"), returning=True), ref)

    def test_one_decision_stops_assignment_and_survives_a_lost_reply(self):
        x = self.x
        seen = x.registry.inspect("atlas")
        identity = self.revoke()
        self.assertEqual(x.value(self.slot), (None, 2))
        self.assertEqual(self.c.inspect("atlas")["state"], "paused")
        self.assertEqual(x.desk.commit(x.desk.cancellation("atlas", x.grant), b"invented"), identity)
        x.work.apply.assert_called_once()
        call = x.work.apply.call_args
        self.assertEqual([list(change)[0] for change in call.args], ["record", "put", "record", "put"])
        self.assertEqual(call.args[2]["record"]["data"]["evidence"], identity)
        for cut in (seen, x.registry.inspect("atlas")):
            self.assertRaises(Problem, x.registry.change, MANAGER, cut, "assign", key("task"),
                              team="Ash", phase="links", round="first")

    def test_reissue_and_dispatcher_resume_are_separate_steps(self):
        self.revoke()
        self.assertRaises(Problem, self.resume)
        replacement = self.renew()
        self.assertEqual(self.c.inspect("atlas")["state"], "paused")
        self.assertRaises(Problem, self.x.desk.current, "atlas", replacement)
        self.x.now = 400
        self.assertRaisesRegex(Problem, "expired", self.resume)
        self.x.now = 401
        raw = self.x.desk.prepare("atlas", "Check the album.", self.x.proposal["work"], until=500)
        fresh = self.x.desk.commit(raw, b"invented")
        self.resume()
        self.assertEqual(self.x.desk.current("atlas", fresh)[1]["state"], "active")
        self.assertRaises(Problem, self.x.desk.current, "atlas", self.x.grant)

    def test_an_existing_pause_keeps_the_phase_and_compares_membership(self):
        self.consolidate()
        self.x.decision("pause")
        old = self.c.inspect("atlas")
        self.revoke()
        check = self.x.work.apply.call_args.args[-1]["check"]
        self.assertEqual(check["name"], campaigns.PREFIX + "atlas")
        self.assertEqual(check["generation"], len(old["history"]))
        self.assertRaises(Problem, self.resume)
        self.renew()
        self.resume()
        self.assertEqual(self.c.inspect("atlas")["state"], "consolidating")

    def test_the_new_grant_must_cover_the_task_being_assigned(self):
        self.revoke()
        self.renew()
        self.resume()
        queue = self.x.registry
        seen = queue.inspect("atlas")
        with self.assertRaisesRegex(Problem, "outside signed work"):
            queue.change(MANAGER, seen, "assign", key("try"), team="Ash", phase="other", round="one")
        queue.change(MANAGER, seen, "assign", key("try"), team="Ash", phase="links", round="one")
        self.assertEqual(queue.inspect("atlas")["tasks"][ONE]["state"], "assigned")

    def returning(self):
        self.consolidate()
        x = self.x
        a = admission.Admission.__new__(admission.Admission)
        a.work, a.name, a.i, a.authority = x.work, "atlas", Mock(), Mock()
        a.i.deciding.side_effect = nullcontext
        a.i.branch.inspect.side_effect = self.c.inspect
        member = dict(task=ONE, phase="links")
        ready = dict(submission="commit/" + key("submit"), campaign="atlas", expectedBase=x.work.base,
                     revision="b"*40, freeze=key("freeze"), members={ONE: member}, included=[key(member)],
                     required={ONE: key("check")})
        a.i.ready.return_value = ready
        a._reserved, a._coverage, a._replaces = Mock(return_value=set()), Mock(return_value={}), Mock(return_value=None)
        self.enterContext(patch.object(admission.campaign_line, "kept", return_value={admission.campaign_line.SEATS: "seats"}))
        self.enterContext(patch.object(admission.campaign_line, "seats", return_value=dict(campaign="atlas", workspaces={})))
        document = a.document(ready["freeze"])
        a._sent = Mock(return_value=rules.attempt(document))
        request = dict(submission=ready["submission"], attempt=key(rules.attempt(document)),
                       before=ready["expectedBase"], candidate=ready["revision"])
        return a, admission.Returning(a, document), request

    def test_recheck_the_permission_after_coverage_on_every_admission(self):
        a, gate, request = self.returning()
        with gate(request):
            pass
        def revoke(_):
            self.revoke()
            return {}
        a._coverage.side_effect = revoke
        with self.assertRaises(Problem), gate(request):
            self.fail("revoked during coverage")
        a._coverage.side_effect = None
        with self.assertRaises(Problem), gate(request):
            self.fail("retried without permission")
        self.renew()
        self.resume()
        with self.assertRaises(Problem), gate(request):
            self.fail("another grant answered for the earlier attempt")

    def test_expiry_at_the_last_decision_and_missing_verifier_stop_a_return(self):
        a, gate, request = self.returning()
        with patch.object(self.x.work, "campaign_dispatch", None), self.assertRaises(Problem), gate(request):
            self.fail("lost verifier")
        def expire(_):
            self.x.now = self.x.proposal["until"]
            return {}
        a._coverage.side_effect = expire
        with self.assertRaisesRegex(Problem, "expired"), gate(request):
            self.fail("expired during the last check")
        self.assertEqual(self.c.inspect("atlas")["state"], "consolidating")
        self.x.values[self.slot] = None, 0
        self.assertRaises(Problem, a.document, gate.document["freeze"])

    def test_look_for_a_landing_before_retrying_a_revoked_attempt(self):
        a, gate, request = self.returning()
        sent, frozen = rules.attempt(gate.document), gate.document["freeze"]
        self.revoke()
        a._reply = Mock(return_value="unknown")
        a._attempts = Mock(return_value=[])
        a.authority.admission_lock.side_effect = nullcontext
        a.i.history.return_value = [dict(action="freeze", id=frozen, candidate=request["candidate"])]
        receipt = dict(sent, before=request["before"], candidate=request["candidate"], after=request["candidate"],
                       descriptor="c"*40, evidence=dict(campaignReturn=gate.document), attempt=request["attempt"])
        a._receipt, a.authority.receipt.return_value = Mock(return_value=receipt), receipt
        a.document = Mock(side_effect=AssertionError("re-authorized a landing"))
        answer = a.submit(admission.WRITER, frozen)
        self.assertEqual((answer["result"], answer["descriptor"]), ("accepted", receipt["descriptor"]))
        a.i.writer.assert_called_once()
