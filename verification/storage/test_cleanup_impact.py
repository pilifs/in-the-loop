"""Exercise the paired measurement offline. No checker or queue is started."""
import contextlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cleanup_impact as impact


def sample(start, end):
    return {"start": start, "end": end, "states": impact.STATES, "seconds": end - start, "export": "same",
            "unpack": end - start - 0.4, "tlc": 0.3, "fingerprint": 0.1}


class Comparison(unittest.TestCase):
    def test_only_wholly_overlapping_runs_count_and_controls_bracket_the_pass(self):
        runs = [sample(2, 4), sample(4, 7), sample(7, 11)]
        summary = impact.summarize([sample(0, 2)], runs, [sample(11, 13)], [3, 9])
        self.assertEqual([run["overlapSeconds"] for run in runs], [1, 3, 2])
        self.assertEqual(summary["completeConcurrent"], 1)
        self.assertEqual((summary["deltaSeconds"], summary["deltaPercent"]), (1, 50))
        self.assertEqual(summary["phases"]["tlc"]["deltaPercent"], 0)
        self.assertEqual(summary["phases"]["unpack"]["deltaSeconds"], 1)
        with self.assertRaisesRegex(ValueError, "inputs changed"):
            impact.summarize([sample(0, 2)], [dict(runs[1], export="other")], [sample(11, 13)], [3, 9])
        with self.assertRaisesRegex(ValueError, "no complete proof"):
            impact.summarize([sample(0, 2)], [runs[0], runs[-1]], [sample(11, 13)], [3, 9])
        with self.assertRaisesRegex(ValueError, "invalid proof"):
            impact.summarize([sample(0, 5)], runs, [sample(11, 13)], [3, 9])
        with self.assertRaisesRegex(ValueError, "invalid proof"):
            impact.summarize([sample(0, 2)], [dict(runs[1], states=1)], [sample(11, 13)], [3, 9])

    def test_an_exit_code_or_a_different_state_space_is_insufficient(self):
        for response in ("", impact.VERDICT, "3448 distinct states found", impact.VERDICT + "\n4 distinct states found"):
            with self.assertRaises(ValueError):
                impact.check_proof(response)
        impact.check_proof(impact.VERDICT + "\n3,448 distinct states found")

    def test_only_the_worker_lowers_its_priority_and_join_is_outside_the_control_windows(self):
        outcomes = {"trimmed": [{"files": 5}]}
        def launch(target, args):
            worker = mock.Mock(exitcode=0)
            worker.start.side_effect = lambda: target(*args)
            worker.is_alive.side_effect = [True, True, False, False]
            return worker
        times = [sample(n, n + 1) for n in range(9)]
        processes = mock.Mock()
        processes.Process.side_effect = launch
        with (tempfile.TemporaryDirectory() as tmp, mock.patch.object(impact.multiprocessing, "get_context", return_value=processes),
              mock.patch.object(impact.time, "monotonic", side_effect=[4, 6]),
              mock.patch.object(impact.os, "nice") as nice, mock.patch.object(impact.subprocess, "run") as disk):
            outcome, proof = impact.compare(Path(tmp), lambda: outcomes, mock.Mock(side_effect=times))
        self.assertEqual(outcome, outcomes)
        self.assertEqual(proof["summary"]["completeConcurrent"], 2)
        self.assertEqual(proof["summary"]["deltaPercent"], 0)
        nice.assert_called_once_with(10)
        self.assertEqual(disk.call_args.args[0][:2], ["ionice", "-c3"])

    def test_queue_supplies_the_proof_inputs_and_a_fresh_directory_for_each_check(self):
        spec = HERE.parents[1] / "examples/apps/quorum/spec"
        calls = []
        def run(args, cwd, **kw):
            self.assertEqual(set(p.name for p in Path(cwd).iterdir()), set(impact.FILES) | {"data"})
            self.assertEqual(args[args.index("-cp") + 1], "/run/itl-tools/tla2tools.jar")
            self.assertIn("TwoPhaseCommitCrash.cfg", args)
            calls.append(cwd)
            return subprocess.CompletedProcess(args, 0, impact.VERDICT + "\n3448 distinct states found")
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(impact.subprocess, "run", run), contextlib.redirect_stdout(None):
            for name in impact.FILES:
                (Path(tmp) / name).write_bytes((spec / name).read_bytes())
            for _ in range(2):
                impact.proof(Path(tmp), Path("/run/itl-tools/tla2tools.jar"), lambda work: (work / "data").mkdir(),
                             lambda data: {"files": impact.PROBE_FILES, "bytes": impact.PROBE_FILES * 38_000})
            self.assertNotEqual(*calls)
            self.assertFalse(any(Path(p).exists() for p in calls))
        with mock.patch.dict(os.environ, VERIFY_JOB_ID=""), self.assertRaisesRegex(ValueError, "queue job"):
            impact.measure(None, None, None)

    def test_job_requires_the_verification_adapter_and_a_new_output(self):
        manifest = json.loads((HERE / "cleanup-impact.manifest.json").read_bytes())
        job = manifest["template"]
        self.assertEqual(job["workload"], "verification")
        self.assertTrue({"tlc", "java", "ionice"} <= set(job["requires"]))
        step, = job["steps"]
        self.assertEqual(step["promises"]["tests"]["min"], 1)
        output, = job["outputs"]
        self.assertTrue(output["required"])
        self.assertIn("--full --impact --output " + output["path"], step["run"])
        self.assertNotIn("source", job)  # use the commit holding the eventual submission


if __name__ == "__main__":
    unittest.main()
