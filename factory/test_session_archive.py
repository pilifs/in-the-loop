"""Disposable Q100 event and storage fixtures. No real provider, endpoint or session input."""
from dataclasses import replace
import gzip
from io import BytesIO
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.places import scratch
from factory.services import session_archive as archive, session_events as cuts, session_journal
from factory.services.session_archive_store import Denied, Layout, Location, LostReply, Retry, digest, encode, rehearsal


def ref(n):
    return f"{n:032x}"


def layout(generation=1):
    return Layout(*(Location(ref(n), ref(50), generation, "fixture-" + role)
                    for n, role in enumerate(("sessions", "originals", "restricted", "public"), 1)))


class History:
    def __init__(self):
        self.view = cuts.replay(ref(8), [])
        self.number = 100
        self.classes = {}
        self.legacy, self.closed = set(), set()

    def __call__(self):
        return archive.Authority(self.view, self.classes, self.legacy.__contains__, self.closed.__contains__)

    def event(self, kind, **facts):
        self.number += 1
        row = cuts.event(kind, ref(self.number), repo=self.view.repo, actor={"kind": "unknown"},
                         occurred="2026-12-27T00:00:00.000Z", **facts)
        self.view._add(row)
        return row["id"]

    def request(self, data, *, stream=9, generation=1, policy=14, revises=None, access="ordinary",
                where=None, receipt="v1", length=None, sha=None):
        where = where or layout().sessions
        fields = dict(normalizer=ref(13), redaction=ref(policy), decisions=ref(15),
                      length=len(data) if length is None else length, digest=sha or digest(data))
        if revises:
            cut = self.event("CutRevised", revises=revises, **fields)
        else:
            prev = self.view.heads.get(ref(stream))
            observed = self.event("CutObserved", session=ref(10+stream), stream=ref(stream), generation=generation,
                                  source=ref(500+self.number), boundary=self.number, **({"previous": prev} if prev else {}))
            cut = self.event("CutSealed", observation=observed, **fields)
        revision = f"{self.number:040x}"
        attempt = ref(self.number)
        prep = self.event("CutBindingPrepared", revision=revision, change=ref(20), attempt=attempt,
                          pins=[dict(cut=cut, activity=ref(21), authors=[], basis="unknown")])
        outcome = self.event("CutGitObserved", revision=revision, attempt=attempt, outcome="accepted",
                             landing="b"*40, line="c"*40)
        bound = self.event("CutBindingAccepted", preparation=prep, outcome=outcome)
        target = dict(cut=cut, access=access, purpose="archive", permission=1,
                      descriptor=ref(self.number+1000), representation=ref(self.number+2000),
                      encoding="rendered" if access == "ordinary" else "protected",
                      length=fields["length"], digest=fields["digest"], destination=where.destination,
                      environment=where.environment, storeGeneration=where.generation, receiptFormat=receipt)
        decision = self.event("CutPermission", binding=bound, target=target, allow=True, authority=ref(24))
        self.classes[target["descriptor"]] = access
        return self.event("CutEffectRequested", decision=decision, descriptor=target["descriptor"])

    def target(self, req):
        decision = self.view.events[req]["data"]["decision"]
        return self.view.events[decision]["data"]["target"]

    def withdraw(self, req):
        cut = self.target(req)["cut"]
        self.event("CutWithdrawn", cut=cut, previous=self.view.permissions[cut, "ordinary"],
                   permission=2, access="ordinary", authority=ref(24))

    def confirm(self, req):
        t = self.target(req)
        done = self.event("CutEffectAttempted", request=req, descriptor=t["descriptor"], result="performed")
        return self.event("CutReceipt", request=req, attempt=done, target=t, observed="verified")


class LimitedOutput(BytesIO):
    """Accept a prefix of the physical stream, then simulate a partial write or a failed sink."""

    def __init__(self, limit, result="short"):
        super().__init__()
        self.limit, self.result, self.failed = limit, result, False

    def write(self, data):
        if self.failed:
            raise AssertionError("another write after the destination failed")
        room = self.limit - self.tell()
        if len(data) <= room:
            return super().write(data)
        self.failed = True
        if self.result == "short":
            return super().write(data[:room])
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


class SessionArchive(unittest.TestCase):
    def setUp(self):
        home = Path(self.enterContext(scratch("archive-case-")))
        self.enterContext(patch.dict(os.environ, session_journal._environment(home), clear=True))
        self.history = History()
        self.now = 0
        self.origin = self.enterContext(rehearsal(layout(), clock=lambda: self.now))
        self.writer = self.open_writer()
        self.lease = self.writer.claim(10)
        self.reader = archive.Reader(layout(), self.origin, self.origin.reader, self.history)
        self.assertEqual(list(self.origin._bucket.list("")), [])

    def open_writer(self):
        return archive.Writer(layout(), self.origin, self.origin.reader, self.origin.writer, self.history)

    def store(self, data, **fields):
        request = self.history.request(data, **fields)
        receipt = self.writer.transfer(request, BytesIO(data), self.lease)
        self.assertEqual(receipt["target"], self.history.target(request))
        self.history.confirm(request)
        return request

    def restored(self, request, *, compressed=False):
        out = BytesIO()
        self.reader.restore(request, out, compressed=compressed)
        return gzip.decompress(out.getvalue()) if compressed else out.getvalue()

    def path(self, kind):
        path, = self.origin._bucket.root.glob(kind+"-*")
        return path

    def test_append_reads_back_only_the_suffix_and_each_cut_still_restores(self):
        payloads = (b"one", b"one-two", b"one-two-three")
        ids = [self.store(data) for data in payloads]
        for op in ("GET", "PUT"):
            self.assertEqual(self.origin.octets[op+" parts"], len(payloads[-1]))
        self.assertEqual(self.origin.counts["PUT current"], 3)
        for req, data in zip(ids, payloads):
            self.assertEqual(self.restored(req), data)
            self.assertEqual(self.restored(req, compressed=True), data)
        self.assertEqual(self.writer.transfer(ids[0], None, self.lease), self.reader.verified(ids[0]))
        self.assertEqual(self.origin.counts["PUT current"], 3)

    def test_short_gzip_header_body_and_last_byte_fail_even_for_empty_input(self):
        for stream, data in enumerate((b"", b"invented data"), 11):
            req = self.store(data, stream=stream)
            normal = BytesIO()
            self.reader.restore(req, normal, compressed=True)
            self.assertFalse(normal.closed)
            encoded = normal.getvalue()
            self.assertEqual(gzip.decompress(encoded), data)
            # No filename, so the gzip header is ten bytes. The last byte is written on close.
            for limit in (1, 11, len(encoded) - 1):
                with self.subTest(stream=stream, limit=limit):
                    out = LimitedOutput(limit)
                    with self.assertRaisesRegex(cuts.Gap, "discard"):
                        self.reader.restore(req, out, compressed=True)
                    self.assertFalse(out.closed)
                    self.assertEqual(out.getvalue(), encoded[:limit])
            self.assertEqual(self.restored(req, compressed=True), data)

    def test_gzip_requires_a_real_count_and_preserves_output_errors(self):
        req = self.store(b"invented")
        for result in (None, 0, -1, 2, True, 1.0):
            # The method byte follows the two magic bytes. Its correct count is exactly one.
            out = LimitedOutput(2, result)
            with self.subTest(result=result), self.assertRaisesRegex(cuts.Gap, "discard"):
                self.reader.restore(req, out, compressed=True)
            self.assertFalse(out.closed)
        with self.assertRaisesRegex(cuts.Gap, "short restore write"):
            self.reader.restore(req, LimitedOutput(1))
        self.assertEqual(self.restored(req), b"invented")

    def test_failed_multiblock_restore_stops_the_sink_and_retries_into_a_fresh_one(self):
        import random
        data = random.Random(23).randbytes(65536) + bytes(archive.PART)
        req = self.store(data)
        fault = OSError("output unavailable")
        out = LimitedOutput(10, fault)
        with self.assertRaises(OSError) as stopped:
            self.reader.restore(req, out, compressed=True)
        self.assertIs(stopped.exception, fault)
        self.assertIn("Discard the partial compressed restore.", fault.__notes__)
        self.assertFalse(out.closed)
        before = self.origin.octets["GET parts"]
        self.assertEqual(self.restored(req, compressed=True), data)
        self.assertEqual(self.origin.octets["GET parts"] - before, 2 * len(data))

    # guards: esc-3b4ada67a80446879d222a787bbc5cac
    def test_a_failed_gzip_buffer_flush_leaves_no_unraisable_error(self):
        import gc
        import random
        # Enough for a deflate block, small enough to stay in gzip's input buffer until close.
        data = random.Random(257).randbytes(20_000)
        req = self.store(data)

        def fail(result):
            out = LimitedOutput(11, result)
            with self.assertRaises(OSError if isinstance(result, OSError) else cuts.Gap):
                self.reader.restore(req, out, compressed=True)
            self.assertFalse(out.closed)

        gc.collect()
        ignored = []
        with patch.object(sys, "unraisablehook", lambda event: ignored.append(str(event.exc_value))):
            for result in ("short", 0, None, OSError("output unavailable")):
                fail(result)
            gc.collect()
        self.assertEqual(ignored, [])
        self.assertEqual(self.restored(req, compressed=True), data)

    def test_compressed_restore_checks_the_source_before_the_header_and_authority_after_close(self):
        req = self.store(b"one")
        part = self.path("parts")
        part.write_bytes(b"bad")
        out = BytesIO()
        with self.assertRaises(cuts.Gap):
            self.reader.restore(req, out, compressed=True)
        self.assertEqual(out.getvalue(), b"")
        part.write_bytes(b"one")
        history = self.history

        class WithdrawOnTrailer(BytesIO):
            def write(self, data):
                count = super().write(data)
                if data == (3).to_bytes(4, "little"):  # ISIZE
                    history.withdraw(req)
                return count

        with self.assertRaises(Denied):
            self.reader.restore(req, WithdrawOnTrailer(), compressed=True)
        with self.assertRaises(Denied):
            self.reader.restore(req, out, compressed=True)
        self.assertEqual(out.getvalue(), b"")

    def test_same_size_rewrite_rotation_revision_and_policy_do_not_inherit_a_prefix(self):
        first = self.store(b"before")
        second = self.store(b"AFTER!")
        rotated = self.store(b"AFTER! more", generation=2)
        revised = self.store(b"edited", revises=self.history.target(first)["cut"], policy=17)
        self.assertEqual(json.loads(self.path("current").read_bytes())["request"], rotated)
        changed = self.store(b"AFTER! more still", generation=2, policy=18)
        self.assertTrue(all(json.loads(p.read_bytes())["parent"] is None
                            for p in self.origin._bucket.root.glob("cuts-*")))
        for req, data in zip([first, second, rotated, revised, changed],
                             [b"before", b"AFTER!", b"AFTER! more", b"edited", b"AFTER! more still"]):
            self.assertEqual(self.restored(req), data)

    def test_no_read_by_digest_and_no_raw_or_unclassified_transfer(self):
        for label in ("raw", "restricted", "unclassified", "private-helper", None):
            req = self.history.request(b"x", stream=self.history.number, access="raw" if label=="raw" else "ordinary")
            self.history.classes[self.history.target(req)["descriptor"]] = label
            with self.assertRaises(Denied):
                self.writer.transfer(req, BytesIO(b"x"), self.lease)
        self.assertFalse(self.origin.counts)
        a, b = self.store(b"same"), self.store(b"same", stream=12)
        self.assertEqual(self.origin.counts["PUT parts"], 1)
        self.history.withdraw(a)
        with self.assertRaises(Denied):
            self.restored(a)
        self.assertEqual(self.restored(b), b"same")
        for closed in (self.history.legacy, self.history.closed):
            closed.add(digest(b"same"))
            with self.assertRaises(Denied):
                self.restored(b)
            closed.clear()

    def test_cut_and_receipt_must_match_in_full_at_the_intended_store(self):
        req = self.store(b"text")
        other = self.enterContext(rehearsal(layout(2)))
        for key, _ in self.origin._bucket.list(""):
            other._bucket.install(key, (self.origin._bucket.root / key).read_bytes(), False)
        with self.assertRaises(Denied):
            archive.Reader(layout(2), other, other.reader, self.history).verified(req)
        for kind, field in (("cuts", "start"), ("receipts", "bytes"), ("receipts", "binding")):
            path = self.path(kind)
            original = path.read_bytes()
            path.write_bytes(encode(dict(json.loads(original), **{field: False})))
            with self.assertRaises(cuts.Gap):
                self.reader.verified(req)
            path.write_bytes(original)
        self.origin.listed = False
        with self.assertRaises(cuts.Gap):
            self.reader.verified(req)
        self.origin.listed = True
        self.origin.available = False
        with self.assertRaises(cuts.Gap):
            self.restored(req)

    def test_corrupt_or_missing_parts_and_missing_inventory_fail_before_output(self):
        first = self.store(b"prefix")
        path = self.path("parts")
        second = self.store(b"prefix and tail")
        for content in (b"damage", None):
            if content is None:
                path.unlink()
            else:
                path.write_bytes(content)
            for req in (first, second):
                out = BytesIO()
                with self.assertRaises(cuts.Gap):
                    self.reader.restore(req, out)
                self.assertEqual(out.getvalue(), b"")
        path.write_bytes(b"prefix")
        for path in self.origin._bucket.root.glob("cuts-*"):
            path.unlink()
        with self.assertRaises(cuts.Gap):
            self.reader.verified(first)

    def test_crash_either_side_of_pointer_recovers_without_the_source(self):
        for phase in ("before", "after"):
            data = phase.encode()
            req = self.history.request(data, stream=self.history.number)
            def crash(when, verb, kind):
                if (when, verb, kind) == (phase, "PUT", "current"):
                    raise InterruptedError
            self.origin.hook = crash
            with self.assertRaises(InterruptedError):
                self.writer.transfer(req, BytesIO(data), self.lease)
            with self.assertRaises(Denied):
                self.restored(req)
            self.origin.hook = lambda *_: None
            self.open_writer().transfer(req, None, self.lease)
            self.history.confirm(req)
            self.assertEqual(self.restored(req), data)
        self.assertEqual(self.origin.counts["PUT parts"], 2)

    def test_lost_reply_throttle_and_expired_ownership(self):
        req = self.history.request(b"next")
        def throttle(when, verb, kind):
            if (when, verb, kind) == ("before", "PUT", "parts"):
                raise Retry("rate limited")
        self.origin.hook = throttle
        with self.assertRaises(Retry):
            self.writer.transfer(req, BytesIO(b"next"), self.lease)
        self.now = 10
        with self.assertRaises(cuts.Conflict):
            self.writer.transfer(req, BytesIO(b"next"), self.lease)
        lease = self.writer.claim(5)
        def uncertain(when, verb, kind):
            if (when, verb) == ("after", "PUT"):
                raise LostReply
        self.origin.hook = uncertain
        self.writer.transfer(req, BytesIO(b"next"), lease)
        self.assertEqual(self.origin.counts["PUT current"], 1)
        self.history.confirm(req)
        self.assertEqual(self.restored(req), b"next")

    def test_refuse_swapped_routes_roles_and_unguarded_replacement(self):
        routes = layout()
        with self.assertRaises(Denied):
            replace(routes, sessions=routes.originals)
        with self.assertRaises(Denied):
            replace(routes, public=replace(routes.public, bucket=routes.sessions.bucket))
        with self.assertRaises(Denied):
            replace(routes, sessions=None)
        for reader, writer in [(self.origin.writer, self.origin.reader), (None, None),
                               (self.origin.reader, self.origin.reader)]:
            with self.assertRaises(Denied):
                archive.Writer(routes, self.origin, reader, writer, self.history)
        swapped = replace(routes, sessions=routes.public, public=routes.sessions)
        with self.assertRaises(Denied):
            archive.Writer(swapped, self.origin, self.origin.reader, self.origin.writer, self.history)
        self.origin.conditional = False
        with self.assertRaises(cuts.Gap):
            self.store(b"data")
        self.assertFalse(self.origin.counts)

    def test_late_withdrawal_blocks_pointer_and_receipt(self):
        req = self.history.request(b"x")
        def withdraw(when, verb, kind):
            if (when, verb, kind) == ("before", "PUT", "current"):
                self.history.withdraw(req)
        self.origin.hook = withdraw
        with self.assertRaises(Denied):
            self.writer.transfer(req, BytesIO(b"x"), self.lease)
        self.assertFalse(list(self.origin._bucket.list("current")))
        self.assertFalse(list(self.origin._bucket.list("receipts")))

    def test_an_owner_replaced_during_put_cannot_race_the_new_owner(self):
        req = self.history.request(b"held")
        def takeover(when, verb, kind):
            if (when, verb, kind) == ("before", "PUT", "current"):
                self.origin.hook = lambda *_: None
                other = self.open_writer()
                other.transfer(req, None, other.claim(30))
        self.origin.hook = takeover
        with self.assertRaises(cuts.Conflict):
            self.writer.transfer(req, BytesIO(b"held"), self.lease)
        self.history.confirm(req)
        self.assertEqual(self.restored(req), b"held")
        self.assertEqual(json.loads(self.path("current").read_bytes())["owner"], 2)
        self.assertEqual(len(list(self.origin._bucket.list("receipts"))), 1)

    def test_stale_conditional_write_after_rollback_cannot_revive_an_old_head(self):
        self.store(b"a")
        head = self.path("current")
        initial = head.read_bytes()
        second = self.store(b"ab")
        current = head.read_bytes()
        def stale():
            self.origin.put(self.origin.writer, head.name, b"stale", expected=digest(initial),
                            lease=self.lease, check=lambda: None)
        with self.assertRaises(cuts.Conflict):
            stale()
        self.assertEqual(head.read_bytes(), current)
        head.write_bytes(initial)  # simulate a rollback outside this service
        with self.assertRaises(cuts.Conflict):
            stale()
        with self.assertRaises(cuts.Conflict):
            self.store(b"abc")
        self.assertEqual(head.read_bytes(), initial)
        self.assertEqual(self.restored(second), b"ab")

    def test_wrong_source_or_direct_unscoped_request_cannot_supply_an_object(self):
        req = self.history.request(b"allowed")
        for data in (b"other", b"allowed plus more"):
            with self.assertRaises(cuts.Gap):
                self.writer.transfer(req, BytesIO(data), self.lease)
        with self.assertRaises(Denied):
            self.origin.get(None, "parts-" + digest(b"allowed"))
        self.assertFalse(list(self.origin._bucket.list("")))

    def test_performed_attempt_is_verified_by_a_reader_without_a_writer_or_source(self):
        req = self.history.request(b"read once")
        op = dict(attempt=ref(700), receipt=ref(701), occurred="2026-12-27T00:00:00.000Z")
        tried, checked = self.writer.perform(req, BytesIO(b"read once"), self.lease, **op)
        self.history.view._add(tried)
        with self.assertRaises(Denied):
            self.reader.verified(req)
        puts = self.origin.counts["PUT receipts"]
        self.assertEqual(checked, self.reader.readback(req, op["receipt"], op["occurred"]))
        self.history.view._add(checked)
        self.assertEqual(self.history.view.verification(self.history.target(req)), op["receipt"])
        self.assertEqual(self.writer.perform(req, None, self.lease, **op), ())
        self.assertEqual(self.origin.counts["PUT receipts"], puts)
        self.history.event("CutCorrected", receipt=op["receipt"], reason="invalid-proof")
        with self.assertRaises(Denied):
            self.reader.verified(req)
        retry = dict(op, attempt=ref(702), receipt=ref(703))
        events = self.writer.perform(req, None, self.lease, **retry)
        self.assertEqual(events[0]["data"]["previous"], op["attempt"])
        self.history.view = cuts.replay(ref(8), [*self.history.view.events.values(), *events])
        self.assertEqual(self.restored(req), b"read once")

    def test_old_authority_late_verification_and_relocation_are_not_custody(self):
        req = self.history.request(b"same")
        tried, checked = self.writer.perform(req, BytesIO(b"same"), self.lease,
                                           attempt=ref(300), receipt=ref(301), occurred="2026-12-27T00:00:00.000Z")
        self.history.view._add(tried)
        old = self.history.target(req)
        fresh = dict(old, descriptor=ref(500), storeGeneration=2, permission=2)
        decision = self.history.event("CutPermission", target=fresh, allow=True, authority=ref(25),
                                      binding=next(iter(self.history.view.bindings.values())),
                                      previous=self.history.view.permissions[old["cut"], "ordinary"])
        pending = self.history.event("CutEffectRequested", decision=decision, descriptor=fresh["descriptor"])
        self.history.classes[fresh["descriptor"]] = "ordinary"
        self.history.view._add(checked)
        self.assertIsNone(self.history.view.verification(fresh))
        with self.assertRaises(Denied):
            self.reader.verified(req)
        with self.assertRaises(Denied):
            self.writer.transfer(pending, None, self.lease)
        second = self.enterContext(rehearsal(layout(2)))
        writer = archive.Writer(layout(2), second, second.reader, second.writer, self.history)
        with self.assertRaises(cuts.Gap):
            writer.transfer(pending, None, writer.claim(10))
        self.assertEqual(list(second._bucket.list("")), [])

    def test_six_ordinary_occurrences_match_the_independent_parity_store(self):
        from factory import session_parity_fixture as fixture
        from factory.landing.session_parity import audit

        docs, blobs = fixture.example()
        items = docs["plan-archive"]["items"]
        requests = {}
        for n, item in enumerate(items, 1):
            name = item["occurrence"]
            req = self.store(blobs["ordinary", name], stream=100+n)
            requests[name] = req
            receipt = self.reader.verified(req)
            self.assertEqual((receipt["target"]["digest"], receipt["target"]["length"]),
                             (item["sha256"], item["bytes"]))
            # Keep Q99's independent plan and compare the actual decoded output at each historical name.
            blobs["archive", name] = self.restored(req)
        self.assertEqual(self.origin.counts["PUT parts"], 5)  # alpha and beta share the bytes
        directory = Path(os.environ["HOME"]).parent / "parity"
        result = audit(directory, fixture.write(directory, docs, blobs))
        self.assertEqual(result["status"], "agrees")
        self.assertEqual(result["stores"]["archive"]["verified"], 6)
        self.history.withdraw(requests["alpha"])
        with self.assertRaises(Denied):
            self.restored(requests["alpha"])
        self.assertEqual(self.restored(requests["beta"]), blobs["ordinary", "beta"])

    def test_legacy_gzip_uses_its_own_explicit_location_and_cannot_satisfy_a_new_request(self):
        import artifacts

        data = b"invented redacted line\n"
        req = self.history.request(data, where=layout().originals, receipt="legacy-v1")
        self.history.confirm(req)
        packed = gzip.compress(data, mtime=0)
        old = artifacts.DirStore(Path(os.environ["HOME"]).parent / "store", layout().originals.bucket)
        src = Path(os.environ["TMPDIR"]) / "whole"
        src.write_bytes(packed)
        key = artifacts.object_key(digest(data), "gzip")
        old.put_if_absent(key, src)
        src.unlink()
        def legacy(location, request, target):
            self.assertEqual((location, request, target), (layout().originals, req, self.history.target(req)))
            self.assertEqual(artifacts.read_verified(old, key, target["digest"], "gzip", target["length"]), "ok")
            return old.open(key)
        out = BytesIO()
        self.reader.restore_legacy(req, out, legacy)
        self.assertEqual(out.getvalue(), packed)
        self.assertFalse(self.origin.counts)
        with self.assertRaises(Denied):
            self.reader.verified(req)
        new = self.store(data, stream=11)
        with self.assertRaises(Denied):
            self.reader.restore_legacy(new, BytesIO(), legacy)
        old.faults["get"] = True
        self.assertEqual(self.restored(new, compressed=True), data)
        self.history.closed.add(digest(data))
        with self.assertRaises(Denied):
            self.reader.restore_legacy(req, BytesIO(), legacy)

    def test_first_local_cut_after_a_withdrawal_or_legacy_copy_needs_no_old_store(self):
        first = self.history.request(b"never sent")
        self.history.withdraw(first)
        prior = self.history.request(b"old", stream=11, receipt="legacy-v1", where=layout().originals)
        self.history.confirm(prior)
        for stream in (9, 11):
            item = self.store(b"new", stream=stream)
            self.assertEqual(self.restored(item), b"new")
        self.assertEqual(self.origin.counts["PUT current"], 2)
        self.assertEqual(self.origin.counts["GET current"], 4)

    def test_a_renewed_historical_request_keeps_the_newer_head_and_both_histories(self):
        earlier = self.store(b"first")
        later = self.store(b"first and last")
        raw = self.path("current").read_bytes()
        t = self.history.target(earlier)
        self.history.event("CutCorrected", receipt=self.history.view.verification(t), reason="invalid-proof")
        prior = self.history.view.permissions[t["cut"], "ordinary"]
        fresh = dict(t, descriptor=ref(600), permission=2)
        decision = self.history.event("CutPermission", target=fresh, allow=True, authority=ref(700),
                                      binding=self.history.view.events[prior]["data"]["binding"], previous=prior)
        req = self.history.event("CutEffectRequested", decision=decision, descriptor=fresh["descriptor"])
        self.history.classes[fresh["descriptor"]] = "ordinary"
        self.writer.transfer(req, BytesIO(b"first"), self.lease)
        self.history.confirm(req)
        self.assertEqual(self.path("current").read_bytes(), raw)
        self.assertEqual(self.restored(req), b"first")
        self.assertEqual(self.restored(later), b"first and last")
        with self.assertRaises(Denied):
            self.restored(earlier)

    def test_three_planned_cuts_advance_once_only_after_all_three_are_recoverable(self):
        data = [b"1", b"12", b"123"]
        pending = [self.history.request(d) for d in data]
        with self.assertRaises(cuts.Gap):
            self.writer.transfer(pending[2], BytesIO(data[2]), self.lease)
        for n, (req, payload) in enumerate(zip(pending, data)):
            self.writer.transfer(req, BytesIO(payload), self.lease)
            self.history.confirm(req)
            self.assertEqual(self.origin.counts["PUT current"], int(n == 2))
            self.assertEqual(self.restored(req), payload)
        self.assertEqual(self.origin.octets["PUT parts"], 3)
        self.assertEqual(json.loads(self.path("current").read_bytes())["request"], pending[-1])
        self.origin.counts.clear()
        self.assertEqual(self.restored(pending[-1]), b"123")
        self.assertEqual(self.origin.counts["GET cuts"], 3)
        self.assertEqual(self.origin.counts["GET receipts"], 3)
        self.assertEqual(self.origin.counts["GET parts"], 6)

    def test_same_descriptor_key_with_different_facts_does_not_overwrite(self):
        first = self.store(b"saved")
        elsewhere = History()
        second = elsewhere.request(b"other")
        self.assertEqual(self.history.target(first)["descriptor"], elsewhere.target(second)["descriptor"])
        competing = archive.Writer(layout(), self.origin, self.origin.reader, self.origin.writer, elsewhere)
        before = self.origin.counts["PUT parts"]
        with self.assertRaises(cuts.Gap):
            competing.transfer(second, BytesIO(b"other"), self.lease)
        self.assertEqual(self.origin.counts["PUT parts"], before)
        self.assertEqual(self.restored(first), b"saved")

    def test_expired_writer_stops_even_when_the_other_writer_stored_an_identical_part(self):
        data = b"a" * archive.PART + b"b"
        req = self.history.request(data)
        def replace_owner(when, verb, kind):
            if (when, verb, kind) == ("before", "PUT", "parts"):
                self.origin.hook = lambda *_: None
                winner = self.open_writer()
                winner.transfer(req, BytesIO(data), winner.claim(20))
                self.origin.counts.clear()
        self.origin.hook = replace_owner
        with self.assertRaises(cuts.Conflict):
            self.writer.transfer(req, BytesIO(data), self.lease)
        self.assertFalse(self.origin.counts)

    def test_a_verified_parent_with_a_missing_or_corrupt_ancestor_cannot_prove_new_custody(self):
        self.store(b"a")
        object_path = self.path("parts")
        self.store(b"ab")
        head = self.path("current").read_bytes()
        req = self.history.request(b"abc")
        object_path.unlink()
        for writer in (self.writer, self.open_writer()):
            with self.assertRaises(cuts.Gap):
                writer.perform(req, BytesIO(b"abc"), self.lease, attempt=ref(810), receipt=ref(811),
                               occurred="2026-12-27T00:00:00.000Z")
            self.assertEqual(self.path("current").read_bytes(), head)
            self.assertEqual(self.origin.counts["PUT receipts"], 2)
            object_path.write_bytes(b"z")
        object_path.write_bytes(b"a")
        self.open_writer().transfer(req, BytesIO(b"abc"), self.lease)
        self.history.confirm(req)
        self.assertEqual(self.restored(req), b"abc")

    # guards: esc-c9281f0b1b944a648740134169f3321d
    def test_permission_without_a_request_cannot_delay_an_earlier_transfer(self):
        first = self.history.request(b"a")
        later = self.history.request(b"ab")
        events = list(self.history.view.events.values())
        request = events.pop()
        self.assertEqual(request["id"], later)
        self.history.view = cuts.replay(ref(8), events)
        self.assertEqual([r["request"] for r in self.history.view.effects()], [first])
        self.writer.transfer(first, BytesIO(b"a"), self.lease)
        self.history.confirm(first)
        self.assertEqual(json.loads(self.path("current").read_bytes())["request"], first)
        self.history.view._add(request)
        self.writer.transfer(later, BytesIO(b"ab"), self.lease)
        self.history.confirm(later)
        self.assertEqual(json.loads(self.path("current").read_bytes())["request"], later)
        self.assertEqual(self.restored(first), b"a")
        self.assertEqual(self.restored(later), b"ab")
