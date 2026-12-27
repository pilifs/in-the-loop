"""Real Work in disposable homes, with invented requests and a fixed fixture service."""
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.python import itl_work as itl
from factory.base.refs import key
from cost_tier import cost
from factory.services import pair_briefing_journal as journal
from factory.services.pair_briefing_journal import ACTOR, CONSUMER, SLOT, Journal


UID, OTHER, MANIFEST, RESULT = map(key, ("tiles", "paint", "frozen", "result"))
ATTEMPT = key("first")[:32]


class Queue(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))

        def local(args, **options):
            self.assertEqual(args[1], "work")
            self.assertIn(args[2], ("init", "kinds", "apply", "ask", "show", "value", "list"))
            self.assertEqual(options["cwd"], self.home / "briefing-work/repository")
            self.assertEqual(options["env"]["ITL_HOOKS"], "off")
            return subprocess.run(args, **options)

        self.enterContext(patch.object(journal, "subprocess", run=local, TimeoutExpired=subprocess.TimeoutExpired))
        self.queue = Journal(self.home)
        self.deadline = time.time_ns() // 1_000_000 + 300_000

    @cost("tool")
    def test_a_lost_reply_repeats_the_same_request_and_recovery_precedes_busy(self):
        work = self.queue.work
        send = work.send
        sent = []

        def lose_first(request):
            sent.append(request)
            reply = send(request)
            if len(sent) == 1:
                raise itl.Unrecorded("reply lost", request)
            return reply

        with patch.object(work, "send", lose_first):
            self.queue.accept(UID, MANIFEST, self.deadline)
        self.assertEqual(len(sent), 2)
        self.assertEqual(sent[0], sent[1])
        self.assertRaises(itl.Refused, self.queue.accept, OTHER, MANIFEST, self.deadline)
        self.assertRaises(itl.Conflict, self.queue.accept, UID, RESULT, self.deadline)
        self.assertEqual(work.value(SLOT), (UID, 1))
        again = Journal(self.home)
        self.assertRaises(itl.Refused, again.claim, UID, ATTEMPT)
        self.assertTrue(again.accepted(UID, MANIFEST, self.deadline))
        self.assertTrue(again.claim(UID, ATTEMPT))
        self.assertTrue(again.claim(UID, ATTEMPT))
        self.assertFalse(again.claim(UID, key("other")[:32]))
        self.assertTrue(again.renew(UID, ATTEMPT))
        self.assertTrue(again.finish(UID, ATTEMPT, "published", RESULT))
        again.accept(OTHER, MANIFEST, self.deadline)
        again.accept(UID, MANIFEST, self.deadline)
        self.assertTrue(again.finish(UID, ATTEMPT, "published", RESULT))
        self.assertRaises(itl.Conflict, again.finish, UID, ATTEMPT, "partial", RESULT)
        self.assertEqual(work.value(SLOT), (OTHER, 3))
        self.assertEqual(len(list(work.events(kind="BriefingRequested"))), 2)
        self.assertEqual(len(list(work.events(kind="BriefingAnswered"))), 1)

    @cost("tool")
    def test_only_owned_work_can_finish_and_failure_releases_a_lost_or_absent_lease(self):
        q = self.queue
        for i, mode in enumerate(("queued", "lost", "active")):
            uid = key(mode)
            q.accept(uid, MANIFEST, self.deadline)
            if mode != "queued":
                self.assertTrue(q.claim(uid, ATTEMPT))
                self.assertFalse(q.finish(uid, key("wrong")[:32], "partial", RESULT))
            if mode == "lost":
                q.work.apply(itl.retry(CONSUMER, uid, leased=True))
                self.assertFalse(q.claim(uid, ATTEMPT))
                self.assertFalse(q.renew(uid, ATTEMPT))
                self.assertFalse(q.finish(uid, ATTEMPT, "published", RESULT))
            if mode == "active":
                with patch("factory.services.pair_briefing_journal.time.time_ns", return_value=self.deadline * 1_000_000):
                    self.assertFalse(q.renew(uid, ATTEMPT))
                    self.assertFalse(q.finish(uid, ATTEMPT, "published", RESULT))
            self.assertFalse(q.completed(uid, "failed", RESULT))
            self.assertTrue(q.finish(uid, None, "failed", RESULT))
            self.assertTrue(q.completed(uid, "failed", RESULT))
            self.assertEqual(q.work.value(SLOT), (None, 2*i+2))
            self.assertEqual(q.work.show(uid)["consumers"][0]["state"], "done")

    @cost("tool")
    def test_actor_alone_cannot_recover_a_command_or_release_a_replaced_slot(self):
        q = self.queue
        request = dict(manifest=RESULT, request=itl.there("briefing-fixture", OTHER), deadline=self.deadline, slot=1)
        q.work.apply(itl.issue(OTHER, "BriefingRequested", 1, "briefing/" + OTHER, request, actor=ACTOR,
                              inputs=[], consumers=[CONSUMER]), id="accept/" + OTHER)
        self.assertRaises(itl.Conflict, q.accepted, OTHER, MANIFEST, self.deadline)
        self.assertRaises(itl.Refused, q.claim, OTHER, ATTEMPT)
        q.accept(UID, MANIFEST, self.deadline)
        self.assertTrue(q.claim(UID, ATTEMPT))
        q.work.apply(itl.put(SLOT, OTHER, 1))
        self.assertRaises(itl.Refused, q.claim, UID, ATTEMPT)
        self.assertRaises(itl.Refused, q.finish, UID, ATTEMPT, "published", RESULT)
        self.assertEqual(q.work.value(SLOT), (OTHER, 2))
        self.assertIsNone(q.work.show("answer/" + UID))
        self.assertEqual(q.work.show(OTHER)["consumers"][0]["state"], "pending")


if __name__ == "__main__":
    unittest.main()
