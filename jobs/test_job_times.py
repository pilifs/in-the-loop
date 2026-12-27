#!/usr/bin/env python3
"""Tests of jobs/job_times.py and of what the pipeline records with it: when a job was written, announced, first
seen by a runner and admitted, what a result keeps of that (`timing.queue`), and what the views say.

  python3 jobs/test_job_times.py

The first classes give the record its times by hand (a stand-in clock); the last runs a job in a throwaway
repository, from its submission to its collected result.
"""

import contextlib
import datetime as dt
import io
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ["VERIFY_MACHINE_CONFIG"] = ""
os.environ.setdefault("ITL_ORIGINALS_OFF", "1")
import job_times  # noqa: E402
import lifecycle  # noqa: E402
import test_formats  # noqa: E402
from test_formats import Repo  # noqa: E402

del test_formats   # its tests are its own: only the helper is used here


def at(clock: str) -> str:
    return f"2026-12-04T{clock}+00:00"


class TheRecord(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp(prefix="job-times-")
        self.addCleanup(lambda: __import__("shutil").rmtree(self.folder, ignore_errors=True))
        self.path = job_times.file(None, self.folder)

    def record(self, job, event, clock, **fields):
        return job_times.record(self.path, job, event, at(clock), **fields)

    def jsoup(self):
        """The first review job of jsoup #2615 as its session's log gives it (2026-12-04): written at 10:15:30,
        its commit made and announced at 10:30:15 with no runner at work, started at 10:55:24."""
        self.record("review", "written", "10:15:30", by="submit --manifest")
        self.record("review", "announced", "10:30:15")
        self.record("review", "seen", "10:55:20", pid=7)
        self.record("review", "admitted", "10:55:24", pid=7)
        return job_times.by_job(self.path)["review"]

    def test_the_first_of_a_moment_stands_and_an_admission_is_kept_for_each_attempt(self):
        self.assertTrue(self.record("a", "written", "10:00:00"))
        self.assertFalse(self.record("a", "written", "10:05:00"))        # a second writer does not move the first
        self.assertTrue(self.record("a", "decided", "10:01:00", state="deferred", why="all workers busy"))
        self.assertFalse(self.record("a", "decided", "10:01:30", state="deferred", why="3 of 4 CPUs in use"))
        self.assertTrue(self.record("a", "decided", "10:02:00", state="waiting", why="its prerequisite has not finished"))
        self.assertTrue(self.record("a", "admitted", "10:03:00"))
        self.assertTrue(self.record("a", "admitted", "10:09:00"))        # it was cancelled and ran again
        rows = job_times.by_job(self.path)["a"]
        self.assertEqual([r["event"] for r in rows], ["written", "decided", "decided", "admitted", "admitted"])
        self.assertEqual(job_times.moments(rows, at("10:03:01"))["admitted"]["at"], at("10:03:00"))   # the first attempt's
        self.assertEqual(job_times.moments(rows, at("10:09:00"))["admitted"]["at"], at("10:09:00"))   # the second's
        self.assertEqual([d["state"] for d in job_times.decisions(rows)], ["deferred", "waiting"])

    def test_a_caller_that_keeps_its_account_reads_only_what_others_added(self):
        known = job_times.Seen()
        self.assertTrue(job_times.record(self.path, "a", "seen", at("10:00:00"), known))
        self.assertFalse(job_times.record(self.path, "a", "seen", at("10:00:01"), known))
        self.record("b", "seen", "10:00:02")                              # another runner's line, written meanwhile
        with mock.patch.object(job_times, "rows", side_effect=AssertionError("the whole file is not read again")):
            self.assertFalse(job_times.record(self.path, "b", "seen", at("10:00:03"), known))
            self.assertFalse(job_times.record(self.path, "b", "seen", at("10:00:04"), known))
        self.assertEqual(known.offset, Path(self.path).stat().st_size)
        self.assertEqual(len(job_times.rows(self.path)), 2)

    def test_a_record_that_cannot_be_written_changes_nothing_and_raises_nothing(self):
        blocked = Path(self.folder) / "a-file"
        blocked.write_text("")
        self.assertFalse(job_times.record(blocked / "below" / job_times.LOCAL, "a", "written", at("10:00:00")))
        Path(self.path).write_text('{"schema": "itl-job-times/v1", "job": "a", "event": "written", "at": "' + at("10:00:00") + '"}\n{"cut off')
        self.assertEqual(len(job_times.rows(self.path)), 1)             # a line cut off by a crash is no row

    def test_submission_to_start_is_measured_span_by_span_and_the_spans_add_up(self):
        block = job_times.block(self.jsoup(), at("10:55:24"))
        self.assertEqual(block["writtenToStart"], {"seconds": 2394.0, "state": "measured"})       # 39 min 54 s
        self.assertEqual([block[k]["seconds"] for k in ("writtenToAnnounced", "announcedToSeen", "seenToAdmitted", "admittedToStart")],
                         [885.0, 1505.0, 4.0, 0.0])
        self.assertEqual(sum(block[k]["seconds"] for k in ("writtenToAnnounced", "announcedToSeen", "seenToAdmitted", "admittedToStart")),
                         block["writtenToStart"]["seconds"])
        self.assertIs(block["runnerAtWorkWhenAnnounced"], False)
        self.assertEqual(job_times.said(block), "started 39m54s after it was written (14m45s to the first nudge for this job, "
                                                "25m05s from nudge to first sighting, 4s from first sighting to admission), "
                                                "no runner was active at the first nudge")

    def test_what_nobody_recorded_is_unknown_and_never_zero(self):
        self.record("old", "admitted", "10:55:24")                       # a job written by a line that records nothing
        block = job_times.block(job_times.by_job(self.path)["old"], at("10:55:25"))
        self.assertEqual(block["writtenToStart"], {"seconds": None, "state": "unknown"})
        self.assertEqual(block["admittedToStart"], {"seconds": 1.0, "state": "measured"})
        self.assertIsNone(block["writtenAt"])
        self.assertNotIn("runnerAtWorkWhenAnnounced", block)             # nobody announced it: neither heard nor unheard
        self.assertEqual(job_times.said(block), "")
        self.assertIsNone(job_times.block(None, at("10:55:25")))        # nothing at all on record: no block, not a block of zeros
        self.assertIsNone(job_times.block([], at("10:55:25")))

    def test_a_result_keeps_the_block_and_a_result_of_before_has_none(self):
        job = {"submitted": {"at": "2026-12-03T22:42:25+00:00"}, "steps": [{"run": "true"}]}   # a batch's job: its manifest's `created`
        result = {"status": "passed", "startedAt": at("10:55:24"), "finishedAt": at("11:00:27"), "wallSeconds": 303.0, "attention": [],
                  "steps": [], "runner": {"isolation": "none"}}
        timing = lifecycle.facets(job, result, queue=job_times.block(self.jsoup(), result["startedAt"]))["timing"]
        self.assertEqual(timing["queueWait"], {"seconds": 43979.0, "state": "measured"})        # 12 h 13 min: from the manifest's time
        self.assertEqual(timing["queue"]["writtenToStart"], {"seconds": 2394.0, "state": "measured"})   # 40 min: from the command's
        self.assertNotIn("queue", lifecycle.facets(job, result)["timing"])
        self.assertNotIn("queue", lifecycle.facets(job, result, derived=True)["timing"])

    def test_a_job_that_waits_says_since_when_and_whether_a_runner_was_active(self):
        self.record("w", "written", "10:15:30")
        shown = job_times.shown(job_times.by_job(self.path)["w"], at("10:16:30"))
        self.assertEqual((shown["waitingSeconds"], job_times.said(shown)), (60.0, "written 1m00s ago, no runner sighting recorded"))
        self.record("w", "announced", "10:30:15", root="/somewhere")
        shown = job_times.shown(job_times.by_job(self.path)["w"], at("10:54:30"))
        self.assertEqual(job_times.said(shown), "written 39m00s ago, no runner was active at the first nudge, no runner sighting recorded")
        self.record("h", "written", "10:15:30")
        self.record("h", "announced", "10:15:40", runner=4242)
        self.record("h", "seen", "10:15:41")
        self.record("h", "decided", "10:15:41", state="deferred", why="all workers busy")
        shown = job_times.shown(job_times.by_job(self.path)["h"], at("10:20:30"))
        self.assertEqual(job_times.said(shown), "written 5m00s ago, a runner was active at the first nudge")
        self.assertEqual(shown["decisions"], [{"state": "deferred", "why": "all workers busy", "at": at("10:15:41")}])
        self.record("h", "admitted", "10:21:00")
        self.assertNotIn("waitingSeconds", job_times.shown(job_times.by_job(self.path)["h"], at("10:22:00")))


class WaitExplanation(unittest.TestCase):
    def stamp(self, seconds):
        return (dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc) + dt.timedelta(seconds=seconds)).isoformat()

    def events(self, written, nudge, sight, admission=None):
        return [dict(event=event, at=self.stamp(seconds), runner=7) for event, seconds in
                zip(("written", "announced", "seen", "admitted"), (written, nudge, sight, admission)) if seconds is not None]

    def block(self, written, nudge, sight, admission, start):
        return job_times.block(self.events(written, nudge, sight, admission), self.stamp(start) if start is not None else None)

    def output(self, fn, **kwargs):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(fn(SimpleNamespace(**kwargs)), 0)
        return out.getvalue()

    def report(self, queue, *, attention=False):
        import pipeline
        result = dict(id="example", summary="finished", job=dict(spec={}), sourceCommit="a" * 40, outputs=[],
                      status="failed" if attention else "passed", timing={"queue": queue}, steps=[], attention=[],
                      operationalReasons=[{"level": "action", "reason": "job-failed"}] if attention else [],
                      startedAt=queue["startedAt"], finishedAt=self.stamp(200))
        original = json.dumps(queue)
        with mock.patch.object(pipeline, "load_results", return_value=[result]), mock.patch.object(pipeline, "result_rel", return_value="fixture"):
            human = self.output(pipeline.cmd_report, ids=[], format="md", tail=2)
            data = json.loads(self.output(pipeline.cmd_report, ids=[], format="json", tail=2))
        self.assertEqual(json.dumps(data["results"][0]["queue"]), original)
        return human

    def test_a_late_nudge_is_no_part_of_the_clean_reports_wait(self):
        queue = self.block(0, 79, 75, 75, 75)
        self.assertEqual(queue["writtenToAnnounced"]["seconds"], 79)
        self.assertEqual(queue["announcedToSeen"], {"state": "measured", "seconds": 0})
        report = self.report(queue)
        self.assertIn("started 1m15s after it was written, first nudge recorded after start", report)
        self.assertNotIn("1m19s", report)
        self.assertNotIn("announced to a runner", report)

    def test_polling_before_a_nudge_leaves_only_the_disjoint_measured_part(self):
        queue = self.block(0, 20, 10, 30, 30)
        self.assertEqual([queue[field]["seconds"] for field in ("writtenToAnnounced", "seenToAdmitted")], [20, 20])
        report = self.report(queue, attention=True)
        self.assertEqual(report.count("20s"), 1)
        self.assertIn("started 30s after it was written (20s from first sighting to admission)", report)
        self.assertIn("first nudge recorded after first sighting", report)
        self.assertNotIn("after it was written", self.report(queue))
        self.assertNotIn("after it was written", self.report(self.block(0, 10, 20, 40, 59)))
        self.assertIn("started 1m00s", self.report(self.block(0, 10, 20, 40, 60)))

    def test_pending_status_names_the_clock_and_keeps_both_json_forms(self):
        import pipeline
        pending = job_times.shown(self.events(None, 10, None), self.stamp(85))
        job = dict(id="example", title="pending job", state="queued", times=pending)
        view = dict(snapshot=dict(revision="a" * 40, views={}), jobs=[job], priorities=dict(uncommittedChanges=False))
        with (mock.patch.multiple(pipeline, view_of=lambda *_: view, collection_states=lambda *_: [{}],
                                  transfer_cases=lambda: [], proposed_sources=lambda: []),
              mock.patch.object(pipeline.readiness, "oversized", return_value=[])):
            def status(structured=False, ids=()):
                return self.output(pipeline.cmd_status, ids=ids, json=structured, all=False)

            row = status()
            self.assertIn("first nudge for this job 1m15s ago, a runner was active then, write time unknown", row)
            self.assertIn("no runner sighting recorded", row)
            self.assertNotIn("written", row)
            self.assertEqual(json.loads(status(True, ["example"])), {"jobs": [job]})
            self.assertEqual(json.loads(status(True))["pending"], [
                "example  pending job; written 1m15s ago, announced to a runner at work, not seen by a runner yet"])
            for age, expected in ((59, False), (60, True)):
                job["times"] = job_times.shown(self.events(None, 10, None), self.stamp(10 + age))
                self.assertEqual("first nudge" in status(), expected)
            job["times"] = job_times.shown(self.events(0, 20, 10), self.stamp(90))
            self.assertIn("written 1m30s ago, first nudge recorded after first sighting", status())

    def test_unknown_times_and_runner_presence_are_distinct_from_zero_and_absence(self):
        self.assertEqual(job_times.said(self.block(0, None, None, None, 0)), "started 0s after it was written")
        self.assertEqual(job_times.said(self.block(0, 10, 20, 25, None)), "")
        self.assertEqual(job_times.said(self.block(None, 10, 20, 25, 75)), "")
        self.assertEqual(job_times.said(self.block(0, None, 10, 70, 75)),
                         "started 1m15s after it was written (1m00s from first sighting to admission)")
        self.assertNotIn("1m19s", job_times.said(self.block(0, 79, None, 70, 90)))
        self.assertIn("start recorded before write", job_times.said(self.block(10, 25, 30, 40, 5)))
        times = self.block(0, 0, 0, 0, 0)
        self.assertIn("started 0s", job_times.said(times))
        times.pop("runnerAtWorkWhenAnnounced")
        self.assertNotIn("runner", job_times.said(times))
        times["runnerAtWorkWhenAnnounced"] = False
        self.assertIn("no runner was active", job_times.said(times))

    def test_the_displayed_parts_fit_even_when_the_clocks_round_independently(self):
        self.assertEqual(job_times.clock(3601), "1h00m")
        for times, excess in ((self.block(0, 1.6, 3.2, 3.2, 3.2), "2s from nudge"),
                              (self.block(0, 3599, 3601, 3601, 3601), "2s from nudge")):
            self.assertNotIn(excess, job_times.said(times))
            self.assertIn("to the first nudge", job_times.said(times))


class TheQueueOfManyWorkspaces(unittest.TestCase):
    """Each workspace's `@-` is a commit of the queue. A job an earlier commit gave is not read again at a later one."""

    def test_a_job_file_is_read_and_its_source_looked_up_at_the_first_commit_that_has_it_alone(self):
        import pipeline
        files = {"first": ["verification/jobs/2026/12/04/20261204-100000-a.json", "verification/jobs/2026/12/04/20261204-100001-b.json"],
                 "second": ["verification/jobs/2026/12/04/20261204-100000-a.json", "verification/jobs/2026/12/04/20261204-100001-b.json",
                            "verification/jobs/2026/12/04/20261204-100002-c.json"]}
        read, looked_up = [], []

        def git(*args, check=True, binary=False):
            if args[0] == "ls-tree":
                return mock.Mock(stdout="".join(f"b10b {path}\n" for path in files[args[3]]), returncode=0)
            if args[0] == "log" and "--full-history" in args:
                self.assertTrue(binary)
                rev = args[-3]
                looked_up.append((rev, "batch"))
                return mock.Mock(stdout=("@c0ffee\0Queue it\n\0\0\n" + "\0".join(files[rev]) + "\0").encode(),
                                 returncode=0)
            if args[0] == "log":
                looked_up.append((args[3], args[5]))
                return mock.Mock(stdout="c0ffee\nQueue it\n", returncode=0)
            if args[0] == "rev-parse":
                return mock.Mock(stdout="c0ffee\n", returncode=0)
            raise AssertionError(args)

        def show_many(commit, paths, blobs):
            read.extend((commit, p) for p in paths)
            return {p: json.dumps({"id": Path(p).stem, "title": Path(p).stem}).encode() for p in paths}

        with mock.patch.object(pipeline, "git", git), mock.patch.object(pipeline, "show_many", show_many):
            jobs = pipeline.queued_jobs(["first", "second"], lambda job_id: True, [])
        self.assertEqual([j["id"] for j, _, _ in jobs], ["20261204-100000-a", "20261204-100001-b", "20261204-100002-c"])
        self.assertEqual([c for c, _ in read], ["first", "first", "second"])              # three reads, not five
        self.assertEqual(looked_up, [("first", "batch"), ("second", files["second"][-1])])
        self.assertEqual(read[-1][1], files["second"][-1])


class FromItsSubmissionToItsResult(unittest.TestCase):
    def repo(self, **runner):
        repo = Repo(**runner)
        self.addCleanup(repo.close)
        return repo

    def test_a_job_announced_with_no_runner_at_work_says_so_in_its_view_its_result_and_the_report(self):
        repo = self.repo()
        job = repo.submit2("Waits for a runner", "build", "--run", "true")
        repo.commit("queue it")
        said = repo.pipeline("nudge").stdout
        self.assertIn("no runner is at work, and this announcement starts none", said)
        self.assertNotIn("verification loop", said)                      # retired on 2026-11-27: nothing looks at the queue for it
        recorded = job_times.by_job(repo.dir / "verification/.state" / job_times.LOCAL)[job]
        self.assertEqual([r["event"] for r in recorded], ["written", "announced"])
        self.assertEqual(recorded[0]["by"], "submit")
        time.sleep(1.1)
        row = next(j for j in json.loads(repo.pipeline("view", "--rev", "HEAD").stdout)["jobs"] if j["id"] == job)
        self.assertIs(row["times"]["runnerAtWorkWhenAnnounced"], False)
        self.assertGreaterEqual(row["times"]["waitingSeconds"], 1.0)
        self.assertNotIn("seenAt", row["times"])
        repo.pipeline("run", "--rev", "HEAD")
        repo.pipeline("collect")
        result = json.loads(next((repo.dir / "verification/results").rglob("result.json")).read_text())
        queue = result["timing"]["queue"]
        self.assertEqual([queue[k] is not None for k in ("writtenAt", "announcedAt", "seenAt", "admittedAt", "startedAt")], [True] * 5)
        self.assertEqual(queue["startedAt"], result["startedAt"])
        self.assertTrue(all(queue[k]["state"] == "measured" for k in ("writtenToAnnounced", "announcedToSeen", "seenToAdmitted", "admittedToStart", "writtenToStart")))
        self.assertGreaterEqual(queue["announcedToSeen"]["seconds"], 1.0)      # the wait for a runner is the job's own, and measured
        self.assertIs(queue["runnerAtWorkWhenAnnounced"], False)
        listed = json.loads(repo.pipeline("report", "--format", "json").stdout)["results"][0]
        self.assertEqual(listed["queue"]["writtenToStart"], queue["writtenToStart"])
        row = next(j for j in json.loads(repo.pipeline("view", "--rev", "HEAD", job).stdout)["jobs"] if j["id"] == job)
        self.assertEqual(row["result"]["timing"]["queue"]["announcedAt"], queue["announcedAt"])
        self.assertNotIn("waitingSeconds", row["times"])                  # admitted: it waits no more

    def test_what_a_runner_said_of_a_job_before_it_started_it_is_kept_with_the_reason(self):
        """A job that waits on another: the runner says `waiting` of it, with why, before it admits it. The time
        between a runner's first sight of a job and its admission is then accounted for by what the runner said."""
        repo = self.repo()
        first = repo.submit2("Runs first", "build", "--run", "sleep 1")
        after = repo.submit2("Runs once the first passed", "build", "--needs", first, "--run", "true")
        repo.commit("queue both")
        repo.pipeline("run", "--rev", "HEAD")
        recorded = job_times.by_job(repo.dir / "verification/.state" / job_times.LOCAL)
        self.assertEqual([r["event"] for r in recorded[first]], ["written", "seen", "admitted"])     # nothing held it back
        self.assertEqual([r["event"] for r in recorded[after]], ["written", "seen", "decided", "admitted"])
        said = next(r for r in recorded[after] if r["event"] == "decided")
        self.assertEqual(said["state"], "waiting")
        self.assertIn(first, said["why"])
        repo.pipeline("collect")
        results = {json.loads(p.read_text())["id"]: json.loads(p.read_text()) for p in (repo.dir / "verification/results").rglob("result.json")}
        queue = results[after]["timing"]["queue"]
        self.assertEqual([(d["state"], d["at"]) for d in queue["decisions"]], [("waiting", said["at"])])
        self.assertGreaterEqual(queue["seenToAdmitted"]["seconds"], 1.0)          # it waited for the first one, and that is said
        self.assertNotIn("decisions", results[first]["timing"]["queue"])
        self.assertNotIn("runnerAtWorkWhenAnnounced", queue)                       # nobody announced it: neither heard nor unheard

    def test_a_batchs_job_is_timed_from_the_command_that_wrote_it_not_from_its_manifests_date(self):
        repo = self.repo()
        manifest = {"schema": "itl-job-batch/v1", "batch": "old-manifest", "title": "A batch written days after its manifest",
                    "created": "2026-12-01T10:00:00+00:00", "submitted": {"by": "a test"},
                    "template": {"title": "Build {row}", "description": "One row of a batch whose manifest is days old: its job is "
                                                                        "timed from the command that wrote it.",
                                 "purpose": "build", "resources": {"cpus": 1, "memory": "128M", "duration": "1m"},
                                 "steps": [{"name": "build", "run": "true"}]},
                    "rows": [{"row": "one"}, {"row": "two"}]}
        path = repo.dir / "manifest.json"
        path.write_text(json.dumps(manifest))
        said = repo.pipeline("submit", "--manifest", str(path), "--json")
        jobs = [row["job"] for row in json.loads(said.stdout)["rows"]]
        self.assertEqual(len(jobs), 2)
        times = job_times.by_job(repo.dir / "verification/.state" / job_times.LOCAL)
        self.assertEqual({j: [r["event"] for r in times[j]] for j in jobs}, {j: ["written"] for j in jobs})
        self.assertEqual(times[jobs[0]][0]["batch"], "old-manifest")
        first = times[jobs[0]][0]["at"]
        repo.pipeline("submit", "--manifest", str(path), "--json")       # the same manifest again: the jobs are there, and so is when they were written
        self.assertEqual(job_times.by_job(repo.dir / "verification/.state" / job_times.LOCAL)[jobs[0]][0]["at"], first)
        self.assertEqual(len(job_times.rows(repo.dir / "verification/.state" / job_times.LOCAL)), 2)
        repo.commit("queue the batch")
        repo.pipeline("run", "--rev", "HEAD")
        repo.pipeline("collect")
        for result in (json.loads(p.read_text()) for p in (repo.dir / "verification/results").rglob("result.json")):
            self.assertGreater(result["timing"]["queueWait"]["seconds"], 86400)                # from the manifest's `created`
            self.assertLess(result["timing"]["queue"]["writtenToStart"]["seconds"], 120)       # from the command that wrote it
            self.assertIsNone(result["timing"]["queue"]["announcedAt"])                        # nobody announced it: unknown, said as that
            self.assertEqual(result["timing"]["queue"]["writtenToAnnounced"], {"seconds": None, "state": "unknown"})


if __name__ == "__main__":
    unittest.main()
