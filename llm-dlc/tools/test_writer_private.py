"""Staging boundaries, delayed projections and bounded scheduling with a simulated clock."""
import contextlib
from datetime import datetime, timedelta, timezone
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import queue_keeping
import sync
from test_promotion_records import paths
from test_writer_workflows import Outage
from writer_ledger import Ledger
import writer_projections

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Private(unittest.TestCase):
    def test_collect_coalesces_only_a_recent_success_in_a_running_batch(self):
        now = datetime.now(timezone.utc)

        def finished(age):
            return {"id": str(age), "state": "finished", "result": {"finishedAt": (now - timedelta(seconds=age)).isoformat(),
                    "status": "passed"}, "batch": {"id": "batch"}}

        running = {"id": "slow", "state": "running", "batch": {"id": "batch"}}

        def defer(*jobs):
            return queue_keeping.batch_settling({"jobs": jobs}, now=now)

        self.assertTrue(defer(running, finished(118), finished(8)))
        self.assertFalse(defer(running, finished(120), finished(8)))
        self.assertFalse(defer(running, finished(45)))
        self.assertFalse(defer(finished(2)))
        self.assertFalse(defer(running, {**finished(1), "workload": "resolution"}))
        self.assertFalse(defer(running, {**finished(1), "batch": {"id": "other"}}))

    def test_metrics_burst_respects_quiet_time_and_the_per_delivery_deadline(self):
        with tempfile.TemporaryDirectory() as tmp, Ledger(Path(tmp) / "events") as ledger:
            host = mock.Mock()
            host.ledger.side_effect = lambda: contextlib.nullcontext(ledger)
            for n in (100, 130, 160, 190):
                with mock.patch("writer_ledger.time.time", return_value=n):
                    writer_projections.schedule(host, {"id": str(n), "repository": "repo", "after": str(n),
                        "evidence": {"changedPaths": ["llm-dlc/traces/s/manifest.json"]}})
            self.assertIsNone(ledger.claim("metrics", now=219))
            first = ledger.claim("metrics", now=220)
            self.assertEqual(first["event"]["revision"], "100")
            self.assertIsNone(ledger.claim("metrics", now=234))
            self.assertIsNotNone(ledger.claim("metrics", now=235))

    @cost("tool")
    def test_prepared_cuts_are_scanned_without_gzip_and_rechecked_on_damage(self):
        import capture_store
        import writer_checks
        from sync_commands import check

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
        import landing
        import trace_publisher
        import writer_effects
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
        import writer_attention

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
        from commit_writer import LINE
        from sync_commands.writer import submit
        import writer_effects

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
            with mock.patch("writer_ledger.time.time", return_value=100 + i * 10):
                rows += writer_effects.maintenance(services, writer)
        self.assertFalse([r for r in rows if r["consumer"] == "metrics"])
        with mock.patch("writer_ledger.time.time", return_value=175):
            for _ in range(4):
                rows += writer_effects.maintenance(services, writer)
        metrics = [r for r in rows if r["consumer"] == "metrics"]
        self.assertEqual([r["state"] for r in metrics], ["done"] * 4, metrics)
        self.assertEqual([r["result"].get("state") for r in metrics], [None, "covered", "covered", "covered"])
        self.assertEqual((host.root / "llm-dlc/index.json").read_text(), "s0 s1 s2 s3")
        subjects = subprocess.check_output(["git", "log", "--format=%s", f"{host.base}..{LINE}"],
                                          cwd=host.root, text=True).splitlines()
        self.assertEqual(subjects.count("Render metrics"), 1)
