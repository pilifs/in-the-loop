"""Regression tests for Phase 0 and Phase 1 local-commit-writer unblock fixes."""

import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest import mock

sys.path.append(str(Path(__file__).resolve().parents[2] / "jobs"))
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))

import assembly_capacity
import brief_queue
from commit_writer import LINE, WriterError
from cost_tier import cost  # noqa: E402
import proof_line
import queue_state
import run_common
import single_run
import sync
from sync_commands.writer import submit
from test_writer_workflows import Outage
import writer_commit
import writer_effects
import writer_outputs
import writer_runs
import writer_workspace


def _visible_heads(root: Path) -> set[str]:
    out = subprocess.check_output(
        ["jj", "--ignore-working-copy", "log", "--no-graph", "-r", "visible_heads()", "-T", 'commit_id ++ "\n"'],
        cwd=root,
        text=True,
    )
    return {line.strip() for line in out.splitlines() if line.strip()}


class WriterUnblock(unittest.TestCase):
    def test_setup_private_continue_and_stale_recorded_leg_supersession(self):
        host = Outage(self, baseline_files={"brief.md": "Setup brief\n"})
        root = host.root
        run = single_run.Run(root, "spring-01-setup")
        ws = "setup-ws"
        folder = root.parent / ws
        host.fixture.jj("workspace", "add", "--colocate", "--name", ws, "-r", host.base, str(folder))
        (folder / "setup-note.txt").write_text("pin and tasks\n")
        writer_workspace.jj(folder, "commit", "-m", "Private setup progress", snapshot=True)
        private_head = run_common.working_parents(folder)[0]

        # Advance canonical LINE while setup waits on its jobs.
        tip2 = host.fixture.commit("Collect setup jobs", {"collected.txt": "ok\n"})
        self.assertEqual(submit(sync.services(), host.authority, "collect-1", host.base, tip2)["state"], "accepted")
        writer_workspace.refresh(host.authority)
        self.assertEqual(run_common.working_parents(root), [tip2])

        run.update(
            name=run.name,
            session="sess-setup-1",
            workspace=ws,
            folder=str(folder),
            startRevision=host.base,
            landed=None,
            legs=[{"started": "2026-12-14T08:00:00Z", "base": host.base}],
            queue={"entry": "spring-01", "phase": "setup"},
        )
        args = SimpleNamespace(
            leg_id=None,
            queue_record=json.dumps({"entry": "spring-01", "phase": "setup"}),
            brief=None,
            start_revision=None,
            workspace=ws,
            prompt=None,
            effort="high",
            model="claude-opus-5-5",
            client="claude",
        )
        cmd = writer_runs.register(host.authority, sync.services(), run, args)
        self.assertEqual(cmd["payload"]["parent"], host.base)
        self.assertEqual(cmd["payload"].get("privateHead"), private_head)

        # Changing envelope on an unreserved recorded command must supersede and cancel it.
        args_updated = SimpleNamespace(**{**vars(args), "effort": "max"})
        cmd2 = writer_runs.register(host.authority, sync.services(), run, args_updated)
        self.assertNotEqual(cmd2["id"], cmd["id"])
        with host.authority.ledger() as ledger:
            self.assertEqual(ledger.command(cmd["id"])["state"], "cancelled")

        # After landing the private commits onto LINE, a subsequent register advances parent to LINE.
        land_ws = root.parent / "land-ws"
        host.fixture.jj("workspace", "add", "--colocate", "--name", "land-ws", "-r", tip2, str(land_ws))
        (land_ws / "setup-note.txt").write_text("pin and tasks\n")
        writer_workspace.jj(land_ws, "commit", "-m", "Land setup", snapshot=True)
        tip3 = run_common.working_parents(land_ws)[0]
        got3 = submit(sync.services(), host.authority, "land-setup", tip2, tip3)
        self.assertEqual(got3["state"], "accepted", got3)
        writer_workspace.refresh(host.authority)
        writer_workspace.jj(folder, "new", tip3, snapshot=True)
        cmd3 = writer_runs.register(host.authority, sync.services(), run, args_updated)
        self.assertNotEqual(cmd3["id"], cmd2["id"])
        self.assertEqual(cmd3["payload"]["parent"], tip3)
        self.assertIsNone(cmd3["payload"].get("privateHead"))
        with host.authority.ledger() as ledger:
            self.assertEqual(ledger.command(cmd2["id"])["state"], "cancelled")

    def test_brief_workflow_host_budget_released_on_end_stop_and_give_back(self):
        host = Outage(self, baseline_files={"brief.md": "Budget brief\n"})
        root = host.root
        state = root / "verification/.state"
        assembly_capacity.configure(state, dict(proof_line.DEFAULTS))
        qfile = root / queue_state.QUEUE
        qfile.parent.mkdir(parents=True, exist_ok=True)
        qfile.write_text(
            json.dumps(
                {
                    "version": 1,
                    "defaults": {},
                    "assembly": dict(proof_line.DEFAULTS),
                    "entries": [
                        {
                            "name": "brief-a",
                            "state": "setup",
                            "runs": {"setup": "brief-a-setup"},
                            "done": ["setup-start"],
                        }
                    ],
                }
            )
            + "\n"
        )
        run = single_run.Run(root, "brief-a-setup")
        args = SimpleNamespace(
            leg_id="leg-1",
            queue_record=json.dumps({"entry": "brief-a", "phase": "setup"}),
            brief=None,
            start_revision=host.base,
            workspace=None,
            prompt="Run setup",
        )
        cmd = writer_runs.register(host.authority, sync.services(), run, args)
        self.assertTrue(writer_runs.reserve(host.authority, run, cmd))
        self.assertIn("brief-a-setup", assembly_capacity.read(state)["controllers"])

        # Completing the leg immediately releases the host-budget controller slot.
        writer_runs.started(host.authority, run, cmd["id"], 999999)
        writer_runs.ended(host.authority, run, cmd["id"], 0)
        self.assertNotIn("brief-a-setup", assembly_capacity.read(state)["controllers"])

        # Stopping an unstarted launching reservation also releases the slot.
        args2 = SimpleNamespace(**{**vars(args), "leg_id": "leg-2"})
        cmd2 = writer_runs.register(host.authority, sync.services(), run, args2)
        self.assertTrue(writer_runs.reserve(host.authority, run, cmd2))
        self.assertIn("brief-a-setup", assembly_capacity.read(state)["controllers"])
        self.assertEqual(writer_runs.stop(host.authority, run), "cancelled")
        self.assertNotIn("brief-a-setup", assembly_capacity.read(state)["controllers"])

        # brief_queue.give_back also releases non-project Brief Workflow runs.
        self.assertIsNone(proof_line.HostBudget(root).reserve("brief-a-setup", "setup", dict(proof_line.DEFAULTS)))
        self.assertIn("brief-a-setup", assembly_capacity.read(state)["controllers"])
        brief_queue.give_back(root, queue_state.read(root)["entries"][0])
        self.assertNotIn("brief-a-setup", assembly_capacity.read(state)["controllers"])

    def test_refresh_identical_overlap_and_submit_auto_refreshes_integration_checkout(self):
        host = Outage(self, baseline_files={"shared.txt": "v1\n", "other.txt": "orig\n"})
        root = host.root
        # Advance LINE off-checkout while leaving integration @- at base.
        ws = root.parent / "side"
        host.fixture.jj("workspace", "add", "--colocate", "--name", "side", "-r", host.base, str(ws))
        (ws / "shared.txt").write_text("v2\n")
        writer_workspace.jj(ws, "commit", "-m", "Advance shared", snapshot=True)
        new_tip = run_common.working_parents(ws)[0]

        # Put byte-identical shared.txt and an unrelated dirty file in integration checkout.
        (root / "shared.txt").write_text("v2\n")
        (root / "other.txt").write_text("unrelated-edit\n")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            rc = sync.run("writer", ["submit", "--submission", "sub-1", "--expected", host.base, "--rev", new_tip])
        self.assertEqual(rc, 0, out.getvalue())
        payload = json.loads(out.getvalue())
        self.assertEqual(payload["state"], "accepted")
        self.assertEqual(payload["workspaceView"]["state"], "refreshed")
        self.assertEqual(run_common.working_parents(root), [new_tip])
        self.assertEqual((root / "shared.txt").read_text(), "v2\n")
        self.assertEqual((root / "other.txt").read_text(), "unrelated-edit\n")

        # A genuinely conflicting dirty edit is still refused by refresh.
        (ws / "shared.txt").write_text("v3\n")
        writer_workspace.jj(ws, "commit", "-m", "Advance shared again", snapshot=True)
        tip3 = run_common.working_parents(ws)[0]
        (root / "shared.txt").write_text("conflicting-local\n")
        self.assertEqual(submit(sync.services(), host.authority, "sub-2", new_tip, tip3)["state"], "accepted")
        with self.assertRaisesRegex(WriterError, "overlapping uncommitted edits: shared.txt"):
            writer_workspace.refresh(host.authority)

    @cost("tool")
    def test_preparation_abandon_stale_publish_cleanup_and_prune_heads(self):
        host = Outage(self, baseline_files={"a.txt": "v1\n"})
        root = host.root
        before_heads = _visible_heads(root)

        # Scratch preparation with abandon=True leaves zero dangling heads even after non-empty edits.
        with writer_commit.preparation(root, [host.base], sparse=("a.txt",), abandon=True) as folder:
            (folder / "a.txt").write_text("scratch-render\n")
            writer_workspace.jj(folder, "diff", "--name-only", snapshot=True)
        self.assertEqual(_visible_heads(root), before_heads)

        # writer_outputs.publish abandons its candidate when admit returns stale.
        real_admit = host.authority.admit

        def stale_once(attempt, evaluate, *, fence=None):
            req = host.authority.saved_attempt(attempt)
            return host.authority.pending(req, "stale", expected=req["before"], observed="0" * 40)

        with mock.patch.object(host.authority, "admit", side_effect=stale_once):
            with self.assertRaisesRegex(WriterError, '"state": "stale"'):
                writer_outputs.publish(
                    host.authority, sync.services(), "projection/test-stale", host.base, {"a.txt": b"v2\n"}, "Render metrics"
                )
        self.assertEqual(_visible_heads(root), before_heads)

        # Create an orphan undescribed non-working-copy head and verify prune-heads cleans it safely.
        orphan_dir = root.parent / "orphan-ws"
        host.fixture.jj("workspace", "add", "--colocate", "--name", "orphan-ws", "-r", host.base, str(orphan_dir))
        (orphan_dir / "a.txt").write_text("leaked\n")
        writer_workspace.jj(orphan_dir, "diff", snapshot=True)
        orphan_cid = subprocess.check_output(
            ["jj", "--ignore-working-copy", "log", "--no-graph", "-r", "@", "-T", "commit_id"],
            cwd=orphan_dir,
            text=True,
        ).strip()
        host.fixture.jj("workspace", "forget", "orphan-ws")
        self.assertIn(orphan_cid, _visible_heads(root))

        with contextlib.redirect_stdout(io.StringIO()) as dry_out:
            self.assertEqual(sync.run("writer", ["prune-heads", "--dry-run"]), 0)
        dry = json.loads(dry_out.getvalue())
        self.assertEqual([r["commit"] for r in dry["pruned"]], [orphan_cid])
        self.assertIn(orphan_cid, _visible_heads(root))

        with contextlib.redirect_stdout(io.StringIO()) as run_out:
            self.assertEqual(sync.run("writer", ["prune-heads"]), 0)
        pruned = json.loads(run_out.getvalue())
        self.assertEqual(pruned["count"], 1)
        self.assertEqual(_visible_heads(root), before_heads)
        self.assertIsNotNone(real_admit)

    @cost("tool")
    def test_integration_commit_retries_on_stale_and_abandons_stale_candidate(self):
        host = Outage(self, baseline_files={"a.txt": "v1\n", "b.txt": "v1\n"})
        root = host.root
        ws = root.parent / "concurrent"
        host.fixture.jj("workspace", "add", "--colocate", "--name", "concurrent", "-r", host.base, str(ws))
        (ws / "b.txt").write_text("from-maintenance\n")
        writer_workspace.jj(ws, "commit", "-m", "Render metrics", snapshot=True)
        maint_tip = run_common.working_parents(ws)[0]

        (root / "a.txt").write_text("from-watcher\n")
        real_submit = submit
        calls = []

        def stale_first(services, authority, submission, expected, candidate, **kwargs):
            calls.append((expected, candidate))
            if len(calls) == 1:
                self.assertEqual(real_submit(services, authority, "maint-race", host.base, maint_tip)["state"], "accepted")
            return real_submit(services, authority, submission, expected, candidate, **kwargs)

        with (
            mock.patch("capture_store.active_sources", return_value={}),
            mock.patch("sync_commands.writer.submit", side_effect=stale_first),
            contextlib.redirect_stdout(io.StringIO()) as out,
        ):
            rc = writer_commit.commit(sync.services(), host.authority, ["a.txt"], "Record watcher edit")
        self.assertEqual(rc, 0, out.getvalue())
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0][0], host.base)
        self.assertEqual(calls[1][0], maint_tip)
        # First stale candidate was abandoned and integration checkout sits on the accepted commit.
        self.assertNotIn(calls[0][1], _visible_heads(root))
        self.assertEqual(run_common.working_parents(root), [host.authority.ref(LINE)])
        self.assertEqual((root / "a.txt").read_text(), "from-watcher\n")
        self.assertEqual((root / "b.txt").read_text(), "from-maintenance\n")

    def test_interrupt_releases_lease_immediately_and_max_retries_blocks(self):
        host = Outage(self, baseline_files={"a.txt": "v1\n"})
        tip2 = host.fixture.commit("Update a", {"a.txt": "v2\n"})
        self.assertEqual(submit(sync.services(), host.authority, "sub-int", host.base, tip2)["state"], "accepted")
        with host.authority.ledger() as ledger:
            host.authority.reconcile(ledger)

        # KeyboardInterrupt inside handler releases the lease back to pending with tries preserved.
        with self.assertRaises(KeyboardInterrupt):
            writer_effects.work(host.authority, "notify", lambda e: (_ for _ in ()).throw(KeyboardInterrupt()))
        with host.authority.ledger() as ledger:
            row = ledger.db.execute("SELECT state, tries, expiry FROM deliveries WHERE consumer='notify'").fetchone()
            self.assertEqual((row["state"], row["tries"], row["expiry"]), ("pending", 0, None))

        # Manual --include-leased rescues a leased delivery immediately.
        with host.authority.ledger() as ledger:
            lease = ledger.claim("notify", seconds=300)
            self.assertIsNotNone(lease)
            event_id = lease["event"]["id"]
            self.assertFalse(ledger.retry(event_id, "notify"))
            self.assertTrue(ledger.retry(event_id, "notify", include_leased=True))
            row = ledger.db.execute(
                "SELECT state, expiry FROM deliveries WHERE event=? AND consumer='notify'", (event_id,)
            ).fetchone()
            self.assertEqual((row["state"], row["expiry"]), ("pending", None))

        # Hitting MAX_RETRIES on a non-transient error transitions to blocked instead of infinite retry.
        with mock.patch.object(writer_effects, "MAX_RETRIES", 3):
            r1 = writer_effects.work(
                host.authority, "notify", lambda e: (_ for _ in ()).throw(RuntimeError("boom"))
            )
            self.assertEqual((r1[0]["state"], r1[0]["try"]), ("retry", 2))
            with host.authority.ledger() as ledger:
                ledger.db.execute("UPDATE deliveries SET due=0 WHERE consumer='notify'")
            r2 = writer_effects.work(
                host.authority, "notify", lambda e: (_ for _ in ()).throw(RuntimeError("boom"))
            )
            self.assertEqual((r2[0]["state"], r2[0]["try"]), ("blocked", 3))
            self.assertEqual(r2[0]["result"]["maxRetries"], 3)


if __name__ == "__main__":
    unittest.main()
