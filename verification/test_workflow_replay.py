"""Exercise the pinned queue and sync command corpus in its disposable namespace (workflow-corpus.json, workflow-baseline.json and workflow-v1.json)."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "lib/tools"))
sys.path.insert(0, str(ROOT / "verification/replay"))
import replay_workflows as driver  # noqa: E402
from cost_tier import cost  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))


class WorkflowReplay(unittest.TestCase):
    def test_the_sandbox_shows_every_planned_place_of_the_code_it_mounts(self):
        """The whole replay is too slow for the quick tests. A forward without its code would stop it before the first comparison."""
        from factory.base import layout
        mounted = ("factory", "jobs", "lib/tools", "llm-dlc/tools")
        planned = {place for row in (*layout.PLANNED, *layout.SPLIT) if f"{row}/".startswith(tuple(f"{top}/" for top in mounted))
                   for place in layout.places(row)[1:] if not place.startswith((f"{layout.JAVA}/verification", f"{layout.JAVA}/workflow"))}
        self.assertEqual({place for place in planned if not f"{place}/".startswith(tuple(f"{path}/" for path in driver.MOVED))}, set())
        with tempfile.TemporaryDirectory() as tmp, patch.object(driver.subprocess, "run") as run:
            run.return_value = subprocess.CompletedProcess([], 0, "[1, {}]", "")
            (Path(tmp) / "build/orchestration").mkdir(parents=True)
            driver.replay(Path(tmp))
            self.assertIn("/case/build/orchestration", run.call_args.args[0])
            self.assertNotIn("/case/build/libs", run.call_args.args[0])    # an older checkout

    def test_recovery_requires_exact_polls_cuts_and_inventory(self):
        from copy import deepcopy
        baseline = driver.load_baseline(1)
        cases = driver.interrupted_start.expected_cases(baseline)
        # The same control fields in several outcomes must remain independent.
        packed = json.dumps(cases)
        ref, _ = driver.audit(cases, baseline, True)
        self.assertTrue(ref["matched"])
        for comparison in ref["beforeRepair"].values():
            self.assertEqual(comparison["common"], 1)
            self.assertEqual(comparison["before"][0], "firstPoll")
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
                report, _ = driver.audit(changed, baseline, True)
                self.assertFalse(report["matched"])
                self.assertEqual(report["comparison"]["after"][0], name + "/" + parts[0])
        for extra in ("setup-start-phantom", "other"):
            self.assertFalse(driver.audit({**cases, extra: {}}, baseline, True)[0]["matched"])
        omitted = dict(cases)
        del omitted["setup-start-saved"]
        self.assertFalse(driver.audit(omitted, baseline, True)[0]["matched"])
        # A common error across all cuts and both polls must still disagree
        # with the original launch, even when all new observations agree.
        changed = deepcopy(cases)
        changed["setup-start-uninterrupted"]["firstPoll"]["disk"]["request"]["settings"]["setup"] = "other"
        self.assertFalse(driver.audit(changed, baseline, True)[0]["matched"])

    def test_every_command_step_and_output_type_counts(self):
        baseline = driver.load_baseline(1)
        cases = dict(baseline)
        cases.update(driver.interrupted_start.expected_cases(baseline))
        report, _ = driver.audit(cases, baseline, False)
        self.assertTrue(report["matched"])
        self.assertEqual(report["expectedCases"], 24)
        for value in (False, 0., None):
            changed = dict(cases)
            changed["run-legs"] = list(cases["run-legs"])
            changed["run-legs"][1] = dict(changed["run-legs"][1], status=value)
            report, _ = driver.audit(changed, baseline, False)
            self.assertFalse(report["matched"])
            self.assertEqual(report["comparison"]["before"][0], "run-legs/2")
        with self.assertRaises(ValueError):
            json.loads('{"x": 1, "x": 0}', object_pairs_hook=driver.unique)

    # guards: esc-e0f27b57563c43909e91d4a97559a65c
    @cost("tool")
    def test_workflow_records_match_the_reviewed_baseline(self):
        replay = Path(__file__).resolve().parent / "replay/replay_workflows.py"
        ran = subprocess.run([sys.executable, str(replay)], capture_output=True, text=True, timeout=90)
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)


if __name__ == "__main__":
    unittest.main()
