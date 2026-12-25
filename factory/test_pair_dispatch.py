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
        with patch.object(signing, "OPERATOR_KEY", verifier.public):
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


if __name__ == "__main__":
    unittest.main()
