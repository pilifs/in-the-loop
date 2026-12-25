"""Regression tests for Phase 0 and Phase 1 local-commit-writer unblock fixes."""

import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import threading
from types import SimpleNamespace
import unittest
from unittest import mock

sys.path.append(str(Path(__file__).resolve().parents[2] / "jobs"))
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))

import artifacts
import assembly_capacity
from factory.briefs import brief_queue
from factory.landing.commit_writer import LINE, WriterError
from cost_tier import cost  # noqa: E402
from factory.briefs import machine_budget
from factory.briefs import queue_state
import run_common
from factory.briefs import single_run
from factory.older import sync
from factory.older.sync_commands.writer import submit
from test_writer_workflows import Outage
from factory.landing import writer_commit
from factory.landing import writer_effects
from factory.landing import writer_outputs
from factory.briefs import writer_runs
from factory.landing import writer_workspace
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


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
            model="claude-opus-5-6",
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

        # Losing the replacement event must also roll back the cancellation.
        from factory.landing.writer_ledger import Ledger
        retry_args = SimpleNamespace(**{**vars(args), "effort": "medium"})
        with mock.patch.object(Ledger, "insert_event", side_effect=RuntimeError("event failed")):
            with self.assertRaisesRegex(RuntimeError, "event failed"):
                writer_runs.register(host.authority, sync.services(), run, retry_args)
        with host.authority.ledger() as ledger:
            self.assertEqual(ledger.command(cmd2["id"])["state"], "recorded")
            self.assertEqual(ledger.selected(cmd2["aggregate"])["command"], cmd2["id"])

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

        # The previous leg may reserve while register is freezing the changed envelope.
        freeze = writer_runs.input_file

        def reserve_first(authority, data):
            with authority.ledger() as ledger, ledger.transaction():
                ledger.answer(cmd3["id"], "launching", {"reservation": cmd3["id"]})
            return freeze(authority, data)

        with mock.patch.object(writer_runs, "input_file", side_effect=reserve_first):
            with self.assertRaisesRegex(WriterError, "launch changed"):
                writer_runs.register(host.authority, sync.services(), run, retry_args)
        with host.authority.ledger() as ledger:
            self.assertEqual(ledger.selected(cmd3["aggregate"])["command"], cmd3["id"])
            self.assertEqual(ledger.command(cmd3["id"])["state"], "launching")

    def test_brief_workflow_host_budget_released_on_end_stop_and_give_back(self):
        host = Outage(self, baseline_files={"brief.md": "Budget brief\n"})
        root = host.root
        state = root / "verification/.state"
        assembly_capacity.configure(state, dict(machine_budget.LIMITS))
        qfile = root / queue_state.QUEUE
        qfile.parent.mkdir(parents=True, exist_ok=True)
        qfile.write_text(
            json.dumps(
                {
                    "version": 1,
                    "defaults": {},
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
        with mock.patch.object(queue_state, "read", wraps=queue_state.read) as read:
            self.assertTrue(writer_runs.reserve(host.authority, run, cmd))
            read.assert_called_once_with(run.root)
        self.assertIn("brief-a-setup", assembly_capacity.read(state)["controllers"])

        # Completing the leg immediately releases the host-budget controller slot.
        writer_runs.started(host.authority, run, cmd["id"], 999999)
        receipt = writer_runs.ended(host.authority, run, cmd["id"], 0)
        self.assertNotIn("brief-a-setup", assembly_capacity.read(state)["controllers"])

        # Spring-02 began on older controller code. Its completion was durable,
        # but its capacity stayed reserved when the watcher began waiting on jobs.
        run.update(launchIntent=cmd["id"], setup={"record": "setup.md"}, workspace="private-setup")
        self.assertIsNone(machine_budget.HostBudget(root).reserve(run.name, "setup"))
        with (mock.patch.object(single_run.queue_keeping, "queue", return_value={"jobs": []}),
              contextlib.redirect_stdout(io.StringIO()) as out):
            self.assertEqual(single_run.cmd_jobs(run, 0), 0)
        self.assertIn("single_run.py start brief-a-setup", json.loads(out.getvalue())["note"])
        self.assertNotIn(run.name, assembly_capacity.read(state)["controllers"])
        with host.authority.ledger() as ledger:
            self.assertEqual(ledger.command(cmd["id"])["answer"], receipt)

        # Stopping an unstarted launching reservation also releases the slot.
        args2 = SimpleNamespace(**{**vars(args), "leg_id": "leg-2"})
        cmd2 = writer_runs.register(host.authority, sync.services(), run, args2)
        self.assertTrue(writer_runs.reserve(host.authority, run, cmd2))
        single_run.reconcile_capacity(run)  # the old watch record cannot release the new reservation
        self.assertEqual(writer_runs.ended(host.authority, run, cmd["id"], 0), receipt)
        self.assertIn("brief-a-setup", assembly_capacity.read(state)["controllers"])
        # A delayed stop for the first controller cannot cancel its replacement.
        with self.assertRaisesRegex(WriterError, "launch changed"):
            writer_runs.stop(host.authority, run, expected_launch=cmd["id"])
        with host.authority.ledger() as ledger:
            self.assertEqual(ledger.command(cmd2["id"])["state"], "launching")
        self.assertIn(run.name, assembly_capacity.read(state)["controllers"])
        # A PID alone cannot confirm a launch when it has been reused.
        run.update(launchIntent=cmd2["id"], loop=dict(pid=999999, launchIntent=cmd2["id"],
                                                       processIdentity={"boot": "old"}))
        with mock.patch.object(run_common, "alive", return_value=True), \
                mock.patch.object(writer_runs, "process_identity", return_value={"boot": "new"}):
            self.assertIsNone(writer_runs.stop(host.authority, run, expected_launch=cmd2["id"]))
        with host.authority.ledger() as ledger:
            self.assertEqual(ledger.command(cmd2["id"])["state"], "launching")

        # A dead predecessor can leave a watch record before the next
        # reservation has written its own. Stop can still cancel that slot.
        run.update(launchIntent=cmd["id"], loop=dict(pid=999999, launchIntent=cmd["id"]))
        with mock.patch.object(run_common, "alive", return_value=False), \
                mock.patch.object(writer_workspace, "configured", return_value=host.authority), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(single_run.cmd_stop(run, False), 0)
        with host.authority.ledger() as ledger:
            self.assertEqual(ledger.command(cmd2["id"])["state"], "cancelled")
        self.assertNotIn("brief-a-setup", assembly_capacity.read(state)["controllers"])

        # brief_queue.give_back also releases non-project Brief Workflow runs.
        self.assertIsNone(machine_budget.HostBudget(root).reserve("brief-a-setup", "setup"))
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
        with contextlib.redirect_stdout(io.StringIO()) as out, mock.patch.object(
            writer_workspace, "jj", wraps=writer_workspace.jj
        ) as calls:
            rc = sync.run("writer", ["submit", "--submission", "sub-1", "--expected", host.base, "--rev", new_tip])
        self.assertEqual(rc, 0, out.getvalue())
        self.assertNotIn("restore", [call.args[1] for call in calls.call_args_list])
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
        self.assertEqual(queue_state.Landed(root).commit, tip3)
        self.assertEqual(run_common.working_parents(root), [new_tip])
        with mock.patch.object(writer_workspace, "configured", return_value=host.authority), mock.patch.object(
            host.authority, "ref", return_value=None
        ):
            missing = queue_state.Landed(root)
            self.assertIsNone(missing.commit)
            self.assertIn("no canonical line", missing.why)
            with self.assertRaisesRegex(queue_state.Problem, "no canonical line"):
                brief_queue.checkpoint(root)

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
        def stale_once(attempt, evaluate, *, fence=None):
            req = host.authority.saved_attempt(attempt)
            return host.authority.pending(req, "stale", expected=req["before"], observed="0" * 40)

        with mock.patch.object(host.authority, "admit", side_effect=stale_once):
            with self.assertRaisesRegex(WriterError, '"state": "stale"'):
                writer_outputs.publish(
                    host.authority, sync.services(), "projection/test-stale", host.base, {"a.txt": b"v2\n"}, "Render metrics"
                )
        self.assertEqual(_visible_heads(root), before_heads)

        # A blocked projection can still be resumed. An unclaimed edit may be
        # somebody's only work. Neither is disposable, even without a description.
        def blocked(attempt, evaluate, *, fence=None):
            req = host.authority.saved_attempt(attempt)
            return host.authority.pending(req, "blocked", why="fence", reason="review")

        with mock.patch.object(host.authority, "admit", side_effect=blocked):
            with self.assertRaisesRegex(WriterError, '"state": "blocked"'):
                writer_outputs.publish(
                    host.authority, sync.services(), "projection/blocked", host.base, {"a.txt": b"v3\n"}, "Render"
                )
        protected = _visible_heads(root)
        self.assertEqual(len(protected - before_heads), 1)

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

        # Even a stale request is not permission to discard a producer's revision.
        req = host.authority.request("producer/stale", host.base, orphan_cid)
        host.authority.pending(req, "stale", expected=host.base, observed="0" * 40)
        host.fixture.jj("new", "--no-edit", host.base)
        pinned, = _visible_heads(root) - protected - {orphan_cid}
        host.authority.call("update-ref", "refs/itl/writer/v1/prepared/fixture", pinned)
        host.fixture.jj("new", "--no-edit", host.base)
        empty, = _visible_heads(root) - protected - {orphan_cid, pinned}

        with contextlib.redirect_stdout(io.StringIO()) as dry_out:
            self.assertEqual(sync.run("writer", ["prune-heads", "--dry-run"]), 0)
        dry = json.loads(dry_out.getvalue())
        self.assertEqual([r["commit"] for r in dry["pruned"]], [empty])
        self.assertIn(orphan_cid, _visible_heads(root))

        with contextlib.redirect_stdout(io.StringIO()) as run_out:
            self.assertEqual(sync.run("writer", ["prune-heads"]), 0)
        pruned = json.loads(run_out.getvalue())
        self.assertEqual(pruned["count"], 1)
        self.assertEqual(_visible_heads(root), protected | {orphan_cid, pinned})

    @cost("tool")
    def test_a_move_in_a_scoped_commit_removes_its_source_and_leaves_other_edits(self):
        # The local Git reader moved out of a retired package (llm-dlc/retired.md).
        old, new = "tools/loop_review/pinned.py", "tools/local_tree.py"
        host = Outage(self, baseline_files={old: "def read(): pass\n"}, checkpoint_baseline=False)
        (host.root / old).rename(host.root / new)
        (host.root / "other.txt").write_text("later\n")
        with mock.patch("capture_store.active_sources", return_value={}), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(writer_commit.commit(sync.services(), host.authority, ["tools"], "Move the reader"), 0)
        self.assertEqual(host.authority.changes(host.base, host.authority.ref(LINE)), sorted([old, new]))
        remaining = subprocess.check_output(["jj", "diff", "--name-only"], cwd=host.root, text=True)
        self.assertEqual(remaining.splitlines(), ["other.txt"])
        self.assertEqual((host.root / "other.txt").read_text(), "later\n")
        self.assertEqual((host.root / new).read_text(), "def read(): pass\n")
        self.assertFalse((host.root / old).exists())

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
        outcomes = []

        def stale_first(services, authority, submission, expected, candidate, **kwargs):
            calls.append((expected, candidate))
            if len(calls) == 1:
                self.assertEqual(real_submit(services, authority, "maint-race", host.base, maint_tip)["state"], "accepted")
            result = real_submit(services, authority, submission, expected, candidate, **kwargs)
            outcomes.append(result)
            return result

        with (
            mock.patch("capture_store.active_sources", return_value={}),
            mock.patch("factory.older.sync_commands.writer.submit", side_effect=stale_first),
            contextlib.redirect_stdout(io.StringIO()) as out,
        ):
            rc = writer_commit.commit(sync.services(), host.authority, ["a.txt"], "Record watcher edit")
        self.assertEqual(rc, 0, out.getvalue())
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0][0], host.base)
        self.assertEqual(calls[1][0], maint_tip)
        # Losing the later queue update says nothing about the completed phase.
        with self.assertRaisesRegex(brief_queue.Problem, "queue update is still pending.*" + maint_tip[:12]):
            brief_queue.check_queue_receipt(host.authority, outcomes[0], 1, "unrelated capture progress")
        brief_queue.check_queue_receipt(host.authority, outcomes[1], 0, "")
        with self.assertRaisesRegex(brief_queue.Problem, "no matching canonical"):
            brief_queue.check_queue_receipt(host.authority, dict(outcomes[1], descriptor="wrong"), 0, "")
        with self.assertRaisesRegex(brief_queue.Problem, "was admitted"):
            brief_queue.check_queue_receipt(host.authority, outcomes[1], 1, "checkout failure")
        # First stale candidate was abandoned and integration checkout sits on the accepted commit.
        self.assertNotIn(calls[0][1], _visible_heads(root))
        self.assertEqual(run_common.working_parents(root), [host.authority.ref(LINE)])
        self.assertEqual((root / "a.txt").read_text(), "from-watcher\n")
        self.assertEqual((root / "b.txt").read_text(), "from-maintenance\n")

    # guards: esc-7b89a88a0c5c4265983281e64ad632ae
    def test_a_commit_archives_the_run_records_of_its_workspace(self):
        """Nothing did from 13 December 2026, when commits began to go through the writer, until 23 December."""
        host = Outage(self, baseline_files={"a.txt": "v1\n", ".gitignore": "llm-dlc/loop-summaries/\n"})
        record = host.root / "llm-dlc/loop-summaries/single-made-up/events.jsonl"
        record.parent.mkdir(parents=True, exist_ok=True)

        def archived():
            with contextlib.closing(artifacts.Archive()) as archive:
                return [(r["logical"], r["access"]) for r in archive.rows() if r["kind"] == "run-record"]

        def plain(parent, working):
            with mock.patch.object(sync, "running_session", return_value="made-up"), mock.patch("capture_store.register_activity"):
                writer_commit.after_plain_commit(sync.services(), host.authority, Path("made-up.jsonl"), parent, working)

        sealed = []
        with mock.patch("capture_store.active_sources", return_value={}), contextlib.redirect_stdout(io.StringIO()):
            for n, how in enumerate(("sync.py commit", "a plain jj commit"), 1):
                with self.subTest(how):
                    record.write_text(f"cycle {n}\n")
                    (host.root / "a.txt").write_text(f"edit {n}\n")
                    if n == 1:
                        self.assertEqual(writer_commit.commit(sync.services(), host.authority, ["a.txt"], "Edit a file"), 0)
                    else:
                        host.fixture.jj("commit", "-m", "Edit it again")
                        plain(sync.jj_commits("@-")[0], sync.jj_commits("@")[0])
                    sealed.append(("llm-dlc/loop-summaries/single-made-up/events.jsonl", "restricted"))
                    self.assertEqual(archived(), sealed)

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

        # A signal in settlement has the same recovery path as a signal in the handler.
        with mock.patch("factory.landing.writer_ledger.Ledger.settle", side_effect=SystemExit(143)), self.assertRaises(SystemExit):
            writer_effects.work(host.authority, "notify", lambda e: {})

        # Manual --include-leased rescues a stranded delivery only with workers idle.
        with host.authority.ledger() as ledger:
            lease = ledger.claim("notify", seconds=300)
            self.assertIsNotNone(lease)
            event_id = lease["event"]["id"]
            self.assertFalse(ledger.retry(event_id, "notify"))
            retry = ["retry", event_id, "notify", "--include-leased"]
            with host.authority.effect_lock(), contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(sync.run("writer", retry), 1)
                self.assertIn("worker is active", err.getvalue())
            with contextlib.redirect_stdout(io.StringIO()) as result:
                self.assertEqual(sync.run("writer", retry), 0)
                self.assertTrue(json.loads(result.getvalue())["retried"])
            row = ledger.db.execute(
                "SELECT state, expiry FROM deliveries WHERE event=? AND consumer='notify'", (event_id,)
            ).fetchone()
            self.assertEqual((row["state"], row["expiry"]), ("pending", None))

        # Hitting MAX_RETRIES on a non-transient error transitions to blocked instead of infinite retry.
        with mock.patch.object(writer_effects, "MAX_RETRIES", 2):
            waited = writer_effects.work(
                host.authority, "notify", lambda e: (_ for _ in ()).throw(RuntimeError("waiting for a result"))
            )
            self.assertEqual(waited[0]["state"], "retry")
            with host.authority.ledger() as ledger:
                ledger.db.execute("UPDATE deliveries SET due=0 WHERE consumer='notify'")
            r1 = writer_effects.work(
                host.authority, "notify", lambda e: (_ for _ in ()).throw(RuntimeError("boom"))
            )
            self.assertEqual((r1[0]["state"], r1[0]["try"]), ("retry", 3))
            with host.authority.ledger() as ledger:
                ledger.db.execute("UPDATE deliveries SET due=0 WHERE consumer='notify'")
            r2 = writer_effects.work(
                host.authority, "notify", lambda e: (_ for _ in ()).throw(RuntimeError("boom"))
            )
            self.assertEqual((r2[0]["state"], r2[0]["try"]), ("blocked", 4))
            self.assertEqual(r2[0]["result"]["maxRetries"], 2)

        # Let the clock pass the first expiry while the handler is live. A second
        # worker must not claim the event, and the original token can still settle.
        from factory.landing.writer_ledger import Ledger
        renewed = threading.Event()
        original = Ledger.renew
        expiries = []

        def advance(ledger, lease, seconds):
            if original(ledger, lease, seconds, now=lease["expiry"] - 1):
                expiries.append(lease["expiry"])
                renewed.set()
            return False  # a single renewal is enough for this clock

        def slow(event):
            if not renewed.wait(5):
                raise RuntimeError("no lease renewal")
            with host.authority.ledger() as ledger:
                self.assertIsNone(ledger.claim("notify", event=event["id"], now=expiries[0] + 1))
            return {}

        with host.authority.ledger() as ledger:
            self.assertTrue(ledger.retry(event_id, "notify"))
            self.assertFalse(ledger.renew(lease, 300))
        with mock.patch.object(writer_effects, "MAX_RENEWAL_INTERVAL", 0.01), mock.patch.object(Ledger, "renew", advance):
            receipt, = writer_effects.work(host.authority, "notify", slow, lease_seconds=300)
        self.assertEqual(receipt["state"], "done", receipt)


if __name__ == "__main__":
    unittest.main()
