"""Meter checks use local process observations and synthetic call records."""
import json
from pathlib import Path
import tempfile
import unittest

from meter import Meter, report


class Resources(unittest.TestCase):
    def test_interrupted_run_keeps_samples_and_counts_calls_between_samples(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            with self.assertRaises(TimeoutError), Meter(run) as meter:
                with meter.call(), meter.call():
                    pass
                with meter.call():
                    raise TimeoutError("time allowance exhausted")
            self.assertEqual(meter.active, 0)
            summary = json.loads((run / "resources.json").read_text())
            samples = [json.loads(line) for line in (run / "samples.jsonl").read_text().splitlines()]
            self.assertEqual(summary["exception"], "TimeoutError")
            self.assertEqual((summary["calls"], summary["peak_calls"]), (3, 2))
            self.assertGreaterEqual(len(samples), 2)
            self.assertEqual(summary["samples"], len(samples))
            self.assertGreater(summary["peak_rss_bytes"], 0)
            self.assertEqual(summary["peak_rss_bytes"], max(s["rss_bytes"] for s in samples))
            self.assertEqual(summary["min_available_bytes"], min(s["available_bytes"] for s in samples))

    def test_report_includes_failed_runs_retries_and_incomplete_cost_coverage(self):
        with tempfile.TemporaryDirectory() as tmp:
            early = Path(tmp) / "early"
            retry = Path(tmp) / "retry"
            for path, status in ((early, "failed"), (retry, "complete")):
                path.mkdir()
                (path / "run.json").write_text(json.dumps(dict(
                    profile="mixed", workflow="solo", status=status, agents=1, workers=1)))
                with Meter(path) as meter:
                    if path == retry:
                        for _ in range(2):
                            with meter.call():
                                pass
            events = [dict(agent="a", cli="test", model="model", seconds=5, started=1, role="author", ok=False),
                      dict(agent="a", cli="test", model="model", seconds=2, started=6, role="author", ok=True,
                           usage=dict(usd=0.2, input=10, cached=0, written=3))]
            (retry / "events.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events))
            text = report([early, retry])
            self.assertEqual(text, report([early, retry]))
            self.assertIn("early | mixed | solo | failed | 0 / 1 | 0 / 0", text)
            self.assertIn("retry | mixed | solo | complete | 1 / 1 | 1 / 2", text)
            self.assertIn("test | model | 1 / 2 | 2.00 | 5.00 | 5.00", text)
            self.assertIn("author | 2 | 7.00 | 1.00 | 8.6", text)
            self.assertIn("10 (1/2) | 0 (1/2) | 3 (1/2) | — | — | $0.20000 (1/2)", text)


if __name__ == "__main__":
    unittest.main()
