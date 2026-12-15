"""Exercise the pinned queue and sync command corpus in its disposable namespace (workflow-corpus.json, workflow-baseline.json and workflow-v1.json)."""
from pathlib import Path
import subprocess
import sys
import unittest

sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class WorkflowReplay(unittest.TestCase):
    @cost("tool")
    def test_workflow_records_match_the_reviewed_baseline(self):
        replay = Path(__file__).resolve().parent / "replay/replay_workflows.py"
        ran = subprocess.run([sys.executable, str(replay)], capture_output=True, text=True, timeout=90)
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)


if __name__ == "__main__":
    unittest.main()
