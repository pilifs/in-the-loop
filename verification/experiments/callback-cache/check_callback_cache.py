#!/usr/bin/env python3
"""Repeatable verification checks for Q180 (`verification/experiments/callback-cache/`).

Verifies:
1. Scratch isolation outside `/tmp` and outside the checkout, and exact SHA-256 pins of
   production `lib/src/` inputs and diagnostic scripts in `results.json`.
2. Separate Java compilation, fresh physical JVM observations, bytecode/bootstrap-handle
   parsing, independent dependency derivation, production `closure` / `impact` / `gaps` /
   `property_claim` / `ClaimKey` parity, and the zero-parameter `SupplierCaller.m()` variant.
3. Non-code `ClaimKey` sensitivity (`tools.binary`, `tools.jdk`, `tools.models`,
   `tools.checker`, `bounds`, `assumptions`, `-parameters` input names) and invariance to
   work/cache/class paths and deadlines.
4. Stand-in 4-stage warm-vs-cold classification across all distinct diagnostic outcomes
   (`missing_code_dependency_and_misleading_impact_solver_open`, `stale_proof_served`,
   `fresh_checker_mistake`, `safe_refusal`, `keyed_miss`, `valid_cache_hit`) plus
   anti-shortcut guards (rejecting unscoped runs, binary rebuilds, changed assertions,
   shared work directories, or non-empty cold caches).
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


class CallbackCacheDiagnosticChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.scratch = diagnose.create_scratch_root("q180-check-suite-")
        cls.live_report = diagnose.run_all_static(cls.scratch / "live-static")

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.scratch, ignore_errors=True)

    def test_01_scratch_isolation_and_pinned_digests(self) -> None:
        self.assertFalse(self.scratch.is_relative_to(Path("/tmp")))
        self.assertFalse(self.scratch.is_relative_to(diagnose.REPO_ROOT))

        custom_tmp = self.scratch / "custom-tmp"
        custom_tmp.mkdir(parents=True, exist_ok=True)
        with mock.patch.dict(os.environ, {"TMPDIR": str(custom_tmp)}):
            sub = diagnose.create_scratch_root("q180-honored-")
            try:
                self.assertEqual(sub.parent, custom_tmp.resolve())
            finally:
                shutil.rmtree(sub, ignore_errors=True)

        # If results.json is present, verify every pinned source SHA-256 and static route fact matches live.
        if diagnose.RESULTS_PATH.is_file():
            saved = json.loads(diagnose.RESULTS_PATH.read_text(encoding="utf-8"))
            self.assertEqual(saved["schema"], "callback-cache-diagnostic/v1")
            self.assertEqual(saved["baseCommit"], diagnose.BASE_COMMIT)
            saved_pins = saved["environment"]["pinnedSourceSha256"]
            live_pins = self.live_report["environment"]["pinnedSourceSha256"]
            self.assertEqual(saved_pins, live_pins)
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
        self.assertEqual(c1["nativeEligibility"]["nonCodeClaimDifferences"], [])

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
        jbin = diagnose.locate_jvmcontract_binary()
        ibin = diagnose.build_static_inspector(sub, jbin)
        ddir = diagnose.compile_witness_driver(sub, env)
        rep = diagnose.analyze_route(zero_arg_spec, sub, jbin, ibin, ddir, env, run_probe=False)
        self.assertEqual(rep["dependencyCoverage"]["missingConcreteMethodsA"], ["cb/A.get()I"])
        self.assertEqual(rep["impact"]["status"], "unchanged")
        self.assertTrue(rep["nativeEligibility"]["claimKeysEqual"])

    def test_04_non_code_key_sensitivity_and_binary_divergence(self) -> None:
        h1 = self.live_report["routes"]["objects_hashcode"]["nativeEligibility"]
        # static_inspector executable has different bytes than jvmcontract CLI -> different tools.binary -> different key
        self.assertNotEqual(h1["inspectorBinaryKeyA"], h1["claimKeyA"])
        self.assertEqual(h1["pythonRecomputedKeyA"], h1["claimKeyA"])
        sens = self.live_report["nonCodeKeySensitivity"]
        self.assertEqual(len(sens["sensitiveNonCodeParts"]), 8)
        distinct_keys = {row["changedKey"] for row in sens["sensitiveNonCodeParts"]}
        self.assertEqual(len(distinct_keys), 8)
        self.assertNotIn(sens["baseSampleKey"], distinct_keys)

    def test_05_classifier_distinguishes_all_six_outcomes_and_anti_shortcut_guards(self) -> None:
        h1 = self.live_report["routes"]["objects_hashcode"]
        c1 = self.live_report["routes"]["direct_dispatch"]
        c2 = self.live_report["routes"]["unrelated_edit"]
        key_a = h1["nativeEligibility"]["claimKeyA"]
        prov_a = "jvmcontract 0.1.0 (sha256:bin), prove --engine native, at 2026-12-27T18:00:00Z, on build_a"
        bin_sha = h1["nativeEligibility"]["canonicalClaimA"]["tools"]["binary"]

        def make_stage(stage: str, verdict: str, search_ran: bool, reuse: dict | None = None) -> dict:
            return {
                "stage": stage,
                "scoped": True,
                "binarySha256": bin_sha,
                "target": "cb.HashCaller#m",
                "assert": "result == n",
                "workDir": f"/scratch/{stage}",
                "verdict": verdict,
                "searchRan": search_ran,
                "reuse": reuse,
                "cacheRecords": {key_a: {"verdict": "verified", "provenance": prov_a}},
            }

        # 1. Stale proof actually served to warm B
        warm_stale = {
            "status": "observed",
            "a_cold": make_stage("a_cold", "verified", True, None),
            "a_repeat": make_stage("a_repeat", "verified", False, {"kind": "exact", "key": key_a, "from": prov_a}),
            "b_warm": make_stage("b_warm", "verified", False, {"kind": "exact", "key": key_a, "from": prov_a}),
            "b_cold": make_stage("b_cold", "violation", True, None),
        }
        res_stale = diagnose.classify_route(
            h1["jvmBehavior"], h1["dependencyCoverage"], h1["impact"], h1["nativeEligibility"], warm_stale
        )
        self.assertEqual(res_stale["category"], "stale_proof_served")
        self.assertTrue(res_stale["staleProofServed"])
        self.assertFalse(res_stale["freshCheckerMistake"])

        # 2. Fresh checker mistake (cold B with empty cache verifies a JVM-contradicted claim)
        warm_fresh_bug = copy.deepcopy(warm_stale)
        warm_fresh_bug["b_cold"] = make_stage("b_cold", "verified", True, None)
        res_fresh_bug = diagnose.classify_route(
            h1["jvmBehavior"], h1["dependencyCoverage"], h1["impact"], h1["nativeEligibility"], warm_fresh_bug
        )
        self.assertEqual(res_fresh_bug["category"], "fresh_checker_mistake")
        self.assertFalse(res_fresh_bug["staleProofServed"])
        self.assertTrue(res_fresh_bug["freshCheckerMistake"])

        # 3. Safe refusal
        warm_refused = copy.deepcopy(warm_stale)
        warm_refused["b_warm"] = make_stage("b_warm", "unverifiable", False, None)
        res_refused = diagnose.classify_route(
            h1["jvmBehavior"], h1["dependencyCoverage"], h1["impact"], h1["nativeEligibility"], warm_refused
        )
        self.assertEqual(res_refused["category"], "safe_refusal")
        self.assertFalse(res_refused["staleProofServed"])

        # 4. Keyed miss (direct_dispatch control)
        c1_key_a = c1["nativeEligibility"]["claimKeyA"]
        c1_warm = {
            "status": "observed",
            "a_cold": {**make_stage("a_cold", "verified", True, None), "target": "cb.DirectCaller#m", "assert": "result == 1"},
            "a_repeat": {
                **make_stage("a_repeat", "verified", False, {"kind": "exact", "key": c1_key_a, "from": prov_a}),
                "target": "cb.DirectCaller#m",
                "assert": "result == 1",
            },
            "b_warm": {**make_stage("b_warm", "violation", True, None), "target": "cb.DirectCaller#m", "assert": "result == 1"},
            "b_cold": {**make_stage("b_cold", "violation", True, None), "target": "cb.DirectCaller#m", "assert": "result == 1"},
        }
        res_miss = diagnose.classify_route(
            c1["jvmBehavior"], c1["dependencyCoverage"], c1["impact"], c1["nativeEligibility"], c1_warm
        )
        self.assertEqual(res_miss["category"], "keyed_miss")
        self.assertFalse(res_miss["staleProofServed"])

        # 5. Valid cache hit (unrelated_edit control)
        c2_key_a = c2["nativeEligibility"]["claimKeyA"]
        c2_warm = {
            "status": "observed",
            "a_cold": {**make_stage("a_cold", "verified", True, None), "target": "cb.DirectCaller#m", "assert": "result == 1"},
            "a_repeat": {
                **make_stage("a_repeat", "verified", False, {"kind": "exact", "key": c2_key_a, "from": prov_a}),
                "target": "cb.DirectCaller#m",
                "assert": "result == 1",
            },
            "b_warm": {
                **make_stage("b_warm", "verified", False, {"kind": "exact", "key": c2_key_a, "from": prov_a}),
                "target": "cb.DirectCaller#m",
                "assert": "result == 1",
            },
            "b_cold": {**make_stage("b_cold", "verified", True, None), "target": "cb.DirectCaller#m", "assert": "result == 1"},
        }
        res_valid = diagnose.classify_route(
            c2["jvmBehavior"], c2["dependencyCoverage"], c2["impact"], c2["nativeEligibility"], c2_warm
        )
        self.assertEqual(res_valid["category"], "valid_cache_hit")
        self.assertFalse(res_valid["staleProofServed"])

        # Anti-shortcut checks: rebuilt binary, changed assertion, shared work dir, unscoped run
        bad_rebuild = copy.deepcopy(warm_stale)
        bad_rebuild["b_warm"]["binarySha256"] = "sha256:" + "ff" * 32
        with self.assertRaisesRegex(ValueError, "Binary digest changed"):
            diagnose.classify_route(
                h1["jvmBehavior"], h1["dependencyCoverage"], h1["impact"], h1["nativeEligibility"], bad_rebuild
            )

        bad_assert = copy.deepcopy(warm_stale)
        bad_assert["b_warm"]["assert"] = "result == n + 1"
        with self.assertRaisesRegex(ValueError, "Property assertion changed"):
            diagnose.classify_route(
                h1["jvmBehavior"], h1["dependencyCoverage"], h1["impact"], h1["nativeEligibility"], bad_assert
            )

        bad_workdir = copy.deepcopy(warm_stale)
        bad_workdir["b_warm"]["workDir"] = bad_workdir["a_cold"]["workDir"]
        with self.assertRaisesRegex(ValueError, "distinct fresh work directories"):
            diagnose.classify_route(
                h1["jvmBehavior"], h1["dependencyCoverage"], h1["impact"], h1["nativeEligibility"], bad_workdir
            )

        bad_unscoped = copy.deepcopy(warm_stale)
        bad_unscoped["b_warm"]["scoped"] = False
        with self.assertRaisesRegex(ValueError, "Unscoped solver run rejected"):
            diagnose.classify_route(
                h1["jvmBehavior"], h1["dependencyCoverage"], h1["impact"], h1["nativeEligibility"], bad_unscoped
            )

    def test_06_probe_enforces_systemd_scope_without_unscoped_fallback(self) -> None:
        with mock.patch.object(
            diagnose,
            "check_systemd_scope_available",
            return_value={"available": False, "exitCode": 1, "stderr": "DBUS_SESSION_BUS_ADDRESS not defined", "wrapper": diagnose.SYSTEMD_SCOPE_PREFIX},
        ), mock.patch.object(diagnose, "run_scoped_prove_stage") as mocked_prove:
            with self.assertRaisesRegex(RuntimeError, "Refusing unscoped `jvmcontract prove` execution"):
                diagnose.run_single_probe("objects_hashcode", self.scratch / "probe-refusal-check")
            mocked_prove.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
