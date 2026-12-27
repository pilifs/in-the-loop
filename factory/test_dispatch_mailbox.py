"""ID-free receipt on invented delivery records and a disposable protected bundle."""
from contextlib import nullcontext
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "lib/tools")]
from cost_tier import cost
from engine.python import itl_work as itl
from factory import dispatch_bundle
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import LINE, key
from factory.commands import dispatch
from factory.rules.pair_dispatch import canonical
from factory.services import dispatch_delivery as deliveries, dispatch_recipient as recipient
from factory.services import dispatch_permission as permission
from factory.services.dispatch_lab import rehearsal
from factory.services.pair_dispatch import CONTROL, roster, slot
from factory.test_dispatch_groups import DispatchFixture

CASES = json.loads((ROOT / "factory/contracts/pairs_mailbox_v1/examples.json").read_text())


class Mailbox(DispatchFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.work = self.d.work
        self.doc = self.desk.manifest(self.batch)
        self.records[self.ref]["seq"] = 1
        self.docs = {self.batch: self.doc}
        self.desk.manifest.side_effect = self.docs.__getitem__
        self.work.events.side_effect = self.events
        self.work.apply.side_effect = self.save

    def events(self, *, kind, newest, owner=None, command_state=None, data=True, after=0, limit=None):
        if kind == "PairAssigned":
            return iter([self.records[key("assigned")]])
        self.assertEqual((kind, newest, data), ("DispatchDelivery", True, False))
        self.assertEqual(self.values["pairs/owner/Birch-W"][0], "pairs/session/" + owner)
        candidates = [r for r in self.records.values() if r["event"]["kind"] == kind
                      and r["event"]["data"]["owner"] == owner and r["command"]["state"] in command_state
                      and (not after or r["seq"] < after)]
        return iter(sorted(candidates, key=lambda r: -r["seq"])[:limit])

    def save(self, *changes, **kwargs):
        receipt, update = changes[-2]["record"], changes[-1]["answer"]
        current = self.records[update["command"]]["command"]
        self.assertEqual(update["from"], [current["state"]])
        self.assertNotIn(receipt["id"], self.records)
        self.records[receipt["id"]] = dict(event=receipt, recorded=dict(at=150000))
        current.update(state=update["state"], answer=update["answer"])
        return dict(repeated=False)

    def another(self, number):
        ref, batch = key(["delivery", number]), key(["batch", number])
        doc = self.docs[batch] = deepcopy(self.doc)
        doc["draft"] = key(["draft", number])
        doc["recipients"][0]["delivery"] = ref
        row = self.records[ref] = deepcopy(self.records[self.ref])
        row.update(seq=number, command=dict(generation=1, selected=True, state="pending"))
        row["event"].update(id=ref, item="dispatch/" + ref)
        row["event"]["data"].update(batch=batch, manifest=key(doc))
        self.values[slot(doc["draft"])] = (batch, 2)
        return ref

    def page(self, **options):
        return recipient.mailbox(self.desk, self.actor, **options)

    def take(self, **options):
        return self.page(collect=True, **options)

    def test_missed_notice_and_late_offer_share_one_read_and_one_explicit_ack(self):
        page = self.page()
        self.assertEqual(page["items"], [dict(kind="delivery", identity=self.ref, state="unread", version="unread")])
        self.assertNotIn("Blue.", json.dumps(page))
        self.assertFalse(self.work.apply.called)
        taken = self.take()
        self.assertEqual(taken["delivery"], self.ref)
        self.assertEqual(taken["text"], self.desk.read(self.ref, self.actor, with_receipt=True))
        self.assertEqual(self.records[self.ref]["command"]["answer"], key(["receipt", self.ref, "read"]))
        self.assertEqual(self.page()["items"][0]["state"], "read")
        self.assertEqual(self.take()["text"], taken["text"])
        self.assertEqual(self.work.apply.call_count, 1)
        self.desk.queue(self.ref, Mock(side_effect=AssertionError("late client call")))
        self.desk.read(self.ref, self.actor, acknowledge=True)
        self.assertTrue(self.page()["empty"])
        self.assertNotIn("text", self.take())
        self.assertIn("Already acknowledged", self.desk.read(self.ref, self.actor, with_receipt=True))
        self.assertEqual(self.work.apply.call_count, 2)

    def test_owner_pages_drain_in_order_and_recovery_cannot_starve_unread_work(self):
        second, third = self.another(2), self.another(3)
        one = self.page(limit=1)
        self.assertTrue(one["more"])
        self.assertFalse(one["gap"])
        self.assertFalse(one["empty"])
        self.assertEqual(one["items"][0]["identity"], third)
        self.another(4)
        two = self.page(limit=1, cursor=one["cursor"])
        self.assertEqual(two["items"][0]["identity"], second)
        self.assertFalse(self.work.apply.called)
        self.assertEqual([self.take(limit=1)["delivery"] for _ in range(4)],
                         [key(["delivery", 4]), third, second, self.ref])
        recovered = self.take(recover=True)
        self.assertEqual(recovered["items"][0]["state"], "read")
        self.assertEqual(self.take(cursor=recovered["cursor"])["delivery"], third)
        self.assertEqual(self.work.apply.call_count, 4)
        self.values[pairing.active("Birch-W")] = (key("later"), 2)
        self.assertEqual(self.page(cursor=two["cursor"])["status"], "ownership-changed")

    def test_concurrent_offer_wins_the_first_transition_without_duplicate_effects(self):
        def attempt(*changes, **kwargs):
            self.work.apply.side_effect = self.save
            self.assertEqual(changes[-1]["answer"]["state"], "read")
            notice = self.desk.begin(self.ref, "queue")
            self.assertEqual(notice.line, f"A Pairs message is waiting. Delivery {self.ref}.")
            raise itl.Refused("stateMoved", "offer arrived")

        self.work.apply.side_effect = attempt
        self.assertEqual(self.take()["delivery"], self.ref)
        self.desk.finish(self.ref, "accepted")
        self.assertIsNone(self.desk.begin(self.ref, "queue"))
        self.assertEqual(self.records[self.ref]["command"]["state"], "read")
        self.assertEqual(self.work.apply.call_count, 3)  # Refusal, reservation, one successful read.
        self.d.programs.queue.assert_not_called()

    def test_original_reader_after_one_close_and_then_a_new_round(self):
        prior = key("assigned")
        self.values[pairing.active("Birch-W")] = (None, 2)
        closed = dict(kind="PairHandoff", data=dict(state="closed", member=prior),
                      actor=self.actor, inputs=[prior])
        self.records[key(["closed", prior])] = dict(event=closed)
        other = self.another(2)
        first = self.take()
        self.assertEqual(first["delivery"], other)
        self.values[pairing.active("Birch-W")] = (key("later"), 3)
        self.assertNotIn(self.ref, json.dumps(self.page()))
        self.assertEqual(self.take(recover=True)["text"], first["text"])
        self.assertEqual(self.work.apply.call_count, 1)
        replacement = itl.agent("codex", "new-reader")
        self.values["pairs/owner/Birch-W"] = (pairing.session(replacement), 2)
        self.values[pairing.session(replacement)] = ("Birch-W", 1)
        self.values[pairing.session(self.actor)] = (None, 2)
        for name, actor in (("former", self.actor), ("current", replacement)):
            seen = recipient.mailbox(self.desk, actor)
            self.assertEqual(seen["items"], CASES["ownership"][name][1])
            self.assertNotIn("text", recipient.mailbox(self.desk, actor, collect=True))
        self.assertEqual(self.work.apply.call_count, 1)

    # guards: esc-81e94bda96f8443eba1b6f18ae4b08a0
    def test_expired_assignment_leaves_complete_evidence_for_the_new_round(self):
        self.values[pairing.active("Birch-W")] = (key("later"), 3)
        for operation in (self.page, self.take):
            page = operation()
            self.assertEqual((page["status"], page["gap"], page["empty"]), ("complete", False, True))
        later = self.another(2)
        current = self.docs[key(["batch", 2])]
        current["recipients"][0].update(roster(self.work, ["Birch-W"])[0][0][0])
        self.records[later]["event"]["data"]["manifest"] = key(current)
        page = self.page()
        self.assertEqual((page["status"], page["gap"]), ("complete", False))
        self.assertEqual([i["identity"] for i in page["items"]], [later])
        self.records[key("later")]["event"]["data"]["role"] = "reviewer"
        self.assertTrue(self.page()["empty"])
        self.assertFalse(self.work.apply.called)

    # guards: esc-542412d6f82e4c51b5f3a6634d9524ac
    def test_invalid_cursor_is_not_an_ownership_change(self):
        self.another(2)
        available = self.page(limit=1)["cursor"]
        for operation, token in ((self.page, "bad"), (self.page, "available.1.x"), (self.take, available)):
            with self.assertRaisesRegex(Problem, "cursor"):
                operation(cursor=token)
        self.assertFalse(self.work.apply.called)
        unread = self.take()["cursor"]
        with self.assertRaisesRegex(Problem, "cursor"):
            self.take(recover=True, cursor=unread)
        self.values[pairing.active("Birch-W")] = (key("later"), 3)
        self.assertEqual(self.page(cursor=available)["status"], "ownership-changed")
        self.assertEqual(self.work.apply.call_count, 1)

    def test_cancelled_or_unreadable_neighbour_has_no_locator_or_body(self):
        hidden = self.another(2)
        self.values[slot(self.docs[key(["batch", 2])]["draft"])] = ("cancelled", 3)
        self.assertEqual(self.page()["status"], "complete")
        self.assertNotIn(hidden, json.dumps(self.page()))
        self.docs.pop(key(["batch", 2]))
        page = self.page()
        self.assertEqual(page["status"], "partial")
        self.assertEqual([i["identity"] for i in page["items"]], [self.ref])
        taken = self.take()
        self.assertNotIn(hidden, json.dumps(taken))
        self.assertEqual(taken["delivery"], self.ref)
        self.desk.read(self.ref, self.actor, acknowledge=True)
        self.assertEqual(self.page()["status"], "unavailable")
        self.assertFalse(self.page()["empty"])

    def test_gaps_and_valid_neighbours_survive_unrelated_writes_but_not_owner_loss(self):
        hidden = self.another(2)
        ask = self.work.ask.side_effect
        self.work.ask.side_effect = lambda *qs: dict(ask(*qs), head=key(self.work.ask.call_count))

        def lookup(ref):
            if ref == hidden:
                raise itl.Unavailable("private detail")
            return self.records.get(ref)

        with patch.object(self.work, "show", side_effect=lookup):
            start = self.page(limit=1)
            self.assertTrue(start["gap"] and start["more"])
            self.assertNotIn(hidden, json.dumps(start))
            after = self.page(cursor=start["cursor"])
            self.assertEqual(after["items"][0]["identity"], self.ref)
            self.assertEqual(self.page()["evidence"], self.page()["evidence"])
            self.assertEqual(self.page()["items"], after["items"])

        def replace(*args):
            self.values["pairs/owner/Birch-W"] = (pairing.session(self.actor), 3)
            return self.docs[args[0]]

        self.desk.manifest.side_effect = replace
        self.assertEqual(self.take()["status"], "ownership-changed")
        self.assertFalse(self.work.apply.called)

    def test_lost_reply_is_recovered_by_the_original_receipt(self):
        transition = self.desk.transition

        def lost(*args, **kwargs):
            transition(*args, **kwargs)
            raise itl.Unrecorded("reply lost")

        with patch.object(self.desk, "transition", side_effect=lost):
            recovered = self.take()
        self.assertIn("Blue.", recovered["text"])
        self.assertEqual(self.take(recover=True)["text"], recovered["text"])
        self.assertEqual(self.work.apply.call_count, 1)

    def test_a_late_failure_never_reads_a_second_instruction(self):
        second = self.another(2)
        transition = self.desk.transition

        def lost(*args, **kwargs):
            transition(*args, **kwargs)
            raise itl.Unavailable("evidence vanished")

        with patch.object(self.desk, "transition", side_effect=lost):
            outcome = self.take()
        self.assertTrue(outcome["gap"] and outcome["more"])
        self.assertNotIn("text", outcome)
        self.assertEqual(self.records[self.ref]["command"]["state"], "pending")
        self.assertEqual(self.take(recover=True)["delivery"], second)
        self.assertEqual(self.take(cursor=outcome["cursor"])["delivery"], self.ref)
        self.assertEqual(self.work.apply.call_count, 2)

    def test_missing_frozen_pages_never_create_a_read_or_substitute_live_text(self):
        page = dict(members=["Birch-W"], digest=key("private"), path="absent")
        self.doc["group"]["pages"].append(page)
        self.records[self.ref]["event"]["data"]["manifest"] = key(self.doc)
        self.d.vault.read.side_effect = Problem("missing private page")
        self.assertEqual(self.page()["items"][0]["identity"], self.ref)
        self.d.vault.read.assert_not_called()
        outcome = self.take()
        self.assertEqual(outcome["status"], "unavailable")
        self.assertNotIn("private", json.dumps(outcome))
        self.assertFalse(self.work.apply.called)

    def test_changed_role_move_grant_and_switch_never_expose_an_item(self):
        for name, value in (("pairs/moving/Birch-W", key("move")), (CONTROL, "stopped"),
                            (permission.PERMISSION, key("replacement")),
                            ("pairs/owner/Birch-W", "other"), ("pairs/active/Birch-W", key("later"))):
            with self.subTest(name), patch.dict(self.values, {name: (value, 2)}):
                self.assertNotIn(self.ref, json.dumps(self.page()))
                self.assertNotIn("text", self.take())
        data = self.records[key("assigned")]["event"]["data"]
        with patch.dict(data, role="reviewer"):
            self.assertNotIn("text", self.take())
        for now in (200, 300):
            with patch.object(self.d, "clock", return_value=now):
                self.assertNotIn("text", self.take())
        self.assertFalse(self.work.apply.called)

    def test_final_refusals_and_temporary_conditions_are_distinct(self):
        for why in ("close replaced", "work already assigned", "pair has other work",
                    "this question was already answered", "delivery is no longer selected",
                    "only the intended session may collect this message",
                    "only the original Claude actions session can handle this message",
                    "outside the opening seats or changed recipient"):
            with self.subTest(why), patch.object(self.desk, "ticket", side_effect=Problem(why)):
                self.assertTrue(self.page()["empty"])
        for why in ("workspace moving for Birch-W", "cannot check the writer line for a",
                    "wrong list or activation", "unknown verification failure"):
            with self.subTest(why), patch.object(self.desk, "ticket", side_effect=Problem(why)):
                self.assertTrue(self.page()["gap"])
        self.assertFalse(self.work.apply.called)

    def test_timeout_and_unavailable_source_never_report_empty(self):
        with patch.object(recipient.time, "monotonic", return_value=20):
            page = self.page(deadline=20)
        self.assertEqual(page["status"], "unavailable")
        self.assertFalse(page["empty"])
        self.assertFalse(self.work.events.called)
        with patch.object(recipient.time, "monotonic", side_effect=[19, 19, 19, 20]):
            late = self.page(deadline=20)
        self.assertTrue(late["gap"])
        self.assertFalse(late["items"])
        with patch.object(self.work, "events", side_effect=itl.Unavailable("private detail")):
            page = self.page()
            self.assertFalse(page["empty"])
            self.assertNotIn("private detail", json.dumps(page))
        self.assertFalse(self.work.apply.called)

    def test_cli_excludes_an_id_with_next_and_codex_child_sessions(self):
        with patch("factory.services.dispatch_installation.connect", return_value=self.d), \
                patch.dict(os.environ, dict(CODEX_SESSION_ID="reader", CODEX_THREAD_ID="child"), clear=True):
            with self.assertRaisesRegex(Problem, "root conversation"):
                dispatch.read(next_=True)
            os.environ["CODEX_THREAD_ID"] = "reader"
            with self.assertRaises(Problem):
                dispatch.inbox(available=True, seconds=True)
            for args in (dict(), dict(delivery=self.ref, next_=True), dict(delivery=self.ref, recover=True)):
                with self.assertRaises(Problem):
                    dispatch.read(**args)
            self.assertEqual(dispatch.inbox(available=True).data, self.page())
            self.assertFalse(self.work.apply.called)
            self.assertEqual(dispatch.read(next_=True).data["delivery"], self.ref)
            again = dispatch.read(next_=True, recover=True)
            self.assertIn("awaiting acknowledgment", again.lines[0])
            self.assertEqual(again.lines[-1], dispatch.read(self.ref).lines[0])
            self.assertEqual(dispatch.ack(self.ref).data, dict(acknowledged=self.ref))


class Bundle(unittest.TestCase):
    # guards: esc-81e94bda96f8443eba1b6f18ae4b08a0
    @cost("tool")
    def test_prior_activation_stays_out_even_after_expiry(self):
        with rehearsal(2) as lab:
            d, actor = lab.dispatch, lab.actors["Birch-W"]
            d.clock = lambda: 100
            raw = canonical(d.review(lab.draft(), 300))
            d.release(raw, lab.sign(raw))
            desk = deliveries.Deliveries(d)
            self.assertEqual(len(recipient.mailbox(desk, actor)["items"]), 1)
            cut = d.work.ask({"status": {}})["head"]
            with patch.object(desk, "ticket", side_effect=Problem("wrong group or activation")):
                self.assertTrue(recipient.mailbox(desk, actor)["gap"])
            d.scope = key("fresh trial")
            with patch.object(desk, "ticket", side_effect=Problem("wrong group or activation")):
                self.assertTrue(recipient.mailbox(desk, actor)["empty"])
            for now in (150, 301):
                d.clock = lambda: now
                for collect in (False, True):
                    page = recipient.mailbox(desk, actor, collect=collect)
                    self.assertEqual((page["status"], page["gap"], page["empty"]), ("complete", False, True))
            self.assertEqual(d.work.ask({"status": {}})["head"], cut)
            folder = lab.packet.parent
            root = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=folder / "git",
                                           env=dict(PATH="/usr/bin:/bin", HOME=str(folder), GIT_CONFIG_NOSYSTEM="1"),
                                           text=True, timeout=4)
            self.assertEqual(Path(root.strip()), folder / "git")

    @cost("tool")
    def test_all_three_clients_collect_from_the_isolated_bundle_without_a_notice(self):
        with rehearsal() as lab:
            d, folder = lab.dispatch, lab.packet.parent
            doc = d.review(lab.draft(), int(d.clock()) + 300)
            raw = canonical(doc)
            d.release(raw, lab.sign(raw))
            reader = folder / "dispatch"
            dispatch_bundle.build(reader)
            desk = deliveries.Deliveries(d)
            for name, mark in (("Birch-W", "CODEX_THREAD_ID"), ("Birch-R", "CLAUDE_CODE_SESSION_ID"),
                               ("Willow-R", "ANTIGRAVITY_CONVERSATION_ID")):
                actor = lab.actors[name]
                ref = next(s["delivery"] for s in doc["recipients"] if s["name"] == name)
                env = dict(PATH=os.environ["PATH"], HOME=str(folder), TMPDIR=str(folder), PYTHONPATH="absent",
                           ITL_HOOKS="off", **{mark: actor["id"]})
                before = d.work.ask({"status": {}})["head"]
                with recipient.waiting(d, actor) if actor["client"] == "agy" else nullcontext() as fd:
                    result = subprocess.run([reader, "inbox", "--available", "--json"], cwd=folder, env=env,
                                            capture_output=True, text=True, timeout=5)
                    if fd is not None:
                        owner = pairing.session(actor).split("/")[-1]
                        self.assertTrue(recipient.listening(d, owner))
                        recipient.woke(fd, 100)
                if fd is not None:
                    with patch.object(d, "clock", return_value=399):
                        self.assertEqual(recipient.collection(d, owner), "collecting")
                    with patch.object(d, "clock", return_value=400):
                        self.assertIsNone(recipient.collection(d, owner))
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout)["items"][0]["identity"], ref)
                self.assertNotIn("tree.", result.stdout)
                self.assertEqual(d.work.ask({"status": {}})["head"], before)
                result = subprocess.run([reader, "read", "--next", "--json"], cwd=folder, env=env,
                                        capture_output=True, text=True, timeout=5)
                self.assertEqual(result.returncode, 0, result.stderr)
                collected = json.loads(result.stdout)
                self.assertEqual(collected["delivery"], ref)
                self.assertEqual(collected["text"], desk.read(ref, actor, with_receipt=True))
                self.assertNotIn("Cedar tree", collected["text"])
                self.assertEqual(d.work.show(ref)["command"]["state"], "read")
                self.assertEqual(d.work.show(ref)["command"]["answer"], key(["receipt", ref, "read"]))

    @cost("tool")
    def test_contract_landing_can_move_back_then_land_just_before_expiry(self):
        from factory.test_pair_mailbox import Native
        native = Native()
        self.addCleanup(native.doCleanups)
        native.setUp()
        lab, peer = native.lab, native.reader
        native.leave("first")
        native.leave("outside")
        lab.approve(["Maple-R"], [lab.a])
        delivery, = lab.ids
        lab.d.clock = lambda: 86499
        for action, hint, offers, states, writes in CASES["mixed"]:
            before = native.head()
            if action in ("landed", "withdrawn-line"):
                lab.git("update-ref", LINE, lab.a if action == "landed" else lab.start)
            if action in ("before", "withdrawn-line"):
                waiting = recipient.mailbox(lab.desk, peer.actor, collect=True)
                self.assertTrue(waiting["held"])
                self.assertNotIn(delivery, json.dumps(waiting))
            if action == "checkpoint":
                peer.check("checkpoint", "ready")
            if action in ("read", "reread"):
                page = recipient.mailbox(lab.desk, peer.actor, collect=True)
                self.assertEqual(page["delivery"], delivery)
                self.assertIn("Green.", page["text"])
                self.assertEqual(lab.d.work.show(delivery)["command"]["answer"], key(["receipt", delivery, "read"]))
            if action == "ack":
                lab.desk.read(delivery, peer.actor, acknowledge=True)
            if action == "decide":
                peer.decide(native.ids["first"], "decline")
            observed = recipient.mailbox(lab.desk, peer.actor)
            self.assertEqual([item["version"] for item in observed["items"]], states, action)
            self.assertEqual(peer.waiting(), hint)
            self.assertEqual(native.offers(peer.inbox()), [native.ids[k] for k in offers])
            self.assertEqual(native.writes(before), writes, action)
        tip = subprocess.check_output(["git", "rev-parse", LINE], env=dict(PATH="/usr/bin:/bin",
                                      GIT_CONFIG_NOSYSTEM="1", HOME=str(native.root.parent)),
                                      cwd=native.root, text=True, timeout=4)
        self.assertEqual(tip.strip(), lab.a)
        self.assertEqual(lab.calls, [])


@cost("tool")
class Intake(unittest.TestCase):
    def setUp(self):
        from factory.services.planning_dispatch_lab import rehearsal as joint
        self.t = t = self.enterContext(joint())
        top = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=t.journal.root,
                                      env=t.journal.env, text=True, timeout=4)
        self.assertEqual(Path(top.strip()), t.journal.root)
        self.enterContext(patch.object(type(t.d.programs), "queue", side_effect=AssertionError("client call")))

    def collect(self, seat):
        desk, actor = self.t.desk, self.t.actors[seat["name"]]
        result = recipient.mailbox(desk, actor, collect=True)
        self.assertEqual(result["delivery"], seat["delivery"])
        self.assertEqual(result["text"], desk.read(seat["delivery"], actor, with_receipt=True))
        return result["text"]

    @cost("tool")
    def test_declined_and_unsubmitted_pages_stay_out_and_a_hold_stops_a_first_read(self):
        t = self.t
        plan = t.selection
        unsubmitted = plan.page("factory/absent")
        page = plan.page("factory/declined")
        receipt = plan.operator.submit("e1 " + str(page))["receipts"][0]["receipt"]
        declined, = plan.desk.decide(receipt, {"factory/declined": dict(status="decline", reason="outside scope")})
        for source in (page, unsubmitted):
            with self.assertRaises(Problem):
                t.draft(dict(t.packet(), seats=["Birch-W"], message=str(source), everybody="Read.",
                             sections=[dict(members=["Birch-W"], text="Work here.")]))
        actor = t.actors["Birch-W"]
        self.assertTrue(recipient.mailbox(t.desk, actor, collect=True)["empty"])
        ref = t.accepted()
        with self.assertRaises(Problem):
            t.gate.plan(dict(ref, id=declined["id"]))
        batch = t.release(t.draft(t.packet(t.gate.plan(ref))))
        first, other = t.desk.manifest(batch)["recipients"]
        self.assertEqual(recipient.mailbox(t.desk, actor)["items"][0]["identity"], first["delivery"])
        text = self.collect(other)
        self.assertIn("factory/labels", text)
        self.assertNotIn("factory/declined", text)
        self.assertNotIn("factory/absent", text)
        plan.desk.hold(ref, "check")
        with self.assertRaises(Problem):
            t.desk.read(first["delivery"], actor)
        refused = recipient.mailbox(t.desk, actor, collect=True)
        self.assertNotIn(first["delivery"], json.dumps(refused))
        self.assertFalse(refused["empty"])
        self.assertEqual(self.collect(other), text)
        self.assertEqual(len(list(t.journal.events(kind="DispatchReceipt"))), 1)

    @cost("tool")
    def test_standing_permission_replacement_preserves_the_previous_reader_only(self):
        from factory.services import dispatch_standing as standing
        t = self.t
        t.close("Birch-W", "Birch-R")
        book = t.list(t.gate.plan(t.accepted()))
        t.authorize("standing", book)
        batch = standing.schedule(t.d, t.advisor, dict(list=book, team="Birch", kind="start", queue="Q1"))
        first, other = t.desk.manifest(batch)["recipients"]
        text = self.collect(first)
        self.assertIn("standing permission", text)
        t.authorize("standing", book)
        self.assertNotIn("text", recipient.mailbox(t.desk, t.actors[other["name"]], collect=True))
        self.assertEqual(self.collect(first), text)
        self.assertEqual(len(list(t.journal.events(kind="DispatchReceipt"))), 1)

    @cost("tool")
    def test_uncertain_relay_retains_delegated_attribution_and_one_attempt(self):
        from factory.services import dispatch_blanket as blanket, dispatch_groups as groups, dispatch_routes as routes
        t = self.t
        t.close("Birch-W", "Birch-R")
        ref = t.accepted()
        book = t.list(t.gate.plan(ref))
        t.authorize("blanket", book)
        grant, pin = blanket.current(t.d)
        group = t.group(t.packet(t.gate.plan(ref, book=book)))
        doc = groups.frozen(t.d, group)[1][0]
        batch = blanket.release_one(t.d, t.advisor, doc, grant, pin)
        member = next(s for s in t.desk.manifest(batch)["recipients"] if s["route"] == "relay")
        offer, = routes.relay_offers(t.desk, t.advisor, batch)
        self.assertEqual(offer["delivery"], member["delivery"])
        routes.relayed(t.desk, t.advisor, offer["delivery"], "unknown")
        self.assertEqual(t.journal.show(offer["delivery"])["command"]["state"], "unknown")
        self.assertIn("blanket approval", self.collect(member))
        self.assertFalse(routes.relay_offers(t.desk, t.advisor, batch))
        self.assertEqual([r["event"]["data"]["result"] for r in t.journal.events(kind="DispatchReceipt")],
                         ["attempting", "unknown", "read"])


if __name__ == "__main__":
    unittest.main()
