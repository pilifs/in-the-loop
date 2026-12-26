"""Recovery and ownership at the canonical Git ref, using a disposable jj workspace and archive."""
import contextlib
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest import mock

import artifacts
from factory.landing import commit_writer
from factory.older import sync
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402
from test_checkpoint import Sandbox
from factory.landing.writer_ledger import Ledger, snapshot


class Writer(Sandbox):
    def setUp(self):
        super().setUp()
        self.authority = commit_writer.Authority(self.root)
        self.base = self.jj("log", "--no-graph", "-r", "@-", "-T", "commit_id")
        self.authority.initialize(self.base, "test-repository")
        self.archive = Path(self.tmp.name) / "isolated-archive"
        patch = mock.patch.dict(os.environ, {"ITL_ORIGINALS_HOME": str(self.archive), "ITL_ORIGINALS_OFF": "",
                                             "ITL_ORIGINALS_RESERVE": "0"})
        patch.start()
        self.addCleanup(patch.stop)

    def cli(self, *args, status=0):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = sync.run("writer", list(args))
        self.assertEqual(code, status, err.getvalue() or out.getvalue())
        return json.loads(out.getvalue())

    def send(self, name, sha, *, expected=None, status=0, scope=()):
        return self.cli("submit", "--submission", name, "--rev", sha, "--expected", expected or self.base,
                        *(["--only", *scope] if scope else []), status=status)

    @cost("tool")
    def test_same_base_then_retry_after_lost_answer_and_rebuild_from_refs(self):
        a = self.commit("First worker", {"one": "one\n"})
        self.jj("new", self.base)
        b = self.commit("Second worker", {"two": "two\n"})
        ready = threading.Barrier(2)
        def run(candidate):
            request = self.authority.request(candidate, self.base, candidate)
            def prepared(*_):
                ready.wait(timeout=5)
                return {"bindings": []}
            return self.authority.admit(request["attempt"], prepared)
        with ThreadPoolExecutor(max_workers=2) as pool:
            replies = list(pool.map(run, [a, b]))
        first, stale = sorted(replies, key=lambda row: row["state"])
        self.assertEqual((first["state"], stale["state"], stale["observed"]), ("accepted", "stale", first["after"]))
        change = self.jj("log", "--no-graph", "-r", stale["submission"], "-T", "change_id")
        self.jj("rebase", "-r", stale["submission"], "-d", first["after"])
        linked = self.jj("log", "--no-graph", "-r", change, "-T", "commit_id")
        again = self.send(stale["submission"], linked, expected=first["after"])
        self.assertEqual(again["after"], linked)
        self.assertEqual(self.authority.admit(first["attempt"], self.fail), first)
        self.assertEqual(self.cli("receipt", first["submission"]), first)
        self.assertEqual(self.cli("reconcile")["indexed"], 3)
        self.assertEqual(self.cli("reconcile")["indexed"], 0)
        self.assertEqual(len(self.cli("status")["deliveries"]), 6)
        with Ledger(Path(self.tmp.name) / "restored" / "blank.sqlite") as fresh:
            self.assertEqual(self.authority.reconcile(fresh)["indexed"], 3)
            self.assertEqual(len(fresh.status()), 6)

    @cost("tool")
    def test_once_only_submission_attempt_collision_and_already_reachable(self):
        a = self.commit("Candidate", {"one": "one"})
        import writer_events
        with mock.patch.dict(os.environ, {"ITL_EVENT_CLI": "/unused"}), \
                mock.patch.object(writer_events, "record_submission") as observe:
            one = self.authority.request("logical", self.base, a, attempt="first")
            self.assertEqual(self.authority.request("logical", self.base, a, attempt="first"), one)
            observe.assert_called_once()
            root, seq, recorded = observe.call_args.args
            self.assertEqual(root, self.root)
            with self.authority.ledger() as ledger:
                self.assertEqual(recorded, ledger.event_at(seq)["payload"])
            observe.side_effect = ValueError("private detail")
            with contextlib.redirect_stderr(io.StringIO()) as errors:
                other = self.authority.request("logical", self.base, a, attempt="competitor")
            self.assertEqual(other["attempt"], "competitor")
            self.assertIn("ITL submission gap", errors.getvalue())
            self.assertNotIn("private detail", errors.getvalue())
        # Simulate exit immediately after durable intake. A fresh process needs only the attempt and Git pins.
        restarted = commit_writer.Authority(self.root)
        accepted = restarted.admit(one["attempt"], lambda r, satisfied: {})
        self.assertEqual(restarted.admit("competitor", self.fail), accepted)
        with self.assertRaisesRegex(ValueError, "different frozen inputs"):
            restarted.request("other", self.base, a, attempt="first")
        current = self.send("already-present", a, expected=a)
        self.assertEqual(current["state"], "satisfied")
        self.cli("reconcile")
        self.assertEqual(len(self.cli("status")["deliveries"]), 3)
        start = self.authority.ref("refs/itl/writer/v1/base")
        with self.authority.ledger() as ledger:
            delivery = ledger.claim("projections")
            ledger.settle(delivery, "done", {"verified": True})
        replay = self.cli("reconcile", "--from", start)
        self.assertEqual((replay["replayed"], replay["externalActions"]), (2, 0))
        tracker = self.cli("status", "--consumer", "projections")
        self.assertEqual([r["state"] for r in tracker["deliveries"]], ["done"])
        self.assertEqual(tracker["consumers"][0]["settledThrough"], delivery["event"]["id"])
        self.assertIsNone(tracker["consumers"][0]["nextOutstanding"])

    @cost("tool")
    def test_candidate_scope_size_refusal_and_unrelated_dirty_change(self):
        a = self.commit("Scoped candidate", {"one": "allowed", "folder/sub/file": "inside"})
        (self.root / "unrelated").write_text("an uncommitted edit")
        self.assertIn("outside submitted scope", self.send("scope", a, scope=["two"], status=1)["reason"])
        self.assertIn("folder/sub/file", self.send("prefix", a, scope=["one", "fold"], status=1)["reason"])
        import checkpoint
        with mock.patch.object(checkpoint, "MAX_BLOB", len("allowed") - 1):
            self.assertIn("over the", self.send("size", a, status=1)["reason"])
        with mock.patch.object(checkpoint, "MAX_BLOB", len("allowed")):
            self.assertEqual(self.send("size", a, scope=["one", "folder"])["after"], a)
        self.assertEqual((self.root / "unrelated").read_text(), "an uncommitted edit")
        self.assertNotIn("unrelated", self.authority.changes(self.base, a))
        b = self.commit("Private environment file", {"bad/.env": "synthetic"})
        self.assertIn("environment file", self.send("raw", b, expected=a, status=1)["reason"])
        self.assertEqual(self.authority.ref(commit_writer.LINE), a)

    @cost("tool")
    def test_missing_binding_is_distinct_from_failed_custody_and_retry_after_space_recovers(self):
        session, plain = "session-qualifier", b'{"type":"user","text":"fixture"}\n'
        digest = hashlib.sha256(plain).hexdigest()
        message = f"Record a trace cut\n\nLLM-Trace: {session} sha256:{digest}"
        a = self.commit(message, {"one": "one"})
        self.assertIn("missing binding", self.send("missing", a, status=1)["reason"])
        directory = self.root / "llm-dlc/traces" / session
        manifest = {"session_id": session, "redaction_policy": 10, "log": {"sha256": digest},
                    "logs": {digest: {"bytes": len(plain)}}}
        b = self.commit("Admit the producer binding", {str((directory / "manifest.json").relative_to(self.root)): json.dumps(manifest)})
        path = directory / "logs" / (digest + ".jsonl.gz")
        path.parent.mkdir()
        path.write_bytes(gzip.compress(plain))
        from factory.landing import writer_workspace
        def preview():
            return writer_workspace.land_candidate(sync.services(), self.authority, b, dry_run=True)

        # No archive exists yet. A preview must not create one, even on success.
        self.assertFalse(self.archive.exists())
        self.assertEqual(preview()["integrity"]["bindings"], 1)
        self.assertFalse(self.archive.exists())
        with contextlib.closing(artifacts.Archive()) as archive:
            self.assertEqual(preview()["state"], "planned")
            self.assertFalse(archive.object_path("ordinary", digest, "gzip").exists())
            self.assertEqual(archive.db.execute("SELECT COUNT(*) FROM occurrences").fetchone()[0], 0)
        path.write_bytes(gzip.compress(plain + b"changed"))
        with self.assertRaisesRegex(commit_writer.WriterError, "custody blocked"):
            preview()
        path.write_bytes(gzip.compress(plain))
        with mock.patch.object(artifacts.Archive, "headroom", side_effect=artifacts.SpoolFull("test volume full")):
            with self.assertRaisesRegex(commit_writer.WriterError, "SpoolFull"):
                preview()
            blocked = self.send("repair", b, status=1)
        self.assertIn("SpoolFull", blocked["reason"])
        self.assertTrue(path.exists())
        self.assertEqual(self.authority.ref(commit_writer.LINE), self.base)
        result = self.cli("resume", blocked["attempt"])
        binding, = result["evidence"]["bindings"]
        self.assertEqual((binding["sha256"], binding["bytes"]), (digest, len(plain)))
        path.unlink()
        with contextlib.closing(artifacts.Archive()) as archive:
            self.assertEqual(gzip.decompress(archive.object_path("ordinary", digest, "gzip").read_bytes()), plain)
        self.assertIsNone(result["producer"])
        self.assertEqual(self.cli("resume", blocked["attempt"]), result)


class Deliveries(unittest.TestCase):
    def test_expired_lease_cannot_complete_a_successor_and_retry_is_scoped(self):
        with tempfile.TemporaryDirectory() as tmp, Ledger(Path(tmp) / "events.sqlite") as ledger:
            event = {"kind": "CommitLanded", "id": "one"}
            self.assertTrue(ledger.advance(None, "cursor", event, ["projection", "transfer"]))
            first = ledger.claim("transfer", now=0, seconds=2)
            self.assertIsNone(ledger.claim("transfer", now=1))
            second = ledger.claim("transfer", now=2)
            self.assertFalse(ledger.settle(first, "done", {}, now=3))
            self.assertTrue(ledger.settle(second, "blocked", {"reason": "outage"}, now=3))
            self.assertTrue(ledger.retry("one", "transfer"))
            later = {"kind": "CommitLanded", "id": "two"}
            ledger.advance("cursor", "next-cursor", later, ["transfer"])
            second_event = ledger.claim("transfer", event="two", now=3)
            self.assertTrue(ledger.settle(second_event, "done", {}, now=3))
            progress, = ledger.consumer_progress("transfer")
            self.assertEqual((progress["nextOutstanding"], progress["observedThrough"], progress["settledThrough"]), ("one", "two", None))
            self.assertIsNotNone(ledger.claim("projection", now=3))
            self.assertIsNotNone(ledger.claim("transfer", now=3))

    @cost("tool")
    def test_changed_copy_uses_a_fresh_folder_and_the_new_cursor(self):
        with tempfile.TemporaryDirectory() as tmp, Ledger(Path(tmp) / "events.sqlite") as ledger:
            ledger.advance(None, "one", {"kind": "CommitLanded", "id": "first"}, [])
            folders = []

            def concurrent(args, **kwargs):
                dest = Path(args[-1])
                self.assertFalse(any(dest.iterdir()))
                self.assertFalse(any(path.exists() for path in folders))
                folders.append(dest)
                subprocess.check_call(args)
                if len(folders) == 1:
                    ledger.advance("one", "two", {"kind": "CommitLanded", "id": "second"}, [])
                    ledger.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                return SimpleNamespace(returncode=0)

            with mock.patch.object(subprocess, "run", concurrent), mock.patch("time.sleep") as pause:
                with snapshot(SimpleNamespace(directory=Path(tmp))) as reader:
                    self.assertEqual(reader.cursor(), "two")
            pause.assert_called_once()
            self.assertEqual(len(set(folders)), 2)
            self.assertFalse(any(path.exists() for path in folders))

    def test_snapshot_bounds_retries_and_keeps_a_stable_copy_error(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch("time.sleep") as pause:
            source = SimpleNamespace(directory=Path(tmp))
            file = source.directory / "events.sqlite"
            file.touch()

            def change(*args, **kwargs):
                with file.open("ab") as out:
                    out.write(b"x")
                return SimpleNamespace(returncode=0)

            with mock.patch.object(subprocess, "run", side_effect=change) as copying:
                with self.assertRaisesRegex(commit_writer.WriterError, "ledger changed"), snapshot(source):
                    self.fail("unstable ledger")
                self.assertEqual((copying.call_count, pause.call_count), (3, 2))
            with mock.patch.object(subprocess, "run", return_value=SimpleNamespace(returncode=1, stderr="failed")) as copying:
                with self.assertRaisesRegex(commit_writer.WriterError, "could not copy"), snapshot(source):
                    self.fail("copy failed")
                copying.assert_called_once()

    # guards: esc-a30af8d4d91a4521886b168eb3da5cbe
    @cost("tool")
    def test_a_copy_of_the_ledger_leaves_it_in_use_here(self):
        """The live ledger was damaged on 21 and 22 December 2026: a copy dropped this process's locks, and the next
        process to close the ledger deleted the log that this one was still writing to."""
        with tempfile.TemporaryDirectory() as tmp, Ledger(Path(tmp) / "events.sqlite") as ledger:
            ledger.advance(None, "cursor", {"kind": "CommitLanded", "id": "one"}, [])
            log = Path(tmp) / "events.sqlite-wal"
            in_use = log.stat().st_ino
            with snapshot(SimpleNamespace(directory=Path(tmp))) as copy:
                self.assertEqual(copy.cursor(), "cursor")
            another = "import sqlite3, sys; db = sqlite3.connect(sys.argv[1]); db.execute('SELECT * FROM events').fetchall(); db.close()"
            subprocess.run([sys.executable, "-c", another, str(ledger.path)], check=True)
            self.assertTrue(log.exists(), "the other process deleted the write-ahead log")
            self.assertEqual(log.stat().st_ino, in_use)

    # guards: esc-a30af8d4d91a4521886b168eb3da5cbe
    @cost("tool")
    def test_a_copy_of_the_ledger_drops_none_of_its_locks(self):
        """Two locks: the one of an open connection keeps others from taking the ledger over, and that of a change keeps them from writing."""
        other = """import sqlite3, sys
for line in sys.stdin:
    ledger = sqlite3.connect(sys.argv[1], timeout=0)
    try:
        answer = ledger.execute(line).fetchone()
    except sqlite3.OperationalError as refused:
        answer = refused
    ledger.close()
    print(answer, flush=True)
"""
        with tempfile.TemporaryDirectory() as tmp, contextlib.ExitStack() as opened:
            path = Path(tmp) / "events.sqlite"
            ledger = opened.enter_context(contextlib.closing(sqlite3.connect(path, isolation_level=None)))
            for line in ("PRAGMA synchronous=OFF", "PRAGMA journal_mode=WAL", "CREATE TABLE progress(name, value)",
                         "INSERT INTO progress VALUES('journal', 'cursor')"):
                ledger.execute(line)
            process = opened.enter_context(subprocess.Popen([sys.executable, "-I", "-S", "-c", other, str(path)], text=True,
                                                            stdin=subprocess.PIPE, stdout=subprocess.PIPE))

            def ask(line):
                print(line, file=process.stdin, flush=True)
                return process.stdout.readline().strip()

            write, take_over, no = "BEGIN IMMEDIATE", "PRAGMA journal_mode=DELETE", "database is locked"
            ledger.execute("BEGIN IMMEDIATE")
            self.assertEqual((ask(write), ask(take_over)), (no, no))
            with snapshot(SimpleNamespace(directory=Path(tmp))) as copy:
                self.assertEqual(copy.cursor(), "cursor")
                self.assertEqual((ask(write), ask(take_over)), (no, no), "during the copy")
            self.assertEqual((ask(write), ask(take_over)), (no, no), "after the copy")
            ledger.execute("COMMIT")
            self.assertEqual((ask(write), ask(take_over)), ("None", no), "the change is over")
            ledger.close()
            self.assertEqual(ask(take_over), "('delete',)", "nobody has the ledger open")


if __name__ == "__main__":
    unittest.main()
