"""The daily copy, of made-up journals: one is whole if its tip counts the bytes of its events."""
from compression import zstd
import contextlib
from datetime import datetime, timedelta, timezone
import fcntl
from functools import partial
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base import decided  # noqa: E402
from factory.services import backup  # noqa: E402
import artifacts  # noqa: E402
import held_results  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402

NOON = datetime(2026, 12, 23, 12, tzinfo=timezone.utc)
ONE, TWO = "1" * 64, "2" * 64
SHARED, OLDER = "a" * 32, "b" * 32


def named(day: int, problem: str = "") -> str:
    return f"itl-{NOON + timedelta(days=day):%Y%m%dT%H%M%SZ}{problem}.tar.zst"


def head(events: str) -> dict:
    return {"next": len(events), "sha256": hashlib.sha256(events.encode()).hexdigest()}


def record(journal: Path, events: str) -> None:
    """As a writer does it: the events grow in place, and the tip is replaced."""
    journal.mkdir(parents=True, exist_ok=True)
    (journal / "events").write_text(events)
    (journal / "new").write_text(json.dumps({"head": head(events)}))
    (journal / "new").replace(journal / "tip")


def slot(ends: dict, packs=()) -> bytes:
    """One of the two in the file that says how far a journal counts. A pack is the number of blocks of events up to its end."""
    if packs:
        ends = {**ends, "packs": [{"sha256": str(n) * 64, "bytes": 1, "events": n, "payloads": 0} for n in packs]}
    tip = json.dumps(ends)
    return f'{{"sha256":"{hashlib.sha256(tip.encode()).hexdigest()}","tip":{tip}}}'.encode().ljust(4096, b"\0")


def record_in_one_file(journal: Path, events: str, payloads: str, *, confirmed: bool = True, packs=()) -> None:
    """The same in the second format: both files grow in place, and then one of the two slots says how far they count. All
    packed events have the same letter."""
    journal.mkdir(parents=True, exist_ok=True)
    (journal / "tip").write_text(json.dumps({"head": {"next": 0}, "pending": [], "this history needs a newer itl": 2}))
    begin = max(packs, default=0) * 65536
    (journal / (f"events-{begin}" if begin else "events")).write_text(events)
    (journal / "payloads").write_text(payloads)
    turn = backup.confirmed(journal).get("turn", 0) + 1
    whole = "x" * begin + events
    if not (journal / "ends").exists():
        (journal / "ends").write_bytes(bytes(8192))
    if confirmed:
        with (journal / "ends").open("r+b") as file:
            file.seek(4096 * (turn % 2))
            file.write(slot({"turn": turn, "head": head(whole), "events": len(whole), "payloads": len(payloads)}, packs))


def frame(body: bytes) -> bytes:
    return len(body).to_bytes(4, "little") + body + hashlib.sha256(body).hexdigest().encode()


def share(journal: Path, entries: str, packs=()) -> list[tuple[int, bytes]]:
    """A shared journal with an entry for each letter, which begins with the digest of the one before, and with packs as `itl
    work pack` writes them. Returns where each entry ends, and its digest."""
    text, found, size = b"", [], backup.BLOCK["events"]
    for entry in ("header", *entries):
        text += frame(text[-64:] + entry.encode())
        found.append((len(text), text[-64:]))
    journal.mkdir(parents=True, exist_ok=True)
    meta = journal.stat()
    (journal / "home").write_text(json.dumps(dict(path=str(journal), device=meta.st_dev, inode=meta.st_ino)))
    for first, last in zip((0, *packs), packs):
        data, table = b"what it is", b""
        for block in range(first, last):
            packed = zstd.compress(text[block * size:][:size])
            table += len(data).to_bytes(8, "little") + hashlib.sha256(packed).digest()
            data += packed
        (journal / f"pack-{str(last) * 64}").write_bytes(data + table + len(data).to_bytes(8, "little"))
    begin = max(packs, default=0) * size
    (journal / (f"events-{begin}" if begin else "events")).write_bytes(text[begin:])
    (journal / "ends").write_bytes(slot({"turn": 1, "head": {"next": len(entries), "sha256": text[-64:].decode()}, "events": len(text)}, packs).ljust(8192, b"\0"))
    return found


def asked(words, where, copy, *, expected=None) -> str:
    check = words[:3] == ["itl", "history", "check"]
    if not check and words[:3] != ["itl", "events", "changes"]:
        return ""
    folder = Path(words[-1])
    ends = backup.confirmed(folder)
    sizes = backup.growing(ends) if ends else {"events": json.loads((folder / "tip").read_bytes())["head"]["next"]}
    if any((folder / name).stat().st_size != size for name, size in sizes.items()):
        return "damaged"
    if any(not (folder / f"pack-{pack['sha256']}").exists() for pack in ends.get("packs", ())):
        return "a pack is missing"
    begin = ends["packs"][-1]["events"] * 65536 if ends.get("packs") else 0
    text = "x" * begin + (folder / next(iter(sizes))).read_text()
    return "" if check or any(head(text[:n])["sha256"] == words[4] for n in range(begin, len(text) + 1)) else "unknown"


def ledger(root, folder, rows=1) -> None:
    with contextlib.closing(sqlite3.connect(folder / "events.sqlite")) as copy:
        copy.execute("CREATE TABLE events (n)")
        copy.executemany("INSERT INTO events VALUES (?)", [(n,) for n in range(rows)])
        copy.commit()


class Copies(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.itl, self.places = self.tmp / "itl", [self.tmp / "a", self.tmp / "b"]
        for place in self.places:
            place.mkdir()
        record(self.itl / ONE, "first.")
        record(self.itl / TWO, "other.")
        self.enterContext(mock.patch.object(backup, "writer", ledger))
        self.enterContext(mock.patch.object(backup, "asked", asked))

    def save(self, day: int) -> list[str]:
        return backup.save(self.tmp, self.itl, self.places, NOON + timedelta(days=day))[1]

    def test_cleanup_keeps_unrelated_hidden_files_and_only_removes_interrupted_work(self):
        place = self.tmp / "itl-backups"
        place.mkdir(mode=0o700)
        left = place / ".itl-backup-abcd1234"
        left.mkdir()
        (left / ".unfinished").touch()
        keep = [place / ".keep", place / ".git" / "config", place / ".itl-backup-abcdefgh" / "notes"]
        for path in keep:
            path.parent.mkdir(exist_ok=True)
            path.write_text("unrelated")
        (place / ".itl-backup-12345678").symlink_to(keep[1].parent)
        with (mock.patch.object(backup, "state", return_value=self.tmp), mock.patch.object(os, "umask"),
              mock.patch.object(backup, "save", side_effect=OSError("stopped")), self.assertRaisesRegex(OSError, "stopped")):
            backup.main([])
        self.assertFalse(left.exists())
        self.assertTrue(all(path.read_text() == "unrelated" for path in keep))

    def test_a_repeat_at_the_same_second_does_not_replace_the_first_copy(self):
        self.assertEqual(self.save(0), [])
        before = [(place / named(0)).read_bytes() for place in self.places]
        record(self.itl / TWO, "other.later.")
        self.assertTrue(self.save(0))
        self.assertEqual(before, [(place / named(0)).read_bytes() for place in self.places])

    def test_each_journal_is_copied_as_it_was_at_one_moment(self):
        journal, held = self.itl / ONE, backup.held
        (journal / "queue").mkdir()
        (journal / "queue/event").write_text("second.")

        @contextlib.contextmanager
        def released(folder, *how):
            with held(folder, *how):
                with self.assertRaises(BlockingIOError), held(folder, fcntl.LOCK_EX | fcntl.LOCK_NB):
                    pass
                yield
            if folder == journal:    # a writer gets the lock and moves the waiting event into the journal
                record(journal, "first.second.")
                (journal / "queue/event").unlink()
        with mock.patch.object(backup, "held", released):
            self.assertEqual(self.save(0), [])
        with tarfile.open(self.places[1] / named(0)) as tar:
            self.assertEqual([tar.extractfile(f"itl/{ONE}/{name}").read() for name in ("events", "queue/event")], [b"first.", b"second."])

    def test_a_journal_with_one_file_for_all_payloads_is_copied_up_to_what_was_confirmed(self):
        journal, held = self.itl / ONE, backup.held
        record_in_one_file(journal, "first.", "a")
        record_in_one_file(journal, "first.second.", "ab")
        record_in_one_file(journal, "first.second.torn", "abc", confirmed=False)

        @contextlib.contextmanager
        def goes_on(folder, *how):
            with held(folder, *how):
                yield
            if folder == journal:    # the next writer cuts what was not confirmed, and writes over a slot
                record_in_one_file(journal, "first.second.third.", "abd")
        with mock.patch.object(backup, "held", goes_on):
            self.assertEqual(self.save(0), [])
        with tarfile.open(self.places[0] / named(0)) as tar:
            self.assertEqual([tar.extractfile(f"itl/{ONE}/{name}").read() for name in ("events", "payloads")], [b"first.second.", b"ab"])
        self.assertEqual(backup.events(journal), len("first.second.third."))
        self.assertEqual(self.save(1), [])
        # An older slot counts if the newest one is torn. Without the right name in its tip this is the first format again.
        with (journal / "ends").open("r+b") as file:
            file.seek(4096 * (backup.confirmed(journal)["turn"] % 2) + 100)
            file.write(b"torn")
        self.assertEqual(backup.events(journal), len("first.second."))
        # The right digest in another place does not count, since itl would refuse that slot.
        tip = json.dumps({"turn": 9, "head": head("first."), "events": 6})
        digest = hashlib.sha256(tip.encode()).hexdigest()
        for slot, found in (f'{{"sha256":"{digest}","tip":{tip}}}', json.loads(tip)), (f'{{"sha256":"{"0" * 64}","was":"{digest}","tip":{tip}}}', {}):
            self.assertEqual(backup.ends(b"", slot.encode().ljust(8192, b"\0")), found)
        record(journal, "first.second.third.")
        self.assertEqual((backup.confirmed(journal), self.save(2)), ({}, []))

    def test_only_the_largest_confirmed_event_stream_triggers_one_warning(self):
        journal = self.itl / ONE
        def warnings(limit):
            with mock.patch.object(backup, "WARN_BYTES", limit), contextlib.redirect_stderr(io.StringIO()) as said:
                with tarfile.open(fileobj=io.BytesIO(), mode="w") as tar:
                    self.assertEqual(backup.pack(tar, self.itl), [])
            return said.getvalue().splitlines()

        self.assertEqual(backup.WARN_BYTES, 300_000_000)
        self.assertEqual(warnings(6), [])  # Two six-byte journals.
        self.assertEqual(len(warnings(5)), 1)
        # Only the short tail needs to exist for this size check.
        record_in_one_file(journal, "", "payload")
        blocks, tail = divmod(backup.WARN_BYTES, backup.BLOCK["events"])
        pack = dict(sha256="a" * 64, bytes=1, events=blocks, payloads=0)
        (journal / ("pack-" + pack["sha256"])).write_bytes(b"X")
        for extra in (0, 1):
            (journal / f"events-{blocks * backup.BLOCK['events']}").write_bytes(b"x" * (tail + extra) + bytes(256))
            data = slot(dict(turn=1, events=backup.WARN_BYTES + extra, payloads=7, packs=[pack]))
            (journal / "ends").write_bytes(data.ljust(8192, b"\0"))
            self.assertEqual(warnings(backup.WARN_BYTES), ["warning: largest journal has 300,000,001 event bytes before compression (over 300 MB)"] if extra else [])

    def test_a_compressed_journal_is_copied_with_the_packs_that_it_names(self):
        journal, held = self.itl / ONE, backup.held
        for pack in "123":
            (journal / f"pack-{pack * 64}").write_text(pack)
        record_in_one_file(journal, "first.", "a", packs=(1, 2))
        record_in_one_file(journal, "first.torn", "a", packs=(1, 2), confirmed=False)

        @contextlib.contextmanager
        def packed_again(folder, *how):
            with held(folder, *how):
                yield
            if folder == journal and (journal / f"pack-{'1' * 64}").exists():    # one new pack for both, and new files after it
                record_in_one_file(journal, "second.", "a", packs=(3,))
                for old in (f"pack-{'1' * 64}", f"pack-{'2' * 64}", "events-131072"):
                    (journal / old).unlink()
        with mock.patch.object(backup, "held", packed_again):
            self.assertEqual(self.save(0), [])
        with tarfile.open(self.places[0] / named(0)) as tar:
            self.assertEqual([tar.extractfile(f"itl/{ONE}/{name}").read() for name in ("events-131072", f"pack-{'1' * 64}", f"pack-{'2' * 64}")], [b"first.", b"1", b"2"])
        self.assertIn("no longer goes on", self.save(1)[0])

        # Both slots can be intact but one write behind. The original files
        # can change on unlock, including the part of the payloads past the slot.
        extra = frame(b"another group")
        tail = journal / "events-196608"
        with tail.open("ab") as file:
            file.write(extra)
        (journal / "payloads").write_bytes(b"ab")

        @contextlib.contextmanager
        def recovered(folder, *how):
            with held(folder, *how):
                yield
            if folder == journal:
                tail.write_bytes(b"second.")
                (journal / "payloads").write_bytes(b"a")
        with mock.patch.object(backup, "held", recovered):
            self.assertIn("journal needs recovery", self.save(2)[0])
        with tarfile.open(self.places[0] / named(2, ".problem")) as tar:
            self.assertEqual(tar.extractfile(f"itl/{ONE}/{tail.name}").read(), b"second." + extra)
            self.assertEqual(tar.extractfile(f"itl/{ONE}/payloads").read(), b"ab")

    def test_a_shared_journal_is_copied_up_to_what_was_confirmed_and_one_of_an_older_itl_whole(self):
        journal, older, held = self.itl / "repositories" / SHARED, self.itl / "repositories" / OLDER, backup.held
        share(journal, "a")
        first = (journal / "events").read_bytes()
        for path in (journal / "rows-3/tip", journal / "waiting/req.wait", older / "home", older / "journal/CURRENT", older / "rows-2/tip"):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(dict(path=str(self.tmp), device=self.tmp.stat().st_dev, inode=self.tmp.stat().st_ino)))

        @contextlib.contextmanager
        def goes_on(folder, *how):
            with held(folder, *how):
                yield
            if folder == journal:
                (journal / "events").write_bytes(first + b"second")
        with mock.patch.object(backup, "held", goes_on):
            self.assertIn("legacy work journal", self.save(0)[0])
        with tarfile.open(self.places[0] / named(0, ".problem")) as tar:
            names = {name.removeprefix("itl/repositories/").replace(SHARED, "one").replace(OLDER, "two")
                     for name in tar.getnames() if name.startswith("itl/repositories/")}
            self.assertEqual(tar.extractfile(f"itl/repositories/{SHARED}/events").read(), first)
        self.assertEqual(names, {"one", "one/ends", "one/events", "one/home", "two", "two/home", "two/journal",
                                 "two/journal/CURRENT", "two/rows-2", "two/rows-2/tip"})
        older.rename(self.tmp / "old-format")
        # Space set aside for the next write is harmless. A group that fits
        # there can be a confirmed one whose slot was lost in a power cut.
        more = journal / "events"
        more.write_bytes(first + bytes(128))
        self.assertEqual(self.save(1), [])
        content = first + frame(b"entry")
        more.write_bytes(content)
        self.assertIn("journal needs recovery", self.save(2)[0])
        with tarfile.open(self.places[0] / named(2, ".problem")) as tar:
            self.assertEqual(tar.extractfile(f"itl/repositories/{SHARED}/events").read(), content)

    # guards: esc-6fa9dd18d28d47a8a02a5797b7f04d62
    def test_a_shared_journal_that_was_replaced_is_a_problem_however_many_entries_it_has(self):
        journal, last = self.itl / "repositories" / SHARED, self.tmp / "last"
        with mock.patch.dict(backup.BLOCK, events=100):
            share(journal, "abc")
            with tarfile.open(last, "w") as tar:
                self.assertEqual(backup.pack(tar, self.itl), [])
            for entries, packs, whole in (("abc", (), True), ("abcd", (), True), ("abcd", (3, 5), True),    # it grew, and was compressed
                                          ("ab", (), False), ("abx", (), False), ("abxyz", (5,), False)):    # an older one was put back
                share(journal, entries, packs)
                self.assertEqual(backup.shrunk(last, self.tmp), [] if whole else [f"{SHARED[:8]}: no longer goes on from the last good copy, last"], entries)
            journal.rename(self.tmp / "away")
            self.assertEqual(backup.shrunk(last, self.tmp), [f"{SHARED[:8]}: gone since the last good copy, last"])

        # The old digest crosses from a pack into the growing file at
        # byte 430 for abc, then at byte 602 for abcd. Only d changes.
        with mock.patch.dict(backup.BLOCK, events=86):
            share(journal, "abc")
            self.assertEqual(self.save(0), [])
            share(journal, "abcd", (5,))
            self.assertEqual(self.save(1), [])
            pinned = backup.previous(self.places)
            self.assertEqual(pinned, self.places[0] / named(1))
            good = pinned.read_bytes()
            for day, changed in enumerate(("abcx", "abcxy"), 2):
                share(journal, changed, (7,))
                self.assertEqual(self.save(day), [f"{SHARED[:8]}: no longer goes on from the last good copy, {pinned.name}"])
                self.assertEqual(backup.previous(self.places), pinned)
                for place in self.places:
                    self.assertEqual((place / named(1)).read_bytes(), good)
                    self.assertTrue((place / named(day, ".problem")).is_file())

    def test_the_digest_behind_an_entry_is_found_in_the_file_in_any_pack_and_across_two_blocks(self):
        journal = self.itl / "repositories" / SHARED
        with mock.patch.dict(backup.BLOCK, events=100):
            for packs in (), (1,), (3, 5), (2, 3, 9):
                found = share(journal, "abcdefgh", packs)
                self.assertEqual([(end, backup.closing(journal, backup.confirmed(journal), end)) for end, _ in found], found)

    def test_after_a_restore_the_damaged_folder_is_saved_but_no_longer_live(self):
        self.assertEqual(self.save(0), [])
        old = self.itl / (ONE + ".back")
        record(old, "damaged")
        (old / "tip").write_bytes(b"?")
        self.assertEqual(self.save(1), [])
        with tarfile.open(self.places[0] / named(1)) as tar:
            self.assertEqual(tar.extractfile(f"itl/{ONE}.back/events").read(), b"damaged")
        old.rename(self.tmp / "kept")
        self.assertEqual(self.save(2), [])

    def test_a_journal_that_is_just_being_made_is_no_problem(self):
        new, held = self.itl / ("3" * 64), backup.held
        new.mkdir()

        @contextlib.contextmanager
        def after_its_writer(folder, *how):
            if folder == new:    # it held the lock, and is done now
                record(new, "first.")
            with held(folder, *how):
                yield
        (new / "events").write_text("fir")
        with mock.patch.object(backup, "held", after_its_writer):
            self.assertEqual(self.save(0), [])

    def test_a_lost_event_or_journal_is_a_problem_until_it_is_back_and_no_copy_goes(self):
        self.assertEqual(self.save(-40), [])
        self.assertEqual(self.save(0), [])
        record(self.itl / ONE, "fir")    # whole, but shorter
        (self.itl / TWO).rename(self.tmp / "away")
        for day in (1, 2):
            said = self.save(day)
            self.assertEqual([line[:9] for line in said], ["1" * 8 + ":", "2" * 8 + ":"])
            self.assertIn("no longer goes on", said[0])
            self.assertIn("gone", said[1])
        kept = [named(-40), named(0), named(1, ".problem"), named(2, ".problem")]
        for place in self.places:
            self.assertEqual(sorted(os.listdir(place)), kept)
        record(self.itl / ONE, "first.third.")
        (self.tmp / "away").rename(self.itl / TWO)
        self.assertEqual(self.save(3), [])

    def test_the_other_disk_catches_a_lost_journal_after_losing_the_first_disk(self):
        self.assertEqual(self.save(0), [])
        self.places[0].rename(self.tmp / "lost")
        self.places[0].mkdir()
        (self.itl / ONE).rename(self.tmp / "away")
        for day in (1, 2):
            self.assertIn("gone since the last good copy", self.save(day)[0])
        self.assertTrue((self.places[1] / named(0)).is_file())
        self.assertTrue((self.places[0] / named(2, ".problem")).is_file())
        (self.tmp / "away").rename(self.itl / ONE)
        self.assertEqual(self.save(3), [])

    # guards: esc-48d98205c4184aaf856110086b6be5b4
    def test_the_journals_are_copied_whatever_happens_to_the_rest(self):
        self.assertEqual(self.save(0), [])
        (self.places[0] / named(0)).write_bytes(b"damaged since")
        with mock.patch.object(backup, "writer", side_effect=sqlite3.DatabaseError("malformed")):
            said = self.save(1)
        self.assertCountEqual([line.partition(":")[0] for line in said],
                              ["the old writer's store", "the writer's ledger", "the copy could not be tried"])
        for place in self.places:
            with tarfile.open(place / named(1, ".problem")) as tar:
                self.assertEqual(tar.extractfile(f"itl/{ONE}/events").read(), b"first.")

    def test_a_damaged_journal_an_empty_ledger_or_a_full_place_is_a_problem(self):
        (self.itl / ONE / "events").write_text("first")
        with mock.patch.object(backup, "writer", lambda root, folder: ledger(root, folder, rows=0)):
            self.assertEqual(self.save(0), ["11111111: damaged", "the writer's ledger: it is empty"])
        record(self.itl / ONE, "first.")
        self.places[1] = self.tmp / "file"
        self.places[1].write_text("no folder")
        self.assertRegex(" ".join(self.save(1)), "^[^ ]*/file: ")
        self.assertEqual(sorted(os.listdir(self.places[0])), [named(0, ".problem"), named(1, ".problem")])


class Names(unittest.TestCase):
    def test_reused_inode_needs_the_same_creation_time(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            git = folder / ".git"
            git.mkdir()
            info = git.lstat()
            (folder / "home").write_text(json.dumps(dict(path=str(git), device=info.st_dev, inode=info.st_ino,
                                                          born=1_123_456_789)))
            with mock.patch.object(backup, "birth_ns", side_effect=[1_123_456_789, 1_123_456_790, None]):
                self.assertEqual(backup.work_location(folder, folder), "")
                self.assertIn("different", backup.work_location(folder, folder))
                self.assertIn("unavailable", backup.work_location(folder, folder))
            meta = mock.Mock(st_dev=3, st_ino=7, st_birthtime_ns=None)
            with mock.patch.object(subprocess, "run") as lookup:
                lookup.return_value.returncode = 0
                lookup.return_value.stdout = "3 7 1 1970-01-01 00:00:01.123456789 +0000"
                self.assertEqual(backup.birth_ns(git, meta), 1_123_456_789)
                meta.st_ino = 8
                self.assertIsNone(backup.birth_ns(git, meta))
                lookup.side_effect = FileNotFoundError()
                self.assertIsNone(backup.birth_ns(git, meta))


    def test_an_invalid_date_or_a_folder_cannot_count_as_the_latest_copy(self):
        with tempfile.TemporaryDirectory() as state, mock.patch.object(backup, "state", return_value=Path(state)):
            self.assertEqual(backup.known(), [])
            folder = Path(state) / "itl-backups"
            folder.mkdir()
            (folder / named(-1)).touch()
            (folder / named(0)).mkdir()
            (folder / "itl-20260229T120000Z.tar.zst").touch()
            self.assertEqual(backup.known(), [named(-1)])

    def test_two_weeks_and_the_first_copy_of_each_month_stay(self):
        early, others = named(59).replace("T12", "T11"), ["notes.txt", named(1, ".problem")]
        names = [*map(named, range(60)), early]
        stay = {*names} - backup.spare([*names, *others])
        self.assertEqual(sorted(stay), sorted(map(named, (0, 9, 40, *range(46, 60)))))
        self.assertFalse(backup.spare(others))
        first = named(0).replace("T12", "T11")
        self.assertFalse(backup.spare([first, named(0)]))

    def test_somebody_is_told_when_the_last_good_copy_is_old_or_a_newer_one_has_a_problem(self):
        for names in ([named(-1)], [named(-9, ".problem"), named(-1)]):
            self.assertEqual(backup.overdue(names, named(-1), NOON), [])
        for names in ([], ["notes.txt"]):    # nobody has set this up, or every copy is gone
            self.assertEqual([len(backup.overdue(names, away, NOON)) for away in ("", named(0))], [0, 1])
        for names, since in (([named(-3)], " since 20 Dec 12:00Z"), ([named(-1), named(0, ".problem")], " since 22 Dec 12:00Z"), ([named(0, ".problem")], "")):
            [said] = backup.overdue(names, max(backup.good(names), default=""), NOON)    # the archive has the last good one, so it is not to blame
            self.assertIn(f"no good backup of itl's journals on this machine{since}. ", said)

    def test_private_history_explains_only_the_late_archive_warning(self):
        with mock.patch.object(backup, "private_history", return_value=True) as private:
            self.assertEqual(backup.overdue([named(0)], named(-1), NOON), [])
            private.assert_not_called()
            local, away = backup.overdue([named(-2)], named(-3), NOON)
            self.assertIn("systemctl", local)
            self.assertIn("since 20 Dec 12:00Z", away)
            self.assertIn("intentionally kept on this machine", away)
            self.assertNotIn("systemctl", away)
            self.assertIn("private history", backup.overdue([named(0)], "", NOON)[0])
            private.side_effect = backup.Problem("private detail")
            failed = backup.overdue([named(0)], named(-3), NOON)
            private.side_effect, private.return_value = None, False
            self.assertEqual(failed, backup.overdue([named(0)], named(-3), NOON))
            self.assertIn("systemctl", failed[0])
            self.assertNotIn("private detail", failed[0])

    @mock.patch.object(backup, "private_history", return_value=False)
    def test_somebody_is_told_when_the_archive_has_no_recent_copy(self, private):
        self.assertEqual([backup.overdue([named(-1), named(0)], away, NOON) for away in (named(0), named(-1))], [[], []])
        for away, since in ((named(-2), " since 21 Dec 12:00Z"), ("", "")):
            [said] = backup.overdue([named(-1), named(0)], away, NOON)
            self.assertIn(f"no verified backup of itl's journals in the private archive{since}. ", said)
        self.assertEqual(len(backup.overdue([named(-3)], named(-4), NOON)), 2)
        for logical, name in ((f"itl-backups/{named(0)}", named(0)), ("itl-backups/itl-20261200T120000Z.tar.zst", ""), (None, "")):
            with mock.patch.object(artifacts, "last_verified", return_value=logical):
                self.assertEqual(backup.archived(), name)


class Unsynced(sqlite3.Connection):
    """No test has to survive a power cut, and the syncs took nearly all of the time."""
    def __init__(self, *where, **how):
        super().__init__(*where, **how)
        self.execute("PRAGMA synchronous=OFF")

    def execute(self, sql, *values):
        return super().execute(sql.replace("synchronous=FULL", "synchronous=OFF"), *values)


class Archived(unittest.TestCase):
    """To the private archive and back, with folders in place of its store."""
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.object(sqlite3, "connect", partial(sqlite3.connect, factory=Unsynced)))
        self.enterContext(mock.patch.object(os, "fsync", lambda fd: None))
        self.enterContext(mock.patch.object(artifacts, "SMALL_MAX", 1000))
        self.enterContext(mock.patch.dict(os.environ, {
            "ITL_ORIGINALS_STORE": f"dir:{self.tmp / 'store'}", "ITL_ORIGINALS_RESERVE": "0", "ITL_TRANSFERS_HOME": str(self.tmp / "transfers")}))
        os.environ.pop("ITL_ORIGINALS_OFF", None)
        self.machine("this")
        self.place = self.tmp / "itl-backups"
        self.place.mkdir(mode=0o700)
        self.enterContext(mock.patch.object(backup, "state", return_value=self.tmp))
        self.enterContext(mock.patch.object(os, "umask"))
        self.kick = self.enterContext(mock.patch.object(artifacts, "kick"))
        self.holds = self.enterContext(mock.patch.object(held_results, "holds", return_value=[]))
        self.barrier = self.enterContext(mock.patch("factory.landing.commit_writer.Authority"))
        self.barrier.return_value.mode.return_value = {}

    def machine(self, name: str) -> None:
        os.environ.update(ITL_ORIGINALS_HOME=str(self.tmp / name / "archive"), ITL_ORIGINALS_CACHE=str(self.tmp / name / "cache"))

    def run_on(self, day: int, *problems: str) -> tuple[int, str]:
        """A run of the service whose copy is made up. It isn't small, so it is stored as it is, like a real one."""
        def save(root, itl, places, now):
            (self.place / named(day, ".problem" if problems else "")).write_bytes(b"\x28\xb5\x2f\xfd" + os.urandom(5000))
            return "a copy", list(problems)
        with mock.patch.object(backup, "save", save), contextlib.redirect_stdout(io.StringIO()) as said:
            return backup.main([]), said.getvalue()

    def sealed(self) -> list[tuple[str, str]]:
        with contextlib.closing(artifacts.Archive()) as archive:
            return [(row["logical"].removeprefix("itl-backups/"), row["custody"]["state"]) for row in archive.rows(kind=backup.KIND)]

    def upload(self) -> None:
        """What the archive's uploader does, once every wait after a failure is over."""
        with contextlib.closing(artifacts.Archive()) as archive:
            archive.retry_now()
            archive.drain(workers=1)

    def warned(self, day: int) -> bool:
        return any("private archive" in said for said in backup.overdue(backup.known(), backup.archived(), NOON + timedelta(days=day)))

    def test_a_copy_counts_once_the_archive_gave_it_back_and_a_person_gets_it_whole_on_a_new_machine(self):
        with mock.patch.object(artifacts, "PART_MAX", 2000):    # one of more than 256 MB has several parts too
            self.assertEqual(self.run_on(0), (0, f"a copy, in {backup.home(self.place)}\nsealed for the private archive: {named(0)}\n"))
        self.kick.assert_called_once_with(own_unit=True)
        self.assertTrue(self.warned(0))    # it is only sealed
        self.upload()
        self.assertFalse(self.warned(0))
        self.run_on(2)    # and this one is still on its way
        self.assertTrue(self.warned(2))
        self.assertIn(backup.KIND, artifacts.RESTRICTED_KINDS)
        self.assertEqual({path.relative_to(self.tmp / "store").parts[0] for path in self.tmp.glob("store/*/objects/**/*") if path.is_file()},
                         {artifacts.BUCKETS["restricted"]})

        self.machine("new")
        reader, modes, write = artifacts.Reader(), [], artifacts.Reader._write_member
        [found] = reader.find(kind=backup.KIND)
        with mock.patch.object(artifacts, "person_at_terminal", return_value=False), self.assertRaisesRegex(artifacts.Unavailable, "only a person"):
            reader.fetch(found["id"], self.tmp / "back")

        def watched(reader, access, member, dest, *rest):
            modes.append(os.fstat(dest.fileno()).st_mode & 0o777)
            write(reader, access, member, dest, *rest)
        with mock.patch.object(artifacts, "person_at_terminal", return_value=True), mock.patch.object(artifacts.Reader, "_write_member", watched):
            reader.fetch(found["id"], self.tmp / "back")
        [back] = (path for path in self.tmp.glob("back/**/*") if path.is_file())
        self.assertEqual((back.name, back.read_bytes()), (named(0), (self.place / named(0)).read_bytes()))
        self.assertEqual([*modes, back.stat().st_mode & 0o777], [0o600, 0o600])    # private from the first byte

    def test_whatever_fails_on_the_way_the_backup_is_good_and_the_next_run_tries_again(self):
        with mock.patch.object(artifacts.Archive, "capture", side_effect=artifacts.SpoolFull("the disk is full")):
            status, said = self.run_on(0)
        self.assertEqual((status, self.sealed()), (0, []))
        self.assertIn("not sealed for the private archive, the next run tries again: the disk is full", said)
        # The next copy has a problem, so the run comes back to the last good one. The store doesn't answer.
        self.assertEqual(self.run_on(1, "damaged")[0], 1)
        with mock.patch.object(artifacts.DirStore, "put_if_absent", side_effect=artifacts.StoreError("no answer")):
            self.upload()
        self.assertEqual(self.sealed(), [(named(0), "retryable_error")])
        self.assertTrue(self.warned(0))
        # It isn't sealed twice, and its uploader is started again.
        self.assertEqual(self.run_on(2, "damaged")[0], 1)
        self.assertEqual(self.kick.call_count, 2)
        self.upload()
        self.assertEqual(self.sealed(), [(named(0), "remote_verified")])
        self.assertFalse(self.warned(0))

    def test_a_private_result_keeps_the_entire_backup_here(self):
        for day, state in enumerate((held_results.WAITS, held_results.KEPT)):
            self.holds.return_value = [{"state": state}]
            self.assertIn("local disks", self.run_on(day)[1])
            self.assertTrue((self.place / named(day)).is_file())
        self.holds.side_effect = held_results.Problem("cannot read holds")
        self.assertIn("not sealed", self.run_on(2)[1])
        self.assertEqual((self.sealed(), self.kick.call_count), ([], 0))
        self.holds.side_effect = None
        self.holds.return_value = [{"state": held_results.CLEARED}]
        self.barrier.return_value.mode.return_value = {"excluded": ["a" * 40]}
        self.assertIn("local disks", self.run_on(3)[1])
        self.barrier.return_value.mode.return_value = {}
        self.assertIn("sealed for the private archive", self.run_on(4)[1])

    def test_a_copy_with_a_problem_never_goes_to_the_archive(self):
        status, said = self.run_on(0, "damaged")
        self.assertEqual((status, self.sealed(), self.kick.call_count), (1, [], 0))
        self.assertNotIn("archive", said)
        self.run_on(1)
        self.run_on(2, "damaged")
        self.upload()
        self.assertEqual(self.sealed(), [(named(1), "remote_verified")])


class Writer(unittest.TestCase):
    @cost("tool")
    def test_the_ledger_and_the_refs_come_back_beside_develop(self):
        tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        repository, other = tmp / "repository", tmp / "other"
        env = {**os.environ, **{f"GIT_{who}_{what}": "a@example.invalid" for who in ("AUTHOR", "COMMITTER") for what in ("NAME", "EMAIL")}}

        def git(at, *words):
            return subprocess.run(["git", "-C", at, *words], env=env, check=True, capture_output=True, text=True).stdout.strip()
        for folder in (repository, other):
            subprocess.run(["git", "init", "-q", folder], env=env, check=True)
        for ref in ("refs/remotes/origin/develop", "refs/itl/writer/v1/record"):
            git(repository, "commit", "-q", "--allow-empty", "-m", ref)
            git(repository, "update-ref", ref, "HEAD")
        ledger = repository / ".git/itl-writer-v1/events.sqlite"
        ledger.parent.mkdir()
        decided.folder(repository).mkdir(parents=True)
        decided.save(decided.folder(repository), "queue/next", "brief", {"hold": None}, {"stop": None})
        with contextlib.closing(sqlite3.connect(ledger)) as live:
            live.execute("PRAGMA journal_mode=WAL")
            live.execute("CREATE TABLE events AS SELECT 7 AS n")
            live.commit()
            backup.writer(repository, tmp)    # while the writer has it open
        with contextlib.closing(sqlite3.connect(tmp / "events.sqlite")) as copy:
            self.assertEqual(copy.execute("SELECT n FROM events").fetchall(), [(7,)])
        self.assertEqual([row["about"] for row in decided.rows(tmp)], ["brief"])
        git(other, "fetch", "-q", repository, "refs/remotes/origin/develop")
        git(other, "fetch", "-q", tmp / "refs.bundle", "refs/itl/*:refs/itl/*")
        self.assertEqual(git(other, "rev-parse", "refs/itl/writer/v1/record"), git(repository, "rev-parse", "HEAD"))


if __name__ == "__main__":
    unittest.main()
