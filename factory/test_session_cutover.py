"""Invented pin, crash and owner histories. No external clients."""
from contextlib import closing
from dataclasses import replace
from pathlib import Path
import sqlite3
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.services import session_cutover as migration, session_events as events
from factory.services.session_journal import Prefix
from factory.session_cutover_retirement import Compatible, blockers


def source(count=1):
    repo, stream = "1"*32, "2"*32
    rows = []
    for i in range(1, count + 1):
        prior = dict(previous=f"{i*2-1:032x}") if i > 1 else {}
        stamp = dict(repo=repo, occurred="2026-12-27T00:00:00.000Z", actor={"kind": "unknown"})
        first = events.event("CutObserved", f"{i*2:032x}", **stamp, **prior, session="a"*32,
                             source=f"{i+120:032x}", stream=stream, generation=1, boundary=i)
        rows.extend([first, events.event("CutSealed", f"{i*2+1:032x}", **stamp, observation=first["id"],
                                         normalizer="a"*32, redaction="b"*32, decisions="c"*32,
                                         length=i, digest=f"{i:064x}")])
    prefix = Prefix(str(count), len(rows), events.replay(repo, rows))
    return migration.Range("1"*40, "2"*40, "3"*64, "4"*64, [(s, 1) for s in migration.STORES],
                           dict(protection=[{"withdrawn": True}], catalog=[{"locator": 1}],
                                receipts=[{"origin": 2}]), prefix)


def interrupt():
    raise InterruptedError


class ImportChecks(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(closing(sqlite3.connect(":memory:")))
        self.reader = migration.Import(self.db, create=True)
        self.first = source()

    def test_unreadable_until_protected_and_at_the_final_cutoff(self):
        old, new = self.first, source(2)
        self.assertEqual(self.reader.advance(old, old.pin(), limit=1)["lag"], 4)
        self.assertEqual(self.db.execute("SELECT area FROM imported").fetchone(), ("protection",))
        with self.assertRaises(migration.Stop):
            self.reader.read(old.pin)
        with self.assertRaises(migration.Stop):
            self.reader.finish(old, old.pin(), old.pin)
        self.reader.advance(old, old.pin())
        calls = iter([old.pin(), new.pin()])
        with self.assertRaises(migration.Stop):
            self.reader.finish(old, old.pin(), lambda: next(calls))
        resumed = migration.Import(self.db)
        self.assertEqual(resumed.advance(new, new.pin())["lag"], 0)
        resumed.finish(new, new.pin(), new.pin)
        view, counts = resumed.read(new.pin)
        self.assertEqual(counts["events"], 4)
        self.assertEqual(len(view.events), 4)
        with self.assertRaises(migration.Stop):
            resumed.read(old.pin)

    def test_changed_prefix_bad_copy_and_scratch_exhaustion_are_not_progress(self):
        r = self.first
        with self.assertRaises(migration.Stop):
            self.reader.advance(r, r.pin(), budget=2)
        with self.assertRaises(InterruptedError):
            self.reader.advance(r, r.pin(), interrupt=interrupt)
        self.assertEqual(self.db.execute("SELECT count(*) FROM imported").fetchone()[0], 0)
        self.reader.advance(r, r.pin())
        other = source(2)
        other.boundary = replace(other.boundary, revision="9"*40)
        with self.assertRaises(migration.Stop):
            self.reader.advance(other, other.pin())
        self.reader.finish(r, r.pin(), r.pin)
        with self.db:
            self.db.execute("DELETE FROM imported WHERE area='receipts'")
        with self.assertRaises(migration.Stop):
            self.reader.read(r.pin)
        with self.assertRaises(migration.Stop):
            self.reader.advance(r, r.pin())

    def test_same_head_cannot_grow_and_broken_boundaries_stop_reads(self):
        short, long = self.first, source(2)
        self.reader.advance(short, short.pin())
        long.boundary = replace(long.boundary, event_head=short.boundary.event_head)
        with self.assertRaises(migration.Stop):
            self.reader.advance(long, long.pin())
        self.reader.finish(short, short.pin(), short.pin)
        _, _, meta = self.reader.read(short.pin, include_metadata=True)
        self.assertEqual(meta["protection"], [{"withdrawn": True}])
        with self.db:
            self.db.execute("UPDATE boundary SET doc='{}'")
        with self.assertRaises(migration.Stop):
            self.reader.read(short.pin, include_metadata=True)

    def test_shadow_cannot_count_a_partial_duplicate_or_another_rule(self):
        r = self.first
        self.reader.advance(r, r.pin())
        self.reader.finish(r, r.pin(), r.pin)
        view, _ = self.reader.read(r.pin)
        shadow = migration.Shadow()
        def compare(rule, items, lag=0):
            return shadow.compare(rule, "sample", items, view, complete=True, lag=lag, coverage={("capture", f"{3:032x}"): "agy.capture"})
        items = list(migration.decisions(view))
        self.assertEqual(compare("a", items, 1)["fixtureSamples"], 0)
        self.assertEqual(compare("a", items, 1)["unexplained"], 0)
        self.assertEqual(compare("a", [])["extra"], 1)
        self.assertEqual(compare("a", [])["unexplained"], 1)
        self.assertEqual(compare("a", items*2)["missing"], 1)
        for _ in range(2):
            self.assertEqual(compare("a", items)["coverage"], {"agy.capture": 1})
        self.assertEqual(compare("a", items, 1)["fixtureSamples"], 0)
        self.assertEqual(compare("a", items, 1)["unexplained"], 0)
        self.assertEqual(compare("a", items, 1)["unexplained"], 0)
        self.assertEqual(compare("b", [], 1)["coverage"], {})
        self.assertEqual(compare("b", items)["liveSamples"], 0)


class Owners(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(closing(sqlite3.connect(":memory:")))
        self.book = migration.Switches(self.db, create=True)

    def test_lost_acknowledgments_racing_owners_and_repeated_switches(self):
        for i, stage in enumerate(migration.STAGES):
            for target in ("events", "compat", "events"):
                owner, epoch, _ = self.book.state(stage)
                op = f"{i}-{epoch}"
                tip = self.book.tip()
                self.book.pause(op, stage, epoch, target, tip, "pin", obligations={"legacy"})
                with self.assertRaises(migration.Stop):
                    self.book.guard(stage, owner, epoch)
                with self.assertRaises(migration.Stop):
                    self.book.pause(op+"racing", stage, epoch, target, tip, "pin", obligations={"legacy"})
                def finish(**more):
                    return migration.Switches(self.db).finish(op, lambda: "pin", lambda: True,
                                                              approved=True, **more)
                with self.assertRaises(InterruptedError):
                    finish(before=interrupt)
                self.assertEqual(finish(), epoch + 1)
                self.book.pause(op, stage, epoch, target, tip, "pin", obligations={"legacy"})
                self.assertEqual(finish(), epoch + 1)
                self.book.guard(stage, target, epoch + 1)
                if stage == "commits" and not epoch:
                    self.book.accept(1, None, "f"*40)
        self.assertEqual(self.book.tip(), "f"*40)

    def test_readers_come_before_new_commits_and_rollback_respects_dependents(self):
        for stage in ("capture", "transfer"):
            self.book.pause(stage, stage, 0, "compat", None, "pin", obligations={"legacy"})
            self.book.finish(stage, lambda: "pin", lambda: True, approved=True)
        self.book.pause("new", "commits", 0, "events", None, "pin", obligations={"legacy"})
        with self.assertRaises(migration.Stop):
            self.book.finish("new", lambda: "pin", lambda: True, approved=True)
        self.book.pause("reader", "readers", 0, "compat", None, "pin", obligations={"legacy", "events"})
        self.book.finish("reader", lambda: "pin", lambda: True, approved=True)
        self.book.finish("new", lambda: "pin", lambda: True, approved=True)
        self.book.pause("back", "readers", 1, "legacy", None, "pin", obligations={"legacy"})
        with self.assertRaises(migration.Stop):
            self.book.finish("back", lambda: "pin", lambda: True, approved=True)
        with self.assertRaises(migration.Stop):
            self.book.accept(1, None, "1"*40)

    def test_missing_proof_late_drift_and_an_unsupported_reader_remain_paused(self):
        self.book.pause("move", "capture", 0, "events", None, "pin", obligations={"legacy"})
        def finish(proof=True, approval=True, live=lambda: "pin"):
            self.book.finish("move", live, lambda: proof, approved=approval)
        with self.assertRaises(migration.Stop):
            finish(proof=False)
        with self.assertRaises(migration.Stop):
            finish(approval=False)
        pins = iter(["pin", "later"])
        with self.assertRaises(migration.Stop):
            finish(live=lambda: next(pins))
        self.assertEqual(self.book.state("capture"), ("legacy", 0, "move"))
        finish()
        self.book.pause("back", "capture", 1, "legacy", None, "pin", obligations={"events"})
        with self.assertRaises(migration.Stop):
            self.book.finish("back", lambda: "pin", lambda: True, approved=True)
        self.assertEqual(self.book.state("capture")[2], "back")
        self.book.pause("reconcile", "capture", 1, "compat", None, "fresh", obligations={"events"},
                        supersedes="back", authorize=lambda: "fresh")
        with self.assertRaises(migration.Stop):
            self.book.finish("back", lambda: "pin", lambda: True, approved=True)
        self.book.finish("reconcile", lambda: "fresh", lambda: True, approved=True)
        self.book.guard("capture", "compat", 2)


class Compatibility(unittest.TestCase):
    def test_unknown_missing_and_late_denial_do_not_fall_back(self):
        class Legacy:
            def read(self, version, proof):
                return b"copy"

        class Native:
            def verified(self, request):
                raise events.Gap("unavailable")

        item = ("legacy", 1, "receipt", migration.digest(b"copy"), 4)
        grants = {"old": item, "new": ("events", "request", *item[2:])}
        reader = Compatible(Legacy(), Native(), lambda: grants)
        self.assertEqual(reader.read("old"), b"copy")
        with self.assertRaises(events.Gap):
            reader.read("new")
        with self.assertRaises(migration.Stop):
            reader.read("locator")
        snapshots = iter([grants, {}])
        with self.assertRaises(migration.Stop):
            Compatible(Legacy(), Native(), lambda: next(snapshots)).read("old")

    def test_retirement_needs_independent_restore_and_separate_approval(self):
        all_proofs = dict(restored=True, covered=True, pending=0, confirmed=True, off_host=True, backup_allowed=True)
        self.assertEqual(blockers(**all_proofs), [])
        for name in ("restored", "covered", "pending", "confirmed", "backup_allowed"):
            self.assertEqual(len(blockers(**dict(all_proofs, **{name: not all_proofs[name]}))), 1)


if __name__ == "__main__":
    unittest.main()
