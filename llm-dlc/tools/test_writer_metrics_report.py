"""Replay publication and timing in an isolated writer ledger."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import test_checkpoint
import test_loop_stats as loops
import writer_metrics_report as report
from writer_ledger import Ledger
import writer_projections

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Sample:
    def __init__(self, ledger, base="base"):
        self.ledger = ledger
        self.tip = base

    def land(self, name, when, paths, *, submission=None):
        event = {"kind": "CommitLanded", "repository": "isolated", "id": "event-" + name,
                 "before": self.tip, "after": name, "submission": submission or name,
                 "evidence": {"changedPaths": paths}}
        with mock.patch("writer_ledger.time.time", return_value=when):
            self.ledger.insert_event(event, ["projections"])
        self.tip = name
        return event

    def request(self, sid, name, when, delay=0):
        event = self.land(name, when, [f"llm-dlc/traces/{sid}/manifest.json"])
        with mock.patch("writer_ledger.time.time", return_value=when + delay):
            return self.ledger.fact("isolated", "ProjectionRequested", "metrics", event["id"],
                                    {"handler": "metrics", "revision": name}, ["metrics"])

    def view(self, requested, base, output):
        return self.ledger.fact("isolated", "ViewPublished", "projection/metrics", "projection/" + output,
                                {"handler": "metrics", "input": base, "revision": output, "requested": requested})

    def pin(self):
        return self.ledger.fact("isolated", "DevelopCheckpointPublished", "remote/origin/develop", self.tip,
                                {"after": self.tip, "receiptSha256": "test"})


class MetricsReport(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "events.sqlite"
        self.ledger = self.enterContext(Ledger(self.path))
        self.history = Sample(self.ledger)

    def test_burst_then_quiet_with_a_shared_input_and_an_unexpired_tail(self):
        h = self.history
        for i in range(7):
            h.request("same" if i < 3 else str(i), f"r{i}", 100 + i * 30)
        h.land("pricing", 300, ["llm-dlc/pricing.json"])
        h.request("later", "next", 1920)
        h.request("last", "tail", 4000)
        data = report.report(self.path, now=4010)["simulation"]
        current, shadow = data["quiet45Bound120"], data["oldestPlus1800"]
        self.assertEqual((current["opportunities"], current["full"], current["stillWaiting"]), (3, 1, 1))
        self.assertEqual(current["requestAgeSeconds"]["max"], 120)
        self.assertEqual(current["incrementalSessionCounts"]["max"], 3)
        self.assertEqual((shadow["opportunities"], shadow["full"], shadow["stillWaiting"]), (2, 1, 1))
        self.assertEqual(shadow["requestAgeSeconds"]["max"], 1800)
        self.assertEqual(shadow["requestAgeSeconds"]["count"], 8)

    def test_one_actual_render_can_cover_two_deadlines_or_a_batch_can_span_two_inputs(self):
        h = self.history
        h.request("one", "a", 100)
        h.request("two", "b", 200)
        h.land("output", 290, ["llm-dlc/index.json"], submission="projection/output")
        h.view("a", "b", "output")
        h.request("three", "c", 300)
        h.land("next", 330, ["llm-dlc/index.json"], submission="projection/next")
        h.view("c", "c", "next")
        h.request("four", "d", 2400)
        data = report.report(self.path, now=2500)["simulation"]
        current = data["quiet45Bound120"]["coverageComparison"]
        self.assertEqual(current["viewsCoveringMultipleBatches"], 1)
        self.assertEqual(current["extraBatchesInThoseViews"], 1)
        self.assertEqual(current["batchesWithUncoveredRequests"], 1)
        shadow = data["oldestPlus1800"]["coverageComparison"]
        self.assertEqual(shadow["batchesSpanningMultipleViews"], 1)
        self.assertEqual(shadow["batchesWithUncoveredRequests"], 0)

    def test_delayed_request_is_already_covered_and_issue_time_is_not_index_time(self):
        h = self.history
        h.request("one", "input-a", 100)
        h.request("two", "input-b", 105, delay=80)
        h.pin()
        h.land("publication", 170, ["llm-dlc/index.json"], submission="projection/publication")
        h.view("input-a", "input-b", "publication")
        h.pin()
        data = report.report(self.path, now=190)
        self.assertEqual(data["simulation"]["quiet45Bound120"]["alreadyCoveredOnArrival"], 1)
        row = data["observed"]
        self.assertEqual((row["pinsAheadOfMetrics"], row["confirmedPins"], row["uncovered"]), (1, 2, 0))
        self.assertEqual(row["fromIndexToRequestSeconds"]["max"], 80)
        self.assertEqual(row["fromRequestToIndexedRenderSeconds"]["count"], 1)
        self.assertEqual(row["sampledViewToPinSeconds"]["max"], None)
        # Even an already-covered delivery extends the scheduler's quiet period.
        # It must not enter the size, age or ownership of the next batch.
        h.request("three", "input-c", 175)
        pending = report.report(self.path, now=225)["simulation"]["quiet45Bound120"]
        self.assertEqual((pending["opportunities"], pending["stillWaiting"]), (1, 1))
        # Compare with the real scheduler. The consumer would recognize input-b as
        # covered, but input-c is still pending when input-b arrives late.
        with Ledger(self.path.with_name("scheduler")) as scheduled:
            host = mock.Mock()
            host.ledger.side_effect = lambda: contextlib.nullcontext(scheduled)
            for source, created in (("input-c", 175), ("input-b", 185)):
                with mock.patch("writer_ledger.time.time", return_value=created):
                    writer_projections.schedule(host, {"repository": "test", "id": source, "after": source,
                                                       "evidence": {"changedPaths": ["llm-dlc/traces/s/manifest.json"]}})
            self.assertIsNone(scheduled.claim("metrics", now=225))
            self.assertIsNotNone(scheduled.claim("metrics", now=230))
        h.request("four", "input-d", 215, delay=20)
        h.land("pub2", 225, ["llm-dlc/index.json"], submission="projection/pub2")
        h.view("input-c", "input-d", "pub2")
        h.request("five", "input-e", 228)
        sim = report.report(self.path, now=240)["simulation"]["quiet45Bound120"]
        self.assertEqual((sim["opportunities"], sim["alreadyCoveredOnArrival"], sim["stillWaiting"]), (1, 1, 3))
        self.assertEqual(sim["requestsAtDeadline"]["count"], 1)
        sim = report.report(self.path, now=280)["simulation"]["quiet45Bound120"]
        self.assertEqual((sim["opportunities"], sim["alreadyCoveredOnArrival"], sim["stillWaiting"]), (2, 1, 0))
        self.assertEqual(sim["requestAgeSeconds"]["max"], 105)
        self.assertEqual(sim["requestsAtDeadline"]["max"], 3)

    def test_observe_transfer_retry_then_lease_and_no_op_without_acknowledging_any_work(self):
        h = self.history
        row = h.request("private-example", "private-revision", 100)
        first = self.ledger.claim("metrics", now=101)
        sample = report.Sampling()
        sample.poll(self.ledger.db, 101)
        self.ledger.settle(first, "retry", {"reason": "waiting for private-transfer for private-example"}, now=102)
        sample.poll(self.ledger.db, 103)
        again = self.ledger.claim("metrics", now=106)
        sample.poll(self.ledger.db, 107)
        self.ledger.insert_event({"id": "satisfied", "kind": "SubmissionSatisfied", "before": h.tip, "after": h.tip,
                                  "submission": "projection/" + h.tip}, [])
        h.view(h.tip, h.tip, h.tip)
        self.ledger.settle(again, "done", {}, now=110)
        sample.poll(self.ledger.db, 111)
        h.pin()
        sample.poll(self.ledger.db, 117)
        h.request("late", "private-next", 120)
        self.ledger.claim("metrics", now=124)
        before = self.ledger.status()
        doc = report.report(self.path, now=131, observations=sample)
        self.assertEqual(self.ledger.status(), before)
        self.assertEqual(self.ledger.status(row["id"])[0]["state"], "done")
        self.assertNotIn("private-", json.dumps(doc))
        self.assertEqual(doc["sampling"]["transferRetryToReclaimSeconds"]["median"], 4)
        self.assertEqual(doc["sampling"]["leaseToSettlementSeconds"]["median"], 4)
        observed = doc["observed"]
        self.assertEqual((observed["metricsCommits"], observed["noOps"], observed["uncovered"]), (0, 1, 1))
        self.assertEqual(observed["oldestUncoveredSeconds"], 11)
        self.assertEqual(observed["sampledViewToPinSeconds"]["median"], 6)
        self.assertEqual(observed["sampledRequestToPinSeconds"]["median"], 17)
        sample.sightings.update(first=110, later=141)
        times = report.evidence([report.Landing("a", 100, ()), report.Landing("b", 130, ())],
                                [report.Request(1, 100, "request")],
                                [(1, 1, "unchanged"), (1, 2, "render")],
                                [(1, "a", "first"), (2, "b", "later")], sample, 150)
        self.assertEqual(times["sampledRequestToPinSeconds"]["median"], 10)
        self.assertEqual(times["fromRequestToIndexedRenderSeconds"]["median"], 30)

    def test_late_older_publication_after_rebuild_is_reported_and_does_not_erase_newer_coverage(self):
        h = self.history
        for name, t in (("first", 11), ("second", 55)):
            h.request(name, name, t)
            h.land(name + "-render", t + 2, ["llm-dlc/index.json"], submission="projection/" + name + "-render")
        h.view("second", "second", "second-render")
        h.view("first", "first", "first-render")
        self.ledger.rebuild()
        doc = report.report(self.path, now=90)
        self.assertEqual(doc["observed"]["diagnostics"]["lateOlderPublications"], 1)
        # The ledger is owned by the writer. Detect an older read model without changing it.
        self.assertTrue(doc["observed"]["diagnostics"]["storedViewDiffersFromHighWater"])
        self.assertEqual(doc["observed"]["uncovered"], 0)

    def test_unreconciled_publication_and_a_stale_retry_never_assert_success(self):
        h = self.history
        h.request("s", "request", 10)
        h.view("request", "request", "lost")
        sample = report.Sampling()
        first = self.ledger.claim("metrics", now=20)
        sample.poll(self.ledger.db, 21)
        self.ledger.settle(first, "retry", {"reason": "stale generation"}, now=22)
        sample.poll(self.ledger.db, 23)
        self.ledger.claim("metrics", now=30)
        sample.poll(self.ledger.db, 31)
        doc = report.report(self.path, now=50, observations=sample)
        self.assertEqual(doc["sampling"]["staleRetryToReclaimSeconds"]["max"], 8)
        self.assertEqual(doc["observed"]["diagnostics"]["unlinkedPublications"], 1)
        self.assertEqual(doc["observed"]["uncovered"], 1)

    def test_job_and_receipt_change_full_totals_even_without_a_session_trigger(self):
        h = self.history
        host = mock.Mock()
        host.ledger.side_effect = lambda: contextlib.nullcontext(self.ledger)
        host.command.return_value = mock.Mock(returncode=0, stdout=b'{"id":"abc"}')
        # This history contains jobs alone. The scheduler sees no candidate decisions on this pin.
        host.call.return_value = b""
        session = loops.Transcript().cycle(1, loops.TEMPLATE.replace("{}", "285"))
        records = [("2026-11-20-100030-test", loops.record(
            "test", loops.SID, 0, [(1, 1, "285", None)], items=(["285"], ["285"]),
            end=f"Ended {loops.stamp(2)} after 1 cycle(s)."))]
        self.assertEqual(loops.stats([session], records)["jobs"], [])
        for i, (path, status) in enumerate((("jobs/abc.json", None), ("results/abc/result.json", "passed"))):
            event = h.land("job" + str(i), 100 + i, ["verification/" + path])
            self.assertNotIn("metrics", writer_projections.schedule(host, event)["projections"])
            complete = loops.stats([session], records, [loops.job("abc", 1, loops.SID, status)])
            self.assertEqual(complete["jobs"][0]["status"], status or "pending")
        h.land("nested", 103, ["verification/results/abc/outputs/result.json"])
        data = report.report(self.path, now=120)["observed"]["diagnostics"]
        self.assertEqual((data["jobWithoutSessionTrigger"], data["receiptWithoutSessionTrigger"]), (1, 1))

    def test_cli_exports_only_aggregates_and_never_creates_a_ledger(self):
        h = self.history
        h.request("sensitive", "sensitive", 100)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            report.main(["--ledger", str(self.path)])
        self.assertNotIn("sensitive", out.getvalue())
        self.assertEqual(json.loads(out.getvalue())["observed"]["requests"], 1)
        absent = self.path.with_name("no-ledger")
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            report.main(["--ledger", str(absent)])
        self.assertFalse(absent.exists())


class ConfirmedCoverage(test_checkpoint.Sandbox):
    @cost("tool")
    def test_one_pending_then_one_current_checkpoint_and_only_local_git_reads(self):
        path = Path(self.tmp.name) / "ledger"
        base = self.jj("log", "--no-graph", "-r", "@-", "-T", "commit_id").strip()
        common = {"session_id": "s1", "redaction_policy": 9}
        source = self.commit("input", {"llm-dlc/traces/s1/manifest.json": json.dumps({
            **common, "log": {"sha256": "digest"}})})
        output = "llm-dlc/traces/s1/metrics.json"
        rendered = self.commit("render", {output: json.dumps({
            **common, "source": {"log_sha256": "digest", "redaction_policy": 9}, "totals": {}, "by_day": []})})
        source2 = self.commit("input2", {"llm-dlc/traces/s2/manifest.json": json.dumps({
            "session_id": "s2", "redaction_policy": 9, "log": {"sha256": "digest2"}})})
        output2 = "llm-dlc/traces/s2/metrics.json"
        rendered2 = self.commit("render2", {output2: json.dumps({
            "session_id": "s2", "redaction_policy": 9, "source": {"log_sha256": "digest2", "redaction_policy": 9},
            "totals": {}, "by_day": []})})
        with Ledger(path) as ledger:
            h = Sample(ledger, base)
            h.request("s1", source, 100)
            h.pin()
            h.land(rendered, 150, [output], submission="projection/" + rendered)
            h.view(source, source, rendered)
            h.pin()
            h.request("s2", source2, 160)
            h.land(rendered2, 165, [output2], submission="projection/" + rendered2)
            h.view(source2, source2, rendered2)
        measured = report.report(path, self.root, now=170)["git"]
        self.assertEqual((measured["linesAdded"], measured["linesRemoved"]), (2, 0))
        buckets = {int(report.LocalGit(self.root, tip)._git_bytes("show", "-s", "--format=%ct", tip)) // 1800
                   for tip in (rendered, rendered2)}
        self.assertEqual(measured["occupiedUtcBucketsByCommitTime"]["30"], len(buckets))
        self.assertEqual(measured["changedSessionPairsChecked"], 2)
        self.assertEqual(measured["checkpointsWithPairGaps"], 1)
        changed = self.commit("stale digest", {"llm-dlc/traces/s1/manifest.json": json.dumps({
            **common, "log": {"sha256": "different"}})})
        self.assertEqual(report.LocalGit(self.root, changed).gaps(["s1"]), {"s1"})
        with self.assertRaisesRegex(ValueError, "unexpected render parent"):
            report.LocalGit(self.root, rendered2).volumes([(source, rendered2)])


if __name__ == "__main__":
    unittest.main()
