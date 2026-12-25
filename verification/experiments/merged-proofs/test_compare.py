"""In-process, invented registrations and receipts. No checker, queue or external processes."""
from copy import deepcopy
import io
import itertools
import json
from pathlib import Path
import sys
import tarfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare as c
import proof_evidence as e


KEY = ("01", "demo", "n", "fix")
SPEC = {"entry": "Example#ok(long)", "guard": "true", "post": "result"}
EXPECTED = {KEY: {"check": SPEC}}


def answer(state, **fields):
    if state == "proof":
        fields.setdefault("native", {"paths": 1})
    if state == "refuted":
        fields.setdefault("reproduced", True)
    return dict(state=state, **fields)


def encoded(value):
    return json.dumps(value).encode()


class Matrix(unittest.TestCase):
    def test_all_nine_transitions_and_absence_on_either_side(self):
        for before, after in itertools.product(("proof", "refuted", "open"), repeat=2):
            with self.subTest(before=before, after=after):
                row = c.transition(KEY, SPEC, answer(before), answer(after, reason="budget"))
                self.assertEqual(row["change"], before + " -> " + after)
                self.assertEqual("stop" in row, (before, after) == ("refuted", "proof"))
                self.assertEqual("review" in row or "stop" in row, before != after)
                if after == "open":
                    self.assertEqual(row["new"]["reason"], "budget")
        for a, b in ((None, answer("proof")), (answer("refuted"), None), (None, None)):
            row = c.transition(KEY, SPEC, a, b)
            self.assertEqual(row["change"], "missing")
            self.assertEqual(c.report([row], [], {}, [])["status"], "incomplete")

    def test_side_case_and_duplicates_never_borrow_an_answer(self):
        for wrong in [(*KEY[:-1], "parent"), (*KEY[:-1], "pair"), ("03", *KEY[1:]), ("01", "other", *KEY[2:])]:
            with self.assertRaises(ValueError):
                c.index([(wrong, answer("proof"))], EXPECTED)
        with self.assertRaises(ValueError):
            c.index([(KEY, answer("proof"))] * 2, EXPECTED)
        with self.assertRaises(ValueError):
            e.decode(b'{"one":1,"one":2}')
        one = {KEY: answer("proof")}
        row, = c.compare_table(EXPECTED, one, one, {}, (one, {}))
        self.assertIn("error", row)
        self.assertEqual(row["stepChecks"]["change"], "missing")
        row, = c.compare_table(EXPECTED, one, one, {}, (one, {KEY: answer("refuted")}))
        self.assertIn("stop", row)

    def test_review_overlay_keeps_the_old_jvm_contradiction_and_stops_even_with_a_missing_job(self):
        row = c.transition(KEY, SPEC, answer("open"), answer("proof"), earlier=answer("refuted"))
        self.assertEqual(row["previousFullPass"]["state"], "refuted")
        self.assertEqual(c.report([row], [{"reason": "missing"}], {}, [])["status"], "stop")
        for bad in [answer("proof", native={}), answer("refuted", reproduced=False)]:
            self.assertIn("error", c.transition(KEY, SPEC, bad, bad))

    def test_mixed_shortcuts_cycles_and_long_sums_are_not_confirmations(self):
        mixed = answer("proof", native={"parts": 2, "large_arrays": ["example"], "extra": [3]})
        io_key = ("03", "demo", "x", "fix")
        self.assertTrue(c.second_look(io_key, SPEC, mixed))
        self.assertFalse(c.second_look(io_key, SPEC, answer("proof", native={"parts": 2})))
        self.assertTrue(c.second_look(io_key, SPEC, answer("proof", native={"parts": 2, "arithmetic_answers": 1})))
        for native in ({"cycles": [400]}, {"quotients": 1}):
            self.assertTrue(c.second_look(KEY, SPEC, answer("proof", native=native)))
        keys = [("01", "demo", name, side) for name in c.CYCLES | c.SUMS for side in e.SIDES]
        rows = [c.transition(key, SPEC, answer("proof"), mixed) for key in keys]
        result = c.report(rows, [], {}, [])
        self.assertEqual(len(result["prioritySides"]), 26)
        self.assertTrue(all(key[2] in c.PRIORITY for key in result["prioritySides"][:6]))
        self.assertEqual(result["status"], "review")
        self.assertEqual(result["rows"][0]["new"]["native"], mixed["native"])
        with self.assertRaises(ValueError):
            c.counters("pub struct Stats { pub loops: u64, }")


class Evidence(unittest.TestCase):
    def test_arithmetic_witness_matches_the_raw_input_and_required_return(self):
        raw = {"verdict": "violation", "target": SPEC["entry"], "assume": "true", "assert": "result",
               "counterexample": {"inputs": [{"value": "8"}]}}
        data = encoded([raw])
        measurement = dict(outcome="refuted", witness=[8], replay={"fix": "return false"}, rawSha256=e.digest(data))
        self.assertTrue(e.qualify(KEY, SPEC, measurement, data)["reproduced"])
        for wrong in ({"witness": [9]}, {"rawSha256": "bad"}, {"replay": {"fix": "return true"}}):
            with self.assertRaises(ValueError):
                e.qualify(KEY, SPEC, dict(measurement, **wrong), data)
        replay = dict(measurement, replay={"parent": "return true", "fix": "return false"})
        self.assertTrue(e.repeated(SPEC, "pair", replay, raw))
        replay["replay"]["parent"] = "return false"
        self.assertFalse(e.repeated(SPEC, "pair", replay, raw))
        self.assertIn("issue", e.qualify(KEY, SPEC, dict(measurement, outcome="undecided"), data))
        self.assertIn("stop", e.qualify(KEY, SPEC, dict(measurement, crashed=True), data))

    def test_stateful_inverted_replay_and_incomplete_sweep(self):
        raw = {"counterexample": {"inputs": [{"name": "xs", "elements": [1, 2]}]}}
        q = {"params": [["int[]", "xs"]], "post": {"fix": "!result"}}
        point = {"points": 1, "false": 0, "threw": 0}
        got = {"witness": "1.2", "replayed": {"fix": point}}
        self.assertTrue(e.repeated(q, "fix", got, raw))
        point["threw"] = 1
        self.assertFalse(e.repeated(q, "fix", got, raw))
        for bad in ({"points": 0}, {"false": 1}, {"points": True}, {"first": ["x -> throws java.lang.NoSuchMethodError"]}):
            with self.assertRaises(ValueError):
                e.sweep(dict(point, **bad), 1)
        with self.assertRaises(ValueError):
            e.repeated(q, "fix", dict(got, witness="1.3"), raw)

    def test_native_statistics_come_from_checked_bytes_and_a_counterexample_stops_a_proof(self):
        raw = dict(verdict="verified", proof="ok", target="Demo#m()", assume="true", **{"assert": "result"},
                   stated={"gap_mode": "strict", "checker": {"engine": "native"}, "bounds": {"complete": True},
                           "vacuity": {"status": "non-vacuous"}},
                   search={"native": {"loops": ["a"], "cycles": [3]}, "gap_mode": "strict"})
        key = ("03", "test", "q", "parent")
        q = dict(params=[], cls="Demo", method="m", guard="true", post={"parent": "result"})
        content = encoded([raw])
        measurement = {"verdict": "established", "sha256": e.digest(content)}
        result = e.qualify(key, q, measurement, content, (1, 1, 0))
        self.assertEqual(result["native"], raw["search"]["native"])
        self.assertIn("stop", result)
        raw["search"]["native"] = {}
        content = encoded([raw])
        blank = e.qualify(key, q, dict(measurement, sha256=e.digest(content)), content)
        row = c.transition(key, q, answer("refuted"), blank)
        self.assertIn("error", row)
        self.assertIn("stop", row)
        with self.assertRaises(ValueError):
            e.qualify(key, q, measurement, None)

    def test_archive_and_receipt_fail_closed(self):
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as tar:
            for _ in range(2):
                tar.addfile(tarfile.TarInfo("answer.json"), io.BytesIO())
        with self.assertRaises(ValueError):
            e.unpack(buf.getvalue())
        job = "20260101-010203-demo"
        spec = dict(id=job, requires=[], source={"revision": "a" * 40})
        receipt = dict(id=job, job={"spec": spec}, sourceCommit="a" * 40, outputs=[])
        with self.assertRaisesRegex(ValueError, "wrong checker revision"):
            e.Job(lambda *_: encoded(receipt), "c" * 40, job, expected={}, source="b" * 40)
        with self.assertRaises(ValueError):
            e.Job(lambda *_: encoded(receipt), "c" * 40, job).output("unlisted")

    def test_a_missing_seed_or_a_silent_test_does_not_pass(self):
        sample = dict(methods=1, questions=2, leftOut=0, answers={"verified": 2})
        old = {("plain", 3): sample}
        for variant in ({}, {("other", 3): sample}, {("plain", 3): dict(sample, methods=2)}):
            with self.assertRaises(ValueError):
                c.compare_random(old, variant)
        new = deepcopy(old)
        new["plain", 3]["answers"] = {"open": 2}
        self.assertEqual(len(c.compare_random(old, new)), 1)
        job = mock.Mock(receipt={"steps": [], "job": {"spec": {"steps": []}}})
        with self.assertRaises(ValueError):
            e.program_tests(job)

    def test_random_disagreements_and_test_failures_stop_the_round(self):
        job = mock.Mock(receipt={"steps": [{"evidence": [{"type": "tests", "failed": 1}]}]})
        job.output.return_value = encoded({"wrong": ["disagreement"]})
        with self.assertRaises(e.Alarm):
            e.random_set(job, "demo", "generated")
        with self.assertRaises(e.Alarm):
            e.program_tests(job)
        self.assertEqual(c.report([], [{"stop": "disagreement"}], {}, [])["status"], "stop")

    def test_only_follow_same_work_in_the_planned_row(self):
        binding = {"job": "first", "work": "one"}
        later = {"job": "second", "work": "one"}
        row = {"current": "second", "work": "one", "history": [binding, later]}
        doc = {"batch": "example", "rows": {"X": row}}
        self.assertEqual(e.current_job(doc, "example", "X", binding), "second")
        for other in (dict(doc, withdrawn=["X"]), dict(doc, batch="elsewhere"),
                      dict(doc, rows={"X": dict(row, history=[later])}),
                      dict(doc, rows={"X": dict(row, work="different")})):
            with self.assertRaises(ValueError):
                e.current_job(other, "example", "X", binding)

    def test_malformed_middle_row_does_not_hide_a_contradiction(self):
        checks = {("01", "demo", name, "fix"): {"check": SPEC, "options": {}, "file": "test", "sha": "abc"}
                  for name in ("one", "two", "three")}
        old = "20260101-000000-old"
        new = "20260101-000000-new"
        binding = {"job": new, "work": "work", "old": {"job": old, "label": "months"}}
        batch = {"batch": "test", "rows": {"demo-all": {"work": "work", "history": [binding], "current": new}}}
        plan = {"schema": "merged-proofs/v1", "source": "f" * 40, "stored": "a" * 40, "label": "merged",
                "parts": {"months": {"batch": "test", "rows": {"demo-all": binding}}}}

        def job(read, rev, number, **kwargs):
            docs = {}
            label = "months" if number == old else "merged"
            root = f"{e.AR}/runs/{label}/demo-all/"
            summary = dict(job=number, label=label, source=rev, case="demo", part="all", options={},
                           registration=dict(file="test", sha256="abc"), checker=dict(libTree="lib", sha256="e" * 64),
                           sides={s: {"classPath": "same"} for s in e.SIDES}, checks=[])
            for _, _, name, side in checks:
                file = f"{name}-{side}.json"
                raw = dict(target=SPEC["entry"], assume="true", **{"assert": "result"})
                if number == old:
                    raw.update(verdict="violation", counterexample={"inputs": [{"value": "3"}]})
                    row = dict(outcome="refuted", witness=[3], replay={"fix": "return false"})
                else:
                    raw.update(verdict="verified", proof="ok",
                               stated={"gap_mode": "strict", "checker": {"engine": "native"}, "bounds": {"complete": True},
                                       "vacuity": {"status": "non-vacuous"}},
                               search={"native": {"steps": 3}, "gap_mode": "strict"})
                    row = dict(outcome="established")
                data = encoded([raw])
                docs[root + "raw/" + file] = b"corrupt" if number == new and name == "two" else data
                summary["checks"].append(dict(row, id=name, side=side, raw=file, rawSha256=e.digest(data)))
            docs[root + "summary.json"] = encoded(summary)
            return mock.Mock(job=number, rev=rev, source=rev, output=docs.__getitem__,
                             receipt={"status": "passed", "jvmcontract": {"libTree": "lib"}})

        with mock.patch.dict(c.PARTS, months=1, clear=True), mock.patch.multiple(
                c, counters=lambda _: None, registry=lambda *_: ({("months", "demo-all"): checks}, {}, []), Job=job):
            result = c.compare(lambda *_: encoded(batch), plan, "b" * 40, ["months"])
        self.assertEqual(result["status"], "stop")
        self.assertEqual(result["counts"], {"refuted -> proof": 2})
        self.assertEqual([row["key"][2] for row in result["rows"] if row["change"] == "missing"], ["two"])


if __name__ == "__main__":
    unittest.main()
