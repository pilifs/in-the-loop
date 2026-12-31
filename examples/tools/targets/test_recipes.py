"""Semantic translation and execution identity checks that do not need a checker process."""

from dataclasses import replace
import json
from pathlib import Path
import sys
import tempfile
import unittest

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
import checker_output
from targets import executions, interfaces, qualification, recipes, replay_candidate, route, workflow


class RecipesTest(unittest.TestCase):
    def test_finite_string_domain_requires_a_bound_at_every_position_and_replays_exact_code_units(self):
        from itertools import product
        from targets import finite_check
        plan = self.plan("349", "preservation")
        entry = plan.target
        alphabets, count = finite_check.string_alphabets(plan.claim, "input", 156)
        self.assertEqual(count, 156)
        actual = [finite_check.string_value(alphabets, i) for i in range(count)]
        expected = {"".join(s) for n in range(4) for s in product('a,"\r\n', repeat=n)}
        self.assertEqual(set(actual), expected)
        kind, bounds, probe = finite_check.selector(entry, plan.claim, "input", 156)
        self.assertEqual((kind, bounds), ("java.lang.String", (0, 155)))
        self.assertIn("result.chars().toArray()", probe)
        for guard in ("(s.length() < 1 || s.charAt(0) == 97) || true",
                      "(s.length() < 1 || s.charAt(0) != 97)", "s.length() == 1"):
            with self.assertRaises(ValueError):
                finite_check.string_alphabets({"bounds":{"maxArrayLength":1}, "assume":guard}, "s", 4)
        with self.assertRaises(ValueError):
            finite_check.string_alphabets(plan.claim, "input", 155)
        params = [{"type": "java.lang.String", "name": "input"}]
        value = [{**params[0], "value": "\ud800\0"}]
        self.assertIsNone(qualification.witness_problem(value, params, set(), [], 2))
        self.assertIsNotNone(qualification.witness_problem(value, params, set(), [], 1))
        self.assertIn("new char[]{55296,0}", replay_candidate.source(entry, plan.claim, value, ["input"]))
        self.assertTrue(finite_check.valid_result([55296,0], "Ljava/lang/String;"))
        self.assertFalse(finite_check.valid_result([65536], "Ljava/lang/String;"))

    def test_boolean_replay_checks_both_values_and_retains_ordered_array_results(self):
        from targets.finite_check import selector, valid_result
        entry = "fixture.Keys#read(Z)[I"
        claim = {"observations": ["result", "exception"]}
        self.assertTrue(replay_candidate.supported(entry, claim))
        kind, interval, probe = selector(entry, claim, "combined", 2)
        self.assertEqual((kind, interval), ("boolean", (0, 1)))
        self.assertIn('boolean combined = args[0].equals("1");', probe)
        self.assertIn("java.util.Arrays.toString(result)", probe)
        self.assertTrue(valid_result([2, 1], "[I"))
        self.assertFalse(valid_result([True], "[I"))
        self.assertFalse(valid_result([1 << 31], "[I"))
        self.assertFalse(valid_result(1, "Z"))
        with self.assertRaises(ValueError):
            selector(entry, claim, "combined", 1)
        parameter = {"name": "combined", "type": "boolean"}
        for value in (False, True):
            inputs = [{**parameter, "value": value}]
            self.assertIsNone(qualification.witness_problem(inputs, [parameter], set(), [], 0))
            self.assertIn("= " + str(value).lower() + ";", replay_candidate.source(entry, claim, inputs, ["combined"]))
        for value in (None, 0, 1, "true"):
            self.assertIsNotNone(qualification.witness_problem([{**parameter, "value": value}], [parameter], {"combined"}, [], 0))

    def test_finite_observations_require_complete_inputs_and_the_selected_projection(self):
        from targets.finite_oracle import Table
        from targets.finite_check import envelope, read_rows
        self.assertEqual(envelope("n > -3 && (n == 0 || n == 1) && n <= 2", "n"), (-2, 2))
        self.assertEqual(envelope("n == -7", "n"), (-7, -7))
        self.assertEqual(envelope("n >= 0 && n < 5578", "n", 5578), (0, 5577))
        from targets.native_selectors import disposition
        method = "verificationselectors.Calls#p6()"
        bounds = {"unwind": 96, "maxArrayLength": 96}
        raw = {"target": method, "assert": "result == 1", "verdict": "verified", "proof": "all paths",
               "stated": {"gap_mode": "strict", "checker": {"engine": "native"},
                          "bounds": {"unwind": 96, "complete": True}}}
        raw["stated"].update(domain={"parameters":[]}, observations={"exceptions":"none may be thrown"},
                             vacuity={"status": "non-vacuous"})
        raw["search"]={"properties":1,"max_array_length":96}
        self.assertEqual(disposition(raw, method, bounds, 0)[0], "established")
        raw["stated"]["vacuity"]["status"] = "unknown"
        self.assertEqual(disposition(raw, method, bounds, 0)[0], "open")
        raw["stated"]["vacuity"]["status"] = "non-vacuous"
        raw["stated"]["bounds"]["complete"] = False
        self.assertEqual(disposition(raw, method, bounds, 0)[0], "open")
        raw.update(verdict="violation", counterexample={"inputs": []})
        self.assertEqual(disposition(raw, method, bounds, 1)[0], "open")
        raw["replay"] = {"by": "interpreter", "reproduced": True}
        self.assertEqual(disposition(raw, method, bounds, 1)[0], "needs-jvm-replay")
        raw["replay"]["reproduced"] = False
        self.assertEqual(disposition(raw, method, bounds, 1)[0], "open")
        params = [{"name": "a", "type": "long[]"}]
        values = [{"name": "a", "type": "long[]", "value": [str(-(1 << 63)), str((1 << 63) - 1)]}]
        self.assertIsNone(qualification.witness_problem(values, params, set(), [], 2))
        for bad in (str(1 << 63), "01", "7L", True):
            self.assertIsNotNone(qualification.witness_problem([{**values[0], "value": [bad]}], params, set(), [], 2))
        for guard in ("n >= 0 && n < 5 || n == 9", "n >= 0 && (n < 3 || n == 7)", "n <= 2",
                      "n >= 5 && n < 2", "n >= 0 && n < 5000", "n >= 0 && n < 4 /*x*/"):
            with self.assertRaises(ValueError):
                envelope(guard, "n")
        with self.assertRaises(ValueError):
            read_rows("case 0\noutside\ncase 0\noutside\n", 0, 1, [], False)
        table = Table(next(TOOLS.parent.glob("314-*/controls/table.json")))
        rows = []
        for case in table.cases.values():
            state = 0
            for cell in case["expected"]["state"]:
                state = state * 3 + ["x", None, "A"].index(cell)
            rows.append({**case, "direct": case["expected"],
                         "adapter": {"state": state, "exception": int(case["expected"]["exception"] is not None)}})
        self.assertFalse(table.problems(rows))
        rows[11]["adapter"]["state"] += 1
        self.assertEqual(table.correspondence(rows, "copy.Projection#state(I)I"), {"cases": 40, "disagreements": 1})
        self.assertEqual(table.correspondence(rows, "copy.Projection#thrown(I)I")["disagreements"], 0)
        for malformed in (rows[:-1], rows + rows[:1], [{**rows[0], "id": False}, *rows[1:]],
                          [{**rows[0], "input": {"source": []}}, *rows[1:]]):
            with self.assertRaises(ValueError):
                table.problems(malformed)
        from targets import finite_check
        plan = self.plan("314", "exceptional-poststate")
        path = Path(plan.folder) / "records/finite-proofs/20261120T034454Z-9a227db3/exceptional-poststate.json"
        record = json.loads(path.read_text())
        finite_check.validate_record(plan, record)
        record["replay"]["finiteObservation"]["input"] = {"source": []}
        with self.assertRaisesRegex(ValueError, "semantic input"):
            finite_check.validate_record(plan, record)

    def test_native_selector_receipt_binds_the_guard_replay_and_assumptions(self):
        from copy import deepcopy
        from targets import case_pack, native_selectors
        plan = self.plan("345", "page-parent-fix")
        folder = Path(plan.folder)
        receipt = folder / "records/native-selectors/parent-fix/20261120T213550Z-d07309cd"
        task_dir = Path("tasks") / plan.task
        original = json.loads((receipt / task_dir / "result.json").read_text())
        with tempfile.TemporaryDirectory() as scratch:
            target = Path(scratch)
            result = target / task_dir / "result.json"
            for name in (original["admissionClass"], original["callsClass"], task_dir / "Admission.java"):
                dest = target / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(native_selectors.archived_bytes(receipt, name).read_bytes())
            dest = target / original["checked"][0]["raw"]  # one case's record, wherever the example keeps its cases
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(case_pack.read(receipt, original["checked"][0]["raw"]))
            result.write_text(json.dumps(original))
            self.assertEqual(native_selectors.validate_result(folder, plan, result)["status"], "refuted")
            candidate = deepcopy(original)
            row = candidate["checked"][0]
            raw_file = target / row["raw"]
            original_bytes = raw_file.read_bytes()
            wire = json.loads(original_bytes)
            wire[0]["replay"]["by"] = "interpreter"
            raw_file.write_text(json.dumps(wire))
            row.update(status="needs-jvm-replay", rawSha256=workflow.file_sha256(raw_file))
            result.write_text(json.dumps(candidate))
            self.assertEqual(native_selectors.validate_result(folder, plan, result)["status"], "refuted")
            candidate.pop("originalJVMReplay")
            result.write_text(json.dumps(candidate))
            with self.assertRaisesRegex(ValueError, "lacks an original JVM replay"):
                native_selectors.validate_result(folder, plan, result)
            raw_file.write_bytes(original_bytes)
            modified = deepcopy(original)
            modified["originalJVMReplay"]["sides"]["parent-fix"]["program"] = "class Different {}"
            result.write_text(json.dumps(modified))
            with self.assertRaisesRegex(ValueError, "replay binding"):
                native_selectors.validate_result(folder, plan, result)
            modified = deepcopy(original)
            modified["checked"][0]["assumptions"] = []
            result.write_text(json.dumps(modified))
            with self.assertRaisesRegex(ValueError, "retained checker record"):
                native_selectors.validate_result(folder, plan, result)
            result.write_text(json.dumps(original))
            (target / task_dir / "Admission.java").write_text("class Different {}")
            with self.assertRaisesRegex(ValueError, "full guard"):
                native_selectors.validate_result(folder, plan, result)

    def test_invoice_preparation_rejects_the_other_order_with_identical_client_bytes(self):
        from targets import runtime, workflow_ingest
        plan = self.plan("312", "invoice-values")
        prepared = {}
        for rev, entry in zip(plan.revisions, plan.artifacts):
            lock = runtime.lock(plan, rev)
            paths = ["client.jar", *[f"lib/{root}.jar" for root in entry["fixtureClasspath"]]]
            artifacts = tuple(interfaces.Artifact(path, workflow.canonical_digest(path),
                              "original" if path == "client.jar" else "dependency") for path in paths)
            prepared[rev] = replace(lock, stage="artifacts-ready", artifacts=artifacts, classpath=tuple(paths))
        workflow_ingest.bound_revisions(plan, prepared)
        before, after = plan.revisions
        prepared[before] = replace(prepared[after], revision=before)
        with self.assertRaisesRegex(workflow_ingest.Refused, "different dependency order"):
            workflow_ingest.bound_revisions(plan, prepared)

    def plan(self, number, task):
        folder = next(TOOLS.parent.glob(number + "-*"))
        return workflow.plan_task(folder, json.loads((folder / "example.json").read_text()),
                                  json.loads((folder / "target.json").read_text()), task)

    def test_frozen_gradebook_claims_have_different_arguments_on_the_same_bytes(self):
        plans = [self.plan("198", name) for name in ("return-only", "full-state", "interior-state")]
        self.assertEqual(len({p.claim["key"] for p in plans}), 3)
        self.assertTrue(all(p.artifacts == plans[0].artifacts for p in plans))
        argv = [dict((a.flag, a.value) for a in recipes.translate(p).arguments) for p in plans]
        self.assertEqual(argv[0]["--assume"], argv[1]["--assume"])
        self.assertNotEqual(argv[1]["--assume"], argv[2]["--assume"])
        self.assertNotEqual(argv[0]["--observe"], argv[1]["--observe"])
        self.assertEqual(argv[1]["--observe"], argv[2]["--observe"])
        for part, value in [("models", [{"path": "m", "sha256": "a" * 64}]), ("observations", ["state"])]:
            failed = recipes.translate(replace(plans[0], claim={**plans[0].claim, part: value}))
            self.assertIsInstance(failed, interfaces.Unsupported)
            self.assertIn(part, failed.reason)

    def test_checked_lemmas_bind_strategy_bytes_to_the_same_caller_claim(self):
        from targets import runtime
        folder = next(TOOLS.parent.glob("331-*"))
        example = json.loads((folder / "example.json").read_text())
        target = json.loads((folder / "target.json").read_text())
        task = next(t for t in target["tasks"] if t["id"] == "exact-recursive")
        def plan():
            return workflow.plan_task(folder, example, target, task["id"])
        checked = plan()
        path = task.pop("checkedLemmas")
        inline = plan()
        self.assertEqual(checked.claim["key"], inline.claim["key"])
        self.assertEqual(workflow.inputs_key(checked), workflow.inputs_key(inline))
        self.assertEqual(runtime._claim_file(checked, "checkedLemmas"), folder / path)
        self.assertEqual([a.value for a in recipes.translate(checked).arguments if a.flag == "--lemmas"], [path])
        self.assertFalse(any(a.flag == "--lemmas" for a in recipes.translate(inline).arguments))
        with self.assertRaises(runtime.Refused):
            runtime._claim_file(replace(checked, checkedLemmas={"path": path, "sha256": "0" * 64}), "checkedLemmas")
        task["checkedLemmas"] = "claims/missing.contract"
        self.assertIsInstance(plan(), interfaces.Unsupported)
        task.update(checkedLemmas=path, engine="jbmc")
        self.assertIsInstance(plan(), interfaces.Unsupported)

    def test_wire_versions_preserve_mixed_outcomes_and_refuse_unknown_formats(self):
        outcomes = [{"output": "a", "verdict": "verified"}, {"wire_version": 1, "output": "b", "verdict": "violation"}]
        self.assertEqual(checker_output.decode(json.dumps(outcomes), "prove"), (tuple(outcomes), None))
        for value in (False, 2, "1"):
            bad, why = checker_output.decode(json.dumps([{**outcomes[0], "wire_version": value}]), "prove")
            self.assertIsNone(bad)
            self.assertIn("wire version", why)
        inputs = [{"name": "q", "type": "int", "value": 1}]
        pair = {"verdict": "violation", "target": "RegressionPair#agree", "assert": "result", "counterexample": {"inputs": inputs}}
        outcome = {"verdict": "violation", "pair": pair}
        self.assertEqual(checker_output.solver_candidate(outcome)["inputs"], inputs)
        self.assertFalse(checker_output.equivalence_counterexamples(outcome))
        replay = {"inputs": inputs, "reproduced": True, "sides": {"two": {"values": [2, None]}, "three": {"values": [3, None]}}}
        result = checker_output.equivalence_counterexamples(outcome, replay=[replay], revisions=["two", "three"])
        self.assertEqual((result[0]["contract"], result[0]["actual"]), ("[2, null]", "[3, null]"))
        self.assertIsNone(checker_output.solver_candidate({**outcome, "pair": {**pair, "target": "Other#check"}}))

    def test_observed_states_bind_each_revision_and_the_executed_model(self):
        from targets import startup_facts
        def requested(sites):
            gap = {"id":"jdk-static-method:java.lang.System.getProperties()Ljava/util/Properties;@jdk-21",
                   "sites":sites,"treatment":"refused"}
            return startup_facts.first_root({"search":{"gaps":[gap]}})
        self.assertEqual(requested(["p.Facts.<clinit>:17","p.Facts.<clinit>:42"]), "p.Facts")
        self.assertIsNone(requested(["p.Facts.read:17"]))
        self.assertIsNone(requested(["p.Facts.<clinit>:17","p.Other.<clinit>:42"]))
        plan = self.plan("310", "same-day-observed")
        original = self.plan("310", "same-day")
        self.assertNotEqual(original.claim["key"], plan.claim["key"])
        self.assertEqual(original.artifacts, plan.artifacts)
        settings = {"processors": 2, "emptyEnvironment": True}
        scoped = replace(plan, claim={**plan.claim, "observedRuntime": settings})
        self.assertNotEqual(workflow.claim_key(scoped.claim), plan.claim["key"])
        self.assertIn(("--observed-runtime", '{"emptyEnvironment":true,"processors":2}'),
                      [(a.flag, a.value) for a in recipes.translate(scoped).arguments])
        eager = {"observedInitializers": plan.claim["observedInitializers"],
                 "observedRuntime": {**settings, "preinitializeTogether": True}}
        weak = {**plan.claim, "observedRuntime": {**settings, "weakMapValues": True}}
        self.assertIsInstance(recipes.translate(replace(plan, claim=weak)), interfaces.Unsupported)
        weak["observedRuntime"]["preinitializeTogether"] = True
        self.assertIn("weakMapValues", next(a.value for a in recipes.translate(replace(plan, claim=weak)).arguments
                                            if a.flag == "--observed-runtime"))
        src = replay_candidate.source("p.C#check(I)I", eager, [{"name": "n", "type": "int", "value": 1}], ["n"])
        self.assertLess(src.index("Class.forName("), src.index("p.C.check("))
        ordered = {**plan.claim, **eager, "observedInitializers": {"z.Root": "a" * 64, "a.Reader": "b" * 64},
                   "observedInitializerOrder": ["z.Root", "a.Reader"]}
        def ordered_flags(claim):
            return [arg.value for arg in recipes.translate(replace(plan, claim=claim)).arguments if arg.flag == "--observed-initializer"]
        self.assertEqual(ordered_flags(ordered), ["z.Root", "a.Reader"])
        self.assertEqual(ordered_flags({k: v for k, v in ordered.items() if k != "observedInitializerOrder"}), ["a.Reader", "z.Root"])
        replay = replay_candidate.source("p.C#check(I)I", ordered, [{"name": "n", "type": "int", "value": 1}], ["n"])
        self.assertLess(replay.index('"z.Root"'), replay.index('"a.Reader"'))
        swapped = {**ordered, "observedInitializerOrder": list(reversed(ordered["observedInitializerOrder"]))}
        self.assertNotEqual(workflow.claim_key(ordered), workflow.claim_key(swapped))
        for invalid in (["z.Root"], ["z.Root", "z.Root"], ["z.Root", "other.Missing"]):
            bad = {**ordered, "observedInitializerOrder": invalid}
            self.assertIsInstance(recipes.translate(replace(plan, claim=bad)), interfaces.Unsupported)
        self.assertIn("availableProcessors() != 2", src)
        self.assertIn("System.getenv().isEmpty()", src)
        self.assertIsInstance(recipes.translate(replace(original, claim={**original.claim, "observedRuntime": settings})), interfaces.Unsupported)
        recipe = recipes.translate(plan)
        name, state = next(iter(plan.claim["observedInitializers"].items()))
        model, = plan.claim["namedModels"]
        flags = {(a.flag, a.value) for a in recipe.arguments}
        self.assertTrue({("--model", model), ("--observed-initializer", name)} <= flags)
        self.assertEqual(recipe.describe()["observedInitializerStates"], {name: state})
        self.assertIsInstance(recipes.translate(replace(plan, engine="jbmc")), interfaces.Unsupported)
        classes = {"parent": {name: "a" * 64}, "fix": {name: "b" * 64}}
        ids = ["jdk-model:" + model, f"observed-initializer:before.{name}:{'a' * 64}:{state}",
               f"observed-initializer:{name}:{'b' * 64}:{state}"]
        def problem(actual):
            outcome = {"stated": {"assumptions": [{"id": i, "kind": "library", "basis": "engine"} for i in actual]}}
            return qualification.library_bindings_problem(plan, outcome, classes)
        self.assertIsNone(problem(ids))
        receipt = "e" * 64
        typed_id = "startup-charset:" + receipt
        typed = replace(plan, kind="prove", revisions=["fix"], claim={**plan.claim, "namedModels": [],
                        "observedRuntime":{"charsetLocale":"C"}, "startupPremises":[typed_id]})
        row = {"kind":"default-charset", "root":name, "classSha256":"b"*64, "stateSha256":state,
               "route":"execute initializer bytecode","receipt":receipt}
        outcome = {"startup_evidence":[row],"stated":{"assumptions":[{"id":typed_id,"kind":"library","basis":"engine"}]}}
        self.assertIsNone(qualification.library_bindings_problem(typed,outcome,classes))
        for wrong in ({"receipt":"f"*64},{"classSha256":"a"*64},{"stateSha256":"0"*64}):
            self.assertIsNotNone(qualification.library_bindings_problem(typed,{**outcome,"startup_evidence":[{**row,**wrong}]},classes))
        self.assertIsNotNone(qualification.library_bindings_problem(typed,{**outcome,"stated":{"assumptions":[]}},classes))
        for changed in [ids[1:], ids[:-1], ids + ["jdk-model:other.Model"],
                        [*ids[:2], ids[2].replace("b" * 64, "c" * 64)],
                        [*ids[:2], ids[2].replace(state, "0" * 64)]]:
            self.assertIsNotNone(problem(changed))

    def test_retry_links_budgets_and_refuses_another_source_claim(self):
        plan = self.plan("198", "full-state")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            first = executions.Execution.start(out, plan, 1)
            retry = executions.Execution.start(out, plan, 600, first.state["id"])
            self.assertNotEqual(first.state["id"], retry.state["id"])
            self.assertEqual(retry.state["retryOf"], first.state["id"])
            self.assertEqual(first.state["claimKey"], retry.state["claimKey"])
            self.assertEqual((first.state["budget"]["checkerSeconds"], retry.state["budget"]["checkerSeconds"]), (1, 600))
            other = executions.Execution.start(out, self.plan("198", "interior-state"), 600, first.state["id"])
            self.assertIsInstance(other, interfaces.Unsupported)

            # A collector on another checkout can leave the only copy in its job's outputs.
            folder = out / "examples/198-gradebook"
            fresh = replace(plan, folder=str(folder))
            receipt_dir = Path(fresh.outputs["receipts"])
            first.stage("artifacts-ready", bindingId="same-original-bytes")
            journal = Path("examples") / folder.name / receipt_dir / "executions" / first.state["id"] / "attempt.json"
            job = out / "verification/results/failed-job"
            archive = job / "outputs" / journal
            archive.parent.mkdir(parents=True)
            archive.write_bytes((first.directory / "attempt.json").read_bytes())
            (job / "result.json").write_text(json.dumps({"outputs": [{"path": journal.as_posix(), "sha256": workflow.file_sha256(archive)}]}))
            linked = executions.Execution.start(folder / receipt_dir, fresh, 90, first.state["id"])
            self.assertEqual((linked.state["retryOf"], linked.state["retryBinding"]), (first.state["id"], "same-original-bytes"))
            self.assertFalse((out / journal).exists())
            archive.write_bytes(archive.read_bytes() + b" ")
            self.assertIsInstance(executions.Execution.start(folder / receipt_dir, fresh, 90, first.state["id"]), interfaces.Unsupported)

            ids = [first.state["id"], retry.state["id"]]
            self.assertEqual(route.batch_tasks(["198", "--tasks", "a,b", "--retry-of", ",".join(ids)]), list(zip(["a", "b"], ids)))
            from unittest.mock import patch
            import example_build as build
            with patch.object(build, "run_task", side_effect=[0, 1]) as run:
                self.assertEqual(build.main(["198", "--tasks", "return-only,full-state", "--checker-seconds", "120",
                                             "--retry-of", ",".join(ids)]), 1)
            self.assertEqual([(c.kwargs["retry_of"], c.kwargs["checker_seconds"]) for c in run.call_args_list],
                             [(execution_id, 120) for execution_id in ids])
            self.assertIs(run.call_args_list[0].kwargs["shared"], run.call_args_list[1].kwargs["shared"])
            for invalid in [ids[0], ids[0] + ",bad"]:
                with self.assertRaises(ValueError):
                    route.batch_tasks(["198", "--tasks", "a,b", "--retry-of", invalid])

    def test_scalar_inputs_cannot_claim_the_identity_of_an_array(self):
        params = [{"name": "scores", "type": "int[]"}, {"name": "slot", "type": "int"}]
        inputs = [{**params[0], "value": [1]}, {**params[1], "value": {"same": 0}}]
        self.assertIn("alias", qualification.witness_problem(inputs, params, set(), [["scores", "slot"]], 3))
        expression, snapshot = replay_candidate.snapshot_assertion(r"result == \old(scores[slot])", inputs, ["scores", "slot"])
        self.assertEqual(expression, "result == originalArray0[slot]")
        self.assertIn("scores.clone()", snapshot[0])


if __name__ == "__main__":
    unittest.main()
