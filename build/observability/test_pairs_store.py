"""Invented data in temporary stores. Nothing here uses an operator's source."""
from contextlib import closing
from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from factory import ROOT
from factory.base.refs import encoded
from factory.operational import database, follow, maintenance, pairs, pairs_capture, pairs_checkpoint, pairs_policy as policy, pairs_refresh
from factory.operational import pairs_wire as wire
from build.observability.test_pairs_wire import example
from build.observability.test_source import fixture
from cost_tier import cost
from build.checks.own_git import setUpModule  # noqa: E402, F401
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))

SCOPE = "3"*32
ACCESS = policy.Permit(SCOPE, "4"*32, "fixture", "5"*64)


class Unsynced(sqlite3.Connection):
    def execute(self, sql, *args):
        return super().execute(sql.replace("synchronous=FULL", "synchronous=OFF"), *args)


def no_disk(test):
    """These tests are about refusals, not about a power failure. With every wait for the disk they take over 0.2 s on a busy
    machine, the quick run leaves them out (lib/tools/quick_tests.py), and nothing guards the access rules in a normal commit."""
    connect = sqlite3.connect
    test.enterContext(patch.object(os, "fsync"))
    test.enterContext(patch.object(sqlite3, "connect", lambda *args, **options: connect(*args, factory=Unsynced, **options)))


class Publication(unittest.TestCase):
    def setUp(self):
        no_disk(self)
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.cfg = database.Config(self.base / "demo.sqlite", ("writer",), 60)
        self.db = self.enterContext(database.scratch())
        self.instance = database.instance(self.db)
        database.enable_pairs(self.db)

    def publish(self, board):
        return pairs.publish(self.db, self.cfg, ACCESS, self.instance, wire.encode(dict(board, scope=SCOPE)))

    def read(self):
        with self.db:
            self.db.execute("BEGIN")
            return pairs.snapshot(self.db, self.cfg, ACCESS)[0]

    def test_exact_limit_and_obsolete_chunks_are_replaced_together(self):
        doc = full_board(scope=SCOPE)
        self.assertEqual(len(wire.encode(doc)), wire.MAX_BYTES)
        self.publish(doc)
        self.assertEqual(self.read(), doc)
        self.assertEqual(pairs.next_version(self.db, self.cfg, ACCESS), (doc["epoch"], doc["version"]+1))
        self.assertRaises(ValueError, wire.encode, full_board(size=wire.MAX_BYTES+1))
        small = dict(example("06-empty"), scope=SCOPE)
        self.publish(small)
        self.assertEqual(self.read(), small)
        self.assertEqual(self.db.execute("SELECT count(*) FROM pair_fragment").fetchone(), (1,))
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO pair_fragment VALUES('other', ?)",
                            (encoded(dict(type="pair_fragment", version=1, data="a"*16384)),))

    def test_failure_during_swap_and_rollback_of_the_database_do_not_leak_the_old_epoch(self):
        self.publish(example("06-empty"))
        old = self.read()
        for table in database.PAIR_TABLES:
            self.db.execute(f"CREATE TEMP TRIGGER abort BEFORE INSERT ON {table} BEGIN SELECT RAISE(ABORT,'stop'); END")
            with self.assertRaises(sqlite3.IntegrityError):
                self.publish(example("08-eleven"))
            self.assertFalse(self.db.in_transaction)
            self.assertRaises(ValueError, self.read)
            self.db.execute("DROP TRIGGER abort")
            self.publish(old)
            self.assertEqual(old, self.read())
        before = self.enterContext(closing(sqlite3.connect(":memory:")))
        self.db.backup(before)  # Restoring with deserialize() sometimes crashed the whole test process.
        for _ in range(2):
            pairs.failed(self.db, self.cfg)
            self.assertRaises(ValueError, self.read)
            self.assertEqual(pairs.next_version(self.db, self.cfg, ACCESS), (old["epoch"], old["version"]+1))
        # Neither the store from before the failure nor one with another history can go on in that epoch or show it.
        before.backup(self.db)
        self.assertRaises(ValueError, self.read)
        self.publish(dict(old, version=old["version"]+1))
        before.backup(self.db)
        self.assertRaises(ValueError, self.read)
        self.assertNotEqual(pairs.next_version(self.db, self.cfg, ACCESS)[0], old["epoch"])
        pairs.failed(self.db, self.cfg)
        self.assertFalse(pairs.witness(self.cfg).exists())

    # guards: esc-49d1b8e54f1044bf81d1cc9809e574c0 esc-891ae29607bc471dbc0f4b6f18b43c20
    def test_the_next_publication_reclaims_only_its_interrupted_witness(self):
        self.publish(example("06-empty"))
        old = self.read()
        new = dict(old, version=old["version"]+1)
        unrelated = self.base / "tmp-other"
        unrelated.write_bytes(b"other writer")
        original = set(self.base.iterdir())

        # Leave exactly the bytes a kill would leave between file sync and rename.
        with patch.object(os, "replace", side_effect=OSError), patch.object(Path, "unlink"):
            self.assertRaises(OSError, self.publish, new)
        pending, = set(self.base.iterdir()) - original
        self.assertEqual(self.read(), old)
        self.assertEqual(len(policy.read(pending, 72, private=True)), 64)
        self.publish(new)
        self.assertEqual(set(self.base.iterdir()), original)
        self.assertEqual(self.read(), new)

        # A stop can precede the first write or interrupt retirement as well.
        for prefix in (b"", b"ret", b"retired:abc"):
            pending.touch(mode=0o600)
            pending.write_bytes(prefix)
            pairs.failed(self.db, self.cfg)
            self.assertRaises(ValueError, self.read)
            self.assertFalse(pending.exists())
            self.publish(new)
        # Zeros after a power cut, a copy with another mode or a link must not keep the board away.
        def copied():
            pending.write_bytes(b"0"*64)
            pending.chmod(0o644)

        for leave in (lambda: pending.write_bytes(bytes(64)), copied, lambda: pending.symlink_to(unrelated),
                      lambda: os.link(unrelated, pending)):
            leave()
            self.publish(new)
            self.assertEqual(self.read(), new)
            self.assertEqual(set(self.base.iterdir()), original)
            self.assertEqual(unrelated.read_bytes(), b"other writer")
            self.assertEqual(pairs.witness(self.cfg).stat().st_mode & 0o777, 0o600)

    def test_missing_extra_and_corrupt_fragments_and_older_tool_rebuild(self):
        for sql in ("DELETE FROM pair_fragment",
                    "UPDATE pair_fragment SET key='wrong' || key",
                    "UPDATE pair_fragment SET doc=json_set(doc,'$.data','eA==')",
                    "UPDATE pair_manifest SET doc=json_set(doc,'$.count',4)",
                    "INSERT INTO pair_fragment SELECT 'other',doc FROM pair_fragment LIMIT 1"):
            self.publish(example("08-eleven"))
            self.db.execute(sql)
            self.assertRaises(ValueError, self.read)
        self.publish(example("06-empty"))
        with self.db:
            self.db.execute("BEGIN")
            database.renew(self.db)
        self.assertRaises(ValueError, self.read)
        self.assertNotEqual(pairs.next_version(self.db, self.cfg, ACCESS)[0], example("06-empty")["epoch"])

    def test_a_failed_pair_refresh_never_stops_ordinary_ingestion_or_retries_at_every_wake(self):
        refresh = pairs_refresh.Refresh(self.base, self.cfg, ACCESS.writer)
        self.publish(example("06-empty"))
        self.read()
        with patch.object(policy, "permit", side_effect=policy.Denied()) as check:
            refresh.tick(self.db)
            self.assertRaises(ValueError, self.read)  # Never the last good board.
            refresh.tick(self.db)
            self.assertEqual(check.call_count, 1)
            self.assertEqual(refresh.state, "unavailable")
            self.assertGreater(refresh.wait_time(60), 13)
            refresh.due = 0
            refresh.tick(self.db)
            self.assertEqual(check.call_count, 2)

    # guards: esc-f34d871877c048079cac7676f42746e3
    def test_follow_services_pairs_between_writer_transitions(self):
        # A continuously advancing backlog, of the writer or of the briefing after it, with no socket requests or wakeups.
        from factory.operational import local, local_inputs

        # The child can answer one second after each scheduled start.
        now = 0
        publications = []

        def ready(reader, once):
            self.assertFalse(self.db.in_transaction)
            if not once and now == reader.start_time:
                return False
            board = dict(example("06-empty"), scope=SCOPE, epoch=reader.epoch, version=reader.serial,
                         checkedAtMs=reader.checked, expiresAtMs=reader.checked+60000)
            os.pwrite(reader.buffer.fileno(), wire.encode(board), 0)
            return True

        def backlog(*args, check):
            nonlocal now
            for now in range(1, 51):
                check()
                if now in (1, 16, 31, 46):
                    board = self.read()
                    publications.append((board["version"], board["checkedAtMs"]))

        session = Mock(paths=(), withheld=None, **{"remaining.return_value": 0, "wait_time.side_effect": lambda interval: interval})
        with (patch.object(follow, "Code") as code, patch.object(follow.source, "path"),
              patch.object(local, "Session", return_value=session), patch.object(local_inputs, "Tracker"),
              patch.object(local_inputs, "watch", return_value=()),
              patch.object(follow.source, "repository", return_value=ACCESS.writer),
              patch.object(database, "config", return_value=self.cfg),
              patch.object(database, "writer") as writer, patch.object(database, "checkpoint"),
              patch.object(follow.wake, "watch"), patch.object(follow.query, "read", return_value={}),
              patch.object(follow.project, "catch_up") as ledger,
              patch.object(pairs_refresh, "time", monotonic=lambda: now),
              patch.object(pairs, "now", side_effect=lambda: 1000+1000*now),
              patch.object(policy, "permit", return_value=ACCESS),
              patch.object(subprocess, "Popen") as spawn,
              patch.object(pairs_refresh.Refresh, "ready", ready)):
            spawn.return_value.poll.return_value = 0
            spawn.return_value.stdin.write.side_effect = len
            writer.return_value.__enter__.return_value = self.db
            for busy, following in ((ledger, False), (ledger, True), (session.refresh, True)):
                publications.clear()
                now = 0
                ledger.side_effect = session.refresh.side_effect = None
                busy.side_effect = backlog
                code.return_value.verify.reset_mock()
                stream = follow.ingest(self.base, pairs=True, follow=following, briefing=busy is not ledger)
                try:
                    self.assertEqual(next(stream), {})
                finally:
                    stream.close()
                with self.subTest(backlog="writer" if busy is ledger else "briefing", follow=following):
                    if following:
                        first = publications[0][0]
                        self.assertEqual(publications, [(first, 1000), (first+1, 16000), (first+2, 31000), (first+3, 46000)])
                        self.assertGreaterEqual(code.return_value.verify.call_count, 50)  # Still at every event.
                    else:
                        self.assertEqual(publications, [(1, 1000)] * 4)

    def test_checkpoint_is_optional_bound_to_its_publication_and_appended_atomically(self):
        from build.observability.test_pairs_board import PAIR, desk, pairs_board

        def open_checkpoint(permit=ACCESS):
            checkpoint = pairs_checkpoint.Checkpoint(self.db, self.cfg, permit)
            self.enterContext(checkpoint.file)
            return checkpoint

        def restored(permit=ACCESS):
            return pairs_checkpoint.resume(open_checkpoint(permit).fd, permit.work, "source")

        def observe(reader, previous, cut):
            _, version = pairs.next_version(self.db, self.cfg, ACCESS)
            board = pairs_board.board(cut, desk.LINE_OUTSIDE, scope=SCOPE, epoch=epoch, version=version,
                                      checked=1000, expires=61000)
            pairs_checkpoint.send(reader.fd, "source", previous, cut)
            update = reader.update(board)
            pairs.publish(self.db, self.cfg, ACCESS, self.instance, wire.encode(board), checkpoint=update)
            return self.read()

        # A board made by the previous version has no checkpoint. Keep its grant and epoch.
        self.publish(example("06-empty"))
        epoch, version = pairs.next_version(self.db, self.cfg, ACCESS)
        self.assertIsNone(restored())
        cut = replace(PAIR, repository=ACCESS.work)
        prefix = replace(cut, bindings=())
        board = observe(open_checkpoint(), None, cut)
        self.assertEqual((board["epoch"], board["version"]), (epoch, version))
        self.assertEqual(restored(), prefix)
        granted = replace(ACCESS, stamp="6"*64, scope="7"*32)  # A new grant or a changed hold.
        self.assertEqual(restored(granted), prefix)
        self.assertNotEqual(pairs.next_version(self.db, self.cfg, granted)[0], epoch)
        self.assertIsNone(restored(replace(ACCESS, work="8"*32)))
        self.assertIsNone(pairs_checkpoint.resume(open_checkpoint().fd, ACCESS.work, "restored"))

        def chunks():
            return self.db.execute("SELECT * FROM pair_checkpoint ORDER BY key").fetchall()

        first = chunks()
        reader = open_checkpoint()
        observe(reader, prefix, cut)
        self.assertEqual(chunks(), first)
        more = replace(cut, seq=5, head="c"*64, events=cut.events+(desk.status(5, state="working"),))
        observe(reader, prefix, more)
        self.assertEqual(chunks()[:-1], first)
        self.assertEqual(restored(), replace(more, bindings=()))
        before = chunks()
        self.db.execute("CREATE TEMP TRIGGER stop BEFORE INSERT ON pair_fragment BEGIN SELECT RAISE(ABORT,'stop'); END")
        later = replace(more, seq=6, head="d"*64, events=more.events+(desk.status(6, state="waiting"),))
        self.assertRaises(sqlite3.IntegrityError, observe, reader, more, later)
        self.assertEqual(chunks(), before)
        self.assertIsNone(restored())  # The independent witness no longer matches.
        self.assertRaises(ValueError, self.read)

    # guards: esc-964b965f94a64b50910c38c531ee632c
    def test_restarted_child_checks_the_anchor_and_never_reuses_the_saved_board(self):
        from factory.operational import source
        from build.observability.test_pairs_board import JournalReader, desk, evidence

        home = self.base / "journal"
        home.mkdir()
        for name in ("home", "ends"):
            (home / name).touch()
        work, authority = JournalReader(), desk.authority()
        installed = self.enterContext(patch.object(policy, "tool", return_value="one"))

        def restart():
            work.cursors.clear()
            epoch, version = pairs.next_version(self.db, self.cfg, ACCESS)
            checkpoint = pairs_checkpoint.Checkpoint(self.db, self.cfg, ACCESS)
            request = f"{version} 1000 {time.monotonic()+10}\n".encode()
            with (checkpoint.file, patch.object(database, "config", return_value=self.cfg),
                  patch.object(policy, "journal_home", return_value=home), patch.object(policy, "permit", return_value=ACCESS),
                  patch.object(source, "repository", return_value=ACCESS.writer),
                  patch.object(evidence.itl_work, "Work", return_value=work),
                  patch.object(evidence, "LocalAuthority", return_value=authority),
                  patch.object(pairs_capture.signal, "setitimer"), patch.object(sys, "stdin", Mock(buffer=[request])),
                  patch.object(os, "write"), os.fdopen(os.memfd_create("fixture"), "w+b") as target):
                pairs_capture._serve(self.base, ACCESS.stamp, epoch, target.fileno(), checkpoint.fd)
                payload = target.read()
                pairs.publish(self.db, self.cfg, ACCESS, self.instance, payload, checkpoint=checkpoint.update(wire.decode(payload)))
            return self.read()["rounds"][0]

        work.append("PairAssigned", seat="INK", team="ink", round="ink-4", role="worker")
        self.assertEqual(restart()["integration"], "unreported")
        self.assertEqual(set(work.cursors), {0})
        work.append("PairHandoff", member=work.member, phase="one", state="handoff", base=desk.BASE, revision=desk.REV)
        work.head = "b"*64
        self.assertEqual(restart()["integration"], "accepted")
        self.assertEqual(set(work.cursors), {1})
        # An update outside selection invalidates a partial read, but the
        # completed publication already established these immutable facts.
        with patch.object(pairs_checkpoint, "implementation", return_value="other-code"):
            self.assertEqual(restart()["integration"], "accepted")
            self.assertEqual(set(work.cursors), {2})
        authority.receipt.return_value = None
        authority.ancestor.return_value = False
        self.assertEqual(restart()["integration"], "outside")
        self.assertEqual(set(work.cursors), {2})
        old = work.owner
        work.owner, work.head = "pairs/session/"+"b"*64, "c"*64
        self.assertIsNone(restart()["incoming"])
        self.assertEqual(set(work.cursors), {2})
        work.owner, work.head = old, "d"*64
        work.events[-1]["event"]["data"]["state"] = "working"
        self.assertIsNone(restart()["incoming"])
        self.assertEqual(set(work.cursors), {0, 2})  # The anchor differed. Retry from the beginning.
        def later(row, kind, select=evidence.select):
            fact = select(row, kind)
            return replace(fact, state="blocked") if kind == "PairHandoff" else fact

        work.append("PairBoundary", member=work.member, point="checkpoint")  # The anchor itself stays the same.
        work.head = "e"*64
        restart()
        self.assertEqual(set(work.cursors), {2})
        with patch.object(evidence, "select", later):  # A landing changes what a report means.
            self.assertEqual(restart()["seats"][0]["progress"], "blocked")
            self.assertEqual(set(work.cursors), {0})
        restart()
        self.assertEqual(set(work.cursors), {0})
        restart()
        self.assertEqual(set(work.cursors), {3})
        with patch.object(evidence.pairing, "ROLES", ("reviewer",)):
            self.assertRaises(ValueError, restart)  # The original assignment is no longer admissible.
            self.assertEqual(set(work.cursors), {0})
        installed.return_value = "two"
        restart()
        self.assertEqual(set(work.cursors), {0})
        for damage in ("DELETE FROM pair_checkpoint", "UPDATE pair_checkpoint SET doc=json_set(doc,'$.data',42)",
                       "UPDATE pair_checkpoint SET doc=replace(doc,'ink-4','ink-5')",
                       "UPDATE pair_checkpoint SET doc=replace(doc,'working','waiting')", "DROP TABLE pair_checkpoint"):
            self.db.execute(damage)
            row = restart()
            self.assertEqual((row["label"], row["seats"][0]["progress"]), ("ink-4", "working"))
            self.assertEqual(set(work.cursors), {0})
        (home / "ends").rename(home / "old-ends")
        (home / "ends").touch()
        self.assertIsNone(restart()["incoming"])
        self.assertEqual(set(work.cursors), {0})
        work.events.pop()
        self.assertIsNone(restart()["incoming"])
        self.assertEqual(set(work.cursors), {0, 3})
        with patch.object(evidence, "history", side_effect=evidence.Moved) as moving:
            self.assertRaises(pairs_capture.Unstable, restart)
        self.assertEqual(moving.call_count, pairs_capture.ATTEMPTS)  # Reading everything would not calm the journal.
        with patch.object(pairs_checkpoint, "identity", side_effect=["before", "after"]):
            self.assertRaises(ValueError, restart)

    # guards: esc-6fda19d16b7d46c79d1c02404924b977
    def test_a_full_read_yields_an_unservable_prefix_and_resumes_at_the_safe_event(self):
        from factory.operational import source
        from build.observability.test_pairs_board import JournalReader, desk, evidence

        home = self.base / "journal"
        home.mkdir()
        for name in ("home", "ends"):
            (home / name).touch()
        work = JournalReader()
        work.append("PairAssigned", seat="INK", team="ink", round="ink-4", role="worker")
        for state in ("working", "testing", "working", "testing", "waiting"):
            work.append("PairHandoff", member=work.member, phase="one", state=state)
        work.append("PairBoundary", member=work.member, point="checkpoint")
        timer = Mock()
        self.enterContext(patch.object(pairs_checkpoint, "implementation", return_value="initial-code"))
        self.enterContext(patch.object(pairs_capture, "selection", return_value="initial-reader"))

        def attempt(pause):
            work.cursors.clear()
            timer.monotonic.return_value = 0
            def ask(*questions):
                if pause:
                    timer.monotonic.return_value = 7
                return work.ask(*questions)

            with (patch.object(database, "config", return_value=self.cfg),
                  patch.object(policy, "journal_home", return_value=home), patch.object(policy, "permit", return_value=ACCESS),
                  patch.object(policy, "tool", return_value="fixture"), patch.object(source, "repository", return_value=ACCESS.writer),
                  patch.object(evidence.itl_work, "Work", return_value=Mock(**{"ask.side_effect": ask})),
                  patch.object(evidence, "LocalAuthority", return_value=desk.authority()), patch.object(evidence, "PAGE", 2),
                  patch.object(pairs_capture, "time", timer), patch.object(pairs_capture.signal, "setitimer"),
                  patch.object(sys, "stdin", Mock(buffer=[b"1 1000 10\n"])), patch.object(os, "write") as ack,
                  os.fdopen(os.memfd_create("fixture"), "w+b") as target):
                epoch, serial = pairs.next_version(self.db, self.cfg, ACCESS)
                store = pairs_checkpoint.Checkpoint(self.db, self.cfg, ACCESS)
                with store.file:
                    pairs_capture._serve(self.base, ACCESS.stamp, epoch, target.fileno(), store.fd)
                    if pause:
                        self.assertEqual(os.fstat(target.fileno()).st_size, 0)
                        ack.assert_called_once_with(1, b"~")
                        pairs.reading(self.db, self.cfg, ACCESS, self.instance, epoch, serial, store.update(None))
                        self.assertRaises(ValueError, self.read)
                        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM pair_fragment").fetchone(), (0,))
                    else:
                        ack.assert_called_once_with(1, b"+")
                        payload = target.read()
                        pairs.publish(self.db, self.cfg, ACCESS, self.instance, payload, checkpoint=store.update(wire.decode(payload)))
                        board = self.read()
                        self.assertEqual((board["version"], board["rounds"][0]["seats"][0]["progress"]), (1, "blocked"))
                        self.assertEqual(board["rounds"][0]["seats"][0]["boundary"], "checkpoint")
                        checkpoint = pairs.sealed(self.db, self.cfg)["checkpoint"]
                        self.assertEqual((checkpoint["head"], checkpoint["seq"]), (work.head, len(work.events)))

        def kept():
            return pairs.sealed(self.db, self.cfg)["reading"]["count"]

        attempt(True)
        # The boundary at 7 was in the first reply, but the second page of handoffs still has event 4.
        self.assertEqual(set(work.cursors), {0})
        first = pairs.sealed(self.db, self.cfg)
        self.assertEqual((first["serial"], kept()), (0, 3))
        current = first["reading"]["implementation"]
        with patch.object(pairs_checkpoint, "implementation", side_effect=[current, "replaced"]):
            self.assertRaises(ValueError, attempt, True)
        self.assertEqual(pairs.sealed(self.db, self.cfg), first)
        # Changed code, a changed reader, damage and a journal without the last event that was read all start over.
        event = work.events[2]["event"]
        for change in (patch.object(pairs_checkpoint, "implementation", return_value="other-code"),
                       patch.object(pairs_capture, "selection", return_value="new-reader"),
                       patch.object(pairs_checkpoint, "identity", return_value="restored"),
                       patch.dict(event, id="f"*64), patch.dict(event["data"], state="blocked")):
            with change:
                attempt(True)
                self.assertEqual((min(work.cursors), kept()), (0, 3))
            attempt(True)
            self.assertEqual((min(work.cursors), kept()), (0, 3))
        self.db.execute("UPDATE pair_checkpoint SET doc=replace(doc,'ink-4','ink-5')")
        attempt(True)
        self.assertEqual((set(work.cursors), kept()), ({0}, 3))
        # New entries between attempts leave the covered history intact.
        work.append("Other")
        work.append("PairHandoff", member=work.member, phase="two", state="working")
        work.head = "2"*64
        attempt(True)
        self.assertEqual((set(work.cursors), kept()), ({3}, 5))
        # A head change alone and an append during paging also preserve the cursor.
        work.head = "3"*64
        ask = work.ask

        def growing(*questions):
            answer = ask(*questions)
            if "list" in questions[-1]:
                work.append("Other")
                work.head = "4"*64
            return answer

        with patch.object(work, "ask", side_effect=growing):
            attempt(True)
        self.assertEqual((set(work.cursors), kept()), ({5}, 8))
        # The last position is event 9, since the unrelated event at 8 was not saved.
        work.append("PairHandoff", member=work.member, phase="two", state="blocked")
        work.head = "5"*64
        attempt(False)
        self.assertEqual(set(work.cursors), {9})
        self.assertNotIn("reading", pairs.sealed(self.db, self.cfg))
        self.assertEqual(self.read()["epoch"], first["epoch"])

    def test_child_pins_one_journal_directory_and_passes_only_immutable_history(self):
        from build.observability.test_pairs_board import PAIR, desk
        from factory.operational import source

        home = self.base / "journal"
        home.mkdir()
        def requests():
            for version in (1, 2, 3):
                if version == 3:
                    home.rename(home.with_name("previous"))
                    home.mkdir()  # Same ID, restored into a different directory.
                yield f"{version} 1000 {time.monotonic()+10}\n".encode()

        with (patch.object(database, "config", return_value=self.cfg),
              patch.object(policy, "journal_home", return_value=home),
              patch.object(policy, "permit", return_value=ACCESS),
              patch.object(source, "repository", return_value=ACCESS.writer),
              patch.object(pairs_capture.evidence, "LocalAuthority"),
              patch.object(pairs_capture, "capture", return_value=(PAIR, desk.LINE_OUTSIDE)) as read,
              patch.object(pairs_capture.signal, "setitimer"),
              patch.object(sys, "stdin", Mock(buffer=requests())),
              patch.object(os, "write") as acknowledge,
              os.fdopen(os.memfd_create("fixture"), "w+b") as target):
            self.assertRaises(ValueError, pairs_capture._serve, self.base, ACCESS.stamp, "1"*32, target.fileno())
            self.assertEqual([call.args[-1] for call in read.call_args_list], [None, replace(PAIR, bindings=())])
            self.assertEqual(acknowledge.call_count, 2)
            self.assertEqual(wire.decode(target.read())["version"], 2)

    def test_child_deadline_and_last_instant_to_publish_a_finished_capture(self):
        for age, finished, state in ((9999, False, None), (10000, False, "unavailable"),
                                     (24999, True, "published"), (25000, True, "unavailable")):
            elapsed = 0
            with (self.subTest(age=age), patch.object(pairs_refresh, "time", monotonic=lambda: elapsed / 1000),
                  patch.object(pairs, "now", side_effect=lambda: 1000 + elapsed),
                  patch.object(policy, "permit", return_value=ACCESS), patch.object(subprocess, "Popen") as spawn,
                  patch.object(pairs_refresh.select, "poll") as poll, patch.object(os, "killpg"),
                  pairs_refresh.Refresh(self.base, self.cfg, ACCESS.writer) as reader):
                child = spawn.return_value
                child.stdin.write.side_effect = len
                child.poll.return_value = None
                reader.start(self.db)
                self.assertEqual(float(child.stdin.write.call_args.args[0].split()[-1]), 10)
                poll.return_value.poll.return_value = [1] if finished else []
                if finished:  # The child answered on time. Only the writer was busy.
                    child.stdout.read.return_value = b"+"
                    board = dict(example("06-empty"), scope=SCOPE, epoch=reader.epoch, version=reader.serial,
                                 checkedAtMs=1000, expiresAtMs=61000)
                    os.pwrite(reader.buffer.fileno(), wire.encode(board), 0)
                elapsed = age
                reader.tick(self.db)
                self.assertEqual((reader.state, reader.pending), (state, state is None))
                if state == "published":
                    self.assertEqual(self.read(), board)
                elif state == "unavailable":
                    self.assertRaises(ValueError, self.read)

    def test_a_finished_reading_waits_for_a_busy_ingester_and_a_failed_one_is_repeated_soon_once(self):
        def tick(age, code=0):
            refresh.child, refresh.buffer = Mock(), os.fdopen(os.memfd_create("board"), "w+b")
            refresh.pending = True
            checked = pairs.now() - age*1000
            board = dict(example("06-empty"), scope=SCOPE, checkedAtMs=checked, expiresAtMs=checked+60000)
            refresh.buffer.write(wire.encode(board))
            refresh.buffer.flush()
            refresh.start_time, refresh.checked = time.monotonic() - age, checked
            refresh.epoch, refresh.serial, refresh.due = board["epoch"], board["version"], time.monotonic() + 15
            refresh.access, refresh.instance = ACCESS, self.instance
            with patch.object(refresh, "ready", return_value=True, side_effect=OSError if code else None):
                refresh.tick(self.db)
            self.assertFalse(refresh.pending)
            refresh.close()
            return refresh.state, round(refresh.wait_time(60))

        refresh = pairs_refresh.Refresh(self.base, self.cfg, ACCESS.writer)
        with patch.object(policy, "permit", return_value=ACCESS):
            self.assertEqual([tick(1), tick(20), tick(26), tick(0, 1), tick(1), tick(0, 1)],
                             [("published", 15), ("published", 15), ("unavailable", 2), ("unavailable", 15),
                              ("published", 15), ("unavailable", 2)])

    def test_a_saved_part_hides_the_board_and_the_next_attempt_follows_at_once(self):
        from build.observability.test_pairs_board import PAIR

        def tick(answer):
            def child(args, **_):
                # A reading from zero has begun, so the board from before is gone already.
                self.assertRaises(ValueError, self.read)
                if answer:
                    pairs_checkpoint.send(int(args[-2]), "source", None, PAIR, partial_code="code")
                out, into = os.pipe()
                os.write(into, answer)
                os.close(into)
                return Mock(stdin=Mock(write=len), stdout=os.fdopen(out, "rb", 0), **{"poll.return_value": 0})

            refresh.due = 0
            with patch.object(pairs_refresh.subprocess, "Popen", side_effect=child):
                refresh.tick(self.db, once=True)
            self.assertRaises(ValueError, self.read)
            self.assertIsNone(refresh.child)
            return refresh.state, round(refresh.wait_time(60))

        self.publish(example("01-open"))
        self.read()
        refresh = pairs_refresh.Refresh(self.base, self.cfg, ACCESS.writer)
        with patch.object(policy, "permit", return_value=ACCESS):
            # A failure gets one early repeat, and again one after progress. It doesn't cost what was saved.
            self.assertEqual([tick(b""), tick(b"~"), tick(b"")], [("unavailable", 2), ("reading", 0), ("unavailable", 2)])
        self.assertEqual(pairs.sealed(self.db, self.cfg)["reading"]["count"], len(PAIR.events))


class Collection(unittest.TestCase):
    @cost("tool")
    @unittest.skipUnless(shutil.which("itl"), "needs the installed ITL reader")
    def test_independent_synthetic_journal_survives_repeats_and_rebuild(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        root = base / "demo"
        self.enterContext(patch.dict(os.environ, XDG_STATE_HOME=str(base / "state"), ITL_HOOKS="off"))
        for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR"):
            os.environ.pop(name, None)
        fixture(root)
        (root / ".itl/events").mkdir(parents=True)
        shutil.copy(ROOT / ".itl/operational-store.toml", root / ".itl")
        shutil.copy(ROOT / ".itl/events/pairs.toml", root / ".itl/events")
        for args in (["init"], ["kinds", "update", "--by", "service:fixture"]):
            subprocess.run(["itl", "work", *args], cwd=root, check=True, stdout=subprocess.DEVNULL)
        cfg = database.config(root)
        database.init(cfg)
        with database.reader(cfg) as db:
            self.assertFalse(database.has_pairs(db))
        self.assertEqual(next(follow.ingest(root, pairs=True))["state"], "pairs-unavailable")
        work, identity = policy.installation(root, cfg)
        permit = dict(contract=wire.CONTRACT, scope=SCOPE, generation="f"*32, installation=identity,
                      audience="fixture", aliases=policy.ALIASES, kept="strict", work=work, writer="fixture")
        policy.replace_file(cfg.path.parent / "pairs-access.json", encoded(permit).encode())
        def observe():
            result = next(follow.ingest(root, pairs=True))
            self.assertIn("producer", result)
            with database.reader(cfg) as db:
                db.execute("BEGIN")
                return pairs.snapshot(db, cfg, policy.permit(root, cfg))[0]
        first, second = observe(), observe()
        self.assertEqual((first["state"], first["rounds"]), ("complete", []))
        self.assertEqual(first["epoch"], second["epoch"])
        self.assertEqual(first["version"]+1, second["version"])
        self.assertEqual(maintenance.run(root)["state"], "agrees")
        self.assertEqual(maintenance.run(root, rebuild=True)["state"], "rebuilt")
        self.assertNotEqual(observe()["epoch"], first["epoch"])


def full_board(size=262_144, **metadata):
    """A made-up publication at the exact byte boundary, without padding the JSON."""
    board = dict(example("01-open"), **metadata)
    row = board["rounds"][0]
    board["rounds"] = []
    ids = iter(range(10_000))
    for _ in range(64):
        copy = deepcopy(row)
        copy["label"] = "A"
        copy["actions"] = []
        for item in (copy, *copy["seats"]):
            item["id"] = f"{next(ids):032x}"
        board["rounds"].append(copy)
    remaining = size - len(wire.encode(board))
    sample = dict(id="f" * 32, material="e" * 32, reason="review", seat="a" * 32)
    width = len(json.dumps(sample, separators=(",", ":")))
    for _ in range(48):
        for current in board["rounds"]:
            cost = width + bool(current["actions"])
            if remaining >= cost:
                current["actions"].append(dict(sample, id=f"{next(ids):032x}", seat=current["seats"][1]["id"]))
                remaining -= cost
    for current in board["rounds"]:
        extra = min(remaining, 31)
        current["label"] += "a" * extra
        remaining -= extra
    assert remaining == 0
    return board
