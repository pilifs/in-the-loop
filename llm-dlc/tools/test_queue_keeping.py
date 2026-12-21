#!/usr/bin/env python3
"""Tests for queue_keeping.py: the verification queue as the watcher of a run keeps it. It collects what is back and
commits it alone, starts the runner when jobs wait, and says only what the watcher has to hear of.
Run: python3 llm-dlc/tools/test_queue_keeping.py
Everything is made up: test_landing.py's checkout, with a stand-in for jobs/pipeline.py whose state is a
folder (a finished job is a folder of results, the jobs waiting are the lines of a file)."""
from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path
from unittest import mock

import queue_dispatch
import keeper_receipts
import queue_keeping
import queue_lock
import queue_state
import run_common
import test_landing

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

# jobs/pipeline.py's stand-in: the runner's state is STATUSES/pipeline, a finished job a folder of results/ with its
# result.json, and the jobs not started the lines of pending, each an id and its state; `run` only says it ran.
FAKE_PIPELINE = textwrap.dedent('''\
    import json, os, shutil, sys
    from pathlib import Path
    state = Path(os.environ["STATUSES"]) / "pipeline"
    results = state / "results"
    done = sorted(p.name for p in results.iterdir()) if results.exists() else []
    cmd = sys.argv[1]
    if cmd == "view":
        pending = [line.split(None, 1) for line in (state / "pending").read_text().splitlines()] if (state / "pending").exists() else []
        jobs = [{"id": i, "state": s, "why": None} for i, s in pending] + [{"id": d, "state": "finished", "why": None} for d in done]
        asked = json.loads((state / "requests").read_text()) if (state / "requests").exists() else []
        owed = json.loads((state / "owed").read_text()) if (state / "owed").exists() else []
        print(json.dumps({"schema": "itl-job-lifecycle/v1", "idle": not jobs, "runner": {"pid": None, "atWork": False}, "jobs": jobs,
                          "readiness": asked, "collectedNotCommitted": owed}))
    elif cmd == "resolve":
        asked = json.loads((state / "requests").read_text())
        written, skipped = [], []
        for request in asked:
            if request["unanswered"] and request.get("sourcesNotAllowed"):      # a source the machine has not allowed: no job
                skipped.append({"key": request["key"], "sources": request["sourcesNotAllowed"],
                                "why": "it asks for a source this machine has not been allowed to fetch from"})
            elif request["unanswered"]:
                job = "20260101-000100-resolve-" + request["key"][:12]
                Path("verification/jobs").mkdir(parents=True, exist_ok=True)
                Path(f"verification/jobs/{job}.json").write_text("{}\\n")
                # As the pipeline does when the job that asks was committed on another line: the operation is written here.
                operation = f"verification/readiness/{request['key']}.json"
                Path(operation).parent.mkdir(parents=True, exist_ok=True)
                Path(operation).write_text("{}\\n")
                written.append({"key": request["key"], "job": job, "operation": operation, "wantedBy": request["wantedBy"]})
                request["unanswered"], request["resolvers"] = False, [job]
        (state / "requests").write_text(json.dumps(asked))
        (state / "pending").write_text("".join(f"{row['job']} queued\\n" for row in written))
        print(json.dumps({"schema": "itl-job-resolve/v1", "written": written, "skipped": skipped}))
    elif cmd == "collect":
        if os.environ.get("STANDIN_COLLECT_FAILS"):
            sys.exit("the collector could not read a result")
        collected = []
        for name in done:
            r = json.loads((results / name / "result.json").read_text())
            dest = Path("verification/results") / name
            dest.mkdir(parents=True, exist_ok=True)
            (dest / "result.json").write_text(json.dumps({**r, "collected": {"conflicts": []}}))
            shutil.rmtree(results / name)
            collected.append({"id": name, "status": r["status"], "applied": [], "conflicts": [], "kept": []})
        hooks = [{"command": "regenerate the table", "exitCode": 3, "output": "the table's source is missing"}] if os.environ.get("STANDIN_HOOK_FAILS") else []
        # What an earlier collect wrote into the working copy and no commit followed: named again, with the message.
        owed = json.loads((state / "owed").read_text()) if (state / "owed").exists() else []
        (state / "owed").unlink(missing_ok=True)
        statuses = [row["status"] for row in collected] + ["failed"] * len(owed)
        summary = "Job results · " + ", ".join(f"{statuses.count(s)} {s}" for s in ("passed", "failed") if s in statuses)
        print(json.dumps({"schema": "itl-job-collect/v1", "collected": collected, "already": [], "hooks": hooks,
                          "uncommitted": [{"id": name, "status": "failed", "applied": [], "conflicts": [], "attention": []} for name in owed],
                          "commit": {"summary": summary,
                                     "body": f"Outputs applied for 0 of the {len(done)} job(s)." + os.environ.get("STANDIN_SAYS", "")}}))
    elif cmd == "commit-paths":
        print("verification")
    elif cmd == "run":
        (state / "ran").write_text("ran\\n")
    elif cmd == "nudge":
        open(state / "nudges", "a").write("nudged\\n")
        print("nudged")
''')


@cost("tool")
class KeepingTheQueue(test_landing.Fixture):
    FILES = {"jobs/pipeline.py": FAKE_PIPELINE}
    JOB, OTHER = "20260101-000000-made-up", "20260101-000001-made-up"

    @cost("tool")
    def test_standalone_poll_reports_contention_without_touching_queue_state(self):
        path = self.root / queue_state.QUEUE
        op_args = ("--ignore-working-copy", "op", "log", "-n", "1", "--no-graph", "-T", "id")
        before = self.jj(self.root, *op_args)
        with queue_lock.held(path.with_suffix(".next.lock"), name="queue", by="test watcher", what="landing", wait=0):
            report = queue_dispatch.poll(self.root)
        self.assertEqual(report["busy"]["by"], "test watcher")
        self.assertFalse(path.exists())
        self.assertEqual(self.jj(self.root, *op_args), before)
        # A watcher started in another workspace uses the queue checkout's own current dispatcher.
        tool = self.root / "llm-dlc/tools/brief_queue.py"
        tool.write_text('import json, sys\nprint(json.dumps({"args": sys.argv[1:]}))\n')
        self.assertEqual(queue_dispatch.poll(self.root)["args"], ["--root", str(self.root), "next", "--poll"])


    def setUp(self):
        super().setUp()
        self.state = self.statuses / "pipeline"
        self.state.mkdir()
        os.environ.pop("STANDIN_COLLECT_FAILS", None)
        os.environ.pop("STANDIN_HOOK_FAILS", None)

    def back(self, job: str, status: str, attention: list[str] = ()) -> None:
        folder = self.state / "results" / job
        folder.mkdir(parents=True)
        (folder / "result.json").write_text(json.dumps({"status": status, "summary": f"{job} {status}",
                                                        "attention": list(attention)}))

    def waiting(self, *rows: str) -> None:
        (self.state / "pending").write_text("".join(f"{row}\n" for row in rows))

    def request(self):
        (self.state / "requests").write_text(json.dumps([
            {"key": "ab" * 32, "unanswered": True, "resolvers": [], "wantedBy": [self.JOB]}]))
        self.waiting(f"{self.JOB} waiting")

    @cost("tool")
    def test_failed_resolution_commit_is_not_an_admission(self):
        self.request()
        self.write("llm-dlc/tools/sync.py", "raise SystemExit('commit refused')\n")
        answer = queue_keeping.tend_watch(self.root)
        self.assertNotIn("admitted", answer)
        self.assertIn("commit refused", answer["resolutionError"])

    @cost("tool")
    def test_resolver_failure_is_visible_without_other_work(self):
        self.request()
        self.write("jobs/pipeline.py", "import sys\nif sys.argv[1]=='resolve': raise SystemExit('resolver refused')\n" + FAKE_PIPELINE)
        answer = queue_keeping.tend_watch(self.root)
        self.assertIn("resolver refused", answer["resolutionError"])

    @cost("tool")
    def test_quiet_queue_watch_reports_a_collection_error(self):
        import subprocess
        import brief_queue
        tip = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.root)
        self.back(self.JOB, "passed")
        with mock.patch.dict(os.environ, {"STANDIN_COLLECT_FAILS": "1"}):
            said = brief_queue.watch_look(self.root)
        self.assertIn("could not read a result", said["queueTended"]["collectionError"])
        self.assertEqual(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.root), tip)

    @cost("tool")
    def test_two_keepers_report_the_same_refusal_once_until_it_clears(self):
        self.request()
        self.write("jobs/pipeline.py", "import sys\nif sys.argv[1]=='resolve': raise SystemExit('resolver refused')\n" + FAKE_PIPELINE)
        self.assertEqual(queue_keeping.tend(self.run)["kind"], "attention")
        self.assertIsNone(queue_keeping.tend_watch(self.root))
        (self.state / "requests").write_text("[]")
        self.assertIsNone(queue_keeping.tend_watch(self.root))
        self.request()
        self.assertIn("resolver refused", queue_keeping.tend_watch(self.root)["resolutionError"])

    @cost("tool")
    def test_a_late_unrelated_job_and_both_mixed_resolver_results_survive(self):
        self.request()
        requests = json.loads((self.state / "requests").read_bytes())
        requests.append({"key": "cd" * 32, "unanswered": True, "wantedBy": [self.OTHER],
                         "sourcesNotAllowed": ["https://repo.example.org/"]})
        (self.state / "requests").write_text(json.dumps(requests))
        self.write("verification/jobs/late.json", "{}")
        answer = queue_keeping.tend_watch(self.root)
        self.assertEqual(answer["skipped"][0]["key"], requests[-1]["key"])
        self.assertEqual(len(answer["admitted"]), 1)
        self.assertEqual(self.jj(self.root, "diff", "--name-only").strip(), "verification/jobs/late.json")

    @cost("tool")
    def test_readback_proves_commit_despite_a_failed_following_check(self):
        self.request()
        self.write("llm-dlc/tools/sync.py", test_landing.FAKE_SYNC.replace(
            'sys.exit(subprocess.run(["jj", "commit", "-m", message, *paths]).returncode)',
            'subprocess.run(["jj", "commit", "-m", message, *paths], check=True)\n    sys.exit("post-check failed")'))
        answer = queue_keeping.tend_watch(self.root)
        self.assertEqual(len(answer["admitted"]), 1)
        self.assertIn("post-check failed", answer["commitReported"])
        self.assertEqual(queue_keeping.keeper_issues(self.root)[0]["reason"], "committed-check-failed")

    @cost("tool")
    def test_crash_after_admission_recovers_the_same_tree_without_a_second_commit(self):
        self.request()
        real = keeper_receipts.Operation.submit
        def cut(op, title, body):
            real(op, title, body)
            raise KeyboardInterrupt
        with mock.patch.object(keeper_receipts.Operation, "submit", cut), self.assertRaises(KeyboardInterrupt):
            queue_keeping.tend_watch(self.root)
        before = self.head()
        self.assertEqual(queue_keeping.keeper_pending(self.root)[0]["action"], "resolve")
        with mock.patch.object(queue_keeping, "detached", return_value=os.getpid()):
            answer = queue_keeping.tend_watch(self.root)
        self.assertEqual(len(answer["admitted"]), 1)
        self.assertEqual(self.head(), before)
        self.assertFalse(queue_keeping.keeper_pending(self.root))

    @cost("tool")
    def test_service_collection_notifies_the_specific_owner_after_a_watcher_absence(self):
        self.back(self.JOB, "passed")
        self.run.update(verification="on", memberGeneration=2, legs=[{}], loop={"ended": True})
        status = {"jobs": [{"id": self.JOB, "state": "finished", "purpose": "resolve",
                            "submitted": {"run": "single-made-up"}, "batch": {"id": "setup"}}]}
        self.write("verification/jobs/not-yours.json", "{}")
        with mock.patch.object(queue_keeping, "queue", return_value=status):
            answer = queue_keeping.keep(self.root, service=True, authorize=lambda p: True)
        self.assertEqual(answer["collected"], [self.JOB])
        self.assertIn("maintenance service", self.head("description"))
        self.assertEqual(self.jj(self.root, "diff", "--name-only").strip(), "verification/jobs/not-yours.json")
        received = queue_keeping.collect(self.run)
        self.assertEqual(received["collected"][0]["id"], self.JOB)
        self.assertIsNone(queue_keeping.collect(self.run))

    @cost("tool")
    def test_release_cut_reopens_the_admission_and_preserves_the_original_attempt(self):
        self.back(self.JOB, "passed")
        status = {"jobs": [{"id": self.JOB, "state": "finished", "purpose": "resolve"}]}
        actual = queue_keeping.pipeline

        def staged(root, command, *args):
            result = actual(root, command, *args)
            result.stdout = json.dumps({**json.loads(result.stdout), "stagedKept": [self.JOB]})
            return result

        with (mock.patch.object(queue_keeping, "queue", return_value=status),
              mock.patch.object(queue_keeping, "pipeline", side_effect=staged),
              mock.patch.object(queue_keeping, "release_staged", side_effect=KeyboardInterrupt),
              self.assertRaises(KeyboardInterrupt)):
            queue_keeping.tend_watch(self.root)
        tip = self.head()
        pending, = queue_keeping.keeper_pending(self.root)
        self.assertEqual(pending["action"], "collect")
        # The process died after releasing. No spool remains, so no second release.
        with mock.patch.object(queue_keeping, "release_staged") as release:
            self.assertEqual(queue_keeping.tend_watch(self.root)["collected"], [self.JOB])
        release.assert_not_called()
        self.assertEqual(self.head(), tip)
        self.assertFalse(queue_keeping.keeper_pending(self.root))
        frozen = keeper_receipts.inventory(self.root, ["lib.txt"], len(tip))
        self.write("lib.txt", "another session changed the selected output")
        current = self.jj(self.root, "log", "-r", "@", "--no-graph", "-T", "commit_id").strip()
        with self.assertRaisesRegex(ValueError, "inventory changed"):
            keeper_receipts.verify_tree(keeper_receipts.Authority(self.root), current, frozen, keeper_receipts.key(frozen))

    @cost("tool")
    def test_the_watcher_collects_what_is_back_commits_it_alone_and_names_what_needs_triage(self):
        self.back(self.JOB, "passed")
        self.back(self.OTHER, "failed", ["out of memory at 2G"])
        (self.root / "theirs.txt").write_text("another session's, uncommitted\n")
        out = queue_keeping.collect(self.run)
        self.assertEqual([r["id"] for r in out["collected"]], [self.JOB, self.OTHER])
        self.assertEqual([(r["id"], r["attention"]) for r in out["attention"]], [(self.OTHER, ["out of memory at 2G"])])
        committed = self.jj(self.root, "diff", "-r", "@-", "--name-only").split()
        self.assertEqual(committed, [f"verification/results/{self.JOB}/result.json", f"verification/results/{self.OTHER}/result.json"])
        self.assertEqual(self.head("description").splitlines()[0], "Job results · 1 passed, 1 failed")
        self.assertEqual(self.jj(self.root, "diff", "-r", "@", "--name-only").split(), ["theirs.txt"])  # left where it was
        self.assertIsNone(queue_keeping.collect(self.run))  # nothing waits any more

    @cost("tool")
    def test_the_pipelines_words_reach_the_commit_naming_no_home_and_files_from_the_checkout(self):
        # Generated collection messages shorten paths in the job's own words.
        self.back(self.JOB, "passed")
        home = Path.home()
        os.environ["STANDIN_SAYS"] = f" Its log is {self.root}/verification/results/{self.JOB}/log.txt, and its tools are under {home}/made-up-tools."
        self.addCleanup(os.environ.pop, "STANDIN_SAYS", None)
        queue_keeping.collect(self.run)
        said = self.head("description")
        self.assertIn(f"Its log is verification/results/{self.JOB}/log.txt, and its tools are under ~/made-up-tools.", said)
        self.assertNotIn(str(home), said)

    def test_a_look_at_the_queue_says_what_came_back_and_which_results_to_triage(self):
        self.back(self.JOB, "passed")
        thing = queue_keeping.tend(self.run)
        self.assertEqual((thing["kind"], [r["id"] for r in thing["collected"]], thing["attention"]), ("results", [self.JOB], []))
        self.assertIn("every job passed", thing["note"])
        self.back(self.OTHER, "failed", ["JBMC gave no verdict"])
        thing = queue_keeping.tend(self.run)
        self.assertEqual([r["id"] for r in thing["attention"]], [self.OTHER])
        self.assertIn("Triage each one in `attention`", thing["note"])
        self.assertIsNone(queue_keeping.tend(self.run))  # a quiet queue is nothing to tell

    def test_a_dispatch_refused_on_a_conflicted_line_is_told_once_and_entries_settled_as_reported_are_said(self):
        """A Proof Workflow run's look at the queue asks the brief queue to dispatch (brief_queue.cmd_next, a stand-in
        here): its refusal on a line with an unresolved conflict is for the watcher to hear, once."""
        import brief_queue
        self.run.update(workspace="proof-line-made-up")
        queue = {"assembly": {"mode": "pipeline"}, "entries": [{"name": "pr-made-up", "state": "queued", "project": "verification/projects/p/q/1/pins"}]}
        refused = {"refused": "the watcher's line has an unresolved conflict in lib.txt: `next` records nothing on it", "conflicted": ["lib.txt"],
                   "next": "Resolve the conflict, or take the merge back, then run `brief_queue.py next` again"}
        with mock.patch.object(queue_keeping.queue_state, "read", return_value=queue), mock.patch.object(queue_keeping.queue_dispatch, "poll", return_value=refused):
            thing = queue_keeping.tend(self.run)
            self.assertEqual((thing["kind"], thing["conflicted"], thing["note"]), ("attention", ["lib.txt"], refused["next"]))
            self.assertIn("the Proof Workflow dispatched nothing: the watcher's line has an unresolved conflict in lib.txt", thing["what"])
            self.assertIsNone(queue_keeping.tend(self.run))  # said once
        settled = {"startedRuns": [], "reconciled": [{"name": "pr-made-up", "review": "verification/projects/p/q/1/pins/review.json"}]}
        with mock.patch.object(queue_keeping.queue_state, "read", return_value=queue), mock.patch.object(queue_keeping.queue_dispatch, "poll", return_value=settled):
            self.assertEqual(queue_keeping.tend(self.run), {"kind": "assembly", "startedRuns": [], "reconciled": settled["reconciled"]})
        prepared = {"preparations": [{"run": "prep-future", "state": "stopped"}]}
        with mock.patch.object(queue_keeping.queue_state, "read", return_value=queue), mock.patch.object(
                queue_keeping.queue_dispatch, "poll", return_value=prepared):
            self.assertEqual(queue_keeping.tend(self.run), {"kind": "preparation", **prepared})
        self.assertIsNone(self.run.read()["dispatchRefused"])  # the line is whole again: a later refusal is said again

    def test_what_the_dispatcher_did_once_is_said_at_the_next_look_when_results_came_back_in_the_same_one(self):
        """A refused landing, a set-aside and an unblock are in the report of the one `next` that made them. A landing
        often follows a job's return, so that look has results to hand over: until 2026-12-04 the call was dropped."""
        import brief_queue
        self.run.update(workspace="proof-line-made-up")
        queue = {"assembly": {"mode": "pipeline"}, "entries": [{"name": "pr-made-up", "state": "queued", "project": "verification/projects/p/q/1/pins"}]}
        once = {"refusedLandings": [{"name": "pr-made-up", "run": "pr-made-up-generate", "stage": "generate", "why": "only a person decides"}],
                "deadLettered": [{"name": "pr-made-up", "blocker": {"kind": "land", "why": "only a person decides"}}]}
        self.back(self.JOB, "passed")
        with mock.patch.object(queue_keeping.queue_state, "read", return_value=queue):
            with mock.patch.object(queue_keeping.queue_dispatch, "poll", return_value=once):
                self.assertEqual(queue_keeping.tend(self.run)["kind"], "results")
            with mock.patch.object(queue_keeping.queue_dispatch, "poll", return_value={}):
                thing = queue_keeping.tend(self.run)
                self.assertEqual((thing["kind"], thing["refusedLandings"], thing["deadLettered"]), ("attention", once["refusedLandings"], once["deadLettered"]))
                self.assertIn("the landing of pr-made-up-generate was refused", thing["what"])
                self.assertIsNone(queue_keeping.tend(self.run))  # said once
            # A phase that needs the watcher is said once, and again only when what is said of it changes; a look
            # that found another `next` at work says nothing and forgets nothing.
            needs = {"attention": {"pr-made-up": "pr-made-up-generate was stopped"}}
            with mock.patch.object(queue_keeping.queue_dispatch, "poll", return_value=needs):
                self.assertEqual(queue_keeping.tend(self.run)["attention"], needs["attention"])
                self.assertIsNone(queue_keeping.tend(self.run))
            with mock.patch.object(queue_keeping.queue_dispatch, "poll", return_value={"busy": {"by": "another next"}}):
                self.assertIsNone(queue_keeping.tend(self.run))
            with mock.patch.object(queue_keeping.queue_dispatch, "poll", return_value=needs):
                self.assertIsNone(queue_keeping.tend(self.run))
        # The refused entry was the last one the dispatcher had: it is in the dead-letter list, no Proof Workflow
        # entry is left ahead of the briefs, and nothing is polled any more. What was kept is said all the same.
        self.back(self.OTHER, "passed")
        with mock.patch.object(queue_keeping.queue_state, "read", return_value=queue), mock.patch.object(queue_keeping.queue_dispatch, "poll", return_value=once):
            self.assertEqual(queue_keeping.tend(self.run)["kind"], "results")
        emptied = {"assembly": {"mode": "pipeline"}, "entries": [{"name": "a-brief-behind", "state": "queued"}], "deadLetter": queue["entries"]}
        with mock.patch.object(queue_keeping.queue_state, "read", return_value=emptied), mock.patch.object(queue_keeping.queue_dispatch, "poll", side_effect=AssertionError("not polled")):
            thing = queue_keeping.tend(self.run)
            self.assertEqual((thing["kind"], thing["refusedLandings"]), ("attention", once["refusedLandings"]))
            self.assertIsNone(queue_keeping.tend(self.run))

    def test_results_that_cannot_be_collected_are_told_once_and_tried_again(self):
        self.back(self.JOB, "passed")
        with mock.patch.dict(os.environ, {"STANDIN_COLLECT_FAILS": "1"}):
            thing = queue_keeping.tend(self.run)
            self.assertEqual(thing["kind"], "attention")
            self.assertIn("could not be collected", thing["what"])
            self.assertIn("the collector could not read a result", thing["what"])
            self.assertIsNone(queue_keeping.tend(self.run))  # said once
            self.assertIn("could not read a result", self.run.read()["collectFailed"])
        self.assertEqual(queue_keeping.tend(self.run)["kind"], "results")  # the next look collects it
        self.assertIsNone(self.run.read()["collectFailed"])

    def test_setup_wait_settles_its_current_batch_and_leg_even_with_unrelated_jobs(self):
        self.run.update(setup={"record": "setup.md"}, folder=str(self.root), legs=[{}])
        marker = self.root / "verification/.state/setup-waits/single-made-up.json"
        marker.parent.mkdir(parents=True)
        marker.write_text(json.dumps({"batch": "setup", "phase": "tasks", "leg": 1, "rows": {"case": self.JOB}}))
        status = {"jobs": [{"id": self.JOB, "state": "waiting", "supersededBy": [self.OTHER]},
                           {"id": self.OTHER, "state": "blocked", "why": "missing JDK"},
                           {"id": "another-brief", "state": "running"}]}
        batch = queue_keeping.setup_batch(self.run, status)
        self.assertEqual((batch["left"], batch["jobs"][0]["job"], batch["jobs"][0]["why"]), (0, self.OTHER, "missing JDK"))
        self.run.update(legs=[{}, {}])
        self.assertIsNone(queue_keeping.setup_batch(self.run, status))
        self.assertIsNone(queue_keeping.start_runner(self.run, {"jobs": [{"id": self.JOB, "state": "queued", "result": {"status": "passed"}}]}))

        # The old runner has gone since view began. Four completed jobs await
        # collection, even though that view still says queued or deferred.
        ids = [self.JOB, self.OTHER, "third", "fourth"]
        status = {"snapshot": {"stateDir": str(self.state)}, "runner": {"atWork": False},
                  "jobs": [{"id": job, "state": "queued" if i % 2 else "deferred"} for i, job in enumerate(ids)]}
        for job in ids:
            path = self.state / "results" / job / "result.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"id": job, "status": "passed" if job == self.JOB else "failed"}))
        with mock.patch.object(queue_keeping, "detached") as spawn:
            self.assertIsNone(queue_keeping.start_runner(self.run, status))
            self.assertIsNone(queue_keeping.ensure_runner(self.root, status))
            spawn.assert_not_called()
        path.write_text(json.dumps({"id": ids[-1], "status": "cancelled"}))
        self.assertEqual(queue_keeping.runnable_jobs(status), [ids[-1]])
        path.write_text(json.dumps({"id": ids[0], "status": "passed"}))
        self.assertEqual(queue_keeping.runnable_jobs(status), [ids[-1]])

    def test_jobs_waiting_with_no_runner_start_one_and_a_job_that_comes_while_it_runs_is_announced_once(self):
        self.waiting(f"{self.JOB} queued", "20260101-000009-too-big unschedulable", "20260101-000010-behind-it blocked")
        thing = queue_keeping.tend(self.run)
        # Not the one this machine cannot run, nor the one that waits for it: nobody starts a runner for those.
        self.assertEqual((thing["kind"], thing["jobs"]), ("verification", [self.JOB]))
        self.assertIn("started the runner", thing["note"])
        end = time.time() + 20
        while not (self.state / "ran").exists():
            self.assertLess(time.time(), end, "the runner was not started")
            time.sleep(0.1)
        self.run.update(runner={"pid": os.getpid()})  # a runner still at work
        self.waiting(f"{self.JOB} queued", f"{self.OTHER} deferred")
        status = queue_keeping.queue(self.root)
        self.assertIsNone(queue_keeping.start_runner(self.run, status))
        self.assertIsNone(queue_keeping.start_runner(self.run, status))
        self.assertEqual((self.state / "nudges").read_text(), "nudged\n")  # once
        self.assertEqual(self.run.read()["nudged"], [self.JOB, self.OTHER])
        self.waiting()
        self.assertIsNone(queue_keeping.start_runner(self.run, queue_keeping.queue(self.root)))
        self.assertEqual(self.run.read()["nudged"], [])  # forgotten once nothing waits

    def test_no_runner_is_started_while_admission_is_stopped_and_one_is_once_it_is_lifted(self):
        """`pipeline.py drain` (VF-097 item 1): a runner started under it would admit nothing and end, at every look."""
        self.waiting(f"{self.JOB} queued")
        status = queue_keeping.queue(self.root)
        draining = {**status, "drain": {"at": "2026-12-03T10:00:00+00:00", "reason": "the disk is filling"}}
        self.assertIsNone(queue_keeping.start_runner(self.run, draining))
        self.assertEqual((self.run.read().get("runner"), (self.state / "ran").exists(), (self.state / "nudges").exists()), (None, False, False))
        self.assertEqual(queue_keeping.start_runner(self.run, {**status, "drain": None})["jobs"], [self.JOB])

    def test_the_queue_is_read_as_data_and_a_queue_nobody_could_read_is_unknown_not_empty(self):
        self.waiting(f"{self.JOB} queued", f"{self.OTHER} blocked")
        view = queue_keeping.queue(self.root)
        self.assertEqual(([j["id"] for j in view["jobs"]], queue_keeping.left(view)), ([self.JOB, self.OTHER], 1))
        self.waiting()
        self.assertEqual(queue_keeping.left(queue_keeping.queue(self.root)), 0)
        for answer in ("print('not JSON')\n",                                      # the pipeline said something else
                       "import json\nprint(json.dumps({'schema': 'itl-job-lifecycle/v1', 'idle': None, 'jobs': []}))\n"):  # it could not read the queue
            (self.root / "jobs/pipeline.py").write_text(answer)
            self.assertIsNone(queue_keeping.queue(self.root))
            self.assertIsNone(queue_keeping.left(queue_keeping.queue(self.root)))   # unknown: never zero

    @cost("tool")
    def test_a_readiness_request_nothing_answers_is_admitted_once_by_a_commit_and_then_run(self):
        key = "ab" * 32
        (self.state / "requests").write_text(json.dumps([{"key": key, "unanswered": True, "resolvers": [], "wantedBy": [self.JOB]}]))
        self.waiting(f"{self.JOB} waiting")
        thing = queue_keeping.tend(self.run)
        job = "20260101-000100-resolve-" + key[:12]
        self.assertEqual((thing["kind"], thing["jobs"]), ("resolution", [job]))
        self.assertIn("Queue the resolution of 1 readiness request(s) (verification pending)", self.head("description"))
        # The admission carries the operation with the job: the job runs on that commit's tree, and has to find it there.
        self.assertEqual(sorted(self.jj(self.root, "diff", "-r", "@-", "--name-only").split()),
                         [f"verification/jobs/{job}.json", f"verification/readiness/{key}.json"])
        # It is on its way now: the next look admits nothing more, and starts the runner for it.
        thing = queue_keeping.tend(self.run)
        self.assertEqual((thing["kind"], thing["jobs"]), ("verification", [job]))

    @cost("tool")
    def test_a_request_for_a_source_the_machine_has_not_allowed_is_relayed_to_the_user_and_nothing_is_admitted(self):
        key, source = "cd" * 32, "https://repo.example.org/maven2/"
        (self.state / "requests").write_text(json.dumps([{"key": key, "unanswered": True, "resolvers": [], "wantedBy": [self.JOB],
                                                          "sourcesNotAllowed": [source]}]))
        self.waiting(f"{self.JOB} waiting")
        before = self.head("description")
        thing = queue_keeping.tend(self.run)
        self.assertEqual(thing["kind"], "attention", thing)
        self.assertIn(f"a waiting job asks for a source this machine may not fetch from ({source}): tell the user", thing["note"])
        self.assertIn("never add one to the settings yourself", thing["note"])
        self.assertEqual((self.head("description"), list((self.root / "verification").glob("jobs/*resolve*"))), (before, []))   # nothing written, nothing committed

    def test_a_request_that_waits_for_the_user_is_said_once_and_the_other_jobs_get_their_runner_all_the_same(self):
        """C6, its last part: `resolve` skips a request that asks for a source the machine has not allowed. That is
        the user's to answer, perhaps hours later, and until then the keeper returned the same relay at every look
        and never went on to start the runner: every other job in the queue waited with it."""
        key, source = "ef" * 32, "https://repo.example.org/maven2/"
        (self.state / "requests").write_text(json.dumps([{"key": key, "unanswered": True, "resolvers": [], "wantedBy": [self.JOB],
                                                          "sourcesNotAllowed": [source]}]))
        self.waiting(f"{self.JOB} waiting", f"{self.OTHER} queued")
        thing = queue_keeping.tend(self.run)
        self.assertEqual(thing["kind"], "attention", thing)
        self.assertIn(self.OTHER, thing["started"]["jobs"])        # the job that can run has a runner, whatever waits beside it
        self.assertIn("tell the user which source", thing["note"])
        self.assertIn("started the runner", thing["note"])
        end = time.time() + 20
        while not (self.state / "ran").exists():
            self.assertLess(time.time(), end, "the runner was not started for the job that could run")
            time.sleep(0.1)
        self.run.update(runner={"pid": os.getpid()})     # a runner still at work
        self.assertIsNone(queue_keeping.tend(self.run))  # the relay was said: not again at every look
        # Once the request is answered (allowed, admitted, or withdrawn), a later one that waits is said again.
        (self.state / "requests").write_text("[]")
        self.assertIsNone(queue_keeping.tend(self.run))
        (self.state / "requests").write_text(json.dumps([{"key": key, "unanswered": True, "resolvers": [], "wantedBy": [self.JOB],
                                                          "sourcesNotAllowed": [source]}]))
        # And where the job that waits for the user is all there is, no runner is started for it: it could do nothing.
        self.waiting(f"{self.JOB} waiting")
        self.run.update(runner={"pid": None})
        (self.state / "ran").unlink()
        thing = queue_keeping.tend(self.run)
        self.assertEqual((thing["kind"], "started" in thing), ("attention", False), thing)
        self.assertIsNone(queue_keeping.tend(self.run))
        self.assertFalse((self.state / "ran").exists())

    @cost("tool")
    def test_results_an_earlier_collect_wrote_and_nobody_committed_are_committed_and_triaged_at_the_next_look(self):
        # As a collect leaves them when its keeper is stopped before the commit: in the working copy, and staged nowhere.
        folder = self.root / "verification/results" / self.JOB
        folder.mkdir(parents=True)
        (folder / "result.json").write_text(json.dumps({"status": "failed", "summary": f"{self.JOB} failed", "attention": ["out of memory at 2G"]}))
        self.assertIsNone(queue_keeping.tend(self.run))                 # nothing is back, and nothing says a result is owed a commit
        (self.state / "owed").write_text(json.dumps([self.JOB]))
        thing = queue_keeping.tend(self.run)
        self.assertEqual([(r["id"], r["status"]) for r in thing["collected"]], [(self.JOB, "failed")])
        self.assertEqual([(a["id"], a["attention"]) for a in thing["attention"]], [(self.JOB, ["out of memory at 2G"])])
        self.assertEqual(self.head("description").splitlines()[0], "Job results · 1 failed")
        self.assertEqual(self.jj(self.root, "diff", "-r", "@-", "--name-only").split(), [f"verification/results/{self.JOB}/result.json"])

    def test_a_hook_that_failed_after_the_results_were_collected_is_for_someone_to_look_at(self):
        self.back(self.JOB, "passed")
        with mock.patch.dict(os.environ, {"STANDIN_HOOK_FAILS": "1"}):
            thing = queue_keeping.tend(self.run)
        self.assertEqual([r["status"] for r in thing["collected"]], ["passed"])     # the job passed, and
        self.assertEqual([(a["status"], a["attention"]) for a in thing["attention"]], [("hook failed", ["the table's source is missing"])])
        self.assertIn("Triage each one in `attention`", thing["note"])
        self.assertIsInstance(self.run, run_common.Run)

    def test_tend_watch_starts_runner_for_queued_pin_jobs_and_respects_drain_and_unanswered(self):
        # Group 4: brief_queue.py watch tends the job queue without needing an active single_run.py wait.
        pin_job = "20261211-120000-setup-pin-deadbeef"
        unanswered_job = "20261211-120001-needs-readiness-deadbeef"
        status = {
            "jobs": [
                {"id": pin_job, "state": "queued", "result": None},
                {"id": unanswered_job, "state": "queued", "result": None},
            ],
            "readiness": [{"unanswered": True, "wantedBy": [unanswered_job]}],
            "runner": {"atWork": False},
            "drain": None,
        }
        # Drain prevents starting any runner.
        self.assertIsNone(queue_keeping.ensure_runner(self.root, {**status, "drain": {"reason": "paused"}}))
        # Starts runner for the queued pin job while skipping the job waiting on unanswered readiness.
        started = queue_keeping.ensure_runner(self.root, status)
        self.assertIsNotNone(started)
        self.assertEqual(started["jobs"], [pin_job])
        self.assertTrue((self.root / queue_keeping.WATCH_RUNNER_STATE).is_file())
        # While the runner is at work, a repeat call does not start a second runner or re-nudge the same job.
        with mock.patch.object(queue_keeping, "nudge") as nudged:
            self.assertIsNone(queue_keeping.ensure_runner(self.root, {**status, "runner": {"atWork": True}}))
            nudged.assert_not_called()
            # A new queued job nudges the running runner once.
            second = "20261211-120002-second-pin-deadbeef"
            self.assertIsNone(queue_keeping.ensure_runner(
                self.root, {**status, "jobs": [*status["jobs"], {"id": second, "state": "queued", "result": None}], "runner": {"atWork": True}}))
            nudged.assert_called_once_with(self.root)
        # tend_watch no-ops cleanly in a directory without jobs/pipeline.py.
        bare = self.root.parent / "bare-no-pipeline"
        bare.mkdir(exist_ok=True)
        self.assertIsNone(queue_keeping.tend_watch(bare))


class KeeperDecisions(unittest.TestCase):
    def setUp(self):
        import run_record
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.run = run_record.Run(self.root, "boot")
        self.run.update(verification="on", memberGeneration=2, legs=[{}], setup={"record": "setup.md"})
        self.row = {"id": "one", "state": "queued", "labels": {"proof-producer": ["boot"], "proof-generation": ["2"]}}
        self.status = {"jobs": [self.row], "runner": {"atWork": False}}
        self.enterContext(mock.patch.object(queue_keeping, "queue", return_value=self.status))
        self.enterContext(mock.patch.object(queue_keeping, "nudge", return_value="nudged"))
        self.spawn = self.enterContext(mock.patch.object(queue_keeping, "detached", return_value=os.getpid()))

    def serve(self, authorize=lambda p: True):
        return queue_keeping.keep(self.root, service=True, authorize=authorize)

    def _admitted(self, result):
        path = self.root / "verification/results/one/result.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(result))
        blob = keeper_receipts.git_blob_id(path.read_bytes(), 40)
        name = path.relative_to(self.root).as_posix()
        authority = mock.Mock()
        authority.ref.return_value = "a"*40
        authority.call.return_value = f"100644 blob {blob}\t{name}\0".encode()
        self.enterContext(mock.patch.object(keeper_receipts.writer_workspace, "configured", return_value=authority))
        return path

    def test_admission_recovery_clears_only_the_unchanged_locked_collection_note(self):
        import fcntl

        path = self._admitted({"id": "one"})
        state = keeper_receipts.read(self.root)
        spool = self.root / "verification/.state"
        spool.mkdir()
        marker = spool / "collected-not-committed.json"
        marker.write_text('["one"]')
        self.row["state"] = "collected"
        self.status["snapshot"] = {"stateDir": str(spool)}
        pending = dict(action="collect", key="old", jobs=["one"], effects=["one"], owners=["boot"],
                       paths=[path.relative_to(self.root).as_posix()], canonical=True, submission="keeper/collect/test")

        def recover():
            state["pending"]["collect"] = pending
            keeper_receipts.save(self.root, state)
            with mock.patch.object(keeper_receipts, "accepted", return_value="b"*40):
                self.assertEqual(queue_keeping.keep(self.root, actions=("collect",))["collected"], ["one"])

        # A direct collector can replace the marker or the staged attempt while
        # the watcher commits. Either change leaves cleanup to that collector.
        marker.write_text('["one","other"]')
        recover()
        self.assertEqual(json.loads(marker.read_bytes()), ["one", "other"])
        marker.write_text('["one"]')
        stage = spool / "results/one/result.json"
        stage.parent.mkdir(parents=True)
        stage.write_text("{}")
        recover()
        self.assertTrue(marker.is_file())
        stage.unlink()
        original = path.read_bytes()
        path.write_text('{"id":"one","changed":true}')
        recover()
        self.assertTrue(marker.is_file())
        path.write_bytes(original)

        def locked(*args, **kwargs):
            with (spool / "publication.lock").open("a") as other, self.assertRaises(BlockingIOError):
                fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return admitted(*args, **kwargs)

        admitted = keeper_receipts.admitted_files
        with mock.patch.object(keeper_receipts, "admitted_files", side_effect=locked):
            recover()
        self.assertFalse(marker.exists())
        self.assertEqual(path.read_bytes(), original)

    def test_setup_mail_requires_the_accepted_attempt_roster_and_passed_receipt(self):
        permit = dict(run="boot", family="family", generation="a"*32)
        queue_keeping.job_batch.family_gate.attach(self.row, permit)
        attempt = dict(id="one.001.abc", number=1, state="finished", status="passed")
        self.row.update(state="collected", batch=dict(id="batch"), attempts=[attempt], result=dict(status="passed"))
        result = dict(id="one", job=dict(spec=self.row), status="passed", collected=dict(conflicts=[]), attempt=attempt)
        path = self._admitted(result)
        state = keeper_receipts.read(self.root)
        state["mail"] = {"boot": {"one": "batch", "missing": "batch"}, "other": {"two": "batch"}}
        keeper_receipts.save(self.root, state)
        proof = dict(attempts=queue_state.digest({"one": [attempt]}))
        prep = dict(**permit, readyAt="today", receipt=proof)
        self.enterContext(mock.patch.object(queue_state, "read", return_value={"entries": [{"preparation": prep}]}))

        def stays():
            queue_keeping.keep(self.root, actions=("collect",))
            self.assertEqual(keeper_receipts.read(self.root)["mail"], state["mail"])

        for phase in ("waiting", "blocked", "cancelled", "stale"):
            prep["state"] = phase
            with mock.patch.object(queue_keeping, "writer", side_effect=AssertionError("took writer lock")):
                stays()
        prep["state"] = "ready"
        self.serve()
        self.assertEqual(keeper_receipts.read(self.root)["mail"], state["mail"])
        with mock.patch.dict(attempt, number=2), mock.patch.object(queue_keeping, "writer", side_effect=AssertionError("took writer lock")):
            stays()
        with mock.patch.dict(prep, generation="b"*32), mock.patch.object(queue_keeping, "writer", side_effect=AssertionError("took writer lock")):
            stays()
        with mock.patch.dict(self.row["result"], attention=["review needed"]), mock.patch.object(queue_keeping, "writer", side_effect=AssertionError("took writer lock")):
            stays()
        with mock.patch.dict(self.status, stagedForRelease=["one"]):
            self.assertFalse(queue_keeping._accepted_setup_mail(self.root, state, self.status))
        saved = path.read_bytes()
        # Even a matching file on the admitted line cannot make absent
        # evidence into confirmation of the exact collected attempt.
        with mock.patch.object(keeper_receipts, "admitted_files", return_value=True):
            for change in ({"collected": None}, {"attempt": None}, {"job": []},
                           {"attempt": dict(attempt, number=True)}, {"collected": "invalid"}):
                path.write_text(json.dumps(dict(result, **change)))
                with self.subTest(change=change):
                    self.assertFalse(queue_keeping._accepted_setup_mail(self.root, state, self.status))
            with mock.patch.dict(attempt, id=None), mock.patch.dict(proof, attempts=queue_state.digest({"one": [attempt]})):
                path.write_text(json.dumps(result))
                self.assertFalse(queue_keeping._accepted_setup_mail(self.root, state, self.status))
        path.write_text(json.dumps(dict(result, status="failed")))
        stays()
        path.write_bytes(saved + b" ")
        stays()
        path.write_bytes(saved)
        queue_keeping.keep(self.root, actions=("collect",))
        self.assertEqual(keeper_receipts.read(self.root)["mail"],
                         {"boot": {"missing": "batch"}, "other": {"two": "batch"}})
        # Once retirable setup mail is gone, unrelated or missing mail must not take the writer lock.
        with mock.patch.object(queue_keeping, "writer", side_effect=AssertionError("took writer lock")):
            queue_keeping.keep(self.root, actions=("collect",))

    def test_shared_runner_and_collection_distinguish_the_submission_owner(self):
        self.status["jobs"].append({"id": "two", "state": "queued", "submitted": {"run": "single-other"}})
        runner = queue_keeping.start_runner(self.run, self.status)
        self.assertEqual(runner["owners"], {"one": "boot", "two": "other"})
        self.assertEqual(self.run.read()["runner"]["owners"], runner["owners"])
        self.row.update(state="finished", purpose="resolve")
        self.status["jobs"][1].update(state="finished", purpose="resolve")
        for row in self.status["jobs"]:
            path = self.root / "verification/results" / row["id"] / "result.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(dict(status="passed", job=dict(spec=row))))
        with mock.patch.object(queue_keeping, "commit_collection", return_value=({}, ["one", "two"], None)) as take:
            out = queue_keeping.collect(self.run)
        self.assertEqual(take.call_args.args[1], "Collected by the shared verification keeper.")
        self.assertEqual([r["id"] for r in out["collected"]], ["one"])
        self.assertEqual(keeper_receipts.read(self.root)["mail"], {"other": {"two": None}})

    def test_a_watcher_acknowledges_only_the_attempts_in_its_flushed_report(self):
        import single_run

        inbox = self.root / "verification/assembly/notifications/boot"
        inbox.mkdir(parents=True)

        def deliver(attempt, status):
            (inbox / f"{attempt}.json").write_text(json.dumps(dict(
                job="one", case="sample", generation="2", attempt=attempt, status=status, receiptSha256=attempt)))

        deliver("first", "passed")
        self.status["jobs"] = []
        with mock.patch.object(sys, "stdout") as broken, self.assertRaises(BrokenPipeError):
            broken.flush.side_effect = BrokenPipeError
            single_run.cmd_collect(self.run)
        self.assertFalse(self.run.read().get("assemblyDelivered"))

        def between_polls(_):
            self.assertFalse(self.run.read().get("assemblyDelivered"))
            deliver("second", "failed")

        def flush():
            self.assertFalse(self.run.read().get("assemblyDelivered"))
            deliver("later", "passed")

        with (mock.patch.object(sys, "stdout", io.StringIO()) as output,
              mock.patch.object(output, "flush", side_effect=flush),
              mock.patch.object(queue_keeping, "left", side_effect=[1, 0]),
              mock.patch.object(time, "sleep", side_effect=between_polls)):
            self.assertEqual(single_run.cmd_jobs(self.run, 60), 0)
        came = json.loads(output.getvalue())["came"]
        self.assertEqual([r["attempt"] for item in came for r in item["collected"]], ["first", "second"])
        self.assertEqual(came[1]["attention"][0]["attempt"], "second")
        self.assertEqual(self.run.read()["assemblyDelivered"], ["first", "second"])
        self.assertEqual(queue_keeping.collect(self.run)["collected"][0]["attempt"], "later")
        self.assertIsNone(queue_keeping.collect(self.run))

    def test_service_denies_ambiguous_outdated_stopped_and_unowned_work(self):
        for fields in ({"verification": "off"}, {"verification": "on", "memberGeneration": 3},
                       {"memberGeneration": 2, "stopAsked": True}):
            self.run.update(**fields)
            self.assertEqual(self.serve()["outcomes"][0]["state"], "deferred")
        self.run.update(stopAsked=False)
        self.status["jobs"].append({"id": "other", "state": "queued"})
        deferred, started = self.serve()["outcomes"]
        self.assertEqual((deferred["state"], deferred["jobs"]), ("deferred", ["other"]))
        self.assertEqual(started["reason"], "runner-started")
        self.assertEqual(self.spawn.call_args.args[0][-2:], ["run", "one"])
        self.status["jobs"].pop()
        queue_keeping.keep(self.root)
        self.spawn.assert_called_once()

    def test_crash_after_spawn_does_not_authorize_a_second_start(self):
        with mock.patch.object(queue_keeping, "_write_watch_runner", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.serve()
        self.assertEqual(self.serve()["outcomes"][0]["state"], "uncertain")
        self.status["runner"]["elsewhere"] = {"pid": 17}
        received = queue_keeping.keep(self.root)
        self.assertEqual(received["outcomes"][0]["reason"], "receipt-recovered")
        self.assertEqual(received["keeperIssues"][0]["reason"], "runner-failed")
        self.assertNotIn("keeperIssues", queue_keeping.keep(self.root))
        self.spawn.assert_called_once()

    def test_missing_observation_cannot_erase_service_attention(self):
        with mock.patch.object(queue_keeping, "ensure_runner", side_effect=OSError("error text should stay private")):
            self.assertEqual(self.serve()["outcomes"][0]["state"], "failed")
        with mock.patch.object(queue_keeping, "queue", return_value=None):
            self.serve()
        issues = queue_keeping.keeper_issues(self.root)
        self.assertEqual({i["reason"] for i in issues}, {"pipeline-unavailable", "runner-failed"})
        self.assertNotIn("private", (self.root / keeper_receipts.STATE).read_text())
        self.status["jobs"] = []
        self.assertEqual(len(queue_keeping.keep(self.root)["keeperIssues"]), 2)
        self.assertNotIn("keeperIssues", queue_keeping.keep(self.root))

    def test_permission_lost_after_selection_and_held_families_cannot_start(self):
        self.serve(mock.Mock(side_effect=[True, True, False]))
        self.row["labels"]["proof-family"] = ["later"]
        self.status["families"] = {"parked": ["later"]}
        self.assertFalse(queue_keeping.proposals(self.root, self.status))
        self.spawn.assert_not_called()

    def test_delegated_collection_rechecks_the_current_preparation_permit(self):
        permit = {"run": "boot", "generation": "a" * 32, "family": "sample"}
        self.run.update(queue={"entry": "sample", "phase": "setup", "earlySetup": permit})
        self.row.update(state="finished", purpose="resolve")
        queue_keeping.job_batch.family_gate.attach(self.row, permit)
        entry = {**queue_state.new_entry("sample"), "generation": 2}
        with (mock.patch.object(queue_state, "read", return_value={"entries": [entry]}),
              mock.patch.object(queue_keeping, "commit_collection", return_value=({}, ["one"], None)) as take):
            for change in ({"state": "cancelled"}, {"state": "stale"}, {"generation": "b" * 32},
                           {"family": "different"}):
                entry["preparation"] = {**permit, "state": "waiting", **change}
                self.assertEqual(self.serve()["outcomes"][0]["state"], "deferred")
            entry["preparation"] = {**permit, "state": "waiting"}
            self.assertEqual(self.serve()["collected"], ["one"])
            take.assert_called_once()

    def test_batch_identity_requires_current_generation_leg_and_collector(self):
        marker = self.root / "verification/.state/setup-waits/single-boot.json"
        marker.parent.mkdir(parents=True)
        data = {"generation": "1", "leg": 1, "batch": "sample", "rows": {"a": "one"}}
        marker.write_text(json.dumps(data))
        self.assertIsNone(queue_keeping.setup_batch(self.run, self.status))
        marker.write_text(json.dumps({**data, "generation": "2"}))
        self.row.update(state="finished", result={"where": "staged-elsewhere", "root": "other"})
        self.status["jobs"].append({"id": "unrelated", "state": "running"})
        self.assertEqual(queue_keeping.setup_wait(self.run, self.status)[1], "jobs")
        self.row.update(state="collected", result={"status": "withheld"})
        self.assertEqual(queue_keeping.setup_wait(self.run, self.status)[0]["jobs"][0]["status"], "withheld")
        self.run.update(loop={"ended": True})
        self.status["jobs"][1].update(submitted={"run": "single-boot"})
        self.row.update(state="finished", result={"status": "passed"})
        self.assertTrue(queue_keeping.closing_phase(self.root, self.status["jobs"]))
        marker.write_text(json.dumps({**data, "generation": "2", "leg": 2}))
        self.assertFalse(queue_keeping.closing_phase(self.root, self.status["jobs"]))

    def test_explicit_flush_and_service_serialize_their_final_observations(self):
        from concurrent.futures import ThreadPoolExecutor
        import threading
        self.row.update(state="finished", purpose="resolve")
        before = threading.Barrier(2)
        seen = set()

        def view(root):
            thread = threading.get_ident()
            if thread not in seen:
                seen.add(thread)
                before.wait(timeout=2)
            return self.status

        def collect(root, attribution, *, operation):
            self.row.update(state="collected", result={"status": "passed"})
            return {}, ["one"], None

        with (mock.patch.object(queue_keeping, "queue", side_effect=view),
              mock.patch.object(queue_keeping, "commit_collection", side_effect=collect) as take,
              ThreadPoolExecutor(max_workers=2) as workers):
            first = workers.submit(self.serve)
            second = workers.submit(queue_keeping.keep, self.root, automatic=False, actions=["collect"])
            self.assertEqual(sum(bool(r.result().get("collected")) for r in (first, second)), 1)
            take.assert_called_once()

    def test_delegated_collection_keeps_dependents_and_siblings_visible(self):
        from datetime import datetime, timezone

        now = datetime.now(timezone.utc).isoformat()
        self.run.update(loop={"ended": True})
        self.row.update(state="finished", result={"status": "passed", "finishedAt": now})
        sibling = {"id": "sibling", "state": "running", "labels": dict(self.row["labels"])}
        other = {"id": "other", "state": "finished", "purpose": "resolve", "result": {"status": "passed", "finishedAt": now}}
        self.status["jobs"] = [self.row, sibling, other]
        rows = {j["id"]: j for j in self.status["jobs"]}
        plan = queue_keeping.proposals(self.root, self.status)[0]
        # An active sibling prevents false closing_phase even with an out-of-scope urgent finish.
        self.assertIsNone(queue_keeping.delegated(self.root, plan, rows, self.status))
        # A waiting dependent on the authorized finished job makes it immediately collectible.
        sibling.update(state="waiting", needs=[{"job": "one"}])
        scoped = queue_keeping.delegated(self.root, plan, rows, self.status)
        self.assertEqual(scoped["jobs"], ["one"])

    def test_uncertain_collection_survives_repeated_looks_and_prevents_a_new_brief(self):
        import single_run
        from types import SimpleNamespace
        state = keeper_receipts.read(self.root)
        state["pending"]["collect"] = dict(action="collect", key="old", jobs=["one"], effects=["one"],
                                            owners=["boot"], submission="keeper/collect/test")
        keeper_receipts.save(self.root, state)
        with (mock.patch.object(keeper_receipts, "accepted", return_value=None),
              mock.patch.object(queue_keeping, "commit_collection") as commit):
            self.assertEqual(queue_keeping.tend(self.run)["kind"], "attention")
            first = self.run.read()["collectFailed"]
            self.assertIn("uncertain", first)
            self.assertIsNone(queue_keeping.tend(self.run))
            self.assertEqual(self.run.read()["collectFailed"], first)
            with self.assertRaisesRegex(queue_keeping.Problem, "unresolved collect"):
                single_run.cmd_start(self.run, SimpleNamespace(queue_record="{}"))
            self.assertEqual(keeper_receipts.read(self.root)["pending"], state["pending"])
            commit.assert_not_called()
        with mock.patch.object(keeper_receipts, "accepted", return_value="a"*40):
            self.assertEqual(queue_keeping.keep(self.root, actions=("collect",))["collected"], ["one"])
        queue_keeping.require_clear_keeper(self.root)
        marker = self.root / "verification/.state/collected-not-committed.json"
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text('["one"]')
        self.status["collectedNotCommitted"] = ["one"]
        with self.assertRaisesRegex(queue_keeping.Problem, "needs admission"):
            queue_keeping.require_clear_keeper(self.root)
        self.status["collectedNotCommitted"] = []
        queue_keeping.require_clear_keeper(self.root)
        self.assertEqual(marker.read_text(), '["one"]')

    def test_pre_submission_pending_clears_and_collection_error_keeps_mail(self):
        state = keeper_receipts.read(self.root)
        state["pending"]["collect"] = {"action": "collect", "key": "old", "jobs": ["one"], "owners": ["boot"],
                                       "owner": "the maintenance service", "observedAt": 1.0}
        keeper_receipts.save(self.root, state)
        self.row.update(state="finished", purpose="resolve")
        self.status["jobs"] = [self.row, {"id": "other", "state": "finished", "purpose": "resolve"}]
        with mock.patch.object(queue_keeping, "commit_collection", return_value=({}, ["one"], None)) as take:
            out = self.serve()
            self.assertEqual(out["collected"], ["one"])
            take.assert_called_once()
        self.assertFalse(queue_keeping.keeper_pending(self.root))
        # A pre-submission crash marker with no active plan clears instead of sticking forever.
        state = keeper_receipts.read(self.root)
        state["pending"]["collect"] = {"action": "collect", "key": "old", "jobs": ["one"], "owners": ["boot"],
                                       "owner": "the maintenance service", "observedAt": 1.0}
        keeper_receipts.save(self.root, state)
        self.status["jobs"] = []
        self.serve()
        self.assertFalse(queue_keeping.keeper_pending(self.root))
        # A collection error must not discard previously queued service mail for the run.
        state = keeper_receipts.read(self.root)
        state["mail"]["boot"] = {"earlier": "batch"}
        keeper_receipts.save(self.root, state)
        # The single-run watcher raises on a failed collection. Its caller
        # never sees any other notices in that report.
        keeper_receipts.observe(self.root, state, "runner", [{
            "action": "runner", "jobs": ["earlier"], "reason": "runner-failed",
            "state": "failed", "key": "prior",
        }], audience=False)
        self.status["jobs"] = [self.row]
        with (mock.patch.object(queue_keeping, "commit_collection", side_effect=queue_keeping.Problem("dirty index")),
              self.assertRaisesRegex(queue_keeping.Problem, "dirty index")):
            queue_keeping.collect(self.run)
        self.assertEqual(keeper_receipts.read(self.root)["mail"].get("boot"), {"earlier": "batch"})
        self.status["jobs"] = []
        delivered = queue_keeping.collect(self.run)
        self.assertEqual([r["id"] for r in delivered["collected"]], ["earlier"])
        self.assertEqual([r.get("reason") for r in delivered["attention"] if r.get("source") == "keeper"],
                         ["runner-failed"])
        self.assertIsNone(queue_keeping.collect(self.run))
        self.assertNotIn("boot", keeper_receipts.read(self.root)["mail"])


if __name__ == "__main__":
    unittest.main()
