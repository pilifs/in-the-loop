"""One physical plan attempt per operation, with an in-memory ITL history."""

from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
import os
import unittest
from unittest.mock import patch

from test_project_plan import Checkout, PAIR, URL, plan, sha
from test_factory_events import History
import claim_events
import evidence_projection
import client_events
import factory_events
import factory_launch
import project_evidence
import project_plan


REVISION = dict(phase="domain", run="one", what="private edit", why="private explanation")
ARGS = ["revise", URL, "--phase", "domain", "--run", "one", "--what", "private edit", "--why", "private explanation"]
RENAME = ["--rename-task", "caller-runtime=landed-tests"]


class PlanAttempts(Checkout):
    def setUp(self):
        super().setUp()
        self.comparison = self.directory / "comparison.json"
        project_evidence.write(self.comparison, dict(PAIR, submittedAt="2026-12-10T00:00:00Z"))
        self.history = History(self.root)
        self.history.executable = "/unused"
        group = factory_events.Group(self.history)
        self.context = group.add(client_events.SOURCE, "turn", "ContextSelected",
                                 dict(invocation="step", session="same", attempt="turn"), "step")
        group.flush()
        self.enterContext(patch.dict(os.environ, ITL_EVENT_ATTEMPTS="1", ITL_EVENT_CLI="/unused",
                                     ITL_EVENT_START="start", ITL_EVENT_INVOCATION="step", ITL_EVENT_INPUT=self.context))
        self.enterContext(patch.object(factory_launch, "destination", return_value=self.history))
        self.enterContext(patch.object(claim_events, "Events", return_value=self.history))
        self.guarded = self.enterContext(patch.object(factory_launch.Events, "launched", return_value=(self.history, "step")))
        self.err = self.enterContext(redirect_stderr(StringIO()))
        self.enterContext(redirect_stdout(StringIO()))

    def operations(self):
        return [r for r in self.history.rows.values() if r["source"] == "plan-attempts"]

    def results(self):
        return [r["data"] for r in self.operations() if r["kind"] == "PlanOperationFinished"]

    def test_repeated_checks_share_only_the_semantic_action(self):
        for _ in range(2):
            self.assertEqual(project_plan.main(["check", URL], self.root), 0)
        self.assertEqual(self.err.getvalue(), "")
        first, end, second, final = self.operations()
        self.assertNotEqual(first["id"], second["id"])
        for start, finish in [(first, end), (second, final)]:
            key = start["key"]
            self.assertEqual(start["kind"], "PlanOperationAttempted")
            self.assertEqual(start["data"], dict(attempt=key, operation="check"))
            self.assertEqual(start["inputs"], ["step", self.context])
            self.assertEqual(finish["key"], key + "/result")
            self.assertEqual(finish["inputs"], [start["id"], "step", self.context])
            self.assertEqual(finish["data"], dict(start["data"], outcome="checked", exit=0,
                             caseSha256=sha(self.directory.relative_to(self.root).as_posix().encode()),
                             planSha256=sha((self.directory / "plan.json").read_bytes())))
        self.assertEqual(self.guarded.call_count, 6)
        action, = claim_events.claims(self.history.rows.values())[0]["actions"]
        self.assertEqual(action["kind"], "PlanChecked")
        rows = list(self.history.rows.values())
        _, projected = evidence_projection.project({"w": rows}, {}, lambda *_: None)
        plans = projected["plans"]
        self.assertEqual((plans["observedCalls"], plans["facts"], plans["knownCalls"]), (2, 1, 0))
        self.assertIsNone(plans["totalCalls"])
        self.assertEqual([item["outcome"] for item in plans["operations"]], ["checked", "checked"])
        prior = dict(first, _prior=True)
        late = evidence_projection.plan_operations([prior, end, second], {self.context}, self.fail)
        self.assertTrue(late[0]["prior"])
        self.assertEqual(late[1]["outcome"], "unconfirmed")
        self.assertFalse(evidence_projection.plan_operations([prior, end, second], {"other"}, self.fail))
        gaps = []
        forged = dict(end, data=dict(end["data"], exit=False))
        mixed = dict(final, inputs=end["inputs"])
        actions = evidence_projection.plan_operations([first, second, forged, mixed], None, gaps.append)
        self.assertEqual([r["outcome"] for r in actions], ["unconfirmed", "unconfirmed"])
        self.assertEqual(gaps, [forged, mixed])
        scoped_gaps = []
        dropped = dict(end, inputs=[first["id"]])
        extra = dict(end, data=dict(end["data"], revision=1))
        duplicate = dict(end, data=dict(end["data"], outcome="blocked"))
        rechecked = evidence_projection.plan_operations([first, dropped, end, duplicate, extra],
                                                        {self.context}, scoped_gaps.append)
        self.assertEqual([r["outcome"] for r in rechecked], ["checked"])
        self.assertEqual(scoped_gaps, [dropped, duplicate, extra])
        prior_gaps = []
        self.assertEqual(evidence_projection.plan_operations(
            [prior, dict(end, _prior=True), end], {self.context}, prior_gaps.append), [])
        self.assertEqual(prior_gaps, [end])

    def test_denied_roster_only_marks_the_affected_physical_plan_operation(self):
        from test_evidence_coverage import analyze
        import evidence_coverage
        with (patch.dict(os.environ, ITL_EVENT_ATTEMPT_ROSTER="/unused"),
              patch("observation_roster.plan", side_effect=[PermissionError("private path"), None])):
            for _ in range(2):
                self.assertEqual(project_plan.main(["check", URL], self.root), 0)
        first, second = self.results()
        self.assertEqual(first["rosterError"], "denied")
        self.assertNotIn("rosterError", second)
        self.assertNotIn("private path", self.err.getvalue() + json.dumps(self.operations()))
        report = analyze({"w": list(self.history.rows.values())})
        self.assertEqual(report["plans"]["facts"], 1)
        self.assertEqual([r["outcome"] for r in report["plans"]["operations"]], ["checked", "checked"])
        self.assertIn("1 plan denied", " ".join(evidence_coverage.summary(report)))
        self.assertEqual(report["reasons"]["denied"], 1)
        start, end = self.operations()[:2]
        for bad_data in (dict(end["data"], outcome="rejected", exit=2),
                         {k: v for k, v in end["data"].items() if k != "planSha256"}):
            gaps = []
            forged = dict(end, data=bad_data)
            self.assertEqual([r["outcome"] for r in evidence_projection.plan_operations([start, forged], None, gaps.append)],
                             ["unconfirmed"])
            self.assertEqual(gaps, [forged])

    def test_blocked_zero_exit_and_invalid_plan_have_distinct_results(self):
        document = plan()
        document["claims"].pop()
        self.write_plan(dict(document, blocker="private blocker"))
        self.assertEqual(project_plan.main(["check", URL], self.root), 0)
        self.write_plan(document)
        self.assertEqual(project_plan.main(["check", URL], self.root), 2)
        self.comparison.unlink()
        self.assertEqual(project_plan.main(["check", URL], self.root), 2)
        self.assertEqual([(d["outcome"], d["exit"]) for d in self.results()],
                         [("blocked", 0), ("rejected", 2), ("rejected", 2)])
        self.assertNotIn("private", json.dumps(self.operations()))

    def test_cli_and_direct_revisions_each_emit_once_including_rejections(self):
        self.assertEqual(project_plan.main(ARGS, self.root), 2)
        self.assertEqual(project_plan.main(ARGS + ["--plan", str(self.root / "private")], self.root), 2)
        self.assertEqual(project_plan.main(ARGS + RENAME, self.root), 0)
        record = project_plan.revise(self.root, PAIR, plan(), **REVISION)
        with self.assertRaisesRegex(ValueError, "nothing to revise"):
            project_plan.revise(self.root, PAIR, plan(), **REVISION)
        self.assertEqual(len(self.operations()), 10)
        self.assertEqual([d["outcome"] for d in self.results()], ["rejected", "failed", "applied", "applied", "rejected"])
        self.assertEqual(self.results()[2]["revision"], 1)
        self.assertEqual(self.results()[3]["planSha256"], record["planSha256"])
        self.assertEqual(self.results()[3]["revision"], 2)
        self.assertNotIn("private", json.dumps(self.operations()))
        self.assertNotIn(str(self.root), json.dumps(self.operations()))
        self.assertNotIn(URL, json.dumps(self.operations()))

    def test_no_attempts_without_both_settings_or_on_reads_or_dry_runs(self):
        self.assertEqual(project_plan.main(["show", URL], self.root), 0)
        self.assertEqual(project_plan.main(ARGS + RENAME + ["--dry-run"], self.root), 0)
        project_plan.revise(self.root, PAIR, plan("landed-tests"), dry_run=True, **REVISION)
        self.assertEqual(len(self.history.rows), 1)
        with patch.dict(os.environ, ITL_EVENT_CLI=""):
            self.assertEqual(project_plan.main(["check", URL], self.root), 0)
        with patch.dict(os.environ, ITL_EVENT_ATTEMPTS="0"):
            self.assertEqual(project_plan.main(["check", URL], self.root), 0)
        self.assertFalse(self.operations())
        self.assertIn("PlanChecked", {r["kind"] for r in self.history.rows.values()})

    def test_interruption_and_unstable_plan_leave_no_confirmed_outcome(self):
        with patch("project_plan.registered_questions", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                project_plan.main(["check", URL], self.root)

        def changing(*args):
            self.write_plan(plan("landed-tests"))
            return {"questions": ["changed"]}

        with patch("project_plan.registered_questions", side_effect=changing):
            self.assertEqual(project_plan.main(["check", URL], self.root), 0)
        self.assertEqual([r["kind"] for r in self.operations()], ["PlanOperationAttempted"] * 2)
        self.assertIn("ITL plan outcome gap", self.err.getvalue())

    # guards: esc-906dee17d6b843dd8630123f69583701
    def test_closed_output_after_a_check_is_a_failure_even_with_a_denied_receipt(self):
        from test_evidence_coverage import analyze

        class Closing(StringIO):
            """A terminal when the command starts, gone when it writes its answer."""
            writes = 0

            def isatty(self):
                return True

            def write(self, text):
                self.writes += 1
                self.close()
                return super().write(text)

        # Where colour is allowed, Python 3.14's argparse asks the stream whether it is a terminal, before the check starts.
        for number, colour in enumerate(({"NO_COLOR": "1"}, {"NO_COLOR": "", "TERM": "xterm"}), 1):
            closing = Closing()
            with (self.subTest(colour),
                  patch.dict(os.environ, {"PYTHON_COLORS": "", "FORCE_COLOR": "", "ITL_EVENT_ATTEMPT_ROSTER": "/unused", **colour}),
                  patch("observation_roster.plan", side_effect=PermissionError("private")),
                  redirect_stdout(closing)):
                self.assertEqual(project_plan.main(["check", URL], self.root), 2)
                self.assertEqual((closing.writes, closing.closed), (1, True))
                report = analyze({"w": list(self.history.rows.values())})
                self.assertEqual([r["outcome"] for r in self.results()], ["failed"] * number)
                self.assertEqual((report["plans"]["facts"], report["reasons"]["denied"]), (1, number))  # one plan, checked twice
                self.assertEqual(report["gaps"], [])

    def test_output_failure_keeps_applied_revision_but_reports_command_failure(self):
        from test_evidence_coverage import analyze
        with (patch.dict(os.environ, ITL_EVENT_ATTEMPT_ROSTER="/unused"),
              patch("observation_roster.plan", side_effect=PermissionError("private")),
              patch("sys.stdout.write", side_effect=OSError("private"))):
            self.assertEqual(project_plan.main(ARGS + RENAME, self.root), 2)
        self.assertEqual(project_plan.in_force(self.directory)["revision"], 1)
        self.assertIn("PlanRevisionApplied", {r["kind"] for r in self.history.rows.values()})
        failure, = self.results()
        self.assertEqual((failure["outcome"], failure["exit"], failure["rosterError"]), ("failed", 2, "denied"))
        self.assertNotIn("private", json.dumps(self.operations()))
        report = analyze({"w": list(self.history.rows.values())})
        self.assertEqual(report["gaps"], [])
        self.assertEqual([r["outcome"] for r in report["plans"]["operations"]], ["failed"])
        self.assertEqual(report["reasons"]["denied"], 1)

    def test_unconfirmed_append_does_not_repeat_or_mask_the_operation(self):
        with patch("job_attempt_events.send", side_effect=TimeoutError("private")) as send:
            self.assertEqual(project_plan.main(ARGS + RENAME, self.root), 0)
            send.assert_called_once()
        self.assertEqual(project_plan.in_force(self.directory)["revision"], 1)
        self.assertIn("ITL plan attempt gap", self.err.getvalue())
        self.assertNotIn("private", self.err.getvalue())
        self.assertFalse(self.operations())


if __name__ == "__main__":
    unittest.main()
