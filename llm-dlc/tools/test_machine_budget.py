"""The machine budget agent sessions and verification jobs share (machine_budget.py), on state folders of the test's own."""
import contextlib
import gc
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock
import weakref

from factory.briefs import brief_queue
from factory.briefs import machine_budget as budget


class Limits(unittest.TestCase):
    def host(self):
        """A budget whose state is a folder of the test's own. No runner is asked."""
        host = object.__new__(budget.HostBudget)
        budget._pipeline()
        import assembly_capacity
        host.capacity, host.state, host.root = assembly_capacity, Path(self.enterContext(tempfile.TemporaryDirectory())), Path("/nowhere")
        return host

    def test_only_whole_known_limits_that_leave_room_for_a_session_are_taken(self):
        self.assertEqual(budget.configured(None, {}), budget.LIMITS)
        self.assertEqual(budget.configured({"sessions": 5, "a retired limit": 1}, {"cpus": "12"}), {**budget.LIMITS, "sessions": 5, "cpus": 12})
        for name, value, why in (("generate", 1, "unknown machine limit generate"), ("cpus", "many", "whole number"), ("cpus", None, "whole number"),
                                 ("sessions", 0, "at least 1"), ("downloads", -1, "negative")):
            with self.assertRaisesRegex(ValueError, why):
                budget.configured(None, {name: value})

    def test_a_session_reserves_once_and_waits_while_the_machine_is_full(self):
        host = self.host()
        self.assertEqual((host.limits(), host.reserve("a", "domain")), (None, None), "a host without limits reserves nothing")
        host.configure(budget.configured(None, {"cpus": 3, "memoryFloorGiB": 0}))
        self.assertIsNone(host.reserve("a", "domain"))
        self.assertIsNone(host.reserve("a", "domain"), "asked again for the same run: no second charge")
        request = host.capacity.demand(1, 1)
        with mock.patch.object(host.capacity, "read", return_value={"controllers": {"a": request}}):
            seen = {}
            self.assertIsNone(host.capacity.reserve(host.state, "a", request, seen=seen))
            self.assertNotIn("policy", seen)
            self.assertEqual(host.capacity.reserve(host.state, "a", host.capacity.demand(2, 1)), "controller reservation identity changed")
        self.assertEqual(host.reserve("b", "domain"), "waiting for shared cpus capacity")
        host.release("a")
        self.assertIsNone(host.reserve("b", "domain"))
        self.assertIn("larger", host.capacity.reserve(host.state, "oversize", host.capacity.demand(90, 2)))

        # Another launch can take the last setup slot after the dispatcher counts the running agents.
        host.release("b")
        host.configure(budget.configured(None, {"sessions": 2, "sessionGiB": 1, "memoryFloorGiB": 0, "sessionSpoolGiB": 0}))
        with mock.patch.object(host.capacity, "reason", return_value=None):
            for _ in range(2):
                self.assertIsNone(host.reserve("early", "setup", early=True, leave_for_domain=True))
            self.assertIn("session", host.reserve("later", "setup", early=True, leave_for_domain=True))
            self.assertIsNone(host.reserve("foreground", "domain"))
            self.assertIn("session", host.reserve("later", "setup", early=True))
            # A lower setup limit cannot block foreground work or cancel an existing reservation.
            host.configure(budget.configured(host.limits(), {"sessions": 1}))
            self.assertIsNone(host.reserve("early", "setup", early=True))
            host.release("foreground")
            self.assertIsNone(host.reserve("other", "domain"))

    def test_the_command_shows_the_limits_and_changes_them_with_a_line_in_the_log(self):
        host, commits = self.host(), []
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (root / "llm-dlc/loop-summaries").mkdir(parents=True)

        def machine(*args, status=0):
            with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(brief_queue.main(["machine", *args], root=root), status, err.getvalue())
            return json.loads(out.getvalue()) if status == 0 else err.getvalue()

        with mock.patch.object(brief_queue.machine_budget, "HostBudget", lambda root: host), \
                mock.patch.object(brief_queue.run_common, "enclosing_loop", lambda *a: None), \
                mock.patch.object(brief_queue, "commit", lambda root, paths, title, body: commits.append(title)):
            self.assertEqual(machine(), {"limits": None})
            changed = machine("sessions=2")
            self.assertEqual((changed["limits"]["sessions"], changed["before"], host.limits()["sessions"]), (2, None, 2))
            self.assertIn("unknown machine limit", machine("setups=2", status=1))
            with mock.patch.object(brief_queue.run_common, "nested_run_refusal", return_value="refused: a run's own agent"):
                self.assertIn("a run's own agent", machine("sessions=8", status=1))
                self.assertEqual(machine()["limits"]["sessions"], 2, "a run may read them")
        self.assertEqual((commits, [json.loads(row)["action"] for row in brief_queue.queue_state.journal_lines(root)]),
                         (["Change what sessions and jobs may use"], ["machine"]))


class JobsOfARun(unittest.TestCase):
    def test_the_view_says_which_are_out_which_returned_since_and_which_will_not_start(self):
        ended = budget.stamp_epoch("2026-12-04T10:00:00Z")
        self.assertEqual((budget.stamp_epoch("2026-12-04T10:00:00+00:00"), budget.stamp_epoch("t5")), (ended, None))
        back = lambda *at: [{"finishedAt": f"2026-12-04T{when}:00Z"} for when in at]
        mine = [{"id": "queued", "state": "queued"}, {"id": "resolving", "state": "waiting"}, {"id": "at-work", "state": "running"},
                {"id": "not-collected", "state": "finished"}, {"id": "read-already", "state": "collected", "attempts": back("09:59")},
                {"id": "returned-since", "state": "collected", "attempts": back("09:00", "10:05")},
                {"id": "will-not-start", "state": "blocked"}, {"id": "for-the-landed-runner", "state": "held"},
                {"id": "replaced", "state": "blocked", "supersededBy": "returned-since", "operationalReasons": [{"reason": "job-blocked"}]}]
        said = budget.jobs_of(mine, ended)
        self.assertEqual({k: v["state"] for k, v in said.pop("outstandingWhy").items()},
                         {"queued": "queued", "resolving": "waiting", "at-work": "running", "not-collected": "finished"})
        self.assertEqual(said, {"outstanding": ["queued", "resolving", "at-work", "not-collected"], "returnedSince": ["returned-since"],
                                "stuck": ["will-not-start (blocked)", "for-the-landed-runner (held)"], "all": 9})
        mine[0]["operationalReasons"] = [{"reason": "job-waiting"}]
        self.assertEqual(budget.jobs_of(mine, None)["observations"], [{"reason": "job-waiting"}], "a replaced job says nothing")

    def test_outstanding_work_names_the_job_the_receipt_and_what_needs_only_a_collect(self):
        # The queue's own words for a job whose readiness is missing and for a result nobody collected.
        missing = "readiness 8fe8ecbad701 has no receipt here yet, and no job in the queue resolves it: `python3 jobs/pipeline.py resolve` admits one (the watcher does)"
        back = "finished (passed) and not collected: a collect records its result"
        mine = [{"id": "landed-tests", "state": "waiting", "why": missing}, {"id": "pin", "state": "finished", "why": back}]
        both = budget.outstanding_work(budget.jobs_of(mine, None))
        self.assertTrue(both.startswith("2 outstanding jobs. 1 only to collect (python3 jobs/pipeline.py collect): pin: finished (passed)"), both)
        self.assertIn("1 not finished: landed-tests: readiness 8fe8ecbad701 has no receipt here yet", both)
        self.assertNotIn("not finished", budget.outstanding_work(budget.jobs_of(mine[1:], None)))
        self.assertNotIn("to collect", budget.outstanding_work(budget.jobs_of(mine[:1], None)))
        # A long list stays short, and a job without a reason is still named.
        many = budget.outstanding_work(budget.jobs_of([{"id": f"job-{n}", "state": "queued"} for n in range(5)], None))
        self.assertEqual(many, "5 outstanding jobs. 5 not finished: job-0: queued; job-1: queued; job-2: queued; and 2 more")
        self.assertEqual(budget.outstanding_work({"outstanding": ["job"]}), "1 outstanding job. 1 not finished: job: outstanding")

    def test_previews_preserve_group_order_duplicates_and_the_original_slices(self):
        jobs = {"outstanding": ["z", "b", "a", "b", "m", "z"],
                "outstandingWhy": {"z": {"why": " one\n\ttwo  "}, "b": {"state": "finished", "why": "ok"},
                                   "a": {"state": "finished"}}}
        before = json.dumps(jobs)
        full = ("b: ok; a: finished; b: ok", "z: one two; m: outstanding; z: one two")
        for limit, (done, rest) in (
            (0, ("; and 3 more", "; and 3 more")),
            (1, ("b: ok; and 2 more", "z: one two; and 2 more")),
            (3, full), (8, full),
            (-1, ("b: ok; a: finished; and 4 more", "z: one two; m: outstanding; and 4 more")),
        ):
            with self.subTest(limit=limit):
                self.assertEqual(budget.outstanding_work(jobs, limit),
                                 f"6 outstanding jobs. 3 only to collect (python3 jobs/pipeline.py collect): {done}. "
                                 f"3 not finished: {rest}")
                self.assertEqual(json.dumps(jobs), before)

    def test_empty_backlogs_and_the_reason_length_boundary(self):
        self.assertEqual(budget.outstanding_work({"outstanding": []}), "0 outstanding job")
        jobs = {"outstanding": ["a", "b"], "outstandingWhy": {
            "a": {"state": "finished", "why": "a" * 120}, "b": {"state": "finished", "why": "β" * 121}}}
        self.assertEqual(budget.outstanding_work(jobs),
                         "2 outstanding jobs. 2 only to collect (python3 jobs/pipeline.py collect): "
                         f"a: {'a' * 120}; b: {'β' * 117}...")

    def test_a_mixed_backlog_is_read_once_without_searching_the_finished_ids(self):
        class JobID(str):
            comparisons = 0
            __hash__ = str.__hash__

            def __eq__(self, other):
                JobID.comparisons += 1
                return str.__eq__(self, other)

        class Backlog(list):
            visits = 0

            def __iter__(self):
                for ident in super().__iter__():
                    self.visits += 1
                    yield ident

        for n in (1000, 2000):
            ids = [JobID(str(i)) for i in range(n)]
            reasons = {ident: {"state": "queued" if i % 2 else "finished"} for i, ident in enumerate(ids)}
            backlog = Backlog(ids)
            JobID.comparisons = 0
            text = budget.outstanding_work({"outstanding": backlog, "outstandingWhy": reasons})
            self.assertEqual(backlog.visits, n)
            self.assertLessEqual(JobID.comparisons, n)
            half = n // 2
            self.assertEqual(text,
                             f"{n} outstanding jobs. {half} only to collect (python3 jobs/pipeline.py collect): "
                             f"0: finished; 2: finished; 4: finished; and {half - 3} more. "
                             f"{half} not finished: 1: queued; 3: queued; 5: queued; and {half - 3} more")

    def test_default_preview_releases_hidden_ids_as_it_counts(self):
        class JobID(str):
            pass

        class Backlog(list):
            def __iter__(self):
                live = weakref.WeakSet()
                for key in super().__iter__():
                    ident = JobID(key)  # Only the formatter can keep this copy after the next yield.
                    live.add(ident)
                    yield ident
                gc.collect()
                self.retained = len(live)

        keys = [str(i) for i in range(200)]
        reasons = {key: {"state": "queued" if i % 2 else "finished"} for i, key in enumerate(keys)}
        ids = Backlog(keys)
        budget.outstanding_work({"outstanding": ids, "outstandingWhy": reasons})
        self.assertLessEqual(ids.retained, 7)  # Three per group plus the current ID.


if __name__ == "__main__":
    unittest.main()
