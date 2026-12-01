"""Two workers, two landing orders and a projection rebuilt solely from its frozen inputs."""
import gzip
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cost_observations as observations
import test_costs as costs


class CostPublication(unittest.TestCase):
    def test_either_order_preserves_samples_outcomes_and_exact_exception_identities(self):
        outputs = []
        for order in (("a", "b"), ("b", "a")):
            root = Path(self.enterContext(tempfile.TemporaryDirectory()))
            (root / "lib/src").mkdir(parents=True)
            (root / "lib/src/main.rs").write_text("")
            (root / "lib/tests").mkdir()
            (root / "lib/tests/limits.rs").write_text(
                '#[test]\nfn existing() {}\n#[test]\n#[ignore = "cost:proof: expensive; proxy: none yet"]\n'
                'fn authorized() {}\n#[test]\n#[ignore = "cost:proof: expensive; proxy: none yet"]\nfn renamed() {}\n')
            frozen = {"read": {}, "exceptions": {"rust": [
                {"file": "lib/tests/limits.rs", "name": name, "ignored": "cost:proof: expensive; proxy: none yet"}
                for name in ("authorized", "old_name")], "python": []}, "evidence": {"rust": {}, "python": {}}}
            base = root / observations.BASELINE
            base.parent.mkdir(parents=True)
            base.write_bytes(gzip.compress(json.dumps(frozen).encode(), mtime=0))
            def deliver(worker):
                source = root / f"test_{worker}.py"
                source.write_text(f"import unittest\nclass Added(unittest.TestCase):\n    def test_{worker}(self): pass\n")
                args = dict(tree="a" * 40, profile="debug", language="rust", file="lib/tests/limits.rs",
                            name="existing", scope="run alone", producer=worker)
                if worker == "b":
                    observations.observation(root, attempt="b.1", seconds=.3, outcome="failed", **args)
                return observations.observation(root, attempt=worker + ".2", seconds=.1 if worker == "a" else .2,
                                                outcome="passed", **args)
            with ThreadPoolExecutor(2) as pool:
                list(pool.map(deliver, order))
            deliver("a")
            doc = costs.estimate(root, previous={"rust": [{"file": "lib/tests/limits.rs", "name": "renamed",
                                  "ignored": "proxy: none yet"}]})
            rows = {r["name"]: r for r in doc["rust"]}
            self.assertEqual((rows["existing"]["cost"]["seconds"], rows["existing"]["cost"]["runs"]), (.2, 3))
            self.assertNotIn("unlisted", rows["authorized"])
            self.assertIn("unlisted", rows["renamed"])
            self.assertEqual(len(doc["python"]), 2)
            self.assertEqual(sorted(r["outcome"] for r, _ in observations.events(root)), ["failed", "passed", "passed"])
            outputs.append(costs.dumps(doc))
        self.assertEqual(*outputs)

    def test_atomic_redelivery_and_integrity_failure_keep_both_payloads(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        args = dict(attempt="same", tree="b"*40, profile="debug", language="rust", file="test.rs",
                    name="x", scope="at most", outcome="passed", producer="worker")
        with ThreadPoolExecutor(4) as pool:
            paths = list(pool.map(lambda _: observations.observation(root, seconds=2, **args), range(8)))
        self.assertEqual(len(set(paths)), 1)
        with self.assertRaisesRegex(ValueError, "different bytes"):
            observations.observation(root, seconds=3, **args)
        self.assertEqual(json.loads(paths[0].read_bytes())["value"], 2)
        alternative, = paths[0].parent.glob("*.conflict-*")
        self.assertEqual(json.loads(alternative.read_bytes())["value"], 3)


if __name__ == "__main__":
    unittest.main()
