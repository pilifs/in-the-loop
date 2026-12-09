import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

from capture_store import CaptureStore
from commit_writer import Authority, LINE, WriterError
from test_writer_workflows import Outage
import writer_polls
import writer_recovery
import run_record

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Recovery(unittest.TestCase):
    @cost("tool")
    def test_process_death_between_authority_and_sqlite_transactions(self):
        host = Outage(self)
        candidate = host.fixture.commit("Record the candidate", {"case": "retained\n"})
        args = [str(host.root), host.base, candidate, str(host.fixture.root.parent / "state")]
        code = """
import os,sys
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
from commit_writer import Authority,JOURNAL
from writer_ledger import Ledger
from test_promotion_records import paths
import sync
from writer_checks import Evidence
root,base,candidate,state,stage=sys.argv[1:]
with ExitStack() as stack:
 for name,value in (paths(Path(root))|{"STATE":Path(state)}).items():
  stack.enter_context(patch.object(sync,name,value))
 w=Authority(root)
 original=Authority.transaction
 def transaction(self,lines):
  original(self,lines)
  if stage=="intake" and any("/attempts/" in s for s in lines):os._exit(81)
  if stage=="accepted" and any(s.startswith("update "+JOURNAL+" ") for s in lines):os._exit(82)
 Authority.transaction=transaction
 if stage=="intake":
  w.request("cut",base,candidate,attempt="cut-attempt",policy=Evidence(w,sync.services()).policy(candidate))
 elif stage=="accepted":
  sync.run("writer",["resume","cut-attempt"])
 else:
  advance=Ledger.advance
  def committed(self,previous,descriptor,event,consumers):
   made=advance(self,previous,descriptor,event,consumers)
   if event["kind"]=="CommitLanded":os._exit(83)
   return made
  Ledger.advance=committed
  sync.run("writer",["reconcile"])
"""
        env = {**os.environ, "PYTHONPATH": str(Path(__file__).parent)}
        for stage, exitcode in (("intake", 81), ("accepted", 82), ("indexed", 83)):
            result = subprocess.run([sys.executable, "-c", code, *args, stage], env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, exitcode, result.stderr + result.stdout)
            if stage == "intake":
                self.assertIsNone(host.authority.receipt("cut"))
                self.assertEqual(host.authority.pending_receipt("cut")["attempts"][0]["state"], "recorded")
            elif stage == "accepted":
                self.assertEqual(host.authority.receipt("cut")["after"], candidate)
                with host.authority.ledger() as ledger:
                    self.assertEqual(ledger.status(), [])
        with host.authority.ledger() as ledger:
            self.assertEqual(host.authority.reconcile(ledger)["indexed"], 0)
            self.assertEqual(len(ledger.status()), 3)
            self.assertEqual({r["state"] for r in ledger.status()}, {"pending"})

    @cost("tool")
    def test_empty_host_restores_cuts_commands_and_stopped_polling_before_resume(self):
        host = Outage(self)
        cuts = host.land_two()
        original = host.authority
        writer_polls.configure(original, "armed")
        waiting = writer_polls.trigger(original, "first", 1, "completed-receipt")
        writer_polls.configure(original, "stopped")
        with original.ledger() as ledger:
            ledger.issue("recovery-rehearsal", "reserved-leg", "ContinueRun", "run/first", {"run": "first"}, ["launch"])
            ledger.answer("reserved-leg", "launch_unknown", {"state": "launch_unknown", "reservation": "one"})
            ledger.issue(
                "recovery-rehearsal", "previously-started", "ContinueRun", "run/second", {"run": "second"}, ["launch"]
            )
            ledger.answer("previously-started", "started", {"pid": 123456789, "state": "started"})
        controller = run_record.Run(host.root, "second")
        controller.update(
            loop={
                "pid": 123456789,
                "launchIntent": "previously-started",
                "processIdentity": {"boot": "another boot", "startTicks": 0},
            }
        )
        controller.message.write_text("Keep this person-authored continuation.\n")
        boundary = original.set_mode("paused")
        backup = host.root.parent / "durable-backup"
        record = writer_recovery.backup(original, backup)
        self.assertEqual(record["tip"], cuts[-1][0]["after"])
        with self.assertRaisesRegex(WriterError, "version"):
            original.set_mode("active", 2)
        self.assertEqual(original.mode(), boundary)
        empty = host.root.parent / "cold"
        empty.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=empty, check=True)
        fresh = Authority(empty)
        with mock.patch.dict(os.environ, {"ITL_ORIGINALS_HOME": str(host.root.parent / "cold-archive")}):
            restored = writer_recovery.restore(fresh, backup)
            self.assertEqual(restored["state"], "restored-paused")
            self.assertEqual(restored["uncertainLaunches"], ["previously-started"])
            self.assertEqual(run_record.Run(empty, "second").message.read_bytes(), controller.message.read_bytes())
            self.assertEqual(fresh.ref(LINE), record["tip"])
            for receipt, raw in cuts:
                (cut,) = receipt["evidence"]["bindings"]
                self.assertEqual(CaptureStore().restore(cut["session"], cut["sha256"], cut["cutId"])[1], raw)
            with fresh.ledger() as ledger:
                self.assertEqual(ledger.cursor(), record["cursor"])
                self.assertEqual(ledger.command("reserved-leg")["state"], "launch_unknown")
                self.assertEqual(ledger.command("previously-started")["state"], "launch_unknown")
                self.assertEqual(ledger.command(waiting["id"])["state"], "recorded")
                self.assertEqual(writer_polls.mode(ledger)["authority"], "stopped")
                before = ledger.status()
                ledger.rebuild()
                self.assertEqual(ledger.status(), before)
            self.assertEqual(writer_recovery.restore(fresh, backup)["state"], "already-restored")
            self.assertEqual(fresh.set_mode("active")["mode"], "active")
            with self.assertRaisesRegex(WriterError, "existing authority"):
                writer_recovery.restore(fresh, backup)


if __name__ == "__main__":
    unittest.main()
