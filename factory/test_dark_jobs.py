"""What itl says about the job queue, from one pass of the runner and one made-up fact at a time. The runner's own tests check the same
code against every pass of a real runner (verification/test_pipeline.py, `decide_again`)."""
import contextlib
from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path
import socket
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "jobs"), str(ROOT / "llm-dlc/tools")]
import admission_history  # noqa: E402
import pipeline  # noqa: E402
import setup_permits  # noqa: E402
from factory.base import decided  # noqa: E402
from factory.base.problem import Problem  # noqa: E402
from factory.briefs import queue_keeping  # noqa: E402
from factory.services import dark_jobs  # noqa: E402

KEY = "k" * 64
ROOM = {"plan": {"cpus": 1, "cannotRun": []}, "memory": 1, "request": {}, "probes": [{}]}
LOOK = {"revs": ["rev"], "ids": None, "minPriority": None, "rehearsal": None, "permits": None, "drain": None, "handover": None, "watch": True,
        "settings": {"workers": 9, "cpus": 9, "memory": 9, "memory_floor": 0, "fetch_slots": 2, "disk_mode": "off"}, "level": 1, "running": [],
        "began": "2026-12-24T02:00:05.500+00:00", "since": "2026-12-24T02:00:05.200+00:00", "ended": [], "broken": [], "stagedAway": {}, "heard": None}
A, B = {"id": "a"}, {"id": "b", "needs": [{"job": "a"}]}
AGAIN, OTHER = {"id": "again", "supersedes": "a"}, {"id": "other", "priority": 5}
READER, MAKER = {"id": "reader", "needs": [{"readiness": KEY}]}, {"id": "maker", "labels": {"readiness": [KEY]}}
BRIEFS = {"id": "briefs", "links": {"afterBriefs": ["first"]}, "needs": [{"job": "a"}]}    # has no commit until that brief has landed
REHEARSAL = {"id": "rehearsal", "schema": pipeline.JOB_SCHEMA_V2, "workload": "release_rehearsal"}


# What the keeper saw.
KEEPS = {"at": "2026-12-24T02:00:05+00:00", "revs": ["rev"], "permits": None, "level": 1, "drain": None, "automatic": True, "running": [], "finished": {},
         "builds": {}, "uncommitted": {}, "toRelease": {}, "asked": None, "stopped": False, "meanwhile": [], "storage": None, "away": {}, "refused": [],
         "cannotRun": {}}


def files(jobs) -> dict:
    return {"jobs": [(job["id"], job, None if job is BRIEFS else "rev") for job in jobs], "levels": {job["id"]: job.get("format", 1) for job in jobs}, "priorities": {}, "problems": {}}


def asked(jobs, statuses=None, kept=None, builds=(), looked=True, **facts) -> str:
    """itl's answer in a few words, for made-up JOBS that all have room."""
    read = {job["id"]: ROOM | ({"builds": [[KEY, *one] for one in builds]} if job is READER and builds else {}) for job in jobs if looked}
    said = dark_jobs.answer({**LOOK, "jobs": read, **facts}, statuses or {}, kept or {}, files(jobs))
    return ", ".join([*(f"{job} starts" for job, _ in said["started"]), *(f"{job} {state}" for job, state in said["jobs"].items())])


class OneFactAtATime(unittest.TestCase):
    def check(self, *cases):
        for expected, jobs, facts in cases:
            with self.subTest(expected, facts=facts):
                self.assertEqual(asked(jobs, **facts), expected)

    def test_which_jobs_are_in_the_queue(self):
        self.check(
            ("other starts, a starts, b waiting", [A, B, OTHER], {}),
            ("a starts, b waiting", [A, B], {"statuses": {"a": "cancelled"}}),
            ("b starts", [A, B], {"statuses": {"a": "passed"}}),
            ("b blocked", [A, B], {"statuses": {"a": "failed"}}),
            ("b blocked", [B], {}),
            ("b waiting", [B], {"running": [["a", 1, 1]]}),
            ("b waiting", [A, B], {"broken": ["a"]}),
            # The result of a job is there before the job has left the runner's list. Only what waits for it hears of that.
            ("b starts", [A, B], {"running": [["a", 1, 1]], "heard": {"running": ["a"], "results": {"a": "passed"}}}),
            ("b waiting", [A, B], {"running": [["a", 1, 1]], "heard": {"running": ["a"], "results": {"a": "failed"}}}),
            ("b blocked", [A, B], {"running": [["a", 1, 1]], "heard": {"running": [], "results": {"a": "failed"}}}),
            ("a starts", [A, AGAIN], {"running": [["again", 1, 1]], "heard": {"running": ["again"], "results": {"again": "passed"}}}),
            # A job that a later one replaced is closed once that one has passed. If it passed in another workspace, nobody here can use its files.
            ("b starts", [A, B, AGAIN], {"statuses": {"again": "passed"}}),
            ("b waiting", [A, B, AGAIN], {"stagedAway": {"again": "passed"}}),
            ("a starts, b waiting", [A, B, AGAIN], {"stagedAway": {"again": "failed"}}))

    def test_what_the_runner_was_told(self):
        self.check(
            ("a starts, b left, other left", [A, B, OTHER], {"ids": ["a"]}),
            ("a starts, b left, again left", [A, B, AGAIN], {"ids": ["a"]}),
            ("a starts", [A, AGAIN], {"ids": ["a"], "statuses": {"again": "passed"}}),    # by name, also if it's closed
            ("other starts, a left, b left", [A, B, OTHER], {"minPriority": 1}),
            ("a starts, rehearsal left", [A, REHEARSAL], {}),
            ("rehearsal starts, a left", [A, REHEARSAL], {"rehearsal": "rehearsal"}),
            ("a starts, briefs left", [A, BRIEFS], {}),
            ("briefs left", [BRIEFS], {"ids": ["briefs"]}),    # nor does asking for it by name help
            ("briefs starts", [A, dict(BRIEFS)], {"statuses": {"a": "passed"}}),    # the brief has landed
            ("a held", [A | {"format": 99}], {}),
            ("a held", [A | {"format": 99, "needs": [7]}], {}),    # only a newer runner can read those prerequisites
            ("a deferred", [A], {"drain": {"at": "now"}}),
            ("a deferred", [A], {"running": [["x", 9, 1]]}))

    def test_a_build_answers_only_the_question_that_was_asked(self):
        ready, withheld, none = ["receipt", "satisfied"], ["receipt", "failed"], ["local", None]
        self.check(
            ("reader starts", [READER], {"builds": [ready]}),
            ("reader blocked", [READER], {"builds": [withheld]}),
            ("reader waiting", [READER], {"builds": [["drive", "waiting"]]}),
            ("maker starts, reader waiting", [MAKER, READER], {"builds": [none]}),
            ("maker starts, reader starts", [MAKER, READER], {"builds": [["local", "satisfied"]]}),
            ("reader blocked", [MAKER, READER], {"builds": [["receipt", "waiting"]], "statuses": {"maker": "failed"}}),
            ("reader unread", [READER], {}),
            ("reader unread", [MAKER, READER], {"builds": [none], "statuses": {"maker": "passed"}}),
            ("maker starts, reader unread", [MAKER, READER], {"builds": [ready]}))

    def test_a_job_that_the_pass_did_not_look_at(self):
        nothing, reads = {"looked": False}, lambda **facts: {"kept": {"a": facts, "reader": facts}}
        self.check(
            ("a unread", [A], nothing),
            ("a unread", [A], nothing | reads(plan=ROOM["plan"])),
            ("a unschedulable", [A], nothing | reads(plan={"cannotRun": ["too big"]})),
            ("reader blocked", [READER], nothing | reads(builds=[[KEY, "receipt", "failed"]])))
        # Trimming a replay must preserve the answer even if this runner can't interpret the job.
        for job, state in ((A | {"needs": [7], "format": 99}, "held"), (A | {"labels": True}, "invalid"),
                           (A | {"needs": [{"readiness": []}]}, "invalid"), (A | {"supersedes": []}, "invalid")):
            with self.subTest(job=job):
                look = LOOK | {"jobs": {}}
                files = {"jobs": [("a", job, "rev")], "levels": {"a": job.get("format", 1)}, "priorities": {},
                         "problems": {"a": ["invalid job"]} if state == "invalid" else {}}
                saved = dark_jobs.relevant(look, {}, files)
                self.assertEqual(dark_jobs.answer(look, kept={}, **saved)["jobs"], {"a": state})

    def test_what_the_keeper_has_to_do(self):
        passed = lambda at="01:50:00", asks=False, status="passed": {"finished": {"a": [status, f"2026-12-24T{at}+00:00", asks]}}
        store = lambda *said: {"builds": {"reader": [[KEY, *said]]}}
        shared = lambda a, b: {"builds": {"reader": [[KEY, "receipt", a]], "second": [[KEY, "receipt", b]]}}
        pair = [READER, READER | {"id": "second"}]
        # c55c237be927: a claim still counted when checking readiness, but the
        # result had already made the resolver's displayed state "finished".
        finished = {"finished": {"maker": ["passed", "2026-12-24T01:50:00+00:00", False]}}
        overlap = [MAKER | {"purpose": "resolve"}, READER]
        collect_maker = {"collect": ["maker"]}
        unread = {"unread": ["reader"]}
        key = "d" * 64
        command = f"python3 jobs/readiness.py resolve {pipeline.readiness.FOLDER}/{key}.json --receipt {pipeline.readiness.FOLDER}/receipts/{key}.json"
        resolver = {"id": "resolver", "workload": "resolution", "purpose": "resolve", "schema": pipeline.JOB_SCHEMA_V2,
                    "labels": {"readiness": [key]}, "environment": {"network": "fetch"}, "steps": [{"name": "resolve", "run": command}]}
        setup_permits.attach(resolver, {"run": "setup-1", "generation": "e" * 32})
        early, collect = {"id": "early", "labels": {setup_permits.EARLY: ["yes"]}}, {"collect": ["a"]}
        for expected, jobs, facts in (
                # A runner is needed for a job that could start now, and for no other one.
                ({"runner": ["a"]}, [A, B], {}),
                ({}, [A, B], {"running": ["a"]}),
                ({}, [A], {"drain": {"by": "a person"}}),
                ({}, [B], {}),
                ({}, [A | {"format": 2}], {}),
                ({}, [A], {"cannotRun": {"a": ["too big"]}}),
                ({}, [A], {"storage": "the drive isn't mounted"}),
                ({}, [A], {"refused": ["a"]}),
                ({"runner": ["other"]}, [A, OTHER], {"meanwhile": ["a"]}),    # it finished after the view was made
                ({"runner": ["other"]}, [A, OTHER], {"away": {"a": "failed"}}),
                ({}, [REHEARSAL], {}),
                ({}, [BRIEFS], {}),
                ({}, [A, BRIEFS], passed()),    # what it needs can wait as well
                ({}, [early], {}),
                ({"runner": ["again"]}, [A, AGAIN], {}),
                ({"runner": ["reader"]}, [READER], store("receipt", "satisfied")),
                ({}, [READER], store("receipt", "failed")),
                # Somebody has to make a build that a job waits for, unless a job does that already.
                ({"resolve": [KEY]}, [READER], store("receipt", "waiting")),
                ({"resolve": [KEY]}, [READER], store("drive", "waiting")),
                ({"runner": ["maker"], "resolve": [KEY]}, [MAKER, READER], store("local", "waiting")),
                ({"runner": ["reader"]}, pair, shared("satisfied", "waiting")),
                ({"resolve": [KEY]}, pair, shared("waiting", "satisfied")),
                ({}, pair, shared("failed", "waiting")),
                ({}, [resolver, {"id": "consumer", "needs": [{"readiness": key}]}],
                 {"permits": {"early": [], "foreground": []}, "builds": {"consumer": [[key, "local", None]]}}),
                ({}, [READER], store("receipt", "waiting") | {"drain": {"by": "a person"}}),
                ({}, [READER | early | {"id": "reader"}], store("receipt", "waiting")),
                ({"runner": ["maker"]}, [MAKER, READER], store("local", None)),
                (collect_maker, overlap, finished | store("local", None)),
                (collect_maker | {"resolve": [KEY]}, overlap, finished | store("local", "waiting")),
                (collect_maker | {"runner": ["reader"]}, overlap, finished | store("local", "satisfied")),
                (unread, [READER], {}),
                (unread, [READER], {"builds": None}),
                (unread, [READER], {"builds": {"reader": None}}),
                (unread, [READER], store("receipt", None)),
                (unread, [READER], store("local", None)),  # no resolver in these commits
                (collect_maker | unread, overlap, finished | {"builds": {"reader": [[key, "local", "waiting"]]}}),
                (collect_maker | unread, overlap, finished | {"builds": {"reader": [[key, "local", "satisfied"]]}}),
                ({"runner": ["maker"]} | unread, [MAKER, READER], store("receipt", "satisfied")),
                ({"runner": ["later"]}, [READER, {"id": "later", "supersedes": "reader"}], store("receipt", "waiting")),
                # Results that passed are collected together after half an hour. Everything else doesn't wait.
                ({}, [A], passed()),
                (collect, [A], passed("01:30:00")),
                (collect, [A], passed(status="failed")),
                (collect, [A], passed(asks=True)),
                (collect, [A], passed() | {"automatic": False}),
                (collect, [A], passed() | {"stopped": True}),
                (collect, [A], passed() | {"asked": 1798077600.0}),
                (collect, [A], passed() | {"drain": {"by": "a person"}}),
                (collect, [A | {"purpose": "resolve"}], passed()),
                (collect, [A | {"schema": pipeline.JOB_SCHEMA_V2, "workload": "resolution"}], passed()),
                (collect | {"runner": ["b"]}, [A, B], passed()),
                (collect, [A, B | {"format": 2}], passed()),
                (collect | {"runner": ["other"]}, [A, OTHER, B | {"needs": [{"job": "a"}, {"job": "other"}]}], passed()),
                ({"runner": ["c"]}, [A, B, {"id": "c", "supersedes": "b"}], passed()),    # nobody needs it for the job that was replaced
                ({"collect": ["again"], "runner": ["b"]}, [A, B, AGAIN], {"finished": {"again": passed()["finished"]["a"]}}),
                (collect, [A], {"uncommitted": {"a": "passed"}}),
                (collect | {"runner": ["other"]}, [A, OTHER], {"toRelease": {"a": "passed"}}),
                ({"collect": ["a", "c"]}, [A], passed() | {"uncommitted": {"c": "passed"}})):
            with self.subTest(expected, facts=facts):
                look = dark_jobs.keeper_saw({"look": KEEPS | facts})
                self.assertEqual(dark_jobs.due(look, dark_jobs.nearby(look), files(jobs)), expected)
                self.assertEqual(dark_jobs.due(look, **dark_jobs.relevant(look, dark_jobs.nearby(look), files(jobs))), expected)

    def test_what_came_of_a_start(self):
        look = LOOK | {"since": "2026-12-24T02:00:00.500+00:00", "ended": ["a.002"], "broken": []}
        old = "2026-12-24T02:00:00.100+00:00"
        start, earlier = ("2026-12-24T02:10:05.700Z", "rev", look["since"]), ("2026-12-24T02:00:00.200Z", "rev", old)
        attempt = lambda number, at, **more: {"id": f"a.00{number}", "job": "a", "number": number, "startedAt": f"2026-12-24T{at}+00:00", "source": "rev",
                                              "runnerSince": look["since"], "status": "passed", "finishedAt": "2026-12-24T02:11:00+00:00"} | more
        passed = {"a": ("passed", 2, "2026-12-24T02:11:00+00:00")}
        for what, begun, attempts, more, said in (
                ("the runner says that it's over", start, [attempt(2, "02:10:05")], {}, passed),
                ("so is a later one, although the same runner began it", start, [attempt(2, "02:10:05"), attempt(3, "02:12:00")], {}, passed),
                ("an attempt from before the start is another one's", start, [attempt(1, "02:10:04", id="a.002"), attempt(3, "02:10:06")], {}, {}),
                ("nor is one on another commit", start, [attempt(2, "02:10:05", source="other")], {}, {}),
                ("its record has the end, but the runner isn't done with it", start, [attempt(1, "02:10:05")], {}, {}),
                ("it has only begun, or not even that", start, [], {}, {}),
                ("the runner itself failed", start, [], {"broken": ["a"]}, {"a": ("error", None, None)}),
                ("its runner is gone, and it was stopped before", earlier, [attempt(1, "02:00:00", runnerSince=old, status="cancelled")],
                 {}, {"a": ("cancelled", 1, passed["a"][2])}),
                ("its runner is gone without a word", earlier, [attempt(1, "02:00:00", runnerSince=old, status=None, finishedAt=None)],
                 {}, {"a": ("interrupted", 1, None)}),
                ("the runner died before making an attempt", earlier, [attempt(2, "02:10:05")], {}, {"a": ("interrupted", None, None)}),
                ("two runners in the same second", ("2026-12-24T02:00:00.600Z", "rev", look["since"]),
                 [attempt(1, "02:00:00", runnerSince=old, status="cancelled"), attempt(2, "02:00:00")], {}, passed)):
            with self.subTest(what):
                self.assertEqual(dark_jobs.came_of({"a": begun}, attempts, look | more), said)

    def test_when_an_attempt_had_ended(self):
        look = LOOK | {"ended": ["a.001"]}
        attempt = {"id": "a.001", "job": "a", "number": 1, "status": "failed", "runnerSince": look["since"]}
        retry = attempt | {"id": "a.002", "number": 2, "status": "passed"}
        before, same, after = ({"finishedAt": f"2026-12-24T02:00:0{second}+00:00"} for second in (4, 5, 6))    # the pass began at 5.5
        for expected, attempts in (({"a": "failed"}, [attempt | before]), ({}, [attempt | after]), ({}, [attempt | {"finishedAt": None}]),
                                   ({"a": "failed"}, [attempt | same]), ({"a": "failed"}, [attempt | same, retry | same]),
                                   ({"a": "passed"}, [retry | same | {"runnerSince": "2026-12-24T02:00:05.199+00:00"}]),    # by the runner before
                                   ({"a": "passed"}, [retry | same | {"runnerSince": None}]),    # from before attempts said so
                                   ({}, [attempt | same | {"runnerSince": "2026-12-24T02:00:05.900+00:00"}])):    # by the next one
            with self.subTest(expected, attempts=attempts):
                self.assertEqual(dark_jobs.ended(attempts, look), expected)

    def test_a_result_counts_as_the_first_commit_has_it_and_a_failed_read_is_no_answer(self):
        shard = lambda status: {"results": [{"id": "a", "status": status}]}
        files = {"one": {"index.json": {"shards": ["2026/12/24"], "results": [{"id": "old", "status": "failed"}]}, "2026/12/24/index.json": shard("passed")},
                 "two": {"index.json": shard("failed")}, "none": {}, "torn": {"index.json": {"shards": ["2026/12/24"]}}}

        def git(_, tree, __, *paths, **___):
            if paths == (pipeline.RESULTS,):
                paths, held = (tree,), {} if tree == "empty" else {tree: ""}
            else:
                held = files[tree]
            return mock.Mock(stdout="".join(f"100644 blob {path}\t{pipeline.RESULTS if path == tree else path}\n" for path in paths if path in held))
        content = lambda tree, paths, blobs: {path: json.dumps(files[tree][path]).encode() for path in paths}
        with mock.patch.multiple(pipeline, git=git, show_many=content):
            self.assertEqual(dark_jobs.results(["empty", "none", "one", "two"]), {"a": "passed", "old": "failed"})
            self.assertEqual(dark_jobs.results(["two", "one"]), {"a": "failed", "old": "failed"})
            with self.assertRaisesRegex(Problem, "lack 2026/12/24"):
                dark_jobs.results(["torn"])
        with mock.patch.multiple(pipeline, git=git, show_many=lambda tree, paths, blobs: dict.fromkeys(paths)), self.assertRaisesRegex(Problem, "cannot read"):
            dark_jobs.results(["one"])

    def test_the_runners_own_answer_in_the_same_form(self):
        read = {"a": {"source": "rev"}, "b": {"source": "rev"}, "closed": {"closed": "again"}}
        basis = LOOK | {"order": ["b", "closed", "a", "c"], "jobs": read, "left": {"x": "its priority is too low"}, "aside": {"d": "blocked", "e": None, "f": "waiting"}}
        said = dark_jobs.older({"basis": basis, "answer": {"started": ["b"], "jobs": {"a": {"state": "deferred"}, "c": {"state": "invalid"}, "x": {"state": "held"}}}})
        # Nothing is known of why e and f left the queue. So if itl still has them, that's a difference.
        self.assertEqual(said, dark_jobs.comparable(["b"], {"a": "deferred", "c": "invalid", "d": "blocked", "x": "left"}, ["b", "a"], {"b": "rev"}))
        self.assertNotEqual(said["order"], dark_jobs.comparable([], {}, ["a", "b"], {})["order"])

    def test_runner_notices_apply_only_when_valid_and_missing_capture_stays_unread(self):
        code = "c" * 64
        other_code = "d" * 64
        store = {"builds": {"reader": [[KEY, "receipt", "satisfied"]]}}
        finished_a = {"finished": {"a": ["passed", "2026-12-24T01:50:00+00:00", False]}}
        reader_spec = admission_history._digest(READER)
        notice_block = lambda local, away=None, **more: {
            "notices": {"local": local, "away": away or {"status": "no-runner"}, "code": code,
                        "level": 1, "landedLevel": 1, "handsOver": False, **more}
        }
        read = lambda jobs, pid=100, expected=100: {"status": "read", "expectedPid": expected, "pid": pid, "jobs": jobs}
        spec_entry = lambda state, **over: {"state": state, "spec": reader_spec, "sourceCommit": "rev", "runner": code, **over}
        for label, expected, jobs, facts in (
                ("local absent keeps runner", {"runner": ["other", "reader"]}, [READER, OTHER],
                 store | notice_block({"status": "absent", "expectedPid": 100})),
                ("local error keeps runner", {"runner": ["other", "reader"]}, [READER, OTHER],
                 store | notice_block({"status": "error", "expectedPid": 100, "error": "JSONDecodeError"})),
                ("local waiting suppresses runner", {"runner": ["other"]}, [READER, OTHER],
                 store | notice_block(read({"reader": {"state": "waiting"}}))),
                ("local held suppresses runner", {"runner": ["other"]}, [READER, OTHER],
                 store | notice_block(read({"reader": {"state": "held"}}))),
                ("local invalid suppresses runner", {"runner": ["other"]}, [READER, OTHER],
                 store | notice_block(read({"reader": {"state": "invalid"}}))),
                ("local deferred keeps runner", {"runner": ["other", "reader"]}, [READER, OTHER],
                 store | notice_block(read({"reader": {"state": "deferred"}}))),
                ("local wrong pid ignored", {"runner": ["other", "reader"]}, [READER, OTHER],
                 store | notice_block(read({"reader": {"state": "waiting"}}, pid=101, expected=100))),
                ("away waiting suppresses runner", {"runner": ["other"]}, [READER, OTHER],
                 store | notice_block({"status": "no-runner"}, read({"reader": {"state": "waiting"}}))),
                ("away deferred keeps runner", {"runner": ["other", "reader"]}, [READER, OTHER],
                 store | notice_block({"status": "no-runner"}, read({"reader": {"state": "deferred"}}))),
                ("away wrong pid ignored", {"runner": ["other", "reader"]}, [READER, OTHER],
                 store | notice_block({"status": "no-runner"}, read({"reader": {"state": "held"}}, pid=202, expected=201))),
                ("matching spec and runner code applies", {"runner": ["other"]}, [READER, OTHER],
                 store | notice_block(read({"reader": spec_entry("held")}))),
                ("mismatched spec digest ignored", {"runner": ["other", "reader"]}, [READER, OTHER],
                 store | notice_block(read({"reader": spec_entry("held", spec="0" * 64)}))),
                ("mismatched sourceCommit ignored", {"runner": ["other", "reader"]}, [READER, OTHER],
                 store | notice_block(read({"reader": spec_entry("held", sourceCommit="other-rev")}))),
                ("mismatched runner code digest ignored", {"runner": ["other", "reader"]}, [READER, OTHER],
                 store | notice_block(read({"reader": spec_entry("held", runner=other_code)}))),
                ("handover defers newer format despite held notice", {"runner": ["a"]}, [A | {"format": 2}],
                 {"level": 2} | notice_block(read({"a": {"state": "held"}}), level=1, landedLevel=2, handsOver=True)),
                ("deferred notice proves runner read newer format", {"runner": ["a"]}, [A | {"format": 2}],
                 {"level": 1} | notice_block(read({"a": {"state": "deferred"}}), level=1, landedLevel=1, handsOver=False)),
                ("invalid notice removes dependency from early collection", {}, [A, B],
                 finished_a | notice_block(read({"b": {"state": "invalid"}}))),
                ("unavailable notice surfaces unread", {"runner": ["other", "reader"], "unread": ["runner-notices"]}, [READER, OTHER],
                 store | notice_block({"status": "unavailable", "expectedPid": 100, "error": "RuntimeError"})),
                ("malformed notices block surfaces unread", {"runner": ["other", "reader"], "unread": ["runner-notices"]}, [READER, OTHER],
                 store | {"notices": "bad"}),
                ("read without jobs dict surfaces unread", {"runner": ["other", "reader"], "unread": ["runner-notices"]}, [READER, OTHER],
                 store | notice_block({"status": "read", "expectedPid": 100, "pid": 100})),
        ):
            with self.subTest(label):
                look = dark_jobs.keeper_saw({"look": KEEPS | facts})
                self.assertEqual(dark_jobs.due(look, dark_jobs.nearby(look), files(jobs)), expected)
                self.assertEqual(dark_jobs.due(look, **dark_jobs.relevant(look, dark_jobs.nearby(look), files(jobs))), expected)


class RunnerNoticeObservations(unittest.TestCase):
    """End-to-end invariant checks across real lifecycle_view, queue_keeping and dark_jobs."""

    class _Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 24, 21, 37, 9, tzinfo=timezone.utc)

    def _run_view(self, root, *, jobs, pid, elsewhere=None, code_digest="e" * 64, reads=None, recorded=None, admitted=None):
        config = {"runner": {"state_dir": root, "machine_name": "fixture",
                             "readiness_dir": str(root / "readiness"), "fetch_allow": []}}
        store = mock.Mock()
        store.router.wait_reason.return_value = None
        store.check.return_value = {"state": "satisfied", "why": "fixture"}
        reads = reads or {"level": 13, "landedLevel": 13, "handsOver": False, "code": {"digest": code_digest}}
        fixtures = dict(
            collected_index={}, recorded_on_heads=recorded or {}, queued_jobs=[(j, j["id"], "rev") for j in jobs],
            runner_pid=pid, workspace_elsewhere=elsewhere, runner_record={},
            format_read=reads, drain_mark=None, permits_now=None, load_priorities={},
            originals=None, repo_store=None, validate=[], project_problems=[], plan=None,
            format_needed=(1, []), disk_view={}, job_format={"level": 13}, code_digest=code_digest,
            request_operation=None, sources_not_allowed=[])
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(pipeline, "ROOT", root))
            stack.enter_context(mock.patch.object(queue_keeping, "datetime", self._Frozen))
            for name, value in fixtures.items():
                stack.enter_context(mock.patch.object(pipeline, name, return_value=value))
            for obj, name, value in ((pipeline.storage.Router, "from_runner", None),
                                     (pipeline.readiness, "Store", store),
                                     (pipeline.layout, "jobs", [])):
                stack.enter_context(mock.patch.object(obj, name, return_value=value))
            status = pipeline.lifecycle_view(config, ["fixture"])
            evidence = {}
            plans = queue_keeping.proposals(root, status, automatic=True, looked=evidence)
            actual = {p["action"]: p.get("keys") or p["jobs"] for p in plans}
            saved = queue_keeping._look(status, True, evidence)
        look = dark_jobs.keeper_saw({"look": saved})
        shadow = dark_jobs.due(look, {**dark_jobs.nearby(look), **(admitted or {})}, files(jobs))
        return status, actual, saved, shadow

    def _claimed(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.object(os, "fsync"))
        runner = pipeline.Runner({"runner": {"state_dir": root}}, "none")
        self.assertTrue(runner.claim("a"))
        first = pipeline.attempts.begin(root, "a", "rev", "fixture")
        return root, runner, first, A | {"submitted": {"run": "single-fixture"}}

    # guards: esc-9f726b454c5541f1a2185a20a5ebab44
    def test_a_new_process_with_the_old_number_does_not_own_the_claim(self):
        root, runner, first, job = self._claimed()
        path = root / "claims/a"
        # This process exists, but it could not have made the earlier claim.
        then = "2001-01-01T00:00:00+00:00"
        owner = json.loads(path.read_text())
        view, plans, _, _ = self._run_view(root, jobs=[job], pid=None)
        self.assertEqual((view["jobs"][0]["state"], plans), ("running", {}))
        runner.clear_stale_claims()
        self.assertTrue(path.is_file())
        owner.pop("processIdentity", None)
        path.write_text(json.dumps(dict(owner, at=then)))
        first.record.pop("processIdentity", None)
        first.save(startedAt=then)
        view, plans, _, _ = self._run_view(root, jobs=[job], pid=None)
        row, = view["jobs"]
        self.assertEqual((row["state"], plans), ("queued", {"runner": ["a"]}))
        self.assertEqual(row["attempts"][0]["state"], "interrupted")
        with contextlib.redirect_stdout(None):
            runner.clear_stale_claims()
        self.assertFalse(path.exists())
        self.assertTrue(runner.claim("a"))
        self.assertFalse(runner.claim("a"))

    def test_unverifiable_claims_stay_with_the_reason_and_are_checked_again(self):
        root, runner, _, job = self._claimed()
        path = root / "claims/a"
        saved = json.loads(path.read_bytes())
        legacy = dict(saved)
        del legacy["processIdentity"]
        for unknown in ({}, dict(legacy, at=None), dict(legacy, at="not a timestamp"),
                        dict(legacy, at="2999-01-01T00:00:00Z"), dict(saved, host="another"),
                        dict(saved, processIdentity={}), *(dict(saved, pid=p) for p in (None, "12", 0, -2, True, 10**30))):
            with self.subTest(fields=list(unknown)):
                path.write_text(json.dumps(unknown))
                runner.clear_stale_claims()
                self.assertEqual(json.loads(path.read_bytes()), unknown)
                view, actions, _, _ = self._run_view(root, jobs=[job], pid=None)
                row, = view["jobs"]
                self.assertEqual((row["state"], actions), ("running", {}))
                self.assertIn("claim retained", row["reason"])
                self.assertIn("claim retained", pipeline.where_running(row["claim"]))
        path.write_text(json.dumps(saved))
        with mock.patch.object(pipeline.claim_owner, "observe", side_effect=PermissionError):
            runner.clear_stale_claims()
            view, _, _, _ = self._run_view(root, jobs=[job], pid=None)
            self.assertIn("cannot read the process start", view["jobs"][0]["why"])
            self.assertTrue(path.exists())
        with (mock.patch.object(pipeline.claim_owner, "observe", return_value=(b"Z", 0)),
              mock.patch.object(runner, "done_ids", return_value=set()),
              mock.patch.object(pipeline, "load_priorities", return_value={}),
              mock.patch.object(pipeline, "queued_jobs", return_value=[(job, "a.json", "rev")]),
              contextlib.redirect_stdout(None)):
            self.assertEqual([j["id"] for j, _, _ in runner.pending(["rev"], wanted={"a"})], ["a"])
        self.assertFalse(path.exists())

    def test_new_claims_distinguish_both_the_boot_and_the_start_tick(self):
        root, runner, _, job = self._claimed()
        path = root / "claims/a"
        original = json.loads(path.read_bytes())
        identity = original["processIdentity"]
        changed = [dict(identity, startTicks=identity["startTicks"] + 1),
                   dict(identity, boot="00000000-0000-4000-8000-000000000000")]
        for stamp in changed:
            path.write_text(json.dumps(dict(original, processIdentity=stamp)))
            view, actions, _, _ = self._run_view(root, jobs=[job], pid=None)
            self.assertEqual((view["jobs"][0]["state"], actions), ("queued", {"runner": ["a"]}))
            with contextlib.redirect_stdout(None):
                runner.clear_stale_claims()
            self.assertFalse(path.exists())
        # Same second as the start is ambiguous in the old format.
        with (mock.patch.object(pipeline.claim_owner.time, "time", return_value=1000),
              mock.patch.object(pipeline.claim_owner.time, "clock_gettime", return_value=30)):
            self.assertIsNone(pipeline.claim_owner.legacy(0, "1970-01-01T00:16:10Z").alive)

    def test_unknown_staging_is_neither_idle_nor_a_reason_to_repeat_the_job(self):
        from types import SimpleNamespace
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        owner = str(root / "absent")
        elsewhere = {"pid": None, "root": owner, "running": [], "finished": {},
                     "unreadable": {"jobs": {"a": owner}, "workspaces": []}}
        view, actions, saved, replayed = self._run_view(root, jobs=[A, OTHER], pid=None, elsewhere=elsewhere)
        self.assertEqual(actions, {"runner": ["other"]})
        self.assertEqual(actions, replayed)
        self.assertIsNone(view["idle"])
        self.assertIn(owner, view["snapshot"]["views"]["staging"])
        row, = pipeline.collection_states(view, ["a"])
        self.assertEqual(row["state"], "held")
        self.assertIn(owner, row["why"])
        self.assertEqual(saved["stagingHolds"], ["a"])
        self.assertNotIn(owner, json.dumps(saved))
        observed = dark_jobs.seen(LOOK | {"jobs": {}, "stagingHolds": ["a"]})
        self.assertEqual(dark_jobs.settled(observed, {}), {"a"})
        with (mock.patch.object(pipeline, "load_config", return_value={"runner": {"state_dir": root}}),
              mock.patch.object(pipeline, "workspace_elsewhere", return_value=elsewhere),
              contextlib.redirect_stdout(io.StringIO()) as output):
            self.assertEqual(pipeline.cmd_wait(SimpleNamespace(batch=None, json=True, timeout=0)), 4)
        said = json.loads(output.getvalue())
        self.assertEqual((said["outcome"], said["stagingUnreadable"]["jobs"]["a"]), ("unknown", owner))
        view, _, _, _ = self._run_view(root, jobs=[], pid=None, elsewhere=elsewhere, recorded={"a": "f"*40})
        self.assertTrue(view["idle"])

    def _stage_replacement(self, runner, first):
        root = runner.state
        with contextlib.redirect_stdout(None):
            runner.clear_stale_claims()
        self.assertFalse((root / "claims/a").exists())
        self.assertTrue(runner.claim("a"))
        second = pipeline.attempts.begin(root, "a", "rev", "fixture").finished("passed")
        self.assertEqual((second.number, second.record["previous"]), (2, first.id))
        staged = root / "results/a"
        (staged / "outputs").mkdir(parents=True)
        (staged / "outputs/answer").write_bytes(b"answer")
        (staged / "result.json").write_text(json.dumps(dict(
            id="a", sourceCommit="rev", status="passed", summary="fixture", attention=["review output"],
            outputs=[{"path": "answer", "change": "added"}], finishedAt="2026-12-24T01:00:00+00:00",
            attempt={"id": second.id, "number": 2, "previous": [first.id]})))
        return second

    def test_only_a_lost_local_claim_needs_one_replacement_and_a_result_wins(self):
        root, runner, first, job = self._claimed()
        claim = root / "claims/a"
        owner = json.loads(claim.read_text())
        dead = 2**31 - 1
        local = socket.gethostname()
        start = self.enterContext(mock.patch.object(queue_keeping, "detached", return_value=os.getpid()))
        self.enterContext(mock.patch.object(queue_keeping.managed_recording, "keeper_env", return_value={}))
        self.enterContext(mock.patch.object(queue_keeping, "nudge", side_effect=AssertionError("duplicate nudge")))

        def observe(state, expected, pid=None):
            view, actions, _, replayed = self._run_view(root, jobs=[job], pid=pid)
            row, = view["jobs"]
            self.assertEqual((row["state"], view["idle"]), (state, False))
            self.assertEqual((actions, replayed), (expected, expected))
            return view

        for host, pid in ((local, os.getpid()), ("other-host", dead)):
            claim.write_text(json.dumps(dict(owner, host=host, pid=pid)))
            self.assertIsNone(queue_keeping.ensure_runner(root, observe("running", {})))
            runner.clear_stale_claims()
            self.assertTrue(claim.exists())
        start.assert_not_called()

        claim.write_text(json.dumps(dict(owner, host=local, pid=dead)))
        first.save(pid=dead)
        observe("running", {}, pid=42)  # A local runner already has responsibility for cleanup.
        lost = observe("queued", {"runner": ["a"]})
        self.assertIn("runner that is gone", lost["jobs"][0]["why"])
        self.assertEqual([a["state"] for a in lost["jobs"][0]["attempts"]], ["interrupted"])
        queue_keeping._write_watch_runner(root, {"pid": os.getpid(), "started": "2001-01-01T00:00:00+00:00"})
        replacement = queue_keeping.ensure_runner(root, lost)
        self.assertEqual((replacement["jobs"], replacement["owners"]), (["a"], {"a": "fixture"}))
        self.assertIsNone(queue_keeping.ensure_runner(root, lost))
        start.assert_called_once()
        second = self._stage_replacement(runner, first)
        # The worker staged the receipt but died before releasing its claim.
        claim.write_text(json.dumps(dict(json.loads(claim.read_text()), pid=dead)))
        self.assertEqual(queue_keeping.runnable_jobs(lost), [])
        finished = observe("finished", {"collect": ["a"]})
        self.assertEqual([a["state"] for a in finished["jobs"][0]["attempts"]], ["interrupted", "finished"])
        self.assertEqual(finished["jobs"][0]["result"]["attempt"]["id"], second.id)
        self.assertIsNone(queue_keeping.ensure_runner(root, finished))
        start.assert_called_once()

    def test_one_result_through_interrupted_collection_and_admission(self):
        from types import SimpleNamespace
        root, worker, first, job = self._claimed()
        claim = root / "claims/a"
        first.save(pid=2**31 - 1)
        claim.write_text(json.dumps(dict(json.loads(claim.read_text()), pid=first.record["pid"])))
        second = self._stage_replacement(worker, first)
        worker.release("a")
        staged = root / "results/a"
        admitted = {}
        runner = dict(state_dir=root, disk_mode="off", keep_workdirs="always")
        args = SimpleNamespace(ids=["a"], json=True)

        def collect():
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(pipeline.collect_locked(args, {"runner": runner}, []), 0)
            return json.loads(out.getvalue())

        def observe(owed):
            view, actual, _, replayed = self._run_view(root, jobs=[job], pid=None, admitted={} if owed else {"a": "passed"})
            self.assertEqual(view["collectedNotCommitted"], ["a"] if owed else [])
            row, = view["jobs"]
            self.assertEqual((row["state"], row["result"]["attempt"]["id"]), ("collected", second.id))
            self.assertEqual([a["state"] for a in row["attempts"]], ["interrupted", "finished"])
            self.assertEqual(actual, {"collect": ["a"]} if owed else {})
            self.assertEqual(replayed, actual)
            plans = queue_keeping.proposals(root, view)
            self.assertEqual([p["owners"] for p in plans], [["fixture"]] if owed else [])

        # Keep the real writer-line byte comparison. No Git writes, subprocess hooks or job steps.
        with (mock.patch.dict(os.environ, ITL_EVENT_CLI=""), mock.patch.object(pipeline, "ROOT", root),
              mock.patch.object(pipeline, "git", return_value=SimpleNamespace(returncode=0, stdout="line")),
              mock.patch.object(pipeline, "show_many", lambda rev, paths: {p: admitted.get(p) for p in paths}),
              mock.patch.object(pipeline, "originals", return_value=None), mock.patch.object(pipeline, "show", return_value=None),
              mock.patch.object(pipeline, "write_index"), mock.patch.object(pipeline.held_back, "generated", return_value=[]),
              mock.patch.object(pipeline.held_back, "jobs", return_value=[]),
              mock.patch.object(pipeline, "regenerate", side_effect=[InterruptedError, [], []]) as hooks):
            with self.assertRaises(InterruptedError):
                collect()
            self.assertFalse(staged.exists())
            receipt = pipeline.layout.find_result(root, "a") / "result.json"
            name, original = receipt.relative_to(root).as_posix(), receipt.read_bytes()
            for _ in range(2):
                observe(True)
                retry = collect()
                self.assertEqual(retry["collected"], [])
                pending, = retry["uncommitted"]
                self.assertEqual((pending["id"], pending["applied"], pending["attention"]), ("a", ["answer"], ["review output"]))
                self.assertEqual(retry["commit"]["summary"], "Job results · 1 passed")
                self.assertEqual(receipt.read_bytes(), original)
            admitted[name] = b"another attempt"
            observe(True)
            admitted[name] = original
            observe(False)
            settled = collect()
            self.assertEqual((settled["collected"], settled["uncommitted"], settled["commit"]), ([], [], None))
            self.assertEqual([call.args[1] for call in hooks.call_args_list], [["answer"]] * 3)
            self.assertFalse((root / pipeline.NOT_COMMITTED).exists())
            self.assertEqual((root / "answer").read_bytes(), b"answer")
            self.assertEqual(list(pipeline.layout.results(root)), ["a"])

    def test_keeper_saves_the_source_of_a_result_outside_the_queue(self):
        from factory.services import dark_queue
        head = "c" * 40
        with tempfile.TemporaryDirectory() as td:
            _, actual, saved, before = self._run_view(Path(td), jobs=[READER, OTHER], pid=None,
                                                       recorded={"reader": head, "unrelated": head})
        # The real view saw a receipt, so it never asked the build store.
        self.assertEqual(actual, {"runner": ["other"]})
        self.assertNotIn("reader", saved["builds"])
        self.assertEqual(before, actual | {"unread": ["reader"]})
        self.assertEqual(saved["otherResults"], {"reader": head})
        look = dark_jobs.keeper_saw({"look": saved})
        with mock.patch.object(dark_jobs, "results", return_value={}), \
                mock.patch.object(dark_jobs, "read", return_value=files([READER, OTHER])), \
                mock.patch.object(pipeline, "recorded_on_heads", side_effect=AssertionError("live heads")), \
                mock.patch.object(pipeline, "show", return_value=b'{"id":"reader","status":"failed"}') as show:
            given = dark_queue.asked("keeper", look, [], {})
        show.assert_called_once_with(head, "verification/results/reader/result.json")
        self.assertEqual(dark_jobs.due(**given), actual)

    def test_recorded_inputs_distinguish_every_runner_notice_decision_local_and_away(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "results/maker").mkdir(parents=True)
            (root / "results/maker/result.json").write_text(json.dumps({
                "id": "maker", "status": "passed", "finishedAt": "2026-12-24T21:35:00+00:00"
            }))
            away_root = root / "other-workspace"
            away_state = away_root / "verification/.state"
            away_state.mkdir(parents=True)
            jobs = [dict(j, schema=pipeline.JOB_SCHEMA_V2, purpose="resolve" if j["id"] == "maker" else "build")
                    for j in (MAKER, READER, {"id": "other"})]
            reader_job = next(j for j in jobs if j["id"] == "reader")
            code_digest = "e" * 64
            valid_spec = admission_history.decision(reader_job, "rev", code_digest, "held", "private why text")
            bad_spec = {**valid_spec, "spec": "0" * 64}
            bad_code = {**valid_spec, "runner": "f" * 64}
            local_pid, away_pid = os.getpid(), os.getpid() + 77

            def write_notice(path, payload):
                if path.is_dir():
                    path.rmdir()
                else:
                    path.unlink(missing_ok=True)
                if payload == "DIR":
                    path.mkdir()
                elif payload == "CORRUPT":
                    path.write_text("{not json")
                elif payload is not None:
                    path.write_text(json.dumps(payload))

            seen = []
            cases = [
                ("no-runner", None, None, None, None),
                ("local-absent", local_pid, None, None, None),
                ("local-empty", local_pid, None, {"pid": local_pid, "jobs": {}}, None),
                ("local-waiting", local_pid, None, {"pid": local_pid, "jobs": {"reader": {"state": "waiting", "why": "secret-reason"}}}, None),
                ("local-held", local_pid, None, {"pid": local_pid, "jobs": {"reader": {"state": "held", "why": "secret-reason"}}}, None),
                ("local-invalid", local_pid, None, {"pid": local_pid, "jobs": {"reader": {"state": "invalid", "why": "secret-reason"}}}, None),
                ("local-deferred", local_pid, None, {"pid": local_pid, "jobs": {"reader": {"state": "deferred", "why": "secret-reason"}}}, None),
                ("local-other-pid", local_pid, None, {"pid": local_pid + 1, "jobs": {"reader": {"state": "waiting", "why": "secret-reason"}}}, None),
                ("local-corrupt", local_pid, None, "CORRUPT", None),
                ("local-unreadable-dir", local_pid, None, "DIR", None),
                ("local-valid-spec", local_pid, None, {"pid": local_pid, "jobs": {"reader": valid_spec}}, None),
                ("local-stale-spec", local_pid, None, {"pid": local_pid, "jobs": {"reader": bad_spec}}, None),
                ("local-stale-code", local_pid, None, {"pid": local_pid, "jobs": {"reader": bad_code}}, None),
                ("away-absent", None, {"pid": away_pid, "root": str(away_root), "running": []}, None, None),
                ("away-waiting", None, {"pid": away_pid, "root": str(away_root), "running": []}, None,
                 {"pid": away_pid, "jobs": {"reader": {"state": "waiting", "why": "away-secret"}}}),
                ("away-held-spec", None, {"pid": away_pid, "root": str(away_root), "running": []}, None,
                 {"pid": away_pid, "jobs": {"reader": valid_spec}}),
                ("away-deferred", None, {"pid": away_pid, "root": str(away_root), "running": []}, None,
                 {"pid": away_pid, "jobs": {"reader": {"state": "deferred", "why": "away-secret"}}}),
                ("away-other-pid", None, {"pid": away_pid, "root": str(away_root), "running": []}, None,
                 {"pid": away_pid + 1, "jobs": {"reader": {"state": "waiting", "why": "away-secret"}}}),
                ("away-corrupt", None, {"pid": away_pid, "root": str(away_root), "running": []}, None, "CORRUPT"),
            ]
            for name, pid, elsewhere, local_doc, away_doc in cases:
                with self.subTest(name):
                    write_notice(root / "scheduling.json", local_doc)
                    write_notice(away_state / "scheduling.json", away_doc)
                    _, actual, saved, shadow = self._run_view(root, jobs=jobs, pid=pid, elsewhere=elsewhere, code_digest=code_digest)
                    self.assertEqual(shadow, actual)
                    raw = json.dumps(saved["notices"], sort_keys=True)
                    self.assertNotIn("secret-reason", raw)
                    self.assertNotIn("away-secret", raw)
                    self.assertNotIn("private why text", raw)
                    self.assertNotIn(str(away_root), raw)
                    seen.append((name, actual, json.dumps(saved, sort_keys=True)))

            # General single-fact distinguishability invariant: whenever two cases yield different
            # real keeper proposals, their recorded inputs must differ.
            for i, (n1, a1, s1) in enumerate(seen):
                for n2, a2, s2 in seen[i + 1:]:
                    if a1 != a2:
                        self.assertNotEqual(s1, s2, f"{n1} and {n2} produced different proposals with identical inputs")

            # Mutating scheduling.json after lifecycle_view must not change what _look captures.
            write_notice(root / "scheduling.json", {"pid": local_pid, "jobs": {"reader": {"state": "waiting", "why": "before"}}})
            status, actual, _, _ = self._run_view(root, jobs=jobs, pid=local_pid, code_digest=code_digest)
            write_notice(root / "scheduling.json", {"pid": local_pid, "jobs": {}})
            saved_after = queue_keeping._look(status, True, {})
            self.assertEqual(saved_after["notices"]["local"]["jobs"]["reader"]["state"], "waiting")
            self.assertEqual(dark_jobs.due(dark_jobs.keeper_saw({"look": saved_after}),
                                           dark_jobs.nearby(dark_jobs.keeper_saw({"look": saved_after})), files(jobs)), actual)

    def test_capture_and_recording_failures_never_interrupt_normal_decisions(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "results/maker").mkdir(parents=True)
            (root / "results/maker/result.json").write_text(json.dumps({
                "id": "maker", "status": "passed", "finishedAt": "2026-12-24T21:35:00+00:00"
            }))
            jobs = [dict(j, schema=pipeline.JOB_SCHEMA_V2, purpose="resolve" if j["id"] == "maker" else "build")
                    for j in (MAKER, READER, {"id": "other"})]
            local_pid = os.getpid()
            (root / "scheduling.json").write_text(json.dumps({
                "pid": local_pid, "jobs": {"reader": {"state": "waiting", "why": "still waiting"}}
            }))
            # 1. Failure (including SystemExit) while summarizing the notice must not change lifecycle_view or keeper proposals.
            for failure in (RuntimeError("capture broke"), SystemExit(1)):
                with self.subTest(failure=type(failure).__name__):
                    with mock.patch.object(pipeline, "_summarize_scheduling_notice", side_effect=failure):
                        status, actual, saved, shadow = self._run_view(root, jobs=jobs, pid=local_pid)
                    self.assertEqual(next(r for r in status["jobs"] if r["id"] == "reader")["state"], "waiting")
                    self.assertEqual(actual, {"collect": ["maker"], "runner": ["other"]})
                    self.assertEqual(saved["notices"]["local"]["status"], "unavailable")
                    self.assertEqual(shadow["unread"], ["runner-notices"])

            # 2. Malformed scheduling.json keeps the original view's AttributeError rather than altering real decisions.
            for malformed in ([], None, {"pid": local_pid, "jobs": []}, {"pid": local_pid, "jobs": None}):
                with self.subTest(malformed=malformed):
                    (root / "scheduling.json").write_text(json.dumps(malformed))
                    with self.assertRaises(AttributeError):
                        self._run_view(root, jobs=jobs, pid=local_pid)

            # 3. Failure while saving a decision row records a gap and never raises to the caller.
            gap_dir = root / "gaps"
            gap_dir.mkdir()
            with mock.patch.object(decided, "save", side_effect=OSError("disk full")), contextlib.redirect_stderr(io.StringIO()):
                with decided.recording(gap_dir, "keeper/act", "runner for the queue"):
                    decided.save(gap_dir, "keeper/act", "runner for the queue", {"look": saved}, {"act": ["other"]})
            recorded_gaps = decided.gaps(gap_dir)
            self.assertEqual(len(recorded_gaps), 1)
            self.assertEqual((recorded_gaps[0]["decision"], recorded_gaps[0]["error"]), ("keeper/act", "OSError"))


if __name__ == "__main__":
    unittest.main()
