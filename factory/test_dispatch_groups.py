"""Number assignment, custody and one decision. All sessions belong to a temporary lab."""
import os
import sys
from pathlib import Path
import unittest
from unittest.mock import Mock, call, patch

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
        with patch.dict(os.environ, window, clear=True), patch.object(prompt, "connect") as connect, \
                patch.object(prompt, "answer", return_value="Frozen group") as show, \
                patch.object(prompt, "approve") as approve, patch.object(prompt.sys, "stdin") as stream, \
                patch.object(prompt.sys, "stdout", new_callable=io.StringIO) as result:
            stream.buffer.read.return_value = canonical(record)
            self.assertEqual(prompt.hook(), 0)
            show.assert_called_once_with(connect.return_value, "trial", ("show", "12"))
            self.assertEqual(json.loads(result.getvalue()), dict(decision="block", reason="Frozen group"))
            approve.assert_not_called()

    # guards: esc-414478c23b634880821f05a0cfba5571
    def test_page_references(self):
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        from factory.services.dispatch_files import Vault
        from factory.services.dispatch_pages import freeze_pages
        with TemporaryDirectory() as folder:
            root = Path(folder) / "reports"
            root.mkdir()
            d = SimpleNamespace(vault=Vault(root / "private"), verifier=SimpleNamespace(rehearsal=True))
            (root / "small.md").write_bytes(b"green")
            (root / "large.md").write_bytes(b"a" * 131073)
            (root / "binary.md").write_bytes(b"\xff")
            outside = root.parent / "outside.md"
            outside.write_text("private neighbor")
            (root / "link.md").symlink_to(outside)
            (root / "parent").symlink_to(root.parent, target_is_directory=True)
            good, future = str(root / "small.md"), str(root / "future.md")
            # A missing output must not mask the oversized file or the relative path.
            for names in [(), (future,), ("large.md",), ("CLAUDE.md",), (future, "large.md", "CLAUDE.md"),
                          (str(outside), "../outside.md", "parent/outside.md", "link.md", "binary.md")]:
                with self.subTest(names=names):
                    text = "Read " + ", ".join(("small.md", *names)) + "."
                    pages = freeze_pages(d, packet(message=text), root)
                    original = {page["path"]: page for page in pages}
                    self.assertEqual(set(original), {good, *names})
                    self.assertEqual(d.vault.read(original[good]["digest"]), b"green")
                    for name in names:
                        self.assertIsNone(original[name]["digest"])
                        self.assertTrue(original[name]["reason"])
                    if future in names:
                        self.assertIn("not there", original[future]["reason"])
                    if "large.md" in names:
                        self.assertIn("large", original["large.md"]["reason"])

    # guards: esc-17c5afdf58cf4825b0a9863e20ed1166
    def test_receipt_guidance(self):
        desk = Mock()
        selection = [("2-1", key("test"))]
        failures = [
            ("Cedar", "waiting", "stale", "session", "new draft"),
            ("Maple", "waiting", "permission closed", "permission ended", "new draft"),
            ("Oak", "unknown", "open", "unknown", "Check the receipt"),
            ("Ash", "waiting", "open", "no notice", "Check the client"),
            ("Elm", "waiting", "expired", "expired", "message"),
        ]
        desk.status.return_value = [dict(name=name, state=state, route="queue", availability=availability)
                                    for name, state, availability, _, _ in failures]
        lines = groups.receipts(desk, selection, concise=True)
        for name, _, _, reason, guidance in failures:
            with self.subTest(seat=name):
                own = [line for line in lines if line.startswith(f"2-1 · {name} · ")]
                self.assertEqual(len(own), 1)
                self.assertIn(reason, own[0])
                self.assertIn(guidance, own[0])

        desk.status.return_value = [dict(name="A", state="accepted", route="queue", availability="open"),
                                    dict(name="B", state="waiting", route="relay", availability="open")]
        self.assertEqual(groups.receipts(desk, selection, concise=True),
                         ["2-1 · 2 windows · 1 accepted by client, 1 through main:18"])

        delivery = key("paste")
        desk.manifest.return_value = dict(group=dict(windows={"E": 17}))
        for state, label in (("offered", "need a paste"), ("read", "read"), ("acknowledged", "acknowledged")):
            with self.subTest(state=state):
                desk.status.return_value = [dict(name="E", state=state, route="paste", availability="open",
                                                 delivery=delivery)]
                lines = groups.receipts(desk, selection, concise=True)
                self.assertEqual(lines[0].partition(" (")[0], f"2-1 · 1 window · 1 {label}")
                if state == "offered":
                    self.assertEqual(lines[1:], ["Paste once in window 17 for E",
                                                f"A Pairs message is waiting. Delivery {delivery}."])
                else:
                    self.assertEqual(lines[1:], [])

    # guards: esc-9576bd8117954564918cfaf29f8f4b06
    def test_stable_wait(self):
        desk = Mock()
        actor = itl.agent("claude", "test")
        group = dict(origin=dict(owner=pairing.session(actor).split("/")[-1], name="Sketch"), number=1)
        docs = [dict(draft=key(i), packet=packet()) for i in range(2)]
        first, second = key("approved"), key("next")
        desk.d.clock.return_value = 100
        desk.d.programs = None
        desk.status.side_effect = lambda batch: [dict(route="relay", availability="open",
                                                      state="waiting" if batch == second else "read")]

        def tick(_):
            now[0] = next(polls)
            if now[0] == approval:
                slots[groups.slot(key(1))] = (second, 2)

        for times, expected in [((2, 4), [first, second]), ((59, 60), [first, first, second])]:
            with self.subTest(times=times):
                slots = {groups.latest("Sketch"): (1, 1), groups.slot(key(0)): (first, 2),
                         groups.slot(key(1)): ("open", 1)}
                desk.d.work.value.side_effect = slots.__getitem__
                now, polls, approval = [0], iter(times), times[-1]
                desk.status.reset_mock()
                with (patch.object(groups, "frozen", return_value=(group, docs)),
                      patch("time.sleep", side_effect=tick), patch("time.monotonic", side_effect=lambda: now[0]),
                      patch("factory.services.dispatch_approval.executable", return_value="dispatch")):
                    self.assertEqual(groups.wait_group(desk, actor, 1, 120), ["dispatch relay " + second])
                self.assertEqual(desk.status.call_args_list, [call(batch) for batch in expected])


class DispatchFixture:
    """Keep just the selected command and its receipts across two runs of recovery."""

    client = "codex"
    route = "queue"

    def setUp(self):
        from factory.services import dispatch_line as line, dispatch_permission as permission
        from factory.services.pair_dispatch import CONTROL, Dispatch, roster, slot

        self.actor = itl.agent(self.client, "reader")
        self.batch, self.ref = key("approval"), key("delivery")
        self.selection = [("2-1", self.batch)]
        owner = pairing.session(self.actor)
        assigned = key("assigned")
        data = dict(seat="Birch-W", role="worker", team="Birch", round="autumn")
        assignment = dict(kind="PairAssigned", id=assigned, data=data, actor=self.actor)
        later = dict(assignment, id=key("later"), data=dict(data, round="winter"))
        seat = dict(route=self.route, delivery=self.ref)
        doc = dict(packet(["Birch-W"]), draft=key("draft"), author=ADVISOR, edited=False, expires=300,
                   recipients=[seat], group=dict(number=2, index=1, pages=[], windows={"Birch-W": 17}),
                   chat=dict(permission=key("permission"), at=100, until=200))
        doc["sections"][0]["after"] = dict(landed=["a" * 40])
        data = dict(batch=self.batch, owner=owner.split("/")[-1], route=self.route)
        command = dict(generation=1, selected=True, state="pending")
        event = dict(kind="DispatchDelivery", id=self.ref, item="dispatch/" + self.ref, data=data)
        row = dict(event=event, command=command, recorded=dict(at=100000))
        records = self.records = {self.ref: row, assigned: dict(event=assignment), later["id"]: dict(event=later)}
        self.values = {slot(doc["draft"]): (self.batch, 2), CONTROL: (None, 0),
                       permission.PERMISSION: (doc["chat"]["permission"], 1),
                       pairing.active("Birch-W"): (assigned, 1), "pairs/moving/Birch-W": (None, 0),
                       "pairs/owner/Birch-W": (owner, 1), owner: ("Birch-W", 1)}

        def answer(q):
            if "show" in q:
                return records[q["show"]]
            if "value" in q:
                name = q["value"]
                value, generation = self.values[name]
                return dict(name=name, value=value, generation=generation)
            self.assertEqual(q, {"status": {}})
            return dict(paused=False, generation=0)

        self.repeated = False

        def save(*changes, **kwargs):
            receipt, update = changes[-2]["record"], changes[-1]["answer"]
            self.assertEqual(update["from"], [command["state"]])
            self.assertEqual(update["command"], self.ref)
            command.update(state=update["state"], answer=update["answer"])
            records[receipt["id"]] = dict(event=receipt, recorded=dict(at=int(self.d.clock() * 1000)))
            return dict(repeated=self.repeated)

        def events(*, kind, owner, command_state, newest):
            return [row] if kind == event["kind"] and owner == seat["owner"] and command["state"] in command_state else []

        work = Mock()
        work.show.side_effect = records.get
        work.value.side_effect = lambda name: self.values.get(name, (None, 0))
        work.ask.side_effect = lambda *queries: dict(answers=[answer(q) for q in queries], head=key("head"))
        [(member, _, _)], _ = roster(work, ["Birch-W"])
        seat.update(member)
        data["manifest"] = key(doc)
        work.apply.side_effect = save
        work.events.side_effect = events
        self.d = Dispatch(work, Mock(), key("scope"), Mock(sender="Trial"), clock=lambda: 150)
        self.d.programs = Mock()
        self.d.programs.queue.return_value = True
        self.desk = Deliveries(self.d)
        snapshot = dict(answers=[], head=key("head"))
        sender = dict(name=ADVISOR)
        grant = dict(origin=sender, generation=1, start=100, until=200, control=0)
        self.enterContext(patch.object(Deliveries, "manifest", return_value=doc))
        self.enterContext(patch.object(line, "git", return_value=b"tip"))
        self.enterContext(patch.object(line, "sender", return_value=snapshot))
        self.enterContext(patch.object(line, "confirmation", return_value=""))
        self.enterContext(patch.object(permission, "permission", return_value=grant))
        self.enterContext(patch.object(permission, "origin", return_value=(sender, itl.agent("claude", "sender"), snapshot)))


class Recovery(DispatchFixture, unittest.TestCase):
    # guards: esc-9e464d8ee2c94e9eaf676c994e0c2548
    def test_repeat_preserves_each_receipt_when_availability_changes(self):
        from factory.services import dispatch_prompt as prompt, dispatch_approval as terminal
        from factory.services.pair_dispatch import CONTROL
        self.enterContext(patch.object(groups, "frozen", return_value=({}, [self.desk.manifest(self.batch)])))
        self.enterContext(patch.object(prompt, "check_sender"))
        self.enterContext(patch.object(terminal, "foreground"))
        display = self.enterContext(patch.object(terminal, "display"))
        groups.recover(self.desk, self.selection, chat_only=True)
        self.desk.read(self.ref, self.actor)
        for state in ("read", "acknowledged"):
            if state == "acknowledged":
                self.desk.read(self.ref, self.actor, acknowledge=True)
            writes = self.d.work.apply.call_count
            for reason, at, changes in [
                ("open", 150, {}),
                ("expired", 300, {}),
                ("paused", 150, {CONTROL: (True, 1)}),
                ("recipient changed", 150, {"pairs/owner/Birch-W": ("replacement", 2)}),
            ]:
                with self.subTest(state=state, reason=reason), patch.dict(self.values, changes):
                    self.d.clock = lambda at=at: at
                    self.assertEqual(self.desk.status(self.batch)[0]["availability"], reason)
                    chat = prompt.approve(self.d, "sender", "2-all", {})["reason"]
                    groups.approve(self.desk, "2-1")
                    for text in (chat, display.call_args.args[0]):
                        own = text.splitlines()[1]
                        self.assertIn("Birch-W", own)
                        self.assertIn(state, own)
                        if reason != "open":
                            self.assertIn(reason, own)
                        self.assertNotIn("new draft", own)
            self.assertEqual(self.d.work.apply.call_count, writes)
        self.d.programs.queue.assert_called_once()

        rows = [dict(name=name, state=state, route="paste", availability="expired")
                for name, state in [("Ash", "read"), ("Elm", "acknowledged"), ("Oak", "waiting")]]
        with patch.object(self.desk, "status", return_value=rows):
            self.assertEqual(groups.receipts(self.desk, self.selection, concise=True),
                             ["2-1 · Ash · read · message expired", "2-1 · Elm · acknowledged · message expired",
                              "2-1 · Oak · message expired"])
            rows[0]["availability"] = rows[1]["availability"] = "open"
            self.assertEqual(groups.receipts(self.desk, self.selection, concise=True),
                             ["2-1 · Oak · message expired", "2-1 · 3 windows · 1 read (Ash), 1 acknowledged (Elm)"])

    # guards: esc-956a18a252e248199be0319b0f048106
    def test_cancelled_selector_shows_receipts_without_recovering_the_batch(self):
        from factory.services import dispatch_prompt as prompt, dispatch_approval as terminal, dispatch_routes as routes
        from factory.services.pair_dispatch import slot
        groups.recover(self.desk, self.selection, chat_only=True)
        self.desk.read(self.ref, self.actor)
        doc = self.desk.manifest(self.batch)
        self.enterContext(patch.object(groups, "frozen", return_value=({}, [doc])))
        self.enterContext(patch.object(prompt, "check_sender"))
        self.enterContext(patch.object(terminal, "foreground"))
        display = self.enterContext(patch.object(terminal, "display"))
        offer = self.enterContext(patch.object(routes, "offer"))
        approval = dict(id=self.batch, kind="DispatchChatApproval", data=dict(draft=doc["draft"]))
        events = self.enterContext(patch.object(self.d.work, "events", return_value=[dict(event=approval)]))
        for state in ("read", "acknowledged"):
            if state == "acknowledged":
                self.desk.read(self.ref, self.actor, acknowledge=True)
            writes = self.d.work.apply.call_count
            with patch.dict(self.values, {slot(doc["draft"]): ("cancelled", 3)}):
                with self.assertRaisesRegex(Problem, "cancelled"):
                    self.desk.read(self.ref, self.actor)
                chat = prompt.approve(self.d, "sender", "2-all", {})["reason"]
                groups.approve(self.desk, "2-1")
                for text in (chat, display.call_args.args[0]):
                    self.assertIn(f"Birch-W · {state} · message was cancelled", text)
                    self.assertNotIn("Paste", text)
                self.assertEqual(self.d.work.apply.call_count, writes)
        self.assertEqual(events.call_args_list, [call(input=doc["draft"])] * 4)
        events.return_value = [dict(event=approval), dict(event=dict(approval, id=key("other")))]
        with patch.dict(self.values, {slot(doc["draft"]): ("cancelled", 3)}):
            self.assertEqual(prompt.approve(self.d, "sender", "2-1", {})["reason"],
                             "Nothing new to approve.\n2-1 · cancelled")
        events.return_value = []
        with patch.dict(self.values, {slot(doc["draft"]): ("cancelled", 2)}):
            self.assertEqual(prompt.approve(self.d, "sender", "2-1", {})["reason"],
                             "Nothing new to approve.\n2-1 · cancelled")
        offer.assert_not_called()
        self.d.programs.queue.assert_called_once()

    # guards: esc-76cfecdd8f6140caa8d9ce276c9fd6d1
    def test_reread_shows_the_original_acknowledgment_time(self):
        from factory.commands import dispatch
        from factory.services import dispatch_delivery, dispatch_installation
        self.enterContext(patch.object(dispatch_installation, "connect", return_value=self.d))
        self.enterContext(patch.object(dispatch_delivery, "recipient_actor", return_value=self.actor))
        first = dispatch.read(self.ref).lines[0]
        self.assertNotIn("acknowledged", first)
        self.assertEqual(dispatch.read(self.ref).lines, [first])
        self.d.clock = lambda: 171
        dispatch.ack(self.ref)
        self.d.clock = lambda: 250
        dispatch.ack(self.ref)
        result = dispatch.read(self.ref)
        [text] = result.lines
        self.assertEqual(result.data["text"], text)
        header, body = text.split("\n\n", 1)
        self.assertIn("Already acknowledged at 1970-01-01 00:02:51 UTC", header)
        self.assertIn("Check what is already done", header)
        self.assertIn("Do not repeat completed work", header)
        self.assertEqual(body, first.split("\n\n", 1)[1])
        self.assertEqual(self.desk.read(self.ref, self.actor), first)
        self.assertEqual(self.d.work.apply.call_count, 2)
        self.assertFalse(self.desk.inbox(self.actor))
        with self.assertRaisesRegex(Problem, "intended session"):
            self.desk.read(self.ref, itl.agent("codex", "another"), with_receipt=True)
        self.d.clock = lambda: 300
        with self.assertRaisesRegex(Problem, "expired"):
            dispatch.read(self.ref)

    # guards: esc-2222bbcefe0747b7926ad0aa833e0777
    def test_workspace_move_resumes_without_sender_action(self):
        from factory.services import dispatch_wait as watch
        from factory.services.dispatch_terminal import progress
        self.d.vault.folder = Path("trial/vault")
        marker = "pairs/moving/Birch-W"
        with patch.dict(self.values, {marker: ("temporary", 1)}):
            groups.recover(self.desk, self.selection)
            self.d.programs.queue.assert_not_called()
            with self.assertRaises(Problem):
                self.desk.ticket(self.ref, self.actor)
            rows = self.desk.status(self.batch)
            self.assertTrue(watch.needs_watch(rows))
            with patch.object(watch, "batches", return_value=[self.batch]):
                entries = watch.overview(self.desk, None)
            self.assertEqual(entries[0]["state"], "moving")
            for view in (groups.receipts(self.desk, self.selection), watch.display(self.d, entries), progress(rows)):
                with self.subTest(view=view[0]):
                    [moving] = [line for line in view if "moving" in line]
                    self.assertIn("automatically", moving)
                    self.assertIn("no action needed", moving)
                    self.assertNotIn("new draft", moving)
            for name, change in [("pairs/owner/Birch-W", ("replacement", 2)),
                                 (pairing.active("Birch-W"), (key("later"), 3))]:
                with self.subTest(name=name), patch.dict(self.values, {name: change}):
                    [changed] = groups.receipts(self.desk, self.selection, concise=True)
                    self.assertIn("recipient changed", changed)
                    self.assertIn("new draft", changed)
            doc = self.desk.manifest(self.batch)
            data = self.d.work.show(self.ref)["event"]["data"]
            with patch.dict(doc["sections"][0]), patch.dict(data):
                del doc["sections"][0]["after"]
                data["manifest"] = key(doc)
                self.assertEqual(self.desk.status(self.batch)[0]["availability"], "moving")
        for _ in range(2):
            groups.recover(self.desk, self.selection)
        self.d.programs.queue.assert_called_once()

    def test_move_after_an_attempt_preserves_the_client_result_or_paste(self):
        import tempfile
        from factory.services.dispatch_files import Vault
        self.d.vault = Vault(Path(self.enterContext(tempfile.TemporaryDirectory())).resolve())
        doc = self.desk.manifest(self.batch)
        seat = doc["recipients"][0]
        row = self.d.work.show(self.ref)
        del doc["sections"][0]["after"]
        for state, route, guidance in [("accepted", "queue", "accepted by client"),
                                       ("unknown", "queue", "Check the receipt"),
                                       ("offered", "paste", "Paste once in window 17")]:
            with self.subTest(state=state), patch.dict(row["command"]):
                seat["route"] = route
                row["event"]["data"].update(route=route, manifest=key(doc))
                self.assertIsNotNone(self.desk.begin(self.ref, route))
                self.desk.finish(self.ref, state)
                with patch.dict(self.values, {"pairs/moving/Birch-W": ("temporary", 1)}):
                    text = "\n".join(groups.receipts(self.desk, self.selection))
                    self.assertIn(guidance, text)
                    self.assertNotIn("no action needed", text)
                    groups.recover(self.desk, self.selection)
                    with self.assertRaises(Problem):
                        self.desk.ticket(self.ref, self.actor)
        self.d.programs.queue.assert_not_called()

    def test_retracted_landing_stops_collection_of_an_accepted_notice(self):
        from factory.services import dispatch_line as line
        groups.recover(self.desk, self.selection)
        self.assertEqual(self.desk.status(self.batch)[0]["state"], "accepted")

        def earlier(d, operation, *args, strict=False):
            return None if operation == "merge-base" else b"earlier"

        with patch.object(line, "git", side_effect=earlier):
            with self.assertRaisesRegex(Problem, "waiting for the landing"):
                self.desk.read(self.ref, self.actor)
            self.assertEqual(self.desk.status(self.batch)[0]["state"], "accepted")
            self.assertFalse(self.desk.inbox(self.actor))
        self.assertIn("Blue.", self.desk.read(self.ref, self.actor))
        # The line can also move during the lookup of the merge date on a reread.
        def retract(d, revisions):
            line.git.side_effect = earlier
            return "previously landed"

        with patch.object(line, "confirmation", side_effect=retract):
            with self.assertRaisesRegex(Problem, "waiting for the landing"):
                self.desk.read(self.ref, self.actor)
        self.d.programs.queue.assert_called_once()

    def test_closed_permission_blocks_even_a_stale_ready_row(self):
        from factory.services.dispatch_permission import PERMISSION
        ready = self.desk.status(self.batch)
        self.assertEqual(ready[0]["availability"], "open")
        self.values[PERMISSION] = (None, 2)
        self.assertEqual(self.desk.status(self.batch)[0]["availability"], "permission closed")
        with self.assertRaisesRegex(Problem, "permission"):
            self.desk.ticket(self.ref, self.actor)
        with patch.object(self.desk, "status", return_value=ready):
            groups.recover(self.desk, self.selection, chat_only=True)
        self.d.programs.queue.assert_not_called()
        self.d.work.apply.assert_not_called()

    # guards: esc-8717a24fca6c41b0b983c4108bc1b38a
    def test_recovery_collects_one_notice_through_the_inbox_after_chat_expiry(self):
        from factory.services.dispatch_permission import PERMISSION
        from factory.services.dispatch_delivery import Notice
        task = Mock()
        ready = self.desk.status(self.batch)
        groups.recover(self.desk, self.selection, chat_only=True)
        self.values[PERMISSION] = (None, 2)
        self.d.clock = lambda: 250  # After permission expiry, before the message deadline.
        [row] = self.desk.status(self.batch)
        self.assertEqual((row["state"], row["availability"]), ("accepted", "open"))
        self.assertIsNone(self.desk.begin(self.ref, "queue"))
        with self.assertRaisesRegex(Problem, "read this delivery first"):
            self.desk.read(self.ref, self.actor, acknowledge=True)
        with self.assertRaisesRegex(Problem, "intended session"):
            self.desk.read(self.ref, itl.agent("codex", "another"))
        for _ in range(2):
            desk = Deliveries(self.d)
            with patch.object(desk, "status", return_value=ready):
                groups.recover(desk, self.selection, chat_only=True)
            if self.ref in desk.inbox(self.actor):
                text = desk.read(self.ref, self.actor)
                desk.finish(self.ref, "accepted")  # A late client reply cannot undo a read.
                self.assertEqual(desk.status(self.batch)[0]["state"], "read")
                desk.read(self.ref, self.actor, acknowledge=True)
                task(text)
        task.assert_called_once()
        self.assertIn("Blue.", task.call_args.args[0])
        self.assertIn("Blue.", desk.read(self.ref, self.actor))  # A direct reread stays possible.
        desk.read(self.ref, self.actor, acknowledge=True)
        self.assertEqual(desk.status(self.batch)[0]["state"], "acknowledged")
        self.d.programs.queue.assert_called_once_with(self.d, self.actor, Notice("Birch-W", "queue", self.ref))
        self.assertEqual([c.args[-1]["answer"]["state"] for c in self.d.work.apply.call_args_list],
                         ["attempting", "accepted", "read", "completed"])
        self.d.clock = lambda: 300
        with self.assertRaisesRegex(Problem, "expired"):
            desk.read(self.ref, self.actor)

    def test_uncertain_queue_result_is_not_a_new_attempt(self):
        from factory.services.dispatch_routes import relay_offers
        self.d.programs.queue.side_effect = TimeoutError()
        groups.recover(self.desk, self.selection, chat_only=True)
        [row] = self.desk.status(self.batch)
        self.assertEqual(row["state"], "unknown")
        self.d.programs.ready.reset_mock()
        groups.recover(Deliveries(self.d), self.selection, chat_only=True)
        self.d.programs.ready.assert_not_called()
        self.d.programs.queue.assert_called_once()
        self.assertEqual(self.d.work.apply.call_count, 2)
        with (patch.object(self.desk, "status", return_value=[dict(row, route="relay")]),
              patch.object(self.desk, "ticket") as ticket):
            self.assertEqual(relay_offers(self.desk, itl.agent("claude", "sender"), self.batch), [])
            ticket.assert_not_called()

    def test_earlier_attempt_or_repeated_receipt_never_sends(self):
        marker = "dispatch/attempt/" + self.ref
        self.values[marker] = (True, 1)
        with self.assertRaisesRegex(Problem, "already attempted"):
            self.desk.begin(self.ref, "queue")
        self.d.work.apply.assert_not_called()
        del self.values[marker]
        self.repeated = True
        groups.recover(self.desk, self.selection, chat_only=True)
        self.d.work.apply.assert_called_once()
        self.d.programs.queue.assert_not_called()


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
