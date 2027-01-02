"""A damaged or interrupted shadow never replaces the reference or decides what ran."""
from contextlib import closing, redirect_stdout
import gzip
import io
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from build.checks import test_costs as costs  # noqa: E402
from build.checks import cost_observations, cost_view as view, cost_view_tree  # noqa: E402


class Shadow(unittest.TestCase):
    def setUp(self):
        private = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.root = private / "tree"
        self.cache = private / "cache"
        self.db = self.cache / view.DATABASE
        self.base = self.root / cost_observations.BASELINE
        self.base.parent.mkdir(parents=True)
        self.base.write_bytes(gzip.compress(json.dumps(dict(
            read={}, evidence=dict(rust={}, python={}), exceptions=dict(rust=[], python=[]))).encode()))
        self.source = self.root / "test_one.py"
        self.source.write_text("import unittest\nclass C(unittest.TestCase):\n    def test_one(self): pass\n")

    def compare(self, **options):
        return view.compare(self.root, self.cache, "1" * 40, "2" * 40, **options)

    def test_deleted_row_corruption_rule_change_and_explicit_rebuild(self):
        self.cache = self.root / "unused" / ".." / ".." / "cache"
        first = self.compare()
        self.assertFalse((self.root / "unused").exists())
        self.assertEqual(first["cache"], "cold")
        self.assertEqual(self.db.stat().st_mode & 0o077, 0)
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("PRAGMA synchronous=OFF")
            db.execute("DELETE FROM files")
        self.assertEqual(self.compare()["cache"], "damaged")
        self.db.write_bytes(b"damaged")
        self.assertEqual(self.compare()["cache"], "damaged")
        with patch.object(view, "analyzer", return_value="another"):
            self.assertEqual(self.compare()["cache"], "rules changed")
        self.assertEqual(self.compare(rebuild=True)["cache"], "rebuild")
        self.db.unlink()
        self.assertEqual(self.compare()["sha256"], first["sha256"])

    def test_disagreement_or_interruption_preserves_prior_generation(self):
        self.compare()
        before = self.db.read_bytes()
        self.assertFalse(self.compare(expect="0" * 64)["receiptMatches"])
        self.assertEqual(self.db.read_bytes(), before)
        previous = costs.estimate(self.root)
        previous["python"][0]["tier"] = "tool"
        with patch.object(costs, "estimate", return_value=previous):
            result = self.compare()
        self.assertFalse(result["match"])
        self.assertEqual(result["difference"], dict(language="python", field="tier", test="test_one.py::C.test_one"))
        self.assertEqual(self.db.read_bytes(), before)
        self.source.write_text(self.source.read_text().replace("test_one", "test_two"))
        with patch.object(view.os, "replace", side_effect=InterruptedError), self.assertRaises(InterruptedError):
            self.compare()
        self.assertEqual(self.db.read_bytes(), before)
        self.assertEqual(self.compare()["files"]["python"]["parsed"], 1)

    def test_missing_or_bad_evidence_never_uses_local_logs_or_stale_results(self):
        self.compare()
        original = self.db.read_bytes()
        bad = self.base.parent / "observations/aa/x.json"
        bad.parent.mkdir(parents=True)
        bad.write_text('{"identity": {}, "sha256": "wrong"}')
        with self.assertRaises(ValueError):
            self.compare()
        self.base.unlink()
        with patch.object(view.ci, "session_evidence", side_effect=AssertionError), self.assertRaisesRegex(ValueError, "baseline"):
            self.compare()
        self.assertEqual(self.db.read_bytes(), original)

    def test_command_uses_only_the_pin_and_never_writes_the_inventory(self):
        from contextlib import nullcontext
        tracked = self.root / costs.INVENTORY_PATH
        tracked.parent.mkdir(parents=True)
        tracked.write_bytes(b"stale")
        out = io.StringIO()
        pin = self.root, "1" * 40, "2" * 40
        with (patch.object(cost_view_tree, "pinned", return_value=nullcontext(pin)) as pinned,
              patch.object(costs, "write_estimate", side_effect=AssertionError),
              redirect_stdout(out)):
            self.assertEqual(costs.main(["shadow", "HEAD", "--cache", str(self.cache), "--json"]), 0)
        pinned.assert_called_once_with(costs.ROOT, "HEAD", cache=self.cache.resolve(), stats={})
        report = json.loads(out.getvalue())
        self.assertEqual(report["commit"], pin[1])
        self.assertTrue(report["match"])
        self.assertNotEqual(report["sha256"], report["trackedSha256"])
        self.assertEqual(tracked.read_bytes(), b"stale")

        wrong = costs.estimate(self.root)
        wrong["python"][0]["tier"] = "tool"
        out = io.StringIO()
        with (patch.object(cost_view_tree, "pinned", return_value=nullcontext(pin)),
              patch.object(costs, "estimate", return_value=wrong), redirect_stdout(out)):
            self.assertEqual(costs.main(["shadow", "HEAD", "--cache", str(self.cache), "--json"]), 1)
        self.assertIn("--rebuild", json.loads(out.getvalue())["hint"])


if __name__ == "__main__":
    unittest.main()
