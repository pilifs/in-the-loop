#!/usr/bin/env python3
"""Repeatable generator and zero-subprocess exhaustive + fault check runner for Q207 (`java/decoder-slices`).

Modes:
  - `--check` (default): Runs 100% offline with subprocess execution forbidden (`subprocess.*`,
    `os.system`, `os.popen` monkeypatched to raise immediately). Exhaustively verifies all
    `1,179,648` 2-byte `(charset, buffer, offset, length)` comparisons (`393,216` per charset across
    `UTF_8`, `US_ASCII`, `ISO_8859_1`), explicit 1-to-1 multiplicity, outside-slice non-interference,
    reviewer `lc-r-4`'s `q207-predictions`, 18 separate 4-byte targeted controls, `UTF_16` refusal,
    both real disposable Rust fault captures (`C280/0/1` with `1,920` changes and `0080/0/2` with
    `114,688` changes), and 16 structural/coverage/JVM-pin/reopening controls.
  - `--generate`: Compiles `DecoderSliceOracle.java` and the 4 disposable Rust probe binaries under
    `~/.cache/in-the-loop/lc-4-q207/`, writes `captures/*`, runs `--check` under
    `forbid_subprocess_execution()`, and writes `results/decoder-slices-summary.json`.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from typing import Any, Iterator

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
SPEC_PATH = HERE / "specs" / "decoder-slices-spec.json"
CAPTURES_DIR = HERE / "captures"
SUMMARY_PATH = HERE / "results" / "decoder-slices-summary.json"

if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import verify_decoder_slices as vds  # noqa: E402


def default_scratch_root() -> Path:
    env_tmp = os.environ.get("TMPDIR", "").strip()
    if env_tmp:
        p = Path(env_tmp).resolve()
        if not str(p).startswith("/tmp") and not p.is_relative_to(REPO_ROOT):
            return p / "lc-4-q207"
    return Path.home() / ".cache" / "in-the-loop" / "lc-4-q207"


@contextmanager
def forbid_subprocess_execution() -> Iterator[None]:
    def _blocked(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError(f"subprocess execution is forbidden during offline check_decoder_slices --check: {args!r}")

    orig_popen = subprocess.Popen
    orig_run = subprocess.run
    orig_check_output = subprocess.check_output
    orig_call = subprocess.call
    orig_system = os.system
    orig_os_popen = os.popen

    subprocess.Popen = _blocked  # type: ignore[assignment]
    subprocess.run = _blocked  # type: ignore[misc]
    subprocess.check_output = _blocked  # type: ignore[assignment]
    subprocess.call = _blocked  # type: ignore[assignment]
    os.system = _blocked  # type: ignore[assignment]
    os.popen = _blocked  # type: ignore[assignment]
    try:
        yield
    finally:
        subprocess.Popen = orig_popen  # type: ignore[assignment]
        subprocess.run = orig_run  # type: ignore[misc]
        subprocess.check_output = orig_check_output  # type: ignore[assignment]
        subprocess.call = orig_call  # type: ignore[assignment]
        os.system = orig_system  # type: ignore[assignment]
        os.popen = orig_os_popen  # type: ignore[assignment]


def _build_disposable_dependency_tree(base_repo: Path, dst_root: Path, *, mutate_rel: str) -> None:
    if dst_root.exists():
        shutil.rmtree(dst_root)
    (dst_root / "lib").mkdir(parents=True, exist_ok=True)
    for top_rel in (
        "verification/experiments/decoder-slices/capture_decoder_slices.py",
        "verification/experiments/decoder-slices/DecoderSliceOracle.java",
        "verification/experiments/deferred-queries/verify_deferred.py",
        "verification/experiments/lean-trial-jvm/README.md",
    ):
        tp = dst_root / top_rel
        tp.parent.mkdir(parents=True, exist_ok=True)
        if top_rel == mutate_rel:
            tp.write_bytes((base_repo / top_rel).read_bytes() + b"\n// disposable reopening probe\n")
        else:
            os.symlink(base_repo / top_rel, tp)

    for dirpath, _, filenames in os.walk(base_repo / "lib"):
        rel_dir = Path(dirpath).relative_to(base_repo)
        (dst_root / rel_dir).mkdir(parents=True, exist_ok=True)
        for fname in filenames:
            rel_file = (rel_dir / fname).as_posix()
            src_f = base_repo / rel_file
            dst_f = dst_root / rel_file
            if rel_file == mutate_rel:
                raw = src_f.read_bytes()
                mutated = (raw + b"\n// disposable reopening probe\n") if rel_file.endswith(".rs") else (raw[:-1] + bytes([raw[-1] ^ 0x01]))
                dst_f.write_bytes(mutated)
            else:
                os.symlink(src_f, dst_f)


def run_offline_checks(*, scratch_root: Path | None = None) -> dict[str, Any]:
    t0 = time.perf_counter()
    scratch_base = (scratch_root or default_scratch_root()).resolve()
    if str(scratch_base).startswith("/tmp") or scratch_base.is_relative_to(REPO_ROOT):
        raise ValueError(f"scratch_base {scratch_base} must stay off /tmp and outside checkout")

    spec_bytes = SPEC_PATH.read_bytes()
    spec_sha = vds.sha256_bytes(spec_bytes)
    spec = json.loads(spec_bytes.decode("utf-8"))

    cap2 = json.loads((CAPTURES_DIR / "production-2byte.capture.json").read_text(encoding="utf-8"))
    cap4 = json.loads((CAPTURES_DIR / "targeted-4byte-and-boundary.capture.json").read_text(encoding="utf-8"))
    fault_overread = json.loads((CAPTURES_DIR / "fault-overread-continuation.capture.json").read_text(encoding="utf-8"))
    fault_ascii = json.loads((CAPTURES_DIR / "fault-ascii-latin1.capture.json").read_text(encoding="utf-8"))

    # 1. Full 1,179,648-comparison positive check + 18 separate 4-byte targeted controls + UTF_16 refusal:
    pos_verdict = vds.verify_production_captures(
        spec,
        cap2,
        cap4,
        repo_root=REPO_ROOT,
        verify_workspace_pins=True,
        spec_file_sha256=spec_sha,
    )
    assert pos_verdict["exhaustiveTwoByteTotalComparisons"] == 1179648
    assert pos_verdict["separateTargetedFourByteVerifiedCount"] == 18
    assert pos_verdict["utf16EngineBoundaryRefusalVerified"] is True

    jvm_raw = vds.load_and_verify_jvm_2byte_table(cap2, repo_root=REPO_ROOT)
    stride_cs = vds._JVM_CHARSET_BYTES
    illegal_probes = spec["exhaustiveTwoByteDomain"]["illegalSliceProbes"]
    fault_preds = spec["reviewerPredictions"]["plantedFaultPredictions"]

    control_verdicts: list[dict[str, Any]] = []

    # 2. Real disposable Rust fault 1: consuming continuation byte outside truncated slice (`UTF_8`):
    assert fault_overread["schema"] == vds.CAPTURE_FAULT_SCHEMA and fault_overread["disposableOnly"] is True
    g_overread = vds.SymbolicDecodeGraph(
        fault_overread["symbolicCapture"], expected_param_names=("b0", "b1", "off", "len")
    )
    exp_f1 = fault_preds["overreadContinuationOutsideTruncatedSlice"]
    # Verify same-outside-suffix control `[0x41, 0x80]` at `(0, 1)` still returns `[0x0041]` (`'A'`) even under the fault!
    same_suf = exp_f1["sameOutsideSuffixControl"]
    same_suf_obs = g_overread.eval_single_point(
        {"b0": same_suf["buffer"][0], "b1": same_suf["buffer"][1], "off": same_suf["offset"], "len": same_suf["length"]}
    )
    assert same_suf_obs["validSlice"] and same_suf_obs["activeUnits"] == same_suf["unchangedUnits"]
    try:
        vds.compare_charset_2byte_against_jvm(
            "UTF_8",
            g_overread,
            jvm_raw[0:stride_cs],
            illegal_probes=illegal_probes,
        )
        raise AssertionError("fault-overread-continuation unexpectedly passed!")
    except vds.DecoderSliceRejection as exc:
        assert exc.kind == "semantic_mismatch" and exc.check == "two-byte-slice-decode-mismatch"
        fm = exc.first_mismatch
        assert fm is not None
        assert fm["buffer"] == exp_f1["firstBuffer"]
        assert fm["offset"] == exp_f1["firstOffset"]
        assert fm["length"] == exp_f1["firstLength"]
        assert fm["differingUnitIndex"] == exp_f1["differingUnitIndex"]
        assert fm["expectedUnitAtDiff"] == exp_f1["expectedUnit"]
        assert fm["actualUnitAtDiff"] == exp_f1["faultUnit"]
        assert fm["totalChangedCases"] == exp_f1["totalChangedCases"]
        control_verdicts.append(
            {
                "controlId": "fault-rust-overread-continuation-outside-truncated-slice",
                "status": "rejected_as_expected",
                "firstMismatch": fm,
                "sameOutsideSuffixControlVerified": same_suf_obs["activeUnits"],
            }
        )

    # 3. Real disposable Rust fault 2: mapping bytes > 127 in `US_ASCII` to Latin-1 instead of `0xFFFD`:
    assert fault_ascii["schema"] == vds.CAPTURE_FAULT_SCHEMA and fault_ascii["disposableOnly"] is True
    g_ascii_fault = vds.SymbolicDecodeGraph(
        fault_ascii["symbolicCapture"], expected_param_names=("b0", "b1", "off", "len")
    )
    exp_f2 = fault_preds["usAsciiHighBytesMappedToLatin1"]
    try:
        vds.compare_charset_2byte_against_jvm(
            "US_ASCII",
            g_ascii_fault,
            jvm_raw[stride_cs : 2 * stride_cs],
            illegal_probes=illegal_probes,
        )
        raise AssertionError("fault-ascii-latin1 unexpectedly passed!")
    except vds.DecoderSliceRejection as exc:
        assert exc.kind == "semantic_mismatch" and exc.check == "two-byte-slice-decode-mismatch"
        fm2 = exc.first_mismatch
        assert fm2 is not None
        assert fm2["buffer"] == exp_f2["firstBuffer"]
        assert fm2["offset"] == exp_f2["firstOffset"]
        assert fm2["length"] == exp_f2["firstLength"]
        assert fm2["differingUnitIndex"] == exp_f2["differingUnitIndex"]
        assert fm2["expectedUnitAtDiff"] == exp_f2["expectedUnit"]
        assert fm2["actualUnitAtDiff"] == exp_f2["faultUnit"]
        assert fm2["totalChangedCases"] == exp_f2["totalChangedCases"]
        control_verdicts.append(
            {
                "controlId": "fault-rust-us-ascii-high-bytes-mapped-to-latin1",
                "status": "rejected_as_expected",
                "firstMismatch": fm2,
            }
        )

    # 4. Duplicated input replacing another at CONSTANT total count `393,216`:
    dup_inventory = [(b_idx, s_idx) for b_idx in range(65536) for s_idx in range(6)]
    assert len(dup_inventory) == 393216
    # Replace `([0xC2, 0x80], off=0, len=1)` (`b_idx = 0xC280, s_idx = 1`) with duplicate of `([0x41, 0x80], off=0, len=1)`:
    replaced_pos = 0xC280 * 6 + 1
    dup_inventory[replaced_pos] = (0x4180, 1)
    assert len(dup_inventory) == 393216  # Constant total count!
    try:
        vds.verify_domain_inventory_multiplicity(dup_inventory)
        raise AssertionError("constant-count duplicate inventory unexpectedly passed!")
    except vds.DecoderSliceRejection as exc:
        assert exc.kind == "structural_refusal" and exc.check == "duplicate-and-missing-domain-coverage"
        assert exc.details["totalSeen"] == 393216
        assert exc.details["duplicateCount"] == 1 and exc.details["missingCount"] == 1
        control_verdicts.append(
            {
                "controlId": "fault-duplicate-replaces-missing-at-constant-393216-count",
                "status": "rejected_as_expected",
                "details": exc.details,
            }
        )

    # 4b. Constant-total duplicate inside the binary JVM reference table where BOTH the duplicated buffer
    #     `[0x41, 0x80]` and the replaced buffer `[0x41, 0x81]` at `(off=0, len=1)` decode to IDENTICAL UTF-16
    #     units (`[0x0041]`), proving call-site argument bindings in the binary catch same-output duplicates (`q207-input-bindings`):
    mut_jvm_cs = bytearray(jvm_raw[0:stride_cs])
    pos_4180_01 = (0x4180 * 6 + 1) * 8
    pos_4181_01 = (0x4181 * 6 + 1) * 8
    # Confirm their 5 output bytes `[len, u0_hi, u0_lo, u1_hi, u1_lo]` are indeed byte-for-byte identical:
    assert mut_jvm_cs[pos_4180_01 + 3 : pos_4180_01 + 8] == mut_jvm_cs[pos_4181_01 + 3 : pos_4181_01 + 8]
    mut_jvm_cs[pos_4181_01 : pos_4181_01 + 8] = mut_jvm_cs[pos_4180_01 : pos_4180_01 + 8]
    g_utf8_prod = vds.SymbolicDecodeGraph(
        cap2["charsets"]["UTF_8"], expected_param_names=("b0", "b1", "off", "len")
    )
    try:
        vds.compare_charset_2byte_against_jvm(
            "UTF_8",
            g_utf8_prod,
            bytes(mut_jvm_cs),
            illegal_probes=illegal_probes,
        )
        raise AssertionError("same-output duplicate in binary JVM table unexpectedly passed!")
    except vds.DecoderSliceRejection as exc:
        assert exc.kind == "structural_refusal" and exc.check == "duplicate-and-missing-domain-coverage"
        assert exc.details["firstDuplicate"] == {"buffer": [0x41, 0x80], "offset": 0, "length": 1}
        assert exc.details["firstMissing"] == {"buffer": [0x41, 0x81], "offset": 0, "length": 1}
        control_verdicts.append(
            {
                "controlId": "fault-jvm-binary-duplicate-with-identical-decoded-units",
                "status": "rejected_as_expected",
                "details": exc.details,
            }
        )

    # 5. Stopped / partial traversal (`393,215` entries, omitting the last `(0xFFFF, off=2, len=0)` empty-at-end slice):
    try:
        vds.verify_domain_inventory_multiplicity([(b, s) for b in range(65536) for s in range(6)][:-1])
        raise AssertionError("stopped traversal unexpectedly passed!")
    except vds.DecoderSliceRejection as exc:
        assert exc.kind == "structural_refusal" and exc.check == "incomplete-domain-coverage"
        control_verdicts.append(
            {"controlId": "fault-stopped-or-partial-traversal-393215", "status": "rejected_as_expected"}
        )

    # 6. Omitting empty-at-end slice `(2, 0)` across all buffers (`327,680` entries):
    try:
        vds.verify_domain_inventory_multiplicity([(b, s) for b in range(65536) for s in range(5)])
        raise AssertionError("missing empty-at-end slice unexpectedly passed!")
    except vds.DecoderSliceRejection as exc:
        assert exc.kind == "structural_refusal" and exc.check == "incomplete-domain-coverage"
        control_verdicts.append(
            {"controlId": "fault-missing-empty-slice-at-end-2-0", "status": "rejected_as_expected"}
        )

    # 7. Inactive backing storage comparison leak (comparing `cells[1]` when `length < 2` on `ISO_8859_1`):
    g_latin1 = vds.SymbolicDecodeGraph(
        cap2["charsets"]["ISO_8859_1"], expected_param_names=("b0", "b1", "off", "len")
    )
    try:
        vds.compare_charset_2byte_against_jvm(
            "ISO_8859_1",
            g_latin1,
            jvm_raw[2 * stride_cs : 3 * stride_cs],
            illegal_probes=illegal_probes,
            include_inactive_backing_cells=True,
        )
        raise AssertionError("inactive backing storage comparison unexpectedly passed!")
    except vds.DecoderSliceRejection as exc:
        assert exc.kind == "semantic_mismatch" and exc.check == "inactive-backing-storage-compared"
        control_verdicts.append(
            {
                "controlId": "fault-inactive-backing-storage-not-excluded",
                "status": "rejected_as_expected",
                "firstMismatch": exc.first_mismatch,
            }
        )

    # 8. Missing or unverified physical JVM identity (never turned into a passing domain):
    c_no_jvm = copy.deepcopy(cap2)
    c_no_jvm["provenance"]["pinnedPhysicalJvm"]["javaRuntimeVersion"] = ""
    try:
        vds.verify_production_captures(spec, c_no_jvm, cap4, repo_root=REPO_ROOT, verify_workspace_pins=False, spec_file_sha256=spec_sha)
        raise AssertionError("missing JVM identity unexpectedly passed!")
    except vds.DecoderSliceRejection as exc:
        assert exc.kind == "provenance_or_pin_refusal" and exc.check == "missing-or-unverified-jvm-oracle"
        control_verdicts.append({"controlId": "fault-missing-physical-jvm-never-passes", "status": "rejected_as_expected"})

    # 8b. Missing JDK `lib/modules` runtime binary pin (per `q207-input-bindings`):
    c_no_jmods = copy.deepcopy(cap2)
    c_no_jmods["provenance"]["pinnedPhysicalJvm"]["runtimeArtifactPins"]["libModulesImage"]["sha256"] = ""
    try:
        vds.verify_production_captures(spec, c_no_jmods, cap4, repo_root=REPO_ROOT, verify_workspace_pins=False, spec_file_sha256=spec_sha)
        raise AssertionError("missing lib/modules pin unexpectedly passed!")
    except vds.DecoderSliceRejection as exc:
        assert exc.kind == "provenance_or_pin_refusal" and exc.check == "missing-or-unverified-jvm-oracle"
        control_verdicts.append({"controlId": "fault-missing-jdk-lib-modules-runtime-pin", "status": "rejected_as_expected"})

    # 8c. Spliced 4-byte capture with a different `oracleClassSha256` (per `q207-consistency`):
    c4_spliced = copy.deepcopy(cap4)
    orig_oc_sha = c4_spliced["provenance"]["pinnedPhysicalJvm"]["oracleClassSha256"]
    c4_spliced["provenance"]["pinnedPhysicalJvm"]["oracleClassSha256"] = (
        ("0" if orig_oc_sha[0] != "0" else "1") + orig_oc_sha[1:]
    )
    try:
        vds.verify_production_captures(spec, cap2, c4_spliced, repo_root=REPO_ROOT, verify_workspace_pins=False, spec_file_sha256=spec_sha)
        raise AssertionError("spliced 4-byte oracleClassSha256 unexpectedly passed!")
    except vds.DecoderSliceRejection as exc:
        assert exc.kind == "provenance_or_pin_refusal" and exc.check == "cross-capture-provenance-mismatch"
        control_verdicts.append({"controlId": "fault-spliced-4byte-oracle-class-sha256", "status": "rejected_as_expected"})

    # 8d. `Cargo.lock` CaDiCaL checksum mismatch against pinned `lib/Cargo.lock` (per `q207-consistency`):
    c_bad_lock = copy.deepcopy(cap2)
    c_bad_lock["provenance"]["linkedSolver"]["cargoLock"]["checksum"] = "0" * 64
    try:
        vds.verify_production_captures(spec, c_bad_lock, cap4, repo_root=REPO_ROOT, verify_workspace_pins=False, spec_file_sha256=spec_sha)
        raise AssertionError("tampered Cargo.lock checksum unexpectedly passed!")
    except vds.DecoderSliceRejection as exc:
        assert exc.kind == "provenance_or_pin_refusal" and exc.check == "linked-solver-lock-mismatch"
        control_verdicts.append({"controlId": "fault-cargo-lock-cadical-checksum-mismatch", "status": "rejected_as_expected"})

    # 9. Symbolic slice selection not exercised (`shiftCellsSymbolicBitSteps = 0`):
    c_no_shift = copy.deepcopy(cap2)
    c_no_shift["charsets"]["UTF_8"]["symbolicExerciseCounters"]["shiftCellsSymbolicBitSteps"] = 0
    try:
        vds.verify_production_captures(spec, c_no_shift, cap4, repo_root=REPO_ROOT, verify_workspace_pins=False, spec_file_sha256=spec_sha)
        raise AssertionError("unexercised shift_cells unexpectedly passed!")
    except vds.DecoderSliceRejection as exc:
        assert exc.kind == "structural_refusal" and exc.check == "symbolic-slice-selection-not-exercised"
        control_verdicts.append({"controlId": "fault-symbolic-shift-cells-not-exercised", "status": "rejected_as_expected"})

    # 10. Symbolic conditional writes not exercised (`writeSymbolicCursorCalls = 0`):
    c_no_write = copy.deepcopy(cap2)
    c_no_write["charsets"]["UTF_8"]["symbolicExerciseCounters"]["writeSymbolicCursorCalls"] = 0
    try:
        vds.verify_production_captures(spec, c_no_write, cap4, repo_root=REPO_ROOT, verify_workspace_pins=False, spec_file_sha256=spec_sha)
        raise AssertionError("unexercised symbolic write unexpectedly passed!")
    except vds.DecoderSliceRejection as exc:
        assert exc.kind == "structural_refusal" and exc.check == "symbolic-conditional-writes-not-exercised"
        control_verdicts.append({"controlId": "fault-symbolic-conditional-writes-not-exercised", "status": "rejected_as_expected"})

    # 11. Longer 4-byte cases folded into 2-byte exhaustive count (`excludedFromTwoByteExhaustiveCount = False`):
    c_unsep = copy.deepcopy(cap4)
    c_unsep["excludedFromTwoByteExhaustiveCount"] = False
    try:
        vds.verify_production_captures(spec, cap2, c_unsep, repo_root=REPO_ROOT, verify_workspace_pins=False, spec_file_sha256=spec_sha)
        raise AssertionError("unseparated 4-byte cases unexpectedly passed!")
    except vds.DecoderSliceRejection as exc:
        assert exc.kind == "structural_refusal" and exc.check == "longer-cases-not-separated"
        control_verdicts.append({"controlId": "fault-longer-cases-not-separated", "status": "rejected_as_expected"})

    # 12. `StandardCharsets.UTF_16` engine-boundary refusal lost:
    c_no_utf16 = copy.deepcopy(cap4)
    c_no_utf16["utf16BoundaryRefusal"]["publicBmcCheckVerdict"] = "Verified"
    try:
        vds.verify_production_captures(spec, cap2, c_no_utf16, repo_root=REPO_ROOT, verify_workspace_pins=False, spec_file_sha256=spec_sha)
        raise AssertionError("missing UTF_16 refusal unexpectedly passed!")
    except vds.DecoderSliceRejection as exc:
        assert exc.kind == "structural_refusal" and exc.check == "utf16-boundary-refusal-missing"
        control_verdicts.append({"controlId": "fault-utf16-engine-refusal-lost", "status": "rejected_as_expected"})

    # 13. Surrogate 3-byte group `ED A0 80` split into 3 replacement characters instead of 1 malformed group:
    c_bad_surr = copy.deepcopy(cap4)
    for row in c_bad_surr["jvmTargetedObservations"]:
        if row["caseId"] == "surrogate-ud800-single-malformed-group":
            row["jvmLength"] = 3
            row["jvmUnits"] = [0xFFFD, 0xFFFD, 0xFFFD]
    try:
        vds.verify_production_captures(spec, cap2, c_bad_surr, repo_root=REPO_ROOT, verify_workspace_pins=False, spec_file_sha256=spec_sha)
        raise AssertionError("surrogate mismatch unexpectedly passed!")
    except vds.DecoderSliceRejection as exc:
        assert exc.kind == "semantic_mismatch" and exc.check == "targeted-longer-slice-mismatch"
        control_verdicts.append({"controlId": "fault-surrogate-group-split-mismatch", "status": "rejected_as_expected"})

    # 14 & 15. Dependency reopening controls (`lib/src/bmc/decode.rs` and `lib/src/bmc/bits.rs` 1-byte edits in scratch):
    fault_trees = scratch_base / "fault-trees"
    t_decode = fault_trees / "changed-decode-rs"
    t_bits = fault_trees / "changed-bits-rs"
    try:
        _build_disposable_dependency_tree(REPO_ROOT, t_decode, mutate_rel="lib/src/bmc/decode.rs")
        try:
            vds.verify_production_captures(spec, cap2, cap4, repo_root=t_decode, verify_workspace_pins=True, spec_file_sha256=spec_sha)
            raise AssertionError("decode.rs edit unexpectedly passed!")
        except vds.DecoderSliceRejection as exc:
            assert exc.kind == "provenance_or_pin_refusal" and exc.check == "reopened-by-dependency-change"
            control_verdicts.append({"controlId": "fault-reopened-by-decode-rs-edit", "status": "rejected_as_expected"})

        _build_disposable_dependency_tree(REPO_ROOT, t_bits, mutate_rel="lib/src/bmc/bits.rs")
        try:
            vds.verify_production_captures(spec, cap2, cap4, repo_root=t_bits, verify_workspace_pins=True, spec_file_sha256=spec_sha)
            raise AssertionError("bits.rs edit unexpectedly passed!")
        except vds.DecoderSliceRejection as exc:
            assert exc.kind == "provenance_or_pin_refusal" and exc.check == "reopened-by-dependency-change"
            control_verdicts.append({"controlId": "fault-reopened-by-bits-rs-edit", "status": "rejected_as_expected"})
    finally:
        shutil.rmtree(fault_trees, ignore_errors=True)

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    return {
        "schema": "decoder-slices-check-report/v1",
        "status": "all_checks_passed",
        "offlineZeroSubprocesses": True,
        "exhaustiveTwoByteComparisonsVerified": pos_verdict["exhaustiveTwoByteTotalComparisons"],
        "separateTargetedFourByteVerified": pos_verdict["separateTargetedFourByteVerifiedCount"],
        "faultAndCoverageControlsRejectedCount": len(control_verdicts),
        "offlineSuiteWallMs": elapsed_ms,
        "positiveVerdict": pos_verdict,
        "controlVerdicts": control_verdicts,
    }


def run_generate(*, scratch_root: Path | None = None) -> dict[str, Any]:
    import capture_decoder_slices as cds  # noqa: PLC0415

    t0 = time.perf_counter()
    pool = cds.DisposableDecoderPool(scratch_root=scratch_root, repo_root=REPO_ROOT)
    gen_info = cds.generate_all_artifacts(SPEC_PATH, CAPTURES_DIR, pool=pool)

    # Confirm `lib/` and Q179 were untouched by disposable generation:
    live_crate = vds.recompute_crate_manifest_pure(REPO_ROOT)
    assert live_crate["manifestSha256"] == pool.ws_info["crateCompilationUnit"]["manifestSha256"]
    q179_sha = vds.sha256_file(REPO_ROOT / vds.EXPECTED_Q179_VERIFIER_REL)

    with forbid_subprocess_execution():
        check_report = run_offline_checks(scratch_root=pool.scratch_root)

    total_wall_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    SUMMARY_PATH.parent.mkdir(parents=True, exist_ok=True)
    summary_doc = {
        "schema": "decoder-slices-summary/v1",
        "experiment": "verification/experiments/decoder-slices",
        "workspaceBaseRevision": pool.ws_info["workspaceBaseRevision"],
        "toolIdentities": {
            "rustcVersion": pool.ws_info["rustcVersion"],
            "cargoVersion": pool.ws_info["cargoVersion"],
            "pythonVersion": pool.ws_info["pythonVersion"],
            "javacVersion": pool.ws_info["javacVersion"],
            "cargoProfile": pool.ws_info["cargoProfile"],
        },
        "generationMetrics": {
            "javacMetrics": gen_info["javacMetrics"],
            "jvmExhaustive2Metrics": gen_info["jvmExhaustive2Metrics"],
            "jvmTargeted4Metrics": gen_info["jvmTargeted4Metrics"],
            "rustProbeExecMetrics": gen_info["rustProbeExecMetrics"],
            "disposableBuildMetrics": gen_info["disposableBuildMetrics"],
        },
        "immutabilityChecks": {
            "libCrateManifestUnchanged": True,
            "libCrateTotalFiles": live_crate["totalFileCount"],
            "libCrateManifestSha256": live_crate["manifestSha256"],
            "q179VerifyDeferredUnchangedSha256": q179_sha,
        },
        "offlineVerificationSuite": check_report,
        "generateTotalWallMs": total_wall_ms,
    }
    SUMMARY_PATH.write_text(json.dumps(summary_doc, indent=2) + "\n", encoding="utf-8")
    return summary_doc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Run zero-subprocess exhaustive + fault control suite (default).")
    mode.add_argument("--generate", action="store_true", help="Run disposable Rust + physical-JVM captures, then --check.")
    parser.add_argument("--scratch-dir", type=Path, default=None)
    args = parser.parse_args(argv)

    if args.generate:
        summary = run_generate(scratch_root=args.scratch_dir)
        suite = summary["offlineVerificationSuite"]
        print(
            json.dumps(
                {
                    "mode": "generate+check",
                    "status": suite["status"],
                    "workspaceBaseRevision": summary["workspaceBaseRevision"],
                    "exhaustiveTwoByteComparisonsVerified": suite["exhaustiveTwoByteComparisonsVerified"],
                    "separateTargetedFourByteVerified": suite["separateTargetedFourByteVerified"],
                    "faultAndCoverageControlsRejectedCount": suite["faultAndCoverageControlsRejectedCount"],
                    "offlineSuiteWallMs": suite["offlineSuiteWallMs"],
                    "generateTotalWallMs": summary["generateTotalWallMs"],
                    "summaryPath": SUMMARY_PATH.relative_to(REPO_ROOT).as_posix(),
                },
                indent=2,
            )
        )
        return 0

    with forbid_subprocess_execution():
        report = run_offline_checks(scratch_root=args.scratch_dir)
    print(
        json.dumps(
            {
                "mode": "check",
                "status": report["status"],
                "offlineZeroSubprocesses": report["offlineZeroSubprocesses"],
                "exhaustiveTwoByteComparisonsVerified": report["exhaustiveTwoByteComparisonsVerified"],
                "separateTargetedFourByteVerified": report["separateTargetedFourByteVerified"],
                "faultAndCoverageControlsRejectedCount": report["faultAndCoverageControlsRejectedCount"],
                "offlineSuiteWallMs": report["offlineSuiteWallMs"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
