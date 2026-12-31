#!/usr/bin/env python3
"""Tests for transfers.py: the host's transfer budget as a bound across threads and budget objects, how a request's
end is named, the wait before a retry, the measurements, and the cases that need judgment. Every value is made up;
the slots and measurements are in a temporary folder. Run: python3 llm-dlc/tools/test_transfers.py"""
from __future__ import annotations

import json
import os
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import artifacts
import transfers



class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.env = mock.patch.dict(os.environ, {
            "ITL_TRANSFERS_HOME": str(self.dir / "transfers"), "ITL_ORIGINALS_HOME": str(self.dir / "home"),
            "ITL_ORIGINALS_CACHE": str(self.dir / "cache"), "ITL_ORIGINALS_STORE": f"dir:{self.dir / 'store'}",
            "ITL_ORIGINALS_RESERVE": "0", "ITL_ORIGINALS_UPLOAD": "manual"})
        self.env.start()
        for name in ("ITL_ORIGINALS_OFF", "ITL_TRANSFER_REQUESTS", "ITL_TRANSFER_WRITES"):
            os.environ.pop(name, None)

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()


class TheBudget(Case):
    def test_the_pilots_settings_and_how_they_are_changed(self):
        self.assertEqual(transfers.settings(), {"requests": 4, "writes": 2, "large_bytes": 1 << 20})
        (self.dir / "transfers").mkdir()
        (self.dir / "transfers" / "budget.json").write_text('{"requests": 6, "writes": 9, "other": 1}')
        self.assertEqual(transfers.settings(), {"requests": 6, "writes": 6, "large_bytes": 1 << 20})  # a write is a request
        with mock.patch.dict(os.environ, {"ITL_TRANSFER_REQUESTS": "3", "ITL_TRANSFER_WRITES": "1"}):
            self.assertEqual((transfers.settings()["requests"], transfers.settings()["writes"]), (3, 1))

    def test_a_stand_in_store_has_a_budget_of_its_own(self):
        os.environ.pop("ITL_TRANSFERS_HOME")
        self.assertEqual(transfers.home(), self.dir / "store" / ".transfers")  # a rehearsal never takes the real one's slots
        os.environ.pop("ITL_ORIGINALS_STORE")
        with mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.dir / "state")}):
            self.assertEqual(transfers.home(), self.dir / "state" / "in-the-loop" / "transfers")
            # The host's own budget is the same for every process: a variable in one's environment gives it no slots
            # the others do not count. It is changed in budget.json, for all of them.
            with mock.patch.dict(os.environ, {"ITL_TRANSFER_REQUESTS": "9", "ITL_TRANSFER_WRITES": "9"}):
                self.assertEqual((transfers.settings()["requests"], transfers.settings()["writes"]), (4, 2))

    def test_no_more_are_in_flight_than_the_budget_whoever_asks(self):
        now, most, guard = [0, 0], [0, 0], threading.Lock()

        def one(n):
            budget = transfers.Budget()  # each its own object, as each process has: the bound is the host's
            with budget.admit("made-up", "PUT" if n % 2 else "GET", write=bool(n % 2), size=100):
                with guard:
                    now[0] += 1
                    now[1] += n % 2
                    most[0], most[1] = max(most[0], now[0]), max(most[1], now[1])
                time.sleep(0.02)
                with guard:
                    now[0] -= 1
                    now[1] -= n % 2
        threads = [threading.Thread(target=one, args=(n,)) for n in range(40)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(most, [4, 2])
        doc = transfers.report(1)
        self.assertEqual((doc["requests"], doc["peak_requests_in_flight"], doc["peak_writes_in_flight"]), (40, 4, 2))
        self.assertEqual(transfers.Budget().in_flight(), {"requests": 0, "writes": 0})

    def test_the_peak_is_of_slots_held_and_an_earlier_line_is_read_with_the_slack_it_was_measured_with(self):
        at = lambda ms: f"2026-12-02T13:34:21.{ms:03d}000Z"
        # Three writes as the first day's lines have them: the third was admitted when the first gave its slot back,
        # and the first's time was taken a moment after that.
        earlier = [{"at": at(0), "ms": 371.3, "write": True}, {"at": at(313), "ms": 293.8, "write": True}, {"at": at(371), "ms": 282.3, "write": True}]
        self.assertEqual(transfers.peak(earlier, only_writes=True), 2)
        exact = [{**r, "held_ms": r["ms"]} for r in earlier]  # a line that measured its slot is taken at its word
        self.assertEqual(transfers.peak(exact, only_writes=True), 3)
        with transfers.Budget().admit("made-up", "PUT", write=True, size=1) as admitted:
            time.sleep(0.01)
        self.assertEqual(admitted.record["ms"], admitted.record["held_ms"])
        self.assertGreaterEqual(admitted.record["held_ms"], 10)

    def test_the_peak_is_the_same_in_every_time_zone(self):
        write = lambda at, held=None, **more: {"at": f"{at}Z", "write": True, **({} if held is None else {"held_ms": held}), **more}
        spring, autumn = "2026-03-08T{}:15:00.000000", "2026-11-01T{}:15:00.000000"
        slack = transfers.EARLIER_SLACK_MS
        cases = (([write(spring.format("02"), 1000), write(spring.format("03"), 1000)], 1),  # read as local times these are the same moment
                 ([write(spring.format("02"), 3_600_001), write(spring.format("03"), 1000)], 2),
                 ([write(autumn.format("01"), 3_600_001), write(autumn.format("02"), 1000)], 2),  # and these are two hours apart
                 ([write(autumn.format("01"), 3_600_000), write(autumn.format("02"), 1000)], 1),
                 # One ends as the next begins, to the microsecond in which the times are written.
                 ([write("2026-03-08T03:15:00.002000", 1.1), write("2026-03-08T03:15:00.003100", 1.1)], 1),
                 ([write("2026-03-08T03:15:00.002000", 1.1), write("2026-03-08T03:15:00.003099", 1.1)], 2),
                 # A line from before the slot was measured.
                 ([write(spring.format("02"), ms=1000 + slack), write("2026-03-08T02:15:01.000000", ms=1000)], 1),
                 ([write(spring.format("02"), ms=1001 + slack), write("2026-03-08T02:15:01.000000", ms=1000)], 2),
                 ([], 0))
        self.addCleanup(time.tzset)  # after the environment is back
        # Written out as a rule, so it needs no time zone data. New York and Toronto follow it.
        for zone in ("UTC0", "EST5EDT,M3.2.0/2,M11.1.0/2"):
            with mock.patch.dict(os.environ, TZ=zone, TZDIR=str(self.dir / "none")):
                time.tzset()
                for rows, most in cases:
                    self.assertEqual((transfers.peak(rows), transfers.peak(rows, only_writes=True)), (most, most), (zone, rows))

    def test_a_large_request_leaves_a_slot_of_each_kind_to_the_small_ones(self):
        budget, large = transfers.Budget(), 2 << 20
        held = [budget.admit("made-up", "PUT", write=True, size=large)]
        with self.assertRaises(transfers.Busy):  # a second large write waits: one write slot is the small ones'
            budget.admit("made-up", "PUT", write=True, size=large, wait=0.2)
        held += [budget.admit("made-up", "GET", size=large) for _ in range(2)]
        with self.assertRaises(transfers.Busy):  # and a fourth large request: one request slot is theirs too
            budget.admit("made-up", "GET", size=large, wait=0.2)
        small = budget.admit("made-up", "PUT", write=True, size=200, wait=1)  # a receipt goes through at once
        self.assertEqual(budget.in_flight(), {"requests": 4, "writes": 2})
        with self.assertRaises(transfers.Busy):
            budget.admit("made-up", "GET", size=10, wait=0.2)
        for slot in (*held, small):
            slot.done()
        self.assertEqual(budget.in_flight(), {"requests": 0, "writes": 0})

    def test_a_request_that_fails_gives_its_slot_back_and_is_measured_as_it_ended(self):
        budget = transfers.Budget()
        with self.assertRaises(artifacts.StoreError):
            with budget.admit("made-up", "PUT", write=True, size=10, attempt=3):
                raise artifacts.StoreError("R2 PUT: HTTP 403 AccessDenied", status=403)
        with self.assertRaises(ConnectionResetError):
            with budget.admit("made-up", "GET"):
                raise ConnectionResetError("reset by peer")
        self.assertEqual(budget.in_flight(), {"requests": 0, "writes": 0})
        rows = transfers.records(1)
        self.assertEqual([(r["method"], r["outcome"], r["attempt"]) for r in rows], [("PUT", "unauthorized", 3), ("GET", "retryable", 1)])
        doc = transfers.report(1)
        self.assertEqual(doc["failed_by_cause"], {"unauthorized": 1, "retryable": 1})
        self.assertEqual(doc["endpoints"]["made-up PUT"]["retried"], 1)


class Outcomes(Case):
    def test_how_a_request_ended_is_named_the_same_for_every_caller(self):
        named = {None: "ok", 200: "ok", 404: "absent", 412: "exists", 401: "unauthorized", 403: "unauthorized", 429: "throttled",
                 500: "retryable", 503: "retryable", 408: "retryable"}
        self.assertEqual({status: transfers.classify(status=status) for status in named}, named)
        self.assertEqual(transfers.classify(status=503, retry_after=20), "throttled")
        self.assertEqual(transfers.classify(ConnectionResetError()), "retryable")  # no answer: nothing is known of a write
        self.assertEqual(transfers.classify(artifacts.StoreError("R2 GET: HTTP 404", status=404)), "absent")

    def test_the_wait_before_a_retry_doubles_under_a_ceiling_with_jitter_and_honours_the_provider(self):
        most = [transfers.backoff(n, rng=lambda: 1.0) for n in range(1, 10)]
        self.assertEqual(most, [30, 60, 120, 240, 480, 960, 1920, 3600, 3600])
        self.assertEqual(transfers.backoff(3, rng=lambda: 0.0), 60)  # never less than half: retries do not arrive together
        self.assertEqual(transfers.backoff(1, retry_after=200, rng=lambda: 1.0), 200)
        self.assertEqual(transfers.backoff(1, retry_after=99999, rng=lambda: 1.0), 3600)


class Custody(Case):
    def test_what_waits_has_the_same_age_in_every_time_zone(self):
        sealed = (datetime.now(timezone.utc) - timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.addCleanup(time.tzset)
        for zone in ("UTC0", "WEST5", "EAST-5"):
            with self.subTest(zone), mock.patch.dict(os.environ, TZ=zone):
                time.tzset()
                db = sqlite3.connect(":memory:")
                db.row_factory = sqlite3.Row
                db.execute("CREATE TABLE objects (sealed_at, verified_at, stored_bytes, state)")
                db.execute("INSERT INTO objects VALUES (?, NULL, 7, 'sealed')", (sealed,))
                with mock.patch.object(transfers, "_archive", return_value=mock.Mock(db=db, close=db.close)):
                    self.assertEqual(transfers.custody()["pending_bytes_by_age"], {"under 1 h": 7, "1 h to 1 d": 0, "over 1 d": 0})


class Attention(Case):
    def sealed(self, name, data=b"made up\n" * 10):
        path = self.dir / name
        path.write_bytes(data)
        return self.archive.capture(path, "job-logs", f"{name}/logs", job=name, attempt=1)

    def test_the_cases_that_need_judgment_are_listed_as_data_with_what_would_settle_each(self):
        self.archive = artifacts.Archive()
        self.addCleanup(self.archive.close)
        self.assertEqual(transfers.attention(), [])
        self.sealed("a")
        store = artifacts.DirStore(self.dir / "store", artifacts.BUCKETS["ordinary"])
        self.assertEqual(self.archive.upload(stores={"ordinary": store})["objects"], {"remote_verified": 2})
        self.assertEqual(transfers.attention(), [])  # nothing a transfer cannot settle itself
        # A credential the store refuses; a transfer that keeps failing; other bytes under an object's name.
        refused, stuck, damaged = self.sealed("b", b"b\n" * 9), self.sealed("c", b"c\n" * 9), self.sealed("d", b"d\n" * 9)
        digest = lambda record: self.archive.db.execute("SELECT digest FROM needs WHERE occurrence=? ORDER BY digest", (record["id"],)).fetchall()[0][0]
        self.archive.db.execute("UPDATE objects SET state='retryable_error', last_error='R2 PUT: HTTP 403 AccessDenied', attempts=1 WHERE digest=?", (digest(refused),))
        self.archive.db.execute("UPDATE objects SET state='retryable_error', last_error='R2 PUT: HTTP 500', attempts=? WHERE digest=?",
                                (transfers.ATTEMPTS_CEILING, digest(stuck)))
        self.archive.db.execute("UPDATE objects SET state='integrity_failure', last_error='the store holds other bytes under this object''s name' "
                                "WHERE digest=?", (digest(damaged),))
        cases = transfers.attention()
        self.assertEqual(sorted((c["kind"], c["subject"].split()[1]) for c in cases),
                         sorted([("authorization", digest(refused)), ("stuck", digest(stuck)), ("integrity", digest(damaged))]))
        self.assertTrue(all(c["settle"] and c["since"] and c["id"].startswith(c["kind"]) for c in cases))
        # A transfer still failing below the ceiling is the scheduler's own to retry, and nobody's case.
        self.archive.db.execute("UPDATE objects SET attempts=2 WHERE digest=?", (digest(stuck),))
        self.assertNotIn("stuck", [c["kind"] for c in transfers.attention()])
        # Trying one again by hand is an intervention, and counted as one.
        self.assertEqual(transfers.retry([digest(stuck)], "the store is back"), 1)
        self.assertEqual(self.archive.db.execute("SELECT next_try, attempts FROM objects WHERE digest=?", (digest(stuck),)).fetchone()[:], (0, 0))
        self.assertEqual([(i["action"], i["reason"]) for i in transfers.interventions()], [("retry", "the store is back")])
        self.assertEqual(transfers.report(1)["interventions"], 1)
        # A published log the CDN serves other bytes for is a person's, and cleared when it serves the log again.
        transfers.note_public("session/abc", "the CDN serves other bytes under this log's name")
        self.assertIn(("public", "log session/abc"), [(c["kind"], c["subject"]) for c in transfers.attention()])
        transfers.note_public("session/abc", None)
        self.assertNotIn("public", [c["kind"] for c in transfers.attention()])
        status = transfers.status()
        self.assertEqual((status["uploader"], status["budget"]["requests"], len(status["attention"])), ("none at work", 4, 2))
        self.assertEqual(json.loads(json.dumps(status))["waiting"]["retryable_error"]["objects"], 2)


    def test_a_receipt_that_keeps_failing_attempts_nobody_ended_and_a_slot_held_long_are_cases(self):
        self.archive = artifacts.Archive()
        self.addCleanup(self.archive.close)
        late, killed = self.sealed("a"), self.sealed("b", b"b\n" * 9)
        store = artifacts.DirStore(self.dir / "store", artifacts.BUCKETS["ordinary"])
        store.faults["put"] = lambda key: key.startswith("occurrences/")  # the objects go up; the receipt, the last thing written, does not
        done = self.archive.upload(stores={"ordinary": store})
        self.assertEqual((done["objects"], done["receipts"]), ({"remote_verified": 4}, 0))
        self.assertEqual(sorted(r["id"] for r in self.archive.receipts_waiting()), sorted([late["id"], killed["id"]]))
        self.assertEqual(transfers.attention(), [])  # tried again by the next pass: not yet anyone's case
        with mock.patch.object(transfers, "RECEIPT_LATE", -1.0):
            cases = transfers.attention()
        self.assertEqual(sorted((c["kind"], c["subject"]) for c in cases), sorted(("receipt", f"occurrence {r['id']}") for r in (late, killed)))
        self.assertTrue(all(c["settle"] and c["since"] and "its receipt is not written" in c["detail"] for c in cases))
        store.faults.clear()
        self.assertEqual(self.archive.upload(stores={"ordinary": store})["receipts"], 2)
        self.assertEqual(self.archive.receipts_waiting(), [])
        # An object whose every attempt ended with its worker (killed, out of memory) is taken again at each lease's end:
        # at the ceiling that is a case, though no attempt recorded a failure.
        fresh = self.sealed("c", b"c\n" * 9)
        digest = self.archive.db.execute("SELECT digest FROM needs WHERE occurrence=? ORDER BY digest", (fresh["id"],)).fetchall()[0][0]
        self.archive.db.execute("UPDATE objects SET state='transferring', attempts=? WHERE digest=?", (transfers.ATTEMPTS_CEILING, digest))
        cases = transfers.attention()
        self.assertEqual([(c["kind"], c["subject"].split()[1]) for c in cases], [("stuck", digest)])
        self.assertIn("none recorded how it ended", cases[0]["detail"])
        self.archive.db.execute("UPDATE objects SET attempts=1 WHERE digest=?", (digest,))
        # A slot is given back when its holder dies. One held by a process that is stopped, or hangs, is held for good:
        # it says who holds it and since when.
        slot = transfers.budget().admit("made-up", "GET")
        self.assertEqual(transfers.attention(), [])
        with mock.patch.object(transfers, "SLOT_HELD_LONG", -1.0):
            cases = transfers.attention()
        self.assertEqual([c["kind"] for c in cases], ["slot"])
        self.assertIn(f"process {os.getpid()} has held it", cases[0]["detail"])
        slot.done()
        with mock.patch.object(transfers, "SLOT_HELD_LONG", -1.0):
            self.assertEqual(transfers.attention(), [])


class Reviewed(Case):
    """What an independent review of the budget found (2026-12-02)."""

    def test_a_read_that_fails_before_its_body_is_closed_gives_its_slot_back(self):
        """The body of a read holds a request slot until it is closed. When the file it was to be kept in could not be
        made, nothing closed it: four such reads, and every transfer on the host waited for good."""
        store = artifacts.store_for("ordinary", "writer")
        data = b"made up\n" * 100
        digest = artifacts.hashlib.sha256(data).hexdigest()
        key = artifacts.object_key(digest, "identity")
        (self.dir / "object").write_bytes(data)
        store.put_if_absent(key, self.dir / "object", digest)
        (self.dir / "a-file").write_text("not a folder\n")
        budget = transfers.Budget()
        for _ in range(6):  # more than there are slots: the seventh request below would wait for ever
            with self.assertRaises(OSError):
                artifacts.read_verified(store, key, digest, "identity", len(data), to=self.dir / "a-file" / "under-it" / "object")
        self.assertEqual(budget.in_flight(), {"requests": 0, "writes": 0})
        self.assertEqual(artifacts.read_verified(store, key, digest, "identity", len(data), to=self.dir / "kept" / "object"), "ok")

    def test_what_the_caller_made_of_an_answer_is_what_is_measured_when_it_then_raises(self):
        budget = transfers.Budget()
        with self.assertRaises(RuntimeError):
            with budget.admit("r2:made-up", "PUT", write=True, size=10) as slot:
                slot.record["outcome"] = transfers.classify(status=403)  # as sync.R2Client names it, before it raises
                raise RuntimeError("R2 PUT made-up/key: HTTP 403 AccessDenied")
        self.assertEqual([r["outcome"] for r in transfers.records(1)], ["unauthorized"])  # was `retryable`: a failure to try again

    def test_no_answer_about_the_journal_is_a_case_and_two_uploads_noting_at_once_lose_neither(self):
        artifacts.Archive().close()
        self.assertEqual(transfers.attention(), [])
        with mock.patch.object(artifacts, "Archive", side_effect=artifacts.sqlite3.DatabaseError("made up: file is not a database")):
            cases = transfers.attention()
        self.assertEqual([(c["id"], c["kind"]) for c in cases], [("journal:unread", "journal")])  # was: 0 case(s) need judgment
        self.assertIn("is not known", cases[0]["detail"])
        threads = [threading.Thread(target=transfers.note_public, args=(f"session/{n:02d}", "other bytes")) for n in range(24)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(sorted(c["subject"] for c in transfers.attention() if c["kind"] == "public"), [f"log session/{n:02d}" for n in range(24)])

    def test_a_purge_is_admitted_and_measured_like_any_other_request(self):
        import io
        import urllib.request
        from factory.older import sync
        answer = lambda *args, **kwargs: io.BytesIO(b'{"success": true, "result": []}')
        with mock.patch.object(urllib.request, "urlopen", answer):
            self.assertTrue(sync.cloudflare("POST", "/zones/made-up/purge_cache", "made-up", {"files": ["https://example.invalid/x"]})["success"])
        self.assertEqual([(r["endpoint"], r["method"], r["outcome"]) for r in transfers.records(1)], [("cloudflare", "POST", "ok")])

    def test_a_folder_stands_in_for_the_store_only_of_an_archive_named_with_it(self):
        """ITL_ORIGINALS_STORE=dir: left in a shell beside this machine's own journal: its uploader put the sealed
        objects in the folder and recorded each as verified in the store."""
        self.assertIsNotNone(artifacts.store_for("ordinary"))
        with mock.patch.dict(os.environ):
            os.environ.pop("ITL_ORIGINALS_HOME")
            with self.assertRaisesRegex(artifacts.Unavailable, "this machine's own"):
                artifacts.store_for("ordinary", "writer")
        with mock.patch.dict(os.environ, {"ITL_ORIGINALS_HOME": str(Path.home() / ".local/share/in-the-loop/originals")}):
            with self.assertRaisesRegex(artifacts.Unavailable, "this machine's own"):
                artifacts.store_for("ordinary")

    def test_a_status_that_cannot_ask_for_the_cases_says_so_as_a_case(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "jobs"))
        import pipeline
        failed = pipeline.subprocess.CompletedProcess([], 1, "", "Traceback: made up")
        with mock.patch.object(pipeline.subprocess, "run", return_value=failed):
            cases = pipeline.transfer_cases()
        self.assertEqual([(c["id"], c["kind"]) for c in cases], [("attention:unasked", "unknown")])
        self.assertIn("exit 1", cases[0]["detail"])


if __name__ == "__main__":
    unittest.main()
