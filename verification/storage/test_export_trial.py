"""The tiny offline timing fixture checks the same outputs as its queued counterpart."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class ExportMeasurement(unittest.TestCase):
    @cost("tool")
    def test_measure_both_outcomes_with_pinned_input_and_real_local_capture(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "timing.json"
            subprocess.run([sys.executable, str(HERE / "export_trial.py"), "--output", str(output)],
                           stdout=subprocess.DEVNULL, check=True)
            result = json.loads(output.read_bytes())
            passed, failed = result["trials"]
            self.assertEqual([passed["status"], failed["status"]], ["passed", "failed"])
            self.assertEqual(set(passed["evidence"]["manifests"]), {"job-outputs", "job-logs", "job-diff"})
            self.assertEqual(set(failed["evidence"]["manifests"]), set(passed["evidence"]["manifests"]) | {"job-workdir"})
            for run in (passed, failed):
                self.assertEqual(set(run["phases"]), {"unpack", "pinnedInput", "step", "outputs", "seal",
                                                     "fingerprint", "stopSampler", "lastDiskScan", "review", "retainedSize"})
                self.assertEqual(run["evidence"]["declared"][0]["files"],
                                 {"added": 1, "deleted": 1, "modified": 1, "unchanged": 1})
                self.assertGreaterEqual(run["samples"], 2)
                self.assertGreater(run["phases"]["review"]["readChars"], 0)
                self.assertGreater(run["visibleBlocksBytes"], 0)


if __name__ == "__main__":
    unittest.main()
