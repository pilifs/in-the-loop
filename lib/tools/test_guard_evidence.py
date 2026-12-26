"""Verify made-up run receipts. No lookup can start a test, a job or a history scan."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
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

    def fate(self, *, tier="unit", pending=None, reached=True, left=(), started=True, replays=True, changed="lib/read.py", run=None):
        """The status of the two linked guards for a change to lib/read.py, and with RUN their results."""
        inventory = dict(python=[dict(file=self.path, name=self.name, tier=tier, retier=pending)], rust=[])
        file = (self.path, ["python3"], {"TEST_COST": "tool"}, self.root)
        kept = (*file[:2], {**file[2], "ITL_TESTS_LEFT_OUT": "\n".join(left)}, self.root)
        plan = evidence.planned(self.root, [changed], inventory, [file] if reached else [], [kept] if started else [], replays)
        rows = evidence.selection(self.root, plan, run)
        self.assertTrue(all(row["escape"] == self.key and set(map(type, row.values())) == {str} for row in rows))
        return [row["status"] for row in rows]

    def test_a_guard_that_a_run_leaves_out_has_a_reason_of_its_own(self):
        out = "file not reached"
        for facts, test, saved in ((dict(), "planned", "planned"), (dict(reached=False, started=False), out, "planned"), (dict(replays=False), "planned", out),
                                   (dict(left=[self.name]), "time filter", "planned"), (dict(left=["Example.other"]), "planned", "planned"),
                                   (dict(started=False), "time filter", "planned"),  # the file has no quick test at all
                                   (dict(tier="proof"), "other tier", "planned"), (dict(tier="proof", pending="pending"), "planned", "planned"),
                                   (dict(tier="timing", left=[self.name]), "other tier", "planned")):
            with self.subTest(facts):
                self.assertEqual(self.fate(**facts), [test, saved])
        self.assertEqual(self.fate(changed="lib/another.py"), [])
        # A guard line above the test starts nothing. The guard is related to the change, and still has not run.
        self.assertEqual(self.fate(changed=self.path, left=[self.name])[0], "time filter")

    def test_a_planned_guard_has_the_result_that_the_receipt_proves_and_no_better_one(self):
        run = SimpleNamespace(folder=self.folder, doc=self.doc)
        self.assertEqual(self.fate(run=run), ["matched", "matched"])
        self.assertEqual(self.fate(run=run, left=[self.name]), ["time filter", "matched"])  # an attempt of the same name proves nothing here
        failed = dict(exit=1, failed=1, cases=[dict(name=self.exact, status="failed")])
        for change, test in ((failed, "mismatch"), (dict(profile={"TEST_COST": "proof"}), "unavailable"), (dict(complete=False), "incomplete"),
                             (dict(cases=[]), "unavailable"), (dict(run="another"), "unavailable")):
            self.attempt(**change)
            with self.subTest(change):
                self.assertEqual(self.fate(run=run), [test, "matched"])
        self.attempt(**failed)
        self.attempt(2)
        self.assertEqual(self.fate(run=run)[0], "retry-only")
        self.doc["attempts"] = []
        self.assertEqual(self.fate(run=run)[0], "unavailable")
        self.doc["treeVerified"] = False
        self.assertEqual(self.fate(run=run), ["incomplete"] * 2)

    def test_a_rust_guard_needs_its_workspace_and_its_test_binary(self):
        text = f"// guards: {self.key}\n#[test]\nfn reads() {{}}\n"
        for file, target, commands, expected in (
            ("lib/tests/read.rs", "lib/tests/read.rs", {"cargo test": ["--test", "read"]}, "planned"),
            ("lib/tests/read.rs", "lib/tests/read.rs", {"cargo test": []}, "planned"),
            ("lib/tests/read.rs", "lib/tests/read.rs", {"cargo test": ["--test", "tiers"]}, "file not reached"),
            ("lib/tests/read.rs", "lib/tests/read.rs", {"cargo test (engine)": []}, "file not reached"),
            ("engine/cli/tests/read.rs", "engine/cli/tests/read.rs", {"cargo test (engine)": []}, "planned"),
        ):
            with self.subTest(target, commands=commands):
                (self.root / file).parent.mkdir(parents=True, exist_ok=True)
                (self.root / file).write_text(text)
                self.write(f"llm-dlc/regressions/{self.key}.json", dict(id=self.key, stage="review", symptom="refused", paths=["lib/read.rs"],
                           evidence="case.md", next="check", guards=[dict(selector=target + "::reads")]))
                runs = [(label, ["cargo", "test", *words], {"JVMCONTRACT_TEST_TIER": "tool"}, self.root) for label, words in commands.items()]
                for tier, status in (("tool", expected), ("proof", "other tier" if expected == "planned" else expected)):
                    inventory = dict(python=[], rust=[dict(file=file, name="reads", tier=tier)])
                    plan = evidence.planned(self.root, ["lib/read.rs"], inventory, runs, runs, True)
                    self.assertEqual([status for _, status in plan], [status])

    def test_the_quick_run_names_the_guards_it_left_out_and_never_fails_for_it(self):
        import test_costs as tc
        self.enterContext(patch.multiple(tc, ROOT=self.root, changed_selection=lambda *_: (None, {self.path: "it changed"})))
        self.enterContext(patch.object(tc.quick_tests, "times", return_value={self.path: dict.fromkeys((self.name, "Example.other"), [3.0] * 3)}))
        self.enterContext(patch.object(tc.subprocess, "Popen", side_effect=AssertionError("asked the saved cases")))
        inventory = self.root / "lib/tests/costs.json"

        def quick(**options):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(tc.run_tier("default", inventory, self.root, changed=["lib/read.py"], evidence=(doc := {}), **options), 0)
            return out.getvalue(), doc

        rows = [dict(escape=self.key, selector=self.selector, status="time filter"),
                dict(escape=self.key, selector="replays/demo/case.json", status="file not reached")]
        said, doc = quick()
        self.assertEqual(doc["guardSelection"], rows)
        line = next(line for line in said.splitlines() if line.startswith("ITL test evidence "))
        self.assertEqual(json.loads(line.partition("evidence ")[2])["guardSelection"], rows)
        self.assertEqual(json.loads((self.folder.parent / doc["id"] / "run.json").read_text())["guardSelection"], rows)
        self.assertIn(f"  time filter: {self.selector}  ({self.key})\n", said)
        self.assertTrue(said.endswith("nothing to run for what changed\n"), said)
        self.assertIn(f"  time filter: {self.selector}  ({self.key})\n", quick(dry_run=True)[0])
        for part, name in ((evidence.escapes, "lookup"), (evidence, "selection")):  # before the run, and when its results are read
            with self.subTest(name), patch.object(part, name, side_effect=ValueError("a damaged record")):
                said, doc = quick()
                self.assertIn("not compared, ValueError: a damaged record", said)
                self.assertEqual((doc["result"], "guardSelection" in doc), ("clean-pass", False))
        with patch.object(evidence.escapes, "lookup", return_value=[]):
            self.assertEqual(quick()[1]["guardSelection"], [])  # nothing is linked. A guard that can't be found is something else
        row = dict(file=self.path, name=self.name, tier="unit")
        for tests_ in ([dict(row, name="Example.other")], [row, row]):
            self.write(inventory, dict(python=tests_, rust=[]))
            said, doc = quick()
            self.assertIn("not compared, ValueError: " + self.key, said)
            self.assertNotIn("guardSelection", doc)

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
