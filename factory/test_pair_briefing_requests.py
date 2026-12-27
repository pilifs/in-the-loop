"""One fictional operator, a clock, a real private projection and a deterministic journal stand-in."""
import ast
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import os
from pathlib import Path
import sys
import tempfile
from threading import Barrier
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import ROOT
from factory.contracts.pairs_briefing_v1 import check as wire
from factory.rules.pair_briefing_script import review
from factory.services.pair_briefing_requests import AuthError, Broker, Policy
from factory.services.pair_briefing_source import Source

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


class Requests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(os, "fsync"))
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="briefing-")))
        self.enterContext(patch.dict(os.environ, HOME=str(self.home)))
        self.now = 1900000000000
        self.source = Source(self.home, clock=lambda: self.now)
        self.source.create()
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

    def test_changed_again_at_each_boundary_and_stale_owner(self):
        self.submit(self.intent())
        self.broker.control("report", self.subjects[0])  # picked up at claim time
        first = self.broker.take("first")
        self.assertEqual(wire.parse(first.packet)["subjects"][0]["freshness"], "changed")
        self.broker.control("report", self.subjects[0])  # same time, distinct occurrence
        response = self.complete(first)
        self.assertEqual((response["state"], response["results"][0]["outcome"]), ("partial", "changed-again"))
        self.assertEqual(self.read()["subjects"][0]["freshness"], "changed")
        self.now += 1
        self.submit(self.intent(2))
        task = self.broker.take("first")
        self.assertTrue(self.broker.submit(task, review(task.packet)))
        self.broker.control("report", self.subjects[0])
        self.broker.tick()
        self.assertEqual(self.receipts()[0]["results"][0]["outcome"], "changed-again")
        self.now += 1
        self.submit(self.intent(3))
        task = self.broker.take("first")
        self.broker.control("replace", self.subjects[0])
        self.assertEqual(self.complete(task)["state"], "superseded")
        after = self.read()
        wire.follows(self.start, after)
        self.assertIsNone(after["subjects"][0]["summary"])
        self.assertEqual(self.submit(self.intent(4), 409)["code"], "selection-changed")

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

    def test_pause_revocation_and_lost_worker_never_wedge_the_slot(self):
        self.broker.control("advisor", "offline")
        self.assertEqual(self.submit(self.intent(), 503)["code"], "offline")
        self.broker.control("advisor", "ready")
        self.submit(self.intent())
        task = self.broker.take("first")
        self.broker.control("advisor", "paused")
        self.assertFalse(self.broker.submit(task, review(task.packet)))
        self.assertEqual(self.receipts()[0]["state"], "cancelled")
        self.assertEqual(self.submit(self.intent(2), 503)["code"], "paused")
        self.now += 1
        self.broker.control("advisor", "ready")
        self.submit(self.intent(2))
        task = self.broker.take("first")
        self.now += 60_001
        self.source.ingest()
        self.broker.tick()
        self.assertFalse(self.broker.submit(task, review(task.packet)))
        self.assertEqual(self.receipts()[0]["state"], "failed")
        self.submit(self.intent(3))
        self.now += self.policy.lifetime_ms
        self.broker.tick()
        self.source.ingest()
        self.assertEqual(self.receipts()[0]["state"], "expired")
        self.submit(self.intent(4))
        self.broker.control("access", "withheld")
        self.read(status=403)
        self.assertEqual(len(self.work.done), 4)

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

    def test_uncertain_saves_and_restarts_never_spend_another_review(self):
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
        self.submit(self.intent(2))
        task = self.broker.take("first")
        self.assertTrue(self.broker.submit(task, review(task.packet)))
        self.restart()
        with interrupt(self.work, "finish"), self.assertRaises(Crash):
            self.broker.tick()
        self.restart()
        self.broker.tick()
        self.assertEqual(self.submit(self.intent(2), 200)["state"], "published")
        self.assertEqual((len(self.work.orders), self.work.claims, len(self.work.done)), (2, 2, 2))

    def test_interrupted_plan_rechecks_evidence_and_committed_input_survives_lost_lease(self):
        for n, outcome in enumerate(("partial", "published", "published"), 1):
            self.now += 1
            self.broker.control("report", self.subjects[0])
            self.submit(self.intent(n))
            task = self.broker.take("first")
            self.assertTrue(self.broker.submit(task, review(task.packet)))
            with interrupt(self.source, "publish", before=n != 3), self.assertRaises(Crash):
                self.broker.tick()
            self.restart()
            if n == 3:
                self.work.lease.clear()
                self.now += self.policy.lifetime_ms
                self.source.ingest()
            self.broker.control("report", self.subjects[1 if n == 2 else 0])
            self.broker.tick()
            self.assertEqual(self.submit(self.intent(n), 200)["state"], outcome)
            self.assertEqual(self.read()["subjects"][0]["freshness"], "current" if n == 2 else "changed")
            self.assertIsNone(self.broker._active())
        self.assertEqual(self.work.claims, 3)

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

    def test_only_explicit_confirmations_count_and_invalid_words_fail_one_target(self):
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
        self.now += 1
        self.broker.control("report", self.subjects[2])
        self.submit(self.intent(2, all_pairs=True))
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

    def test_restore_of_either_side_retires_the_old_order(self):
        for i in (1, 2):
            self.start = self.read()
            self.subjects = [s["id"] for s in self.start["subjects"] if s["type"] == "pair"]
            before = self.broker.path.read_bytes()
            self.submit(self.intent(i))
            if i == 1:
                self.broker.path.write_bytes(before)
            else:
                self.work = Work()
            self.restart()
            self.assertIsNone(self.work.outstanding())
            self.assertIsNone(self.broker.take("first"))
            self.assertEqual(self.receipts(), [])
            self.assertNotEqual(self.read()["epoch"], self.start["epoch"])
            self.start = self.read()
            self.submit(self.intent(i, all_pairs=True), 409)
            self.submit(self.intent(i + 2, all_pairs=True))
            self.assertEqual(self.complete(self.broker.take("first"))["state"], "published")

    def test_no_worker_or_dispatch_route_is_reachable(self):
        allowed = {"pair_briefing_auth", "pair_briefing_source", "pair_briefing_store", "pair_briefing_journal",
                   "pair_briefing_provider", "pair_briefing_requests", "pair_briefing_rehearsal", "pairs_provider"}
        for module in allowed - {"pairs_provider"}:
            path = ROOT / "factory/services" / (module+".py")
            tree = ast.parse(path.read_bytes())
            for node in ast.walk(tree):
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    names = [alias.name for alias in node.names] + [getattr(node, "module", None) or ""]
                    for name in names:
                        self.assertNotIn("dispatch", name)
                        self.assertNotIn("commands", name.split("."))
                        self.assertNotIn(name, ("pairs", "factory.services.pairs", "pair_moves", "pair_updates"))
                        if name == "subprocess":
                            self.assertEqual(module, "pair_briefing_journal")
        script = ast.parse((ROOT / "factory/rules/pair_briefing_script.py").read_bytes())
        self.assertEqual([alias.name for node in ast.walk(script) if isinstance(node, ast.Import) for alias in node.names],
                         ["json"])
        self.assertFalse(any(isinstance(n, ast.ImportFrom) for n in ast.walk(script)))
