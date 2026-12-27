"""One foreground watch plus independent native transports in a disposable journal."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "lib/tools")]
from cost_tier import cost
from engine.python import itl_work as itl
from factory import dispatch_bundle, run
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import LINE
from factory.commands import pairs as commands
from factory.rules.pair_dispatch import canonical
from factory.services import dispatch_line, dispatch_recipient as recipient, dispatch_routes as routes
from factory.services import pair_inbox, pairs as rooms
from factory.services.planning_dispatch_lab import Simulated
from factory.test_pair_inbox import CASES, Trial, ids
from factory.test_pair_receive import Clock


@cost("tool")
class Watches(Trial):
    @cost("tool")
    def test_an_instantaneous_final_observation_does_not_invent_an_outage(self):
        clock = Clock()
        before = self.native.head()
        result = self.get(wait=1, clock=clock, sleep=clock.sleep)
        self.assertEqual((result["result"], result["gaps"], clock.now), ("timeout", [], 1))
        self.assertEqual(self.native.head(), before)

    @cost("tool")
    def test_checkpoint_first_then_landing_without_a_notice_or_a_peer_event(self):
        lab, n = self.lab, self.native
        n.leave("outside")
        lab.approve(["Maple-R"], [lab.a])
        before = n.head()
        hint = self.watch(lambda: n.leave("first"))
        self.assertEqual((hint["checkpoint"], hint["dispatch"]["held"]), (1, True))
        self.assertNotIn(n.ids["outside"], json.dumps(hint))
        self.assertEqual(n.writes(before), ["PairAdvice"])
        cut = n.head()
        now = self.watch(lambda: lab.git("update-ref", LINE, lab.a))
        self.assertEqual((now["result"], now["collection"]), ("changed", pair_inbox.READ))
        self.assertEqual(n.head(), cut)
        self.assertFalse(self.room.inbox())
        self.assertFalse(ids(now))
        quiet = self.watch(lambda: n.rooms["Fir-W"].status("working", "unrelated"))
        self.assertEqual(quiet["result"], "timeout")
        self.assertEqual(ids(self.get("checkpoint", "first")), [n.ids["first"]])
        signed = self.take(self.room)
        self.assertFalse(n.work.show("decision-" + n.ids["first"]))
        self.ack(self.room, signed)
        self.room.decide(n.ids["first"], "decline")
        self.assertEqual(ids(self.get("stop", "finished")), [n.ids["outside"]])
        cut = n.head()
        n.leave("returned")
        self.assertEqual(n.writes(cut), ["PairAdvice"])
        self.assertIsNotNone(self.room.stopped(self.room.current()[0].id))

    @cost("tool")
    def test_signed_first_then_advice_and_both_together_without_transport(self):
        lab, n = self.lab, self.native
        lab.approve(["Maple-R"], [lab.a])
        first = self.watch(lambda: lab.git("update-ref", LINE, lab.a))
        self.assertEqual((first["checkpoint"], first["dispatch"]["available"]), (0, 1))
        both = self.watch(lambda: n.leave("first"))
        self.assertEqual((both["checkpoint"], both["dispatch"]["available"]), (1, 1))
        lab.git("update-ref", LINE, lab.start)
        n.worker.withdraw(n.ids["first"])
        self.assertEqual(self.watch()["dispatch"]["available"], 0)

        def together():
            n.leave("late")
            lab.git("update-ref", LINE, lab.a)

        again = self.watch(together)
        self.assertEqual((again["result"], again["checkpoint"], again["dispatch"]["available"]), ("changed", 1, 1))
        self.assertFalse(self.room.inbox())
        self.assertEqual(self.desk.ticket(lab.ids[0], self.room.actor).state, "pending")
        self.assertFalse(list(n.work.events(kind="DispatchReceipt")))

    @cost("tool")
    def test_partial_release_and_late_note_preserve_the_single_cutoff_with_a_reader_outage(self):
        n = self.native
        n.leave("first")
        n.leave("second")
        original, calls = n.work.apply, []

        def interrupt(*args, **kwargs):
            if any(change.get("record", {}).get("kind") == "PairOffer" for change in args):
                if calls:
                    raise itl.Unrecorded("lost output")
                calls.append(True)
            return original(*args, **kwargs)

        def missing(*_):
            raise FileNotFoundError()

        with patch.object(n.work, "apply", side_effect=interrupt):
            interrupted = self.get("checkpoint", "retry")
        self.assertIn("retry-boundary", interrupted["gaps"])
        self.assertEqual(interrupted["dispatch"]["status"], "complete")
        n.leave("late")
        retry = self.get("checkpoint", "retry", fetch=missing)
        self.assertEqual(retry["checkpoint"], 1)
        self.assertEqual(retry["boundary"]["cutoff"], interrupted["boundary"]["cutoff"])
        self.assertEqual(ids(retry), [n.ids["first"], n.ids["second"]])
        self.assertEqual(retry["coverage"], "partial")
        self.assertIsNone(retry["dispatch"]["available"])
        self.assertEqual(len(list(n.work.events(kind="PairBoundary"))), 1)
        self.assertEqual(n.offers(self.room.check("checkpoint", "retry")), ids(retry))
        self.assertEqual(len(list(n.work.events(kind="PairOffer"))), 2)
        self.assertFalse(list(n.work.events(kind="PairDecision")))

    @cost("tool")
    def test_outage_and_recovery_each_wake_once_and_support_has_only_its_own_advice(self):
        n = self.native
        desk = n.rooms["Sketch"]
        path = self.root.parent / "example"
        path.write_text("Support only.")
        ref = n.worker.leave("Sketch", "help", path)[0]
        for state, coverage, wake in CASES["availability"]:
            fetch = self.fetch if state == "complete" else lambda *_: {"ids": []}
            result = self.watch(room=desk, fetch=fetch)
            self.assertEqual(result["result"] != "timeout", wake)
            self.assertEqual((result["dispatch"]["status"], result["coverage"]), (state, coverage))
            self.assertIsNone(result["round"])
            self.assertNotIn(ref, json.dumps(result))
        self.assertEqual(ids(self.get("stop", "office", room=desk)), [ref])
        self.assertNotIn("Support only.", json.dumps(self.get()))
        desk.decide(ref, "decline")

    @cost("tool")
    def test_competing_replacement_cannot_disclose_old_offers_or_inherit_a_signed_delivery(self):
        lab, n = self.lab, self.native
        n.leave("first")
        lab.approve(["Maple-R"], [lab.a])
        lab.git("update-ref", LINE, lab.a)
        self.room.check("checkpoint", "before")
        successor = rooms.Pairs(self.room.root, work=n.work, actor=itl.agent("codex", "new-maple"))

        def replace(*args):
            data = self.fetch(*args)
            successor.join("Maple-R", *CASES["people"]["Maple-R"], replace=self.room.current()[0].id)
            return data

        changed = self.get(fetch=replace)
        self.assertIn("assignment-changed", changed["gaps"])
        self.assertIsNone(changed["collection"])
        self.assertFalse(ids(changed))
        for label, agent in (("former", self.room), ("current", successor)):
            offers, deliveries = CASES["ownership"][label]
            view = self.get(room=agent)
            self.assertEqual(ids(view), [n.ids[x] for x in offers or ()])
            self.assertEqual(self.desk.inbox(agent.actor), deliveries)
            self.assertIsNone(view["collection"])
            with self.assertRaises(Problem):
                self.desk.read(lab.ids[0], agent.actor)

    @cost("tool")
    def test_withdrawal_and_expiry_do_not_consume_eligible_neighbors(self):
        lab, n = self.lab, self.native
        n.leave("first")
        lab.approve(["Maple-R"], [lab.a])
        first = lab.batch
        lab.approve(["Maple-R"], [lab.b])
        lab.git("update-ref", LINE, lab.both)
        self.assertEqual(self.get()["dispatch"]["available"], 2)
        self.assertTrue(self.calls[1][0].startswith("available."))
        dispatch_line.withdraw(self.desk, first, 1, lab.advisor)
        self.assertEqual(self.get()["dispatch"]["available"], 1)
        lab.d.clock = lambda: 86500
        view = self.get("checkpoint", "late")
        self.assertIsNone(view["collection"])
        self.assertEqual(ids(view), [n.ids["first"]])
        self.assertFalse(list(n.work.events(kind="DispatchReceipt")))


class Clients(Trial):
    @cost("tool")
    def test_bundle_in_three_simulated_clients_separates_transport_read_and_ack(self):
        lab, n, top = self.lab, self.native, self.root.parent
        lab.d.clock = time.time
        agents = {}
        marks = {"codex": "CODEX_THREAD_ID", "claude": "CLAUDE_CODE_SESSION_ID", "agy": "ANTIGRAVITY_CONVERSATION_ID"}
        for seat, client in zip(("Ash-W", "Ash-R", "Ash-R2"), marks):
            folder = self.root / seat
            folder.mkdir()
            actor = itl.agent(client, "invented-" + seat)
            agents[client] = room = rooms.Pairs(folder, work=n.work, actor=actor)
            room.join(seat, "worker" if client == "codex" else "reviewer", "Ash", "leaf")
        names = [a.root.name for a in agents.values()]
        packet = dict(message="Collect leaves.", everybody="Check colors.", seats=names,
                      sections=[dict(members=[s], text=f"Only for {s}.") for s in names])
        lab.lab.packet.write_bytes(canonical(packet))
        data = canonical(lab.d.review(lab.lab.draft(), int(time.time()) + 1800))
        batch = lab.d.release(data, lab.lab.sign(data))
        readers = {s["name"]: s["delivery"] for s in self.desk.manifest(batch)["recipients"]}
        program = top / "dispatch"
        dispatch_bundle.build(program)
        for client, room in agents.items():
            seat = room.root.name
            ref = readers[seat]
            env = dict(PATH=os.environ["PATH"], HOME=str(top), TMPDIR=str(top), ITL_HOOKS="off",
                       **{marks[client]: room.actor["id"]})

            def direct(*words):
                reply = subprocess.run([program, *words], cwd=top, env=env, capture_output=True, text=True, timeout=5)
                self.assertEqual(reply.returncode, 0)
                return reply.stdout

            def probe(_, cursor, remaining):
                return pair_inbox._available(program, cursor, remaining, env=env)

            before = n.head()
            with patch.object(pair_inbox, "installed", side_effect=probe):
                answer = commands.mailbox.__wrapped__(room)
                rendered = run.render(answer, full=True)
                self.assertEqual(answer.code, 0)
                self.assertEqual(answer.data["collection"], pair_inbox.READ)
                self.assertIn(pair_inbox.READ, rendered)
                self.assertNotIn("Only for", rendered)
                self.assertNotIn(ref, run.render(answer, as_json=True))
            self.assertEqual(n.head(), before)
            if client == "codex":
                notices = []
                self.desk.queue(ref, lambda note: notices.append(note.line) or True)
                self.desk.queue(ref, lambda _: self.fail("duplicate notice"))
                self.assertEqual(notices, [f"A Pairs message is waiting. Delivery {ref}."])
            elif client == "claude":
                permitted = {a.root.name: a.actor for a in agents.values()}
                permitted["Sketch"] = lab.advisor
                programs = Simulated(lab.d.scope, lab.d.verifier, frozenset(
                    (s, a["client"], a["id"]) for s, a in permitted.items()))
                with patch.object(lab.d, "programs", programs):
                    offer, = routes.relay_offers(self.desk, lab.advisor, batch)
                    self.assertEqual(offer["delivery"], ref)
                    routes.relayed(self.desk, lab.advisor, ref, "unknown")
                    self.assertFalse(routes.relay_offers(self.desk, lab.advisor, batch))
                    self.assertEqual(n.work.show(ref)["command"]["state"], "unknown")
            else:
                owner = pairing.session(room.actor).split("/")[-1]
                with recipient.waiting(lab.d, room.actor) as fd:
                    self.assertEqual(self.get(room=room, fetch=probe)["dispatch"]["available"], 1)
                    self.assertTrue(recipient.listening(lab.d, owner))
                    self.assertFalse(routes.offer(self.desk, batch, self.fail))
                    recipient.woke(fd, lab.d.clock()-250)
                self.assertFalse(routes.offer(self.desk, batch, self.fail))
                with patch.object(lab.d, "clock", return_value=time.time() + 51):
                    paste, = routes.offer(self.desk, batch, self.fail)
                    self.assertIn(f"Delivery {ref}.", paste)
                    self.assertFalse(routes.offer(self.desk, batch, self.fail))
            self.assertEqual(self.get(room=room, fetch=probe)["dispatch"]["awaitingAck"], 0)
            before = n.head()
            direct("read", "--next")  # Lost output with a committed read.
            text = direct("read", "--next", "--recover")
            self.assertIn(f"Only for {seat}.", text)
            self.assertTrue(all(f"Only for {other}." not in text for other in names if other != seat))
            self.assertIn("From Rehearsal operator · via Pairs", text)
            self.assertIn(ref, text)
            self.assertEqual(n.writes(before), ["DispatchReceipt"])
            self.assertEqual(self.get(room=room, fetch=probe)["dispatch"]["awaitingAck"], 1)
            direct("ack", ref)
            self.assertIsNone(self.get(room=room, fetch=probe)["collection"])
            self.assertIn("Already acknowledged", direct("read", ref))
            self.assertEqual(n.writes(before), ["DispatchReceipt", "DispatchReceipt"])
