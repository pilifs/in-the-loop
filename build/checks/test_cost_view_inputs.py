"""Compare a reused inventory view with a fresh estimate on small, changing trees."""

import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from build.checks import test_costs  # noqa: E402
from build.checks import cost_inventory, cost_observations as observations, cost_view  # noqa: E402


class ViewInputs(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root, self.cache = folder / "tree", folder / "cache"
        self.revision = 0
        self.put("lib/Cargo.toml", "")
        baseline = self.root / observations.BASELINE
        baseline.parent.mkdir(parents=True)
        frozen = dict(read={}, evidence=dict(rust={}, python={}), exceptions=dict(rust=[], python=[]))
        baseline.write_bytes(gzip.compress(json.dumps(frozen).encode(), mtime=0))
        self.addCleanup(cost_inventory.clear_python_cache)

    def put(self, relative, text):
        file = self.root / relative
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)
        return file

    def compare(self, *, python=None, rust=None):
        self.revision += 1
        result = cost_view.compare(self.root, self.cache, f"{self.revision:040x}", f"{100 + self.revision:040x}")
        # Clear the parser for the oracle only after the incremental reader ran.
        cost_inventory.clear_python_cache()
        full = test_costs.estimate(self.root)
        self.assertTrue(result["match"])
        self.assertEqual(result["sha256"], sha256(test_costs.dumps(full).encode()).hexdigest())
        for language, counts in (("python", python), ("rust", rust)):
            if counts is not None:
                self.assertEqual(result["files"][language]["parsed"], counts[0])
                self.assertEqual(result["files"][language]["reused"], counts[1])
        return full

    def test_transitive_bases_arrive_change_and_move_out_of_scope(self):
        self.put("test_stable.py", "import unittest\nclass Same(unittest.TestCase):\n    def test_ok(self): pass\n")
        child = self.put("suite/test_child.py", "from middle import Mid\nclass Child(Mid): pass\n")
        self.put("suite/middle.py", "import origin\nclass Mid(origin.Base): pass\n")
        self.assertEqual(len(self.compare(python=(2, 0))["python"]), 1)

        def inherited(name, counts):
            rows = self.compare(python=counts)["python"]
            self.assertEqual([r["name"] for r in rows if r["name"].startswith("Child.")], ["Child.test_" + name])

        source = "import unittest\nclass Base(unittest.TestCase):\n    def test_alpha(self): pass\n"
        base = self.put("origin.py", source)
        inherited("alpha", (1, 1))
        old = base.stat()
        base.write_text(source.replace("alpha", "bravo"))
        os.utime(base, ns=(old.st_atime_ns, old.st_mtime_ns))
        self.assertEqual(base.stat().st_size, old.st_size)
        inherited("bravo", (1, 1))

        # A previously missing package takes precedence over the farther module.
        nearer = self.put("suite/origin/__init__.py", source.replace("alpha", "local"))
        inherited("local", (1, 1))
        nearer.unlink()
        inherited("bravo", (1, 1))
        moved = child.rename(self.root / "test_moved.py")
        self.assertEqual(len(self.compare(python=(1, 1))["python"]), 1)
        moved.unlink()
        self.compare(python=(0, 1))

    def test_engine_member_and_declared_test_module_can_appear_and_disappear(self):
        self.put("lib/tests/stable.rs", "#[test]\nfn stable() {}\n")
        self.put("engine/Cargo.toml", "[workspace]\n")
        self.put("engine/member/tests/run.rs", "mod fixture;\n#[test]\nfn run() { fixture::run(); }\n")
        self.assertEqual(len(self.compare(rust=(1, 0))["rust"]), 1)
        manifest = self.put("engine/member/Cargo.toml", '[package]\nname = "member"\n')
        self.assertEqual(self.compare(rust=(1, 1))["rust"][-1]["calls"], [])
        helper = self.put("engine/member/tests/fixture/mod.rs", 'pub fn run() { Command::new("cli"); }\n')
        self.assertEqual(self.compare(rust=(1, 1))["rust"][-1]["calls"], ["process"])
        helper.write_text("pub fn run() {}\n")
        self.assertEqual(self.compare(rust=(1, 1))["rust"][-1]["calls"], [])
        helper.unlink()
        self.compare(rust=(1, 1))
        manifest.unlink()
        self.assertEqual(len(self.compare(rust=(0, 1))["rust"]), 1)

    def test_timing_and_decision_changes_reuse_only_the_static_facts(self):
        self.put("test_one.py", "import unittest\nclass One(unittest.TestCase):\n    def test_one(self): pass\n")
        reason = "cost:proof: expensive fixture, ~1 min; proxy: none yet"
        proof = self.put("lib/tests/long.rs", f'#[test]\n#[ignore = "{reason}"]\nfn long() {{}}\n')
        first = self.compare(python=(1, 0), rust=(1, 0))
        self.assertEqual(first["python"][0]["tier"], "unit")
        self.assertIn("unlisted", first["rust"][0])

        def fixture(path, data):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

        with patch.object(observations.immutable, "publish", fixture):
            for attempt, outcome, seconds in (("one", "failed", 3), ("retry", "passed", 0.2), ("skip", "skipped", 90)):
                observations.observation(self.root, attempt=attempt, tree="a" * 40, profile="unittest",
                                         language="python", file="test_one.py", name="One.test_one", scope="run alone",
                                         seconds=seconds, outcome=outcome, producer="fixture")
        row, = self.compare(python=(0, 1), rust=(0, 1))["python"]
        self.assertEqual((row["tier"], row["cost"]["runs"], row["cost"]["seconds"]), ("tool", 2, 1.6))

        # A recorded decision in this fixture applies only to the exact file and test.
        decision = dict(schema="test-cost-decision/v1", language="rust", authority="estimate --list",
                        row=dict(file="lib/tests/long.rs", name="long", ignored=reason),
                        sourceSha256=sha256(proof.read_bytes()).hexdigest())
        data = observations.immutable.encoded(decision)
        path = self.root / observations.FOLDER / "decisions" / (sha256(data).hexdigest() + ".json")
        path.parent.mkdir()
        path.write_bytes(data)
        self.assertNotIn("unlisted", self.compare(python=(0, 1), rust=(0, 1))["rust"][0])
        proof.rename(proof.with_name("renamed.rs"))
        self.assertIn("unlisted", self.compare(python=(0, 1), rust=(1, 0))["rust"][0])


if __name__ == "__main__":
    unittest.main()
