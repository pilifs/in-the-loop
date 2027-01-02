"""No production inputs. Exercise the transport, writer and projection on one small synthetic case."""
import contextlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_viewer_export_integration import _setup_fixture_repo, _admit_commit, _commit
from viewer_export import activity, disclosure, live, readers, wire, LiveStore, Outbox, RecordsEngine, RecordsStore
import publication_guard

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402
from build.checks.own_git import setUpModule  # noqa: E402, F401

AT = "2026-12-15T11:22:45.123Z"
MARKER = "synthetic-tulip-37504"


class GuardedActivity(unittest.TestCase):
    @cost("tool")
    def test_enrolled_and_disabled_pre_transport_and_expired_fallback(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
            fake = Path(".git/itl-writer-v1/disclosure")
            fake.mkdir(parents=True)
            packet = dict(entry=MARKER, phase="domain", session=MARKER, run=MARKER, kind="reply", text=MARKER)
            with patch.object(wire, "utc_now_ms", return_value=AT):
                for mode in ("disabled", "enrolled"):
                    spool = Path(mode)
                    with patch.dict(os.environ, {"ITL_VIEWER_LIVE_TEXT": mode}):
                        self.assertTrue(live.send_live_event_nonblocking(packet, spool_path=spool))
                    raw = spool.read_bytes()
                    self.assertNotIn(MARKER.encode(), raw)
                    self.assertEqual(raw, activity.packet(packet))
                    self.assertEqual(list(activity.fresh_phases([json.loads(raw)], AT, 180)), ["running"])
                    self.assertFalse(list(activity.fresh_phases(
                        [json.loads(raw)], "2026-12-15T11:26:01.000Z", 180)))
                with live.socket.socket(live.socket.AF_UNIX, live.socket.SOCK_DGRAM) as sock:
                    sock.bind("mirror.sock")
                    sock.settimeout(1)
                    with patch.dict(os.environ, {"ITL_VIEWER_LIVE_SOCKET": "mirror.sock",
                                                 "ITL_VIEWER_LIVE_ENTRY": MARKER,
                                                 "ITL_VIEWER_LIVE_TEXT": "enrolled"}):
                        relay = live.LoopMirror()
                        try:
                            relay.accept(dict(type="assistant", message={"content": [dict(type="text", text=MARKER)]}))
                            self.assertEqual(sock.recv(512), activity.packet(packet))
                        finally:
                            relay.close()


class ProtectedRecords(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.a, self.pin, self.state, self.originals = _setup_fixture_repo(root)
        self.repo = root / "repo"
        self.assertEqual(subprocess.check_output(
            ["git", "-C", self.repo, "rev-parse", "refs/itl/writer/v1/line"], text=True).strip(), self.pin)
        self.output = root / "viewer"
        self.guard = self.enterContext(publication_guard.rehearsal(self.a, self.pin))
        self.epoch = wire.new_epoch()
        self.ob = Outbox(self.output / "outbox", self.epoch, repo_root=self.repo)

    def inspect(self):
        return b"".join(p.read_bytes() for p in (self.ob.root / "ready").rglob("*") if p.is_file())

    def decide(self, action):
        with patch("factory.base.person.at_terminal", return_value=True):
            self.guard.decide(self.unit, action, generation=self.guard.view()["generation"],
                              reason="synthetic fixture")

    @contextlib.contextmanager
    def engine(self):
        with RecordsStore(self.output / "state", "dev", self.epoch, repo_root=self.repo) as rs:
            yield RecordsEngine(repo_root=self.repo, records_store=rs, outbox=self.ob,
                                traces_state_root=self.state, originals_home=self.originals,
                                finding_assessments=True)

    @cost("tool")
    def test_active_and_paused_epochs_pool_every_identity_and_refuse_non_neutral_replay(self):
        path = self.repo / disclosure.QUEUE
        queue = json.loads(path.read_bytes())
        queue["entries"][0].update(state="domain", name=MARKER, runs={"domain": MARKER})
        queue["families"]["active"] = queue["landings"]["run"] = MARKER
        path.write_text(json.dumps(queue))
        with LiveStore(self.output / "state", "dev", self.epoch, repo_root=self.repo) as ls:
            publisher = live.LivePublisher(repo_root=self.repo, watcher_root=self.repo, live_store=ls,
                                           outbox=self.ob, text_mode="enrolled")
            event = dict(kind="reply", text=MARKER, session=MARKER, run=MARKER)
            for i, phase in enumerate(("domain", "review"), 1):
                if i == 2:
                    self.guard.pause()
                    queue["entries"][0].update(state=phase, runs={phase: MARKER + "-review"})
                    path.write_text(json.dumps(queue))
                cycle = publisher.run_once(now=AT, source_sha=self.pin, extra_events=[event], recent_jobs=[MARKER])
                self.assertEqual((cycle.seq_from, cycle.seq_to), (i, i))
                batch = ls.get_batch(cycle.batch_id)
                self.assertIsNone(batch.source_sha)
                row = json.loads(batch.segments[0].content)
                self.assertEqual(row["data"], activity.state(AT, [phase]))
                self.assertNotIn(MARKER.encode(), self.inspect())
                self.assertEqual(publisher.run_once(now=AT).status, "noop")
            self.assertIsNone(publisher.ingest_raw_event(event))
            # The old, unpooled format is valid v2, but cannot be recovered into a protected lane.
            legacy = dict(activity.state(AT, []), recentJobs=[MARKER])
            attempt = ls.commit_live_items(items=[wire.BatchItem(type="live-state", key="live", at=AT, data=legacy)],
                                           source_sha=self.pin, source_at=AT)
            with self.assertRaises(wire.OutboxConflictError):
                self.ob.materialize_batch(attempt)
            wrong_ob = Outbox(self.output / "wrong-outbox", self.epoch, repo_root=self.output / "other-repo")
            wrong_pub = live.LivePublisher(repo_root=self.repo, watcher_root=self.repo, live_store=ls, outbox=wrong_ob)
            with self.assertRaises(wire.OutboxConflictError):
                wrong_pub.run_once(now=AT)
            self.assertFalse(wrong_ob.root.exists(), "a refused outbox must not recover even a prepared batch")
            self.assertEqual(ls.get_batch(attempt.batch_id).state, "prepared")
            self.assertNotIn(MARKER.encode(), self.inspect())

    @cost("tool")
    def test_same_pin_disclosure_crash_hold_withdrawal_and_clean_seed(self):
        self.output.mkdir()
        (self.output / "epoch").write_text(self.epoch)
        first = disclosure.rehearsal(self.output, self.repo)
        path = next((self.repo / "verification/projects").rglob("review.json"))
        review = json.loads(path.read_text())
        review["summary"] = MARKER
        path.write_text(json.dumps(review))
        private = _commit(self.repo, "private evidence")
        _admit_commit(self.a, self.pin, private, "demo")
        with self.assertRaises(wire.AuthorityPausedError):
            readers.read_pinned_bundle(readers.SourceInputs(self.repo, private))
        # Keep sub-millisecond precision even when the producer clock is ahead.
        occurred = "2099-12-15T13:22:45.123456+02:00"
        self.unit = self.guard.register(
            "demo", producer="writer_reviews", pin=private, contributors=["case"],
            inputs={"review": wire.sha256_hex(path.read_bytes())}, answers={"case": "clear"},
            outputs={str(path.relative_to(self.repo)): path.read_bytes()}, occurred_at=occurred)
        self.guard.project()
        with self.engine() as engine:
            start = engine.store.next_seq()
            with self.assertRaises(wire.SeedError):
                engine.init_from_seed(Path(first["snapshot"]))
            with self.assertRaises(ValueError):
                engine.run_once(before_rename_hook=lambda _: self.decide("hold"))
        self.assertNotIn(MARKER.encode(), self.inspect())
        self.guard.project()
        with self.engine() as engine:
            self.assertEqual(engine.run_once().status, "noop")
            self.assertEqual(engine.store.next_seq(), start)
        self.decide("release")
        self.guard.project()
        with self.engine() as engine:
            def crash(_):
                raise InterruptedError
            with self.assertRaises(InterruptedError):
                engine.run_once(after_rename_hook=crash)
        with self.engine() as engine:
            retried = engine.run_once()
            self.assertEqual((retried.status, len(retried.recovered_batches)), ("noop", 1))
            batch = engine.store.get_batch(retried.recovered_batches[0])
            self.assertEqual((batch.source_sha, batch.seq_from), (self.pin, start))
            rows = [json.loads(line) for seg in batch.segments for line in seg.content.splitlines()]
            public = next(r["data"] for r in rows if r["type"] == "change")
            self.assertEqual(public["publication"]["occurredAt"], occurred)
            self.assertLessEqual(
                wire.parse_iso_datetime(public["publication"]["occurredAt"]),
                wire.parse_iso_datetime(public["publication"]["publishedAt"]),
            )
            self.assertEqual(wire.validator().check_element("change", public, forbid_dev_only=True), [])
            self.assertFalse(public["publication"]["gitAvailable"])
            self.assertIn(MARKER.encode(), self.inspect())
            self.assertNotIn(private.encode(), self.inspect())
            with self.assertRaises(wire.OutboxConflictError):
                self.ob.materialize_batch(batch)  # direct path cannot bypass the signed release
            # An uncheckpointed projection may disappear before a withdrawal is exported.
            stored = engine.store.get_meta_json("release")
            with engine.store.transaction() as db:
                engine.store._set_meta_json(db, "release", dict(stored, commit="0" * 40))
        self.decide("withdraw")
        self.guard.project()
        final = disclosure.rehearsal(self.output, self.repo, phase=None)
        self.assertEqual(final["records"]["status"], "emitted")
        self.assertNotIn(MARKER.encode(), (Path(final["snapshot"]) / "rows.ndjson").read_bytes())


if __name__ == "__main__":
    unittest.main()
