"""One fictional operator, a clock, a real private projection and a deterministic journal stand-in."""
import ast
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, suppress
from dataclasses import replace
from functools import cache, partial
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from threading import Barrier, Event
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import ROOT
from factory.contracts.pairs_briefing_v1 import check as wire
from factory.operational import database
from build.observability.test_pairs_store import no_disk
from factory.rules.pair_briefing_script import review
from factory.services import pair_briefing_rehearsal as rehearsal, pair_briefing_store as store
from factory.services.pair_briefing_requests import AuthError, Broker, Policy
from factory.services.pair_briefing_source import NAME, TTL, Source, _item, _record, _slot

ORIGIN = "http://127.0.0.1:34561"


class Crash(BaseException):
    pass


def interrupt(obj, name, *, before=False):
    original = getattr(obj, name)

    def stop(*args, **kwargs):
        if not before:
            original(*args, **kwargs)
        raise Crash

    return patch.object(obj, name, stop)


class Work:
    """Only the interface. Separate integration tests exercise ITL's own transactions."""
    def __init__(self):
        self.orders, self.done, self.lease = {}, {}, {}
        self.claims = 0

    def accepted(self, uid, manifest, deadline):
        return self.orders.get(uid) == (manifest, deadline)

    def known(self, uid):
        return uid in self.orders

    def outstanding(self):
        return next(iter(self.orders.keys() - self.done.keys()), None)

    def abandon(self, uid):
        assert uid == self.outstanding()
        self.done[uid] = "failed", None

    def accept(self, uid, manifest, deadline):
        assert not (self.orders.keys() - self.done.keys())
        self.orders[uid] = manifest, deadline

    def claim(self, uid, attempt):
        if uid not in self.lease:
            self.claims += 1
            self.lease[uid] = attempt
        return self.renew(uid, attempt)

    def renew(self, uid, attempt):
        return self.lease.get(uid) == attempt

    def finish(self, uid, attempt, outcome, digest, *, published=None):
        if uid in self.done:
            assert self.done[uid] == (outcome, digest)
        elif outcome in ("published", "partial") and not self.renew(uid, attempt):
            if not published or not published():
                return False
        self.done[uid] = outcome, digest
        return True


class Rotation(unittest.TestCase):
    # guards: esc-6cc9643bf5f7474aa466def2ba68b344
    def test_tick_finishes_interrupted_replay_without_reopening_a_hold(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="briefing-")))
        self.enterContext(patch.dict(os.environ, HOME=str(home)))
        self.enterContext(patch.object(os, "fsync"))
        source = Source(home)
        epoch = 0

        def write(*, rebuild=False):
            nonlocal epoch
            epoch += int(rebuild)

        self.enterContext(patch.object(source, "read", side_effect=lambda: dict(scope="tiles", epoch=epoch)))
        self.enterContext(patch.object(source, "_write", write))
        app = Broker(home, source, Work(), Policy("script"))
        self.addCleanup(app.close)
        for action in (("rebuild",), ("revoke",), ("access", "withheld")):
            for failure in ("ledger", "projection"):
                with self.subTest(action=action, failure=failure):
                    before = epoch
                    fault = (patch("factory.services.pair_briefing_requests.replace_file", side_effect=OSError)
                             if failure == "ledger" else patch.object(source, "_write", side_effect=OSError))
                    with fault, self.assertRaises(OSError):
                        app.control(*action)
                    self.assertRaises(AuthError, app.issue)
                    app.tick()
                    self.assertGreater(epoch, before)
                    if action[0] == "access":
                        self.assertRaises(AuthError, app.issue)
                        app.control("access", "open")
                    self.assertTrue(app.issue())
                    app.tick()
                    self.assertEqual(epoch, before + 1)


class Reviews(unittest.TestCase):
    """Over 0.2 s the quick run leaves a test out, and nothing guards the one review per click in a normal commit.
    So the waits for the disk are off, the contract judges the same bytes at the same time only once, and the first scene
    is built once and put back for each test. The store is bound to its path, so all of them use the same one."""

    @classmethod
    def setUpClass(cls):
        cls.base = Path(cls.enterClassContext(tempfile.TemporaryDirectory()))

    def setUp(self):
        no_disk(self)
        check, passed = wire.validate, set()

        def validate(kind, raw, **at):
            question = (kind, raw, *sorted(at.items()))
            if question not in passed:
                check(kind, raw, **at)
                passed.add(question)
            return wire.parse(raw)

        self.enterContext(patch.object(wire, "validate", validate))
        for question in ("_private_group", "_local"):  # of the folders above, which stay as they are
            self.enterContext(patch.object(database, question, cache(getattr(database, question))))
        self.home, scene = self.base / "briefing-home", self.base / "scene"
        self.enterContext(patch.dict(os.environ, HOME=str(self.home)))
        self.now = 1900000000000
        if scene.exists():
            shutil.copytree(scene, self.home)
        else:
            self.home.mkdir(mode=0o700)
            Source(self.home, clock=lambda: self.now).create()
            shutil.copytree(self.home, scene)
        self.addCleanup(shutil.rmtree, self.home)
        self.source = Source(self.home, clock=lambda: self.now)
        self.policy = Policy("first")
        self.work = Work()
        self.restart()
        self.start = self.read()
        self.subjects = [s["id"] for s in self.start["subjects"] if s["type"] == "pair"]

    def restart(self):
        if hasattr(self, "broker"):
            self.broker.close()
        self.broker = Broker(self.home, self.source, self.work, self.policy, clock=lambda: self.now)
        self.addCleanup(self.broker.close)
        self.token = self.pair()

    def pair(self, read_only=False):
        proof = self.broker.issue(read_only)
        status, raw = self.broker.handle("POST", wire.PATH+"/session", wire.encode(dict(proof=proof)), origin=ORIGIN)
        self.assertEqual(status, 200)
        return wire.validate("session", raw, status=200, now=self.now)["session"]

    def call(self, method, suffix, data=None, *, token=None, status=200):
        response = self.broker.handle(method, wire.PATH+suffix, wire.encode(data) if data else b"",
                                      authorization=token or self.token, origin=None if method == "GET" else ORIGIN)
        if status is None:
            self.assertIsNone(response)
            return
        code, raw = response
        self.assertEqual(code, status)
        return wire.body(method, wire.PATH+suffix, raw, status=code, now=self.now)

    def read(self, **kwargs):
        return self.call("GET", "", **kwargs)

    def intent(self, number=1, *, all_pairs=False):
        return dict(schema="pairs.refresh/1", scope=self.start["scope"], epoch=self.start["epoch"],
                    selectionRevision=self.start["selectionRevision"], requestId=f"{number:032x}",
                    mode="all" if all_pairs else "selected", targets=[] if all_pairs else self.subjects[:1])

    def submit(self, intent, status=202, **kwargs):
        return self.call("POST", "/refreshes", intent, status=status, **kwargs)

    def receipts(self, **kwargs):
        return self.call("GET", "/refreshes", **kwargs)["requests"]

    def complete(self, task):
        def this_request():
            return next(r for r in self.receipts() if r["requestId"] == request_id)

        request_id = self.broker._active()["intent"]["requestId"]
        self.assertTrue(self.broker.submit(task, review(task.packet)))
        self.assertEqual(this_request()["state"], "publishing")
        self.broker.tick()
        return this_request()

    def test_lost_answer_two_tabs_logout_and_restart_have_one_effect(self):
        original = self.intent()
        second = self.pair()
        self.broker.control("lose")
        self.submit(original, status=None)
        queued, = self.receipts(token=second)
        self.assertEqual(self.submit(original), queued)
        self.assertEqual(self.submit(self.intent(2), 409)["code"], "busy")
        self.assertEqual(self.submit(self.intent(all_pairs=True), 409)["code"], "conflict")
        self.call("DELETE", "/session", status=204)
        self.read(status=401)
        self.restart()
        self.read(token=second, status=401)
        self.assertEqual(self.submit(original), queued)
        self.assertIsNone(self.broker.take("other"))
        task = self.broker.take("first")
        self.assertIsNone(self.broker.take("first"))
        self.assertFalse(self.broker.submit(replace(task, attempt="wrong"), review(task.packet)))
        self.assertEqual(self.complete(task)["state"], "published")
        self.assertFalse(self.broker.submit(task, review(task.packet)))
        self.restart()
        self.assertEqual(self.submit(original, 200)["state"], "published")
        self.assertEqual((len(self.work.orders), self.work.claims, len(self.work.done)), (1, 1, 1))

    def test_a_selected_review_never_clears_a_linked_warning_or_changes_a_group(self):
        self.now += 1
        self.broker.control("report", self.subjects[0])
        initial = self.read()
        self.assertEqual([s["freshness"] for s in initial["subjects"][:2]], ["changed"]*2)
        self.submit(self.intent())
        self.now += 1
        task = self.broker.take("first")
        self.assertEqual([s["id"] for s in wire.parse(task.packet)["subjects"]], self.subjects[:1])
        before = self.read()
        self.assertTrue(self.broker.submit(task, review(task.packet)))
        self.assertEqual(self.read(), before)
        self.broker.tick()
        self.assertEqual(self.receipts()[0]["state"], "published")
        after = self.read()
        wire.follows(initial, after)
        self.assertEqual(after["subjects"][0]["freshness"], "current")
        self.assertEqual(after["subjects"][1:], initial["subjects"][1:])
        self.assertEqual(after["items"], initial["items"])
        self.assertEqual(self.submit(self.intent(2, all_pairs=True))["targets"],
                         sorted(s["id"] for s in initial["subjects"]))
        task = self.broker.take("first")
        items = wire.parse(task.packet)["items"]
        self.assertEqual(len(items), 2)
        self.assertTrue(all(i["body"] and "group" not in i for i in items))
        self.complete(task)
        refreshed = self.read()
        self.assertTrue(all(r["freshness"] == "current" for r in [*refreshed["subjects"], *refreshed["items"]]))
        self.assertEqual([i["group"] for i in refreshed["items"]], [i["group"] for i in initial["items"]])

    def test_an_arrival_during_the_review_is_changed_again(self):
        self.submit(self.intent())
        self.broker.control("report", self.subjects[0])  # picked up at claim time
        first = self.broker.take("first")
        self.assertEqual(wire.parse(first.packet)["subjects"][0]["freshness"], "changed")
        self.broker.control("report", self.subjects[0])  # same time, distinct occurrence
        response = self.complete(first)
        self.assertEqual((response["state"], response["results"][0]["outcome"]), ("partial", "changed-again"))
        self.assertEqual(self.read()["subjects"][0]["freshness"], "changed")

    def test_an_arrival_after_the_answer_is_changed_again(self):
        self.submit(self.intent())
        task = self.broker.take("first")
        self.assertTrue(self.broker.submit(task, review(task.packet)))
        self.broker.control("report", self.subjects[0])
        self.broker.tick()
        self.assertEqual(self.receipts()[0]["results"][0]["outcome"], "changed-again")

    def test_a_replaced_owner_gets_neither_words_nor_credit(self):
        self.submit(self.intent())
        task = self.broker.take("first")
        self.broker.control("replace", self.subjects[0])
        self.assertEqual(self.complete(task)["state"], "superseded")
        after = self.read()
        wire.follows(self.start, after)
        self.assertIsNone(after["subjects"][0]["summary"])
        self.assertEqual(self.submit(self.intent(2), 409)["code"], "selection-changed")

    def test_mixed_result_keeps_its_complete_historical_target_set(self):
        result = self.submit(self.intent(all_pairs=True))
        task = self.broker.take("first")
        self.broker.control("replace", self.subjects[0])
        self.broker.control("report", self.subjects[2])
        finished = self.complete(task)
        self.assertEqual(finished["state"], "partial")
        self.assertEqual(result["targets"], [r["id"] for r in finished["results"]])
        self.assertEqual({r["outcome"] for r in finished["results"]}, {"superseded", "changed-again", "unchanged"})

    def test_only_the_correct_capability_and_epoch_can_see_status_or_submit(self):
        ro = self.pair(True)
        view = self.read(token=ro)
        self.assertFalse(view["canRefresh"])
        self.assertNotEqual(view["epoch"], self.start["epoch"])
        self.submit(self.intent(), 403, token=ro)
        self.submit(self.intent())
        self.assertEqual(self.receipts(token=ro), [])
        self.broker.control("revoke")
        self.read(status=401)
        self.read(status=401, token=ro)
        self.token = self.pair()
        self.assertEqual(self.receipts(), [])
        self.assertNotEqual(self.read()["epoch"], self.start["epoch"])
        self.submit(self.intent(), 409)
        self.assertEqual(len(self.work.done), 1)

    def test_a_pause_or_an_absent_advisor_refuses_and_frees_the_slot(self):
        self.broker.control("advisor", "offline")
        self.assertEqual(self.submit(self.intent(), 503)["code"], "offline")
        self.broker.control("advisor", "ready")
        self.submit(self.intent())
        task = self.broker.take("first")
        self.broker.control("advisor", "paused")
        self.assertFalse(self.broker.submit(task, review(task.packet)))
        self.assertEqual(self.receipts()[0]["state"], "cancelled")
        self.assertEqual(self.submit(self.intent(2), 503)["code"], "paused")
        self.broker.control("advisor", "ready")
        self.submit(self.intent(2))

    def test_a_lost_worker_an_expiry_or_a_withdrawal_frees_the_slot(self):
        self.submit(self.intent())
        task = self.broker.take("first")
        self.now += 60_001
        self.source.ingest()
        self.broker.tick()
        self.assertFalse(self.broker.submit(task, review(task.packet)))
        self.assertEqual(self.receipts()[0]["state"], "failed")
        self.submit(self.intent(2))
        self.now += self.policy.lifetime_ms
        self.broker.tick()
        self.source.ingest()
        self.assertEqual(self.receipts()[0]["state"], "expired")
        self.submit(self.intent(3))
        self.broker.control("access", "withheld")
        self.read(status=403)
        self.assertEqual(len(self.work.done), 3)

    def test_invalid_result_or_lost_lease_cannot_author_a_review(self):
        self.submit(self.intent())
        task = self.broker.take("first")
        answer = wire.parse(review(task.packet))
        answer["subjects"][0]["command"] = "Example"
        self.assertFalse(self.broker.submit(task, wire.encode(answer)))
        self.assertEqual(self.read()["subjects"], self.start["subjects"])
        self.now += 1
        self.submit(self.intent(2))
        task = self.broker.take("first")
        self.work.lease.clear()
        self.assertFalse(self.broker.submit(task, review(task.packet)))
        self.assertEqual(self.receipts()[0]["state"], "failed")
        self.assertEqual(self.read()["subjects"], self.start["subjects"])

    def test_double_click_and_distinct_operator_budget_survive_repairing(self):
        self.broker.policy = replace(self.policy, starts_per_minute=1)
        both = Barrier(2)

        def click(token):
            both.wait(timeout=1)
            return self.submit(self.intent(), token=token)

        with ThreadPoolExecutor(max_workers=2) as tabs:
            a, b = tabs.map(click, [self.token, self.pair()])
        self.assertEqual(a, b)
        self.complete(self.broker.take("first"))
        self.assertEqual(self.submit(self.intent(2), 429, token=self.pair())["code"], "limited")
        self.assertEqual(self.submit(self.intent(), 200)["state"], "published")
        self.assertEqual((len(self.work.orders), self.work.claims), (1, 1))

    def test_an_uncertain_save_or_claim_never_spends_another_review(self):
        with patch("factory.services.pair_briefing_requests.replace_file", side_effect=OSError):
            self.submit(self.intent(), 503)
            self.assertRaises(OSError, self.broker.tick)
            self.assertFalse(self.work.orders)
        self.restart()
        with interrupt(self.work, "accept"), self.assertRaises(Crash):
            self.submit(self.intent())
        self.restart()
        self.broker.tick()
        with interrupt(self.work, "claim"), self.assertRaises(Crash):
            self.broker.take("first")
        self.restart()
        lost = self.broker.take("first")
        self.restart()
        self.broker.tick()
        self.assertFalse(self.broker.submit(lost, review(lost.packet)))
        self.assertEqual(self.submit(self.intent(), 200)["state"], "failed")
        self.assertEqual((len(self.work.orders), self.work.claims, len(self.work.done)), (1, 1, 1))

    def test_an_uncertain_end_never_spends_another_review(self):
        self.submit(self.intent())
        task = self.broker.take("first")
        self.assertTrue(self.broker.submit(task, review(task.packet)))
        self.restart()
        with interrupt(self.work, "finish"), self.assertRaises(Crash):
            self.broker.tick()
        self.restart()
        self.broker.tick()
        self.assertEqual(self.submit(self.intent(), 200)["state"], "published")
        self.assertEqual((len(self.work.orders), self.work.claims, len(self.work.done)), (1, 1, 1))

    def interrupted(self, outcome, *, later, committed=False):
        self.now += 1
        self.broker.control("report", self.subjects[0])
        self.submit(self.intent())
        task = self.broker.take("first")
        self.assertTrue(self.broker.submit(task, review(task.packet)))
        with interrupt(self.source, "publish", before=not committed), self.assertRaises(Crash):
            self.broker.tick()
        self.restart()
        if committed:
            self.work.lease.clear()
            self.now += self.policy.lifetime_ms
            self.source.ingest()
        self.broker.control("report", self.subjects[later])
        self.broker.tick()
        self.assertEqual(self.submit(self.intent(), 200)["state"], outcome)
        self.assertEqual(self.read()["subjects"][0]["freshness"], "current" if later else "changed")
        self.assertIsNone(self.broker._active())
        self.assertEqual(self.work.claims, 1)

    def test_an_interrupted_plan_notices_a_later_report(self):
        self.interrupted("partial", later=0)

    def test_an_interrupted_plan_goes_on_beside_other_news(self):
        self.interrupted("published", later=1)

    def test_a_committed_input_survives_a_lost_lease(self):
        self.interrupted("published", later=0, committed=True)

    def test_deadline_inside_publication_and_replaced_interpreter_do_not_win(self):
        self.broker.control("report", self.subjects[0])
        self.submit(self.intent())
        task = self.broker.take("first")
        self.assertTrue(self.broker.submit(task, review(task.packet)))
        publish = self.source.publish

        def delayed(plan, guard):
            self.now += self.policy.lifetime_ms
            return publish(plan, guard)

        with patch.object(self.source, "publish", delayed):
            self.broker.tick()
        self.source.ingest()
        self.assertEqual(self.receipts()[0]["state"], "expired")
        self.assertEqual(self.read()["subjects"][0]["freshness"], "changed")
        self.submit(self.intent(2))
        self.policy = replace(self.policy, interpreter="replacement")
        self.restart()
        self.assertIsNone(self.broker._active())
        self.assertIsNone(self.broker.take("replacement"))
        self.assertNotEqual(self.read()["selectionRevision"], self.start["selectionRevision"])
        self.assertEqual(self.receipts(), [])
        self.assertEqual(len(self.work.done), 2)

    def test_only_an_explicit_confirmation_counts(self):
        self.now += 1
        self.broker.control("report", self.subjects[0])
        self.submit(self.intent(all_pairs=True))
        task = self.broker.take("first")
        response = wire.parse(review(task.packet))
        first = wire.index(response["subjects"])[self.subjects[0]]
        first["outcome"] = "unchanged"
        del first["summary"]
        response["items"] = []
        self.assertTrue(self.broker.submit(task, wire.encode(response)))
        self.broker.tick()
        after = self.read()
        self.assertEqual(after["subjects"][0]["summary"], self.start["subjects"][0]["summary"])
        self.assertEqual(after["items"][0]["freshness"], "changed")
        self.assertEqual(after["items"][0]["reviewedAtMs"], self.start["items"][0]["reviewedAtMs"])

    def test_words_that_are_not_approved_fail_their_target_only(self):
        self.broker.control("report", self.subjects[2])
        self.submit(self.intent(all_pairs=True))
        task = self.broker.take("first")
        response = wire.parse(review(task.packet))
        last = wire.index(response["subjects"])[self.subjects[2]]
        last["summary"] = "Not approved."
        self.assertTrue(self.broker.submit(task, wire.encode(response)))
        self.assertNotIn(b"Not approved.", self.broker.path.read_bytes())
        self.broker.tick()
        receipt = self.receipts()[0]
        self.assertEqual(receipt["state"], "partial")
        self.assertEqual(wire.index(receipt["results"])[self.subjects[2]]["outcome"], "failed")
        self.assertEqual(self.read()["subjects"][-1]["freshness"], "changed")

    def test_fixture_pause_group_rebuild_and_no_reply(self):
        self.broker.control("advisor", "paused")
        paused = self.read()
        self.assertFalse(paused["canRefresh"])
        self.assertEqual(paused["interpreter"]["state"], "ready")
        self.broker.control("advisor", "silent")
        old = self.read()["items"][1]
        self.broker.control("group")
        new = self.read()["items"][1]
        self.assertNotEqual(old["id"], new["id"])
        self.assertNotEqual(old["group"], new["group"])
        self.submit(self.intent())
        task = self.broker.take("first")
        self.now += 60_001
        self.broker.tick()
        self.assertEqual(self.receipts()[0]["state"], "failed")
        self.assertGreaterEqual(self.read()["checkedAtMs"], self.receipts()[0]["updatedAtMs"])
        self.assertFalse(self.broker.submit(task, review(task.packet)))
        self.submit(self.intent(2))
        self.broker.control("rebuild")
        self.assertEqual(self.receipts(), [])
        self.assertNotEqual(self.read()["epoch"], self.start["epoch"])
        self.assertIsNone(self.work.outstanding())
        self.assertEqual(len(self.work.done), 2)

    def test_replay_crossing_a_read_discards_only_that_read(self):
        read, ingest = self.source.read, self.source.ingest

        def during(**options):
            self.assertEqual(self.read(status=503)["code"], "unavailable")
            return ingest(**options)

        def crossing(*args):
            old = read(*args)
            with patch.object(self.source, "ingest", during):
                self.broker.control("rebuild")
            return old

        with patch.object(self.source, "read", crossing):
            self.assertEqual(self.read(status=503)["code"], "unavailable")
        self.assertNotEqual(self.read()["epoch"], self.start["epoch"])
        self.broker.control("revoke")
        self.read(status=401)

    def test_a_ledger_from_before_the_order_retires_it(self):
        before = self.broker.path.read_bytes()
        self.submit(self.intent())
        self.broker.path.write_bytes(before)
        self.retired()

    def test_a_journal_from_before_the_order_retires_it(self):
        self.submit(self.intent())
        self.work = Work()
        self.retired()

    def retired(self):
        self.restart()
        self.assertIsNone(self.work.outstanding())
        self.assertIsNone(self.broker.take("first"))
        self.assertEqual(self.receipts(), [])
        self.assertNotEqual(self.read()["epoch"], self.start["epoch"])
        self.start = self.read()
        self.submit(self.intent(all_pairs=True), 409)
        self.submit(self.intent(2, all_pairs=True))
        self.assertEqual(self.complete(self.broker.take("first"))["state"], "published")

    def test_a_refused_reader_leaves_no_order_behind(self):
        self.submit(self.intent(), 403, token=self.pair(True))
        self.assertFalse(self.work.orders)
        self.assertIsNone(self.broker._active())

    def test_a_revocation_during_a_read_discards_the_old_document(self):
        read = self.source.read

        def revoked(*args):
            old = read(*args)
            self.broker.control("revoke")
            return old

        with patch.object(self.source, "read", revoked):
            self.read(status=401)

    def test_an_accepted_review_keeps_its_session_and_bounds_the_list(self):
        self.now += 29 * 60_000
        self.source.ingest()
        self.submit(self.intent())
        deadline = self.now + self.policy.lifetime_ms
        self.now = deadline - 1000
        self.source.ingest()
        self.assertEqual(self.call("GET", "/refreshes")["expiresAtMs"], deadline)

    def test_a_failure_never_reports_a_replaced_target_as_its_own_outcome(self):
        self.broker.control("report", self.subjects[1])
        self.submit(dict(self.intent(), targets=sorted(self.subjects[1:])))
        task = self.broker.take("first")
        self.broker.control("replace", self.subjects[2])
        response = wire.parse(review(task.packet))
        wire.index(response["subjects"])[self.subjects[1]]["summary"] = "Not approved."
        self.assertTrue(self.broker.submit(task, wire.encode(response)))
        self.broker.tick()
        receipt, = self.receipts()
        self.assertEqual((receipt["state"], {r["outcome"] for r in receipt["results"]}), ("failed", {"failed"}))

    def test_evidence_after_the_claim_or_of_a_successor_is_never_covered(self):
        self.submit(dict(self.intent(), targets=sorted(self.subjects[1:])))
        self.broker.control("replace", self.subjects[2])
        self.broker.control("report", self.subjects[0])
        task = self.broker.take("first")
        self.assertEqual([s["id"] for s in wire.parse(task.packet)["subjects"]], self.subjects[1:2])
        # The pair is already marked. Only the evidence cut can show the second report on its dependency.
        self.broker.control("report", self.subjects[0])
        outcomes = wire.index(self.complete(task)["results"])
        self.assertEqual([outcomes[s]["outcome"] for s in self.subjects[1:]], ["changed-again", "superseded"])

    def test_an_entry_needs_its_pairs(self):
        self.broker.control("report", self.subjects[0])
        before = self.read()["items"][0]
        self.now += 1
        self.submit(self.intent(all_pairs=True))
        task = self.broker.take("first")
        response = wire.parse(review(task.packet))
        wire.index(response["subjects"])[self.subjects[0]]["summary"] = "Not approved."
        self.assertTrue(self.broker.submit(task, wire.encode(response)))
        self.broker.tick()
        self.assertEqual(self.read()["items"][0]["reviewedAtMs"], before["reviewedAtMs"])

    def test_an_entry_with_new_wording_is_not_confirmed(self):
        self.submit(self.intent(all_pairs=True))
        task = self.broker.take("first")
        self.now += 1
        entry = dict(_item("comparison", ["amber", "blue"], self.now + TTL), title="Another comparison")
        self.source._write(_record(store.status(NAME)["revision"], [entry]))
        written = self.now
        self.now += 1
        self.complete(task)
        after = self.read()["items"][0]
        self.assertTrue(after["title"] in (None, "Another comparison"))
        self.assertLessEqual(after["reviewedAtMs"] or 0, written)

    def test_an_answer_belongs_to_its_packet(self):
        for number, change in enumerate((
                lambda a: a.update(cut="0" * 64),
                lambda a: a["items"][0].update(citation="0" * 64),
                lambda a: a["items"][0].update(id="0" * 32)), 1):
            with self.subTest(case=number):
                self.now += 1
                self.submit(self.intent(number, all_pairs=True))
                task = self.broker.take("first")
                response = wire.parse(review(task.packet))
                change(response)
                self.assertFalse(self.broker.submit(task, wire.encode(response)))
                self.assertEqual(self.receipts()[0]["state"], "failed")

    def test_unchanged_needs_the_words_that_the_packet_held(self):
        slot = _slot("lime", "first", self.now + TTL)
        self.source._write(_record(store.status(NAME)["revision"], [slot]))
        self.start = self.read()
        self.submit(dict(self.intent(), targets=self.subjects[2:]))
        task = self.broker.take("first")
        row, = wire.parse(task.packet)["subjects"]
        self.assertIsNone(row["previous"])
        response = wire.parse(review(task.packet))
        response["subjects"] = [dict(id=row["id"], citation=row["citation"], outcome="unchanged")]
        self.assertTrue(self.broker.submit(task, wire.encode(response)))
        self.broker.tick()
        self.assertEqual(self.receipts()[0]["state"], "failed")

    def test_only_a_rehearsal_home_can_hold_the_source(self):
        with tempfile.TemporaryDirectory() as other:
            self.assertRaises(ValueError, Source, other)
            with patch.dict(os.environ, HOME=other):
                self.assertRaises(ValueError, Source, other)

    def test_the_pump_ends_an_empty_answer_and_recovers_a_failed_write(self):
        clock = Mock()
        clock.monotonic.return_value = 100
        with patch.object(rehearsal, "time", clock):
            pump = rehearsal.Pump(self.broker)

            def advance(seconds):
                clock.monotonic.return_value += seconds
                self.now += seconds * 1000
                pump.advance()

            self.broker.control("advisor", "failing")
            self.submit(self.intent())
            advance(1)
            advance(1)
            self.assertEqual(self.receipts()[0]["state"], "failed")
            self.broker.control("advisor", "ready")
            self.now += 1
            self.submit(self.intent(2))
            seal, calls = store._seal, []

            def fails_between_mark_and_commit(*args):
                calls.append(args)
                if len(calls) == 2:
                    raise OSError
                seal(*args)

            with patch.object(store, "_seal", fails_between_mark_and_commit):
                self.assertRaises(database.Error, self.broker.control, "report", self.subjects[0])
            self.read(status=503)
            with suppress(database.Error):
                advance(15)
            advance(1)
            self.assertNotEqual(self.read()["epoch"], self.start["epoch"])
            self.assertIsNone(self.broker._active())

    def part(self):
        """The launcher's own part without a socket. Its supervisor only waits, so that a test decides what happens when."""
        self.broker.close()
        open_doors, clock = [], lambda: self.now

        @contextmanager
        def running(path, handle):
            open_doors.append(handle)
            yield
            open_doors.remove(handle)

        for name, stand_in in dict(Source=partial(Source, clock=clock), Broker=partial(Broker, clock=clock),
                                   Journal=lambda home: self.work).items():
            self.enterContext(patch.object(rehearsal, name, stand_in))
        self.enterContext(patch.object(rehearsal.transport, "running", running))
        self.enterContext(patch.object(rehearsal.Pump, "run", lambda pump, stop: stop.wait()))
        part = rehearsal.Briefing(self.home, self.home / "socket", self.policy)
        part.start()
        self.addCleanup(lambda: part.parts and part.stop())
        return part, open_doors

    def test_a_restart_waits_for_a_command_that_outlives_its_socket(self):
        part, open_doors = self.part()
        self.broker, accept = part.pump.broker, self.work.accept
        self.token = self.pair()
        self.broker = SimpleNamespace(handle=open_doors[0])
        reached, answer = Event(), Event()

        def slow(*order):
            reached.set()
            self.assertTrue(answer.wait(5))
            accept(*order)

        with ThreadPoolExecutor() as pool, patch.object(self.work, "accept", slow):
            asked = pool.submit(self.submit, self.intent())
            self.assertTrue(reached.wait(5))
            restarted = pool.submit(part.line, "restart")
            self.assertRaises(TimeoutError, restarted.result, timeout=.02)
            answer.set()
            self.assertEqual(asked.result()["state"], "queued")
            self.assertEqual(restarted.result(), "ok")
        self.assertRaises(RuntimeError, self.submit, self.intent(2))  # The old socket leads nowhere any more.
        self.broker = part.pump.broker
        self.token = self.pair()
        self.assertEqual([r["state"] for r in self.receipts()], ["queued"])
        self.assertEqual(len(self.work.orders), 1)

    def test_the_part_restarts_goes_off_and_comes_back_without_a_second_review(self):
        part, open_doors = self.part()

        def say(*words):
            answers = [part.line(word) for word in words]
            self.assertEqual(len(open_doors), 1 if part.pump else 0)
            if part.pump:
                self.broker = part.pump.broker
            return answers

        def refused(*words):
            for word in words:
                self.assertRaises(Exception, part.line, word)  # noqa: B017  Any refusal counts.

        say("pace 1")
        self.token = self.pair()
        self.submit(self.intent())
        self.assertEqual(say("restart"), ["ok"])  # Nobody has seen it yet, so it goes on.
        self.read(status=401)
        self.token = self.pair()
        self.assertEqual(self.receipts()[0]["state"], "queued")
        self.assertTrue(self.broker.take("first"))
        self.assertEqual(say("briefing off"), ["ok"])
        refused("briefing off", "restart", "code", "published", "report " + self.subjects[0])
        self.assertEqual(say("briefing on"), ["ok"])
        refused("briefing on")
        self.assertEqual(part.pump.pace, 1)
        self.token = self.pair()
        self.broker.tick()
        self.assertEqual(self.receipts()[0]["state"], "failed")
        self.assertIsNone(self.broker.take("first"))
        self.assertEqual((len(self.work.orders), self.work.claims), (1, 1))
        after = self.read()
        wire.follows(self.start, after)
        self.assertEqual(after["epoch"], self.start["epoch"])

        def digest(doc):
            return sha256(json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

        for word, token in (("published", self.token), ("published read", self.pair(True))):
            doc = self.read(token=token)
            self.assertEqual(say(word), [f"published {doc['version']} {digest(doc)}"])
        for access in ("withheld", "down"):
            say("access " + access)
            refused("published", "published read")

    def test_no_worker_or_dispatch_route_is_reachable(self):
        allowed = {"pair_briefing_auth", "pair_briefing_source", "pair_briefing_store", "pair_briefing_journal",
                   "pair_briefing_provider", "pair_briefing_requests", "pair_briefing_rehearsal", "pairs_provider"}
        for module in allowed - {"pairs_provider"}:
            path = ROOT / "build/orchestration/pairs" / (module+".py")
            tree = ast.parse(path.read_bytes())
            for node in ast.walk(tree):
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    source = getattr(node, "module", None) or ""
                    names = [alias.name for alias in node.names] + [source] + [f"{source}.{alias.name}" for alias in node.names if source]
                    for name in names:
                        self.assertNotIn("dispatch", name)
                        self.assertNotIn("commands", name.split("."))
                        self.assertNotIn(name, {"pairs", "pair_moves", "pair_updates", *(f"{folder}.{module}" for folder in ("factory.services", "build.orchestration.pairs")
                                                                                         for module in ("pairs", "pair_moves", "pair_updates"))})
                        if name == "subprocess":
                            self.assertEqual(module, "pair_briefing_journal")
        script = ast.parse((ROOT / "build/orchestration/pairs/rules/pair_briefing_script.py").read_bytes())
        self.assertEqual([alias.name for node in ast.walk(script) if isinstance(node, ast.Import) for alias in node.names],
                         ["json"])
        self.assertFalse(any(isinstance(n, ast.ImportFrom) for n in ast.walk(script)))
