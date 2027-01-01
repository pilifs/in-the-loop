#!/usr/bin/env python3
"""Tests for artifacts.py, the private archive of original outputs: capture into the spool, the journal across
crashes, the uploader against a store that fails the ways a network does, and reads from a fresh cache with
nothing but the store. Every value here is made up. Run: python3 llm-dlc/tools/test_artifacts.py"""
from __future__ import annotations

import gzip
import hashlib
import io
import contextlib
import json
import time
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import artifacts
import promotion_records
from factory.base import person  # noqa: E402
from artifacts import Archive, DirStore, Reader, StoreError, Unavailable
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.env = mock.patch.dict(os.environ, {
            "ITL_ORIGINALS_HOME": str(self.dir / "home"), "ITL_ORIGINALS_CACHE": str(self.dir / "cache"),
            "ITL_ORIGINALS_STORE": f"dir:{self.dir / 'store'}", "ITL_ORIGINALS_RESERVE": "0",
            "ITL_TRANSFERS_HOME": str(self.dir / "transfers")})  # a budget of its own: no slot of this host's
        self.env.start()
        os.environ.pop("ITL_ORIGINALS_OFF", None)
        self.archive = Archive()
        self.stores = {a: DirStore(self.dir / "store", b) for a, b in artifacts.BUCKETS.items()}

    def tearDown(self):
        self.archive.close()
        self.env.stop()
        self.tmp.cleanup()

    def tree(self, name="work", files=None) -> Path:
        root = self.dir / name
        for rel, data in (files or {"logs/1-run.log": b"line\n" * 10, "outputs/a.json": b"{}\n", "empty": b""}).items():
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_bytes(data)
        return root

    def upload(self):
        return self.archive.upload(stores=self.stores)

    def state(self, occurrence: str) -> str:
        return self.archive.db.execute("SELECT state FROM occurrences WHERE id=?", (occurrence,)).fetchone()[0]

    def fresh_reader(self, name="elsewhere", **kwargs) -> Reader:
        """A reader on another machine: an empty cache, no journal, only the store."""
        return Reader(cache=self.dir / name, **kwargs)

    def restored(self, base: Path) -> dict[str, bytes]:
        return {p.relative_to(base).as_posix(): p.read_bytes() for p in sorted(base.rglob("*")) if p.is_file() and not p.is_symlink()}


class Capture(Case):
    def test_spool_audit_distinguishes_streamed_payloads_from_a_missing_shared_original(self):
        payload = b"replay fixture" * 90000
        tree = self.tree(files={"tool": payload})
        writer = artifacts.PinnedInputArchive()
        try:
            replay = writer.capture(tree, "proof-replay-input", "inputs/test")
            writer.settle([replay["id"]])
            self.assertEqual(writer.verify_spool([replay["id"]]), (1, 1, []))
            self.archive.capture(tree, "job-outputs", "job/outputs")
            digest = sha(payload)
            original = writer.object_path("ordinary", digest, "gzip")
            original.rename(self.dir / "saved-original")
            self.assertEqual(writer.verify_spool([replay["id"]]), (2, 0, [digest]))
        finally:
            writer.close()

    def test_a_tree_is_sealed_with_every_member_in_its_inventory(self):
        root = self.tree(files={"a/x.txt": b"x" * 10, "a/empty": b"", "b/bin": bytes(range(256)) * 4})
        os.symlink("x.txt", root / "a/link")
        os.chmod(root / "b/bin", 0o755)
        (root / "hollow").mkdir()
        record = self.archive.capture(root, "job-outputs", "verification/results/made-up/outputs", job="made-up", attempt=1)
        self.assertEqual(record["status"], "complete")
        self.assertEqual(record["access"], "ordinary")
        self.assertEqual(record["raw"]["bytes"], 10 + 1024)
        manifest = json.loads(gzip.decompress(self.archive.object_path("ordinary", record["inventory"]["sha256"], "gzip").read_bytes()))
        by = {m["path"]: m for m in manifest["members"]}
        self.assertEqual(sorted(by), ["a", "a/empty", "a/link", "a/x.txt", "b", "b/bin", "hollow"])
        self.assertEqual(by["a/empty"], {"path": "a/empty", "type": "file", "mode": by["a/empty"]["mode"], "bytes": 0,
                                         "sha256": sha(b""), "parts": []})
        self.assertEqual(by["a/link"], {"path": "a/link", "type": "symlink", "target": "x.txt"})
        self.assertEqual(by["hollow"]["type"], "dir")
        self.assertEqual(by["b/bin"]["mode"], "755")
        self.assertEqual(by["b/bin"]["sha256"], sha(bytes(range(256)) * 4))
        self.assertEqual(record["inventory"]["members"], 7)
        self.assertEqual(self.state(record["id"]), "locally_sealed")

    def test_the_same_path_captured_twice_is_two_occurrences_and_each_keeps_its_bytes(self):
        root = self.tree(files={"result.json": b'{"attempt": 1}\n'})
        first = self.archive.capture(root / "result.json", "job-result", "verification/results/j/result.json", job="j", attempt=1)
        (root / "result.json").write_bytes(b'{"attempt": 2}\n')  # the retry reuses the path
        second = self.archive.capture(root / "result.json", "job-result", "verification/results/j/result.json", job="j", attempt=2)
        self.assertNotEqual(first["id"], second["id"])
        self.assertEqual([first["raw"]["sha256"], second["raw"]["sha256"]], [sha(b'{"attempt": 1}\n'), sha(b'{"attempt": 2}\n')])
        self.upload()
        reader = self.fresh_reader()
        for record, data in ((first, b'{"attempt": 1}\n'), (second, b'{"attempt": 2}\n')):
            out = self.dir / f"out-{record['attempt']}"
            reader.fetch(record["id"], out)
            self.assertEqual((out / "verification/results/j/result.json").read_bytes(), data)

    def test_identical_bytes_are_stored_once_and_reported_as_separate_occurrences(self):
        a = self.archive.capture(self.tree("one", {"log": b"same\n" * 300000}), "job-logs", "one", job="a", attempt=1)
        b = self.archive.capture(self.tree("two", {"log": b"same\n" * 300000}), "job-logs", "two", job="b", attempt=1)
        self.assertNotEqual(a["id"], b["id"])
        self.assertEqual(self.archive.db.execute("SELECT COUNT(*) FROM objects WHERE role='part'").fetchone()[0], 1)
        self.assertEqual(self.archive.db.execute("SELECT COUNT(*) FROM occurrences").fetchone()[0], 2)

    def test_an_interrupted_producer_is_sealed_as_partial_with_what_never_materialized(self):
        root = self.tree(files={"logs/1-build.log": b"built\n"})
        record = self.archive.capture(root, "job-logs", "j/logs", job="j", attempt=1,
                                      expected=["logs/1-build.log", "logs/2-prove.log", "outputs"])
        self.assertEqual(record["status"], "partial")
        self.assertEqual(record["absent"], ["logs/2-prove.log", "outputs"])
        gone = self.archive.capture(self.dir / "never-made", "job-outputs", "j/outputs", job="j", attempt=1)
        self.assertEqual((gone["status"], gone["gap"]["lost"], self.state(gone["id"])), ("missing", False, "missing_input"))

    def test_an_unclassified_kind_goes_to_restricted_custody(self):
        record = self.archive.capture(self.tree(), "something-new", "new/thing")
        self.assertEqual(record["access"], "restricted")
        self.assertTrue(list((self.dir / "home/spool/restricted").rglob("*.gz")))
        self.assertFalse((self.dir / "home/spool/ordinary").exists())

    def test_a_large_file_is_stored_in_parts_and_small_ones_in_bounded_packs(self):
        with mock.patch.object(artifacts, "PART_MAX", 3 << 20), mock.patch.object(artifacts, "PACK_MAX", 4096):
            big = os.urandom(7 << 20) + b"tail"
            small = {f"cases/p{i}/native.json": json.dumps({"case": i}).encode() * 40 for i in range(40)}
            root = self.tree(files={"big.bin": big, **small})
            record = self.archive.capture(root, "selector-cases", "examples/x/records/cases", run="r")
        roles = dict(self.archive.db.execute("SELECT role, COUNT(*) FROM objects GROUP BY role").fetchall())
        self.assertEqual(roles["part"], 3)  # 7 MiB and a tail, in parts of at most 3 MiB
        self.assertGreater(roles["pack"], 1)
        self.assertLessEqual(self.archive.db.execute("SELECT MAX(raw_bytes) FROM objects WHERE role='pack'").fetchone()[0], 4096 + 1024)
        self.upload()
        out = self.dir / "out"
        self.fresh_reader().fetch(record["id"], out, flat=True)
        self.assertEqual(self.restored(out), {"big.bin": big, **small})

    def test_a_capture_that_would_fill_the_disk_seals_nothing_and_says_to_keep_the_source(self):
        root = self.tree()
        with mock.patch.dict(os.environ, {"ITL_ORIGINALS_RESERVE": str(1 << 60)}):
            with self.assertRaises(artifacts.SpoolFull):
                self.archive.capture(root, "job-logs", "j/logs", job="j")
        self.assertEqual(self.archive.db.execute("SELECT COUNT(*) FROM occurrences").fetchone()[0], 0)
        self.assertEqual(list((self.dir / "home/spool").rglob("*.gz")), [])
        self.assertTrue((root / "logs/1-run.log").exists())

    def test_a_trace_log_is_one_object_named_by_the_digest_its_commits_use(self):
        import gzip
        data = b'{"made": "up"}\n' * 100  # far under SMALL_MAX: an ordinary capture would put it in a pack
        sha = hashlib.sha256(data).hexdigest()
        log = self.dir / "ws" / f"{sha}.jsonl.gz"
        log.parent.mkdir(parents=True)
        log.write_bytes(gzip.compress(data, mtime=0))
        record = self.archive.seal_log(log, sha, f"llm-dlc/traces/session-a/logs/{sha}.jsonl.gz", session="session-a")
        self.assertEqual((record["kind"], record["access"], record["raw"]), ("trace-log", "ordinary", {"bytes": len(data), "sha256": sha}))
        sealed = self.archive.object_path("ordinary", sha, "gzip")
        self.assertFalse(sealed.samefile(log))
        self.assertEqual(sealed.stat().st_mode & 0o222, 0)
        self.assertEqual(self.archive.seal_log(log, sha, "anything", session="session-a")["id"], record["id"])  # once a session
        other = self.archive.seal_log(log, sha, f"llm-dlc/traces/session-b/logs/{sha}.jsonl.gz", session="session-b")
        self.assertNotEqual(other["id"], record["id"])  # another session naming the same bytes: its own occurrence, one object
        self.assertEqual(self.archive.db.execute("SELECT COUNT(*) FROM objects WHERE digest=?", (sha,)).fetchone()[0], 1)
        log.unlink()  # the workspace goes; the log does not
        with contextlib.closing(artifacts.LogPreview()) as preview:
            self.assertEqual(preview.check_log(log, sha), len(data))
            with mock.patch.object(preview, "closed", return_value={"cause": "withdrawn", "at": "now"}):
                with self.assertRaisesRegex(artifacts.ManifestError, "closed"):
                    preview.check_log(log, sha)
        self.assertEqual(artifacts.log_from_archive(sha, self.dir / "back.jsonl.gz", remote=False), "spool")
        self.assertEqual(gzip.decompress((self.dir / "back.jsonl.gz").read_bytes()), data)
        # A file that is not the log of its name is never sealed under it, nor handed back as it.
        wrong = self.dir / f"{'a' * 64}.jsonl.gz"
        wrong.write_bytes(gzip.compress(data))
        with self.assertRaises(artifacts.ManifestError):
            self.archive.seal_log(wrong, "a" * 64, "wrong", session="session-a")
        self.assertIsNone(artifacts.log_from_archive("a" * 64, self.dir / "no.jsonl.gz", remote=False))
        sealed.chmod(0o600)
        sealed.write_bytes(gzip.compress(b"rotted\n"))  # the spool's copy damaged after it was sealed
        with contextlib.closing(artifacts.LogPreview()) as preview:
            log.write_bytes(gzip.compress(data, mtime=1))
            with self.assertRaisesRegex(artifacts.ManifestError, "encoding"):
                preview.check_log(log, sha)
            log.write_bytes(gzip.compress(data, mtime=0))
            self.assertEqual(preview.check_log(log, sha), len(data))
            self.assertEqual(gzip.decompress(sealed.read_bytes()), b"rotted\n")
        self.assertIsNone(artifacts.log_from_archive(sha, self.dir / "no.jsonl.gz", remote=False))
        self.assertFalse((self.dir / "no.jsonl.gz").exists())

    def test_a_trace_log_is_read_from_the_store_by_its_key_and_as_any_occurrence_is(self):
        import gzip
        data = b'{"made": "up"}\n' * 100
        sha = hashlib.sha256(data).hexdigest()
        log = self.dir / f"{sha}.jsonl.gz"
        log.write_bytes(gzip.compress(data, mtime=0))
        record = self.archive.seal_log(log, sha, f"llm-dlc/traces/session-a/logs/{sha}.jsonl.gz", session="session-a")
        self.assertEqual(self.upload()["objects"], {"remote_verified": 2})  # the log and its inventory
        self.assertTrue((self.dir / "store" / artifacts.BUCKETS["ordinary"] / artifacts.object_key(sha, "gzip")).exists())
        with mock.patch.dict(os.environ, {"ITL_ORIGINALS_HOME": str(self.dir / "another-machine"), "ITL_ORIGINALS_CACHE": str(self.dir / "its-cache")}), \
                mock.patch.object(DirStore, "list", side_effect=AssertionError("the store was listed")):
            self.assertEqual(artifacts.log_from_archive(sha, self.dir / "there.jsonl.gz"), "store")
            self.assertIsNone(artifacts.log_from_archive("b" * 64, self.dir / "absent.jsonl.gz"))
        self.assertEqual(gzip.decompress((self.dir / "there.jsonl.gz").read_bytes()), data)
        got = self.fresh_reader().fetch(record["id"], self.dir / "out", flat=True)  # and by its occurrence, like any other
        self.assertEqual((got["files"], (self.dir / "out").read_bytes()), (1, data))

    def test_switched_off_it_does_nothing(self):
        with mock.patch.dict(os.environ, {"ITL_ORIGINALS_OFF": "1"}):
            self.assertIsNone(self.archive.capture(self.tree(), "job-logs", "j/logs"))
            self.assertIsNone(self.archive.missing("job-logs", "j/logs", "made up"))
        self.assertEqual(self.archive.db.execute("SELECT COUNT(*) FROM occurrences").fetchone()[0], 0)

    def test_attempts_are_numbered_per_job(self):
        self.assertEqual([self.archive.begin_attempt("j"), self.archive.begin_attempt("j"), self.archive.begin_attempt("k")], [1, 2, 1])


class Streams(Case):
    def test_an_append_only_file_is_sealed_as_segments_and_any_past_prefix_restores(self):
        path = self.dir / "session.jsonl"
        path.write_bytes(b"one\n")
        first = self.archive.capture_stream(path, "session/s1", "session-transcript", "sessions/s1.jsonl", session="s1")
        self.assertIsNone(self.archive.capture_stream(path, "session/s1", "session-transcript", "sessions/s1.jsonl", session="s1"))
        with open(path, "ab") as f:
            f.write(b"two\n" * 400000)
        second = self.archive.capture_stream(path, "session/s1", "session-transcript", "sessions/s1.jsonl", session="s1")
        with open(path, "ab") as f:
            f.write(b"three\n")
        third = self.archive.capture_stream(path, "session/s1", "session-transcript", "sessions/s1.jsonl", session="s1")
        self.assertEqual(second["stream"]["offset"], 4)
        self.assertEqual(second["stream"]["predecessor"], first["id"])
        self.assertEqual(third["stream"]["prefix_sha256"], sha(path.read_bytes()))
        self.assertEqual(third["raw"]["bytes"], 6)
        self.assertEqual({first["access"], third["access"]}, {"restricted"})
        # the restricted archive is the watcher's: read here with the journal's own copies
        self.upload()
        reader = self.fresh_reader()
        with self.assertRaises(Unavailable) as refused:
            reader.fetch(second["id"], self.dir / "out", prefix=True)
        self.assertIn("restricted", str(refused.exception))

    def test_a_past_prefix_of_an_ordinary_stream_restores_exactly(self):
        path = self.dir / "run.log"
        versions = []
        for chunk in (b"alpha\n", b"beta\n" * 250000, b"gamma\n"):
            with open(path, "ab") as f:
                f.write(chunk)
            versions.append((self.archive.capture_stream(path, "log/run", "job-logs", "runs/run.log", run="r"), path.read_bytes()))
        self.upload()
        reader = self.fresh_reader()
        for i, (record, data) in enumerate(versions):
            out = self.dir / f"out{i}"
            done = reader.fetch(record["id"], out, prefix=True)
            self.assertEqual((out / "runs/run.log").read_bytes(), data)
            self.assertEqual(done["segments"], i + 1)

    def test_truncation_and_replacement_start_a_new_generation_and_keep_the_old(self):
        path = self.dir / "run.log"
        path.write_bytes(b"first version\n")
        old = self.archive.capture_stream(path, "log/run", "job-logs", "runs/run.log")
        path.write_bytes(b"short\n")
        cut = self.archive.capture_stream(path, "log/run", "job-logs", "runs/run.log")
        path.write_bytes(b"other bytes of the same length or more\n")
        swapped = self.archive.capture_stream(path, "log/run", "job-logs", "runs/run.log")
        self.assertEqual([old["stream"]["generation"], cut["stream"]["generation"], swapped["stream"]["generation"]], [1, 2, 3])
        self.assertEqual(cut["stream"]["why"], "truncated")
        self.assertIn("replaced", swapped["stream"]["why"])
        self.assertEqual([cut["stream"]["offset"], swapped["stream"]["predecessor"]], [0, None])
        self.upload()
        out = self.dir / "out"
        self.fresh_reader().fetch(old["id"], out, prefix=True)
        self.assertEqual((out / "runs/run.log").read_bytes(), b"first version\n")


class Transcripts(Case):
    def test_a_synced_session_is_sealed_as_streams_and_a_file_outside_a_clients_store_is_not(self):
        from factory.older import sync
        home = self.dir / "user"
        folder = home / ".claude/projects/-made-up-project"
        (folder / "s1/subagents").mkdir(parents=True)
        (folder / "s1.jsonl").write_bytes(b'{"turn": 1}\n')
        (folder / "s1/subagents/agent-a.jsonl").write_bytes(b'{"sub": 1}\n')
        stray = self.dir / "copy.jsonl"
        stray.write_bytes(b'{"turn": 1}\n')
        with mock.patch.object(Path, "home", lambda: home), mock.patch.dict(os.environ, {"ITL_ORIGINALS_UPLOAD": "manual"}):
            self.assertEqual(artifacts.transcript_key(folder / "s1.jsonl"), "claude/-made-up-project/s1.jsonl")
            self.assertIsNone(artifacts.transcript_key(stray))
            sync.seal_transcripts([folder / "s1.jsonl", stray])
            sync.seal_transcripts([folder / "s1.jsonl"])  # nothing gained: nothing sealed
            with open(folder / "s1.jsonl", "ab") as f:
                f.write(b'{"turn": 2}\n')
            sync.seal_transcripts([folder / "s1.jsonl"])
        rows = self.archive.rows()
        self.assertEqual([(r["kind"], r["access"], r["session"], r["stream"]["key"], r["stream"]["offset"]) for r in rows], [
            ("session-transcript", "restricted", "s1", "claude/-made-up-project/s1.jsonl", 0),
            ("session-transcript", "restricted", "s1", "claude/-made-up-project/s1/subagents/agent-a.jsonl", 0),
            ("session-transcript", "restricted", "s1", "claude/-made-up-project/s1.jsonl", 12)])

    def test_a_workspaces_run_records_are_sealed_file_by_file_as_they_grow_and_a_tests_folder_is_not(self):
        from factory.older import sync
        folder = self.dir / "made-up-workspace/llm-dlc/loop-summaries"
        (folder / "single-made-up").mkdir(parents=True)
        (folder / "2026-01-01-000000-made-up.md").write_text("cycle 1\n")
        (folder / "single-made-up/events.jsonl").write_text('{"n": 1}\n')
        with mock.patch.dict(os.environ, {"ITL_ORIGINALS_UPLOAD": "manual"}):
            with mock.patch.object(sync, "LOOP_SUMMARIES", folder):       # as a test of sync points it: not this checkout's
                self.assertEqual(sync.seal_run_records(), 0)
            self.assertEqual(self.archive.rows(), [])
            self.assertEqual(sync.seal_run_records(folder), 2)
            with mock.patch.object(artifacts.Archive, "capture_stream", side_effect=AssertionError("opened an unchanged file")):
                self.assertEqual((sync.seal_run_records(folder, missed := []), missed), (0, []))  # same sizes and times: no file is read
            with open(folder / "single-made-up/events.jsonl", "a") as f:
                f.write('{"n": 2}\n')
            (folder / "2026-01-01-000000-made-up.md").write_text("cycle 1, rewritten\n")
            self.assertEqual(sync.seal_run_records(folder), 2)
        rows = [(r["kind"], r["access"], r["logical"], r["stream"]["key"], r["stream"]["generation"], r["stream"]["offset"])
                for r in self.archive.rows()]
        md, events = "2026-01-01-000000-made-up.md", "single-made-up/events.jsonl"
        self.assertEqual(rows, [
            ("run-record", "restricted", f"llm-dlc/loop-summaries/{md}", f"run-records/made-up-workspace/{md}", 1, 0),
            ("run-record", "restricted", f"llm-dlc/loop-summaries/{events}", f"run-records/made-up-workspace/{events}", 1, 0),
            ("run-record", "restricted", f"llm-dlc/loop-summaries/{md}", f"run-records/made-up-workspace/{md}", 2, 0),       # rewritten: whole again
            ("run-record", "restricted", f"llm-dlc/loop-summaries/{events}", f"run-records/made-up-workspace/{events}", 1, 9)])  # appended: the gain
        with (mock.patch.object(artifacts, "home", side_effect=RuntimeError("made up")), mock.patch.object(sync, "log") as said,
              contextlib.redirect_stderr(io.StringIO()) as shown):
            self.assertEqual(sync.seal_run_records(folder), 0)            # and it never fails a sync
        self.assertIn("made up", said.call_args[0][0])
        self.assertIn("NOT archived yet (1 RuntimeError)", shown.getvalue())

    def test_sealing_never_fails_a_sync(self):
        from factory.older import sync
        with mock.patch.object(artifacts, "transcript_key", side_effect=RuntimeError("made up")), mock.patch.object(sync, "log") as said:
            sync.seal_transcripts([self.dir / "anything.jsonl"])
        self.assertIn("made up", said.call_args[0][0])


class Crashes(Case):
    def test_killed_after_the_intake_record_and_before_the_journal_the_occurrence_is_recovered(self):
        root = self.tree()
        with mock.patch.object(Archive, "_journal", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.archive.capture(root, "job-logs", "j/logs", job="j", attempt=1)
        self.assertEqual(self.archive.db.execute("SELECT COUNT(*) FROM occurrences").fetchone()[0], 0)
        again = Archive()  # the next process
        self.assertEqual(again.recover()["occurrences"], 1)
        self.assertEqual(again.recover()["occurrences"], 0)
        row = again.db.execute("SELECT * FROM occurrences").fetchone()
        self.assertEqual((row["state"], row["job"]), ("locally_sealed", "j"))
        again.upload(stores=self.stores)
        out = self.dir / "out"
        self.fresh_reader().fetch(row["id"], out)
        self.assertEqual(self.restored(out / "j/logs"), self.restored(root))
        again.close()

    def test_killed_before_the_intake_record_nothing_is_acknowledged_and_sealed_files_are_found(self):
        root = self.tree(files={"big": os.urandom(2 << 20)})
        with mock.patch.object(artifacts, "write_durably", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.archive.capture(root, "job-logs", "j/logs", job="j", attempt=1)
        found = self.archive.recover()
        self.assertEqual((found["occurrences"], found["damaged"]), (0, []))
        self.assertGreaterEqual(found["orphans"], 1)  # sealed, named by no record: kept, and uploaded like any other
        self.assertEqual(self.archive.db.execute("SELECT COUNT(*) FROM occurrences").fetchone()[0], 0)
        retried = self.archive.capture(root, "job-logs", "j/logs", job="j", attempt=1)  # the producer still has its source
        self.upload()
        self.assertEqual(self.state(retried["id"]), "remote_verified")

    def test_a_damaged_sealed_file_is_reported_and_never_registered(self):
        path = self.dir / "home/spool/ordinary/ab" / ("ab" + "0" * 62 + ".gz")
        path.parent.mkdir(parents=True)
        path.write_bytes(b"not gzip at all")
        found = self.archive.recover()
        self.assertEqual((found["orphans"], found["damaged"]), (0, [str(path)]))


class Draining(Case):
    def setUp(self):
        # Preserve the actual spool files, SQLite transactions and kernel
        # locks. No crash is simulated here, including during schema setup.
        self.enterContext(mock.patch.object(os, "fsync", lambda fd: None))
        self.enterContext(mock.patch.object(artifacts, "SCHEMA_SQL", "PRAGMA synchronous=OFF;\n" + artifacts.SCHEMA_SQL))
        super().setUp()

    def test_drain_uses_the_first_object_free_of_both_retry_and_lease(self):
        self.archive.capture(self.tree(), "job-logs", "demo", job="demo", attempt=1)
        self.assertEqual(self.archive._next_due(), 0)
        db = self.archive.db
        db.execute("UPDATE objects SET next_try=105, lease_until=130, state='transferring'")
        db.execute("UPDATE objects SET next_try=115, lease_until=102, state='retryable_error' WHERE role='manifest'")
        self.assertEqual(self.archive._next_due(), 115)
        db.execute("UPDATE objects SET state='remote_verified' WHERE role='manifest'")
        self.assertEqual(self.archive._next_due(), 130)
        db.execute("UPDATE objects SET state='integrity_failure'")
        self.assertIsNone(self.archive._next_due())

    def test_the_service_waits_for_receipts_marks_or_objects_and_keeps_its_original_limit(self):
        import fcntl

        successor = (Path("other"), "new code")
        for receipts, marks, due_in, host, delays, worked in (
                ([1], 0, None, None, [60]*3, [0, 120, 180]),
                ([], 1, None, None, [60]*3, [0, 120, 180]),
                ([], 0, 45, None, [45]*4, [0, 90, 135, 180]),
                ([], 0, 45, successor, [], [0])):
            with self.subTest(receipts=receipts, marks=marks, due_in=due_in, host=host), contextlib.ExitStack() as stack:
                now, waits, passes = 0, [], []
                slot = stack.enter_context(open(self.archive.root / "uploader.lock", "a"))
                clock = stack.enter_context(mock.patch.object(artifacts, "time", wraps=time))

                def read_clock():
                    self.assertLess(clock.time.call_count, 20, "the uploader never left")
                    return now

                def advance(seconds):
                    nonlocal now
                    self.assertIsNone(host, "the old uploader kept waiting after handover")
                    waits.append(seconds)
                    now += seconds
                    # The slot is busy at the second look only. The stayer must try again.
                    fcntl.flock(slot, fcntl.LOCK_EX | fcntl.LOCK_NB if len(waits) == 1 else fcntl.LOCK_UN)

                clock.time.side_effect = read_clock
                clock.sleep.side_effect = advance
                stack.enter_context(mock.patch.object(artifacts, "STAY_SECONDS", 150))
                stack.enter_context(mock.patch.object(artifacts, "hosts_code", return_value=host))
                stack.enter_context(mock.patch.multiple(self.archive, _passes=lambda *_: passes.append(now),
                                    _next_due=lambda: now + due_in if due_in is not None else None,
                                    receipts_waiting=lambda: receipts, marks_waiting=lambda: marks))
                handover = stack.enter_context(mock.patch.object(self.archive, "_hand_over"))
                with contextlib.redirect_stdout(io.StringIO()):
                    done = self.archive.drain(stay=True)
                self.assertEqual((waits, passes, done and done["errors"]), (delays, worked, []))
                self.assertEqual(handover.call_args_list, [mock.call(host[0])] if host else [])

    def test_only_one_stayer_and_a_second_drainer_can_finish_while_it_waits(self):
        import fcntl
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event

        # A part, a pack and the inventory, all small.
        with mock.patch.object(artifacts, "SMALL_MAX", 32):
            record = self.archive.capture(self.tree(files={"a": b"a"*64, "b": b"b"}), "job-logs", "j", job="j", attempt=1)
        waiting, resume = Event(), Event()

        def pause(delay):
            self.assertFalse(waiting.is_set(), "the first uploader waited again after settlement")
            waiting.set()
            self.assertTrue(resume.wait(15), "the test did not release its barrier")

        def first():
            with contextlib.closing(Archive()) as archive:
                return archive.drain(workers=1, stay=True, wait=pause)

        store = self.stores["ordinary"]
        store.faults["put"] = True
        with mock.patch.object(artifacts, "store_for", return_value=store), \
                mock.patch.object(artifacts, "hosts_code", return_value=None) as host, ThreadPoolExecutor(1) as pool:
            sleeper = pool.submit(first)
            try:
                self.assertTrue(waiting.wait(15), "the first uploader did not reach its wait")
                with open(self.archive.root / "stayer.lock", "a") as stayer, open(self.archive.root / "uploader.lock", "a") as slot:
                    self.assertRaises(BlockingIOError, fcntl.flock, stayer, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    fcntl.flock(slot, fcntl.LOCK_EX | fcntl.LOCK_NB)
                self.assertEqual(self.state(record["id"]), "retryable_error")
                store.faults.clear()
                self.assertEqual(self.archive.retry_now(), 3)
                done = self.archive.drain(workers=1, stay=True, wait=lambda _: self.fail("second uploader waited"))
                self.assertEqual((done["objects"], done["intents"], done["receipts"], done["errors"]),
                                 ({"remote_verified": 3}, 1, 1, []))
                self.assertEqual(host.call_count, 1)  # only the first stayed to check for a handover
                self.assertEqual(self.state(record["id"]), "remote_verified")
                receipt = self.fresh_reader().receipt(record["id"])
                self.assertEqual(receipt["custody"]["objects"], 3)
            finally:
                resume.set()
            ended = sleeper.result(timeout=15)
        self.assertEqual((ended["objects"], ended["receipts"], ended["passes"]), ({"retryable_error": 3}, 0, 2))
        self.assertEqual(self.archive.db.execute("SELECT SUM(attempts) FROM objects").fetchone()[0], 6)


class EmptyFailures(Case):
    def setUp(self):
        # As in Draining: real files and transactions, without waiting for the disk.
        self.enterContext(mock.patch.object(os, "fsync", lambda fd: None))
        self.enterContext(mock.patch.object(artifacts, "SCHEMA_SQL", "PRAGMA synchronous=OFF;\n" + artifacts.SCHEMA_SQL))
        super().setUp()

    # guards: esc-e9b87a7122e64eacbba88a39004beb1e
    def test_a_promotion_counts_an_output_as_never_produced_only_by_that_attempts_own_failure(self):
        """Each job lacks one output. The promoted commits hold its result ("range") or only the archive does ("archive")."""
        head, none = "a" * 40, "no output"
        cases = {  # what differs from a failure without outputs, and whether each path may take the result as the reason
            "failed": ({}, True, True),
            "memory": ({"status": "out-of-memory"}, True, True),
            "passed": ({"status": "passed"}, False, False),
            "partial": ({"outputs": [{"path": "one"}]}, False, False),
            "other-output": ({"originals": {"attempt": 1, "occurrences": {"outputs": "f" * 32}}}, False, False),
            "lost": ({}, False, False),
            # The archive finds a result by its job. So it has to compare what a result in the commits is trusted for.
            "other-attempt": ({"attempt": {"id": "second"}}, None, False),
            "other-number": ({"originals": {"attempt": 2}}, None, False),
            "other-source": ({"sourceCommit": "b" * 40}, None, False),
            "other-job": ({"id": "another"}, None, False),
            "unsent": ({}, None, False),
        }
        committed, expected, receipts, jobs = {}, {}, {}, []
        for path, column in (("range", 1), ("archive", 2)):
            for case, row in cases.items():
                if row[column] is None:
                    continue
                job = f"20261211-000000-{path}-{case}"
                meta = {"job": job, "attempt": 1, "source": {"commit": head}}
                gone = self.archive.missing("job-outputs", f"{job}/outputs", none, lost=case == "lost", notes={"attemptId": "first"}, **meta)["id"]
                data = {"id": job, "status": "failed", "outputs": [], "sourceCommit": head, "attempt": {"id": "first"}, **row[0]}
                data["originals"] = {"attempt": 1, "occurrences": {"outputs": gone}, **data.get("originals", {})}
                expected[gone] = job, row[column]
                if path == "range":
                    jobs.append(job)
                    committed[job] = json.dumps(data).encode()
                else:
                    record = self.dir / f"{job}.json"
                    record.write_text(json.dumps(data))
                    receipts[job] = self.archive.capture(record, "job-result", f"{job}/result.json", **meta)["id"]
        db = self.archive.db
        db.execute("UPDATE objects SET state='remote_verified'")
        db.execute("UPDATE occurrences SET state='remote_verified' WHERE kind='job-result' AND job NOT LIKE '%unsent'")
        repo = mock.Mock(**{"tree_files.side_effect": lambda wanted: {
            key: committed[Path(key[1]).parent.name] for key in wanted if Path(key[1]).parent.name in committed}})

        found = promotion_records.originals(mock.Mock(repo=repo), [{"commit": head, "jobs": jobs, "trailers": []}], head, traces=[])

        rows = {row["id"]: row for row in found["occurrences"] if row["kind"] == "job-outputs"}
        self.assertEqual(set(rows), set(expected))
        for gone, (job, explained) in expected.items():
            with self.subTest(job=job):
                self.assertEqual(rows[gone]["state"], "missing_input")  # The archive's own answer stays.
                self.assertEqual(rows[gone].get("absence"), "failed job reported no outputs" if explained else None)
                self.assertEqual(rows[gone].get("absenceReceipt"), receipts.get(job) if explained else None)
                self.assertEqual(f"{gone} (job-outputs, unexplained missing input)" in found["unverified"], not explained)
        self.assertEqual(found["by_kind"]["job-outputs"], {"not_produced": 4, "missing_input": len(expected) - 4})


class Uploads(Case):
    def one(self, **kwargs):
        return self.archive.capture(self.tree(files={"log": os.urandom(2 << 20), "small": b"s\n"}), "job-logs", "j/logs", job="j", attempt=1, **kwargs)

    def test_verified_only_after_the_stores_bytes_are_read_back(self):
        record = self.one()
        done = self.upload()
        self.assertEqual(done["objects"], {"remote_verified": 3})  # the part, the pack and the inventory
        self.assertEqual((done["receipts"], done["intents"]), (1, 1))
        self.assertEqual(self.state(record["id"]), "remote_verified")
        self.assertTrue(self.archive.releasable(record["id"]))
        receipt = json.loads((self.dir / "store" / artifacts.BUCKETS["ordinary"] / "occurrences" / artifacts.id_date(record["id"])
                              / f"{record['id']}.json").read_text())
        self.assertEqual(receipt["custody"]["state"], "remote_verified")
        self.assertEqual(receipt["custody"]["objects"], 3)
        self.assertEqual(self.upload()["objects"], {})  # nothing left to do

    def test_store_offline_everything_stays_sealed_and_local_only_then_goes_through(self):
        record = self.one()
        self.stores["ordinary"].faults["put"] = True
        done = self.upload()
        self.assertTrue(done["errors"])
        self.assertFalse(self.archive.releasable(record["id"]))
        status = self.archive.status()
        self.assertIn("on this machine only", status["exposure"])
        self.assertEqual(self.archive.rows(id=record["id"])[0]["custody"]["state"], "retryable_error")
        self.stores["ordinary"].faults.clear()
        self.archive.db.execute("UPDATE objects SET next_try=0")  # the backoff has passed
        self.upload()
        self.assertEqual(self.state(record["id"]), "remote_verified")
        self.assertGreaterEqual(self.archive.status()["objects"]["remote_verified"]["retries"], 1)

    def writes(self):
        """Count what the store is sent and what it creates: [puts sent, objects created]."""
        counted, real = [0, 0], DirStore.put_if_absent

        def put(store, key, path, digest=None):
            if key.startswith("objects/"):
                counted[0] += 1
            made = False
            try:
                made = real(store, key, path, digest)
                return made
            except artifacts.StoreError as e:
                made = e.uncertain  # the fault after the put: the object is there
                raise
            finally:
                counted[1] += bool(made) and key.startswith("objects/")
        return counted, mock.patch.object(DirStore, "put_if_absent", put)

    def test_put_accepted_and_the_answer_lost_the_store_is_asked_and_nothing_is_sent_twice(self):
        record = self.one()
        self.stores["ordinary"].faults["put-after"] = lambda key: key.startswith("objects/")
        counted, patched = self.writes()
        with patched:
            done = self.upload()  # each put reaches the store and its answer is lost: what the store holds decides
        self.assertEqual((done["objects"], counted), ({"remote_verified": 3}, [3, 3]))
        self.assertEqual(self.state(record["id"]), "remote_verified")
        self.assertEqual(self.archive.db.execute("SELECT MAX(attempts) FROM objects").fetchone()[0], 1)  # in the same attempt
        self.assertEqual(len(list((self.dir / "store" / artifacts.BUCKETS["ordinary"] / "occurrences").rglob("*.json"))), 1)

    def test_killed_after_the_store_took_a_put_the_next_attempt_asks_before_it_sends(self):
        record = self.one()
        counted, patched = self.writes()
        with patched:
            with mock.patch.object(artifacts, "read_verified", side_effect=KeyboardInterrupt("killed after the put")):
                with self.assertRaises(KeyboardInterrupt):
                    self.archive.upload(stores=self.stores, workers=1)
            self.assertEqual(counted, [1, 1])  # one object reached the store; nothing here says so
            again = Archive()  # a restart: its lease has run out
            again.db.execute("UPDATE objects SET lease_until=0")
            again.upload(stores=self.stores)
            self.assertEqual(self.state(record["id"]), "remote_verified")
            self.assertEqual(counted, [3, 3])  # the other two were sent; the first was found, and not sent again
            again.close()

    def test_a_put_the_store_never_took_is_tried_again_after_its_backoff(self):
        record = self.one()
        self.stores["ordinary"].faults["put"] = True
        self.upload()
        waits = [r["next_try"] - time.time() for r in self.archive.db.execute("SELECT next_try FROM objects")]
        self.assertTrue(all(14 < w <= 30 for w in waits), waits)  # the first retry's wait: half of 30 s, and half at random
        self.assertEqual(self.upload()["objects"], {})  # not due: a pass now leaves them alone
        self.stores["ordinary"].faults.clear()
        self.archive.db.execute("UPDATE objects SET next_try=0")
        counted, patched = self.writes()
        with patched:
            self.upload()
        self.assertEqual((self.state(record["id"]), counted), ("remote_verified", [3, 3]))  # confirmed absent, then sent

    def test_killed_after_the_put_and_before_the_receipt(self):
        record = self.one()
        with mock.patch.object(Archive, "_finalize", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.upload()
        self.assertNotEqual(self.state(record["id"]), "remote_verified")
        self.assertFalse(self.archive.releasable(record["id"]))
        with self.assertRaises(Unavailable) as pending:
            self.fresh_reader().fetch(record["id"], self.dir / "out")
        self.assertIn("pending", str(pending.exception))
        self.upload()
        self.assertEqual(self.state(record["id"]), "remote_verified")

    def test_a_lease_left_by_a_killed_worker_is_taken_up_once_it_runs_out(self):
        record = self.one()
        self.assertEqual(len(self.archive._lease(10)), 3)  # a worker took them and died
        other = Archive()
        self.assertEqual(other._lease(10), [])  # still leased: a second worker leaves them alone
        other.db.execute("UPDATE objects SET lease_until=0")
        other.upload(stores=self.stores)
        self.assertEqual(self.state(record["id"]), "remote_verified")
        self.assertEqual(other.db.execute("SELECT MAX(attempts) FROM objects").fetchone()[0], 2)
        other.close()

    def test_a_lease_is_taken_as_work_starts_and_only_its_holder_records_the_outcome(self):
        self.one()
        self.assertEqual(sum(self.archive.upload(stores=self.stores, limit=1)["objects"].values()), 1)
        self.assertEqual([r[0] for r in self.archive.db.execute("SELECT attempts FROM objects ORDER BY attempts")], [0, 0, 1])  # not all at once
        slow = self.archive._claim()  # a worker starts an object, and stalls past its lease
        other = Archive()
        self.assertNotEqual(other.worker, self.archive.worker)
        other.db.execute("UPDATE objects SET lease_until=0 WHERE digest=?", (slow["digest"],))
        taken = other._claim()
        self.assertEqual((taken["digest"], taken["lease_gen"]), (slow["digest"], slow["lease_gen"] + 1))
        self.assertEqual(other.upload_object(taken, self.stores["ordinary"]), "remote_verified")
        # The stalled worker comes back with a failure: the lease is no longer its own, and its word is not taken.
        self.assertFalse(self.archive._settle_object(slow, "retryable_error", "a late, wrong answer"))
        self.assertEqual(self.archive.upload_object(slow, self.stores["ordinary"]), "lease_lost")
        state = other.db.execute("SELECT state, last_error FROM objects WHERE digest=?", (slow["digest"],)).fetchone()
        self.assertEqual((state["state"], state["last_error"]), ("remote_verified", None))
        other.close()

    def test_a_caller_puts_its_own_occurrences_first_and_no_other_backoff_is_forgotten(self):
        mine = self.one()
        theirs = self.archive.capture(self.tree("other", {"big": os.urandom(2 << 20)}), "job-logs", "k/logs", job="k", attempt=1)
        self.stores["ordinary"].faults["put"] = True
        self.upload()  # the store is down: everything failed, and waits
        self.stores["ordinary"].faults.clear()
        waits = lambda: {r["digest"]: r["next_try"] for r in self.archive.db.execute("SELECT digest, next_try FROM objects")}
        before = waits()
        with mock.patch.dict(os.environ, {"ITL_ORIGINALS_STORE": f"dir:{self.dir / 'store'}"}):
            left = self.archive.settle([mine["id"]])
        self.assertEqual((left["pending"], self.state(mine["id"])), ([], "remote_verified"))
        self.assertEqual(self.state(theirs["id"]), "retryable_error")  # still waiting out its own backoff
        untouched = [d for d, at in waits().items() if at == before[d] and at > time.time()]
        self.assertEqual(len(untouched), 2)  # the other occurrence's object and inventory
        # Another uploader holds the spool: the caller waits for it, and starts nothing of its own.
        import fcntl
        self.archive.db.execute("UPDATE objects SET next_try=0")
        with open(self.archive.root / "uploader.lock", "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            with mock.patch.object(Archive, "upload", side_effect=AssertionError("a second uploader ran")):
                left = self.archive.settle([theirs["id"]], timeout=1.5)
        self.assertEqual([state for _, state in left["pending"]], ["retryable_error"])

    def test_a_caller_that_settles_its_own_leaves_the_backlog_alone_and_keeps_to_its_deadline(self):
        # This checks effects across multiple passes, not durability across a power cut.
        self.enterContext(mock.patch.object(os, "fsync", lambda fd: None))
        self.archive.db.execute("PRAGMA synchronous=OFF")
        # One lane on this fixture's budget. Nobody else can already have a transfer in flight.
        self.enterContext(mock.patch.dict(os.environ, {"ITL_TRANSFER_REQUESTS": "1"}))
        backlog = [self.archive.capture(self.tree(f"b{n}", {"log": bytes([n])*128}), "job-logs", f"b{n}/logs", job=f"b{n}", attempt=1)
                   for n in range(6)]
        with mock.patch.object(artifacts, "SMALL_MAX", 32):
            mine = self.archive.capture(self.tree(files={"part": b"p"*64, "pack": b"q"}), "job-logs", "j", job="j", attempt=1)
        left = self.archive.settle([mine["id"]])
        self.assertEqual((left["pending"], self.state(mine["id"])), ([], "remote_verified"))
        # Nothing of the backlog was started: no object tried, no intent written. It is the uploader's, in its own time.
        count = lambda sql: self.archive.db.execute(sql).fetchone()[0]
        self.assertEqual(count("SELECT COUNT(*) FROM objects WHERE attempts>0"), 3)  # the caller's part, pack and inventory
        self.assertEqual(count("SELECT COUNT(*) FROM events WHERE event='intent written'"), 1)
        self.assertNotIn("remote_verified", {self.state(b["id"]) for b in backlog})
        ids = [b["id"] for b in backlog]
        intents = {f"intents/{artifacts.id_date(i)}/{i}.json" for i in ids}
        pending = {"pending": [(i, "locally_sealed") for i in ids], "errors": []}
        store = self.stores["ordinary"]
        puts, gets = [], []
        store.faults["get"] = gets.append

        # Advance only the archive's clock. A started object still needs its
        # readback after the deadline, but no new work may start then.
        with mock.patch.object(artifacts, "time", wraps=time) as clock, mock.patch.object(artifacts, "store_for", return_value=store):
            def put(key):
                puts.append(key)
                if len(puts) == 1:
                    clock.time.return_value = 101  # first intent finishes past the deadline
                if len(puts) == len(ids) + 1:
                    clock.time.return_value = 102  # first object reaches the next deadline exactly
                if len(puts) == len(ids) + 12:
                    clock.time.return_value = 103  # last object finishes too late to start receipts

            store.faults["put"] = put
            clock.time.return_value = 100
            self.assertEqual(self.archive.settle(ids, timeout=0.5), pending)
            self.assertEqual((len(puts), gets), (1, []))
            self.assertIn(puts[0], intents)
            self.assertEqual(count("SELECT SUM(attempts) FROM objects"), 3)
            self.assertEqual(self.archive.settle(ids, timeout=1), pending)
            self.assertCountEqual(puts[:-1], intents)
            self.assertTrue(puts[-1].startswith("objects/"))
            self.assertEqual(gets, [puts[-1]])
            self.assertEqual(count("SELECT SUM(attempts) FROM objects"), 4)
            self.assertEqual(self.archive.settle(ids, timeout=1), pending)
            self.assertEqual(len(puts), 6 + 12)
            self.assertCountEqual(gets, puts[6:])
            self.assertEqual(self.archive.settle(ids), {"pending": [], "errors": []})
        self.assertEqual(len(puts), 6 + 12 + 6)
        self.assertEqual(len(set(puts)), len(puts))
        self.assertCountEqual(puts[-6:], [f"occurrences/{artifacts.id_date(i)}/{i}.json" for i in ids])
        self.assertTrue(all(self.state(i) == "remote_verified" for i in ids))

    @cost("timing", "0.05 s lock-poll loop and <2.0 s wall-clock bound around staying uploader drain (flaky under load); "
          "no longer checks staying uploader lock release during sleep and concurrent second drainer handoff by default")
    def test_a_staying_uploader_gives_its_place_back_while_it_sleeps_and_one_process_stays(self):
        import fcntl
        import threading
        self.one()
        self.stores["ordinary"].faults["put"] = True  # the store is down: what was tried waits out a backoff
        ended = []

        def stayer():
            archive = Archive()
            try:
                ended.append(archive.drain(stay=True))
            finally:
                archive.close()
        with mock.patch.object(artifacts, "store_for", lambda access, role="reader": self.stores[access]), \
                mock.patch.object(artifacts, "STAY_POLL", 0.3), mock.patch.object(artifacts, "STAY_SECONDS", 2.5):
            th = threading.Thread(target=stayer)
            th.start()
            try:
                free, staying = False, False
                for _ in range(100):  # until it has made its pass and sleeps
                    time.sleep(0.05)
                    with open(self.archive.root / "stayer.lock", "a") as s, open(self.archive.root / "uploader.lock", "a") as u:
                        try:
                            fcntl.flock(s, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        except BlockingIOError:
                            staying = True
                        try:
                            fcntl.flock(u, fcntl.LOCK_EX | fcntl.LOCK_NB)
                            free = staying and self.archive.db.execute("SELECT COUNT(*) FROM objects WHERE attempts>0").fetchone()[0] > 0
                        except BlockingIOError:
                            pass
                    if free:
                        break
                self.assertTrue(free, "the uploader's place was held through its sleep")
                # A second uploader asked to stay takes the place, works what is due and leaves: it does not sleep too.
                self.stores["ordinary"].faults.clear()
                self.archive.db.execute("UPDATE objects SET next_try=0")
                other = Archive()
                started = time.monotonic()
                done = other.drain(stay=True)
                other.close()
                self.assertEqual((done["objects"], done["receipts"]), ({"remote_verified": 3}, 1))
                self.assertLess(time.monotonic() - started, 2.0)
            finally:
                th.join(15)
        self.assertFalse(th.is_alive())
        self.assertEqual(len(ended), 1)  # with nothing left waiting, the one that stayed ended at its next look

    def test_a_lease_runs_from_the_puts_admission_and_a_claim_lost_in_the_wait_sends_nothing(self):
        import threading
        import transfers
        self.one()
        rows = self.archive._lease(10)
        lost, kept = rows[0], rows[1]
        key = lambda r: self.dir / "store" / artifacts.BUCKETS["ordinary"] / artifacts.object_key(r["digest"], r["encoding"])
        budget = transfers.budget()
        held = [budget.admit("made-up", "PUT", write=True) for _ in range(budget.settings["writes"])]  # every write slot is taken
        result = []

        def worker():
            archive = Archive()
            try:
                result.append(archive.upload_object(lost, self.stores["ordinary"]))
            finally:
                archive.close()
        th = threading.Thread(target=worker)
        th.start()
        try:
            time.sleep(0.3)
            self.assertEqual(result, [])  # waiting for a slot
            other = Archive()  # the lease runs out during the wait, and another worker takes the object
            other.db.execute("UPDATE objects SET lease_until=0 WHERE digest=?", (lost["digest"],))
            taken = other._claim()
            self.assertEqual((taken["digest"], taken["lease_gen"]), (lost["digest"], lost["lease_gen"] + 1))
        finally:
            for slot in held:
                slot.done()
            th.join(15)
        self.assertEqual(result, ["lease_lost"])
        self.assertFalse(key(lost).exists())  # admitted at last, it sent nothing: the object is the other worker's to send
        self.assertEqual(other.upload_object(taken, self.stores["ordinary"]), "remote_verified")
        other.close()
        # A lease nobody took meanwhile is the worker's still, and its clock starts as the put is admitted.
        self.archive.db.execute("UPDATE objects SET lease_until=? WHERE digest=?", (time.time() - 5, kept["digest"]))
        real, left = DirStore.put_if_absent, []

        def put(store, k, path, digest=None):
            seen = Archive()
            try:
                left.append(seen.db.execute("SELECT lease_until FROM objects WHERE digest=?", (kept["digest"],)).fetchone()[0] - time.time())
            finally:
                seen.close()
            return real(store, k, path, digest)
        with mock.patch.object(DirStore, "put_if_absent", put):
            self.assertEqual(self.archive.upload_object(kept, self.stores["ordinary"]), "remote_verified")
        self.assertGreater(left[0], artifacts.LEASE_SECONDS - 60)

    def test_a_read_back_tells_the_budget_its_size_and_an_attempt_that_ends_in_no_stores_error_is_one_that_failed(self):
        import transfers
        record = self.one()
        real_admit, asked = transfers.Budget.admit, []

        def admit(budget, endpoint, method, **kwargs):
            asked.append((method, kwargs.get("size")))
            return real_admit(budget, endpoint, method, **kwargs)
        part = self.archive.db.execute("SELECT * FROM objects WHERE role='part'").fetchone()
        real_upload = Archive.upload_object

        def upload_object(archive, r, store):
            if r["digest"] == part["digest"] and r["attempts"] == 1:
                raise RuntimeError("made up: no store said this")
            return real_upload(archive, r, store)
        with mock.patch.object(transfers.Budget, "admit", admit), mock.patch.object(Archive, "upload_object", upload_object):
            done = self.upload()
        # The pass went on with the other objects, and the attempt is recorded as failed, with what happened: it waits
        # out a backoff and is counted, where it used to stay `transferring` until its lease ran out.
        self.assertEqual(done["objects"], {"remote_verified": 2, "retryable_error": 1})
        self.assertEqual(done["errors"], ["RuntimeError: made up: no store said this"])
        row = self.archive.db.execute("SELECT state, last_error, next_try FROM objects WHERE digest=?", (part["digest"],)).fetchone()
        self.assertEqual((row["state"], row["last_error"]), ("retryable_error", "RuntimeError: made up: no store said this"))
        self.assertGreater(row["next_try"], time.time())
        self.archive.db.execute("UPDATE objects SET next_try=0")
        with mock.patch.object(transfers.Budget, "admit", admit):
            self.upload()
        self.assertEqual(self.state(record["id"]), "remote_verified")
        reads = [size for method, size in asked if method == "GET" and size is not None]  # a receipt's read-back is small, and says nothing
        self.assertGreaterEqual(len(reads), 3)  # each object's read-back says how much it will read
        self.assertTrue(any(size > transfers.LARGE_BYTES for size in reads))  # the 2 MiB part: a large read, and admitted as one

    def test_every_request_is_admitted_by_the_hosts_budget_however_many_ask(self):
        import threading
        import transfers
        for n in range(12):
            self.archive.capture(self.tree(f"t{n}", {"log": os.urandom(40_000 if n % 3 else 2 << 20)}), "job-logs", f"j{n}/logs", job=f"j{n}", attempt=1)
        now, most, guard = {"requests": 0, "writes": 0}, {"requests": 0, "writes": 0}, threading.Lock()
        real_put, real_open = DirStore.put_if_absent, DirStore.open

        @contextlib.contextmanager
        def counted(*kinds):
            with guard:
                for k in kinds:
                    now[k] += 1
                    most[k] = max(most[k], now[k])
            try:
                time.sleep(0.01)
                yield
            finally:
                with guard:
                    for k in kinds:
                        now[k] -= 1

        def put(store, key, path, digest=None):
            with counted("requests", "writes"):
                return real_put(store, key, path, digest)

        def opened(store, key):
            with counted("requests"):
                return real_open(store, key)
        with mock.patch.object(DirStore, "put_if_absent", put), mock.patch.object(DirStore, "open", opened), \
                mock.patch.dict(os.environ, {"ITL_ORIGINALS_STORE": f"dir:{self.dir / 'store'}"}):
            def uploader():  # a journal connection of its own, as a process of its own has
                archive = Archive()
                try:
                    archive.upload(workers=16)
                finally:
                    archive.close()
            # four uploaders at once, as a promotion beside two commits and a drain
            threads = [threading.Thread(target=uploader) for _ in range(4)]
            for th in threads:
                th.start()
            for th in threads:
                th.join()
            self.archive.upload()  # what met another uploader's lease, or a receipt whose objects another verified
        self.assertEqual(self.archive.db.execute("SELECT COUNT(*) FROM occurrences WHERE state!='remote_verified'").fetchone()[0], 0)
        self.assertLessEqual(most["requests"], 4)
        self.assertLessEqual(most["writes"], 2)
        self.assertEqual(most["writes"], 2)  # and the budget is used, not only respected
        doc = transfers.report(1)
        self.assertLessEqual(doc["peak_requests_in_flight"], 4)
        self.assertLessEqual(doc["peak_writes_in_flight"], 2)
        puts = doc["endpoints"][f"dir:{artifacts.BUCKETS['ordinary']} PUT"]
        self.assertEqual(puts["outcomes"].get("ok"), 48)  # of each of the 12: an intent, its bytes, its inventory, its receipt
        self.assertGreaterEqual(doc["custody"]["verified_objects"], 24)

    def test_two_workers_uploading_the_same_object_agree(self):
        record = self.one()
        rows = self.archive.db.execute("SELECT * FROM objects").fetchall()
        other = Archive()
        for r in rows:  # both put every object, whatever the journal says of leases
            self.assertEqual(self.archive.upload_object(r, self.stores["ordinary"]), "remote_verified")
            self.assertEqual(other.upload_object(r, self.stores["ordinary"]), "remote_verified")
        self.upload()
        self.assertEqual(self.state(record["id"]), "remote_verified")
        other.close()

    def test_other_bytes_under_the_same_key_are_an_integrity_failure_never_a_success(self):
        record = self.one()
        part = self.archive.db.execute("SELECT * FROM objects WHERE role='part'").fetchone()
        key = self.dir / "store" / artifacts.BUCKETS["ordinary"] / artifacts.object_key(part["digest"], part["encoding"])
        key.parent.mkdir(parents=True)
        key.write_bytes(os.urandom(64))  # someone else's bytes, under this object's name
        done = self.upload()
        self.assertEqual(done["objects"].get("integrity_failure"), 1)
        self.assertEqual(self.state(record["id"]), "integrity_failure")
        self.assertFalse(self.archive.releasable(record["id"]))
        self.assertTrue(self.archive.object_path("ordinary", part["digest"], part["encoding"]).exists())  # still pinned here
        self.assertEqual(list((self.dir / "store").rglob("occurrences/**/*.json")), [])
        self.assertEqual(self.archive.status()["errors"][0]["state"], "integrity_failure")

    def test_a_truncated_object_in_the_store_is_not_verified(self):
        self.one()
        part = self.archive.db.execute("SELECT * FROM objects WHERE role='part'").fetchone()
        stored = self.archive.object_path("ordinary", part["digest"], part["encoding"]).read_bytes()
        key = self.dir / "store" / artifacts.BUCKETS["ordinary"] / artifacts.object_key(part["digest"], part["encoding"])
        key.parent.mkdir(parents=True)
        key.write_bytes(stored[:len(stored) // 2])
        self.assertEqual(artifacts.read_verified(self.stores["ordinary"], artifacts.object_key(part["digest"], part["encoding"]),
                                                 part["digest"], part["encoding"], part["raw_bytes"]), "mismatch")

    def test_many_occurrences_go_up_on_several_threads_and_a_drain_stops_when_nothing_is_left(self):
        made = [self.archive.capture(self.tree(f"t{i}", {"log": os.urandom(1 << 20) + bytes([i]), "small": b"s%d\n" % i}),
                                     "job-logs", f"j{i}/logs", job=f"j{i}", attempt=1) for i in range(12)]
        with mock.patch.object(artifacts, "store_for", lambda access, role="reader": self.stores[access]):
            total = self.archive.drain(workers=4)
        self.assertEqual((total["objects"], total["receipts"], total["intents"], total["errors"]),
                         ({"remote_verified": 36}, 12, 12, []))
        self.assertEqual(total["passes"], 2)  # the second found nothing to do
        self.assertEqual({self.state(m["id"]) for m in made}, {"remote_verified"})
        self.assertEqual(self.archive.db.execute("SELECT MAX(attempts) FROM objects").fetchone()[0], 1)  # each object put once

    def test_a_second_uploader_leaves_the_spool_to_the_first(self):
        import fcntl
        with open(self.dir / "home/uploader.lock", "w") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            self.assertIsNone(Archive().drain())

    def test_a_kick_is_refused_when_uploads_are_manual_or_capture_is_off(self):
        with mock.patch.dict(os.environ, {"ITL_ORIGINALS_UPLOAD": "manual"}):
            self.assertFalse(artifacts.kick())
        with mock.patch.dict(os.environ, {"ITL_ORIGINALS_OFF": "1"}):
            self.assertFalse(artifacts.kick())

    def test_a_gap_is_recorded_remotely_and_read_as_missing(self):
        gap = self.archive.missing("job-logs", "old/logs/3-prove.log", "shortened before capture existed", lost=True, job="old",
                                   derivatives=[{"what": "head and tail", "where": "verification/results/old/logs/3-prove.log", "sha256": "0" * 64}])
        self.upload()
        self.assertEqual(self.upload()["receipts"], 0)  # written once
        reader = self.fresh_reader()
        listed = reader.find(job="old")
        self.assertEqual([(d["custody"]["state"], d["gap"]["lost"]) for d in listed], [("missing_input", True)])
        with self.assertRaises(Unavailable) as none:
            reader.fetch(gap["id"], self.dir / "out")
        self.assertIn("shortened before capture existed", str(none.exception))


class Reads(Case):
    def verified(self, files=None, **meta):
        root = self.tree(files=files)
        record = self.archive.capture(root, "job-outputs", "verification/results/j/outputs", **{"job": "j", "attempt": 1, **meta})
        self.upload()
        return root, record

    def test_a_fresh_machine_lists_and_restores_from_the_store_alone_then_reads_offline(self):
        nested = {"a/b/c/deep.txt": b"deep\n", "bin/blob": bytes(range(256)) * 9000, "empty": b"", "conflict.orig": b"<<<<<<<\n"}
        root, record = self.verified(nested, run="run-7", source={"commit": "c0ffee" * 6 + "abcd"})
        pending = self.archive.capture(self.tree("later"), "job-logs", "verification/results/k/logs", job="k", attempt=1, run="run-7")
        self.archive.upload(limit=0, stores=self.stores)  # its intent only: nothing verified yet
        reader = self.fresh_reader()
        listed = {d["id"]: d["custody"]["state"] for d in reader.find(run="run-7")}
        self.assertEqual(listed, {record["id"]: "remote_verified", pending["id"]: "pending"})
        self.assertEqual([d["id"] for d in reader.find(source="c0ffee")], [record["id"]])
        self.assertEqual([d["id"] for d in reader.find(digest=record["inventory"]["sha256"])], [record["id"]])
        out = self.dir / "out"
        done = reader.fetch(record["id"], out)
        self.assertEqual(self.restored(out / "verification/results/j/outputs"), nested)
        self.assertEqual((done["files"], done["bytes"]), (4, sum(len(v) for v in nested.values())))
        offline = Reader(cache=self.dir / "elsewhere", offline=True)  # the same cache, no network
        with mock.patch.object(artifacts, "store_for", side_effect=AssertionError("offline reads ask no store")):
            again = self.dir / "again"
            offline.fetch(record["id"], again)
            self.assertEqual(self.restored(again / "verification/results/j/outputs"), nested)
            self.assertEqual([d["id"] for d in offline.find(job="j")], [record["id"]])
        with self.assertRaises(Unavailable):
            Reader(cache=self.dir / "empty", offline=True).fetch(record["id"], self.dir / "none")

    def test_a_damaged_or_missing_object_makes_the_occurrence_unavailable_not_wrong(self):
        root, record = self.verified({"big": os.urandom(2 << 20)})
        part = self.archive.db.execute("SELECT * FROM objects WHERE role='part'").fetchone()
        key = self.dir / "store" / artifacts.BUCKETS["ordinary"] / artifacts.object_key(part["digest"], part["encoding"])
        saved = key.read_bytes()
        key.write_bytes(saved[:-9] + b"corrupted")
        with self.assertRaises(Unavailable) as damaged:
            self.fresh_reader("one").fetch(record["id"], self.dir / "out1")
        self.assertIn("damaged", str(damaged.exception))
        self.assertFalse((self.dir / "out1/verification/results/j/outputs/big").exists())
        key.unlink()
        with self.assertRaises(Unavailable) as missing:
            self.fresh_reader("two").fetch(record["id"], self.dir / "out2")
        self.assertIn("missing", str(missing.exception))
        key.write_bytes(saved)
        self.fresh_reader("three").fetch(record["id"], self.dir / "out3")

    def test_a_cache_damaged_after_it_was_verified_is_caught_on_the_next_read(self):
        root, record = self.verified({"big": os.urandom(2 << 20)})
        reader = self.fresh_reader()
        reader.fetch(record["id"], self.dir / "out")
        cached = max((p for p in (self.dir / "elsewhere/objects").rglob("*") if p.is_file()), key=lambda p: p.stat().st_size)
        cached.write_bytes(b"x" * cached.stat().st_size)
        with self.assertRaises(Unavailable):
            Reader(cache=self.dir / "elsewhere", offline=True).fetch(record["id"], self.dir / "out2")

    def test_a_manifest_with_escaping_or_ambiguous_members_is_refused(self):
        for members in ([{"path": "../up", "type": "file"}], [{"path": "/abs", "type": "file"}],
                        [{"path": "a", "type": "file"}, {"path": "a", "type": "file"}],
                        [{"path": "a", "type": "file"}, {"path": "a/b", "type": "file"}],
                        [{"path": "a//b", "type": "file"}], [{"path": "a/./b", "type": "file"}]):
            with self.assertRaises(artifacts.ManifestError, msg=members):
                artifacts.check_members(members)
        self.assertFalse(artifacts.link_is_safe("a/link", "../../etc/passwd"))
        self.assertFalse(artifacts.link_is_safe("link", "/etc/passwd"))
        self.assertTrue(artifacts.link_is_safe("a/link", "../b/file"))

    def test_an_unsafe_link_is_recorded_and_never_made(self):
        root = self.tree(files={"a/file": b"f\n"})
        os.symlink("/etc/hostname", root / "a/out")
        os.symlink("file", root / "a/in")
        record = self.archive.capture(root, "job-outputs", "j/outputs", job="j", attempt=1)
        self.upload()
        out = self.dir / "out"
        done = self.fresh_reader().fetch(record["id"], out)
        self.assertEqual(done["unsafe_links"], ["a/out"])
        self.assertFalse((out / "j/outputs/a/out").is_symlink())
        self.assertEqual(os.readlink(out / "j/outputs/a/in"), "file")

    def test_a_reader_cannot_write_and_reading_changes_nothing_in_the_store(self):
        root, record = self.verified()
        before = sorted((p.relative_to(self.dir).as_posix(), p.stat().st_mtime_ns) for p in (self.dir / "store").rglob("*") if p.is_file())
        reader = self.fresh_reader()
        with self.assertRaises(StoreError):
            reader.store("ordinary").put_if_absent("occurrences/forged.json", root / "empty")
        reader.fetch(record["id"], self.dir / "out")
        after = sorted((p.relative_to(self.dir).as_posix(), p.stat().st_mtime_ns) for p in (self.dir / "store").rglob("*") if p.is_file())
        self.assertEqual(before, after)
        self.assertFalse(hasattr(reader.store("ordinary"), "delete"))  # nothing here can delete from the store

    def test_the_ordinary_archive_says_only_that_a_restricted_occurrence_exists(self):
        path = self.dir / "transcript.jsonl"
        path.write_bytes(b'{"made-up": "private text"}\n')
        record = self.archive.capture(path, "session-transcript", "sessions/made-up-name.jsonl", session="s1")
        self.upload()
        ordinary = self.dir / "store" / artifacts.BUCKETS["ordinary"]
        stub = json.loads(next(ordinary.rglob("restricted/occurrences/**/*.json")).read_text())
        self.assertNotIn("logical", stub)
        self.assertNotIn("inventory", stub)
        self.assertEqual((stub["id"], stub["access"], stub["custody"]["state"]), (record["id"], "restricted", "remote_verified"))
        self.assertEqual([p for p in ordinary.rglob("objects/**/*") if p.is_file()], [])  # no restricted byte in the ordinary bucket
        self.assertNotIn(b"private text", b"".join(p.read_bytes() for p in ordinary.rglob("*") if p.is_file()))
        listed = self.fresh_reader().find(session="s1")
        self.assertEqual([(d["id"], d["access"], d.get("logical")) for d in listed], [(record["id"], "restricted", None)])
        facts = artifacts.analyze(record["id"], "made-up purpose: count the lines", self.archive)
        self.assertEqual((facts["bytes"], facts["files"]), (len(path.read_bytes()), 1))
        self.assertNotIn("private", json.dumps(facts))
        logged = self.archive.db.execute("SELECT detail FROM events WHERE event='private analysis'").fetchall()
        self.assertEqual([r[0] for r in logged], ["made-up purpose: count the lines"])
        with self.assertRaises(Unavailable):
            artifacts.analyze(record["id"], "  ", self.archive)
        # On a machine that never held it (an empty journal and spool), the same facts come from the store alone,
        # and the read is logged there too; nothing of it is left in a cache.
        elsewhere = artifacts.Archive(self.dir / "another-machine")
        self.addCleanup(elsewhere.close)
        remote = artifacts.analyze(record["id"], "made-up purpose: from the store", elsewhere)
        self.assertEqual((remote["read_from"], facts["read_from"]), ("the store", "this machine"))
        same = ("id", "kind", "access", "bytes", "members", "inventory_sha256", "raw_sha256", "files", "largest_file_bytes", "suffixes")
        self.assertEqual({k: remote[k] for k in same}, {k: facts[k] for k in same})
        self.assertEqual(remote["state"], "remote_verified")
        self.assertNotIn("private", json.dumps(remote))
        self.assertNotIn("made-up-name", json.dumps(remote))
        self.assertEqual(elsewhere.db.execute("SELECT detail FROM events WHERE event='private analysis'").fetchone()[0],
                         "made-up purpose: from the store")
        self.assertEqual([p for p in (self.dir / "another-machine").rglob("*") if p.is_file() and b"private text" in p.read_bytes()], [])
        with self.assertRaisesRegex(Unavailable, "neither in this machine's journal nor verified in the store"):
            artifacts.analyze("20261121T000000Z-0000000000000000", "made-up purpose", elsewhere)

        # A repair reads the store itself, including when the spool and a successful earlier receipt are intact.
        data = b"made-up historical snapshot\n" * 80
        sha = hashlib.sha256(data).hexdigest()
        snapshot = self.dir / (sha + ".jsonl.gz")
        snapshot.write_bytes(gzip.compress(data, mtime=0))
        with mock.patch.object(artifacts, "PART_MAX", 17), mock.patch.object(artifacts, "SMALL_MAX", 0):
            captured = self.archive.capture(snapshot, "withheld-log", snapshot.name, session="s1")
        self.upload()
        ident = captured["id"]
        with self.assertRaises(Unavailable):
            artifacts.analyze(ident, "wrong digest", self.archive, "0" * 64)
        self.assertEqual(artifacts.analyze(ident, "restore from parts", self.archive, sha)["snapshot_sha256"], sha)
        key = artifacts.object_key(hashlib.sha256(snapshot.read_bytes()[:17]).hexdigest(), "identity")
        (self.dir / "store" / artifacts.BUCKETS["restricted"] / key).write_bytes(b"corrupt")
        with self.assertRaises(Unavailable):
            artifacts.analyze(ident, "detect remote damage", self.archive, sha)
        with self.assertRaisesRegex(Unavailable, "watcher runs"):
            self.archive.snapshot_for_withdrawal(snapshot, snapshot.name, "s1", sha)

    def test_with_the_store_unreachable_a_list_still_shows_what_this_machine_knows(self):
        record = self.archive.capture(self.tree(), "job-logs", "j/logs", job="j", attempt=1)
        with mock.patch.object(artifacts, "store_for", side_effect=Unavailable("no route")):
            reader = Reader(cache=self.dir / "c", journal=self.archive)
            listed = reader.find(job="j")
        self.assertEqual([(d["id"], d["custody"]["state"]) for d in listed], [(record["id"], "pending")])
        self.assertIn("local only", listed[0]["custody"]["note"])
        self.assertEqual(reader.remote_error, "no route")


class Withdrawals(Case):
    """What nobody should read any more is marked, not deleted: a person withdraws named occurrences, and a log
    that was withdrawn from publication, or that the rules in use refuse, is closed to readers (VF-101 item 10)."""

    def elsewhere(self, name="another-machine"):
        """Another machine: no journal of this spool, only the store."""
        return mock.patch.dict(os.environ, {"ITL_ORIGINALS_HOME": str(self.dir / name), "ITL_ORIGINALS_CACHE": str(self.dir / (name + "-cache"))})

    def in_store(self, prefix: str) -> list[str]:
        return [key for key, _ in self.stores["ordinary"].list(prefix)]

    def test_a_withdrawn_occurrence_leaves_the_queue_the_listing_and_every_read_and_nothing_is_deleted(self):
        job = lambda name, files: self.archive.capture(self.tree(name, files), "job-outputs", f"made-up/{name}", job=name, attempt=1)["id"]
        kept = job("kept", {"a.txt": b"kept\n" * 30})
        twin_a, twin_b = job("twin-a", {"t.txt": b"the same bytes\n" * 30}), job("twin-b", {"t.txt": b"the same bytes\n" * 30})
        unsent = job("unsent", {"u.txt": b"never sent anywhere\n" * 30})
        sent = job("sent", {"s.txt": b"sent, then withdrawn\n" * 30})
        spool = sorted(p.name for p in (self.dir / "home" / "spool").rglob("*") if p.is_file())
        self.archive.prioritize([sent])
        self.assertEqual(self.archive.drain(only=[sent])["receipts"], 1)  # `sent` alone is in the store, verified
        objects_of = lambda i: {r[0] for r in self.archive.db.execute("SELECT digest FROM needs WHERE occurrence=?", (i,))}
        states_of = lambda i: {r[0] for r in self.archive.db.execute(
            "SELECT state FROM objects WHERE digest IN (SELECT digest FROM needs WHERE occurrence=?)", (i,))}
        done = self.archive.withdraw([twin_a, unsent, sent, "20260101T000000Z-000000aaaaaaaaaa"], "made up: a test's records", "a made-up person")
        self.assertEqual((done["withdrawn"], done["unknown"]), ([twin_a, unsent, sent], ["20260101T000000Z-000000aaaaaaaaaa"]))
        self.assertEqual(done["objects"], len(objects_of(unsent)))      # the twin's bytes are still needed, and `sent`'s are in the store
        self.assertEqual((states_of(twin_a), states_of(unsent), states_of(sent)), ({"locally_sealed"}, {"withdrawn"}, {"remote_verified"}))
        self.assertEqual(self.archive.withdraw([unsent], "again", "a made-up person")["already"], [unsent])
        status = self.archive.status()
        self.assertEqual((status["occurrences"]["withdrawn"]["occurrences"], status["marks_waiting"]), (3, 3))
        # Here, at once: not listed, not fetched, and said to be withdrawn by whoever asks for it by name.
        reader = Reader(cache=self.dir / "cache", journal=self.archive)
        self.assertEqual({d["id"] for d in reader.find()}, {kept, twin_b})
        self.assertEqual({d["id"]: d["custody"]["state"] for d in reader.find(withdrawn=True) if d["id"] in (unsent, sent)},
                         {unsent: "withdrawn", sent: "withdrawn"})
        with self.assertRaisesRegex(Unavailable, "was withdrawn on .*made up: a test's records.*not read through these tools"):
            Reader(cache=self.dir / "cache").fetch(sent, self.dir / "out")
        # The uploader sends what stands, nothing of what was withdrawn, and the marks.
        done = self.upload()
        self.assertEqual((done["receipts"], done["marks"], done["errors"]), (2, 3, []))
        self.assertEqual((self.state(kept), self.state(twin_b), self.state(unsent), self.state(sent)),
                         ("remote_verified", "remote_verified", "withdrawn", "withdrawn"))
        held = {key.rsplit("/", 1)[1].split(".")[0] for key in self.in_store("objects/")}
        self.assertEqual((held & objects_of(unsent), objects_of(kept) | objects_of(twin_b) | objects_of(sent) <= held), (set(), True))
        self.assertEqual({key.rsplit("/", 1)[1].removesuffix(".json") for key in self.in_store("intents/")}, {kept, twin_b, sent})
        self.assertEqual(sorted(key.rsplit("/", 1)[1].removesuffix(".json") for key in self.in_store("withdrawn/")), sorted([twin_a, unsent, sent]))
        self.assertEqual((self.upload()["objects"], self.archive.status()["marks_waiting"], self.archive.status()["oldest_unverified"]), ({}, 0, None))
        # Elsewhere, with nothing but the store: the same.
        with self.elsewhere():
            away = self.fresh_reader()
            self.assertEqual({d["id"] for d in away.find()}, {kept, twin_b})
            self.assertEqual({d["id"] for d in away.find(withdrawn=True) if d["custody"]["state"] == "withdrawn"}, {sent})
            with self.assertRaisesRegex(Unavailable, "was withdrawn"):
                away.fetch(sent, self.dir / "out-elsewhere")
            self.assertEqual(away.fetch(kept, self.dir / "out-elsewhere")["files"], 1)
            # What that reader saw of the mark is in its cache: offline it still refuses.
            with self.assertRaisesRegex(Unavailable, "was withdrawn"):
                self.fresh_reader(offline=True).fetch(sent, self.dir / "out-offline")
        # Nothing was deleted, in the spool or in the store, and bytes a later capture needs are sent after all.
        self.assertEqual(sorted(p.name for p in (self.dir / "home" / "spool").rglob("*") if p.is_file()), spool)
        again = job("unsent-again", {"u.txt": b"never sent anywhere\n" * 30})
        self.assertEqual((states_of(again), self.upload()["receipts"], self.state(again)), ({"locally_sealed"}, 1, "remote_verified"))

    def test_withdrawing_is_a_persons_command_and_an_agents_session_may_only_look(self):
        made = [self.archive.capture(self.tree(f"t{n}", {"f.txt": f"made up {n}\n".encode() * 20}), "job-outputs", f"made-up/t{n}",
                                     session="s1" if n < 2 else "another")["id"] for n in range(3)]

        def run(*argv, terminal=False, typed="", **env):
            out, err = io.StringIO(), io.StringIO()
            with mock.patch.dict(os.environ, env), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
                    mock.patch.object(artifacts, "kick") as kick, mock.patch("builtins.input", return_value=typed), \
                    mock.patch.object(artifacts.sys, "stdin", mock.Mock(isatty=lambda: terminal)), \
                    mock.patch.object(out, "isatty", lambda: terminal, create=True):
                for mark, _ in person.MARKS:      # the check's own list, whichever client runs this test
                    if mark not in env:
                        os.environ.pop(mark, None)
                code = artifacts.main(["withdraw", *argv])
            return code, out.getvalue(), err.getvalue(), kick.call_count
        standing = lambda: [i for i in made if self.state(i) != "withdrawn"]
        # An agent's session, even at a terminal, and anyone without one: refused, and nothing changes.
        for how in ({"terminal": True, "CLAUDECODE": "1"}, {"terminal": True, "CODEX_THREAD_ID": "made-up"},
                    {"terminal": True, "ANTIGRAVITY_AGENT": "1"}, {"terminal": False}):
            code, out, err, kicked = run("--session", "s1", "--reason", "made up", "--yes", **how)
            self.assertEqual((code, kicked, standing()), (2, 0, made), how)
            self.assertIn("refused: withdrawing archive records is a person's decision", err)
            self.assertIn("2 occurrence(s) to withdraw", out)
        # It may look.
        code, out, err, _ = run("--session", "s1", "--reason", "made up", "--dry-run", terminal=True, CLAUDECODE="1")
        self.assertEqual((code, err, standing()), (0, "", made))
        self.assertIn("dry run: nothing was changed", out)
        self.assertEqual(sum(line.startswith(tuple(made[:2])) for line in out.splitlines()), 2)
        # A person names nothing by accident, and types the count back.
        self.assertEqual(run("--reason", "made up", terminal=True)[0], 2)
        self.assertEqual((run("--session", "s1", "--reason", "made up", terminal=True, typed="yes")[0], standing()), (1, made))
        code, out, err, kicked = run("--session", "s1", "--reason", "made up: sealed by a test", terminal=True, typed="2")
        self.assertEqual((code, kicked, standing()), (0, 1, made[2:]))
        self.assertIn("withdrawn: 2 occurrence(s)", out)
        self.assertIn("Nothing was deleted", out)
        code, out, err, _ = run(made[2], "no-such-id", "--reason", "made up", "--yes", terminal=True)
        self.assertEqual((code, standing()), (0, []))
        self.assertIn("not captured on this machine, or not matching: no-such-id", out)
        why = dict(self.archive.db.execute("SELECT occurrence, reason FROM withdrawals"))
        self.assertEqual((why[made[0]], why[made[2]]), ("made up: sealed by a test", "made up"))

    def log(self, text: bytes, session="session-a"):
        digest = sha(text)
        gz = self.dir / f"{digest}.jsonl.gz"
        gz.write_bytes(gzip.compress(text, mtime=0))
        return digest, gz, self.archive.seal_log(gz, digest, f"llm-dlc/traces/{session}/logs/{digest}.jsonl.gz", session=session)["id"]

    def test_a_store_that_fails_as_the_system_does_fails_one_record_and_not_the_pass(self):
        """Seen in a replay on 2026-12-03: a store on disk that refused a folder raised PermissionError out of the
        intent's put, and the uploader ended with a traceback where it handles a store's own errors."""
        made = self.archive.capture(self.tree(), "job-outputs", "made-up/outputs", job="made-up", attempt=1)["id"]
        real = DirStore.put_if_absent

        def refuses(store, key, path, digest=None):
            if key.startswith(("intents/", "occurrences/")):
                raise PermissionError(13, "made up: the store's folder refuses")
            return real(store, key, path, digest)
        with mock.patch.object(DirStore, "put_if_absent", refuses):
            done = self.upload()
        self.assertEqual((done["intents"], done["receipts"], self.state(made)), (0, 0, "retryable_error"))
        self.assertIn("made up: the store's folder refuses", " ".join(done["errors"]))
        self.assertEqual((self.upload()["receipts"], self.state(made)), (1, "remote_verified"))

    def test_a_log_withdrawn_or_refused_by_the_rules_is_closed_to_readers_and_one_they_pass_again_is_opened(self):
        one, gz, held = self.log(b'{"a made-up": "log"}\n' * 40)
        self.upload()
        late, _, waiting = self.log(b'{"another made-up": "log, not sent yet"}\n' * 40)
        take = lambda digest, name, **how: artifacts.log_from_archive(digest, self.dir / "taken" / name, **how)
        self.assertEqual((take(one, "a.gz"), take(late, "b.gz")), ("spool", "spool"))
        # The rules in use refuse both (a check found it): closed here at once, and nothing of the unsent one is sent.
        self.assertEqual(self.archive.follow_decisions({one, late, "f" * 64}, set(), "made-up-rules"), (2, 0))
        self.assertEqual(self.archive.follow_decisions({one, late}, set(), "made-up-rules"), (0, 0))  # asked at every check
        self.assertEqual((take(one, "c.gz"), take(late, "d.gz"), (self.dir / "taken" / "c.gz").exists()), (None, None, False))
        self.assertEqual((self.state(held), self.state(waiting)), ("withdrawn", "withdrawn"))
        self.assertEqual(self.archive.closures("ordinary", "f" * 64, "gzip"), [])  # never sealed here: nothing of it to close
        with self.assertRaisesRegex(artifacts.ManifestError, "is closed in the archive \\(refused"):
            self.archive.seal_log(gz, one, "another session's name for it", session="session-b")
        done = self.upload()
        self.assertEqual((done["marks"], done["objects"], self.in_store(artifacts.object_key(late, "gzip"))), (2, {}, []))
        with self.elsewhere():
            self.assertEqual(take(one, "e.gz"), None)  # the store holds it, and its mark
            with self.assertRaisesRegex(Unavailable, "is closed to readers \\(refused"):
                self.fresh_reader().fetch(held, self.dir / "out")
        # They pass again (a person recorded a decision, or a rule changed): open, and the unsent one is due.
        self.assertEqual(self.archive.follow_decisions(set(), {one, late, "e" * 64}), (0, 2))
        self.assertEqual((self.state(held), self.state(waiting), take(one, "f.gz")), ("remote_verified", "locally_sealed", "spool"))
        done = self.upload()
        self.assertEqual((done["marks"], done["receipts"], self.state(waiting)), (2, 1, "remote_verified"))
        with self.elsewhere():
            self.assertEqual((take(one, "g.gz"), take(late, "h.gz")), ("store", "store"))
            self.assertEqual(self.fresh_reader().fetch(held, self.dir / "out")["files"], 1)
        # Withdrawn from publication: closed for good, whatever the rules make of it later.
        self.assertTrue(self.archive.close_log(one, "withdrawn", "made up: withdrawn by a person", "a made-up person"))
        self.assertEqual((self.archive.follow_decisions(set(), {one}), take(one, "i.gz"), self.state(held)), ((0, 0), None, "withdrawn"))
        self.upload()
        with self.elsewhere("a-third-machine"):
            self.assertEqual((take(one, "j.gz"), take(late, "k.gz")), (None, "store"))
        # A store that cannot say whether a log is closed hands nothing out.
        with self.elsewhere("a-fourth-machine"), mock.patch.object(artifacts, "read_all", side_effect=StoreError("made up: no answer")):
            self.assertEqual(take(late, "l.gz"), None)
        # Another machine's mark under a number this one's would take: this one's takes the next, and both are read.
        third, _, _ = self.log(b'{"a third made-up": "log"}\n' * 40)
        theirs = self.dir / "theirs.json"
        theirs.write_bytes(artifacts.canonical({"schema": artifacts.CLOSURE_SCHEMA, "id": artifacts.new_id(), "access": "ordinary", "digest": third,
                                                "encoding": "gzip", "state": "closed", "cause": "refused", "reason": "made up, elsewhere",
                                                "by": "the rules", "at": artifacts.iso()}))
        self.stores["ordinary"].put_if_absent(f"closures/{third}.gzip/1.json", theirs)
        self.archive.follow_decisions({third}, set())
        self.assertEqual((self.upload()["errors"], len(self.in_store(f"closures/{third}.gzip/"))), ([], 2))
        self.assertTrue(self.archive.object_path("ordinary", one, "gzip").exists())  # and nothing was deleted


HAND_RUN = """
import json, os, subprocess, sys, unittest
from pathlib import Path
sys.path.insert(0, {tools!r})
import artifacts

work = Path({work!r})
(work / "tree").mkdir(exist_ok=True)
(work / "tree" / "a.txt").write_text("made up\\n" * 20)
archive = artifacts.Archive()
made = [archive.capture(work / "tree", "job-outputs", "made-up/by-hand", job="made-up", attempt=1),
        archive.missing("job-outputs", "made-up/never", "made up"),
        archive.capture_stream(work / "tree" / "a.txt", "made-up-stream", "job-logs", "made-up/stream")]
child = subprocess.run([sys.executable, str(Path({tools!r}) / "artifacts.py"), "capture", str(work / "tree"), "--kind", "job-outputs",
                        "--logical", "made-up/from-a-child"], capture_output=True, text=True)
print(json.dumps({{"sealed": sum(m is not None for m in made), "child": child.stdout.strip()[:60],
                   "journal": archive.db.execute("SELECT COUNT(*) FROM occurrences").fetchone()[0], "home": str(artifacts.home())}}))


class Nothing(unittest.TestCase):
    def test_nothing(self):
        pass
"""


class Harness(Case):
    """Under a test harness nothing reaches this machine's own archive, and the host's uploader is the default
    checkout's code under the host's environment."""

    def by_hand(self, name: str, *argv: str) -> dict:
        """Run a made-up file the way a person would, with none of the runner's switches, in a home of its own:
        whatever it seals goes to that home's archive, which stands for the machine's."""
        work = self.dir / "by-hand"
        (work / "home").mkdir(parents=True, exist_ok=True)
        (work / name).write_text(HAND_RUN.format(tools=str(Path(artifacts.__file__).resolve().parent), work=str(work)))
        env = {k: v for k, v in os.environ.items() if not k.startswith(("ITL_", "PYTEST_"))}
        env.update(HOME=str(work / "home"), ITL_ORIGINALS_UPLOAD="manual")
        r = subprocess.run([sys.executable, *(argv or [str(work / name)])], cwd=work, env=env, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(next(line for line in r.stdout.splitlines() if line.startswith("{")))

    @cost("tool")
    def test_a_test_run_by_hand_seals_nothing_into_the_machines_archive(self):
        """What happened on 2026-12-02: a test file run by hand, outside the runner that switches capture off,
        sealed made-up records into this machine's archive. A tool run the same way does seal: the control."""
        home = str(self.dir / "by-hand" / "home" / ".local/share/in-the-loop/originals")
        tool = self.by_hand("made_up_tool.py")
        self.assertEqual((tool["sealed"], tool["journal"], tool["home"]), (3, 4, home))  # its own three, and its child's
        self.assertIn('"id"', tool["child"])
        for name, argv in (("test_made_up_by_hand.py", ()), ("test_made_up_module.py", ("-m", "unittest", "test_made_up_module")),
                           ("test_made_up_found.py", ("-m", "unittest", "discover", "-p", "test_made_up_found.py"))):
            found = self.by_hand(name, *argv)
            self.assertEqual((found["sealed"], found["journal"] - tool["journal"], found["home"]), (0, 0, home), name)
            self.assertIn("nothing captured", found["child"], name)  # nor does a tool the test starts
        # In this process, a test: off unless an archive of its own is named, whatever else is set.
        self.assertTrue(artifacts.under_test())
        self.assertFalse(artifacts.off())  # this fixture names one
        with mock.patch.dict(os.environ):
            os.environ.pop("ITL_ORIGINALS_HOME")
            self.assertTrue(artifacts.off())
            os.environ["ITL_ORIGINALS_HOME"] = str(artifacts.machines_own())
            self.assertTrue(artifacts.off())  # naming the machine's own is not naming another
            # Nor does such a test take a slot of the host's transfer budget, or write into its measurements.
            import transfers
            for name in ("ITL_TRANSFERS_HOME", "ITL_ORIGINALS_STORE", "XDG_STATE_HOME"):
                os.environ.pop(name, None)
            self.assertNotEqual(transfers.home(), transfers.hosts_own())
            self.assertEqual(transfers.home().name, "itl-transfers-of-tests")

    def default_checkout(self, changed: bool = False) -> Path:
        """A made-up default checkout holding this code, or the code after a landing changed it."""
        tools = self.dir / "default" / "llm-dlc" / "tools"
        tools.mkdir(parents=True, exist_ok=True)
        for name in artifacts.CODE_FILES:
            code = (Path(artifacts.__file__).resolve().parent / name).read_text()
            (tools / name).write_text(code + ("\n# a made-up landing changed this line\n" if changed else ""))
        return self.dir / "default"

    @cost("tool")
    def test_the_uploader_that_stays_records_its_code_is_a_case_while_stale_and_hands_over_after_a_landing(self):
        import fcntl
        import transfers
        default = self.default_checkout()
        with mock.patch.dict(os.environ, {"ITL_DEFAULT_CHECKOUT": str(default)}):
            cases = lambda: [c for c in transfers.attention() if c["kind"] == "uploader"]
            with mock.patch.object(Archive, "_hand_over") as handed:
                self.archive.drain(stay=True)
            record = json.loads((self.dir / "home" / "uploader.json").read_text())
            self.assertEqual((record["code"], record["pid"], handed.call_count), (artifacts.LOADED_CODE, os.getpid(), 0))
            self.assertIsNone(artifacts.uploader_state())  # it left: nobody stays
            with open(self.dir / "home" / "stayer.lock", "a") as staying:  # one that stays, of the default checkout's code
                fcntl.flock(staying, fcntl.LOCK_EX)
                self.assertEqual((artifacts.uploader_state()["stale"], cases()), (False, []))
                # A landing: the default checkout holds other code than the uploader loaded.
                self.default_checkout(changed=True)
                theirs = artifacts.code_digest(default / "llm-dlc" / "tools")
                self.assertNotEqual(theirs, artifacts.LOADED_CODE)
                self.assertTrue(artifacts.uploader_state()["stale"])
                [case] = cases()
                self.assertEqual(case["id"], f"uploader:{os.getpid()}")
                self.assertIn(f"code {artifacts.LOADED_CODE[:12]}", case["detail"])
                self.assertIn(f"the default checkout's is {theirs[:12]}", case["detail"])
                # One from before the record existed is a case too, and says so.
                (self.dir / "home" / "uploader.json").unlink()
                self.assertIn("from before it recorded which", cases()[0]["detail"])
            # The uploader itself notices between two passes, and gives its place to that code.
            with mock.patch.object(Archive, "_hand_over") as handed, contextlib.redirect_stdout(io.StringIO()) as said:
                self.archive.drain(stay=True)
            handed.assert_called_once_with(default / "llm-dlc" / "tools" / "artifacts.py")
            self.assertIn("handing over to", said.getvalue())
            self.assertEqual(self.archive.db.execute("SELECT COUNT(*) FROM events WHERE event='handed over'").fetchone()[0], 1)
            with mock.patch.object(Archive, "_hand_over") as handed:
                self.archive.drain()  # one that does not stay has nothing to hand over
            self.assertEqual(handed.call_count, 0)
            # For real, as a process: it ends as the default checkout's code, which records itself.
            self.archive.capture(self.tree(), "job-outputs", "made-up/outputs", job="made-up", attempt=1)
            r = subprocess.run([sys.executable, str(Path(artifacts.__file__).resolve()), "upload", "--drain", "--stay"], capture_output=True,
                               text=True, timeout=120, env={**os.environ, "CLAUDECODE": "1", "ITL_TRANSFER_REQUESTS": "3"})
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn(f"handing over to {default / 'llm-dlc' / 'tools' / 'artifacts.py'} (code {theirs[:12]}", r.stdout)
            record = json.loads((self.dir / "home" / "uploader.json").read_text())
            self.assertEqual((record["code"], record["tool"]), (theirs, str((default / "llm-dlc" / "tools" / "artifacts.py").resolve())))
            self.assertEqual(self.archive.status()["occurrences"]["remote_verified"]["occurrences"], 1)  # and the work was done, once

    def test_an_uploader_is_started_as_the_default_checkouts_code_under_the_hosts_environment(self):
        default = self.default_checkout(changed=True)
        tools = default / "llm-dlc/tools"
        moved = default / "build/publication/archive"
        moved.mkdir(parents=True)
        original = artifacts.code_digest(tools)
        for name in artifacts.CODE_FILES:
            (tools / name).rename(moved / name)
            (tools / name).write_text(f'"""Moved to build/publication/archive/{name}. This file keeps the old name working."""\n')
        self.assertEqual(artifacts.code_digest(tools), original)
        helper = moved / "transfer_budget.py"
        helper.write_text(helper.read_text() + "\n# changed\n")
        self.assertNotEqual(artifacts.code_digest(tools), original)
        self.assertEqual(artifacts.code_digest(tools), artifacts.code_digest(moved))
        helper.unlink()
        self.assertIsNone(artifacts.code_digest(tools))
        helper.write_text("# restored\n")
        started = []
        popen = lambda argv, **how: started.append((argv, how["env"]))
        mine = {"CLAUDECODE": "1", "CODEX_THREAD_ID": "made-up", "ITL_TRANSFER_REQUESTS": "9", "MADE_UP_TOKEN": "made-up", "LC_ALL": "C.UTF-8"}
        with mock.patch.dict(os.environ, mine), mock.patch("subprocess.Popen", popen):
            # A named archive (a test's, a rehearsal's): the code of whoever named it, under the names it was given.
            self.assertTrue(artifacts.kick())
            argv, env = started.pop()
            self.assertEqual((argv[1], env["ITL_ORIGINALS_HOME"], env["ITL_TRANSFER_REQUESTS"]), (str(Path(artifacts.__file__).resolve()), str(self.dir / "home"), "9"))
            self.assertEqual({k for k in env if k in ("CLAUDECODE", "CODEX_THREAD_ID", "MADE_UP_TOKEN")}, set())
            # The machine's own: the default checkout's code, and nothing of the starter's.
            with mock.patch.object(artifacts, "names_other_archive", return_value=False), mock.patch.object(artifacts, "off", return_value=False), \
                    mock.patch.object(artifacts, "default_checkout", return_value=default):
                self.assertTrue(artifacts.kick())
            argv, env = started.pop()
            self.assertEqual(argv[1:], [str(default / "llm-dlc" / "tools" / "artifacts.py"), "upload", "--drain", "--stay"])
            self.assertEqual(sorted(k for k in env if k.startswith(("ITL_", "CLAUDE", "CODEX", "MADE_UP"))), [])
            self.assertEqual((env["HOME"], env["PATH"], env["LC_ALL"]), (os.environ["HOME"], os.environ["PATH"], "C.UTF-8"))

    def test_the_canarys_probes_are_admitted_by_the_budget_and_measured(self):
        """VF-101 item 4: the probes `attention` names as the way to settle an authorization case went out beside
        the budget. Here against a made-up store and Worker that note, at each request, whether a slot is held."""
        import transfers
        import urllib.error
        seen, root = [], self.dir / "made-up-r2"
        held = lambda what: seen.append((what, transfers.budget().in_flight()["requests"]))

        class MadeUpR2(DirStore):
            def __init__(self, credential, bucket, probing=False):
                super().__init__(root, bucket)

            def put_if_absent(self, key, path, digest=None):
                held("PUT")
                return super().put_if_absent(key, path, digest)

            def open(self, key):
                held("GET")
                return super().open(key)

            def size(self, key):
                held("HEAD")
                return super().size(key)

            def list(self, prefix):
                held("LIST")
                return super().list(prefix)

            def _request(self, method, key):
                held(method)
                return mock.Mock(), mock.Mock(status=403)

        def worker(request, timeout=None):
            held("WORKER")
            raise urllib.error.HTTPError(request.full_url, 404, "made up", {}, None)
        credentials = self.dir / "made-up-credentials"
        credentials.mkdir()
        for name in artifacts.CREDENTIAL_FILES.values():
            (credentials / name).write_text("")
        with mock.patch.dict(os.environ), mock.patch.object(artifacts, "R2Store", MadeUpR2), mock.patch.object(artifacts, "CREDENTIALS", credentials), \
                mock.patch("urllib.request.urlopen", worker), mock.patch.object(artifacts.time, "sleep"):
            os.environ.pop("ITL_ORIGINALS_STORE")
            results = artifacts.canary()
        self.assertEqual(len(results), 12 if (Path.home() / ".config" / "llm-traces").is_dir() and len(results) == 12 else 11, results)
        self.assertEqual([what for what, slots in seen if slots < 1], [])  # none went out with no slot held
        self.assertEqual((sum(what == "WORKER" for what, _ in seen), sum(what == "DELETE" for what, _ in seen)), (3, 1))
        measured = [(r["endpoint"], r["method"], r["outcome"]) for r in transfers.records(days=1) if r["endpoint"].startswith("canary:")]
        self.assertEqual(sum(row == ("canary:worker", "GET", "absent") for row in measured), 3)
        self.assertIn((f"canary:r2:{artifacts.BUCKETS['ordinary']}", "DELETE", "unauthorized"), measured)
        self.assertGreaterEqual(len(measured), 8)


class Quick(unittest.TestCase):
    """What needs no journal of its own."""
    def setUp(self):
        self.dir = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.dict(os.environ, {
            "ITL_ORIGINALS_HOME": str(self.dir), "ITL_ORIGINALS_STORE": f"dir:{self.dir / 'store'}", "ITL_TRANSFERS_HOME": str(self.dir / "transfers")}))
        self.enterContext(mock.patch.object(os, "fsync", lambda fd: None))
        for name in ("ITL_ORIGINALS_OFF", "ITL_ORIGINALS_UPLOAD", "ITL_DEFAULT_CHECKOUT"):
            os.environ.pop(name, None)

    def test_a_fresh_machine_asks_only_for_what_was_captured_at_the_time_it_names(self):
        ids = ["20261224T235959Z-0000010000000000", "20261225T000031Z-0000020000000000", "20261225T140000Z-0000030000000000"]
        records = [{"id": i, "kind": "run-record", "access": "restricted", "custody": {"state": "remote_verified"}} for i in ids]
        for record in records:
            path = self.dir / "store" / artifacts.BUCKETS["ordinary"] / f"restricted/occurrences/{artifacts.id_date(record['id'])}/{record['id']}.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(record))
        journal = mock.Mock(rows=lambda: records)
        for captured, found in ("", ids), ("20261225", ids[1:]), ("20261225T00", ids[1:2]), ("20261226", []):
            reader = Reader(cache=self.dir / f"cache-{captured}")
            with mock.patch.object(reader, "_get_json", side_effect=reader._get_json) as asked:
                self.assertEqual([d["id"] for d in reader.find(captured=captured)], found)
            self.assertEqual(asked.call_count, len(found))
            self.assertEqual([d["id"] for d in Reader(cache=self.dir / "here", journal=journal, offline=True).find(captured=captured)], found)
        with contextlib.redirect_stderr(io.StringIO()) as said, self.assertRaises(SystemExit):
            artifacts.main(["list", "--captured", "2026"])
        self.assertIn("at least its day", said.getvalue())

    def test_a_service_starts_the_uploader_in_a_unit_of_its_own_and_otherwise_as_everybody_does(self):
        words = [sys.executable, str(Path(artifacts.__file__).resolve()), "upload", "--drain", "--stay"]
        with mock.patch("subprocess.Popen") as popen, mock.patch("subprocess.run") as run:
            run.return_value.returncode = 0
            self.assertTrue(artifacts.kick(own_unit=True))
            [argv], how = run.call_args
            self.assertEqual((argv[:4], argv[argv.index("--") + 1:]), (["systemd-run", "--user", "--quiet", "--collect"], words))
            self.assertIn("--setenv=ITL_ORIGINALS_HOME", argv)    # a name only: the value stays out of the process list
            self.assertEqual(how["env"]["ITL_ORIGINALS_HOME"], str(self.dir))
            popen.assert_not_called()
            for run.return_value.returncode, run.side_effect in (1, None), (0, FileNotFoundError("no systemd-run")):
                self.assertTrue(artifacts.kick(own_unit=True))
                self.assertEqual(popen.call_args.args[0], words)
            run.reset_mock()
            self.assertTrue(artifacts.kick())
            run.assert_not_called()


class Signing(unittest.TestCase):
    def test_the_signature_agrees_with_the_trace_uploaders(self):
        """The same request signed by sync.py's R2Client and by R2Store: one contract, two callers."""
        from factory.older import sync
        from datetime import datetime, timezone
        with tempfile.TemporaryDirectory() as tmp:
            credential = Path(tmp) / "made-up"
            credential.write_text("account_id=" + "ab" * 16 + "\naccess_key_id=MADEUPKEY\nsecret_access_key=made-up-secret\nbuckets=b\n")
            store = artifacts.R2Store(credential, "b")
            at = datetime(2026, 11, 21, 12, 0, 0, tzinfo=timezone.utc)
            payload = hashlib.sha256(b"body").hexdigest()
            with mock.patch.object(artifacts, "now", lambda: at):
                mine, query = store._signed("PUT", "/b/key", {}, {"content-type": "application/gzip"}, payload)
            theirs = sync.R2Client("ab" * 16, "MADEUPKEY", "made-up-secret").signed_headers(
                "PUT", "/b/key", {"content-type": "application/gzip"}, payload, at)
            self.assertEqual(mine["Authorization"], theirs["Authorization"])
            self.assertEqual(query, "")
            with self.assertRaises(StoreError):
                artifacts.R2Store(credential, "another-bucket")


if __name__ == "__main__":
    unittest.main()
