"""A plan that was kept, after the tables behind it have changed. No client is started."""
import ast
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from engine.python import itl_plugins
from factory.clients import agent_client, harness_decision as decisions, harness_plan, harness_rule

ROOT = Path(__file__).resolve().parents[1]
FAIL = AssertionError("looked at today")


class Kept(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = itl_plugins.load(ROOT)

    def freeze(self, *request, requires=()):
        return json.loads(json.dumps(decisions.freeze(*request, requires, catalog=self.catalog)))

    def changed(self):
        """Another model for a name, another highest effort and a name less, as a later edit of the tables would be."""
        return (patch.dict(agent_client.MODELS, {"claude-opus-5-6": "gpt-made-up"}),
                patch.dict(agent_client.AGY_MAX_EFFORT, {"gemini-4-carbon": "max"}))

    def test_a_changed_mapping_leaves_the_kept_request_and_its_basis_as_they_were(self):
        codex = self.freeze("codex", "claude-opus-5-6", "high", requires=[harness_rule.QUEUED])
        agy = self.freeze("agy", "claude-fable-5-2", "max")
        models, highest = self.changed()
        with models, highest:
            for saved, effective, table, entry, today in (
                    (codex, dict(model="gpt-6.2-sol", effort="high", family="gpt"), "equivalences",
                     ("claude-opus-5-6", "gpt-6.2-sol", "gpt-made-up"), dict(model="gpt-made-up", effort="high", family="gpt")),
                    (agy, dict(model="gemini-4-carbon", effort="high", family="gemini"), "highest",
                     ("gemini-4-carbon", "high", "max"), dict(model="gemini-4-carbon", effort="max", family="gemini"))):
                name, before, after = entry
                with self.subTest(name):
                    found = decisions.recover(saved)
                    self.assertEqual((found["effective"], found["exact"], found["gaps"]), (effective, True, []))
                    self.assertEqual(found["basis"]["policy"][table][name], before)
                    self.assertEqual(found["adjustments"], saved["plan"]["adjustments"])
                    self.assertEqual({key: found["host"]["turn"][key] for key in ("model", "effort")},
                                     {key: effective[key] for key in ("model", "effort")})
                    report = decisions.compare(saved)
                    self.assertEqual(report["changed"], [dict(kind="policy", name=f"{table}.{name}", recorded=before, current=after)])
                    self.assertEqual((report["then"]["effective"], report["kept_policy"]["effective"], report["now"]["effective"],
                                      report["same"]), (effective, effective, today, False))
                    self.assertEqual(report["host"]["now"]["turn"]["model"], today["model"])
        self.assertEqual((decisions.compare(codex)["changed"], decisions.compare(codex)["same"]), ([], True))
        self.assertEqual(codex["call"]["request"]["requires"], ["queued-role"])

    def test_recovery_looks_at_no_table_and_no_catalog_of_today(self):
        saved = self.freeze("codex", "claude-opus-5-6", "high")
        with (patch.object(itl_plugins, "load", side_effect=FAIL), patch.object(harness_plan, "policy", side_effect=FAIL),
              patch.object(agent_client, "plan", side_effect=FAIL), patch("subprocess.Popen", side_effect=FAIL)):
            self.assertTrue(decisions.recover(saved)["exact"])

    def test_every_kind_of_answer_can_be_kept(self):
        for request, requires, outcome, host in (
                (("claude", "claude-opus-5-6", "high"), ["queued-role"], "proposed", True),
                (("codex", "gpt-6.3-astra", "ultra"), [], "proposed", True), (("pi", "fixture/local", "low"), ["offline-fixture"], "proposed", True),
                (("claude", "claude-opus-5-6", "ultra"), [], "refused", False), (("opencode", "gpt-6.2-sol", "low"), [], "refused", False),
                # The host's plan knows no capability, so the two answers differ here and both are kept.
                (("pi", "fixture/local", "low"), ["queued-role"], "refused", True)):
            with self.subTest(request, requires=requires):
                saved = self.freeze(*request, requires=requires)
                found = decisions.recover(saved)
                self.assertEqual((found["outcome"], found["exact"], found["host"]["turn"] is not None), (outcome, True, host))
                self.assertEqual(found["reasons"], harness_plan.propose(*request, requires, catalog=self.catalog)["reasons"])
                self.assertNotEqual(found["host"]["turn"] is None, found["host"]["refused"] is None)
        once = iter(["queued-role"])
        saved = json.loads(json.dumps(decisions.freeze("pi", "fixture/local", "low", once, catalog=self.catalog)))
        self.assertEqual((saved["call"]["request"]["requires"], decisions.recover(saved)["outcome"]), (["queued-role"], "refused"))
        with self.assertRaisesRegex(itl_plugins.PluginError, "not listed"):
            self.freeze("unknown", "gpt-6.2-sol", "high")


class Changed(unittest.TestCase):
    def setUp(self):
        self.saved = json.loads(json.dumps(decisions.freeze("codex", "claude-opus-5-6", "high")))
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for name in (decisions.RULE, "build/orchestration/clients/harness-plan.toml", "build/orchestration/clients/codex/component.toml"):
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / name, self.root / name)

    def test_another_rule_or_declaration_is_a_gap_and_nothing_is_run(self):
        self.assertTrue(decisions.recover(self.saved, self.root)["exact"])
        for name, kind in ((decisions.RULE, "code"), ("build/orchestration/clients/codex/component.toml", "manifest"),
                           ("build/orchestration/clients/harness-plan.toml", "contract")):
            path = self.root / name
            kept = path.read_bytes()
            for change in (lambda path=path, kept=kept: path.write_bytes(kept + b"\n"), path.unlink):
                with self.subTest(name), patch.object(harness_rule, "decide", side_effect=FAIL):
                    change()
                    found = decisions.recover(self.saved, self.root)
                    self.assertEqual((found["exact"], {(row["kind"], row["name"]) for row in found["gaps"]}), (False, {(kind, name)}))
                    self.assertEqual(found["effective"]["model"], "gpt-6.2-sol")  # as it was written down
            path.write_bytes(kept)

    def test_the_same_bytes_in_another_place_are_the_same_rule(self):
        (self.root / decisions.RULE).rename(self.root / "rule.py")
        self.assertFalse(decisions.recover(self.saved, self.root)["exact"])
        self.assertTrue(decisions.recover(self.saved, self.root, moved={decisions.RULE: "rule.py"})["exact"])

    def test_a_decision_from_before_the_move_is_worked_out_again_after_it(self):
        self.assertEqual((decisions.HOME, decisions.RECORDED), ("build/orchestration/clients/", "factory/clients/"))
        kept = json.loads(json.dumps(self.saved).replace(decisions.HOME, decisions.RECORDED))    # as it was written before the move
        kept.pop("sha256")
        kept = decisions._sealed(kept)
        self.assertEqual(decisions.recover(kept, self.root)["gaps"], [])
        self.assertEqual(decisions.recover(kept, self.root)["basis"]["code"][0]["path"], "factory/clients/harness_rule.py")    # as recorded
        rule = self.root / decisions.RULE
        rule.write_bytes(rule.read_bytes() + b"\n")
        self.assertEqual([row["kind"] for row in decisions.recover(kept, self.root)["gaps"]], ["code"])

    # guards: esc-0e74c97db9bc43fbae93400f673bc830
    def test_a_saved_decision_without_a_readable_rule_is_refused_and_not_a_crash(self):
        for code in ([{}], ["factory/clients/harness_rule.py"], [{"path": 1, "sha256": "0" * 64}]):
            saved = json.loads(json.dumps(self.saved))
            saved.pop("sha256")
            saved["call"]["selection"]["code"] = code
            with self.subTest(code), self.assertRaises(itl_plugins.PluginError):
                decisions.recover(decisions._sealed(saved), self.root)

    def test_a_program_that_still_has_another_rule_neither_keeps_nor_confirms_a_decision(self):
        with patch.object(decisions, "LOADED", "0" * 64), patch.object(harness_rule, "decide", side_effect=FAIL):
            found = decisions.recover(self.saved)
            self.assertEqual((found["exact"], [(row["kind"], row["found"]) for row in found["gaps"]]), (False, [("code", "0" * 64)]))
            for operation in (lambda: decisions.freeze("codex", "claude-opus-5-6", "high"), lambda: decisions.compare(self.saved)):
                with self.assertRaisesRegex(itl_plugins.PluginError, "runs another"):
                    operation()

    def test_a_rule_that_answers_differently_in_spite_of_its_bytes_is_a_gap(self):
        with patch.object(harness_rule, "decide", return_value=dict(outcome="proposed")):
            found = decisions.recover(self.saved)
        self.assertEqual((found["exact"], found["gaps"][0]["kind"], found["effective"]["model"]), (False, "result", "gpt-6.2-sol"))

    def test_a_damaged_decision_is_refused(self):
        def edited(seal, *path, value):
            saved = json.loads(json.dumps(self.saved))
            place = saved
            for key in path[:-1]:
                place = place[key]
            place[path[-1]] = value
            return decisions._sealed({key: saved[key] for key in saved if key != "sha256"}) if seal else saved
        for path, value in ((("plan", "effective", "model"), "gpt-other"), (("policy", "equivalences", "claude-opus-5-6"), "gpt-other"),
                            (("call", "request", "model"), "gpt-other"), (("call", "selection", "id"), "harness.pi"),
                            (("call", "inputs"), {}), (("plan", "provider"), "harness.pi"), (("call", "result"), None), (("plan",), None)):
            for seal, reason in ((False, "was changed"), (True, "don't belong together")):
                with self.subTest(path, seal=seal), self.assertRaisesRegex(itl_plugins.PluginError, reason):
                    decisions.recover(edited(seal, *path, value=value))
        for saved in (None, [], {}, self.saved["call"], {key: self.saved[key] for key in self.saved if key != "host"}):
            with self.assertRaisesRegex(itl_plugins.PluginError, "expected a saved harness-decision/v1"):
                decisions.compare(saved)


class Rule(unittest.TestCase):
    def test_the_rule_rests_on_the_policy_alone(self):
        tree = ast.parse((ROOT / decisions.RULE).read_text())
        imported = {name for node in ast.walk(tree) for name in ([a.name for a in node.names] if isinstance(node, ast.Import)
                                                                  else [node.module] if isinstance(node, ast.ImportFrom) else [])}
        self.assertEqual(imported, {"__future__", "re"})
        for provider in harness_plan.HARNESSES:
            policy = harness_plan.policy(provider)
            self.assertEqual(json.loads(json.dumps(policy)), policy)
            policy["equivalences"]["claude-opus-5-6"] = policy["highest"]["gemini-4-carbon"] = "made-up"  # a copy
            self.assertNotIn("made-up", json.dumps(harness_plan.policy(provider)))

    def test_the_order_of_a_table_decides_nothing(self):
        for families in ({"gpt-": "gpt", "gpt-made-up": "an-other"}, {"gpt-made-up": "an-other", "gpt-": "gpt"}):
            self.assertEqual([harness_rule.family(name, families) for name in ("gpt-made-up-1", "gpt-6", "x")], ["an-other", "gpt", "unknown"])

    def test_the_command_keeps_recovers_and_compares(self):
        def run(*argv):
            with redirect_stdout(io.StringIO()) as out:
                return decisions.main(argv), json.loads(out.getvalue())
        request = ("--model", "claude-opus-5-6", "--effort", "high")
        code, saved = run("freeze", "--client", "codex", *request, "--requires", "queued-role")
        self.assertEqual((code, saved), (0, decisions.freeze("codex", "claude-opus-5-6", "high", ["queued-role"])))
        self.assertEqual(run("freeze", "--client", "pi", *request)[0], 1)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "decision.json"
            path.write_text(json.dumps(saved))
            self.assertEqual(run("recover", str(path)), (0, decisions.recover(saved)))
            self.assertEqual(run("compare", str(path)), (0, decisions.compare(saved)))
            with patch.object(harness_rule, "decide", return_value={}):
                self.assertEqual(run("recover", str(path))[0], 2)
            path.write_text("{")
            for argv in (("recover", str(path)), ("compare", str(path) + "x"), ("freeze", "--client", "unknown", *request)):
                with redirect_stderr(io.StringIO()) as said, self.assertRaises(SystemExit) as end:
                    decisions.main(argv)
                self.assertEqual(end.exception.code, 2)
                self.assertNotIn("Traceback", said.getvalue())


if __name__ == "__main__":
    unittest.main()
