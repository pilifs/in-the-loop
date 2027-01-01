"""Provider finality, cut restoration, scanner parity and bounded corrections on synthetic input."""
import contextlib
from dataclasses import replace
import gzip
import hashlib
import io
import json
import os
import sqlite3
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import agy_transcript
import artifacts
import capture_index
import capture_store
import codex_rollout
from capture_store import CaptureStore
from factory.landing.commit_writer import WriterError
import fcntl
import redactor
import shutil
from factory.older import sync
import trace_cut
import trace_publisher
from factory.landing import writer_effects
import writer_projections
from factory.base import places
from factory.landing.writer_ledger import Ledger


def row(doc):
    return (json.dumps(doc, ensure_ascii=False) + "\n").encode()


class Cuts(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        env = mock.patch.dict(os.environ, {"ITL_ORIGINALS_HOME": str(root / "archive"), "ITL_ORIGINALS_OFF": "",
                                          "ITL_ORIGINALS_RESERVE": "0"})
        env.start()
        self.addCleanup(env.stop)
        self.store = CaptureStore(root / "cuts")
        self.source = root / "provider"
        self.secret = bytes(range(32))
        self.policy = self.rules()

    def rules(self, approved=(), literals=()):
        return redactor.Redactor((list(literals), "fixtureuser"), {},
                                 (self.secret.hex(), [list(p) for p in approved], []))

    def capture(self, raw, **options):
        self.source.write_bytes(raw)
        return self.store.capture(self.source, "fixture", "fixture/child", options.pop("policy", self.policy), **options)

    def unpack(self, cut):
        """Give a stored cut the form of before 13 December: it lists its segments, and each is a file of its own."""
        folder = self.store.stream("fixture/child")
        with contextlib.closing(capture_index.CaptureIndex(folder, readonly=True)) as index:
            for part in cut["segments"]:
                artifacts.write_durably(self.store.object(part["sha256"]), self.store.read_object(part["sha256"], index))
        capture_store.save(folder / "cuts" / capture_store.key(cut), cut)

    def test_a_capture_belongs_to_a_provider_thread_and_links_only_declared_results(self):
        import factory_events as events
        import client_events

        history = mock.Mock()
        rows = {}
        def append(batch):
            added = []
            for row_ in batch:
                ident = events.identity(row_["source"], row_["key"])
                stored = dict(row_, id=ident)
                if ident not in rows:
                    added.append(ident)
                self.assertEqual(stored, rows.setdefault(ident, stored))
            return added
        history.append.side_effect = append
        def read(*, sources=None):
            return [row for row in rows.values() if sources is None or row["source"] in sources]
        history.read.side_effect = read
        with mock.patch.object(client_events.Events, "launched", return_value=(history, "1" * 32)):
            for n, thread in enumerate(("provider", "provider", None, "other")):
                recording = client_events.Recording({}, self.source.parent, "factory", n, dict(
                    model="local", effort="high", resumed="provider" if n else None,
                    prompt={"sha256": "0" * 64}, started="now"))
                recording.supplied()
                if thread:
                    recording.binding(thread)
                recording.finished(0, "success")
        results = [r["result"]["event"] for r in client_events.turns(history.read())]
        self.source.write_bytes(row({"type": "user", "message": {"role": "user", "content": "private text"}})
                                + b'{"partial"')
        cut, state, _ = self.store.capture(self.source, "provider", "provider", self.policy, return_plain=False)
        main = dict(stream="provider", cutId=state["cutId"], sha256=cut["sha256"], bytes=cut["bytes"])
        receipt = dict(session="provider", cuts=[dict(stream="provider/private"), main])
        self.assertEqual(self.store.restore("provider", cut["sha256"], state["cutId"], return_plain=False), (cut, b""))
        group = events.Group(history)
        for result in results[2:]:
            with self.assertRaisesRegex(ValueError, "confirmed provider"):
                events.import_capture(group, result, receipt, self.store)
        # A matching first input is insufficient if a result or binding
        # points at a second attempt too.
        binding, = rows[results[0]]["inputs"]
        for ident in (results[0], binding):
            gaps = []
            with mock.patch.dict(rows[ident], inputs=rows[ident]["inputs"] + rows[results[1]]["inputs"]), \
                    self.assertRaisesRegex(ValueError, "confirmed provider"):
                events.import_capture(group, results[0], receipt, self.store, on_gap=gaps.append)
            self.assertEqual([r["id"] for r in gaps], [ident])
        for bad in (dict(main, cutId=None), dict(main, stream="factory"), dict(main, bytes=0),
                    dict(main, sha256="0" * 64)):
            with self.assertRaises(ValueError):
                events.import_capture(group, results[0], dict(receipt, cuts=[bad]), self.store)
        self.assertEqual(group.rows, [])
        for i in (1, 1, 0):
            events.import_capture(group, results[i], receipt, self.store)
            group.flush()
            reports = client_events.turns(history.read())
            self.assertEqual(len(reports[0]["captures"]), int(i == 0))
            self.assertEqual(len(reports[1]["captures"]), 1)
        a, b = [r["captureDetails"][0] for r in reports[:2]]
        self.assertEqual(a["event"], b["event"])
        self.assertNotEqual(a["link"], b["link"])
        self.assertEqual(a["sourceEnd"], cut["sourceEnd"])
        self.assertNotIn("private", json.dumps(rows))
        self.assertNotIn("segments", json.dumps(rows))

        # A later binding cannot supply a missing link or change an existing one.
        source = client_events.SOURCE
        valid, _, unbound, _ = reports
        rejected = [
            group.add(source, "bad-tool", "ToolStarted", {}, valid["supplied"]),
            group.add(source, "late", "ThreadBound", dict(attempt=unbound["attempt"], thread="provider"),
                      unbound["supplied"]),
            group.add(source, "changed", "ThreadBound", dict(attempt=valid["attempt"], thread="other"),
                      valid["supplied"]),
            group.add(source, "duplicate", "ClientAttempt", dict(attempt=valid["attempt"], outcome="changed"),
                      valid["binding"]),
        ]
        group.flush()
        with self.assertRaisesRegex(ValueError, "invalid client observation"):
            events.import_capture(group, results[0], receipt, self.store)
        with self.assertRaisesRegex(ValueError, "confirmed provider"):
            events.import_capture(group, results[2], receipt, self.store, on_gap=lambda _: None)
        self.assertEqual(group.rows, [])
        gaps = []
        self.assertEqual(events.import_capture(group, results[0], receipt, self.store, on_gap=gaps.append), a["link"])
        self.assertEqual([r["id"] for r in gaps], rejected)
        group.flush()
        self.assertEqual(client_events.turns(history.read(), on_gap=lambda _: None), reports)

        receipt_file = self.source.parent / "receipt.json"
        receipt_file.write_text(json.dumps(receipt))
        argv = ["factory_events.py", "import-capture", results[0], "--receipt", str(receipt_file),
                "--store", str(self.store.root)]
        with mock.patch("sys.argv", argv), mock.patch.object(events, "Events", return_value=history), \
                contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            events.main()
        self.assertEqual(out.getvalue(), "0 new observations\n")
        self.assertEqual(err.getvalue().splitlines(), [
            f"ITL history gap · skipped {ref} {source} {rows[ref]['kind']}" for ref in rejected])
        self.assertNotIn("provider", err.getvalue())
        with contextlib.closing(sqlite3.connect(self.store.stream("provider") / "index.sqlite")) as db:
            db.execute("UPDATE segments SET data=?", (b"changed",))
            db.commit()
        with self.assertRaisesRegex(WriterError, "altered segment"):
            events.import_capture(group, results[0], receipt, self.store, on_gap=lambda _: None)
        self.assertEqual(group.rows, [])

    def test_partial_utf8_rotation_duplicate_and_corrupt_retained_segment(self):
        visible = row({"type": "user", "message": {"role": "user", "content": "First"}})
        later = row({"type": "assistant", "message": {"role": "assistant", "content": "next €"}})
        boundary = later.index("€".encode()) + 1
        a, once, plain = self.capture(visible + later[:boundary])
        self.assertEqual(once["pendingSourceBytes"], boundary)
        b, next_, full = self.capture(visible + later)
        self.assertTrue(full.startswith(plain))
        self.assertEqual((b["generation"], next_["recordsRedacted"]), (a["generation"], 1))
        self.assertEqual(a["segments"][0], b["segments"][0])
        duplicate, warm, _ = self.capture(visible + later)
        self.assertEqual((duplicate, warm["recordsRedacted"]), (b, 0))
        restored = self.store.restore("fixture", a["sha256"], once["cutId"])
        self.assertEqual(restored, (a, plain))
        rr, _, _ = self.capture(later)
        self.assertGreater(rr["generation"], b["generation"])
        with contextlib.closing(sqlite3.connect(self.store.stream("fixture/child") / "index.sqlite")) as db:
            db.execute("UPDATE segments SET data=? WHERE sha=?", (b"changed", a["segments"][0]["sha256"]))
            db.commit()
        with self.assertRaisesRegex(WriterError, "altered segment"):
            self.store.restore("fixture", a["sha256"], once["cutId"])

    def compare_full(self, *, policy=None, quiet=False):
        """Two stores follow the same source history. The oracle always re-parses and re-redacts."""
        args = self.source, "fixture", "fixture/child", policy or self.policy
        cut, state, data = CaptureStore(self.store.root).capture(*args, return_plain=not quiet)
        fresh, oracle, plain = CaptureStore(self.source.parent / "full").capture(*args, full=True)
        self.assertEqual((cut, state["cutId"]), (fresh, oracle["cutId"]))
        self.assertEqual(data, b"" if quiet else plain)
        self.assertEqual(self.store.restore("fixture", cut["sha256"], state["cutId"]), (fresh, plain))
        self.assertEqual(state["sourceSha256"], hashlib.sha256(self.source.read_bytes()).hexdigest())
        return state

    @mock.patch("artifacts.os.fsync", lambda fd: None)
    def test_incremental_capture_rehashes_middle_preserves_generations_and_rechecks_policy(self):
        chunks = [row({"type": "user", "message": {"role": "user", "content": text}})
                  for text in ("first", "before", "last", "tail €")]
        prefix = b"\n".join(chunks[:3]) + row({"type": "file-history-delta"})
        self.source.write_bytes(prefix + chunks[3][:chunks[3].index("€".encode()) + 1])
        first = self.compare_full()
        self.assertGreater(first["pendingSourceBytes"], 0)
        self.source.write_bytes(prefix + chunks[3])
        warm = self.compare_full(quiet=True)
        self.assertEqual((warm["segmentsReused"], warm["recordsNormalized"], warm["generation"]), (3, 1, 1))
        self.assertEqual(set(warm["seconds"]), {"sourceRead", "sourceHash", "normalize", "redact", "verifyPrefix"})
        st = self.source.stat()
        self.source.write_bytes(self.source.read_bytes().replace(b"before", b"Edited"))
        os.utime(self.source, ns=(st.st_atime_ns, st.st_mtime_ns))
        edited = self.compare_full()
        self.assertEqual((edited["generation"], edited["segmentsReused"]), (2, 0))
        self.assertNotEqual(edited["sha256"], warm["sha256"])
        self.source.write_bytes(chunks[0])
        self.assertEqual(self.compare_full()["generation"], 3)
        other = self.source.with_suffix(".new")
        other.write_bytes(chunks[0])
        other.replace(self.source)
        self.assertEqual(self.compare_full()["generation"], 4)
        self.source.write_bytes(b"".join(chunks[:2]))
        changed = self.compare_full(policy=self.rules(literals=[("first", "renamed", 0, "hostname")]))
        self.assertEqual((changed["generation"], changed["segmentsReused"], changed["recordsRedacted"]), (4, 0, 2))
        self.assertEqual(self.store.restore("fixture", first["sha256"], first["cutId"])[0]["generation"], 1)

    @mock.patch("artifacts.os.fsync", lambda fd: None)
    def test_codex_resume_keeps_absolute_ids_pending_items_usage_and_lookahead(self):
        def event(kind, **payload):
            return row({"type": kind, "timestamp": "2026-12-12T10:00:00Z", "payload": payload})

        def append(*items):
            with self.source.open("ab") as f:
                f.write(b"\n".join(items))
            return self.compare_full()

        prompt = event("event_msg", type="item_completed", item={"type": "UserMessage", "content": "prompt"})
        command = event("event_msg", type="item_completed", item={"type": "CommandExecution", "command": ["check"]})
        answer = event("response_item", type="message", role="assistant", content="response")
        append(event("session_meta"), event("token_usage_record"))
        # A later model also prices the earlier compaction.
        turn = append(event("turn_context", model="model-fixture", effort="high"), prompt, answer)
        self.assertEqual(turn["segmentsReused"], 0)
        self.assertEqual(turn["pendingSourceBytes"], len(answer) + 1)
        completed = append(event("token_usage_record", response_id="receipt-fixture", usage={"output_tokens": 2}))
        self.assertEqual((completed["recordsNormalized"], completed["segmentsReused"]), (2, 4))
        resumed = append(command, prompt, event("turn_context", effort="low"), answer,
                         event("event_msg", type="turn_aborted"))
        self.assertEqual(resumed["segmentsReused"], 6)
        self.assertNotIn("receipt-fixture", json.dumps(resumed))
        self.assertNotIn("model-fixture", json.dumps(resumed))
        self.assertEqual(append(answer, event("token_usage_record"))["segmentsReused"], 11)
        self.assertEqual(append(command)["segmentsReused"], 13)
        # A later token usage row is allowed to supersede the earlier response's usage.
        replay = append(event("token_usage_record", response_id="receipt-fixture", usage={"output_tokens": 7}))
        self.assertEqual((replay["segmentsReused"], replay["recordsNormalized"]), (0, 15))

    @mock.patch("artifacts.os.fsync", lambda fd: None)
    def test_agy_resume_carries_pending_calls_and_request_timestamp_across_dropped_rows(self):
        def append(*items):
            with self.source.open("ab") as f:
                for item in items:
                    f.write(row(item))
            return self.compare_full()

        append({"type": "USER_INPUT", "step_index": 0, "source": "USER_EXPLICIT", "content": "first"},
               {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "a"}, {"name": "b"}]})
        with contextlib.redirect_stderr(io.StringIO()):
            first = append({"type": "new-provider-shape", "body": "private-fixture"},
                           {"type": "GENERIC", "content": "Completed At: 2026-12-12T10:00:00Z"})
            second = append({"type": "GENERIC", "content": "second"},
                            {"type": "PLANNER_RESPONSE", "created_at": "2026-12-12T10:01:00Z"})
        self.assertEqual((first["segmentsReused"], second["segmentsReused"]), (2, 3))
        self.assertEqual(second["unknownRecordTypes"], first["unknownRecordTypes"])
        self.assertNotIn("private-fixture", json.dumps(second))

    def test_checkpoint_damage_forces_reparse_and_segment_damage_blocks_append_even_in_background(self):
        source = row({"type": "user", "message": {"role": "user", "content": "same"}})
        self.source.write_bytes(source)
        self.compare_full()
        folder = self.store.stream("fixture/child")
        path = folder / "state.json"
        state = json.loads(path.read_bytes())
        state["parser"]["records"] += 42
        path.write_text(json.dumps(state))
        self.source.write_bytes(source * 2)
        self.assertEqual(self.compare_full()["segmentsReused"], 0)
        with contextlib.closing(sqlite3.connect(folder / "index.sqlite")) as db:
            db.execute("UPDATE segments SET data=?", (b"edited",))
            db.commit()
        before = path.read_bytes()
        for tail in (b"", row({"type": "system"})):
            with self.assertRaisesRegex(WriterError, "altered segment"):
                self.capture(source * 2 + tail, return_plain=False)
            self.assertEqual(path.read_bytes(), before)

    def test_one_batch_for_a_hundred_records_and_two_new_redactions_after_append(self):
        records = [row({"type": "user", "message": {"role": "user", "content": str(i)}}) for i in range(102)]
        with mock.patch.object(artifacts, "write_durably", wraps=artifacts.write_durably) as writes:
            first, work, plain = self.capture(b"".join(records[:100]))
            self.assertEqual((work["batches"], work["recordsRedacted"]), (1, 100))
            self.assertEqual(writes.call_count, 3)  # cut, binding, current state
            writes.reset_mock()
            _, work, extended = self.capture(b"".join(records))
            self.assertEqual((work["batches"], work["recordsRedacted"]), (1, 2))
            self.assertEqual(writes.call_count, 3)
        self.assertTrue(extended.startswith(plain))
        self.assertEqual(self.store.restore("fixture", first["sha256"]), (first, plain))

    @mock.patch("artifacts.os.fsync", lambda fd: None)
    def test_twenty_cuts_share_their_prefix_and_restore_independently(self):
        raw = b""
        history = []
        for i in range(20):
            raw += b"".join(row({"type": "progress", "timestamp": f"2026-01-01T00:{i:02}:{j:02}Z"})
                            for j in range(5))
            cut, state, plain = self.capture(raw)
            history.append((cut, state["cutId"], plain))
        folder = self.store.stream("fixture/child")
        sizes = [f.stat().st_size for f in (folder / "cuts").iterdir()]
        self.assertEqual(len(sizes), 20)
        self.assertLess(max(sizes) - min(sizes), 32)
        with contextlib.closing(sqlite3.connect(folder / "index.sqlite")) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM observations").fetchone()[0], 100)
        for cut, identity, plain in history:
            self.assertEqual(self.store.restore("fixture", cut["sha256"], identity), (cut, plain))

    def test_interruption_resumes_a_committed_batch_and_old_loose_cuts_still_restore(self):
        raw = b"".join(row({"type": "user", "message": {"role": "user", "content": str(i)}}) for i in range(5))
        folder = self.store.stream("fixture/child")
        original = capture_index.CaptureIndex.flush
        def interrupt(index, **kwargs):
            original(index, **kwargs)
            if index.batches:
                raise InterruptedError()
        with mock.patch.object(capture_index, "BATCH_ROWS", 4), mock.patch.object(
                capture_index.CaptureIndex, "flush", interrupt), self.assertRaises(InterruptedError):
            self.capture(raw)
        self.assertFalse((folder / "state.json").exists())
        cut, work, plain = self.capture(raw)
        self.assertEqual(work["recordsRedacted"], 3)
        self.assertEqual(len(list((folder / "cuts").iterdir())), 1)
        self.assertEqual(self.store.restore("fixture", cut["sha256"]), (cut, plain))
        self.unpack(cut)
        (folder / "index.sqlite").unlink()
        self.assertEqual(self.store.restore("fixture", cut["sha256"]), (cut, plain))

    def test_hook_requests_coalesce_and_an_interrupted_claim_is_recoverable(self):
        authority = mock.Mock(root=self.source.parent, directory=self.store.root)
        authority.directory.mkdir()
        self.source.write_bytes(b"")
        with mock.patch("run_common.detached"), mock.patch.object(capture_store, "capture_session") as worker:
            for _ in range(2):
                capture_store.request_capture(authority, "fixture", self.source)
            worker.assert_not_called()
            worker.side_effect = [InterruptedError(), {"ok": True}]
            with self.assertRaises(InterruptedError):
                capture_store.capture_pending(None, authority, "fixture")
            self.assertEqual(capture_store.capture_pending(None, authority, "fixture"), {"ok": True})
            self.assertEqual(capture_store.capture_pending(None, authority, "fixture")["state"], "covered")
            self.assertEqual(worker.call_count, 2)

    # guards: esc-ac5d42cfa23041b2946befb237b4adb9
    def test_metrics_read_only_the_affected_session_and_match_the_complete_input(self):
        traces = self.source.parent / "traces"
        policy = self.policy
        entries = [{"type": "user", "timestamp": "2026-01-01T00:00:00Z",
                    "message": {"role": "user", "content": "First"}}]
        payload = row(entries[0])
        sha = hashlib.sha256(payload).hexdigest()
        size = len(gzip.compress(payload))
        log = {"sha256": sha, "bytes": len(payload), "lines": 1, "gzip_bytes": None, "cutId": "c" * 64}
        manifest = {**sync.summarize(entries, "/fixture"), "workspace": "/fixture", "session_id": "second",
                    "schema": sync.SCHEMA, "status": "open", "log": log, "logs": {sha: log},
                    "commits": [{"log_sha256": sha, "change_id": "change", "summary": "Fixture"}]}
        services = sync.services()
        reader = mock.Mock()
        reader.withheld.return_value = None
        reader.read.return_value = (payload, size)
        reader.gzip_size.return_value = size
        outputs = {}
        sources = {name: {**manifest, "session_id": name} for name in ("first", "second", "third")}
        services = replace(services,
            repo=replace(services.repo, repo_web_url=lambda: None),
            traces=replace(services.traces, all_manifests=lambda: sources, trace_reader=lambda **kw: reader,
                           session_dir=lambda sid: traces / sid, SESSION_NOTES=traces, write_index=mock.Mock()),
            state=replace(services.state, Redactor=lambda: policy, write_if_changed=outputs.__setitem__))
        changed = ["llm-dlc/traces/second/manifest.json", "llm-dlc/session-notes/second.md"]
        sessions = writer_projections.metric_sessions(changed)
        self.assertEqual(sessions, ["second"])
        self.assertIsNone(writer_projections.metric_sessions([*changed, "llm-dlc/pricing.json"]))
        for folder in ("llm-dlc/tools", "build/publication/archive"):
            for name in ("metrics", "trace_publisher", "session_table", "codex_rollout", "agy_transcript"):
                with self.subTest(folder=folder, name=name):
                    self.assertIsNone(writer_projections.metric_sessions([*changed, f"{folder}/{name}.py"]))
            self.assertEqual(writer_projections.metric_sessions([*changed, f"{folder}/unrelated.py"]), sessions)
        trace_publisher.render_sessions(services, set(sessions))
        complete = {**manifest, "logs": {sha: {**log, "gzip_bytes": size}}}
        reader.gzip_size.assert_called_once_with("second", sha, manifest["logs"])
        reader.read.assert_called_once_with("second", sha, complete["logs"], "metrics rendering")
        self.assertEqual(outputs[traces / "second/metrics.json"], sync.session_metrics("second", complete, entries, policy))
        self.assertIn("0.0 MB", outputs[traces / "second/summary.md"])
        self.assertIsNone(log["gzip_bytes"])
        services.traces.write_index.assert_called_once_with()

    def test_metric_deliveries_cover_the_union_then_skip_late_requests(self):
        authority = mock.Mock()
        authority.baseline.return_value = {"after": "base"}
        authority.current_revision.side_effect = lambda revision: revision
        authority.changes.return_value = ["llm-dlc/traces/a/manifest.json", "llm-dlc/traces/b/manifest.json"]
        with Ledger(self.source.parent / "views.sqlite") as ledger:
            scope = writer_projections.metric_scope(authority, ledger, "one", "two")
            self.assertEqual(scope, {"sessions": ["a", "b"]})
            authority.changes.assert_called_once_with("base", "two")
            with ledger.transaction():
                ledger.fact("repo", "ViewPublished", "projection/metrics", "receipt", {"input": "two"})
            authority.ancestor.return_value = True
            self.assertEqual(writer_projections.metric_scope(authority, ledger, "one", "three")["state"], "covered")
            authority.ancestor.return_value = False
            writer_projections.metric_scope(authority, ledger, "three", "three")
            authority.changes.assert_called_with("two", "three")

    def test_codex_waits_for_the_response_id_and_uses_the_full_reader_on_restart(self):
        docs = [{"type": "session_meta", "payload": {"cwd": "/fixture"}},
                {"type": "turn_context", "payload": {"model": "fixture"}},
                {"type": "response_item", "payload": {"type": "message", "role": "assistant", "channel": "final",
                                                     "content": [{"type": "output_text", "text": "Ready"}]}}]
        a, state, prefix = self.capture(b"".join(map(row, docs)))
        self.assertNotIn(b"Ready", prefix)
        self.assertGreater(state["pendingSourceBytes"], 0)
        docs += [{"type": "token_usage_record", "payload": {"response_id": "completed-call", "usage": {"output_tokens": 2}}}]
        self.store = CaptureStore(self.store.root)
        b, _, full = self.capture(b"".join(map(row, docs)))
        expected = b"".join(self.policy(trace_cut.serialize(trace_cut.visible(item))) for item in codex_rollout.claude_view(docs))
        self.assertEqual(full, expected)
        self.assertTrue(full.startswith(prefix))
        self.assertNotEqual(a["sha256"], b["sha256"])

    def test_agy_nested_tool_state_and_unreviewed_shapes_stay_scoped(self):
        docs = [{"type": "USER_INPUT", "source": "USER_EXPLICIT", "step_index": 0, "content": "Search"},
                {"type": "PLANNER_RESPONSE", "source": "MODEL", "step_index": 1, "content": "Done",
                 "tool_calls": [{"name": "sample", "args": {"ordinary": "value"}}]},
                {"type": "GENERIC", "source": "TOOL", "step_index": 2, "content": "result"}]
        first_cut, first_state, full = self.capture(b"".join(map(row, docs)))
        expected = b"".join(self.policy(trace_cut.serialize(trace_cut.visible(item))) for item in agy_transcript.claude_view(docs))
        self.assertEqual(full, expected)
        self.assertIn(b"agy-call-1-0", full)
        self.assertNotIn("unknownRecordTypes", first_state)
        docs.append({"type": "NEW_FORMAT", "source": "MODEL", "step_index": 3, "body": "synthetic-unreviewed-body"})
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            second_cut, second_state, after_unknown = self.capture(b"".join(map(row, docs)))
        self.assertEqual(after_unknown, full)
        self.assertNotIn(b"synthetic-unreviewed-body", after_unknown)
        self.assertIn("antigravity", err.getvalue())
        self.assertIn("NEW_FORMAT", err.getvalue())
        self.assertNotIn("synthetic-unreviewed-body", err.getvalue())
        self.assertEqual(second_state.get("unknownRecordTypes"), {"antigravity": ["NEW_FORMAT"]})
        self.assertEqual(second_cut["segments"], first_cut["segments"])
        docs.append({"type": "PLANNER_RESPONSE", "source": "MODEL", "step_index": 4, "content": "Continued"})
        with contextlib.redirect_stderr(io.StringIO()):
            third_cut, third_state, extended = self.capture(b"".join(map(row, docs)))
        self.assertTrue(extended.startswith(full))
        self.assertIn(b"Continued", extended)
        self.assertEqual(third_state["recordsRedacted"], 1)
        self.assertEqual(third_cut["segments"][:len(first_cut["segments"])], first_cut["segments"])

    def test_claude_classification_metadata_validation_and_unknown_drop_with_warning(self):
        ts1 = "2026-12-12T10:00:00Z"
        ts2 = "2026-12-12T10:00:05.123Z"
        ts3 = "2026-12-12T10:00:10+00:00"
        docs = [
            {"type": "user", "timestamp": ts1, "uuid": "u1", "sessionId": "s1", "parentUuid": None,
             "version": "2.1.0", "isSidechain": False,
             "message": {"role": "user", "content": "Hello world"}},
            {"type": "assistant", "timestamp": ts2, "uuid": "a1", "sessionId": "s1", "parentUuid": "u1",
             "requestId": "req-1", "effort": "high", "thinkingDurationMs": 420,
             "message": {"role": "assistant", "id": "msg-1", "model": "claude-fixture", "stop_reason": "end_turn",
                         "usage": {"input_tokens": 10, "output_tokens": 5},
                         "content": [{"type": "thinking", "thinking": "synthetic-private-thought", "signature": "sig"},
                                     {"type": "text", "text": "Hi there"}]}},
            {"type": "system", "subtype": "compact_boundary", "timestamp": ts3,
             "compactMetadata": {"trigger": "auto", "preTokens": 500000, "postTokens": 12000, "durationMs": 900,
                                 "privateExtra": "must-not-appear"}},
            {"type": "ai-title", "aiTitle": "Synthetic session title", "extraField": "dropped"},
            {"type": "progress", "timestamp": ts3, "data": {"body": "synthetic-progress-body"}},
            {"type": "call-started", "timestamp": ts3, "toolUseId": "toolu-1", "name": "Bash", "input": {"command": "synthetic-call-input"}},
            {"type": "continued-in", "timestamp": ts3, "continuedInSessionId": "synthetic-next-session"},
            {"type": "user", "timestamp": ts3, "isMeta": True, "message": {"role": "user", "content": "meta-private"}},
            {"type": "user", "timestamp": ts3, "isCompactSummary": True,
             "message": {"role": "user", "content": "compact-private"}},
            {"type": "assistant", "timestamp": ts3,
             "message": {"role": "assistant", "channel": "analysis", "content": "channel-private"}},
            *(
                {"type": kind, "timestamp": ts3, "payload": f"synthetic-dropped-{kind}"}
                for kind in sorted(trace_cut.CLAUDE_DROPPED)
            ),
            {"type": "future-telemetry-v9", "timestamp": ts3, "body": "synthetic-future-body"},
            {"type": "weird type with spaces", "body": "synthetic-spaced-body"},
        ]
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            first_cut, first_state, plain = self.capture(b"".join(map(row, docs)))
        expected_rows = [
            {"type": "user", "timestamp": ts1, "uuid": "u1", "sessionId": "s1",
             "version": "2.1.0", "isSidechain": False, "message": {"role": "user", "content": "Hello world"}},
            {"type": "assistant", "timestamp": ts2, "uuid": "a1", "sessionId": "s1", "parentUuid": "u1",
             "requestId": "req-1", "effort": "high", "thinkingDurationMs": 420,
             "message": {"role": "assistant", "id": "msg-1", "model": "claude-fixture", "stop_reason": "end_turn",
                         "usage": {"input_tokens": 10, "output_tokens": 5},
                         "content": [{"type": "text", "text": "Hi there"}]}},
            {"type": "system", "subtype": "compact_boundary", "timestamp": ts3,
             "compactMetadata": {"trigger": "auto", "preTokens": 500000, "postTokens": 12000, "durationMs": 900}},
            {"type": "ai-title", "aiTitle": "Synthetic session title"},
            {"type": "progress", "timestamp": ts3},
            {"type": "call-started", "timestamp": ts3},
            {"type": "continued-in", "timestamp": ts3},
        ]
        expected = b"".join(self.policy(trace_cut.serialize(item)) for item in expected_rows)
        self.assertEqual(plain, expected)
        for forbidden in (b"synthetic-private-thought", b"must-not-appear", b"synthetic-progress-body", b"synthetic-call-input", b"synthetic-next-session",
                          b"meta-private", b"compact-private", b"channel-private", b"synthetic-dropped-",
                          b"synthetic-future-body", b"synthetic-spaced-body", b"future-telemetry-v9"):
            self.assertNotIn(forbidden, plain)
        self.assertIn("claude", err.getvalue())
        self.assertIn("future-telemetry-v9", err.getvalue())
        self.assertIn("<str>", err.getvalue())
        self.assertNotIn("weird type with spaces", err.getvalue())
        self.assertNotIn("synthetic-future-body", err.getvalue())
        self.assertEqual(first_state.get("unknownRecordTypes"), {"claude": ["<str>", "future-telemetry-v9"]})
        # Appending another record reuses the verified prefix segments cleanly.
        docs.append({"type": "user", "timestamp": "2026-12-12T10:01:00Z",
                     "message": {"role": "user", "content": "Second turn"}})
        with contextlib.redirect_stderr(io.StringIO()):
            second_cut, second_state, extended = self.capture(b"".join(map(row, docs)))
        self.assertTrue(extended.startswith(plain))
        self.assertEqual(second_state["recordsRedacted"], 1)
        self.assertEqual(second_cut["segments"][:len(first_cut["segments"])], first_cut["segments"])

    def test_claude_metadata_shape_validation_rejects_malformed_fields(self):
        bad_rows = [
            {"type": "progress", "timestamp": {"nested": "body"}},
            {"type": "progress", "timestamp": 1234567890},
            {"type": "progress", "timestamp": "not-an-iso-timestamp"},
            {"type": "user", "timestamp": "bad-ts", "message": {"role": "user", "content": "hi"}},
            {"type": "system", "subtype": "compact_boundary", "compactMetadata": "not-a-dict"},
            {"type": "system", "subtype": "compact_boundary", "compactMetadata": {"trigger": ["bad"]}},
            {"type": "system", "subtype": "compact_boundary", "compactMetadata": {"preTokens": True}},
            {"type": "ai-title", "aiTitle": {"nested": "not-a-string"}},
        ]
        for bad in bad_rows:
            with self.subTest(bad=bad), self.assertRaisesRegex(WriterError, "invalid provider"):
                self.capture(row(bad))

    def test_private_append_keeps_the_bound_digest_and_both_cut_descriptors(self):
        from factory.landing import writer_commit
        from factory.landing.writer_checks import Evidence

        first = row({"type": "user", "message": {"role": "user", "content": "stable"}})
        self.source.write_bytes(first)
        plain, original = self.store.snapshot(self.source, "fixture", "fixture", self.policy)
        logs = {}
        writer_commit.bind_log(logs, original)
        sha = original["sha256"]
        logs[sha]["gzip_bytes"] = 75
        before = {"log": original, "logs": {sha: dict(logs[sha])}}
        self.source.write_bytes(first + row({"type": "api-request", "body": "fixture-internal"}))
        data, latest = self.store.snapshot(self.source, "fixture", "fixture", self.policy)
        self.assertEqual(plain, data)
        self.assertNotEqual(original["cutId"], latest["cutId"])
        writer_commit.bind_log(logs, latest)
        self.assertEqual(logs, before["logs"])
        self.assertEqual(latest["gzip_bytes"], 75)
        # Real pointers include the cut identity as well as the public digest.
        # When the current public log ties, the admitted descriptor settles it.
        import trace_publication
        left = dict(before, session_id="fixture", log={**original, "gzip_bytes": latest["gzip_bytes"]})
        right = dict(left, log=latest)
        for pair in ((left, right), (right, left)):
            self.assertIsNone(trace_publication.union(*pair))
            joined = trace_publication.union(*pair, bound=logs)
            self.assertIsNotNone(joined)
            self.assertEqual(joined["log"], left["log"])
            self.assertEqual(joined["logs"], logs)
        self.assertIsNone(trace_publication.union(left, dict(right, log={**latest, "lines": 0}), bound=logs))
        for cut in (original, latest):
            self.assertEqual(self.store.restore("fixture", sha, cut["cutId"])[1], plain)
        evidence = Evidence(mock.Mock(root=self.source.parent), mock.Mock())
        # Admission needs the verified length and origin, never the assembled log.
        archive = mock.Mock()
        archive.closed.return_value = None
        with (mock.patch.object(capture_store, "CaptureStore", return_value=self.store),
              mock.patch.object(self.store, "restore", wraps=self.store.restore) as restore):
            receipt = evidence.custody(archive, "fixture", sha, logs[sha], 1, "candidate")
            self.assertEqual((receipt["bytes"], receipt["cutId"]), (len(plain), original["cutId"]))
            restore.assert_called_once_with("fixture", sha, original["cutId"], return_plain=False)
            for wrong in ({"bytes": 0}, {"generation": -1}, {"stream": "another"}):
                with self.assertRaisesRegex(WriterError, "verified segment custody"):
                    evidence.custody(archive, "fixture", sha, {**logs[sha], **wrong}, 1, "candidate")
        with (mock.patch.object(evidence, "manifest", side_effect=[before, {"log": latest, "logs": logs}]),
              mock.patch("checkpoint.messages", return_value=[])):
            self.assertEqual(evidence.bindings("before", "after", [], ["llm-dlc/traces/fixture/manifest.json"]),
                             ([], []))
        with self.assertRaisesRegex(WriterError, "changed trace bytes"):
            writer_commit.bind_log(logs, {**latest, "bytes": 0})
        bindings = self.store.root / "bindings" / capture_store.key(["fixture", sha])
        capture_store.save(bindings / original["cutId"], {"cutId": latest["cutId"], "stream": latest["stream"]})
        with self.assertRaisesRegex(WriterError, "binding differs"):
            self.store.restore("fixture", sha, original["cutId"])

    @mock.patch("artifacts.os.fsync", lambda fd: None)
    def test_a_login_refresh_corrects_the_frozen_prefix_even_with_json_escapes(self):
        def login(value):
            policy = self.rules(literals=[(value, "[REDACTED:local-secret]", 0, "local-secret")])
            policy.rotating = frozenset([value])
            return policy

        value = "made-up-" + "second-" + "login"
        before, after = login("made-up-" + "first-" + "login"), login(value)
        for escaped in (False, True):
            with self.subTest(escaped=escaped):
                self.store = CaptureStore(self.source.parent / str(escaped))
                raw = row({"type": "user", "message": {"role": "user", "content": value}})
                if escaped:
                    raw = raw.replace(b"second", br"\u0073econd")
                first, _, original = self.capture(raw, policy=before)
                self.assertIn(value.encode(), original)
                more = row({"type": "user", "message": {"role": "user", "content": "more"}})
                _, _, corrected = self.capture(raw + more, policy=after)
                self.assertNotIn(value.encode(), corrected)
                successor = self.store.rendition("fixture", first["sha256"], after)
                self.assertIsNotNone(successor)
                _, prefix = self.store.restore("fixture", successor["sha256"], successor["cutId"])
                self.assertEqual(prefix, original.replace(value.encode(), b"[REDACTED:local-secret]"))
                self.assertTrue(corrected.startswith(prefix))

    def test_approved_correction_only_redacts_affected_records_and_keeps_both_cuts(self):
        value = "198.51." + "100.46"
        raw = b"".join(row({"type": "user", "message": {"role": "user", "content": text}})
                       for text in ("first " + value, "independent second", "independent third"))
        a, state, before = self.capture(raw)
        approved = self.rules([("public-ip", value)])
        b, work, after = self.capture(raw, policy=approved)
        self.assertEqual(work["recordsRedacted"], 1)
        self.assertEqual(work["bytesHashed"], len(after))
        self.assertNotEqual(before, after)
        self.assertIn(value.encode(), after)
        self.assertEqual(self.capture(raw, policy=approved, full=True)[2], after)
        self.assertEqual(self.capture(raw)[2], before)
        self.assertEqual(self.store.restore("fixture", a["sha256"], state["cutId"])[1], before)
        self.assertNotEqual(a["sha256"], b["sha256"])

    @mock.patch("artifacts.os.fsync", lambda fd: None)
    def test_a_new_policy_corrects_every_earlier_cut_in_one_pass(self):
        """Each successor is what redacting its records afresh gives. No policy's chain is read twice."""
        value = "198.51." + "100.46"
        renamed = [("opening", "start", 0, "hostname")]
        records = [row({"type": "user", "message": {"role": "user", "content": text}})
                   for text in ("opening", "at " + value, "then", "again " + value, "end")]
        records.insert(2, row({"type": "api-request", "body": "fixture-internal"}))  # another cut of the same public text
        raw = b""
        for policy, added in ((self.policy, records[:3]), (self.rules(literals=renamed), records[3:])):
            for record in added:
                raw += record
                self.capture(raw, policy=policy)
        folder = self.store.stream("fixture/child") / "cuts"
        earlier = [capture_store.load(p) for p in folder.iterdir()]
        self.assertEqual((len(earlier), len({c["scanner"] for c in earlier})), (9, 2))  # three were corrected once already
        policy = self.rules([("public-ip", value)], renamed)
        with mock.patch.object(capture_index.CaptureIndex, "expand", autospec=True,
                               side_effect=capture_index.CaptureIndex.expand) as expand:
            self.capture(raw, policy=policy)
        self.assertEqual(expand.call_count, 2)
        oracle, corrected = CaptureStore(self.source.parent / "full"), 0
        for old in earlier:
            self.source.write_bytes(raw[:old["sourceEnd"]])
            fresh, _, plain = oracle.capture(self.source, "fixture", "fixture/child", policy, full=True)
            successor = self.store.rendition("fixture", old["sha256"], policy)
            if fresh["sha256"] == old["sha256"]:
                self.assertIsNone(successor)
                continue
            corrected += 1
            cut, data = self.store.restore("fixture", successor["sha256"], successor["cutId"])
            self.assertEqual((data, successor["bytes"], cut["lines"], cut["head"]), (plain, len(plain), fresh["lines"], capture_store.key(cut["segments"][-1])))
        self.assertEqual(corrected, 8)  # all but the renamed opening alone, which holds no address

    def test_a_successor_needs_the_same_record_boundaries(self):
        def cut(ends, scanner):
            parts, head = [], None
            for i, (start, end) in enumerate(ends):
                parts.append({"sequence": i, "predecessor": head, "sourceStart": start, "sourceEnd": end})
                head = capture_store.key(parts[-1])
            return {"scanner": scanner, "head": head, "segments": parts}
        old, new = cut([(0, 5), (5, 9), (9, 12)], "old"), cut([(0, 5), (5, 8), (8, 12), (12, 20)], "new")
        heads = [part["predecessor"] for part in old["segments"][1:]] + [old["head"]]
        self.assertEqual(CaptureStore._prefix_boundaries(old, new, set(heads)),
                         {("old", heads[0]): (1, True), ("old", heads[1]): (2, False), ("old", heads[2]): (3, False)})

    def test_a_shared_head_cannot_vouch_for_damaged_earlier_cuts(self):
        raw = row({"type": "user", "message": {"role": "user", "content": "first"}})
        changed = self.rules(literals=[("first", "changed", 0, "hostname")])
        for loose in (True, False):
            with self.subTest(loose=loose):
                self.store = CaptureStore(self.source.parent / str(loose))
                first, state, _ = self.capture(raw)
                if loose:
                    self.unpack(first)
                both, _, _ = self.capture(raw * 2)
                self.assertEqual(first["head"], both["segments"][1]["predecessor"])
                path = self.store.stream("fixture/child") / "cuts" / state["cutId"]
                old = capture_store.load(path)
                if loose:
                    old["segments"][0]["sourceStart"] += 1
                    capture_store.save(path, old)
                    self.capture(raw * 2, policy=changed, return_plain=False)
                    self.assertIsNone(self.store.rendition("fixture", first["sha256"], changed))
                    self.assertIsNotNone(self.store.rendition("fixture", both["sha256"], changed))
                else:
                    old["segmentCount"] = True
                    capture_store.save(path, old)
                    with self.assertRaisesRegex(WriterError, "segment count"):
                        self.capture(raw * 2, policy=changed)

    def test_private_channels_are_excluded_before_provider_normalization(self):
        private = "synthetic withheld text"
        for docs in ([{"type": "assistant", "message": {"role": "assistant", "channel": "analysis", "content": private}}],
                     [{"type": "session_meta", "payload": {}}, {"type": "response_item", "payload": {
                         "type": "message", "role": "assistant", "channel": "summary", "content": private}},
                      {"type": "token_usage_record", "payload": {"response_id": "settled"}}],
                     [{"type": "PLANNER_RESPONSE", "source": "MODEL", "step_index": 0,
                       "content": private, "visibility": "private"}]):
            self.assertNotIn(private.encode(), self.capture(b"".join(map(row, docs)))[2])

    def test_hot_journal_recovery_non_mutating_expand_and_corrupt_index_error(self):
        raw = row({"type": "user", "message": {"role": "user", "content": "Committed record"}})
        cut, state, plain = self.capture(raw)
        folder = self.store.stream("fixture/child")
        stored_cut = json.loads((folder / "cuts" / state["cutId"]).read_text())
        self.assertIn("segmentCount", stored_cut)
        with contextlib.closing(capture_index.CaptureIndex(folder, readonly=True)) as index:
            expanded = index.expand(stored_cut)
            self.assertIn("segmentCount", stored_cut)
            self.assertEqual(expanded, cut)
            with self.assertRaisesRegex(WriterError, "missing capture cut descriptor"):
                index.expand(None)
        # Simulate a writer killed mid-batch after spilling dirty pages, leaving a genuine hot rollback journal.
        db_path = folder / "index.sqlite"
        journal_path = folder / "index.sqlite-journal"
        snap_dir = self.source.parent / "hot-journal-snap"
        snap_dir.mkdir()
        conn = sqlite3.connect(db_path, isolation_level=None)
        try:
            conn.execute("PRAGMA cache_size=1")
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("DELETE FROM segments")
            for i in range(20):
                conn.execute("INSERT INTO segments VALUES (?,?)", (f"{i:064x}", bytes([i]) * 8000))
            self.assertTrue(journal_path.exists())
            shutil.copyfile(db_path, snap_dir / "index.sqlite")
            shutil.copyfile(journal_path, snap_dir / "index.sqlite-journal")
            conn.execute("ROLLBACK")
        finally:
            conn.close()
        shutil.copyfile(snap_dir / "index.sqlite", db_path)
        shutil.copyfile(snap_dir / "index.sqlite-journal", journal_path)
        # Confirm a plain mode=ro open would fail on the hot journal, while restore() recovers cleanly.
        with contextlib.closing(sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True)) as ro:
            with self.assertRaises(sqlite3.OperationalError):
                ro.execute("SELECT COUNT(*) FROM segments").fetchone()
        self.assertEqual(self.store.restore("fixture", cut["sha256"], state["cutId"]), (cut, plain))
        self.assertFalse(journal_path.exists())
        # Corrupt SQLite raises WriterError rather than uncaught sqlite3.DatabaseError.
        db_path.write_bytes(b"not a sqlite database")
        with self.assertRaisesRegex(WriterError, "capture index unavailable"):
            self.store.restore("fixture", cut["sha256"], state["cutId"])

    def test_hook_request_skips_spawn_when_locked_drains_late_arrival_and_rotates_log(self):
        authority = mock.Mock(root=self.source.parent, directory=self.store.root)
        authority.directory.mkdir()
        self.source.write_bytes(b"")
        requests = authority.directory / "capture-requests"
        requests.mkdir(mode=0o700)
        pending = requests / capture_store.key("fixture")
        worker_log = requests / "worker.log"
        worker_log.write_bytes(b"x" * (capture_store.WORKER_LOG_LIMIT + 1))
        # While locked, request_capture records pending without spawning another child.
        with pending.with_suffix(".lock").open("ab") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            with mock.patch("run_common.detached") as spawn:
                self.assertIsNone(capture_store.request_capture(authority, "fixture", self.source))
                spawn.assert_not_called()
            self.assertTrue(pending.exists())
        # Unlocked: oversized worker.log rotates before spawning.
        with mock.patch("run_common.detached") as spawn:
            capture_store.request_capture(authority, "fixture", self.source)
            spawn.assert_called_once()
        self.assertTrue(worker_log.with_suffix(".log.1").is_file())
        self.assertFalse(worker_log.exists())
        # Late arrival during capture_pending is drained by the active worker without a second spawn.
        calls = []
        def fake_worker(services, auth, sid, register=False):
            calls.append(sid)
            if len(calls) == 1:
                capture_store.save(pending, {"session": sid, "requested": 2})
            return {"call": len(calls)}
        with mock.patch.object(capture_store, "capture_session", side_effect=fake_worker):
            self.assertEqual(capture_store.capture_pending(None, authority, "fixture"), {"call": 2})
        self.assertEqual(len(calls), 2)
        # Missing source clears .claimed instead of wedging future workers.
        capture_store.save(pending, {"session": "fixture", "requested": 3})
        with mock.patch.object(
            capture_store, "capture_session", side_effect=WriterError("capture source is unavailable for fixture")
        ):
            out = capture_store.capture_pending(None, authority, "fixture")
        self.assertEqual(out["state"], "unavailable")
        self.assertFalse(pending.with_suffix(".claimed").exists())

    def test_unchanged_source_fast_path_skips_reparse_and_return_plain_false(self):
        raw = row({"type": "user", "message": {"role": "user", "content": "Unchanged"}})
        cut, _, plain = self.capture(raw)
        with mock.patch.object(trace_cut, "complete", side_effect=AssertionError("reparsed unchanged source")):
            fast_cut, fast_state, fast_plain = self.capture(raw)
            self.assertEqual((fast_cut, fast_plain, fast_state["recordsRedacted"]), (cut, plain, 0))
            quiet_cut, quiet_state, quiet_plain = self.capture(raw, return_plain=False)
            self.assertEqual((quiet_cut, quiet_plain, quiet_state["recordsRedacted"]), (cut, b"", 0))

    def test_traces_readme_shares_one_reader_and_render_sessions_skips_withdrawn_log(self):
        traces = self.source.parent / "traces"
        policy = self.policy
        entries = [{"type": "user", "timestamp": "2026-01-01T00:00:00Z",
                    "message": {"role": "user", "content": "Visible"}}]
        payload = row(entries[0])
        sha = hashlib.sha256(payload).hexdigest()
        size = len(gzip.compress(payload))
        log = {"sha256": sha, "bytes": len(payload), "lines": 1, "gzip_bytes": None, "cutId": "a" * 64}
        withdrawn_log = {**log, "withdrawn": "policy retraction"}
        base_manifest = {
            **sync.summarize(entries, "/fixture"), "workspace": "/fixture",
            "schema": sync.SCHEMA, "status": "open", "log": log, "logs": {sha: log},
            "commits": [{"log_sha256": sha, "change_id": "change", "summary": "Fixture"}],
        }
        manifests = {
            "one": {**base_manifest, "session_id": "one"},
            "two": {**base_manifest, "session_id": "two"},
            "gone": {**base_manifest, "session_id": "gone", "log": withdrawn_log, "logs": {sha: withdrawn_log}},
        }
        reader = mock.Mock()
        reader.gzip_size.return_value = size
        reader.blocked.return_value = False
        reader.withheld.side_effect = lambda sid, sha, logs: logs[sha].get("withdrawn")
        reader.read.return_value = (payload, size)
        reader_factory = mock.Mock(return_value=reader)
        outputs = {}
        template = self.source.parent / "traces-readme.md"
        template.write_text("$glance\n")
        services = sync.services()
        services = replace(
            services,
            repo=replace(services.repo, repo_web_url=lambda: None),
            traces=replace(
                services.traces,
                all_manifests=lambda: manifests,
                trace_reader=reader_factory,
                session_dir=lambda sid: traces / sid,
                SESSION_NOTES=traces,
                TRACES_README_TEMPLATE=template,
                promotion_watermark=lambda: [],
                write_index=mock.Mock(),
            ),
            state=replace(services.state, Redactor=lambda: policy, write_if_changed=outputs.__setitem__),
        )
        trace_publisher.render_traces_readme(services, manifests)
        reader_factory.assert_called_once()
        reader_factory.reset_mock()
        trace_publisher.render_sessions(services, {"one", "gone"})
        reader.read.assert_called_once_with("one", sha, {sha: {**log, "gzip_bytes": size}}, "metrics rendering")
        self.assertIn(traces / "one/metrics.json", outputs)
        self.assertNotIn(traces / "gone/metrics.json", outputs)
        # A render of everything goes past it as well, and its page stays as it was.
        outputs.clear()
        states = mock.Mock(entries={})
        trace_publisher.refresh_metrics(services, set(), policy, states, complete=True)
        self.assertEqual(sorted(path.parent.name for path in outputs), ["one", "two"])
        del manifests["one"], manifests["two"]
        self.assertEqual(trace_publisher.render_elsewhere(services, set(), policy, states, complete=True), 0)
        self.assertEqual(
            writer_projections.metric_sessions(["llm-dlc/traces/one/runs/loop.md"]), ["one"]
        )
        self.assertIsNone(writer_projections.metric_sessions(["llm-dlc/standing-sessions.json"]))

    # guards: esc-9a21b425e7da4723a22e69b3c586592e
    def test_full_render_rechecks_before_writing_or_caching(self):
        parent, child = "a" * 64, "b" * 64
        log = {"sha256": parent, "gzip_bytes": 1}
        m = {**sync.summarize([], "/fixture"), "schema": sync.SCHEMA, "workspace": "/fixture", "status": "open",
             "log": log, "logs": {parent: log, child: {}}, "subagents": [
                 {"agent": "helper", "log": {"sha256": child}, "stats": {"turns": 0, "tool_calls": 0}}]}
        for render, name, key in ((trace_publisher.refresh_metrics, "metrics.json", "metrics:one"),
                                  (trace_publisher.render_elsewhere, "summary.md", "summary:one")):
            path = self.source.parent / "one" / name
            path.parent.mkdir(exist_ok=True)
            for close in (parent, child, None):
                path.write_text("earlier page")
                def save(target, text):
                    self.assertEqual(target, path)
                    return path.write_text(text) > 0

                write = mock.Mock(side_effect=save)
                closed = set()
                reader = mock.Mock()
                reader.withheld.side_effect = lambda sid, sha, logs: "closed" if sha in closed else None
                reader.read.return_value = (b"", 1)
                template = mock.Mock()

                def preparing(text):
                    if close:
                        closed.add(close)
                    return text

                template.read_text.side_effect = lambda: preparing("$subagents")
                services = sync.services()
                traces = replace(services.traces, all_manifests=lambda: {"one": m}, trace_reader=lambda bound: reader,
                                 session_dir=lambda sid: self.source.parent / sid, SESSION_NOTES=self.source.parent,
                                 SUMMARY_TEMPLATE=template, load_log=lambda *_: None, log_entries=lambda _: [],
                                 session_metrics=lambda sid, page, *_: preparing(page["logs"][child].get("withdrawn", "open")))
                services = replace(services, traces=traces, repo=replace(services.repo, repo_web_url=lambda: None),
                                   state=replace(services.state, write_if_changed=write))
                cache = mock.Mock(entries={key: "earlier key"})
                with self.subTest(page=render.__name__, close=close):
                    changed = render(services, set(), self.policy, cache, complete=True)
                    self.assertEqual(closed, {close} if close else set())
                    if close == parent:
                        write.assert_not_called()
                        self.assertEqual((changed, path.read_text(), cache.entries), (0, "earlier page", {key: "earlier key"}))
                    else:
                        write.assert_called_once()
                        self.assertEqual(changed, 1)
                        self.assertNotEqual(cache.entries[key], "earlier key")
                        text = path.read_text()
                        self.assertNotEqual(text, "earlier page")
                        self.assertEqual("closed" in text or "log withdrawn" in text, close == child)
                    self.assertEqual(m["logs"][child], {})

    def test_a_page_goes_without_a_log_that_nobody_may_read_any_more_but_stops_for_a_missing_one(self):
        from test_metrics import at, prompt, reply, usage
        logs, data = {}, {}
        def log(*entries, **sizes):
            text = b"".join(map(row, entries))
            sha = hashlib.sha256(text).hexdigest()
            data[sha] = text
            logs[sha] = {"bytes": len(text), "lines": len(entries), "gzip_bytes": 9, "cutId": "a" * 64, **sizes}
            return sha

        turns = [turn for n in range(3) for turn in (prompt(at(n), f"turn {n}"), reply(at(n, 1), f"m{n}", usage(output=2 ** n)))]
        agent = lambda name, output: {"agent": name, "stats": {"usage": usage(output=output)},
                                      "log": {"sha256": log(prompt(at(0), name), reply(at(0, 2), name, usage(output=output)))}}
        for how in ("manifest", "publication", "archive"):
            for sizes in ({}, {"gzip_bytes": None}, {"gzip_bytes": None, "lines": None, "bytes": None}):
                logs.clear()
                data.clear()
                first, second, folded = log(*turns[:2], **sizes), log(*turns[:4]), log(prompt(at(0), "folded"), **sizes)
                manifest = {"session_id": "one", "log": {"sha256": log(*turns)}, "subagents": [agent("gone", 100), agent("here", 1000)],
                            "stats": {"usage": usage(fresh=3, output=1 + 2 + 4)}, "commits": [{"change_id": "c1", "summary": "First", "log_sha256": first},
                                        {"change_id": "c2", "summary": "Second", "log_sha256": second, "also_log_sha256": [folded]}], "logs": logs}
                shut = {first, folded, manifest["subagents"][0]["log"]["sha256"]}
                if how == "manifest":
                    logs.update({sha: {**logs[sha], "withdrawn": "a leak"} for sha in shut})
                traces = replace(sync.services().traces, withdrawn_logs=lambda: {("one", sha) for sha in shut if how == "publication"},
                                 PRICING=self.source.parent / "pricing.json")
                traces.PRICING.write_text(json.dumps({"as_of": "2000-01-01", "models": {}}))
                class Reader(sync.TraceReader):
                    def read(self, sid, sha, logs, operation):
                        if self.blocked(sid, sha, logs) or sha not in data:
                            raise sync.TraceInputError(f"{sid}: {operation} cannot read {sha}")
                        return data[sha], 9

                    def resolve(self, sid, sha, logs, operation, **_):
                        raise AssertionError("only its size was missing")
                services = replace(sync.services(), traces=replace(traces, trace_reader=lambda bound: reader, session_metrics=lambda *given:
                                                                   trace_publisher.session_metrics(services, *given)))
                reader = Reader(bound=services)
                reader.closures = mock.Mock(closed=lambda sha, refresh: how == "archive" and sha in shut)
                before = json.dumps(manifest)
                render = lambda: trace_publisher.whole_metrics(services, "one", manifest, turns, self.policy)
                with self.subTest(how=how, sizes=sizes):
                    page = render()
                    self.assertEqual([(c["log_lines"], c["output_tokens"]) for c in page["commits"]], [(None, 0), (4, 1 + 2 + 1000)])
                    self.assertEqual((page["after_last_commit"]["output_tokens"], page["totals"]["subagents"]), (4, 1))
                    self.assertEqual(page["source"]["withheld_subagents"], ["gone"])
                    self.assertEqual(json.dumps(manifest), before, "the manifest says what was sealed")
                    page = trace_publisher.metrics.bounded(page)
                    def problems(named=("gone",), output=1 + 2 + 4 + 1000, calls=4, reader=reader, *, current=None, rendered=True):
                        said = {**page, "source": {**page["source"], "withheld_subagents": list(named) if isinstance(named, tuple) else named},
                                "totals": {**page["totals"], "output_tokens": output, "input_tokens": calls}}
                        view = mock.Mock(read=lambda path: trace_publisher.metrics.dumps(said).encode())
                        return len(trace_publisher.metrics_problems(services, "one", manifest, current, self.policy,
                                                                    view=view, reader=reader, rendered=rendered)[0])
                    reader.gzip_size = lambda sid, sha, logs: None if reader.withheld(sid, sha, logs) else 9
                    self.assertEqual(problems(), 0)
                    # The names and the totals can be wrong in a way that fits together. A page may not excuse itself.
                    for named, output, calls in ((("gone", "here"), 7, 3), ((), 1107, 5), (("gone", "nobody"), 1007, 4), (("gone", "gone"), 1007, 4),
                                                 ("gone", 1007, 4), (None, 1007, 4), (("here",), 107, 4)):
                        self.assertTrue(problems(named, output, calls), named)
                    # A withdrawal changes the page of a session whose logs are all as they were, so a cached answer no longer holds.
                    if how != "manifest":
                        checks, found, open_ = mock.Mock(get=(kept := {}).get, put=kept.__setitem__), [], [lambda *_: None, reader.withheld]
                        for withheld in open_:
                            with mock.patch.object(reader, "withheld", withheld):
                                found.append(trace_publisher.metrics_problems(
                                    services, "one", manifest, b"".join(map(row, turns)), self.policy, checks, ["the same logs"], reader=reader,
                                    view=mock.Mock(read=lambda path: trace_publisher.metrics.dumps(page).encode()))[0])
                        self.assertEqual((bool(found[0]), found[1]), (True, []))
                    # A fresh clone knows what the manifest says, and no more.
                    self.assertEqual(problems(reader=None), 0)
                    self.assertEqual(bool(problems((), 1107, 5, reader=None)), how == "manifest")
                    self.assertEqual(problems(None, rendered=False), 0)
                    # The current log was closed after a page was rendered. A child may have closed or reopened since.
                    with mock.patch.dict(logs[manifest["log"]["sha256"]], withdrawn="closed"):
                        self.assertEqual(problems((), 1107, 5, current=mock.Mock(side_effect=AssertionError("closed log read"))), 0)
                        self.assertEqual(problems(("gone", "here"), 7, 3), 0)
                        self.assertTrue(problems(("nobody",), 1107, 5))
                        self.assertTrue(problems(("gone", "here"), 8, 3))
                    del data[manifest["subagents"][1]["log"]["sha256"]]
                    with self.assertRaisesRegex(sync.TraceInputError, "subagent metrics cannot read"):
                        render()

    def test_a_session_s_own_sync_goes_without_a_closed_log_too(self):
        page = self.source.parent / "page.md"
        page.write_text("as it was")
        for shut, render, wanted in ((set(), True, 2), ({"child"}, True, 2), ({"current"}, True, 0), ({"child"}, False, 0)):
            manifest = {"log": {"sha256": "current"}, "logs": {"current": {}, "child": {}}, "workspace": "/fixture",
                        "subagents": [{"agent": "kid", "log": {"sha256": "child"}}]}
            reader = mock.Mock(withheld=mock.Mock(side_effect=lambda sid, sha, logs: "closed to readers" if sha in shut else None))
            services = replace(sync.services(), traces=replace(sync.services().traces, trace_reader=lambda bound: reader))
            with self.subTest(shut=shut, render=render), mock.patch.multiple(
                    sync, services=lambda: services, load_manifest=mock.Mock(return_value={}), sid_of=mock.Mock(return_value="one"),
                    sync_session=mock.Mock(return_value=("one", manifest, [], [])), has_jj=mock.Mock(return_value=False), finalize_logs=mock.DEFAULT,
                    seal_logs=mock.DEFAULT, summary_path=lambda sid: page, metrics_path=lambda sid: page, write_if_changed=mock.DEFAULT,
                    render_summary=mock.DEFAULT, session_metrics=mock.DEFAULT) as made:
                self.assertIs(sync.process(self.source, self.policy, "open", False, False, render=render), manifest)
                pages = [call.args[1] for name in ("render_summary", "session_metrics") for call in made[name].call_args_list]
                self.assertEqual(len(pages), wanted)
                self.assertTrue(all(bool(p["logs"]["child"].get("withdrawn")) == ("child" in shut) for p in pages))
                self.assertEqual((reader.withheld.called, manifest["logs"]), (render, {"current": {}, "child": {}}))

    def test_maintenance_skips_idle_drains_private_transfer_and_metrics_waits_for_unassembled_cut(self):
        with Ledger(self.source.parent / "maint.sqlite") as ledger:
            authority = mock.Mock()
            authority.effect_lock.return_value = contextlib.nullcontext()
            authority.ledger.return_value = contextlib.nullcontext(ledger)
            authority.mode.return_value = {"mode": "active"}
            authority.ancestor.return_value = True
            with mock.patch.object(writer_effects, "consume") as consume:
                self.assertEqual(writer_effects.maintenance(None, authority), [])
                consume.assert_not_called()
            with ledger.transaction():
                for idx, sha in enumerate(("1" * 64, "2" * 64), 1):
                    ledger.fact(
                        "repo",
                        "CommitLanded",
                        "line",
                        f"c{idx}",
                        {
                            "after": f"rev{idx}",
                            "evidence": {"bindings": [{"session": f"s{idx}", "sha256": sha, "cutId": "c" * 64}]},
                        },
                        ["private-transfer"],
                    )
                ledger.fact("repo", "ProjectionRequested", "metrics", "c2", {"revision": "rev2", "handler": "metrics"}, ["metrics"])
            # Metrics waits while private-transfer has not yet sealed the cut into archive.
            reader = mock.Mock()
            reader.gzip_size.return_value = None
            services = replace(sync.services(), traces=replace(sync.services().traces, trace_reader=lambda **kw: reader))
            self.assertEqual(
                writer_projections._awaiting_private_transfer(services, authority, ledger, "rev2", ["s2"]),
                "s2 " + "2" * 12,
            )
            reader.gzip_size.return_value = 123
            self.assertIsNone(
                writer_projections._awaiting_private_transfer(services, authority, ledger, "rev2", ["s2"])
            )
            # maintenance() drains both pending private-transfer items before calling metrics.
            order = []
            def fake_consume(_svc, _auth, name, limit):
                order.append((name, limit))
                if name == "private-transfer":
                    return writer_effects.work(_auth, name, lambda _: {"verified": 1}, limit=limit)
                return [{"consumer": name, "state": "done"}]
                return [{"consumer": name, "state": "done"}]
            with mock.patch.object(writer_effects, "consume", side_effect=fake_consume):
                receipts = writer_effects.maintenance(services, authority)
            self.assertEqual(
                [name for name, _ in order],
                ["private-transfer", "metrics"],
            )
            self.assertEqual([r["consumer"] for r in receipts], ["private-transfer", "private-transfer", "metrics"])

    def test_scratch_ignores_relative_tmpdir(self):
        with mock.patch.dict(os.environ, {"TMPDIR": "relative-tmp", "XDG_CACHE_HOME": str(self.source.parent)}):
            with places.scratch("check-") as folder:
                self.assertEqual(Path(folder).parent, self.source.parent / "in-the-loop/writer-tmp")

    def test_finding_outputs_handles_missing_page_and_skips_symlinks(self):
        from factory.landing import finding_numbers
        from factory.landing import writer_outputs

        # A page that a commit has no use for is done. After a failed read nobody knows that.
        for outputs in (writer_projections.finding_outputs, writer_projections.script_outputs, writer_projections.test_costs_outputs):
            with self.subTest(outputs=outputs.__name__):
                missing_auth = mock.Mock()
                missing_auth.command.return_value = mock.Mock(returncode=128, stdout=b"", stderr=b"cannot read tree")
                missing_auth.call.return_value = b""
                self.assertIsNone(outputs(missing_auth, "rev1", self.source.parent))
                missing_auth.call.side_effect = WriterError("cannot read tree")
                with self.assertRaisesRegex(WriterError, "cannot read tree"):
                    outputs(missing_auth, "rev1", self.source.parent)

        auth = mock.Mock()
        auth.command.return_value = mock.Mock(returncode=0, stdout=b"rev1:link.md\x00rev1:doc.md\x00")  # git grep
        auth.call.return_value = (
            b"120000 blob " + b"a" * 40 + b"\tlink.md\x00"
            b"100644 blob " + b"b" * 40 + b"\tdoc.md\x00"
            b"100644 blob " + b"c" * 40 + b"\tverification/findings.md\x00"
        )
        folder = self.source.parent / "findings-out"
        folder.mkdir()
        with (
            mock.patch.object(writer_outputs, "materialize") as materialize,
            mock.patch.object(finding_numbers, "number", return_value={"files": [], "numbered": {}}) as number,
        ):
            self.assertEqual(writer_projections.finding_outputs(auth, "rev1", folder), {})
        materialize.assert_called_once_with(
            auth, "rev1", ["doc.md", "verification/findings.md", finding_numbers.MAP], folder
        )
        number.assert_called_once_with(folder, citations=["doc.md", "verification/findings.md"])


if __name__ == "__main__":
    unittest.main()
