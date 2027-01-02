"""One made-up recipient, a temporary private vault and an in-process clock."""
import builtins
import fcntl
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.python import itl_work as itl
from factory import dispatch_bundle
from factory.base.problem import Problem
from factory.base.refs import key
from factory.commands import dispatch, pairs
from factory.services import dispatch_delivery as delivery, dispatch_line as line
from factory.services import dispatch_groups as groups, dispatch_wait as watch, dispatch_routes as routes
from factory.services import dispatch_recipient as recipient, dispatch_approval as terminal
from factory.services.dispatch_files import Vault
from factory.test_dispatch_groups import DispatchFixture


class Bundle(unittest.TestCase):
    # guards: esc-d0e707e0ef2a458dab24c03a54bd6715
    def test_wait_loads_all_dispatch_modules_before_handling_a_message(self):
        target = Path(self.enterContext(tempfile.TemporaryDirectory())) / "dispatch"
        dispatch_bundle.build(target)
        with zipfile.ZipFile(target) as archive:
            entry = archive.read("__main__.py")
            required = {name[:-3].replace("/", ".") for name in archive.namelist()
                        if name.endswith(".py") and not name.endswith(("__main__.py", "__init__.py"))}
        loaded = set()

        def main():
            self.assertEqual(required - loaded, set())
            return 0

        def observed(name, *args, **kwargs):
            loaded.add(name)
            if name == "factory.services.dispatch_entry":
                loaded.add("build.orchestration.pairs.dispatch_entry")    # the code behind this name, which the stand-in replaces
                return Mock(main=main)
            return __import__(name, *args, **kwargs)

        with patch.object(sys, "argv", [str(target), "wait", "--seconds", "28800"]), self.assertRaises(SystemExit) as end:
            exec(entry, {"__builtins__": dict(vars(builtins), __import__=observed)})
        self.assertEqual(end.exception.code, 0)


class Recipient(DispatchFixture, unittest.TestCase):
    client = "agy"
    route = "paste"

    def setUp(self):
        super().setUp()
        self.d.vault = Vault(Path(self.enterContext(tempfile.TemporaryDirectory())).resolve())
        self.doc = self.desk.manifest(self.batch)
        self.owner = self.doc["recipients"][0]["owner"]
        self.sender = itl.agent("claude", "sender")
        self.timer = self.enterContext(patch.object(delivery, "time"))
        self.timer.monotonic.return_value = 0
        self.timer.sleep.side_effect = AssertionError("unexpected sleep")

    def test_one_wait_in_this_conversation_only(self):
        with recipient.waiting(self.d, self.actor):
            self.assertTrue(recipient.listening(self.d, self.owner))
            self.assertFalse(recipient.listening(self.d, key("another")))
            with patch.object(recipient, "time"), self.assertRaisesRegex(Problem, "already"):
                self.desk.inbox(self.actor, 28800)
            self.assertEqual(self.desk.inbox(self.actor), [self.ref])
            self.assertTrue(recipient.listening(self.d, self.owner))
        self.assertFalse(recipient.listening(self.d, self.owner))
        # An overview reading the previous timestamp holds a short shared lock.
        with recipient.wait_path(self.d, self.owner).open("rb") as view, patch.object(recipient, "time") as timer:
            fcntl.flock(view, fcntl.LOCK_SH)
            timer.sleep.side_effect = lambda _: fcntl.flock(view, fcntl.LOCK_UN)
            with recipient.waiting(self.d, self.actor):
                self.assertTrue(recipient.listening(self.d, self.owner))
            timer.sleep.assert_called_once()
        with self.assertRaisesRegex(Problem, "registered"):
            self.desk.inbox(itl.agent("agy", "someone-else"), 28800)
        for seconds in (-1, True, 28801):
            with self.assertRaises(Problem):
                self.desk.inbox(self.actor, seconds)
        for client in ("claude", "codex"):
            with self.assertRaisesRegex(Problem, "300"):
                self.desk.inbox(itl.agent(client, "reader"), 301)

    def test_wait_returns_pending_and_read_but_not_confirmed(self):
        wait = dispatch.wait.__wrapped__
        self.assertEqual(wait(self.desk, self.actor, seconds=28800).data, [self.ref])
        self.d.work.apply.assert_not_called()
        self.desk.read(self.ref, self.actor)
        found = wait(self.desk, self.actor, seconds=28800)
        self.assertIn("read " + self.ref, "\n".join(found.lines))
        self.assertIn("ack " + self.ref, "\n".join(found.lines))
        self.assertIn("Stop on refusal", "\n".join(found.lines))
        self.assertIn("wait --seconds 28800", found.lines[-1])
        self.assertEqual(self.d.work.apply.call_count, 1)
        self.desk.read(self.ref, self.actor, acknowledge=True)
        self.timer.monotonic.side_effect = (0, 28800)
        expired = wait(self.desk, self.actor, seconds=28800)
        self.assertEqual(expired.data, [])
        self.assertIn("wait --seconds 28800", "\n".join(expired.lines))
        self.timer.monotonic.side_effect = (0, 30)
        self.assertNotIn("wait --seconds 28800", "\n".join(wait(self.desk, self.actor, seconds=30).lines))
        self.assertFalse(recipient.listening(self.d, self.owner))
        for client in ("codex", "claude"):
            actor = itl.agent(client, "another")
            self.timer.monotonic.side_effect = (0, 300, 0, 0)
            with patch.object(self.d.work, "events", return_value=[]) as events:
                self.desk.inbox(actor, 300)
                self.assertNotIn("read", events.call_args.kwargs["command_state"])
                self.desk.inbox(actor)
                self.assertIn("read", events.call_args.kwargs["command_state"])

    def test_only_a_collectible_message_wakes_the_wait(self):
        def absent(d, op, *args, strict=False):
            return None if op == "merge-base" else b"earlier"

        def land(seconds):
            self.assertTrue(recipient.listening(self.d, self.owner))
            self.assertGreater(seconds, 0)
            line.git.side_effect = None
        line.git.side_effect = absent
        self.timer.sleep.side_effect = land
        self.assertEqual(self.desk.inbox(self.actor, 28800), [self.ref])
        self.timer.sleep.assert_called_once()
        self.assertFalse(recipient.listening(self.d, self.owner))
        self.d.clock = lambda: 300
        self.timer.monotonic.side_effect = (0, 28800)
        self.assertEqual(self.desk.inbox(self.actor, 28800), [])
        self.d.work.apply.assert_not_called()

    def test_failed_wake_timestamp_cannot_hide_a_collectible_notice(self):
        for result in (OSError("disk full"), 0):
            with self.subTest(result=result), patch.object(recipient.os, "write", side_effect=[result]):
                self.assertEqual(self.desk.inbox(self.actor, 28800), [self.ref])
                self.assertFalse(recipient.collection(self.d, self.owner))
        self.d.work.apply.assert_not_called()

    def test_brief_journal_failure_does_not_wake_the_window(self):
        events = self.d.work.events.side_effect

        def retry(**query):
            if self.timer.sleep.call_count == 5:
                return []  # A successful quiet observation resets the failure budget.
            if self.timer.sleep.call_count == 11:
                return events(**query)
            if self.timer.sleep.call_count == 3:
                raise itl.Unavailable("journal temporarily unavailable")
            raise itl.Unrecorded("read timed out")

        self.d.work.events.side_effect = retry
        self.timer.sleep.side_effect = None
        self.assertEqual(self.desk.inbox(self.actor, 28800), [self.ref])
        backoff = [5, 10, 20, 40, 60]
        self.assertEqual([c.args[0] for c in self.timer.sleep.call_args_list], [*backoff, 5, *backoff])
        self.assertFalse(recipient.listening(self.d, self.owner))

    def test_only_antigravity_gets_the_background_reminder_after_ack_and_close(self):
        self.desk.read(self.ref, self.actor)
        answers = []
        for client in ("agy", "codex", "claude"):
            room = Mock(actor=itl.agent(client, "reader"))
            room.close.return_value = "Birch-W"
            answers.append(pairs.close.__wrapped__(room))
            with patch.object(self.desk, "read", return_value="Acknowledged"):
                answers.append(dispatch.ack.__wrapped__(self.desk, room.actor, self.ref))
        for pos, answer in enumerate(answers):
            self.assertEqual("wait --seconds 28800" in "\n".join(answer.lines), pos < 2)

    def overview(self):
        with patch.object(watch, "batches", return_value=[self.batch]):
            return watch.overview(self.desk, self.sender)

    def drain(self):
        by = dict(name=self.doc["author"])
        self.d.proposal = Mock(return_value=dict(origin=by))
        with patch.object(watch, "advisor", return_value=by), patch.object(watch, "undecided", return_value=False):
            return watch.drain(self.desk, self.sender, [self.batch])

    # guards: esc-addf3860e3b841f3baf8cd293f1ec02e
    def test_delivered_id_defers_only_the_automatic_paste_for_five_minutes(self):
        self.desk.check_relay = Mock()
        # Keep the grant and message valid beyond the collection interval.
        del self.doc["chat"]
        self.doc["expires"] = 700
        self.d.work.show(self.ref)["event"]["data"]["manifest"] = key(self.doc)
        self.assertEqual(self.desk.inbox(self.actor, 28800), [self.ref])
        notice = delivery.Notice("Birch-W", "paste", self.ref).line
        for at in (150, 449):
            self.d.clock = lambda at=at: at
            self.assertEqual(self.drain(), ([], [], True))
            [entry] = self.overview()
            self.assertIn("collecting", entry["state"])
            self.assertIn(notice, entry["paste"][0])
            self.assertNotIn("paste", "\n".join(groups.receipts(self.desk, self.selection)).lower())
        self.d.work.apply.assert_not_called()
        self.d.clock = lambda: 450
        lines, issues, more = self.drain()
        self.assertIn(notice, lines[0])
        self.assertEqual((issues, more), ([], False))
        self.assertEqual(self.drain(), ([], [], False))

    # guards: esc-bdd685d5f99e42749a6c3dbcbb4a6abe
    def test_interrupted_wait_keeps_the_advisors_only_automatic_fallback(self):
        self.desk.check_relay = Mock()
        with recipient.waiting(self.d, self.actor):
            self.assertEqual(self.drain(), ([], [], True))
            self.d.work.apply.assert_not_called()
            self.assertEqual(self.overview()[0]["paste"], [])
        lines, issues, more = self.drain()
        self.assertEqual(len(lines), 1)
        self.assertIn(self.ref, lines[0])
        self.assertEqual((issues, more), ([], False))
        self.assertEqual(self.drain(), ([], [], False))
        self.assertEqual(self.d.work.apply.call_count, 2)

    def test_another_notice_in_the_same_window_gets_time_to_be_collected(self):
        self.assertEqual(self.desk.inbox(self.actor, 28800), [self.ref])
        self.d.clock = lambda: 153
        second = key("second")
        self.doc["recipients"][0]["delivery"] = second
        first = self.records[self.ref]
        data = dict(first["event"]["data"], manifest=key(self.doc))
        event = dict(first["event"], id=second, data=data, item="dispatch/" + second)
        self.records[second] = dict(first, event=event, command=dict(first["command"]))
        [row] = self.desk.status(self.batch)
        self.assertEqual(row["delivery"], second)
        self.assertTrue(row["collecting"])
        self.assertFalse(recipient.collection(self.d, key("another")))
        with recipient.waiting(self.d, self.actor):
            self.assertTrue(recipient.listening(self.d, self.owner))
        self.assertFalse(recipient.collection(self.d, self.owner))

    def test_ordinary_chat_waits_for_the_same_recipient_then_stops_on_a_read(self):
        del self.doc["sections"][0]["after"]
        self.d.work.show(self.ref)["event"]["data"]["manifest"] = key(self.doc)
        self.assertEqual(self.desk.inbox(self.actor, 28800), [self.ref])
        self.assertEqual(routes.offer(self.desk, self.batch), [])
        rows = self.desk.status(self.batch)
        self.assertTrue(watch.needs_watch(rows))
        self.assertIn("collecting", "\n".join(groups.receipts(self.desk, self.selection)))
        self.assertNotIn("Paste", "\n".join(terminal.summary(self.d, self.batch, rows)))
        with patch.object(line, "sender", side_effect=Problem("different advisor")) as check:
            self.assertFalse(self.overview()[0]["paste"])
            check.assert_called_once_with(self.d, self.doc, self.sender)
        self.desk.read(self.ref, self.actor)
        self.assertFalse(watch.needs_watch(self.desk.status(self.batch)))
        self.assertEqual(self.drain(), ([], [], False))

    def test_paste_returns_on_timeout_or_interruption_until_confirmation(self):
        self.desk.check_relay = Mock()
        with self.assertRaises(KeyboardInterrupt), recipient.waiting(self.d, self.actor):
            self.assertFalse(routes.offer(self.desk, self.batch, advisor=self.sender))
            self.assertEqual(self.desk.status(self.batch)[0]["state"], "waiting")
            self.assertEqual(self.overview()[0]["paste"], [])
            self.assertNotIn("paste", "\n".join(groups.receipts(self.desk, self.selection)).lower())
            raise KeyboardInterrupt()
        notice = delivery.Notice("Birch-W", "paste", self.ref).line
        self.assertIn(notice, self.overview()[0]["paste"][0])
        self.desk.read(self.ref, self.actor)
        self.assertIn(notice, self.overview()[0]["paste"][0])
        with recipient.waiting(self.d, self.actor):
            self.assertFalse(self.overview()[0]["paste"])
        self.desk.check_relay.side_effect = Problem("different advisor")
        self.assertFalse(self.overview()[0]["paste"])
        self.desk.check_relay.side_effect = None
        self.desk.read(self.ref, self.actor, acknowledge=True)
        self.assertEqual(self.overview(), [])

    def test_an_ordinary_offer_has_no_paste_in_either_approval_during_a_wait(self):
        del self.doc["sections"][0]["after"]
        self.d.work.show(self.ref)["event"]["data"]["manifest"] = key(self.doc)

        def views():
            return [groups.receipts(self.desk, self.selection),
                    terminal.summary(self.d, self.batch, self.desk.status(self.batch))]

        stale = self.desk.status(self.batch)
        with recipient.waiting(self.d, self.actor):
            with patch.object(self.desk, "status", return_value=stale):
                self.assertFalse(routes.offer(self.desk, self.batch))
            self.assertFalse(routes.offer(self.desk, self.batch))
            for lines in views():
                self.assertNotIn("Paste once", "\n".join(lines))
        self.assertIn("Paste for Birch-W", routes.offer(self.desk, self.batch)[0])
        for lines in views():
            self.assertIn("Paste once", "\n".join(lines))
        self.assertFalse(routes.offer(self.desk, self.batch))
