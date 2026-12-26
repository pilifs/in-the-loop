"""An invented full plan with one unavailable receipt. No row selection or queue access."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare as c
import proof_evidence as e


class Hold(unittest.TestCase):
    def setUp(self):
        sizes = {name: 1 for name in c.PARTS}
        self.enterContext(mock.patch.dict(c.PARTS, sizes, clear=True))
        self.source, self.results = "1" * 40, "2" * 40
        self.absent, self.failed, self.broken, self.visited = set(), set(), set(), set()
        self.reversal = self.loss = self.wrong = self.short = self.combination = False
        self.maps = {}
        self.plan = {"schema": "merged-proofs/v1", "source": self.source, "stored": "3" * 40, "label": "merged", "parts": {}}
        for part in sizes:
            binding = {"job": "20260101-new-" + part, "work": "work", "old": {"job": "20260101-old-" + part, "label": "old"}}
            self.plan["parts"][part] = {"batch": part, "rows": {part: binding}}
            self.maps[part] = {"batch": part, "rows": {part: {"current": binding["job"], "work": "work", "history": [binding]}}}
        keys = [("01", "demo", name, side) for name in c.CYCLES | c.SUMS for side in e.SIDES]
        tables = {("tables", "tables"): {k: {"check": {}} for k in keys if c.exposed(k)},
                  ("months", "months"): {("01", "month", "single", "parent"): {"check": {}}},
                  ("io", "io"): {("03", "demo", str(i), "fix"): {"check": {}} for i in range(10)}}
        self.plan["review"] = {"case": "io", "label": "review", "job": "20260101-review-io", "sides": list(tables["io", "io"])}
        self.samples = {("a", i) for i in range(231)} | {("b", i) for i in range(73)}
        self.enterContext(mock.patch.multiple(c, counters=lambda _: None, registry=lambda *_: (tables, {}, []),
                                              observations=self.observe, random_scope=lambda *_: {"random": self.samples}))
        self.enterContext(mock.patch.object(e.batches, "work_identity", return_value="work"))
        self.enterContext(mock.patch.object(e, "random_set", self.random))
        self.enterContext(mock.patch.object(e, "program_tests", return_value=[1] * 11))

    def read(self, revision, path):
        if path.startswith("verification/batches/"):
            return json.dumps(self.maps[Path(path).stem]).encode()
        if path == "lib/src/bmc/mod.rs":
            return b"fixture"
        ident = Path(path).parent.name
        self.visited.add(ident)
        part = ident.split("-")[-1]
        if revision == self.results and part in self.absent:
            raise FileNotFoundError("synthetic private label")
        if part in self.broken:
            return b"{"
        spec = dict(id=ident, batch=dict(id=part, row=part, work="work"), requires=[], steps=[], source={"revision": self.source})
        return json.dumps(dict(id=ident, sourceCommit=self.source, job={"spec": spec}, outputs=[],
                               status="failed" if part in self.failed else "passed")).encode()

    def random(self, job, *_):
        if self.wrong and job.rev == self.results:
            raise e.Alarm("private sample")
        samples = set(self.samples)
        if self.short and job.rev == self.results:
            samples.pop()
        return {k: dict(methods=1, questions=1, leftOut=0, answers={"open": 1}) for k in samples}, "checker"

    def observe(self, job, part, name, run, wanted, frozen, errors):
        for i, key in enumerate(wanted):
            state = "refuted" if part == "io" and i < 5 else "proof"
            if run == "review":
                state = "open"
            elif job.rev == self.results:
                if self.reversal and state == "refuted":
                    state = "proof"
                if self.loss and part == "months":
                    state = "open"
            native = {"cycles": [1]}
            if self.combination and part == "months" and job.rev == self.results:
                native["loops"] = ["example"]
            yield key, dict(state=state, checker="checker", reproduced=True, native=native)

    def compare(self):
        return c.compare(self.read, self.plan, self.results, list(c.PARTS), on_hold="H1")

    def test_same_files_and_terminal_for_a_gap_in_each_part(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(c, "Git") as git:
            git.return_value.__enter__.return_value.read = self.read
            self.enterContext(mock.patch.object(e, "ROOT", Path(tmp) / "checkout"))
            plan = Path(tmp) / "plan.json"
            plan.write_text(json.dumps(self.plan))
            answers = set()
            for part in c.PARTS:
                self.visited.clear()
                self.absent = {part}
                out = Path(tmp) / (part + ".json")
                args = ["compare.py", "--plan", str(plan), "--results", self.results, "--out", str(out), "--on-hold", "H1"]
                with mock.patch.object(sys, "argv", args), redirect_stdout(io.StringIO()) as text:
                    self.assertEqual(c.main(), 1)
                self.assertNotIn("20260101-old-" + part, self.visited)
                if part == "io":
                    self.assertNotIn("20260101-review-io", self.visited)
                answers.add((out.read_bytes(), text.getvalue()))
            (body, printed), = answers
            self.assertEqual(json.loads(body), dict(schema="merged-proof-review/v1", status="review",
                                                     onHold=["H1"], rowsCompared=4, exceptions=[]))
            self.assertEqual(json.loads(printed), dict(status="review", onHold=["H1"]))

    def test_only_one_absent_receipt_is_eligible_and_no_diagnostics_leak(self):
        for self.absent in (set(), {"tables", "programs"}):
            self.assertEqual(self.compare(), dict(schema="merged-proof-review/v1", status="incomplete",
                                                  onHold=["H1"], absentReceipts=len(self.absent)))
        self.absent = {"tables"}
        for bad in (self.failed, self.broken):
            bad.add("months")
            self.assertEqual(self.compare(), dict(schema="merged-proof-review/v1", status="incomplete", onHold=["H1"]))
            bad.clear()
        self.short = True
        self.assertEqual(self.compare()["status"], "incomplete")
        self.short = False
        self.maps["io"]["withdrawn"] = ["io"]
        self.assertEqual(self.compare()["status"], "incomplete")
        with self.assertRaises(ValueError):
            c.compare(self.read, self.plan, self.results, ["tables"], on_hold="H1")

    def test_exceptions_and_stop_survive_withheld_totals(self):
        self.absent = {"tables"}
        self.loss = True
        change, = self.compare()["exceptions"]
        self.assertEqual((change["expected"], change["observed"]), ("proof", "open"))
        self.reversal = True
        self.assertEqual(self.compare()["status"], "stop")
        self.reversal, self.wrong = False, True
        report = self.compare()
        self.assertEqual(report["status"], "stop")
        self.assertIn({"row": "random", "stop": "private sample"}, report["exceptions"])

    def test_new_rule_combinations_survive_without_a_priority_roster(self):
        self.absent = {"programs"}
        self.combination = True
        out = self.compare()
        new, = out["combined"]
        self.assertEqual(new["rules"], ["arithmetic and loop or array summary"])
        self.assertEqual(new["native"], {"cycles": [1], "loops": ["example"]})
        self.assertNotIn("prioritySides", out)
        self.assertNotIn("secondLook", out)

    def test_a_report_write_failure_cannot_hide_a_stop(self):
        self.absent = {"random"}
        self.reversal = True
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(c, "Git") as git:
            git.return_value.__enter__.return_value.read = self.read
            plan = Path(tmp) / "plan.json"
            plan.write_text(json.dumps(self.plan))
            args = ["compare.py", "--plan", str(plan), "--results", self.results, "--out", str(plan), "--on-hold", "H1"]
            with (mock.patch.object(sys, "argv", args), mock.patch.object(e, "ROOT", Path(tmp) / "checkout"),
                  redirect_stderr(io.StringIO()) as message):
                self.assertEqual(c.main(), 3)
            self.assertIn("STOP", message.getvalue())
            self.assertEqual(plan.read_text(), json.dumps(self.plan))


if __name__ == "__main__":
    unittest.main()
