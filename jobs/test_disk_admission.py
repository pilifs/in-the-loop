#!/usr/bin/env python3
"""Tests of the runner's free-disk floor and of the lever that stops admission (VF-097 item 1, VF-099):
jobs/disk.py, which measures; the floor in `jobs/pipeline.py run`, report-only unless the runner's settings
enforce it; what a job's result and its collected result say of its disk use; and `drain` with its inverse `admit`.

  python3 jobs/test_disk_admission.py

The measurements and the floor's decision are tested in process. What a runner does about them is tested in a
throwaway repository, where a file stands in for the machine's free space ($VERIFY_DISKFREE_FILE), as one does
for its memory in the tests of the memory floor.
"""

import io
import json
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ["VERIFY_MACHINE_CONFIG"] = ""        # this machine's runner settings are not a test's
os.environ.setdefault("ITL_ORIGINALS_OFF", "1")
import disk  # noqa: E402
import test_formats  # noqa: E402
from test_formats import Repo, pipeline  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402

del test_formats   # its tests are its own: only the helper is used here

G = 1 << 30


class WhatAFolderHolds(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def test_free_is_the_filesystems_and_a_file_stands_in_for_it(self):
        st = os.statvfs(self.dir)
        self.assertAlmostEqual(disk.free(self.dir), st.f_bavail * st.f_frsize, delta=64 << 20)   # others write here too
        # A folder nobody made yet is on the filesystem of its nearest parent that exists.
        self.assertAlmostEqual(disk.free(self.dir / "not" / "made" / "yet"), st.f_bavail * st.f_frsize, delta=64 << 20)
        self.assertEqual(disk.device(self.dir / "not" / "made"), os.stat(self.dir).st_dev)
        stand_in = self.dir / "free"
        stand_in.write_text(f"{50 * G}\n")
        with mock.patch.dict(os.environ, {disk.FREE_FILE: str(stand_in)}):
            self.assertEqual(disk.free(self.dir), 50 * G)
            stand_in.write_text("not a number\n")             # a stand-in that cannot be read is not an answer: the machine is asked
            self.assertGreater(disk.free(self.dir), 0)

    def test_used_counts_blocks_each_inode_once_follows_no_link_and_survives_a_file_that_goes_away(self):
        self.assertEqual(disk.used(self.dir / "missing"), 0)
        folder = self.dir / "a"
        (folder / "sub").mkdir(parents=True)
        (folder / "sub" / "big").write_bytes(b"x" * (1 << 20))
        alone = disk.used(folder)
        self.assertGreaterEqual(alone, 1 << 20)
        self.assertLess(alone, (1 << 20) + (256 << 10))     # the megabyte, and the blocks of two folders
        os.link(folder / "sub" / "big", folder / "same-bytes")            # a second name of the same inode
        outside = self.dir / "outside"
        outside.mkdir()
        (outside / "huge").write_bytes(b"y" * (2 << 20))
        (folder / "link").symlink_to(outside)                             # a link out of the folder is a link, not what it names
        self.assertLess(disk.used(folder), alone + (64 << 10))
        self.assertEqual(disk.used(folder, folder), disk.used(folder))    # the same folder named twice is counted once
        self.assertGreaterEqual(disk.used(folder, outside), alone + (2 << 20))
        real = os.lstat

        def gone(path, *a, **k):         # a file a job removed between the listing of its folder and the look at it
            if str(path).endswith("same-bytes"):
                raise FileNotFoundError(path)
            return real(path, *a, **k)
        with mock.patch.object(disk.os, "lstat", gone):
            self.assertGreaterEqual(disk.used(folder), 1 << 20)

    def test_a_peak_is_the_highest_sample_between_start_and_stop_with_one_last_sample_at_the_stop(self):
        folder = self.dir / "work"
        folder.mkdir()
        with disk.Peak([folder], seconds=0.05) as peak:
            (folder / "scratch").write_bytes(b"x" * (1 << 20))
            deadline = time.monotonic() + 10
            while peak.peak < (1 << 20) and time.monotonic() < deadline:   # until a sample saw it
                time.sleep(0.01)
            (folder / "scratch").unlink()
            (folder / "kept").write_bytes(b"k" * 8192)
        said = peak.stop()
        self.assertGreaterEqual(said["peakBytes"], 1 << 20)
        self.assertLess(said["endBytes"], 1 << 20)                      # what it holds at the end, not what it once held
        self.assertGreaterEqual(said["endBytes"], 8192)
        self.assertEqual((said["seconds"], said["samples"] >= 2, peak.stop()), (0.05, True, said))   # asked again: the same answer
        self.assertFalse([t for t in threading.enumerate() if t.name == "disk-peak"], "its thread ended with it")

    def test_a_peaks_folders_may_be_named_when_asked_for_ones_nobody_can_name_before(self):
        made = []
        peak = disk.Peak(lambda: made, seconds=60)
        self.assertEqual(peak.sample(), 0)
        late = self.dir / "staging-1a2b"
        late.mkdir()
        (late / "jar").write_bytes(b"j" * 65536)
        made.append(late)
        self.assertGreaterEqual(peak.sample(), 65536)
        self.assertEqual((peak.last, peak.samples), (peak.peak, 2))
        peak.folders = lambda: 1 / 0        # a measurement that fails says what it last saw, and never raises
        self.assertEqual(peak.sample(), peak.last)


class TheFloorsDecision(unittest.TestCase):
    """`Runner.disk_look`, with a file for the machine's free space and made-up running jobs."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.free = self.dir / "free"
        patch = mock.patch.dict(os.environ, {disk.FREE_FILE: str(self.free)})
        patch.start()
        self.addCleanup(patch.stop)

    def runner(self, mode="report", floor=64 * G, recover=96 * G):
        runner = pipeline.Runner.__new__(pipeline.Runner)
        runner.runner = {"disk_mode": mode, "disk_floor": floor, "disk_recover": recover, "state_dir": self.dir / "state",
                         "readiness_dir": self.dir / "state" / "readiness"}
        runner.state = self.dir / "state"
        runner.state.mkdir(exist_ok=True)
        runner.running, runner.disk_held, runner.disk_told, runner.disk_counts = {}, None, {}, {"reported": 0, "deferred": 0}
        return runner

    def set_free(self, n):
        self.free.write_text(f"{n}\n")

    def test_a_job_is_held_when_free_less_what_is_reserved_less_its_own_is_under_the_floor(self):
        runner = self.runner()
        self.set_free(70 * G)
        fits = runner.disk_look("a", 2 * G)
        self.assertEqual((fits["held"], fits["freeBytes"], fits["outstandingBytes"], fits["reservationBytes"]), (False, 70 * G, 0, 2 * G))
        # Two jobs run: one has written 1 of its 3 GiB, the other 5 where it reserved 2 (it owes nothing back).
        runner.running = {"r1": {"disk": {"reservation": 3 * G}, "diskPeak": mock.Mock(last=1 * G)},
                          "r2": {"disk": {"reservation": 2 * G}, "diskPeak": mock.Mock(last=5 * G)},
                          "r3": {"disk": {"reservation": 2 * G}}}                       # started this moment: nothing sampled yet
        self.assertEqual(runner.disk_outstanding(), 4 * G)
        self.assertFalse(runner.disk_look("b", 2 * G)["held"])                          # 70 - 4 - 2 = 64: at the floor, not under it
        held = runner.disk_look("c", 3 * G)                                             # 70 - 4 - 3 = 63
        self.assertEqual((held["held"], held["outstandingBytes"], held["running"], held["floorBytes"], held["recoverBytes"]),
                         (True, 4 * G, 3, 64 * G, 96 * G))
        self.assertEqual(held["said"], "70.0 GiB free, 4.0 GiB reserved by 3 running job(s), its own 3.0 GiB, under the 64.0 GiB floor")
        self.assertIn("admission resumes once 96.0 GiB is free again less what is reserved (the recovery target)", held["why"])

    def test_once_one_was_held_admission_stays_held_until_the_recovery_target_so_a_wave_does_not_flap_at_the_floor(self):
        runner = self.runner()
        self.set_free(60 * G)
        self.assertTrue(runner.disk_look("first", 2 * G)["held"])
        self.set_free(80 * G)                                    # over the floor again, and not yet at the target
        again = runner.disk_look("second", 2 * G)
        self.assertTrue(again["held"])
        self.assertIn("over the 64.0 GiB floor, but admission is held for disk since", again["said"])
        self.assertIn("(by first)", again["said"])
        self.assertEqual(again["heldSince"], runner.disk_held["since"])
        self.set_free(96 * G)
        self.assertFalse(runner.disk_look("second", 2 * G)["held"])
        self.assertIsNone(runner.disk_held)
        self.set_free(80 * G)                                    # and from here the floor alone decides again
        self.assertFalse(runner.disk_look("third", 2 * G)["held"])

    def test_off_measures_nothing_and_a_machine_that_cannot_be_asked_holds_nobody(self):
        self.set_free(1)
        self.assertIsNone(self.runner(mode="off").disk_look("a", 2 * G))
        with mock.patch.object(pipeline, "disk_free", lambda _runner: None):
            self.assertIsNone(self.runner().disk_look("a", 2 * G))

    def test_each_admission_it_reports_is_one_line_once_with_the_figures_and_is_counted(self):
        runner = self.runner()
        self.set_free(50 * G)
        look = runner.disk_look("job-a", 2 * G)
        out = io.StringIO()
        with redirect_stdout(out):
            runner.disk_log("job-a", look, "would-defer")
            runner.disk_log("job-a", look, "would-defer")        # looked at again at the next pass: said once
        self.assertEqual(out.getvalue(), "job-a: disk: would have been deferred (report only): 50.0 GiB free, 0 B reserved by "
                                         "0 running job(s), its own 2.0 GiB, under the 64.0 GiB floor\n")
        line, = [json.loads(l) for l in (runner.state / pipeline.DISK_ADMISSIONS).read_text().splitlines()]
        self.assertEqual({k: line[k] for k in ("schema", "job", "mode", "freeBytes", "outstandingBytes", "reservationBytes", "floorBytes",
                                               "recoverBytes", "running", "decision")},
                         {"schema": "itl-disk-admission/v1", "job": "job-a", "mode": "report", "freeBytes": 50 * G, "outstandingBytes": 0,
                          "reservationBytes": 2 * G, "floorBytes": 64 * G, "recoverBytes": 96 * G, "running": 0, "decision": "would-defer"})
        self.assertTrue(line["at"])
        self.assertEqual(runner.disk_counts, {"reported": 1, "deferred": 0})

    def test_the_free_space_is_the_smaller_of_the_state_directorys_and_the_readiness_stores_when_they_are_two_filesystems(self):
        runner = self.runner().runner
        with mock.patch.dict(os.environ, {disk.FREE_FILE: ""}), \
                mock.patch.object(pipeline.disk, "device", lambda path: 1 if "readiness" in str(path) else 2), \
                mock.patch.object(pipeline.disk, "free", lambda path: 10 * G if "readiness" in str(path) else 90 * G):
            self.assertEqual(pipeline.disk_free(runner), 10 * G)
        asked = []
        with mock.patch.object(pipeline.disk, "device", lambda path: 7), \
                mock.patch.object(pipeline.disk, "free", lambda path: asked.append(path) or 90 * G):
            self.assertEqual((pipeline.disk_free(runner), len(asked)), (90 * G, 1))      # one filesystem: asked once


class AJobsReservation(unittest.TestCase):
    CONFIG = {"runner": {"job_memory_max": 4 * G, "memory": 8 * G, "cpus": 4, "max_timeout": 3600.0, "fetch_allow": []},
              "defaults": pipeline.DEFAULTS["defaults"]}

    def job(self, **resources):
        return {"schema": "itl-job/v2", "id": "20261203-101010-made-up", "title": "A made-up job", "description": "A job that is never run, for its plan.", "purpose": "build",
                "resources": resources, "steps": [{"name": "s", "run": "true"}]}

    def test_a_job_names_its_own_or_takes_the_default_and_a_size_that_is_none_is_a_problem_of_its_file(self):
        self.assertEqual(pipeline.plan(self.job(), self.CONFIG)["diskReservation"], 2 * G)
        self.assertEqual(pipeline.plan(self.job(disk="24G"), self.CONFIG)["diskReservation"], 24 * G)
        self.assertEqual(pipeline.plan(self.job(), {**self.CONFIG, "defaults": {"cpus": 1, "memory": "1G", "duration": "1m", "disk": "512M"}})
                         ["diskReservation"], 512 << 20)
        self.assertEqual(pipeline.validate(self.job(disk="24G"), "job.schema.json"), [])
        self.assertIn("resources.disk: not a size: 'lots' (use 512M, 2G, ...)", pipeline.validate(self.job(disk="lots"), "job.schema.json"))
        first = {"schema": "verification-job/v1", "id": "20261203-101010-made-up", "title": "A made-up job", "description": "A job that is never run, for its plan.", "capabilities": ["test"],
                 "resources": {"disk": "3G"}, "steps": [{"name": "s", "run": "true"}]}
        self.assertEqual(pipeline.validate(first, "job.schema.json"), [])       # a job of the first format may say it too

    def test_the_settings_are_sizes_a_mode_that_is_none_is_refused_and_the_target_is_never_under_the_floor(self):
        with tempfile.TemporaryDirectory() as d:
            settings = Path(d) / "settings.toml"
            settings.write_text('[runner]\ndisk_floor = "10G"\ndisk_recover = "4G"\ndisk_mode = "enforce"\n')
            with mock.patch.dict(os.environ, {"VERIFY_CONFIG": str(settings)}):
                runner = pipeline.load_config()["runner"]
            self.assertEqual((runner["disk_floor"], runner["disk_recover"], runner["disk_mode"]), (10 * G, 10 * G, "enforce"))
            settings.write_text('[runner]\ndisk_mode = "sometimes"\n')
            with mock.patch.dict(os.environ, {"VERIFY_CONFIG": str(settings)}), self.assertRaises(SystemExit) as refused:
                pipeline.load_config()
            self.assertIn("disk_mode is 'sometimes': one of off, report, enforce", str(refused.exception))
        self.assertEqual({k: pipeline.DEFAULTS["runner"][k] for k in ("disk_floor", "disk_recover", "disk_mode")},
                         {"disk_floor": "64G", "disk_recover": "96G", "disk_mode": "report"})      # VF-099's calibration points, report first


class WhatIsMeasuredOfAJob(unittest.TestCase):
    def test_its_attempts_folder_and_for_a_resolution_what_its_resolver_writes_in_the_store_for_its_keys(self):
        with tempfile.TemporaryDirectory() as d:
            store, attempt = Path(d) / "store", Path(d) / "state" / "attempts" / "job" / "001-abc123"
            key, other = "ab" * 32, "cd" * 32
            for made in (f"work/{key[:16]}-1a2b3c4d", f"staging/{key[:16]}-5e6f7a8b", f"staging/{key[:16]}-5e6f7a8b.incoming",
                         f"work/{other[:16]}-9c0d1e2f", f"bundles/{key}"):
                (store / made).mkdir(parents=True)
            runner = {"readiness_dir": store}
            build = {"schema": "itl-job/v2", "purpose": "build", "labels": {"readiness": [key]}}       # not a resolution: its label is only a label
            self.assertEqual(pipeline.job_disk_folders(runner, build, attempt), [attempt])
            resolution = {"schema": "itl-job/v2", "purpose": "resolve", "workload": "resolution", "labels": {"readiness": [key]}}
            self.assertEqual(pipeline.job_disk_folders(runner, resolution, attempt),
                             [attempt, store / f"work/{key[:16]}-1a2b3c4d", store / f"staging/{key[:16]}-5e6f7a8b",
                              store / f"staging/{key[:16]}-5e6f7a8b.incoming"])       # another key's folders and the published bundles are not its use


class TheDrainMark(unittest.TestCase):
    """The mark `drain` writes, as a runner and a view read it. In process, with a folder for the repository's
    shared store ($VERIFY_REPO_STORE): never this checkout's own."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Path(self.tmp.name) / "store"
        self.store.mkdir()
        patch = mock.patch.dict(os.environ, {"VERIFY_REPO_STORE": str(self.store)})
        patch.start()
        self.addCleanup(patch.stop)

    def change(self, command, state, reason="first stop"):
        from types import SimpleNamespace
        with (mock.patch.object(pipeline, "ROOT", state.parent),
              mock.patch.object(pipeline, "load_config", return_value={"runner": {"state_dir": state}}),
              mock.patch.object(pipeline, "admission_report", return_value={"runner": {}, "running": []}),
              mock.patch.object(pipeline, "asked_by", return_value={}), redirect_stdout(io.StringIO()) as output):
            command(SimpleNamespace(json=True, reason=reason))
        return json.loads(output.getvalue())

    # guards: esc-564b3b140dbf4032b4ef85a71d441736
    def test_stop_reason_round_trips_a_filesystem_byte(self):
        state = Path(self.tmp.name) / "state"
        for reason in ("ordinary stop", os.fsdecode(b"stop for file-\xff")):
            self.assertTrue(self.change(pipeline.cmd_drain, state, reason)["changed"])
            self.assertEqual(pipeline.drain_mark(state)["reason"], reason)
            self.assertEqual(self.change(pipeline.cmd_admit, state)["mark"]["reason"], reason)

    def test_both_writers_hold_one_shared_lock_while_reading_the_mark(self):
        one, two = Path(self.tmp.name) / "one", Path(self.tmp.name) / "two"
        read, lock = pipeline.drain_mark, pipeline.fcntl.flock

        def while_reading(state):
            other = two if state == one else one
            with mock.patch.object(pipeline.fcntl, "flock", lambda fd, how: lock(fd, how | pipeline.fcntl.LOCK_NB)):
                with self.assertRaises(BlockingIOError), pipeline.editing_drain(other):
                    self.fail("another workspace could change the mark")
            return read(state)

        with mock.patch.object(pipeline, "drain_mark", side_effect=while_reading):
            self.assertTrue(self.change(pipeline.cmd_drain, one)["changed"])
            self.assertFalse(self.change(pipeline.cmd_drain, two)["changed"])
            self.assertTrue(self.change(pipeline.cmd_admit, two)["changed"])
        self.assertFalse(self.change(pipeline.cmd_admit, one)["changed"])
        self.assertTrue((two / pipeline.NUDGE).is_file())

    def test_admit_preserves_a_replacement_even_when_both_stop_times_match(self):
        state = Path(self.tmp.name) / "state"
        path = pipeline.drain_file(state)
        read = pipeline.drain_mark
        path.write_text('{"at":"same","reason":"first"}')

        def replace_during_read(where):
            old = read(where)
            pipeline.write_json(path, {"at": "same", "reason": "new stop"})
            return old

        with mock.patch.object(pipeline, "drain_mark", side_effect=replace_during_read), self.assertRaisesRegex(SystemExit, "mark changed"):
            self.change(pipeline.cmd_admit, state)
        self.assertEqual(read(state)["reason"], "new stop")
        self.assertFalse((state / pipeline.NUDGE).exists())
        path.write_text("{ half a mark")
        self.assertTrue(self.change(pipeline.cmd_admit, state)["changed"])
        self.assertFalse(path.exists())

    def test_it_is_in_the_store_every_workspace_shares_and_a_runner_reads_it_again_only_when_it_changed(self):
        one, other = Path(self.tmp.name) / "one" / ".state", Path(self.tmp.name) / "other" / ".state"
        self.assertEqual(pipeline.drain_file(one), self.store / "verification-drain.json")
        self.assertEqual(pipeline.drain_file(one), pipeline.drain_file(other))
        self.assertIsNone(pipeline.drain_mark(one))
        runner = pipeline.Runner.__new__(pipeline.Runner)
        runner.state, runner.drain_seen = other, (None, None)
        self.assertIsNone(runner.draining())
        (self.store / "verification-drain.json").write_text(json.dumps(
            {"schema": "itl-job-drain/v1", "at": "2026-12-03T10:00:00+00:00", "by": {"user": "made-up"}, "reason": "the disk fills", "root": "/one"}))
        mark = runner.draining()
        self.assertEqual((mark["at"], mark["reason"], mark["by"], mark["root"]), ("2026-12-03T10:00:00+00:00", "the disk fills", {"user": "made-up"}, "/one"))
        self.assertEqual(pipeline.drain_why(mark), "admission is stopped: draining since 2026-12-03T10:00:00+00:00 (the disk fills); "
                                                   "`python3 jobs/pipeline.py admit` resumes it")
        with mock.patch.object(pipeline, "drain_mark", side_effect=AssertionError("read again though nothing changed")):
            self.assertEqual(runner.draining(), mark)
        (self.store / "verification-drain.json").unlink()
        self.assertIsNone(runner.draining())

    def test_a_mark_that_cannot_be_read_stops_admission_all_the_same(self):
        (self.store / "verification-drain.json").write_text("{ half a mark")
        mark = pipeline.drain_mark(Path(self.tmp.name) / "state")
        self.assertEqual((mark["at"], mark["reason"]), (None, "the mark cannot be read"))
        self.assertIn("admission is stopped", pipeline.drain_why(mark))

    def test_where_there_is_no_shared_store_it_is_in_the_state_directory(self):
        state = Path(self.tmp.name) / "plain" / ".state"
        with mock.patch.object(pipeline, "repo_store", lambda: None):
            self.assertEqual(pipeline.drain_file(state), state / "drain.json")


class Runs(unittest.TestCase):
    """A runner in a throwaway repository, with a file for the machine's free space."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.free = Path(self.tmp.name) / "free"
        self.set_free(500 * G)
        self.env = {"VERIFY_DISKFREE_FILE": str(self.free)}

    def set_free(self, n):
        partial = self.free.with_suffix(".new")
        partial.write_text(f"{n}\n")
        partial.replace(self.free)

    def repo(self, **runner):
        repo = Repo(poll_seconds=1, **runner)
        self.addCleanup(repo.close)
        return repo

    def start(self, repo, *args):
        proc = subprocess.Popen([sys.executable, repo.ENTRY, "run", "--rev", "HEAD", *args], cwd=repo.dir, text=True, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, env=dict(os.environ, VERIFY_REPO=str(repo.dir), **self.env))
        self.addCleanup(lambda: proc.poll() is None and proc.kill())
        return proc

    def wait_for(self, what, test, seconds=60):
        deadline = time.monotonic() + seconds
        while True:
            found = test()
            if found:
                return found
            if time.monotonic() > deadline:
                self.fail(f"waited {seconds} s for {what}")
            time.sleep(0.1)

    def row(self, repo, job_id):
        view = json.loads(repo.pipeline("view", "--rev", "HEAD", env=self.env).stdout)
        return next(job for job in view["jobs"] if job["id"] == job_id), view

    def admissions(self, repo):
        path = repo.dir / "verification/.state/disk-admissions.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


class TheFloorReportsFirst(Runs):
    def test_report_only_logs_the_admission_it_would_have_deferred_starts_the_job_and_measures_it_through_collection(self):
        repo = self.repo()
        roomy = repo.submit2("Starts with room", "build", "--run", "true", "--memory", "64M")
        repo.commit("a job")
        out = repo.pipeline("run", "--rev", "HEAD", env=self.env).stdout
        self.assertIn("disk: a floor of 64.0 GiB free at admission, held until 96.0 GiB is free again, report only", out)
        self.assertIn("500.0 GiB free now", out)
        self.assertNotIn("would have been deferred", out)
        self.assertEqual(self.admissions(repo), [])
        self.assertEqual(repo.result(roomy, False)["disk"]["wouldDefer"], False)

        self.set_free(50 * G)                        # under the 64 GiB floor: a wave has taken the disk
        tight = repo.submit2("Starts under the floor", "build", "--run", "head -c 3145728 /dev/zero > scratch.bin; sleep 1",
                             "--memory", "64M", "--disk", "4G")
        repo.commit("another job")
        out = repo.pipeline("run", "--rev", "HEAD", env=self.env).stdout
        self.assertIn(f"{tight}: disk: would have been deferred (report only): 50.0 GiB free, 0 B reserved by 0 running job(s), "
                      f"its own 4.0 GiB, under the 64.0 GiB floor", out)
        self.assertIn(f"{tight}: passed", out, "report only: it ran all the same")
        line, = self.admissions(repo)
        self.assertEqual((line["schema"], line["job"], line["mode"], line["decision"], line["freeBytes"], line["outstandingBytes"],
                          line["reservationBytes"], line["floorBytes"], line["recoverBytes"], line["running"]),
                         ("itl-disk-admission/v1", tight, "report", "would-defer", 50 * G, 0, 4 * G, 64 * G, 96 * G, 0))
        result = repo.result(tight, False)
        used = result["disk"]
        self.assertEqual((used["reservationBytes"], used["freeAtStartBytes"], used["wouldDefer"], used["covers"]), (4 * G, 50 * G, True, ["attempt"]))
        self.assertGreaterEqual(used["peakBytes"], 3 << 20, "the three megabytes its step wrote into its work directory")
        self.assertGreaterEqual(used["peakBytes"], used["endBytes"])
        self.assertLess(used["retainedBytes"], 1 << 20, "a passed job's work directory is released when it ends")
        self.assertGreaterEqual(used["samples"], 2)
        self.assertEqual(pipeline.validate(result, "result.schema.json"), [])

        status = repo.pipeline("status", "--rev", "HEAD", env=self.env).stdout
        self.assertIn("disk: 50.0 GiB free, floor 64.0 GiB, recovery target 96.0 GiB, mode report; no runner is at work here", status)
        repo.pipeline("collect", env=self.env)
        collected = repo.result(tight)
        self.assertGreater(collected["collected"]["disk"]["resultBytes"], 0)
        self.assertEqual(collected["collected"]["disk"]["retainedBytes"], pipeline.disk.used(collected["attempt"]["folder"]))
        self.assertEqual(pipeline.validate(collected, "result.schema.json"), [])

    @cost("tool")
    def test_enforced_a_job_waits_under_the_floor_with_the_reason_in_the_view_and_starts_once_the_target_is_back(self):
        repo = self.repo(disk_mode="enforce")
        job_id = repo.submit2("Waits for disk", "build", "--run", "true", "--memory", "64M", "--disk", "4G")
        repo.commit("a job")
        self.set_free(50 * G)
        out = repo.pipeline("run", "--rev", "HEAD", env=self.env).stdout      # nothing runs that could free the room: it says so and ends
        self.assertIn(f"{job_id}: not started: disk: 50.0 GiB free, 0 B reserved by 0 running job(s), its own 4.0 GiB, under the 64.0 GiB floor; "
                      f"admission resumes once 96.0 GiB is free again less what is reserved (the recovery target); rerun when there is room", out)
        self.assertEqual([(l["job"], l["decision"], l["mode"]) for l in self.admissions(repo)], [(job_id, "deferred", "enforce")])
        self.assertFalse((repo.dir / "verification/.state/attempts" / job_id).exists(), "no attempt of it was begun")

        runner = self.start(repo, "--watch")
        row, view = self.wait_for("the runner to defer it", lambda: (lambda r, v: (r, v) if r["state"] == "deferred" else None)(*self.row(repo, job_id)))
        self.assertIn("disk: 50.0 GiB free", row["why"])
        self.assertIn("under the 64.0 GiB floor", row["why"])
        self.assertIn("96.0 GiB is free again", row["why"])
        self.assertEqual((view["disk"]["mode"], view["disk"]["deferred"], view["disk"]["floorBytes"]), ("enforce", 1, 64 * G))
        self.set_free(80 * G)                        # over the floor with its 4 GiB, and under the target: still held
        row, _ = self.wait_for("the reason to name the hold", lambda: (lambda r, v: (r, v) if "admission is held for disk since" in (r["why"] or "") else None)(*self.row(repo, job_id)))
        self.assertEqual(row["state"], "deferred")
        self.set_free(200 * G)
        staged = repo.dir / "verification/.state/results" / job_id / "result.json"
        self.wait_for("the job to run once the room is back", staged.exists)
        runner.send_signal(signal.SIGTERM)
        out = runner.communicate(timeout=60)[0]
        self.assertIn(f"{job_id}: disk: deferred: 50.0 GiB free", out)
        self.assertIn(f"{job_id}: disk: admitted: it was deferred for disk, and the room is back (200.0 GiB free", out)
        self.assertEqual(repo.result(job_id, False)["status"], "passed")
        self.assertEqual([l["decision"] for l in self.admissions(repo)], ["deferred", "deferred", "admitted-after-recovery"])
        self.assertEqual(repo.result(job_id, False)["disk"]["wouldDefer"], False)


class ADrainStopsAdmissionAndNothingElse(Runs):
    @cost("tool")
    def test_the_running_job_finishes_the_next_is_deferred_with_the_reason_and_admit_lets_it_run(self):
        repo = self.repo(workers=1)
        first = repo.submit2("Runs when the drain comes", "build", "--run", "sleep 3", "--memory", "64M", "--priority", "5")
        second = repo.submit2("Would start next", "build", "--run", "true", "--memory", "64M")
        repo.commit("two jobs")
        runner = self.start(repo, "--watch")
        state = repo.dir / "verification/.state"
        self.wait_for("the first job to start", lambda: (state / "claims" / first).exists())
        said = json.loads(repo.pipeline("drain", "--reason", "the disk fills", "--json").stdout)
        self.assertEqual((said["schema"], said["draining"], said["changed"], said["mark"]["reason"], said["running"], said["runner"]["atWork"]),
                         ("itl-job-drain/v1", True, True, "the disk fills", [first], True))
        self.assertTrue(said["mark"]["by"]["pid"] and said["mark"]["by"]["user"], "the mark records who asked")
        why = f"admission is stopped: draining since {said['mark']['at']} (the disk fills); `python3 jobs/pipeline.py admit` resumes it"
        # The first job runs to its end: a drain cancels nothing.
        self.wait_for("the first job to finish", (state / "results" / first / "result.json").exists)
        self.assertEqual(repo.result(first, False)["status"], "passed", "it finished: it was not cancelled")
        row, view = self.wait_for("the second job to be deferred by the drain",
                                  lambda: (lambda r, v: (r, v) if r["why"] == why else None)(*self.row(repo, second)))
        self.assertEqual((row["state"], view["runner"]["atWork"], view["drain"]["reason"], view["drain"]["at"]),
                         ("deferred", True, "the disk fills", said["mark"]["at"]))
        self.assertFalse((state / "attempts" / second).exists(), "with a worker free and the runner at work, no attempt of the second was begun")
        again = json.loads(repo.pipeline("drain", "--reason", "another reason", "--json").stdout)       # asked twice: the first mark stays
        self.assertEqual((again["changed"], again["mark"]["at"], again["mark"]["reason"]), (False, said["mark"]["at"], "the disk fills"))
        self.assertIn(f"draining since {said['mark']['at']} (the disk fills)", repo.pipeline("status", "--rev", "HEAD").stdout)

        resumed = json.loads(repo.pipeline("admit", "--json").stdout)
        self.assertEqual((resumed["draining"], resumed["changed"], resumed["mark"]["reason"], resumed["runner"]["atWork"]), (False, True, "the disk fills", True))
        self.wait_for("the second job to run once admission is resumed", (state / "results" / second / "result.json").exists)
        self.assertEqual(json.loads(repo.pipeline("admit", "--json").stdout)["changed"], False)       # nothing to resume: said, and no error
        self.assertIsNone(self.row(repo, second)[1]["drain"])
        runner.send_signal(signal.SIGTERM)
        out = runner.communicate(timeout=60)[0]
        self.assertEqual(repo.result(second, False)["status"], "passed")
        self.assertIn(f"{why}. Running jobs finish; nothing new starts", out)
        self.assertIn("admission resumed: the drain was lifted", out)
        self.assertLess(out.index(f"{first}: passed"), out.index(f"{second}: started"), "the second started only after the admit")
        self.assertLess(out.index("admission resumed"), out.index(f"{second}: started"))

    def test_a_runner_started_while_the_drain_holds_starts_nothing_says_why_and_ends(self):
        repo = self.repo()
        job_id = repo.submit2("Committed before the drain", "build", "--run", "true", "--memory", "64M")
        repo.commit("a job")
        at = json.loads(repo.pipeline("drain", "--json").stdout)["mark"]["at"]            # no reason given: none is made up
        why = f"admission is stopped: draining since {at}; `python3 jobs/pipeline.py admit` resumes it"
        idle = repo.pipeline("run", "--rev", "HEAD", env=self.env)
        self.assertEqual(idle.returncode, 0)
        self.assertIn(f"{job_id}: left waiting: {why}", idle.stdout)
        self.assertIn("finished 0 job(s)", idle.stdout)
        self.assertFalse((repo.dir / "verification/.state/attempts" / job_id).exists())
        row, view = self.row(repo, job_id)
        self.assertEqual((row["state"], row["why"], view["idle"]), ("queued", why, False), "with no runner at work the view still says why it does not start")
        self.assertIn("admission resumed: it was stopped since", repo.pipeline("admit").stdout)
        self.assertIn(f"{job_id}: passed", repo.pipeline("run", "--rev", "HEAD", env=self.env).stdout)


if __name__ == "__main__":
    unittest.main()
