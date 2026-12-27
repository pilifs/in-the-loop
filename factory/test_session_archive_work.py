"""Read only an exact, still authorized occurrence from an isolated Q103 owner."""
from contextlib import closing, contextmanager
from dataclasses import replace
import json
import os
from pathlib import Path
import sqlite3
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.services import session_archive as archive, session_events as cuts
from factory.services.session_archive_store import Denied, PART, rehearsal
from factory.services.session_capture import opaque
from factory.services.session_segments import BLOCK
from factory.session_archive_fixture import layout, perform, producer
from factory.services.session_archive_source import Writer


class ProtectedSource(unittest.TestCase):
    def setUp(self):
        self.h = self.enterContext(producer())
        self.request = self.h.prepare("first")
        self.owner = self.h.owner
        self.target = self.h.target(self.request)
        self.stream = self.h.view.cut(self.target["cut"])["stream"]
        self.directory = self.owner.store.stream(self.stream)

    @contextmanager
    def reader(self, req):
        with self.h.source(req) as source:
            yield source.reader(archive._subject(self.h.view, req, layout().sessions))

    def index(self):
        return self.enterContext(closing(sqlite3.connect(self.directory / "index.sqlite")))

    def test_seek_across_segments_without_the_provider_or_materialization(self):
        req = self.h.prepare("second")
        expected = self.h.expected(req)
        self.h.path.unlink()
        with patch.object(self.owner, "verify", side_effect=AssertionError), self.reader(req) as source:
            start = self.target["length"] - 3
            self.assertEqual(source.seek(start), start)
            self.assertEqual(source.read(9), expected[start:start + 9])
            source.seek(-4, os.SEEK_END)
            self.assertEqual(source.read(PART), expected[-4:])
            self.assertEqual(source.read(1), b"")
            source.seek(-2, os.SEEK_CUR)
            self.assertEqual(source.tell(), len(expected) - 2)
            for size in (-1, PART + 1):
                with self.assertRaises(cuts.Gap):
                    source.read(size)
            with self.assertRaises(cuts.Gap):
                source.seek(-1)
        with self.assertRaises(cuts.Gap):
            source.read(1)
        self.assertEqual(self.owner.work["assembled"], 0)

    def test_owner_and_each_independent_authority_can_stop_a_waiting_read(self):
        self.h.fenced = True
        with self.assertRaises(cuts.Gap):
            self.h.source(self.request)
        self.h.fenced = False
        with self.reader(self.request) as source:
            self.assertTrue(source.read(1))
            state = self.h.state
            for change in (dict(fenced=True), dict(legacy={self.target["digest"]}),
                           dict(closed={self.target["digest"]}), dict(classes={}),
                           dict(state=replace(state, withdrawn=frozenset({self.target["cut"]}))),
                           dict(state=replace(state, policy=replace(state.policy, edition=opaque())))):
                with patch.multiple(self.h, **change), self.assertRaises(cuts.Invalid):
                    source.read(1)
                self.assertEqual(source.tell(), 1)
            self.h.withdraw(self.request)
            with self.assertRaises(Denied):
                source.read(1)

    def test_another_grant_with_identical_bytes_is_not_this_occurrence(self):
        with self.h.source(self.request) as source, rehearsal(layout()) as origin:
            req = self.h.prepare("first", rotate=True)
            self.assertEqual(self.target["digest"], self.h.target(req)["digest"])
            with self.assertRaises(cuts.Gap):
                writer = Writer(layout(), origin, origin.reader, origin.writer, self.h)
                perform(writer, writer.claim(30), req, source)
            self.assertEqual(origin.counts["PUT parts"], 0)
            with self.assertRaises(cuts.Gap):
                source.check(archive._subject(self.h.view, self.request,
                                              replace(layout().sessions, bucket="another-location")))
            cursor = source.reader(archive._subject(self.h.view, self.request, layout().sessions))
            self.assertEqual(cursor.read(PART), self.h.expected(req))

    def test_policy_moved_at_the_write_fence_blocks_the_pointer(self):
        with self.h.source(self.request) as source, rehearsal(layout()) as origin:
            writer = Writer(layout(), origin, origin.reader, origin.writer, self.h)

            def move(when, verb, kind):
                if (when, verb, kind) == ("before", "PUT", "current"):
                    self.h.state = replace(self.h.state, policy=replace(self.h.state.policy, edition=opaque()))

            origin.hook = move
            with self.assertRaises(cuts.Gap):
                perform(writer, writer.claim(30), self.request, source)
            self.assertEqual(origin.counts["PUT current"], 1)
            self.assertFalse(list(origin._bucket.list("current")))
            self.assertFalse(list(origin._bucket.list("receipts")))

    def test_shared_part_needs_one_fresh_version_check_every_attempt(self):
        with rehearsal(layout()) as origin:
            writer = Writer(layout(), origin, origin.reader, origin.writer, self.h)
            lease = writer.claim(30)
            for i in range(2):
                req = self.h.prepare("first") if i else self.request
                with self.h.source(req) as source:
                    self.h.append(*perform(writer, lease, req, source))
            req = self.h.prepare("third")
            (part, _), = origin._bucket.list("parts")
            original = origin._bucket.open
            with self.h.source(req) as source, patch.object(origin, "unchanged", wraps=origin.unchanged) as probe:
                with patch.object(origin._bucket, "open", lambda k: None if k == part else original(k)):
                    with self.assertRaises(cuts.Gap):
                        perform(writer, lease, req, source)
                self.assertEqual(origin.counts["PUT receipts"], 2)
                self.assertEqual(sum(c.args[1] == part for c in probe.call_args_list), 1)
                probe.reset_mock()
                self.h.append(*perform(writer, lease, req, source))
                self.assertEqual(sum(c.args[1] == part for c in probe.call_args_list), 1)
            self.assertTrue(self.h.view.verification(self.h.target(req)))

    def test_changed_local_pins_and_missing_predecessor_refuse_the_cut(self):
        req = self.h.prepare("second")
        db = self.index()
        with self.reader(req) as source:
            self.owner.db.execute("UPDATE sealed SET generation=generation+1 WHERE cut=?", (self.h.target(req)["cut"],))
            with self.assertRaises(cuts.Gap):
                source.read(1)
            self.owner.db.rollback()
        with db:
            db.execute("DELETE FROM observations WHERE previous IS NULL")
        with self.assertRaises(cuts.Gap):
            self.h.source(req)

    def test_missing_and_malformed_local_evidence_leave_a_gap(self):
        binding, = (self.owner.store.root / "bindings").glob("*/*")
        descriptor = self.directory / "cuts" / binding.name
        original = descriptor.read_bytes()
        parked = binding.rename(binding.with_suffix(".parked"))
        with self.assertRaises(cuts.Gap):
            self.h.source(self.request)
        parked.rename(binding)
        bad = dict(json.loads(original), head="z" * 64)
        for raw in (b"{", b"null", b"{}", json.dumps(bad).encode()):
            descriptor.write_bytes(raw)
            with self.assertRaises(cuts.Gap):
                self.h.source(self.request)
        descriptor.write_bytes(original)
        with self.reader(self.request) as cursor:
            with self.index() as db:
                db.execute("DROP TABLE segments")
            with self.assertRaises(cuts.Gap):
                cursor.read(1)
            self.assertEqual(cursor.tell(), 0)

    def test_changed_blob_at_use_or_on_open_releases_nothing(self):
        db = self.index()
        with self.reader(self.request) as source:
            with db:
                db.execute("UPDATE segments SET data=zeroblob(length(data))")
            with self.assertRaises(cuts.Gap):
                source.read(1)
            self.assertEqual(source.tell(), 0)
        with self.assertRaises(cuts.Gap):
            self.h.source(self.request)

    def test_owner_stops_inside_a_multi_block_read(self):
        req = self.h.prepare("example " * (BLOCK // 8))
        with self.reader(req) as source:
            wanted = self.h.expected(req)
            source.seek(BLOCK - 1)
            self.assertEqual(source.read(200), wanted[BLOCK - 1:BLOCK + 199])
            source.seek(0)
            def fence():
                if source.source._segments.octets > before:
                    self.h.fenced = True
                self.h.guard()
            before = source.source._segments.octets
            with patch.object(self.owner, "guard", fence), self.assertRaises(cuts.Gap):
                source.read(PART)
            self.assertEqual(source.tell(), 0)
            self.assertEqual(source.source._segments.octets - before, self.target["length"])


if __name__ == "__main__":
    unittest.main()
