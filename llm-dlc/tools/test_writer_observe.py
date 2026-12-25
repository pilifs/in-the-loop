"""Writer observation from private WAL fixtures, with no live authority or ITL calls."""
from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

from factory.landing.commit_writer import BASE, JOURNAL
from factory_events import identity
from test_factory_events import History
import writer_events
from factory.landing.writer_ledger import Ledger
import writer_observe as observer


class Local(History):
    def read(self, **options):
        return list(self.rows.values())


class Parity(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        git = root / ".git"
        git.mkdir()
        self.authority = SimpleNamespace(root=root, directory=git, read=lambda _: ({"repository": "fixture"}, []))
        self.refs = {JOURNAL: "current", BASE: "base"}
        self.authority.ref = self.refs.get
        self.writer = self.enterContext(Ledger(git / "events.sqlite"))
        self.history = Local(root)
        self.request = dict(id="a"*64, repository="fixture", kind="SubmissionRecorded", submission="sample",
                            attempt="one", before="a", candidate="b", tree="t")
        self.writer.insert_event(self.request, [])
        self.writer.observe_attempt(self.request, "recorded", {"reason": "private"})
        self.command = "c" * 64
        self.writer.issue("fixture", self.command, "RequestCheckpoint", "remote/origin/develop",
                          {"target": "b"*40, "privateSample": "private"}, ["checkpoint"], select=False)
        self.writer.db.execute("INSERT INTO progress VALUES ('journal','current')")

    def capture(self):
        return observer.observe(self.authority, self.history)

    def test_snapshot_is_repeatable_and_never_claims_or_advances_writer(self):
        prior = list(self.writer.db.iterdump())
        def concurrent(rows, *, final):
            # A second observer committed the same records after our initial read.
            self.history.append([*rows, *final])
            return []

        with patch.object(self.history, "read", wraps=self.history.read) as reads:
            with patch.object(self.history, "append_batches", side_effect=concurrent):
                self.assertFalse(self.capture()["journalPending"])
            self.assertEqual(reads.call_count, 2)
            reads.reset_mock()
            with patch.object(observer, "_checked_state", wraps=observer._checked_state) as verify:
                self.assertEqual(self.capture()["added"], 0)
                verify.assert_called_once()
            reads.assert_called_once()
        self.assertEqual(prior, list(self.writer.db.iterdump()))
        current = observer.read(self.history)
        self.assertEqual(current["consumers"], self.writer.consumer_progress())
        # A failed supplemental sample leaves the verified writer cut available.
        with patch("queue_events.observe", side_effect=TimeoutError("private")):
            sample = observer.observe(self.authority, self.history, queue=True, queue_cache={})
            self.assertEqual(sample["scan"], current["scan"])
            self.assertEqual(sample["queue"], {"gap": "TimeoutError", "where": "writer_observe.observe"})
            with self.assertRaises(TimeoutError):
                observer.observe(self.authority, self.history, queue=True)
        self.writer.observe_attempt(self.request, "stale", {"reason": "private"})
        result = self.capture()
        self.assertGreater(result["added"], 0)
        self.assertIn("stale", [r["state"] for r in observer.read(self.history)["states"]])
        self.writer.answer(self.command, "completed", dict(state="subsumed", individualTransition="unconfirmed",
                                                          privateSample="private"))
        self.refs[JOURNAL] = "later"
        self.assertTrue(self.capture()["journalPending"])
        states = observer.read(self.history)["states"]
        self.assertEqual(states[0]["outcome"], "subsumed")
        self.assertEqual(states[0]["individualTransition"], "unconfirmed")
        self.assertNotIn("DevelopCheckpointPublished", json.dumps(self.history.rows))
        self.assertNotIn("private", json.dumps(self.history.rows))

    @patch.object(observer, "PAGE", 3)
    def test_new_early_ids_reuse_full_pages_and_old_status_order(self):
        def pages(scan):
            record = self.history.rows[scan]
            return [ref for ref in record["inputs"] if self.history.rows[ref]["kind"] == "WriterStatePage"]

        # Previous samplers grouped commands, attempts and deliveries into
        # pages in SQL display order. Upgrade alone must add no events.
        with patch.object(observer, "_state_page_order", side_effect=lambda records, states, refs: refs):
            original = self.capture()["scan"]
        before = observer.read(self.history)
        # A damaged SQL-ordered scan cannot look like a switch to the
        # new page order. No appends are allowed to cover up that gap.
        for damage in ("empty", "short", "missing", "reordered"):
            with self.subTest(damage=damage), patch.object(self.history, "rows", deepcopy(self.history.rows)):
                refs = self.history.rows[original]["inputs"]
                if damage == "empty":
                    refs.clear()
                elif damage == "short":
                    refs.pop()
                elif damage == "missing":
                    del self.history.rows[refs[1]]
                else:
                    self.history.rows[refs[1]]["inputs"].reverse()
                damaged = deepcopy(self.history.rows)
                with self.assertRaises(ValueError):
                    self.capture()
                self.assertEqual(damaged, self.history.rows)
        self.assertEqual(self.capture()["added"], 0)
        self.assertEqual(self.capture()["scan"], original)

        self.writer.issue("fixture", "b"*64, "RequestCheckpoint", "earlier", {},
                          ["notify", "checkpoint"], select=False)
        first = self.capture()["scan"]
        self.assertEqual(len(pages(first)), 2)
        request = dict(self.request, id="d"*64, attempt="first")
        self.writer.insert_event(request, [])
        self.writer.observe_attempt(request, "recorded", {})
        second = self.capture()["scan"]
        self.assertEqual(pages(second)[:2], pages(first))
        self.assertEqual(len(pages(second)), 3)
        self.assertEqual(self.capture()["added"], 0)

        latest = observer.read(self.history)
        states = latest["states"]
        self.assertEqual([self.history.rows[row["writerEvent"]]["data"]["payload"]["command"]
                          for row in states[:2]], ["b"*64, self.command])
        self.assertEqual([row["native"] for row in states[2:4]], [request["id"], self.request["id"]])
        self.assertEqual([row["consumer"] for row in states[4:]], ["checkpoint", "checkpoint", "notify"])
        self.assertEqual(observer.read(self.history, scan=original), before)

        # A rollback can create another SQL-ordered scan. Both remain
        # readable and changing samplers again leaves that cut intact.
        with patch.object(observer, "_state_page_order", side_effect=lambda records, states, refs: refs):
            rollback = self.capture()["scan"]
        self.assertNotEqual(rollback, second)
        self.assertEqual(self.capture()["added"], 0)
        self.assertEqual(observer.read(self.history)["states"], states)
        self.assertEqual(observer.read(self.history, scan=second), latest)

    def test_completed_scan_accepts_only_missing_details(self):
        with patch.object(observer.writer_details, "details", return_value=0):
            original = self.capture()
        states = observer.read(self.history)
        before = set(self.history.rows)
        updated = self.capture()
        self.assertEqual((updated["scan"], updated["cut"]), (original["scan"], original["cut"]))
        self.assertEqual(updated["added"], updated["details"])
        self.assertGreater(updated["details"], 0)
        self.assertEqual({self.history.rows[i]["kind"] for i in set(self.history.rows) - before}, {"WriterDetail"})
        self.assertEqual(observer.read(self.history), states)
        self.assertEqual(self.capture()["added"], 0)

        # A missing state page still invalidates the scan, even with details to add.
        self.history.rows = {i: r for i, r in self.history.rows.items()
                             if i in before and r["kind"] != "WriterStatePage"}
        with self.assertRaisesRegex(ValueError, "incomplete prior writer projection"):
            self.capture()
        self.assertFalse(any(r["kind"] == "WriterDetail" for r in self.history.rows.values()))

    def test_all_delivery_states_and_a_repeated_pending_state_replay_at_each_cut(self):
        def state(expected):
            self.capture()
            snapshot = observer.read(self.history)
            self.assertEqual(snapshot["states"][-1]["state"], expected)
            progress = writer_events.progress(self.history.read())
            self.assertEqual(progress["deliveries"][0]["state"], expected)
            self.assertEqual(progress["consumers"], self.writer.consumer_progress())
            return snapshot["scan"]
        first = state("pending")
        lease = self.writer.claim("checkpoint")
        state("leased")
        self.assertTrue(self.writer.release_lease(lease))
        returned = state("pending")
        self.assertNotEqual(returned, first)
        self.assertEqual(self.capture()["added"], 0)
        for outcome in ("retry", "waiting", "blocked", "done"):
            lease = self.writer.claim("checkpoint")
            self.assertTrue(self.writer.settle(lease, outcome, {"lease": "private"}))
            state(outcome)
            if outcome != "done":
                self.assertTrue(self.writer.retry(lease["event"]["id"], "checkpoint"))
        self.assertEqual(observer.read(self.history, scan=first)["states"][-1]["state"], "pending")
        self.assertNotIn("private", json.dumps(self.history.rows))

    def test_large_gapped_sequence_preserves_launch_and_partial_append_has_no_new_cut(self):
        original = self.capture()
        with self.writer.transaction():
            for i in range(508):
                self.writer.fact("fixture", "InterventionObserved", "intervention", str(i), {}, ["notify"])
        # Native cursors can be sparse. Leave a deliberate gap in this fixture.
        self.writer.db.execute("UPDATE events SET seq=seq+3 WHERE seq=(SELECT max(seq) FROM events)")
        self.writer.fact("fixture", "InterventionObserved", "intervention", "last", {}, ["notify"])
        def interrupt(rows, *, final):
            self.history.append(rows[:20])
            raise TimeoutError()
        with patch.object(self.history, "append_batches", side_effect=interrupt), self.assertRaises(TimeoutError):
            self.capture()
        self.assertEqual(observer.read(self.history)["scan"], original["scan"])
        answer = self.capture()
        self.assertEqual(answer["records"], 511)
        self.assertGreater(answer["through"], answer["records"])
        self.assertEqual(observer.read(self.history)["consumers"], self.writer.consumer_progress())
        self.assertEqual(self.capture()["added"], 0)

    def test_wrong_source_and_corrupt_state_pages_are_refused(self):
        self.capture()
        before = deepcopy(self.history.rows)
        page = next(r for r in self.history.rows.values() if r["kind"] == "WriterStatePage")
        page["inputs"].reverse()
        with self.assertRaises(ValueError):
            observer.read(self.history)
        self.history.rows = before
        for extra in (dict(files={"review.json": {"raw": "private"}}),
                      dict(receipts={"job": {"source": "s", "receipt": "p", "private": "private"}}),
                      dict(payload={"source": {"raw": "private"}})):
            with self.assertRaises(ValueError):
                observer._check_columns([dict(source="writer/fixture", data=dict(payload=extra))])
        self.writer.fact("other", "AgentLegEnded", "run/a", "bad", {})
        with self.assertRaises(ValueError):
            self.capture()
        self.assertEqual(self.history.rows, before)

    def test_only_changed_sources_are_polled_and_a_replaced_baseline_is_rejected(self):
        with patch.object(observer.time, "sleep"):
            self.assertEqual(len(list(observer.follow(self.authority, self.history, polls=2))), 1)
            for bad in (True, None, 0, 3601, float("nan")):
                with self.assertRaises(ValueError):
                    next(observer.follow(self.authority, self.history, polls=1, interval=bad))
            with patch.object(self.history, "read", side_effect=AssertionError):
                for scan in ("", True, 0):
                    with self.assertRaisesRegex(ValueError, "invalid writer scan ID"):
                        observer.read(self.history, scan=scan)
            real_stat = Path.stat
            wal = self.authority.directory / "events.sqlite-wal"

            def vanished(path, *args, **kwargs):
                if path == wal:
                    raise FileNotFoundError(path)
                return real_stat(path, *args, **kwargs)

            with (patch.object(Path, "exists", return_value=True),
                  patch.object(Path, "stat", autospec=True, side_effect=vanished)):
                self.assertEqual(len(observer._stamp(self.authority)), 2)
            visits = observer.follow(self.authority, self.history, polls=2)
            next(visits)
            self.refs[BASE] = "other"
            with self.assertRaises(ValueError):
                next(visits)

    def test_reuse_keeps_original_invocation_and_rejects_changed_evidence(self):
        # An explicit submission from a live invocation can precede catch-up.
        with (patch.object(writer_events.factory_launch, "destination", return_value=self.history),
              patch.dict("os.environ", ITL_EVENT_INVOCATION="prior", ITL_EVENT_INPUT="", ITL_EVENT_START="")):
            writer_events.record_submission(self.history.root, 1, self.request)
        self.capture()
        ident = identity("writer/fixture", self.request["id"])
        self.assertEqual(self.history.rows[ident]["inputs"], ["prior"])
        self.history.rows[ident]["data"]["payload"]["submission"] = "different"
        with self.assertRaises(ValueError):
            self.capture()

    def test_only_journal_metadata_can_differ_on_repeat_import(self):
        self.assertTrue(observer._same({"a": 1, "b": [True, {"c": 0}]},
                                       {"a": 1, "b": [True, {"c": 0}], "extra": "ignored"}))
        for left, right in (({"a": 1}, {"a": True}), ({"a": 0}, {"a": False}),
                            ({"a": 0.0}, {"a": -0.0}), ({"a": 1}, {"a": 1.0}),
                            ({"a": [1]}, {"a": [True]}), ({"a": {"x": 1}}, {"a": {"x": 1, "y": 2}})):
            self.assertFalse(observer._same(left, right))
        self.assertFalse(observer._same({"a": [1, 2]}, {"a": [2, 1]}))
        self.assertTrue(observer._same({"a": {"b": 1, "c": 2}}, {"a": {"c": 2, "b": 1}}))
        self.capture()
        rows = self.history.read()
        with patch.object(self.history, "read", return_value=[*rows, rows[0]]):
            with self.assertRaisesRegex(ValueError, "duplicate writer observation"):
                self.capture()
