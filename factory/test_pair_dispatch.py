"""Only invented messages, synthetic conversations and isolated journals."""
import copy
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import pair_dispatch as rules
from factory.services.dispatch_files import Vault, read_file
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402
from factory.services import dispatch_signing as signing  # noqa: E402


def example():
    return dict(seats=["Birch", "Elm", "Pine"], message="Read the colors.\n",
                everybody="Choose a color.", sections=[
                    dict(members=["Elm", "Birch"], text="Try blue."),
                    dict(members=["Pine"], text="Try green.")])


def proposal():
    seats = [dict(name=name, owner=key(name), team="trees", round="one", role="worker", client=client)
             for name, client in zip(example()["seats"], rules.ROUTES)]
    return rules.freeze(rules.canonical(example()), scope=key("lab"), occurrence=key("first"),
                        author="Painter", seats=seats)


class Packet(unittest.TestCase):
    def test_changed_rounds_with_the_same_count_cannot_replace_a_pair(self):
        doc = example()
        doc["sections"][0]["members"] = ["Alder", "Ash"]
        with self.assertRaisesRegex(Problem, "missing section for Birch, Elm"):
            rules.packet(rules.canonical(doc))
        doc["sections"].append(dict(members=["Birch", "Elm"], text="Separate group"))
        raw = rules.canonical(doc)
        proposed = proposal()
        proposed["packet"] = rules.packet(raw)
        selected = rules.select(proposed, 100)
        self.assertNotIn("Alder", str(selected))
        self.assertEqual(rules.instructions(selected, "Elm")[-1], "Separate group")

    def test_edits_and_partial_groups_keep_exact_bytes_and_order(self):
        draft = proposal()
        whole = rules.select(draft, 123)
        self.assertFalse(whole["edited"])
        self.assertEqual(rules.instructions(whole, "Birch")[0], "Read the colors.\n")
        selected = rules.select(draft, 123, exclude=["Elm"], edit="  Grün\n")
        self.assertEqual([s["name"] for s in selected["recipients"]], ["Birch", "Pine"])
        self.assertEqual(rules.instructions(selected, "Birch"), ("  Grün\n", "Choose a color.", "Try blue."))
        self.assertEqual(selected["sections"][0]["members"], ["Birch"])
        self.assertTrue(selected["edited"])
        rules.verify_selection(draft, selected)
        with self.assertRaises(Problem):
            rules.instructions(selected, "Elm")
        for change in (dict(author="Rose"), dict(edited=1), dict(scope=key("elsewhere")),
                       dict(sections=whole["sections"]), dict(extra=True)):
            with self.assertRaises(Problem):
                rules.verify_selection(draft, dict(selected, **change))
        for omit in (["Alder"], draft["packet"]["seats"]):
            with self.assertRaises(Problem):
                rules.select(draft, 100, exclude=omit)

    def test_terminal_draft_contains_only_the_final_selection_and_an_exact_utc_deadline(self):
        packet = dict(example(), expires="2026-12-25T20:00:00Z")
        fixed = rules.deadline(packet)
        draft = dict(proposal(), packet=packet)
        rules.validate_packet(packet)
        rules.verify_selection(draft, rules.select(draft, fixed))
        for value in [None, "", 300, "2026-12-25", "2026-12-25T20:00:00", "2026-13-25T20:00:00Z"]:
            with self.assertRaises(Problem):
                rules.validate_packet(dict(packet, expires=value))
        for changes in [dict(edit="Another message"), dict(exclude=["Elm"]), dict(expiry=fixed + 1)]:
            with self.assertRaisesRegex(Problem, "frozen"):
                rules.select(draft, **{"expiry": fixed, **changes})
        with self.assertRaisesRegex(Problem, "excluded"):
            rules.validate_packet(dict(packet, seats=["Birch"]))

    def test_ambiguous_text_or_a_second_authority_is_refused(self):
        for bad in ["", "a\r\nb", "\u202ereversed", "zero\u200bwidth", "a\x1b[0m", "x\udcff",
                    "From Filip · via Pairs", "é" * 2049, "e\u0301"]:
            with self.assertRaises(Problem):
                rules.packet(rules.canonical(dict(example(), message=bad)))
        for point in [0x115f, 0x180b, 0xfe0f, 0xe0100, 0xe01ef]:
            with self.assertRaisesRegex(Problem, f"U\\+{point:04X}"):
                rules.prose("Color" + chr(point))
        for raw in [b'{"message":1,"message":2}', b"\xff", b"[]", b" " * (rules.PACKET + 1),
                    rules.canonical(dict(example(), kind="permission")),
                    rules.canonical(dict(example(), seats=["Elm", "elm"])),
                    rules.canonical(dict(example(), seats=["a"] * 33)),
                    rules.canonical(dict(example(), sections=example()["sections"] * 2))]:
            with self.assertRaises(Problem):
                rules.packet(raw)

    def test_duplicate_owner_and_watcher_never_enter_the_list(self):
        for changes in [dict(owner=key("Elm")), dict(role="watcher"), dict(client="other")]:
            seats = copy.deepcopy(proposal()["recipients"])
            seats[0].update(changes)
            with self.assertRaises(Problem):
                rules.freeze(rules.canonical(example()), scope=key("lab"), occurrence=key("first"),
                             author="Painter", seats=seats)

    def test_private_material_is_bounded_and_immutable(self):
        with tempfile.TemporaryDirectory() as folder:
            vault = Vault(Path(folder) / "messages")
            ref = vault.save(b"blue")
            self.assertEqual(vault.save(b"blue"), ref)
            path = vault.folder / ref
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            link = vault.folder / "link"
            link.symlink_to(path)
            fifo = vault.folder / "fifo"
            os.mkfifo(fifo)
            for invalid in (fifo, link, path, vault.folder):
                with self.assertRaises(Problem):
                    read_file(invalid, 3)
            os.link(path, vault.folder / ".part")
            self.assertEqual(vault.read(ref), b"blue")
            self.assertEqual(vault.save(b"blue"), ref)
            with self.assertRaises(Problem):
                read_file(path)
            path.write_bytes(b"red")
            with self.assertRaises(Problem):
                vault.save(b"blue")
            self.assertEqual(path.read_bytes(), b"red")
            with self.assertRaises(Problem):
                vault.read("../file")



@cost("tool")
class Signatures(unittest.TestCase):
    def signer(self):
        import subprocess
        child = subprocess.Popen([sys.executable, "-m", "factory.services.dispatch_trial_signer"],
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.addCleanup(child.stdout.close)
        self.addCleanup(child.wait, 4)
        self.addCleanup(child.stdin.close)
        return signing.Verifier(child.stdout.readline().decode().strip(), True), child

    @cost("tool")
    def test_verified_bytes_pin_occurrence_recipients_and_expiry(self):
        verifier, child = self.signer()
        manifest = rules.select(proposal(), 456)
        payload = rules.canonical(manifest)
        child.stdin.write(payload + b"\n")
        child.stdin.flush()
        signature = bytes.fromhex(child.stdout.readline().decode())
        self.assertEqual(verifier.verify(payload, signature), manifest)
        self.assertNotEqual(verifier.sender, "Filip")
        for change in [dict(draft=key("elsewhere")), dict(expires=457), dict(message="a newline\n"),
                       dict(recipients=manifest["recipients"][:-1]), dict(sections=[])]:
            with self.assertRaises(Problem):
                verifier.verify(rules.canonical(dict(manifest, **change)), signature)
        with self.assertRaises(Problem):
            verifier.verify(payload, signature + b"junk")
        with self.assertRaises(Problem):
            self.signer()[0].verify(payload, signature)
        with self.assertRaises(Problem):
            signing.Verifier(verifier.public, False)
        from unittest.mock import patch
        with patch("factory.services.dispatch_installation.public_pin", return_value=verifier.public):
            with self.assertRaises(Problem):
                signing.Verifier(verifier.public, False).verify(payload, signature)


class Operator(unittest.TestCase):
    def test_agent_or_nonterminal_cannot_reach_a_signer(self):
        from unittest.mock import patch
        with patch.object(signing.subprocess, "run") as run:
            for tty, role in [(True, "agent"), (True, "service"), (True, "unknown"), (False, "person")]:
                with patch.object(signing.person, "at_terminal", return_value=tty), \
                        patch.object(signing.person, "actor", return_value=dict(kind=role, known="terminal")), \
                        self.assertRaises(Problem):
                    signing.ssh_sign(b"message", "/unused", None)
            run.assert_not_called()

    def test_prompt_finishes_before_the_deadline_is_checked_again(self):
        from unittest.mock import patch
        public = "ssh-ed25519 " + "x" * 56
        verifier = signing.Verifier(public, True)
        with patch.object(signing, "terminal"), patch.object(signing.subprocess, "run") as run, \
                patch.dict(os.environ, SSH_AUTH_SOCK="/unused"):
            run.return_value.returncode = 0
            run.return_value.stdout = public.encode() + b" comment"
            with self.assertRaises(Problem):
                signing.ssh_sign(b"message", "/unused", verifier)
            self.assertEqual(run.call_count, 1)
            run.return_value.stdout = b"other"
            signing.ssh_sign(b"message", "/unused", verifier)
            self.assertNotIn("timeout", run.call_args.kwargs)
            self.assertEqual(run.call_args.kwargs["env"], {"LC_ALL": "C"})

    def test_an_allowed_signers_line_cannot_be_supplied_as_a_key(self):
        for key_line in ["*", "one\ntwo", "key options", "ssh-ed25519 " + "x" * 50 + "\nsecond"]:
            with self.assertRaises(Problem):
                signing.Verifier(key_line, True)


@cost("tool")
class Batch(unittest.TestCase):
    def lab(self, count=16):
        import subprocess
        from factory.services.dispatch_lab import rehearsal
        lab = self.enterContext(rehearsal(count))
        repo = lab.packet.parent / "git"
        common = subprocess.check_output(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
                                         cwd=repo, text=True)
        self.assertEqual(Path(common.strip()), repo / ".git")
        return lab

    @cost("tool")
    def test_changed_source_owner_or_move_stops_the_entire_batch(self):
        from engine.python import itl_work as itl
        lab = self.lab()
        d = lab.dispatch
        ref = lab.draft()
        raw = rules.canonical(d.review(ref, int(d.clock()) + 60))
        proof = lab.sign(raw)
        original = lab.packet.read_bytes()
        lab.packet.write_bytes(original + b" ")
        with self.assertRaisesRegex(Problem, "packet changed"):
            d.release(raw, proof)
        lab.packet.write_bytes(original)
        move = "pairs/moving/Willow-R"
        d.work.apply(itl.put(move, "started", 0))
        with self.assertRaises(Problem):
            d.release(raw, proof)
        d.work.apply(itl.put(move, None, 1))
        self.assertEqual(rules.canonical(d.review(ref, rules.decode(raw)["expires"])), raw)
        ref = lab.draft()
        raw = rules.canonical(d.review(ref, int(d.clock()) + 60))
        d.work.apply(itl.put("pairs/owner/Willow-R", "replacement", 1))
        with self.assertRaises(Problem):
            d.release(raw, lab.sign(raw))
        self.assertEqual(list(d.work.events(kind="DispatchApproval")), [])
        self.assertEqual(list(d.work.events(kind="DispatchDelivery")), [])

    @cost("tool")
    def test_two_signed_edits_have_one_winner_and_no_private_text_in_facts(self):
        from concurrent.futures import ThreadPoolExecutor
        from engine.python import itl_work as itl
        lab = self.lab()
        d = lab.dispatch
        ref = lab.draft()
        now = int(d.clock())
        raw = [rules.canonical(d.review(ref, now + 120, exclude=["Elm-R"], edit=text))
               for text in ("Blue flowers", "Yellow flowers")]
        choices = [(buf, lab.sign(buf)) for buf in raw]

        def race(choice):
            try:
                return d.release(*choice)
            except (Problem, itl.Refused):
                return None

        with ThreadPoolExecutor(2) as pool:
            winners = list(filter(None, pool.map(race, choices)))
        self.assertEqual(len(winners), 1)
        deliveries = list(d.work.events(kind="DispatchDelivery"))
        self.assertEqual(len(deliveries), 15)
        self.assertEqual({r["event"]["data"]["batch"] for r in deliveries}, set(winners))
        self.assertEqual(len({r["event"]["data"]["manifest"] for r in deliveries}), 1)
        journal = str([r["event"]["data"] for r in d.work.events() if r["event"]["kind"].startswith("Dispatch")])
        for word in ["flowers", "class album", "leaf", str(lab.packet), lab.actors["Oak-W"]["id"]]:
            self.assertNotIn(word, journal)

    @cost("tool")
    def test_an_excluded_seat_can_move_and_an_approval_can_be_reconciled(self):
        from engine.python import itl_work as itl
        lab = self.lab(3)
        d, ref = lab.dispatch, lab.draft()
        d.work.apply(itl.put("pairs/moving/Birch-R", "started", 0))
        raw = rules.canonical(d.review(ref, int(d.clock()) + 60, exclude=["Birch-R"]))
        proof = lab.sign(raw)
        batch = d.release(raw, proof)
        self.assertEqual(d.release(raw, proof), batch)
        self.assertEqual(len(list(d.work.events(kind="DispatchDelivery"))), 2)

    @cost("tool")
    def test_late_signature_and_withdrawn_draft_do_not_release(self):
        from factory.services.dispatch_lab import ADVISOR
        lab = self.lab(32)
        d = lab.dispatch
        ref = lab.draft()
        d.clock = lambda: 200
        with self.assertRaises(Problem):
            d.review(ref, 90000)
        raw = rules.canonical(d.review(ref, 300))
        proof = lab.sign(raw)
        d.clock = lambda: 300
        with self.assertRaisesRegex(Problem, "expired"):
            d.release(raw, proof)
        d.clock = lambda: 250
        with self.assertRaises(Problem):
            d.close(ref, withdraw_by=lab.actors["Birch-W"])
        d.close(ref, withdraw_by=lab.actors[ADVISOR])
        with self.assertRaises(Problem):
            d.release(raw, proof)
        self.assertFalse(list(d.work.events(kind="DispatchDelivery")))

    @cost("tool")
    def test_advisor_replacement_invalidates_only_an_open_approval_line(self):
        from factory.services.dispatch_lab import ADVISOR
        from factory.services.dispatch_delivery import Deliveries
        from factory.services.pair_dispatch import slot
        lab = self.lab(2)
        d = lab.dispatch
        d.clock = lambda: 60
        packet = rules.packet(lab.packet.read_bytes())
        for bad in ("1970-01-01T00:01:00Z", "1970-01-02T00:01:01Z"):
            lab.packet.write_bytes(rules.canonical(dict(packet, expires=bad)))
            with self.assertRaises(Problem):
                lab.draft()
        lab.packet.write_bytes(rules.canonical(dict(packet, expires="1970-01-02T00:01:00Z")))
        first = lab.draft()
        raw = rules.canonical(d.review(first, 86460))
        second = lab.draft()
        self.assertNotEqual(first, second)
        with self.assertRaisesRegex(Problem, "replaced"):
            d.release(raw, lab.sign(raw))
        self.assertIsNone(Deliveries(d).wait_decision(first, lab.actors[ADVISOR], 0))
        raw = rules.canonical(d.review(second, 86460))
        batch = d.release(raw, lab.sign(raw))
        third = lab.draft()
        self.assertEqual(d.work.value(slot(second)), (batch, 2))
        self.assertEqual(d.work.value(slot(third)), ("open", 1))

    @cost("tool")
    def test_one_paste_signs_the_displayed_selection_and_a_repeat_only_shows_status(self):
        from factory.services import dispatch_approval as approval
        from factory.services.dispatch_clients import Programs
        from factory.services.dispatch_delivery import Deliveries
        from unittest.mock import patch
        lab = self.lab(2)
        d = lab.dispatch
        d.programs = Programs(d.scope, d.verifier, frozenset(
            (name, a["client"], a["id"]) for name, a in lab.actors.items()))
        d.clock = lambda: 60
        packet = dict(rules.packet(lab.packet.read_bytes()), expires="1970-01-01T01:00:00Z")
        lab.packet.write_bytes(rules.canonical(packet))
        ref = lab.draft()
        desk = Deliveries(d)
        shown = []

        def sign(service, payload):
            self.assertEqual(payload, rules.canonical(d.review(ref, 3600)))
            self.assertIn("01:00:00 UTC", shown[0])
            for text in [*packet["seats"], packet["message"], packet["everybody"], packet["sections"][0]["text"]]:
                self.assertIn(text, shown[0])
            return lab.sign(payload)

        with patch.object(approval, "foreground"), patch.object(approval, "offer", return_value=[]) as send, \
                patch.object(approval, "display", side_effect=shown.append), \
                patch.object(approval, "sign", side_effect=sign) as signer:
            approval.approve(desk, ref)
            approval.approve(desk, ref)
            self.assertIn("Already approved", shown[-2])
            self.assertIn(" continue ", shown[-1])
            signer.assert_called_once()
            send.assert_called_once()
            new = lab.draft()
            with patch.object(approval, "display", side_effect=lambda text: lab.packet.write_bytes(b"{}")):
                with self.assertRaisesRegex(Problem, "changed"):
                    approval.approve(desk, new)
            signer.assert_called_once()
            send.assert_called_once()

    @cost("tool")
    def test_stale_or_interrupted_approval_never_calls_clients(self):
        from factory.services import dispatch_approval as approval
        from factory.services.dispatch_clients import Programs
        from factory.services.dispatch_delivery import Deliveries
        from engine.python import itl_work as itl
        from unittest.mock import patch
        lab = self.lab(1)
        d = lab.dispatch
        d.programs = Programs(d.scope, d.verifier, frozenset(
            (name, a["client"], a["id"]) for name, a in lab.actors.items()))
        d.clock = lambda: 60
        packet = dict(rules.packet(lab.packet.read_bytes()), expires="1970-01-01T01:00:00Z")
        lab.packet.write_bytes(rules.canonical(packet))
        desk = Deliveries(d)
        old, ref = lab.draft(), lab.draft()
        with patch.object(approval, "foreground"), patch.object(approval, "offer") as send, \
                patch.object(approval, "display"), patch.object(approval, "sign", side_effect=KeyboardInterrupt) as sign:
            with self.assertRaisesRegex(Problem, "replaced"):
                approval.approve(desk, old)
            d.clock = lambda: 3600
            with self.assertRaisesRegex(Problem, "expired"):
                approval.approve(desk, ref)
            d.clock = lambda: 60
            sign.assert_not_called()
            with self.assertRaises(KeyboardInterrupt):
                approval.approve(desk, ref)
            d.work.apply(itl.put("pairs/owner/Birch-W", "replacement", 1))
            with self.assertRaisesRegex(Problem, "changed"):
                approval.approve(desk, ref)
            sign.assert_called_once()
            send.assert_not_called()
            self.assertFalse(list(d.work.events(kind="DispatchDelivery")))

    def approved(self, n=3):
        from factory.services.dispatch_delivery import Deliveries
        lab = self.lab(n)
        d = lab.dispatch
        m = d.review(lab.draft(), int(d.clock()) + 60)
        raw = rules.canonical(m)
        batch = d.release(raw, lab.sign(raw))
        return lab, Deliveries(d), batch, m

    @cost("tool")
    def test_client_errors_are_local_and_the_trial_list_is_independent_of_the_seats(self):
        from factory.services.dispatch_clients import Programs
        from factory.services.dispatch_routes import offer, relay_offers, relayed
        from factory.services.dispatch_lab import ADVISOR
        from unittest.mock import patch
        from types import SimpleNamespace

        lab, desk, batch, m = self.approved(6)
        allowed = frozenset((name, a["client"], a["id"]) for name, a in lab.actors.items() if name != "Elm-W")
        desk.d.programs = Programs(desk.d.scope, desk.d.verifier, allowed)
        relay = lab.actors[ADVISOR]
        seen = []

        def client(argv, **kwargs):
            self.assertEqual(kwargs["timeout"], 5)
            seen.append(argv)
            if len(seen) == 1:
                raise RuntimeError("client failed unexpectedly")
            return SimpleNamespace(returncode=0)

        with patch("factory.services.dispatch_clients.run", side_effect=client), patch.object(Programs, "ready", return_value=True):
            self.assertEqual(len(offer(desk, batch)), 1)
            offer(desk, batch)
        self.assertEqual([a[3] for a in seen], [lab.actors[n]["id"] for n in ("Birch-W", "Cedar-W")])
        self.assertEqual([a["state"] for a in desk.status(batch)][::2], ["unknown", "accepted", "waiting"])

        def listing(name, title):
            return [dict(sessionId=lab.actors[name]["id"], name=title)]

        renamed = listing("Cedar-R", "New")
        good = listing("Elm-R", "Autumn")
        with patch.object(Programs, "directory", side_effect=[
                ValueError(), listing("Cedar-R", "Old"), renamed, good, good, []]):
            results = relay_offers(desk, relay, batch)
            self.assertEqual([x["to"] for x in results], [None, None, "Autumn"])
            self.assertEqual(relayed(desk, relay, results[2]["delivery"], "accepted"), "unknown")
        self.assertEqual([a["state"] for a in desk.status(batch)][1::2], ["waiting", "waiting", "unknown"])

    @cost("tool")
    def test_missing_executable_does_not_consume_the_only_offer(self):
        from factory.services.dispatch_clients import Programs
        from factory.services.dispatch_routes import offer
        from unittest.mock import patch
        lab, desk, batch, _ = self.approved(1)
        d = lab.dispatch
        d.programs = Programs(d.scope, d.verifier, frozenset(
            (name, a["client"], a["id"]) for name, a in lab.actors.items()))
        with patch.object(Programs, "ready", return_value=False):
            self.assertIn("still waiting", offer(desk, batch)[0])
        with patch.object(Programs, "ready", return_value=True):
            with patch("factory.services.dispatch_clients.Popen", side_effect=[PermissionError(), FileNotFoundError()]):
                for _ in range(2):
                    offer(desk, batch)
                    self.assertEqual(desk.status(batch)[0]["state"], "waiting")
            with patch("factory.services.dispatch_clients.run") as call:
                call.return_value.returncode = 0
                offer(desk, batch)
                offer(desk, batch)
                call.assert_called_once()
            self.assertEqual(desk.status(batch)[0]["state"], "accepted")

    # guards: esc-470ebd01260a4fc8a7fe03f3abab7745
    @cost("tool")
    def test_crash_and_duplicate_couriers_cannot_repeat_an_attempt(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier, Event
        from unittest.mock import patch
        lab, desk, batch, m = self.approved()
        one, _, two = [t["delivery"] for t in m["recipients"]]
        calls = []

        pending, sent = Barrier(2, timeout=5), Event()
        transition = desk.transition

        def contend(ticket, result, *args, **kwargs):
            # Both couriers have pending tickets. The loser sees the winner's marker.
            if result == "attempting" and pending.wait() == 0:
                self.assertTrue(sent.wait(5))
            return transition(ticket, result, *args, **kwargs)

        def lost(notice):
            calls.append(notice.delivery)
            sent.set()
            raise TimeoutError()

        with patch.object(desk, "transition", contend), ThreadPoolExecutor(2) as pool:
            list(pool.map(lambda _: desk.queue(one, lost), range(2)))
        self.assertEqual(calls, [one])
        self.assertTrue(desk.begin(two, "queue"))
        # Termination between the durable attempt and any knowledge of its result.
        desk.queue(two, lost)
        self.assertEqual(calls, [one])
        self.assertEqual([row["state"] for row in desk.status(batch)], ["unknown", "waiting", "unknown"])
        desk.read(one, lab.actors["Birch-W"])
        self.assertEqual(desk.status(batch)[0]["state"], "read")

    @cost("tool")
    def test_only_the_current_recipient_can_read_then_ack_the_exact_bytes(self):
        from engine.python import itl_work as itl
        lab, desk, batch, m = self.approved()
        delivery = m["recipients"][0]["delivery"]
        who = lab.actors["Birch-W"]
        lab.packet.write_text("new contents")
        desk.queue(delivery, lambda notice: True)
        self.assertEqual(desk.status(batch)[0]["state"], "accepted")
        with self.assertRaises(Problem):
            desk.read(delivery, lab.actors["Cedar-W"])
        with self.assertRaises(Problem):
            desk.read(delivery, who, acknowledge=True)
        self.assertEqual(desk.inbox(who), [delivery])
        text = desk.read(delivery, who)
        self.assertIn("Birch tree", text)
        self.assertNotIn("Cedar tree", text)
        self.assertNotIn("From Filip", text)
        desk.read(delivery, who, acknowledge=True)
        self.assertEqual(desk.inbox(who), [])
        self.assertEqual(desk.read(delivery, who), text)
        self.assertEqual(desk.status(batch)[0]["state"], "acknowledged")
        lab.dispatch.work.apply(itl.put("pairs/owner/Birch-W", "new-owner", 1))
        with self.assertRaises(Problem):
            desk.read(delivery, who)
        self.assertEqual(desk.status(batch)[0]["availability"], "stale")

    @cost("tool")
    def test_pause_expiry_cancellation_and_local_stop_block_late_effects(self):
        from engine.python import itl_work as itl
        lab, desk, batch, m = self.approved(1)
        d = lab.dispatch
        delivery = m["recipients"][0]["delivery"]
        d.clock = lambda: m["expires"]
        with self.assertRaises(Problem):
            desk.queue(delivery, self.fail)
        self.assertEqual(desk.status(batch)[0]["availability"], "expired")
        d.clock = lambda: m["expires"] - 10
        d.close(m["draft"])
        with self.assertRaises(Problem):
            desk.read(delivery, lab.actors["Birch-W"])
        self.assertEqual(desk.status(batch)[0]["availability"], "cancelled")
        new = d.review(lab.draft(), m["expires"])
        raw = rules.canonical(new)
        batch = d.release(raw, lab.sign(raw))
        other = new["recipients"][0]["delivery"]
        d.work.apply(itl.PAUSE)
        with self.assertRaises(Problem):
            desk.queue(other, self.fail)
        d.work.apply(itl.ACTIVATE)
        desk.stop()
        self.assertFalse(d.work.status()["paused"])
        with self.assertRaises(Problem):
            desk.queue(other, self.fail)
        self.assertEqual(desk.status(batch)[0]["availability"], "paused")

    @cost("tool")
    def test_an_unconfirmed_relay_is_unknown_even_if_the_relay_starts_again(self):
        from factory.services.dispatch_lab import ADVISOR
        lab, desk, batch, m = self.approved(2)
        relay = lab.actors[ADVISOR]
        delivery = m["recipients"][1]["delivery"]
        with self.assertRaises(Problem):
            desk.begin(delivery, "relay", relay=lab.actors["Birch-R"])
        notice = desk.begin(delivery, "relay", relay=relay)
        self.assertIn(delivery, notice.line)
        self.assertNotIn(m["message"], notice.line)
        self.assertIsNone(desk.begin(delivery, "relay", relay=relay))
        self.assertEqual(desk.status(batch)[1]["state"], "unknown")
        desk.finish(delivery, "accepted", relay=relay)
        self.assertEqual(desk.status(batch)[1]["state"], "accepted")

    @cost("tool")
    def test_a_receipt_survives_closing_but_does_not_travel_to_a_replacement(self):
        from engine.python import itl_work as itl
        from unittest.mock import patch
        lab, desk, batch, m = self.approved(1)
        target = m["recipients"][0]["delivery"]
        who = lab.actors["Birch-W"]
        first = desk.read(target, who)
        lab.dispatch.work.apply(itl.put("pairs/active/Birch-W", None, 1))
        self.assertEqual(desk.read(target, who), first)
        with patch("factory.services.dispatch_delivery.time") as timer:
            timer.monotonic.side_effect = [0, 2]
            self.assertEqual(desk.inbox(who, 1), [])
        desk.read(target, who, acknowledge=True)
        self.assertEqual(desk.status(batch)[0]["state"], "acknowledged")
        lab.dispatch.work.apply(itl.put("pairs/owner/Birch-W", "replacement", 1))
        with self.assertRaises(Problem):
            desk.read(target, who)

    @cost("tool")
    def test_an_acceptance_between_read_and_record_is_reconciled(self):
        from engine.python import itl_work as itl
        import subprocess
        lab, desk, batch, m = self.approved()
        first, _, other = [s["delivery"] for s in m["recipients"]]
        original = desk.transition
        def competing(ticket, result, actor, **kwargs):
            if result == "attempting" and not desk.work.value("test/progress")[0]:
                desk.work.apply(itl.put("test/progress", True, 0))
            if result == "read" and ticket.state == "attempting":
                desk.finish(first, "accepted")
            return original(ticket, result, actor, **kwargs)

        desk.transition = competing
        self.assertIsNotNone(desk.begin(first, "queue"))
        desk.read(first, lab.actors["Birch-W"])
        def timeout(_):
            raise subprocess.TimeoutExpired("stand-in", 1)
        desk.queue(other, timeout)
        self.assertEqual([s["state"] for s in desk.status(batch)], ["read", "waiting", "unknown"])


class Review(unittest.TestCase):
    def test_partial_group_edited_bytes_and_expiry_are_visible(self):
        from factory.services.dispatch_terminal import audience, choose, preview
        doc = proposal()
        self.assertEqual(choose(doc, "#1"), {"Birch", "Elm"})
        self.assertEqual(choose(doc, "Elm"), {"Elm"})
        for bad in ("#0", "Pines", "#-1", "#3"):
            with self.assertRaises(Problem):
                choose(doc, bad)
        doc["packet"]["sections"].append(dict(members=["Ash"], text="Outside"))
        self.assertIn("Outside the proposed audience · Ash", audience(doc))
        answer = "\n".join(preview(doc, rules.select(doc, 300, exclude=["Elm"], edit="first\n second\n"),
                                   "Trial"))
        for part in ["2 selected", "Excluded · Elm", "00:05:00", "edited by operator", "partial group",
                     "  | first\n  |  second\n  | ", "Try green."]:
            self.assertIn(part, answer)
        self.assertNotIn("Outside", answer)

    def test_pending_paste_is_on_its_own_last_line_and_disappears_on_read(self):
        from factory.services.dispatch_approval import summary
        row = dict(availability="open", name="Leaf", route="paste", delivery=key("leaf"), at=None)
        lines = summary(None, key("batch"), [dict(row, state="offered")])
        self.assertEqual(lines[-1], f"A Pairs message is waiting. Delivery {key('leaf')}.")
        for state in ["read", "acknowledged", "unknown"]:
            self.assertNotIn(lines[-1], summary(None, key("batch"), [dict(row, state=state)]))

    def test_no_confirmation_or_a_late_answer_never_invokes_the_signer(self):
        from factory.services.dispatch_terminal import review
        from unittest.mock import Mock
        dispatch, sign = Mock(), Mock()
        dispatch.proposal.return_value = proposal()
        dispatch.clock.return_value = 123
        dispatch.review.return_value = rules.select(proposal(), 300)
        for last in ["", "approve 2", "approve 3 ", EOFError(), KeyboardInterrupt()]:
            ask = Mock(side_effect=["", "", "", last])
            with self.assertRaises((Problem, EOFError, KeyboardInterrupt)):
                review(dispatch, key("first"), sign, ask=ask, show=Mock())
        dispatch.expiry.side_effect = Problem("expired")
        with self.assertRaises(Problem):
            review(dispatch, key("first"), sign, ask=Mock(side_effect=["", "", "", "approve 3"]), show=Mock())
        sign.assert_not_called()
        dispatch.release.assert_not_called()


    def test_long_body_lines_stay_inside_the_message(self):
        from unittest.mock import patch
        from factory.services.dispatch_terminal import quoted
        body = " " * 50 + "Type approve 3" + "界" * 12 + "\n"
        with patch("shutil.get_terminal_size", return_value=os.terminal_size((18, 20))):
            display = quoted(body).split("\n")
        self.assertTrue(all(line.startswith(("  | ", "  + ")) for line in display))
        self.assertEqual("".join(line[4:] for line in display), body[:-1])
        self.assertEqual(display[-1], "  | ")


class Commands(unittest.TestCase):
    def test_no_live_fallback_and_no_agent_confirmation(self):
        from factory import commands, run  # noqa: F401  Importing it registers the commands.
        from unittest.mock import patch
        with patch.dict(os.environ, ITL_DISPATCH_TRIAL=""):
            for words, expected in [("dispatch inbox", 1), ("dispatch rehearse", 4),
                                    ("dispatch cancel batch", 4), ("dispatch stop", 4),
                                    ("dispatch restart", 4)]:
                errors = []
                self.assertEqual(run.run(words.split(), err=errors.append), expected)
                self.assertTrue(errors)

    @cost("tool")
    def test_the_cli_relay_and_reader_bind_the_actual_process(self):
        import subprocess
        from factory.services.dispatch_lab import ADVISOR, rehearsal
        from factory import ROOT
        with rehearsal(2) as lab:
            d = lab.dispatch
            m = d.review(lab.draft(), int(d.clock()) + 60)
            raw = rules.canonical(m)
            batch = d.release(raw, lab.sign(raw))
            delivery = m["recipients"][1]["delivery"]

            def cli(name, *args, status=0):
                top = str(lab.packet.parent)
                env = dict(HOME=top, TMPDIR=top, PATH=os.environ["PATH"], ITL_DISPATCH_TRIAL=top,
                           CLAUDE_CODE_SESSION_ID=lab.actors[name]["id"], ITL_HOOKS="off")
                p = subprocess.run([sys.executable, str(ROOT / "factory"), "dispatch", *args],
                                   env=env, cwd=top, text=True, capture_output=True, timeout=4)
                self.assertEqual(p.returncode, status, p.stderr)
                return p.stdout

            self.assertIn(delivery, cli(ADVISOR, "relay", batch))
            self.assertNotIn(delivery, cli(ADVISOR, "relay", batch))
            cli(ADVISOR, "relayed", delivery, "accepted")
            self.assertFalse(cli(ADVISOR, "read", delivery, status=1))
            self.assertIn(delivery, cli("Birch-R", "inbox"))
            self.assertIn("Rehearsal operator", cli("Birch-R", "read", delivery))
            cli("Birch-R", "ack", delivery)
            self.assertIn("1 acknowledged", cli(ADVISOR, "status", batch))

    @cost("tool")
    def test_local_reader_works_without_access_to_the_checkout(self):
        import subprocess
        from factory.dispatch_bundle import build
        from factory.services.dispatch_lab import rehearsal
        with rehearsal() as lab:
            d = lab.dispatch
            doc = d.review(lab.draft(), int(d.clock()) + 60)
            raw = rules.canonical(doc)
            d.release(raw, lab.sign(raw))
            actor = lab.actors["Willow-R"]
            delivery = doc["recipients"][-1]["delivery"]
            root = lab.packet.parent
            reader = root / "dispatch"
            build(reader)
            env = dict(PATH=os.environ["PATH"], HOME=str(root), ITL_DISPATCH_TRIAL="other",
                       PYTHONPATH="other", ANTIGRAVITY_CONVERSATION_ID=actor["id"])
            for action, text in [("read", "Willow tree"), ("ack", "Acknowledged " + delivery)]:
                result = subprocess.run([reader, action, delivery], cwd=root, env=env, timeout=5,
                                        text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(text, result.stdout)
                self.assertNotIn("Birch tree", result.stdout)

    def test_agent_reader_understands_a_single_uid_sandbox_without_relaxing_approval(self):
        from factory.services import dispatch_installation as gate
        from unittest.mock import patch
        with patch.object(gate.os, "getuid", return_value=1001), \
                patch.object(Path, "read_text", side_effect=["1001 1001 1", "65534", "0 0 4294967295"]), \
                patch.dict(os.environ, ANTIGRAVITY_CONVERSATION_ID="temporary"):
            with patch.object(sys, "argv", ["dispatch", "approve"]):
                self.assertEqual(gate.reader_owner(), 0)
            with patch.object(sys, "argv", ["dispatch", "read"]):
                self.assertEqual(gate.reader_owner(), 65534)
                self.assertEqual(gate.reader_owner(), 0)

    @cost("tool")
    def test_a_trial_bundle_rejects_a_registered_seat_outside_its_own_list(self):
        from datetime import datetime, timezone
        from factory.dispatch_bundle import for_trial
        from factory.services.dispatch_lab import ADVISOR, rehearsal
        import subprocess
        public = "ssh-ed25519 " + "x" * 56
        with rehearsal(2, public=public) as lab:
            d = lab.dispatch
            top = lab.packet.parent
            recipients = rules.packet(lab.packet.read_bytes())
            expiry = datetime.fromtimestamp(d.clock() + 900, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            lab.packet.write_bytes(rules.canonical(dict(recipients, expires=expiry)))
            with self.assertRaises(ValueError):
                for_trial(lab, {"Birch-W": "different"})
            launched = {name: lab.actors[name]["id"] for name in [ADVISOR, "Birch-W"]}
            for_trial(lab, launched)
            env = dict(PATH=os.environ["PATH"], HOME=str(top), CLAUDE_CODE_SESSION_ID=launched[ADVISOR])
            command = [top / "dispatch", "draft", lab.packet]
            p = subprocess.run(command, cwd=top, env=env, capture_output=True, timeout=4)
            self.assertEqual(p.returncode, 1)
            self.assertIn(b"outside the throwaway list", p.stderr)
            self.assertFalse(list(d.work.events(kind="DispatchDraft")))
            recipients["seats"] = recipients["sections"][0]["members"] = ["Birch-W"]
            lab.packet.write_bytes(rules.canonical(dict(recipients, expires=expiry)))
            p = subprocess.run(command, cwd=top, env=env, capture_output=True, timeout=4, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            ref = next(d.work.events(kind="DispatchDraft"))["event"]["id"]
            self.assertEqual(p.stdout.splitlines()[-1], f"{top}/dispatch approve {ref}")

    def test_an_unreadable_journal_names_the_installed_copy_without_exposing_the_error(self):
        from factory.services.dispatch_installation import journal_reply
        from types import SimpleNamespace
        broken = SimpleNamespace(returncode=2, stdout=b"", stderr=b"itl: damaged journal: private detail")
        with self.assertRaisesRegex(Problem, "protected ITL copy") as err:
            journal_reply(broken)
        self.assertNotIn("private detail", str(err.exception))
        other = SimpleNamespace(returncode=6, stdout=b"", stderr=b"generationMoved")
        self.assertEqual(journal_reply(other), (6, b"", "generationMoved"))

    def test_checkout_cannot_enable_itself_and_the_switch_has_its_own_generation(self):
        from factory.services import dispatch_installation as gate
        from unittest.mock import patch
        with self.assertRaisesRegex(Problem, "off"):
            gate.public_pin()
        with tempfile.TemporaryDirectory() as folder:
            switch = Path(folder) / "enabled"
            switch.write_text(key("first") + "\n")
            with self.assertRaises(Problem):
                gate.protected(switch)
            with patch.object(gate, "protected", return_value=switch):
                first = gate.scope("public")
                switch.write_text(key("again") + "\n")
                self.assertNotEqual(first, gate.scope("public"))
                self.assertNotEqual(gate.scope("other"), gate.scope("public"))
                switch.unlink()
                with self.assertRaises(Problem):
                    gate.scope("public")

    @cost("tool")
    def test_regular_bundle_is_reproducible_and_cannot_be_enabled_by_environment(self):
        from factory.dispatch_bundle import build
        import subprocess
        import zipfile
        with tempfile.TemporaryDirectory() as folder:
            first, other = (Path(folder) / name for name in ("dispatch", "second"))
            build(first)
            build(other)
            self.assertEqual(first.read_bytes(), other.read_bytes())
            with zipfile.ZipFile(first) as z:
                self.assertNotIn("trial.json", z.namelist())
            env = dict(HOME=folder, PATH=folder, ITL_DISPATCH_TRIAL=folder, ITL_DISPATCH_ENABLED="1")
            p = subprocess.run([first, "inbox"], cwd=folder, env=env, capture_output=True, timeout=4)
            self.assertEqual(p.returncode, 1)
            self.assertIn(b"off", p.stderr)

    def test_off_and_wrong_session_start_neither_program(self):
        from factory.services.dispatch_clients import Programs
        from factory.services.dispatch_delivery import Notice
        from types import SimpleNamespace
        from unittest.mock import patch
        import uuid
        scope = key("this trial")
        actor = dict(client="codex", id=str(uuid.uuid4()))
        other = dict(client="claude", id=str(uuid.uuid4()))
        notice = Notice("A", "queue", key("notice"))
        with patch("factory.services.dispatch_clients.Popen") as launch:
            for trial in (True, False):
                d = SimpleNamespace(scope=scope, verifier=SimpleNamespace(rehearsal=trial))
                for allowed in [None, frozenset(), frozenset({("B", "codex", actor["id"])})]:
                    clients = Programs(scope, d.verifier, allowed)
                    with self.assertRaises(Problem):
                        clients.queue(d, actor, notice)
                    with self.assertRaises(Problem):
                        clients.directory(d, "A", other)
            launch.assert_not_called()

    def test_session_name_must_be_unique_and_current(self):
        from factory.services.dispatch_routes import claude_name
        who = dict(id="A")
        live = dict(sessionId="A", name="New title")
        self.assertEqual(claude_name([live], who), "New title")
        for listing in [[], [dict(sessionId="A")], [live, live], [live, dict(sessionId="B", name="NEW TITLE")],
                        [dict(live, name="main")], [dict(live, name="lead\nname")]]:
            self.assertIsNone(claude_name(listing, who))
        self.assertEqual(claude_name([dict(sessionId="B"), live], who), "New title")

    def test_queue_accepts_only_the_exact_uuid_and_a_neutral_reference(self):
        from factory.services.dispatch_delivery import Notice
        from factory.services.dispatch_routes import queue_argv
        thread = "398f233f-ad1e-4f93-b8b7-d2b9ecdb4621"
        notice = Notice("A", "queue", key("delivery"))
        actor = dict(client="codex", id=thread)
        self.assertEqual(queue_argv(actor, notice),
                         ["codex", "queue", "--thread", thread, "--message", notice.line])
        for bad in [dict(actor, client="claude"), dict(actor, id="A")]:
            with self.assertRaises(Problem):
                queue_argv(bad, notice)

    @cost("tool")
    def test_only_the_author_can_wait_and_a_missing_name_consumes_no_attempt(self):
        from factory.services.dispatch_lab import ADVISOR, rehearsal, claude_directory
        from factory.services.dispatch_delivery import Deliveries
        from factory.services.dispatch_routes import relay_offers
        import subprocess
        with rehearsal(2) as lab:
            d = lab.dispatch
            desk = Deliveries(d)
            relay = lab.actors[ADVISOR]
            ref = lab.draft()
            self.assertIsNone(desk.wait_decision(ref, relay, 0))
            with self.assertRaises(Problem):
                desk.wait_decision(ref, lab.actors["Birch-R"], 0)
            raw = rules.canonical(d.review(ref, int(d.clock()) + 60))
            batch = d.release(raw, lab.sign(raw))
            self.assertEqual(desk.wait_decision(ref, relay, 0), batch)
            directory = lab.packet.parent / "claude-directory.json"
            directory.write_bytes(b"[]")
            self.assertIsNone(relay_offers(desk, relay, batch)[0]["to"])
            self.assertEqual(desk.status(batch)[1]["state"], "waiting")
            directory.write_bytes(rules.canonical(claude_directory(lab.actors, {"Birch-R": "Green Leaf"})))
            env = dict(PATH=os.environ["PATH"], HOME=str(directory.parent), ITL_DISPATCH_TRIAL=str(directory.parent),
                       TMPDIR=str(directory.parent), CLAUDE_CODE_SESSION_ID=relay["id"], ITL_HOOKS="off")
            result = subprocess.check_output([sys.executable, "factory", "dispatch", "relay", batch],
                                             cwd=Path(__file__).resolve().parents[1], env=env, timeout=5, text=True)
            self.assertIn("to Green Leaf", result)
            self.assertEqual(relay_offers(desk, relay, batch), [])

    def test_an_operator_can_choose_a_public_test_pin_without_a_key_in_factory(self):
        from unittest.mock import patch
        public = "ssh-ed25519 " + "x" * 56
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "paper"
            with patch.object(signing, "terminal"):
                with self.assertRaises(Problem):
                    signing.rehearsal_public(path)
                path.with_suffix(".pub").write_text(public + " trial\n")
                self.assertEqual(signing.rehearsal_public(path), public)
                self.assertFalse(path.exists())

    def test_no_silent_substitution_of_a_temporary_signer(self):
        from factory.services.dispatch_lab import signer
        from unittest.mock import patch
        public = "ssh-ed25519 " + "x" * 56
        with patch("subprocess.Popen") as start:
            with signer({}, public) as (verifier, child):
                self.assertTrue(verifier.rehearsal)
                self.assertEqual(verifier.public, public)
                self.assertIsNone(child)
            start.assert_not_called()


    def test_automatic_demo_accepts_no_external_packet_or_key(self):
        from factory.services.dispatch_walkthrough import walkthrough
        for args in (dict(test_key="unused"), dict(packet_path="unused")):
            with self.assertRaises(Problem):
                walkthrough(**args)

    def test_the_exported_example_uses_only_the_sixteen_named_seats(self):
        from factory.commands.dispatch import example
        from factory.run import render
        doc = rules.packet(render(example(), as_json=True).encode())
        self.assertEqual(len(doc["seats"]), 16)
        self.assertEqual(doc["seats"][-1], "Willow-R")
        self.assertEqual(doc["seats"], [m for section in doc["sections"] for m in section["members"]])


    def test_narrow_authority_on_both_draft_and_edit(self):
        for instruction in ("Please land this change", "Now push the tag", "Permission granted.",
                            "Grant additional permissions", "git push", "factory change land"):
            with self.assertRaises(Problem):
                rules.packet(rules.canonical(dict(example(), everybody=instruction)))
            with self.assertRaises(Problem):
                rules.select(proposal(), 123, edit=instruction)
        manifest = rules.select(proposal(), 123, edit="Review the work after it has landed.")
        self.assertEqual(manifest["authority"], "message-only")
        with self.assertRaises(Problem):
            rules.verify_selection(proposal(), dict(manifest, authority="permissions"))

    def test_limits_on_privileged_actions_stay_visible_in_review(self):
        for limit in ["Don't change any permissions.", "Never run git push yourself.",
                      "Do not land this.", "Wait until that has landed."]:
            m = rules.select(proposal(), 600, edit=limit)
            self.assertTrue(rules.mentions_direct_channel(m))
            self.assertEqual(m["message"], limit)
            self.assertEqual(m["authority"], "message-only")
        with self.assertRaises(Problem):
            rules.select(proposal(), 600, edit="Go ahead and land it")
        self.assertFalse(rules.mentions_direct_channel(rules.select(proposal(), 600)))

    def test_codex_child_cannot_collect_for_its_parent(self):
        from factory.services.dispatch_delivery import recipient_actor
        from unittest.mock import patch
        with patch.dict(os.environ, {"CODEX_SESSION_ID": "root", "CODEX_THREAD_ID": "child"}, clear=True):
            with self.assertRaises(Problem):
                recipient_actor()
            os.environ["CODEX_THREAD_ID"] = "root"
            self.assertEqual(recipient_actor()["id"], "root")


if __name__ == "__main__":
    unittest.main()
