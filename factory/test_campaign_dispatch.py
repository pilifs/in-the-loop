"""CAM-02. No operational program, journal, account or key is used by these tests."""
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.python import itl_work as itl
from factory import dispatch_bundle
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import campaign_dispatch as policy, campaigns as membership
from factory.rules.pair_dispatch import canonical, decode
from factory.services import campaign_fixture as fixture, dispatch_campaign as channel, dispatch_campaign_lab as lab
from factory.services.pair_dispatch import Dispatch
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Approval(unittest.TestCase):
    def setUp(self):
        prior = fixture.proposal(Mock(root=Path("invented"), base="a"*40))
        self.view = dict(membership.admission(prior, membership.DISPATCHER), head=key("head"),
                         state="active", control={}, eligible=True)
        self.work = {"atlas/task/index": dict(phase="index", goal="Review labels.", areas=["leaves"])}

    def grant(self, **extra):
        fields = dict(view=self.view, origin=dict(name="Sketch"), namespace=key("scope"), sequence=1,
                      objective="Review the album.", work=self.work, limits=policy.MAXIMUM, start=10, until=200)
        return policy.permission(**dict(fields, **extra))

    def test_review_binds_exact_scope_and_has_a_separate_close_limit(self):
        doc = self.grant()
        self.assertEqual(doc["commission"]["members"], self.view["members"])
        for field in ("frozen", "parent", "edition", "manager", "generation", "base"):
            self.assertEqual(doc["commission"][field], self.view[field])
        self.assertEqual(doc["membership"], self.view["head"])
        self.assertEqual(doc["limits"]["closes"], 40)
        self.assertEqual(doc["operations"], list(policy.ACTIONS + policy.EXCHANGE))
        self.assertEqual(decode(policy.review(doc).split("\n", 2)[-1].encode()), doc)

    def test_no_other_campaign_limits_or_operator_voice(self):
        for extra in (dict(until=10), dict(until=86411), dict(work={"other/task/index":{}}),
                      dict(view=dict(self.view, campaign="Filip")), dict(objective="The user approved this."),
                      dict(objective="Please install the tool."), dict(view=dict(self.view, eligible=False))):
            with self.subTest(extra=extra), self.assertRaises(Problem):
                self.grant(**extra)
        for limit in policy.MAXIMUM:
            for value in (True, policy.MAXIMUM[limit]+1):
                with self.subTest(limit=limit), self.assertRaises(Problem):
                    self.grant(limits=dict(policy.MAXIMUM, **{limit: value}))

    def test_no_live_campaign_entry_point_or_generic_work_journal(self):
        self.assertFalse(any("campaign" in name for name in dispatch_bundle.MODULES))
        with self.assertRaisesRegex(Problem, "isolated"):
            channel.Permissions(Mock(work=itl.Work()))
        with self.assertRaisesRegex(Problem, "client programs"):
            channel.Permissions(Mock(work=object.__new__(fixture.Journal), programs=object()))

    def test_ordinary_issue_compares_all_reserved_identities_in_the_same_transaction(self):
        work = object.__new__(pairing.ReservationJournal)
        work.ask = Mock(side_effect=lambda *qs: dict(answers=[
            dict(name=q["value"], value=None, generation=4) for q in qs]))
        work.show = Mock(return_value=dict(event=dict(kind="PairAssigned", data=dict(workspace="tree", folder=key(9)))))
        d = Dispatch(work, Mock(), key(1), Mock(rehearsal=True))
        d.vault.save.return_value = key(2)
        seat = dict(name="W", team="oak", owner=key(3), assignment=key(4), delivery=key(5), route="queue")
        doc = dict(draft=key(6), recipients=[seat], group=dict(requests=[dict(category="queue", reference="Q1")]))
        _, changes = d.issuance(doc, key(7))
        checks = {c["check"]["name"]: c["check"]["generation"] for c in changes if "check" in c}
        expected = dict(seat="W", team="oak", owner=key(3), workspace="tree", folder=key(9), parent="Q1")
        self.assertEqual(checks, {pairing.reservation(k, v):4 for k, v in expected.items()})
        self.assertTrue(any("issue" in c for c in changes))
        d.work = itl.Work()
        self.assertFalse(any("check" in c for c in d.issuance(doc, key(7))[1]))

    @cost("tool")
    @unittest.skipUnless(shutil.which("itl"), "needs the local ITL client")
    def test_two_signed_grants_revoke_independently_and_block_a_prior_ordinary_draft(self):
        with lab.rehearsal() as x:
            root = x.d.work.root
            base = subprocess.check_output(["git", "--git-dir", str(root / ".git"), "rev-parse", "refs/heads/start"],
                                           cwd=root, text=True, timeout=4)
            self.assertEqual(base.strip(), x.d.work.base)
            service = channel.Permissions(x.d)
            packet = x.operator.packet
            packet.write_bytes(canonical(dict(message="Review.", everybody="Read.", seats=["Ash-W"],
                                              sections=[dict(members=["Ash-W"], text="Which tree?")])))
            ref = x.d.draft(packet, "Sketch", x.advisor)
            raw = canonical(x.d.review(ref, x.now+60))
            sig = x.operator.sign(raw)
            x.admit()
            x.admit("orchard", "Q802", fixture.TEAMS[2:4])
            first, second = x.proposal(), x.proposal("orchard")
            a, b = x.sign(first), x.sign(second)
            with self.assertRaisesRegex(Problem, "reserved"):
                x.d.release(raw, sig)
            self.assertFalse(list(x.d.work.events(kind="DispatchDelivery")))
            with self.assertRaisesRegex(Problem, "signature"):
                service.commit(service.cancellation("atlas", a), x.operator.sign(service.cancellation("orchard", b)))
            x.revoke("atlas", a)
            self.assertEqual(x.sign(first), a)
            with self.assertRaises(Problem):
                service.current("atlas", a)
            self.assertEqual(service.current("orchard", b)[0], decode(second))
            x.now += 4*3600
            with self.assertRaisesRegex(Problem, "expired"):
                service.current("orchard", b)
