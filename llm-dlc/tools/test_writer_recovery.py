import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

from capture_store import CaptureStore
from commit_writer import Authority, JOURNAL, LINE, WriterError
import queue_state
import run_record
import single_run
import sync
from test_writer_workflows import Outage
from writer_ledger import Ledger
import writer_migration
import writer_polls
import writer_recovery
import writer_runs
import writer_workspace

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
        # Backup includes stream SQLite indexes cleanly without sidecars and verifies their integrity.
        stream_dbs = [p for p in (backup / "capture/streams").rglob("index.sqlite")]
        self.assertTrue(stream_dbs)
        self.assertEqual(list((backup / "capture/streams").rglob("*-journal")), [])
        corrupt_backup = host.root.parent / "corrupt-stream-backup"
        import shutil
        shutil.copytree(backup, corrupt_backup)
        bad_rel = str(stream_dbs[0].relative_to(backup))
        (corrupt_backup / bad_rel).write_bytes(b"corrupt sqlite index")
        desc = json.loads((corrupt_backup / "boundary.json").read_bytes())
        desc["files"][bad_rel] = writer_recovery.file_hash(corrupt_backup / bad_rel)
        (corrupt_backup / "boundary.json").write_text(json.dumps(desc, sort_keys=True) + "\n")
        with self.assertRaisesRegex(WriterError, "failed integrity check"):
            writer_recovery.verify_backup(original, corrupt_backup)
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

    @cost("tool")
    def test_pre_admission_rollback_verifies_backup_cancels_unstarted_launch_and_retires_refs(self):
        host = Outage(self, baseline_files={"brief.md": "# Approved brief\n"}, initialize=False)
        qpath = host.root / queue_state.QUEUE
        qpath.parent.mkdir(parents=True, exist_ok=True)
        qpath.write_text(
            json.dumps(
                {
                    "entries": [
                        {"name": "case-one", "copy": "brief.md", "source": "brief.md", "state": "queued", "done": []}
                    ]
                }
            )
        )
        sibling = host.root.parent / "sibling-ws"
        host.fixture.jj("workspace", "add", "--name", "sibling-ws", "-r", host.base, str(sibling))

        def cli(*arguments, expect=0):
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = sync.run("writer", list(arguments))
            self.assertEqual(code, expect, err.getvalue() or out.getvalue())
            return json.loads(out.getvalue()) if code == 0 else err.getvalue()

        cli("init", "--base", host.base, "--repository", "rollback-demo")
        cli("activate", "--version", "1")
        run = single_run.Run(host.root, "case-one")
        args = SimpleNamespace(
            leg_id="leg-1",
            queue_record=json.dumps({"entry": "case-one", "phase": "domain"}),
            brief=None,
            start_revision=host.base,
            prompt="Run once",
        )
        cmd = writer_runs.register(host.authority, sync.services(), run, args)
        self.assertEqual(cmd["state"], "recorded")
        cli("pause")
        backup = host.root.parent / "pre-admission-backup"
        cli("backup", "--to", str(backup))

        # A damaged backup is refused without mutating refs.
        tampered = host.root.parent / "tampered-backup"
        import shutil

        shutil.copytree(backup, tampered)
        (tampered / "events.sqlite").write_bytes(b"corrupt")
        err = cli("rollback", "--backup", str(tampered), expect=1)
        self.assertIn("damaged recovery file", err)
        self.assertIsNotNone(writer_workspace.configured(host.root))

        # An active (unpaused) writer is refused before touching refs.
        cli("activate", "--version", "1")
        err = cli("rollback", "--backup", str(backup), expect=1)
        self.assertIn("pause the local writer", err)
        cli("pause")
        fresh_backup = host.root.parent / "pre-admission-backup-2"
        cli("backup", "--to", str(fresh_backup))

        # Valid pre-admission rollback retires all four refs atomically, reconciles the unstarted launch,
        # preserves .git/itl-writer-v1/, and switches both integration and sibling workspaces back.
        receipt = cli("rollback", "--backup", str(fresh_backup))
        self.assertEqual(receipt["state"], "rolled-back")
        self.assertEqual(receipt["commit"], host.base)
        self.assertEqual(len(receipt["retiredRefs"]), 4)
        self.assertEqual([c["command"] for c in receipt["cancelledCommands"]], [cmd["id"]])
        self.assertEqual(len(receipt["supersededDeliveries"]), 1)
        self.assertIsNone(writer_workspace.configured(host.root))
        self.assertIsNone(writer_workspace.configured(sibling))
        self.assertEqual(writer_recovery.refs(host.authority), {})
        self.assertTrue((host.authority.directory / "events.sqlite").is_file())
        with host.authority.ledger() as ledger:
            self.assertEqual(ledger.command(cmd["id"])["state"], "cancelled")
            self.assertEqual(ledger.consumer_progress("launch")[0]["outstanding"], 0)
        self.assertEqual(cli("status")["mode"]["mode"], "uninitialized")

        # Reinstall over a rollback made by the original command. Both installations can
        # name the same brief and repository, but the later one approves the new bytes.
        head = host.fixture.commit("Revise the brief", {"brief.md": "# Revised brief\n"})
        args = ("init", "--base", head, "--repository", "rollback-demo")
        with mock.patch("writer_attention.record_report", side_effect=WriterError("import interrupted")):
            self.assertIn("import interrupted", cli(*args, expect=1))
        self.assertEqual(writer_recovery.refs(host.authority), {})
        with host.authority.ledger() as ledger:
            self.assertEqual(ledger.command(cmd["id"])["state"], "cancelled")

        # A lost ref transaction leaves a staged baseline, never a live partial installation.
        with mock.patch.object(Authority, "transaction", side_effect=WriterError("refs interrupted")):
            self.assertIn("refs interrupted", cli(*args, expect=1))
        self.assertIsNone(writer_workspace.configured(sibling))
        self.assertEqual(writer_recovery.refs(host.authority), {})
        (retired,) = host.authority.directory.glob("retired-*/events.sqlite")
        with Ledger(retired) as prior:
            self.assertEqual(prior.command(cmd["id"])["state"], "cancelled")
            self.assertEqual(prior.cursor(), receipt["retiredRefs"][JOURNAL])

        installed = cli(*args)
        self.assertEqual(installed["mode"]["mode"], "paused")
        self.assertEqual(cli(*args)["import"], installed["import"])
        self.assertEqual(cli("activate", "--version", "1")["tip"], head)
        self.assertEqual(writer_workspace.configured(sibling).baseline()["after"], head)
        journal = subprocess.check_output(["git", "-C", str(host.root), "rev-parse", JOURNAL], text=True).strip()
        with host.authority.ledger() as ledger:
            self.assertEqual(ledger.cursor(), journal)
            self.assertIsNone(ledger.command(cmd["id"]))
            self.assertEqual(ledger.status(), [])
            selected = ledger.selected("brief/case-one")
            self.assertEqual(selected["generation"], 1)
            decision = ledger.command(selected["command"])["payload"]
            self.assertEqual(writer_runs.brief_file(host.authority, decision).read_bytes(), b"# Revised brief\n")

    def test_reinstall_keeps_a_ledger_with_unfinished_work_in_place(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "events.sqlite"
            with Ledger(path) as ledger:
                baseline = {"id": "init", "kind": "WriterInitialized", "descriptor": "initial"}
                ledger.advance(None, "initial", baseline, [])
                ledger.issue("repo", "leg", "ContinueRun", "run/one", {}, ["launch"])
            with self.assertRaisesRegex(WriterError, "unretired commands"):
                writer_migration.archive_retired_ledger(path)
            with Ledger(path) as ledger:
                self.assertEqual(ledger.command("leg")["state"], "recorded")
                ledger.answer("leg", "cancelled", {})
            with self.assertRaisesRegex(WriterError, "unsettled effects"):
                writer_migration.archive_retired_ledger(path)
            self.assertEqual(list(path.parent.glob("retired-*")), [])

    def test_pre_admission_rollback_refuses_after_admitted_commit_or_in_flight_launch(self):
        # 1. Refuses once a ContinueRun has already been reserved (state=launching).
        host1 = Outage(self, baseline_files={"brief.md": "# Brief\n"}, initialize=False)
        qpath = host1.root / queue_state.QUEUE
        qpath.parent.mkdir(parents=True, exist_ok=True)
        qpath.write_text(
            json.dumps(
                {"entries": [{"name": "c1", "copy": "brief.md", "source": "brief.md", "state": "queued", "done": []}]}
            )
        )
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(sync.run("writer", ["init", "--base", host1.base, "--repository", "rb-inflight"]), 0)
            self.assertEqual(sync.run("writer", ["activate", "--version", "1"]), 0)
        run = single_run.Run(host1.root, "c1")
        args = SimpleNamespace(
            leg_id="leg-1", queue_record=json.dumps({"entry": "c1", "phase": "domain"}),
            brief=None, start_revision=host1.base, prompt="Run",
        )
        cmd = writer_runs.register(host1.authority, sync.services(), run, args)
        self.assertTrue(writer_runs.reserve(host1.authority, run, cmd))
        host1.authority.set_mode("paused")
        backup1 = host1.root.parent / "backup-inflight"
        writer_recovery.backup(host1.authority, backup1)
        with self.assertRaisesRegex(WriterError, "in state launching"):
            writer_recovery.rollback(sync.services(), host1.authority, backup1)
        self.assertIsNotNone(writer_workspace.configured(host1.root))

        # 2. Refuses after a commit has been admitted on the canonical line.
        host2 = Outage(self)
        host2.producer("admitted", host2.base)
        host2.authority.set_mode("paused")
        backup2 = host2.root.parent / "backup-admitted"
        writer_recovery.backup(host2.authority, backup2)
        with self.assertRaisesRegex(WriterError, "four baseline writer refs|non-baseline|canonical line"):
            writer_recovery.rollback(sync.services(), host2.authority, backup2)
        self.assertIsNotNone(writer_workspace.configured(host2.root))


if __name__ == "__main__":
    unittest.main()
