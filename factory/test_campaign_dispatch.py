"""CAM-02. No operational program, journal, account or key is used by these tests."""
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace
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
        prior = fixture.proposal(SimpleNamespace(root=Path("invented"), base="a"*40))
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
        screen, raw = policy.review(doc).split("\nExact document\n")
        self.assertEqual(raw.encode(), canonical(doc))
        for literal in ("1970-01-01 00:03:20 UTC", "Ash · worker Ash-W, reviewer Ash-R",
                        "atlas/task/index · index · Review labels.", doc["commission"]["manager"],
                        "work messages 60", "closes 40", "starts per pair 3", "discoveries 12", "parent exchanges 8"):
            self.assertIn(literal, screen)
        restricted = self.grant(limits=dict(policy.MAXIMUM, starts=1, discoveries=0))
        self.assertIn("starts per pair 1 · discoveries 0", policy.review(restricted))
        revoke = dict(format=policy.FORMAT, action="revoke", campaign="atlas", grant=key(doc))
        screen, raw = policy.review(revoke).split("\nExact document\n")
        self.assertIn("Revoke atlas grant " + key(doc), screen)
        self.assertEqual(raw.encode(), canonical(revoke))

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
        d.verifier.rehearsal = False
        with self.assertRaisesRegex(Problem, "require a rehearsal"):
            d.issuance(doc, key(7), chat_actor=fixture.agent("Sketch"))
        d.verifier.rehearsal = True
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


class Send(unittest.TestCase):
    def setUp(self):
        proposal = fixture.proposal(SimpleNamespace(root=Path("invented"), base="a"*40))
        self.view = dict(membership.admission(proposal, membership.DISPATCHER), head=key("prior"))
        self.sample = fixture.example(self.view)
        self.item = self.sample["queue"]["item"]
        self.actor = fixture.agent("atlas")
        self.opened = dict(id=key("opened"), action="open", item=self.item, team="Ash", generation=1,
                           evidence=key("queue"), previous=self.view["head"])
        self.view.update(history=[self.opened], outstanding={self.item:"Ash"})
        self.d = Mock(work=object.__new__(fixture.Journal), programs=None)
        self.d.clock.return_value = 20
        self.c = channel.CampaignDispatch(self.d)
        self.queue = self.enterContext(patch.object(self.c, "_queue", return_value=None))
        self.enterContext(patch.object(self.c.evidence, "closed", return_value=set()))
        self.grant = dict(commission=policy.identity(dict(self.view, control={})), limits=policy.MAXIMUM,
                          operations=policy.ACTIONS + policy.EXCHANGE, start=10, until=100,
                          work={"atlas/task/index":dict(phase="links", goal="Count trees.")})
        self.enterContext(patch.object(self.c, "_current", return_value=(self.grant, self.view, {})))
        self.enterContext(patch.object(self.c, "_authorize", return_value="cut"))
        self.read = self.enterContext(patch.object(self.c, "document", return_value=dict(queue=self.sample["queue"], source=None)))

    def draft(self):
        return self.c.draft(self.actor, "grant", "start", item=self.item)

    def test_sender_matches_the_shared_cam01_example(self):
        doc = decode(self.draft())
        expected = dict(self.sample["sender"])
        self.assertEqual(doc["recipients"], expected.pop("recipients"))
        self.assertEqual(doc["assignment"], expected)
        self.assertIn("from the campaign manager", doc["text"])
        self.assertIn("Filip has not read", doc["text"])
        self.assertIn(self.opened["id"], doc["evidence"])
        self.assertIn("--quick-only", doc["text"])
        owner = doc["recipients"][0]["owner"]
        self.c._recheck(self.actor, "grant", doc, owner)
        prior, _, _ = self.c._build(self.actor, "grant", "start", doc["arguments"], legacy=True)
        self.assertNotIn("--quick-only", prior["text"])
        self.c._recheck(self.actor, "grant", prior, owner)
        with self.assertRaises(Problem):
            self.c._recheck(self.actor, "grant", dict(prior, text=doc["text"]), owner)

    def test_wrong_sender_stale_attempt_and_unapproved_scope_cannot_issue(self):
        with self.assertRaises(Problem):
            self.c.draft(fixture.agent("orchard"), "grant", "start", item=self.item)
        for change in (dict(generation=2), dict(attempt=2), dict(phase="new"), dict(team="Birch"),
                       dict(task="orchard/task/index"), dict(base="b"*40), dict(round="Ash-8")):
            with self.subTest(change=change), patch.dict(self.sample["queue"], change), self.assertRaises(Problem):
                self.draft()
        with patch.dict(self.opened, previous=key("another")), self.assertRaises(Problem):
            self.draft()
        with patch.dict(self.opened, generation=2), self.assertRaisesRegex(Problem, "membership disagree"):
            self.draft()
        with patch.dict(self.grant["work"]["atlas/task/index"], phase="other"), self.assertRaisesRegex(Problem, "phase"):
            self.draft()
        self.c.evidence.closed.return_value = {key("seat")}
        with self.assertRaisesRegex(Problem, "closing"):
            self.draft()
        self.view["outstanding"].clear()
        with self.assertRaisesRegex(Problem, "no longer outstanding"):
            self.draft()

    def test_signing_budget_counts_messages_and_closes_separately(self):
        msg = decode(self.draft())
        close = dict(msg, operation="close")
        g = dict(self.grant, limits=dict(policy.MAXIMUM, messages=1, closes=1))
        policy.budget(g, [msg], close)
        policy.budget(g, [close], msg)
        policy.budget(g, [dict(msg, operation="summary")], msg)
        for other in (msg, close):
            with self.assertRaises(Problem):
                policy.budget(g, [msg, close], other)

    def test_uncertain_attempts_and_prior_reads_never_repeat_an_effect(self):
        doc = decode(self.draft())
        with (patch.object(self.c, "_transition") as write, patch.object(self.c, "_delivery") as get,
              patch.object(self.c, "_reread", return_value="Previous read")):
            for state in ("attempting", "accepted", "unknown", "read", "completed"):
                get.return_value = doc, state, self.grant, "cut"
                self.assertIsNone(self.c.offer(self.actor, "delivery"))
                if state in ("read", "completed"):
                    self.assertEqual(self.c.read(self.actor, "delivery"), "Previous read\n"+doc["text"])
            self.assertFalse(self.c.ack(self.actor, "delivery"))
            write.assert_not_called()

    def test_a_lost_write_reply_is_not_an_invitation_to_offer_again(self):
        doc = decode(self.draft())
        pending = doc, "pending", self.grant, "cut"
        with patch.object(self.c, "_delivery", return_value=pending) as get, patch.object(self.d.work, "apply") as apply:
            apply.side_effect = [itl.Refused("headMoved", "other team"), dict(repeated=False)]
            self.assertEqual(self.c.offer(self.actor, "delivery"), "delivery")
            self.assertEqual(get.call_count, 2)
            self.assertEqual(apply.call_args.kwargs["expect"], "cut")
            apply.reset_mock()
            apply.side_effect = itl.Unrecorded("lost")
            with self.assertRaises(itl.Unrecorded):
                self.c.offer(self.actor, "delivery")
            apply.assert_called_once()
            apply.side_effect = None
            apply.return_value = dict(repeated=True)
            self.assertIsNone(self.c.offer(self.actor, "delivery"))
            self.d.clock.return_value = self.grant["until"]
            with self.assertRaisesRegex(Problem, "expired"):
                self.c.offer(self.actor, "delivery")

    def test_journal_input_order_carries_no_authority(self):
        doc = decode(self.draft())
        doc["evidence"] = ["z", "a"]
        batch = channel.batch_id(doc)
        facts = dict(operation="start", document=key(doc), grant="grant")
        record = dict(id=batch, kind="CampaignDispatch", actor=self.actor, data=facts, inputs=["a", "grant", "z"])
        self.read.return_value = doc
        with patch.object(self.d.work, "show", return_value=dict(event=record)):
            self.assertEqual(self.c.manifest(batch), doc)
            with patch.dict(record, actor=fixture.agent("orchard")), self.assertRaises(Problem):
                self.c.manifest(batch)
            with patch.dict(doc, text="Changed"), self.assertRaises(Problem):
                self.c.manifest(batch)
            record["inputs"].pop()
            with self.assertRaises(Problem):
                self.c.manifest(batch)

    def test_a_revoke_compares_the_grant_and_campaign_together(self):
        d = self.d
        d.scope = key("scope")
        prior = key("first")
        raw = self.c.cancellation("atlas", prior)
        d.verifier.verify.return_value = decode(raw)
        d.vault.save.return_value = key("saved")
        state = dict(self.view, state="active")
        head = state["head"]
        selected = {channel.permission_slot("atlas"): (prior, 3), "campaign/v1/atlas": (head, 2)}
        with (patch.object(d.work, "show", return_value=None),
              patch("factory.services.campaigns._fold", return_value=(state, head, [1, 2], 1)),
              patch.object(d.work, "value", side_effect=selected.__getitem__),
              patch.object(d.work, "apply") as apply):
            ref = self.c.commit(raw, b"trial")
            self.assertIsNone(apply.call_args.kwargs.get("expect"))
            self.assertIn(itl.put(channel.permission_slot("atlas"), None, 3), apply.call_args.args)
            pause = apply.call_args.args[2]["record"]
            self.assertEqual(pause["data"], dict(campaign="atlas", action="pause", previous=head, generation=1, evidence=ref))
            self.assertIn(itl.put("campaign/v1/atlas", pause["id"], 2), apply.call_args.args)
            selected[channel.permission_slot("atlas")] = (key("other"), 4)
            with self.assertRaises(Problem):
                self.c.commit(raw, b"trial")
            apply.assert_called_once()

    def test_one_member_can_retire_but_an_ordinary_landing_never_opens_a_close(self):
        args = dict(item=self.item, after=dict(local=key("review")))
        first, second = policy.recipients(self.view, "Ash")
        self.c.evidence.closed.return_value = {first["owner"]}
        with (patch.object(self.c, "started", return_value="start"),
              patch.object(self.c.evidence, "reviewed", return_value=dict(revision="b"*40)),
              patch.object(self.c.evidence, "integrated", side_effect=Problem("pending private receipt")) as local):
            draft = self.c.draft(self.actor, "grant", "close", **args)
            with self.assertRaisesRegex(Problem, "after.local"):
                self.c.draft(self.actor, "grant", "close", item=self.item, after=dict(landed=["b"*40]))
            with self.assertRaisesRegex(Problem, "already closed"):
                self.c._build(self.actor, "grant", "close", args, delivery=first["owner"])
            with self.assertRaisesRegex(Problem, "private receipt"):
                self.c._build(self.actor, "grant", "close", args, delivery=second["owner"])
            local.side_effect = None
            doc, _, _ = self.c._build(self.actor, "grant", "close", args, delivery=second["owner"])
            self.assertEqual(canonical(doc), draft)
            self.c.evidence.closed.return_value.add(second["owner"])
            with self.assertRaisesRegex(Problem, "both"):
                self.c.draft(self.actor, "grant", "close", **args)

    def test_private_acceptance_needs_the_exact_review_and_must_remain_current(self):
        from factory.services.dispatch_campaign_evidence import WRITER
        work = decode(self.draft())["assignment"]
        accepted = dict(work, revision="c"*40, checks=key("checks"), review="review")
        event = dict(actor=WRITER, inputs=["review"])
        proof = self.c.evidence
        with (patch.object(proof, "reviewed", return_value=dict(revision="c"*40)),
              patch.object(proof, "last", return_value="receipt"), patch.object(proof, "get", return_value=(event, accepted)),
              patch.object(proof, "superseded", return_value=False) as replaced):
            self.assertEqual(proof.integrated(work, "review"), "receipt")
            for change in (dict(review="other"), dict(revision="a"*40), dict(base="c"*40),
                           dict(attempt=2), dict(team="other"), dict(generation=2)):
                with self.subTest(change=change), patch.dict(accepted, change), self.assertRaises(Problem):
                    proof.integrated(work, "review")
            with patch.dict(event, actor=self.actor), self.assertRaises(Problem):
                proof.integrated(work, "review")
            replaced.return_value = True
            with self.assertRaisesRegex(Problem, "superseded"):
                proof.integrated(work, "review")

    def test_discovery_cites_one_confirmed_signed_start_and_approved_area(self):
        parent = decode(self.draft())
        area = dict(parent["assignment"], item=self.item, area="leaves", issue="missing")
        event = dict(actor=fixture.agent("Ash-W"), inputs=["batch"])
        self.grant["work"]["atlas/task/index"]["areas"] = ["leaves"]
        work = dict(parent["assignment"], team="Birch", task="atlas/task/leaves", round="Birch-1")
        with (patch.object(policy, "assignment", return_value=(work, "open", "finding")),
              patch.object(self.c.evidence, "get", return_value=(event, area)),
              patch.object(self.c, "_same_scope", return_value=False),
              patch.object(self.c, "manifest", return_value=parent), patch.object(self.c, "started") as original):
            def follow():
                return decode(self.c.draft(self.actor, "grant", "follow-up", item=key(work)))
            self.assertIn("finding", follow()["evidence"])
            original.assert_called_once_with(self.item, parent["recipients"], "grant")
            for subject, change in [(area, dict(area="elsewhere")), (area, dict(item=key("other"))),
                                    (area, dict(issue="new")), (parent, dict(operation="follow-up")),
                                    (event, dict(actor=fixture.agent("Fir-W"))), (parent, dict(grant="other"))]:
                with self.subTest(change=change), patch.dict(subject, change), self.assertRaises(Problem):
                    follow()

    def test_parent_exception_and_summary_cannot_address_an_editor(self):
        advisor = itl.agent("claude", "advisor")
        manager = membership.owner(self.actor)
        self.grant.update(membership=self.opened["id"], objective="Study trees.",
                          origin=dict(name="Sketch", owner=membership.owner(advisor)))
        self.view.update(head=self.opened["id"], snapshot="cut")
        with patch.object(self.c, "_current", return_value=(self.grant, self.view, advisor)):
            parent = decode(self.c.draft(advisor, "grant", "parent"))
            self.assertEqual([s["owner"] for s in parent["recipients"]], [manager])
            for kind, fields in (("exception", dict(item=self.item, reason="decision")), ("summary", {})):
                doc = decode(self.c.draft(self.actor, "grant", kind, **fields))
                self.assertEqual([s["owner"] for s in doc["recipients"]], [membership.owner(advisor)])
                self.assertIn("Filip has not read", doc["text"])
            for sender, kind in ((advisor, "start"), (advisor, "summary"), (self.actor, "parent"),
                                 (fixture.agent("watcher"), "parent"), (fixture.agent("other"), "summary")):
                with self.subTest(sender=sender, kind=kind), self.assertRaises(Problem):
                    self.c.draft(sender, "grant", kind)
            with self.assertRaises(Problem):
                self.c.draft(advisor, "grant", "parent", seat="Ash-W")
            with self.assertRaises(Problem):
                self.c.draft(self.actor, "grant", "exception", item=self.item, reason="personal approval")

    def test_summary_cannot_choose_a_head_before_approval_or_name_an_unseen_decision(self):
        self.grant.update(membership=self.opened["id"], origin=dict(name="Sketch", owner=key("advisor")))
        self.view["history"] = [dict(id="before"), self.opened]
        for head in ("before", "unknown"):
            with self.subTest(head=head), self.assertRaisesRegex(Problem, "outside this permission"):
                self.c.draft(self.actor, "grant", "summary", asof=head)

    def test_parent_exchange_can_report_exhaustion_without_a_work_slot(self):
        msg = decode(self.draft())
        cap = dict(self.grant, limits=dict(policy.MAXIMUM, messages=1, closes=1, exchange=1))
        exchange = dict(msg, operation="exception", assignment=None)
        close = dict(msg, operation="close")
        policy.budget(cap, [msg], exchange)
        policy.budget(cap, [msg, exchange], close)
        for candidate in (msg, exchange, close):
            with self.subTest(kind=candidate["operation"]), self.assertRaises(Problem):
                policy.budget(cap, [msg, exchange, close], candidate)

    def test_an_intentional_second_question_needs_a_new_occurrence(self):
        def question(**extra):
            return self.c.draft(self.actor, "grant", "question", item=self.item, seat="Ash-W",
                                question="Which tree?", **extra)
        with patch.object(self.c, "started", return_value="batch"):
            self.assertEqual(question(), question(occurrence=1))
            self.assertNotEqual(question(), question(occurrence=2))
            with self.assertRaises(Problem):
                question(occurrence=True)
            with self.assertRaises(Problem):
                question(answer="Oak")

    def test_one_logical_batch_costs_one_slot_even_with_two_replacements(self):
        def events(kind, grant):
            self.assertEqual(grant, "g")
            if kind == "CampaignDispatch":
                return [dict(event=dict(id="batch"))]
            return [dict(event=dict(data=dict(batch=name))) for name in ("batch", "other", "other")]
        with (patch.object(self.d.work, "events", side_effect=events),
              patch.object(self.c, "manifest", side_effect=lambda ref: ref)):
            self.assertEqual(self.c._usage("g"), {"batch":"batch", "other":"other"})

    def test_withdrawal_only_removes_unread_work_and_cannot_race_a_read(self):
        doc = decode(self.draft())
        view = dict(self.view, snapshot="before", control=dict(paused=False))
        row = dict(event=dict(data=dict(campaign="atlas"), actor=self.actor), command={})
        with (patch.object(self.c, "_ticket", return_value=(row, doc)),
              patch.object(self.d.work, "ask", return_value={"head":"before"}) as ask,
              patch.object(self.c.campaigns, "inspect", return_value=view) as inspect,
              patch.object(self.d.work, "apply", return_value=dict(repeated=False)) as apply):
            for state in ("read", "completed", "withdrawn"):
                row["command"]["state"] = state
                self.assertEqual(self.c.withdraw(self.actor, "delivery"), state)
            apply.assert_not_called()
            for state in ("pending", "attempting", "accepted", "unknown"):
                row["command"]["state"] = state
                self.assertEqual(self.c.withdraw(membership.DISPATCHER, "delivery"), "withdrawn")
                self.assertEqual(apply.call_args.kwargs["expect"], "before")
                self.assertEqual(apply.call_args.args[1]["answer"]["from"], [state])
            with self.assertRaises(Problem):
                self.c.withdraw(fixture.agent("orchard"), "delivery")
            ask.side_effect = [{"head":"old"}, {"head":"before"}, {"head":"before"}]
            inspect.side_effect = [Problem("snapshot no longer current"), view]
            self.assertEqual(self.c.withdraw(membership.DISPATCHER, "delivery"), "withdrawn")

    def test_prior_reader_can_confirm_while_an_unread_notice_stays_blocked(self):
        doc = decode(self.draft())
        recipient = fixture.agent("Ash-W")
        row = dict(event=dict(data=dict(owner=membership.owner(recipient), grant="grant", campaign="atlas"), actor=self.actor),
                   command=dict(state="read"))
        cut = dict(head="previous", answers=[dict(paused=False),dict(value=None)])
        with (patch.object(self.c, "_ticket", return_value=(row, doc)),
              patch.object(self.c, "_read_receipt") as proof,
              patch.object(self.c, "_recheck", side_effect=Problem("revoked")),
              patch.object(self.d.work, "value", return_value=(None,2)),
              patch.object(self.d.work, "ask", return_value=cut),
              patch.object(self.d.work, "apply", return_value=dict(repeated=False)) as apply):
            self.assertTrue(self.c.read(recipient, "delivery").startswith("Reread only"))
            proof.assert_called_once()
            self.assertTrue(self.c.ack(recipient, "delivery"))
            self.assertEqual(apply.call_args.kwargs["expect"], "previous")
            with self.assertRaises(Problem):
                self.c.read(fixture.agent("Other"), "delivery")
            cut["answers"][1]["value"] = True
            with self.assertRaisesRegex(Problem, "stopped"):
                self.c.read(recipient, "delivery")
            row["command"]["state"] = "unknown"
            with self.assertRaisesRegex(Problem, "revoked"):
                self.c.read(recipient, "delivery")

    def test_retry_fences_the_exact_withdrawn_command_and_changes_only_its_id(self):
        doc = decode(self.draft())
        batch = channel.batch_id(doc)
        seat = doc["recipients"][1]
        prior = channel.recipient_id(batch, seat["owner"])
        data = dict(campaign="atlas", batch=batch, document=key(doc), owner=seat["owner"], grant="grant")
        row = dict(event=dict(kind="CampaignDelivery", actor=self.actor, data=data), command=dict(state="unknown"))
        with (patch.object(self.d.work, "show", side_effect=lambda ref: row if ref == prior else None),
              patch.object(self.d.work, "value", return_value=(None,0)), patch.object(self.d.work, "apply") as apply,
              patch.object(self.c, "_ticket", return_value=(row,doc)), patch.object(self.c, "_available") as free,
              patch.object(self.c, "_usage", return_value={batch:doc}) as usage,
              patch.object(self.c, "_recheck", return_value=(self.grant,"head")) as gate):
            with self.assertRaises(Problem):
                self.c.retry(self.actor, prior, "grant")
            apply.assert_not_called()
            row["command"]["state"] = "withdrawn"
            fresh = self.c.retry(self.actor, prior, "grant")
            self.assertNotEqual(prior, fresh)
            gate.assert_called_once_with(self.actor, "grant", doc, seat["owner"])
            self.assertIn(itl.check(command=prior, state=["withdrawn"]), apply.call_args.args)
            issue, = [c["issue"] for c in apply.call_args.args if "issue" in c]
            self.assertEqual(issue["id"], fresh)
            self.assertEqual(issue["data"], dict(data, previous=prior))
            self.assertEqual(apply.call_args.kwargs["expect"], "head")
            apply.reset_mock()
            free.side_effect = Problem("another command")
            with self.assertRaisesRegex(Problem, "another command"):
                self.c.retry(self.actor, prior, "grant")
            free.side_effect = None
            self.grant["limits"] = dict(policy.MAXIMUM, messages=1)
            usage.return_value = {"other":doc}
            with self.assertRaisesRegex(Problem, "message limit"):
                self.c.retry(self.actor, prior, "new")
            apply.assert_not_called()

    def test_a_new_signature_can_continue_after_control_refresh_but_not_after_manager_replacement(self):
        before = self.grant
        before.update(origin=dict(name="Sketch"), objective="Check the album.")
        commission = dict(before["commission"], control={"dispatchGeneration":3})
        after = dict(before, commission=commission)
        with patch.object(self.c, "signed", side_effect={"old":before,"new":after}.__getitem__):
            self.assertTrue(self.c._same_scope("old", "new"))
            for fields in (dict(generation=2), dict(manager=key("other")), dict(frozen=key("revised"))):
                with patch.dict(commission, fields):
                    self.assertFalse(self.c._same_scope("old", "new"))
            for fields in (dict(work={}), dict(origin={}), dict(objective="Other")):
                with patch.dict(after, fields):
                    self.assertFalse(self.c._same_scope("old", "new"))

    def test_a_dependent_start_waits_for_private_evidence_at_the_recipient(self):
        work = decode(self.draft())["assignment"]
        review = dict(work, item=self.item, revision="c"*40)
        with (patch.object(self.c.evidence, "get", return_value=({}, review)),
              patch.object(self.c, "started", return_value="earlier"),
              patch.object(self.c, "manifest", return_value=dict(assignment=work)),
              patch.object(self.c.evidence, "reviewed") as prior,
              patch.object(self.c.evidence, "integrated", side_effect=Problem("local acceptance missing")) as check):
            condition = dict(local="review")
            self.assertEqual(self.c._dependency(self.view, "grant", condition, delivering=False), "review")
            prior.assert_called_once_with(work, "review", positive=True)
            check.assert_not_called()
            with self.assertRaisesRegex(Problem, "local acceptance missing"):
                self.c._dependency(self.view, "grant", condition, delivering=True)
            with self.assertRaisesRegex(Problem, "after.local"):
                self.c._dependency(self.view, "grant", dict(landed=["c"*40]), delivering=False)
            with patch.dict(review, campaign="other"), self.assertRaisesRegex(Problem, "outside"):
                self.c._dependency(self.view, "grant", condition, delivering=False)

    def test_an_attempt_cannot_cross_a_hold_pause_or_global_stop(self):
        c = self.c
        with patch.object(c, "_inspect", return_value=self.view), patch.object(self.d.work, "value", return_value=("g",1)):
            grant = dict(self.grant, sequence=1)
            self.view.update(state="active", eligible=True, control=dict(paused=False, stopped=False))
            for change, why in ((dict(state="paused"), "paused"), (dict(holds=["hold"]), "on hold"),
                                (dict(control=dict(stopped=True)), "stopped")):
                with self.subTest(reason=why), patch.dict(self.view, change), self.assertRaisesRegex(Problem, why):
                    c._check("atlas", "g", grant)

    def test_a_foreign_write_rechecks_the_signed_grant_without_a_second_signature(self):
        d = self.d
        d.scope = key("scope")
        self.view.update(snapshot="head")
        doc = dict(format=policy.FORMAT, action="approve", namespace=d.scope, sequence=1, start=1,
                   until=100, commission={"campaign":"atlas"})
        raw = canonical(doc)
        d.verifier.verify.return_value = doc
        d.vault.save.return_value = key("saved")
        with (patch.object(self.c, "_inspect", return_value=self.view),
              patch.object(self.c, "prepare_at", return_value=raw) as rebuild,
              patch.object(d.work, "show", return_value=None),
              patch.object(d.work, "apply", side_effect=[itl.Refused("headMoved", "other team"), {}])):
            self.c.commit(raw, b"trial")
            self.assertEqual(rebuild.call_count, 2)
            self.assertEqual(d.verifier.verify.call_count, 2)

    def test_status_rechecks_both_members_when_one_receives_a_replacement(self):
        doc = decode(self.draft())
        batch = channel.batch_id(doc)
        old = dict(value=None)
        first = channel.recipient_id(batch, doc["recipients"][0]["owner"])
        pending = dict(command=dict(state="pending"))
        done = dict(command=dict(state="completed"))
        reads = [dict(head="old", answers=[old, old]), dict(head="new", answers=[done, done]),
                 dict(head="new", answers=[old, dict(value="replacement")]),
                 dict(head="new", answers=[done, pending])]
        with (patch.object(self.c, "manifest", return_value=doc),
              patch.object(self.d.work, "ask", side_effect=reads),
              patch.object(self.c, "_verify_receipt") as verify):
            rows = self.c.status(batch)
            self.assertEqual([r["delivery"] for r in rows], [first, "replacement"])
            self.assertEqual([r["state"] for r in rows], ["completed", "pending"])
            self.assertEqual(verify.call_count, 2)
            doc["operation"] = "close"
            self.c.evidence.closed.return_value = {doc["recipients"][0]["owner"]}
            self.d.work.ask.side_effect = reads[2:]
            self.assertEqual([r["closed"] for r in self.c.status(batch)], [True, False])

    def test_approval_at_item_opening_allows_an_exception_and_a_later_start(self):
        opening = self.opened["id"]
        self.grant.update(membership=opening, origin=dict(name="Sketch", owner=key("advisor")))
        raw = self.c.draft(self.actor, "grant", "exception", item=self.item, reason="decision")
        doc = decode(raw)
        self.assertEqual(doc["evidence"], [opening])
        queue = self.read.return_value
        self.read.side_effect = {key("queue"):queue, key(doc):doc}.__getitem__
        self.d.vault.save.return_value = key(doc)
        work = self.d.work
        with (patch.object(work, "show", return_value=None) as show, patch.object(work, "apply") as apply,
              patch.object(work, "events", return_value=[])):
            batch = self.c.issue(self.actor, raw)
            record = apply.call_args.args[0]["record"]
            self.assertEqual(record["inputs"], sorted({opening, "grant"}))
            show.return_value = dict(event=record)
            self.assertEqual(self.c.manifest(batch), doc)
            policy.budget(self.grant, [self.c.manifest(batch)], decode(self.draft()))

    # guards: esc-cd14b3925e0d4cb9aad2618b24eace63
    def test_dispatch_labels_cannot_attribute_approval_to_the_user(self):
        entry = dict(phase="links", goal="Check tree links.", areas=["leaves"])
        allowed = {"atlas/task/index": entry}
        view = dict(self.view, state="active", eligible=True, control={})
        def permit(work=allowed):
            return policy.permission(view, dict(name="Sketch"), key("scope"), 1, "Check the index.",
                                     work, policy.MAXIMUM, 10, 200)
        def queue(name):
            work = dict(self.sample["sender"], task=name)
            work.pop("recipients")
            return policy.ticket(self.view, dict(work, item=key(work)))
        self.assertEqual(permit()["work"], allowed)
        self.assertEqual(queue("atlas/task/check-labels")["team"], "Ash")
        claim = "approved-by-Filip"
        name = "atlas/task/" + claim
        for field, call in (("discovery", lambda: queue(name)), ("approved work", lambda: permit({name: entry})),
                            ("approved phase", lambda: permit({"atlas/task/index": dict(entry, phase=claim)}))):
            with self.subTest(field=field), self.assertRaisesRegex(Problem, "possible decision"):
                call()
        for fields in (dict(retained=[claim, "Birch"]), dict(members=[dict(view["members"][0], seat=claim)])):
            with self.subTest(field=next(iter(fields))), patch.dict(view, fields), self.assertRaisesRegex(Problem, "possible decision"):
                permit()

    def issue_beside(self, doc, earlier):
        """Offer a freshly checked document with a pending command for the same owner."""
        old = dict(event=dict(data=dict(batch="prior")))
        self.read.return_value = doc
        self.d.vault.save.return_value = key(doc)
        with (patch.object(self.d.work, "show", return_value=None),
              patch.object(self.c, "_build", return_value=(doc, self.grant, "cut")),
              patch.object(self.c, "_usage", return_value={}),
              patch.object(self.c, "manifest", return_value=earlier),
              patch.object(self.d.work, "events", return_value=[old] if earlier else []),
              patch.object(self.d.work, "apply") as apply):
            self.c.issue(self.actor, canonical(doc))
            return apply.call_args.args

    # guards: esc-59664a1c6ff74a3cac4da374032976fa
    def test_one_pending_exception_cannot_block_another_report(self):
        self.grant.update(membership=self.opened["id"], origin=dict(name="Sketch", owner=key("advisor")))
        self.view["head"] = self.opened["id"]
        report = decode(self.c.draft(self.actor, "grant", "summary"))
        earlier = dict(report, operation="exception", grant="orchard")
        self.assertTrue(any("issue" in op for op in self.issue_beside(report, earlier)))
        self.assertTrue(any("issue" in op for op in self.issue_beside(report, dict(earlier, grant="grant"))))
        question = dict(report, operation="question")
        self.assertTrue(any("issue" in op for op in self.issue_beside(question, earlier)))
        self.assertTrue(any("issue" in op for op in self.issue_beside(report, question)))
        with self.assertRaisesRegex(Problem, "earlier campaign receipt"):
            self.issue_beside(question, question)

    # guards: esc-7a7e05c8c48d4aedbffbc243bf6739f1
    def test_a_corrected_review_gets_its_own_close_after_supersession(self):
        doc = decode(self.draft())
        def close(review):
            return dict(doc, operation="close", arguments=dict(item=self.item, after=dict(local=review)))
        def slot(current, prior):
            ops = self.issue_beside(close(current), prior)
            name, = [op["put"]["name"] for op in ops if "put" in op]
            return name
        old = slot("old", None)
        with self.subTest("withdrawn"):
            self.assertNotEqual(old, slot("new", None))
        with patch.object(self.c.evidence, "last", return_value="new"):
            with self.subTest("pending"):
                self.assertNotEqual(old, slot("new", close("old")))
            with self.assertRaisesRegex(Problem, "earlier campaign receipt"):
                slot("new", close("new"))

    # guards: esc-73495509de7a488ab685b7eccce46c44
    def test_lost_first_read_can_resume_only_while_still_authorized(self):
        doc = decode(self.draft())
        reader = fixture.agent("Ash-R")
        row = dict(event=dict(data=dict(owner=membership.owner(reader), grant="grant", campaign="atlas"), actor=self.actor),
                   command=dict(state="read"))
        cut = dict(head="cut", answers=[dict(paused=False, command=row["command"]),dict(value=None)])
        with (patch.object(self.c, "_ticket", return_value=(row, doc)),
              patch.object(self.c, "_read_receipt"), patch.object(self.d.work, "ask", return_value=cut),
              patch.object(self.d.work, "value", return_value=("grant",1)),
              patch.object(self.c, "_recheck", return_value=(self.grant, "cut")) as check,
              patch.object(self.d.work, "apply") as write):
            again = self.c.read(reader, "notice")
            self.assertIn("unconfirmed", again)
            self.assertTrue(again.endswith(doc["text"]))
            check.side_effect = Problem("superseded")
            self.assertTrue(self.c.read(reader, "notice").startswith("Reread only"))
            row["command"]["state"] = "completed"
            self.assertTrue(self.c.read(reader, "notice").startswith("Reread only"))
            write.assert_not_called()

    # guards: esc-e27c2f0ba8144601aa218cb1370b78d5
    def test_acknowledging_a_start_does_not_finish_the_assignment(self):
        doc = decode(self.draft())
        reader = fixture.agent("Ash-W")
        row = dict(event=dict(data=dict(owner=membership.owner(reader), grant="grant", campaign="atlas"), actor=self.actor),
                   command=dict(state="completed"))
        cut = dict(head="cut", answers=[dict(paused=False, command=row["command"]), dict(value=None)])
        with (patch.object(self.c, "_ticket", return_value=(row, doc)),
              patch.object(self.c, "_read_receipt"), patch.object(self.d.work, "ask", return_value=cut),
              patch.object(self.d.work, "value", return_value=("grant",1)),
              patch.object(self.c, "_recheck", return_value=(self.grant, "cut")) as check,
              patch.object(self.d.work, "apply") as write):
            self.assertFalse(self.c.ack(reader, "notice"))
            again = self.c.read(reader, "notice")
            self.assertIn("acknowledged", again)
            self.assertIn("before continuing", again)
            self.assertIn("Do not repeat completed work", again)
            self.assertTrue(again.endswith(doc["text"]))
            check.side_effect = Problem("assignment settled")
            self.assertTrue(self.c.read(reader, "notice").startswith("Reread only"))
            write.assert_not_called()

    def test_an_approved_document_still_needs_the_current_slot_clock_and_owners(self):
        c = channel.CampaignDispatch(self.d)
        advisor = dict(name="Sketch", owner=key("advisor"))
        self.view.update(eligible=True, control=dict(paused=False, stopped=False), state="active")
        grant = dict(self.grant, sequence=3, origin=advisor, commission=policy.identity(self.view))
        with (patch.object(c, "_inspect", return_value=self.view),
              patch.object(self.d.work, "value", return_value=("grant", 3)) as slot,
              patch.object(channel.ordinary, "origin", return_value=(advisor, "advisor", {})) as current):
            def check():
                return c._check("atlas", "grant", grant)
            self.assertEqual(check(), (grant, self.view, "advisor"))
            for selected in ((None, 4), ("another", 3), ("grant", 2)):
                slot.return_value = selected
                with self.subTest(slot=selected), self.assertRaisesRegex(Problem, "revoked"):
                    check()
            slot.return_value = ("grant", 3)
            for change in (dict(eligible=False), dict(manager=key(7)), dict(base="f"*40), dict(generation=2)):
                with self.subTest(change=change), patch.dict(self.view, change), self.assertRaisesRegex(Problem, "changed"):
                    check()
            for now in (grant["start"]-1, grant["until"]):
                self.d.clock.return_value = now
                with self.subTest(now=now), self.assertRaisesRegex(Problem, "expired"):
                    check()
            self.d.clock.return_value = grant["start"]
            current.return_value = (dict(advisor, owner=key("another")), "advisor", {})
            with self.assertRaisesRegex(Problem, "recipient changed"):
                check()

    def test_signed_grant_pins_its_operator_namespace_and_opening(self):
        d = self.d
        d.scope = key("journal")
        grant = dict(self.grant, format=policy.FORMAT, action="approve", namespace=d.scope, membership=key("head"))
        d.verifier.verify.return_value = grant
        marker = key([channel.PREFIX, grant])
        data = dict(document=key(grant), proof=key("proof"), campaign="atlas", action="approve")
        event = dict(actor=channel.OPERATOR, inputs=[grant["membership"]], data=data)
        with patch.object(pairing, "event", return_value=event):
            self.assertEqual(self.c.signed(marker), grant)
            for change in (dict(actor=self.actor), dict(inputs=[key("different")])):
                with self.subTest(change=change), patch.dict(event, change), self.assertRaises(Problem):
                    self.c.signed(marker)
            with patch.object(d, "scope", key("different")), self.assertRaises(Problem):
                self.c.signed(marker)
            with (patch.object(d.work, "value", return_value=(marker,1)),
                  patch.object(channel.ordinary, "origin", return_value=({}, None, None)),
                  self.assertRaisesRegex(Problem, "revoke the active")):
                self.c.prepare_at(self.view, grant)

    def test_authorization_must_cover_the_same_journal_read(self):
        c = channel.CampaignDispatch(self.d)
        self.view.update(snapshot="selected")
        with patch.object(c.campaigns, "authorize", return_value="selected") as authorize:
            self.assertEqual(c._authorize(self.view, self.actor, "Ash"), "selected")
            authorize.assert_called_once_with(self.actor, "atlas", self.view["head"], 1, "Ash")
            authorize.return_value = "later"
            with self.assertRaisesRegex(itl.Refused, "headMoved"):
                c._authorize(self.view, self.actor, "Ash")

    def test_new_digest_cannot_move_a_ticket_or_allocate_a_busy_team(self):
        work = decode(self.draft())["assignment"]
        for change in (dict(base="b"*40), dict(parent="Q444"), dict(manager=key(4)), dict(generation=2)):
            other = dict(work, **change)
            with self.subTest(change=change), self.assertRaises(Problem):
                policy.ticket(self.view, dict(other, item=key(other)))
        other = dict(work, task="atlas/task/next", round="Ash-9")
        ref = key(other)
        self.view["outstanding"][ref] = "Ash"
        self.view["history"].append(dict(self.opened, item=ref, evidence="other"))
        self.read.side_effect = {key("queue"):self.read.return_value, "other":dict(queue=other)}.__getitem__
        with self.assertRaisesRegex(Problem, "ambiguous"):
            self.draft()

    def test_each_pair_and_the_whole_grant_have_separate_start_limits(self):
        start = decode(self.draft())
        derived = dict(start, operation="follow-up")
        other = dict(derived, assignment=dict(start["assignment"],team="Birch"))
        grant = dict(self.grant, limits=dict(policy.MAXIMUM, starts=1, discoveries=1))
        policy.budget(grant, [start], other)
        with self.assertRaisesRegex(Problem, "pair start"):
            policy.budget(grant, [start], derived)
        with self.assertRaisesRegex(Problem, "discovery"):
            policy.budget(grant, [derived], other)

    def test_questions_require_both_start_reads_and_the_right_seat(self):
        doc = decode(self.draft())
        def ask(seat="Ash-W", text="Which leaf?"):
            return self.c.draft(self.actor, "grant", "question", item=self.item, seat=seat, question=text)
        read, waiting = dict(command=dict(state="read")), dict(command=dict(state="pending"))
        with (patch.object(self.d.work, "value", return_value=(None, 0)) as start,
              patch.object(self.c, "manifest", return_value=doc), patch.object(self.c, "latest"),
              patch.object(self.c, "_verify_receipt"), patch.object(self.d.work, "show") as show):
            with self.assertRaisesRegex(Problem, "first deliver"):
                ask()
            start.return_value = ("batch", 1)
            show.side_effect = [read, waiting]
            with self.assertRaisesRegex(Problem, "both members"):
                ask()
            show.side_effect = None
            show.return_value = read
            self.assertEqual(len(decode(ask())["recipients"]), 1)
            with self.assertRaisesRegex(Problem, "outside the assigned pair"):
                ask("Birch-W")
            with self.assertRaisesRegex(Problem, "possible decision"):
                ask(text="Does the user agree?")

    def test_issuance_checks_bytes_budget_exclusivity_and_snapshot_before_writing(self):
        raw = self.draft()
        doc, work = decode(raw), self.d.work
        self.d.vault.save.return_value = key(doc)
        self.read.side_effect = {key("queue"):self.read.return_value, key(doc):doc}.__getitem__
        self.grant["limits"] = dict(policy.MAXIMUM, messages=1)
        with (patch.object(work, "show", return_value=None), patch.object(work, "events", return_value=[]),
              patch.object(work, "value", return_value=(None,0)) as slot, patch.object(work, "apply") as apply):
            with self.assertRaisesRegex(Problem, "different sender"):
                self.c.issue(fixture.agent("orchard"), raw)
            with self.assertRaisesRegex(Problem, "draft changed"):
                self.c.issue(self.actor, canonical(dict(doc, text="Other")))
            with patch.object(self.c, "_usage", return_value={"one":doc}), self.assertRaisesRegex(Problem, "message limit"):
                self.c.issue(self.actor, raw)
            with patch.dict(doc, text="Other"), self.assertRaisesRegex(Problem, "inconsistent"):
                self.c.issue(self.actor, raw)
            slot.return_value = ("prior",1)
            with self.assertRaisesRegex(Problem, "already issued"):
                self.c.issue(self.actor, raw)
            apply.assert_not_called()
            slot.return_value = (None,0)
            batch = self.c.issue(self.actor, raw)
            apply.assert_called_once()
            self.assertEqual(apply.call_args.kwargs, dict(expect="cut", id=batch))
            self.assertEqual(sum("issue" in op for op in apply.call_args.args), 2)
            self.assertIn(itl.put(channel.PREFIX+"start/"+self.item, batch, 0), apply.call_args.args)

    def test_one_finding_cannot_start_multiple_follow_ups(self):
        doc = dict(decode(self.draft()), operation="follow-up", evidence=["opening","source","local"])
        self.read.return_value = doc
        work = self.d.work
        name = channel.PREFIX+"finding/source"
        with (patch.object(self.c, "_build", return_value=(doc,self.grant,"cut")),
              patch.object(work, "show", return_value=None), patch.object(work, "events", return_value=[]),
              patch.object(work, "value", return_value=(None,0)) as slot, patch.object(work, "apply") as apply):
            raw = canonical(doc)
            batch = self.c.issue(self.actor, raw)
            self.assertIn(itl.put(name, batch, 0), apply.call_args.args)
            slot.side_effect = lambda k: ("prior",1) if k == name else (None,0)
            with self.assertRaisesRegex(Problem, "already issued"):
                self.c.issue(self.actor, raw)
            apply.assert_called_once()

    def test_a_replacement_leaves_no_route_through_the_original_ticket(self):
        doc = decode(self.draft())
        batch = channel.batch_id(doc)
        seat = doc["recipients"][0]["owner"]
        ref = channel.recipient_id(batch, seat)
        data = dict(owner=seat, batch=batch, grant="grant", document=key(doc))
        event = dict(kind="CampaignDelivery", id=ref, item=channel.PREFIX+ref, actor=self.actor,
                     data=data, inputs=[batch])
        row = dict(event=event, command=dict(selected=True, generation=1, state="pending"))
        with (patch.object(self.c, "manifest", return_value=doc), patch.object(self.d.work, "show", return_value=row),
              patch.object(self.d.work, "value", return_value=(None,0)) as selected):
            self.assertEqual(self.c._ticket(ref), (row,doc))
            with patch.dict(data, document=key("other")), self.assertRaises(Problem):
                self.c._ticket(ref)
            receipt = key([channel.PREFIX, ref, "read"])
            row["command"].update(state="read", answer=receipt)
            note = dict(inputs=[ref], data=dict(delivery=ref, result="read"), actor=fixture.agent("Ash-W"))
            with patch.object(pairing, "event", return_value=note):
                self.c._ticket(ref)
                with patch.dict(note, actor=fixture.agent("Ash-R")), self.assertRaisesRegex(Problem, "receipt"):
                    self.c._ticket(ref)
                selected.return_value = ("new",1)
                self.assertEqual(self.c.latest(batch, seat), "new")
                with self.assertRaisesRegex(Problem, "replaced"):
                    self.c._ticket(ref)

    def test_rechecking_requires_the_same_document_and_replacement_scope(self):
        doc = decode(self.draft())
        seat = doc["recipients"][0]["owner"]
        rebuilt = dict(doc, grant="new")
        with (patch.object(self.c, "_build", return_value=(rebuilt,self.grant,"cut")),
              patch.object(self.c, "_same_scope", return_value=True) as scope):
            def recheck():
                return self.c._recheck(self.actor, "new", doc, seat)
            self.assertEqual(recheck(), (self.grant,"cut"))
            with patch.dict(rebuilt, text="Changed"), self.assertRaisesRegex(Problem, "assignment changed"):
                recheck()
            scope.return_value = False
            with self.assertRaisesRegex(Problem, "different scope"):
                recheck()

    def test_outcomes_reads_and_confirmations_cannot_skip_a_state(self):
        doc = decode(self.draft())
        with (patch.object(self.c, "_delivery") as delivery, patch.object(self.c, "_transition") as change):
            for state in ("pending", "withdrawn"):
                delivery.return_value = (doc,state,self.grant,"cut")
                with self.subTest(state=state), self.assertRaisesRegex(Problem, "no unresolved attempt"):
                    self.c.outcome(self.actor, "d", "accepted")
                with self.subTest(state=state), self.assertRaisesRegex(Problem, "no current offer"):
                    self.c.read(self.actor, "d")
            for state in ("pending", "attempting", "accepted", "unknown", "withdrawn"):
                delivery.return_value = (doc,state,self.grant,"cut")
                with self.subTest(state=state), self.assertRaisesRegex(Problem, "read the original"):
                    self.c.ack(self.actor, "d")
            change.assert_not_called()

    def test_a_review_must_be_current_and_match_its_latest_worker_handoff(self):
        work = decode(self.draft())["assignment"]
        sent = dict(work, revision="b"*40)
        reviewed = dict(sent, positive=True)
        latest = dict(review="review", handoff="handoff")
        events = dict(handoff=(dict(actor=fixture.agent("Ash-W")), sent),
                      review=(dict(actor=fixture.agent("Ash-R"), inputs=["handoff"]), reviewed))
        proof = self.c.evidence
        with (patch.object(proof, "last", side_effect=lambda item, kind: latest[kind]),
              patch.object(proof, "get", side_effect=lambda ref, kind, item: events[ref]),
              patch.object(proof.registry, "inspect", return_value=self.view)):
            self.assertEqual(proof.reviewed(work, "review", positive=True), reviewed)
            with self.assertRaises(Problem):
                proof.reviewed(work, "review", positive=False)
            for field in ("review", "handoff"):
                with self.subTest(field=field), patch.dict(latest, {field:"new"}), self.assertRaises(Problem):
                    proof.reviewed(work, "review", positive=True)

    # guards: esc-f0ea19c255de4264b6c591a17ad08315
    def test_renewal_keeps_the_current_work_for_a_prior_reader_only(self):
        doc = decode(self.draft())
        reader = fixture.agent("Ash-W")
        recipient = membership.owner(reader)
        data = dict(campaign="atlas", owner=recipient, grant="grant")
        row = dict(event=dict(data=data, actor=self.actor), command=dict(state="completed"))
        cut = dict(head="cut", answers=[dict(paused=False, command=row["command"]), dict(value=None)])
        with (patch.object(self.c, "_ticket", return_value=(row, doc)),
              patch.object(self.c, "_read_receipt"), patch.object(self.d.work, "ask", return_value=cut),
              patch.object(self.d.work, "value", return_value=("renewal", 2)) as selected,
              patch.object(self.c, "_recheck", return_value=(self.grant, "cut")) as check):
            self.assertIn("before continuing", self.c.read(reader, "notice"))
            check.assert_called_once_with(self.actor, "renewal", doc, recipient)
            selected.assert_called_once_with(channel.permission_slot("atlas"))
            check.side_effect = Problem("different scope for recovery")
            self.assertIn("different scope", self.c.read(reader, "notice"))
            check.reset_mock()
            row["command"]["state"] = "accepted"
            with self.assertRaises(Problem):
                self.c.read(reader, "notice")
            check.assert_called_once_with(self.actor, "grant", doc, recipient)

    def held(self):
        work = dict(self.sample["queue"], base="b"*40)
        work.pop("item")
        item = key(work)
        work["item"] = item
        self.opened.update(item=item, evidence=key("selection reason"))
        marker = key("commission")
        self.view.update(outstanding={item:"Ash", marker:"Ash"}, head=self.opened["id"])
        task = dict(task=work["task"], origin=[], reason=key("plan"), version=1, decision=None, waitingFor=[],
                    held=dict(work=work, version=1, reason=self.opened["evidence"], status="assigned"))
        task.update(accepted=None, attempts=[task["held"]])
        self.queue.return_value = dict(policy.scope(self.view), head=key("queue head"), membership=self.view["head"],
                                       eligible=True, base=self.view["base"], branch="c"*40,
                                       summary=dict(exceptions=[], decisions={}), tasks={task["task"]:task})
        return item, task

    # guards: esc-d9db36f50a5d4cfea2d33fc78de0f027
    def test_a_queue_assignment_uses_the_held_base_and_ignores_the_commission_marker(self):
        item, task = self.held()
        def start():
            return decode(self.c.draft(self.actor, "grant", "start", item=item))
        doc = start()
        self.assertEqual(doc["assignment"]["base"], "b"*40)
        self.assertEqual(key(doc["assignment"]), item)
        self.read.assert_not_called()
        for change in (dict(reason=key(9)), dict(version=2)):
            with self.subTest(change=change), patch.dict(task["held"], change), self.assertRaises(Problem):
                start()
        with patch.dict(task, held=None), self.assertRaises(Problem):
            start()
        with patch.dict(self.queue.return_value, membership=key(5)), self.assertRaises(itl.Refused):
            start()
        self.read.assert_not_called()

    def test_an_unanswered_queue_decision_stops_work_but_keeps_questions_and_reports(self):
        item, task = self.held()
        self.grant.update(membership=self.view["head"], origin=dict(name="Sketch", owner=key("advisor")))
        doc = decode(self.c.draft(self.actor, "grant", "start", item=item))
        recipient = doc["recipients"][0]["owner"]
        def deliver():
            return self.c._recheck(self.actor, "grant", doc, recipient)
        with patch.dict(task, waitingFor=["unknown"]):
            self.assertEqual(deliver(), (self.grant, "cut"))
        for reason in ("stale-attempt", "released-outside-queue", "withdrawn", "prerequisite"):
            with self.subTest(reason=reason), patch.dict(task, waitingFor=[reason]), self.assertRaises(Problem):
                deliver()
        task.update(decision=key(1), waitingFor=[key(1), "unknown"])
        with self.assertRaisesRegex(Problem, "queue task blocked"):
            deliver()
        with self.assertRaisesRegex(Problem, "queue task blocked"):
            self.c.draft(self.actor, "grant", "start", item=item)
        self.c.draft(self.actor, "grant", "exception", item=item, reason="decision")
        with patch.object(self.c, "started", return_value="batch"):
            self.c.draft(self.actor, "grant", "question", item=item, seat="Ash-W", question="Which leaf?")
        task["waitingFor"].append("released-outside-queue")
        with self.assertRaisesRegex(Problem, "queue task blocked"):
            self.c.draft(self.actor, "grant", "exception", item=item, reason="decision")

    def test_the_queue_discovery_and_the_dispatch_finding_must_name_the_same_origin(self):
        item, task = self.held()
        task.update(origin=["atlas/task/leaf"], reason=key("finding"))
        with patch.object(self.c.evidence, "get", return_value=({},dict(task="atlas/task/leaf"))) as get:
            self.assertEqual(self.c.assignment(self.view, item, "follow-up")[2], task["reason"])
            get.assert_called_once_with(task["reason"], "finding")
            task["origin"] = ["atlas/task/other"]
            with self.assertRaisesRegex(Problem, "different discovery origin"):
                self.c.assignment(self.view, item, "follow-up")

    def reporting(self):
        self.grant.update(membership=self.view["history"][0]["id"], origin=dict(name="Sketch", owner=key("advisor")))

    # guards: esc-d495300b42a74bc9aa55e5f11989b2af
    def test_only_queue_attempts_count_in_the_summary_at_each_cut(self):
        item, _ = self.held()
        marker = dict(id=key("reservation"), action="open", item=key("commission"))
        self.view["history"].insert(0, marker)
        self.view["history"].append(dict(id=key("last"), action="settle", item=item))
        self.reporting()
        for event, counts in zip(self.view["history"], ((0,0,0), (1,0,1), (1,1,0)), strict=True):
            doc = decode(self.c.draft(self.actor, "grant", "summary", asof=event["id"]))
            self.assertIn("Items opened %d. Settled %d. Outstanding %d." % counts, doc["text"])

    # guards: esc-eb4b1808529a462fa86c0a71cc8f94a1
    def test_signed_task_uses_its_signed_goal_even_if_the_queue_has_an_origin(self):
        item, task = self.held()
        task.update(origin=["atlas/task/source"], reason=key("split"))
        doc = decode(self.c.draft(self.actor, "grant", "start", item=item))
        self.assertIn("Count trees.", doc["text"])
        with patch.dict(self.grant, work={}), self.assertRaisesRegex(Problem, "outside signed work"):
            self.c.draft(self.actor, "grant", "start", item=item)

    # guards: esc-90238fafa92c47eca1a8740895e2a6f5
    def test_changed_inputs_still_allow_contact_to_reconcile_the_same_round(self):
        item, task = self.held()
        self.reporting()
        for waits in (["stale-attempt"], ["atlas/task/labels", "stale-attempt"], ["a"*40, "stale-attempt"]):
            task.update(version=2, waitingFor=waits)
            with self.subTest(waits=waits), patch.object(self.c, "started", return_value="batch"):
                self.c.draft(self.actor, "grant", "question", item=item, seat="Ash-W", question="Have you stopped?")
                self.c.draft(self.actor, "grant", "exception", item=item, reason="uncertain")
        for kind in ("start", "follow-up", "revision", "close"):
            with self.subTest(kind=kind), self.assertRaises(Problem):
                self.c.assignment(self.view, item, kind)
        with patch.dict(task["held"], status="withdrawn"), self.assertRaises(Problem):
            self.c.assignment(self.view, item, "question")

    # guards: esc-c98dd7e5185b4a938e6cfd16a7acaf40
    def test_scope_exception_for_an_unassigned_task_lapses_when_answered(self):
        _, task = self.held()
        self.reporting()
        decision, event = key("pending"), key("discovery")
        task.update(held=None, decision=decision, attempts=[])
        name = task["task"]
        queue = self.queue.return_value
        pending = dict(task=name, issue="scope", reason=decision, version=1, owner="Filip")
        queue["summary"]["decisions"][decision] = pending
        queue["history"] = [dict(id=event, action="discover", reason=decision, specs=[dict(task=name)])]
        doc = decode(self.c.draft(self.actor, "grant", "exception", task=name, reason="scope"))
        self.assertIn(event, doc["evidence"])
        self.assertIn(decision, doc["text"])
        self.assertEqual([s["seat"] for s in doc["recipients"]], ["Sketch"])
        with patch.dict(pending, owner="manager"), self.assertRaises(Problem):
            self.c._recheck(self.actor, "grant", doc, key("advisor"))
        task["decision"] = None
        with self.assertRaises(Problem):
            self.c._recheck(self.actor, "grant", doc, key("advisor"))

    # guards: esc-c3527c8bddd24ac5b18e78c75fda885b
    def test_an_accepted_attempt_can_still_close_but_cannot_start_again(self):
        item, task = self.held()
        attempt = task["held"]
        work = dict(attempt["work"])
        work.pop("item")
        receipt = dict(work, kind="local-acceptance", revision="d"*40, review=key("review"), checks=key("checks"))
        attempt.update(status="on-branch", expected=receipt)
        task.update(held=None, accepted=key(receipt))
        self.queue.return_value["included"] = [key(receipt)]
        del self.view["outstanding"][item]
        self.view["history"].append(dict(id=key("accept"),action="settle",item=item))
        with (patch.object(self.c.evidence, "integrated", return_value="receipt"),
              patch.object(self.c.evidence, "get", return_value=({},dict(receipt,item=item))) as get):
            for kind in ("close", "closed"):
                self.assertEqual(self.c.assignment(self.view, item, kind)[0], work)
            for kind in ("start", "question", "revision"):
                with self.subTest(kind=kind), self.assertRaises(Problem):
                    self.c.assignment(self.view, item, kind)
            with patch.dict(self.queue.return_value, included=[]), self.assertRaises(Problem):
                self.c.assignment(self.view, item, "close")
            get.return_value = ({}, dict(receipt, item=item, checks=key("different")))
            with self.assertRaises(Problem):
                self.c.assignment(self.view, item, "close")
        next_item, _ = self.held()
        prior = key("previous")
        # The next selection still has to wait for both members of the old round.
        self.queue.return_value["tasks"]["atlas/task/previous"] = dict(
            held=None, attempts=[dict(status="on-branch", work=dict(item=prior, team="Ash"))])
        owners = [m["owner"] for m in policy.recipients(self.view, "Ash")]
        with patch.object(self.d.work, "value", return_value=("older-batch",1)):
            self.c.evidence.closed.return_value = {owners[0]}
            with self.assertRaisesRegex(Problem, "previous campaign round"):
                self.c.assignment(self.view, next_item, "start")
            other = self.queue.return_value["tasks"]["atlas/task/previous"]["attempts"][0]["work"]
            with patch.dict(other, team="Birch"):
                self.assertEqual(self.c.assignment(self.view, next_item, "start")[0]["team"], "Ash")
            self.c.evidence.closed.return_value = set(owners)
            self.assertEqual(self.c.assignment(self.view, next_item, "start")[0]["team"], "Ash")
