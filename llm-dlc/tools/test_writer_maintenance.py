"""Verification delegation and ordinary maintenance on isolated refs and a private spool."""

from concurrent.futures import Future, ThreadPoolExecutor
import contextlib
import io
import json
import shutil
import os
import sqlite3
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

from factory.landing.commit_writer import LINE, WriterError
from factory.briefs import queue_keeping
from factory.briefs import run_record
from test_writer_upcoming import fixture
from factory.landing import writer_ledger
from factory.landing import writer_maintenance as control
from factory.briefs import writer_polls
from factory.services import writer_service as service
from factory.briefs import writer_upcoming
import writer_observe

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402
from build.checks.own_git import setUpModule  # noqa: E402, F401


class Verdict(unittest.TestCase):
    """Slow, stuck and not on the new code yet are three things. The numbers are those of 2026-12-24, 16:25 UTC."""

    NOW = 1798129505.0
    REPORT = {"state": "active", "heartbeat": NOW - 1, "interval": 15, "restart": None, "operation": "deliveries",
              "lastSuccess": NOW - 16, "passSeconds": 184.2, "passStarted": NOW - 15.5,
              "step": {"consumer": "metrics", "since": NOW - 5},
              "recent": [{"consumer": "metrics", "state": "retry", "seconds": 150.1, "at": NOW - 300},
                         {"consumer": "candidate-page", "state": "done", "seconds": 7.5, "at": NOW - 16.1},
                         {"consumer": "metrics", "state": "retry", "seconds": 157.8, "at": NOW - 16.1}]}

    def said(self, restart=None, **fields):
        found = control.verdict({**self.REPORT, **fields}, self.NOW, restart)
        return found["state"], found["says"]

    def test_a_slow_pass_that_goes_on_is_no_alarm_and_names_what_takes_the_time(self):
        self.assertEqual(self.said(), ("slow", "slow but alive: the last pass took 184 s, 158 s of it for metrics (retry). "
                                               "This one is at metrics for 5 s"))
        # Before the first slow pass has ended, only the one under way can tell.
        self.assertEqual(self.said(passSeconds=2, passStarted=self.NOW - 100)[0], "slow")
        self.assertEqual(self.said(passSeconds=2, passStarted=self.NOW - 80), ("ok", "ok"))
        self.assertEqual(self.said(operation="idle", passSeconds=2, passStarted=self.NOW - 100), ("ok", "ok"))

    def test_a_step_that_never_ends_is_stuck_although_the_sign_of_life_goes_on(self):
        self.assertEqual(self.said(passStarted=self.NOW - 1000, step={"consumer": "metrics", "since": self.NOW - 960}),
                         ("stuck", "stuck: at metrics for 16 min. Look at its window before you restart it"))
        # Many steps can add up to a long pass. That is slow and not stuck.
        self.assertEqual(self.said(passStarted=self.NOW - 1000)[0], "slow")
        self.assertIn("between two deliveries", self.said(step={"consumer": None, "since": self.NOW - 960})[1])
        self.assertEqual(self.said(operation="idle", lastSuccess=self.NOW - 100)[0], "stuck")
        self.assertIn("no sign of life for 200 s", self.said(state="stale", heartbeat=self.NOW - 200)[1])

    def test_code_that_does_not_run_yet_is_told_apart_from_both(self):
        self.assertEqual(self.said(restart="new-code")[0], "new-code")   # found just now, not in the report yet
        self.assertIn("dirty-or-unrefreshed. It is paused", control.verdict(
            {**self.REPORT, "operation": "paused", "restart": "dirty-or-unrefreshed"}, self.NOW)["says"])
        first = dict(lastSuccess=None, passSeconds=None, passStarted=self.NOW - 40)
        self.assertEqual(self.said(**first), ("new-code", "not on the new code yet: its first pass has run for 40 s, at metrics for 5 s"))
        self.assertEqual(self.said(**{**first, "step": {"consumer": "metrics", "since": self.NOW - 960}})[0], "stuck")

    def test_a_report_of_the_service_before_these_fields_and_no_report_at_all(self):
        older = {k: v for k, v in self.REPORT.items() if k not in ("passStarted", "step")}
        self.assertIn("This one is under way for 16 s", control.verdict(older, self.NOW)["says"])
        self.assertEqual(control.verdict({"state": "unknown"}, self.NOW)["state"], "unknown")


class WhyNotRecorded(unittest.TestCase):
    """On 2026-12-24 and 25 the health record said WriterError twice, and nobody could tell what had failed."""

    def answer(self, **replaced):
        with contextlib.ExitStack() as stack:
            for name, value in replaced.items():
                stack.enter_context(mock.patch("writer_observe." + name, value))
            return service.Service._record_history("/checkout", "/fixture/itl")

    def test_a_ledger_that_changes_during_its_copy_is_told_apart_from_a_program_that_is_too_slow(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        path = folder / "events.sqlite"
        with writer_ledger.Ledger(path):
            pass
        authority = mock.Mock(directory=folder, read=lambda ref: ({"repository": "fixture"},))

        def copied(command, **options):
            path.write_bytes(path.read_bytes())   # a landing writes to it meanwhile
            return subprocess.CompletedProcess(command, 0)
        with mock.patch.object(service, "Authority", return_value=authority), mock.patch.object(subprocess, "run", copied):
            self.assertEqual(self.answer(), {
                "gap": "WriterError", "reason": "the command ledger changed while taking the preview",
                "where": "writer_observe.observe > writer_observe.read_source > writer_ledger.snapshot"})

        slow = folder / "itl"
        slow.write_text("#!/bin/sh\nexec sleep 5\n")
        slow.chmod(0o755)
        read = ("fixture", [{}], [], [], {}, False)
        history = writer_observe.Events(folder, str(slow), timeout=0.05)
        with mock.patch.object(service, "Authority"):
            said = self.answer(read_source=mock.Mock(return_value=read), Events=mock.Mock(return_value=history))
        self.assertEqual((said["gap"], said["reason"]), ("TimeoutError", "ITL page timed out"))

    def test_a_failure_stays_beside_the_next_answer_and_is_logged_once(self):
        with mock.patch.object(service, "code", side_effect=OSError):
            told, worker = [], service.Service(None, 15)
        failed = {"gap": "WriterError", "reason": "the ledger changed", "where": "a.b"}
        slow = {"gap": "TimeoutError"}
        for answer in (failed, failed, {"scan": "one"}, slow, {"scan": "two", "queue": slow}, {"scan": "three"}):
            worker.recorded(answer, 7, told.append)
        self.assertEqual(told, ["history not recorded: WriterError, the ledger changed, a.b", "history not recorded: TimeoutError",
                                "queue history not recorded: TimeoutError"])
        self.assertEqual((worker.report["itl"], worker.report["itlLastGap"]),
                         ({"scan": "three"}, {"part": "queue history", "gap": "TimeoutError", "at": 7}))

    def test_a_failure_is_kept_with_its_own_time_although_new_code_replaces_the_service(self):
        clock, told, passes = [100], [], []
        with mock.patch.object(service, "code", side_effect=OSError):
            worker = service.Service(mock.Mock(root=Path("/checkout"), directory=Path("/checkout")), 15, clock=lambda: clock[0])

        def looked(*_):
            passes.append(clock[0])
            if len(passes) == 1:
                return None, "old"
            clock[0] = 115          # the recording failed at 100. This pass finds new code, and is the last one
            return "new-code", "new"

        def rest(_):
            if len(passes) == 2:
                raise KeyboardInterrupt

        class AtOnce(contextlib.nullcontext):
            def submit(self, call, *args):
                done = Future()
                done.set_result(call(*args))
                return done
        with (mock.patch.object(service, "restart_reason", looked), mock.patch.object(service.time, "sleep", rest),
              mock.patch.object(service, "ThreadPoolExecutor", lambda n: contextlib.nullcontext(AtOnce())),
              mock.patch.object(service.control, "exclusive", lambda *a, **k: contextlib.nullcontext()),
              mock.patch.object(service.control, "selected", return_value={"verification": "watcher", "actions": [], "generation": 0}),
              mock.patch.object(service.control, "write"), mock.patch("factory.briefs.queue_state.watcher_root", lambda root: root.resolve()),
              mock.patch("factory.landing.writer_effects.maintenance", return_value=[]), mock.patch.object(worker, "_record_history", return_value={"gap": "WriterError"}),
              mock.patch.object(worker, "attention"), mock.patch.object(worker, "transfers"),
              mock.patch.multiple(writer_upcoming, refresh=mock.DEFAULT, health=mock.DEFAULT, busy=mock.DEFAULT),
              mock.patch.dict(os.environ, ITL_EVENT_WRITER="/fixture/itl"), self.assertRaises(KeyboardInterrupt)):
            os.environ.pop(service.CARRY, None)
            worker.run(None, [], once=False, log=told.append)
        self.assertEqual(worker.report["itlLastGap"], {"part": "history", "gap": "WriterError", "at": 100})
        self.assertEqual(told[0], "history not recorded: WriterError")

    def test_a_single_pass_that_failed_to_record_still_answers_with_json_alone(self):
        from factory.older.sync_commands import writer
        service_ = mock.Mock(run=lambda services, argv, *, once, log: log("history not recorded: TimeoutError") or {"state": "complete"})
        with (mock.patch.object(writer, "Authority"), mock.patch.object(service, "Service", return_value=service_),
              contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err):
            self.assertEqual(writer.run(mock.Mock(REPO=Path("/checkout")), ["serve", "maintenance", "--once"]), 0)
        self.assertEqual(json.loads(out.getvalue()), {"state": "complete"})
        self.assertIn("history not recorded: TimeoutError", err.getvalue())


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
        worker, told = service.Service(a, 15), []
        def cycle():
            return worker.run(None, [], once=True, log=told.append)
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
                self.assertEqual(state["health"]["itl"], {"gap": "TimeoutError", "where": "writer_service._record_history"})
                self.assertEqual(told, ["history not recorded: TimeoutError, writer_service._record_history"])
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
                self.assertEqual(state["health"]["itlLastGap"]["gap"], "TimeoutError")
            self.assertEqual(len(told), 1)
            collect.assert_not_called()
            row["purpose"] = "resolve"
            self.run_record.update(loop={"ended": True})
            self.assertEqual(cycle()["health"]["keeper"]["outcomes"], {"confirmed": 1})
            collect.assert_called_once()
            row.update(state="collected")
            cycle()
            collect.assert_called_once()
        self.assertEqual(control.health(a)["state"], "active")
        # What landed since the service last looked is asked for on the spot.
        self.assertEqual(control.status(a, service.restart_reason)["health"]["verdict"]["state"], "ok")
        self.assertEqual(control.status(a, lambda *_: ("new-code", None))["health"]["verdict"]["state"], "new-code")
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
    def test_the_step_keeps_its_start_while_the_sign_of_life_goes_on(self):
        a, late = self.authority, [0]
        worker = service.Service(a, 0.01, clock=lambda: time.time() + late[0])
        def until(check):
            for _ in range(500):
                if check(report := control.read(a.directory / control.HEALTH, {})):
                    return report
                time.sleep(0.01)
            self.fail("the pulse did not report it")
        with a.ledger() as ledger:
            for event in ("one", "two"):
                ledger.db.execute("INSERT INTO events(id,kind,payload) VALUES(?,'example',?)", (event, f'{{"id": "{event}"}}'))
                ledger.db.execute("INSERT INTO deliveries(event,consumer,created) VALUES(?,'metrics',1)", (event,))
            worker.report.update(lastSuccess=time.time(), passStarted=time.time(), operation="deliveries")
            with mock.patch.object(writer_upcoming, "refresh"), ThreadPoolExecutor(1) as pool, worker.during_pass(pool, False):
                first = ledger.claim("metrics", seconds=5000)
                began = until(lambda r: r.get("step", {}).get("consumer") == "metrics")["step"]
                late[0] = control.STUCK + 60
                hangs = until(lambda r: r["heartbeat"] > began["since"] + control.STUCK)
                self.assertEqual(hangs["step"], began)
                self.assertEqual(control.verdict(hangs, hangs["heartbeat"])["state"], "stuck")
                with mock.patch.object(worker, "follow", side_effect=sqlite3.OperationalError("locked")):
                    seen = control.read(a.directory / control.HEALTH)["heartbeat"]
                    until(lambda r: r["heartbeat"] > seen)
                ledger.settle(first, "done", {})
                ledger.claim("metrics", seconds=5000)
                after = until(lambda r: r["step"]["since"] > began["since"])
                self.assertEqual(control.verdict(after, after["heartbeat"])["state"], "slow")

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



class Handovers(unittest.TestCase):
    def test_each_new_version_once_across_failure_and_replacement(self):
        class Replaced(Exception):
            pass

        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        authority = mock.Mock(root=root, directory=root)
        authority.lock.side_effect = contextlib.nullcontext
        authority.mode.return_value = {"mode": "active", "generation": 1}
        original = service.handover
        checks, replacements, env = [], [], {}

        def preflight(args, **options):
            version = args[-1]
            checks.append(version)
            return mock.Mock(returncode=int(version == "broken"), stdout=version.encode())

        def replace(executable, args, updated):
            env.update(updated)
            replacements.append(updated[service.CARRY])
            raise Replaced

        def attempt(*args, **options):
            return original(*args, **options, run=preflight, replace=replace)

        def drive(loaded, versions):
            versions = iter(versions)

            def reason(auth, digest):
                if digest != loaded:  # The locked check following the preflight.
                    return None, digest
                return "new-code", next(versions)

            with (mock.patch.dict(os.environ, env, clear=True), mock.patch.object(service, "code", return_value=(loaded, loaded)),
                  mock.patch.object(service, "restart_reason", reason), mock.patch.object(service, "handover", attempt),
                  mock.patch.object(service.time, "sleep"), mock.patch.object(writer_upcoming, "busy", return_value=False),
                  mock.patch.object(control, "exclusive", return_value=contextlib.nullcontext()),
                  mock.patch.object(control, "selected", return_value={"verification": "watcher", "actions": [], "generation": 0}),
                  mock.patch("factory.briefs.queue_state.watcher_root", return_value=root)):
                worker = service.Service(authority, 1, auto=True)
                worker.transfers = mock.Mock()
                worker.heartbeat = worker.report.update
                with self.assertRaises((Replaced, StopIteration)):
                    worker.run(None, ["serve", "maintenance", "--handover"], once=False, log=lambda line: None)
                return worker.report

        # The first look at the second version sees a paused writer. It
        # must still get one preflight when that same writer resumes.
        active = authority.mode.return_value
        authority.mode.side_effect = [active, dict(active, mode="paused"), active, active]
        drive("start", ["broken", "broken", "second", "second"])
        self.assertEqual(replacements, ["second"])
        authority.mode.side_effect = None
        drive("second", ["broken", "third"])
        self.assertEqual(drive("third", ["second", "broken"])["restart"], "restart-limit")
        self.assertEqual(drive("unexpected", ["fourth"])["restart"], "handover-inputs-changed")
        self.assertEqual(checks, ["broken", "second", "third"])
        self.assertEqual(replacements, ["second", "third"])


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
