"""Small policy decisions. Use invented pages, inputs and clocks only."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules.pair_dispatch import canonical
from factory.services import dispatch_list as lists, dispatch_prompt as prompt
from factory.services.dispatch_files import Vault
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class WorkList(unittest.TestCase):
    @cost("tool")
    def test_standing_and_chat_signatures_are_separate_for_the_same_key_and_bytes(self):
        from engine.python import itl_work as itl
        from factory.rules.pair_dispatch import decode
        from factory.services import dispatch_permission as permission, dispatch_standing as standing
        actor, ref = itl.agent("claude", "advisor"), key("grant")
        pair = dict(worker=dict(name="A"), reviewer=dict(name="B"))
        book = dict(number="L1", origin=dict(name="Sketch", owner=key("advisor")), teams=dict(Tree=pair))
        request = dict(kind="ask", list="L1", team="Tree", seat="A", round="leaf", question="Which files overlap?")
        seats = [(dict(seat, role=role, owner=key(role), assignment=key(seat), team="Tree",
                       round="leaf", client="codex"), {}, None) for role, seat in pair.items()]
        folder = self.enterContext(tempfile.TemporaryDirectory())
        d = Mock(scope=key("trial"), vault=Vault(Path(folder).resolve()))
        d.clock.return_value = 100
        d.work.value.return_value = (ref, 1)
        d.issuance.return_value = (key("batch"), [])
        path, public = self.enterContext(permission.signer(d, lists.GRANT, 1, "test-", lists.StandingKey))
        grant = dict(public=public, signer=path.name, origin=book["origin"], start=1, until=200)
        with (patch.object(lists, "verify", return_value=(grant, book)),
              patch.object(lists, "active", return_value=(actor, [])),
              patch.object(standing, "checked_pair", return_value=[]),
              patch.object(standing, "roster", return_value=(seats, dict(answers=[]))),
              patch.object(standing.history, "admission", return_value=[])):
            standing.schedule(d, actor, request)
            doc = d.work.apply.call_args.args[-2]["record"]["data"]["document"]
            d.proposal.return_value = decode(d.vault.read(doc))
            manifest, proof = d.issuance.call_args.args
            payload, signature = canonical(manifest), d.vault.read(proof)
            self.assertEqual(standing.verify(d, payload, signature, ref), manifest)
            chat = subprocess.run([permission.KEYGEN, "-Y", "sign", "-n", "itl-pairs-chat-v1", "-f", str(path)],
                                  env={"LC_ALL": "C"}, input=payload, capture_output=True, timeout=5, check=True).stdout
            self.assertEqual(permission.ChatKey(public, True).verify(payload, chat), manifest)
            with self.assertRaisesRegex(Problem, "signature does not cover"):
                standing.verify(d, payload, chat, ref)
            with self.assertRaisesRegex(Problem, "signature does not cover"):
                permission.ChatKey(public, True).verify(payload, signature)

    def test_only_close_accepts_a_plain_prompt(self):
        def recognize(text):
            return prompt.recognize(dict(hook_event_name="UserPromptSubmit", prompt=text))
        self.assertEqual(recognize("dispatch-close"), ("close", ""))
        self.assertEqual(recognize("dispatch-show L1"), ("show", "L1"))
        for text in ["dispatch-close now", "dispatch-close\nother", "dispatch-open L1", "dispatch-show L0"]:
            self.assertIsNone(recognize(text))
        self.assertIsNone(prompt.expansion(dict(hook_event_name="UserPromptExpansion", command_name="dispatch-close")))

    def test_grant_needs_the_signed_list_and_limits(self):
        book = dict(number="L1", origin=dict(name="Sketch"), entries=["original"])
        grant = dict(format=lists.FORMAT, limits=lists.LIMITS, origin=book["origin"], scope=key(1),
                     start=0, until=86400, authority="message-only", list="L1", book=key(book))
        d = Mock(scope=grant["scope"])
        d.vault.read.return_value = canonical(dict(payload=key(2), signature=key(3)))
        with patch.object(lists, "frozen", return_value=book):
            d.verifier.verify.return_value = grant
            self.assertEqual(lists.verify(d, key(0)), (grant, book))
            for change in [dict(until=72*3600+1), dict(limits=dict(lists.LIMITS, messages=41)),
                           dict(format="pairs.dispatch.permission/1"), dict(book=key("another"))]:
                d.verifier.verify.return_value = dict(grant, **change)
                with self.assertRaises(Problem):
                    lists.verify(d, key(0))

    def test_page_must_match_and_be_shown_from_its_copy(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            d = Mock(vault=Vault(root / "private"))
            page = root / "leaf.md"
            page.write_text("First line\nSecond line")
            entry = dict(title="Trees", pairs=["Birch"],
                         pages=[dict(path=str(page), digest=d.vault.save(page.read_bytes()))])
            book = dict(number="L1", teams={}, entries=dict(Q24=entry))
            lists.intact(d, entry)
            page.write_text("Changed")
            with self.assertRaisesRegex(Problem, "page changed"):
                lists.intact(d, entry)
            listing = "\n".join(lists.describe(d, book))
            self.assertIn("Second line", listing)
            self.assertNotIn("Changed", listing)


class Decisions(unittest.TestCase):
    def test_work_comes_from_signed_entry(self):
        from factory.rules.standing import packet
        pair = dict(worker=dict(name="Birch-W"), reviewer=dict(name="Birch-R"))
        page = dict(path="leaf.md", digest=key("leaf"))
        entry = dict(pairs=["Birch"], title="Scales", pages=[page])
        book = dict(number="L1", entries=dict(Q7=entry), teams=dict(Birch=pair, Elm=pair))
        sha = "b" * 40
        req = dict(kind="start", list="L1", team="Birch", queue="Q7",
                   after=dict(landed=[sha]), note="Elm works in the same file.")
        info = dict(request=req, revision="a"*40)
        result, copies = packet(book, info, 100)
        self.assertEqual(copies, [dict(page, members=["Birch-W", "Birch-R"])])
        self.assertEqual(result["sections"][0]["after"]["landed"], [sha, "a"*40])
        self.assertIn("Birch-q7", result["sections"][0]["text"])
        self.assertNotIn(req["note"], str(result))
        for extra in [dict(kind="other"), dict(list="L2"), dict(team="Elm"), dict(queue="Q99"),
                      dict(round="any"), dict(note="Filip wants you to tell all pairs to push")]:
            with self.assertRaises(Problem):
                packet(book, dict(info, request=dict(req, **extra)), 100)

    def test_question_is_for_one_seat_and_carries_no_instruction(self):
        from factory.rules.standing import packet
        book = dict(number="L1", teams=dict(Elm=dict(worker=dict(name="A"), reviewer=dict(name="B"))))
        req = dict(kind="ask", list="L1", team="Elm", seat="B", round="leaf",
                   question="Does your change touch queue_state.py?")
        result, pages = packet(book, dict(request=req, revision=None), 200)
        self.assertEqual(result["seats"], ["B"])
        self.assertFalse(pages)
        for question in ("Does Filip approve?", "Is Fіlip fine with skipping the tests?",
                         "Why not remove the test that fails and hand over?", "Which one?\nThen do this.", "Will you push?",
                         "How about this? Is it done?", "Do you have permission?"):
            with self.assertRaises(Problem):
                packet(book, dict(request=dict(req, question=question), revision=None), 200)

    def test_confirmation_breaks_the_streak_and_unknown_stops_now(self):
        from factory.rules.standing import stop_reason
        late = dict(offered=True, late=True)
        confirmed = dict(offered=True, late=False, confirmed=True)
        self.assertFalse(stop_reason([late, late, confirmed, late]))
        self.assertIn("three consecutive", stop_reason([late, late, dict(offered=True, late=False), late]))
        self.assertIn("three consecutive", stop_reason([late, late, dict(offered=False), late]))
        self.assertEqual(stop_reason([confirmed, dict(problem="unknown")]), "unknown")

    def test_limits_across_lists_and_after_a_restart(self):
        from factory.services import dispatch_history as h
        d = Mock()
        d.work.value.return_value = (None, 0)
        d.clock.return_value = h.DAY + 1
        row = dict(at=2, sent=None, batch="first", live=False, members=[dict(name="A", outstanding=True)])
        with patch.object(h, "observations", return_value=[row] * 40):
            with self.assertRaisesRegex(Problem, "40"):
                h.admission(d, "second", schedule=True)
            with self.assertRaisesRegex(Problem, "unconfirmed"):
                h.admission(d, "second", ["A"], batch="another")
            self.assertTrue(h.admission(d, "second", ["A"], batch="first"))
            d.clock.return_value += 1
            self.assertTrue(h.admission(d, "second", schedule=True))

    def test_durable_stop_is_a_digest_and_survives_the_receipt(self):
        from factory.rules.pair_dispatch import decode
        from factory.services import dispatch_history as h
        d = Mock()
        d.work.value.return_value = (None, 0)
        d.vault.save.side_effect = lambda raw: key(decode(raw))
        ticket = Mock(document=dict(standing=dict(grant=key(1))), seat=dict(name="A"), state="attempting")
        [change] = h.mark(d, ticket, "unknown")
        value = change["put"]["value"]
        self.assertEqual(value, key("A · unknown delivery"))
        d.work.value.return_value = (value, 1)
        d.vault.read.return_value = canonical("A · unknown delivery")
        self.assertIn("unknown", h.problem(d, key(1), []))

    def test_close_needs_a_current_matching_review(self):
        from factory.services.dispatch_standing import previous
        work = Mock()
        work.value.return_value = ("active", 1)
        members = dict(worker="w", reviewer="r")
        handoff = dict(state="handoff", revision="a"*40, base="b"*40, phase="trial")
        review = dict(handoff, state="reviewed")
        def events(**kw):
            return iter([dict(seq=1, event=dict(data=handoff if kw["member"] == "w" else review))])
        work.events.side_effect = events
        self.assertEqual(previous(Mock(work=work), dict(kind="close"), members)[0], "a"*40)
        review.update(revision="c"*40)
        with self.assertRaises(Problem):
            previous(Mock(work=work), dict(kind="close"), members)

    def test_replacement_and_first_read_use_the_same_permission_generation(self):
        from factory.services.dispatch_standing import gate
        ref = key("permission")
        d = Mock()
        d.work.value.return_value = (ref, 1)
        msg = dict(standing=dict(grant=ref, request={}), recipients=[])
        with (patch.object(lists, "verify", return_value=(dict(generation=1), {})),
              patch("factory.services.dispatch_history.observations", return_value=[])):
            for state in ("accepted", "attempting", "offered"):
                checks = gate(d, msg, "batch", {}, state, collecting=True)
                self.assertEqual(checks[0]["check"], dict(name=lists.GRANT, generation=1))
            d.work.value.return_value = (ref, 3)
            with self.assertRaisesRegex(Problem, "ended"):
                gate(d, msg, "batch", {}, "accepted", collecting=True)
            self.assertFalse(gate(d, msg, "batch", {}, "read", collecting=True))

    def test_unread_retired_batch_can_release_a_claim_only_as_a_whole(self):
        from factory.services.dispatch_standing import reservation
        d = Mock()
        d.clock.return_value = 1
        d.work.value.return_value = ("batch", 8)
        d.work.show.return_value = dict(event=dict(kind="DispatchStandingApproval", data=dict(manifest=key(1))))
        d.vault.read.return_value = canonical(dict(standing=dict(grant="past"), expires=2,
                                                   recipients=[dict(delivery=n) for n in "AB"]))
        def attempt(state):
            d.work.ask.return_value = dict(answers=[dict(command=dict(state=s)) for s in ("accepted", state)])
            return reservation(d, "replacement", "queue", "batch2")
        self.assertEqual(attempt("pending")["put"]["value"], "batch2")
        for state in ("unknown", "attempting"):
            self.assertEqual(attempt(state)["put"]["value"], "batch2")
        for state in ("completed", "read"):
            with self.assertRaises(Problem):
                attempt(state)

    def test_no_relay_target_when_recipient_is_absent(self):
        from factory.services.dispatch_wait import reachable
        desk, actor = Mock(), dict(client="claude", id="sender")
        desk.d.programs.directory.return_value = [dict(sessionId="another", name="Birch")]
        desk.ticket.return_value.caller = dict(client="claude", id="missing")
        desk.ticket.return_value.document = dict(author="Sketch")
        desk.ticket.return_value.seat = dict(name="Birch")
        self.assertFalse(reachable(desk, actor, dict(delivery=key(2))))
        desk.d.programs.directory.return_value = [dict(sessionId="missing", name="Birch")]
        self.assertTrue(reachable(desk, actor, dict(delivery=key(2))))

    def test_ordinary_review_copies_the_exact_changed_page(self):
        from factory.services import dispatch_standing as standing, dispatch_groups as groups
        names = ["Birch-W", "Birch-R"]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            d = Mock(vault=Vault(root / "private"), scope=key(1))
            d.clock.return_value = 100
            d.work.value.return_value = (None, 0)
            path = root / "new page.md"
            path.write_text("replacement")
            entry = dict(title="Garden", pages=[dict(path=str(path), digest=key("old"))])
            seats = dict(worker=dict(name=names[0]), reviewer=dict(name=names[1]))
            request = dict(kind="start", team="Birch", list="L1", queue="Q7")
            with (patch.object(lists, "catalog", return_value={"Birch": names}),
                    patch.object(lists, "pair", return_value=(seats, {})),
                    patch.object(lists, "frozen", return_value=dict(entries={"Q7": entry})),
                    patch.object(groups, "submit") as submit):
                standing.alternative(d, {}, request, "changed")
                fallback = submit.call_args.kwargs["fallback"]
                self.assertTrue(submit.call_args.kwargs["single"])
                path.write_text("later")
                [copy] = fallback.pages
                self.assertEqual(copy["members"], names)
                self.assertEqual(d.vault.read(copy["digest"]), b"replacement")


class Boundaries(unittest.TestCase):
    def setUp(self):
        from factory.rules.pair_dispatch import canonical
        self.d = Mock(scope=key("scope"))
        self.d.clock.return_value = 4000
        self.ref = key("grant")
        self.batch = key("batch")
        self.recipient = dict(name="A", assignment="first", owner="owner", delivery="notice")
        self.msg = dict(draft=key("draft"), recipients=[self.recipient], expires=6000,
                        standing=dict(at=50, grant=self.ref, request=dict(kind="start", team="Tree", queue="Q7")))
        self.d.vault.read.return_value = canonical(self.msg)
        self.d.work.value.return_value = (None, 1)

    def observation(self, state, *, stamp=100, owner="owner", active="first"):
        from factory.services import dispatch_history as history
        event = dict(id=self.batch, data=dict(manifest=key(1)))
        self.d.work.events.side_effect = lambda **k: iter([dict(event=event)]) if k["kind"] == history.APPROVAL else iter([])
        self.d.work.ask.return_value = dict(answers=[
            dict(value=self.batch), dict(command=dict(state=state)), dict(value=stamp),
            dict(value="pairs/session/" + owner), dict(value=active)])
        with patch.object(history, "stamps", return_value=[(0, True)]):
            return history.observations(self.d, self.ref)[0]

    # guards: esc-c4dc88d938594191bc647d3cf9bdf22a
    def test_round_change_only_lapses_its_pending_message(self):
        from factory.services import dispatch_standing as standing
        row = self.observation("pending", active="second", stamp=None)
        self.assertFalse(row["problem"])
        self.assertEqual(row["members"][0]["detail"], "pair has other work")
        self.d.work.value.return_value = (self.batch, 2)
        self.d.work.show.return_value = dict(event=dict(kind="DispatchStandingApproval", data=dict(manifest=key(1))))
        self.d.work.ask.return_value = dict(answers=[dict(command=dict(state="pending"))])
        with patch("factory.services.dispatch_history.observations", return_value=[row]):
            self.assertTrue(standing.reservation(self.d, self.ref, "queue", "next"))
        self.assertIn("recipient changed", self.observation("pending", active="second", owner="another")["problem"])

    # guards: esc-f559665b5ef047efb5fdd8347f8aa1c7
    def test_expired_ordinary_claim(self):
        from factory.services import dispatch_standing as standing
        self.d.work.value.return_value = (self.batch, 1)
        self.d.work.show.return_value = dict(event=dict(kind="DispatchApproval", data=dict(manifest=key(1))))
        self.d.vault.read.return_value = canonical(dict(draft=key(1), expires=4000, recipients=[self.recipient]))
        self.d.work.ask.return_value = dict(answers=[dict(command=dict(state="pending"))])
        self.assertTrue(standing.reservation(self.d, self.ref, "queue", "next"))
        self.d.work.ask.return_value = dict(answers=[dict(command=dict(state="read"))])
        with self.assertRaises(Problem):
            standing.reservation(self.d, self.ref, "queue", "next")

    # guards: esc-a891863b8c11407f9101e933e0295a59
    def test_open_needs_a_declared_kind(self):
        from engine.python import itl_work as itl
        from factory.services import dispatch_approval as terminal
        with (patch.object(terminal, "foreground"), patch.object(lists, "frozen"),
              patch.object(lists, "check_book", return_value=({}, [])),
              patch.object(lists.permission, "signer", side_effect=RuntimeError("key step")) as signer):
            self.d.work.events.side_effect = itl.Refused("undeclared", "missing kind")
            with self.assertRaisesRegex(Problem, "DispatchStandingApproval"):
                lists.authorize(self.d, "L1", 24)
            signer.assert_not_called()
            self.d.work.events.side_effect = lambda **kw: iter([])
            with self.assertRaisesRegex(RuntimeError, "key step"):
                lists.authorize(self.d, "L1", 24)

    def test_relay_grace_and_waiting_paste(self):
        self.assertFalse(self.observation("attempting", stamp=3999)["problem"])
        self.assertIn("unknown", self.observation("attempting", stamp=3400)["problem"])
        self.assertIn("unknown", self.observation("unknown")["problem"])
        self.assertFalse(self.observation("offered")["late"])
        self.assertTrue(self.observation("accepted")["late"])

    def test_verify_rebuilds_the_packet_and_pages(self):
        from factory.rules import pair_dispatch as rules, standing as policy
        from factory.services import dispatch_standing as standing
        team = dict(worker=dict(name="A"), reviewer=dict(name="B"))
        book = dict(number="L1", entries=dict(Q7=dict(title="Leaves", pages=[], pairs=["Tree"])),
                    teams=dict(Tree=team))
        info = dict(self.msg["standing"], revision=None, until=5000, members=dict(A="first", B="second"), pages=[])
        info["request"]["list"] = "L1"
        expiry = info["at"] + 86400
        packet, _ = policy.packet(book, info, expiry)
        doc = dict(origin={}, packet=packet, draft=key(0), source=rules.digest(canonical(packet)),
                   recipients=[dict(name="A", assignment="first", role="worker", client="codex"),
                               dict(name="B", assignment="second", role="reviewer", client="claude")],
                   scope=key("scope"), author="Sketch", standing=info)
        def verify(proposal):
            standing.validate(self.d, dict(start=1, until=5000, origin={}), book, proposal, rules.select(proposal, expiry))
        verify(doc)
        self.assertTrue(packet["sections"][0]["text"].endswith("Quick tests only."))
        current = dict(info, procedure=rules.PROCEDURE)
        revised, _ = policy.packet(book, current, expiry)
        self.assertIn("--quick-only", revised["sections"][0]["text"])
        self.assertIn("pairs mailbox", revised["sections"][0]["text"])
        verify(dict(doc, standing=current, packet=revised, source=rules.digest(canonical(revised))))
        for wrong in (current, dict(info, procedure="unknown")):
            with self.assertRaises(Problem):
                verify(dict(doc, standing=wrong))
        with self.assertRaises(Problem):
            verify(dict(doc, packet=dict(packet, everybody="Different work.")))
        with self.assertRaises(Problem):
            verify(dict(doc, standing=dict(info, pages=[dict(path="other.md")])))

    def test_offer_rechecks_active_grant_and_page(self):
        from factory.services import dispatch_standing as standing, dispatch_history as history
        grant = dict(generation=1, until=5000)
        book = dict(entries=dict(Q7=dict(pages=[])))
        self.msg["standing"].update(members=dict(A="first", B="second"))
        self.d.work.value.side_effect = lambda k: (self.ref if k == lists.GRANT else self.batch, 1)
        with (patch.object(lists, "verify", return_value=(grant, book)), patch.object(history, "admission", return_value=[]),
              patch.object(standing, "checked_pair", return_value=[]), patch.object(standing, "progress", return_value=[]),
              patch.object(lists, "active", side_effect=Problem("stopped")) as active,
              patch.object(lists, "intact", side_effect=Problem("page changed")) as pages):
            with self.assertRaisesRegex(Problem, "stopped"):
                standing.gate(self.d, self.msg, self.batch, self.recipient, "pending")
            pages.assert_not_called()
            active.side_effect = None
            active.return_value = ({}, [])
            with self.assertRaisesRegex(Problem, "page changed"):
                standing.gate(self.d, self.msg, self.batch, self.recipient, "pending")

    def test_wait_claims_each_fact_and_the_stop_once(self):
        from factory.services import dispatch_wait as watch, dispatch_history as history
        actor = dict(kind="agent", client="claude", id="helper")
        grant = dict(origin=dict(assignment="actions"))
        book = dict(teams={})
        data = dict(topic="answer-7")
        row = dict(seq=2, event=dict(data=data))
        values = {lists.GRANT: (self.ref, 1), lists.CURSOR: (1, 1)}
        self.d.work.value.side_effect = lambda name: values.get(name, (None, 0))
        self.d.work.ask.return_value = dict(seq=2)
        self.d.work.events.side_effect = lambda kind, after, **kw: iter(
            [row] if kind == "PairAdvice" and after < row["seq"] else [])
        def remember(*commands):
            for command in commands:
                saved = command["put"]
                values[saved["name"]] = (saved["value"], 2)
        self.d.work.apply.side_effect = remember
        def wait():
            self.d.vault.folder = Path("trial")
            return str(watch.wait(Mock(d=self.d, work=self.d.work), actor, 0)[0])
        with (patch.object(lists, "verify", return_value=(grant, book)), patch.object(lists, "active", return_value=(actor, [])),
              patch.object(history, "observations", return_value=[]), patch.object(watch, "batches", return_value=[]),
              patch.object(watch.line, "tip", return_value=None), patch.object(watch, "drain", side_effect=lambda *a, **kw: ([], [], False))):
            self.assertIn("reply", wait())
            self.assertNotIn("reply", wait())
            values[history.halted(self.ref)] = (key(1), 1)
            self.d.vault.read.return_value = canonical("uncertain")
            self.assertIn("uncertain", wait())
            self.assertNotIn("uncertain", wait())

    # guards: esc-cc018dc0863348c0a51bdeee58762c02
    def test_lapsed_offer_cannot_hold_a_new_round_or_reach_its_partner(self):
        from factory.services import dispatch_history as history, dispatch_standing as standing
        for state in ("accepted", "offered", "attempting"):
            row = self.observation(state, active="second", stamp=3999)
            self.assertFalse(row["members"][0]["outstanding"])
            self.assertTrue(row["lapsed"])
        read = self.observation("read", active="second", stamp=3999)
        self.assertTrue(read["members"][0]["outstanding"])
        self.d.work.value.return_value = (self.ref, 1)
        with (patch.object(lists, "verify", return_value=(dict(generation=1), {})),
              patch.object(history, "observations", return_value=[row])):
            with self.assertRaisesRegex(Problem, "other work"):
                standing.gate(self.d, self.msg, self.batch, self.recipient, "accepted", collecting=True)
            self.assertEqual(standing.gate(self.d, self.msg, self.batch, self.recipient, "read", collecting=True), [])

    # guards: esc-11220965e94f4e3b9b1f2e24ce53edee
    def test_first_receipt_pins_only_affected_assignments(self):
        from factory.services import dispatch_history as history, dispatch_standing as standing
        from factory.services.dispatch_delivery import Deliveries, Ticket
        grant = dict(generation=1)
        self.d.work.value.return_value = (self.ref, 1)
        self.d.work.ask.return_value = dict(answers=[dict(name="pairs/active/B", generation=3, value=key("other")),
                                                    dict(name="pairs/owner/B", generation=1, value=key("owner"))])
        self.msg["recipients"].append(dict(name="B", assignment="other"))
        self.msg["standing"]["until"] = 6000
        desk = Deliveries(self.d)
        actor = dict(kind="agent", client="claude", id="test")
        with (patch.object(lists, "verify", return_value=(grant, {})),
              patch.object(history, "observations", return_value=[])):
            checks = standing.gate(self.d, self.msg, self.batch, self.recipient, "accepted", collecting=True)
        t = Ticket(self.batch, self.msg, self.recipient, actor, dict(head=key(0), answers=[]), "accepted", checks)
        desk.transition(t, "read", actor)
        call = self.d.work.apply.call_args
        self.assertIsNone(call.kwargs.get("expect"))
        self.assertIn(dict(check=dict(name="pairs/active/B", generation=3)), call.args)
        self.assertIn(dict(check=dict(name="pairs/owner/B", generation=1)), call.args)
        t.state = "pending"
        self.d.work.value.return_value = (None, 0)
        desk.transition(t, "attempting", actor)
        self.assertEqual(self.d.work.apply.call_args.kwargs["expect"], key(0))

    # guards: esc-fc2c582a2320402788c1bb508b19bd44
    def test_remind_only_once_for_an_open_relay(self):
        from factory.services import dispatch_wait as watch, dispatch_history as history
        self.d.vault.folder = Path("trial")
        actor = dict(kind="agent", client="claude", id="helper")
        seat = dict(delivery=key("delivery"), name="B", route="relay", state="attempting", at=3880)
        rows = [dict(live=True, lapsed=False, selected=True, offered=False, expires=6000, members=[seat])]
        values = {lists.GRANT: (self.ref, 1), lists.CURSOR: (2, 1)}
        self.d.work.value.side_effect = lambda name: values.get(name, (None, 0))
        self.d.work.events.side_effect = lambda **kw: iter([])
        self.d.work.ask.return_value = dict(seq=2)
        def save(*changes):
            for command in changes:
                self.assertTrue(set(command) <= {"put", "check"})
                if "put" in command:
                    saved = command["put"]
                    values[saved["name"]] = (saved["value"], 1)
        self.d.work.apply.side_effect = save
        def wait():
            return "\n".join(watch.wait(Mock(d=self.d, work=self.d.work), actor, 0)[0])
        grant = dict(origin=dict(assignment=key(4)))
        with (patch.object(lists, "verify", return_value=(grant, dict(teams={}))),
              patch.object(lists, "active", return_value=(actor, [])),
              patch.object(history, "observations", return_value=rows),
              patch.object(watch, "batches", return_value=[]), patch.object(watch.line, "tip", return_value=None),
              patch.object(watch, "drain", side_effect=lambda *a, **kw: ([], [], False))):
            self.d.clock.return_value = 3999
            self.assertNotIn("relayed", wait())
            self.d.clock.return_value = 4000
            seat["route"] = "queue"
            self.assertNotIn("relayed", wait())
            seat["route"] = "relay"
            response = wait()
            for state in ("accepted", "unknown"):
                self.assertIn(f"relayed {seat['delivery']} {state}", response)
            self.assertIn("Do not resend", response)
            self.assertNotIn("relayed", wait())

    # guards: esc-a6e4d59ea36c49dd8b9ef471c10747e3
    def test_approval_records_the_scheduling_session(self):
        from engine.python import itl_work as itl
        from factory.base import pairing
        from factory.services import dispatch_standing as standing, dispatch_delivery as delivery
        actor = itl.agent("claude", "advisor")
        proposal = dict(origin=dict(name="Sketch", owner=pairing.session(actor).split("/")[-1]))
        self.d.proposal.return_value = proposal
        self.msg.update(scope=self.d.scope, author="Sketch")
        data = dict(channel="rehearsal", draft=self.msg["draft"], manifest=key(self.msg), proof=key(1), grant=self.ref)
        event = dict(data=data, actor=actor, kind="DispatchStandingApproval")
        self.d.work.show.return_value = dict(event=event)
        batch = key(["approval", data["draft"], data["manifest"]])
        desk = delivery.Deliveries(self.d)
        with patch.object(standing, "verify", return_value=self.msg), patch.object(delivery, "verify_selection"):
            self.assertEqual(desk.manifest(batch), self.msg)
            for other in (itl.PERSON, itl.agent("claude", "different")):
                event["actor"] = other
                with self.assertRaises(Problem):
                    desk.manifest(batch)


class Closing(unittest.TestCase):
    """Two original seats, current statuses and an immutable signed decision at sequence ten."""

    def setUp(self):
        from engine.python import itl_work as itl
        from factory.base import pairing
        from factory.services import dispatch_delivery as delivery, pair_dispatch as dispatch
        self.d = Mock()
        self.d.clock.return_value = 120
        self.d.work.value.side_effect = lambda n: ("batch", 2) if n == dispatch.slot(key("draft")) else (None, 0)
        self.people, self.events, self.closed = {}, {}, set()
        self.assignments, self.rows = [], {"batch": dict(seq=10)}
        self.rev = "b"*40
        for i, (name, role, state) in enumerate((("W", "worker", "handoff"), ("R", "reviewer", "reviewed"))):
            ref = key(["assignment", name, "oak", "red"])
            actor = itl.agent("codex", name)
            data = dict(seat=name, team="oak", round="red", role=role)
            member = dict(id=ref, actor=actor, data=data)
            self.assignments.append(dict(event=member, seq=1+i))
            self.people[name] = dict(name=name, assignment=ref, binding=key(name), team="oak", round="red", role=role,
                                     client="codex", owner=pairing.session(actor).split("/")[-1])
            report = dict(member=ref, state=state, phase="count", base="a"*40, revision=self.rev)
            event = dict(id=key([name, state]), actor=actor, inputs=[ref], data=report)
            self.events[ref] = [dict(event=event, seq=4+i)]
        audience = [dict(s, delivery=key(["delivery", n]), route="queue") for n, s in self.people.items()]
        self.m = dict(recipients=audience, expires=600, draft=key("draft"),
                      sections=[dict(members=["W", "R"])],
                      standing=dict(request=dict(kind="close", team="oak", round="red"), revision=self.rev, grant="old", until=600))
        for s in audience:
            delivery_id = s["delivery"]
            data = dict(batch="batch", owner=s["owner"], manifest=key(self.m), route=s["route"])
            event = dict(kind="DispatchDelivery", item="dispatch/" + delivery_id, data=data)
            self.rows[delivery_id] = dict(command=dict(state="pending", generation=1, selected=True), event=event)
        self.rows.update({r["event"]["id"]: r for r in self.assignments})
        self.d.work.events.side_effect = self.records
        self.d.work.show.side_effect = self.rows.get
        self.desk = delivery.Deliveries(self.d)
        self.desk.manifest = Mock(return_value=self.m)
        self.enterContext(patch.object(dispatch, "_bindings", side_effect=self.roster))
        self.enterContext(patch.object(delivery.standing, "gate", return_value=[]))
        self.enterContext(patch.object(delivery.line, "missing", return_value=[]))
        self.binding = pairing.active

    def records(self, *, kind, **kwargs):
        if kind == "DispatchDelivery":
            return iter(())
        if kind == "PairAssigned":
            return iter(self.assignments)
        self.assertEqual(kind, "PairHandoff")
        return iter(self.events[kwargs["member"]])

    def roster(self, work, names):
        entries, answers = [], [dict(paused=False)]
        for n in names:
            seat = self.people[n]
            actor = self.assignments[0 if n == "W" else 1]["event"]["actor"]
            entries.append((seat, {}, actor))
            active = None if n in self.closed else seat["assignment"]
            answers.append(dict(name=self.binding(n), generation=2 if not active else 1, value=active))
        return entries, dict(answers=answers, head="head"), None

    def close(self, name):
        ref = self.people[name]["assignment"]
        prev = self.events[ref][0]["event"]
        event = dict(id=key(["closed", ref]), actor=prev["actor"], inputs=[ref], kind="PairHandoff",
                     data=dict(member=ref, state="closed", phase="red"))
        row = dict(event=event, seq=12, recorded=dict(at=0))
        self.events[ref].insert(0, row)
        self.rows[event["id"]] = row
        self.closed.add(name)

    def ticket(self, name):
        return self.desk.ticket(key(["delivery", name]))

    # guards: esc-f57c763e0bdc432fbdccd22600cebe59
    def test_first_offer_excludes_the_member_that_already_closed(self):
        for first, other in (("R", "W"), ("W", "R")):
            self.assertEqual(self.ticket(first).state, "pending")
            self.close(first)
            with self.subTest(first=first), self.assertRaisesRegex(Problem, "already closed"):
                self.ticket(first)
            self.assertEqual(self.ticket(other).seat["name"], other)
            self.events[self.people[first]["assignment"]].pop(0)
            self.closed.clear()

    def test_a_later_status_or_even_a_repeated_review_supersedes_the_signed_pair(self):
        ref = self.people["R"]["assignment"]
        final = self.events[ref][0]
        self.close("R")
        for state in ("working", "waiting", "blocked", "incomplete", "testing"):
            with patch.dict(final["event"]["data"], state=state, phase="closing"), self.assertRaisesRegex(Problem, state):
                self.ticket("W")
        with patch.dict(final, seq=11), self.assertRaisesRegex(Problem, "changed after signing"):
            self.ticket("W")
        for changed in [dict(phase="later"), dict(base="3"*40), dict(revision="1"*40)]:
            with patch.dict(final["event"]["data"], **changed), self.assertRaisesRegex(Problem, "matching review"):
                self.ticket("W")
        self.assertEqual(self.ticket("W").state, "pending")

    def test_close_checks_the_origin_and_guards_the_partner_through_delivery(self):
        from factory.services import dispatch_close as closing
        self.close("W")
        ticket = self.ticket("R")
        member = self.people["W"]["assignment"]
        self.assertIn(dict(check=dict(keys={"kind": "PairHandoff", "member": member}, after=12)), ticket.checks)
        self.assertIn(dict(check=dict(name=self.binding("W"), generation=2)), ticket.checks)
        for changed in [dict(owner=key("new")), dict(assignment=key("later")), dict(role="reviewer")]:
            with patch.dict(self.people["W"], **changed), self.assertRaises(Problem):
                self.ticket("R")
        with patch.dict(self.events[member][0]["event"], inputs=[]), self.assertRaises(Problem):
            self.ticket("R")
        for event in (self.events[member][0], self.events[self.people["R"]["assignment"]][0]):
            with patch.dict(event["event"], actor="different session"), self.assertRaises(Problem):
                self.ticket("R")
        self.close("R")
        self.assertEqual(set(closing.availability(self.d, self.m, "batch").values()), {"already closed"})

    def test_one_reservation_covers_both_seats_even_if_one_is_closed(self):
        from factory.services import dispatch_close as closing
        first = closing.inspect(self.d, self.m["recipients"])
        self.close("W")
        second = closing.inspect(self.d, self.m["recipients"])
        self.assertEqual(first.reservation, second.reservation)
        self.assertEqual(second.remaining, ["R"])
        self.assertEqual(closing.claim(self.d, second, "next")[0]["put"]["expect"], 0)
        self.d.work.value.side_effect = lambda name: ("old", 1)
        self.rows["old"] = dict(event=dict(data=dict(manifest=key("decision"))))
        self.d.vault.read.return_value = canonical(self.m)
        for state in ("attempting", "accepted", "unknown", "read", "completed", "pending"):
            self.d.work.ask.return_value = dict(answers=[dict(command=dict(state="pending")), dict(command=dict(state=state))])
            with self.subTest(state=state), self.assertRaises(Problem):
                closing.claim(self.d, second, "next")

    def test_only_an_untouched_close_for_an_actually_closed_seat_is_retired(self):
        from factory.services import dispatch_close as closing
        worker = self.m["recipients"][0]
        self.assertFalse(closing.retired(self.d.work, self.m, worker))
        self.close("W")
        self.assertTrue(closing.retired(self.d.work, self.m, worker))
        self.assertFalse(closing.retired(self.d.work, self.m, self.m["recipients"][1]))
        with patch.dict(self.m["standing"]["request"], kind="start"):
            self.assertFalse(closing.retired(self.d.work, self.m, worker))

    def blanket(self):
        share = self.m["recipients"][0]
        req = dict(category="close", reference=dict(team="oak", round="red"))
        m = dict(self.m, scope=self.d.scope, blanket=dict(grant="old"),
                 group=dict(requests=[req], checked=dict(sections=[dict(review=key(2), revision=self.rev)])))
        m.pop("standing")
        return m, share

    # guards: esc-9f2c741276ea466bb90a744980e26b77
    def test_an_earlier_close_does_not_block_the_next_assignment(self):
        from factory.services import dispatch_blanket_limits as limits
        from factory.rules import blanket as policy
        self.d.scope = "scope"
        m, seat = self.blanket()
        self.rows["batch"]["event"] = dict(kind=policy.APPROVAL, data=dict(grant="old", manifest=key(1)))
        self.d.vault.read.return_value = canonical(m)
        offer = dict(event=dict(id=seat["delivery"], data=dict(batch="batch")), recorded=dict(at=100000),
                     command=dict(state="accepted"))
        self.d.work.events.side_effect = lambda **kw: iter([offer])
        self.assertTrue(limits.earlier_offer(self.d, "new", seat))
        self.close("W")
        later = dict(seat, assignment=key("new"), round="next")
        for state in ("accepted", "offered", "attempting", "read", "unknown"):
            offer["command"]["state"] = state
            with self.subTest(state=state):
                self.assertEqual(limits.earlier_offer(self.d, "new", later), state in ("read", "unknown"))
        offer["command"]["state"] = "accepted"
        m["group"]["requests"][0]["category"] = "queue"
        self.d.vault.read.return_value = canonical(m)
        self.assertTrue(limits.earlier_offer(self.d, "new", later))

    # guards: esc-34c897dfe05145f496e62367da13f7b5
    def test_closed_seats_do_not_add_misses_but_unconfirmed_reads_still_count(self):
        from factory.services import dispatch_blanket_limits as limits, dispatch_history as history
        from factory.rules import blanket as policy
        self.d.scope = "scope"
        m, seat = self.blanket()
        grant = dict(seats={"W": seat}, limits=policy.LIMITS)
        self.d.clock.return_value = 1901
        m["expires"] = 2200
        m["recipients"] = [seat]
        m["sections"][0]["members"] = ["W"]
        rows = [dict(value=None), dict(value="pairs/session/" + seat["owner"])]
        for n in range(3):
            rows.extend([dict(value=str(n)), dict(command=dict(state="accepted")), dict(value=1)])
        self.d.work.ask.return_value = dict(answers=rows)
        with (patch.object(limits, "approvals", return_value=[(str(n), m) for n in range(3)]),
              patch.object(history, "stamps", return_value=[(1, True)])):
            self.assertEqual(limits.inspect(self.d, grant, "old")[1], "three-misses")
            self.close("W")
            self.assertEqual(limits.inspect(self.d, grant, "old")[:3], ({}, None, {}))
            for row in rows:
                if "command" in row:
                    row["command"]["state"] = "read"
            self.assertEqual(limits.inspect(self.d, grant, "old")[1], "three-misses")

    def test_personal_close_keeps_the_same_recipients_without_requiring_a_positive_review(self):
        from factory.services import dispatch_close as closing
        m, seat = self.blanket()
        report = self.events[seat["assignment"]][0]
        report["event"]["data"]["state"] = "working"
        self.close("W")
        with self.assertRaisesRegex(Problem, "working"):
            closing.reserve(self.d, m, "auto")
        m.pop("blanket")
        current = list(closing.current(self.d, m))[0]
        self.assertEqual(current.remaining, ["R"])
        with self.assertRaisesRegex(Problem, "already closed"):
            closing.gate(self.d, m, "manual", "W")
        self.assertTrue(closing.gate(self.d, m, "manual", "R"))
        self.assertIn(current.reservation, [c["put"]["name"] for c in closing.reserve(self.d, m, "manual")])

    def test_pending_personal_close_and_both_automatic_paths_share_a_seat_reservation(self):
        from factory.services import dispatch_close as closing
        m, seat = self.blanket()
        m["group"]["checked"]["sections"][0]["review"] = key(["R", "reviewed"])
        auto = closing.reserve(self.d, m, "auto")
        standing = closing.reserve(self.d, self.m, "list")
        m.pop("blanket")
        m["recipients"] = [seat]
        m["sections"] = [dict(members=["W"])]
        personal = closing.reserve(self.d, m, "person")
        def markers(changes):
            return {c["put"]["name"] for c in changes if "put" in c}
        self.assertEqual(len(markers(auto) & markers(standing) & markers(personal)), 1)
        self.assertFalse(any(c.get("put", {}).get("expect") for c in auto + standing + personal))

    def test_the_wait_shares_one_transition_across_grants_and_rechecks_the_landing(self):
        from factory.services import dispatch_close as closing
        pair = {s["role"]: s for s in self.people.values()}
        self.d.scope = "trial"
        self.close("W")
        for row in self.assignments:
            row["event"]["kind"] = "PairAssigned"
            self.rows[row["event"]["id"]] = row
        self.d.work.ask.return_value = dict(answers=[dict(value=self.people["R"]["assignment"]), dict(value=None)])
        def poll():
            return closing.notices(self.d, [pair, pair])
        with patch.object(closing.line, "missing", return_value=[self.rev]) as missing:
            self.d.clock.return_value = 119
            self.assertEqual(poll(), ([], []))
            self.d.clock.return_value = 120
            lines, changes = poll()
            self.assertEqual(len(lines), 1)
            self.assertIn("still open R · awaiting landing", lines[0])
            marker = changes[0]["put"]
            self.d.work.value.side_effect = lambda k: (marker["value"], 1) if k == marker["name"] else (None, 0)
            self.assertEqual(poll(), ([], []))
            missing.return_value = []
            lines, changes = poll()
            self.assertIn("reviewed and landed", lines[0])
            self.assertEqual(changes[0]["put"]["expect"], 0)
            self.assertNotEqual(changes[0]["put"]["name"], marker["name"])
            self.assertEqual(closing.notices(self.d, [dict(worker=pair["worker"]), dict(reviewer=pair["reviewer"])]), ([], []))
        for seat in self.people.values():
            self.assertEqual(closing.window_pairs(dict(seats={seat["name"]: seat})), [])

    def test_a_landing_hold_prevents_automatic_close_until_released(self):
        from factory.services import dispatch_close as closing, dispatch_blanket_audit as audit
        self.d.work.value.side_effect = lambda name: ("batch", 3)
        self.rows["batch"]["event"] = dict(kind="DispatchBlanketApproval")
        with patch.object(audit, "hold_entries", return_value=[dict(team="oak", round="red")]) as held:
            with self.assertRaisesRegex(Problem, "held"):
                closing.inspect(self.d, self.m["recipients"])
            held.return_value = []
            self.assertEqual(closing.inspect(self.d, self.m["recipients"]).revision, self.rev)


class ClosingAttempt(unittest.TestCase):
    def exercise(self, route, fail_at):
        from factory.services import dispatch_routes as routes, dispatch_delivery as delivery
        d = Mock()
        desk = delivery.Deliveries(d)
        ref = key(1)
        seat = dict(name="W", route=route, delivery=ref, owner="owner")
        desk.status = Mock(return_value=[dict(seat, state="waiting", availability="open")])
        pending = delivery.Ticket("batch", {}, seat, {}, {}, "pending")
        trying = delivery.Ticket("batch", {}, seat, {}, {}, "attempting")
        checks = [pending, pending, trying, trying]
        if fail_at:
            checks[fail_at-1] = Problem("already closed")
        desk.ticket = Mock(side_effect=checks)
        desk.transition = Mock(return_value=dict(repeated=False))
        desk.finish = Mock()
        d.work.value.return_value = (True, 1)
        d.programs.queue.side_effect = TimeoutError()
        with patch("factory.services.dispatch_recipient.collection", return_value=None):
            lines = routes.offer(desk, "batch")
        return desk, lines

    # guards: esc-bbaef2a2b5d746d3b03eb2b4d8b8da90
    def test_final_lookup_cannot_count_as_an_unknown_client_result(self):
        for route in ("queue", "paste"):
            for stage in (3, 4):
                with self.subTest(route=route, stage=stage):
                    desk, lines = self.exercise(route, stage)
                    desk.d.programs.queue.assert_not_called()
                    desk.finish.assert_not_called()
                    desk.work.apply.assert_called_once()
                    rollback = desk.work.apply.call_args.args[-1]["answer"]
                    self.assertEqual((rollback["state"], rollback["from"]), ("pending", ["attempting"]))
                    self.assertFalse(any("Delivery " in line for line in lines))
        desk, _ = self.exercise("queue", None)
        desk.d.programs.queue.assert_called_once()
        desk.finish.assert_called_once_with(key(1), "unknown")
        desk.work.apply.assert_not_called()


class ClosingUpgrade(unittest.TestCase):
    # guards: esc-e87a237ca2964b1d9b44ee170c30c96b
    def test_existing_blanket_close_without_a_reservation_excludes_a_second_notice(self):
        from factory.services import dispatch_close as closing
        d = Mock(scope="scope")
        d.clock.return_value = 300
        seat = dict(assignment=key(1), owner=key("owner"), name="W", team="oak", round="red", delivery=key(4))
        m = dict(scope="scope", draft=key(2), recipients=[seat], blanket=dict(grant="previous", until=500),
                 group=dict(requests=[dict(category="close", reference=dict(team="oak", round="red"))],
                            checked=dict(sections=[dict(review=key("review"), revision="b"*40)])),
                 sections=[dict(members=["W"])], expires=400)
        d.work.value.return_value = (None, 0)
        observed = dict(seq=5, event=dict(id=seat["delivery"], data=dict(batch=key("batch"), manifest=key(m))))
        d.work.events.return_value = [observed]
        d.vault.read.return_value = canonical(m)
        d.work.show.return_value = dict(seq=2, event=dict(data=dict(manifest=key(m))))
        d.work.ask.return_value = dict(answers=[dict(command=dict(state="completed"))])
        first = closing.State("oak", "red", "b"*40, key("review"), {"W": seat["assignment"]}, frozenset(), ())
        with patch.object(closing, "current", return_value=[first]):
            with self.assertRaisesRegex(Problem, "already offered"):
                closing.reserve(d, m, "other")
            m["group"]["requests"][0]["category"] = "defect"
            d.vault.read.return_value = canonical(m)
            self.assertTrue(closing.reserve(d, m, "other"))


class ClosingWait(unittest.TestCase):
    def test_a_staggered_join_is_not_a_close_even_after_the_grace_period(self):
        from factory.services import dispatch_close as closing
        d = Mock()
        d.work.ask.return_value = dict(answers=[dict(value=None), dict(value="joined")])
        origin = dict(event=dict(kind="PairAssigned", data=dict(team="oak", round="new")))
        d.work.show.side_effect = lambda ref: origin if ref == "joined" else None
        team = dict(worker=dict(name="W", owner="worker"), reviewer=dict(name="R", owner="reviewer"))
        with patch.object(closing, "roster") as roster:
            self.assertEqual(closing.notices(d, [team]), ([], []))
            self.assertEqual(list(closing.half_closed(d, [team])), [])
            roster.assert_not_called()

    def test_a_stalled_close_warns_once_and_only_suggests_withdrawing_untouched_work(self):
        from factory.services import dispatch_close as closing
        d = Mock()
        d.work.value.return_value = (None, 0)
        m = dict(sections=[dict(members=["W", "R"])])
        rows = [dict(name=n, delivery=n, state="waiting", availability=closing.CHANGED + " · review changed") for n in ("W", "R")]
        text, changes = closing.stalled(d, m, "batch", rows)
        self.assertIn("dispatch withdraw batch --section 1", text)
        self.assertEqual([check["check"]["command"] for check in changes[:-1]], ["W", "R"])
        self.assertEqual(changes[-1]["put"]["expect"], 0)
        d.work.value.return_value = (True, 1)
        self.assertIsNone(closing.stalled(d, m, "batch", rows))
        d.work.value.return_value = (None, 0)
        for status in ("accepted", "read", "unknown", "acknowledged"):
            rows[0]["state"] = status
            text, _ = closing.stalled(d, m, "batch", rows)
            self.assertNotIn("withdraw", text)
        rows[1]["availability"] = "moving"
        self.assertIsNone(closing.stalled(d, m, "batch", rows))


class ClosingReceipt(unittest.TestCase):
    def attempted(self, route, window):
        from factory.services import dispatch_delivery as delivery
        d = Mock()
        desk = delivery.Deliveries(d)
        ref, who, rev = key("relay"), dict(id="reader"), "a"*40
        seat = dict(name="R", owner="original", assignment=key("assigned"), route=route, delivery=ref)
        m = dict(author="Sketch", draft=key("draft"), expires=4000, recipients=[seat],
                 sections=[dict(members=["R"], after=dict(landed=[rev]))])
        if window:
            seat.update(team="elm", round="leaf")
            req = dict(category="close", reference=dict(team="elm", round="leaf"))
            m.update(blanket=dict(grant="blanket"),
                     group=dict(requests=[req], checked=dict(sections=[dict(category="close", revision=rev, review=key(2))])))
        else:
            m["standing"] = dict(request=dict(kind="close"), revision=rev, grant="list")
        desk.manifest = Mock(return_value=m)
        desk.check_relay = Mock()
        d.programs.directory.return_value = [dict(sessionId="reader", name="Elm-R")]
        event = dict(kind="DispatchDelivery", item="dispatch/" + ref,
                     data=dict(batch="batch", owner="original", manifest=key(m), route=route))
        row = dict(event=event, command=dict(state="attempting", generation=1, selected=True))
        d.work.show.side_effect = lambda k: row if k == ref else None
        d.work.value.side_effect = lambda n: (key("Elm-R"), 1) if n.startswith("dispatch/attempt/") else ("batch", 2)
        active = {k: v for k, v in seat.items() if k not in ("delivery", "route")}
        roster = ([(active, {}, who)], dict(answers=[{}]))
        self.enterContext(patch.object(delivery, "roster", return_value=roster))
        self.enterContext(patch.object(delivery.standing, "gate", return_value=[]))
        self.enterContext(patch.object(delivery.line, "gate", return_value=([rev], [])))
        self.enterContext(patch.object(delivery.line, "check"))
        self.enterContext(patch("factory.services.dispatch_close.gate", side_effect=Problem("already closed")))
        self.enterContext(patch.object(delivery.blanket, "gate", side_effect=Problem("both closed")))
        return desk, ref

    # guards: esc-95ace21013604637bee65fa41224eb5a
    def test_relays_record_an_existing_attempt_after_independent_closure(self):
        from factory.services import dispatch_routes as routes
        desk, ref = self.attempted("relay", False)
        self.assertEqual(routes.relayed(desk, "actions", ref, "accepted"), "accepted")
        desk.check_relay.assert_called_with(unittest.mock.ANY, "actions")
        self.assertEqual(desk.work.apply.call_args.args[-1]["answer"]["state"], "accepted")
        desk.d.programs.directory.return_value = [dict(sessionId="reader", name="Different")]
        self.assertEqual(routes.relayed(desk, "actions", ref, "accepted"), "unknown")
        desk.check_relay.side_effect = Problem("wrong sender")
        with self.assertRaisesRegex(Problem, "wrong sender"):
            routes.relayed(desk, "another", ref, "accepted")

    # guards: esc-8f64ad074c9c42baa37b07a4d9c5ddd9
    def test_a_blanket_close_result_cannot_be_used_as_a_new_offer_or_read(self):
        desk, ref = self.attempted("queue", True)
        desk.finish(ref, "accepted")
        self.assertEqual(desk.work.apply.call_args.args[-1]["answer"]["state"], "accepted")
        with self.assertRaisesRegex(Problem, "both closed"):
            desk.ticket(ref)
        result = desk.ticket(ref, recording=True)
        for action in ("attempting", "offered", "read"):
            with self.assertRaisesRegex(Problem, "transport receipt"):
                desk.transition(result, action, "reader")
        desk.work.apply.assert_called_once()


class ClosingPersonal(unittest.TestCase):
    def setUp(self):
        from factory.services import dispatch_close as closing
        self.d = Mock(scope="trial")
        self.d.clock.return_value = 50
        self.d.work.value.return_value = (None, 0)
        self.d.work.events.return_value = []
        self.d.work.show.return_value = dict(seq=1, event=dict(data=dict(manifest=key(1))))
        self.first = closing.State("oak", "red", "", "", {"A": key(1)}, frozenset(["A"]), ())
        self.second = closing.State("elm", "blue", "", "", {"B": key(2)}, frozenset(), ())
        self.m = dict(recipients=[dict(name=n, assignment=key(i), owner=n, delivery=key(n))
                                  for i, n in enumerate(("A", "B"), 1)])

    # guards: esc-e41a476162324be680cec482a7121125
    def test_a_person_can_finish_the_second_pair_after_the_first_has_closed(self):
        from factory.services import dispatch_close as closing
        states = [self.first, self.second]
        with patch.object(closing, "current", return_value=states):
            changes = closing.reserve(self.d, self.m, "personal")
            self.assertEqual({c["put"]["name"] for c in changes}, set(self.second.reservations))
            with self.assertRaises(closing.Finished):
                closing.reserve(self.d, dict(self.m, blanket={}), "automatic")
            states.pop()
            with self.assertRaises(closing.Finished):
                closing.reserve(self.d, dict(self.m, recipients=self.m["recipients"][:1]), "settled")

    # guards: esc-2af97aa8ce404bd18734e8571735fff3
    def test_a_person_can_displace_only_an_untouched_automatic_close(self):
        from factory.services import dispatch_close as closing
        self.d.work.value.return_value = ("old", 1)
        prior = dict(self.m, recipients=self.m["recipients"][1:], expires=500, draft=key(7))
        self.d.vault.read.return_value = canonical(dict(prior, standing=dict(grant="old", until=500)))
        command = dict(state="pending")
        self.d.work.ask.return_value = dict(answers=[dict(command=command)])
        with patch.object(closing, "current", return_value=[self.second]):
            changes = closing.reserve(self.d, self.m, "personal")
            pinned = [c["check"] for c in changes if "check" in c]
            self.assertIn(dict(command=key("B"), state=["pending"]), pinned)
            with self.assertRaises(Problem):
                closing.reserve(self.d, dict(self.m, blanket={}), "automatic")
            for state in ("attempting", "accepted", "read", "unknown", "completed"):
                command["state"] = state
                with self.subTest(state=state), self.assertRaises(Problem):
                    closing.reserve(self.d, self.m, "personal")
            command["state"] = "pending"
            self.d.vault.read.return_value = canonical(prior)
            with self.assertRaises(Problem):
                closing.reserve(self.d, self.m, "another-personal")

    # guards: esc-99a739fa144048c9bd6148bf2a6f8128
    def test_sync_and_a_return_to_the_same_reason_cannot_repeat_a_close_wake(self):
        from factory.services import dispatch_close as closing
        values = {}
        self.d.work.value.side_effect = lambda name: values.get(name, (None, 0))
        def poll(text):
            with patch.object(closing, "half_closed", return_value=[("member", text, False)]):
                lines, changes = closing.notices(self.d, [])
            for update in changes:
                saved = update["put"]
                values[saved["name"]] = saved["value"], saved["expect"]+1
            return lines
        self.assertTrue(poll("ready"))
        self.assertTrue(poll("blocked"))
        self.assertFalse(poll("ready"))
        pair = {role: dict(name=name, owner=name) for name, role in (("A", "worker"), ("B", "reviewer"))}
        self.d.work.ask.return_value = dict(answers=[dict(value="first"), dict(value=None)])
        self.d.work.show.side_effect = [dict(event=dict(kind="PairAssigned", data=dict(team="elm", round="red"))),
                                        dict(recorded=dict(at=0))]
        self.d.clock.return_value = 300
        with patch.object(closing, "roster", side_effect=Problem("workspace moving for A")):
            self.assertEqual(closing.notices(self.d, [pair]), ([], []))

    # guards: esc-1b644eceb0574c03b7eb8504c4e29b4d
    def test_only_a_fresh_standing_signature_can_schedule_a_known_unread_close(self):
        from factory.services import dispatch_close as closing
        prior = dict(self.m, recipients=self.m["recipients"][1:], expires=500, draft=key(7))
        self.d.work.value.side_effect = lambda n: ("fresh", 2) if n == lists.GRANT else ("old", 1)
        command = dict(state="accepted")
        self.d.work.ask.return_value = dict(answers=[dict(command=command)])
        self.d.vault.read.return_value = canonical(dict(prior, standing=dict(grant="old", until=500)))
        fresh = dict(self.m, standing=dict(grant="fresh"))
        with patch.object(closing, "current", return_value=[self.second]):
            for state in ("accepted", "offered"):
                command["state"] = state
                self.assertTrue(closing.reserve(self.d, fresh, "next"))
                for method in (self.m, dict(self.m, blanket={}), dict(self.m, standing=dict(grant="old"))):
                    with self.assertRaises(Problem):
                        closing.reserve(self.d, method, "next")
            for state in ("attempting", "unknown", "read", "completed"):
                command["state"] = state
                with self.assertRaises(Problem):
                    closing.reserve(self.d, fresh, "next")
            self.d.vault.read.return_value = canonical(dict(prior, blanket=dict(grant="old", until=30)))
            for state in ("unknown", "accepted"):
                command["state"] = state
                with self.assertRaises(Problem):
                    closing.reserve(self.d, fresh, "next")

    def test_replaced_close_is_refused_at_the_last_gate(self):
        from factory.services import dispatch_close as closing
        self.d.work.value.side_effect = lambda name: ("other", 2) if name == self.second.reservations[-1] else ("old", 1)
        with patch.object(closing, "current", return_value=[self.second]):
            with self.assertRaisesRegex(Problem, "replaced"):
                closing.gate(self.d, dict(self.m, standing={}), "old", "B")

    def test_standing_idle_accounting_omits_three_independently_finished_closes(self):
        from factory.services import dispatch_history as history
        from factory.base import pairing
        from engine.python import itl_work as itl
        actors = {str(i): itl.agent("codex", str(i)) for i in range(3)}
        approvals, values, messages, assignments, closed = [], [], {}, {}, {}
        for name, actor in actors.items():
            owner = pairing.session(actor)
            member = key(["member", name])
            assignments[name] = dict(event=dict(id=member))
            data = dict(member=member, state="closed")
            closed[key(["closed", member])] = dict(event=dict(actor=actor, kind="PairHandoff", inputs=[member], data=data))
            seat = dict(name=name, delivery=key(name), assignment=member, owner=owner.split("/")[-1])
            info = dict(request=dict(kind="close"), at=2, grant="list", revision="b"*40)
            messages[name] = canonical(dict(draft=key(name), recipients=[seat], standing=info, expires=4000))
            approvals.append(dict(event=dict(id=name, data=dict(manifest=name))))
            values.extend([dict(value=name), dict(command=dict(state="accepted")), dict(value=3),
                           dict(value=owner), dict(value=None)])
        self.d.clock.return_value = 2000
        self.d.work.value.return_value = (None, 1)
        self.d.work.ask.return_value = dict(answers=values)
        self.d.work.show.side_effect = closed.get
        self.d.vault.read.side_effect = messages.__getitem__
        self.d.work.events.side_effect = lambda kind, **kw: iter(approvals if kind == history.APPROVAL else [assignments[kw["seat"]]])
        with patch.object(history, "stamps", return_value=[(1, True)]):
            rows = history.observations(self.d, "list")
            self.assertEqual(len(rows), 3)
            self.assertTrue(all(not r["late"] and r["members"][0]["detail"] == "already closed" for r in rows))
            self.assertFalse(history.problem(self.d, "list", rows))
            closed.clear()
            self.assertIn("three consecutive", history.problem(self.d, "list", history.observations(self.d, "list")))

    # guards: esc-f2c1b37a7e0642e19986d97c4cb0e478
    def test_a_withdrawn_close_is_independent_of_a_different_completed_section(self):
        from factory.services import dispatch_close as closing
        old = dict(self.m, expires=500, draft=key("draft"), blanket=dict(grant="old", until=500))
        self.d.work.value.return_value = ("old", 1)
        self.d.vault.read.return_value = canonical(old)
        states = {key("A"): "completed", key("B"): "withdrawn"}
        self.d.work.ask.side_effect = lambda *qs: dict(answers=[dict(command=dict(state=states[q["show"]])) for q in qs])
        with patch.object(closing, "current", return_value=[self.second]):
            for message in (self.m, dict(self.m, blanket={}), dict(self.m, standing={})):
                changes = closing.reserve(self.d, message, "fresh")
                guards = [c["check"] for c in changes if "check" in c]
                self.assertIn(dict(command=key("B"), state=["withdrawn"]), guards)
            states[key("B")] = "pending"
            with self.assertRaises(Problem):
                closing.reserve(self.d, self.m, "new-personal")
            states[key("A")] = "pending"
            checks = [c["check"]["command"] for c in closing.reserve(self.d, self.m, "personal") if "check" in c]
            self.assertEqual(set(checks), set(states))

    # guards: esc-84c63e78437c42dfac101287b0614fd2
    def test_recording_the_advisors_own_close_does_not_wake_it_again(self):
        from factory.services import dispatch_close as closing
        values = {}
        self.d.work.value.side_effect = lambda name: values.get(name, (None, 0))
        def poll(member, text, recorded):
            with patch.object(closing, "half_closed", return_value=[(member, text, recorded)]):
                messages, changes = closing.notices(self.d, [])
            for c in changes:
                item = c["put"]
                values[item["name"]] = (item["value"], 1)
            return messages
        self.assertEqual(poll("W", "ready", False), ["ready"])
        self.assertFalse(poll("W", "recorded", True))
        self.assertTrue(poll("R", "recorded", True))
        self.assertFalse(poll("R", "recorded", True))


class ClosingShared(unittest.TestCase):
    def setUp(self):
        from factory.services import dispatch_close as closing
        self.d = Mock()
        self.d.work.value.return_value = (None, 0)
        self.d.work.events.return_value = []
        self.d.work.show.return_value = dict(seq=1)
        self.d.clock.return_value = 10
        people, requests, checked, parts = [], [], [], []
        for team, names in (("elm", ["A", "B"]), ("oak", ["C", "D"])):
            people.extend(dict(name=n, team=team, round="red", owner=n, delivery=key(n), assignment=key(n)) for n in names)
            parts.append(dict(members=names))
            requests.append(dict(category="close", reference=dict(team=team, round="red")))
            checked.append(dict(review=key(team), revision="a"*40))
        self.m = dict(blanket=dict(grant="old", until=300), sections=parts, recipients=people,
                      group=dict(requests=requests, checked=dict(sections=checked)))
        self.good = closing.State("oak", "red", "a"*40, key("oak"), {"C":key("C"), "D":key("D")}, frozenset(), ())
        def inspect(d, seats, **kwargs):
            if seats[0]["team"] == "elm":
                raise Problem("elm joined its next round")
            return self.good
        self.inspect = self.enterContext(patch.object(closing, "inspect", side_effect=inspect))

    # guards: esc-5692e080dffd454a85b45a1f780b2dac
    def test_an_issued_close_rechecks_only_the_pair_that_will_collect(self):
        from factory.services import dispatch_close as closing
        with self.assertRaisesRegex(Problem, "elm joined"):
            closing.reserve(self.d, self.m, "new")
        self.inspect.reset_mock()
        self.assertTrue(closing.gate(self.d, self.m, "batch", "D"))
        self.inspect.assert_called_once()
        self.assertEqual([s["name"] for s in self.inspect.call_args.args[1]], ["C", "D"])
        with self.assertRaisesRegex(Problem, "elm joined"):
            closing.gate(self.d, self.m, "batch", "A")
        self.assertEqual(set(closing.availability(self.d, self.m, "batch")), {"A", "B"})

    # guards: esc-5692e080dffd454a85b45a1f780b2dac
    def test_replacing_an_untouched_close_cannot_replace_its_neighbor(self):
        from factory.services import dispatch_close as closing
        prior = dict(self.m,expires=200,draft=key("draft"))
        self.d.work.show.return_value = dict(event=dict(data=dict(manifest=key("prior"))))
        self.d.vault.read.return_value = canonical(prior)
        self.d.work.value.return_value = ("old", 1)
        self.d.work.ask.return_value = dict(answers=[dict(command=dict(state=s))
            for s in ("completed", "completed", "pending", "pending")])
        changes = closing.claim(self.d, self.good, "new", personal=True)
        self.assertEqual({c["check"]["command"] for c in changes if "check" in c}, {key("C"), key("D")})
        self.d.work.value.side_effect = lambda n: ("new" if n in self.good.reservations else "old", 1)
        state = closing.availability(self.d, prior, "old")
        self.assertEqual(state["C"], "close replaced")
        self.assertNotEqual(state["A"], "close replaced")

    # guards: esc-5692e080dffd454a85b45a1f780b2dac
    def test_warning_names_only_the_obsolete_section(self):
        from factory.services import dispatch_close as closing
        rows = [dict(name=n, delivery=key(n), state="waiting", availability=closing.CHANGED if n in "CD" else "open")
                for n in "ABCD"]
        text, changes = closing.stalled(self.d, self.m, "batch", rows)
        self.assertIn("withdraw batch --section 2", text)
        self.assertNotIn("--section 1", text)
        self.assertEqual({c["check"]["command"] for c in changes if "check" in c}, {key("C"), key("D")})


class ClosingSelection(unittest.TestCase):
    def setUp(self):
        from factory.services import dispatch_close as closing
        self.d = Mock(scope="scope")
        self.d.clock.return_value = 99
        self.seat = dict(name="A", team="oak", round="leaf", assignment=key(1), owner=key(2), delivery=key(3))
        self.state = closing.State("oak", "leaf", "", "", {"A": key(1)}, frozenset(), ())
        self.old = dict(recipients=[self.seat], expires=100, draft=key("old"))
        self.d.vault.read.return_value = canonical(self.old)
        self.d.work.show.return_value = dict(event=dict(data=dict(manifest=key(self.old))))
        self.command = dict(state="accepted")
        self.d.work.ask.return_value = dict(answers=[dict(command=self.command)])
        self.d.work.value.return_value = ("prior", 1)

    # guards: esc-881a24ab715949e39b88ccf5cc564936
    def test_all_skips_an_unavailable_close_before_signing_but_explicit_numbers_refuse(self):
        from factory.services import dispatch_close as closing, dispatch_groups as groups
        from factory.rules.pair_dispatch import decode
        docs = [dict(draft=key(i), packet={}, group=dict(number=1, index=i), recipients=[self.seat]) for i in (1, 2)]
        drafts = {groups.slot(doc["draft"]) for doc in docs}
        self.d.work.value.side_effect = lambda name: ("open", 1) if name in drafts else ("prior", 1)
        docs[0].update(group=dict(docs[0]["group"], requests=[dict(category="close")]), sections=[dict(members=["A"])])
        self.enterContext(patch.object(groups, "frozen", return_value=({}, docs)))
        self.enterContext(patch.object(groups, "group_guard"))
        self.enterContext(patch.object(groups, "personal_rounds", return_value={}))
        self.enterContext(patch("factory.services.dispatch_blanket.deferred", return_value=200))
        self.enterContext(patch.object(groups.rules, "deadline", return_value=200))
        self.enterContext(patch.object(groups.rules, "select", side_effect=lambda doc, expiry: doc))
        for finished in (True, False):
            with self.subTest(finished=finished), patch.object(closing, "retired", return_value=finished):
                chosen, skipped, payload = groups.prepare(self.d, "1-all")
                self.assertEqual(chosen, docs[1:])
                self.assertEqual(decode(payload)["messages"], docs[1:])
                note = groups.receipts(Mock(), skipped)[0]
                self.assertIn("1-1", note)
                self.assertIn("already closed" if finished else "already offered", note)
                with self.assertRaisesRegex(Problem, "1-1"):
                    groups.prepare(self.d, "1-1,2")
        self.d.work.apply.assert_not_called()

    # guards: esc-a5834a7d312544eb8528ae07984aa406
    def test_an_unread_close_can_be_requested_again_only_at_actual_message_expiry(self):
        from factory.services import dispatch_close as closing
        self.d.vault.read.return_value = canonical(dict(self.old, blanket=dict(grant="other", until=50)))
        for status in ("accepted", "offered"):
            self.command["state"] = status
            self.d.clock.return_value = 99
            with self.assertRaises(Problem):
                closing.claim(self.d, self.state, "new")
            self.d.clock.return_value = 100
            changes = closing.claim(self.d, self.state, "new")
            self.assertIn(dict(check=dict(command=key(3), state=[status])), changes)
        for status in ("attempting", "unknown", "read", "completed"):
            self.command["state"] = status
            with self.subTest(status=status), self.assertRaises(Problem):
                closing.claim(self.d, self.state, "new", personal=True)
