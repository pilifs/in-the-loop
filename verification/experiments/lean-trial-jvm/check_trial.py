#!/usr/bin/env python3
"""Fast invariant and unit checks for `verification/experiments/lean-trial-jvm/`.

Named `check_trial.py` (rather than `test_*.py`) so the shared test inventory
`lib/tests/costs.json` remains untouched per the Q114-Q118 trial rules.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import run_trial

HERE = Path(__file__).resolve().parent


class ClassifierAndSampleTests(unittest.TestCase):
    def test_deterministic_sample_invariants(self) -> None:
        s1 = run_trial.build_deterministic_sample()
        s2 = run_trial.build_deterministic_sample()
        self.assertEqual(s1["inputs_sha256"], s2["inputs_sha256"])
        self.assertEqual(s1["inputs"], s2["inputs"])
        self.assertEqual(s1["total_unique_inputs"], 451)
        self.assertEqual(
            s1["inputs_sha256"],
            "00082bcf2758ecb007749beaa59b315f930e23275a9f83416d3b2f6bf28d0499",
        )
        for required in [
            run_trial.I64_MIN,
            -2_400_001,
            -2_400_000,
            -1,
            0,
            1,
            run_trial.I64_MAX,
        ]:
            self.assertIn(required, s1["inputs"])
        self.assertNotIn(run_trial.UNSAMPLED_CONTROL_POINT, s1["inputs"])
        self.assertEqual(s1["strata_counts"]["shared_required"], 7)
        self.assertEqual(s1["strata_counts"]["cycle_boundary_neighbours"], 188)
        self.assertEqual(s1["strata_counts"]["deterministic_seeded"], 256)
        self.assertEqual(sum(s1["seeded_mode_counts"].values()), 256)

    def test_sampling_bounds_math_and_exact_count(self) -> None:
        b = run_trial.sampling_bounds(451, 256)
        self.assertEqual(b["domain_size"], str(1 << 64))
        self.assertEqual(b["tested_distinct_inputs"], 451)
        self.assertIn("451 / 2^64", b["non_extrapolation_notice"])
        self.assertNotIn("385", b["non_extrapolation_notice"])
        self.assertIn("2^64 - 451 + 1", b["deterministic_worst_case_lower_bound"]["guaranteed_min_lost_inputs_caught_adversarially"])
        hyp = b["hypothetical_iid_uniform_reference"]
        self.assertAlmostEqual(
            hyp["exact_min_lost_fraction_for_95pct_catch"],
            round(-run_trial.math.expm1(run_trial.math.log(0.05) / 256), 6),
        )
        self.assertGreater(
            hyp["exact_min_lost_fraction_for_99pct_catch"],
            hyp["exact_min_lost_fraction_for_95pct_catch"],
        )
        self.assertLess(hyp["catch_prob_single_arbitrary_input"], 1e-15)

    def test_direct_classifier_distinguishes_all_outcomes_and_rejects_empty_or_contradictory(self) -> None:
        base_meta = {
            "total_inputs": 451,
            "unknown_count": 0,
            "has_room_without_transcript": True,
            "observed_branch": "fallback_zero_origin",
        }
        base_jvm = {
            "counts": {
                "has_rust_tsv": True,
                "sampled_inputs": 451,
                "rust_rows_verified": 451,
                "ref_admitted": 451,
                "cand_accepted": 451,
                "cand_reconstructed": 451,
                "cand_mismatches": 0,
                "sat_admitted": 451,
                "sat_valid_no_wrap": 451,
                "confirmed_lost_inputs": 0,
                "internal_contradictions": 0,
                "unconfirmed_witness_losses": 0,
                "wrong_reconstructions": 0,
                "timeout_or_unknown": 0,
            }
        }
        # 1. Ordinary sample agreement
        c_ok = run_trial.classify_direct_run(
            expected_branch="fallback_zero_origin",
            rust_meta=base_meta,
            jvm_ref=base_jvm,
        )
        self.assertEqual(c_ok["category"], "SAMPLE_AGREEMENT")

        # 2. Empty / missing TSV (reference-only or zero SAT admissions) -> INCONCLUSIVE_RUN, never SAMPLE_AGREEMENT!
        c_empty = run_trial.classify_direct_run(
            expected_branch="fallback_zero_origin",
            rust_meta={"total_inputs": 1, "unknown_count": 0, "observed_branch": "fallback_zero_origin"},
            jvm_ref={
                "counts": {
                    "has_rust_tsv": False,
                    "sampled_inputs": 1,
                    "rust_rows_verified": 0,
                    "ref_admitted": 1,
                    "cand_accepted": 0,
                    "cand_reconstructed": 0,
                    "sat_admitted": 0,
                    "sat_valid_no_wrap": 0,
                    "confirmed_lost_inputs": 0,
                    "unconfirmed_witness_losses": 0,
                    "wrong_reconstructions": 0,
                    "timeout_or_unknown": 0,
                }
            },
        )
        self.assertEqual(c_empty["category"], "INCONCLUSIVE_RUN")
        self.assertEqual(c_empty["subkind"], "incomplete_comparison")

        # 3. Evaluator-vs-solver contradiction (cand_ok=1 yet sat=UNSAT)
        c_contra = run_trial.classify_direct_run(
            expected_branch="fallback_zero_origin",
            rust_meta=base_meta,
            jvm_ref={"counts": {**base_jvm["counts"], "internal_contradictions": 1}},
        )
        self.assertEqual(c_contra["category"], "WRONG_RUST_ANSWER")
        self.assertEqual(c_contra["subkind"], "evaluator_solver_contradiction")

        # 4. Candidate word mismatch despite valid SAT witness
        c_cand_bad = run_trial.classify_direct_run(
            expected_branch="fallback_zero_origin",
            rust_meta=base_meta,
            jvm_ref={"counts": {**base_jvm["counts"], "cand_mismatches": 1, "cand_accepted": 450}},
        )
        self.assertEqual(c_cand_bad["category"], "WRONG_RUST_ANSWER")
        self.assertEqual(c_cand_bad["subkind"], "candidate_evaluation_mismatch")

        # 5. Confirmed lost input & wrong reconstruction
        c_lost = run_trial.classify_direct_run(
            expected_branch="fallback_zero_origin",
            rust_meta=base_meta,
            jvm_ref={"counts": {**base_jvm["counts"], "confirmed_lost_inputs": 451, "sat_admitted": 0, "sat_valid_no_wrap": 0}},
        )
        self.assertEqual(c_lost["category"], "WRONG_RUST_ANSWER")
        self.assertEqual(c_lost["subkind"], "confirmed_lost_input")

        c_wrap = run_trial.classify_direct_run(
            expected_branch="fallback_zero_origin",
            rust_meta=base_meta,
            jvm_ref={"counts": {**base_jvm["counts"], "wrong_reconstructions": 1}},
        )
        self.assertEqual(c_wrap["subkind"], "wrong_reconstruction_or_wrap")

        # 6. Unconfirmed witness loss
        c_unc = run_trial.classify_direct_run(
            expected_branch="fallback_zero_origin",
            rust_meta=base_meta,
            jvm_ref={"counts": {**base_jvm["counts"], "unconfirmed_witness_losses": 1}},
        )
        self.assertEqual(c_unc["category"], "UNCONFIRMED_WITNESS_LOSS")

        # 7. Missed optimization (wrong branch)
        c_branch = run_trial.classify_direct_run(
            expected_branch="ordinary_direct",
            rust_meta=base_meta,
            jvm_ref=base_jvm,
        )
        self.assertEqual(c_branch["category"], "MISSED_OPTIMIZATION")

        # 8. Inconclusive run (digest mismatch & solver timeout)
        c_dig = run_trial.classify_direct_run(
            expected_branch="fallback_zero_origin",
            rust_meta=base_meta,
            jvm_ref=base_jvm,
            digest_ok=False,
        )
        self.assertEqual(c_dig["subkind"], "digest_mismatch")

        c_to = run_trial.classify_direct_run(
            expected_branch="fallback_zero_origin",
            rust_meta={**base_meta, "unknown_count": 10},
            jvm_ref={"counts": {**base_jvm["counts"], "timeout_or_unknown": 10}},
        )
        self.assertEqual(c_to["subkind"], "solver_timeout_or_budget")

    def test_caller_classifier_requires_real_jvm_verification_and_checks_vacuity(self) -> None:
        # Violation with empty witness_args or jvm_witness_refutes=None -> INCONCLUSIVE_RUN (never SAMPLE_AGREEMENT!)
        self.assertEqual(
            run_trial.classify_caller_run(
                expected_verdict="violation",
                expect_cycles_engaged=True,
                caller_result={"verdict": "violation", "native": {"cycles": [86400000]}, "witness_args": []},
                jvm_witness_refutes=None,
            )["subkind"],
            "missing_real_jvm_witness_verification",
        )
        self.assertEqual(
            run_trial.classify_caller_run(
                expected_verdict="violation",
                expect_cycles_engaged=True,
                caller_result={"verdict": "violation", "native": {"cycles": [86400000]}, "witness_args": ["-1"], "found_witness_args": ["-2000"]},
                jvm_witness_refutes=True,
                jvm_found_witness_refutes=None,
            )["subkind"],
            "missing_real_jvm_found_witness_verification",
        )
        # Unexpected violation when expected_verdict='verified' MUST still require JVM replay first!
        self.assertEqual(
            run_trial.classify_caller_run(
                expected_verdict="verified",
                expect_cycles_engaged=True,
                caller_result={"verdict": "violation", "native": {"cycles": [86400000]}, "witness_args": ["-1"]},
                jvm_witness_refutes=None,
            )["subkind"],
            "missing_real_jvm_witness_verification",
        )
        self.assertEqual(
            run_trial.classify_caller_run(
                expected_verdict="verified",
                expect_cycles_engaged=True,
                caller_result={"verdict": "violation", "native": {"cycles": [86400000]}, "witness_args": ["-1"]},
                jvm_witness_refutes=False,
            )["subkind"],
            "unconfirmed_on_real_jvm",
        )
        self.assertEqual(
            run_trial.classify_caller_run(
                expected_verdict="verified",
                expect_cycles_engaged=True,
                caller_result={"verdict": "violation", "native": {"cycles": [86400000]}, "witness_args": ["-1"]},
                jvm_witness_refutes=True,
            )["subkind"],
            "expectation_mismatch_jvm_confirmed_violation",
        )
        # Vacuous verified -> WRONG_RUST_ANSWER / vacuous_proof
        self.assertEqual(
            run_trial.classify_caller_run(
                expected_verdict="verified",
                expect_cycles_engaged=True,
                caller_result={"verdict": "verified", "vacuous": "no input reaches call", "native": {"cycles": [3024000000]}},
            )["subkind"],
            "vacuous_proof",
        )
        # False proof
        self.assertEqual(
            run_trial.classify_caller_run(
                expected_verdict="violation",
                expect_cycles_engaged=True,
                caller_result={"verdict": "verified", "native": {"cycles": [3024000000]}},
            )["subkind"],
            "false_proof",
        )
        # Bypassed cycle rule (confirmed on JVM, but empty cycles)
        self.assertEqual(
            run_trial.classify_caller_run(
                expected_verdict="violation",
                expect_cycles_engaged=True,
                caller_result={"verdict": "violation", "native": {"cycles": []}, "witness_args": ["-2400000"]},
                jvm_witness_refutes=True,
            )["subkind"],
            "caller_bypassed_cycle_rule",
        )

    def test_java_reference_rejects_empty_and_duplicate_tsv_and_flags_bad_cand_word(self) -> None:
        base = run_trial.scratch_base()
        base.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=base) as td:
            tdir = Path(td)
            classes = tdir / "classes"
            classes.mkdir()
            subprocess.run(
                ["javac", "-proc:none", "-d", str(classes), str(HERE / "CycleReference.java")],
                check=True,
            )
            inp = tdir / "inputs.txt"
            inp.write_text("-1\n0\n", encoding="utf-8")

            # 0. Reference-only mode (no --rust-tsv) must emit valid JSON!
            p_ref_only = subprocess.run(
                [
                    "java", "-Xmx256m", "-cp", str(classes), "CycleReference", "reference",
                    "--size", "3", "--unit-size", "2", "--offset", "0",
                    "--inputs-file", str(inp),
                ],
                capture_output=True, text=True, check=True,
            )
            doc_ref_only = json.loads(p_ref_only.stdout)
            self.assertFalse(doc_ref_only["counts"]["has_rust_tsv"])
            self.assertEqual(doc_ref_only["counts"]["sampled_inputs"], 2)

            # 1. Empty TSV -> non-zero failure
            empty_tsv = tdir / "empty.tsv"
            empty_tsv.write_text("", encoding="utf-8")
            p_empty = subprocess.run(
                [
                    "java", "-cp", str(classes), "CycleReference", "reference",
                    "--size", "3", "--unit-size", "2", "--offset", "0",
                    "--inputs-file", str(inp), "--rust-tsv", str(empty_tsv),
                ],
                capture_output=True, text=True,
            )
            self.assertNotEqual(p_empty.returncode, 0)
            self.assertIn("row count mismatch", p_empty.stderr)

            # 2. Duplicate TSV row -> non-zero failure
            dup_tsv = tdir / "dup.tsv"
            row_m1 = "-1\t1\t-1\tSAT\t-1\t2\t1\t-1\tUNIQUE\t0\t0\t-1537228672809129302\t1537228672809129301\n"
            dup_tsv.write_text(row_m1 + row_m1, encoding="utf-8")
            p_dup = subprocess.run(
                [
                    "java", "-cp", str(classes), "CycleReference", "reference",
                    "--size", "3", "--unit-size", "2", "--offset", "0",
                    "--inputs-file", str(inp), "--rust-tsv", str(dup_tsv),
                ],
                capture_output=True, text=True,
            )
            self.assertNotEqual(p_dup.returncode, 0)
            self.assertIn("duplicate Rust TSV row", p_dup.stderr)

            # 3. Wrong cand_word with valid SAT witness -> recorded in cand_mismatches & first_mismatches!
            bad_cand_tsv = tdir / "bad_cand.tsv"
            bad_m1 = "-1\t1\t999\tSAT\t-1\t2\t1\t-1\tUNIQUE\t0\t0\t-1537228672809129302\t1537228672809129301\n"
            ok_0 = "0\t1\t0\tSAT\t0\t0\t0\t0\tUNIQUE\t0\t0\t-1537228672809129302\t1537228672809129301\n"
            bad_cand_tsv.write_text(bad_m1 + ok_0, encoding="utf-8")
            p_bad = subprocess.run(
                [
                    "java", "-cp", str(classes), "CycleReference", "reference",
                    "--size", "3", "--unit-size", "2", "--offset", "0",
                    "--inputs-file", str(inp), "--rust-tsv", str(bad_cand_tsv),
                ],
                capture_output=True, text=True, check=True,
            )
            doc_bad = json.loads(p_bad.stdout)
            self.assertEqual(doc_bad["counts"]["cand_mismatches"], 1)
            self.assertEqual(len(doc_bad["first_mismatches"]), 1)
            self.assertEqual(doc_bad["first_mismatches"][0]["x"], "-1")

    def test_saved_results_json_invariants_and_freshness(self) -> None:
        env_res = os.environ.get("LEAN_TRIAL_JVM_RESULTS")
        results_path = Path(env_res) if env_res else (HERE / "results.json")
        if not results_path.exists():
            self.skipTest("results.json not generated yet")
        doc = json.loads(results_path.read_text(encoding="utf-8"))
        self.assertEqual(doc["schema"], "lean-trial-jvm/v2")
        self.assertEqual(doc["question"], "Q118")
        self.assertTrue(doc["revision_equivalence"]["all_inputs_identical_to_trial_revision"])
        self.assertIn(
            "verification/experiments/lean-trial-jvm/run_trial.py",
            doc["evidence_lock"]["source_sha256"],
        )

        fresh = run_trial.verify_evidence_freshness(doc, check_live_tools=True)
        self.assertEqual(fresh["status"], "FRESH")

        run_trial.scratch_base().mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=run_trial.scratch_base()) as f:
            f.write("// changed run_trial.py\n")
            f.flush()
            stale = run_trial.verify_evidence_freshness(
                doc,
                file_overrides={"verification/experiments/lean-trial-jvm/run_trial.py": Path(f.name)},
            )
            self.assertEqual(stale["status"], "STALE_EVIDENCE")
            self.assertEqual(stale["classification"]["category"], "INCONCLUSIVE_RUN")

        n = doc["sample"]["total_unique_inputs"]
        self.assertEqual(n, 451)

        if doc.get("probe_status") == "OPEN_UNAVAILABLE_4G_CGROUP_SCOPE":
            self.assertEqual(
                doc["probe_classification"]["category"],
                "INCONCLUSIVE_RUN",
            )
            self.assertEqual(
                doc["probe_classification"]["subkind"],
                "unavailable_4g_cgroup_scope",
            )
            self.assertIn("MemoryMax=4G", doc["required_capped_invocation"])
            jref = doc["jvm_reference_only"]
            self.assertEqual(jref["offset_0"]["counts"]["ref_admitted"], 451)
            self.assertEqual(jref["offset_i64_max"]["counts"]["ref_admitted"], 451)
            self.assertTrue(jref["offset_i64_max"]["shape"]["falls_back_to_zero"])
            three = jref["caller_observations"]["whole_three_point_check"]
            self.assertEqual([r["millis"] for r in three], [-2_400_001, -2_400_000, -1])
            self.assertEqual([r["upToTwelve"] for r in three], [True, True, True])
            self.assertEqual([r["twelveIsLater"] for r in three], [True, False, False])
            return

        self.assertEqual(doc.get("probe_status"), "COMPLETE")
        dc = doc["direct_comparison"]
        prod0 = dc["production_untouched_cycles_rs"]["offset_0"]
        prodm = dc["production_untouched_cycles_rs"]["offset_i64_max"]
        self.assertEqual(prod0["classification"]["category"], "SAMPLE_AGREEMENT")
        self.assertEqual(prodm["classification"]["category"], "SAMPLE_AGREEMENT")
        self.assertEqual(prod0["rust_probe"]["cycles_fresh_bits"], 62)
        self.assertEqual(prod0["rust_probe"]["p_fresh_bits"], 2)
        self.assertEqual(prod0["rust_probe"]["r_fresh_bits"], 1)
        self.assertEqual(prod0["rust_probe"]["p_signed_places"], 3)
        self.assertEqual(prod0["rust_probe"]["r_signed_places"], 2)

        tr_max = dc["production_traced_cycles_rs"]["offset_i64_max"]["rust_probe"]["cycled_trace"]
        self.assertEqual([e["branch"] for e in tr_max], ["fallback_zero_origin", "ordinary_direct"])

        mut_max = dc["mutated_no_origin_guard"]["offset_i64_max"]
        self.assertEqual(mut_max["classification"]["category"], "WRONG_RUST_ANSWER")
        self.assertEqual(mut_max["classification"]["subkind"], "confirmed_lost_input")
        self.assertEqual(mut_max["jvm_reference"]["counts"]["confirmed_lost_inputs"], n)
        self.assertEqual(mut_max["rust_probe"]["any_input_admitted"], "UNSAT")
        self.assertEqual(mut_max["rust_probe"]["cycles_fresh_bits"], 63)

        # Whole.java three-point JVM values: [true, true, true] and [true, false, false]
        three = doc["caller_comparison"]["jvm_direct_observations"]["whole_three_point_check"]
        self.assertEqual([r["millis"] for r in three], [-2_400_001, -2_400_000, -1])
        self.assertEqual([r["upToTwelve"] for r in three], [True, True, True])
        self.assertEqual([r["twelveIsLater"] for r in three], [True, False, False])

        # Verify both shrunk (-1) and unshrunk found (-2000) witnesses were replayed on real JVM
        prod_by_label = {
            c["label"]: c for c in doc["caller_comparison"]["production_checks"]
        }
        w_all = prod_by_label["prod_whole_twelveIsLater_all"]
        self.assertTrue(w_all["real_jvm_replay"]["jvm_refutes_full_claim"])
        self.assertIsNotNone(w_all["real_jvm_found_replay"])
        self.assertTrue(w_all["real_jvm_found_replay"]["jvm_refutes_full_claim"])
        # Verify pinned `result != true` replay has jvm_refutes_full_claim == True (no conflict!)
        w_reach = prod_by_label["prod_twelveIsLater_reaches_jvm_at_-2400001"]
        self.assertTrue(w_reach["real_jvm_replay"]["jvm_method_return"])
        self.assertFalse(w_reach["real_jvm_replay"]["jvm_assertion_holds"])
        self.assertTrue(w_reach["real_jvm_replay"]["jvm_refutes_full_claim"])

        mut_by_label = {
            c["label"]: c for c in doc["caller_comparison"]["mutated_no_origin_guard_checks"]
        }
        self.assertEqual(
            mut_by_label["mut_whole_twelveIsLater_all"]["classification"]["subkind"],
            "false_proof",
        )
        self.assertEqual(
            mut_by_label["mut_narrow_guard_bypasses_cycles_at_-2400000"]["classification"]["subkind"],
            "caller_bypassed_cycle_rule",
        )

        ctrls = doc["distinguishing_controls"]
        self.assertEqual(
            ctrls["contradiction_cand_ok_sat_unsat"]["classification"]["subkind"],
            "evaluator_solver_contradiction",
        )
        self.assertEqual(
            ctrls["contradiction_cand_ok_sat_unsat"]["jvm_reference"]["counts"]["confirmed_lost_inputs"],
            0,
        )
        self.assertEqual(
            ctrls["contradiction_cand_ok_sat_unsat"]["jvm_reference"]["counts"]["internal_contradictions"],
            1,
        )


if __name__ == "__main__":
    unittest.main()
