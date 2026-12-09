"""Real local transfers with duplicated work, a conflicting object and a withdrawal during PUT."""

import contextlib
import gzip
import hashlib
import io
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

import sync
from test_writer_workflows import Outage
import writer_effects
import writer_publication
import writer_trace

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Transfers(unittest.TestCase):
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
