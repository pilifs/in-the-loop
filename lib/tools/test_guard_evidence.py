"""Verify made-up run receipts. No lookup can start a test, a job or a history scan."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import guard_evidence as evidence
import replay
from factory.commands import tests


class Guards(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.run = "a" * 32
        self.folder = self.root / "runs" / self.run
        self.folder.mkdir(parents=True)
        self.tree = "b" * 40
        self.enterContext(patch.dict(os.environ, ITL_TEST_RUNS=str(self.folder.parent)))
        self.enterContext(patch.object(tests, "ROOT", self.root))
        self.enterContext(patch.object(evidence, "revision", return_value=("0" * 40, self.tree)))
        self.enterContext(patch.object(replay, "ask", side_effect=AssertionError("ran a replay")))
        self.enterContext(patch.object(evidence.run_evidence, "reports", side_effect=AssertionError("read history")))
        self.path = "test_example.py"
        self.key = "esc-" + "a" * 32
        self.name = "Example.test_read"
        self.exact = "test_example." + self.name
        self.selector = self.path + "::" + self.name
        (self.root / self.path).write_text(f"class Example(unittest.TestCase):\n    # guards: {self.key}\n    def test_read(self): pass\n")
        self.write("lib/tests/costs.json", dict(python=[dict(file=self.path, name=self.name, tier="unit")], rust=[]))
        case = dict(id="one", input={"a": 1}, answer=True)
        self.write("replays/demo/case.json", case)
        (self.root / "replays/demo/component.py").touch()
        self.result = dict(component="demo", id="one", file="case.json", digest=replay.case_digest(case), status="matched")
        self.write(f"llm-dlc/regressions/{self.key}.json", dict(
            id=self.key, vf="VF-901", classification="escape", stage="review", symptom="refused", paths=["lib/read.py"],
            evidence="case.md", next="real check", guards=[dict(selector=self.selector),
            dict(selector="replays/demo/case.json", caseId="one", digest=self.result["digest"])]))
        self.doc = dict(schema="test-run/v1", id=self.run, result="clean-pass", treeVerified=True,
                        tree=self.tree, endTree=self.tree, selected=[self.path], attempts=[],
                        replayEvidence=dict(schema="saved-replays/v1", complete=True, cases=[self.result]))
        self.attempt()

    def write(self, name, doc):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(doc))

    def attempt(self, number=1, **updates):
        slot = str(number) * 32
        ref = dict(log=slot + "/output.log", target=self.path, number=number)
        if ref not in self.doc["attempts"]:
            self.doc["attempts"].append(ref)
        row = dict(ref, run=self.run, build=False, complete=True, exit=0, planned=[self.exact],
                   cases=[dict(name=self.exact, status="passed")], executed=1, failed=0, errors=0, skipped=0,
                   profile={"TEST_COST": "unit"})
        self.write(self.folder / slot / "attempt.json", {**row, **updates})

    def query(self, **args):
        self.write(self.folder / "run.json", self.doc)
        return tests.guards(run=self.run, **args)

    def test_every_requested_guard_must_match_and_execution_is_separate_from_demonstration(self):
        by_case = tests.escapes("replay:demo:one").data
        self.assertEqual([r["id"] for r in by_case["records"]], [self.key])
        self.assertIn("2 linked", by_case["guardHealth"])
        strategy = tests.strategy(self.selector).data
        self.assertEqual({g["tier"] for g in strategy["guards"]}, {"unit", "replay"})
        self.assertEqual(strategy["unreviewed"], 1)  # A guard link alone does not classify a test.
        shown = self.query(escape="VF-901")
        self.assertEqual(shown.code, 0, shown.lines)
        self.assertEqual(len(shown.data["guards"]), 2)
        for g in shown.data["guards"]:
            self.assertEqual((g["linked"], g["demonstrated"], g["execution"]), (True, False, "matched"))
        self.doc["selected"], self.doc["attempts"] = [], []
        self.assertEqual(self.query(escape=self.key).data["guards"][0]["execution"], "left out")
        self.assertEqual(self.query(escape=self.key).code, 1)
        self.assertEqual(self.query(guard=["replay:demo:one"]).code, 0)
        self.assertEqual(self.query(guard=["replay:demo:one", "missing"]).code, 1)
        self.assertEqual(self.query(escape="VF-902").code, 1)
        self.assertEqual(tests.guards(run="../elsewhere").code, 1)
        self.assertEqual(tests.guards(run="f" * 32).code, 1)

    def test_old_summaries_incomplete_duplicate_or_wrong_replays_do_not_pass(self):
        self.doc["replays"] = "replays: all agree"
        for change in (dict(digest="wrong"), dict(component="other"), dict(id="two"), dict(file="other.json"),
                       dict(status="mismatch"), dict(status="refused"), dict(status="timed out")):
            self.doc["replayEvidence"]["cases"] = [{**self.result, **change}]
            self.assertEqual(self.query().code, 1, change)
        self.doc["replayEvidence"]["cases"] = [self.result, self.result]
        self.assertEqual(self.query().code, 1)
        del self.doc["replayEvidence"]
        self.assertEqual(self.query().data["guards"][1]["execution"], "unavailable")

    def test_only_a_complete_first_attempt_of_the_exact_case_and_target_counts(self):
        for change, state in [
            (dict(cases=[dict(name=self.exact, status="skipped")]), "skipped"),
            (dict(cases=[dict(name="other." + self.name, status="passed")]), "left out"),
            (dict(complete=False), "incomplete"), (dict(exit=124), "timed out"),
            (dict(build=True), "unavailable"), (dict(target="other.py"), "unavailable"),
            (dict(run="another"), "unavailable"), (dict(planned=[]), "incomplete"),
            (dict(planned=self.exact), "incomplete"), (dict(executed=0, failed=1), "incomplete"),
            (dict(failureKind="test-error"), "incomplete"),
        ]:
            self.attempt(**change)
            result = self.query(guard=[self.selector])
            self.assertEqual((result.code, result.data["guards"][0]["execution"]), (1, state), change)
        self.attempt(exit=1, cases=[dict(name=self.exact, status="failed")])
        self.attempt(2)
        self.assertEqual(self.query().data["guards"][0]["execution"], "retry-only")

    def test_a_proxy_or_a_different_tree_cannot_clear_the_obligation(self):
        self.write("lib/tests/costs.json", dict(python=[dict(file=self.path, name=self.name, tier="proof")], rust=[]))
        self.attempt(profile={"TEST_COST": "tool"})
        self.assertEqual(self.query(guard=[self.selector]).code, 1)
        self.doc["treeVerified"] = False
        self.assertEqual(self.query().data["guards"][1]["execution"], "incomplete")
        self.doc["treeVerified"] = True
        self.doc["tree"] = "d" * 40
        with patch.object(evidence.default_run, "_out", return_value="llm-dlc/regressions/" + self.key + ".json"):
            self.assertEqual(self.query().data["guards"][1]["execution"], "stale tree")

    # guards: esc-298578a76ffb41e1a799a7988159e74d
    def test_a_persistent_failure_is_not_a_successful_retry(self):
        failed = dict(exit=1, failed=1, cases=[dict(name=self.exact, status="failed")])
        self.attempt(**failed)
        self.attempt(2, **failed)
        self.assertEqual(self.query().data["guards"][0]["execution"], "mismatch")
        self.attempt(2)
        self.assertEqual(self.query().data["guards"][0]["execution"], "retry-only")

    # guards: esc-e5304c40406e4de3a1921b693261706b
    def test_tool_and_pending_guards_need_the_profile_that_runs_them(self):
        for tier, pending, profile, expected in (
            ("tool", False, "unit", "left out"), ("tool", False, "tool", "matched"),
            ("proof", True, "unit", "left out"), ("proof", True, "tool", "matched"),
            ("proof", False, "tool", "left out"), ("proof", False, "proof", "matched"),
        ):
            with self.subTest(tier=tier, pending=pending, profile=profile):
                test = dict(file=self.path, name=self.name, tier=tier, retier="pending" if pending else None)
                self.write("lib/tests/costs.json", dict(python=[test], rust=[]))
                self.attempt(profile={"TEST_COST": profile})
                self.assertEqual(self.query().data["guards"][0]["execution"], expected)

    def test_unrelated_rows_cannot_hide_or_invalidate_the_selected_inventory(self):
        self.write("llm-dlc/regressions/esc-" + "9"*32 + ".json", dict(
            id="esc-" + "9"*32, stage="use", paths=["other.py"], symptom="bad", evidence="other", next="fix",
            guards=[dict(selector="test_missing.py::Missing.test")]))
        self.assertEqual(self.query(escape=self.key).code, 0)
        self.assertEqual(self.query().code, 1)
        self.assertFalse(tests.strategy(self.selector).data["issues"])
        inventory = self.root / "lib/tests/costs.json"
        doc = json.loads(inventory.read_bytes())
        doc["python"].append(dict(file=self.path, name="Other.test", tier="unit"))
        self.write(inventory, doc)
        for path in (self.path, "./" + self.path):
            self.assertEqual(tests.strategy(path).data["unreviewed"], 2)


if __name__ == "__main__":
    unittest.main()
