"""Number assignment, custody and one decision. All sessions belong to a temporary lab."""
import os
import sys
from pathlib import Path
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402
from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules.pair_dispatch import canonical
from factory.services import dispatch_groups as groups
from factory.services.dispatch_delivery import Deliveries
from factory.services.dispatch_lab import rehearsal, ADVISOR


def packet(names=("Birch-W", "Birch-R"), message="Read the colors."):
    return dict(seats=list(names), message=message, everybody="Choose one.", expires="1970-01-01T02:00:00Z",
                sections=[dict(members=list(names), text="Blue.")])


class Selectors(unittest.TestCase):
    def test_hook_recognizes_only_a_whole_line(self):
        from factory.services.dispatch_prompt import recognize
        for kind, command in [("show", "12"), ("approve", "12-1,3"), ("approve", "12-all")]:
            word = f"dispatch-{kind} {command}"
            record = dict(hook_event_name="UserPromptSubmit", prompt=word)
            self.assertEqual(recognize(record), (kind, command))
            self.assertIsNone(recognize(dict(record, hook_event_name="Notification")))
            for other in [f"`{word}`", " " + word, word + "\n", word + " now", "He said " + word]:
                self.assertIsNone(recognize(dict(record, prompt=other)))

    def test_only_the_attended_typed_command_can_reach_the_approval_path(self):
        from factory.services.dispatch_prompt import expansion
        window = dict(AI_AGENT="claude-code_fixture_harness", CLAUDE_CODE_SESSION_ID="trial",
                      CLAUDE_CODE_ENTRYPOINT="cli", CLAUDE_CODE_SESSION_ATTENDED="1", CLAUDE_PROJECT_DIR="trial")
        command = dict(hook_event_name="UserPromptExpansion", session_id="trial", prompt_id="one",
                       prompt="/dispatch-approve 12-all", command_source="projectSettings",
                       expansion_type="slash_command", command_name="dispatch-approve", command_args="12-all")
        with patch.dict(os.environ, window, clear=True):
            self.assertEqual(expansion(command), "12-all")
            self.assertIsNone(expansion(dict(command, hook_event_name="UserPromptSubmit")))
            for bad in [dict(session_id="elsewhere"), dict(command_args="12-all\nand more"),
                        dict(command_source="bundled"), dict(prompt_id=None), dict(prompt="quoted")]:
                with self.assertRaises(Problem):
                    expansion(dict(command, **bad))
        for bad in [dict(CLAUDE_CODE_ENTRYPOINT="sdk-cli"), dict(CLAUDE_CODE_SESSION_ATTENDED="0"),
                    dict(AI_AGENT="claude-code_fixture_agent"), dict(CLAUDE_PROJECT_DIR="")]:
            with patch.dict(os.environ, dict(window, **bad), clear=True), self.assertRaises(Problem):
                expansion(command)

    def test_exact_group_and_distinct_ordinals(self):
        self.assertEqual(groups.parse("12-all"), (12, []))
        self.assertEqual(groups.parse("12-1,3"), (12, [1, 3]))
        for word in ("12", "0-1", "12-02", "012-all", "12-3,3", "12-all extra", "12-all\n", "12-1,all"):
            with self.assertRaises(Problem):
                groups.parse(word)


class Review(unittest.TestCase):
    # guards: esc-f67a9cdf4637490bb2b40e518cc7c093
    def test_queued_show(self):
        import io
        import json
        from factory.services import dispatch_prompt as prompt
        window = dict(AI_AGENT="claude-code_fixture_harness", CLAUDE_CODE_SESSION_ID="trial",
                      CLAUDE_CODE_ENTRYPOINT="cli", CLAUDE_CODE_SESSION_ATTENDED="1", CLAUDE_PROJECT_DIR="trial")
        record = dict(hook_event_name="UserPromptExpansion", session_id="trial", prompt_id="one",
                      prompt="/dispatch-show 12", command_source="userSettings",
                      expansion_type="slash_command", command_name="dispatch-show", command_args="12")
        with patch.dict(os.environ, window, clear=True), patch.object(prompt, "connect"), \
                patch.object(prompt, "answer", return_value="Frozen group") as show, \
                patch.object(prompt, "approve") as approve, patch.object(prompt.sys, "stdin") as stream, \
                patch.object(prompt.sys, "stdout", new_callable=io.StringIO) as result:
            stream.buffer.read.return_value = canonical(record)
            self.assertEqual(prompt.hook(), 0)
            show.assert_called_once()
            self.assertEqual(show.call_args.args[2], ("show", "12"))
            self.assertEqual(json.loads(result.getvalue()), dict(decision="block", reason="Frozen group"))
            approve.assert_not_called()

    # guards: esc-414478c23b634880821f05a0cfba5571
    def test_page_references(self):
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        from factory.services.dispatch_files import Vault
        from factory.services.dispatch_pages import freeze_pages
        with TemporaryDirectory() as folder:
            root = Path(folder)
            d = SimpleNamespace(vault=Vault(root / "private"), verifier=SimpleNamespace(rehearsal=True))
            (root / "small.md").write_bytes(b"green")
            (root / "large.md").write_bytes(b"a" * 131073)
            text = f"Write {root}/future.md after reading small.md, large.md and CLAUDE.md."
            pages = freeze_pages(d, packet(message=text), root)
            original = {p["path"]: p for p in pages}
            self.assertEqual(d.vault.read(original[str(root / "small.md")]["digest"]), b"green")
            self.assertIn("CLAUDE.md", original)
            self.assertIn("large", original["large.md"]["reason"])
            self.assertIn("not there", original[str(root / "future.md")]["reason"])
            self.assertFalse(original["CLAUDE.md"]["digest"])

    # guards: esc-17c5afdf58cf4825b0a9863e20ed1166
    def test_receipt_guidance(self):
        from unittest.mock import Mock
        desk = Mock()
        desk.status.return_value = [dict(name=n, state=state, route=route, availability=status)
                                    for n, state, route, status in [
                                        ("A", "accepted", "queue", "open"),
                                        ("B", "waiting", "relay", "open"),
                                        ("C", "waiting", "queue", "stale"),
                                        ("D", "waiting", "queue", "permission closed")]]
        lines = " ".join(groups.receipts(desk, [("2-1", key("test"))], concise=True))
        for words in ("accepted", "main:18", "C", "session", "permission ended", "new draft"):
            self.assertIn(words, lines)
        self.assertNotIn("acknowledged", lines)

    # guards: esc-9576bd8117954564918cfaf29f8f4b06
    def test_stable_wait(self):
        from unittest.mock import Mock
        desk = Mock()
        actor = itl.agent("claude", "test")
        group = dict(origin=dict(owner=pairing.session(actor).split("/")[-1], name="Sketch"), number=1)
        docs = [dict(draft=key(i), packet=packet()) for i in range(2)]
        first, second = key("approved"), key("next")
        decision = [0]
        def state(name):
            if name == groups.latest("Sketch"):
                return (1, 1)
            if name == groups.slot(key(0)):
                return (first, 2)
            return (second, 2) if decision[0] >= 2 else ("open", 1)
        desk.d.work.value.side_effect = state
        desk.d.clock.return_value = 100
        desk.d.programs = None
        desk.status.side_effect = lambda batch: [dict(route="relay", state="waiting" if batch == second
                                                       else "read", availability="open")]
        def tick(_):
            decision[0] += 1
            self.assertLessEqual(decision[0], 3)
        with patch.object(groups, "frozen", return_value=(group, docs)), patch("time.sleep", side_effect=tick), \
                patch("factory.services.dispatch_approval.executable", return_value="dispatch"):
            self.assertEqual(groups.wait_group(desk, actor, 1, 60), ["dispatch relay " + second])
        self.assertEqual(desk.status.call_count, 2)


@cost("tool")
class Groups(unittest.TestCase):
    def setUp(self):
        self.lab = self.enterContext(rehearsal(4))
        self.d = self.lab.dispatch
        self.d.clock = lambda: 100
        self.desk = Deliveries(self.d)
        self.actors = self.lab.actors
        self.author = self.actors[ADVISOR]

    def check_lab(self):
        import subprocess
        lab = self.lab
        repo = lab.packet.parent / "git"
        actual = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=repo, text=True)
        self.assertEqual(actual.strip(), str(repo))

    def submit(self, *messages, single=False):
        self.check_lab()
        data = dict(messages=messages, windows={n: i for i, n in enumerate(self.actors)})
        self.lab.packet.write_bytes(canonical(data))
        return groups.submit(self.d, self.author, self.lab.packet, single=single)

    def connect(self):
        from factory.services.dispatch_clients import Programs
        self.d.programs = Programs(self.d.scope, self.d.verifier,
                                   frozenset((n, a["client"], a["id"]) for n, a in self.actors.items()))

    def open_permission(self, hours=72, names=None):
        from factory.services.dispatch_permission import open_channel
        from factory.services import dispatch_approval as terminal
        with patch.object(terminal, "foreground"), patch.object(terminal, "display"), \
                patch.object(terminal, "sign", side_effect=lambda d, data: self.lab.sign(data)):
            open_channel(self.d, hours, names)

    def chat(self, word, request="one"):
        from factory.services.dispatch_permission import endorse
        _, _, raw = groups.prepare(self.d, word)
        return endorse(self.d, raw, self.author["id"], request)

    @cost("tool")
    def test_permission_names_the_seats_and_checks_close_between_selection_and_delivery(self):
        from factory.services.dispatch_permission import close_channel, permission, PERMISSION
        from factory.services.dispatch_approval import executable
        from factory.services.dispatch_prompt import approve
        self.connect()
        self.submit(packet(), packet(["Birch-W"]))
        with self.assertRaises(Problem):
            self.open_permission(73)
        self.open_permission(names=["Birch-W"])
        grant = permission(self.d, self.d.work.value(PERMISSION)[0])
        self.assertEqual(grant["until"] - grant["start"], 72*3600)
        with self.assertRaisesRegex(Problem, "outside"):
            self.chat("1-all")
        signed = self.chat("1-2")
        with patch("factory.services.dispatch_approval.foreground"):
            close_channel(self.d)
        with self.assertRaises(Problem):
            groups.release(self.d, "1-2", *signed)
        result = approve(self.d, self.author["id"], "1-2", "another")
        self.assertIn(f"{executable(self.d)} approve 1-2", result["reason"])
        self.assertFalse(list(self.d.work.events(kind="DispatchDelivery")))
        self.assertEqual(len(self.sign("1-all")), 2)

    @cost("tool")
    def test_stop_or_expiry_revokes_pending_deliveries_and_restart_does_not_reopen(self):
        self.connect()
        self.submit(packet(), packet())
        self.open_permission(hours=1)
        batch = groups.release(self.d, "1-1", *self.chat("1-1"))[0][1]
        left, right = self.desk.status(batch)
        text = self.desk.read(left["delivery"], self.actors["Birch-W"])
        self.assertIn("Approved in main:18", text)
        self.d.clock = lambda: 3700
        self.assertIn("Approved in main:18", self.desk.read(left["delivery"], self.actors["Birch-W"]))
        with self.assertRaisesRegex(Problem, "permission"):
            self.desk.read(right["delivery"], self.actors["Birch-R"])
        self.assertFalse(self.desk.inbox(self.actors["Birch-R"]))
        self.open_permission()
        next_batch = groups.release(self.d, "1-2", *self.chat("1-2", "new"))[0][1]
        self.desk.stop()
        self.desk.stop(stopped=False)
        self.assertEqual(self.desk.status(next_batch)[0]["availability"], "permission closed")
        self.assertFalse(self.desk.inbox(self.actors["Birch-R"]))

    @cost("tool")
    def test_replaced_sender_and_changed_delegation_cannot_issue(self):
        from factory.services.dispatch_permission import PERMISSION, permission
        from factory.rules.pair_dispatch import decode
        self.connect()
        self.submit(packet())
        self.open_permission()
        ref, gen = self.d.work.value(PERMISSION)
        grant = permission(self.d, ref)
        proof = decode(self.d.vault.read(ref))
        proof["payload"] = self.d.vault.save(canonical(dict(grant, until=grant["until"]+60)))
        with self.assertRaisesRegex(Problem, "signature"):
            permission(self.d, self.d.vault.save(canonical(proof)))
        selection = self.chat("1-all")
        self.d.work.apply(itl.put("pairs/owner/" + ADVISOR, "replacement", 1))
        with self.assertRaises(Problem):
            groups.release(self.d, "1-all", *selection)
        self.assertFalse(list(self.d.work.events(kind="DispatchDelivery")))

    def sign(self, word):
        docs, prior, raw = groups.prepare(self.d, word)
        return groups.release(self.d, word, raw, self.lab.sign(raw)) if docs else []

    def close(self, name):
        work = self.d.work
        ref, gen = work.value(pairing.active(name))
        work.apply(itl.record(key(["closed", ref]), "PairHandoff", 1, "pairs/" + ref,
                              dict(member=ref, state="closed", phase="album"), actor=self.actors[name], inputs=[ref]),
                   itl.put(pairing.active(name), None, gen))

    @cost("tool")
    def test_refresh_replaces_pending_but_not_approved_or_interleaved_subsets(self):
        self.assertEqual(self.submit(packet(), packet(), packet()), 1)
        self.assertEqual(self.submit(packet(), single=True), 2)
        signed = self.sign("1-2")
        self.assertEqual([n for n, _ in signed], ["1-2"])
        self.assertFalse(self.sign("1-2"))
        self.assertEqual([n for n, _ in self.sign("1-all")], ["1-1", "1-3"])
        self.assertFalse(self.sign("1-all"))
        with self.assertRaises(Problem):
            groups.prepare(self.d, "1-4")
        _, _, raw = groups.prepare(self.d, "2-all")
        self.assertEqual(self.submit(packet()), 3)
        with self.assertRaisesRegex(Problem, "replaced by 3"):
            groups.release(self.d, "2-all", raw, self.lab.sign(raw))
        self.assertEqual(len(list(self.d.work.events(kind="DispatchDelivery"))), 6)
        self.assertEqual(len(self.desk.status(signed[0][1])), 2)

    @cost("tool")
    def test_same_session_across_close_replacement_and_reuse(self):
        self.close("Birch-W")
        self.submit(packet())
        self.close("Birch-R")
        batch = self.sign("1-all")[0][1]
        one, other = self.desk.status(batch)
        self.assertIsNotNone(self.desk.begin(one["delivery"], "queue"))
        self.assertIn("Read the colors.", self.desk.read(one["delivery"], self.actors["Birch-W"]))
        self.d.work.apply(itl.put("pairs/owner/Birch-R", "replacement", 1))
        with self.assertRaises(Problem):
            self.desk.read(other["delivery"], self.actors["Birch-R"])
        self.assertEqual(self.desk.status(batch)[1]["availability"], "stale")

    @cost("tool")
    def test_overlapping_approvals_cannot_publish_a_changed_rest(self):
        self.submit(packet(), packet())
        _, _, original = groups.prepare(self.d, "1-all")
        signature = self.lab.sign(original)
        self.sign("1-2")
        with self.assertRaisesRegex(Problem, "changed"):
            groups.release(self.d, "1-all", original, signature)
        self.assertEqual(len(list(self.d.work.events(kind="DispatchApproval"))), 1)
        self.assertEqual([n for n, _ in self.sign("1-all")], ["1-1"])

    @cost("tool")
    def test_watcher_has_no_number_and_only_the_author_can_request_the_frozen_view(self):
        from factory.services.dispatch_prompt import answer
        ref = key("watcher")
        self.d.work.apply(itl.record(ref, "PairAssigned", 1, "pairs/" + ref,
                                    dict(seat="Watcher", role="watcher", team="desk", round="day"),
                                    actor=itl.agent("claude", "watcher"), inputs=[]),
                          itl.put(pairing.active("Watcher"), ref, 0))
        self.submit(packet(["Watcher"], "Check the weather."), packet())
        lines = answer(self.d, self.author["id"], ("show", "1"))
        self.assertIn("Watcher", lines.split("Yours")[1])
        self.assertNotIn("1-2", lines)
        with self.assertRaises(Problem):
            answer(self.d, self.actors["Birch-R"]["id"], ("show", "1"))
        self.assertEqual(len(self.sign("1-all")), 1)
        self.assertEqual(len(list(self.d.work.events(kind="DispatchDelivery"))), 2)

    @cost("tool")
    def test_all_skips_expired_entries_and_a_stale_seat_does_not_block_others(self):
        self.submit(dict(packet(), expires="1970-01-01T00:03:00Z"), packet())
        self.d.clock = lambda: 200
        self.d.work.apply(itl.put("pairs/owner/Birch-R", "replacement", 1))
        selected = self.sign("1-all")
        self.assertEqual([n for n, _ in selected], ["1-2"])
        left, right = self.desk.status(selected[0][1])
        self.assertEqual((left["availability"], right["availability"]), ("open", "stale"))
        self.assertIn("Read the colors.", self.desk.read(left["delivery"], self.actors["Birch-W"]))
        with self.assertRaises(Problem):
            self.desk.read(right["delivery"], self.actors["Birch-R"])

    @cost("tool")
    def test_wrong_number_cannot_release_a_signed_selection(self):
        self.submit(packet(), packet())
        _, _, raw = groups.prepare(self.d, "1-1")
        proof = self.lab.sign(raw)
        with self.assertRaises(Problem):
            groups.release(self.d, "1-2", raw, proof)
        self.assertFalse(list(self.d.work.events(kind="DispatchDelivery")))
        self.d.clock = lambda: 7200
        with self.assertRaisesRegex(Problem, "expired"):
            groups.release(self.d, "1-1", raw, proof)

    @cost("tool")
    def test_frozen_text_only_for_its_members_and_unnumbered_personal_steps(self):
        page = self.lab.packet.parent / "album.md"
        page.write_text("Original autumn page.")
        doc = packet()
        doc["sections"] = [dict(members=["Birch-W"], text="Use album.md"), dict(members=["Birch-R"], text="Red.")]
        self.submit(packet(message="Please push the update"), doc, packet(message="/compact"))
        page.write_text("Later version.")
        self.lab.packet.unlink()
        display = "\n".join(groups.listing(self.d, 1))
        self.assertIn("Birch-W (window 0, codex)", display)
        self.assertEqual(display.count("Read the colors."), 1)
        self.assertNotIn("1-2", display)
        self.assertIn("Yours", display)
        batch = self.sign("1-all")[0][1]
        left, right = self.desk.status(batch)
        text = self.desk.read(left["delivery"], self.actors["Birch-W"])
        self.assertIn("Original autumn page.", text)
        self.assertIn("changed", text)
        self.assertNotIn("Later version", text)
        self.assertNotIn("Original autumn", self.desk.read(right["delivery"], self.actors["Birch-R"]))


if __name__ == "__main__":
    unittest.main()
