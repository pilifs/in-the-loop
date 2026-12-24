"""Exercise ordinary scoped commits, watcher landing and producer loss in an isolated repository."""

import contextlib
import gzip
import hashlib
import io
import json
from pathlib import Path
import shutil
import ssl
import subprocess
import sys
import time
import unittest
import tempfile

from factory.landing import writer_effects
from factory.landing.writer_ledger import Ledger
from factory.landing.commit_writer import WriterError
from unittest import mock

import artifacts
from factory.landing import commit_writer
from capture_store import CaptureStore
from factory.landing import landing
import run_common
from factory.older import sync
import test_promotion
from test_promotion_records import paths

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Outage:
    def __init__(self, case, baseline_files=None, *, checkpoint_baseline=True, initialize=True):
        self.case = case
        self.fixture = test_promotion.Writer()
        self.fixture.setUp()
        case.addCleanup(self.fixture.tearDown)
        case.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root
        # This fixture's destinations are the local bare repository, folder CDN and directory archive.
        for patch in (
            mock.patch.object(sync, "person_at_terminal", return_value=True),
            mock.patch.object(sync, "cdn_folder", return_value=self.fixture.cdn),
            mock.patch.object(
                sync,
                "fetch_log",
                lambda url: gzip.decompress((self.fixture.cdn / url.removeprefix(sync.CDN_BASE + "/")).read_bytes()),
            ),
        ):
            patch.start()
            case.addCleanup(patch.stop)
        if baseline_files:
            original = self.fixture.jj
            with mock.patch.object(
                self.fixture, "jj", lambda *args: original("--config", "snapshot.max-new-file-size=100MiB", *args)
            ):
                self.fixture.commit("Install the rehearsal inputs", baseline_files)
            if checkpoint_baseline:
                self.fixture.checkpointed()
        self.authority = commit_writer.Authority(self.root)
        self.base = run_common.working_parents(self.root)[0]
        if initialize:
            self.authority.initialize(self.base, "recovery-rehearsal")
        self.timings = {}

    def stage(self, operation, task):
        start = time.monotonic()
        result = task()
        self.timings[operation] = round(time.monotonic() - start, 6)
        return result

    def producer(self, name, parent, *, content=None, observer=None, land=True, colocate=True):
        folder = self.root.parent / name
        self.fixture.jj(
            "workspace", "add", "--colocate" if colocate else "--no-colocate", "--name", name, "-r", parent, str(folder)
        )
        sid = "evidence-" + name
        source = self.root.parent / (sid + ".jsonl")
        source.write_text(
            json.dumps(
                {
                    "type": "user",
                    "timestamp": "2026-12-09T12:00:00Z",
                    "message": {"role": "user", "content": content or "Record " + name},
                }
            )
            + "\n"
        )
        sources = {sid: source}
        if observer:
            from capture_store import register_activity

            other = self.root.parent / (observer + ".jsonl")
            other.write_text(
                json.dumps({"type": "user", "message": {"role": "user", "content": "Following this workspace"}}) + "\n"
            )
            sources[observer] = other
            register_activity(commit_writer.Authority(folder), observer, other)
        relative = name + ".txt"
        (folder / relative).write_text(name + "\n")
        (folder / "unrelated.txt").write_text("another edit\n")
        out, err = io.StringIO(), io.StringIO()
        with contextlib.ExitStack() as stack:
            for k, v in paths(folder).items():
                stack.enter_context(mock.patch.object(sync, k, v))
            for k, v in {"running_session": sid, "own_transcript": True, "running_transcript": None}.items():
                stack.enter_context(mock.patch.object(sync, k, return_value=v))
            stack.enter_context(mock.patch.object(sync, "transcript_of", side_effect=lambda session: sources[session]))
            stack.enter_context(
                mock.patch.object(sync, "session_transcripts", side_effect=AssertionError("walked unrelated sessions"))
            )
            stack.enter_context(
                mock.patch.object(sync, "all_manifests", side_effect=AssertionError("walked all historical manifests"))
            )
            stack.enter_context(
                mock.patch.object(sync, "fetch_log", side_effect=AssertionError("contacted publication during commit"))
            )
            stack.enter_context(contextlib.redirect_stdout(out))
            stack.enter_context(contextlib.redirect_stderr(err))
            result = self.stage(
                "prepare-" + name, lambda: sync.run("commit", ["--only", relative, "-m", "Record " + name])
            )
        self.case.assertEqual(result, 0, err.getvalue() or out.getvalue())
        prepared = json.loads(out.getvalue().splitlines()[-1])
        self.case.assertEqual(prepared["state"], "prepared")
        self.case.assertEqual(prepared["integrity"]["status"], "pending-admission")
        self.case.assertNotIn("committed ", out.getvalue())
        self.case.assertIn("in the commit: " + relative, out.getvalue())
        self.case.assertEqual((folder / "unrelated.txt").read_text(), "another edit\n")
        run = run_common.Run(self.root, self.root / "llm-dlc/loop-summaries" / ("single-" + name))
        if not land:
            return folder, run
        landed = self.stage("land-" + name, lambda: landing.land(run, name))
        self.timings["writer-lock-" + name] = landed["timing"]["underWriterSeconds"]
        self.timings["writer-wait-" + name] = landed["timing"]["waitingForWriterSeconds"]
        self.case.assertEqual(landed["workspaceView"]["state"], "refreshed", landed)
        self.case.assertEqual(landed["integrity"]["status"], "passed")
        self.case.assertEqual(landed["integrity"]["errors"], 0)
        self.case.assertEqual(run_common.working_parents(self.root), [landed["commit"]])
        self.case.assertEqual(landing.land(run, name)["receipt"], landed["receipt"])
        receipt = self.authority.receipt(landed["submission"])
        (binding,) = receipt["evidence"]["bindings"]
        self.case.assertEqual(binding["session"], sid)
        self.case.assertEqual(receipt["producer"], sid)
        self.case.assertNotIn("unrelated.txt", receipt["paths"])
        sha = binding["sha256"]
        payload = CaptureStore().restore(sid, sha, binding["cutId"])[1]
        self.case.assertEqual(hashlib.sha256(payload).hexdigest(), sha)
        return folder, receipt, payload

    def land_two(self):
        folder, first, a = self.producer("first", self.base)
        self.case.assertEqual(self.fixture.run_checkpoint("--rev", first["after"])[0], 0)
        self.case.assertEqual(self.fixture.remote_ref("develop"), first["after"])
        self.case.assertEqual(self.fixture.puts, [])
        _, second, b = self.producer("second", first["after"])
        shutil.rmtree(folder)  # only the first disposable producer, after its durable acceptance
        self.case.assertEqual(self.fixture.puts, [])
        from factory.landing import writer_effects

        def drain_private():
            # writer_effects.work caps a single private-transfer pass at 5 s once one item finishes; under heavy disk
            # load the first transfer can exceed 5 s, so repeat until both deliveries settle within an overall limit.
            collected, deadline = [], time.monotonic() + 120
            for _ in range(4):
                if len(collected) >= 2 or time.monotonic() >= deadline:
                    break
                batch = writer_effects.work(
                    self.authority, "private-transfer", writer_effects.transfer, limit=2 - len(collected)
                )
                if not batch:
                    break
                collected.extend(batch)
            return collected

        private = self.stage("private-transfer", drain_private)
        self.case.assertEqual([row["state"] for row in private], ["done", "done"], private)
        with contextlib.closing(artifacts.Archive()) as archive:
            for receipt, plain in [(first, a), (second, b)]:
                (cut,) = receipt["evidence"]["bindings"]
                self.case.assertEqual(
                    gzip.decompress(archive.object_path("ordinary", cut["sha256"], "gzip").read_bytes()), plain
                )
        self.case.assertEqual(self.fixture.checkpointed(), second["after"])
        return [(first, a), (second, b)]


class Passes(unittest.TestCase):
    def setUp(self):
        self.ledger = self.enterContext(Ledger(Path(self.enterContext(tempfile.TemporaryDirectory())) / "test"))
        self.host = mock.Mock()
        self.host.ledger.side_effect = lambda: contextlib.nullcontext(self.ledger)
        self.host.effect_lock.side_effect = lambda: contextlib.nullcontext()
        self.host.mode.return_value = {"mode": "active", "generation": 1}

    def insert(self, consumer, i, **fields):
        return self.ledger.fact("test", "Sample", consumer, str(i), fields, [consumer])["id"]

    def test_public_transfer_retries_tls_drops_and_renews_its_budget_on_manual_retry(self):
        event = self.insert("public-transfer", 1)
        send = mock.Mock(side_effect=[ssl.SSLEOFError("lost response")] * 7 +
                         [ssl.SSLError("interrupted read"), {"verified": True}])
        with mock.patch.object(time, "time", return_value=1000) as clock:
            def attempt():
                receipt, = writer_effects.work(self.host, "public-transfer", send, event=event)
                return receipt["state"], receipt["try"]

            for n, delay in enumerate((2, 4, 8, 16, 32, 64), 1):
                self.assertEqual(attempt(), ("retry", n))
                self.assertEqual(self.ledger.status(event)[0]["due"], clock.return_value + delay)
                self.assertEqual(writer_effects.work(self.host, "public-transfer", send), [])
                clock.return_value += delay
            self.assertEqual(attempt(), ("blocked", 7))
            self.assertTrue(self.ledger.retry(event, "public-transfer"))
            self.assertEqual(attempt(), ("retry", 8))
            self.assertEqual(self.ledger.status(event)[0]["due"], clock.return_value + 2)
            clock.return_value += 2
            self.assertEqual(attempt(), ("done", 9))

    def test_public_transfer_caps_backoff_and_blocks_permanent_errors(self):
        import urllib.error
        from served_logs import RetryableRead

        event = self.insert("public-transfer", 1)
        for hint, delay in [(15, 15), (99999999, 600)]:
            error = RetryableRead("throttled")
            error.retry_after = hint
            with mock.patch.object(time, "time", return_value=1000):
                row, = writer_effects.work(self.host, "public-transfer", mock.Mock(side_effect=error), event=event)
                self.assertEqual(row["state"], "retry")
                self.assertEqual(self.ledger.status(event)[0]["due"], 1000 + delay)
                self.assertTrue(self.ledger.retry(event, "public-transfer"))
        cert = ssl.SSLCertVerificationError("invalid certificate")
        wrapped = RetryableRead("CDN response unavailable")
        wrapped.__cause__ = urllib.error.URLError(cert)
        for error in (ValueError("wrong bytes"), cert, urllib.error.URLError(cert), wrapped,
                      urllib.error.HTTPError("fixture", 403, "forbidden", {}, None)):
            row, = writer_effects.work(self.host, "public-transfer", mock.Mock(side_effect=error), event=event)
            self.assertEqual(row["state"], "blocked", row)
            self.assertFalse(row["result"]["retryable"])
            self.assertTrue(self.ledger.retry(event, "public-transfer"))

    def test_private_transfer_keeps_per_event_receipts_and_wakes_only_matching_assembly_waits(self):
        ledger = self.ledger
        self.insert("private-transfer", 1, evidence={"bindings": []})
        target = self.insert("private-transfer", 2, evidence={"bindings": [{"cutId": "sample"}]})
        self.insert("private-transfer", 3, evidence={"bindings": []})
        for i, detail in enumerate(({"upstreamEvent": target}, {"upstreamEvent": "other"}, {"reason": "offline"})):
            self.insert("metrics", i)
            lease = ledger.claim("metrics")
            ledger.settle(lease, "retry", detail, delay=3600)
        self.insert("metrics", 3)
        ledger.db.execute("UPDATE deliveries SET due=created+1800 WHERE consumer='metrics' AND tries=0")
        def deliver(event):
            if event["id"] == target:
                raise WriterError("awaiting verified private transfer for fixture")
            return writer_effects.transfer(event)
        result = writer_effects.work(self.host, "private-transfer", deliver, limit=64)
        self.assertEqual([r["state"] for r in result], ["done", "retry"])
        rows = ledger.db.execute("SELECT state,tries FROM deliveries WHERE consumer='private-transfer' ORDER BY rowid")
        self.assertEqual([tuple(r) for r in rows], [("done", 1), ("retry", 1), ("pending", 0)])
        times = [row[0] for row in ledger.db.execute("SELECT due FROM deliveries WHERE consumer='metrics' ORDER BY rowid")]
        self.assertEqual(times[0], 0)
        self.assertTrue(all(t > time.time() for t in times[1:]))

    def test_intake_is_bounded_and_group_waits_for_the_snapshot(self):
        for n in range(writer_effects.INTAKE_LIMIT + 2):
            self.insert("review-intake", n)
        self.insert("review", 1, payload={})
        with (mock.patch("writer_reviews.intake", return_value={}),
              mock.patch("writer_reviews.apply_batch", side_effect=lambda s, a, events: {e["id"]: {} for e in events})):
            first = writer_effects.maintenance(None, self.host)
            self.assertEqual(len(first), writer_effects.INTAKE_LIMIT)
            self.assertTrue(all(r["consumer"] == "review-intake" for r in first))
            # New arrivals do not move an existing window's release point.
            self.insert("review-intake", "later")
            second = writer_effects.maintenance(None, self.host)
            self.assertEqual([r["consumer"] for r in second], ["review-intake", "review-intake", "review"])
            third = writer_effects.maintenance(None, self.host)
            self.assertEqual([r["consumer"] for r in third], ["review-intake"])


class Workflows(unittest.TestCase):
    @cost("tool")
    def test_competing_watcher_landings_recover_one_receipt_each_and_attribute_only_the_producer(self):
        from concurrent.futures import ThreadPoolExecutor
        import threading

        host = Outage(self)
        _, left = host.producer("left", host.base, observer="passive-observer", land=False)
        _, right = host.producer("right", host.base, land=False, colocate=False)
        barrier = threading.Barrier(2)
        admit = commit_writer.Authority.admit

        def race(authority, *args, **kwargs):
            barrier.wait(timeout=8)
            return admit(authority, *args, **kwargs)

        def attempt(run, name):
            try:
                return landing.land(run, name)
            except run_common.Problem as error:
                return json.loads(str(error))

        with mock.patch.object(commit_writer.Authority, "admit", race), ThreadPoolExecutor(max_workers=2) as workers:
            jobs = [workers.submit(attempt, run, name) for run, name in ((left, "left"), (right, "right"))]
            answers = [job.result() for job in jobs]
        self.assertEqual(sorted(answer.get("landed", answer.get("state")) for answer in answers), ["accepted", "stale"])
        for run, name in ((left, "left"), (right, "right")):
            answer = landing.land(run, name)
            restored = commit_writer.Authority(host.root).receipt(answer["submission"])
            self.assertEqual(restored["producer"], "evidence-" + name)
            self.assertEqual(restored["descriptor"], answer["receipt"])
            if name == "left":
                self.assertEqual(
                    {b["session"] for b in restored["evidence"]["bindings"]}, {"evidence-left", "passive-observer"}
                )
        tip = subprocess.check_output(["git", "-C", str(host.root), "rev-parse", commit_writer.LINE], text=True).strip()
        self.assertEqual(host.authority.call("show", tip + ":left.txt"), b"left\n")
        self.assertEqual(host.authority.call("show", tip + ":right.txt"), b"right\n")

    @cost("tool")
    def test_watcher_lands_two_scoped_commits_while_the_publisher_is_offline(self):
        rehearsal = Outage(self)
        cuts = rehearsal.land_two()
        with rehearsal.authority.ledger() as ledger:
            self.assertEqual(rehearsal.authority.reconcile(ledger)["indexed"], 0)
            statuses = ledger.status()
            self.assertEqual(sum(row["kind"] == "CommitLanded" for row in statuses), 6)
            self.assertEqual([row["state"] for row in statuses if row["consumer"] == "checkpoint"], ["done", "done"])
        remote = subprocess.check_output(
            ["git", "--git-dir", str(rehearsal.fixture.remote), "rev-parse", "refs/heads/develop"], text=True
        ).strip()
        self.assertEqual(remote, cuts[-1][0]["after"])
        self.assertTrue(all(cut["state"] == "accepted" for cut, _ in cuts))


if __name__ == "__main__":
    unittest.main()
