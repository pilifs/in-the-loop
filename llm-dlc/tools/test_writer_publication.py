"""Real local transfers with duplicated work, a conflicting object and a withdrawal during PUT."""

import contextlib
import fcntl
import gzip
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

from factory.older import sync
import artifacts
import promotion
import served_logs
from test_writer_workflows import Outage
from factory.landing import writer_effects
from factory.landing import writer_publication
from factory.landing import writer_trace

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Transfers(unittest.TestCase):
    def test_served_response_is_streamed_and_truncation_cannot_verify(self):
        from types import SimpleNamespace
        data = b'{"ok":true}\n' * 50000
        packed = gzip.compress(data)
        sha = hashlib.sha256(data).hexdigest()

        class Response(io.BytesIO):
            status = 200

            @property
            def length(self):
                return len(packed) - self.tell()

            def read(self, size=-1):
                if size < 0:
                    raise AssertionError("unbounded read")
                return super().read(size)

        slot = SimpleNamespace(record={})
        with mock.patch.object(served_logs.transfers, "budget") as budget, mock.patch.object(
                served_logs.urllib.request, "urlopen", side_effect=[Response(packed), Response(packed[:-4])]):
            budget.return_value.admit.return_value = contextlib.nullcontext(slot)
            url = served_logs.log_url("fixture", sha)
            self.assertEqual(served_logs.verified_length(url, sha, cdn_folder=lambda: None), len(data))
            self.assertEqual(slot.record["bytes"], len(packed))
            with self.assertRaises(served_logs.RetryableRead):
                served_logs.verified_length(url, sha, cdn_folder=lambda: None)

    @cost("tool")
    def test_batch_reuses_remote_observation_and_finishes_independent_work_during_backoff(self):
        run = Outage(self, initialize=False)
        fixture = run.fixture
        files = {}
        with contextlib.closing(artifacts.Archive()) as archive:
            for n in range(4):
                sid = f"session-{n}"
                data = json.dumps({"record": n}).encode() + b"\n"
                sha = hashlib.sha256(data).hexdigest()
                path = sync.log_path(sid, sha)
                path.parent.mkdir(parents=True)
                path.write_bytes(gzip.compress(data))
                archive.seal_log(path, sha, f"traces/{sid}/log", session=sid)
                files[f"llm-dlc/traces/{sid}/manifest.json"] = json.dumps({"log": {"sha256": sha}, "logs": {sha: {}}})
        head = fixture.commit("Manifest-only sessions", files)
        fixture.checkpointed()
        run.authority.initialize(head, "batch-rehearsal")
        base = fixture.remote_ref("main")
        attempts = []
        send = promotion._send

        def locked_push(*args):
            with (sync.STATE / "checkpoints" / "lock").open("ab") as lock:
                with self.assertRaises(BlockingIOError):
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return send(*args)

        def reset_once(key, path):
            with (sync.STATE / "checkpoints" / "lock").open("ab") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            attempts.append(key)
            if len(attempts) == 1:
                raise ConnectionResetError("before PUT")
            fixture.put(key, path)

        with (mock.patch.object(sync, "put_log", reset_once),
              mock.patch.object(promotion, "_send", locked_push),
              mock.patch.object(served_logs, "verified_length", wraps=served_logs.verified_length) as checks,
              mock.patch.object(sync, "workspace_roots", wraps=sync.workspace_roots) as roots):
            code, out, err = fixture.run_release("--rev", head)
        self.assertEqual(code, 0, out + err)
        self.assertEqual((attempts[0], len(attempts)), (attempts[-1], 5))
        self.assertEqual(len(set(fixture.puts)), 4)
        self.assertEqual(checks.call_count, 9)  # five existence probes and four full readbacks
        self.assertLessEqual(roots.call_count, 4)  # reviews and withdrawal checks only
        work = fixture.state_of(base, head)["work"]
        self.assertEqual((work["published"], work["facts"], work["puts"]), (4, 4, 4))
        self.assertEqual(subprocess.check_output(["git", "--git-dir", str(fixture.remote), "rev-parse", "main"],
                                                 text=True).strip(), head)

    @cost("tool")
    def test_manifest_only_trace_needs_private_receipt_and_working_restore_before_publication(self):
        run = Outage(self, initialize=False)
        sid = "side-session"
        data = b'{"entry":"side"}\n'
        sha = hashlib.sha256(data).hexdigest()
        fixture = run.fixture
        path = sync.log_path(sid, sha)
        path.parent.mkdir(parents=True)
        path.write_bytes(gzip.compress(data))
        head = fixture.commit("Session with no trailer", {f"llm-dlc/traces/{sid}/manifest.json":
                       json.dumps({"log": {"sha256": sha}, "logs": {sha: {}}})})
        fixture.checkpointed()
        run.authority.initialize(head, "manifest-test")
        self.assertEqual(fixture.run_release("--rev", head, "--queue")[0], 1)
        base = fixture.remote_ref("main")
        doc = promotion.inventory(sync.services(), base, head)
        self.assertTrue(any("no verified private" in problem for problem in doc["open"]), doc["open"])
        # Only a documented failure with no outputs can explain an absent input.
        original = {"id": "lost", "kind": "job-outputs", "state": "missing_input",
                    "access": "ordinary", "job": None, "session": sid}
        custody = {"occurrences": [original, dict(original, id="empty", absence="failed job reported no outputs")],
                   "jobs": 0, "gaps": [], "unverified": ["lost (unexplained missing input)"], "by_kind": {}}
        with mock.patch.object(promotion.promotion_records, "originals", return_value=custody):
            held = promotion.inventory(sync.services(), base, head)
        self.assertEqual(held["held"]["originals"], {"open": 1, "recorded-absent": 1})
        with contextlib.closing(artifacts.Archive()) as archive:
            receipt = archive.seal_log(path, sha, "traces/side/log", session=sid)
            archive.upload()
        traces = promotion.inventory(sync.services(), base, head)["members"]["traces"]
        self.assertEqual(traces[0]["private"]["digest"]["occurrence"], receipt["id"])
        self.assertEqual(promotion.promotion_records.restore_sample(traces), [sha])
        stored = Path(fixture.tmp.name) / "store" / artifacts.BUCKETS["ordinary"] / artifacts.object_key(sha, "gzip")
        stored.write_bytes(b"truncated")
        code, _, err = fixture.run_release("--rev", head, "--queue")
        self.assertEqual(code, 1)
        self.assertIn("private restore", err)
        self.assertEqual(fixture.puts, [])
        self.assertEqual(subprocess.check_output(["git", "--git-dir", str(fixture.remote), "rev-parse", "refs/heads/main"],
                                                  text=True).strip(), base)

    def prepare(self, content=None):
        run = Outage(self)
        _, receipt, data = run.producer("first", run.base, content=content)
        private = writer_effects.work(run.authority, "private-transfer", writer_effects.transfer)
        self.assertEqual(private[0]["state"], "done", private)
        run.fixture.checkpointed()
        code, out, err = run.fixture.run_release("--rev", receipt["after"], "--queue")
        self.assertEqual(code, 0, err + out)
        self.assertEqual(run.fixture.puts, [])
        with run.authority.ledger() as ledger:
            e = ledger.claim("public-transfer", now=1, seconds=5)["event"]
        return run, receipt, data, e

    @cost("tool")
    def test_scoped_policy_correction_publishes_its_own_content_address(self):
        from capture_store import CaptureStore

        value = "198.51." + "100.46"
        run, receipt, original, event = self.prepare("Synthetic correction " + value)
        self.assertNotIn(value.encode(), original)
        sid, named = event["session"], event["digest"]
        (binding,) = receipt["evidence"]["bindings"]
        capture = CaptureStore()
        source = run.root.parent / (sid + ".jsonl")
        fixture_decisions = {sync.ALLOWLIST.name: {"fixture": {"kind": "public-ip", "value": value}}}
        with (
            mock.patch.object(sync, "decisions_at", return_value=fixture_decisions),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            cut, observed, corrected = capture.capture(
                source, sid, binding["stream"], sync.Redactor(at=receipt["after"])
            )
            self.assertNotEqual(cut["sha256"], named)
            self.assertIn(value.encode(), corrected)
            result = writer_publication.publish(sync.services(), run.authority, event)
            again = writer_publication.publish(sync.services(), run.authority, event)
        self.assertEqual(result["sha256"], again["sha256"])
        self.assertEqual(len(run.fixture.puts), 1)
        held = run.fixture.cdn / "raw-traces" / sid
        self.assertFalse((held / (named + ".jsonl.gz")).exists())
        remote = gzip.decompress((held / (cut["sha256"] + ".jsonl.gz")).read_bytes())
        self.assertEqual((remote, hashlib.sha256(remote).hexdigest()), (corrected, result["sha256"]))
        self.assertEqual(capture.restore(sid, named, binding["cutId"])[1], original)
        self.assertEqual(
            subprocess.check_output(
                ["git", "-C", str(run.root), "rev-parse", "refs/itl/writer/v1/line"], text=True
            ).strip(),
            receipt["after"],
        )
        self.observation = {
            k: result[k] for k in ("named", "sha256", "bytes", "cutId", "locallyAvailableAt", "verifiedAt")
        }
        self.observation.update(
            safeAt=observed["safeAt"],
            sealedAt=observed["sealedAt"],
            recordsRedacted=observed["recordsRedacted"],
            bytesHashed=observed["bytesHashed"],
            verifiedTransfers=len(run.fixture.puts),
        )
        removed = []

        def drop(session, name):
            self.assertEqual(session, sid)
            (held / (name + ".jsonl.gz")).unlink(missing_ok=True)

        with (
            mock.patch.object(sync, "delete_log", side_effect=drop),
            mock.patch.object(sync, "purge_url", side_effect=removed.append),
        ):
            writer_publication.mark_withdrawal(sid, named, "synthetic-watcher-receipt")
            writer_publication.retract(sync.services(), sid, named, [result["sha256"]])
            with self.assertRaisesRegex(ValueError, "withdrawal"):
                writer_publication.publish(sync.services(), run.authority, event)
        self.assertEqual(len(set(removed)), 2)
        self.assertFalse((held / (result["sha256"] + ".jsonl.gz")).exists())
        self.observation["verifiedPurges"] = len(set(removed))

    @cost("tool")
    def test_lost_ack_after_conditional_create_is_reconciled_by_readback(self):
        run, receipt, data, event = self.prepare()
        services = sync.services()
        with contextlib.redirect_stdout(io.StringIO()):
            wrote = writer_publication.publish(services, run.authority, event)
            self.assertEqual(wrote["bytes"], len(data))
            replay = writer_effects.work(
                run.authority, "public-transfer", lambda e: writer_publication.publish(services, run.authority, e)
            )
        self.assertEqual(replay[0]["state"], "done", replay)
        self.assertEqual(len(run.fixture.puts), 1)
        remote = subprocess.check_output(
            ["git", "--git-dir", str(run.fixture.remote), "rev-parse", "refs/heads/main"], text=True
        ).strip()
        self.assertNotEqual(remote, receipt["after"])
        doc = writer_trace.lookup(services, receipt["after"])
        self.assertEqual(doc["state"], "available")
        self.assertEqual(doc["bindings"][0]["representation"], wrote["sha256"])
        with run.authority.ledger() as ledger:
            before = ledger.status()
            self.assertGreater(ledger.rebuild(), 0)
            self.assertEqual(ledger.status(), before)
        self.assertEqual(len(run.fixture.puts), 1)

    @cost("tool")
    def test_retry_after_accepted_put_and_resume_after_remote_main_advanced(self):
        from factory.landing.writer_ledger import Ledger
        run, receipt, _, event = self.prepare()
        head = receipt["after"]
        fact = Ledger.fact

        def lose_put_answer(key, path):
            run.fixture.put(key, path)
            raise ConnectionResetError("lost PUT response")

        def interrupt(ledger, repository, kind, *args, **kwargs):
            if kind == "MainAdvanced":
                raise KeyboardInterrupt()
            return fact(ledger, repository, kind, *args, **kwargs)

        with mock.patch.object(sync, "put_log", lose_put_answer), mock.patch.object(Ledger, "fact", interrupt):
            with self.assertRaises(KeyboardInterrupt):
                run.fixture.run_release("--rev", head)
        self.assertEqual(run.fixture.remote_ref("main"), head)
        with mock.patch.object(promotion, "push", side_effect=AssertionError("pushed twice")):
            code, out, err = run.fixture.run_release("--rev", head)
        self.assertEqual(code, 0, out + err)
        self.assertEqual(len(run.fixture.puts), 1)
        with run.authority.ledger() as ledger:
            self.assertEqual(ledger.command(event["command"])["state"], "completed")
            self.assertEqual({r["state"] for r in ledger.lookup(command=event["command"], deliveries=True)}, {"done"})
        self.assertEqual(subprocess.check_output(["git", "--git-dir", str(run.fixture.remote), "rev-parse", "main"],
                                                 text=True).strip(), head)

    @cost("tool")
    def test_wrong_bytes_are_preserved_and_withdrawal_during_put_removes_the_served_copy(self):
        run, receipt, data, event = self.prepare()
        sid, sha = event["session"], event["digest"]
        remote = run.fixture.cdn / "raw-traces" / sid / (sha + ".jsonl.gz")
        remote.parent.mkdir(parents=True)
        wrong = gzip.compress(b"unrelated fixture bytes")
        remote.write_bytes(wrong)
        with self.assertRaisesRegex(ValueError, "integrity failure"):
            writer_publication.publish(sync.services(), run.authority, event)
        self.assertEqual(remote.read_bytes(), wrong)
        remote.unlink()

        def put_then_withdraw(key, path):
            run.fixture.put(key, path)
            writer_publication.mark_withdrawal(sid, sha, "disposable-policy-decision")

        purge = []
        with (
            mock.patch.object(sync, "put_log", side_effect=put_then_withdraw),
            mock.patch.object(sync, "delete_log", side_effect=lambda *_: remote.unlink(missing_ok=True)),
            mock.patch.object(sync, "purge_url", side_effect=purge.append),
            self.assertRaisesRegex(ValueError, "withdrawal"),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            writer_publication.publish(sync.services(), run.authority, event)
        self.assertFalse(remote.exists())
        self.assertEqual(len(purge), 1)
        self.assertEqual(writer_trace.lookup(sync.services(), receipt["after"])["state"], "withdrawn")
        remote_main = subprocess.check_output(
            ["git", "--git-dir", str(run.fixture.remote), "rev-parse", "refs/heads/main"], text=True
        ).strip()
        self.assertNotEqual(remote_main, receipt["after"])

    def remote_main(self, run):
        return subprocess.check_output(["git", "--git-dir", str(run.fixture.remote), "rev-parse", "main"],
                                       text=True).strip()

    @cost("tool")
    def test_existing_original_wins_over_a_correction_and_an_expired_alias(self):
        from capture_store import CaptureStore

        run, _, data, event = self.prepare()
        s = sync.services()
        base = run.fixture.remote_ref("main")
        sid, sha = event["session"], event["digest"]
        old = hashlib.sha256(b"old rendition").hexdigest()
        promotion.record_publication(s, sid, sha, "resealed", **{"as": promotion.qualified(old)})
        promotion.record_publication(s, sid, old, "unpublished", url=sync.log_url(sid, old))
        path = run.fixture.cdn / "raw-traces" / sid / (sha + ".jsonl.gz")
        path.parent.mkdir(parents=True)
        path.write_bytes(gzip.compress(data))
        with mock.patch.object(CaptureStore, "rendition", return_value={"sha256": old}), \
             mock.patch.object(CaptureStore, "assemble", side_effect=AssertionError("second rendition")):
            answer = writer_publication.publish(s, run.authority, event)
        self.assertEqual((answer["sha256"], answer["bytes"], answer["puts"]), (sha, len(data), 0))
        self.assertEqual(run.fixture.puts, [])
        self.assertEqual(promotion.publications(s)[sid, promotion.qualified(sha)]["disposition"], "public")
        self.assertEqual(promotion.publications(s)[sid, promotion.qualified(old)]["disposition"], "unpublished")
        self.assertEqual(self.remote_main(run), base)

    @cost("tool")
    def test_a_later_request_archives_reused_facts_from_an_interrupted_release(self):
        run, receipt, _, event = self.prepare()
        s = sync.services()
        first = writer_publication.publish(s, run.authority, event)
        _, second, _ = run.producer("second", receipt["after"])
        writer_effects.work(run.authority, "private-transfer", writer_effects.transfer)
        head = run.fixture.checkpointed()
        self.assertEqual(head, second["after"])
        unrelated = promotion.record_publication(s, "other", first["sha256"], "public", url="https://example.invalid/")
        code, out, err = run.fixture.run_release("--rev", head)
        self.assertEqual(code, 0, out + err)
        facts, report = promotion.sealed_facts(s)
        self.assertEqual(report["unreadable"], [])
        self.assertNotIn(unrelated, facts["publications"])
        self.assertEqual({r["session"] for r in facts["publications"]}, {first["session"], "evidence-second"})
        self.assertEqual(len(run.fixture.puts), 2)
        self.assertEqual(self.remote_main(run), head)

    @cost("tool")
    def test_workspace_withhold_precedes_ordinary_custody_preflight_for_only_that_digest(self):
        from test_promotion_records import SESSION, LOG

        run = Outage(self, initialize=False)
        fixture = run.fixture
        head = fixture.ready(stored=False)
        run.authority.initialize(head, "preflight")
        manifest = sync.manifest_path(SESSION)
        current = json.loads(manifest.read_text())
        current["logs"][LOG]["withdrawn"] = "withheld in this disposable workspace"
        manifest.write_text(json.dumps(current))
        code, out, err = fixture.run_release("--rev", head, "--dry-run")
        self.assertEqual(code, 0, err)
        self.assertIn("0 thing(s) above would block", out)
        self.assertEqual(promotion.publications(sync.services()), {})
        code, out, err = fixture.run_release("--rev", head)
        self.assertEqual(code, 0, out + err)
        self.assertEqual(fixture.puts, [])
        self.assertEqual(promotion.publications(sync.services())[SESSION, promotion.qualified(LOG)]["disposition"], "withdrawn")
        self.assertEqual(self.remote_main(run), head)

    def test_without_a_terminal_nobody_promotes_whether_or_not_an_agent_is_marked(self):
        for marked in (True, False):  # False: a timer or a service, which no client marks
            services = mock.Mock()
            services.state.person_at_terminal.return_value, services.state.in_agent_session.return_value = False, marked
            services.traces.rehearsal_state.return_value = None
            with (self.subTest(marked=marked), mock.patch.object(promotion, "_release") as release,
                  self.assertRaisesRegex(writer_publication.WriterError, "at their own terminal")):
                writer_publication.release(services, None, "develop", None, False)
            release.assert_not_called()

    @cost("tool")
    def test_recovery_after_git_accepts_uses_the_original_request_even_when_preflight_would_fail(self):
        run, receipt, _, event = self.prepare()
        head = receipt["after"]
        code, _, err = run.fixture.run_release("--rev", head, "--skip-tests", "different selection")
        self.assertEqual(code, 1)
        self.assertIn("test selection differs", err)
        self.assertFalse(run.fixture.puts)
        with run.authority.ledger() as ledger:
            command = ledger.command(event["command"])
        for state in ({"id": "unrelated", "tree": command["payload"]["tree"]},
                      {"id": command["payload"]["promotion"], "tree": "wrong"}):
            with self.assertRaisesRegex(ValueError, "frozen request"):
                writer_publication._resume(command, None, state)
        push = promotion.push

        def lost(*args, **kwargs):
            self.assertTrue(push(*args, **kwargs)[0])
            raise KeyboardInterrupt()

        with mock.patch.object(promotion, "push", lost), self.assertRaises(KeyboardInterrupt):
            run.fixture.run_release("--rev", head)
        self.assertEqual(self.remote_main(run), head)
        with mock.patch.object(promotion, "inventory", side_effect=AssertionError("re-froze an accepted release")), \
             mock.patch.object(promotion, "push", side_effect=AssertionError("repeated push")):
            with mock.patch.object(promotion.promotion_records, "seal", side_effect=KeyboardInterrupt), \
                 self.assertRaises(KeyboardInterrupt):
                run.fixture.run_release("--rev", head)
            base = command["payload"]["base"]
            self.assertNotEqual(run.fixture.state_of(base, head)["stage"], "promoted")
            code, out, err = run.fixture.run_release("--rev", head)
        self.assertEqual(code, 0, out + err)
        with run.authority.ledger() as ledger:
            self.assertEqual(ledger.command(event["command"])["state"], "completed")
        self.assertEqual(len(run.fixture.puts), 1)

    # guards: esc-e9b87a7122e64eacbba88a39004beb1e
    @cost("tool")
    def test_a_source_only_job_needs_verified_evidence_of_the_same_empty_failure(self):
        run = Outage(self, initialize=False)
        fixture = run.fixture
        head = fixture.commit("Source for a later job", {"work.txt": "source"})
        fixture.checkpointed()
        run.authority.initialize(head, "later-job")
        base = self.remote_main(run)
        s = sync.services()

        def empty_failure(job, attempt_id):
            meta = {"job": job, "attempt": 1, "source": {"commit": head}}
            missing = archive.missing("job-outputs", f"{job}/outputs", "no output", notes={"attemptId": "first"}, **meta)
            data = {"id": job, "status": "failed", "outputs": [], "sourceCommit": head,
                    "attempt": {"id": attempt_id}, "originals": {"attempt": 1, "occurrences": {"outputs": missing["id"]}}}
            record = Path(fixture.tmp.name) / f"{job}.json"
            record.write_text(json.dumps(data))
            return missing["id"], archive.capture(record, "job-result", f"{job}/result.json", **meta)

        with contextlib.closing(artifacts.Archive()) as archive:
            # Both receipts name their own output and attempt number. Only one matches its attempt ID.
            wrong, other = empty_failure("another", "second")
            missing, receipt = empty_failure("later", "first")
            self.assertIsNone(promotion.promotion_records._failed_attempt(archive, missing))
            archive.upload()
            spool = archive.object_path("ordinary", receipt["raw"]["sha256"], "gzip")

        def member(doc, oid):
            return next(o for o in doc["members"]["originals"] if o["occurrence"] == oid)

        def unexplained(doc, oid):
            row = member(doc, oid)
            self.assertEqual((row["custody"], row["bytes"]), ("missing_input", "open"))
            self.assertNotIn("absence", row)
            self.assertNotIn("absenceReceipt", row)
            self.assertIn(f"original {oid} (job-outputs, unexplained missing input)", doc["open"])

        doc = promotion.inventory(s, base, head)
        self.assertEqual(member(doc, other["id"])["bytes"], "verified")
        unexplained(doc, wrong)
        item = member(doc, missing)
        self.assertEqual((item["custody"], item["bytes"], item["absence"], item["absenceReceipt"]),
                         ("missing_input", "recorded-absent", "failed job reported no outputs", receipt["id"]))
        self.assertFalse(any(f"original {missing} " in reason for reason in doc["open"]))
        self.assertEqual(doc["held"]["originals_by_kind"]["job-outputs"], {"not_produced": 1, "missing_input": 1})
        seed = Path(fixture.tmp.name) / "seed"
        originals = promotion.promotion_records.originals(s, promotion.promotion_records.frozen(s, base, head),
                                                         head, traces=[], seed_spool=seed)
        self.assertEqual(originals["unverified"], [f"{wrong} (job-outputs, unexplained missing input)"])
        self.assertEqual(originals["by_kind"]["job-outputs"], {"not_produced": 1, "missing_input": 1})
        seeded, = seed.rglob("*.gz")
        self.assertEqual(hashlib.sha256(gzip.decompress(seeded.read_bytes())).hexdigest(), receipt["raw"]["sha256"])
        spool.chmod(0o600)
        spool.write_bytes(gzip.compress(b"{}"))
        damaged = promotion.inventory(s, base, head)
        unexplained(damaged, missing)
        unexplained(damaged, wrong)
        self.assertEqual(damaged["held"]["originals_by_kind"]["job-outputs"], {"missing_input": 2})

    @cost("tool")
    def test_a_fence_during_the_test_gate_stops_a_previously_verified_delivery(self):
        run, receipt, _, event = self.prepare()
        base = self.remote_main(run)
        gate = promotion.gate

        def withdraw(*args):
            result = gate(*args)
            writer_publication.mark_withdrawal(event["session"], event["digest"], "verified-copy")
            return result

        with mock.patch.object(promotion, "gate", withdraw):
            code, out, err = run.fixture.run_release("--rev", receipt["after"])
        self.assertNotEqual(code, 0, out + err)
        self.assertEqual(self.remote_main(run), base)
        self.assertIsNone(run.fixture.remote_tag(receipt["after"])[0])
        self.assertEqual(len(run.fixture.puts), 1)

    @cost("tool")
    def test_subsumed_checkpoint_keeps_the_individual_transition_unconfirmed(self):
        run = Outage(self)
        _, first, _ = run.producer("first", run.base)
        self.assertEqual(run.fixture.run_checkpoint("--rev", first["after"], "--queue")[0], 0)
        _, second, _ = run.producer("second", first["after"])
        # Another writer publishes a later revision before this pending request sends anything.
        subprocess.run(
            ["git", "-C", str(run.root), "push", "origin", second["after"] + ":refs/heads/develop"],
            check=True,
            capture_output=True,
        )
        with contextlib.redirect_stdout(io.StringIO()):
            (done,) = writer_effects.work(
                run.authority,
                "checkpoint",
                lambda e: writer_publication.checkpoint_effect(sync.services(), run.authority, e),
            )
        self.assertEqual((done["result"]["state"], done["result"]["individualTransition"]), ("subsumed", "unconfirmed"))
        self.assertEqual(run.fixture.remote_ref(), second["after"])


if __name__ == "__main__":
    unittest.main()
