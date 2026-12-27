#!/usr/bin/env python3
"""Fast isolated verification suite for the Q182 lift-equivalence validator.

Runs offline in < 5 seconds with zero Cargo invocations and zero writes inside the
repository checkout. Temporary files for CLI override and physical-JVM differential
checks are created strictly under `~/.cache/in-the-loop/` (or a non-`/tmp`,
non-checkout `TMPDIR`) and deleted on exit.
"""
from __future__ import annotations

import ast
import copy
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import extract_lifts  # noqa: E402
import validate_lift  # noqa: E402


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class LiftEquivalenceValidatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.requests_dir = HERE / "requests"
        cls.artifacts_dir = HERE / "artifacts"
        cls.summary_path = HERE / "results" / "summary.json"
        cls.saved_summary = json.loads(cls.summary_path.read_text())
        cls.loaded_cases: dict[str, tuple[dict, list[bytes], bytes]] = {}
        for req_path in sorted(cls.requests_dir.glob("*.json")):
            req = json.loads(req_path.read_text())
            orig_blobs, lifted_raw = validate_lift.load_artifacts_from_request(req_path, req)
            cls.loaded_cases[req["requestId"]] = (req, orig_blobs, lifted_raw)

    def test_validator_is_pure_python_stdlib_with_zero_producer_imports(self) -> None:
        src = (HERE / "validate_lift.py").read_text()
        tree = ast.parse(src, filename="validate_lift.py")
        imported_roots: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported_roots.add(alias.name.split(".", 1)[0])
            elif isinstance(node, ast.ImportFrom):
                self.assertEqual(node.level, 0, "relative imports forbidden in standalone validator")
                assert node.module is not None
                imported_roots.add(node.module.split(".", 1)[0])
        self.assertTrue(imported_roots, "expected stdlib imports")
        non_stdlib = imported_roots - set(sys.stdlib_module_names) - {"__future__"}
        self.assertEqual(non_stdlib, set(), f"validator must use Python stdlib only, found {non_stdlib}")
        self.assertNotIn("extract_lifts", imported_roots)
        self.assertNotIn("jvmcontract", src.replace("zero imports from `jvmcontract`", ""))

    def test_genuine_positive_pairs_and_100pct_instruction_inventory_bijection(self) -> None:
        expected_ids = {
            "rates-indexed",
            "rates-foreach",
            "rates-capped",
            "rates-indexed-superset-field",
            "heldback-window-checksum",
            "heldback-indexed-element",
        }
        self.assertEqual(set(self.loaded_cases.keys()), expected_ids)

        expected_read_sites = {
            "rates-indexed": (25, 3, 22),
            "rates-foreach": (33, 2, 31),
            "rates-capped": (28, 3, 25),
            "rates-indexed-superset-field": (25, 3, 22),
            "heldback-window-checksum": (45, 5, 40),
            "heldback-indexed-element": (13, 3, 10),
        }

        for cid in sorted(expected_ids):
            req, orig_blobs, lifted_raw = self.loaded_cases[cid]
            res = validate_lift.validate_pair(
                original_class_bytes_list=orig_blobs,
                lifted_class_bytes=lifted_raw,
                request=req,
                verify_pins=True,
            )
            self.assertEqual(res["verdict"], "accepted", f"{cid} failed: {res}")
            self.assertEqual(res["exitCode"], 0)
            self.assertTrue(res["artifacts"]["classBytePinsVerified"])
            self.assertTrue(res["artifacts"]["provenanceMetadataRecorded"])

            inv = res["instructionInventory"]
            exp_orig_cnt, exp_reads, exp_steps = expected_read_sites[cid]
            self.assertEqual(inv["originalDecodedInstructions"], exp_orig_cnt)
            self.assertEqual(inv["originalFusedFieldReadPairs"], exp_reads)
            self.assertEqual(inv["logicalStepsChecked"], exp_steps)
            self.assertEqual(inv["liftedDecodedInstructions"], exp_steps)
            self.assertEqual(
                inv["originalDecodedInstructions"] - inv["originalFusedFieldReadPairs"],
                inv["liftedDecodedInstructions"],
            )
            self.assertEqual(inv["unaccountedOriginalInstructions"], 0)
            self.assertEqual(inv["unaccountedLiftedInstructions"], 0)
            self.assertEqual(res["derivedFootprint"]["readSiteCount"], exp_reads)

        # Verify exact `Rates.fee(I)J` -> `(IJ[I)J` slot mapping: lines -> [0], base:J -> [1, 2], tiers:[I -> [3].
        for rcid in ("rates-indexed", "rates-foreach", "rates-capped"):
            req, orig_blobs, lifted_raw = self.loaded_cases[rcid]
            res = validate_lift.validate_pair(
                original_class_bytes_list=orig_blobs,
                lifted_class_bytes=lifted_raw,
                request=req,
                verify_pins=True,
            )
            smap = res["slotMapping"]
            self.assertEqual(smap["receiverRemovedFromOriginalSlot"], 0)
            self.assertEqual(smap["parameters"], [{"paramIndex": 0, "descriptor": "I", "originalSlots": [1], "liftedSlots": [0]}])
            self.assertEqual(
                smap["fields"],
                [
                    {"declaredBy": "a/Rates", "name": "base", "descriptor": "J", "unreadExtraField": False, "liftedSlots": [1, 2]},
                    {"declaredBy": "a/Rates", "name": "tiers", "descriptor": "[I", "unreadExtraField": False, "liftedSlots": [3]},
                ],
            )
            self.assertEqual(smap["otherLocalShiftDelta"], 2)

        # Verify superset unread 2-slot long field shifts `tiers:[I` to slot 5 and scratch delta to +4.
        sup_req, sup_orig, sup_lift = self.loaded_cases["rates-indexed-superset-field"]
        sup_res = validate_lift.validate_pair(
            original_class_bytes_list=sup_orig,
            lifted_class_bytes=sup_lift,
            request=sup_req,
            verify_pins=True,
        )
        self.assertEqual(sup_res["slotMapping"]["fields"][1]["name"], "floor")
        self.assertTrue(sup_res["slotMapping"]["fields"][1]["unreadExtraField"])
        self.assertEqual(sup_res["slotMapping"]["fields"][1]["liftedSlots"], [3, 4])
        self.assertEqual(sup_res["slotMapping"]["fields"][2]["liftedSlots"], [5])
        self.assertEqual(sup_res["slotMapping"]["otherLocalShiftDelta"], 4)

        # Verify held-back 2-slot long parameter + 3 fields + static callees.
        hb_req, hb_orig, hb_lift = self.loaded_cases["heldback-window-checksum"]
        hb_res = validate_lift.validate_pair(
            original_class_bytes_list=hb_orig,
            lifted_class_bytes=hb_lift,
            request=hb_req,
            verify_pins=True,
        )
        self.assertEqual(
            hb_res["slotMapping"]["parameters"],
            [
                {"paramIndex": 0, "descriptor": "I", "originalSlots": [1], "liftedSlots": [0]},
                {"paramIndex": 1, "descriptor": "J", "originalSlots": [2, 3], "liftedSlots": [1, 2]},
            ],
        )
        self.assertEqual(
            hb_res["derivedFootprint"]["directStaticCallees"],
            [
                {"owner": "b/MathUtil", "name": "mix", "descriptor": "(JJ)J"},
                {"owner": "java/lang/Math", "name": "max", "descriptor": "(JJ)J"},
            ],
        )

    def test_cli_raw_class_file_override_in_scratch(self) -> None:
        scratch = extract_lifts.create_scratch_dir("lc-5-q182-cli-check-")
        try:
            req, orig_blobs, lifted_raw = self.loaded_cases["heldback-window-checksum"]
            req_path = scratch / "req.json"
            req_copy = copy.deepcopy(req)
            req_copy.pop("artifactBundle", None)
            req_path.write_text(json.dumps(req_copy))

            orig_paths = []
            for idx, blob in enumerate(orig_blobs):
                p = scratch / f"orig_{idx}.class"
                p.write_bytes(blob)
                orig_paths.append(p)
            lift_path = scratch / "lifted.class"
            lift_path.write_bytes(lifted_raw)

            argv = ["--request", str(req_path)]
            for op in orig_paths:
                argv.extend(["--original-class", str(op)])
            argv.extend(["--lifted-class", str(lift_path), "--json"])

            buf = io.StringIO()
            old_stdout = sys.stdout
            try:
                sys.stdout = buf
                rc = validate_lift.main(argv)
            finally:
                sys.stdout = old_stdout
            self.assertEqual(rc, 0)
            parsed = json.loads(buf.getvalue())
            self.assertEqual(parsed["verdict"], "accepted")
            self.assertTrue(parsed["artifacts"]["classBytePinsVerified"])
            self.assertTrue(parsed["artifacts"]["provenanceMetadataRecorded"])
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    def test_verify_saved_rejects_duplicate_case_substitution_and_id_mismatch(self) -> None:
        self.assertEqual(extract_lifts.verify_saved_evidence(HERE), 6)
        scratch = extract_lifts.create_scratch_dir("lc-5-q182-verify-saved-")
        try:
            for sub in ("requests", "artifacts", "results"):
                shutil.copytree(HERE / sub, scratch / sub)
            self.assertEqual(extract_lifts.verify_saved_evidence(scratch), 6)

            # 1. Overwrite `rates-capped.json` directly with `rates-indexed.json` (mismatched requestId vs filename).
            shutil.copy2(scratch / "requests" / "rates-indexed.json", scratch / "requests" / "rates-capped.json")
            with self.assertRaisesRegex(ValueError, "requestId"):
                extract_lifts.verify_saved_evidence(scratch)

            # 2. Rewrite `requestId` & `artifactBundle` on a duplicated valid case so count is still 6 -> caught via artifact/signature identity!
            dup_req = json.loads((scratch / "requests" / "rates-indexed.json").read_text())
            dup_req["requestId"] = "rates-capped"
            dup_req["artifactBundle"] = "../artifacts/rates-capped.artifact.json"
            (scratch / "requests" / "rates-capped.json").write_text(json.dumps(dup_req))
            dup_art = json.loads((scratch / "artifacts" / "rates-indexed.artifact.json").read_text())
            dup_art["caseId"] = "rates-capped"
            (scratch / "artifacts" / "rates-capped.artifact.json").write_text(json.dumps(dup_art))
            with self.assertRaisesRegex(ValueError, "originalClassesSha256|liftedClassSha256|duplicate"):
                extract_lifts.verify_saved_evidence(scratch)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    def test_provenance_pins_required_and_never_inferred_from_checkout(self) -> None:
        base_req, orig_blobs, lifted_raw = self.loaded_cases["heldback-window-checksum"]

        # 1. Missing pins block altogether -> rejected as missing_pin (never inferred from checkout).
        no_pins = copy.deepcopy(base_req)
        del no_pins["pins"]
        r1 = validate_lift.validate_pair(original_class_bytes_list=orig_blobs, lifted_class_bytes=lifted_raw, request=no_pins)
        self.assertEqual((r1["verdict"], r1["exitCode"], r1["category"]), ("mismatch", 1, "missing_pin"))

        # 2. Unpinned companion class on classpath (`b/MathUtil` omitted from originalClassSha256ByInternalName).
        partial_orig_pin = copy.deepcopy(base_req)
        del partial_orig_pin["pins"]["originalClassSha256ByInternalName"]["b/MathUtil"]
        r2 = validate_lift.validate_pair(original_class_bytes_list=orig_blobs, lifted_class_bytes=lifted_raw, request=partial_orig_pin)
        self.assertEqual((r2["verdict"], r2["exitCode"], r2["category"]), ("mismatch", 1, "missing_pin"))

        # 3. Empty tool identity string -> missing_pin.
        empty_tool = copy.deepcopy(base_req)
        empty_tool["pins"]["toolIdentities"]["javac"] = ""
        r3 = validate_lift.validate_pair(original_class_bytes_list=orig_blobs, lifted_class_bytes=lifted_raw, request=empty_tool)
        self.assertEqual((r3["verdict"], r3["exitCode"], r3["category"]), ("mismatch", 1, "missing_pin"))

        # 4. Stale source class SHA-256 -> source_pin_mismatch.
        bad_src_sha = copy.deepcopy(base_req)
        bad_src_sha["pins"]["originalClassSha256ByInternalName"]["b/WindowLedger"] = "0" * 64
        r4 = validate_lift.validate_pair(original_class_bytes_list=orig_blobs, lifted_class_bytes=lifted_raw, request=bad_src_sha)
        self.assertEqual((r4["verdict"], r4["exitCode"], r4["category"]), ("mismatch", 1, "source_pin_mismatch"))

        # 5. Stale lifted class SHA-256 -> lifted_pin_mismatch.
        bad_lift_sha = copy.deepcopy(base_req)
        bad_lift_sha["pins"]["liftedClassSha256"] = "f" * 64
        r5 = validate_lift.validate_pair(original_class_bytes_list=orig_blobs, lifted_class_bytes=lifted_raw, request=bad_lift_sha)
        self.assertEqual((r5["verdict"], r5["exitCode"], r5["category"]), ("mismatch", 1, "lifted_pin_mismatch"))

    def test_validator_derives_reads_independently_and_rejects_omitted_field(self) -> None:
        base_req, orig_blobs, lifted_raw = self.loaded_cases["rates-indexed"]
        dishonest_req = copy.deepcopy(base_req)
        # Claim only `base:J` was read, omitting `tiers:[I` from caller-supplied fieldOrder.
        dishonest_req["fieldOrder"] = [{"declaredBy": "a/Rates", "name": "base", "descriptor": "J"}]
        dishonest_req["liftedMethod"]["descriptor"] = "(IJ)J"
        res = validate_lift.validate_pair(
            original_class_bytes_list=orig_blobs,
            lifted_class_bytes=lifted_raw,
            request=dishonest_req,
            verify_pins=True,
        )
        self.assertEqual(res["verdict"], "mismatch")
        self.assertEqual(res["exitCode"], 1)
        self.assertEqual(res["category"], "omitted_read_field")
        self.assertIn("a/Rates.tiers:[I", res["reason"])

    def test_harmless_encoding_and_shifted_pc_control_accepted(self) -> None:
        base_req, orig_blobs, _ = self.loaded_cases["rates-indexed"]
        harmless_bytes = extract_lifts.build_harmless_encoding_variant_of_rates_indexed()
        hreq = copy.deepcopy(base_req)
        hreq["pins"]["liftedClassSha256"] = sha256_bytes(harmless_bytes)
        res = validate_lift.validate_pair(
            original_class_bytes_list=orig_blobs,
            lifted_class_bytes=harmless_bytes,
            request=hreq,
            verify_pins=True,
        )
        self.assertEqual(res["verdict"], "accepted")
        self.assertEqual(res["exitCode"], 0)
        inv = res["instructionInventory"]
        self.assertEqual(inv["unaccountedOriginalInstructions"], 0)
        self.assertEqual(inv["unaccountedLiftedInstructions"], 0)
        self.assertGreaterEqual(inv["harmlessEncodingDifferenceCount"], 16)
        sample_encodings = {row["liftedEncoding"] for row in inv["harmlessEncodingDifferencesSample"]}
        self.assertIn("ldc #3", sample_encodings)
        self.assertIn("wide iload 0", sample_encodings)

    def test_semantic_mismatch_controls_with_refreshed_disposable_pins(self) -> None:
        idx_req, idx_orig, idx_lift = self.loaded_cases["rates-indexed"]
        cap_req, cap_orig, cap_lift = self.loaded_cases["rates-capped"]
        sup_req, sup_orig, sup_lift = self.loaded_cases["rates-indexed-superset-field"]

        cases = [
            (
                "M1-wrong-field-slot",
                sup_req,
                sup_orig,
                extract_lifts.patch_method_code_bytes_in_lifted_class(sup_lift, b"\x16\x01", b"\x16\x03"),
                "wrong_field_slot_mapping",
                0,
            ),
            (
                "M2-wrong-local-slot-reviewer-prediction",
                idx_req,
                idx_orig,
                extract_lifts.patch_method_code_bytes_in_lifted_class(idx_lift, b"\x15\x00\x15\x06\xa4", b"\x15\x06\x15\x06\xa4"),
                "wrong_local_slot_mapping",
                8,
            ),
            (
                "M3-wrong-loop-bound-8-to-9-reviewer-prediction",
                cap_req,
                cap_orig,
                extract_lifts.patch_method_code_bytes_in_lifted_class(cap_lift, b"\x10\x08", b"\x10\x09"),
                "operation_mismatch",
                9,
            ),
            (
                "M4-wrong-branch-condition",
                idx_req,
                idx_orig,
                extract_lifts.patch_method_code_bytes_in_lifted_class(idx_lift, b"\x15\x00\x15\x06\xa4", b"\x15\x00\x15\x06\xa1"),
                "wrong_branch_condition",
                10,
            ),
            (
                "M5-wrong-branch-destination",
                idx_req,
                idx_orig,
                extract_lifts.retarget_goto_to_return_in_lifted_class(idx_lift),
                "wrong_branch_destination",
                19,
            ),
            (
                "M6-field-parameter-mutated",
                idx_req,
                idx_orig,
                extract_lifts.mutate_second_lstore4_to_field_slot1(idx_lift),
                "field_parameter_mutated",
                17,
            ),
            (
                "M7-cross-version-indexed-vs-capped-lift",
                idx_req,
                idx_orig,
                cap_lift,
                "wrong_branch_destination",
                7,
            ),
        ]

        for label, breq, borig, mut_lift, exp_cat, exp_step in cases:
            with self.subTest(control=label):
                mreq = copy.deepcopy(breq)
                mreq["requestId"] = label
                mreq["pins"]["liftedClassSha256"] = sha256_bytes(mut_lift)
                res = validate_lift.validate_pair(
                    original_class_bytes_list=borig,
                    lifted_class_bytes=mut_lift,
                    request=mreq,
                    verify_pins=True,
                )
                self.assertEqual(res["verdict"], "mismatch", f"{label}: {res}")
                self.assertEqual(res["exitCode"], 1)
                self.assertEqual(res["category"], exp_cat)
                self.assertEqual(res["firstOffendingInstruction"]["stepIndex"], exp_step)

        # Also check extra & missing instruction inventory reconciliation (`unaccounted` rejected).
        pcls = validate_lift.parse_class_bytes(idx_lift, "idx_lift")
        orig_code = pcls.methods[0].code.code_bytes
        extra_nop_lift = extract_lifts.build_single_method_class_bytes(
            class_name="a/Rates$Footprint$fee",
            method_name="fee",
            method_descriptor="(IJ[I)J",
            method_access=0x0009,
            max_stack=4,
            max_locals=7,
            code_bytes=orig_code + b"\x00",
        )
        ereq = copy.deepcopy(idx_req)
        ereq["pins"]["liftedClassSha256"] = sha256_bytes(extra_nop_lift)
        eres = validate_lift.validate_pair(
            original_class_bytes_list=idx_orig,
            lifted_class_bytes=extra_nop_lift,
            request=ereq,
            verify_pins=True,
        )
        self.assertEqual((eres["verdict"], eres["category"]), ("mismatch", "extra_lifted_instruction"))
        self.assertEqual(eres["firstOffendingInstruction"]["stepIndex"], 22)

    def test_invalid_classfile_and_unsupported_fragment_distinguished(self) -> None:
        idx_req, idx_orig, idx_lift = self.loaded_cases["rates-indexed"]

        # Invalid class files -> exitCode == 2
        mid_branch = extract_lifts.build_single_method_class_bytes(
            class_name="a/Rates$Footprint$fee",
            method_name="fee",
            method_descriptor="(IJ[I)J",
            method_access=0x0009,
            max_stack=4,
            max_locals=4,
            code_bytes=b"\x11\x00\x00\xa7\xff\xfe",
        )
        bad_ldc_cat2 = extract_lifts.build_single_method_class_bytes(
            class_name="a/Rates$Footprint$fee",
            method_name="fee",
            method_descriptor="(IJ[I)J",
            method_access=0x0009,
            max_stack=4,
            max_locals=4,
            extra_pool_entries=[(2, b"\x05\x00\x00\x00\x00\x00\x00\x00\x01")],
            code_bytes=b"\x12\x01\xad",  # ldc #1 referencing CONSTANT_Long!
        )
        for bad_blob in (
            b"\xca\xfe\xba\xbf" + idx_lift[4:],
            idx_lift[:-5],
            idx_lift + b"\x99",
            mid_branch,
            bad_ldc_cat2,
        ):
            res = validate_lift.validate_pair(
                original_class_bytes_list=idx_orig,
                lifted_class_bytes=bad_blob,
                request=idx_req,
                verify_pins=False,
            )
            self.assertEqual((res["verdict"], res["exitCode"]), ("invalid_classfile", 2), f"got {res}")

        # Unsupported original fragment cases -> exitCode == 3 (assembled directly in memory without javac)
        # 1. Original method with an exception handler entry.
        with_handler = extract_lifts.build_single_method_class_bytes(
            class_name="u/Bad",
            method_name="fee",
            method_descriptor="(I)J",
            method_access=0x0001,
            max_stack=4,
            max_locals=4,
            code_bytes=b"\x09\xad",  # lconst_0; lreturn
            exception_table=[(0, 1, 0, 0)],
        )
        uh_req = {
            "requestId": "U-handler",
            "targetMethod": {"owner": "u/Bad", "name": "fee", "descriptor": "(I)J"},
            "liftedMethod": {"owner": "u/Bad$Footprint$fee", "name": "fee", "descriptor": "(I)J"},
            "fieldOrder": [],
        }
        uh_res = validate_lift.validate_pair(
            original_class_bytes_list=[with_handler],
            lifted_class_bytes=idx_lift,
            request=uh_req,
            verify_pins=False,
        )
        self.assertEqual((uh_res["verdict"], uh_res["exitCode"]), ("unsupported_fragment", 3))

        # 2. Original method where receiver slot 0 escapes without getfield (`aload_0; pop; lconst_0; lreturn`).
        recv_escape = extract_lifts.build_single_method_class_bytes(
            class_name="u/Bad",
            method_name="fee",
            method_descriptor="(I)J",
            method_access=0x0001,
            max_stack=4,
            max_locals=4,
            code_bytes=b"\x2a\x57\x09\xad",
        )
        ue_res = validate_lift.validate_pair(
            original_class_bytes_list=[recv_escape],
            lifted_class_bytes=idx_lift,
            request=uh_req,
            verify_pins=False,
        )
        self.assertEqual((ue_res["verdict"], ue_res["exitCode"]), ("unsupported_fragment", 3))
        self.assertEqual(ue_res["firstOffendingInstruction"]["originalPc"], 0)

        # 3. Variable integer division (`iload_1; iload_1; idiv; i2l; lreturn`) that may throw ArithmeticException.
        var_div = extract_lifts.build_single_method_class_bytes(
            class_name="u/Bad",
            method_name="fee",
            method_descriptor="(I)J",
            method_access=0x0001,
            max_stack=4,
            max_locals=4,
            code_bytes=b"\x1b\x1b\x6c\x85\xad",
        )
        ud_res = validate_lift.validate_pair(
            original_class_bytes_list=[var_div],
            lifted_class_bytes=idx_lift,
            request=uh_req,
            verify_pins=False,
        )
        self.assertEqual((ud_res["verdict"], ud_res["exitCode"]), ("unsupported_fragment", 3))
        self.assertEqual(ud_res["firstOffendingInstruction"]["originalPc"], 2)

    def test_scope_refusals_volatile_field_throwing_jdk_callee_and_lifted_frame_bounds(self) -> None:
        scratch = extract_lifts.create_scratch_dir("lc-5-q182-scope-check-")
        try:
            _, _, idx_lift = self.loaded_cases["rates-indexed"]

            # 1. Volatile receiver field (`volatile long base`) -> refused as unsupported_fragment (exit 3).
            vol_classes = extract_lifts.compile_java_sources(
                scratch,
                "volatile-field",
                {"v/Vol.java": "package v; public class Vol { volatile long base; long fee(int n) { return base + n; } }"},
            )
            vol_req = {
                "requestId": "U-volatile-field",
                "targetMethod": {"owner": "v/Vol", "name": "fee", "descriptor": "(I)J"},
                "liftedMethod": {"owner": "v/Vol$Footprint$fee", "name": "fee", "descriptor": "(IJ)J"},
                "fieldOrder": [{"declaredBy": "v/Vol", "name": "base", "descriptor": "J"}],
            }
            vol_res = validate_lift.validate_pair(
                original_class_bytes_list=[vol_classes["v/Vol"]],
                lifted_class_bytes=idx_lift,
                request=vol_req,
                verify_pins=False,
            )
            self.assertEqual((vol_res["verdict"], vol_res["exitCode"]), ("unsupported_fragment", 3))
            self.assertIn("volatile", vol_res["reason"])

            # 2. Non-allowlisted JDK method `Math.addExact(JJ)J` (may throw ArithmeticException) -> unsupported_fragment (exit 3).
            exact_classes = extract_lifts.compile_java_sources(
                scratch,
                "math-add-exact",
                {"v/Ex.java": "package v; public class Ex { long base; long fee(int n) { return Math.addExact(base, (long) n); } }"},
            )
            ex_req = {
                "requestId": "U-math-add-exact",
                "targetMethod": {"owner": "v/Ex", "name": "fee", "descriptor": "(I)J"},
                "liftedMethod": {"owner": "v/Ex$Footprint$fee", "name": "fee", "descriptor": "(IJ)J"},
                "fieldOrder": [{"declaredBy": "v/Ex", "name": "base", "descriptor": "J"}],
            }
            ex_res = validate_lift.validate_pair(
                original_class_bytes_list=[exact_classes["v/Ex"]],
                lifted_class_bytes=idx_lift,
                request=ex_req,
                verify_pins=False,
            )
            self.assertEqual((ex_res["verdict"], ex_res["exitCode"]), ("unsupported_fragment", 3))
            self.assertIn("addExact", ex_res["reason"])

            # 3. Decodable lifted class with matching instructions but verifier-invalid max_stack=1 -> mismatch (exit 1), NOT invalid_classfile.
            idx_req, idx_orig, _ = self.loaded_cases["rates-indexed"]
            pcls = validate_lift.parse_class_bytes(idx_lift, "idx_lift")
            low_stack_lift = extract_lifts.build_single_method_class_bytes(
                class_name="a/Rates$Footprint$fee",
                method_name="fee",
                method_descriptor="(IJ[I)J",
                method_access=0x0009,
                max_stack=1,  # too small for 2-slot long `lload 1`!
                max_locals=pcls.methods[0].code.max_locals,
                code_bytes=pcls.methods[0].code.code_bytes,
            )
            ls_req = copy.deepcopy(idx_req)
            ls_req["pins"]["liftedClassSha256"] = sha256_bytes(low_stack_lift)
            ls_res = validate_lift.validate_pair(
                original_class_bytes_list=idx_orig,
                lifted_class_bytes=low_stack_lift,
                request=ls_req,
                verify_pins=True,
            )
            self.assertEqual((ls_res["verdict"], ls_res["exitCode"], ls_res["category"]), ("mismatch", 1, "frame_type_or_bounds"))
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    def test_physical_jvm_corroboration_boundaries_and_reviewer_predictions(self) -> None:
        """Corroborate saved genuine bytes and reviewer-predicted mutants on `java -Xverify:all` without Cargo."""
        scratch = extract_lifts.create_scratch_dir("lc-5-q182-jvm-check-")
        try:
            driver_java = r"""package chk;
import java.lang.reflect.*;
public final class QuickJvmProbe {
    static String call(CallableLike c) {
        try { return "RET:" + c.run(); }
        catch (InvocationTargetException e) {
            Throwable t = e.getCause() != null ? e.getCause() : e;
            return "EXC:" + t.getClass().getName();
        }
        catch (Throwable t) { return "EXC:" + t.getClass().getName(); }
    }
    interface CallableLike { Object run() throws Throwable; }
    public static void main(String[] args) throws Exception {
        String mode = args[0];
        if (mode.equals("capped")) {
            Class<?> c = Class.forName("a.Rates");
            Constructor<?> k = c.getDeclaredConstructor(long.class, int[].class);
            Method orig = c.getDeclaredMethod("fee", int.class);
            orig.setAccessible(true);
            Method lift = Class.forName("a.Rates$Footprint$fee").getDeclaredMethod("fee", int.class, long.class, int[].class);
            long base = 0x100000005L; // 4294967301L
            int[] tiers = {0, 0, 0, 0, 0, 0, 0, 0, 37};
            Object r = k.newInstance(base, tiers);
            System.out.println("L8=" + call(() -> orig.invoke(r, 8)) + "/" + call(() -> lift.invoke(null, 8, base, tiers)));
            System.out.println("L9=" + call(() -> orig.invoke(r, 9)) + "/" + call(() -> lift.invoke(null, 9, base, tiers)));
            tiers[8] = -11;
            System.out.println("L9_MUT=" + call(() -> orig.invoke(r, 9)) + "/" + call(() -> lift.invoke(null, 9, base, tiers)));
            Object rNull = k.newInstance(base, (Object) null);
            System.out.println("NULL_NEG=" + call(() -> orig.invoke(rNull, -1)) + "/" + call(() -> lift.invoke(null, -1, base, null)));
            int[] wrapArr = {1};
            Object rWrap = k.newInstance(Long.MAX_VALUE, wrapArr);
            System.out.println("WRAP=" + call(() -> orig.invoke(rWrap, 1)) + "/" + call(() -> lift.invoke(null, 1, Long.MAX_VALUE, wrapArr)));
        } else if (mode.equals("indexed")) {
            Class<?> c = Class.forName("a.Rates");
            Constructor<?> k = c.getDeclaredConstructor(long.class, int[].class);
            Method orig = c.getDeclaredMethod("fee", int.class);
            orig.setAccessible(true);
            Method lift = Class.forName("a.Rates$Footprint$fee").getDeclaredMethod("fee", int.class, long.class, int[].class);
            long base = 4294967301L;
            int[] tiers = {41};
            Object r = k.newInstance(base, tiers);
            System.out.println("IDX1=" + call(() -> orig.invoke(r, 1)) + "/" + call(() -> lift.invoke(null, 1, base, tiers)));
            long hiBase = 0x0000_0005_0000_0000L;
            int[] empty = {};
            Object rHi = k.newInstance(hiBase, empty);
            System.out.println("HI=" + call(() -> orig.invoke(rHi, 0)) + "/" + call(() -> lift.invoke(null, 0, hiBase, empty)));
        } else if (mode.equals("element")) {
            Class<?> c = Class.forName("b.WindowLedger");
            Constructor<?> k = c.getDeclaredConstructor(long.class, int[].class, short.class, long.class);
            Method orig = c.getDeclaredMethod("elementAt", int.class);
            orig.setAccessible(true);
            Method lift = Class.forName("b.WindowLedger$Footprint$elementAt").getDeclaredMethod("elementAt", int.class, long.class, short.class, long.class, int[].class);
            int[] arr = {10, -25, 99};
            Object r = k.newInstance(0x0000_0003_0000_0009L, arr, (short) 7, 123L);
            System.out.println("OOB_NEG=" + call(() -> orig.invoke(r, -1)) + "/" + call(() -> lift.invoke(null, -1, 0x0000_0003_0000_0009L, (short) 7, 123L, arr)));
            System.out.println("OOB_HI=" + call(() -> orig.invoke(r, 3)) + "/" + call(() -> lift.invoke(null, 3, 0x0000_0003_0000_0009L, (short) 7, 123L, arr)));
        }
    }
}
"""
            drv_classes = extract_lifts.compile_java_sources(scratch, "drv", {"chk/QuickJvmProbe.java": driver_java})

            def run_probe(run_name: str, case_id: str, lifted_override: bytes | None, mode: str) -> dict[str, str]:
                bundle = json.loads((self.artifacts_dir / f"{case_id}.artifact.json").read_text())
                rdir = scratch / "runs" / run_name
                rdir.mkdir(parents=True, exist_ok=True)
                for row in bundle["originalClasses"]:
                    p = rdir / f"{row['internalName']}.class"
                    p.parent.mkdir(parents=True, exist_ok=True)
                    p.write_bytes(bytes.fromhex(row["bytesHex"]))
                for iname, blob in drv_classes.items():
                    p = rdir / f"{iname}.class"
                    p.parent.mkdir(parents=True, exist_ok=True)
                    p.write_bytes(blob)
                lp = rdir / f"{bundle['liftedClass']['internalName']}.class"
                lp.parent.mkdir(parents=True, exist_ok=True)
                lp.write_bytes(lifted_override if lifted_override is not None else bytes.fromhex(bundle["liftedClass"]["bytesHex"]))
                done = subprocess.run(
                    ["java", "-Xverify:all", "-XX:-OmitStackTraceInFastThrow", "-cp", str(rdir), "chk.QuickJvmProbe", mode],
                    capture_output=True,
                    text=True,
                    timeout=20,
                    check=True,
                )
                return dict(line.strip().split("=", 1) for line in done.stdout.splitlines() if "=" in line)

            # 1. Genuine capped lift vs M3 (`bipush 8 -> bipush 9`, reviewer lc-r-5 prediction #1):
            cap_genuine = run_probe("cap-genuine", "rates-capped", None, "capped")
            self.assertEqual(cap_genuine["L8"], "RET:4294967301/RET:4294967301")
            self.assertEqual(cap_genuine["L9"], "RET:4294967301/RET:4294967301")
            self.assertEqual(cap_genuine["L9_MUT"], "RET:4294967301/RET:4294967301")
            self.assertEqual(cap_genuine["NULL_NEG"], "EXC:java.lang.NullPointerException/EXC:java.lang.NullPointerException")
            self.assertEqual(cap_genuine["WRAP"], "RET:-9223372036854775808/RET:-9223372036854775808")

            _, _, cap_lift = self.loaded_cases["rates-capped"]
            m3_lift = extract_lifts.patch_method_code_bytes_in_lifted_class(cap_lift, b"\x10\x08", b"\x10\x09")
            cap_m3 = run_probe("cap-m3", "rates-capped", m3_lift, "capped")
            self.assertEqual(cap_m3["L8"], "RET:4294967301/RET:4294967301")
            self.assertEqual(cap_m3["L9"], "RET:4294967301/RET:4294967338")
            self.assertEqual(cap_m3["L9_MUT"], "RET:4294967301/RET:4294967290")

            # 2. Genuine indexed lift vs M2 (`iload 0 -> iload 6`, reviewer lc-r-5 prediction #2):
            idx_genuine = run_probe("idx-genuine", "rates-indexed", None, "indexed")
            self.assertEqual(idx_genuine["IDX1"], "RET:4294967342/RET:4294967342")
            self.assertEqual(idx_genuine["HI"], "RET:21474836480/RET:21474836480")

            _, _, idx_lift = self.loaded_cases["rates-indexed"]
            m2_lift = extract_lifts.patch_method_code_bytes_in_lifted_class(idx_lift, b"\x15\x00\x15\x06\xa4", b"\x15\x06\x15\x06\xa4")
            idx_m2 = run_probe("idx-m2", "rates-indexed", m2_lift, "indexed")
            self.assertEqual(idx_m2["IDX1"], "RET:4294967342/RET:4294967301")

            # 3. Held-back out-of-bounds ArrayIndexOutOfBoundsException parity:
            elem_genuine = run_probe("elem-genuine", "heldback-indexed-element", None, "element")
            self.assertEqual(
                elem_genuine["OOB_NEG"],
                "EXC:java.lang.ArrayIndexOutOfBoundsException/EXC:java.lang.ArrayIndexOutOfBoundsException",
            )
            self.assertEqual(
                elem_genuine["OOB_HI"],
                "EXC:java.lang.ArrayIndexOutOfBoundsException/EXC:java.lang.ArrayIndexOutOfBoundsException",
            )
        finally:
            shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
