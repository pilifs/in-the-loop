"""The private R2 adapter against a local stand-in. Invented bytes, no address, no real key."""
from contextlib import nullcontext
from dataclasses import replace
import gzip
from http.client import HTTPConnection, HTTPSConnection
from io import BytesIO
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import session_r2_fixture as local, test_session_archive as q101
from factory.base.places import scratch
from factory.services import session_archive_r2 as r2, session_events as cuts, session_journal
from factory.services.session_archive_store import Denied, LostReply, Retry, digest
import artifacts
import transfer_budget

layout = q101.layout


class Ended(BaseException):
    """The client's process is gone. No handler of the adapter sees this as a failed connection."""


class Slot(nullcontext):
    """Stands in for the host's transfer limit. One test uses the real one."""

    def __init__(self, *_, **how):
        super().__init__()
        self.record = {}


class R2(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(scratch("r2-case-")))
        self.enterContext(patch.dict(os.environ, session_journal._environment(self.home), clear=True))
        for name in ("getaddrinfo", "create_connection"):
            self.enterContext(patch("socket." + name, side_effect=AssertionError("no network")))
        for place in (artifacts.home(), artifacts.cache_home(), transfer_budget.home()):
            self.assertTrue(place.is_relative_to(self.home))
        self.limit = patch.object(transfer_budget, "budget", lambda: SimpleNamespace(admit=Slot))
        self.limit.start()
        self.addCleanup(patch.stopall)
        self.history = q101.History()
        self.store = self.enterContext(local.stand_in(self.home / "r2", layout()))
        self.assertEqual(self.store.names(), [])
        origin = self.origin()
        origin.prepare(origin.writer)
        self.store.requests()

    def origin(self, **how):
        return self.store.origin(layout(), self.history.view.repo, **how)

    def writer(self, **how):
        """A new one remembers nothing, like a new process."""
        origin = self.origin(**how)
        return r2.Writer(layout(), origin, origin.reader, origin.writer, self.history)

    def reader(self):
        origin = self.origin(writer=None)
        return r2.Reader(layout(), origin, origin.reader, self.history)

    def save(self, data, writer=None, lease=None, **fields):
        writer = writer or self.writer()
        request = self.history.request(data, **fields)
        lease = lease or writer.claim(60, request)
        writer.transfer(request, BytesIO(data), lease)
        self.history.confirm(request)
        return request

    def restored(self, request, **how):
        out = BytesIO()
        self.reader().restore(request, out, **how)
        return gzip.decompress(out.getvalue()) if how else out.getvalue()

    def pointer(self):
        return json.loads(self.store.object(self.store.one("current")))

    def ending(self, *steps):
        """A writer whose process ends right before it sends the last of these requests. It counts them once it is told to."""
        left = []

        def before(*request):
            if left and request == left[0]:
                left.pop(0)
                if not left:
                    raise Ended
        return self.writer(before=before), lambda: left.extend(steps)

    # What Q101 asks of an origin

    def test_append_and_every_earlier_cut_restore(self):
        payloads, writer = (b"one", b"one-two"), self.writer()
        first = self.history.request(payloads[0])
        lease = writer.claim(60, first)
        writer.transfer(first, BytesIO(payloads[0]), lease)
        self.history.confirm(first)
        second = self.save(payloads[1], writer, lease)
        rows = self.store.requests()
        self.assertEqual(sum(row[3] for row in rows if row[:3] == ("PUT", "parts", 200)), len(payloads[-1]))
        self.assertEqual([row[:2] for row in rows].count(("PUT", "current")), 3)   # one claim and two moves
        self.assertEqual(self.pointer()["head"]["request"], second)
        for request, data in zip((first, second), payloads):
            self.assertEqual(self.restored(request), data)
        self.assertEqual(self.restored(first, compressed=True), payloads[0])
        self.store.requests()
        self.assertEqual(writer.transfer(first, None, lease), self.reader().verified(first))
        self.assertNotIn("PUT", {row[0] for row in self.store.requests()})

    def finished_after(self, *steps, unrecorded=False):
        request = self.history.request(b"invented")
        writer, armed = self.ending(*steps)
        lease = writer.claim(60, request)
        armed()
        with self.assertRaises(Ended):
            writer.transfer(request, BytesIO(b"invented"), lease)
        self.assertEqual(self.store.names("receipts"), [])
        again = self.writer()
        if unrecorded:
            with self.assertRaisesRegex(Retry, "not recorded yet"):
                again._origin.get(again._reader, lease.key)
        again.transfer(request, None, again.claim(60, request))
        self.history.confirm(request)
        self.assertEqual(self.restored(request), b"invented")
        self.assertEqual([row[:3] for row in self.store.requests()].count(("PUT", "parts", 200)), 1)
        self.assertEqual(len(self.store.names("moves")), self.pointer()["sequence"])

    def test_a_stop_before_the_pointer_moves_is_finished_without_the_source(self):
        self.finished_after(("PUT", "current"))

    def test_a_stop_between_a_move_and_its_record_is_finished_without_the_source(self):
        self.finished_after(("PUT", "current"), ("PUT", "moves"), unrecorded=True)

    def test_a_stop_before_the_receipt_is_finished_without_the_source(self):
        self.finished_after(("PUT", "receipts"))

    # Owners in processes of their own

    def test_an_owner_replaced_during_its_transfer_stops_there(self):
        request, winner = self.history.request(b"held"), []

        def before(*sent):
            if winner == [None] and sent == ("PUT", "current"):
                winner[0] = self.writer()
                winner[0].transfer(request, None, winner[0].claim(60, request))
        writer = self.writer(before=before)
        lease = writer.claim(60, request)
        winner.append(None)
        with self.assertRaisesRegex(cuts.Conflict, "stale archive owner"):
            writer.transfer(request, BytesIO(b"held"), lease)
        self.history.confirm(request)
        self.assertEqual((self.restored(request), self.pointer()["owner"], self.pointer()["head"]["owner"]), (b"held", 2, 2))
        self.assertEqual(len(self.store.names("receipts")), 1)

    def move(self, writer, lease):
        writer._origin.put(writer._writer, lease.key, b"{}", expected=lease.version, lease=lease, check=lambda: None)

    def test_a_replaced_owner_in_another_process_is_refused_by_the_store_also_after_its_restart(self):
        request, writer = self.history.request(b"held"), self.writer()
        lease = writer.claim(60, request)
        self.store.start()

        def old(pause):
            writer._origin._connect = lambda: self.store.connect(lambda *sent: sent == ("PUT", "current") and pause())
            self.move(writer, lease)

        late = local.Client(old).paused()       # its lease is good and its pointer write is signed
        self.assertEqual(self.store.object(lease.key), lease.body)
        self.assertEqual(local.Client(lambda pause: self.writer().claim(60, request).generation).answer(), ["ok", 2])
        after = self.store.object(lease.key)
        self.store.restart()
        self.assertEqual(late.go().answer(), ["Conflict", "stale archive owner"])
        self.assertEqual(self.store.requests()[-1][:3], ("PUT", "current", 412))
        self.assertEqual(self.store.object(lease.key), after)

    def test_a_lease_that_ends_inside_the_store_changes_nothing(self):
        """The version is unchanged and nobody else claimed. The stand-in asks for the deadline where it writes."""
        request, writer = self.history.request(b"x"), self.writer()
        lease = writer.claim(30, request)
        self.store.start()
        self.store.fault("PUT", "current", "wait")
        with self.assertRaisesRegex(cuts.Conflict, "stale archive owner"):
            self.move(writer, lease)
        self.assertEqual([row[:3] for row in self.store.requests()][-1], ("PUT", "current", 403))
        self.store.restart()
        self.assertEqual(self.store.object(lease.key), lease.body)
        self.assertEqual(self.writer().claim(30, request).generation, 2)

    def test_two_processes_race_and_exactly_one_wins(self):
        request = self.history.request(b"raced")
        leases = [self.writer().claim(60, self.history.request(b"x", stream=30 + n)) for n in range(2)]
        name = "cuts-" + "0" * 64
        self.store.start()

        def claim(pause):
            return self.writer(before=lambda *sent: sent == ("PUT", "current") and pause()).claim(60, request).generation

        def create(n):
            def work(pause):
                origin = self.origin(before=lambda *sent: sent == ("PUT", "cuts") and pause())
                return origin.put(origin.writer, name, b"%d" % n, expected=None, lease=leases[n], check=lambda: None)
            return work

        for works, won in (([claim, claim], ["ok", 1]), ([create(0), create(1)], ["ok", None])):
            racing = [local.Client(work).paused() for work in works]
            for client in racing:
                client.go()
            answers = [client.answer() for client in racing]
            self.assertEqual(sorted(a[0] for a in answers), ["Conflict", "ok"])
            self.assertIn(won, answers)
        self.assertEqual(self.store.object(name), b"%d" % answers.index(["ok", None]))

    def test_a_lease_that_ran_out_stops_here_and_at_the_store_without_a_successor(self):
        request = self.history.request(b"late")
        writer = self.writer()
        lease = writer.claim(30, request)
        held = self.store.object(self.store.one("current"))

        def pause(*sent):
            if sent == ("PUT", "current"):
                self.store.set_clock(local.START + 30)      # signed in time, sent too late
        writer._origin._connect = lambda: self.store.connect(pause)
        self.store.requests()
        with self.assertRaisesRegex(cuts.Conflict, "stale archive owner"):
            writer.transfer(request, BytesIO(b"late"), lease)
        self.assertEqual([row[:3] for row in self.store.requests()][-1], ("PUT", "current", 403))
        with self.assertRaisesRegex(cuts.Conflict, "stale archive owner"):
            writer.transfer(request, BytesIO(b"late"), lease)
        self.assertEqual(self.store.requests(), [])
        self.assertEqual(self.store.object(self.store.one("current")), held)
        self.assertEqual(self.store.names("receipts"), [])
        again = self.writer()
        again.transfer(request, None, again.claim(30, request))
        self.assertEqual(self.pointer()["owner"], 2)

    def late_without_a_deadline(self, claimed):
        """What is left if R2 ignores the deadline."""
        self.store.set("no-deadlines")
        request = self.history.request(b"late")
        writer = self.writer()
        lease = writer.claim(30, request)

        def pause(*sent):
            if sent == ("PUT", "current"):
                self.store.set_clock(self.store.clock() + 30)
                if claimed:
                    self.writer().claim(30, request)
        writer._origin._connect = lambda: self.store.connect(pause)
        with self.assertRaises(cuts.Conflict):
            writer.transfer(request, BytesIO(b"late"), lease)
        following = self.writer().claim(30, request)
        self.assertEqual(following.generation, 2 + claimed)
        return json.loads(following.body)["head"]

    def test_without_a_deadline_at_the_store_the_successor_sees_a_late_move(self):
        self.assertEqual(self.late_without_a_deadline(False)["owner"], 1)

    def test_without_a_deadline_at_the_store_a_successor_still_prevents_a_late_move(self):
        self.assertIsNone(self.late_without_a_deadline(True))

    # Replies that are lost, wrong or missing

    def stored_once(self, request):
        self.history.confirm(request)
        self.assertEqual(self.restored(request), b"sent")
        stored = [row[1] for row in self.store.requests() if row[0] == "PUT" and row[2] in (0, 200)]
        self.assertEqual({k: stored.count(k) for k in stored}, dict(parts=1, cuts=1, receipts=1, current=2, moves=2))

    def test_a_write_whose_reply_was_lost_is_settled_by_reading(self):
        request = self.history.request(b"sent")
        writer = self.writer()
        lease = writer.claim(60, request)
        for kind in ("parts", "cuts", "current", "moves", "receipts"):
            self.store.fault("PUT", kind, "lose")
        self.store.requests()
        writer.transfer(request, BytesIO(b"sent"), lease)
        rows = [row[:2] for row in self.store.requests()]
        for at, (method, kind) in enumerate(rows):
            if method == "PUT":
                self.assertEqual((rows[at + 1], rows.count(("PUT", kind))), (("GET", "current" if kind != "moves" else kind), 1))
        self.assertEqual(self.store.object(r2._move(lease.key, lease.sequence)), lease.body)
        self.assertFalse([name for name in self.store.files if name.startswith("faults/")])
        self.history.confirm(request)
        self.assertEqual(self.restored(request), b"sent")

    def test_a_write_that_never_arrived_is_sent_again_by_the_same_request(self):
        request = self.history.request(b"sent")
        writer = self.writer()
        lease = writer.claim(60, request)
        for kind in ("parts", "cuts", "current", "receipts"):
            self.store.fault("PUT", kind, "drop")
            with self.assertRaises(LostReply):
                writer.transfer(request, BytesIO(b"sent"), lease)
        writer.transfer(request, None, lease)
        self.stored_once(request)

    def test_a_record_that_never_arrived_is_looked_for_and_then_written(self):
        request = self.history.request(b"sent")
        writer = self.writer()
        lease = writer.claim(60, request)
        self.store.fault("PUT", "moves", "drop")
        self.store.requests()
        writer.transfer(request, BytesIO(b"sent"), lease)
        rows = [row[:3] for row in self.store.requests()]
        moved = rows.index(("PUT", "current", 200))
        self.assertEqual(rows[moved + 1:moved + 6], [("GET", "moves", 404), ("GET", "current", 200), ("GET", "moves", 404),
                                                     ("PUT", "moves", 200), ("GET", "moves", 200)])
        self.history.confirm(request)
        self.assertEqual(self.restored(request), b"sent")

    def test_a_claim_whose_reply_was_lost_holds_the_stream(self):
        request = self.history.request(b"x")
        self.store.fault("PUT", "current", "lose")
        lease = self.writer().claim(60, request)
        self.assertEqual(self.store.object(self.store.one("current")), lease.body)
        self.store.fault("PUT", "current", "drop")
        with self.assertRaises(LostReply):
            self.writer().claim(60, request)
        self.assertEqual(self.writer().claim(60, request).generation, 2)

    def refused(self, kind, after, work):
        with self.assertRaises(cuts.Invalid if kind is Denied else cuts.Gap) as raised:
            work()
        self.assertEqual((type(raised.exception), getattr(raised.exception, "after", None)), (kind, after))

    def test_every_answer_says_what_may_happen_next(self):
        name = "parts-" + digest(b"checked")
        self.store.put(name, b"checked")
        writer = self.writer()
        lease, origin = writer.claim(60, self.history.request(b"x")), writer._origin
        for fault, kind, after in (("short", Retry, None), ("huge", cuts.Gap, None), ("weak", cuts.Gap, None), ("unnamed", cuts.Gap, None),
                                   ("403", Denied, None), ("404", Denied, None), ("429", Retry, 7), ("503", Retry, 7), ("500", Retry, None),
                                   ("307", cuts.Gap, None), ("412", cuts.Gap, None), ("501", cuts.Gap, None), ("drop", Retry, None)):
            with self.subTest("GET " + fault):
                self.store.fault("GET", "parts", fault)
                self.refused(kind, after, lambda: origin.get(origin.reader, name))
        other = "parts-" + "0" * 64
        for fault, kind, after in (("drop", LostReply, None), ("408", LostReply, None), ("409", LostReply, None), ("500", LostReply, None),
                                   ("503", LostReply, 7), ("429", Retry, 7), ("403", Denied, None), ("404", Denied, None),
                                   ("307", cuts.Gap, None), ("400", cuts.Gap, None), ("501", cuts.Gap, None)):
            with self.subTest("PUT " + fault):
                self.store.fault("PUT", "parts", fault)
                self.refused(kind, after, lambda: origin.put(origin.writer, other, b"x", expected=None, lease=lease, check=lambda: None))
        self.assertIsNone(self.store.object(other))

    def test_other_bytes_or_a_denied_readback_leave_no_receipt(self):
        request = self.history.request(b"checked")
        writer = self.writer()
        lease = writer.claim(60, request)
        for kind in ("parts", "cuts"):
            for fault, refusal in (("swap", cuts.Gap), ("403", Denied)):
                self.store.fault("GET", kind, fault)
                self.refused(refusal, None, lambda: writer.transfer(request, BytesIO(b"checked"), lease))
        self.assertEqual((self.store.names("receipts"), self.pointer()["head"]), ([], None))
        writer.transfer(request, None, lease)

    def test_an_inventory_is_whole_or_a_gap(self):
        for n in range(8):
            self.store.put("parts-" + digest(b"%d" % n), b"%d" % n)
        origin = self.origin()
        self.assertEqual([name for name, _ in origin.names(origin.reader, "parts")], self.store.names("parts"))
        self.assertEqual([row[0] for row in self.store.requests()].count("LIST"), 3)
        for fault in ("cut", "miscount", "drop", "403"):
            self.store.fault("LIST", "", fault)
            self.store.requests()
            with self.assertRaises((cuts.Gap, Denied)):
                list(origin.names(origin.reader, "parts"))
            self.assertLessEqual(len(self.store.requests()), 1)
        with patch.object(r2, "PAGES", 2), self.assertRaises(cuts.Gap):
            list(origin.names(origin.reader, "parts"))

    # Pointers and immutable objects

    def test_a_removed_or_older_pointer_is_found_without_any_memory(self):
        request = self.history.request(b"x")
        name, old, newest = None, None, None
        for _ in range(2):
            lease = self.writer().claim(60, request)
            name, old, newest = lease.key, newest, lease.body
        lease.version, writer = self.store.version(newest), self.writer()
        for body in (old, None):
            self.store.put(name, body) if body else self.store.remove(name)
            with self.assertRaisesRegex(cuts.Conflict, "stale archive owner"):
                writer._origin.put(writer._writer, name, b"{}", expected=lease.version, lease=lease, check=lambda: None)
            self.store.requests()
            for ask in (lambda w: w.claim(60, request), lambda w: w._origin.get(w._reader, name)):
                with self.assertRaisesRegex(cuts.Conflict, "disappeared or rolled back"):
                    ask(self.writer())
            self.assertEqual({row[1] for row in self.store.requests() if row[0] == "PUT"}, {"store"})
        self.store.put(name, r2.encode(dict(json.loads(newest), nonce="0" * 32)))
        with self.assertRaisesRegex(cuts.Conflict, "differs from the record"):
            self.writer().claim(60, request)
        self.store.put(name, newest)
        self.assertEqual(self.writer().claim(60, request).generation, 3)

    def test_a_pointer_that_moves_during_a_read_is_no_rollback(self):
        request = self.history.request(b"x")
        lease = self.writer().claim(60, request)
        moves = []

        def before(*sent):
            if sent == ("HEAD", "moves") and not moves:
                moves.append(self.writer().claim(60, request))
        origin = self.origin(before=before)
        with self.assertRaisesRegex(Retry, "moved during the read"):
            origin.get(origin.reader, lease.key)
        self.assertEqual(origin.get(origin.reader, lease.key), (None, moves[0].version))

    def test_after_an_outside_rollback_the_record_still_stops_the_old_owner(self):
        request = self.history.request(b"x")
        writer = self.writer()
        lease = writer.claim(60, request)
        name, held = lease.key, lease.body
        self.writer().claim(60, request)
        self.store.put(name, held)        # its If-Match is right again
        with self.assertRaisesRegex(cuts.Conflict, "another owner recorded"):
            writer._origin._advance(lease, None)
        with self.assertRaises(cuts.Conflict):
            self.writer().claim(60, request)

    def test_nothing_immutable_is_replaced(self):
        request = self.history.request(b"x")
        writer = self.writer()
        lease, origin = writer.claim(60, request), writer._origin
        for kind in ("parts", "cuts", "receipts"):
            name = f"{kind}-{digest(b'name')}"
            put = lambda body, expected=None: origin.put(origin.writer, name, body, expected=expected, lease=lease, check=lambda: None)
            put(b"first")
            with self.assertRaises(cuts.Conflict):
                put(b"other")
            with self.assertRaises(Denied):
                put(b"other", self.store.version(b"first"))
            self.assertEqual(origin.get(origin.reader, name)[0], b"first")
            origin.unchanged(origin.reader, name, digest(b"first"))
            self.store.put(name, b"First")
            for expected in (digest(b"first"), self.store.version(b"First")):
                with self.assertRaises(cuts.Gap):
                    origin.unchanged(origin.reader, name, expected)
        for condition in ({"if-match": None}, {"if-match": "*"}, {"if-none-match": '"x"'}):
            with self.assertRaises(Denied):
                origin._put("parts-" + "0" * 64, b"x", condition)

    # Which store and whose keys

    def test_a_wrong_destination_repository_duty_or_stream_sends_nothing(self):
        request = self.history.request(b"x")
        writer = self.writer()
        lease = writer.claim(60, request)
        elsewhere = self.history.request(b"y", stream=11, where=replace(layout().sessions, generation=2))
        another = self.history.request(b"z", stream=12)
        origin, other = writer._origin, writer.claim(60, another)
        foreign = self.store.origin(layout(), "f" * 32)
        self.store.requests()
        for refused in (lambda: writer.claim(60, elsewhere), lambda: writer.transfer(elsewhere, BytesIO(b"y"), lease),
                        lambda: writer.transfer(another, BytesIO(b"z"), lease), lambda: origin.claim(origin.reader, 60, lease.key),
                        lambda: r2.Writer(layout(), foreign, foreign.reader, foreign.writer, self.history).claim(60, request),
                        lambda: self.reader()._origin.claim(None, 60, lease.key), lambda: origin.get(origin.writer, lease.key),
                        lambda: origin.get(origin.reader, "moves-" + "0" * 64), lambda: origin.claim(origin.writer, 0, lease.key),
                        lambda: origin.put(origin.writer, other.key, b"{}", expected=other.version, lease=lease, check=lambda: None),
                        lambda: origin.put(origin.writer, lease.key, b"{}", expected=other.version, lease=lease, check=lambda: None),
                        lambda: origin.put(origin.reader, lease.key, b"{}", expected=lease.version, lease=lease, check=lambda: None)):
            with self.assertRaises((Denied, cuts.Conflict)):
                refused()
        self.assertEqual(self.store.requests(), [])

    def test_only_a_private_connection_to_the_configured_host_is_used(self):
        origin, sent = self.origin(), []

        class Plain(HTTPConnection):
            def request(self, *args, **how):
                sent.append(args)

        class Private(Plain, HTTPSConnection):
            pass

        for connection in (Plain(local.HOST, 443), Private("f" * 32 + ".r2.cloudflarestorage.com", context=local.NO_TLS),
                           Private(local.HOST, 8443, context=local.NO_TLS), None):
            origin._connect = lambda: connection
            with self.assertRaisesRegex(Denied, "not a private connection"):
                origin.get(origin.reader, "parts-" + "0" * 64)
        self.assertEqual((sent, self.store.requests()), ([], []))

    def test_a_bucket_that_is_not_the_approved_store_gets_one_read(self):
        request = self.history.request(b"x")
        name = "parts-" + "0" * 64
        moved = replace(layout(), sessions=replace(layout().sessions, bucket="fixture-elsewhere"))
        guessed = local.Key("reader-" + "guessed" * 2, "guess" * 8)
        for where, how in ((layout(2), {}), (moved, {}), (layout(), dict(reader=guessed))):
            origin = self.store.origin(where, self.history.view.repo, **how)
            with self.assertRaises(Denied):
                origin.get(origin.reader, name)
            self.assertEqual([row[:2] for row in self.store.requests()], [("GET", "store")])
        self.store.remove("store")
        with self.assertRaisesRegex(Denied, "no approved session store"):
            self.writer().claim(60, request)
        self.assertEqual(len(self.store.requests()), 1)
        self.store.put("objects-of-another", b"x")
        origin = self.origin()
        with self.assertRaisesRegex(Denied, "already holds"):
            origin.prepare(origin.writer)

    def test_a_copy_in_another_generation_does_not_count(self):
        request = self.save(b"kept")
        second = self.enterContext(local.stand_in(self.home / "second", layout(2)))
        origin = second.origin(layout(2), self.history.view.repo)
        origin.prepare(origin.writer)
        for name in self.store.names():
            if name != "store":
                second.put(name, self.store.object(name))
        second.requests()
        old = self.history.target(request)
        fresh = dict(old, descriptor=q101.ref(500), storeGeneration=2, permission=2)
        decision = self.history.event("CutPermission", target=fresh, allow=True, authority=q101.ref(25),
                                      binding=next(iter(self.history.view.bindings.values())),
                                      previous=self.history.view.permissions[old["cut"], "ordinary"])
        renewed = self.history.event("CutEffectRequested", decision=decision, descriptor=fresh["descriptor"])
        self.history.classes[fresh["descriptor"]] = "ordinary"
        writer = r2.Writer(layout(2), origin, origin.reader, origin.writer, self.history)
        with self.assertRaises(Denied):
            writer.verified(request)
        self.assertEqual(second.requests(), [])
        with self.assertRaises(cuts.Gap):
            writer.transfer(renewed, None, writer.claim(60, renewed))
        self.assertEqual(json.loads(second.object(writer.claim(60, renewed).key))["owner"], 2)

    def test_a_store_that_ignores_conditions_gets_no_claim(self):
        request, before = self.history.request(b"x"), self.store.object("store")
        for trait in ("ignores if-none-match", "ignores if-match"):
            self.store.set(trait)
            with self.assertRaisesRegex(cuts.Gap, "conditional pointer writes unavailable"):
                self.writer().claim(60, request)
            self.store.take(trait)
            self.assertEqual((self.store.names(), self.store.object("store")), (["store"], before))

    def test_the_store_itself_refuses_a_write_with_the_readers_key(self):
        writer = self.writer(reader=local.WRITE, writer=local.READ)
        with self.assertRaisesRegex(Denied, "refused the access key"):
            writer.claim(60, self.history.request(b"x"))
        self.assertEqual(self.store.names(), ["store"])

    def test_the_configuration_names_everything_and_shows_no_key(self):
        repo, sessions = self.history.view.repo, layout().sessions
        good = dict(layout=layout(), repo=repo, host=local.HOST, reader=local.READ, writer=local.WRITE)
        config = r2.Private(**good)
        for hidden in (local.HOST, *(half for key in (local.READ, local.WRITE) for half in (key.name, key.secret))):
            self.assertNotIn(hidden, repr(config))
        for wrong in (dict(layout=None), dict(repo=None), dict(host="localhost"), dict(host="pub-1.r2.dev"), dict(host=local.HOST + ":80"),
                      dict(reader=None), dict(writer=local.READ), dict(writer="x"),
                      *(dict(layout=replace(layout(), sessions=replace(sessions, bucket=taken))) for taken in sorted(r2.TAKEN))):
            with self.subTest(wrong), self.assertRaises(Denied):
                r2.Private(**{**good, **wrong})
        for half in ("", None, "short", "has a space in the middle"):
            with self.assertRaises(Denied):
                r2.Key(half, "x" * 20)
        with self.assertRaises(TypeError):
            r2.Origin(config)
        with self.assertRaises(Denied):
            r2.Origin(config, None)

    # Time, authority and the host's limits

    def test_a_withdrawal_before_the_pointer_write_stops_it(self):
        request = self.history.request(b"x")

        def before(*sent):
            if sent == ("GET", "cuts"):
                self.history.withdraw(request)
        writer = self.writer(before=before)
        lease = writer.claim(60, request)
        self.store.requests()
        with self.assertRaises(Denied):
            writer.transfer(request, BytesIO(b"x"), lease)
        self.assertEqual([row[1] for row in self.store.requests() if row[0] == "PUT"], ["parts", "cuts"])

    def test_every_request_takes_a_slot_of_the_host_and_none_waits_for_ever(self):
        self.limit.stop()
        self.writer().claim(60, self.history.request(b"x"))
        lines = [json.loads(line) for path in transfer_budget.home().glob("requests-*.jsonl") for line in path.read_text().splitlines()]
        rows = self.store.requests()
        self.assertEqual([(line["method"], line["bytes"]) for line in lines],
                         [(row[0], row[3] if row[0] == "PUT" else row[4]) for row in rows])
        self.assertEqual({line["endpoint"] for line in lines}, {"r2:fixture-sessions"})
        self.assertEqual({line["outcome"] for line in lines}, {"ok", "absent", "exists"})
        origin, budget = self.origin(), transfer_budget.budget()
        with patch.object(budget, "admit", side_effect=transfer_budget.Busy) as admit, self.assertRaises(Retry):
            list(origin._names(""))
        self.assertGreater(admit.call_args.kwargs["size"], budget.settings["large_bytes"])      # it leaves a slot to the small ones
        with patch.object(budget, "settings", dict(budget.settings, requests=1)), budget.admit("other", "GET"):
            with patch.object(r2, "PATIENCE", 0), self.assertRaisesRegex(Retry, "no transfer slot"):
                origin.get(origin.reader, "parts-" + "0" * 64)
        self.assertEqual(self.store.requests(), [])

    def test_the_signature_agrees_with_the_published_example(self):
        """AWS's example of a query string with a deadline. The stand-in checks the same rule with code of its own."""
        key = r2.Key("AKIA" + "IOSFODNN7" + "EXAMPLE", "wJalrXUtnFEMI" + "/K7MDENG/" + "bPxRfiCY" + "EXAMPLEKEY")
        line = r2.sign(key, "GET", "examplebucket.s3.amazonaws.com", "/test.txt", {}, {}, 1369353600, 86400, region="us-east-1")
        self.assertEqual(line.rpartition("=")[2], "aeeed9bbccd4d02ee5c0109b86d86835" + "f995330da4c265957d157751f604d404")


if __name__ == "__main__":
    unittest.main()
