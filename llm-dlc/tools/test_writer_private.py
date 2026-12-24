"""Staging boundaries, delayed projections and bounded scheduling with a simulated clock."""
import contextlib
from datetime import datetime, timedelta, timezone
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from factory.briefs import queue_keeping
from factory.older import sync
from test_promotion_records import paths
from test_writer_workflows import Outage
from factory.landing.writer_ledger import Ledger
import redactor
import writer_projections

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Private(unittest.TestCase):
    def test_both_watchers_batch_until_the_oldest_finish_and_flush_urgent_work(self):
        now = datetime.now(timezone.utc)

        def finished(age, **fields):
            return {"id": str(age), "state": "finished", "result": {"finishedAt": (now - timedelta(seconds=age)).isoformat(),
                    "status": "passed", **fields}, "batch": {"id": str(age)}}

        def defer(*jobs, **status):
            return queue_keeping.batch_settling({"jobs": jobs, **status}, now=now)

        self.assertTrue(defer(finished(1799), finished(1)))
        self.assertTrue(defer(finished(1), collectionRequestedAt=None))
        self.assertTrue(defer(finished(1), collectionRequestedAt=now.timestamp() - 2))
        self.assertTrue(defer(finished(1), finished(2000, where="staged-elsewhere", status="failed")))
        self.assertTrue(defer(finished(1), {"state": "waiting", "supersededBy": ["2"], "needs": [{"job": "1"}]}))
        self.assertTrue(defer(finished(1), {"state": "blocked", "needs": [{"job": "1"}]}))
        self.assertFalse(defer(finished(1800), finished(1)))
        self.assertFalse(defer(finished(-1)))
        self.assertFalse(defer(finished(1, finishedAt=None)))
        self.assertFalse(defer(finished(2), finished(1, status="failed")))
        self.assertFalse(defer(finished(1, attention=["inspect"])))
        self.assertFalse(defer({**finished(1), "workload": "resolution"}))
        self.assertFalse(defer(finished(1), {"state": "waiting", "needs": [{"job": "1"}]}))
        self.assertFalse(defer(finished(1), collectionRequestedAt=now.timestamp()))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            status = {"jobs": [finished(1)]}
            (root / "jobs").mkdir()
            (root / "jobs/pipeline.py").touch()
            self.assertFalse(queue_keeping.collection_due(root, {"jobs": [finished(2000, where="staged-elsewhere")]}))
            with (mock.patch.object(queue_keeping, "queue", return_value=status),
                  mock.patch.object(queue_keeping, "writer", side_effect=lambda _: contextlib.nullcontext()),
                  mock.patch.object(queue_keeping, "commit_collection", return_value=({}, ["1"], None)) as commit):
                self.assertIsNone(queue_keeping.collect(mock.Mock(root=root), automatic=True))
                self.assertIsNone(queue_keeping.tend_watch(root))
                commit.assert_not_called()
                status["jobs"] = [finished(1800)]
                self.assertEqual(queue_keeping.tend_watch(root), {"collected": ["1"]})
                commit.assert_called_once()
                status["jobs"] = [finished(1)]
            # Re-check under the writer lock: if another keeper collected first, do not flush a fresh job.
            with (mock.patch.object(queue_keeping, "queue", side_effect=[{"jobs": [finished(1800)]}, status, status]),
                  mock.patch.object(queue_keeping, "writer", side_effect=lambda _: contextlib.nullcontext()),
                  mock.patch.object(queue_keeping, "commit_collection", return_value=({}, ["1"], None)) as commit):
                self.assertIsNone(queue_keeping.tend_watch(root))
                commit.assert_not_called()
            self.assertFalse(queue_keeping.collection_due(root, status))
            self.assertTrue(queue_keeping.collection_due(root, status, automatic=False))
            from factory.briefs import single_run
            run = single_run.Run(root, "short")
            run.update(verification="on")
            with (mock.patch.object(single_run, "reconcile_capacity"),
                  mock.patch.object(queue_keeping, "collect", return_value=None) as collect,
                  mock.patch.object(queue_keeping, "queue", return_value={"jobs": []}),
                  contextlib.redirect_stdout(io.StringIO())):
                self.assertEqual(single_run.cmd_jobs(run, 0), 0)
                collect.assert_called_once_with(run, automatic=False)
            # A stopped phase's last result should not turn a possible landing into
            # another waiting cycle. A different run can continue independently.
            owner = {"proof-producer": ["short"]}
            status["jobs"][0]["labels"] = owner
            run.update(loop={"ended": None})
            self.assertFalse(queue_keeping.collection_due(root, status))
            run.update(loop={"ended": "2026-12-15T00:00:00Z"})
            other = {"id": "2", "state": "running", "labels": owner}
            status["jobs"].append(other)
            self.assertFalse(queue_keeping.collection_due(root, status))
            other["labels"] = {"proof-producer": ["long"]}
            self.assertTrue(queue_keeping.collection_due(root, status))
            # Two keepers with a result each for the same stopped run must
            # each collect locally, without waiting for the other keeper.
            remote = {**finished(2, where="staged-elsewhere"), "labels": owner}
            self.assertFalse(queue_keeping.closing_phase(root, [remote]))
            self.assertFalse(queue_keeping.collection_due(root, {"jobs": [finished(3), remote]}))
            self.assertTrue(queue_keeping.collection_due(root, {"jobs": [status["jobs"][0], remote]}))
            status["jobs"] = [finished(1)]
            self.assertTrue(queue_keeping.collection_due(root, {**status, "stagedForRelease": ["1"]}))
            self.assertTrue(queue_keeping.collection_due(root, {**status, "collectedNotCommitted": ["1"]}))

    def test_collection_keeps_staged_results_across_a_failed_group_commit(self):
        batch = {"collected": [{"id": "j1"}, {"id": "j2"}], "stagedKept": ["j1", "j2"],
                 "commit": {"summary": "Two jobs", "body": "Both passed"}}

        def pipeline(root, command, *args):
            if command == "commit-paths":
                return subprocess.CompletedProcess([], 0, "verification/results")
            self.assertIn("--keep-staged", args)
            return subprocess.CompletedProcess([], 0, json.dumps(batch))
        with (mock.patch.object(queue_keeping, "pipeline", side_effect=pipeline),
              mock.patch.object(queue_keeping, "release_staged") as release,
              tempfile.TemporaryDirectory() as tmp):
            root = Path(tmp)
            for job in ("j1", "j2"):
                dest = root / "verification/results" / job
                dest.mkdir(parents=True)
                (dest / "result.json").write_text("{}")
            operation = mock.Mock(proposal={"jobs": ["j1", "j2"]})
            commit = operation.admit
            commit.side_effect = queue_keeping.Problem("stale")
            with self.assertRaisesRegex(queue_keeping.Problem, "stale"):
                queue_keeping.commit_collection(root, "watcher", operation=operation)
            commit.assert_called_once()
            self.assertEqual(commit.call_args.args[0], ["verification/results/j1/result.json",
                                                      "verification/results/j2/result.json"])
            release.assert_not_called()
            batch.update(uncommitted=batch["collected"], collected=[])
            commit.side_effect = None
            commit.return_value = ("admitted", None)
            self.assertEqual(queue_keeping.commit_collection(root, "watcher", operation=operation)[1:], (["j1", "j2"], None))
            release.assert_called_once_with(root, ["j1", "j2"])

    def test_metrics_deadline_tracks_the_oldest_request_across_replay(self):
        with tempfile.TemporaryDirectory() as tmp, Ledger(Path(tmp) / "events") as ledger:
            host = mock.Mock()
            host.ledger.side_effect = lambda: contextlib.nullcontext(ledger)
            for n in (100, 130, 160, 190):
                with mock.patch("factory.landing.writer_ledger.time.time", return_value=n):
                    writer_projections.schedule(host, {"id": str(n), "repository": "repo", "after": str(n),
                        "evidence": {"changedPaths": ["llm-dlc/traces/s/manifest.json"]}})
            with mock.patch("factory.landing.writer_ledger.time.time", return_value=1880):
                writer_projections.schedule(host, {"id": "100", "repository": "repo", "after": "100",
                    "evidence": {"changedPaths": ["llm-dlc/traces/s/manifest.json"]}})
            self.assertIsNone(ledger.claim("metrics", now=1899))
            first = ledger.claim("metrics", now=1900)
            self.assertEqual(first["event"]["revision"], "100")
            self.assertIsNone(ledger.claim("metrics", now=1929))
            self.assertIsNotNone(ledger.claim("metrics", now=1930))

    @cost("tool")
    def test_rebased_producer_needs_the_same_change_and_exact_prepared_manifest(self):
        from factory.landing import writer_checks
        from factory.landing import writer_workspace
        host = Outage(self)
        folder, _ = host.producer("rebased", host.base, land=False)
        with contextlib.ExitStack() as stack:
            for name, value in paths(folder).items():
                stack.enter_context(mock.patch.object(sync, name, value))
            def cuts():
                return writer_checks.prepared_cuts(sync.services())
            first = cuts()
            self.assertEqual(len(first), 1)
            prior = host.fixture.commit("Independent work", {"independent.txt": "second"})
            original = writer_workspace.jj(folder, "log", "--no-graph", "-r", "@-", "-T", "commit_id")
            subprocess.check_output(["jj", "rebase", "-s", "@-", "-d", prior], cwd=folder, stderr=subprocess.PIPE)
            self.assertEqual(cuts(), first)
            rebased = writer_workspace.jj(folder, "log", "--no-graph", "-r", "@-", "-T", "commit_id")
            self.assertNotEqual(original, rebased)
            # A log that the line binds is admitted, even if this workspace sealed it again.
            manifest, (sid,) = writer_checks.Evidence.manifest, first
            def admitted(check, revision, session):
                return {"logs": first[sid]} if revision == host.base else manifest(check, revision, session)
            with mock.patch.object(writer_checks.Evidence, "manifest", admitted):
                self.assertEqual(cuts(), {})
            # A historical entry can establish the digest without the first
            # segment binding. Admission still has to verify the new cut.
            def legacy(check, revision, session):
                result = manifest(check, revision, session)
                if session == sid and revision in (host.base, prior):
                    return {"logs": {sha: {"bytes": row["bytes"]} for sha, row in first[sid].items()}}
                return result
            with mock.patch.object(writer_checks.Evidence, "manifest", legacy):
                self.assertEqual(cuts(), first)
            # A squash can list a different change in the same evolution log.
            history = f"{rebased} change-one\n{original} change-two"
            with mock.patch.object(writer_workspace, "jj", return_value=history):
                self.assertEqual(cuts(), {})
            # Reject changes to either side of the pinned manifest delta.
            path = "llm-dlc/traces/evidence-rebased/manifest.json"
            self.assertTrue(writer_checks._same_manifest(host.authority, rebased, original, path))
            for at in (rebased, rebased + "^1"):
                call = host.authority.call
                def changed(*args):
                    return b"different" if args[0] == "ls-tree" and args[2] == at else call(*args)
                with mock.patch.object(host.authority, "call", side_effect=changed):
                    self.assertFalse(writer_checks._same_manifest(host.authority, rebased, original, path))

    @cost("tool")
    def test_prepared_cuts_are_scanned_without_gzip_and_rechecked_on_damage(self):
        import capture_store
        from factory.landing import writer_checks
        from factory.older.sync_commands import check

        host = Outage(self)
        folder, run = host.producer("private", host.base, land=False)
        with contextlib.ExitStack() as stack:
            for name, value in paths(folder).items():
                stack.enter_context(mock.patch.object(sync, name, value))
            stack.enter_context(mock.patch.object(sync, "DECISIONS", folder / "llm-dlc/decisions"))
            stack.enter_context(mock.patch.object(sync, "LOOP_SUMMARIES", folder / "llm-dlc/loop-summaries"))
            stack.enter_context(mock.patch.object(sync, "SESSION_NOTES", folder / "llm-dlc/session-notes"))
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(check.run(sync.services(), []), 0, out.getvalue())
            self.assertIn("awaits canonical admission", out.getvalue())
            # The end of a run asks only about its own commits, and leaves the caches that all workspaces share alone.
            def own(base=host.base):
                with (contextlib.redirect_stdout(io.StringIO()) as said, contextlib.redirect_stderr(said),
                      mock.patch.object(redactor.LocalCache, "save_merged", side_effect=AssertionError("a shared cache was saved")),
                      mock.patch.object(sync, "all_manifests", side_effect=AssertionError("every session was read"))):
                    return check.run(sync.services(), ["--from", base]), said.getvalue()
            code, said = own()
            self.assertEqual((code, "1 commit(s) since" in said, "1 session(s) and 1 log(s) of theirs: 0 error(s)" in said), (0, True, True), said)
            self.assertIn("awaits canonical admission", said)
            with mock.patch.object(capture_store.CaptureStore, "restore", return_value=None):
                code, said = own()
                self.assertEqual((code, "segment custody" in said), (1, True), said)
            with mock.patch.object(sync, "load_manifest", return_value={"logs": {}}):
                code, said = own()
                self.assertEqual((code, "is not in the manifest of" in said), (1, True), said)
            self.assertEqual((own("@-")[0], "0 commit(s) since" in own("@-")[1]), (0, True))
            self.assertEqual(own("no-such-revision")[0], 2)
            prepared = writer_checks.prepared_cuts(sync.services())
            self.assertEqual(len(prepared), 1)
            sid, = prepared
            sha, = prepared[sid]
            manifests = sync.all_manifests()
            errors, warnings, notes, _ = sync.check_sessions(manifests, sync.Redactor(), False, rendered=False)
            self.assertEqual(errors, [])
            self.assertTrue(any("awaits canonical admission" in line for line in notes))
            self.assertFalse((folder / "llm-dlc/traces" / sid / "metrics.json").exists())
            with mock.patch.object(capture_store.CaptureStore, "restore", return_value=None):
                errors, *_ = sync.check_sessions(manifests, sync.Redactor(), False, rendered=False)
                self.assertTrue(any("segment custody" in error for error in errors))
            with mock.patch.object(capture_store.CaptureStore, "restore", return_value=(prepared[sid][sha], b"bad")):
                errors, *_ = sync.check_sessions(manifests, sync.Redactor(), False, rendered=False)
                self.assertTrue(errors)
            blob = subprocess.check_output(["jj", "--ignore-working-copy", "log", "--no-graph", "-r", "@-", "-T",
                                             "commit_id"], cwd=folder, text=True)
            self.assertFalse(host.authority.ancestor(blob, host.base))

        # Arrival of the collector transfer and then the render converge independently.
        from factory.landing import landing
        import trace_publisher
        from factory.landing import writer_effects
        landing.land(run, "private")
        rows = writer_effects.work(host.authority, "private-transfer", writer_effects.transfer)
        self.assertEqual([r["state"] for r in rows], ["done"])
        manifests = sync.all_manifests()
        errors, *_ = sync.check_sessions(manifests, sync.Redactor(), False, rendered=False, inputs_only=True)
        self.assertEqual(errors, [])
        errors, *_ = sync.check_sessions(manifests, sync.Redactor(), False, rendered=True)
        self.assertTrue(any("metrics.json is missing" in message for message in errors))
        with mock.patch.object(sync, "write_index"):
            trace_publisher.render_sessions(sync.services(), {sid})
        errors, *_ = sync.check_sessions(manifests, sync.Redactor(), False, rendered=True)
        self.assertEqual(errors, [])
        summary = sync.summary_path(sid)
        original = summary.read_bytes()
        summary.write_text("pending")
        self.assertEqual(trace_publisher.rendered_again(sync.services(), [str(summary.relative_to(host.root))]), ([], []))
        self.assertEqual(summary.read_bytes(), original)
        self.assertNotIn("compressed size pending", summary.read_text())

    def test_undated_attention_ignores_nested_result_names(self):
        from factory.briefs import writer_attention

        host = mock.MagicMock()
        host.command.return_value.returncode = 0
        host.command.return_value.stdout = b'{"id":"fixture","status":"passed"}'
        root = "verification/results/undated/fixture/"
        result = writer_attention.landing(host, {"repository": "fixture", "after": "tip",
            "evidence": {"changedPaths": [root + "result.json", root + "outputs/nested/result.json"]}})
        self.assertEqual(list(result["jobReceipts"]), ["fixture"])
        host.command.assert_called_once_with("cat-file", "blob", "tip:" + root + "result.json")

    @cost("tool")
    def test_four_rapid_commits_trigger_one_render_and_three_coverage_receipts(self):
        from factory.landing.commit_writer import LINE
        from factory.older.sync_commands.writer import submit
        from factory.landing import writer_effects

        tool = """from pathlib import Path
import sys
assert sys.argv[1:3] == ["release", "render"]
Path("llm-dlc/index.json").write_text(" ".join(sys.argv[4:]))
"""
        host = Outage(self, baseline_files={"llm-dlc/tools/sync.py": tool})
        writer = host.authority
        services = sync.services()
        rows = []
        for i in range(4):
            tip = writer.ref(LINE)
            rev = host.fixture.commit("Collect " + str(i), {f"llm-dlc/session-notes/s{i}.md": "updated"})
            self.assertEqual(submit(services, writer, "collect/" + str(i), tip, rev)["state"], "accepted")
            with mock.patch("factory.landing.writer_ledger.time.time", return_value=100 + i * 10):
                rows += writer_effects.maintenance(services, writer)
        self.assertFalse([r for r in rows if r["consumer"] == "metrics"])
        with mock.patch("factory.landing.writer_ledger.time.time", return_value=1900):
            rows += writer_effects.maintenance(services, writer)
        metrics = [r for r in rows if r["consumer"] == "metrics"]
        self.assertEqual([r["state"] for r in metrics], ["done"], metrics)
        with writer.ledger() as ledger:
            self.assertEqual(ledger.consumer_progress("metrics")[0]["outstanding"], 0)
            self.assertEqual(ledger.db.execute("""SELECT count(*) FROM deliveries
                WHERE consumer='metrics' AND json_extract(detail,'$.state')='covered'""").fetchone()[0], 3)
        self.assertEqual((host.root / "llm-dlc/index.json").read_text(), "s0 s1 s2 s3")
        landings = {row["id"]: row for row in writer.record.read()["records"]}
        asked, = [row for row in landings.values() if row["kind"] == "LandingRequested" and row["data"]["submission"].startswith("projection/")]
        self.assertEqual([landings[i]["data"]["submission"] for i in asked["inputs"]], ["collect/0"], "the landing that made the page due")
        subjects = subprocess.check_output(["git", "log", "--format=%s", f"{host.base}..{LINE}"],
                                          cwd=host.root, text=True).splitlines()
        self.assertEqual(subjects.count("Render metrics"), 1)


class TestCostRenders(unittest.TestCase):
    def setUp(self):
        db = Path(self.enterContext(tempfile.TemporaryDirectory())) / "ledger"
        self.writer = mock.Mock()
        self.writer.ledger.side_effect = lambda: Ledger(db)
        self.writer.ref.return_value = "tip"
        self.writer.ancestor.return_value = True
        self.receipts = {}
        self.writer.receipt.side_effect = self.receipts.get
        self.ledger = self.enterContext(self.writer.ledger())
        self.estimate = self.enterContext(mock.patch.object(writer_projections, "test_costs_outputs",
                                                           return_value={"lib/tests/costs.json": b"current"}))
        self.publish = self.enterContext(mock.patch("factory.landing.writer_outputs.publish", side_effect=self.published))

    def published(self, authority, services, submission, before, files, message, **options):
        receipt = {"state": "satisfied", "before": before, "after": before}
        self.receipts[submission] = receipt
        return receipt

    def request(self, revision):
        return self.ledger.fact("fixture", "ProjectionRequested", "test-costs", revision,
                                {"handler": "test-costs", "revision": revision}, ["test-costs"])

    def deliver(self):
        lease = self.ledger.claim("test-costs")
        result = writer_projections.render(None, self.writer, lease["event"])
        self.assertTrue(self.ledger.settle(lease, "done", result))
        return result

    def test_one_render_serves_different_requests_only_at_the_same_input(self):
        self.request("first")
        self.request("second")
        self.assertEqual(self.deliver()["input"], "tip")
        self.assertEqual(self.publish.call_args.kwargs["because"], {"first"})
        self.ledger.rebuild()
        self.assertEqual(self.deliver(), {"state": "covered", "revision": "tip"})
        self.request("late")
        self.assertEqual(self.deliver(), {"state": "covered", "revision": "tip"})
        self.estimate.assert_called_once()
        self.publish.assert_called_once()
        self.assertEqual(self.ledger.consumer_progress("test-costs")[0]["outstanding"], 0)
        self.writer.ref.return_value = "new"
        self.request("older")
        self.assertEqual(self.deliver()["input"], "new")
        self.assertEqual(self.estimate.call_count, 2)

    def test_the_view_alone_and_a_previous_output_are_not_render_receipts(self):
        self.request("first")
        self.deliver()
        self.receipts.clear()
        self.request("second")
        self.publish.side_effect = None
        self.publish.return_value = {"after": "updated"}
        self.assertEqual(self.deliver()["revision"], "updated")
        self.writer.ref.return_value = "updated"
        self.request("third")
        self.assertEqual(self.deliver()["input"], "updated")
        self.assertEqual(self.estimate.call_count, 3)

    def test_failed_publication_leaves_the_next_request_due(self):
        self.request("first")
        self.request("second")
        first = self.ledger.claim("test-costs")
        self.publish.side_effect = writer_projections.WriterError("stale")
        with self.assertRaisesRegex(writer_projections.WriterError, "stale"):
            writer_projections.render(None, self.writer, first["event"])
        self.assertTrue(self.ledger.settle(first, "retry", {}, delay=60))
        self.publish.side_effect = self.published
        self.assertEqual(self.deliver()["requested"], "second")
        self.assertEqual(self.estimate.call_count, 2)

    def test_a_second_worker_waits_for_the_cost_lease_and_can_recover_after_expiry(self):
        first, second = self.request("first"), self.request("second")
        lease = self.ledger.claim("test-costs", now=100, seconds=10)
        with self.writer.ledger() as other:
            self.assertIsNone(other.claim("test-costs", event=second["id"], now=101))
            other.fact("fixture", "ProjectionRequested", "metrics", "first", {}, ["metrics"])
            self.assertIsNotNone(other.claim("metrics", now=101))
            recovered = other.claim("test-costs", now=111)
            self.assertEqual(recovered["event"]["id"], first["id"])
            self.assertFalse(self.ledger.settle(lease, "done", {}, now=112))
            self.assertTrue(other.settle(recovered, "done", {}, now=112))
            self.assertEqual(self.ledger.claim("test-costs", now=113)["event"]["id"], second["id"])
