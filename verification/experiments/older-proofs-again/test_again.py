import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import again


def receipt(status="established", at="2026-11-20", obligation="established", vacuous=False):
    return {"claim": {"target": {"claimKey": "q", "revisions": {"parent": "a"}}},
            "attempt": {"engine": "native", "id": at, "startedAt": at, "tools": {"jvmcontract": "made up"}},
            "conclusion": {"status": status, "vacuous": vacuous, "expectation": "yes",
                           "obligations": [{"kind": "property", "name": "p", "statement": "x", "status": obligation}]}}


class Compare(unittest.TestCase):
    def test_a_verdict_is_the_same_only_with_its_obligations_and_a_task_without_one_is_not(self):
        self.assertTrue(again.compare(receipt(), receipt(at="2026-12-24"))["same"])
        for now in (receipt("refuted"), receipt(obligation="open"), receipt(vacuous=True), None):
            self.assertFalse(again.compare(receipt(), now)["same"])

        legacy = receipt()
        legacy["claim"]["statement"] = {"claim": {"key": legacy["claim"]["target"].pop("claimKey")}}
        self.assertTrue(again.compare(legacy, receipt())["same"])
        changed, other, engine, duplicate, statement = (receipt() for _ in range(5))
        changed["claim"]["target"]["claimKey"] = "another"
        other["claim"]["target"]["revisions"]["parent"] = "b"
        engine["attempt"]["engine"] = "another"
        duplicate["conclusion"]["obligations"].insert(0, receipt(obligation="refuted")["conclusion"]["obligations"][0])
        statement["conclusion"]["obligations"][0]["statement"] = "y"
        for now in (changed, other, engine, duplicate, statement):
            self.assertFalse(again.compare(legacy, now)["same"])

    def test_a_failed_build_cannot_pass_with_a_matching_receipt(self):
        def emit(date):
            folder = root / "examples/123-sample/receipts/example" / date
            folder.mkdir(parents=True)
            (folder / "result.json").write_text(json.dumps(receipt(at=date)))

        def build(*args, **kwargs):
            emit("2026-12-23")
            return subprocess.CompletedProcess([], 1, stdout="")

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            emit("2026-11-01")
            with (patch.object(again, "ROOT", root), patch.object(again, "HERE", root),
                  patch.object(again.subprocess, "run", build), contextlib.redirect_stdout(io.StringIO()),
                  contextlib.redirect_stderr(io.StringIO())):
                self.assertEqual(again.run("123", ["example"], None), 1)
            report = json.loads((root / "results/123.json").read_text())
            self.assertTrue(report["tasks"]["example"]["same"])
            self.assertEqual(report["buildExit"], 1)

    def test_a_job_runs_again_only_for_the_answers_that_still_rest_on_it(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def put(path, document):
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_text(json.dumps(document))
            work = "verification/.work-123/recorded"
            put("examples/123-sample/target.json", {"tasks": [{"id": "a", "besideRoute": {"job": "j1"}}, {"id": "b", "besideRoute": {"job": "new"}}, {"id": "c"}]})
            put("verification/jobs/j1.json", {"requires": ["java"], "resources": {"memory": "4G", "notes": "n"}, "outputs": [f"{work}/a/o.json", f"{work}/b/o.json"],
                                              "steps": [{"name": x, "run": f"python3 p/prove.py {x} --work {work}"} for x in "ab"]})
            put("verification/results/j1/result.json", {"sourceCommit": "old"})
            put("verification/results/new/result.json", {"sourceCommit": "new"})
            with patch.object(again, "ROOT", root), patch.object(again, "fixed", lambda commit: commit == "new"):
                row, = again.beside("2026-12-23T00:00:00+00:00")["rows"]
        fresh = f"verification/.work-123/{again.BESIDE}"
        self.assertEqual(row["override"], {"steps": [{"name": "a", "run": f"python3 p/prove.py a --work {fresh}"}], "outputs": [f"{fresh}/a/o.json"],
                                           "requires": ["java"], "resources": {"memory": "4G"}})

    def test_the_newest_decided_receipt_counts(self):
        found = {"a": receipt("refuted", "2026-11-01"), "b": receipt("established", "2026-11-02"), "c": receipt(None, "2026-11-03")}
        self.assertEqual(again.newest(found)["attempt"]["id"], "2026-11-02")
        self.assertIsNone(again.newest({"c": receipt(None)}))


if __name__ == "__main__":
    unittest.main()
