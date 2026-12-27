"""What a commit takes, holds back and archives, with a stand-in for jj and Git. It is quick, so it runs with every change.

test_writer_merges.py and test_writer_unblock.py have the same with real repositories. They take seconds, so a commit leaves them out."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

import artifacts
from factory.landing import commit_writer
from factory.landing import writer_commit
from factory.older import sync
from factory.older.sync_commands import hook_commit


class Merging:
    """A merge in progress as {path: text}. `disk` is the working copy, `mine` the line, and `theirs` the other side.

    jj names a moved file as one change with two ends. If a file is gone and an equal one was there before, it names neither. Real
    jj did both in round ink-6 (VF-156). A file with three different texts is a conflict here, since no text is ever joined."""

    def __init__(self, base, line, theirs):
        self.base, self.trees = base, {"mine": base | line, "theirs": base | theirs}
        self.trees["disk"] = self.merged()

    def join(self, base, ours, theirs):
        self.disputed = sorted(p for p in base | ours | theirs if len({base.get(p), ours.get(p), theirs.get(p)}) == 3)
        joined = {p: (ours if theirs.get(p) == base.get(p) else theirs).get(p) for p in base | ours | theirs}
        return {p: text for p, text in joined.items() if text is not None}

    def merged(self):
        return self.join(self.base, self.trees["mine"], self.trees["theirs"])

    def changes(self, revision):
        """What a revision changes in its parents, as pairs of an old and a new path. One of them is None unless a file moved."""
        before, after = self.merged() if revision == "disk" else self.trees["mine"], self.trees[revision]
        new = [p for p in after if after[p] != before.get(p)]
        alike = {p: next((q for q in after if after[q] == before[p]), None) for p in before if p not in after}
        return ([(p, q) for p, q in alike.items() if q in new] + [(p, None) for p, q in alike.items() if not q]
                + [(None, q) for q in new if q not in alike.values()])

    def jj(self, folder, *args, **_):
        paths = [json.loads(arg.removeprefix("root-file:")) for arg in args if arg.startswith("root-file:")]
        if args[0] == "log" and folder != "scratch":
            return "disk mine theirs"
        if args[0] == "log":
            self.trees["kept"] = dict(self.trees["@"])
            return "kept"
        if args[0] == "diff":
            moves = args[-1].startswith("if(status ==")  # asks for moves alone
            return "".join(f"\0{p}\0" for pair in self.changes(args[2]) if all(pair) or not moves for p in pair if p)
        if args[:2] == ("file", "list"):
            return "".join(f"\0{p}\0" for p in self.trees[args[3]] if p in paths)
        if args[0] == "rebase":
            self.trees["@"] = self.join(self.merged(), self.trees[args[-1]], self.trees["@"])
            return ""
        assert args[0] == "restore", args
        for path in paths:
            self.trees["@"].pop(path, None)
            if path in (source := self.trees[args[2]]):
                self.trees["@"][path] = source[path]
        return ""

    def git(self, *args, **_):
        assert args[0] == "diff" and "--diff-filter=D" in args, args
        return "".join(p + "\0" for p in self.trees[args[-2]] if p not in self.trees[args[-1]]).encode()

    @contextlib.contextmanager
    def preparation(self, root, parents, **_):
        self.trees["@"] = self.merged() if len(parents) > 1 else dict(self.trees[parents[0]])
        yield "scratch"

    def prepare(self, services, authority, source, parents, paths, message, **_):
        with self.preparation(None, parents):
            writer_commit.take("scratch", source, paths)
        self.trees["made"] = self.trees["@"]
        return "made", "change", []


class Committed(unittest.TestCase):
    """writer_commit.commit in a private workspace. What it decides is real, and so is what it does after the commit."""

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.services = mock.Mock(**{"state.running_session.return_value": "me", "traces.sid_of.return_value": "me"})
        self.authority = mock.Mock(root=self.root, **{"request.return_value": {"attempt": "one", "candidate": "made"}, "receipt.return_value": None,
                                                      "ancestor.return_value": False, "changes.return_value": ["a"]})
        for place, name in (("factory.base.places", "watcher_root"), ("factory.landing.writer_checks", "Evidence"),
                            ("capture_store", "register_activity"), ("factory.landing.commit_origin", "Operation"),
                            *(("factory.landing.writer_commit", name) for name in ("check_sizes", "private_phase", "update_view"))):
            self.enterContext(mock.patch(f"{place}.{name}"))

    def commit(self, *only):
        """The exit status or the refusal, and what was printed. `said` has what went to stderr."""
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as self.said:
            try:
                return writer_commit.commit(self.services, self.authority, list(only) or None, "Mine"), out.getvalue()
            except commit_writer.WriterError as refused:
                return str(refused), out.getvalue()


class BesideAMerge(Committed):
    def setUp(self):
        super().setUp()
        for name in ("jj", "preparation", "prepare"):
            self.enterContext(mock.patch.object(writer_commit, name, lambda *args, _name=name, **how: getattr(self.repo, _name)(*args, **how)))
        self.enterContext(mock.patch.object(writer_commit, "conflicts", lambda _: self.repo.disputed))
        self.authority.call = lambda *args, **how: self.repo.git(*args, **how)

    def merging(self):
        """A new merge in progress. Returns its working copy."""
        self.repo = Merging({"both": "b", "line": "l", "other": "o"}, {"line": "l2"}, {"both": "b, edited", "added": "a"})
        return self.repo.trees["disk"]

    def made(self, *only):
        """Commit, and put the line there. The status, the paths that the commit changes, and those it names as held back."""
        code, out = self.commit(*only)
        before = self.repo.trees["mine"]
        after = self.repo.trees["mine"] = self.repo.trees.pop("made", before)
        held = [line.split(": ")[1] for line in out.splitlines() if line.startswith("NOT in the commit: ")]
        return code, sorted(p for p in before | after if before.get(p) != after.get(p)), sorted(held)

    # guards: esc-c37a65f2dd2344a8874b0fcc7f3b945e
    def test_the_two_ends_of_a_move_are_committed_together_or_held_back_together(self):
        for old, new, why in (("added", "moved", "the other side added the file"), ("both", "moved", "the other side edited it"),
                              ("line", "added", "it replaces a file of the other side"), ("line", "moved", None)):
            for named in ((old,), (new,), (old, new)):
                with self.subTest(f"{old} to {new}", why=why, named=named):
                    disk = self.merging()
                    disk[new] = disk.pop(old)
                    disk.update(note="mine", other="not named")
                    alone = why is None and len(named) == 2
                    self.assertEqual(self.made("note", *named), (0, sorted(["note", old, new]), []) if alone else (1, ["note"], sorted([old, new])))
                    self.assertEqual(self.repo.trees["mine"]["other"], "o")
                    self.assertEqual(self.made()[0], 0)
                    self.assertEqual(self.repo.trees["mine"], disk, "the whole merge is what is on disk")

    # guards: esc-e9f8d1664136489a9c6d46f1d4f4a611
    def test_a_file_deleted_after_its_copy_was_committed_does_not_come_back(self):
        disk = self.merging()
        disk.update(copy=disk["added"], other="not named")
        self.assertEqual(self.made("copy"), (0, ["copy"], []))
        del disk["added"]  # a copy leaves its original, which can still go
        self.assertEqual(self.repo.changes("disk"), [(None, "other")], "jj names no deletion")
        self.assertEqual(self.made("added"), ("no path named after --only has a change that a commit could take", [], ["added"]))
        self.assertEqual(self.made(), (0, ["both", "other"], []))
        self.assertEqual(self.repo.trees["mine"], disk)


class Unhurried(sqlite3.Connection):
    """The archive's journal without its waits for the disk. They only matter if the power fails."""

    def execute(self, sql, *values):
        return super().execute(sql.replace("synchronous=FULL", "synchronous=OFF"), *values)


class Archiving(Committed):
    """The archive is real. Commits succeeded and archived nothing from 13 to 23 December 2026, so these read it, not the status."""

    def setUp(self):
        super().setUp()
        connect = sqlite3.connect
        for change in (mock.patch.dict(os.environ, {"ITL_ORIGINALS_HOME": str(self.root / "archive"), "ITL_ORIGINALS_OFF": "",
                                                    "ITL_ORIGINALS_CACHE": str(self.root / "archive-cache"),
                                                    "ITL_ORIGINALS_RESERVE": "0", "ITL_ORIGINALS_UPLOAD": "manual"}),
                       mock.patch.object(sqlite3, "connect", lambda *args, **how: connect(*args, **how, factory=Unhurried)),
                       mock.patch.object(os, "fsync"), mock.patch.object(sync, "log"), mock.patch.object(writer_commit, "jj", return_value="disk mine"),
                       mock.patch.object(writer_commit, "changed_in", return_value=["a"]),
                       mock.patch.object(writer_commit, "prepare", return_value=("made", "change", []))):
            self.enterContext(change)
        self.place, self.owed = self.root, set()
        self.authority.call.return_value, writer_commit.private_phase.return_value = b"mine", None
        self.services.traces.seal_run_records = sync.seal_run_records
        self.work_in("own")

    def work_in(self, workspace):
        self.authority.root = self.place / workspace
        self.record = self.authority.root / "llm-dlc/loop-summaries/run/events.jsonl"
        self.record.parent.mkdir(parents=True, exist_ok=True)

    def write(self, text, name="events.jsonl"):
        """The next version of a run record, which has to be in the archive from the next commit on."""
        self.record.with_name(name).write_text(text)
        self.owed.add((f"run-records/{self.authority.root.name}/run/{name}", hashlib.sha256(text.encode()).hexdigest(), "restricted"))

    def archived(self):
        with contextlib.closing(artifacts.Archive()) as archive:
            rows = [(row["stream"]["key"], row["raw"]["sha256"], row["access"]) for row in archive.rows(kind="run-record")]
        self.assertEqual(len(rows), len(set(rows)), "archived twice")
        return set(rows)

    def waiting(self):
        return [Path(folder).parents[1].name for folder, *_ in artifacts.run_records_owed()]

    def shown(self):
        """What the status says of each folder that is owed: whether it can still be caught up."""
        with contextlib.closing(artifacts.Archive()) as archive:
            return [there for _, there in archive.status()["run_records_owed"]]

    def plain(self):
        with contextlib.redirect_stderr(io.StringIO()) as self.said:
            writer_commit.after_plain_commit(self.services, self.authority, Path("me.jsonl"), {"commit_id": "disk", "description": "Mine"},
                                             {"commit_id": "later"})
        return 0

    # guards: esc-7b89a88a0c5c4265983281e64ad632ae
    def test_both_ways_to_commit_archive_the_run_records_of_their_workspace(self):
        other = self.place / "another/llm-dlc/loop-summaries/run/events.jsonl"
        other.parent.mkdir(parents=True)
        for route in (lambda: self.commit()[0], self.plain):
            with self.subTest(cycle=len(self.owed)):
                before = set(self.owed)
                other.write_text(f"another's cycle {len(before)}\n")
                self.write(f"cycle {len(before)}\n")
                self.services.traces.seal_run_records = lambda *_: 0  # the old fault: the commit is made all the same
                self.assertEqual((route(), self.archived()), (0, before))
                self.services.traces.seal_run_records = sync.seal_run_records
                self.assertEqual((route(), self.archived()), (0, self.owed))

    # guards: esc-a8a693e313334bb392629ea3e65f8a2e
    def test_every_exit_after_the_commit_is_made_has_archived_its_records(self):
        explicit = {"submission": "commit/one", "expected": "mine"}
        receipt = {"candidate": "made", "state": "accepted", "paths": ["a"]}

        def rewritten(*_):
            self.record.write_text("rewritten right after the commit\n")
            raise commit_writer.WriterError("the working copy changed")

        def plain():
            with contextlib.suppress(commit_writer.WriterError):
                self.plain()

        def repeated():
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(writer_commit.commit(self.services, self.authority, None, "Mine", explicit), 0)
            self.assertEqual(json.loads(out.getvalue()), receipt)

        for name, leave, view, known, landed in (("sync.py commit, changed meanwhile", self.commit, rewritten, None, False),
                                                 ("a plain commit, changed meanwhile", plain, rewritten, None, False),
                                                 ("sync.py commit --submission, repeated", repeated, None, receipt, False),
                                                 ("the hook of a plain commit, repeated", plain, rewritten, receipt, False),
                                                 ("the hook of a plain commit that is on the line", plain, None, None, True)):
            with self.subTest(name):
                writer_commit.update_view.side_effect = view
                self.authority.receipt.return_value, self.authority.ancestor.return_value = known, landed
                self.authority.request.reset_mock()
                self.write(name)
                leave()
                self.assertEqual(self.archived(), self.owed)
                self.assertEqual(self.authority.request.call_count, 0 if known or landed else 1)

    # guards: esc-a8a693e313334bb392629ea3e65f8a2e
    def test_a_commit_stands_when_archiving_fails_and_any_later_commit_catches_up(self):
        capture = artifacts.Archive.capture_stream

        def full(archive, path, *args, **how):
            if path.name == "events.jsonl":
                raise OSError("made up: no space left")
            return capture(archive, path, *args, **how)

        for route in (lambda: self.commit()[0], self.plain):
            with self.subTest(cycle=len(self.owed)):
                self.work_in("own")
                self.write(text := f"beside {len(self.owed)}\n", "later.md")  # it comes after the one that fails
                beside = set(self.owed)
                self.write(text)
                with (mock.patch.object(artifacts.Archive, "capture_stream", full),
                      mock.patch.object(sync, "log", side_effect=OSError("made up: nor for the log"))):
                    self.assertEqual(route(), 0)
                self.assertRegex(self.said.getvalue(), r"\Arun records NOT archived yet \(1 OSError\)\. What is committed stands\. .*\n\Z")
                self.assertEqual((self.archived(), self.waiting()), (beside, ["own"]))
                self.work_in("another")
                with mock.patch.object(artifacts.Archive, "capture_stream", full):
                    self.assertEqual(self.plain(), 0)
                self.assertIn("(1 OSError in another workspace)", self.said.getvalue())
                for _ in range(2):  # the second has nothing left to do, and says nothing
                    self.assertEqual((self.plain(), self.said.getvalue()), (0, ""))
                    self.assertEqual((self.archived(), self.waiting()), (self.owed, []))
        self.services.traces.seal_run_records = None  # not even a broken seal undoes a commit
        self.assertEqual((self.commit()[0], self.plain()), (0, 0))

    def cut_off(self):
        """A commit in this workspace that is killed while it archives."""
        self.write("cut off\n")
        with mock.patch.object(artifacts.Archive, "capture_stream", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.commit()

    # guards: esc-a8a693e313334bb392629ea3e65f8a2e
    def test_what_a_killed_commit_left_is_caught_up_but_never_beside_a_commit_at_work_there(self):
        self.cut_off()
        theirs = self.record.parents[1]
        self.work_in("another")
        with sync._alone_in(theirs):
            self.assertEqual((self.plain(), self.archived(), self.waiting()), (0, set(), ["own"]))
        self.assertEqual((self.plain(), self.archived(), self.waiting()), (0, self.owed, []))

    # guards: esc-a8a693e313334bb392629ea3e65f8a2e
    def test_of_two_commits_at_once_neither_settles_what_the_other_could_not_archive(self):
        capture = artifacts.Archive.capture_stream

        def overlapping(archive, path, *args, **how):
            """While the first commit archives its file, a second one in the same workspace fails on a newer file."""
            if path.name == "newer.md":
                raise OSError("made up: no space left")
            if not (path.parent / "newer.md").exists():
                self.write("newer\n", "newer.md")
                self.commit()
            return capture(archive, path, *args, **how)

        self.write("older\n")
        with mock.patch.object(artifacts.Archive, "capture_stream", overlapping):
            self.commit()
        self.assertEqual(self.waiting(), ["own"])
        self.work_in("another")
        self.assertEqual((self.plain(), self.archived(), self.waiting()), (0, self.owed, []))

    # guards: esc-a8a693e313334bb392629ea3e65f8a2e
    def test_a_folder_that_cannot_be_read_stays_owed_and_holds_up_no_other(self):
        for level, said in ((0, "(1 PermissionError in another workspace)"), (2, "")):
            with self.subTest(level=level):
                for name in (f"healthy {level}", f"shut {level}"):
                    self.work_in(name)
                    self.cut_off()
                shut, unread = self.record.parents[level], {row for row in self.owed if f"shut {level}" in row[0]}
                self.addCleanup(shut.chmod, 0o700)
                shut.chmod(0)
                self.work_in("another")
                self.plain()
                self.assertIn(said, self.said.getvalue())
                self.assertEqual((self.archived(), self.waiting(), self.shown()), (self.owed - unread, [f"shut {level}"], [level == 0]))
                shut.chmod(0o700)
                self.assertEqual((self.plain(), self.archived(), self.waiting()), (0, self.owed, []))
        self.work_in("own")
        self.write("its own commit can't open the folder\n")
        shut = self.record.parents[1]
        self.addCleanup(shut.chmod, 0o700)
        shut.chmod(0)
        self.assertEqual((self.commit()[0], self.waiting()), (0, ["own"]))
        shut.chmod(0o700)
        self.work_in("another")
        self.assertEqual((self.plain(), self.archived(), self.waiting()), (0, self.owed, []))

    # guards: esc-30112c7730fb467dad046fff7df119df
    def test_a_note_that_cannot_be_read_holds_up_only_its_own_folder(self):
        for name, spoil in (("closed", lambda note: note.chmod(0)), ("cut short", lambda note: note.write_text("[")),
                            ("damaged", lambda note: note.write_text("[null, 1, 2]")),
                            ("changed", lambda note: note.write_text(json.dumps(artifacts.run_records_id(self.place / "own/llm-dlc"))))):
            with self.subTest(name):
                self.work_in("late " + name)
                self.cut_off()
                note, = (self.place / "archive/run-records-owed").iterdir()
                late = {row for row in self.owed if "late " + name in row[0]}
                spoil(note)
                self.work_in("own")
                self.write(f"beside a {name} note\n")
                self.assertEqual((self.commit()[0], self.archived(), self.shown()), (0, self.owed - late, [False]))
                if name == "closed":
                    note.chmod(0o600)
                else:
                    self.work_in("late " + name)  # its own commit finds the note by its name
                self.assertEqual((self.plain(), self.archived(), self.shown()), (0, self.owed, []))

    # guards: esc-a8a693e313334bb392629ea3e65f8a2e
    def test_only_the_very_folder_that_is_owed_is_caught_up(self):
        """Another one in its place, or a link to one, is not this workspace's. What was owed stays visible."""
        self.cut_off()
        theirs, unrelated = self.record.parents[1], self.place / "unrelated"
        (unrelated / "private").mkdir(parents=True)
        (unrelated / "private/notes.md").write_text("made up, and nobody's run record\n")
        theirs.rename(self.place / "aside")
        self.work_in("another")
        for name, put in (("gone", lambda: None), ("a link", lambda: theirs.symlink_to(unrelated)),
                          ("another folder", lambda: (theirs.unlink(), unrelated.rename(theirs)))):
            with self.subTest(name):
                put()
                self.assertEqual((self.plain(), self.archived(), self.waiting()), (0, set(), ["own"]))
                self.assertEqual(self.shown(), [False])
        self.work_in("own")
        self.cut_off()
        self.assertEqual(sorted(self.shown()), [False, True])  # the new folder can be caught up, the first one can't

    KEEP = "Keep the affected run records unchanged in place until their archiving is verified: a retry reads only what remains. "
    NOTED, UNSURE = KEEP + "A retry is noted (artifacts.py status)", KEEP + "A retry can't be confirmed: commit or sync again in the affected workspace"

    def warned(self, what=artifacts.Archive, name="capture_stream", fault=OSError("made-up detail"), log=OSError("made up: nor for the log")):
        """What a commit says whose archiving fails, after its count. It names nothing of what it could not archive."""
        with mock.patch.object(what, name, side_effect=fault), mock.patch.object(sync, "log", side_effect=log):
            self.assertEqual(self.plain(), 0)
        said = self.said.getvalue()
        self.assertNotRegex(said, "made.up|events|own|another/|loop-summaries|" + str(self.place))
        return said.partition(" What is committed stands. ")[2].strip()

    def told(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            artifacts.main(["status"])
        return [line.strip() for line in out.getvalue().splitlines() if "run records" in line or "A retry" in line]

    def test_the_first_warning_says_what_no_later_answer_can(self):
        """The retry is quiet and the status empty, whether the version that failed was kept or lost."""
        first, second = "first version\n", "other version\n"  # of one size
        for fate, change, kept in (("unchanged", lambda: None, {first}), ("rewritten", lambda: self.record.write_text(second), {second}),
                                   ("deleted", lambda: self.record.unlink(), set()), ("archived before", lambda: self.record.write_text(second), {first, second})):
            with self.subTest(fate):
                self.work_in(fate)
                self.record.write_text(first)
                if fate == "archived before":
                    self.assertEqual((self.plain(), self.said.getvalue(), self.told()), (0, "", []))
                else:
                    self.assertEqual(self.warned(), self.NOTED)
                    line, limit = self.told()
                    self.assertTrue(line.endswith("a retry is noted for the next commit or sync"))
                    self.assertIn("Whether an earlier version was archived stays unknown", limit)
                change()
                self.work_in(fate if fate == "archived before" else "another")
                self.assertEqual((self.plain(), self.said.getvalue(), self.told()), (0, "", []))
                self.assertEqual({digest for key, digest, _ in self.archived() if f"/{fate}/" in key},
                                 {hashlib.sha256(text.encode()).hexdigest() for text in kept})

    def test_a_warning_says_that_a_retry_is_noted_only_when_the_note_can_be_read(self):
        def note_closed(*_, **__):
            for note in (self.place / "archive/run-records-owed").iterdir():
                note.chmod(0)
            raise OSError("made-up detail")

        self.write("no note\n")
        self.write("healthy\n", "beside.md")
        self.assertEqual(self.warned(artifacts, "note_run_records"), self.UNSURE)
        self.assertEqual((self.archived(), self.told()), (set(), []))
        self.work_in("another")
        self.assertEqual((self.plain(), self.archived()), (0, set()), "nobody else knows of it")
        self.work_in("own")
        self.assertEqual(self.warned(fault=note_closed), self.UNSURE)
        self.assertEqual((self.plain(), self.said.getvalue(), self.archived()), (0, "", self.owed))
        self.cut_off()
        self.work_in("another")
        self.assertEqual(self.warned(log=None), self.NOTED + ". The hook log has the details")
        self.assertEqual(self.warned(fault=note_closed), self.UNSURE)
        self.assertEqual((self.plain(), self.waiting() == ["own"]), (0, False), "a closed note names no workspace")
        with mock.patch.object(self.services.traces, "seal_run_records", None):
            self.assertEqual(self.warned(), self.UNSURE)

    # guards: esc-35e48833140a4bd3aa200713044809a9
    def test_the_status_never_takes_what_it_cannot_read_for_nothing_owed(self):
        self.cut_off()
        theirs, notes = self.record.parents[1], self.place / "archive/run-records-owed"
        self.assertIn("a retry is noted", self.told()[0])
        theirs.rename(self.place / "aside")
        self.assertIn("gone, replaced or not readable: a retry can't be confirmed", self.told()[0])
        self.addCleanup(notes.chmod, 0o700)
        notes.chmod(0)
        self.assertRegex(self.told()[0], "run-records-owed, gone, replaced or not readable")

    def test_the_hook_of_a_plain_commit_tells_the_agent_what_is_not_archived(self):
        services = mock.Mock(**{"repo.jj_commits.return_value": [{"immutable": False, "description": "Mine"}], "repo.session_trailers.return_value": []})

        def made(*args):
            args[-1].append("run records NOT archived yet (1 OSError)")
            raise commit_writer.WriterError("the working copy changed")

        for call, answer in ({"transcript_path": "me.jsonl"}, "NOT archived yet"), ({"transcriptPath": "me.jsonl"}, None):
            with (mock.patch.object(sys, "stdin", io.StringIO(json.dumps(call))), contextlib.redirect_stdout(io.StringIO()) as out,
                  mock.patch("factory.landing.writer_workspace.configured"), mock.patch.object(writer_commit, "after_plain_commit", made)):
                hook_commit.run(services)
            said = json.loads(out.getvalue())
            self.assertEqual(said, {}) if answer is None else self.assertIn(answer, said["hookSpecificOutput"]["additionalContext"])

    # guards: esc-c23493c23473482880a848931c73d4e0
    def test_the_hook_of_a_plain_commit_answers_and_ends_the_same_if_its_log_fails(self):
        class Held(Exception):
            """Another operation has the repository."""

        def hook(call, notice, authority, fails):
            def made(*args):
                args[-1].extend(notice)
                raise commit_writer.WriterError("the working copy changed")

            log, work = mock.Mock(side_effect=fails), mock.Mock(side_effect=made)
            services = mock.Mock(**{"repo.jj_commits.return_value": [{"immutable": False, "description": "Mine", "change_id": "made-up"}],
                                    "repo.session_trailers.return_value": [], "state.PLAIN_COMMIT": sync.PLAIN_COMMIT, "state.Busy": Held,
                                    "state.Operation.side_effect": Held, "state.log": log})
            with (mock.patch.object(sys, "stdin", io.StringIO(json.dumps(call))), contextlib.redirect_stdout(io.StringIO()) as out,
                  contextlib.redirect_stderr(io.StringIO()) as err, mock.patch("factory.landing.writer_workspace.configured", return_value=authority),
                  mock.patch.object(writer_commit, "after_plain_commit", work)):
                hook_commit.run(services)
            self.assertEqual((work.call_count, services.state.Operation.call_count), (1, 0) if authority else (0, 1))
            log.assert_called_once()
            self.assertIn("the working copy changed" if authority else "held the repository", log.call_args.args[0])
            return out.getvalue(), err.getvalue()

        told = json.dumps({"systemMessage": "NOT archived yet", "hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": "NOT archived yet"}}) + "\n"
        claude = {"transcript_path": "me.jsonl", "tool_input": {"command": "jj commit -m x"}}
        agy = {"transcriptPath": "me.jsonl", "toolCall": {"name": "run_command", "args": {"CommandLine": "jj commit -m x"}}}
        unwritable = OSError("made-up detail"), UnicodeEncodeError("utf-8", "\ud800", 0, 1, "made-up detail")
        for call, notice, authority, answer in ((claude, ["NOT archived yet"], "a writer", told), (claude, [], "a writer", ""), (claude, [], None, ""),
                                                (agy, ["NOT archived yet"], "a writer", "{}\n"), (agy, [], "a writer", "{}\n"), (agy, [], None, "{}\n")):
            for fails in (None, *unwritable):
                with self.subTest(call=call, notice=notice, authority=authority, fails=fails):
                    self.assertEqual(hook(call, notice, authority, fails), (answer, ""))


if __name__ == "__main__":
    unittest.main()
