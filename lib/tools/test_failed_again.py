"""Compare only invented test-run/v1 receipts and the attempt files they reference."""
from collections import Counter
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from factory import run as cli
from factory.commands import tests
import run_evidence


class Failures(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.dict(os.environ, ITL_TEST_RUNS=str(self.home)))
        for reader in ("reports", "investigate", "save"):
            self.enterContext(patch.object(run_evidence, reader, side_effect=AssertionError(reader)))
        self.file = "tests/test_reader.py"
        self.name = "test_reader.Reader.test_first"
        self.other = "test_reader.Reader.test_second"
        self.a, self.b = "a"*32, "b"*32
        self.receipts = {}
        for run, day in ((self.a, "01"), (self.b, "02")):
            self.receipts[run] = dict(schema="test-run/v1", id=run, selected=[], attempts=[], tree="c"*40,
                                      endTree="c"*40, treeVerified=True, result="clean-pass", workload="ordinary",
                                      started=f"2026-01-{day}T00:00:00+00:00", elapsedSeconds=1)

    def attempt(self, run, outcomes, *, file=None, number=1, tier="tool", **fields):
        doc, file = self.receipts[run], file or self.file
        if file not in doc["selected"]:
            doc["selected"].append(file)
        slot = f"{len(doc['attempts']):032x}"
        ref = dict(target=file, number=number, log=slot + "/output.log")
        doc["attempts"].append(ref)
        counts = Counter(outcomes.values())
        failed = counts["failed"] + counts["error"]
        if failed:
            doc["result"] = "failed/incomplete"
        elif number == 2:
            doc["result"] = "verified-retry"
        row = dict(ref, run=run, build=False, complete=True, exit=int(bool(failed)), planned=list(outcomes),
                   cases=[dict(name=k, status=v) for k, v in outcomes.items()], profile=dict(TEST_COST=tier),
                   failed=counts["failed"], errors=counts["error"], skipped=counts["skipped"],
                   executed=len(outcomes)-counts["skipped"])
        path = self.home / run / slot / "attempt.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({**row, **fields}))
        return path

    def compare(self):
        for run, doc in self.receipts.items():
            (self.home / run).mkdir(exist_ok=True)
            (self.home / run / "run.json").write_text(json.dumps(doc))
        return tests.failures(self.a, self.b)

    def test_equal_totals_same_target_and_a_namesake_elsewhere(self):
        self.attempt(self.a, {self.name: "failed", self.other: "error"})
        self.attempt(self.b, {self.name: "passed"}, file="elsewhere/test_reader.py")
        later = self.receipts[self.b]
        for name, expected in ((self.name, ["passed", "case absent"]), (self.other, ["case absent", "passed"])):
            with self.subTest(name):
                later["attempts"] = later["attempts"][:1]
                self.attempt(self.b, {name: "passed"})
                shown = self.compare()
                self.assertEqual(shown.code, 0, shown.lines)
                self.assertEqual([f["outcome"] for f in shown.data["failures"]], expected)
                self.assertIn("1 case absent", cli.render(shown))
        later["selected"].remove(self.file)
        later["attempts"].pop()
        self.assertEqual([f["outcome"] for f in self.compare().data["failures"]], ["target left out"]*2)

    # guards: esc-c3348f006621432db59cad210dc23844
    def test_both_attempts_survive_a_retry_changed_tree_and_tier(self):
        for run, tier in ((self.a, "tool"), (self.b, "unit")):
            self.attempt(run, {self.name: "error"}, tier=tier)
            self.attempt(run, {self.name: "passed"}, number=2, tier=tier)
        self.receipts[self.b].update(tree="d"*40, endTree="d"*40)
        shown = self.compare()
        row, = shown.data["failures"]
        self.assertEqual((shown.data["trees"], row["profiles"], row["outcome"]), ("different", "different", "retry-only"))
        for side in ("original", "later"):
            self.assertEqual([a["status"] for a in row[side]], ["error", "passed"])
        self.assertIn("#1 error [tool], #2 passed [tool] → #1 error [unit], #2 passed [unit]", cli.render(shown))
        self.receipts[self.b]["treeVerified"] = False
        self.assertEqual(self.compare().data["trees"], "unverified")
        self.receipts[self.b]["attempts"].pop()
        self.receipts[self.b]["suites"] = [
            dict(target=self.file, state="verified-retry", firstFailure=dict(names=[self.name]))]
        missing = self.compare()
        self.assertEqual(missing.code, 1)
        self.assertEqual(missing.data["failures"][0]["later"][1]["status"], "unavailable")
        self.receipts[self.b].pop("suites")
        self.attempt(self.b, {self.name: "failed"}, number=2)
        self.assertEqual(self.compare().data["failures"][0]["outcome"], "failed")
        self.receipts[self.b]["attempts"].pop()
        self.attempt(self.b, {self.other: "passed"}, number=2)
        wrong = self.compare()
        row, = wrong.data["failures"]
        self.assertEqual(row["later"][0]["status"], "error")
        self.assertEqual(row["outcome"], "conflicting")
        self.assertEqual(wrong.code, 1)

    # guards: esc-8d1cedb7d5f44610ad57d7e933e33ef6
    def test_lost_or_conflicting_evidence_cannot_hide_a_neighbor(self):
        other = "tests/test_sibling.py"
        for file in (self.file, other):
            self.attempt(self.a, {self.name: "failed"}, file=file)
        self.attempt(self.b, {self.name: "skipped"}, file=other)
        path = self.attempt(self.b, {self.name: "passed"})
        good = json.loads(path.read_bytes())
        for change, outcome in [(None, "unavailable"), (dict(run=self.a), "unavailable"), (dict(target=other), "unavailable"),
                                (dict(number=2), "unavailable"), (dict(planned=[]), "conflicting"),
                                (dict(executed=3), "conflicting"), (dict(complete=False), "incomplete")]:
            with self.subTest(change):
                if change is None:
                    path.unlink()
                else:
                    path.write_text(json.dumps({**good, **change}))
                shown = self.compare()
                self.assertEqual([r["outcome"] for r in shown.data["failures"]], [outcome, "skipped"])
                self.assertEqual(shown.code, 1)
        path.write_text(json.dumps(good))
        self.receipts[self.b]["attempts"].append(self.receipts[self.b]["attempts"][-1])
        self.assertEqual(self.compare().data["failures"][0]["outcome"], "conflicting")
        self.receipts[self.a]["attempts"][0]["log"] = "../other/output.log"
        shown = self.compare()
        self.assertEqual(shown.data["failures"][0]["target"], other)
        self.assertIn("unavailable", cli.render(shown))
        self.receipts[self.b]["attempts"].clear()
        self.attempt(self.b, {self.name: "passed", self.other: "failed"}, file=other)
        self.attempt(self.b, {}, file=other, number=2, case=self.other, complete=False, exit=-9)
        sibling = self.compare()
        result, = sibling.data["failures"]
        self.assertIn("attempt 2 incomplete", cli.render(sibling))
        self.assertEqual((result["outcome"], len(result["later"])), ("passed", 1))

    def test_unidentified_failures_unsupported_targets_and_quiet_control(self):
        path = self.attempt(self.a, {self.name: "passed"})
        self.attempt(self.b, {self.other: "passed"})
        quiet = self.compare()
        self.assertEqual((quiet.code, quiet.data["failures"], quiet.data["original"]["issues"]), (0, [], []))
        self.receipts[self.a]["selected"].append("cargo test")
        self.receipts[self.a]["result"] = "failed/incomplete"
        path.unlink()
        shown = self.compare()
        self.assertEqual(shown.code, 1)
        self.assertIn("non-Python", cli.render(shown))
        self.assertIn("no identifiable Python failure", cli.render(shown))
        self.receipts[self.a]["suites"] = [dict(target=self.file, state="failed/incomplete", firstFailure=dict(names=[self.name]))]
        reported, = self.compare().data["failures"]
        self.assertEqual(reported["original"][0]["status"], "conflicting")
        self.assertEqual(reported["later"][0]["status"], "case absent")
        self.receipts[self.a]["suites"] = []
        self.receipts[self.a]["attempts"].clear()
        self.attempt(self.a, {self.name: "error"}, complete=False, fixtureErrors=[{"name": "setUpClass"}])
        partial = self.compare().data["failures"][0]["original"][0]
        self.assertEqual((partial["status"], partial["observed"]), ("incomplete", ["error"]))

    # guards: esc-8f5a84d9e91c4146adbe535ce4ecb5ea
    def test_order_ids_and_the_private_read_boundary(self):
        self.attempt(self.a, {self.name: "failed"})
        path = self.attempt(self.b, {self.name: "passed"})
        self.compare()
        with self.assertRaises(tests.Refused):
            tests.failures(self.a, self.a)
        with self.assertRaises(tests.Refused):
            tests.failures("../bad", self.b)
        self.assertEqual(tests.failures(self.b, self.a).data["chronology"], "reversed")
        for when in ("", "2026-01-01T00:00:00", "2026-01-01T01:00:00+01:00"):
            self.receipts[self.b]["started"] = when
            self.assertEqual(self.compare().data["chronology"], "uncertain")
        self.receipts[self.b]["started"] = "2026-01-01T00:00:00.50Z"
        self.assertEqual(self.compare().data["chronology"], "overlapping")
        for elapsed in (None, -1, "0", False, 0):
            with self.subTest(elapsed=elapsed):
                if elapsed is None:
                    del self.receipts[self.a]["elapsedSeconds"]
                else:
                    self.receipts[self.a]["elapsedSeconds"] = elapsed
                self.assertEqual(self.compare().data["chronology"], "later" if type(elapsed) is int and elapsed == 0 else "uncertain")
        indirect = path.rename(self.home / "other")
        path.symlink_to(indirect)
        self.assertEqual(self.compare().data["failures"][0]["outcome"], "unavailable")
        self.assertEqual(tests.failures(self.a, "e"*32).data["failures"][0]["outcome"], "unavailable")
        # No log, history index or investigation file is needed. Only the two receipts and their references are read.
        reads = []
        read = Path.read_bytes
        with patch.object(Path, "read_bytes", lambda p: reads.append(p) or read(p)):
            tests.failures(self.a, self.b)
        self.assertEqual([p.name for p in reads], ["run.json", "attempt.json", "run.json"])

    def test_short_answer_counts_gaps_and_full_output_preserves_identities(self):
        names = [self.name + str(i).zfill(2) for i in range(20)]
        self.attempt(self.a, dict.fromkeys(names, "failed"))
        self.attempt(self.b, dict.fromkeys(names[:-1], "passed"))
        self.compare()
        output = []
        args = ["test", "failures", self.a, self.b]
        for flags in ([], ["--full"], ["--json"]):
            self.assertEqual(cli.run(args + flags, out=output.append), 0)
        short, full, structured = output
        self.assertIn("1 case absent", short)
        self.assertIn("--full", short)
        self.assertIn(names[-1], full)
        self.assertEqual([r["name"] for r in json.loads(structured)["failures"]], names)


if __name__ == "__main__":
    unittest.main()
