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


def oldest(verdict="verified", proof="jvmcontract's own checker (CaDiCaL): 1 properties proved"):
    """A record of the first days: flat, with neither a claim nor an attempt."""
    return {"verdict": verdict, "before": {"code": "a"}, "after": {"code": "b"}, "domain": "x: int[] of length ≤ 8 × y: int[] of length ≤ 8", "proof": proof}


def joint(verdict="verified", unresolved=1):
    return {"parts": [{"kind": "kernel", "subject": "k", "symbol": "k", "verdict": verdict, "reused": True}], "obligations": {"unresolved": unresolved}, "decisions": {}}


def second(status="established", attempt="new", claim="c", commit="new", vacuous=False, obligation="established", **evidence):
    return {"format": 2, "claim": {"id": claim}, "bundle": {"artifacts": [{"path": "verifier-output.txt"}]},
            "attempt": {"id": attempt, "engine": evidence.pop("engine", "native"), "execution": {}, "pipeline": {"sourceCommit": commit}},
            "conclusion": {"status": status, "label": "", "vacuous": vacuous, "expectation": "yes", "obligationKeys": {"property": "properties"},
                           "obligations": [{"kind": "property", "name": "p", "statement": "x", "status": obligation,
                                            "evidence": {"harness": "p", "assert": "x", "verdict": {"established": "verified"}.get(obligation, "violation")}}]},
            "evidence": {**oldest(), "coverage": {"vacuous": vacuous}, "domain": "x: int[] of length ≤ 8, not null × y: int[] of length ≤ 8, not null; no two the same array",
                         "joint": joint(),
                         "helpers": [{"callee": "h", "shared": True, "note": ""}], **evidence}}


class OlderLayout(unittest.TestCase):
    def test_an_answer_is_the_same_only_with_its_question_and_all_its_parts(self):
        stored = second(attempt="old", commit="old")
        self.assertTrue(again.compare_layout(stored, second())["same"])
        for now in (None, second("refuted"), second(claim="d"), second(vacuous=True), second(obligation="refuted"), second(engine="jbmc"),
                    second(after={"code": "c"}), second(domain="x: int[] of length ≤ 4"), second(joint=joint("violation")), second(joint=joint(unresolved=2)),
                    second(helpers=[{"callee": "h", "shared": False}])):
            self.assertFalse(again.compare_layout(stored, now)["same"])
        for key, value in (("vacuous", True), ("obligations", [{**stored["conclusion"]["obligations"][0], "status": "refuted"}])):
            said = {**stored, "conclusion": {**stored["conclusion"], key: value}}  # the stored conclusion counts, whatever its evidence says
            self.assertFalse(again.compare_layout(said, second())["same"])

        # The oldest records have no claim ID and less to say of the domain, in which the same always held.
        plain = second(joint=None, helpers=None)
        plain["conclusion"].update(obligations=[], obligationKeys={})
        self.assertTrue(again.compare_layout(oldest(), plain)["same"])
        self.assertFalse(again.compare_layout(oldest("violation"), plain)["same"])
        self.assertFalse(again.compare_layout({**oldest(), "after": {"code": "c"}}, plain)["same"])

    def test_a_run_keeps_the_new_record_and_leaves_the_example_as_it_was(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def put(name, record):
                (root / "examples" / name).mkdir(parents=True)
                (root / "examples" / name / "result.json").write_text(json.dumps(record))
            put("121-another-checker", oldest(proof="JBMC 6.11.0: 2 properties proved"))
            put("122-first-days", oldest())
            put("123-sample", second(attempt="old", commit="old"))
            put("124-no-answer", second("unresolved", commit="old"))
            put("125-asked-since", second())
            page, index = root / "examples/123-sample/result.json", root / "examples/index.json"
            index.write_text("old")
            before = page.read_text()

            def build(*args, **kwargs):
                if answers:
                    page.write_text(json.dumps(answers.pop()))
                    (page.parent / "verifier-output.txt").write_text("said")
                index.write_text("new")
                for f in (page.parent / "notes.md", root / "examples/tags.json"):
                    f.write_text("somebody else's")
                return subprocess.CompletedProcess([], 0 if answered else 1, stdout="")

            with (patch.object(again, "ROOT", root), patch.object(again, "HERE", root), patch.object(again, "fixed", lambda commit: commit == "new"),
                  patch.object(again.subprocess, "run", build), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO())):
                self.assertEqual(list(again.old_layout()), ["122-first-days", "123-sample"])
                batch, pinned = again.layout("now"), again.layout("now", "abcd")
                for answers, expected in (([second()], 0), ([second("refuted")], 1), ([], 1)):
                    answered = bool(answers)
                    self.assertEqual(again.main(["run", "123"]), expected)
                    said = json.loads((root / "results/123.json").read_text())["tasks"][again.LAYOUT]
                    self.assertEqual(said["after"] is not None, answered)
                    kept = {f.name for f in (root / "results" / again.LAYOUT / "123-sample").iterdir()}
                    self.assertEqual(kept, {"result.json", "verifier-output.txt"} if answered else set())
                    self.assertEqual((page.read_text(), index.read_text()), (before, "old"))
                    self.assertEqual({f.name for f in page.parent.iterdir()}, {"result.json", "notes.md"})
                    self.assertEqual((root / "examples/tags.json").read_text(), "somebody else's")
        self.assertEqual([r["row"] for r in batch["rows"]], ["122", "123"])
        self.assertEqual(batch["template"]["links"]["afterBriefs"], again.LAYOUT_AFTER)
        self.assertNotIn("afterBriefs", pinned["template"]["links"])  # a job can't have both
        self.assertEqual(pinned["template"]["source"], {"revision": "abcd"})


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
