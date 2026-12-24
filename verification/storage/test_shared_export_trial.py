"""No active proof volume or host jobs are used by the shared export comparison."""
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
import shared_export_trial as shared  # noqa: E402
from export_cache import Cache  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class CacheControls(unittest.TestCase):
    def test_capacity_never_evicts_a_reader_and_export_rules_have_their_own_slot(self):
        def build(source, policy, path):
            (path / "content").write_text(source + policy)

        for limit in (4, 9):
            with self.subTest(slots=limit), tempfile.TemporaryDirectory() as tmp:
                cache = Cache(Path(tmp) / "bases", limit, build)
                with contextlib.ExitStack() as readers:
                    active = [readers.enter_context(cache.lease(str(i), "first")) for i in range(limit)]
                    with cache.lease("0", "first") as same:
                        self.assertEqual(same, active[0])
                    with cache.lease("0", "different") as fallback:
                        self.assertIsNone(fallback)
                    self.assertRaises(RuntimeError, cache.clear)
                    self.assertEqual(cache.builds, limit)
                    self.assertTrue(all((path / "content").is_file() for path in active))
                with cache.lease("0", "different") as other:
                    self.assertEqual((other / "content").read_text(), "0different")
                    self.assertFalse(active[1].exists())  # least recently requested
                    self.assertTrue(active[0].is_dir())
                cache.clear()

    def test_failed_and_interrupted_builds_never_publish_a_partial_tree(self):
        def build(source, policy, path):
            (path / "partial").touch()
            raise next(failures)

        failures = iter([OSError(), InterruptedError(), ValueError("inventory differs"), KeyboardInterrupt()])
        with tempfile.TemporaryDirectory() as tmp:
            cache = Cache(Path(tmp) / "bases", 1, build)
            for _ in range(2):
                with cache.lease("one", "policy") as base:
                    self.assertIsNone(base)
            for reason in (ValueError, KeyboardInterrupt):
                with self.assertRaises(reason), cache.lease("one", "policy"):
                    self.fail("published an unverified base")
            self.assertEqual((cache.builds, cache.failures), (4, 2))
            self.assertEqual(list(cache.root.iterdir()), [])

    def test_a_full_comparison_stops_before_it_unpacks_anything_if_no_method_works(self):
        with (mock.patch.object(shared, "probe", return_value="refused"), mock.patch.object(shared, "compare") as compare,
              mock.patch.dict(os.environ, VERIFY_JOB_ID="trial"), mock.patch.object(sys, "argv", ["trial", "--full"]),
              mock.patch.object(shared.trial, "temporary", lambda parent: tempfile.TemporaryDirectory())):
            with self.assertRaisesRegex(SystemExit, "no method of sharing.*refused"):
                shared.main()
            compare.assert_not_called()

    @cost("tool")
    def test_two_writers_preserve_evidence_and_recover_after_eviction(self):
        result = subprocess.check_output([sys.executable, str(HERE / "shared_export_trial.py")])
        layouts = json.loads(result)["layouts"]
        baseline = layouts["unpack"]
        self.assertEqual(baseline["fullExports"], 2)
        self.assertNotEqual(*[s["evidence"]["tree"] for s in baseline["trials"]])
        for backend in ("overlay", "reflink"):
            report = layouts[backend]
            if report["state"] == "unavailable":
                self.assertTrue(report["why"])
                self.assertNotIn("trials", report)
                continue
            self.assertEqual(report["fullExports"], 1)
            self.assertEqual(len(report["trials"]), 2)
            for before, after in zip(baseline["trials"], report["trials"]):
                self.assertEqual(after["layout"], backend)
                self.assertEqual(before["evidence"], after["evidence"])
                self.assertIn("restore", after["phases"])


if __name__ == "__main__":
    unittest.main()
