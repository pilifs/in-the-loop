"""What itl says about the job queue, from one pass of the runner and one made-up fact at a time. The runner's own tests check the same
code against every pass of a real runner (verification/test_pipeline.py, `decide_again`)."""
from pathlib import Path
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "jobs")]
import pipeline  # noqa: E402
from factory.services import dark_jobs  # noqa: E402

KEY = "k" * 64
ROOM = {"plan": {"cpus": 1, "cannotRun": []}, "memory": 1, "request": {}, "probes": [{}]}
LOOK = {"revs": ["rev"], "ids": None, "minPriority": None, "rehearsal": None, "permits": None, "drain": None, "handover": None, "watch": True,
        "settings": {"workers": 9, "cpus": 9, "memory": 9, "memory_floor": 0, "fetch_slots": 2, "disk_mode": "off"}, "level": 1, "running": [],
        "began": "2026-12-24T02:00:05.500+00:00", "since": "2026-12-24T02:00:05.200+00:00", "ended": [], "broken": [], "stagedAway": {}}
A, B = {"id": "a"}, {"id": "b", "needs": [{"job": "a"}]}
AGAIN, OTHER = {"id": "again", "supersedes": "a"}, {"id": "other", "priority": 5}
READER, MAKER = {"id": "reader", "needs": [{"readiness": KEY}]}, {"id": "maker", "labels": {"readiness": [KEY]}}
REHEARSAL = {"id": "rehearsal", "schema": pipeline.JOB_SCHEMA_V2, "workload": "release_rehearsal"}


def asked(jobs, statuses=None, kept=None, heard=(), looked=True, **facts) -> str:
    """itl's answer in a few words, for made-up JOBS that all have room."""
    read = {job["id"]: ROOM | ({"builds": [[KEY, *one] for one in heard]} if job is READER and heard else {}) for job in jobs if looked}
    with mock.patch.multiple(pipeline, queued_jobs=lambda revs, waiting: [(job, job["id"] + ".json", "rev") for job in jobs],
                             load_priorities=lambda rev: {}, validate=lambda *_: [], project_problems=lambda *_: []):
        said = dark_jobs.answer({**LOOK, "jobs": read, **facts}, statuses or {}, kept or {})
    return ", ".join([*(f"{job} starts" for job in said["started"]), *(f"{job} {state}" for job, state in said["jobs"].items()),
                      *(f"{job} left" for job in said["left"])])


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
            # A job that a later one replaced is closed once that one has passed. If it passed in another workspace, nobody here can use its files.
            ("b starts", [A, B, AGAIN], {"statuses": {"again": "passed"}}),
            ("b waiting", [A, B, AGAIN], {"stagedAway": {"again": "passed"}}),
            ("a starts, b waiting", [A, B, AGAIN], {"stagedAway": {"again": "failed"}}))

    def test_what_the_runner_was_told(self):
        self.check(
            ("a starts, b left, other left", [A, B, OTHER], {"ids": ["a"]}),
            ("a starts, again left, b left", [A, B, AGAIN], {"ids": ["a"]}),
            ("a starts", [A, AGAIN], {"ids": ["a"], "statuses": {"again": "passed"}}),    # by name, also if it's closed
            ("other starts, a left, b left", [A, B, OTHER], {"minPriority": 1}),
            ("a starts, rehearsal left", [A, REHEARSAL], {}),
            ("rehearsal starts, a left", [A, REHEARSAL], {"rehearsal": "rehearsal"}),
            ("a held", [A | {"format": 99}], {}),
            ("a deferred", [A], {"drain": {"at": "now"}}),
            ("a deferred", [A], {"running": [["x", 9, 1]]}))

    def test_a_build_answers_only_the_question_that_was_asked(self):
        ready, withheld, none = ["receipt", "satisfied"], ["receipt", "failed"], ["local", None]
        self.check(
            ("reader starts", [READER], {"heard": [ready]}),
            ("reader blocked", [READER], {"heard": [withheld]}),
            ("reader waiting", [READER], {"heard": [["drive", "waiting"]]}),
            ("maker starts, reader waiting", [MAKER, READER], {"heard": [none]}),
            ("maker starts, reader starts", [MAKER, READER], {"heard": [["local", "satisfied"]]}),
            ("reader blocked", [MAKER, READER], {"heard": [["receipt", "waiting"]], "statuses": {"maker": "failed"}}),
            ("reader unread", [READER], {}),
            ("reader unread", [MAKER, READER], {"heard": [none], "statuses": {"maker": "passed"}}),
            ("maker starts, reader unread", [MAKER, READER], {"heard": [ready]}))

    def test_a_job_that_the_pass_did_not_look_at(self):
        nothing, reads = {"looked": False}, lambda **facts: {"kept": {"a": facts, "reader": facts}}
        self.check(
            ("a unread", [A], nothing),
            ("a unread", [A], nothing | reads(plan=ROOM["plan"])),
            ("a unschedulable", [A], nothing | reads(plan={"cannotRun": ["too big"]})),
            ("reader blocked", [READER], nothing | reads(builds=[[KEY, "receipt", "failed"]])))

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

    def test_a_job_that_only_one_side_has_is_a_difference(self):
        ours = {"started": ["a"], "jobs": {"b": "blocked"}, "order": ["a"], "left": []}
        theirs = ours | {"jobs": {}, "aside": {"b": "blocked"}}
        self.assertEqual(dark_jobs.differences(ours, theirs), [])
        self.assertEqual(dark_jobs.differences(ours, theirs | {"aside": {}}), ["b: blocked here, None there"])
        self.assertEqual(dark_jobs.differences(ours | {"jobs": {}}, theirs), ["b: None here, blocked there"])
        self.assertEqual(dark_jobs.differences(ours | {"started": []}, theirs), ["started: [] here, ['a'] there"])
        self.assertEqual(dark_jobs.differences(ours | {"order": ["c", "a"]}, theirs), ["order: ['c', 'a'] here, ['a'] there"])


if __name__ == "__main__":
    unittest.main()
