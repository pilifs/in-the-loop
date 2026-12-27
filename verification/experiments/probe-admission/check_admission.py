#!/usr/bin/env python3
"""Permitted quick check suite for Q141 (`verification/experiments/probe-admission/check_admission.py`).

Intentionally named `check_admission.py` (not `test_*.py`) so shared test inventories
(`lib/tests/costs.json`) remain untouched. Runs in < 3 seconds and < 256 MiB using only Python
and the local JDK (`javac` / `java -Xmx256m`), never launching an unscoped Cargo or SAT probe.
"""

from __future__ import annotations

import copy
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

EXPERIMENT_DIR = Path(__file__).resolve().parent
REPO_ROOT = EXPERIMENT_DIR.parents[2]
if str(EXPERIMENT_DIR) not in sys.path:
    sys.path.insert(0, str(EXPERIMENT_DIR))

import admission_core  # noqa: E402
import run_admission  # noqa: E402


class ProbeAdmissionQuickChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._cache_base = run_admission.default_cache_root()
        cls._tmp = tempfile.TemporaryDirectory(dir=cls._cache_base, prefix="quick-check-")
        cls.work = Path(cls._tmp.name)
        cls.fixture_info = run_admission.compile_java_fixtures(cls.work / "classes")
        cls.classes_dir = Path(cls.fixture_info["classes_dir"])
        cls.oracle_dir = Path(cls.fixture_info["oracle_dir"])

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def test_java_fixture_digest_and_real_jvm_guard_oracle(self) -> None:
        self.assertTrue(
            self.fixture_info["matches_expected_rel8_whole_class_sha256"],
            self.fixture_info,
        )
        r15 = run_admission.run_jvm_guard_oracle(
            self.classes_dir, self.oracle_dir, "broad_calendar_range", "15"
        )
        self.assertEqual(r15["typed_i64_str"], "15")
        self.assertEqual(r15["u64_hex"], "0x000000000000000f")
        self.assertTrue(r15["guard_holds"])
        self.assertTrue(r15["up_to_twelve"])
        self.assertTrue(r15["twelve_is_later"])
        self.assertIsNone(r15["refuting_jvm_witness_up_to_twelve"])
        self.assertEqual(r15["refuting_jvm_witness_twelve_is_later"], "-1")

        r_neg = run_admission.run_jvm_guard_oracle(
            self.classes_dir, self.oracle_dir, "negative_non_i32_range", "-35184372188832"
        )
        self.assertEqual(r_neg["typed_i64_str"], "-35184372188832")
        self.assertEqual(r_neg["u64_hex"], "0xffffdffffffe7960")
        self.assertEqual(r_neg["lsb_first_bits"][63], 1)
        self.assertTrue(r_neg["guard_holds"])
        self.assertTrue(r_neg["up_to_twelve"])

    def test_64bit_twos_complement_query_polarity_and_control_only_labeling(self) -> None:
        param_lits = list(range(10, 74))
        for val, expected_hex in [
            (0, "0x0000000000000000"),
            (15, "0x000000000000000f"),
            (-1, "0xffffffffffffffff"),
            (-35_184_372_188_832, "0xffffdffffffe7960"),
            (-(1 << 63), "0x8000000000000000"),
            ((1 << 63) - 1, "0x7fffffffffffffff"),
        ]:
            self.assertEqual(admission_core.format_u64_hex(val), expected_hex)
            eq_lits = admission_core.build_equality_assumptions(param_lits, val)
            self.assertEqual(len(eq_lits), 64)
            u = val & admission_core.MASK_64
            for k in range(64):
                want_pos = ((u >> k) & 1) == 1
                self.assertEqual(eq_lits[k], param_lits[k] if want_pos else -param_lits[k])

            flipped_msb = admission_core.build_equality_assumptions(
                param_lits, val, flip_polarity_bit=63
            )
            self.assertEqual(flipped_msb[63], -eq_lits[63])
            self.assertEqual(flipped_msb[:63], eq_lits[:63])

        # Flipping bit 63 on +15 under BROAD_GUARD produces a control query outside `--assume`
        # and MUST report `CONTROL_QUERY_ONLY` (`control_query_outside_guard`), never `SURPRISING_LOST_INPUT`!
        pkt = admission_core.build_captured_cycled_packet(
            assume_text=run_admission.BROAD_GUARD, probe_witness_i64=15
        )
        res_msb = admission_core.evaluate_packet_in_python(pkt, flip_polarity_bit=63)
        self.assertEqual(res_msb["category"], "CONTROL_QUERY_ONLY")
        self.assertEqual(res_msb["subkind"], "control_query_outside_guard")
        self.assertTrue(res_msb["control_only"])

        res_lsb = admission_core.evaluate_packet_in_python(pkt, flip_polarity_bit=0)
        self.assertEqual(res_lsb["category"], "CONTROL_QUERY_ONLY")
        self.assertEqual(res_lsb["subkind"], "control_query_sat")
        self.assertTrue(res_lsb["control_only"])

    def test_unconditional_packet_identity_linkage_and_slot_consistency(self) -> None:
        base_pkt = admission_core.build_captured_cycled_packet(alternative_two_encodings=True)
        self.assertEqual(
            admission_core.evaluate_packet_in_python(base_pkt)["category"],
            "ADMITTED_BY_DECIDING_PASS",
        )

        # Every single one of these 13 corruptions must be refused BEFORE solver access,
        # WITHOUT passing `expected_pass_id`!
        def corrupt_is_deciding(p: dict) -> None:
            p["passes"][1]["is_deciding_pass"] = False

        def corrupt_wanted_restart(p: dict) -> None:
            p["passes"][1]["wanted_restart"] = "again"

        def corrupt_pass_verdict(p: dict) -> None:
            p["passes"][1]["pass_verdict"] = "Unverifiable"

        def corrupt_check_id(p: dict) -> None:
            p["passes"][1]["check_id"] = 99

        def corrupt_is_probe_flag(p: dict) -> None:
            p["passes"][1]["is_vacuity_probe_check"] = True

        def corrupt_slot_descriptor(p: dict) -> None:
            p["passes"][1]["input_slots"][0]["descriptor"] = "D"

        def corrupt_slot_32_lits(p: dict) -> None:
            p["passes"][1]["input_slots"][0]["param_lits"] = p["passes"][1]["input_slots"][0][
                "param_lits"
            ][:32]

        def corrupt_probe_check_id(p: dict) -> None:
            p["vacuity_probe"]["probe_check_id"] = 1

        def corrupt_probe_sha(p: dict) -> None:
            p["vacuity_probe"]["probe_harness_sha256"] = "f" * 64

        def corrupt_probe_verdict(p: dict) -> None:
            p["vacuity_probe"]["verdict"] = "Pending"
            p["checks"][1]["final_verdict"] = "Pending"

        def corrupt_unaccounted_paths(p: dict) -> None:
            p["passes"][1]["unaccounted_paths"] = 1

        def corrupt_complete_coverage(p: dict) -> None:
            p["passes"][1]["complete_path_coverage"] = False

        def corrupt_main_check_deciding_list(p: dict) -> None:
            p["checks"][0]["deciding_pass_ids"] = ["check-1-pass-1", "check-1-pass-2"]

        mutations = [
            ("is_deciding_pass_false", corrupt_is_deciding),
            ("wanted_restart_present", corrupt_wanted_restart),
            ("pass_verdict_unverifiable", corrupt_pass_verdict),
            ("check_id_mismatch", corrupt_check_id),
            ("is_vacuity_probe_true", corrupt_is_probe_flag),
            ("slot_descriptor_double", corrupt_slot_descriptor),
            ("slot_32_literals", corrupt_slot_32_lits),
            ("probe_check_id_collision", corrupt_probe_check_id),
            ("probe_sha_mismatch", corrupt_probe_sha),
            ("probe_verdict_pending", corrupt_probe_verdict),
            ("unaccounted_paths_nonzero", corrupt_unaccounted_paths),
            ("incomplete_path_coverage", corrupt_complete_coverage),
            ("main_check_deciding_list_mismatch", corrupt_main_check_deciding_list),
        ]

        for label, fn in mutations:
            mut_pkt = copy.deepcopy(base_pkt)
            fn(mut_pkt)
            res = admission_core.evaluate_packet_in_python(mut_pkt)
            self.assertEqual(
                res["category"],
                "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
                f"mutation {label!r} was not refused: {res}",
            )

    def test_false_production_verdict_is_withheld_without_external_jvm_harness_replay(
        self,
    ) -> None:
        r15 = run_admission.run_jvm_guard_oracle(
            self.classes_dir, self.oracle_dir, "broad_calendar_range", "15"
        )
        receipt = run_admission.build_bound_jvm_receipt(
            "twelveIsLater",
            run_admission.BROAD_GUARD,
            self.fixture_info["whole_class_sha256"],
            r15,
        )

        # Even if a packet is marked `live_native_unmodified_production` with no disposable mutation,
        # an external JSON receipt cannot substitute for a real-JVM replay of the exact verified
        # `PropertyHarness.class` and target `.class` bytes on arbitrary `--assert` claims;
        # `CONFIRMED_FALSE_PRODUCTION_VERDICT` must be withheld unconditionally!
        pkt_syn = admission_core.build_captured_cycled_packet(
            target_method="twelveIsLater",
            assume_text=run_admission.BROAD_GUARD,
            probe_witness_i64=15,
            alternative_two_encodings=True,
            exclude_word_value=15,
        )
        res_syn = admission_core.evaluate_packet_in_python(
            pkt_syn, bound_jvm_refutation=receipt
        )
        self.assertEqual(res_syn["category"], "UNSUPPORTED_OR_MISMATCHED_EVIDENCE")
        self.assertEqual(
            res_syn["subkind"],
            "confirmed_false_production_verdict_withheld_requires_external_jvm_harness_replay",
        )

        pkt_prod_like = copy.deepcopy(pkt_syn)
        pkt_prod_like["evidence_source"] = "live_native_unmodified_production"
        pkt_prod_like["disposable_mutation"] = None
        res_prod_like = admission_core.evaluate_packet_in_python(
            pkt_prod_like, bound_jvm_refutation=receipt
        )
        self.assertEqual(res_prod_like["category"], "UNSUPPORTED_OR_MISMATCHED_EVIDENCE")
        self.assertEqual(
            res_prod_like["subkind"],
            "confirmed_false_production_verdict_withheld_requires_external_jvm_harness_replay",
        )

    def test_alternative_decompositions_existential_sat_and_exclusion(self) -> None:
        for w in [-(1 << 63), -35_184_372_188_832, -1, 0, 1, 15, (1 << 63) - 1]:
            pkt_one_dropped = admission_core.build_captured_cycled_packet(
                assume_text="millis >= -9223372036854775808L && millis <= 9223372036854775807L",
                probe_witness_i64=w,
                alternative_two_encodings=True,
                drop_first_alternative_for_witness=w,
            )
            res = admission_core.evaluate_packet_in_python(pkt_one_dropped)
            self.assertEqual(res["category"], "ADMITTED_BY_DECIDING_PASS", (w, res))
            self.assertEqual(
                int(res["details"]["admitted_witness_detail"]["reconstructed_i64"]), w
            )

        pkt_excl_15 = admission_core.build_captured_cycled_packet(
            assume_text=run_admission.BROAD_GUARD,
            probe_witness_i64=15,
            alternative_two_encodings=True,
            drop_first_alternative_for_witness=15,
            exclude_word_value=15,
        )
        res_15 = admission_core.evaluate_packet_in_python(pkt_excl_15)
        self.assertEqual(res_15["category"], "SURPRISING_LOST_INPUT")
        self.assertTrue(res_15["control_only"])
        for neighbor in [-1, 0, 14, 16]:
            res_n = admission_core.evaluate_packet_in_python(
                pkt_excl_15, witness_override_i64=neighbor
            )
            self.assertEqual(res_n["category"], "CONTROL_QUERY_ONLY", (neighbor, res_n))
            self.assertEqual(res_n["subkind"], "control_query_sat", (neighbor, res_n))
            self.assertTrue(res_n["control_only"])

    def test_failed_assertion_query_is_absent_from_preserved_relation(self) -> None:
        pkt_good = admission_core.build_captured_cycled_packet(
            assume_text=run_admission.BROAD_GUARD,
            probe_witness_i64=15,
            include_failed_assertion_bug=False,
        )
        self.assertEqual(
            admission_core.evaluate_packet_in_python(pkt_good)["category"],
            "ADMITTED_BY_DECIDING_PASS",
        )
        pkt_with_assertion = admission_core.build_captured_cycled_packet(
            assume_text=run_admission.BROAD_GUARD,
            probe_witness_i64=15,
            include_failed_assertion_bug=True,
        )
        self.assertEqual(
            admission_core.evaluate_packet_in_python(pkt_with_assertion)["category"],
            "SURPRISING_LOST_INPUT",
        )

    def test_full_captured_controls_and_taxonomy(self) -> None:
        out = run_admission.run_captured_controls(self.work / "suite")
        c = out["controls"]
        self.assertEqual(c["positive_broad_cyclic"]["category"], "ADMITTED_BY_DECIDING_PASS")
        self.assertEqual(
            c["positive_negative_non_i32_cyclic"]["category"], "ADMITTED_BY_DECIDING_PASS"
        )
        self.assertEqual(
            c["positive_disjoint_multi_path_cyclic"]["category"], "ADMITTED_BY_DECIDING_PASS"
        )
        self.assertEqual(c["ordinary_bypass_no_cycles"]["category"], "ORDINARY_BYPASS_NO_CYCLES")
        self.assertEqual(
            c["isolated_negative_disposable_lost_input"]["category"], "SURPRISING_LOST_INPUT"
        )
        self.assertTrue(c["isolated_negative_disposable_lost_input"]["control_only"])
        self.assertEqual(
            c["refuse_false_production_verdict_on_disposable_evidence"]["subkind"],
            "confirmed_false_production_verdict_withheld_requires_external_jvm_harness_replay",
        )
        self.assertEqual(
            c["control_only_sign_bit_flip_outside_guard"]["category"], "CONTROL_QUERY_ONLY"
        )
        self.assertEqual(
            c["edge_empty_guard"]["subkind"],
            "empty_guard_no_probe",
        )
        self.assertEqual(c["edge_vacuous_guard"]["subkind"], "vacuous_guard")
        self.assertEqual(c["edge_missing_probe"]["subkind"], "missing_probe_result")
        self.assertEqual(c["edge_missing_raw_slot0"]["subkind"], "missing_raw_input_slot")
        self.assertEqual(c["edge_wrong_pass_identity"]["subkind"], "wrong_pass_identity")
        self.assertEqual(c["edge_harness_digest_mismatch"]["subkind"], "harness_digest_mismatch")
        self.assertEqual(c["edge_truncated_32bit_slot_refused"]["subkind"], "invalid_slot_binding")
        self.assertEqual(
            c["edge_unsupported_lazy_gate"]["subkind"], "unsupported_gate_kind_in_input_cone"
        )
        self.assertEqual(
            c["edge_inconclusive_solver_budget_zero"]["category"],
            "INCONCLUSIVE_SOLVER_OR_SCOPE",
        )

    def test_vacuous_guard_with_zero_call_entry_paths_precedes_call_path_requirement(
        self,
    ) -> None:
        # On a contradictory vacuous guard (`millis > 0L && millis < 0L`), the main pass proves all
        # paths infeasible before reaching `target_call_pc` (`call_entry_paths == []`) while the
        # vacuity probe proves `Verified`. Must classify as `PROBE_FAILURE_OR_VACUOUS / vacuous_guard`!
        pkt_vac = admission_core.build_captured_cycled_packet(
            assume_text=run_admission.VACUOUS_GUARD,
            probe_witness_i64=None,
            probe_verdict="Verified",
        )
        self.assertEqual(pkt_vac["passes"][1]["call_entry_paths"], [])
        res_vac = admission_core.evaluate_packet_in_python(pkt_vac)
        self.assertEqual(res_vac["category"], "PROBE_FAILURE_OR_VACUOUS")
        self.assertEqual(res_vac["subkind"], "vacuous_guard")

        # Conversely, if the probe reported `Violation` (non-vacuous) while `call_entry_paths` is empty,
        # the diagnostic MUST refuse with `incomplete_call_entry_paths` rather than claiming lost input!
        pkt_nonvac_empty_paths = admission_core.build_captured_cycled_packet(
            assume_text=run_admission.BROAD_GUARD,
            probe_witness_i64=15,
            probe_verdict="Violation",
        )
        pkt_nonvac_empty_paths["passes"][1]["call_entry_paths"] = []
        res_empty_paths = admission_core.evaluate_packet_in_python(pkt_nonvac_empty_paths)
        self.assertEqual(res_empty_paths["category"], "UNSUPPORTED_OR_MISMATCHED_EVIDENCE")
        self.assertEqual(res_empty_paths["subkind"], "incomplete_call_entry_paths")

    def test_baseline_vs_observed_parity_helper_checks_snake_case_stats(self) -> None:
        sample_native = {
            "paths": 4,
            "merges": 1,
            "cycles": [86400000],
            "variables": 4120,
            "clauses": 13450,
            "solver_calls": 5,
            "conflicts": 2200,
            "inputs_tried": 87400,
            "quotients": 2,
            "seconds": 0.12,
        }
        base_doc = {
            "verdict": "verified",
            "vacuity": {"status": "non-vacuous", "witness": "Whole.upToTwelve(millis=15L)"},
            "native": sample_native,
        }
        obs_doc = {
            "verdict": "verified",
            "vacuity": {"status": "non-vacuous", "witness": "Whole.upToTwelve(millis=15L)"},
            "native": {**sample_native, "seconds": 0.14},
        }
        parity = run_admission.compare_baseline_and_observed(base_doc, obs_doc)
        self.assertTrue(parity["all_deterministic_engine_counters_matched"], parity)
        self.assertEqual(parity["matched_counters"]["solver_calls"], 5)
        self.assertEqual(parity["matched_counters"]["inputs_tried"], 87400)

        drifted = {
            **obs_doc,
            "native": {**sample_native, "solver_calls": 6},
        }
        bad_parity = run_admission.compare_baseline_and_observed(base_doc, drifted)
        self.assertFalse(bad_parity["all_deterministic_engine_counters_matched"])
        self.assertIn("solver_calls", bad_parity["counter_differences"])

    def test_scratch_lib_staging_anchors_match_production_sources_without_touching_checkout(
        self,
    ) -> None:
        stage_dir = self.work / "staged_lib_test"
        info_uninst = run_admission.stage_disposable_lib(stage_dir, instrumented=False)
        self.assertFalse(info_uninst["lib_src_modified"])
        self.assertTrue((stage_dir / "src/bin/probe_baseline.rs").is_file())

        info_inst = run_admission.stage_disposable_lib(stage_dir, instrumented=True)
        self.assertTrue(info_inst["lib_src_modified_in_scratch_only"])
        self.assertTrue((stage_dir / "src/bmc/probe_admission.rs").is_file())
        self.assertTrue((stage_dir / "src/bin/probe_admission.rs").is_file())

        for rel in [
            "lib/src/bmc/mod.rs",
            "lib/src/bmc/bits/cycles.rs",
            "lib/src/property.rs",
            "lib/src/equivalence.rs",
        ]:
            text = (REPO_ROOT / rel).read_text(encoding="utf-8")
            self.assertNotIn("probe_admission", text, f"checkout {rel} must stay untouched!")

    def test_cli_captured_controls_and_fail_closed_cap_guard(self) -> None:
        out_json = self.work / "cli_captured.json"
        proc = subprocess.run(
            [
                sys.executable,
                "-B",
                str(EXPERIMENT_DIR / "run_admission.py"),
                "--mode",
                "captured-controls",
                "--work-dir",
                str(self.work / "cli_work"),
                "--out-json",
                str(out_json),
            ],
            capture_output=True,
            text=True,
            check=True,
            timeout=30,
        )
        self.assertTrue(out_json.is_file())
        self.assertIn('"mode_executed": "captured-controls"', proc.stdout)

        cap_ok, _, _ = run_admission.detect_execution_cap()
        if not cap_ok:
            live_proc = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(EXPERIMENT_DIR / "run_admission.py"),
                    "--mode",
                    "live",
                    "--work-dir",
                    str(self.work / "cli_live_failclosed"),
                ],
                capture_output=True,
                text=True,
                check=False,
                timeout=20,
            )
            self.assertEqual(live_proc.returncode, 3, live_proc.stdout + live_proc.stderr)
            self.assertIn("OPEN_UNAVAILABLE_4G_CGROUP_SCOPE", live_proc.stdout)


if __name__ == "__main__":
    unittest.main()
