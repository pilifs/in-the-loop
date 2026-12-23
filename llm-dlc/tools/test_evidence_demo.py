"""In-process checks of the demo's independent roster and output guard."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from factory.older import evidence_demo as demo
import evidence_match


class WriteReuse(unittest.TestCase):
    def test_independent_receipt_matches_even_when_both_calls_are_omitted(self):
        spec = {"id": "count"}
        pin = demo.job_events.spec_digest(spec)
        calls = [dict(attempt=action, ref=action, route="direct", due=True, job="count",
                      rows=[dict(job="count", spec=pin, action=action)]) for action in ("write", "reuse")]
        receipt = dict(id="count", job=dict(spec=spec, sha256=pin), sourceCommit="a" * 40,
                       attempt=dict(id="runner"), timing=dict(queue=dict(admittedAt="a")), startedAt="b",
                       finishedAt="c", collected=dict(at="d"), status="passed")
        raw = json.dumps(receipt).encode()
        native = demo.independent(calls, "worker", "integration", receipt, raw)
        rows = [dict(row, id=demo.job_events.identity(row["source"], row["key"]))
                for row in demo.job_events.receipt_events("count", raw)]
        report = evidence_match.reconcile({"worker": [], "integration": rows}, native, lambda *_: self.fail())
        self.assertEqual([report["counts"][k] for k in ("knownCalls", "missingCalls", "jobs", "verifiedResults")],
                         [2, 2, 1, 1])
        self.assertEqual(report["results"][0]["origin"], "unknown")
        calls[1]["rows"][0]["spec"] = "b" * 64
        with self.assertRaises(RuntimeError):
            demo.independent(calls, "worker", "integration", receipt, raw)

    def test_private_output_avoids_checkouts_state_aliases_and_reuse(self):
        with tempfile.TemporaryDirectory() as base, patch.dict(os.environ, HOME=base, XDG_STATE_HOME=base):
            root = Path(base)
            (root / "itl").mkdir()
            (root / "worker/.git").mkdir(parents=True)
            (root / "alias").symlink_to(root)
            for parent in ("worker", "itl", "alias"):
                with self.assertRaises(RuntimeError):
                    demo.destination(root / parent / "output")
            output = demo.destination(root / "output")
            self.assertEqual(output.stat().st_mode & 0o077, 0)
            with self.assertRaises(FileExistsError):
                demo.destination(output)
