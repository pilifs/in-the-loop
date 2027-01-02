"""Small migration and cut-boundary regressions, including the real exporter on a toy writer."""
from dataclasses import replace
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from factory.landing import commit_writer
from factory.older import sync
from test_checkpoint import Sandbox
from test_viewer_snapshot_runtime import landing
from viewer_export import Outbox, RecordsEngine, RecordsStore, readers, wire
from viewer_snapshot import snapshot_cut as capture
from viewer_snapshot import files
from viewer_snapshot import snapshot_inventory as inventory
from viewer_snapshot import seed_migration as migration
from viewer_snapshot import traces

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Snapshot(unittest.TestCase):
    # guards: esc-464317a81676421da1dff2f5dd08fc89
    def test_resume_tracks_the_implementation_behind_a_forward(self):
        root = Path(__file__).resolve().parents[2]
        read = Path.read_bytes
        original = inventory.readers_digest()
        for name in ("build/libs/brief_paths.py", "build/libs/layout.py", "planning/briefs/brief_artifacts.py",
                     "build/publication/viewer/viewer_export/readers.py", "build/publication/viewer/viewer_snapshot/snapshot_cut.py"):
            target = root / name

            def edited(path):
                return read(path) + (b"\n# changed reader\n" if path.resolve() == target else b"")

            with self.subTest(reader=name), patch.object(Path, "read_bytes", edited):
                self.assertNotEqual(inventory.readers_digest(), original)
        self.assertEqual(inventory.readers_digest(), original)
        with tempfile.TemporaryDirectory() as tmp:
            checkout = Path(tmp)
            tools = checkout / "llm-dlc/tools"
            tools.mkdir(parents=True)
            source = tools / "trace_publication.py"
            source.write_bytes(b"version one")
            self.assertEqual(inventory._reader_bytes(tools, source), b"version one")
            moved = "build/publication/archive/trace_publication.py"
            source.write_text(f'"""Moved to {moved}. This file keeps the old name working."""\n')
            with self.assertRaises(FileNotFoundError):
                inventory._reader_bytes(tools, source)
            (checkout / moved).parent.mkdir(parents=True)
            (checkout / moved).write_bytes(b"version two")
            self.assertEqual(inventory._reader_bytes(tools, source), b"version two")

    def test_a_reader_is_found_at_each_place_and_one_that_is_gone_is_still_asked_for(self):
        with tempfile.TemporaryDirectory() as tmp:
            tools = Path(tmp) / "llm-dlc/tools"
            tools.mkdir(parents=True)
            old, new = (tools / "../.." / path for path in ("factory/briefs/cases.json", "build/orchestration/queue/cases.json"))
            self.assertEqual(inventory._places(tools, old), [old])    # reading it then fails
            for path, found in ((old, [old]), (new, [old, new])):
                path.parent.mkdir(parents=True)
                path.touch()
                self.assertEqual(inventory._places(tools, old), found)
            old.unlink()    # a data file leaves no old name behind
            self.assertEqual(inventory._places(tools, old), [new])

    def test_interrupted_stage_resume_and_captured_input_change(self):
        with tempfile.TemporaryDirectory() as td, files.private(Path(td) / "run") as root:
            folder = root / "capture"
            inputs = {"rev": "a"}

            def write(tmp):
                files.put(tmp / "data", b"abc")

            def interrupt(tmp):
                write(tmp)
                raise InterruptedError

            with self.assertRaises(InterruptedError):
                files.stage(folder, inputs, interrupt)
            self.assertFalse(folder.exists())
            receipt = files.stage(folder, inputs, write)
            self.assertEqual(files.stage(folder, inputs, interrupt), receipt)
            with self.assertRaisesRegex(ValueError, "inputs changed"):
                files.stage(folder, {"rev": "b"}, write)
            (folder / "data").write_bytes(b"xyz")
            with self.assertRaisesRegex(ValueError, "digest"):
                files.checked(folder)

    def test_sources_never_default_to_a_working_tree_or_empty_host(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)
            with self.assertRaisesRegex(ValueError, "configured"):
                capture.roots(path, path)
            (path / ".git").mkdir()
            with self.assertRaises(ValueError), files.private(path / "cut"):
                self.fail("accepted private output inside checkout")

    def test_migration_splits_merges_preserves_unknown_and_requires_backfill(self):
        kind = "commit-day"

        def day(n, value=1):
            key = f"2026-01-{n:02d}"
            return dict(type=kind, key=key, data=dict(date=key, commits=value, traced=0))

        old, new = [day(1), day(2), day(3)], [day(4, 2), day(5)]
        aliases = [dict(type=kind, old=day(i)["key"], new=[day(j)["key"] for j in js], reason="UTC")
                   for i, js in [(1, [4, 5]), (2, [4])]]
        refs = {kind: {r["key"]: ["source"] for r in new}}
        mapping = migration.plan(old, new, {kind: "partial"}, refs, aliases)
        self.assertEqual(mapping["exclusions"][0]["disposition"], "withheld")
        self.assertEqual(list(migration.upgrade(old, mapping)), new)
        mapping["changes"][0]["backfill"].pop("commits")
        with self.assertRaisesRegex(ValueError, "backfill"):
            list(migration.upgrade(old, mapping))
        with self.assertRaises(wire.CollisionError):
            migration.plan(old, new + new, {kind: "complete"}, refs)

    def test_historical_roots_missing_metrics_and_contradictory_copies(self):
        import test_viewer_snapshot_runtime as fixtures
        tree = fixtures.Tree("a" * 40)
        tree.repo_root = Path(".")
        tree._git_bytes = lambda *args: b""
        tree["changes/traces/person/manifest.json"] = b'{"session_id":"person"}'
        with tempfile.TemporaryDirectory() as td:
            audit = inventory.Audit()
            traces.collect(tree, audit, Path(td), {})
            self.assertEqual(audit.details["traces"]["missing"], {"person": "metrics"})
            self.assertEqual(audit.coverage["usage-day"], "partial")
            tree["traces/person/manifest.json"] = b'{"title":"different"}'
            with self.assertRaises(wire.CollisionError):
                traces.collect(tree, inventory.Audit(), Path(td), {})


class Handoff(Sandbox):
    @cost("tool")
    def test_frozen_cut_resumes_once_after_completion_and_refuses_late_withdrawal(self):
        base = Path(self.tmp.name)
        state, originals = base / "state", base / "originals"
        originals.mkdir(exist_ok=True)
        digest = "a" * 64
        url = sync.log_url("one", digest)
        manifest = dict(schema="llm-trace-manifest/v1", redaction_policy=11, log=dict(sha256=digest),
                        logs={digest: dict(url=url)}, session_id="one")
        sha = self.commit("Tiny source", {
            "llm-dlc/traces/one/manifest.json": json.dumps(manifest),
            "llm-dlc/traces/one/metrics.json": json.dumps(dict(schema="llm-trace-metrics/v2",
                session_id="one", source=dict(log_sha256=digest, redaction_policy=11), totals={}, by_day=[])),
            "llm-dlc/loops/brief-kinds.json": '{"kinds":{}}',
            "examples/index.json": '{"examples":[]}',
        })
        git = readers.GitPinned(self.root, sha)
        authority = commit_writer.Authority(self.root)
        authority.initialize(sha, "fixture")
        receipt = dict(schema="itl-checkpoint/v1", before=None, after=sha, remote="origin", bookmark="develop")
        raw = wire.canonical_bytes(receipt)
        files.put(state / "checkpoints" / f"{sha}.json", raw)
        with authority.ledger() as ledger:
            authority.reconcile(ledger)
            ledger.fact("fixture", "DevelopCheckpointPublished", "remote/origin/develop", "synthetic",
                        dict(before=None, after=sha, receiptSha256=wire.sha256_hex(raw)))
        watcher = self.root / "llm-dlc/loop-summaries"
        files.put(watcher / "queue.json", {"entries": []})
        history = watcher / "single-tiny/landings.jsonl"
        initial = landing("a", "2026-12-09T10:01:00Z", "landed")
        completion = landing("b", "2026-12-09T10:02:00Z", "landed")
        files.put(history, initial + completion[:5])
        out, epoch = base / "private", wire.new_epoch()
        out.mkdir(mode=0o700)

        def observations():
            with authority.ledger() as ledger:
                return ledger.last_event(), ledger.status(), ledger.cursor(), history.read_bytes()

        original = observations()
        # Replacing the queue between sampling and journal reconciliation invalidates the cut.
        read = capture.stable
        observations_of_queue = 0

        def moved(path, **options):
            nonlocal observations_of_queue
            raw, mark = read(path, **options)
            if path.name == "queue.json":
                observations_of_queue += 1
                if observations_of_queue == 2:
                    mark["sha256"] = wire.sha256_hex(b"different")
            return raw, mark

        with patch.object(capture, "stable", moved), self.assertRaisesRegex(ValueError, "queue moved"):
            capture.capture(git, out, epoch, self.root, state, originals)
        self.assertFalse((out / "capture").exists())
        capture.capture(git, out, epoch, self.root, state, originals)
        cut = files.load(out / "capture/cut.json")
        self.assertEqual(cut["watermarks"][str(history.relative_to(self.root))]["ignoredTail"], 5)
        self.assertEqual(files.load(out / "capture/publications.json")["one/" + digest][:2], ["pending", None])
        self.assertEqual(original, observations())
        # A later append may be indexing but a new cut still needs a reconciled writer.
        lag = replace(capture.authority(self.root), reconciliation_lag=True)
        with patch.object(capture.ledger, "read_authority_snapshot", return_value=lag):
            with self.assertRaisesRegex(ValueError, "index"):
                capture.authority(self.root)
            capture.check_anchor(self.root, cut)
        with patch.object(capture.ledger, "read_authority_snapshot", return_value=replace(lag, ledger_cursor_oid=None)):
            with self.assertRaisesRegex(ValueError, "index"):
                capture.check_anchor(self.root, cut)
        bad = {**cut, "resume": {**cut["resume"], "eventId": "different"}}
        with self.assertRaisesRegex(ValueError, "cursor identity"):
            capture.check_anchor(self.root, bad)
        altered = {**cut, "resume": {**cut["resume"], "baseline": "restored"}}
        with self.assertRaisesRegex(ValueError, "baseline"):
            capture.check_anchor(self.root, altered)

        # Only the stand-in receives a synthetic publication decision.
        files.put(state / "facts/publications.jsonl", dict(schema="itl-publication/v1", session="one",
                  digest="sha256:" + digest, disposition="public", url=url))
        with self.assertRaisesRegex(ValueError, "publication"):
            capture.recheck(git, out / "capture")
        run, epoch = base / "published", wire.new_epoch()
        run.mkdir(mode=0o700)
        capture.capture(git, run, epoch, self.root, state, originals)
        cut = files.load(run / "capture/cut.json")
        (self.root / "llm-dlc/traces/one/manifest.json").write_text("{}")
        audit = inventory.collect(git, run / "capture")
        self.assertEqual(audit.rows["session", "one"]["data"]["publicUrl"], url)
        report = {"coverage": audit.coverage, "counts": {}}
        migration.seed(run, cut, report, [audit.rows[k] for k in sorted(audit.rows)],
                       source_digest="fixture", input_schema="fixture", transforms=[])
        ob = Outbox(base / "stand-in", epoch, repo_root=self.root)
        with RecordsStore(base / "store", "test", epoch, repo_root=self.root) as store:
            engine = RecordsEngine(repo_root=self.root, records_store=store, outbox=ob,
                                   watcher_root=self.root, traces_state_root=state, originals_home=originals)
            # Deliberately tiny test-only seed, no external receiver.
            store.adopt_seed(wire.load_seed_dir(run / "seed"), accept_incomplete=True)
            start = engine.init_from_seed(run / "seed")
            self.assertEqual(engine.run_once().status, "noop")
            self.assertEqual(observations(), original)
            with history.open("ab") as f:
                f.write(completion[5:])
            with authority.ledger() as ledger:
                ledger.fact("fixture", "RunFinishObserved", "tiny", "synthetic", {"run": "tiny"})
            after = observations()
            capture.check_anchor(self.root, cut)
            step = engine.run_once()
            self.assertEqual((step.seq_from, step.seq_to), (start["to"]+1, start["to"]+1))
            self.assertEqual(store.get_record("landing", "tiny#b").data["outcome"], "landed")
            self.assertEqual(engine.run_once().status, "noop")
            self.assertEqual(observations(), after)
        marker = readers.trace_destination("one", digest) + ".withdrawn"
        files.put(originals / "publication-fences" / marker, {})
        with self.assertRaisesRegex(ValueError, "withdrawal"):
            capture.recheck(git, run / "capture")
        self.assertEqual(observations(), after)
        offline = base / "offline"
        offline.mkdir()
        capture.capture(git, offline, wire.new_epoch())
        fallback = files.load(offline / "capture/cut.json")
        self.assertIsNone(fallback["resume"])
        self.assertTrue(fallback["gaps"])
        self.assertFalse((offline / "capture/watcher").exists())


if __name__ == "__main__":
    unittest.main()
