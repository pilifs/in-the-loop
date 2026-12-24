"""What itl says about the job queue, from one pass of the runner and one made-up fact at a time. The runner's own tests check the same
code against every pass of a real runner (verification/test_pipeline.py, `decide_again`)."""
import json
from pathlib import Path
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "jobs")]
import pipeline  # noqa: E402
import setup_permits  # noqa: E402
from factory.base.problem import Problem  # noqa: E402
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


if __name__ == "__main__":
    unittest.main()
