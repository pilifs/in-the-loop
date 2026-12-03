#!/usr/bin/env python3
"""Tests of the lifecycle view (`jobs/pipeline.py view`, itl-job-lifecycle/v1): every job with one state and its
reason, read by the keepers in place of lines of text. Each in a throwaway repository.

  python3 jobs/test_view.py
"""

import json
import shutil
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ["VERIFY_MACHINE_CONFIG"] = ""
os.environ.setdefault("ITL_ORIGINALS_OFF", "1")
import test_formats  # noqa: E402
from test_formats import DESCRIPTION, Repo  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402

del test_formats   # its tests are its own: only the helper is used here


class View(unittest.TestCase):
    def repo(self, **runner):
        repo = Repo(**runner)
        self.addCleanup(repo.close)
        return repo

    def view(self, repo, *args, check=True):
        proc = repo.pipeline("view", "--rev", "HEAD", *args, check=check)
        return json.loads(proc.stdout), proc.returncode


class AJobsSubmissionTime(View):
    """An id is stable, so the time it begins with is when its request was first written: when the job was submitted
    is said beside it (the pin job `20261201-170000-...` was submitted at 19:33Z on 2026-12-02)."""

    def test_is_beside_its_id_in_the_view_the_status_and_the_report(self):
        repo = self.repo()
        today = repo.submit2("Submitted when its id says", "build", "--run", "true")
        reused = repo.submit2("Made again from an earlier request", "build", "--run", "true")
        # The same job submitted on a later day than its request was written: its id is the request's, and stays.
        path, old = repo.job_path(reused), reused
        made = f"{old[:4]}-{old[4:6]}-{old[6:8]}"
        job = json.loads(path.read_text())
        job["submitted"]["at"] = "2031-12-02T19:33:10+00:00"
        path.write_text(json.dumps(job, indent=2) + "\n")
        repo.commit("jobs")
        view, _ = self.view(repo)
        rows = {j["id"]: j for j in view["jobs"]}
        self.assertEqual(rows[old]["submittedAt"], "2031-12-02T19:33:10+00:00")
        self.assertEqual(rows[today]["submittedAt"], repo.job(today)["submitted"]["at"])
        self.assertEqual(list(rows[old])[:2], ["id", "submittedAt"])  # beside the id
        status = repo.pipeline("status", "--rev", "HEAD").stdout
        self.assertIn(f"{old}  Made again from an earlier request  (submitted 2031-12-02 19:33Z, under an id of {made})", status)
        self.assertNotIn("Submitted when its id says  (submitted", status)  # an id of the day it was submitted needs no note
        repo.pipeline("run", "--rev", "HEAD")
        repo.pipeline("collect")
        report = repo.pipeline("report").stdout
        self.assertIn(f"), submitted 2031-12-02 19:33Z, under an id of {made}\n", report)
        self.assertRegex(report, rf"`{today}` Submitted when its id says: .*\), submitted \d{{4}}-\d\d-\d\d \d\d:\d\dZ?\n")
        listed = {r["id"]: r["submittedAt"] for r in json.loads(repo.pipeline("report", "--format", "json").stdout)["results"]}
        self.assertEqual(listed[old], "2031-12-02T19:33:10+00:00")


class EveryJobHasOneStateAndItsReason(View):
    def test_from_a_file_nobody_committed_to_a_collected_result(self):
        repo = self.repo()
        passes = repo.submit2("Passes", "build", "--case", "C1", "--run", "true")
        big = repo.submit2("Asks for more than the runner allows a job", "build", "--memory", "64G", "--run", "true")
        behind = repo.submit2("Needs the big one", "build", "--needs", big, "--run", "true")
        nobody = repo.submit2("Needs a job nobody submitted", "build", "--needs", "20200101-000000-never-submitted", "--run", "true")
        corrupt = repo.dir / "verification/jobs" / "20200102-000000-not-json.json"
        corrupt.write_text("{ this is not JSON")
        repo.commit("jobs")
        later = repo.submit2("Written and not committed", "build", "--run", "true")
        view, code = self.view(repo)
        states = {job["id"]: (job["state"], job["why"]) for job in view["jobs"]}
        self.assertEqual(code, 0)
        self.assertEqual(states[passes], ("queued", None))
        self.assertEqual(states[big][0], "unschedulable")
        # It waits for a job that cannot run here, so it is not going to start either, and the reason goes back to why.
        self.assertEqual(states[behind][0], "blocked")
        self.assertIn(f"{big} cannot run here (unschedulable: needs 64.0 GiB", states[behind][1])
        self.assertEqual(states[nobody][0], "blocked")
        self.assertEqual(states[later][0], "uncommitted")
        head = repo.git("rev-parse", "HEAD")
        self.assertEqual(states["20200102-000000-not-json"][0], "invalid")
        self.assertIn(f"verification/jobs/20200102-000000-not-json.json at {head[:12]}: not JSON", states["20200102-000000-not-json"][1])
        # Every aggregate has its denominator, and the states add up to it.
        totals = view["totals"]
        self.assertEqual((totals["unit"], totals["of"], sum(totals["byState"].values())), ("jobs", len(view["jobs"]), len(view["jobs"])))
        self.assertEqual(view["snapshot"]["revision"], head)
        self.assertEqual(view["snapshot"]["views"]["queue"], "available")
        self.assertIs(view["idle"], False)                    # one job could start
        # Asking for some rows keeps the whole queue's totals, and says how many rows are shown of how many.
        some, _ = self.view(repo, "--state", "blocked", "--state", "invalid")
        self.assertEqual((sorted(j["state"] for j in some["jobs"]), some["shown"], some["totals"]["of"]),
                         (["blocked", "blocked", "invalid"], {"of": totals["of"], "rows": 3}, totals["of"]))
        self.assertEqual([j["id"] for j in self.view(repo, "--case", "C1")[0]["jobs"]], [passes])
        # The lines of before, for whoever reads them: what will not start says so, as an unrunnable job always did.
        legacy = json.loads(repo.pipeline("status", "--rev", "HEAD", "--json").stdout)
        self.assertEqual(sum("; cannot run here:" in row for row in legacy["pending"]), 3)
        self.assertEqual(legacy["not committed"], [later])
        self.assertIn("not a job: verification/jobs/20200102-000000-not-json.json", repo.pipeline("status", "--rev", "HEAD").stdout)
        # Run and collected: finished, then collected, each with its result's questions apart; then nothing is left to do.
        repo.pipeline("run", "--rev", "HEAD")
        job, = self.view(repo, passes)[0]["jobs"]
        self.assertEqual((job["state"], job["result"]["where"], job["result"]["fulfillment"]["state"], len(job["attempts"])),
                         ("finished", "staged", "fulfilled", 1))
        self.assertEqual((job["attempts"][0]["state"], job["attempts"][0]["capture"]), ("finished", "off"))
        repo.pipeline("collect")
        view, _ = self.view(repo)
        job = next(j for j in view["jobs"] if j["id"] == passes)
        self.assertEqual((job["state"], job["result"]["where"], job["result"]["status"]), ("collected", "collected", "passed"))
        self.assertNotIn("execution", job["result"])           # from the index: the receipt is opened when the job is asked for
        self.assertIs(view["idle"], True)                      # what is left cannot start: nobody waits for it

    def test_a_receipt_of_before_the_blocks_were_kept_gets_them_derived(self):
        repo = self.repo()
        job_id = repo.submit("An old receipt", "--run", "true")
        repo.commit("job")
        repo.pipeline("run", "--rev", "HEAD")
        repo.pipeline("collect")
        receipt = repo.collected(job_id) / "result.json"
        old = {k: v for k, v in json.loads(receipt.read_text()).items() if k not in ("execution", "fulfillment", "timing", "declared", "preparationSeconds")}
        receipt.write_text(json.dumps(old))
        job, = self.view(repo, job_id)[0]["jobs"]
        result = job["result"]
        self.assertEqual((result["execution"]["derived"], result["fulfillment"]["state"], result["timing"]["preparation"]["state"]),
                         (True, "fulfilled", "derived"))

    def test_what_a_runner_at_work_holds_back_is_deferred_with_its_reason(self):
        repo = self.repo(workers=1)
        looks = repo.submit2("Looks at the queue from inside the run", "build", "--output", "seen.json", "--priority", "5",
                             "--run", "sleep 2; python3 \"$VERIFY_RUNNER_ROOT/jobs/pipeline.py\" view --rev HEAD > seen.json")
        held = repo.submit2("Has to wait for a worker", "build", "--run", "true")
        repo.commit("jobs")
        repo.pipeline("run", "--rev", "HEAD")
        seen = json.loads((repo.dir / "verification/.state/results" / looks / "outputs/seen.json").read_text())
        states = {job["id"]: job for job in seen["jobs"]}
        self.assertEqual((states[looks]["state"], states[looks]["claim"]["alive"]), ("running", True))
        self.assertEqual((states[held]["state"], states[held]["why"]), ("deferred", "all workers busy"))
        self.assertEqual((seen["runner"]["atWork"], seen["idle"]), (True, False))
        after, _ = self.view(repo)
        self.assertEqual((after["runner"]["atWork"], {j["id"]: j["state"] for j in after["jobs"]}[held]), (False, "finished"))


class ARunnerInAnotherWorkspace(View):
    """A repository has one runner (VF-051), and an agent that submits from a workspace is not where it is: the
    watcher's runner, in the default workspace, runs its jobs. The lock all workspaces share names that runner."""

    def another_workspace(self, claimed=(), staged=None):
        d = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="another-workspace-")))
        store, root = d / "store", d / "default"
        (root / "verification/.state/claims").mkdir(parents=True)
        store.mkdir()
        for job_id in claimed:
            (root / "verification/.state/claims" / job_id).write_text("{}")
        for job_id, status in (staged or {}).items():
            (root / "verification/.state/results" / job_id).mkdir(parents=True)
            (root / "verification/.state/results" / job_id / "result.json").write_text(json.dumps({"id": job_id, "status": status, "summary": f"{status}: a stand-in"}))
        # A process that reads as a runner: the name of the pipeline's file is in its command line.
        runner = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)", "pipeline.py", "run"])
        self.addCleanup(lambda: (runner.kill(), runner.wait()))
        (store / "verification-runner.lock").write_text(f"pid {runner.pid}, {root}\n")
        return {"VERIFY_REPO_STORE": str(store)}, runner, root

    @cost("tool")
    def test_a_job_its_runner_claimed_is_running_and_one_it_has_not_is_queued_with_the_runner_named(self):
        repo = self.repo()
        claimed = repo.submit2("Claimed by the runner of the default workspace", "build", "--run", "true")
        not_yet = repo.submit2("Committed a moment ago", "build", "--run", "true")
        needs = repo.submit2("Needs the one that is running there", "build", "--needs", claimed, "--run", "true")
        repo.commit("jobs")
        env, runner, root = self.another_workspace(claimed=[claimed])
        view = json.loads(repo.pipeline("view", "--rev", "HEAD", env=env).stdout)
        jobs = {job["id"]: job for job in view["jobs"]}
        self.assertEqual(view["runner"], {"pid": None, "atWork": False, "elsewhere": {"pid": runner.pid, "root": str(root), "running": [claimed]}})
        self.assertEqual((jobs[claimed]["state"], jobs[claimed]["claim"]["where"], jobs[claimed]["claim"]["root"]), ("running", "another-workspace", str(root)))
        self.assertIn(f"claimed by the runner of {root} (pid {runner.pid})", jobs[claimed]["why"])
        self.assertEqual(jobs[not_yet]["state"], "queued")
        self.assertIn("has not claimed it", jobs[not_yet]["why"])
        self.assertEqual(jobs[needs]["state"], "waiting")                 # on a job that is running, wherever it runs
        self.assertIs(view["idle"], False)
        self.assertIn(f"{claimed}  Claimed by the runner of the default workspace  (in the runner of {root}, pid {runner.pid})",
                      repo.pipeline("status", "--rev", "HEAD", env=env).stdout)
        waited = json.loads(repo.pipeline("wait", "--json", "--timeout", "0", env=env).stdout)
        self.assertEqual((waited["outcome"], waited["runner"]["elsewhere"]["pid"]), ("no-runner", runner.pid))
        self.assertIn(f"no runner is at work here (the runner of {root}, pid {runner.pid}, is", repo.pipeline("wait", "--timeout", "0", env=env).stdout)

    @cost("tool")
    def test_a_lock_nobody_holds_any_more_or_this_workspaces_own_names_no_runner_elsewhere(self):
        repo = self.repo()
        job = repo.submit2("Waits for a runner", "build", "--run", "true")
        repo.commit("job")
        env, runner, root = self.another_workspace(claimed=[job])
        runner.kill()
        runner.wait()
        view = json.loads(repo.pipeline("view", "--rev", "HEAD", env=env).stdout)
        self.assertEqual((view["runner"]["elsewhere"], view["jobs"][0]["state"], view["jobs"][0]["why"]), (None, "queued", None))
        # The lock names this workspace: its runner is the one `runner.pid` is about, not one elsewhere.
        mine = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)", "pipeline.py", "run"])
        self.addCleanup(lambda: (mine.kill(), mine.wait()))
        Path(env["VERIFY_REPO_STORE"], "verification-runner.lock").write_text(f"pid {mine.pid}, {repo.dir}\n")
        self.assertIsNone(json.loads(repo.pipeline("view", "--rev", "HEAD", env=env).stdout)["runner"]["elsewhere"])

    @cost("tool")
    def test_a_job_that_ended_there_and_waits_for_its_collect_is_finished_not_queued_again(self):
        repo = self.repo()
        ended = repo.submit2("Ran in the default workspace", "build", "--run", "true")
        stopped = repo.submit2("Was stopped there", "build", "--run", "true")
        repo.commit("jobs")
        env, runner, root = self.another_workspace(staged={ended: "passed", stopped: "cancelled"})
        for at_work in (True, False):       # whether or not its runner is still at work: the result is there either way
            view = json.loads(repo.pipeline("view", "--rev", "HEAD", env=env).stdout)
            jobs = {job["id"]: job for job in view["jobs"]}
            self.assertEqual((jobs[ended]["state"], jobs[ended]["result"]), ("finished", {
                "where": "staged-elsewhere", "root": str(root), "status": "passed", "summary": "passed: a stand-in", "finishedAt": None}), at_work)
            self.assertIn(f"staged in the workspace {root}", jobs[ended]["why"])
            self.assertEqual(jobs[stopped]["state"], "queued", at_work)          # a cancelled job runs again
            self.assertIs(view["idle"], False)
            self.assertIn(f"[passed, staged in {root}: its collect brings it]", repo.pipeline("status", "--rev", "HEAD", env=env).stdout)
            runner.kill()
            runner.wait()
        self.assertIsNone(view["runner"]["elsewhere"])


    @cost("tool")
    def test_a_runner_started_here_does_not_run_again_what_waits_for_a_collect_there_and_keeps_the_way_to_it(self):
        repo = self.repo()
        ended = repo.submit2("Ran in the default workspace", "build", "--run", "true")
        fresh = repo.submit2("Not run anywhere yet", "build", "--run", "true")
        repo.commit("jobs")
        env, runner, root = self.another_workspace(staged={ended: "passed"})
        runner.kill()        # that workspace's runner has ended; its result is staged there, and nobody collected it
        runner.wait()
        out = repo.pipeline("run", "--rev", "HEAD", env=env).stdout
        self.assertIn(f"{fresh}: passed", out)
        self.assertNotIn(f"{ended}: started", out)
        self.assertIn(f"note  {ended}: its result is staged in the workspace {root} and not collected there yet; not run again", out)
        self.assertFalse((repo.dir / "verification/.state/results" / ended).exists())
        # The lock names this workspace now, and the way to the other one is kept beside it: the job still reads finished, there.
        store = Path(env["VERIFY_REPO_STORE"])
        self.assertIn(str(repo.dir), (store / "verification-runner.lock").read_text())
        self.assertEqual(json.loads((store / "verification-staged.json").read_text()), {"roots": [str(root)]})
        jobs = {job["id"]: job for job in json.loads(repo.pipeline("view", "--rev", "HEAD", env=env).stdout)["jobs"]}
        self.assertEqual((jobs[ended]["state"], jobs[ended]["result"]["where"], jobs[ended]["result"]["root"]), ("finished", "staged-elsewhere", str(root)))
        self.assertEqual(jobs[fresh]["state"], "finished")
        # Once it is collected there, the next runner here keeps no way to a workspace that holds nothing.
        shutil.rmtree(root / "verification/.state/results" / ended)
        repo.pipeline("run", "--rev", "HEAD", env=env)
        self.assertFalse((store / "verification-staged.json").exists())


class WhatTheKeepersRead(View):
    # C5
    def test_a_file_that_is_no_job_or_names_a_revision_nobody_has_is_one_invalid_row_and_the_others_run(self):
        repo = self.repo()
        good = repo.submit2("Runs", "build", "--run", "true")
        lost = repo.submit2("Names a revision that is not here", "build", "--run", "true")
        path = repo.job_path(lost)
        path.write_text(json.dumps({**json.loads(path.read_text()), "source": {"revision": "0" * 40}}))
        a_list = lost[:16] + "a-list-and-no-job"
        (path.parent / f"{a_list}.json").write_text("[]\n")
        repo.commit("jobs, two of them wrong")
        view, code = self.view(repo)
        jobs = {job["id"]: job for job in view["jobs"]}
        self.assertEqual((code, jobs[good]["state"], jobs[lost]["state"], jobs[a_list]["state"], view["idle"]), (0, "queued", "invalid", "invalid", False))
        self.assertIn(f"its revision '{'0' * 40}' is not a commit of this repository", jobs[lost]["why"])
        self.assertIn("not a job: a JSON list where an object is expected", jobs[a_list]["why"])
        self.assertIn(f"{good}: passed", repo.pipeline("run", "--rev", "HEAD").stdout)       # the runner goes on with what is a job

    # C3
    def test_results_a_collect_wrote_and_no_commit_followed_are_named_again_until_a_commit_holds_them(self):
        repo = self.repo(after_collect=["echo regenerated >> hook.log"])
        job = repo.submit2("Leaves a file", "build", "--output", "made.txt", "--run", "echo made > made.txt")
        repo.commit("job")
        repo.pipeline("run", "--rev", "HEAD")
        first = json.loads(repo.pipeline("collect", "--json").stdout)
        self.assertEqual(([row["id"] for row in first["collected"]], first["uncommitted"]), ([job], []))
        # Whoever was to commit after it was stopped. Nothing is staged any more, and what is owed is still said.
        view, _ = self.view(repo)
        self.assertEqual(view["collectedNotCommitted"], [job])
        self.assertIn(f"collected, and in no commit yet: {job}", repo.pipeline("status", "--rev", "HEAD").stdout)
        again = json.loads(repo.pipeline("collect", "--json").stdout)
        self.assertEqual((again["collected"], [(row["id"], row["status"], row["applied"]) for row in again["uncommitted"]]), ([], [(job, "passed", ["made.txt"])]))
        self.assertEqual(again["commit"]["summary"], "Record verification results for 1 job(s)")
        self.assertIn(f"written into the working copy by an earlier collect that no commit followed, and are recorded with this one: {job}", again["commit"]["body"])
        self.assertEqual(((repo.dir / "hook.log").read_text(), [h["exitCode"] for h in again["hooks"]]), ("regenerated\nregenerated\n", [0]))   # run again: it may never have run
        repo.commit("the results")
        view, _ = self.view(repo)
        self.assertEqual(view["collectedNotCommitted"], [])
        last = json.loads(repo.pipeline("collect", "--json").stdout)
        self.assertEqual((last["uncommitted"], last["commit"]), ([], None))

    def test_wait_and_collect_say_what_happened_as_data_and_a_hook_that_failed_stays_visible(self):
        repo = self.repo(after_collect=["echo regenerating; exit 3"])
        self.assertEqual(json.loads(repo.pipeline("collect", "--json").stdout)["collected"], [])     # nothing to collect, as data too
        waited = repo.pipeline("wait", "--json", "--timeout", "0")
        self.assertEqual((json.loads(waited.stdout)["outcome"], waited.returncode), ("no-runner", 0))
        wrote = repo.submit2("Writes a file", "build", "--output", "made.txt", "--run", "echo made > made.txt")
        failed = repo.submit2("Fails", "build", "--run", "exit 2")
        repo.commit("jobs")
        repo.pipeline("run", "--rev", "HEAD")
        waited = json.loads(repo.pipeline("wait", "--json", "--timeout", "0").stdout)
        self.assertEqual((waited["schema"], waited["outcome"], sorted(waited["finished"])), ("itl-job-wait/v1", "finished", sorted([wrote, failed])))
        said = json.loads(repo.pipeline("collect", "--json").stdout)
        rows = {row["id"]: row for row in said["collected"]}
        self.assertEqual((said["schema"], rows[wrote]["status"], rows[wrote]["applied"], rows[wrote]["fulfillment"]),
                         ("itl-job-collect/v1", "passed", ["made.txt"], "fulfilled"))
        self.assertEqual((rows[failed]["status"], rows[failed]["fulfillment"]), ("failed", "unfulfilled"))
        self.assertEqual(said["commit"]["summary"], "Record verification results for 2 job(s)")
        self.assertIn("Outputs applied for 1 of the 2 job(s)", said["commit"]["body"])
        # The job passed and its output is applied; the hook after it failed, and that is a fact of its own.
        hook, = said["hooks"]
        self.assertEqual((hook["command"], hook["exitCode"]), ("echo regenerating; exit 3", 3))
        self.assertIn("regenerating", hook["output"])
        view, _ = self.view(repo)
        self.assertEqual(view["lastCollect"]["hooks"][0]["exitCode"], 3)
        self.assertIn("the last collect's hook failed, and nothing has run it since: echo regenerating; exit 3: exit 3",
                      repo.pipeline("status", "--rev", "HEAD").stdout)
        # The text of before is still what a collect prints without --json.
        again = repo.submit2("Another", "build", "--run", "true")
        repo.commit("job")
        repo.pipeline("run", "--rev", "HEAD")
        text = repo.pipeline("collect").stdout
        self.assertIn(f"{again}: passed: applied 0, conflicts 0, kept 0", text)
        self.assertIn("For the commit message", text)


class AQueueThatCouldNotBeRead(View):
    def test_is_unknown_and_never_idle(self):
        repo = self.repo()
        repo.submit2("Waits to run", "build", "--run", "true")
        repo.commit("job")
        (repo.dir / ".git/HEAD").write_text("not a ref\n")       # git can no longer say what the queue's commit is
        proc = repo.pipeline("view", check=False)
        view = json.loads(proc.stdout)
        self.assertEqual(proc.returncode, 4)
        self.assertIsNone(view["idle"])
        self.assertTrue(view["snapshot"]["views"]["queue"].startswith("unavailable: "))
        self.assertEqual(view["jobs"], [])
        status = repo.pipeline("status", check=False)
        self.assertIn("NOT READ, so what follows is not the whole queue: queue: unavailable", status.stdout)
        self.assertEqual(json.loads(repo.pipeline("status", "--json", check=False).stdout)["unknown"][0][:18], "queue: unavailable")


class WhatStatusLeavesOut(unittest.TestCase):
    """status's default list leaves out a job whose work a later job did (it superseded it and passed), and says how
    many; --all, the view and status --json keep them. The scheduler's reading of the same chain is untouched."""

    def view(self):
        def job(i, state, by=(), status=None, priority=None):
            return {"id": i, "title": i, "state": state, "supersededBy": list(by), "why": "blocked: a stand-in reason",
                    "plan": None, "priority": priority, "priorityReason": None, "source": "0" * 40,
                    **({"result": {"status": status}} if status else {})}
        jobs = [job("a-old", "blocked", ["a-mid"]), job("a-mid", "blocked", ["a-new"], priority=2), job("a-new", "collected", status="passed"),
                job("b-old", "blocked", ["b-new"]), job("b-new", "collected", status="failed"),
                job("c-alone", "waiting"), job("d-run", "running", ["d-new"]), job("d-new", "collected", status="passed")]
        jobs[6]["claim"] = {"at": "now", "pid": 1}
        return {"jobs": jobs, "snapshot": {"revision": "0" * 40, "views": {}}, "priorities": {"uncommittedChanges": False}, "lastCollect": None}

    def test_a_job_is_left_out_only_when_its_chain_reaches_a_pass(self):
        import contextlib
        import io
        from unittest import mock
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import pipeline
        view = self.view()
        self.assertEqual(pipeline.superseded_by_pass(view), {"a-old": "a-new", "a-mid": "a-new"})
        self.assertEqual(pipeline.status_line_job("[priority 2]  a-mid  a-mid; cannot run here: blocked: x"), "a-mid")
        # b-old's superseder failed, so its work is not done: it stays listed either way.
        for flag, expect in ((False, ["b-old", "c-alone"]), (True, ["a-old", "a-mid", "b-old", "c-alone"])):
            out = io.StringIO()
            with mock.patch.object(pipeline, "view_of", return_value=view), mock.patch.object(pipeline, "proposed_sources", return_value=[]), \
                    contextlib.redirect_stdout(out):
                pipeline.cmd_status(mock.Mock(json=False, all=flag))
            text = out.getvalue()
            pending = [pipeline.status_line_job(l.strip()) for l in text.split("running:")[0].splitlines()[1:]]
            self.assertEqual(sorted(pending), sorted(expect), text)
            self.assertEqual("superseded by a job that passed: 2" in text, not flag, text)
        legacy = pipeline.legacy_rows(view)                     # status --json reads these, unchanged
        self.assertEqual(sorted(pipeline.status_line_job(l) for l in legacy["pending"]), ["a-mid", "a-old", "b-old", "c-alone"])


if __name__ == "__main__":
    unittest.main()
