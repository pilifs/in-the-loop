"""Exercise the real runner's decision boundaries without starting a worker or reading host settings."""
import json
from pathlib import Path
import unittest
from unittest import mock

from loop_review import runner_case
import pipeline


class RunnerHistory(unittest.TestCase):
    def test_live_samples_detach_and_bad_recordings_have_a_single_refusal_boundary(self):
        policy = pipeline.StepProgress(0, float("inf"), 1)
        self.assertIsNone(policy.stop(1, lambda: (None, 9)))
        before = policy.journal()
        before["samples"][0][2] = 99
        self.assertEqual(policy.stop(2, lambda: (0, 9)), "stalled")
        self.assertEqual(before["samples"], [[1, None, 99]])
        valid = policy.journal()
        self.assertEqual(valid["samples"], [[1, None, 9], [2, 0, 9]])

        def replay(trace):
            return pipeline.timeout_policy.replay(0, float("inf"), 1, trace)

        self.assertEqual(replay(valid), dict(overranTimeout=True, stoppedFor="stalled"))
        one = dict(valid, samples=valid["samples"][:1], lastPoll=1)
        for invalid in (None, [], {}, dict(one, truncated=0), dict(one, lastPoll=True),
                        dict(one, lastPoll=10**500), dict(one, lastPoll=None),
                        {k: v for k, v in one.items() if k != "lastPoll"},
                        *(dict(one, samples=s) for s in (
                            None, 1, [None], ["abc"], [[1]], [[1, False, 0]], [[1, 0, True]],
                            [[1, None, 2**64]], [[1, 2**53 + 1, 0]], [[1, None, 1]] * 513))):
            with self.assertRaises(ValueError):
                replay(invalid)
        for bad in (-1, False, float("nan"), 10**500):
            for limits in ((bad, 3, 1), (0, bad, 1), (0, 3, bad)):
                with self.assertRaises(ValueError):
                    pipeline.timeout_policy.replay(*limits, valid)

    def test_zero_step_override_survives_warning_rendering(self):
        step = dict(index=1, name="clock", timeoutSeconds=0., status="passed", wallSeconds=5,
                    overranTimeout=True, peakMemoryBytes=None, cpuSeconds=None)
        result = dict(steps=[step], status=None, outputs=[], attention=[], limits=dict(timeoutSeconds=900))
        pipeline.Runner.finish_result({}, result, dict(memoryEstimate=1024, durationEstimate=60))
        self.assertIn("past its 0.0s timeout", result["attention"][0])

    def test_cpu_quota_warning_reports_the_counter_and_keeps_both_wordings_informational(self):
        def attention(throttled):
            step = dict(index=1, name="compile", status="passed", wallSeconds=10,
                        cpuThrottledSeconds=throttled, peakMemoryBytes=None, cpuSeconds=None)
            result = dict(steps=[step], status=None, outputs=[], attention=[], limits=dict(cpus=4))
            pipeline.Runner.finish_result({}, result, dict(memoryEstimate=1024, durationEstimate=60))
            return result["attention"]

        for below in (None, 0, 5):
            self.assertEqual(attention(below), [])
        # Cgroup throttling can accumulate across CPUs and exceed elapsed time.
        note, = attention(12)
        self.assertIn("12.0s of throttling", note)
        self.assertIn("10.0s elapsed", note)
        self.assertNotIn("would run faster", note)
        old = "step 1 (compile) was held back 12.0s by its 4-CPU quota in 10.0s: it would run faster with more CPUs (a JVM needs 2)"
        for text in (note, old):
            receipt = dict(id="one", status="passed", attention=[text])
            reason, = pipeline.job_attention.reasons(pipeline.job_attention.from_receipt(receipt))
            self.assertEqual((reason["reason"], reason["level"]), ("resource-estimate", "info"))

    def test_question_case_requires_each_changed_request_even_when_another_reaches_the_same_target(self):
        from loop_review import scope_case

        scope = dict(target=[7], preview=dict(blocked=[7], jobs=2))
        expected = dict(proposal=scope, targets=[dict(id="detector")], changed={
            key: dict(requestSha256=key * 64, questions=[7]) for key in "ab"})
        a, b = [dict(id=key, open=True, candidateRequest=key * 64) for key in "ab"]
        scope_case.check_requests(expected, [a, b])
        with self.assertRaisesRegex(ValueError, "linked to detector"):
            scope_case.check_requests(expected, [a, dict(b, candidateRequest="c" * 64)])
        with self.assertRaisesRegex(ValueError, "outside the reviewed set"):
            scope_case.check_requests(expected, [a, b, dict(a, id="extra")])

    def test_step_rule_only_receives_the_reviewed_inputs(self):
        spec = dict(run="unused", name="unused", timeout="1m30s")
        with mock.patch.object(pipeline.timeout_policy, "step_limit", side_effect=lambda _, args: args):
            self.assertEqual(pipeline.step_timeout(600, spec), {"timeout": 90.0})
            self.assertEqual(pipeline.step_timeout(600, dict(run="unused")), {})
        self.assertEqual(pipeline.step_timeout(600, dict(spec, timeout="0s")), 0)
        self.assertEqual(pipeline.step_timeout(600, dict(spec, timeout=0)), 600)

    def test_reviewed_time_decisions(self):
        case = json.loads((Path(__file__).parent / "loop_review/examples/runner-case.json").read_bytes())
        report, specs = runner_case.replay(case)
        result = report["impact"]
        hint = "Review the full history with python3 llm-dlc/tools/loop.py impact --check"
        kind = case.get("baseSchema", case["schema"])
        if kind == runner_case.COMBINED:
            hint = "Recheck the selected combined review with loop.py review and --check-runner"
        if kind == runner_case.SCOPED:
            hint = "Rebuild the question review with python3 llm-dlc/tools/loop.py paths --checkout --source"
        for row in report["rows"]:
            self.assertFalse(row["violations"] or row["drift"], f"{row['id']} · {row['drift'][:1]} · {hint}")
            self.check_runner(row, specs[row["id"]])
        self.assertFalse(result["controls"], f"{result['controls'][:1]} · {hint}")
        self.assertEqual(result["questionsSha256"], case["questionsSha256"], hint)

    def check_runner(self, row, spec):
        # Exercise plan with the original duration strings and timeout overrides.
        # Keep workload, filesystem, budget admission and networking outside the projection.
        fact, after = row["evidence"], row["after"]
        key = fact["id"]
        resources = {k: v for k, v in spec.get("resources", {}).items() if k in ("duration", "timeout")}
        resources.setdefault("duration", fact["estimate"])
        job = dict(schema=pipeline.JOB_SCHEMA_V2, id=key, resources=resources)
        if "purpose" in spec:
            job["purpose"] = spec["purpose"]
        if "timeout" in after:
            runner = dict(memory=1 << 34, job_memory_max=1 << 32, cpus=1, max_timeout=fact["ceiling"])
            plan = pipeline.plan(job, dict(defaults=pipeline.DEFAULTS["defaults"], runner=runner))
            self.assertEqual(plan["durationEstimate"], fact["estimate"], key)
            self.assertEqual(plan["timeout"], after["timeout"], key)
            for step in row["steps"]:
                raw = spec["steps"][step["index"] - 1]
                limit = pipeline.step_timeout(plan["timeout"], raw)
                self.assertEqual(limit, step["after"], key)
        # Recompute the ratio from step clocks. Never pass an old result across a changed request.
        if type(after.get("warning")) is bool:
            steps = [dict(index=s["index"], name="timing", status="passed", peakMemoryBytes=None,
                          cpuSeconds=None, wallSeconds=s["wall"]) for s in fact["steps"]]
            result = dict(status="passed", steps=steps, attention=[], outputs=[])
            pipeline.Runner.finish_result(job, result, dict(memoryEstimate=1 << 30, durationEstimate=fact["estimate"]))
            self.assertEqual(result["usage"]["durationOfEstimate"], fact["ratio"], key)
            warned = any(a.startswith("took ") and "× the estimate" in a for a in result["attention"])
            self.assertEqual(warned, after["warning"], key)


if __name__ == "__main__":
    unittest.main()
