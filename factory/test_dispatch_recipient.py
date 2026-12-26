"""One made-up recipient, a temporary private vault and an in-process clock."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.python import itl_work as itl
from factory.base.problem import Problem
from factory.base.refs import key
from factory.commands import dispatch, pairs
from factory.services import dispatch_delivery as delivery, dispatch_line as line
from factory.services import dispatch_groups as groups, dispatch_wait as watch, dispatch_routes as routes
from factory.services import dispatch_recipient as recipient, dispatch_approval as terminal
from factory.services.dispatch_files import Vault
from factory.test_dispatch_groups import DispatchFixture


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
            with self.assertRaisesRegex(Problem, "already"):
                self.desk.inbox(self.actor, 28800)
            self.assertEqual(self.desk.inbox(self.actor), [self.ref])
            self.assertTrue(recipient.listening(self.d, self.owner))
        self.assertFalse(recipient.listening(self.d, self.owner))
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
        self.assertEqual(self.d.work.apply.call_count, 1)
        self.desk.read(self.ref, self.actor, acknowledge=True)
        self.timer.monotonic.side_effect = (0, 28800)
        self.assertEqual(wait(self.desk, self.actor, seconds=28800).data, [])
        self.assertFalse(recipient.listening(self.d, self.owner))

    def test_only_a_collectible_message_wakes_the_wait(self):
        def absent(d, op, *args):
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

    def test_brief_journal_failure_does_not_wake_the_window(self):
        events = self.d.work.events.side_effect

        def retry(**query):
            self.d.work.events.side_effect = events
            raise itl.Unrecorded("read timed out")

        self.d.work.events.side_effect = retry
        self.timer.sleep.side_effect = None
        self.assertEqual(self.desk.inbox(self.actor, 28800), [self.ref])
        self.timer.sleep.assert_called_once()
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

    def test_paste_returns_on_timeout_or_interruption_until_confirmation(self):
        self.desk.check_relay = Mock()
        with self.assertRaises(KeyboardInterrupt), recipient.waiting(self.d, self.actor):
            self.assertFalse(routes.offer(self.desk, self.batch, advisor=self.sender))
            self.assertEqual(self.desk.status(self.batch)[0]["state"], "offered")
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

        with recipient.waiting(self.d, self.actor):
            self.assertFalse(routes.offer(self.desk, self.batch))
            for lines in views():
                self.assertNotIn("Paste once", "\n".join(lines))
        for lines in views():
            self.assertIn("Paste once", "\n".join(lines))
        self.assertFalse(routes.offer(self.desk, self.batch))
