"""Verification delegation and ordinary maintenance on isolated refs and a private spool."""

from concurrent.futures import ThreadPoolExecutor
import shutil
import os
from pathlib import Path
import subprocess
import sys
import threading
import unittest
from unittest import mock

from factory.landing.commit_writer import LINE, WriterError
from factory.briefs import queue_keeping
from factory.briefs import run_record
from test_writer_upcoming import fixture
from factory.landing import writer_maintenance as control
from factory.briefs import writer_polls
from factory.services import writer_service as service
from factory.briefs import writer_upcoming

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


@cost("tool")
class Maintenance(unittest.TestCase):
    def setUp(self):
        self.enterContext(mock.patch.object(service, "REQUIRED", set()))  # minimal synthetic implementation
        self.authority, self.jobs = self.enterContext(fixture(0, 0))
        self.root = self.authority.root
        self.assertEqual(self.authority.ref(LINE), subprocess.check_output(
            ["git", "rev-parse", LINE], cwd=self.root, text=True).strip())
        self.run_record = run_record.Run(self.root, "prep")
        self.run_record.update(verification="on", memberGeneration=2, setup=True, legs=[{}], loop={"ended": True})
        self.jobs.update(runner={"atWork": False}, jobs=[{
            "id": "job-1", "state": "queued", "submitted": {"run": "single-prep"},
            "labels": {"proof-producer": ["prep"]}}])
        self.enterContext(mock.patch.object(queue_keeping, "queue", return_value=self.jobs))

    def configure(self, mode, *actions):
        return control.configure(self.authority, mode, actions)

    @cost("tool")
    def test_shadow_observes_same_input_without_touching_spool_and_revocation_fences_old_pass(self):
        a = self.authority
        self.assertEqual(control.selected(a)["verification"], "watcher")
        with self.assertRaises(WriterError):
            self.configure("execute")
        grant = self.configure("shadow")
        tip = a.ref(LINE)
        with a.ledger() as ledger:
            before = ledger.last_event()
            with mock.patch.object(queue_keeping, "keep", side_effect=AssertionError):
                self.assertEqual(control.tend(a, grant, self.fail)["proposed"], 1)
            self.assertEqual(before, ledger.last_event())
            self.assertEqual(writer_polls.mode(ledger)["authority"], "watcher-only")
        self.assertFalse((self.root / queue_keeping.WATCH_RUNNER_STATE).exists())
        self.assertEqual(tip, a.ref(LINE))
        with mock.patch.object(queue_keeping, "detached", return_value=os.getpid()) as start:
            queue_keeping.keep(self.root)
            self.assertEqual(start.call_count, 1)
        self.assertEqual(control.status(a)["comparison"]["matched"], 1)
        self.jobs["jobs"].clear()
        self.assertEqual(control.tend(a, grant, self.fail)["proposed"], 0)
        self.assertEqual(control.comparison(a, grant["generation"])["recent"][-1]["action"], "idle")
        old = self.configure("execute", "runner")
        self.configure("watcher")
        self.assertEqual(control.tend(a, old, self.fail)["state"], "stale-owner")
        self.assertEqual(control.selected(a)["verification"], "watcher")
        new = self.configure("execute", "runner")
        self.assertNotEqual(new["generation"], old["generation"])
        self.assertEqual(control.tend(a, old, self.fail)["state"], "stale-owner")
        a.set_mode("paused")
        a.set_mode("active")
        self.assertEqual(control.selected(a)["reason"], "grant-invalidated")

    @cost("tool")
    def test_two_execution_passes_with_one_watcher_share_one_start_and_rollback(self):
        a = self.authority
        grant = self.configure("execute", "runner")
        barrier = threading.Barrier(3)

        def pass_once(i):
            barrier.wait(timeout=5)
            if i == 2:
                return queue_keeping.keep(self.root)
            return control.tend(a, grant, lambda: True)

        with (mock.patch.object(queue_keeping, "detached", return_value=os.getpid()) as start,
              mock.patch.object(queue_keeping, "nudge") as nudge, ThreadPoolExecutor(3) as pool):
            list(pool.map(pass_once, range(3)))
            self.assertEqual(start.call_count, 1)
            nudge.assert_not_called()
        self.configure("watcher")
        self.jobs["jobs"][0]["id"] = "job-2"
        self.assertEqual(control.tend(a, grant, self.fail)["state"], "stale-owner")
        with (mock.patch.object(queue_keeping, "alive", return_value=False),
              mock.patch.object(queue_keeping, "detached", return_value=os.getpid()) as replacement):
            queue_keeping.keep(self.root)
            replacement.assert_called_once()

    @cost("tool")
    def test_service_collects_urgent_batch_without_a_watcher_and_leaves_successes_until_due(self):
        a = self.authority
        self.configure("execute", "collect")
        row = self.jobs["jobs"][0]
        from datetime import datetime, timezone
        row.update(state="finished", result={"status": "passed", "finishedAt": datetime.now(timezone.utc).isoformat()})
        self.jobs["jobs"].append({"id": "unrelated", "state": "running"})
        worker = service.Service(a, 15)
        def cycle():
            return worker.run(None, [], once=True, log=self.fail)
        with (mock.patch.object(writer_upcoming, "refresh"),
              mock.patch.object(queue_keeping, "commit_collection", return_value=({}, ["job-1"], None)) as collect,
              mock.patch.object(queue_keeping, "detached", side_effect=AssertionError)):
            # An ordinary active run keeps its original thirty-minute window.
            self.run_record.update(loop={})
            with mock.patch("writer_observe.observe") as reader:
                with mock.patch.dict(os.environ, ITL_EVENT_WRITER=""):
                    cycle()
                reader.assert_not_called()
                reader.side_effect = TimeoutError("private")
                with mock.patch.dict(os.environ, ITL_EVENT_WRITER="/fixture/itl", ITL_EVENT_WRITER_QUEUE=""):
                    state = cycle()
                self.assertEqual(state["health"]["itl"], {"gap": "TimeoutError"})
                self.assertEqual(state["state"], "complete")
                reader.assert_called_once()
                self.assertFalse(reader.call_args.kwargs["queue"])
                reader.side_effect = None
                reader.return_value = dict(scan="fixture", through=4, records=4, added=0, journalPending=False,
                                         queue=dict(checked=2, skipped=1, added=2, gaps=[{"event": "private"}]))
                with mock.patch.dict(os.environ, ITL_EVENT_WRITER="/fixture/itl", ITL_EVENT_WRITER_QUEUE="1"):
                    state = cycle()
                self.assertTrue(reader.call_args.kwargs["queue"])
                self.assertEqual(reader.call_args.kwargs["queue_cache"], {})
                self.assertEqual(state["health"]["itl"]["queue"],
                                 dict(checked=2, skipped=1, added=2, gaps=1, cached=False))
            collect.assert_not_called()
            row["purpose"] = "resolve"
            self.run_record.update(loop={"ended": True})
            self.assertEqual(cycle()["health"]["keeper"]["outcomes"], {"confirmed": 1})
            collect.assert_called_once()
            row.update(state="collected")
            cycle()
            collect.assert_called_once()
        self.assertEqual(control.health(a)["state"], "active")
        self.assertEqual(queue_keeping.keep(self.root, run=self.run_record)["collected"], ["job-1"])
        self.assertNotIn("collected", queue_keeping.keep(self.root, run=self.run_record))

    @cost("tool")
    def test_restart_checks_dirty_code_preflight_control_race_and_duplicate_owner(self):
        a = self.authority
        worker = service.Service(a, 15, auto=True)
        with control.exclusive(a.directory / "maintenance.lock"), self.assertRaises(BlockingIOError):
            worker.run(None, [], once=True, log=self.fail)
        path = self.root / "jobs/changed.py"
        path.parent.mkdir(exist_ok=True)
        path.write_text("# edit")
        self.assertEqual(service.restart_reason(a, worker.loaded)[0], "dirty-or-unrefreshed")
        with a.ledger() as ledger:
            ledger.db.execute("INSERT INTO events(id,kind,payload) VALUES('cut','example','{}')")
            ledger.db.execute("INSERT INTO deliveries(event,consumer,created) VALUES('cut','private-transfer',1)")
        with mock.patch.object(writer_upcoming, "refresh", side_effect=AssertionError):
            paused = worker.run(None, [], once=True, log=lambda _: None)
        self.assertEqual(paused["state"], "blocked")
        self.assertEqual(paused["health"]["restart"], "dirty-or-unrefreshed")
        self.assertEqual(paused["health"]["privateTransfers"].get("pending"), 1)
        path.unlink()
        with (mock.patch("factory.landing.writer_effects.maintenance", return_value=[]),
              mock.patch.object(writer_upcoming, "_job_snapshot", side_effect=ValueError("private"))):
            resumed = worker.run(None, [], once=True, log=self.fail)
        self.assertEqual(resumed["state"], "complete")
        detail = resumed["health"]["upcoming"]
        self.assertEqual(detail["outcome"], "partial")
        self.assertIn("jobs", detail["sources"])
        self.assertLessEqual(detail["ageSeconds"], 5)
        expected = worker.loaded
        called = mock.Mock()
        self.assertEqual(service.handover(a, expected, [], {}, run=lambda *a, **k: mock.Mock(returncode=1),
                                          replace=called), "preflight-failed")
        def race(*args, **kwargs):
            a.set_mode("paused")
            return mock.Mock(returncode=0, stdout=expected.encode())
        self.assertEqual(service.handover(a, expected, [], {}, run=race, replace=called), "handover-inputs-changed")
        called.assert_not_called()
        a.set_mode("active")
        accepted = lambda *a, **kw: mock.Mock(returncode=0, stdout=expected.encode())
        service.handover(a, expected, ["sync.py"], {}, run=accepted, replace=called)
        called.assert_called_once()
        self.assertEqual(service.handover(a, expected, [], called.call_args.args[2], run=self.fail,
                                          replace=self.fail), "restart-limit")

    @cost("tool")
    def test_failed_handover_does_not_mask_a_later_restart_reason(self):
        worker = service.Service(self.authority, 15, auto=True)
        checks = [("new-code", "new"), ("new-code", "new"), ("dirty-or-unrefreshed", "new"),
                  (None, worker.loaded), ("incompatible-writer", worker.loaded)]
        warnings = []
        with (mock.patch.object(service, "restart_reason", side_effect=checks),
              mock.patch.object(service, "handover", return_value="preflight-failed") as replace,
              mock.patch.object(service.time, "sleep"), mock.patch.object(writer_upcoming, "refresh"),
              mock.patch("factory.landing.writer_effects.maintenance", return_value=[]), self.assertRaises(StopIteration)):
            worker.run(None, [], once=False, log=lambda _: warnings.append(worker.report["restart"]))
        replace.assert_called_once()
        self.assertEqual(warnings, ["preflight-failed", "dirty-or-unrefreshed", "incompatible-writer"])
        self.assertNotIn("intervention", control.health(self.authority))



class Preflight(unittest.TestCase):
    @cost("tool")
    def test_clean_admitted_handlers_load_in_a_fresh_process_and_dirty_code_stops(self):
        from factory.landing.commit_writer import Authority
        from factory.base.places import scratch

        with scratch("maintenance-service-") as root:
            root = Path(root)
            source = Path(__file__).resolve().parents[2]
            subprocess.run(["jj", "git", "init", "--colocate"], cwd=root, check=True, capture_output=True)
            for name in service.FOLDERS:
                base = source / name
                for path in (base.rglob("*") if base.is_dir() else [base]):
                    relative = path.relative_to(source)
                    if service.source(str(relative)) and path.is_file():
                        (root / relative).parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy(path, root / relative)
            subprocess.run(["jj", "commit", "-m", "Install test implementation"], cwd=root, check=True,
                           capture_output=True)
            a = Authority(root)
            head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
            a.initialize(head, "disposable")
            with a.ledger() as ledger:
                a.reconcile(ledger)
                blocked = ledger.fact("disposable", "Fixture", "review", "input", {}, ["review"])
                ledger.settle(ledger.claim("review"), "blocked", {"state": "awaiting-operator"})
            before = a.ref(LINE)
            expected, admitted = service.code(a)
            self.assertEqual(expected, admitted)
            # The running service checks its original paths before it can start the new preflight.
            previous = {"jobs/pipeline.py", *("llm-dlc/tools/" + f for f in (
                "sync.py", "writer_service.py", "writer_effects.py", "writer_maintenance.py", "writer_upcoming.py",
                "queue_keeping.py", "writer_reviews.py", "sync_commands/writer.py"))}
            with mock.patch.object(service, "REQUIRED", previous):
                self.assertEqual(service.restart_reason(a, "before-the-split"), ("new-code", admitted))
            check = [sys.executable, "-B", "llm-dlc/tools/writer_service.py", "--preflight", expected]
            checked = subprocess.run(check, cwd=root, capture_output=True, text=True)
            self.assertEqual((checked.returncode, checked.stdout.strip()), (0, expected), checked.stderr)
            checked = subprocess.run([sys.executable, "-B", "llm-dlc/tools/sync.py", "writer", "verification",
                                      "execute", "--action", "collect"], cwd=root, capture_output=True,
                                      env={**os.environ, "ITL_UNDER_TEST": "1"})
            self.assertNotEqual(checked.returncode, 0)
            self.assertEqual(control.selected(a), control.DEFAULT)
            (root / "jobs/pipeline.py").write_text("# unrelated edit")
            self.assertNotEqual(subprocess.run(check, cwd=root, capture_output=True).returncode, 0)
            self.assertEqual(a.ref(LINE), before)
            with a.ledger() as ledger:
                self.assertEqual(ledger.status(blocked["id"])[0]["state"], "blocked")
