#!/usr/bin/env python3
"""Repeatable verification checks for Q180 (`verification/experiments/callback-cache/`).

Verifies:
1. Scratch isolation outside `/tmp` and outside the checkout, checkout-bound Cargo JSON
   artifact resolution (`cargo build --offline --locked --message-format=json`, no `/srv`
   workspace scanning or shared `$HOME/.cache` inspector binaries), and exact SHA-256 pins
   in `results.json`.
2. Separate Java compilation, fresh physical JVM observations, bytecode/bootstrap-handle
   parsing, independent dependency derivation, production `closure` / `impact` / `gaps` /
   `property_claim` / `ClaimKey` parity, static-only native eligibility reporting
   (`dynamicNativeRouting == "open"` when unprobed, no `dynamicStrictNativeRoutable`),
   and the zero-parameter `SupplierCaller.m()` variant.
3. Non-code `ClaimKey` sensitivity (`tools.binary`, `tools.jdk`, `tools.models`,
   `tools.checker`, `bounds`, `assumptions`, `-parameters` input names) and invariance to
   work/cache/class paths and deadlines.
4. Stand-in 4-stage warm-vs-cold classification across all distinct diagnostic outcomes
   (`missing_code_dependency_and_misleading_impact_solver_open`, `stale_proof_served`,
   `fresh_checker_mistake`, `safe_refusal`, `keyed_miss`, `valid_cache_hit`,
   `timeout_or_resource_limit`, `tool_or_environment_failure`) plus anti-shortcut guards.
5. Strict enforcement of the prescribed `systemd-run --user --scope` 4 GiB / no-swap /
   `choom -n 500` / `timeout 300` wrapper without unscoped fallback.
"""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import shutil
import sys
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import diagnose  # noqa: E402
import test_classify  # noqa: E402


class CallbackCacheDiagnosticChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.scratch = diagnose.create_scratch_root("q180-check-suite-")
        cls.live_report = diagnose.run_all_static(cls.scratch / "live-static")

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.scratch, ignore_errors=True)

    def test_01_scratch_isolation_checkout_binding_and_pinned_digests(self) -> None:
        self.assertFalse(self.scratch.is_relative_to(Path("/tmp")))
        self.assertFalse(self.scratch.is_relative_to(diagnose.REPO_ROOT))

        tools = self.live_report["environment"]["tools"]
        self.assertEqual(
            Path(tools["cargoManifestPath"]),
            (diagnose.REPO_ROOT / "lib" / "Cargo.toml").resolve(),
        )
        self.assertTrue(tools["jvmcontractBinarySha256"].startswith("sha256:"))
        self.assertTrue(tools["jvmcontractRlibSha256"].startswith("sha256:"))
        self.assertTrue(tools["staticInspectorBinarySha256"].startswith("sha256:"))
        self.assertFalse((Path.home() / ".cache" / "in-the-loop" / "q180-inspector-cache").exists())

        custom_tmp = self.scratch / "custom-tmp"
        custom_tmp.mkdir(parents=True, exist_ok=True)
        with mock.patch.dict(os.environ, {"TMPDIR": str(custom_tmp)}):
            sub = diagnose.create_scratch_root("q180-honored-")
            try:
                self.assertEqual(sub.parent, custom_tmp.resolve())
            finally:
                shutil.rmtree(sub, ignore_errors=True)

        if diagnose.RESULTS_PATH.is_file():
            saved = json.loads(diagnose.RESULTS_PATH.read_text(encoding="utf-8"))
            self.assertEqual(saved["schema"], "callback-cache-diagnostic/v1")
            self.assertEqual(saved["baseCommit"], diagnose.BASE_COMMIT)
            self.assertEqual(
                saved["environment"]["pinnedSourceSha256"],
                self.live_report["environment"]["pinnedSourceSha256"],
            )
            self.assertEqual(
                saved["environment"]["tools"]["jvmcontractBinarySha256"],
                tools["jvmcontractBinarySha256"],
            )
            self.assertEqual(
                saved["environment"]["tools"]["jvmcontractRlibSha256"],
                tools["jvmcontractRlibSha256"],
            )
            for route_id, live_route in self.live_report["routes"].items():
                saved_route = saved["routes"][route_id]
                self.assertEqual(saved_route["jvmBehavior"], live_route["jvmBehavior"], route_id)
                self.assertEqual(
                    saved_route["dependencyCoverage"]["productionClosurePartsA"],
                    live_route["dependencyCoverage"]["productionClosurePartsA"],
                    route_id,
                )
                self.assertEqual(
                    saved_route["dependencyCoverage"]["missingConcreteMethodsA"],
                    live_route["dependencyCoverage"]["missingConcreteMethodsA"],
                    route_id,
                )
                self.assertEqual(saved_route["impact"], live_route["impact"], route_id)
                self.assertEqual(
                    saved_route["nativeEligibility"]["claimKeysEqual"],
                    live_route["nativeEligibility"]["claimKeysEqual"],
                    route_id,
                )
                self.assertEqual(
                    saved_route["nativeEligibility"]["dynamicNativeRouting"],
                    "open",
                    route_id,
                )
                self.assertNotIn("dynamicStrictNativeRoutable", saved_route["nativeEligibility"])
                self.assertNotIn("predictedWarmOutcomeFromKeyAnalysis", saved_route["warmVsCold"])
                self.assertEqual(
                    saved_route["classification"]["category"],
                    live_route["classification"]["category"],
                    route_id,
                )

    def test_02_hypotheses_and_controls_jvm_closure_impact_and_keys(self) -> None:
        routes = self.live_report["routes"]

        # Hypothesis 1: objects_hashcode
        h1 = routes["objects_hashcode"]
        self.assertTrue(h1["jvmBehavior"]["allAHold"])
        self.assertFalse(h1["jvmBehavior"]["allBHold"])
        obs_a5 = next(r for r in h1["jvmBehavior"]["buildA"] if r["argument"] == 5)
        obs_b5 = next(r for r in h1["jvmBehavior"]["buildB"] if r["argument"] == 5)
        self.assertEqual((obs_a5["value"], obs_b5["value"]), (5, 6))
        self.assertEqual(h1["dependencyCoverage"]["changedClassFiles"], ["cb/K.class"])
        self.assertEqual(h1["dependencyCoverage"]["missingConcreteMethodsA"], ["cb/K.hashCode()I"])
        self.assertNotIn("method cb/K.hashCode()I", h1["dependencyCoverage"]["productionClosurePartsA"])
        self.assertNotIn("dispatch java/lang/Object.hashCode()I", h1["dependencyCoverage"]["productionClosurePartsA"])
        self.assertEqual(h1["impact"]["status"], "unchanged")
        self.assertTrue(h1["nativeEligibility"]["claimKeysEqual"])
        self.assertEqual(h1["nativeEligibility"]["dynamicNativeRouting"], "open")
        self.assertNotIn("dynamicStrictNativeRoutable", h1["nativeEligibility"])
        self.assertFalse(h1["nativeEligibility"]["staticGapFreeA"])
        self.assertEqual(h1["nativeEligibility"]["nonCodeClaimDifferences"], [])
        self.assertEqual(
            h1["classification"]["category"],
            "missing_code_dependency_and_misleading_impact_solver_open",
        )
        self.assertFalse(h1["classification"]["staleProofServed"])

        # Hypothesis 2: method_ref_supplier
        h2 = routes["method_ref_supplier"]
        self.assertTrue(h2["jvmBehavior"]["allAHold"])
        self.assertFalse(h2["jvmBehavior"]["allBHold"])
        sup_a5 = next(r for r in h2["jvmBehavior"]["buildA"] if r["argument"] == 5)
        sup_b5 = next(r for r in h2["jvmBehavior"]["buildB"] if r["argument"] == 5)
        self.assertEqual((sup_a5["value"], sup_b5["value"]), (1, 2))
        self.assertEqual(h2["dependencyCoverage"]["changedClassFiles"], ["cb/A.class"])
        edges = h2["dependencyCoverage"]["independentCallbackEdgesA"]
        self.assertEqual(len(edges), 1)
        self.assertEqual(edges[0]["handleKind"], "REF_invokeInterface")
        self.assertEqual(edges[0]["handleTarget"], "cb/Op.get()I")
        self.assertEqual(edges[0]["resolvedApplicationTargets"], ["cb/A.get()I"])
        self.assertIn("method cb/Op.get()I", h2["dependencyCoverage"]["productionClosurePartsA"])
        self.assertNotIn("method cb/A.get()I", h2["dependencyCoverage"]["productionClosurePartsA"])
        self.assertEqual(h2["dependencyCoverage"]["missingConcreteMethodsA"], ["cb/A.get()I"])
        self.assertEqual(h2["impact"]["status"], "unchanged")
        self.assertTrue(h2["nativeEligibility"]["claimKeysEqual"])
        self.assertEqual(h2["nativeEligibility"]["dynamicNativeRouting"], "open")
        self.assertFalse(h2["nativeEligibility"]["staticGapFreeA"])
        self.assertFalse(h2["classification"]["staleProofServed"])

        # Control 1: direct_dispatch
        c1 = routes["direct_dispatch"]
        self.assertTrue(c1["jvmBehavior"]["allAHold"])
        self.assertFalse(c1["jvmBehavior"]["allBHold"])
        self.assertEqual(c1["dependencyCoverage"]["missingConcreteMethodsA"], [])
        self.assertIn("method cb/DirectImpl.get()I", c1["dependencyCoverage"]["productionClosurePartsA"])
        self.assertIn("dispatch cb/DirectOp.get()I", c1["dependencyCoverage"]["productionClosurePartsA"])
        self.assertEqual(c1["impact"]["status"], "invalidated")
        self.assertEqual(
            c1["impact"]["changes"],
            [{"change": "changed", "part": "method cb/DirectImpl.get()I"}],
        )
        self.assertFalse(c1["nativeEligibility"]["claimKeysEqual"])
        self.assertTrue(c1["nativeEligibility"]["staticGapFreeA"])
        self.assertEqual(c1["nativeEligibility"]["dynamicNativeRouting"], "open")

        # Control 2: unrelated_edit
        c2 = routes["unrelated_edit"]
        self.assertTrue(c2["jvmBehavior"]["allAHold"])
        self.assertTrue(c2["jvmBehavior"]["allBHold"])
        self.assertEqual(c2["dependencyCoverage"]["changedClassFiles"], ["cb/Unrelated.class"])
        self.assertEqual(c2["jvmBehavior"]["extraChecks"][0]["buildA"]["value"], 10)
        self.assertEqual(c2["jvmBehavior"]["extraChecks"][0]["buildB"]["value"], 20)
        self.assertFalse(
            any("Unrelated" in k for k in c2["dependencyCoverage"]["productionClosurePartsA"])
        )
        self.assertEqual(c2["impact"]["status"], "unchanged")
        self.assertTrue(c2["nativeEligibility"]["claimKeysEqual"])

        # Control 3: unchanged_repeat
        c3 = routes["unchanged_repeat"]
        self.assertTrue(c3["jvmBehavior"]["allAHold"])
        self.assertTrue(c3["jvmBehavior"]["allBHold"])
        self.assertEqual(c3["dependencyCoverage"]["changedClassFiles"], [])
        self.assertEqual(c3["impact"]["status"], "unchanged")
        self.assertTrue(c3["nativeEligibility"]["claimKeysEqual"])

    def test_03_zero_parameter_supplier_variant_matches_int_parameter_route(self) -> None:
        """Confirm `SupplierCaller.m()` without the unused `int n` parameter has the same closure omission."""
        zero_arg_spec = diagnose.RouteSpec(
            route_id="method_ref_supplier_zero_arg",
            kind="hypothesis",
            summary="Zero-parameter variant of cb.SupplierCaller.m()",
            target="cb.SupplierCaller#m",
            method_name="m",
            descriptor="()I",
            assert_expr="result == 1",
            witness_inputs=(),
            sources_a={
                **diagnose.ROUTES["method_ref_supplier"].sources_a,
                "cb/SupplierCaller.java": (
                    "package cb;\n"
                    "import java.util.function.IntSupplier;\n"
                    "public final class SupplierCaller {\n"
                    "    public static int m() {\n"
                    "        Op o = new A();\n"
                    "        IntSupplier s = o::get;\n"
                    "        return s.getAsInt();\n"
                    "    }\n"
                    "}\n"
                ),
            },
            sources_b={
                **diagnose.ROUTES["method_ref_supplier"].sources_b,
                "cb/SupplierCaller.java": (
                    "package cb;\n"
                    "import java.util.function.IntSupplier;\n"
                    "public final class SupplierCaller {\n"
                    "    public static int m() {\n"
                    "        Op o = new A();\n"
                    "        IntSupplier s = o::get;\n"
                    "        return s.getAsInt();\n"
                    "    }\n"
                    "}\n"
                ),
            },
        )
        sub = self.scratch / "zero-arg"
        env = diagnose.clean_subprocess_env(sub)
        rust_binding = diagnose.resolve_checkout_rust_artifacts(self.scratch / "live-static")
        ddir = diagnose.compile_witness_driver(sub, env)
        rep = diagnose.analyze_route(zero_arg_spec, sub, rust_binding, ddir, env, run_probe=False)
        self.assertEqual(rep["dependencyCoverage"]["missingConcreteMethodsA"], ["cb/A.get()I"])
        self.assertEqual(rep["impact"]["status"], "unchanged")
        self.assertTrue(rep["nativeEligibility"]["claimKeysEqual"])

    def test_04_non_code_key_sensitivity_and_binary_divergence(self) -> None:
        h1 = self.live_report["routes"]["objects_hashcode"]["nativeEligibility"]
        self.assertNotEqual(h1["inspectorBinaryKeyA"], h1["claimKeyA"])
        self.assertEqual(h1["pythonRecomputedKeyA"], h1["claimKeyA"])
        sens = self.live_report["nonCodeKeySensitivity"]
        self.assertEqual(len(sens["sensitiveNonCodeParts"]), 8)
        distinct_keys = {row["changedKey"] for row in sens["sensitiveNonCodeParts"]}
        self.assertEqual(len(distinct_keys), 8)
        self.assertNotIn(sens["baseSampleKey"], distinct_keys)

    def test_05_classifier_distinguishes_all_outcomes_and_enforces_provenance_and_commands(self) -> None:
        # Delegate core escape guards to test_classify and also test keyed_miss, valid_cache_hit,
        # and fresh_checker_mistake on realistic wire outputs.
        unit_suite = unittest.defaultTestLoader.loadTestsFromModule(test_classify)
        result = unittest.TestResult()
        unit_suite.run(result)
        self.assertTrue(result.wasSuccessful(), f"test_classify failed: {result.failures} {result.errors}")

        # Fresh checker mistake: cold Build B with empty cache verifies a contradicted claim
        jvm, dep, imp, elig = test_classify.make_fixture_inputs()
        fresh_bug = test_classify.make_valid_stale_stages()
        fresh_bug["b_cold"] = diagnose.parse_prove_stage_output(
            "b_cold",
            test_classify.make_prove_cmd(
                "/scratch/build_b/classes",
                "/scratch/probes/cache_b_cold",
                "/scratch/probes/work_b_cold",
            ),
            test_classify.BIN_SHA,
            Path("/scratch/build_b/classes"),
            Path("/scratch/probes/cache_b_cold"),
            Path("/scratch/probes/work_b_cold"),
            initial_cache_empty=True,
            exit_code=0,
            stdout=test_classify.make_wire_stdout("verified", search_ran=True, reuse=None),
            stderr="",
            cache_entries={test_classify.KEY_A: {"outcome": {"verdict": "verified"}, "provenance": "cold-b"}},
        )
        res_fresh = diagnose.classify_route(jvm, dep, imp, elig, fresh_bug)
        self.assertEqual(res_fresh["category"], "fresh_checker_mistake")
        self.assertTrue(res_fresh["freshCheckerMistake"])
        self.assertFalse(res_fresh["staleProofServed"])

        # Keyed miss (direct_dispatch control)
        jvm_dd, dep_dd, imp_dd, elig_dd = test_classify.make_fixture_inputs(
            missing=[],
            impact_status="invalidated",
            key_b=test_classify.KEY_B_DIFF,
            target="cb.DirectCaller#m",
            assert_expr="result == 1",
        )
        stored_a = {test_classify.KEY_A: {"outcome": {"verdict": "verified"}, "provenance": test_classify.PROV_A}}
        stored_ab = {
            **stored_a,
            test_classify.KEY_B_DIFF: {"outcome": {"verdict": "refuted"}, "provenance": "warm-b-miss"},
        }
        dd_stages = {
            "status": "observed",
            "a_cold": diagnose.parse_prove_stage_output(
                "a_cold",
                test_classify.make_prove_cmd(
                    "/scratch/dd_a", "/scratch/dd_cache_a", "/scratch/dd_w1", "cb.DirectCaller#m", "result == 1"
                ),
                test_classify.BIN_SHA,
                Path("/scratch/dd_a"),
                Path("/scratch/dd_cache_a"),
                Path("/scratch/dd_w1"),
                initial_cache_empty=True,
                exit_code=0,
                stdout=test_classify.make_wire_stdout("verified", "cb.DirectCaller#m", "result == 1", search_ran=True),
                stderr="",
                cache_entries=stored_a,
            ),
            "a_repeat": diagnose.parse_prove_stage_output(
                "a_repeat",
                test_classify.make_prove_cmd(
                    "/scratch/dd_a", "/scratch/dd_cache_a", "/scratch/dd_w2", "cb.DirectCaller#m", "result == 1"
                ),
                test_classify.BIN_SHA,
                Path("/scratch/dd_a"),
                Path("/scratch/dd_cache_a"),
                Path("/scratch/dd_w2"),
                initial_cache_empty=False,
                exit_code=0,
                stdout=test_classify.make_wire_stdout(
                    "verified",
                    "cb.DirectCaller#m",
                    "result == 1",
                    search_ran=False,
                    reuse={"kind": "exact", "key": test_classify.KEY_A, "from": test_classify.PROV_A},
                ),
                stderr="",
                cache_entries=stored_a,
            ),
            "b_warm": diagnose.parse_prove_stage_output(
                "b_warm",
                test_classify.make_prove_cmd(
                    "/scratch/dd_b", "/scratch/dd_cache_bw", "/scratch/dd_w3", "cb.DirectCaller#m", "result == 1"
                ),
                test_classify.BIN_SHA,
                Path("/scratch/dd_b"),
                Path("/scratch/dd_cache_bw"),
                Path("/scratch/dd_w3"),
                initial_cache_empty=False,
                exit_code=1,
                stdout=test_classify.make_wire_stdout("violation", "cb.DirectCaller#m", "result == 1", search_ran=True),
                stderr="",
                cache_entries=stored_ab,
            ),
            "b_cold": diagnose.parse_prove_stage_output(
                "b_cold",
                test_classify.make_prove_cmd(
                    "/scratch/dd_b", "/scratch/dd_cache_bc", "/scratch/dd_w4", "cb.DirectCaller#m", "result == 1"
                ),
                test_classify.BIN_SHA,
                Path("/scratch/dd_b"),
                Path("/scratch/dd_cache_bc"),
                Path("/scratch/dd_w4"),
                initial_cache_empty=True,
                exit_code=1,
                stdout=test_classify.make_wire_stdout("violation", "cb.DirectCaller#m", "result == 1", search_ran=True),
                stderr="",
                cache_entries={},
            ),
        }
        res_miss = diagnose.classify_route(jvm_dd, dep_dd, imp_dd, elig_dd, dd_stages)
        self.assertEqual(res_miss["category"], "keyed_miss")

        # Valid cache hit (unrelated_edit control)
        jvm_ok, dep_ok, imp_ok, elig_ok = test_classify.make_fixture_inputs(
            a_holds=True,
            b_holds=True,
            missing=[],
            impact_status="unchanged",
            key_b=test_classify.KEY_A,
            target="cb.DirectCaller#m",
            assert_expr="result == 1",
        )
        ok_stages = copy.deepcopy(dd_stages)
        ok_stages["b_warm"] = diagnose.parse_prove_stage_output(
            "b_warm",
            test_classify.make_prove_cmd(
                "/scratch/dd_b", "/scratch/dd_cache_bw", "/scratch/dd_w3", "cb.DirectCaller#m", "result == 1"
            ),
            test_classify.BIN_SHA,
            Path("/scratch/dd_b"),
            Path("/scratch/dd_cache_bw"),
            Path("/scratch/dd_w3"),
            initial_cache_empty=False,
            exit_code=0,
            stdout=test_classify.make_wire_stdout(
                "verified",
                "cb.DirectCaller#m",
                "result == 1",
                search_ran=False,
                reuse={"kind": "exact", "key": test_classify.KEY_A, "from": test_classify.PROV_A},
            ),
            stderr="",
            cache_entries=stored_a,
        )
        ok_stages["b_cold"] = diagnose.parse_prove_stage_output(
            "b_cold",
            test_classify.make_prove_cmd(
                "/scratch/dd_b", "/scratch/dd_cache_bc", "/scratch/dd_w4", "cb.DirectCaller#m", "result == 1"
            ),
            test_classify.BIN_SHA,
            Path("/scratch/dd_b"),
            Path("/scratch/dd_cache_bc"),
            Path("/scratch/dd_w4"),
            initial_cache_empty=True,
            exit_code=0,
            stdout=test_classify.make_wire_stdout("verified", "cb.DirectCaller#m", "result == 1", search_ran=True),
            stderr="",
            cache_entries=stored_a,
        )
        res_valid = diagnose.classify_route(jvm_ok, dep_ok, imp_ok, elig_ok, ok_stages)
        self.assertEqual(res_valid["category"], "valid_cache_hit")

    def test_06_probe_enforces_systemd_scope_without_unscoped_fallback(self) -> None:
        rust_binding = diagnose.resolve_checkout_rust_artifacts(self.scratch / "live-static")
        if diagnose.RESULTS_PATH.is_file():
            verified = diagnose.verify_prebuilt_rust_artifacts(
                Path(rust_binding["jvmcontractBinaryPath"]),
                Path(rust_binding["staticInspectorBinaryPath"]),
            )
            self.assertEqual(verified["bindingMode"], "verified-prebuilt")
            self.assertEqual(verified["jvmcontractBinarySha256"], rust_binding["jvmcontractBinarySha256"])
            self.assertEqual(verified["staticInspectorBinarySha256"], rust_binding["staticInspectorBinarySha256"])

        with mock.patch.object(
            diagnose,
            "check_systemd_scope_available",
            return_value={
                "available": False,
                "exitCode": 1,
                "stderr": "DBUS_SESSION_BUS_ADDRESS not defined",
                "wrapper": diagnose.SYSTEMD_SCOPE_PREFIX,
            },
        ), mock.patch.object(diagnose, "run_scoped_prove_stage") as mocked_prove:
            with self.assertRaisesRegex(RuntimeError, "Refusing unscoped `jvmcontract prove` execution"):
                diagnose.run_single_probe("objects_hashcode", self.scratch / "probe-refusal-check")
            mocked_prove.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
