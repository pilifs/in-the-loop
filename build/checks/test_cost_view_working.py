"""Working estimates must agree with an independent parse, including after a cache failure."""
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from build.checks import test_costs as costs  # noqa: E402
from build.checks import cost_events, cost_inventory as ci, cost_observations as observations, cost_view  # noqa: E402


BASE = "import unittest\nclass Base(unittest.TestCase):\n    def test_old(self): pass\n"


class Working(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root, self.cache = folder / "work", folder / "cache"
        self.enterContext(patch.dict(os.environ, dict(HOME=str(folder), TMPDIR=str(folder),
                                                      XDG_CACHE_HOME=str(self.cache)), clear=True))
        self.addCleanup(ci.clear_python_cache)
        baseline = self.root / observations.BASELINE
        baseline.parent.mkdir(parents=True)
        frozen = dict(read={}, evidence=dict(rust={}, python={}), exceptions=dict(rust=[], python=[]))
        baseline.write_bytes(gzip.compress(json.dumps(frozen).encode()))
        self.dest = self.root / costs.INVENTORY_PATH
        self.dest.parent.mkdir(parents=True)
        (self.root / "lib/Cargo.toml").touch()
        self.base = self.root / "base.py"
        self.base.write_text(BASE)
        self.child = self.root / "test_child.py"
        self.child.write_text("from base import Base\nclass Child(Base): pass\n")

    def check(self, *, warm=False):
        counts = {}
        doc = costs.write_estimate(self.root, self.dest, reuse=True, counts=counts)
        if warm:
            self.assertEqual(counts["python"], dict(parsed=0, reused=1))
        ci.clear_python_cache()
        self.assertEqual(self.dest.read_bytes(), costs.dumps(costs.estimate(self.root)).encode())
        return doc["python"]

    def test_warm_registration_then_dirty_child_and_base(self):
        self.check()
        db, = self.cache.glob("in-the-loop/test-cost-view/working-*/test-cost-analysis.sqlite")
        self.assertEqual(db.stat().st_mode & 0o077, 0)
        self.check(warm=True)
        self.child.write_text(self.child.read_text().replace("Child", "Local"))
        self.assertEqual(self.check()[0]["name"], "Local.test_old")
        stamp = self.base.stat()
        self.base.write_text(BASE.replace("old", "new"))
        os.utime(self.base, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
        self.assertEqual(self.check()[0]["name"], "Local.test_new")

    def test_a_new_workspace_starts_from_what_another_saved_and_still_reads_its_own_files(self):
        self.check()
        first = self.root
        for name, method in (("same", "test_old"), ("edited", "test_new")):
            self.root = first.with_name(name)
            shutil.copytree(first, self.root)  # keeps the times
            self.dest, self.base = self.root / costs.INVENTORY_PATH, self.root / self.base.name
            stamp = self.base.stat()
            self.base.write_text(BASE.replace("test_old", method))
            os.utime(self.base, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
            newest = self.cache / "in-the-loop/test-cost-view/working-damaged"
            newest.mkdir(mode=0o700, exist_ok=True)
            (newest / cost_view.DATABASE).write_bytes(b"damaged")
            (newest / cost_view.DATABASE).chmod(0o600)
            self.assertEqual(self.check(warm=name == "same")[0]["name"], "Child." + method)

    def test_identical_link_targets_inherit_from_different_directories(self):
        self.base.unlink()
        for side in ("left", "right"):
            folder = self.root / side
            folder.mkdir()
            (folder / "base.py").write_text("from parent import Base as Parent\nclass Base(Parent): pass\n")
            (folder / "parent.py").write_text(BASE.replace("old", side))
            self.base.symlink_to(folder / "base.py")
            self.assertEqual(self.check()[0]["name"], "Child.test_" + side)
            self.base.unlink()

    def test_change_after_read_cannot_pair_old_analysis_with_new_digest(self):
        parse = ci.python_tests
        changed = False

        def edit(*args, **kwargs):
            nonlocal changed
            rows = parse(*args, **kwargs)
            if rows and not changed:
                self.base.write_text(BASE.replace("old", "new"))
                changed = True
            return rows

        with patch.object(ci, "python_tests", side_effect=edit):
            doc = costs.write_estimate(self.root, self.dest, reuse=True)
        self.assertTrue(changed)
        self.assertEqual(doc["python"][0]["name"], "Child.test_new")
        self.assertEqual(self.dest.read_bytes(), costs.dumps(costs.estimate(self.root)).encode())
        self.assertEqual(self.check()[0]["name"], "Child.test_new")

    def test_reuse_and_unavailable_cache_record_current_evidence_once(self):
        reason = "fixture, ~1 min; proxy: none yet"
        self.child.write_text("from base import Base\nclass Child(Base):\n"
                              f'    @cost("proof", "{reason}")\n    def test_slow(self): pass\n')
        self.assertIn("unlisted", self.check()[1])

        def fixture(path, data):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

        with patch.object(observations.immutable, "publish", fixture):
            timing = observations.observation(
                self.root, attempt="trial", tree="a"*40, profile="unittest", language="python",
                file=self.child.name, name="Child.test_old", scope="run alone", seconds=2,
                outcome="passed", producer="fixture")
        decision = dict(schema="test-cost-decision/v1", language="python", authority="estimate --list",
                        row=dict(file=self.child.name, name="Child.test_slow", ignored=reason),
                        sourceSha256=sha256(self.child.read_bytes()).hexdigest())
        data = observations.immutable.encoded(decision)
        decisions = self.root / observations.FOLDER / "decisions"
        decisions.mkdir()
        (decisions / (sha256(data).hexdigest() + ".json")).write_bytes(data)

        sent = []
        history = Mock()
        history.append.side_effect = history.append_batches.side_effect = sent.extend
        history.lookup.return_value = {}
        self.enterContext(patch.object(cost_events, "destination", return_value=history))
        os.environ["ITL_EVENT_CLI"] = "/unused"
        timed, proof = self.check(warm=True)
        self.assertEqual(timed["tier"], "tool")
        self.assertNotIn("unlisted", proof)
        with patch.object(cost_view, "load", side_effect=PermissionError) as load:
            self.check()
            load.assert_called()
        with patch.object(cost_view, "publish", side_effect=ValueError("cannot encode cache path")) as save:
            self.check(warm=True)
            save.assert_called_once()
        self.assertEqual([r["kind"] for r in sent], ["CostEstimateRequested", "TestTimingObserved", "CostsEstimated"]*3)
        self.assertEqual(len({r["key"] for r in sent[::3]}), 3)
        for request, sample, result in (sent[:3], sent[3:6], sent[6:]):
            self.assertEqual(sample["key"], "timing:" + timing.stem)
            self.assertEqual(sample["data"]["seconds"], 2)
            self.assertEqual(result["inputs"], [cost_events.identity(r["source"], r["key"]) for r in (request, sample)])
            self.assertEqual(result["data"]["inventorySha256"], sha256(self.dest.read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main()
