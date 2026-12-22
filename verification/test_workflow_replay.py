"""Exercise the pinned queue and sync command corpus in its disposable namespace (workflow-corpus.json, workflow-baseline.json and workflow-v1.json)."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "lib/tools"))
sys.path.insert(0, str(ROOT / "verification/replay"))
import replay_workflows as driver  # noqa: E402
from cost_tier import cost  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class WorkflowReplay(unittest.TestCase):
    def test_recovery_requires_exact_polls_cuts_and_inventory(self):
        from copy import deepcopy
        baseline, version = driver.load_baseline(1), 1
        cases = driver.interrupted_start.expected_cases(baseline)
        # The same control fields in several outcomes must remain independent.
        packed = json.dumps(cases)
        ref, _ = driver.audit(cases, baseline, version, True)
        self.assertTrue(ref["matched"])
        for comparison in ref["beforeRepair"].values():
            self.assertEqual(comparison["common"], 1)
            self.assertEqual(comparison["before"][0][0], "firstPoll")
        for case, path, value in (
            ("uninterrupted", "firstPoll.status", False),
            ("uninterrupted", "secondPoll.disk.legCount", True),
            ("running", "firstPoll.report.recovered", 1),
            ("running", "secondPoll.report.started", "duplicate"),
            ("stopped", "moveAfterStop.status", 2),
            ("saved", "atInterruption.done", []),
            ("unconfirmed", "atInterruption.pidRecorded", 0),
            ("unconfirmed", "firstPoll.status", 1),
            ("unconfirmed", "firstPoll.disk.journal", [{"action": "start"}]),
            ("unconfirmed", "firstPoll.report.recovered", True),
            ("unconfirmed", "secondPoll.disk.runs", {"setup": "new"}),
        ):
            with self.subTest(case=case, path=path):
                changed = json.loads(packed)
                name = "setup-start-" + case
                parent = changed[name]
                *parts, key = path.split(".")
                for part in parts:
                    parent = parent[part]
                parent[key] = value
                report, _ = driver.audit(changed, baseline, version, True)
                self.assertFalse(report["matched"])
                self.assertEqual(report["comparison"]["after"][0][0], name + "/" + parts[0])
        for extra in ("setup-start-phantom", "other"):
            self.assertFalse(driver.audit({**cases, extra: {}}, baseline, version, True)[0]["matched"])
        omitted = dict(cases)
        del omitted["setup-start-saved"]
        self.assertFalse(driver.audit(omitted, baseline, version, True)[0]["matched"])
        # A common error across all cuts and both polls must still disagree
        # with the original launch, even when all new observations agree.
        changed = deepcopy(cases)
        changed["setup-start-uninterrupted"]["firstPoll"]["disk"]["request"]["settings"]["setup"] = "other"
        self.assertFalse(driver.audit(changed, baseline, version, True)[0]["matched"])

    def test_every_command_step_and_output_type_counts(self):
        baseline, version = driver.load_baseline(1), 1
        cases = dict(baseline)
        cases.update(driver.interrupted_start.expected_cases(baseline))
        report, _ = driver.audit(cases, baseline, version, False)
        self.assertTrue(report["matched"])
        self.assertEqual(report["expectedCases"], 24)
        for value in (False, 0., None):
            changed = dict(cases)
            changed["run-legs"] = list(cases["run-legs"])
            changed["run-legs"][1] = dict(changed["run-legs"][1], status=value)
            report, _ = driver.audit(changed, baseline, version, False)
            self.assertFalse(report["matched"])
            self.assertEqual(report["comparison"]["before"][0][0], "run-legs/2")
        with self.assertRaises(ValueError):
            json.loads('{"x": 1, "x": 0}', object_pairs_hook=driver.unique)

    @cost("tool")
    def test_loop_exposes_the_same_checked_interruption_report(self):
        command = [sys.executable, str(ROOT / "llm-dlc/tools/loop.py"), "simulate", "--workflows", "--recovery"]
        actual = json.loads(subprocess.check_output(command + ["--json"], timeout=10))
        pin = actual.pop("reportSha256")
        self.assertEqual(driver.digest(driver.encode(actual)), pin)
        self.assertTrue(actual["matched"])
        self.assertEqual(actual["observedCases"], 5)
        for extra in (["--expect", "0"*64], ["--seed", "42"], ["--runs", "500"]):
            result = subprocess.run(command + extra, capture_output=True, timeout=10)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn(b"Traceback", result.stderr)

    @cost("tool")
    def test_workflow_records_match_the_reviewed_baseline(self):
        replay = Path(__file__).resolve().parent / "replay/replay_workflows.py"
        ran = subprocess.run([sys.executable, str(replay)], capture_output=True, text=True, timeout=90)
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)


if __name__ == "__main__":
    unittest.main()
