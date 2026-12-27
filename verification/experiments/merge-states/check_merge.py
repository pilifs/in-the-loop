#!/usr/bin/env python3
"""Repeatable generator and zero-subprocess offline check runner for Q203 (`java/merge-states`).

Modes:
  - `--check` (default): Runs 100% offline with subprocess execution forbidden (`subprocess.*`,
    `os.system`, `os.popen` monkeypatched to fail immediately). Verifies all 3 saved positive
    captures (`direct-two-stage`, `heap-same-shape`, `compiled-branch-fixture`), all 3 real-Rust
    harmless controls, reviewer `lc-r-4`'s independent `(1, 0, 1, 1)` mixed-tuple valuation and
    non-prefix `[u, h, g]` vs `[-g, v, h]` conjunct ordering, live frame-root `collect()` survival,
    valid predecessor `Model` snapshots, live same-shape `absorb` selection evidence, and 20 fresh
    disposable fault/reopening controls.
  - `--generate`: Compiles and runs the disposable `unmodified-baseline` and `instrumented-capture`
    Rust binaries outside the checkout under `~/.cache/in-the-loop/lc-4-q203/` (never modifying
    `lib/` or Q178..Q182), writes `captures/*.capture.json`, switches into `forbid_subprocess_execution()`,
    runs the complete `--check` suite, and writes `results/merge-summary.json`.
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
SPECS_DIR = HERE / "specs"
CAPTURES_DIR = HERE / "captures"
SUMMARY_PATH = HERE / "results" / "merge-summary.json"

if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import verify_merge as vm  # noqa: E402

POSITIVE_CASES = (
    ("direct-two-stage", SPECS_DIR / "direct-two-stage.json", CAPTURES_DIR / "direct-two-stage.capture.json"),
    ("heap-same-shape", SPECS_DIR / "heap-same-shape.json", CAPTURES_DIR / "heap-same-shape.capture.json"),
    ("compiled-branch-fixture", SPECS_DIR / "compiled-branch-fixture.json", CAPTURES_DIR / "compiled-branch-fixture.capture.json"),
)


def default_scratch_root() -> Path:
    env_tmp = os.environ.get("TMPDIR", "").strip()
    if env_tmp:
        p = Path(env_tmp).resolve()
        if not str(p).startswith("/tmp") and not p.is_relative_to(REPO_ROOT):
            return p / "lc-4-q203"
    return Path.home() / ".cache" / "in-the-loop" / "lc-4-q203"


@contextmanager
def forbid_subprocess_execution() -> Iterator[None]:
    """Guarantee `--check` executes zero external processes or solvers."""

    def _blocked(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError(f"subprocess execution is forbidden during offline check_merge --check: {args!r}")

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


def _append_gate(gate_graph: dict[str, Any], op: str, *args: int) -> int:
    new_var = int(gate_graph["maxVar"]) + 1
    gate_graph["maxVar"] = new_var
    gate_graph["gates"].append([new_var, op, *args])
    return new_var


def _expect_rejection(
    control_id: str,
    spec: dict[str, Any],
    mutated_capture: dict[str, Any],
    *,
    expected_kind: str,
    expected_check: str,
    repo_root: Path = REPO_ROOT,
    verify_workspace_pins: bool = False,
    spec_file_sha256: str | None = None,
) -> dict[str, Any]:
    try:
        verdict = vm.verify_merge_capture(
            spec,
            mutated_capture,
            repo_root=repo_root,
            verify_workspace_pins=verify_workspace_pins,
            spec_file_sha256=spec_file_sha256,
        )
    except vm.MergeDiagnosticRejection as exc:
        if exc.kind != expected_kind or exc.check != expected_check:
            raise AssertionError(
                f"{control_id}: expected rejection ({expected_kind!r}, {expected_check!r}), "
                f"got ({exc.kind!r}, {exc.check!r}): {exc.reason}"
            ) from exc
        return {
            "controlId": control_id,
            "status": "rejected_as_expected",
            "expectedKind": expected_kind,
            "expectedCheck": expected_check,
            "reason": exc.reason,
            "firstDifferingInput": exc.first_differing_input,
            "reviewerHighlightObservation": exc.reviewer_highlight_observation,
            "details": exc.details,
        }
    raise AssertionError(f"{control_id}: unexpectedly accepted mutated input: {verdict!r}")


def _build_disposable_dependency_tree(base_repo: Path, dst_root: Path, *, mutate_rel: str) -> None:
    """Create a lightweight symlinked tree outside checkout with a 1-byte mutation in `mutate_rel`."""
    if dst_root.exists():
        shutil.rmtree(dst_root)
    (dst_root / "lib").mkdir(parents=True, exist_ok=True)
    for top_rel in (
        "verification/experiments/merge-states/capture_merge.py",
        "verification/experiments/deferred-queries/verify_deferred.py",
    ):
        tp = dst_root / top_rel
        tp.parent.mkdir(parents=True, exist_ok=True)
        os.symlink(base_repo / top_rel, tp)

    for dirpath, dirnames, filenames in os.walk(base_repo / "lib"):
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

    loaded: dict[str, tuple[dict[str, Any], str, dict[str, Any]]] = {}
    positive_results: list[dict[str, Any]] = []

    for case_id, spec_path, cap_path in POSITIVE_CASES:
        if not spec_path.is_file() or not cap_path.is_file():
            raise FileNotFoundError(f"missing spec or saved capture for {case_id}: {spec_path}, {cap_path}")
        spec_bytes = spec_path.read_bytes()
        spec_sha = vm.sha256_bytes(spec_bytes)
        spec_obj = json.loads(spec_bytes.decode("utf-8"))
        cap_obj = json.loads(cap_path.read_text(encoding="utf-8"))
        verdict = vm.verify_merge_capture(
            spec_obj,
            cap_obj,
            repo_root=REPO_ROOT,
            verify_workspace_pins=True,
            spec_file_sha256=spec_sha,
        )
        loaded[case_id] = (spec_obj, spec_sha, cap_obj)
        positive_results.append(verdict)

    # Assert key positive invariants across the 3 evidence modes:
    direct_verdict = positive_results[0]
    assert direct_verdict["domainSize"] == 8192
    assert len(direct_verdict["joinsVerified"]) == 2
    assert direct_verdict["joinsVerified"][0]["core4BitCounts"] == {"armA": 2, "armB": 2, "neither": 12}
    assert direct_verdict["joinsVerified"][0]["reviewerHighlightObservation"]["reachedArm"] == "arm_b"
    assert (
        direct_verdict["joinsVerified"][0]["reviewerHighlightObservation"]["joinedTuple"]["local_review_i32"] == 43
        and direct_verdict["joinsVerified"][0]["reviewerHighlightObservation"]["joinedTuple"]["array_cell0_review_i32"] == -101
    )
    assert len(direct_verdict["joinsVerified"][0]["omittedOrMarkedDecidedExplanations"]) == 1
    assert [h["variantId"] for h in direct_verdict["harmlessControlsVerified"]] == [
        "harmless-predecessor-reordering",
        "harmless-non-prefix-common-conjunct-order",
        "harmless-redundant-condition",
    ]

    heap_verdict = positive_results[1]
    assert heap_verdict["domainSize"] == 8192
    assert len(heap_verdict["joinsVerified"]) == 2

    bc_verdict = positive_results[2]
    assert bc_verdict["domainSize"] == 65536
    assert len(bc_verdict["joinsVerified"]) == 6
    assert bc_verdict["bytecodeMergedVsUnmerged"]["mergedMerges"] == 6
    assert bc_verdict["bytecodeMergedVsUnmerged"]["unmergedMerges"] == 0
    assert [c["unmergedPathsCompared"] for c in bc_verdict["bytecodeMergedVsUnmerged"]["joinPointComparisons"]] == [2, 3]

    # High-row spot-check (`h=g=u=v=w=1, x=127`, index 8191, per `q203-mask`) + bytecode `Engine.params` verification:
    d_spec_chk, _, d_cap_chk = loaded["direct-two-stage"]
    d_eval_chk = vm.GateGraphEvaluator(d_spec_chk["inputs"], d_cap_chk["sharedInputMap"], d_cap_chk["gateGraph"])
    high_idx = d_eval_chk.encode_input_to_index({"h": 1, "g": 1, "u": 1, "v": 1, "w": 1, "x": 127})
    assert high_idx == 8191
    high_j1_tup = d_eval_chk.decode_path_tuple_at_index(d_cap_chk["joins"][0]["mergedSuccessor"], high_idx)
    assert high_j1_tup["local_review_i32"] == -17
    assert high_j1_tup["local_sym_i32"] == 2 * 127 - 5
    assert high_j1_tup["local_sym_i64"] == (127 << 33) - 17
    assert high_j1_tup["array_cell0_review_i32"] == 91
    assert high_j1_tup["array_cell1_sym_i32"] == (127 ^ 0x5A)
    high_j2_tup = d_eval_chk.decode_path_tuple_at_index(d_cap_chk["joins"][1]["mergedSuccessor"], high_idx)
    assert high_j2_tup["local_sym_i32"] == (2 * 127 - 5) + 127 + 7
    assert high_j2_tup["local_sym_i64"] == ((127 << 33) - 17) + 1024
    assert high_j2_tup["array_cell1_sym_i32"] == (127 ^ 0x5A) - 3

    # Execute fresh disposable negative / reopening controls:
    d_spec, d_spec_sha, d_cap = loaded["direct-two-stage"]
    h_spec, h_spec_sha, h_cap = loaded["heap-same-shape"]
    b_spec, b_spec_sha, b_cap = loaded["compiled-branch-fixture"]

    fault_results: list[dict[str, Any]] = []

    # 1. Flip selector of JUST ONE payload (`array_cell0_review_i32` in `join_1_primary_arms`):
    #    On Arm B (`(h,g,u,v)=(1,0,1,1)`), `local_review_i32` stays `43` (Arm B) while `array_cell0_review_i32`
    #    flips from `-101` (Arm B) to `91` (Arm A), yielding reviewer lc-r-4's mixed tuple `(43, 91)`!
    c1 = copy.deepcopy(d_cap)
    j1 = c1["joins"][0]
    a_c0_bits = j1["predecessors"][0]["slots"]["array_cell0_review_i32"]["bits"]
    b_c0_bits = j1["predecessors"][1]["slots"]["array_cell0_review_i32"]["bits"]
    j_c0_bits = j1["mergedSuccessor"]["slots"]["array_cell0_review_i32"]["bits"]
    gate_map = {int(g[0]): g for g in c1["gateGraph"]["gates"]}
    takes_into_lit: int | None = None
    for ab, bb, jb in zip(a_c0_bits, b_c0_bits, j_c0_bits):
        if int(ab) == 1 and int(bb) == -1:
            takes_into_lit = int(jb)
            break
        if int(ab) == -1 and int(bb) == 1:
            takes_into_lit = -int(jb)
            break
        g_rec = gate_map.get(abs(int(jb)))
        if g_rec is not None and g_rec[1] == "ite":
            takes_into_lit = int(g_rec[2])
            break
    assert takes_into_lit is not None, "expected distinct bit or ITE selector in array_cell0_review_i32"
    flipped_c0_bits: list[int] = []
    for ab, bb in zip(a_c0_bits, b_c0_bits):
        if ab == bb:
            flipped_c0_bits.append(int(ab))
        else:
            # Flip selector `takes_into_lit` -> `-takes_into_lit`: chooses Arm B on A and Arm A (`91`) on B!
            flipped_c0_bits.append(_append_gate(c1["gateGraph"], "ite", -takes_into_lit, int(ab), int(bb)))
    j1["mergedSuccessor"]["slots"]["array_cell0_review_i32"]["bits"] = flipped_c0_bits
    r1 = _expect_rejection(
        "fault-flip-one-payload-selector",
        d_spec,
        c1,
        expected_kind="semantic_mismatch",
        expected_check="joint-tuple-value-mismatch",
        spec_file_sha256=d_spec_sha,
    )
    assert r1["firstDifferingInput"]["differingSlots"] == ["array_cell0_review_i32"]
    assert r1["firstDifferingInput"]["mixedIncompatibleTuple"] is True
    assert r1["reviewerHighlightObservation"]["reachedArm"] == "arm_b"
    assert [
        r1["reviewerHighlightObservation"]["originalPredecessorTuple"]["local_review_i32"],
        r1["reviewerHighlightObservation"]["originalPredecessorTuple"]["array_cell0_review_i32"],
    ] == [43, -101]
    assert [
        r1["reviewerHighlightObservation"]["joinedTuple"]["local_review_i32"],
        r1["reviewerHighlightObservation"]["joinedTuple"]["array_cell0_review_i32"],
    ] == [43, 91]
    # Explicitly confirm per-slot marginal blind spot at `(1, 0, 1, 1, 1, 0)`:
    # `43 in {-17, 43}` and `91 in {91, -101}` both hold marginally, yet `(43, 91) not in {(-17, 91), (43, -101)}`!
    r1["perSlotMarginalBlindSpotConfirmed"] = {
        "localInPredecessorSet": 43 in (-17, 43),
        "cell0InPredecessorSet": 91 in (91, -101),
        "jointPairInPredecessorSet": (43, 91) in ((-17, 91), (43, -101)),
    }
    assert r1["perSlotMarginalBlindSpotConfirmed"] == {
        "localInPredecessorSet": True,
        "cell0InPredecessorSet": True,
        "jointPairInPredecessorSet": False,
    }
    fault_results.append(r1)

    # 2. Drop real residual guard `u` from Arm A inside `joined_1.cond` (`either` becomes `g || (-g && v)`):
    c2 = copy.deepcopy(d_cap)
    in_vars = {entry["name"]: int(entry["vars"][0]) for entry in c2["sharedInputMap"] if entry["kind"] == "bool"}
    not_g_and_v = _append_gate(c2["gateGraph"], "and", -in_vars["g"], in_vars["v"])
    neither_g_nor_bv = _append_gate(c2["gateGraph"], "and", -in_vars["g"], -not_g_and_v)
    widened_either = -neither_g_nor_bv
    c2["joins"][0]["mergedSuccessor"]["cond"] = [in_vars["h"], widened_either]
    r2 = _expect_rejection(
        "fault-drop-real-residual-guard",
        d_spec,
        c2,
        expected_kind="semantic_mismatch",
        expected_check="joined-guard-not-exact-union",
        spec_file_sha256=d_spec_sha,
    )
    assert r2["firstDifferingInput"]["mismatchKind"] == "over_admitted_unreachable_input"
    assert r2["firstDifferingInput"]["originalReachedArm"] == "neither"
    assert (
        r2["firstDifferingInput"]["input"]["h"] == 1
        and r2["firstDifferingInput"]["input"]["g"] == 1
        and r2["firstDifferingInput"]["input"]["u"] == 0
    )
    fault_results.append(r2)

    # 3. Remove common prefix condition `h` from `joined_1.cond`:
    c3 = copy.deepcopy(d_cap)
    c3["joins"][0]["mergedSuccessor"]["cond"] = [
        lit for lit in c3["joins"][0]["mergedSuccessor"]["cond"] if int(lit) != in_vars["h"]
    ]
    r3 = _expect_rejection(
        "fault-remove-common-condition",
        d_spec,
        c3,
        expected_kind="semantic_mismatch",
        expected_check="joined-guard-not-exact-union",
        spec_file_sha256=d_spec_sha,
    )
    assert r3["firstDifferingInput"]["mismatchKind"] == "over_admitted_unreachable_input"
    assert r3["firstDifferingInput"]["originalReachedArm"] == "neither"
    assert r3["firstDifferingInput"]["input"]["h"] == 0
    fault_results.append(r3)

    # 4. Arbitrary non-implied marked `decided` fact (`u` marked in `arm_a.decided`):
    c4 = copy.deepcopy(d_cap)
    c4["joins"][0]["predecessors"][0]["decided"].append(in_vars["u"])
    r4 = _expect_rejection(
        "fault-invalid-marked-decided-fact",
        d_spec,
        c4,
        expected_kind="semantic_mismatch",
        expected_check="invalid-marked-decided-fact",
        spec_file_sha256=d_spec_sha,
    )
    assert (
        r4["firstDifferingInput"]["input"]["h"] == 1
        and r4["firstDifferingInput"]["input"]["g"] == 1
        and r4["firstDifferingInput"]["input"]["u"] == 0
    )
    fault_results.append(r4)

    # 5. Overlapping predecessor guards (`[h, u, d_a]` and `[h, v]`, omitting `g` / `-g`) with incompatible values:
    c5 = copy.deepcopy(d_cap)
    d_a_lit = int(c5["joins"][0]["predecessors"][0]["decided"][0])
    c5["joins"][0]["predecessors"][0]["cond"] = [in_vars["h"], in_vars["u"], d_a_lit]
    c5["joins"][0]["predecessors"][1]["cond"] = [in_vars["h"], in_vars["v"]]
    r5 = _expect_rejection(
        "fault-overlapping-guards-incompatible-values",
        d_spec,
        c5,
        expected_kind="semantic_mismatch",
        expected_check="overlapping-predecessor-guards",
        spec_file_sha256=d_spec_sha,
    )
    assert r5["firstDifferingInput"]["reachedArm"] == "both_overlap"
    assert r5["firstDifferingInput"]["incompatiblePayloads"] is True
    assert (
        r5["firstDifferingInput"]["input"]["h"] == 1
        and r5["firstDifferingInput"]["input"]["u"] == 1
        and r5["firstDifferingInput"]["input"]["v"] == 1
    )
    fault_results.append(r5)

    # 6. Matching final `Verdict::Verified` and `merges == 6` on `MergeFixture` while 1 bit of `array_cell1_sym_i32` is corrupted:
    c6 = copy.deepcopy(b_cap)
    c6["joins"][0]["mergedSuccessor"]["slots"]["array_cell1_sym_i32"]["bits"][0] = -int(
        c6["joins"][0]["mergedSuccessor"]["slots"]["array_cell1_sym_i32"]["bits"][0]
    )
    r6 = _expect_rejection(
        "fault-matching-verdict-and-merge-count-masks-corrupted-slot",
        b_spec,
        c6,
        expected_kind="semantic_mismatch",
        expected_check="joint-tuple-value-mismatch",
        spec_file_sha256=b_spec_sha,
    )
    assert "array_cell1_sym_i32" in r6["firstDifferingInput"]["differingSlots"]
    fault_results.append(r6)

    # 7. Internally self-consistent merged join that drifts from `unmergedRun` on `MergeFixture`:
    c7 = copy.deepcopy(b_cap)
    for snap in (
        c7["joins"][0]["predecessors"][0],
        c7["joins"][0]["predecessors"][1],
        c7["joins"][0]["mergedSuccessor"],
    ):
        snap["slots"]["local_sym_i32"]["bits"][0] = -int(snap["slots"]["local_sym_i32"]["bits"][0])
    r7 = _expect_rejection(
        "fault-merged-vs-unmerged-bytecode-drift",
        b_spec,
        c7,
        expected_kind="semantic_mismatch",
        expected_check="merged-vs-unmerged-tuple-mismatch",
        spec_file_sha256=b_spec_sha,
    )
    fault_results.append(r7)

    # 8. Signed 64-bit `long` width truncation (zeroing upper 32 bits `32..63` of `local_sym_i64` to FALSE `-1`):
    c8 = copy.deepcopy(d_cap)
    for bit_idx in range(32, 64):
        c8["joins"][0]["mergedSuccessor"]["slots"]["local_sym_i64"]["bits"][bit_idx] = -1
    r8 = _expect_rejection(
        "fault-signed-64bit-width-truncation",
        d_spec,
        c8,
        expected_kind="semantic_mismatch",
        expected_check="joint-tuple-value-mismatch",
        spec_file_sha256=d_spec_sha,
    )
    assert "local_sym_i64" in r8["firstDifferingInput"]["differingSlots"]
    fault_results.append(r8)

    # 9. Heap symbolic reference `Val::C(Choice)` target swap (`Some(1)` <-> `Some(2)`):
    c9 = copy.deepcopy(h_cap)
    opts9 = c9["joins"][0]["mergedSuccessor"]["slots"]["selected_box_ref"]["options"]
    opts9[0]["target"], opts9[1]["target"] = opts9[1]["target"], opts9[0]["target"]
    r9 = _expect_rejection(
        "fault-heap-symbolic-ref-target-swap",
        h_spec,
        c9,
        expected_kind="semantic_mismatch",
        expected_check="joint-tuple-value-mismatch",
        spec_file_sha256=h_spec_sha,
    )
    assert "selected_box_ref" in r9["firstDifferingInput"]["differingSlots"]
    assert "selected_box_deref_value_i32" in r9["firstDifferingInput"]["differingSlots"]
    fault_results.append(r9)

    # 10. Shared input variable identity collision (`v` mapped to `u`'s variable ID):
    c10 = copy.deepcopy(d_cap)
    c10["sharedInputMap"][3]["vars"] = list(c10["sharedInputMap"][2]["vars"])
    fault_results.append(
        _expect_rejection(
            "fault-shared-input-remap-collision",
            d_spec,
            c10,
            expected_kind="structural_refusal",
            expected_check="shared-input-map-mismatch",
            spec_file_sha256=d_spec_sha,
        )
    )

    # 11. Invalid predecessor `Model` snapshot at merge entry (`h=0` in `arm_a.firstModelInputVars`, from `q203-live-roots`):
    c11 = copy.deepcopy(d_cap)
    c11["joins"][0]["predecessors"][0]["firstModelInputVars"][str(in_vars["h"])] = 0
    fault_results.append(
        _expect_rejection(
            "fault-invalid-predecessor-model-snapshot",
            d_spec,
            c11,
            expected_kind="structural_refusal",
            expected_check="invalid-predecessor-at-merge-entry",
            spec_file_sha256=d_spec_sha,
        )
    )

    # 12. Unrooted / dead observed heap object (`frameRootTargets = []`, from `q203-live-roots`):
    c12 = copy.deepcopy(d_cap)
    c12["joins"][0]["predecessors"][0]["shapeSummary"]["frameRootTargets"] = []
    fault_results.append(
        _expect_rejection(
            "fault-unrooted-dead-observed-object",
            d_spec,
            c12,
            expected_kind="structural_refusal",
            expected_check="unrooted-or-dead-observed-object",
            spec_file_sha256=d_spec_sha,
        )
    )

    # 13. Missing live same-shape selection evidence (`sameShapeAbsorbSelectedCount` < `engineMergesTotal`, from `q203-live-roots`):
    c13 = copy.deepcopy(d_cap)
    c13["modeChecks"]["sameShapeAbsorbSelectedCount"] = int(c13["engineMergesTotal"]) - 1
    fault_results.append(
        _expect_rejection(
            "fault-missing-same-shape-selection-evidence",
            d_spec,
            c13,
            expected_kind="structural_refusal",
            expected_check="missing-same-shape-selection-evidence",
            spec_file_sha256=d_spec_sha,
        )
    )

    # 14. Out-of-scope cycle positions enabled (`hasCyclePositions = True`):
    c14 = copy.deepcopy(d_cap)
    c14["modeChecks"]["hasCyclePositions"] = True
    fault_results.append(
        _expect_rejection(
            "fault-out-of-scope-cycle-positions",
            d_spec,
            c14,
            expected_kind="structural_refusal",
            expected_check="out-of-scope-merge-mode",
            spec_file_sha256=d_spec_sha,
        )
    )

    # 15. Out-of-scope different-shape heap alignment (`differentObjectShapesAlignedCount = 1`):
    c15 = copy.deepcopy(h_cap)
    c15["modeChecks"]["differentObjectShapesAlignedCount"] = 1
    fault_results.append(
        _expect_rejection(
            "fault-out-of-scope-different-shape-align",
            h_spec,
            c15,
            expected_kind="structural_refusal",
            expected_check="out-of-scope-merge-mode",
            spec_file_sha256=h_spec_sha,
        )
    )

    # 16. Out-of-scope unknown array on predecessor (`hasUnknownArrays = True`):
    c16 = copy.deepcopy(d_cap)
    c16["joins"][0]["predecessors"][0]["hasUnknownArrays"] = True
    fault_results.append(
        _expect_rejection(
            "fault-out-of-scope-unknown-array",
            d_spec,
            c16,
            expected_kind="structural_refusal",
            expected_check="out-of-scope-merge-mode",
            spec_file_sha256=d_spec_sha,
        )
    )

    # 17. Mixed evidence modes (`bytecodeFixtureEvidence` attached to `direct-two-stage`):
    c17 = copy.deepcopy(d_cap)
    c17["bytecodeFixtureEvidence"] = copy.deepcopy(b_cap["bytecodeFixtureEvidence"])
    fault_results.append(
        _expect_rejection(
            "fault-mixed-evidence-modes-forbidden",
            d_spec,
            c17,
            expected_kind="structural_refusal",
            expected_check="mixed-evidence-modes-forbidden",
            spec_file_sha256=d_spec_sha,
        )
    )

    # 18. Zero merges on compiled branch fixture `mergedRun`:
    c18 = copy.deepcopy(b_cap)
    c18["bytecodeFixtureEvidence"]["mergedRun"]["outcome"]["merges"] = 0
    fault_results.append(
        _expect_rejection(
            "fault-zero-merges-on-merged-fixture",
            b_spec,
            c18,
            expected_kind="structural_refusal",
            expected_check="merge-did-not-occur",
            spec_file_sha256=b_spec_sha,
        )
    )

    # 19. Missing tool identity (`rustcVersion = ""`) is never inferred from host toolchain:
    c19 = copy.deepcopy(d_cap)
    c19["provenance"]["toolIdentities"]["rustcVersion"] = ""
    fault_results.append(
        _expect_rejection(
            "fault-missing-tool-identity-not-inferred",
            d_spec,
            c19,
            expected_kind="provenance_or_pin_refusal",
            expected_check="missing-required-identity",
            spec_file_sha256=d_spec_sha,
        )
    )

    # 20. Dropped non-highlight slot (`local_sym_i64` removed from every path in `direct-two-stage`, per `q203-reader-scope`):
    c20_slot = copy.deepcopy(d_cap)
    for j_rec in [*c20_slot["joins"], *c20_slot["harmlessControlRuns"]]:
        for p_rec in [*j_rec["predecessors"], j_rec["mergedSuccessor"]]:
            p_rec["slots"].pop("local_sym_i64", None)
    fault_results.append(
        _expect_rejection(
            "fault-dropped-non-highlight-slot",
            d_spec,
            c20_slot,
            expected_kind="structural_refusal",
            expected_check="required-slot-schema-mismatch",
            spec_file_sha256=d_spec_sha,
        )
    )

    # 21. Mismatched dropped `decided` literal identity with matching count=1 (per `q203-reader-scope`):
    c21_dec = copy.deepcopy(d_cap)
    c21_dec["joins"][0]["decidedFactsDropped"] = [{"predecessor": "arm_a", "literal": in_vars["h"]}]
    fault_results.append(
        _expect_rejection(
            "fault-mismatched-dropped-decided-literal",
            d_spec,
            c21_dec,
            expected_kind="structural_refusal",
            expected_check="dropped-decided-set-mismatch",
            spec_file_sha256=d_spec_sha,
        )
    )

    # 22. Disconnected second join (join 2 guards `[h, w]` vs `[h, -w]` -> `[h]`, a valid standalone join that does not
    #     chain from join 1's `mergedSuccessor`, per `q203-reader-scope`):
    c22_chain = copy.deepcopy(d_cap)
    c22_chain["joins"][1]["predecessors"][0]["cond"] = [in_vars["h"], in_vars["w"]]
    c22_chain["joins"][1]["predecessors"][1]["cond"] = [in_vars["h"], -in_vars["w"]]
    c22_chain["joins"][1]["mergedSuccessor"]["cond"] = [in_vars["h"]]
    fault_results.append(
        _expect_rejection(
            "fault-disconnected-second-join",
            d_spec,
            c22_chain,
            expected_kind="semantic_mismatch",
            expected_check="second-join-not-chained-from-first-successor",
            spec_file_sha256=d_spec_sha,
        )
    )

    # 23. Unverified bytecode `Engine.params` variable binding (per `q203-mask`):
    c23_params = copy.deepcopy(b_cap)
    c23_params["bytecodeFixtureEvidence"]["mergedRun"]["verifiedEngineParams"][0]["all8BitsAreDefInput"] = False
    fault_results.append(
        _expect_rejection(
            "fault-unverified-bytecode-engine-params",
            b_spec,
            c23_params,
            expected_kind="structural_refusal",
            expected_check="bytecode-input-vars-unverified",
            spec_file_sha256=b_spec_sha,
        )
    )

    # 24 & 25. Dependency edit reopening check (`lib/src/bmc/mod.rs` AND embedded `lib/models/classes/java/lang/Object.class`)
    #     staged in disposable scratch trees outside checkout:
    fault_trees_dir = scratch_base / "fault-trees"
    mod_tree = fault_trees_dir / "changed-bmc-mod-rs"
    emb_tree = fault_trees_dir / "changed-embedded-model-class"
    try:
        _build_disposable_dependency_tree(REPO_ROOT, mod_tree, mutate_rel="lib/src/bmc/mod.rs")
        r20a = _expect_rejection(
            "fault-reopened-by-bmc-mod-rs-edit",
            d_spec,
            d_cap,
            expected_kind="provenance_or_pin_refusal",
            expected_check="reopened-by-dependency-change",
            repo_root=mod_tree,
            verify_workspace_pins=True,
            spec_file_sha256=d_spec_sha,
        )
        _build_disposable_dependency_tree(
            REPO_ROOT,
            emb_tree,
            mutate_rel="lib/models/classes/java/lang/Object.class",
        )
        r20b = _expect_rejection(
            "fault-reopened-by-embedded-model-class-edit",
            d_spec,
            d_cap,
            expected_kind="provenance_or_pin_refusal",
            expected_check="reopened-by-dependency-change",
            repo_root=emb_tree,
            verify_workspace_pins=True,
            spec_file_sha256=d_spec_sha,
        )
    finally:
        shutil.rmtree(fault_trees_dir, ignore_errors=True)
    fault_results.append(r20a)
    fault_results.append(r20b)

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    return {
        "schema": "merge-states-check-report/v1",
        "status": "all_checks_passed",
        "offlineZeroSubprocesses": True,
        "positiveCapturesVerifiedCount": len(positive_results),
        "harmlessControlsVerifiedCount": sum(len(p["harmlessControlsVerified"]) for p in positive_results),
        "faultControlsRejectedCount": len(fault_results),
        "totalChecksPassed": len(positive_results) + len(fault_results),
        "offlineSuiteWallMs": elapsed_ms,
        "positiveVerdicts": positive_results,
        "faultControlVerdicts": fault_results,
    }


def run_generate(*, scratch_root: Path | None = None) -> dict[str, Any]:
    import capture_merge as cm  # noqa: PLC0415

    t0 = time.perf_counter()
    pool = cm.DisposableMergePool(scratch_root=scratch_root, repo_root=REPO_ROOT)
    CAPTURES_DIR.mkdir(parents=True, exist_ok=True)
    SUMMARY_PATH.parent.mkdir(parents=True, exist_ok=True)

    capture_runs: list[dict[str, Any]] = []
    for case_id, spec_path, cap_path in POSITIVE_CASES:
        cap_doc, exec_metrics = cm.capture_for_spec(spec_path, pool=pool)
        cap_path.write_text(json.dumps(cap_doc, indent=2) + "\n", encoding="utf-8")
        capture_runs.append(
            {
                "caseId": case_id,
                "specPath": spec_path.relative_to(REPO_ROOT).as_posix(),
                "capturePath": cap_path.relative_to(REPO_ROOT).as_posix(),
                "captureSha256": vm.sha256_file(cap_path),
                "captureBytes": cap_path.stat().st_size,
                "evidenceMode": cap_doc["evidenceMode"],
                "engineMergesTotal": cap_doc["engineMergesTotal"],
                "sameShapeAbsorbSelectedCount": cap_doc["modeChecks"]["sameShapeAbsorbSelectedCount"],
                "execMetrics": exec_metrics,
            }
        )

    # Confirm `lib/` and Q179 verifier were not touched by disposable generation:
    live_crate = vm.recompute_crate_manifest_pure(REPO_ROOT)
    assert live_crate["manifestSha256"] == pool.ws_info["crateCompilationUnit"]["manifestSha256"]
    q179_sha = vm.sha256_file(REPO_ROOT / vm.EXPECTED_Q179_VERIFIER_REL)

    with forbid_subprocess_execution():
        check_report = run_offline_checks(scratch_root=pool.scratch_root)

    total_wall_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    summary_doc = {
        "schema": "merge-states-summary/v1",
        "experiment": "verification/experiments/merge-states",
        "workspaceBaseRevision": pool.ws_info["workspaceBaseRevision"],
        "toolIdentities": {
            "rustcVersion": pool.ws_info["rustcVersion"],
            "cargoVersion": pool.ws_info["cargoVersion"],
            "pythonVersion": pool.ws_info["pythonVersion"],
            "cargoProfile": pool.ws_info["cargoProfile"],
        },
        "disposableBuildMetrics": pool.build_metrics,
        "capturesGenerated": capture_runs,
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
    mode.add_argument("--check", action="store_true", help="Run zero-subprocess offline verification and fault controls (default).")
    mode.add_argument("--generate", action="store_true", help="Build disposable Rust probes, regenerate captures, and run --check.")
    parser.add_argument("--scratch-dir", type=Path, default=None, help="Optional scratch directory outside checkout and off /tmp.")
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
                    "positiveCapturesVerifiedCount": suite["positiveCapturesVerifiedCount"],
                    "harmlessControlsVerifiedCount": suite["harmlessControlsVerifiedCount"],
                    "faultControlsRejectedCount": suite["faultControlsRejectedCount"],
                    "totalChecksPassed": suite["totalChecksPassed"],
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
                "positiveCapturesVerifiedCount": report["positiveCapturesVerifiedCount"],
                "harmlessControlsVerifiedCount": report["harmlessControlsVerifiedCount"],
                "faultControlsRejectedCount": report["faultControlsRejectedCount"],
                "totalChecksPassed": report["totalChecksPassed"],
                "offlineSuiteWallMs": report["offlineSuiteWallMs"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
