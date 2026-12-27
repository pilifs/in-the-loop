#!/usr/bin/env python3
"""Repeatable all-input (2^64 / 2^66) coverage verifier and controls for Q181 (`Whole.upToTwelve`).

Checks the two-unit `Blaster::cycled` representation actually selected by the `Whole.upToTwelve`
Java caller (`width = 64`, `range = [-2^63, 2^63 - 1]`, `size = 35`,
`units = [Unit(1000, 0, []), Unit(86400, 0, [])]`, requested `offset = -106751991168` falling back
to `offset = 0` because scaled origin `-9,223,372,036,915,200,000 < -2^63`):

  1. Source, fixture, and prior-trial binding (exact working-tree SHA-256 and Git blob SHA-1 on
     HEAD, plus reconciliation with Q118 `lean-trial-jvm/results.json` and live `Whole.class`
     compilation when `javac` is available — never inferring missing identities).
  2. Kernel-checked Lean 4.36.0 proof (`WholeCoverage.lean` + `whole-coverage.lean-recipe.json`)
     under `foundational-v1` (zero `sorry`, `bv_decide`, `native_decide`), proving universal `2^64`
     signed timestamp coverage, `2^66` soundness and uniqueness, exact justification of part widths
     `[33, 6, 17, 10]`, `Blaster::fit` sign-extension widths `[39, 55]`, and 65-bit `sum_fits`,
     the penultimate modular intermediate `w2 * 1000` on `[I64_MIN, I64_MIN + 807]`, the unguarded
     scaled-origin mutant, wrong unit order `[86400, 1000]`, and caller bypasses.
  3. Zero-hint Checked Compositional Gate-Graph Consumer (`verify_whole_graph_compositional`) over
     the 5,744-entry, 6-condition Boolean gate DAG (`whole_cycled_graph.json`, cross-validated
     against Q114's 803-entry Rust export `ExportedBridge.lean` byte-for-byte, and optionally
     against a 4 GiB-scoped `dev` Rust export via `--run-scoped-rust-probe`), certifying all local
     full/half adders on all 4/8 truth-table rows, verifying `c1..c5` by budgeted ROBDDs, reducing
     `w1`, `w2`, `word`, and 65-bit `sum_fits` algebraically over Z, and checking residual
     connected-support components by exhaustive budgeted ROBDDs.
  4. Validation & distinguishing controls:
     - 29 boundary, second/day/cycle neighbor, intermediate-wrap (`MIN..MIN+808`), and Q118
       (`-2400001, -2400000, -2399999, -1`) timestamps + uniqueness.
     - Missing interior timestamp away from all examples and Q118 control points
       (`x = -432,198,765,432,109` ms) under fresh SHA-256 metadata/identities (both
       condition-exclusion and output-remap variants), verifying other inputs remain admitted and
       refuting all `2^66` alternative `(c, p, s, m)` encodings on the mutated DAG
       (`confirmed_lost_input`), plus `unconfirmed_loss` when alternative search is disabled.
     - Wrong unit order `[86400, 1000]` (same product `3,024,000,000`, fresh metadata) and stale
       source/shape attribution controls.
     - Failed bounds / exhausted ROBDD or SAT budgets -> `inconclusive`.
     - Untouched Q117 reader (`lean-trial-certificate/verify_certificate.py`) refusal of two-unit
       `Whole` requests.
     - `--point <INT64>` CLI check for independent withheld timestamp verification.
"""
from __future__ import annotations

if not __debug__:
    raise RuntimeError(
        "check_whole_coverage.py must not run with Python assertions disabled (-O / PYTHONOPTIMIZE)"
    )

import argparse
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
Q114_DIR = ROOT / "verification/experiments/lean-trial-lean"
Q117_DIR = ROOT / "verification/experiments/lean-trial-certificate"
Q118_DIR = ROOT / "verification/experiments/lean-trial-jvm"

sys.path.insert(0, str(ROOT / "lib/python"))
sys.path.insert(0, str(ROOT / "jobs"))
import lean_kernel as kernel  # noqa: E402

WHOLE_LEAN_PATH = HERE / "WholeCoverage.lean"
RECIPE_PATH = HERE / "whole-coverage.lean-recipe.json"
GRAPH_PATH = HERE / "whole_cycled_graph.json"
PROBE_RS_PATH = HERE / "whole_probe.rs"
RESULTS_PATH = HERE / "results.json"

RECIPE_ID = "jvmcontract-cycled-64-whole-coverage/v1"
ALGORITHM_ID = "jvmcontract-blaster-cycled"

I64_MIN = -(1 << 63)
I64_MAX = (1 << 63) - 1
WHOLE_SIZE = 35
WHOLE_REQUESTED_OFFSET = -106751991168
WHOLE_UNITS = [(1000, 0), (86400, 0)]
WHOLE_CYCLE_PRODUCT = 3024000000
WHOLE_FIRST_BOUND = -3050056891
WHOLE_LAST_BOUND = 3050056890
LOST_INTERIOR_X = -432198765432109  # witnessWhole: (c=-142923, p=4, s=40967, m=891)

PINNED_SOURCE_SHA256 = {
    "lib/tests/fixtures/arithmetic/Whole.java": (
        "085879b5ed52e5cd23ed3fe99935cbb6b32f3a26c96f38a0036aa5e86cc5743c"
    ),
    "lib/src/bmc/cycles.rs": (
        "33bce93cc17ccb78799adb10b6357be56e54e036e30089df7ace8ede3af6cb65"
    ),
    "lib/src/bmc/bits/cycles.rs": (
        "f8dc99b700a9a1dbe3dba30eb04f458f0524b51864e266ce61a25945415d3249"
    ),
    "lib/src/bmc/bits/bounds.rs": (
        "2872e4716a269d295d61e1ab2b40758952fc07900808fca92787a72c4dee3759"
    ),
    "lib/src/bmc/bits.rs": (
        "ebbc033abee87b03944ca82a7b588a11d188e7330d39224b87993b3d7928bacc"
    ),
    "lib/src/bmc/sums.rs": (
        "94027d468240f611fec30fc37b535c189396e072ec588c4d35b7caba9b983965"
    ),
}

PINNED_PRIOR_TRIAL_SHA256 = {
    "verification/experiments/lean-trial-lean/ExportedBridge.lean": (
        "f528325ba9eb8d5bd9cf92c6a1296df2c5db2953a08de14cfd4750d3ef83385f"
    ),
    "verification/experiments/lean-trial-certificate/verify_certificate.py": (
        "89a0669d8632cc1f8ed14f899b8693f52a834a7c4bbc75f75d2ad2b8e091f703"
    ),
    "verification/experiments/lean-trial-jvm/results.json": (
        "53723528cb8342c00f48a004b628dd44f9a5fbc18bde86354a68b77baf9cee25"
    ),
}

Q118_WHOLE_CLASS_SHA256 = "7e634d3078fa71c0995da135664285eb3de0df7a8bf50300d506ab8e491d3203"

REQUIRED_BOUNDARY_AND_Q118_POINTS: list[tuple[str, int, tuple[int, int, int, int]]] = [
    ("i64_min", I64_MIN, (-3050056891, 17, 60424, 192)),
    ("i64_min_plus_1", I64_MIN + 1, (-3050056891, 17, 60424, 193)),
    ("i64_min_plus_807_wrap_end", I64_MIN + 807, (-3050056891, 17, 60424, 999)),
    ("i64_min_plus_808_nowrap_start", I64_MIN + 808, (-3050056891, 17, 60425, 0)),
    ("neg_cycle_minus_1", -3024000001, (-2, 34, 86399, 999)),
    ("neg_cycle_exact", -3024000000, (-1, 0, 0, 0)),
    ("neg_cycle_plus_1", -3023999999, (-1, 0, 0, 1)),
    ("neg_day_minus_1", -86400001, (-1, 33, 86399, 999)),
    ("neg_day_exact", -86400000, (-1, 34, 0, 0)),
    ("neg_day_plus_1", -86399999, (-1, 34, 0, 1)),
    ("q118_neg_2400001", -2400001, (-1, 34, 83999, 999)),
    ("q118_neg_2400000", -2400000, (-1, 34, 84000, 0)),
    ("q118_neg_2399999", -2399999, (-1, 34, 84000, 1)),
    ("neg_sec_minus_1", -1001, (-1, 34, 86398, 999)),
    ("neg_sec_exact", -1000, (-1, 34, 86399, 0)),
    ("neg_sec_plus_1", -999, (-1, 34, 86399, 1)),
    ("neg_one", -1, (-1, 34, 86399, 999)),
    ("zero", 0, (0, 0, 0, 0)),
    ("pos_one", 1, (0, 0, 0, 1)),
    ("pos_sec_minus_1", 999, (0, 0, 0, 999)),
    ("pos_sec_exact", 1000, (0, 0, 1, 0)),
    ("pos_sec_plus_1", 1001, (0, 0, 1, 1)),
    ("pos_day_minus_1", 86399999, (0, 0, 86399, 999)),
    ("pos_day_exact", 86400000, (0, 1, 0, 0)),
    ("pos_day_plus_1", 86400001, (0, 1, 0, 1)),
    ("pos_cycle_minus_1", 3023999999, (0, 34, 86399, 999)),
    ("pos_cycle_exact", 3024000000, (1, 0, 0, 0)),
    ("pos_cycle_plus_1", 3024000001, (1, 0, 0, 1)),
    ("i64_max_minus_1", I64_MAX - 1, (3050056890, 17, 25975, 806)),
    ("i64_max", I64_MAX, (3050056890, 17, 25975, 807)),
]

REGISTERED_THEOREMS: list[tuple[str, str]] = [
    (
        "WholeCoverage.whole_requested_fallback_and_circuit",
        "specWholeRequested.endsLow = -106751991168 ∧ specWholeRequested.endsHigh = 106751991167 ∧ specWholeRequested.rawFirst = 0 ∧ specWholeRequested.rawLast = 6100113781 ∧ within64 specWholeRequested.rawFirst specWholeRequested.rawLast = true ∧ specWholeRequested.scaledOrigin = -9223372036915200000 ∧ within64 specWholeRequested.scaledOrigin specWholeRequested.scaledOrigin = false ∧ specWholeRequested.termsCount = 4 ∧ specWholeRequested.cycleProduct = WHOLE_CYCLE_PRODUCT ∧ specWholeRequested.branch = BranchOutcome.fallbackZeroOrigin false true false ∧ specWholeRequested.circuit = wholeZeroCircuit",
    ),
    (
        "WholeCoverage.whole_offset0_direct_matches_fallback",
        "specWholeOffset0.branch = BranchOutcome.ordinary ∧ specWholeOffset0.scaledOrigin = 0 ∧ specWholeOffset0.circuit = wholeZeroCircuit",
    ),
    (
        "WholeCoverage.wrong_unit_order_has_same_product_but_different_circuit",
        "specWrongUnitOrder.cycleProduct = specWholeRequested.cycleProduct ∧ specWrongUnitOrder.cycleProduct = 3024000000 ∧ specWrongUnitOrder.circuit.firstBound = wholeZeroCircuit.firstBound ∧ specWrongUnitOrder.circuit.lastBound = wholeZeroCircuit.lastBound ∧ specWrongUnitOrder.circuit.u1Bits = 10 ∧ specWrongUnitOrder.circuit.u0Bits = 17 ∧ specWrongUnitOrder.circuit.coeffU1 = 86400 ∧ wholeZeroCircuit.coeffU1 = 1000 ∧ specWrongUnitOrder.circuit ≠ wholeZeroCircuit",
    ),
    (
        "WholeCoverage.whole_caller_eligibility_and_bypasses",
        "inCyclesAccepts 35 3024000000 (-106751991168) 0 0 false false false = true ∧ inCyclesAccepts 35 3024000000 (-106751991168) 0 0 false true false = false ∧ inCyclesAccepts 35 3024000000 (-106751991168) 0 0 true false false = false ∧ quotientsWorthCycling I64_MIN I64_MAX 1000 86400 = true ∧ quotientsWorthCycling (-1) (-1) 1000 86400 = false",
    ),
    (
        "WholeCoverage.sumFits65_exact_no_wrap_over_all_parts",
        "∀ (c : BitVec 33) (p : BitVec 6) (s : BitVec 17) (m : BitVec 10), let S : Int := 3024000000 * c.toInt + 86400000 * (p.toNat : Int) + 1000 * (s.toNat : Int) + (m.toNat : Int); (-18446744073709551616 ≤ S ∧ S ≤ 18446744073709551615) ∧ (sumFitsTwoUnitsBV 65 0 3024000000 86400000 1000 1 (c.signExtend 64) (p.zeroExtend 64) (s.zeroExtend 64) (m.zeroExtend 64) = true ↔ (I64_MIN ≤ S ∧ S ≤ I64_MAX))",
    ),
    (
        "WholeCoverage.fit_truncation_w1_39_and_w2_55_exact",
        "∀ (c : BitVec 33) (p : BitVec 6) (s : BitVec 17), let w1 : BitVec 64 := (c.signExtend 64) * (35 : BitVec 64) + (p.zeroExtend 64); let w2 : BitVec 64 := w1 * (86400 : BitVec 64) + (s.zeroExtend 64); w1.toInt = 35 * c.toInt + (p.toNat : Int) ∧ (w1.setWidth 39).signExtend 64 = w1 ∧ w2.toInt = 86400 * (35 * c.toInt + (p.toNat : Int)) + (s.toNat : Int) ∧ (w2.setWidth 55).signExtend 64 = w2",
    ),
    (
        "WholeCoverage.whole_preserves_all_signed64",
        "∀ (x : BitVec 64), let (c, p, s, m) := witnessWhole x; WholeConditionsHold c p s m = true ∧ WholeReconstruct64 c p s m = x ∧ (WholeReconstruct64 c p s m).toInt = 1000 * (86400 * (35 * (c.signExtend 64).toInt + (p.zeroExtend 64).toInt) + (s.zeroExtend 64).toInt) + (m.zeroExtend 64).toInt",
    ),
    (
        "WholeCoverage.whole_intermediate_wrap_characterization",
        "∀ (x : BitVec 64), let (c, p, s, m) := witnessWhole x; let c64 : BitVec 64 := c.signExtend 64; let p64 : BitVec 64 := p.zeroExtend 64; let s64 : BitVec 64 := s.zeroExtend 64; let m64 : BitVec 64 := m.zeroExtend 64; let w1 : BitVec 64 := c64 * (35 : BitVec 64) + p64; let w2 : BitVec 64 := w1 * (86400 : BitVec 64) + s64; (c64 * (35 : BitVec 64)).toInt = 35 * c64.toInt ∧ w1.toInt = 35 * c64.toInt + p64.toInt ∧ (w1 * (86400 : BitVec 64)).toInt = 86400 * w1.toInt ∧ w2.toInt = 86400 * w1.toInt + s64.toInt ∧ (if I64_MIN + 808 ≤ x.toInt then (w2 * (1000 : BitVec 64)).toInt = 1000 * w2.toInt else c.toInt = -3050056891 ∧ p.toNat = 17 ∧ s.toNat = 60424 ∧ 192 ≤ m.toNat ∧ m.toNat ≤ 999 ∧ w2.toInt = -9223372036854776 ∧ 1000 * w2.toInt = I64_MIN - 192 ∧ (w2 * (1000 : BitVec 64)).toInt = I64_MAX - 191 ∧ (w2 * (1000 : BitVec 64) + m64).toInt = 1000 * w2.toInt + m64.toInt)",
    ),
    (
        "WholeCoverage.whole_sound_and_unique_over_all_66_bits",
        "∀ (x : BitVec 64) (c : BitVec 33) (p : BitVec 6) (s : BitVec 17) (m : BitVec 10), ((WholeConditionsHold c p s m = true ∧ WholeReconstruct64 c p s m = x) ↔ (c, p, s, m) = witnessWhole x) ∧ (WholeConditionsHold c p s m = true → (WholeReconstruct64 c p s m).toInt = 3024000000 * c.toInt + 86400000 * (p.toNat : Int) + 1000 * (s.toNat : Int) + (m.toNat : Int))",
    ),
    (
        "WholeCoverage.whole_unguarded_mutant_loses_all_negatives_and_keeps_high_positives",
        "specWholeUnguarded.branch = BranchOutcome.ordinary ∧ specWholeUnguarded.circuit = unguardedWholeCircuit ∧ TwoUnitConditionsHold unguardedWholeCircuit (0 : BitVec 34) (0 : BitVec 6) (0 : BitVec 17) (0 : BitVec 10) = true ∧ TwoUnitReconstruct64 unguardedWholeCircuit (0 : BitVec 34) (0 : BitVec 6) (0 : BitVec 17) (0 : BitVec 10) = BitVec.ofInt 64 9223372036794351616 ∧ TwoUnitConditionsHold unguardedWholeCircuit (0 : BitVec 34) (0 : BitVec 6) (BitVec.ofNat 17 60424) (BitVec.ofNat 10 191) = true ∧ TwoUnitReconstruct64 unguardedWholeCircuit (0 : BitVec 34) (0 : BitVec 6) (BitVec.ofNat 17 60424) (BitVec.ofNat 10 191) = BitVec.ofInt 64 I64_MAX ∧ (∀ (c : BitVec 34) (p : BitVec 6) (s : BitVec 17) (m : BitVec 10), TwoUnitConditionsHold unguardedWholeCircuit c p s m = true → 9223372036794351616 ≤ (TwoUnitReconstruct64 unguardedWholeCircuit c p s m).toInt)",
    ),
    (
        "WholeCoverage.whole_rejected_edge_tuples",
        "WholeConditionsHold (BitVec.ofInt 33 (-3050056891)) (BitVec.ofNat 6 17) (BitVec.ofNat 17 60424) (BitVec.ofNat 10 191) = false ∧ WholeReconstruct64 (BitVec.ofInt 33 (-3050056891)) (BitVec.ofNat 6 17) (BitVec.ofNat 17 60424) (BitVec.ofNat 10 191) = BitVec.ofInt 64 I64_MAX ∧ WholeConditionsHold (BitVec.ofInt 33 (-3050056891)) (BitVec.ofNat 6 17) (BitVec.ofNat 17 60424) (BitVec.ofNat 10 0) = false ∧ WholeConditionsHold (BitVec.ofInt 33 3050056890) (BitVec.ofNat 6 17) (BitVec.ofNat 17 25975) (BitVec.ofNat 10 808) = false ∧ WholeReconstruct64 (BitVec.ofInt 33 3050056890) (BitVec.ofNat 6 17) (BitVec.ofNat 17 25975) (BitVec.ofNat 10 808) = BitVec.ofInt 64 I64_MIN ∧ WholeConditionsHold (BitVec.ofInt 33 (-3050056892)) 0 0 0 = false ∧ WholeConditionsHold (BitVec.ofInt 33 3050056891) 0 0 0 = false ∧ WholeConditionsHold 0 (BitVec.ofNat 6 35) 0 0 = false ∧ WholeConditionsHold 0 0 (BitVec.ofNat 17 86400) 0 = false ∧ WholeConditionsHold 0 0 0 (BitVec.ofNat 10 1000) = false",
    ),
    (
        "WholeCoverage.whole_boundary_and_q118_points",
        "checkWholePoint I64_MIN (-3050056891) 17 60424 192 = true ∧ checkWholePoint (I64_MIN + 807) (-3050056891) 17 60424 999 = true ∧ checkWholePoint (I64_MIN + 808) (-3050056891) 17 60425 0 = true ∧ checkWholePoint (-3024000001) (-2) 34 86399 999 = true ∧ checkWholePoint (-3024000000) (-1) 0 0 0 = true ∧ checkWholePoint (-3023999999) (-1) 0 0 1 = true ∧ checkWholePoint (-86400001) (-1) 33 86399 999 = true ∧ checkWholePoint (-86400000) (-1) 34 0 0 = true ∧ checkWholePoint (-86399999) (-1) 34 0 1 = true ∧ checkWholePoint (-2400001) (-1) 34 83999 999 = true ∧ checkWholePoint (-2400000) (-1) 34 84000 0 = true ∧ checkWholePoint (-2399999) (-1) 34 84000 1 = true ∧ checkWholePoint (-1001) (-1) 34 86398 999 = true ∧ checkWholePoint (-1000) (-1) 34 86399 0 = true ∧ checkWholePoint (-999) (-1) 34 86399 1 = true ∧ checkWholePoint (-1) (-1) 34 86399 999 = true ∧ checkWholePoint 0 0 0 0 0 = true ∧ checkWholePoint 1 0 0 0 1 = true ∧ checkWholePoint 999 0 0 0 999 = true ∧ checkWholePoint 1000 0 0 1 0 = true ∧ checkWholePoint 1001 0 0 1 1 = true ∧ checkWholePoint 86399999 0 0 86399 999 = true ∧ checkWholePoint 86400000 0 1 0 0 = true ∧ checkWholePoint 86400001 0 1 0 1 = true ∧ checkWholePoint 3023999999 0 34 86399 999 = true ∧ checkWholePoint 3024000000 1 0 0 0 = true ∧ checkWholePoint 3024000001 1 0 0 1 = true ∧ checkWholePoint (I64_MAX - 1) 3050056890 17 25975 806 = true ∧ checkWholePoint I64_MAX 3050056890 17 25975 807 = true",
    ),
]


class StrictDagError(ValueError):
    """Raised when a gate graph fails strict well-formedness or references an undefined value."""


class ResourceExhausted(RuntimeError):
    """Raised when an explicit ROBDD, component, or SAT budget is exceeded (`inconclusive`)."""

    def __init__(self, subkind: str, message: str) -> None:
        super().__init__(message)
        self.subkind = subkind


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def git_blob_sha1(path: Path) -> str:
    st = os.lstat(path)
    require(stat.S_ISREG(st.st_mode), f"expected regular file for Git blob hash: {path}")
    raw = path.read_bytes()
    return hashlib.sha1(f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()


def canonical_json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")


def canonical_sha256(obj: Any) -> str:
    return sha256_bytes(canonical_json_bytes(obj))


def scratch_base() -> Path:
    env_tmp = os.environ.get("TMPDIR")
    if env_tmp and not Path(env_tmp).resolve().is_relative_to(Path("/tmp")):
        base = Path(env_tmp)
    else:
        base = Path.home() / ".cache/in-the-loop/whole-coverage-q181"
    base.mkdir(parents=True, exist_ok=True)
    os.environ["TMPDIR"] = str(base)
    return base


def run_measured(
    argv: list[str], *, cwd: Path, env: dict[str, str], timeout: int = 300
) -> dict[str, Any]:
    """Run a bounded subprocess under choom -n 500 and measure wall seconds + peak RSS KiB."""
    wrapped = ["choom", "-n", "500", "--", "timeout", str(timeout), *argv]
    if shutil.which("choom") is None:
        wrapped = ["timeout", str(timeout), *argv]
    t0 = time.monotonic()
    proc = subprocess.Popen(
        wrapped, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )
    out_chunks: list[str] = []
    err_chunks: list[str] = []
    t_out = threading.Thread(target=lambda: out_chunks.append(proc.stdout.read()))
    t_err = threading.Thread(target=lambda: err_chunks.append(proc.stderr.read()))
    t_out.start()
    t_err.start()
    _, status, rusage = os.wait4(proc.pid, 0)
    t_out.join()
    t_err.join()
    proc.stdout.close()
    proc.stderr.close()
    wall = time.monotonic() - t0
    if os.WIFEXITED(status):
        rc = os.WEXITSTATUS(status)
    elif os.WIFSIGNALED(status):
        rc = -os.WTERMSIG(status)
    else:
        rc = 1
    return {
        "exit": rc,
        "wallSeconds": round(wall, 4),
        "peakKiB": int(rusage.ru_maxrss),
        "stdout": "".join(out_chunks),
        "stderr": "".join(err_chunks),
    }


# ---------------------------------------------------------------------------
# 1. Euclidean decomposition & exact stage-by-stage mathematical reference
# ---------------------------------------------------------------------------


def div_euclid(a: int, b: int) -> int:
    require(b > 0, "positive divisor required")
    return a // b


def rem_euclid(a: int, b: int) -> int:
    require(b > 0, "positive divisor required")
    return a % b


def wrap_signed(v: int, width: int) -> int:
    u = v & ((1 << width) - 1)
    return u - (1 << width) if u >= (1 << (width - 1)) else u


def witness_whole(x: int) -> tuple[int, int, int, int]:
    """Canonical Euclidean decomposition `x = 1000 * (86400 * (35 * c + p) + s) + m`."""
    require(I64_MIN <= x <= I64_MAX, f"x out of signed 64-bit range: {x}")
    m = rem_euclid(x, 1000)
    q_sec = div_euclid(x, 1000)
    s = rem_euclid(q_sec, 86400)
    q_day = div_euclid(q_sec, 86400)
    p = rem_euclid(q_day, 35)
    c = div_euclid(q_day, 35)
    require(WHOLE_FIRST_BOUND <= c <= WHOLE_LAST_BOUND, f"c out of bounds: {c}")
    require(0 <= p < 35 and 0 <= s < 86400 and 0 <= m < 1000, "part out of bounds")
    require(1000 * (86400 * (35 * c + p) + s) + m == x, "decomposition mismatch")
    return c, p, s, m


def evaluate_math_stages(c: int, p: int, s: int, m: int) -> dict[str, Any]:
    """Evaluate all 64-bit intermediate operations and 65-bit `sum_fits` on `(c, p, s, m)`."""
    c_i33 = wrap_signed(c, 33)
    p_u6 = p & 0x3F
    s_u17 = s & 0x1FFFF
    m_u10 = m & 0x3FF

    mul1_exact = c_i33 * 35
    mul1_64 = wrap_signed(mul1_exact, 64)
    w1_exact = mul1_exact + p_u6
    w1_64 = wrap_signed(mul1_64 + p_u6, 64)

    mul2_exact = w1_exact * 86400
    mul2_64 = wrap_signed(w1_64 * 86400, 64)
    w2_exact = mul2_exact + s_u17
    w2_64 = wrap_signed(mul2_64 + s_u17, 64)

    mul3_exact = w2_exact * 1000
    mul3_64 = wrap_signed(w2_64 * 1000, 64)
    word_exact = mul3_exact + m_u10
    word_64 = wrap_signed(mul3_64 + m_u10, 64)

    sf_sum_exact = 3024000000 * c_i33 + 86400000 * p_u6 + 1000 * s_u17 + m_u10
    sf_65 = wrap_signed(sf_sum_exact, 65)
    require(sf_65 == sf_sum_exact, "65-bit sum_fits wrapped unexpectedly over i33 x u6 x u17 x u10")
    sf_holds = I64_MIN <= sf_65 <= I64_MAX

    conds = [
        WHOLE_FIRST_BOUND <= c_i33,
        c_i33 <= WHOLE_LAST_BOUND,
        p_u6 < 35,
        s_u17 < 86400,
        m_u10 < 1000,
        sf_holds,
    ]
    return {
        "c": c_i33,
        "p": p_u6,
        "s": s_u17,
        "m": m_u10,
        "mul1Exact": mul1_exact,
        "mul1Fits64": mul1_exact == mul1_64,
        "w1Exact": w1_exact,
        "w1Fits39": wrap_signed(w1_exact, 39) == w1_exact,
        "w1Fits64": w1_exact == w1_64,
        "mul2Exact": mul2_exact,
        "mul2Fits64": mul2_exact == mul2_64,
        "w2Exact": w2_exact,
        "w2Fits55": wrap_signed(w2_exact, 55) == w2_exact,
        "w2Fits64": w2_exact == w2_64,
        "mul3Exact": mul3_exact,
        "mul3_64": mul3_64,
        "mul3PenultimateWraps": mul3_exact != mul3_64,
        "wordExact": word_exact,
        "word64": word_64,
        "noNetWrap": word_exact == word_64,
        "sumFits65Exact": sf_65,
        "conditions": conds,
        "allConditionsHold": all(conds),
    }


# ---------------------------------------------------------------------------
# 2. Source & caller attribution verification (never inferring missing digests)
# ---------------------------------------------------------------------------


def find_javac() -> Path | None:
    if found := shutil.which("javac"):
        return Path(found).resolve()
    jh = os.environ.get("JAVA_HOME")
    if jh and (cand := Path(jh) / "bin/javac").is_file():
        return cand.resolve()
    sdk_cand = Path.home() / ".sdkman/candidates/java/current/bin/javac"
    if sdk_cand.is_file():
        return sdk_cand.resolve()
    return None


def verify_source_and_caller_pins(root: Path = ROOT, *, git_repo: Path = ROOT) -> dict[str, Any]:
    """Verify working-tree SHA-256 and Git blob SHA-1 of all pinned sources and prior trial receipts."""
    head = subprocess.check_output(["git", "-C", str(git_repo), "rev-parse", "HEAD"], text=True).strip()
    all_expected = {**PINNED_SOURCE_SHA256, **PINNED_PRIOR_TRIAL_SHA256}
    extra_tracked = ["lib/src/bmc/quotients.rs", "lib/Cargo.toml", "lib/Cargo.lock"]

    pinned_report: dict[str, Any] = {}
    mismatches: list[str] = []
    for rel, expected_sha in all_expected.items():
        p = root / rel
        require(p.is_file(), f"missing pinned file: {p}")
        actual_sha = sha256_file(p)
        blob = git_blob_sha1(p)
        head_blob = subprocess.check_output(
            ["git", "-C", str(git_repo), "rev-parse", f"HEAD:{rel}"], text=True
        ).strip()
        ok = actual_sha == expected_sha and blob == head_blob
        if not ok:
            mismatches.append(rel)
        pinned_report[rel] = {
            "expectedSha256": expected_sha,
            "actualSha256": actual_sha,
            "gitBlobSha1": blob,
            "headGitBlobSha1": head_blob,
            "matched": ok,
        }
    if mismatches:
        raise RuntimeError(f"pinned source/trial digest mismatch on: {mismatches}")

    for rel in extra_tracked:
        p = root / rel
        require(p.is_file(), f"missing tracked file: {p}")
        blob = git_blob_sha1(p)
        head_blob = subprocess.check_output(
            ["git", "-C", str(git_repo), "rev-parse", f"HEAD:{rel}"], text=True
        ).strip()
        require(blob == head_blob, f"working tree differs from HEAD on {rel}")
        pinned_report[rel] = {
            "actualSha256": sha256_file(p),
            "gitBlobSha1": blob,
            "headGitBlobSha1": head_blob,
            "matched": True,
        }

    # Reconcile retained Q118 caller evidence against current base HEAD
    q118 = json.loads((root / "verification/experiments/lean-trial-jvm/results.json").read_text())
    q118_lock = q118["evidence_lock"]["source_sha256"]
    reconciled_identical = {}
    for rel, expected_sha in PINNED_SOURCE_SHA256.items():
        q118_sha = q118_lock[rel]
        require(q118_sha == expected_sha, f"Q118 digest diverged on {rel}: {q118_sha} != {expected_sha}")
        reconciled_identical[rel] = True

    prod_checks = q118["caller_comparison"]["production_checks"]
    whole_all = next(row for row in prod_checks if row["label"] == "prod_whole_upToTwelve_all")
    require(whole_all["target"] == "Whole#upToTwelve", "unexpected Q118 caller target")
    require(whole_all["assume"] == "true", "unexpected Q118 caller guard")
    require(whole_all["native"]["cycles"] == [WHOLE_CYCLE_PRODUCT], "unexpected Q118 native.cycles")
    trace = whole_all["cycled_trace"]
    require(len(trace) == 2, f"expected 2-frame fallback trace in Q118, got {len(trace)}")
    require(
        trace[0]["offset"] == WHOLE_REQUESTED_OFFSET
        and trace[0]["size"] == WHOLE_SIZE
        and trace[0]["unit_sizes"] == [1000, 86400]
        and trace[0]["unit_constants"] == [0, 0]
        and trace[0]["origin"] == "-9223372036915200000"
        and trace[0]["origin_fits"] is False
        and trace[0]["branch"] == "fallback_zero_origin",
        "unexpected Frame 0 in retained Q118 Whole#upToTwelve trace",
    )
    require(
        trace[1]["offset"] == 0
        and trace[1]["size"] == WHOLE_SIZE
        and trace[1]["unit_sizes"] == [1000, 86400]
        and trace[1]["first"] == str(WHOLE_FIRST_BOUND)
        and trace[1]["last"] == str(WHOLE_LAST_BOUND)
        and trace[1]["branch"] == "ordinary_direct",
        "unexpected Frame 1 in retained Q118 Whole#upToTwelve trace",
    )

    tr_ctrl = q118["caller_comparison"]["unmodified_cli_transcript_control"]
    require(
        tr_ctrl["without_transcript_cycles"] == [WHOLE_CYCLE_PRODUCT]
        and tr_ctrl["with_transcript_cycles"] == [],
        "unexpected Q118 transcript bypass control",
    )

    head_lib_src_tree = subprocess.check_output(
        ["git", "-C", str(git_repo), "rev-parse", "HEAD:lib/src"], text=True
    ).strip()
    q118_base_rev = q118["evidence_lock"]["workspace_base_revision"]
    changed_lib_src_since_q118 = [
        ln
        for ln in subprocess.check_output(
            ["git", "-C", str(git_repo), "diff", "--name-only", q118_base_rev, "HEAD", "--", "lib/src"],
            text=True,
        ).splitlines()
        if ln.strip()
    ]
    named_cycle_paths = set(PINNED_SOURCE_SHA256) | {"lib/src/bmc/quotients.rs"}
    require(
        not (set(changed_lib_src_since_q118) & named_cycle_paths),
        f"unexpected change in named cycle/encoder sources since Q118: {changed_lib_src_since_q118}",
    )

    # Check live Whole.class compilation if javac is present (never infer if absent)
    javac_path = find_javac()
    live_javac_info: dict[str, Any]
    if javac_path is not None:
        ver_proc = subprocess.run(
            [str(javac_path), "-version"], capture_output=True, text=True, check=True, timeout=30
        )
        javac_ver = (ver_proc.stdout + ver_proc.stderr).strip()
        with tempfile.TemporaryDirectory(dir=scratch_base(), prefix="whole-javac-") as td:
            out_dir = Path(td)
            subprocess.run(
                [
                    str(javac_path),
                    "-proc:none",
                    "-parameters",
                    "-g",
                    "-d",
                    str(out_dir),
                    str(root / "lib/tests/fixtures/arithmetic/Whole.java"),
                ],
                check=True,
                capture_output=True,
                text=True,
                timeout=60,
            )
            whole_cls = out_dir / "Whole.class"
            cls_sha = sha256_file(whole_cls)
        live_javac_info = {
            "available": True,
            "javacPath": str(javac_path),
            "javacVersion": javac_ver,
            "compiledWholeClassSha256": cls_sha,
            "matchesQ118WholeClassSha256": cls_sha == Q118_WHOLE_CLASS_SHA256,
        }
    else:
        live_javac_info = {
            "available": False,
            "javacPath": None,
            "javacVersion": None,
            "compiledWholeClassSha256": None,
            "matchesQ118WholeClassSha256": None,
        }

    return {
        "workspaceHead": head,
        "q118WorkspaceBase": q118["evidence_lock"]["workspace_base_revision"],
        "q118TrialRevision": q118["evidence_lock"]["common_trial_revision"],
        "headLibSrcTreeSha1": head_lib_src_tree,
        "q118LibSrcTreeSha1": q118["revision_equivalence"]["git_objects_at_head"]["lib/src"],
        "changedLibSrcFilesSinceQ118": changed_lib_src_since_q118,
        "allPinnedSourcesIdenticalToQ118": all(reconciled_identical.values()),
        "pinnedFiles": pinned_report,
        "retainedCallerObservation": {
            "source": "verification/experiments/lean-trial-jvm/results.json",
            "target": "Whole#upToTwelve",
            "assume": "true",
            "observedFrames": trace,
            "transcriptBypassObserved": True,
        },
        "liveJavacCompilation": live_javac_info,
    }


def build_attribution_record(root: Path = ROOT) -> dict[str, Any]:
    """Build canonical source & shape attribution record for a graph bundle."""
    srcs = {rel: sha256_file(root / rel) for rel in sorted(PINNED_SOURCE_SHA256)}
    srcs["lib/src/bmc/quotients.rs"] = sha256_file(root / "lib/src/bmc/quotients.rs")
    return {
        "callerTarget": "Whole#upToTwelve",
        "fixturePath": "lib/tests/fixtures/arithmetic/Whole.java",
        "sourceSha256": srcs,
        "requestedShape": {
            "width": 64,
            "least": str(I64_MIN),
            "most": str(I64_MAX),
            "size": WHOLE_SIZE,
            "offset": WHOLE_REQUESTED_OFFSET,
            "units": [
                {"size": 1000, "constant": 0, "words": []},
                {"size": 86400, "constant": 0, "words": []},
            ],
            "cycleProduct": WHOLE_CYCLE_PRODUCT,
        },
        "effectiveShape": {
            "branch": "fallback_zero_origin",
            "fallbackTrigger": "origin_outside_i64 (-9223372036915200000 < -9223372036854775808)",
            "effectiveOffset": 0,
            "firstBound": WHOLE_FIRST_BOUND,
            "lastBound": WHOLE_LAST_BOUND,
            "partFreshBits": [33, 6, 17, 10],
            "sumFitsWidth": 65,
            "emittedLoopUnitOrder": [35, 86400, 1000],
            "linearCoefficients": [3024000000, 86400000, 1000, 1],
        },
    }


# ---------------------------------------------------------------------------
# 3. Deterministic `Blaster::cycled` gate-graph mirror (cross-checked on Q114)
# ---------------------------------------------------------------------------

TRUE_LIT = 1
FALSE_LIT = -1


def _is_const_lit(lit: int) -> bool:
    return lit == TRUE_LIT or lit == FALSE_LIT


def _own_bits(x: list[int]) -> int:
    if not x:
        return 0
    sign = x[-1]
    for i in range(len(x) - 1, -1, -1):
        if x[i] != sign:
            return i + 2
    return 1


def _lz128(n: int) -> int:
    require(0 <= n < (1 << 128), f"out of u128 range: {n}")
    return 128 if n == 0 else 128 - n.bit_length()


def _lz64(n: int) -> int:
    require(0 <= n < (1 << 64), f"out of u64 range: {n}")
    return 64 if n == 0 else 64 - n.bit_length()


def _fit_bits(x: list[int], low: int, high: int) -> None:
    used = 128 - _lz128(max(high, -low - 1))
    if used < len(x):
        sign = FALSE_LIT if low >= 0 else (TRUE_LIT if high < 0 else x[used])
        for j in range(used, len(x)):
            x[j] = sign


def _const_val_bits(x: list[int] | tuple[int, ...]) -> int | None:
    if not x:
        return None
    v = (-1 << len(x)) if x[-1] == TRUE_LIT else 0
    for i, lit in enumerate(x):
        if lit == TRUE_LIT:
            v |= 1 << i
        elif lit != FALSE_LIT:
            return None
    return v


def _bounds_bits(x: list[int] | tuple[int, ...]) -> tuple[int, int]:
    v = _const_val_bits(x)
    if v is not None:
        return (v, v)
    sign = x[-1]
    ow = next((i + 1 for i in range(len(x) - 1, -1, -1) if x[i] != sign), 0)
    sz = 1 << ow
    return (0 if sign == FALSE_LIT else -sz, -1 if sign == TRUE_LIT else sz - 1)


class _SumTerm:
    def __init__(self, constant: int = 0, terms: tuple[tuple[int, int], ...] = ()) -> None:
        self.constant = constant
        self.terms = tuple(terms)

    def __eq__(self, other: object) -> bool:
        return (
            isinstance(other, _SumTerm)
            and self.constant == other.constant
            and self.terms == other.terms
        )

    def __hash__(self) -> int:
        return hash((self.constant, self.terms))

    def plus(self, k: int, other: _SumTerm, l: int, reduce_fn: Any) -> _SumTerm | None:
        acc: dict[int, int] = {}
        for idx, c in self.terms:
            acc[idx] = acc.get(idx, 0) + k * c
        for idx, c in other.terms:
            acc[idx] = acc.get(idx, 0) + l * c
        terms = [(idx, reduce_fn(acc[idx])) for idx in sorted(acc) if reduce_fn(acc[idx]) != 0]
        if len(terms) > 16:
            return None
        return _SumTerm(reduce_fn(self.constant * k + other.constant * l), tuple(terms))


class _SumsMirror:
    def __init__(self) -> None:
        self.words: list[tuple[int, ...]] = []
        self.numbers: dict[tuple[int, ...], int] = {}
        self.sums: dict[tuple[int, ...], _SumTerm] = {}
        self.first: dict[tuple[int, _SumTerm], tuple[int, ...]] = {}
        self.made: dict[tuple[int, ...], tuple[tuple[int, ...], int, tuple[int, ...], int]] = {}
        self.exact_cache: dict[tuple[int, ...], tuple[_SumTerm, int, int]] = {}

    def number(self, x: list[int] | tuple[int, ...]) -> int:
        t = tuple(x)
        if t not in self.numbers:
            self.numbers[t] = len(self.words)
            self.words.append(t)
        return self.numbers[t]

    def word_of(self, idx: int) -> list[int]:
        return list(self.words[idx])

    def keep(self, x: list[int] | tuple[int, ...], s: _SumTerm) -> None:
        t = tuple(x)
        self.first.setdefault((len(t), s), t)
        self.sums[t] = s

    def of(self, x: list[int] | tuple[int, ...]) -> _SumTerm:
        v = _const_val_bits(x)
        if v is not None:
            return _SumTerm(v, ())
        t = tuple(x)
        if t in self.sums:
            return self.sums[t]
        s = _SumTerm(0, ((self.number(t), 1),))
        self.keep(t, s)
        return s

    def exact(self, x: list[int] | tuple[int, ...], depth: int = 0) -> tuple[_SumTerm, int, int]:
        t = tuple(x)
        if t in self.exact_cache:
            return self.exact_cache[t]
        lo, hi = _bounds_bits(t)
        v = _const_val_bits(t)
        if v is not None:
            return (_SumTerm(v, ()), lo, hi)
        made = self.made.get(t) if depth < 32 else None
        s: _SumTerm | None = None
        if made is not None:
            a, k, b, l = made
            sa, la, ha = self.exact(a, depth + 1)
            sb, lb, hb = self.exact(b, depth + 1)
            least = min(k * la, k * ha) + min(l * lb, l * hb)
            most = max(k * la, k * ha) + max(l * lb, l * hb)
            if least == wrap_signed(least, len(t)) and most == wrap_signed(most, len(t)):
                lo, hi = max(lo, least), min(hi, most)
                s = sa.plus(k, sb, l, lambda v0: v0)
        if s is None:
            s = _SumTerm(0, ((self.number(t), 1),))
        self.exact_cache[t] = (s, lo, hi)
        return (s, lo, hi)

    def limits(self, x: list[int] | tuple[int, ...]) -> tuple[int, int]:
        _, lo, hi = self.exact(x, 0)
        return (lo, hi)

    def reach(self, a: list[int], k: int, b: list[int], l: int) -> tuple[int, int] | None:
        (alo, ahi), (blo, bhi) = self.limits(a), self.limits(b)
        lo = min(k * alo, k * ahi) + min(l * blo, l * bhi)
        hi = max(k * alo, k * ahi) + max(l * blo, l * bhi)
        if lo == wrap_signed(lo, len(a)) and hi == wrap_signed(hi, len(a)):
            return (lo, hi)
        return None

    def find(self, a: list[int], k: int, b: list[int], l: int) -> tuple[str, Any]:
        w = len(a)
        s = self.of(a).plus(k, self.of(b), l, lambda v0: wrap_signed(v0, w))
        if s is None:
            return ("err", None)
        if not s.terms:
            return ("ok", [TRUE_LIT if (s.constant >> i) & 1 else FALSE_LIT for i in range(w)])
        if (w, s) in self.first:
            return ("ok", list(self.first[(w, s)]))
        return ("err", s)

    def record(
        self, x: list[int], s: _SumTerm | None, a: list[int], k: int, b: list[int], l: int
    ) -> None:
        t = tuple(x)
        if _const_val_bits(t) is not None or t in self.sums:
            return
        self.made[t] = (tuple(a), k, tuple(b), l)
        self.keep(t, s if s is not None else _SumTerm(0, ((self.number(t), 1),)))

    def fits(self, s: _SumTerm, width: int) -> bool:
        lo = hi = s.constant
        for idx, k in s.terms:
            wlo, whi = self.limits(self.word_of(idx))
            lo += min(k * wlo, k * whi)
            hi += max(k * wlo, k * whi)
        return lo == wrap_signed(lo, width) and hi == wrap_signed(hi, width)

    def equal(self, a: list[int], b: list[int]) -> bool | None:
        sa, sb = self.of(a), self.of(b)
        return (sa.constant == sb.constant) if sa.terms == sb.terms else None


class BlasterMirror:
    """Line-for-line deterministic mirror of `Blaster::cycled` and `Blaster::sum_fits`."""

    def __init__(self) -> None:
        self.defs: list[tuple[Any, ...]] = [("unused",), ("constTrue",)]
        self.input_count = 0
        self.gates: dict[tuple[int, int, int, int], int] = {}
        self.positions: list[list[int]] = []
        self.sums = _SumsMirror()

    def _gate(self, d: tuple[Any, ...]) -> int:
        v = len(self.defs)
        self.defs.append(d)
        return v

    def fresh(self, width: int) -> list[int]:
        out: list[int] = []
        for _ in range(width):
            self.input_count += 1
            out.append(self._gate(("input", self.input_count)))
        return out

    def constant(self, val: int, width: int) -> list[int]:
        return [TRUE_LIT if (val >> min(i, 63)) & 1 else FALSE_LIT for i in range(width)]

    def constant_value(self, bits: list[int]) -> int | None:
        if any(not _is_const_lit(l) for l in bits):
            return None
        v = sum((1 << i) for i, l in enumerate(bits) if l == TRUE_LIT)
        w = len(bits)
        if w < 64 and (v & (1 << (w - 1))):
            v -= 1 << w
        elif w >= 64 and (v & (1 << 63)):
            v -= 1 << 64
        return v

    def sext(self, a: list[int], width: int) -> list[int]:
        return list(a) + [a[-1]] * (width - len(a))

    def zext(self, a: list[int], width: int) -> list[int]:
        return list(a) + [FALSE_LIT] * (width - len(a))

    def not_bits(self, a: list[int]) -> list[int]:
        return [-x for x in a]

    def _and_within(self, a: int, b: int) -> int | None:
        for x, y in ((a, b), (b, a)):
            d = self.defs[abs(y)]
            if d[0] != "and":
                continue
            _, p, q = d
            c1, c2 = (x == p or x == q), (x == -p or x == -q)
            if c1 and y > 0:
                return y
            if c2:
                return FALSE_LIT if y > 0 else x
            if c1:
                return self.and_gate(x, -q if x == p else -p)
        return None

    def and_gate(self, a: int, b: int) -> int:
        if a == FALSE_LIT or b == FALSE_LIT or a == -b:
            return FALSE_LIT
        if a == TRUE_LIT or a == b:
            return b
        if b == TRUE_LIT:
            return a
        if self.positions:
            aw = self._and_within(a, b)
            if aw is not None:
                return aw
        key = (0, min(a, b), max(a, b), 0)
        if key not in self.gates:
            self.gates[key] = self._gate(("and", a, b))
        return self.gates[key]

    def or_gate(self, a: int, b: int) -> int:
        return -self.and_gate(-a, -b)

    def xor_gate(self, a: int, b: int) -> int:
        if a == FALSE_LIT:
            return b
        if b == FALSE_LIT:
            return a
        if a == TRUE_LIT:
            return -b
        if b == TRUE_LIT:
            return -a
        if a == b:
            return FALSE_LIT
        if a == -b:
            return TRUE_LIT
        x, y = (a, b) if abs(a) <= abs(b) else (b, a)
        flip = (x < 0) != (y < 0)
        key = (1, abs(x), abs(y), 0)
        if key not in self.gates:
            self.gates[key] = self._gate(("xor", abs(x), abs(y)))
        o = self.gates[key]
        return -o if flip else o

    def add_carry(self, a: list[int], b: list[int], carry: int) -> tuple[list[int], int]:
        out: list[int] = []
        c = carry
        for x, y in zip(a, b):
            xy = self.xor_gate(x, y)
            out.append(self.xor_gate(xy, c))
            c = self.or_gate(self.and_gate(xy, c), self.and_gate(x, y))
        return out, c

    def _sum_op(self, a: list[int], k: int, b: list[int], l: int, build: Any) -> list[int]:
        if len(a) > 64:
            return build()
        tag, res = self.sums.find(a, k, b, l)
        if tag == "ok":
            return res
        out = build()
        r = self.sums.reach(a, k, b, l)
        if r is not None:
            _fit_bits(out, r[0], r[1])
        self.sums.record(out, res, a, k, b, l)
        return out

    def add(self, a: list[int], b: list[int]) -> list[int]:
        return self._sum_op(a, 1, b, 1, lambda: self.add_carry(a, b, FALSE_LIT)[0])

    def sub(self, a: list[int], b: list[int]) -> list[int]:
        nb = self.not_bits(b)
        return self._sum_op(a, 1, b, -1, lambda: self.add_carry(a, nb, TRUE_LIT)[0])

    def mul_built(self, a: list[int], b: list[int]) -> list[int]:
        w = len(a)
        if _own_bits(a) < _own_bits(b):
            a, b = b, a
        lw, rows = _own_bits(a), _own_bits(b)
        acc = [FALSE_LIT]
        for i in range(rows):
            if b[i] == FALSE_LIT:
                continue
            sz = min(lw + i + 1, w)
            part = [FALSE_LIT] * i + [self.and_gate(a[min(k - i, lw - 1)], b[i]) for k in range(i, sz)]
            sf = self.sext(acc, sz)
            if i + 1 < rows or i + 1 == w:
                acc = self.add_carry(sf, part, FALSE_LIT)[0]
            else:
                acc = self.add_carry(sf, self.not_bits(part), TRUE_LIT)[0]
        return self.sext(acc, w)

    def mul(self, a: list[int], b: list[int]) -> list[int]:
        ca, cb = self.constant_value(a), self.constant_value(b)
        x, c = (a, cb) if ca is None else (b, ca)
        require(c is not None, "expected constant multiplier in cycled")
        return self._sum_op(
            x, c, self.constant(0, len(x)), 0, lambda: self.mul_built(x, self.constant(c, len(x)))
        )

    def ult_built(self, a: list[int], b: list[int]) -> int:
        ow = max(_own_bits(a), _own_bits(b))
        return -self.add_carry(a[:ow], self.not_bits(b[:ow]), TRUE_LIT)[1]

    def slt(self, a: list[int], b: list[int]) -> int:
        if not (len(a) > 64 or all(_is_const_lit(l) for l in a) or all(_is_const_lit(l) for l in b)):
            if self.sums.equal(a, b) is True:
                return FALSE_LIT
        last = max(_own_bits(a), _own_bits(b)) - 1
        fa, fb = list(a[: last + 1]), list(b[: last + 1])
        fa[last], fb[last] = -fa[last], -fb[last]
        return self.ult_built(fa, fb)

    def sle(self, a: list[int], b: list[int]) -> int:
        return -self.slt(b, a)

    def eq_built(self, a: list[int], b: list[int]) -> int:
        acc = TRUE_LIT
        for x, y in list(zip(a, b))[: max(_own_bits(a), _own_bits(b))]:
            acc = self.and_gate(acc, -self.xor_gate(x, y))
        return acc

    def sum_fits(self, s: _SumTerm, width: int) -> tuple[int, int]:
        most = abs(s.constant)
        for idx, k in s.terms:
            lo, hi = self.sums.limits(self.sums.word_of(idx))
            most += abs(k) * max(abs(lo), abs(hi))
        wide = max(129 - _lz128(most), width)
        bits = lambda k: [TRUE_LIT if (k >> min(i, 127)) & 1 else FALSE_LIT for i in range(wide)]
        all_b = bits(s.constant)
        for idx, k in s.terms:
            part = self.mul_built(self.sext(self.sums.word_of(idx), wide), bits(k))
            all_b = self.add_carry(all_b, part, FALSE_LIT)[0]
        return self.eq_built(all_b, self.sext(all_b[:width], wide)), wide

    def part(self, unit: int, width: int) -> list[int]:
        p = self.zext(self.fresh(64 - _lz64(unit - 1)), width)
        if unit <= (1 << 20) and len(self.positions) < 12:
            self.positions.append(p)
        return p

    def cycled(
        self,
        width: int,
        units: list[tuple[int, int]],
        size: int,
        offset: int,
        least: int,
        most: int,
    ) -> dict[str, Any]:
        frames: list[dict[str, Any]] = []

        def run_frame(cur_units: list[tuple[int, int]], cur_offset: int) -> dict[str, Any]:
            ends = (least, most)
            for us, uc in cur_units:
                ends = (div_euclid(ends[0] + uc, us), div_euclid(ends[1] + uc, us))
            first = div_euclid(ends[0] - cur_offset, size)
            last = div_euclid(ends[1] - cur_offset, size)
            origin = cur_offset
            for us, uc in reversed(cur_units):
                origin = origin * us - uc
            terms = 2 + len(cur_units)
            end = 1 << (width - 1)
            fl_ok = -end <= first and last <= end - 1
            orig_ok = -end <= origin <= end - 1
            terms_ok = terms <= 16
            if not fl_ok or not orig_ok or not terms_ok:
                frames.append(
                    {
                        "offset": cur_offset,
                        "unitSizes": [u[0] for u in cur_units],
                        "unitConstants": [u[1] for u in cur_units],
                        "ends": [str(ends[0]), str(ends[1])],
                        "first": str(first),
                        "last": str(last),
                        "origin": str(origin),
                        "terms": terms,
                        "firstLastFits": fl_ok,
                        "originFits": orig_ok,
                        "termsFits": terms_ok,
                        "branch": "fallback_zero_origin",
                    }
                )
                return run_frame([(u[0], 0) for u in cur_units], 0)

            frames.append(
                {
                    "offset": cur_offset,
                    "unitSizes": [u[0] for u in cur_units],
                    "unitConstants": [u[1] for u in cur_units],
                    "ends": [str(ends[0]), str(ends[1])],
                    "first": str(first),
                    "last": str(last),
                    "origin": str(origin),
                    "terms": terms,
                    "firstLastFits": fl_ok,
                    "originFits": orig_ok,
                    "termsFits": terms_ok,
                    "branch": "ordinary_direct",
                }
            )
            places = (128 - _lz128(max(last, -first - 1))) + 1
            part_widths = [places]
            cycles = self.sext(self.fresh(places), width)
            conds = [
                self.sle(self.constant(first, width), cycles),
                self.sle(cycles, self.constant(last, width)),
            ]
            word = list(cycles)
            for item in [None] + list(reversed(cur_units)):
                sz = size if item is None else item[0]
                part_widths.append(64 - _lz64(sz - 1))
                pt = self.part(sz, width)
                by = self.constant(sz, width)
                conds.append(self.slt(pt, by))
                word = self.add(self.mul(word, by), pt)
                if item is None:
                    word = self.add(word, self.constant(cur_offset, width))
                else:
                    word = self.sub(word, self.constant(item[1], width))
            s_obj = self.sums.of(word)
            sf_wide = None
            if not self.sums.fits(s_obj, width):
                lit, sf_wide = self.sum_fits(s_obj, width)
                conds.append(lit)
            conds = [c for c in conds if c != TRUE_LIT]
            return {
                "wordLits": word,
                "condLits": conds,
                "partFreshBits": part_widths,
                "sumFitsWidth": sf_wide,
                "sumConstant": str(s_obj.constant),
                "sumTerms": [str(t[1]) for t in s_obj.terms],
                "frames": frames,
            }

        return run_frame(units, offset)


def parse_q114_exported_bridge(bridge_path: Path) -> dict[str, Any]:
    """Load Q140's parser read-only or parse `ExportedBridge.lean` directly to cross-check Q114."""
    cg_path = ROOT / "verification/experiments/cycle-graph/check_cycle_graph.py"
    spec = importlib.util.spec_from_file_location("_q140_reader", cg_path)
    require(spec is not None and spec.loader is not None, "unable to load Q140 bridge parser")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.parse_exported_bridge(bridge_path)


def build_whole_graph_bundle(
    *,
    units: list[tuple[int, int]] = WHOLE_UNITS,
    size: int = WHOLE_SIZE,
    offset: int = WHOLE_REQUESTED_OFFSET,
    root: Path = ROOT,
) -> dict[str, Any]:
    """Build a self-contained, digest-bound gate-graph bundle for a two-unit shape."""
    bm = BlasterMirror()
    res = bm.cycled(64, units, size, offset, I64_MIN, I64_MAX)
    gates_serializable = [list(g) for g in bm.defs]
    graph_core = {
        "gates": gates_serializable,
        "wordLits": res["wordLits"],
        "condLits": res["condLits"],
    }
    graph_sha = canonical_sha256(graph_core)
    attribution = build_attribution_record(root)
    attribution["requestedShape"]["units"] = [
        {"size": u[0], "constant": u[1], "words": []} for u in units
    ]
    attribution["requestedShape"]["size"] = size
    attribution["requestedShape"]["offset"] = offset
    prod = size
    for u in units:
        prod *= u[0]
    attribution["requestedShape"]["cycleProduct"] = prod

    bundle_body = {
        "schema": "whole-cycled-graph/v1",
        "origin": "deterministic_blaster_mirror_validated_against_q114_803_gate_rust_export",
        "attribution": attribution,
        "partFreshBits": res["partFreshBits"],
        "totalInputBits": bm.input_count,
        "defsCount": len(bm.defs),
        "sumFitsWidth": res["sumFitsWidth"],
        "sumConstant": res["sumConstant"],
        "sumTerms": res["sumTerms"],
        "frames": res["frames"],
        "graphSha256": graph_sha,
        "gates": gates_serializable,
        "wordLits": res["wordLits"],
        "condLits": res["condLits"],
    }
    bundle_sha = canonical_sha256(bundle_body)
    return {**bundle_body, "bundleSha256": bundle_sha}


def refresh_bundle_digests(bundle: dict[str, Any]) -> dict[str, Any]:
    """Recompute `defsCount`, `graphSha256`, and `bundleSha256` so metadata is completely fresh."""
    updated = copy.deepcopy(bundle)
    updated.pop("bundleSha256", None)
    raw_gates = updated.get("gates")
    if isinstance(raw_gates, list):
        norm_gates = [list(g) if isinstance(g, (list, tuple)) else g for g in raw_gates]
        updated["defsCount"] = len(norm_gates)
    else:
        norm_gates = raw_gates
    raw_words = updated.get("wordLits")
    norm_words = list(raw_words) if isinstance(raw_words, (list, tuple)) else raw_words
    raw_conds = updated.get("condLits")
    norm_conds = list(raw_conds) if isinstance(raw_conds, (list, tuple)) else raw_conds
    graph_core = {
        "gates": norm_gates,
        "wordLits": norm_words,
        "condLits": norm_conds,
    }
    updated["gates"] = norm_gates
    updated["wordLits"] = norm_words
    updated["condLits"] = norm_conds
    updated["graphSha256"] = canonical_sha256(graph_core)
    updated["bundleSha256"] = canonical_sha256(updated)
    return updated


# ---------------------------------------------------------------------------
# 4. Strict zero-default-repair DAG validator, concrete evaluator, & budgeted ROBDD
# ---------------------------------------------------------------------------


def _is_strict_int(val: Any) -> bool:
    return isinstance(val, int) and not isinstance(val, bool)


def normalize_gates(raw_gates: Any) -> list[tuple[Any, ...]]:
    if not isinstance(raw_gates, list):
        raise StrictDagError(f"gates must be a list, got {type(raw_gates).__name__}")
    out: list[tuple[Any, ...]] = []
    for idx, g in enumerate(raw_gates):
        if not isinstance(g, (list, tuple)) or len(g) == 0:
            raise StrictDagError(f"gate {idx} must be a non-empty list, got {type(g).__name__}")
        if not isinstance(g[0], str):
            raise StrictDagError(f"gate {idx} op tag must be str, got {type(g[0]).__name__}")
        for pos, operand in enumerate(g[1:], start=1):
            if not _is_strict_int(operand):
                raise StrictDagError(
                    f"gate {idx} operand[{pos}] must be strict int, got {type(operand).__name__}"
                )
        out.append(tuple(g))
    return out


def validate_dag_strict(
    gates: list[tuple[Any, ...]],
    word_lits: list[int],
    cond_lits: list[int],
    *,
    num_inputs: int = 66,
    expected_word_bits: int = 64,
    expected_cond_arity: int | None = 6,
) -> dict[str, Any]:
    """Strict structural and 6-condition cycle-interface check with zero default-Boolean repair."""
    if not isinstance(word_lits, list) or any(not _is_strict_int(x) for x in word_lits):
        raise StrictDagError("wordLits must be a list of strict integer literals")
    if not isinstance(cond_lits, list) or any(not _is_strict_int(x) for x in cond_lits):
        raise StrictDagError("condLits must be a list of strict integer literals")
    if not gates or gates[0] != ("unused",):
        raise StrictDagError("slot 0 must be ('unused',)")
    defined: set[int] = set()
    seen_inputs: dict[int, int] = {}
    op_counts = {"constTrue": 0, "input": 0, "and": 0, "xor": 0, "ite": 0}

    for idx in range(1, len(gates)):
        g = gates[idx]
        op = g[0]
        if op == "unused":
            raise StrictDagError(f"unexpected .unused hole at gate index {idx}")
        if op == "constTrue":
            if len(g) != 1:
                raise StrictDagError(f"malformed constTrue at {idx}")
            op_counts["constTrue"] += 1
        elif op == "input":
            if len(g) != 2 or not _is_strict_int(g[1]) or not (1 <= g[1] <= num_inputs):
                raise StrictDagError(f"gate {idx} has out-of-range input bit {g}")
            if g[1] in seen_inputs:
                raise StrictDagError(f"duplicate input bit {g[1]} at gate {idx}")
            seen_inputs[g[1]] = idx
            op_counts["input"] += 1
        elif op in ("and", "xor"):
            if len(g) != 3:
                raise StrictDagError(f"malformed {op} gate at {idx}")
            for lit in (g[1], g[2]):
                v = abs(lit)
                if lit == 0 or v >= idx or v not in defined:
                    raise StrictDagError(f"gate {idx} ({op}) has undefined/forward operand {lit}")
            op_counts[op] += 1
        elif op == "ite":
            if len(g) != 4:
                raise StrictDagError(f"malformed ite gate at {idx}")
            for lit in (g[1], g[2], g[3]):
                v = abs(lit)
                if lit == 0 or v >= idx or v not in defined:
                    raise StrictDagError(f"gate {idx} (ite) has undefined/forward operand {lit}")
            op_counts["ite"] += 1
        else:
            raise StrictDagError(f"unsupported gate op {op!r} at {idx}")
        defined.add(idx)

    missing = [bp for bp in range(1, num_inputs + 1) if bp not in seen_inputs]
    if missing:
        raise StrictDagError(f"missing required input bits: {missing}")
    if len(word_lits) != expected_word_bits:
        raise StrictDagError(f"expected {expected_word_bits} wordLits, got {len(word_lits)}")
    if len(cond_lits) == 0:
        raise StrictDagError("condLits must not be empty")
    if expected_cond_arity is not None and len(cond_lits) != expected_cond_arity:
        raise StrictDagError(
            f"Whole cycle-interface condLits arity mismatch: expected {expected_cond_arity}, got {len(cond_lits)}"
        )
    for pos, lit in enumerate(word_lits):
        if lit == 0 or abs(lit) not in defined:
            raise StrictDagError(f"wordLits[{pos}] = {lit} references undefined gate")
    for pos, lit in enumerate(cond_lits):
        if lit == 0 or abs(lit) not in defined:
            raise StrictDagError(f"condLits[{pos}] = {lit} references undefined gate")

    return {
        "totalEntries": len(gates),
        "definedGates": len(defined),
        "inputsSeen": len(seen_inputs),
        "opCounts": op_counts,
        "wordArity": len(word_lits),
        "condArity": len(cond_lits),
    }


def pack_whole_inputs(c: int, p: int, s: int, m: int) -> dict[int, bool]:
    """Pack `(c : 33-bit, p : 6-bit, s : 17-bit, m : 10-bit)` into input positions `1..66`."""
    c_u33 = c & ((1 << 33) - 1)
    require(0 <= p < (1 << 6), f"p out of u6: {p}")
    require(0 <= s < (1 << 17), f"s out of u17: {s}")
    require(0 <= m < (1 << 10), f"m out of u10: {m}")
    env: dict[int, bool] = {}
    for i in range(33):
        env[1 + i] = bool((c_u33 >> i) & 1)
    for i in range(6):
        env[34 + i] = bool((p >> i) & 1)
    for i in range(17):
        env[40 + i] = bool((s >> i) & 1)
    for i in range(10):
        env[57 + i] = bool((m >> i) & 1)
    return env


def unpack_whole_inputs(bp_bools: dict[int, bool]) -> tuple[int, int, int, int]:
    c_u33 = sum((1 << i) for i in range(33) if bp_bools.get(1 + i, False))
    c_i33 = c_u33 - (1 << 33) if (c_u33 & (1 << 32)) else c_u33
    p = sum((1 << i) for i in range(6) if bp_bools.get(34 + i, False))
    s = sum((1 << i) for i in range(17) if bp_bools.get(40 + i, False))
    m = sum((1 << i) for i in range(10) if bp_bools.get(57 + i, False))
    return c_i33, p, s, m


def eval_dag_strict_concrete(
    gates: list[tuple[Any, ...]],
    word_lits: list[int],
    cond_lits: list[int],
    env: dict[int, bool],
    *,
    expected_cond_arity: int | None = 6,
) -> tuple[bool, int, list[bool]]:
    """Evaluate a 66-input gate DAG concretely with zero default-Boolean repair."""
    validate_dag_strict(gates, word_lits, cond_lits, expected_cond_arity=expected_cond_arity)
    vals: dict[int, bool] = {}

    def rlit(lit: int) -> bool:
        v = abs(lit)
        if v not in vals:
            raise StrictDagError(f"literal {lit} read before gate {v} defined")
        b = vals[v]
        return (not b) if lit < 0 else b

    for idx in range(1, len(gates)):
        g = gates[idx]
        op = g[0]
        if op == "constTrue":
            vals[idx] = True
        elif op == "input":
            if g[1] not in env:
                raise StrictDagError(f"missing input bit {g[1]}")
            vals[idx] = env[g[1]]
        elif op == "and":
            vals[idx] = rlit(g[1]) and rlit(g[2])
        elif op == "xor":
            vals[idx] = rlit(g[1]) ^ rlit(g[2])
        elif op == "ite":
            vals[idx] = rlit(g[2]) if rlit(g[1]) else rlit(g[3])
        else:
            raise StrictDagError(f"unsupported op {op!r}")

    c_vals = [rlit(cl) for cl in cond_lits]
    u64 = 0
    for i, wl in enumerate(word_lits):
        if rlit(wl):
            u64 |= 1 << i
    signed64 = u64 - (1 << 64) if (u64 & (1 << 63)) else u64
    return all(c_vals), signed64, c_vals


class BudgetedROBDD:
    """Canonical ROBDD with an explicit node budget (`ResourceExhausted` -> `inconclusive`)."""

    def __init__(self, num_vars: int, max_nodes: int = 200_000) -> None:
        self.num_vars = num_vars
        self.max_nodes = max_nodes
        self.nodes: list[tuple[int, int, int]] = [(-1, 0, 0), (-1, 1, 1)]
        self.unique: dict[tuple[int, int, int], int] = {}
        self.and_memo: dict[tuple[int, int], int] = {}
        self.xor_memo: dict[tuple[int, int], int] = {}
        self.not_memo: dict[int, int] = {0: 1, 1: 0}

    def mk(self, var: int, low: int, high: int) -> int:
        if low == high:
            return low
        key = (var, low, high)
        nid = self.unique.get(key)
        if nid is None:
            if len(self.nodes) >= self.max_nodes:
                raise ResourceExhausted(
                    "bdd_node_budget_exhausted",
                    f"ROBDD exceeded node budget {self.max_nodes}",
                )
            nid = len(self.nodes)
            self.nodes.append(key)
            self.unique[key] = nid
        return nid

    def var_node(self, var: int) -> int:
        require(0 <= var < self.num_vars, f"var {var} out of range {self.num_vars}")
        return self.mk(var, 0, 1)

    def bnot(self, u: int) -> int:
        res = self.not_memo.get(u)
        if res is not None:
            return res
        v, lo, hi = self.nodes[u]
        res = self.mk(v, self.bnot(lo), self.bnot(hi))
        self.not_memo[u] = res
        return res

    def band(self, u: int, v: int) -> int:
        if u == 0 or v == 0:
            return 0
        if u == 1:
            return v
        if v == 1 or u == v:
            return u
        if u > v:
            u, v = v, u
        key = (u, v)
        res = self.and_memo.get(key)
        if res is not None:
            return res
        vu, lou, hiu = self.nodes[u]
        vv, lov, hiv = self.nodes[v]
        if vu == vv:
            res = self.mk(vu, self.band(lou, lov), self.band(hiu, hiv))
        elif vu < vv:
            res = self.mk(vu, self.band(lou, v), self.band(hiu, v))
        else:
            res = self.mk(vv, self.band(u, lov), self.band(u, hiv))
        self.and_memo[key] = res
        return res

    def bor(self, u: int, v: int) -> int:
        return self.bnot(self.band(self.bnot(u), self.bnot(v)))

    def bxor(self, u: int, v: int) -> int:
        if u == 0:
            return v
        if v == 0:
            return u
        if u == v:
            return 0
        if u == 1:
            return self.bnot(v)
        if v == 1:
            return self.bnot(u)
        if u > v:
            u, v = v, u
        key = (u, v)
        res = self.xor_memo.get(key)
        if res is not None:
            return res
        vu, lou, hiu = self.nodes[u]
        vv, lov, hiv = self.nodes[v]
        if vu == vv:
            res = self.mk(vu, self.bxor(lou, lov), self.bxor(hiu, hiv))
        elif vu < vv:
            res = self.mk(vu, self.bxor(lou, v), self.bxor(hiu, v))
        else:
            res = self.mk(vv, self.bxor(u, lov), self.bxor(u, hiv))
        self.xor_memo[key] = res
        return res

    def extract_witness(self, root: int) -> dict[int, bool] | None:
        if root == 0:
            return None
        assign: dict[int, bool] = {}
        u = root
        while u not in (0, 1):
            var, lo, hi = self.nodes[u]
            if lo != 0:
                assign[var] = False
                u = lo
            else:
                assign[var] = True
                u = hi
        for var in range(self.num_vars):
            assign.setdefault(var, False)
        return assign


# ---------------------------------------------------------------------------
# 5. Exact 2^66 Tseitin-CNF alternative-encoding solver (LSB-first 2-adic order)
# ---------------------------------------------------------------------------


def search_encodings_for_timestamp(
    gates: list[tuple[Any, ...]],
    word_lits: list[int],
    cond_lits: list[int],
    x_target: int,
    *,
    forbid_tuple: tuple[int, int, int, int] | None = None,
    max_conflicts: int = 50_000,
) -> dict[str, Any]:
    """Decide over ALL 2^66 `(c, p, s, m)` assignments whether `G` admits and reconstructs `x_target`."""
    n_vars = len(gates) - 1
    clauses: list[list[int]] = []
    in_var_by_bp: dict[int, int] = {}
    for v in range(1, len(gates)):
        g = gates[v]
        op = g[0]
        if op == "constTrue":
            clauses.append([v])
        elif op == "input":
            in_var_by_bp[g[1]] = v
        elif op == "and":
            a, b0 = g[1], g[2]
            clauses.append([-v, a])
            clauses.append([-v, b0])
            clauses.append([v, -a, -b0])
        elif op == "xor":
            a, b0 = g[1], g[2]
            clauses.append([-v, a, b0])
            clauses.append([-v, -a, -b0])
            clauses.append([v, -a, b0])
            clauses.append([v, a, -b0])
        elif op == "ite":
            c0, a, b0 = g[1], g[2], g[3]
            clauses.append([-c0, -a, v])
            clauses.append([-c0, a, -v])
            clauses.append([c0, -b0, v])
            clauses.append([c0, b0, -v])

    for cl in cond_lits:
        clauses.append([cl])
    u64 = x_target & ((1 << 64) - 1)
    for i, wl in enumerate(word_lits):
        clauses.append([wl if ((u64 >> i) & 1) else -wl])

    if forbid_tuple is not None:
        fc, fp, fs, fm = forbid_tuple
        env_f = pack_whole_inputs(fc, fp, fs, fm)
        block_clause = [
            -in_var_by_bp[bp] if val else in_var_by_bp[bp] for bp, val in sorted(env_f.items())
        ]
        clauses.append(block_clause)

    # LSB-first 2-adic variable order: m[0..9], s[0..16], p[0..5], c[0..32]
    order = [
        in_var_by_bp[bp]
        for bp in (
            list(range(57, 67)) + list(range(40, 57)) + list(range(34, 40)) + list(range(1, 34))
        )
    ]

    assign = [0] * (n_vars + 1)
    watches: list[list[int]] = [[] for _ in range(2 * n_vars + 2)]
    trail: list[int] = []
    units: list[int] = []
    for ci, cl in enumerate(clauses):
        if len(cl) == 1:
            units.append(cl[0])
        else:
            watches[cl[0] + n_vars].append(ci)
            watches[cl[1] + n_vars].append(ci)

    def lit_val(l: int) -> int:
        a = assign[l if l > 0 else -l]
        return a if l > 0 else -a

    def enqueue(l: int) -> bool:
        v = l if l > 0 else -l
        cur = assign[v]
        val = 1 if l > 0 else -1
        if cur != 0:
            return cur == val
        assign[v] = val
        trail.append(v)
        return True

    def propagate(q_idx: int) -> tuple[bool, int]:
        while q_idx < len(trail):
            v = trail[q_idx]
            q_idx += 1
            false_lit = -v if assign[v] == 1 else v
            wlist = watches[false_lit + n_vars]
            i = 0
            while i < len(wlist):
                ci = wlist[i]
                cl = clauses[ci]
                if cl[0] == false_lit:
                    cl[0], cl[1] = cl[1], cl[0]
                first_val = lit_val(cl[0])
                if first_val == 1:
                    i += 1
                    continue
                moved = False
                for k in range(2, len(cl)):
                    if lit_val(cl[k]) != -1:
                        cl[1], cl[k] = cl[k], cl[1]
                        watches[cl[1] + n_vars].append(ci)
                        wlist[i] = wlist[-1]
                        wlist.pop()
                        moved = True
                        break
                if moved:
                    continue
                if first_val == -1 or not enqueue(cl[0]):
                    return False, q_idx
                i += 1
        return True, q_idx

    def backtrack(target_len: int) -> None:
        while len(trail) > target_len:
            assign[trail.pop()] = 0

    for u in units:
        if not enqueue(u):
            return {"status": "unsat", "conflicts": 0}
    ok0, _ = propagate(0)
    if not ok0:
        return {"status": "unsat", "conflicts": 0}

    conflicts = 0
    stack: list[tuple[int, int, int]] = []
    ord_pos = 0
    while True:
        while ord_pos < len(order) and assign[order[ord_pos]] != 0:
            ord_pos += 1
        if ord_pos == len(order):
            bp_map = {bp: (assign[in_var_by_bp[bp]] == 1) for bp in range(1, 67)}
            tup = unpack_whole_inputs(bp_map)
            return {"status": "sat", "conflicts": conflicts, "tuple": tup}
        dv = order[ord_pos]
        saved = len(trail)
        enqueue(-dv)
        ok1, _ = propagate(saved)
        if ok1:
            stack.append((ord_pos, saved, dv))
            ord_pos += 1
        else:
            conflicts += 1
            if conflicts > max_conflicts:
                raise ResourceExhausted(
                    "sat_conflict_budget_exhausted",
                    f"SAT search exceeded conflict budget {max_conflicts}",
                )
            backtrack(saved)
            enqueue(dv)
            ok2, _ = propagate(saved)
            if ok2:
                ord_pos += 1
            else:
                conflicts += 1
                if conflicts > max_conflicts:
                    raise ResourceExhausted(
                        "sat_conflict_budget_exhausted",
                        f"SAT search exceeded conflict budget {max_conflicts}",
                    )
                backtrack(saved)
                resolved = False
                while stack:
                    prev_pos, prev_saved, alt_lit = stack.pop()
                    backtrack(prev_saved)
                    enqueue(alt_lit)
                    ok3, _ = propagate(prev_saved)
                    if ok3:
                        ord_pos = prev_pos + 1
                        resolved = True
                        break
                    conflicts += 1
                    if conflicts > max_conflicts:
                        raise ResourceExhausted(
                            "sat_conflict_budget_exhausted",
                            f"SAT search exceeded conflict budget {max_conflicts}",
                        )
                    backtrack(prev_saved)
                if not resolved:
                    return {"status": "unsat", "conflicts": conflicts}


# ---------------------------------------------------------------------------
# 6. Zero-Hint Checked Compositional Gate-Graph Consumer
# ---------------------------------------------------------------------------


def _eval_subdag_bdd(
    gates: list[tuple[Any, ...]],
    bdd: BudgetedROBDD,
    bp_to_var: dict[int, int],
    target_lits: list[int],
) -> dict[int, int]:
    """Evaluate the cone of `target_lits` inside `bdd`."""
    needed: set[int] = {abs(l) for l in target_lits}
    cone: list[int] = []
    seen: set[int] = set()

    def visit(v: int) -> None:
        if v in seen:
            return
        g = gates[v]
        if g[0] in ("and", "xor"):
            visit(abs(g[1]))
            visit(abs(g[2]))
        elif g[0] == "ite":
            visit(abs(g[1]))
            visit(abs(g[2]))
            visit(abs(g[3]))
        seen.add(v)
        cone.append(v)

    for v0 in sorted(needed):
        visit(v0)

    memo: dict[int, int] = {}

    def rlit(l: int) -> int:
        nid = memo[abs(l)]
        return bdd.bnot(nid) if l < 0 else nid

    for v in cone:
        g = gates[v]
        op = g[0]
        if op == "constTrue":
            memo[v] = 1
        elif op == "input":
            memo[v] = bdd.var_node(bp_to_var[g[1]])
        elif op == "and":
            memo[v] = bdd.band(rlit(g[1]), rlit(g[2]))
        elif op == "xor":
            memo[v] = bdd.bxor(rlit(g[1]), rlit(g[2]))
        elif op == "ite":
            c_n, t_n, e_n = rlit(g[1]), rlit(g[2]), rlit(g[3])
            memo[v] = bdd.bor(bdd.band(c_n, t_n), bdd.band(bdd.bnot(c_n), e_n))
        else:
            raise StrictDagError(f"unexpected op {op}")

    return {l: rlit(l) for l in target_lits}


def _build_ult_const_bdd(bdd: BudgetedROBDD, var_nodes_lsb: list[int], bound: int) -> int:
    """Build exact ROBDD for `unsigned(var_nodes_lsb) < bound` (MSB-down comparison)."""
    w = len(var_nodes_lsb)
    if bound <= 0:
        return 0
    if bound >= (1 << w):
        return 1
    # unsigned(x) < bound: at bit i from 0..w-1:
    # less_{i+1} = (x_i < b_i) or ((x_i == b_i) and less_i)
    less = 0
    for i in range(w):
        xi = var_nodes_lsb[i]
        bi = (bound >> i) & 1
        if bi == 1:
            # (~xi) or (xi and less) == (~xi) or less
            less = bdd.bor(bdd.bnot(xi), less)
        else:
            # (~xi) and less
            less = bdd.band(bdd.bnot(xi), less)
    return less


def _build_sle_signed_const_bdd(
    bdd: BudgetedROBDD, var_nodes_lsb: list[int], lo_or_hi: int, *, is_lower_bound: bool
) -> int:
    """Build exact ROBDD for `bound <= signed(x)` (`is_lower_bound=True`) or `signed(x) <= bound`."""
    w = len(var_nodes_lsb)
    bias = 1 << (w - 1)
    # Flip MSB so signed order in [-2^(w-1), 2^(w-1)-1] becomes unsigned order in [0, 2^w - 1]
    flipped = list(var_nodes_lsb[:-1]) + [bdd.bnot(var_nodes_lsb[-1])]
    target_u = lo_or_hi + bias
    if is_lower_bound:
        # target_u <= flipped_u  <=>  not (flipped_u < target_u)
        return bdd.bnot(_build_ult_const_bdd(bdd, flipped, target_u))
    # flipped_u <= target_u  <=>  flipped_u < target_u + 1
    return _build_ult_const_bdd(bdd, flipped, target_u + 1)


EXPECTED_BUNDLE_KEYS = frozenset(
    {
        "schema",
        "origin",
        "attribution",
        "partFreshBits",
        "totalInputBits",
        "defsCount",
        "sumFitsWidth",
        "sumConstant",
        "sumTerms",
        "frames",
        "graphSha256",
        "gates",
        "wordLits",
        "condLits",
        "bundleSha256",
    }
)

EXPECTED_ATTRIBUTION_KEYS = frozenset(
    {"callerTarget", "fixturePath", "sourceSha256", "requestedShape", "effectiveShape"}
)


def derive_expected_whole_metadata(root: Path = ROOT) -> dict[str, Any]:
    """Independently derive expected attribution, effective shape, stage widths, frames, and summary."""
    expected_srcs = {rel: sha256_file(root / rel) for rel in sorted(PINNED_SOURCE_SHA256)}
    expected_srcs["lib/src/bmc/quotients.rs"] = sha256_file(root / "lib/src/bmc/quotients.rs")
    expected_units = [
        {"size": 1000, "constant": 0, "words": []},
        {"size": 86400, "constant": 0, "words": []},
    ]
    swapped_units = [
        {"size": 86400, "constant": 0, "words": []},
        {"size": 1000, "constant": 0, "words": []},
    ]
    expected_requested_shape = {
        "width": 64,
        "least": str(I64_MIN),
        "most": str(I64_MAX),
        "size": WHOLE_SIZE,
        "offset": WHOLE_REQUESTED_OFFSET,
        "units": expected_units,
        "cycleProduct": WHOLE_CYCLE_PRODUCT,
    }
    expected_effective_shape = {
        "branch": "fallback_zero_origin",
        "fallbackTrigger": "origin_outside_i64 (-9223372036915200000 < -9223372036854775808)",
        "effectiveOffset": 0,
        "firstBound": WHOLE_FIRST_BOUND,
        "lastBound": WHOLE_LAST_BOUND,
        "partFreshBits": [33, 6, 17, 10],
        "sumFitsWidth": 65,
        "emittedLoopUnitOrder": [35, 86400, 1000],
        "linearCoefficients": [3024000000, 86400000, 1000, 1],
    }
    expected_frames = [
        {
            "offset": WHOLE_REQUESTED_OFFSET,
            "unitSizes": [1000, 86400],
            "unitConstants": [0, 0],
            "ends": ["-106751991168", "106751991167"],
            "first": "0",
            "last": "6100113781",
            "origin": "-9223372036915200000",
            "terms": 4,
            "firstLastFits": True,
            "originFits": False,
            "termsFits": True,
            "branch": "fallback_zero_origin",
        },
        {
            "offset": 0,
            "unitSizes": [1000, 86400],
            "unitConstants": [0, 0],
            "ends": ["-106751991168", "106751991167"],
            "first": str(WHOLE_FIRST_BOUND),
            "last": str(WHOLE_LAST_BOUND),
            "origin": "0",
            "terms": 4,
            "firstLastFits": True,
            "originFits": True,
            "termsFits": True,
            "branch": "ordinary_direct",
        },
    ]
    return {
        "sourceSha256": expected_srcs,
        "expectedUnits": expected_units,
        "swappedUnits": swapped_units,
        "requestedShape": expected_requested_shape,
        "effectiveShape": expected_effective_shape,
        "partFreshBits": [33, 6, 17, 10],
        "totalInputBits": 66,
        "sumFitsWidth": 65,
        "sumConstant": "0",
        "sumTerms": ["3024000000", "86400000", "1000", "1"],
        "frames": expected_frames,
    }


def verify_whole_graph_compositional(
    bundle: dict[str, Any],
    *,
    root: Path = ROOT,
    max_bdd_nodes: int = 100_000,
    max_component_vars: int = 20,
    max_sat_conflicts: int = 50_000,
    check_alternatives: bool = True,
) -> dict[str, Any]:
    """Zero-hint Checked Compositional Gate-Graph Consumer for `Whole`'s two-unit encoding.

    Returns a structured verdict dict with `verdict` in:
      - `verified_all_2_pow_64`
      - `confirmed_lost_input`
      - `unconfirmed_loss`
      - `refused_wrong_unit_order`
      - `refused_stale_attribution`
      - `refused_malformed_graph`
      - `inconclusive`
    """
    t0 = time.monotonic()
    # 1. Verify bundle schema, exact keyset, & graph digest self-consistency
    if not isinstance(bundle, dict) or bundle.get("schema") != "whole-cycled-graph/v1":
        return {"verdict": "refused_malformed_graph", "reason": "invalid bundle schema"}
    if set(bundle.keys()) != EXPECTED_BUNDLE_KEYS:
        return {
            "verdict": "refused_malformed_graph",
            "reason": f"bundle top-level keys {sorted(bundle.keys())} != {sorted(EXPECTED_BUNDLE_KEYS)}",
        }
    body_copy = {k: v for k, v in bundle.items() if k != "bundleSha256"}
    if canonical_sha256(body_copy) != bundle.get("bundleSha256"):
        return {"verdict": "refused_stale_attribution", "reason": "bundleSha256 mismatch"}
    raw_gates = bundle.get("gates")
    word_lits = bundle.get("wordLits")
    cond_lits = bundle.get("condLits")
    if not isinstance(raw_gates, list) or not isinstance(word_lits, list) or not isinstance(cond_lits, list):
        return {"verdict": "refused_malformed_graph", "reason": "missing gates/wordLits/condLits"}
    graph_core = {"gates": raw_gates, "wordLits": word_lits, "condLits": cond_lits}
    if canonical_sha256(graph_core) != bundle.get("graphSha256"):
        return {"verdict": "refused_stale_attribution", "reason": "graphSha256 mismatch"}

    # 2. Verify full attribution, requested shape, effective shape, stage widths, frames, and summary
    expected_meta = derive_expected_whole_metadata(root)
    attr = bundle.get("attribution")
    if not isinstance(attr, dict) or set(attr.keys()) != EXPECTED_ATTRIBUTION_KEYS:
        return {"verdict": "refused_stale_attribution", "reason": "invalid attribution object keys"}
    if attr.get("callerTarget") != "Whole#upToTwelve":
        return {"verdict": "refused_stale_attribution", "reason": "missing Whole#upToTwelve caller target"}
    if attr.get("fixturePath") != "lib/tests/fixtures/arithmetic/Whole.java":
        return {"verdict": "refused_stale_attribution", "reason": "unexpected fixturePath in attribution"}
    src_shas = attr.get("sourceSha256")
    if not isinstance(src_shas, dict) or set(src_shas.keys()) != set(expected_meta["sourceSha256"].keys()):
        return {"verdict": "refused_stale_attribution", "reason": "invalid sourceSha256 map keys"}
    for rel, exp_digest in expected_meta["sourceSha256"].items():
        if src_shas.get(rel) != exp_digest:
            return {
                "verdict": "refused_stale_attribution",
                "reason": f"stale source digest for {rel}",
                "path": rel,
            }

    req_shape = attr.get("requestedShape")
    if not isinstance(req_shape, dict):
        return {"verdict": "refused_stale_attribution", "reason": "missing requestedShape"}
    units = req_shape.get("units")
    if units == expected_meta["swappedUnits"]:
        return {
            "verdict": "refused_wrong_unit_order",
            "reason": "units [86400, 1000] share cycle product 3024000000 with [1000, 86400] but reverse unit roles and emitted widths/coefficients",
        }
    if req_shape != expected_meta["requestedShape"]:
        return {
            "verdict": "refused_stale_attribution",
            "reason": "requestedShape does not match Whole#upToTwelve caller selection",
        }
    if attr.get("effectiveShape") != expected_meta["effectiveShape"]:
        return {
            "verdict": "refused_stale_attribution",
            "reason": "effectiveShape does not match Whole#upToTwelve derived zero-origin parameters",
        }
    if not isinstance(bundle.get("origin"), str) or not bundle["origin"]:
        return {"verdict": "refused_stale_attribution", "reason": "invalid bundle origin summary"}
    if bundle.get("partFreshBits") != expected_meta["partFreshBits"]:
        return {"verdict": "refused_stale_attribution", "reason": "bundle partFreshBits mismatch"}
    if not _is_strict_int(bundle.get("totalInputBits")) or bundle.get("totalInputBits") != expected_meta["totalInputBits"]:
        return {"verdict": "refused_stale_attribution", "reason": "bundle totalInputBits mismatch"}
    if not _is_strict_int(bundle.get("defsCount")) or bundle.get("defsCount") != len(raw_gates):
        return {"verdict": "refused_stale_attribution", "reason": "bundle defsCount mismatch"}
    if not _is_strict_int(bundle.get("sumFitsWidth")) or bundle.get("sumFitsWidth") != expected_meta["sumFitsWidth"]:
        return {"verdict": "refused_stale_attribution", "reason": "bundle sumFitsWidth mismatch"}
    if bundle.get("sumConstant") != expected_meta["sumConstant"]:
        return {"verdict": "refused_stale_attribution", "reason": "bundle sumConstant mismatch"}
    if bundle.get("sumTerms") != expected_meta["sumTerms"]:
        return {"verdict": "refused_stale_attribution", "reason": "bundle sumTerms mismatch"}
    if bundle.get("frames") != expected_meta["frames"]:
        return {"verdict": "refused_stale_attribution", "reason": "bundle frames trace mismatch"}

    # 3. Strict structural and 6-condition interface validation (zero default-Boolean repair)
    try:
        gates = normalize_gates(raw_gates)
        dag_stats = validate_dag_strict(
            gates, word_lits, cond_lits, num_inputs=66, expected_word_bits=64, expected_cond_arity=6
        )
    except StrictDagError as exc:
        return {"verdict": "refused_malformed_graph", "reason": str(exc)}

    try:
        return _run_compositional_core(
            gates,
            word_lits,
            cond_lits,
            dag_stats=dag_stats,
            t0=t0,
            max_bdd_nodes=max_bdd_nodes,
            max_component_vars=max_component_vars,
            max_sat_conflicts=max_sat_conflicts,
            check_alternatives=check_alternatives,
        )
    except ResourceExhausted as exc:
        return {
            "verdict": "inconclusive",
            "subkind": exc.subkind,
            "reason": str(exc),
            "elapsedMs": round((time.monotonic() - t0) * 1000.0, 3),
        }


def _classify_discrepancy(
    gates: list[tuple[Any, ...]],
    word_lits: list[int],
    cond_lits: list[int],
    c0: int,
    p0: int,
    s0: int,
    m0: int,
    *,
    stage: str,
    max_sat_conflicts: int,
    check_alternatives: bool,
) -> dict[str, Any]:
    """Given a discovered discrepancy tuple `(c0, p0, s0, m0)`, classify lost input vs wrong admission."""
    x_exact = 3024000000 * c0 + 86400000 * p0 + 1000 * s0 + m0
    if (
        WHOLE_FIRST_BOUND <= c0 <= WHOLE_LAST_BOUND
        and 0 <= p0 < 35
        and 0 <= s0 < 86400
        and 0 <= m0 < 1000
        and I64_MIN <= x_exact <= I64_MAX
    ):
        adm, rec_w, _ = eval_dag_strict_concrete(
            gates, word_lits, cond_lits, pack_whole_inputs(c0, p0, s0, m0)
        )
        if not adm or rec_w != x_exact:
            if not check_alternatives:
                return {
                    "verdict": "unconfirmed_loss",
                    "stage": stage,
                    "lostTimestamp": x_exact,
                    "canonicalWitness": {"c": c0, "p": p0, "s": s0, "m": m0},
                    "canonicalAdmitted": adm,
                    "canonicalReconstructed": rec_w,
                    "alternativesChecked": False,
                }
            sat_res = search_encodings_for_timestamp(
                gates, word_lits, cond_lits, x_exact, max_conflicts=max_sat_conflicts
            )
            if sat_res["status"] == "unsat":
                return {
                    "verdict": "confirmed_lost_input",
                    "stage": stage,
                    "lostTimestamp": x_exact,
                    "canonicalWitness": {"c": c0, "p": p0, "s": s0, "m": m0},
                    "canonicalAdmitted": adm,
                    "canonicalReconstructed": rec_w,
                    "alternativesChecked": True,
                    "alternativeEncodingsAdmitted": 0,
                    "satConflicts": sat_res["conflicts"],
                }
            return {
                "verdict": "non_canonical_encoding_drift",
                "stage": stage,
                "timestamp": x_exact,
                "alternativeTuple": sat_res["tuple"],
            }
    return {
        "verdict": "wrong_admission_or_wrap",
        "stage": stage,
        "counterexampleTuple": {"c": c0, "p": p0, "s": s0, "m": m0},
        "exactSum": x_exact,
    }


def _peel_top_conjuncts(gates: list[tuple[Any, ...]], lit: int) -> list[int]:
    """Peel positive `and(a, b)` gates to isolate any extra guard attached to a condition."""
    if lit > 0 and gates[lit][0] == "and":
        g = gates[lit]
        return _peel_top_conjuncts(gates, g[1]) + _peel_top_conjuncts(gates, g[2])
    return [lit]


def _peel_xor_against_chain(
    gates: list[tuple[Any, ...]], lit: int, supp: list[int]
) -> tuple[int, list[int]]:
    """If `word_lits[0]` was XOR-wrapped with an extra 66-var detector `xor(base, det)`, separate it."""
    v = abs(lit)
    g = gates[v]
    if g[0] == "xor":
        a, b = g[1], g[2]
        # If one branch is a single input bit (like m[0], bp=57) and the other touches >1 part:
        for inp_br, det_br in ((a, b), (b, a)):
            if gates[abs(inp_br)][0] == "input" and supp[abs(det_br)].bit_count() > 20:
                base_lit = inp_br if lit > 0 else -inp_br
                return base_lit, [det_br]
    return lit, []


def _run_compositional_core(
    gates: list[tuple[Any, ...]],
    word_lits: list[int],
    cond_lits: list[int],
    *,
    dag_stats: dict[str, Any],
    t0: float,
    max_bdd_nodes: int,
    max_component_vars: int,
    max_sat_conflicts: int,
    check_alternatives: bool,
) -> dict[str, Any]:
    in_by_bp = {g[1]: idx for idx, g in enumerate(gates) if g[0] == "input"}
    supp = [0] * len(gates)
    for i in range(1, len(gates)):
        g = gates[i]
        if g[0] == "input":
            supp[i] = 1 << (g[1] - 1)
        elif g[0] in ("and", "xor"):
            supp[i] = supp[abs(g[1])] | supp[abs(g[2])]
        elif g[0] == "ite":
            supp[i] = supp[abs(g[1])] | supp[abs(g[2])] | supp[abs(g[3])]

    C_MASK = (1 << 33) - 1
    P_MASK = ((1 << 6) - 1) << 33
    S_MASK = ((1 << 17) - 1) << 39
    M_MASK = ((1 << 10) - 1) << 56
    CP_MASK = C_MASK | P_MASK
    CPS_MASK = CP_MASK | S_MASK

    # Partition the 6 conditions by support (peeling any extra top-level `and` guard if present)
    c_conds: list[int] = []
    p_conds: list[int] = []
    s_conds: list[int] = []
    m_conds: list[int] = []
    sf_conds: list[int] = []
    extra_cond_guards: list[int] = []

    for cl in cond_lits:
        sp = supp[abs(cl)]
        if sp != 0 and (sp & ~C_MASK) == 0:
            c_conds.append(cl)
        elif sp != 0 and (sp & ~P_MASK) == 0:
            p_conds.append(cl)
        elif sp != 0 and (sp & ~S_MASK) == 0:
            s_conds.append(cl)
        elif sp != 0 and (sp & ~M_MASK) == 0:
            m_conds.append(cl)
        else:
            # Check if top-level `and` combines `sum_fits` (`±xor`) with an extra guard
            if cl > 0 and gates[cl][0] == "and":
                parts = _peel_top_conjuncts(gates, cl)
                xor_parts = [pt for pt in parts if gates[abs(pt)][0] == "xor" and supp[abs(pt)].bit_count() > 33]
                other_parts = [pt for pt in parts if pt not in xor_parts]
                if len(xor_parts) == 1 and other_parts:
                    sf_conds.append(xor_parts[0])
                    extra_cond_guards.extend(other_parts)
                    continue
            sf_conds.append(cl)

    max_bdd_used = 0

    # Check any extra condition guard (e.g. missing interior point exclusion `-det_66`) via ROBDD!
    if extra_cond_guards:
        bdd66 = BudgetedROBDD(66, max_nodes=max_bdd_nodes)
        bp66 = {bp: bp - 1 for bp in range(1, 67)}
        ev = _eval_subdag_bdd(gates, bdd66, bp66, extra_cond_guards)
        max_bdd_used = max(max_bdd_used, len(bdd66.nodes))
        conj = 1
        for eg in extra_cond_guards:
            conj = bdd66.band(conj, ev[eg])
        if conj != 1:
            wit = bdd66.extract_witness(bdd66.bnot(conj))
            require(wit is not None, "expected witness for non-tautological extra condition guard")
            c0, p0, s0, m0 = unpack_whole_inputs({var + 1: b for var, b in wit.items()})
            return _classify_discrepancy(
                gates,
                word_lits,
                cond_lits,
                c0,
                p0,
                s0,
                m0,
                stage="extra_condition_guard",
                max_sat_conflicts=max_sat_conflicts,
                check_alternatives=check_alternatives,
            )

    if not (len(c_conds) == 2 and len(p_conds) == 1 and len(s_conds) == 1 and len(m_conds) == 1 and len(sf_conds) == 1):
        return {
            "verdict": "refused_malformed_graph",
            "reason": (
                f"unexpected condition support partition: C={len(c_conds)}, P={len(p_conds)}, "
                f"S={len(s_conds)}, M={len(m_conds)}, SF={len(sf_conds)}"
            ),
        }

    # 3a. Verify C-bounds (`-3050056891 <= c` and `c <= 3050056890`) across all 2^33 `c` via ROBDD
    bdd_c = BudgetedROBDD(33, max_nodes=max_bdd_nodes)
    # MSB-first ordering keeps comparator ROBDDs linear (<= 100 nodes)
    bp_c = {1 + i: 32 - i for i in range(33)}
    c_vars_lsb = [bdd_c.var_node(bp_c[1 + i]) for i in range(33)]
    ev_c = _eval_subdag_bdd(gates, bdd_c, bp_c, c_conds)
    spec_c_lo = _build_sle_signed_const_bdd(bdd_c, c_vars_lsb, WHOLE_FIRST_BOUND, is_lower_bound=True)
    spec_c_hi = _build_sle_signed_const_bdd(bdd_c, c_vars_lsb, WHOLE_LAST_BOUND, is_lower_bound=False)
    max_bdd_used = max(max_bdd_used, len(bdd_c.nodes))
    if {ev_c[c_conds[0]], ev_c[c_conds[1]]} != {spec_c_lo, spec_c_hi}:
        diff_n = bdd_c.bxor(bdd_c.band(ev_c[c_conds[0]], ev_c[c_conds[1]]), bdd_c.band(spec_c_lo, spec_c_hi))
        wit = bdd_c.extract_witness(diff_n) or {i: False for i in range(33)}
        bp_full = {1 + i: wit[bp_c[1 + i]] for i in range(33)}
        c0, _, _, _ = unpack_whole_inputs(bp_full)
        return _classify_discrepancy(
            gates, word_lits, cond_lits, c0, 17, 60424, 192,
            stage="c_bounds_robbd", max_sat_conflicts=max_sat_conflicts, check_alternatives=check_alternatives,
        )

    # 3b. Verify P-bound (`p < 35`), S-bound (`s < 86400`), M-bound (`m < 1000`) via ROBDDs
    for label, cond_lit, start_bp, width, bound in (
        ("p_bound_robbd", p_conds[0], 34, 6, 35),
        ("s_bound_robbd", s_conds[0], 40, 17, 86400),
        ("m_bound_robbd", m_conds[0], 57, 10, 1000),
    ):
        bdd_u = BudgetedROBDD(width, max_nodes=max_bdd_nodes)
        bp_u = {start_bp + i: (width - 1 - i) for i in range(width)}
        u_vars_lsb = [bdd_u.var_node(bp_u[start_bp + i]) for i in range(width)]
        ev_u = _eval_subdag_bdd(gates, bdd_u, bp_u, [cond_lit])[cond_lit]
        spec_u = _build_ult_const_bdd(bdd_u, u_vars_lsb, bound)
        max_bdd_used = max(max_bdd_used, len(bdd_u.nodes))
        if ev_u != spec_u:
            wit = bdd_u.extract_witness(bdd_u.bxor(ev_u, spec_u)) or {i: False for i in range(width)}
            val_u = sum((1 << i) for i in range(width) if wit[bp_u[start_bp + i]])
            c0, p0, s0, m0 = (
                0,
                val_u if start_bp == 34 else 0,
                val_u if start_bp == 40 else 0,
                val_u if start_bp == 57 else 0,
            )
            return _classify_discrepancy(
                gates, word_lits, cond_lits, c0, p0, s0, m0,
                stage=label, max_sat_conflicts=max_sat_conflicts, check_alternatives=check_alternatives,
            )

    # Check if word_lits[0] was XOR-wrapped with a 66-var interior-point remap detector
    eff_word_lits = list(word_lits)
    base_w0, xor_mods = _peel_xor_against_chain(gates, eff_word_lits[0], supp)
    if xor_mods:
        bdd66 = BudgetedROBDD(66, max_nodes=max_bdd_nodes)
        bp66 = {bp: bp - 1 for bp in range(1, 67)}
        ev_x = _eval_subdag_bdd(gates, bdd66, bp66, xor_mods)
        max_bdd_used = max(max_bdd_used, len(bdd66.nodes))
        for xm in xor_mods:
            if ev_x[xm] != 0:
                wit = bdd66.extract_witness(ev_x[xm])
                require(wit is not None, "expected witness for non-zero output XOR modifier")
                c0, p0, s0, m0 = unpack_whole_inputs({var + 1: b for var, b in wit.items()})
                return _classify_discrepancy(
                    gates, word_lits, cond_lits, c0, p0, s0, m0,
                    stage="output_xor_modifier", max_sat_conflicts=max_sat_conflicts, check_alternatives=check_alternatives,
                )
        eff_word_lits[0] = base_w0

    # 4. Certify all Half-Adders and Full-Adders in `gates` by exhaustive 4-row / 8-row truth tables
    and_by_vars: dict[tuple[int, int], list[int]] = {}
    for idx in range(2, len(gates)):
        g = gates[idx]
        if g[0] == "and":
            and_by_vars.setdefault((min(abs(g[1]), abs(g[2])), max(abs(g[1]), abs(g[2]))), []).append(idx)

    def eval_local(lit: int, env: dict[int, int]) -> int:
        v = abs(lit)
        if v in env:
            val = env[v]
        else:
            g = gates[v]
            if g[0] == "constTrue":
                val = 1
            elif g[0] == "and":
                val = eval_local(g[1], env) & eval_local(g[2], env)
            elif g[0] == "xor":
                val = eval_local(g[1], env) ^ eval_local(g[2], env)
            elif g[0] == "ite":
                val = eval_local(g[2], env) if eval_local(g[1], env) else eval_local(g[3], env)
            else:
                raise KeyError(v)
        return (1 - val) if lit < 0 else val

    adder_choices: dict[int, list[tuple[int, int, list[int]]]] = {}
    fa_by_cin: dict[int, list[tuple[int, int, list[int]]]] = {}
    certified_adder_relations = 0

    for idx in range(2, len(gates)):
        g = gates[idx]
        if g[0] != "xor":
            continue
        u, v = abs(g[1]), abs(g[2])
        opts: list[tuple[int, int, list[int]]] = []
        for xy_var, z_var in ((u, v), (v, u)):
            if gates[xy_var][0] != "xor":
                continue
            x_var, y_var = abs(gates[xy_var][1]), abs(gates[xy_var][2])
            if len({x_var, y_var, z_var}) < 3:
                continue
            for a1 in and_by_vars.get((min(xy_var, z_var), max(xy_var, z_var)), []):
                for a2 in and_by_vars.get((min(x_var, y_var), max(x_var, y_var)), []):
                    for maj_g in and_by_vars.get((min(a1, a2), max(a1, a2)), []):
                        for s_sgn in (1, -1):
                            s_lit = s_sgn * idx
                            for c_sgn in (1, -1):
                                c_lit = c_sgn * maj_g
                                v000 = eval_local(s_lit, {x_var: 0, y_var: 0, z_var: 0}) + 2 * eval_local(c_lit, {x_var: 0, y_var: 0, z_var: 0})
                                dx = eval_local(s_lit, {x_var: 1, y_var: 0, z_var: 0}) + 2 * eval_local(c_lit, {x_var: 1, y_var: 0, z_var: 0}) - v000
                                dy = eval_local(s_lit, {x_var: 0, y_var: 1, z_var: 0}) + 2 * eval_local(c_lit, {x_var: 0, y_var: 1, z_var: 0}) - v000
                                dz = eval_local(s_lit, {x_var: 0, y_var: 0, z_var: 1}) + 2 * eval_local(c_lit, {x_var: 0, y_var: 0, z_var: 1}) - v000
                                if abs(dx) == 1 and abs(dy) == 1 and abs(dz) == 1:
                                    xl = x_var if dx == 1 else -x_var
                                    yl = y_var if dy == 1 else -y_var
                                    zl = z_var if dz == 1 else -z_var
                                    if all(
                                        eval_local(s_lit, {x_var: bx, y_var: by, z_var: bz})
                                        + 2 * eval_local(c_lit, {x_var: bx, y_var: by, z_var: bz})
                                        == eval_local(xl, {x_var: bx, y_var: by, z_var: bz})
                                        + eval_local(yl, {x_var: bx, y_var: by, z_var: bz})
                                        + eval_local(zl, {x_var: bx, y_var: by, z_var: bz})
                                        for bx in (0, 1)
                                        for by in (0, 1)
                                        for bz in (0, 1)
                                    ):
                                        opts.append((s_sgn, c_lit, [xl, yl, zl]))
                                        certified_adder_relations += 1
        if not opts:
            for a_g in and_by_vars.get((min(u, v), max(u, v)), []):
                for s_sgn in (1, -1):
                    s_lit = s_sgn * idx
                    for c_sgn in (1, -1):
                        c_lit = c_sgn * a_g
                        v00 = eval_local(s_lit, {u: 0, v: 0}) + 2 * eval_local(c_lit, {u: 0, v: 0})
                        du = eval_local(s_lit, {u: 1, v: 0}) + 2 * eval_local(c_lit, {u: 1, v: 0}) - v00
                        dv = eval_local(s_lit, {u: 0, v: 1}) + 2 * eval_local(c_lit, {u: 0, v: 1}) - v00
                        if abs(du) == 1 and abs(dv) == 1:
                            ul = u if du == 1 else -u
                            vl = v if dv == 1 else -v
                            if all(
                                eval_local(s_lit, {u: bu, v: bv}) + 2 * eval_local(c_lit, {u: bu, v: bv})
                                == eval_local(ul, {u: bu, v: bv}) + eval_local(vl, {u: bu, v: bv})
                                for bu in (0, 1)
                                for bv in (0, 1)
                            ):
                                opts.append((s_sgn, c_lit, [ul, vl]))
                                certified_adder_relations += 1
        if opts:
            adder_choices[idx] = opts
            for s_sgn, c_lit, ins in opts:
                for il in ins:
                    fa_by_cin.setdefault(il, []).append((s_sgn * idx, c_lit, ins))

    # 5. Automatically recover `w1[0..38]`, `w2[0..54]`, and `sf_all[0..64]` chains with zero hints
    word_cone: set[int] = {abs(l) for l in eff_word_lits}
    for idx in range(len(gates) - 1, 0, -1):
        if idx in word_cone:
            g = gates[idx]
            if g[0] in ("and", "xor"):
                word_cone.add(abs(g[1]))
                word_cone.add(abs(g[2]))
            elif g[0] == "ite":
                word_cone.update((abs(g[1]), abs(g[2]), abs(g[3])))

    c0_lit, p0_lit, s7_lit = in_by_bp[1], in_by_bp[34], in_by_bp[47]
    w1_starts = [
        (s_sgn * v, cl)
        for v, opts in adder_choices.items()
        if v in word_cone and (supp[v] & ~CP_MASK) == 0
        for s_sgn, cl, ins in opts
        if set(ins) == {c0_lit, p0_lit}
    ]
    if not w1_starts:
        raise ResourceExhausted("cutpoint_discovery_failed", "could not locate w1[0] half-adder")
    cur_s, cur_cout = w1_starts[0]
    w1_chain = [cur_s]
    while len(w1_chain) < 39:
        nxt = [
            (sl, cl)
            for sl, cl, _ in fa_by_cin.get(cur_cout, [])
            if abs(sl) in word_cone and (supp[abs(sl)] & ~CP_MASK) == 0 and abs(sl) > abs(cur_s)
        ]
        if len(nxt) != 1:
            raise ResourceExhausted("cutpoint_discovery_failed", f"ambiguous/missing w1 bit {len(w1_chain)}")
        cur_s, cur_cout = nxt[0]
        w1_chain.append(cur_s)

    w2_starts = [
        (s_sgn * v, cl)
        for v, opts in adder_choices.items()
        if v in word_cone and (supp[v] & ~CPS_MASK) == 0
        for s_sgn, cl, ins in opts
        if set(ins) == {s7_lit, w1_chain[0]}
    ]
    if not w2_starts:
        raise ResourceExhausted("cutpoint_discovery_failed", "could not locate w2[7] half-adder")
    cur_s, cur_cout = w2_starts[0]
    w2_chain = [in_by_bp[40 + i] for i in range(7)] + [cur_s]
    while len(w2_chain) < 55:
        nxt = [
            (sl, cl)
            for sl, cl, _ in fa_by_cin.get(cur_cout, [])
            if abs(sl) in word_cone and (supp[abs(sl)] & ~CPS_MASK) == 0 and abs(sl) > abs(cur_s)
        ]
        if len(nxt) != 1:
            raise ResourceExhausted("cutpoint_discovery_failed", f"ambiguous/missing w2 bit {len(w2_chain)}")
        cur_s, cur_cout = nxt[0]
        w2_chain.append(cur_s)

    c_sf = sf_conds[0]
    g_sf = gates[abs(c_sf)]
    if g_sf[0] != "xor":
        raise ResourceExhausted("sum_fits_chain_failed", "sum_fits condition root is not an xor gate")
    la, lb = g_sf[1], g_sf[2]
    pair0 = (la, -lb) if c_sf > 0 else (la, lb)
    sf_top = None
    for l63, l64 in (pair0, (-pair0[0], -pair0[1]), (pair0[1], pair0[0]), (-pair0[1], -pair0[0])):
        for s63, cout63, _ in adder_choices.get(abs(l63), []):
            if s63 * abs(l63) != l63:
                continue
            for s64, _, ins64 in adder_choices.get(abs(l64), []):
                if s64 * abs(l64) != l64:
                    continue
                if cout63 in ins64:
                    sf_top = (l63, cout63, l64)
                    break
            if sf_top:
                break
        if sf_top:
            break
    if sf_top is None:
        raise ResourceExhausted("sum_fits_chain_failed", "could not link bit 63 and bit 64 of sum_fits")

    by_cout: dict[int, list[tuple[int, list[int]]]] = {}
    for v_idx, opts in adder_choices.items():
        for s_sgn, c_lit, ins in opts:
            by_cout.setdefault(c_lit, []).append((s_sgn * v_idx, ins))
    sf_rev = [sf_top[2], sf_top[0]]
    cur_ins = next(
        ins
        for s_sgn, c_lit, ins in adder_choices[abs(sf_top[0])]
        if s_sgn * abs(sf_top[0]) == sf_top[0] and c_lit == sf_top[1]
    )
    while len(sf_rev) < 62:
        found_prev = None
        for il in cur_ins:
            for prev_s, prev_ins in by_cout.get(il, []):
                found_prev = (prev_s, prev_ins)
                break
            if found_prev:
                break
        if found_prev is None:
            raise ResourceExhausted("sum_fits_chain_failed", f"broken carry chain at depth {len(sf_rev)}")
        sf_rev.append(found_prev[0])
        cur_ins = found_prev[1]
    sf_chain = list(eff_word_lits[:3]) + list(reversed(sf_rev))

    # 6. Reverse algebraic adder reduction + disjoint connected-support ROBDD residual check
    def reduce_and_verify_linear(
        stage_name: str,
        lhs_lits_weights: list[tuple[int, int]],
        target_lits_weights: list[tuple[int, int]],
        mod_bits: int,
        stop_vars: frozenset[int] = frozenset(),
    ) -> dict[str, Any] | None:
        nonlocal max_bdd_used
        mod = 1 << mod_bits
        const = 0
        coeffs: dict[int, int] = {}

        def add_lit(lit: int, k: int) -> None:
            nonlocal const
            k %= mod
            if k == 0:
                return
            if lit == TRUE_LIT:
                const = (const + k) % mod
            elif lit == FALSE_LIT:
                return
            elif lit > 0:
                nv = (coeffs.get(lit, 0) + k) % mod
                if nv == 0:
                    coeffs.pop(lit, None)
                else:
                    coeffs[lit] = nv
            else:
                const = (const + k) % mod
                add_lit(-lit, -k)

        for lit, wgt in lhs_lits_weights:
            add_lit(lit, wgt)
        for lit, wgt in target_lits_weights:
            add_lit(lit, -wgt)

        for v in range(len(gates) - 1, 1, -1):
            if v in stop_vars:
                continue
            k = coeffs.pop(v, 0)
            if k == 0:
                continue
            if v in adder_choices:
                best = next((o for o in adder_choices[v] if abs(o[1]) in coeffs), adder_choices[v][0])
                s_sgn, c_lit, ins = best
                if s_sgn == 1:
                    for il in ins:
                        add_lit(il, k)
                    add_lit(c_lit, -2 * k)
                else:
                    const = (const + k) % mod
                    for il in ins:
                        add_lit(il, -k)
                    add_lit(c_lit, 2 * k)
            else:
                coeffs[v] = k

        if not coeffs:
            if const % mod == 0:
                return None
            return _classify_discrepancy(
                gates, word_lits, cond_lits, 0, 0, 0, 0,
                stage=stage_name, max_sat_conflicts=max_sat_conflicts, check_alternatives=check_alternatives,
            )

        # Partition remaining terms into connected components over their leaf supports
        # (Stop vars act as independent symbolic leaves if any remained, though on valid graphs stop vars cancel to 0!)
        rem_vars = sorted(coeffs.keys())
        leaf_map: dict[int, set[int]] = {}
        for rv in rem_vars:
            if rv in stop_vars:
                leaf_map[rv] = {-rv}
            else:
                # Backward cone stopping at stop_vars
                stack_v = [rv]
                seen_v: set[int] = set()
                leaves: set[int] = set()
                while stack_v:
                    cur = stack_v.pop()
                    if cur in seen_v:
                        continue
                    seen_v.add(cur)
                    if cur in stop_vars:
                        leaves.add(-cur)
                    elif gates[cur][0] == "input":
                        leaves.add(gates[cur][1])
                    elif gates[cur][0] in ("and", "xor"):
                        stack_v.append(abs(gates[cur][1]))
                        stack_v.append(abs(gates[cur][2]))
                    elif gates[cur][0] == "ite":
                        stack_v.extend((abs(gates[cur][1]), abs(gates[cur][2]), abs(gates[cur][3])))
                leaf_map[rv] = leaves

        # Connected components among `rem_vars`
        unvisited = set(rem_vars)
        comp_const_sum = const % mod
        while unvisited:
            seed = min(unvisited)
            comp_gates: set[int] = {seed}
            comp_leaves: set[int] = set(leaf_map[seed])
            unvisited.remove(seed)
            changed = True
            while changed:
                changed = False
                for other in list(unvisited):
                    if leaf_map[other] & comp_leaves:
                        comp_gates.add(other)
                        comp_leaves |= leaf_map[other]
                        unvisited.remove(other)
                        changed = True
            if any(lf < 0 for lf in comp_leaves) or len(comp_leaves) > max_component_vars:
                raise ResourceExhausted(
                    "component_var_bound_exceeded",
                    f"stage {stage_name} residual component has {len(comp_leaves)} vars (limit {max_component_vars})",
                )
            sorted_bps = sorted(comp_leaves)
            k_vars = len(sorted_bps)
            bdd_r = BudgetedROBDD(k_vars, max_nodes=max_bdd_nodes)
            bp_r = {bp: idx_b for idx_b, bp in enumerate(sorted_bps)}
            ev_r = _eval_subdag_bdd(gates, bdd_r, bp_r, sorted(comp_gates))
            max_bdd_used = max(max_bdd_used, len(bdd_r.nodes))

            # Evaluate component value at all-zero assignment of `sorted_bps`
            env_zero = {in_by_bp[bp]: 0 for bp in sorted_bps}
            val0 = sum(coeffs[gv] * eval_local(gv, env_zero) for gv in comp_gates) % mod

            # Build multi-bit ripple addition in `bdd_r` to prove `sum(coeffs[gv] * gv) == val0 (mod 2^mod_bits)`
            acc_bits = [1 if ((val0 >> bi) & 1) else 0 for bi in range(mod_bits)]
            # Compare by subtracting val0: start sum_bits at (-val0 mod 2^mod_bits)
            neg_v0 = (-val0) % mod
            sum_bits = [1 if ((neg_v0 >> bi) & 1) else 0 for bi in range(mod_bits)]
            for gv in sorted(comp_gates):
                g_bdd = ev_r[gv]
                c_val = coeffs[gv] % mod
                carry_b = 0
                new_sum: list[int] = []
                for bi in range(mod_bits):
                    term_b = g_bdd if ((c_val >> bi) & 1) else 0
                    xy_b = bdd_r.bxor(sum_bits[bi], term_b)
                    new_sum.append(bdd_r.bxor(xy_b, carry_b))
                    carry_b = bdd_r.bor(bdd_r.band(xy_b, carry_b), bdd_r.band(sum_bits[bi], term_b))
                sum_bits = new_sum
                max_bdd_used = max(max_bdd_used, len(bdd_r.nodes))

            any_nonzero = 0
            for sb in sum_bits:
                any_nonzero = bdd_r.bor(any_nonzero, sb)
            if any_nonzero != 0:
                wit = bdd_r.extract_witness(any_nonzero) or {}
                bp_full = {bp: wit.get(bp_r[bp], False) for bp in sorted_bps}
                c0, p0, s0, m0 = unpack_whole_inputs(bp_full)
                return _classify_discrepancy(
                    gates, word_lits, cond_lits, c0, p0, s0, m0,
                    stage=stage_name, max_sat_conflicts=max_sat_conflicts, check_alternatives=check_alternatives,
                )
            comp_const_sum = (comp_const_sum + val0) % mod

        if comp_const_sum != 0:
            return _classify_discrepancy(
                gates, word_lits, cond_lits, 0, 0, 0, 0,
                stage=stage_name, max_sat_conflicts=max_sat_conflicts, check_alternatives=check_alternatives,
            )
        return None

    # Stage W1: signed39(w1) == 35 * signed33(c) + unsigned6(p) (mod 2^39)
    w1_lhs = [(w1_chain[i], 1 << i) for i in range(38)] + [(w1_chain[38], -(1 << 38))]
    w1_rhs = (
        [(in_by_bp[1 + i], 35 * (1 << i)) for i in range(32)]
        + [(in_by_bp[33], -35 * (1 << 32))]
        + [(in_by_bp[34 + i], 1 << i) for i in range(6)]
    )
    if err := reduce_and_verify_linear("stage_w1_39bit", w1_lhs, w1_rhs, 39):
        return err

    # Stage W2: signed55(w2) == 86400 * signed39(w1) + unsigned17(s) (mod 2^55), stopping at w1
    stop_w1 = frozenset(abs(l) for l in w1_chain)
    w2_lhs = [(w2_chain[i], 1 << i) for i in range(54)] + [(w2_chain[54], -(1 << 54))]
    w2_rhs = (
        [(w1_chain[i], 86400 * (1 << i)) for i in range(38)]
        + [(w1_chain[38], -86400 * (1 << 38))]
        + [(in_by_bp[40 + i], 1 << i) for i in range(17)]
    )
    if err := reduce_and_verify_linear("stage_w2_55bit", w2_lhs, w2_rhs, 55, stop_vars=stop_w1):
        return err

    # Stage W3: unsigned64(word) == 1000 * signed55(w2) + unsigned10(m) (mod 2^64), stopping at w2
    stop_w2 = frozenset(abs(l) for l in w2_chain)
    w3_lhs = [(eff_word_lits[i], 1 << i) for i in range(64)]
    w3_rhs = (
        [(w2_chain[i], 1000 * (1 << i)) for i in range(54)]
        + [(w2_chain[54], -1000 * (1 << 54))]
        + [(in_by_bp[57 + i], 1 << i) for i in range(10)]
    )
    if err := reduce_and_verify_linear("stage_word_64bit", w3_lhs, w3_rhs, 64, stop_vars=stop_w2):
        return err

    # Stage SF: signed65(sf_chain) == 3024000000*signed33(c) + 86400000*u6(p) + 1000*u17(s) + u10(m) (mod 2^65)
    sf_lhs = [(sf_chain[i], 1 << i) for i in range(64)] + [(sf_chain[64], -(1 << 64))]
    sf_rhs = (
        [(in_by_bp[1 + i], 3024000000 * (1 << i)) for i in range(32)]
        + [(in_by_bp[33], -3024000000 * (1 << 32))]
        + [(in_by_bp[34 + i], 86400000 * (1 << i)) for i in range(6)]
        + [(in_by_bp[40 + i], 1000 * (1 << i)) for i in range(17)]
        + [(in_by_bp[57 + i], 1 << i) for i in range(10)]
    )
    if err := reduce_and_verify_linear("stage_sum_fits_65bit", sf_lhs, sf_rhs, 65):
        return err

    return {
        "verdict": "verified_all_2_pow_64",
        "domainBits": 64,
        "partInputBits": 66,
        "dagStats": dag_stats,
        "certifiedLocalAdderRelations": certified_adder_relations,
        "maxRobddNodesUsed": max_bdd_used,
        "stagesVerified": [
            "c_bounds_robbd_2_pow_33",
            "p_bound_robbd_2_pow_6",
            "s_bound_robbd_2_pow_17",
            "m_bound_robbd_2_pow_10",
            "stage_w1_39bit",
            "stage_w2_55bit",
            "stage_word_64bit",
            "stage_sum_fits_65bit",
        ],
        "elapsedMs": round((time.monotonic() - t0) * 1000.0, 3),
    }


# ---------------------------------------------------------------------------
# 7. Mutation builders (with fresh metadata) & Q117 original reader refusal check
# ---------------------------------------------------------------------------


def build_missing_interior_bundle(
    base_bundle: dict[str, Any],
    x_lost: int = LOST_INTERIOR_X,
    *,
    mode: str = "forbid_condition",
) -> dict[str, Any]:
    """Mutate `base_bundle` to lose `x_lost` and refresh all SHA-256 digests/metadata."""
    c_l, p_l, s_l, m_l = witness_whole(x_lost)
    env_l = pack_whole_inputs(c_l, p_l, s_l, m_l)
    gates = [list(g) for g in base_bundle["gates"]]
    word_lits = list(base_bundle["wordLits"])
    cond_lits = list(base_bundle["condLits"])
    in_by_bp = {g[1]: idx for idx, g in enumerate(gates) if g[0] == "input"}

    det_lits = [in_by_bp[bp] if bit else -in_by_bp[bp] for bp, bit in sorted(env_l.items())]
    acc = det_lits[0]
    for dl in det_lits[1:]:
        gates.append(["and", acc, dl])
        acc = len(gates) - 1

    if mode == "forbid_condition":
        gates.append(["and", cond_lits[5], -acc])
        cond_lits[5] = len(gates) - 1
    elif mode == "remap_output_lsb":
        if word_lits[0] > 0:
            gates.append(["xor", word_lits[0], acc])
            word_lits[0] = len(gates) - 1
        else:
            gates.append(["xor", -word_lits[0], acc])
            word_lits[0] = -(len(gates) - 1)
    else:
        raise ValueError(f"unknown mutation mode {mode!r}")

    mutated = copy.deepcopy(base_bundle)
    mutated["gates"] = gates
    mutated["wordLits"] = word_lits
    mutated["condLits"] = cond_lits
    return refresh_bundle_digests(mutated)


def build_commuted_restored_bundle(base_bundle: dict[str, Any]) -> dict[str, Any]:
    """Build a valid transformed 5,744-gate graph (commuted `and`/`xor` + reversed `condLits`) with fresh digests."""
    new_gates = [["unused"]]
    for g in base_bundle["gates"][1:]:
        if g[0] in ("and", "xor"):
            new_gates.append([g[0], g[2], g[1]])
        else:
            new_gates.append(list(g))
    restored = copy.deepcopy(base_bundle)
    restored["gates"] = new_gates
    restored["condLits"] = list(reversed(base_bundle["condLits"]))
    return refresh_bundle_digests(restored)


def check_q117_original_reader_refusal() -> dict[str, Any]:
    """Run Q117's untouched `verify_certificate.py` on Whole's two-unit request shapes."""
    q117_script = Q117_DIR / "verify_certificate.py"
    require(
        sha256_file(q117_script)
        == PINNED_PRIOR_TRIAL_SHA256[
            "verification/experiments/lean-trial-certificate/verify_certificate.py"
        ],
        "Q117 verify_certificate.py SHA-256 changed",
    )
    spec = importlib.util.spec_from_file_location("_q117_reader", q117_script)
    require(spec is not None and spec.loader is not None, "failed to load Q117 reader")
    q117 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(q117)

    req_whole_actual = {
        "schema": "cycle-coverage-request/v1",
        "requestId": "whole-two-unit-size35",
        "rule": "Blaster::cycled",
        "domain": {
            "width": 64,
            "signed": True,
            "least": str(I64_MIN),
            "most": str(I64_MAX),
            "mandatoryAnchors": [str(I64_MIN), "-1", "0", "1", str(I64_MAX)],
        },
        "shape": {
            "size": WHOLE_SIZE,
            "offset": str(WHOLE_REQUESTED_OFFSET),
            "units": [
                {"size": 1000, "constant": 0, "words": []},
                {"size": 86400, "constant": 0, "words": []},
            ],
        },
    }
    req_two_units_size3 = copy.deepcopy(req_whole_actual)
    req_two_units_size3["requestId"] = "whole-two-unit-size3"
    req_two_units_size3["shape"]["size"] = 3

    out: dict[str, Any] = {}
    with tempfile.TemporaryDirectory(dir=scratch_base(), prefix="q117-refusal-") as td:
        td_path = Path(td)
        cert_stub = td_path / "cert.json"
        cert_stub.write_text(json.dumps({"schema": "cycle-coverage-certificate/v1"}))
        for key_name, req_obj, expected_substr in (
            ("actual_size35_two_units", req_whole_actual, "size == 3"),
            ("size3_two_units", req_two_units_size3, "exactly 1 unit"),
        ):
            try:
                q117.derive_from_request(req_obj)
            except q117.Rejection as exc:
                require(
                    exc.kind == "malformed_evidence" and expected_substr in exc.reason,
                    f"unexpected Q117 rejection on {key_name}: {exc.kind} / {exc.reason}",
                )
            else:
                raise RuntimeError(f"Q117 derive_from_request unexpectedly accepted {key_name}")

            req_path = td_path / f"{key_name}.request.json"
            req_path.write_text(json.dumps(req_obj))
            ver_res = q117.verify(req_path, cert_stub)
            require(
                ver_res["status"] == "rejected"
                and ver_res["rejectionKind"] == "malformed_evidence"
                and expected_substr in ver_res["reason"],
                f"unexpected Q117 verify() outcome on {key_name}: {ver_res}",
            )
            out[key_name] = {
                "refused": True,
                "verdict": ver_res["rejectionKind"],
                "stage": ver_res["firstFailedCheck"],
                "detail": ver_res["reason"],
            }
    return out


# ---------------------------------------------------------------------------
# 8. Lean 4.36.0 `foundational-v1` recipe builder, runner, and trust controls
# ---------------------------------------------------------------------------


def build_lean_recipe() -> dict[str, Any]:
    return {
        "schema": "lean-kernel-recipe/v1",
        "tool": "tool:lean-4.36.0",
        "policy": "foundational-v1",
        "id": RECIPE_ID,
        "algorithm": ALGORITHM_ID,
        "property": (
            "Universal 2^64 signed millisecond coverage, 2^66 soundness and uniqueness, "
            "part/fit/65-bit sum_fits arithmetic width justification, penultimate w2*1000 modular "
            "intermediate characterization on [I64_MIN, I64_MIN + 807], unguarded scaled-origin "
            "negative-timestamp loss, wrong unit order [86400, 1000], and caller bypasses for "
            "Whole.upToTwelve's two-unit Blaster::cycled representation"
        ),
        "parameters": {
            "callerTarget": "Whole#upToTwelve",
            "width": 64,
            "cycleSize": WHOLE_SIZE,
            "requestedOffset": WHOLE_REQUESTED_OFFSET,
            "effectiveOffset": 0,
            "units": [{"size": 1000, "constant": 0}, {"size": 86400, "constant": 0}],
            "partBitWidths": {
                "cycleBits": 33,
                "posBits": 6,
                "secBits": 17,
                "msBits": 10,
                "totalInputBits": 66,
            },
            "fitTruncationWidths": {"w1Bits": 39, "w2Bits": 55},
            "sumFitsWidth": 65,
        },
        "modules": [
            {
                "name": "WholeCoverage",
                "source": "verification/experiments/whole-coverage/WholeCoverage.lean",
                "sha256": sha256_file(WHOLE_LEAN_PATH),
                "imports": [],
                "open": ["WholeCoverage"],
            }
        ],
        "declarations": [
            {"name": name, "module": "WholeCoverage", "type": prop}
            for name, prop in REGISTERED_THEOREMS
        ],
        "control": {
            "module": "WholeCoverage",
            "proposition": (
                "WholeCoverage.WholeConditionsHold "
                "(BitVec.ofInt 33 (-3050056891)) (BitVec.ofNat 6 17) "
                "(BitVec.ofNat 17 60424) (BitVec.ofNat 10 191) = true"
            ),
        },
    }


def run_lean_kernel_measured(recipe_path: Path = RECIPE_PATH) -> dict[str, Any]:
    """Run `lean_kernel.check` in a measured subprocess under `choom -n 500`."""
    scratch = scratch_base()
    with tempfile.TemporaryDirectory(dir=scratch, prefix="lean-check-") as td:
        dest = Path(td) / "attempt"
        rec_out = Path(td) / "record.json"
        code = (
            "import json, pathlib, sys\n"
            f"sys.path.insert(0, {str(ROOT / 'lib/python')!r})\n"
            "import lean_kernel\n"
            f"recipe = lean_kernel.load(pathlib.Path({str(recipe_path)!r}))\n"
            f"rec = lean_kernel.check(recipe, pathlib.Path({str(dest)!r}))\n"
            f"pathlib.Path({str(rec_out)!r}).write_text(json.dumps(rec))\n"
        )
        env = dict(os.environ)
        env["TMPDIR"] = str(scratch)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        meas = run_measured([sys.executable, "-B", "-c", code], cwd=ROOT, env=env, timeout=300)
        require(meas["exit"] == 0, f"lean_kernel.check subprocess failed: {meas['stderr']}")
        rec = json.loads(rec_out.read_text())
    require(
        rec["run"] == "completed"
        and rec["firstBlocker"] is None
        and rec["control"]["status"] == "false proposition rejected",
        f"Lean kernel check did not qualify: {rec.get('firstBlocker')} / {rec.get('control')}",
    )
    for row in rec["declarations"]:
        require(row["status"] == "checked", f"declaration not checked: {row}")
        deps = set((row["dependencies"] or {}).values())
        require(deps <= {"foundational"}, f"non-foundational axiom dependency in {row}")
    return {
        "wallSeconds": meas["wallSeconds"],
        "peakKiB": meas["peakKiB"],
        "modelId": rec["modelId"],
        "registrationSha256": rec["registrationSha256"],
        "tool": rec["inputs"]["tool"],
        "checkedCount": len(rec["declarations"]),
        "controlStatus": rec["control"]["status"],
        "declarations": [
            {"name": r["name"], "status": r["status"], "axioms": sorted((r["dependencies"] or {}).keys())}
            for r in rec["declarations"]
        ],
    }


def run_lean_trust_negative_controls() -> dict[str, Any]:
    """Verify `lean_kernel.check` rejects a `sorry` proof hole and a stale source SHA-256."""
    scratch = scratch_base()
    recipe = json.loads(RECIPE_PATH.read_text())
    out: dict[str, Any] = {}

    # 1. Stale SHA-256 control
    with tempfile.TemporaryDirectory(dir=scratch, prefix="lean-stale-sha-") as td:
        bad_recipe = copy.deepcopy(recipe)
        bad_recipe["modules"][0]["sha256"] = "0" * 64
        rec = kernel.check(bad_recipe, Path(td) / "dest", root=ROOT)
        require(
            rec["run"] == "missing inputs" and "WholeCoverage.lean" in (rec["firstBlocker"] or ""),
            f"expected stale SHA rejection, got {rec}",
        )
        out["staleModuleSha256Rejected"] = {
            "run": rec["run"],
            "firstBlocker": rec["firstBlocker"],
        }

    # 2. `sorry` proof-hole control under fresh module SHA-256
    with tempfile.TemporaryDirectory(dir=scratch, prefix="lean-sorry-ctrl-") as td:
        fake_root = Path(td) / "root"
        mod_rel = Path("verification/experiments/whole-coverage/SorryControl.lean")
        (fake_root / mod_rel).parent.mkdir(parents=True, exist_ok=True)
        sorry_src = (
            "namespace SorryControl\n"
            "theorem bogus_claim : (1 : Nat) = 2 := sorry\n"
            "def falseFlag : Bool := false\n"
            "end SorryControl\n"
        ).encode("utf-8")
        (fake_root / mod_rel).write_bytes(sorry_src)
        sorry_recipe = {
            "schema": "lean-kernel-recipe/v1",
            "tool": "tool:lean-4.36.0",
            "policy": "foundational-v1",
            "id": "jvmcontract-whole-sorry-control/v1",
            "algorithm": ALGORITHM_ID,
            "property": "Negative trust control verifying sorryAx is rejected",
            "parameters": {},
            "modules": [
                {
                    "name": "SorryControl",
                    "source": str(mod_rel),
                    "sha256": sha256_bytes(sorry_src),
                    "imports": [],
                    "open": ["SorryControl"],
                }
            ],
            "declarations": [
                {"name": "SorryControl.bogus_claim", "module": "SorryControl", "type": "(1 : Nat) = 2"}
            ],
            "control": {"module": "SorryControl", "proposition": "SorryControl.falseFlag = true"},
        }
        rec2 = kernel.check(sorry_recipe, Path(td) / "dest", root=fake_root)
        decl = rec2["declarations"][0]
        require(
            decl["status"] == "additional dependency"
            and (decl["dependencies"] or {}).get("sorryAx") == "proof hole",
            f"expected sorryAx proof hole rejection, got {rec2}",
        )
        out["sorryProofHoleRejected"] = {
            "declarationStatus": decl["status"],
            "dependencies": decl["dependencies"],
        }

    return out


# ---------------------------------------------------------------------------
# 9. Optional 4 GiB-scoped lightweight `dev` Rust probe (`--run-scoped-rust-probe`)
# ---------------------------------------------------------------------------


def systemd_4g_scope_available() -> tuple[bool, str]:
    if shutil.which("systemd-run") is None:
        return False, "systemd-run not installed"
    probe = subprocess.run(
        [
            "systemd-run",
            "--user",
            "--scope",
            "-q",
            "-p",
            "MemoryMax=4G",
            "-p",
            "MemorySwapMax=0",
            "true",
        ],
        capture_output=True,
        text=True,
        timeout=15,
    )
    if probe.returncode == 0:
        return True, "available"
    return False, (probe.stderr or probe.stdout).strip() or f"exit {probe.returncode}"


EXPECTED_RUST_CYCLED_TRACE: list[dict[str, Any]] = [
    {
        "width": 64,
        "size": WHOLE_SIZE,
        "offset": WHOLE_REQUESTED_OFFSET,
        "unit_sizes": [1000, 86400],
        "unit_constants": [0, 0],
        "unit_word_counts": [0, 0],
        "least": str(I64_MIN),
        "most": str(I64_MAX),
        "first": "0",
        "last": "6100113781",
        "origin": "-9223372036915200000",
        "terms": 4,
        "first_last_fits": True,
        "origin_fits": False,
        "terms_fits": True,
        "branch": "fallback_zero_origin",
    },
    {
        "width": 64,
        "size": WHOLE_SIZE,
        "offset": 0,
        "unit_sizes": [1000, 86400],
        "unit_constants": [0, 0],
        "unit_word_counts": [0, 0],
        "least": str(I64_MIN),
        "most": str(I64_MAX),
        "first": str(WHOLE_FIRST_BOUND),
        "last": str(WHOLE_LAST_BOUND),
        "origin": "0",
        "terms": 4,
        "first_last_fits": True,
        "origin_fits": True,
        "terms_fits": True,
        "branch": "ordinary_direct",
    },
]


def stage_scratch_lib_crate(lib_copy: Path, root: Path = ROOT) -> None:
    """Stage `lib/` compile inputs (`src`, `models`, `solvers`, `.config`, `Cargo.toml/lock`) into scratch."""
    for subdir in ("src", "models", "solvers", ".config"):
        src_dir = root / "lib" / subdir
        if src_dir.is_dir():
            shutil.copytree(src_dir, lib_copy / subdir)
    shutil.copy2(root / "lib/Cargo.toml", lib_copy / "Cargo.toml")
    shutil.copy2(root / "lib/Cargo.lock", lib_copy / "Cargo.lock")
    require(
        (lib_copy / "models/observer.zip").is_file(),
        "staged scratch crate is missing models/observer.zip",
    )
    require(
        (lib_copy / "solvers/bitwuzla/build.json").is_file(),
        "staged scratch crate is missing solvers/bitwuzla/build.json",
    )


def validate_live_probe_outputs(
    cls_sha: str,
    rust_dag: dict[str, Any],
    saved_bundle: dict[str, Any],
    caller_all: dict[str, Any],
    caller_sing: dict[str, Any],
) -> None:
    """Strictly validate live `Whole.class` digest, 5,744-gate export, and caller traces/verdicts."""
    require(
        cls_sha == Q118_WHOLE_CLASS_SHA256,
        f"Whole.class SHA-256 {cls_sha} != pinned Q118 {Q118_WHOLE_CLASS_SHA256}",
    )
    require(
        rust_dag.get("gates") == saved_bundle["gates"]
        and rust_dag.get("wordLits") == saved_bundle["wordLits"]
        and rust_dag.get("condLits") == saved_bundle["condLits"]
        and rust_dag.get("defsCount") == 5744
        and rust_dag.get("totalInputBits") == 66
        and rust_dag.get("partFreshBits") == [33, 6, 17, 10]
        and rust_dag.get("sumConstant") == "0"
        and rust_dag.get("sumTerms") == ["3024000000", "86400000", "1000", "1"]
        and rust_dag.get("sumFitsStatically") is False
        and rust_dag.get("hasRoomWithoutTranscript") is True
        and rust_dag.get("hasRoomWithTranscript") is False
        and rust_dag.get("cycledTrace") == EXPECTED_RUST_CYCLED_TRACE,
        "Rust export-dag output or trace differed from saved whole_cycled_graph.json",
    )
    require(
        caller_all.get("target") == "Whole#upToTwelve"
        and caller_all.get("assume") == "true"
        and caller_all.get("assert") == "result"
        and caller_all.get("verdict") == "verified"
        and caller_all.get("problem") is None
        and caller_all.get("refused") is None
        and caller_all.get("vacuous") is None
        and isinstance(caller_all.get("native"), dict)
        and caller_all["native"].get("cycles", []) == [WHOLE_CYCLE_PRODUCT]
        and caller_all.get("cycledTrace") == EXPECTED_RUST_CYCLED_TRACE,
        f"live Whole#upToTwelve (assume=true) caller output/trace mismatch: {caller_all}",
    )
    require(
        caller_sing.get("target") == "Whole#upToTwelve"
        and caller_sing.get("assume") == "millis == -1"
        and caller_sing.get("assert") == "result"
        and caller_sing.get("verdict") == "verified"
        and caller_sing.get("problem") is None
        and caller_sing.get("refused") is None
        and caller_sing.get("vacuous") is None
        and isinstance(caller_sing.get("native"), dict)
        and caller_sing["native"].get("cycles", []) == []
        and caller_sing.get("cycledTrace") == [],
        f"live Whole#upToTwelve singleton-guard bypass output/trace mismatch: {caller_sing}",
    )


def run_scoped_dev_rust_probe() -> dict[str, Any]:
    """Run disposable `dev`-profile `whole_probe.rs` strictly inside a 4 GiB systemd user scope.

    Never runs `--profile test-fast` and never runs unscoped.
    """
    ok_scope, detail = systemd_4g_scope_available()
    exact_cmd = (
        "systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 "
        "choom -n 500 -- timeout 300 python3 verification/experiments/whole-coverage/check_whole_coverage.py "
        "--run-scoped-rust-probe"
    )
    if not ok_scope:
        return {
            "executed": False,
            "status": "skipped_no_4g_systemd_scope",
            "reason": detail,
            "prescribedCommand": exact_cmd,
        }

    javac_path = find_javac()
    require(javac_path is not None, "javac required for live Whole.upToTwelve caller probe")
    cargo_path = shutil.which("cargo")
    require(cargo_path is not None, "cargo required for live Rust probe")

    scratch = scratch_base()
    with tempfile.TemporaryDirectory(dir=scratch, prefix="whole-dev-probe-") as td:
        work = Path(td)
        lib_copy = work / "lib"
        stage_scratch_lib_crate(lib_copy, ROOT)

        # Mount `whole_probe.rs` and tiny trace hook in scratch copy ONLY
        shutil.copy2(PROBE_RS_PATH, lib_copy / "src/bmc/bits/whole_probe.rs")
        bits_rs = lib_copy / "src/bmc/bits.rs"
        bits_rs.write_text(bits_rs.read_text() + "\npub mod whole_probe;\n")
        lib_rs = lib_copy / "src/lib.rs"
        lib_rs.write_text(
            lib_rs.read_text()
            + "\npub fn whole_probe_main() { crate::bmc::bits::whole_probe::main_cli(); }\n"
        )
        (lib_copy / "src/bin").mkdir(exist_ok=True)
        (lib_copy / "src/bin/whole_probe.rs").write_text(
            "fn main() { jvmcontract::whole_probe_main(); }\n"
        )

        # Instrument `Blaster::cycled` in the scratch copy to record `CycledCallTrace`
        cyc_path = lib_copy / "src/bmc/bits/cycles.rs"
        cyc_txt = cyc_path.read_text()
        needle = "        if !within((first, last), all(width)) || !within((origin, origin), all(width)) || terms > super::super::sums::TERMS {"
        hook = (
            "        let _fl_ok = within((first, last), all(width));\n"
            "        let _or_ok = within((origin, origin), all(width));\n"
            "        let _tm_ok = terms <= super::super::sums::TERMS;\n"
            "        super::whole_probe::record_cycled_trace(super::whole_probe::CycledCallTrace {\n"
            "            width,\n"
            "            size: shape.size,\n"
            "            offset: shape.offset,\n"
            "            unit_sizes: shape.units.iter().map(|u| u.size).collect(),\n"
            "            unit_constants: shape.units.iter().map(|u| u.constant).collect(),\n"
            "            unit_word_counts: shape.units.iter().map(|u| u.words.len()).collect(),\n"
            "            least,\n"
            "            most,\n"
            "            first,\n"
            "            last,\n"
            "            origin,\n"
            "            terms,\n"
            "            first_last_fits: _fl_ok,\n"
            "            origin_fits: _or_ok,\n"
            "            terms_fits: _tm_ok,\n"
            "            branch: if !_fl_ok || !_or_ok || !_tm_ok { \"fallback_zero_origin\" } else { \"ordinary_direct\" },\n"
            "        });\n"
        )
        require(needle in cyc_txt, "failed to locate Blaster::cycled guard line in scratch copy")
        cyc_path.write_text(cyc_txt.replace(needle, hook + needle, 1))

        classes_dir = work / "classes"
        classes_dir.mkdir()
        subprocess.run(
            [
                str(javac_path),
                "-proc:none",
                "-parameters",
                "-g",
                "-d",
                str(classes_dir),
                str(ROOT / "lib/tests/fixtures/arithmetic/Whole.java"),
            ],
            check=True,
            capture_output=True,
            text=True,
            timeout=60,
        )
        cls_sha = sha256_file(classes_dir / "Whole.class")

        target_dir = scratch / "cargo-dev-target"
        env = dict(os.environ)
        env["CARGO_TARGET_DIR"] = str(target_dir)
        env["CARGO_PROFILE_DEV_DEBUG"] = "0"
        env["CARGO_BUILD_JOBS"] = "2"
        env["TMPDIR"] = str(scratch)

        scope_prefix = [
            "systemd-run",
            "--user",
            "--scope",
            "-q",
            "-p",
            "MemoryMax=4G",
            "-p",
            "MemorySwapMax=0",
        ]
        build_meas = run_measured(
            [*scope_prefix, cargo_path, "build", "--offline", "--locked", "--bin", "whole_probe"],
            cwd=lib_copy,
            env=env,
            timeout=300,
        )
        require(build_meas["exit"] == 0, f"scoped dev build failed: {build_meas['stderr']}")
        bin_path = target_dir / "debug/whole_probe"

        dag_out = work / "rust_dag.json"
        tr_file = work / "transcript.cnf"
        dag_meas = run_measured(
            [
                *scope_prefix,
                str(bin_path),
                "export-dag",
                "--transcript-file",
                str(tr_file),
                "--out-json",
                str(dag_out),
            ],
            cwd=work,
            env=env,
            timeout=120,
        )
        require(dag_meas["exit"] == 0, f"export-dag failed: {dag_meas['stderr']}")
        rust_dag = json.loads(dag_out.read_text())

        saved_bundle = json.loads(GRAPH_PATH.read_text())

        caller_all_out = work / "caller_all.json"
        caller_meas = run_measured(
            [
                *scope_prefix,
                str(bin_path),
                "caller",
                "--classes",
                str(classes_dir),
                "--target",
                "Whole#upToTwelve",
                "--assume",
                "true",
                "--assert",
                "result",
                "--work",
                str(work / "w_all"),
                "--out-json",
                str(caller_all_out),
            ],
            cwd=work,
            env=env,
            timeout=120,
        )
        require(caller_meas["exit"] == 0, f"caller Whole#upToTwelve failed: {caller_meas['stderr']}")
        caller_all = json.loads(caller_all_out.read_text())

        caller_sing_out = work / "caller_singleton.json"
        sing_meas = run_measured(
            [
                *scope_prefix,
                str(bin_path),
                "caller",
                "--classes",
                str(classes_dir),
                "--target",
                "Whole#upToTwelve",
                "--assume",
                "millis == -1",
                "--assert",
                "result",
                "--work",
                str(work / "w_sing"),
                "--out-json",
                str(caller_sing_out),
            ],
            cwd=work,
            env=env,
            timeout=120,
        )
        require(sing_meas["exit"] == 0, f"singleton caller check failed: {sing_meas['stderr']}")
        caller_sing = json.loads(caller_sing_out.read_text())
        validate_live_probe_outputs(cls_sha, rust_dag, saved_bundle, caller_all, caller_sing)

        return {
            "executed": True,
            "status": "verified_live_4g_scoped_dev_probe",
            "wholeClassSha256": cls_sha,
            "matchesQ118WholeClassSha256": cls_sha == Q118_WHOLE_CLASS_SHA256,
            "buildCosts": {"wallSeconds": build_meas["wallSeconds"], "peakKiB": build_meas["peakKiB"]},
            "exportDagCosts": {"wallSeconds": dag_meas["wallSeconds"], "peakKiB": dag_meas["peakKiB"]},
            "callerCosts": {"wallSeconds": caller_meas["wallSeconds"], "peakKiB": caller_meas["peakKiB"]},
            "exact5744GateMatchWithSavedBundle": True,
            "hasRoomWithoutTranscript": rust_dag["hasRoomWithoutTranscript"],
            "hasRoomWithTranscript": rust_dag["hasRoomWithTranscript"],
            "liveCallerVerdict": caller_all["verdict"],
            "liveCallerCycles": caller_all["native"].get("cycles", []),
            "liveCallerTrace": caller_all["cycledTrace"],
            "singletonCallerVerdict": caller_sing["verdict"],
            "singletonCallerCycles": caller_sing["native"].get("cycles", []),
            "singletonGuardBypassEmptyTrace": len(caller_sing["cycledTrace"]) == 0,
        }


# ---------------------------------------------------------------------------
# 10. Single-point inspector (`--point <INT64>`) for independent withheld timestamp check
# ---------------------------------------------------------------------------


def inspect_timestamp_point(x: int, bundle: dict[str, Any] | None = None) -> dict[str, Any]:
    """Evaluate any signed 64-bit millisecond `x` across math reference, 5,744-gate DAG, and 2^66 CNF."""
    require(I64_MIN <= x <= I64_MAX, f"timestamp {x} is outside signed 64-bit range [{I64_MIN}, {I64_MAX}]")
    if bundle is None:
        bundle = json.loads(GRAPH_PATH.read_text())
    gates = normalize_gates(bundle["gates"])
    word_lits = bundle["wordLits"]
    cond_lits = bundle["condLits"]

    c, p, s, m = witness_whole(x)
    stages = evaluate_math_stages(c, p, s, m)
    adm, rec_word, cond_vec = eval_dag_strict_concrete(
        gates, word_lits, cond_lits, pack_whole_inputs(c, p, s, m)
    )
    alt = search_encodings_for_timestamp(
        gates, word_lits, cond_lits, x, forbid_tuple=(c, p, s, m), max_conflicts=50_000
    )
    require(
        stages["allConditionsHold"] and stages["word64"] == x and adm and rec_word == x and alt["status"] == "unsat",
        f"point check failed at {x}",
    )
    return {
        "x": x,
        "witness": {"c": c, "p": p, "s": s, "m": m},
        "mathStages": stages,
        "dagEvaluation": {
            "admitted": adm,
            "reconstructed64": rec_word,
            "conditionValues": cond_vec,
        },
        "uniquenessAcrossAll2Pow66Tuples": {
            "unique": alt["status"] == "unsat",
            "alternativeSearchStatus": alt["status"],
            "satConflicts": alt["conflicts"],
        },
    }


# ---------------------------------------------------------------------------
# 11. `unittest` verification suite (fast, self-contained, zero network)
# ---------------------------------------------------------------------------


class WholeCoverageChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        require(GRAPH_PATH.is_file(), f"missing {GRAPH_PATH}; run with --generate first")
        require(RECIPE_PATH.is_file(), f"missing {RECIPE_PATH}; run with --generate first")
        cls.bundle = json.loads(GRAPH_PATH.read_text())
        cls.gates = normalize_gates(cls.bundle["gates"])
        cls.word_lits = cls.bundle["wordLits"]
        cls.cond_lits = cls.bundle["condLits"]

    def test_01_source_and_prior_trial_pins_and_dirty_copy_control(self) -> None:
        pins = verify_source_and_caller_pins()
        self.assertTrue(pins["allPinnedSourcesIdenticalToQ118"])
        if pins["liveJavacCompilation"]["available"]:
            self.assertEqual(
                pins["liveJavacCompilation"]["compiledWholeClassSha256"],
                Q118_WHOLE_CLASS_SHA256,
            )

        # Negative control: dirty local copy of Whole.java must be rejected
        with tempfile.TemporaryDirectory(dir=scratch_base(), prefix="dirty-whole-pin-") as td:
            fake_root = Path(td)
            for rel in [*PINNED_SOURCE_SHA256, *PINNED_PRIOR_TRIAL_SHA256, "lib/src/bmc/quotients.rs", "lib/Cargo.toml", "lib/Cargo.lock"]:
                dst = fake_root / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(ROOT / rel, dst)
            wj = fake_root / "lib/tests/fixtures/arithmetic/Whole.java"
            wj.write_text(wj.read_text() + "\n// dirty\n")
            with self.assertRaises(RuntimeError):
                verify_source_and_caller_pins(fake_root, git_repo=ROOT)

    def test_02_blaster_mirror_byte_for_byte_on_q114_rust_export_and_whole_dag(self) -> None:
        q114_parsed = parse_q114_exported_bridge(Q114_DIR / "ExportedBridge.lean")
        bm_q114 = BlasterMirror()
        res_q114 = bm_q114.cycled(64, [(2, 0)], 3, 0, I64_MIN, I64_MAX)
        self.assertEqual(len(bm_q114.defs), 803)
        self.assertEqual(bm_q114.defs, q114_parsed["offset0"]["gates"])
        self.assertEqual(res_q114["wordLits"], q114_parsed["offset0"]["wordLits"])
        self.assertEqual(res_q114["condLits"], q114_parsed["offset0"]["condLits"])

        fresh_whole = build_whole_graph_bundle()
        self.assertEqual(fresh_whole["defsCount"], 5744)
        self.assertEqual(fresh_whole["totalInputBits"], 66)
        self.assertEqual(fresh_whole["partFreshBits"], [33, 6, 17, 10])
        self.assertEqual(fresh_whole["sumFitsWidth"], 65)
        self.assertEqual(len(fresh_whole["condLits"]), 6)
        self.assertEqual(fresh_whole["bundleSha256"], self.bundle["bundleSha256"])

    def test_03_compositional_2_pow_66_whole_graph_verification(self) -> None:
        res = verify_whole_graph_compositional(self.bundle)
        self.assertEqual(res["verdict"], "verified_all_2_pow_64")
        self.assertEqual(len(res["stagesVerified"]), 8)
        self.assertLess(res["maxRobddNodesUsed"], 15000)

    def test_04_boundary_neighbor_intermediate_wrap_and_q118_points(self) -> None:
        for label, x_val, expected_tuple in REQUIRED_BOUNDARY_AND_Q118_POINTS:
            with self.subTest(point=label, x=x_val):
                rep = inspect_timestamp_point(x_val, self.bundle)
                got_tuple = (
                    rep["witness"]["c"],
                    rep["witness"]["p"],
                    rep["witness"]["s"],
                    rep["witness"]["m"],
                )
                self.assertEqual(got_tuple, expected_tuple)
                self.assertTrue(rep["dagEvaluation"]["admitted"])
                self.assertEqual(rep["dagEvaluation"]["reconstructed64"], x_val)
                self.assertTrue(rep["uniquenessAcrossAll2Pow66Tuples"]["unique"])
                if x_val <= I64_MIN + 807:
                    self.assertTrue(rep["mathStages"]["mul3PenultimateWraps"])
                    self.assertEqual(rep["mathStages"]["mul3Exact"], I64_MIN - 192)
                    self.assertEqual(rep["mathStages"]["mul3_64"], I64_MAX - 191)
                else:
                    self.assertFalse(rep["mathStages"]["mul3PenultimateWraps"])

        # Explicit wrapping edge tuples rejected by 65-bit sum_fits
        for bad_c, bad_p, bad_s, bad_m, wrapped_w in (
            (-3050056891, 17, 60424, 191, I64_MAX),
            (-3050056891, 17, 60424, 0, I64_MAX - 191),
            (3050056890, 17, 25975, 808, I64_MIN),
        ):
            adm, rec_w, c_vec = eval_dag_strict_concrete(
                self.gates, self.word_lits, self.cond_lits, pack_whole_inputs(bad_c, bad_p, bad_s, bad_m)
            )
            self.assertFalse(adm)
            self.assertTrue(all(c_vec[:5]))
            self.assertFalse(c_vec[5])  # rejected specifically by 65-bit sum_fits!
            self.assertEqual(rec_w, wrapped_w)

    def test_05_q117_original_reader_refuses_whole_requests(self) -> None:
        refusals = check_q117_original_reader_refusal()
        self.assertTrue(refusals["actual_size35_two_units"]["refused"])
        self.assertTrue(refusals["size3_two_units"]["refused"])

    def test_06_missing_interior_input_fresh_metadata_and_2_pow_66_alternative_refutation(self) -> None:
        # Ensure LOST_INTERIOR_X is strictly away from all 30 boundary/Q118 points
        boundary_xs = {pt[1] for pt in REQUIRED_BOUNDARY_AND_Q118_POINTS}
        self.assertNotIn(LOST_INTERIOR_X, boundary_xs)
        self.assertTrue(all(abs(LOST_INTERIOR_X - bx) > 1_000_000_000 for bx in boundary_xs))

        for mode in ("forbid_condition", "remap_output_lsb"):
            with self.subTest(mode=mode):
                mut_bundle = build_missing_interior_bundle(self.bundle, LOST_INTERIOR_X, mode=mode)
                self.assertNotEqual(mut_bundle["graphSha256"], self.bundle["graphSha256"])
                self.assertNotEqual(mut_bundle["bundleSha256"], self.bundle["bundleSha256"])

                # Other inputs (all 30 boundary/Q118 points + neighboring interior points) still admitted!
                mut_gates = normalize_gates(mut_bundle["gates"])
                for _, bx, _ in REQUIRED_BOUNDARY_AND_Q118_POINTS:
                    bc, bp, bs, bm = witness_whole(bx)
                    adm, rec, _ = eval_dag_strict_concrete(
                        mut_gates, mut_bundle["wordLits"], mut_bundle["condLits"], pack_whole_inputs(bc, bp, bs, bm)
                    )
                    self.assertTrue(adm)
                    self.assertEqual(rec, bx)
                for neighbor in (LOST_INTERIOR_X - 1, LOST_INTERIOR_X + 1, 424242424242):
                    nc, np, ns, nm = witness_whole(neighbor)
                    adm, rec, _ = eval_dag_strict_concrete(
                        mut_gates, mut_bundle["wordLits"], mut_bundle["condLits"], pack_whole_inputs(nc, np, ns, nm)
                    )
                    self.assertTrue(adm)
                    self.assertEqual(rec, neighbor)

                # Full compositional check + 2^66 alternative refutation -> confirmed_lost_input
                res_conf = verify_whole_graph_compositional(mut_bundle, check_alternatives=True)
                self.assertEqual(res_conf["verdict"], "confirmed_lost_input")
                self.assertEqual(res_conf["lostTimestamp"], LOST_INTERIOR_X)
                self.assertEqual(res_conf["alternativeEncodingsAdmitted"], 0)

                # Without alternative-encoding search -> unconfirmed_loss
                res_unconf = verify_whole_graph_compositional(mut_bundle, check_alternatives=False)
                self.assertEqual(res_unconf["verdict"], "unconfirmed_loss")
                self.assertEqual(res_unconf["lostTimestamp"], LOST_INTERIOR_X)
                self.assertFalse(res_unconf["alternativesChecked"])

    def test_07_wrong_unit_order_and_stale_attribution_controls(self) -> None:
        # 1. Wrong unit order [86400, 1000]: identical cycle product 3,024,000,000 and fresh digests!
        wrong_order_bundle = build_whole_graph_bundle(units=[(86400, 0), (1000, 0)])
        self.assertEqual(
            wrong_order_bundle["attribution"]["requestedShape"]["cycleProduct"],
            WHOLE_CYCLE_PRODUCT,
        )
        res_wo = verify_whole_graph_compositional(wrong_order_bundle)
        self.assertEqual(res_wo["verdict"], "refused_wrong_unit_order")

        # 2. Stale source attribution (fresh bundle digest, altered Whole.java SHA-256)
        stale_src = copy.deepcopy(self.bundle)
        stale_src["attribution"]["sourceSha256"]["lib/tests/fixtures/arithmetic/Whole.java"] = "f" * 64
        stale_src = refresh_bundle_digests(stale_src)
        res_ss = verify_whole_graph_compositional(stale_src)
        self.assertEqual(res_ss["verdict"], "refused_stale_attribution")

        # 3. Stale shape attribution (fresh bundle digest, wrong requested offset 0 instead of -106751991168)
        stale_off = copy.deepcopy(self.bundle)
        stale_off["attribution"]["requestedShape"]["offset"] = 0
        stale_off = refresh_bundle_digests(stale_off)
        res_so = verify_whole_graph_compositional(stale_off)
        self.assertEqual(res_so["verdict"], "refused_stale_attribution")

        # 4. Stale effectiveShape (fresh bundle digest, attribution.effectiveShape.effectiveOffset = 42)
        stale_eff = copy.deepcopy(self.bundle)
        stale_eff["attribution"]["effectiveShape"]["effectiveOffset"] = 42
        stale_eff = refresh_bundle_digests(stale_eff)
        self.assertEqual(
            verify_whole_graph_compositional(stale_eff)["verdict"],
            "refused_stale_attribution",
        )

        # 5. Stale top-level stage width / summary / frames (fresh bundle digests)
        stale_sfw = copy.deepcopy(self.bundle)
        stale_sfw["sumFitsWidth"] = 64
        stale_sfw = refresh_bundle_digests(stale_sfw)
        self.assertEqual(
            verify_whole_graph_compositional(stale_sfw)["verdict"],
            "refused_stale_attribution",
        )

        stale_pfb = copy.deepcopy(self.bundle)
        stale_pfb["partFreshBits"] = [33, 6, 10, 17]
        stale_pfb = refresh_bundle_digests(stale_pfb)
        self.assertEqual(
            verify_whole_graph_compositional(stale_pfb)["verdict"],
            "refused_stale_attribution",
        )

        stale_frm = copy.deepcopy(self.bundle)
        stale_frm["frames"][1]["offset"] = 1
        stale_frm = refresh_bundle_digests(stale_frm)
        self.assertEqual(
            verify_whole_graph_compositional(stale_frm)["verdict"],
            "refused_stale_attribution",
        )

    def test_08_failed_bound_and_exhausted_resource_inconclusive_controls(self) -> None:
        # 1. Tight ROBDD node budget -> inconclusive
        res_bdd = verify_whole_graph_compositional(self.bundle, max_bdd_nodes=16)
        self.assertEqual(res_bdd["verdict"], "inconclusive")
        self.assertEqual(res_bdd["subkind"], "bdd_node_budget_exhausted")

        # 2. Tight residual component variable bound -> inconclusive
        res_comp = verify_whole_graph_compositional(self.bundle, max_component_vars=8)
        self.assertEqual(res_comp["verdict"], "inconclusive")
        self.assertEqual(res_comp["subkind"], "component_var_bound_exceeded")

        # 3. Tight SAT conflict budget during alternative-encoding search -> inconclusive
        mut_bundle = build_missing_interior_bundle(self.bundle, LOST_INTERIOR_X)
        res_sat = verify_whole_graph_compositional(mut_bundle, max_sat_conflicts=5)
        self.assertEqual(res_sat["verdict"], "inconclusive")
        self.assertEqual(res_sat["subkind"], "sat_conflict_budget_exhausted")

    def test_09_malformed_dags_and_restored_graph_fresh_identity_controls(self) -> None:
        # 1. Omitting 1 of 6 conditions (5-of-6 redundant lower bound `-116` dropped) with fresh digests
        omitted_cond = copy.deepcopy(self.bundle)
        omitted_cond["condLits"] = omitted_cond["condLits"][1:]
        omitted_cond = refresh_bundle_digests(omitted_cond)
        self.assertEqual(
            verify_whole_graph_compositional(omitted_cond)["verdict"],
            "refused_malformed_graph",
        )

        # 2. Missing input bit 66 (no default-Boolean repair)
        missing_in = copy.deepcopy(self.bundle)
        missing_in["gates"] = [["unused"], ["constTrue"]] + [["input", i] for i in range(1, 66)]
        missing_in["wordLits"] = [1] * 64
        missing_in["condLits"] = [1] * 6
        missing_in = refresh_bundle_digests(missing_in)
        self.assertEqual(
            verify_whole_graph_compositional(missing_in)["verdict"],
            "refused_malformed_graph",
        )

        # 3. Null / non-list / boolean gate or literal entries under fresh graphSha256 + bundleSha256
        null_gate = copy.deepcopy(self.bundle)
        null_gate["gates"][10] = None
        null_gate = refresh_bundle_digests(null_gate)
        self.assertEqual(
            verify_whole_graph_compositional(null_gate)["verdict"],
            "refused_malformed_graph",
        )

        empty_gate = copy.deepcopy(self.bundle)
        empty_gate["gates"][10] = []
        empty_gate = refresh_bundle_digests(empty_gate)
        self.assertEqual(
            verify_whole_graph_compositional(empty_gate)["verdict"],
            "refused_malformed_graph",
        )

        bool_operand = copy.deepcopy(self.bundle)
        bool_operand["gates"][2] = ["input", True]
        bool_operand = refresh_bundle_digests(bool_operand)
        self.assertEqual(
            verify_whole_graph_compositional(bool_operand)["verdict"],
            "refused_malformed_graph",
        )

        null_word_lit = copy.deepcopy(self.bundle)
        null_word_lit["wordLits"][0] = None
        null_word_lit = refresh_bundle_digests(null_word_lit)
        self.assertEqual(
            verify_whole_graph_compositional(null_word_lit)["verdict"],
            "refused_malformed_graph",
        )

        bool_cond_lit = copy.deepcopy(self.bundle)
        bool_cond_lit["condLits"][0] = True
        bool_cond_lit = refresh_bundle_digests(bool_cond_lit)
        self.assertEqual(
            verify_whole_graph_compositional(bool_cond_lit)["verdict"],
            "refused_malformed_graph",
        )

        # 4. Commuted & condition-reversed valid restored 5,744-gate graph under fresh digests -> passes!
        restored = build_commuted_restored_bundle(self.bundle)
        self.assertNotEqual(restored["graphSha256"], self.bundle["graphSha256"])
        self.assertNotEqual(restored["bundleSha256"], self.bundle["bundleSha256"])
        res_restored = verify_whole_graph_compositional(restored)
        self.assertEqual(res_restored["verdict"], "verified_all_2_pow_64")

    def test_10_lean_kernel_foundational_v1_and_trust_controls(self) -> None:
        lean_rep = run_lean_kernel_measured(RECIPE_PATH)
        self.assertEqual(lean_rep["checkedCount"], len(REGISTERED_THEOREMS))
        self.assertEqual(lean_rep["controlStatus"], "false proposition rejected")
        trust_ctrls = run_lean_trust_negative_controls()
        self.assertEqual(trust_ctrls["staleModuleSha256Rejected"]["run"], "missing inputs")
        self.assertEqual(
            trust_ctrls["sorryProofHoleRejected"]["declarationStatus"],
            "additional dependency",
        )

    def test_11_live_probe_staging_and_output_validator_controls(self) -> None:
        with tempfile.TemporaryDirectory(dir=scratch_base(), prefix="stage-check-") as td:
            lib_copy = Path(td) / "lib"
            stage_scratch_lib_crate(lib_copy, ROOT)
            self.assertTrue((lib_copy / "models/observer.zip").is_file())
            self.assertTrue((lib_copy / "solvers/bitwuzla/build.json").is_file())
            self.assertTrue((lib_copy / "src/lib.rs").is_file())

        valid_dag = {
            "gates": self.bundle["gates"],
            "wordLits": self.bundle["wordLits"],
            "condLits": self.bundle["condLits"],
            "defsCount": 5744,
            "totalInputBits": 66,
            "partFreshBits": [33, 6, 17, 10],
            "sumConstant": "0",
            "sumTerms": ["3024000000", "86400000", "1000", "1"],
            "sumFitsStatically": False,
            "hasRoomWithoutTranscript": True,
            "hasRoomWithTranscript": False,
            "cycledTrace": copy.deepcopy(EXPECTED_RUST_CYCLED_TRACE),
        }
        valid_caller_all = {
            "target": "Whole#upToTwelve",
            "assume": "true",
            "assert": "result",
            "verdict": "verified",
            "problem": None,
            "refused": None,
            "vacuous": None,
            "native": {"cycles": [WHOLE_CYCLE_PRODUCT]},
            "cycledTrace": copy.deepcopy(EXPECTED_RUST_CYCLED_TRACE),
        }
        # Stats::cycles is #[serde(skip_serializing_if = "Vec::is_empty")], so empty cycles omits key!
        valid_caller_sing_omitted = {
            "target": "Whole#upToTwelve",
            "assume": "millis == -1",
            "assert": "result",
            "verdict": "verified",
            "problem": None,
            "refused": None,
            "vacuous": None,
            "native": {},
            "cycledTrace": [],
        }
        valid_caller_sing_explicit = {
            **valid_caller_sing_omitted,
            "native": {"cycles": []},
        }
        validate_live_probe_outputs(
            Q118_WHOLE_CLASS_SHA256, valid_dag, self.bundle, valid_caller_all, valid_caller_sing_omitted
        )
        validate_live_probe_outputs(
            Q118_WHOLE_CLASS_SHA256, valid_dag, self.bundle, valid_caller_all, valid_caller_sing_explicit
        )

        # Negative controls on class digest, assume/assert, caller verdict, vacuous marker, cycles, and traces
        with self.assertRaises(RuntimeError):
            validate_live_probe_outputs(
                "0" * 64, valid_dag, self.bundle, valid_caller_all, valid_caller_sing_omitted
            )

        bad_assume = {**valid_caller_all, "assume": "millis >= 0"}
        with self.assertRaises(RuntimeError):
            validate_live_probe_outputs(
                Q118_WHOLE_CLASS_SHA256, valid_dag, self.bundle, bad_assume, valid_caller_sing_omitted
            )

        bad_assert = {**valid_caller_sing_omitted, "assert": "!result"}
        with self.assertRaises(RuntimeError):
            validate_live_probe_outputs(
                Q118_WHOLE_CLASS_SHA256, valid_dag, self.bundle, valid_caller_all, bad_assert
            )

        bad_verdict = {**valid_caller_all, "verdict": "refused"}
        with self.assertRaises(RuntimeError):
            validate_live_probe_outputs(
                Q118_WHOLE_CLASS_SHA256, valid_dag, self.bundle, bad_verdict, valid_caller_sing_omitted
            )

        bad_vacuous = {**valid_caller_all, "vacuous": "domain-empty"}
        with self.assertRaises(RuntimeError):
            validate_live_probe_outputs(
                Q118_WHOLE_CLASS_SHA256, valid_dag, self.bundle, bad_vacuous, valid_caller_sing_omitted
            )

        bad_trace = copy.deepcopy(valid_caller_all)
        bad_trace["cycledTrace"][0]["offset"] = 0
        with self.assertRaises(RuntimeError):
            validate_live_probe_outputs(
                Q118_WHOLE_CLASS_SHA256, valid_dag, self.bundle, bad_trace, valid_caller_sing_omitted
            )

        bad_sing = {**valid_caller_sing_omitted, "native": {"cycles": [WHOLE_CYCLE_PRODUCT]}}
        with self.assertRaises(RuntimeError):
            validate_live_probe_outputs(
                Q118_WHOLE_CLASS_SHA256, valid_dag, self.bundle, valid_caller_all, bad_sing
            )


# ---------------------------------------------------------------------------
# 12. Full artifact generation & receipt writer (`--generate`)
# ---------------------------------------------------------------------------


def generate_all(*, run_rust_probe: bool = False) -> dict[str, Any]:
    pins = verify_source_and_caller_pins()
    bundle = build_whole_graph_bundle()
    GRAPH_PATH.write_text(json.dumps(bundle, indent=2) + "\n")

    recipe = build_lean_recipe()
    RECIPE_PATH.write_text(json.dumps(recipe, indent=2) + "\n")

    t_comp0 = time.monotonic()
    comp_res = verify_whole_graph_compositional(bundle)
    comp_wall = round(time.monotonic() - t_comp0, 4)
    require(comp_res["verdict"] == "verified_all_2_pow_64", f"unexpected compositional verdict: {comp_res}")

    lean_res = run_lean_kernel_measured(RECIPE_PATH)
    lean_trust = run_lean_trust_negative_controls()
    q117_refusal = check_q117_original_reader_refusal()

    # Collect summary of boundary, intermediate-wrap, and control verdicts
    point_summaries = []
    for label, x_val, _ in REQUIRED_BOUNDARY_AND_Q118_POINTS:
        pt = inspect_timestamp_point(x_val, bundle)
        point_summaries.append(
            {
                "label": label,
                "x": str(x_val),
                "witness": pt["witness"],
                "penultimateMul1000Wraps": pt["mathStages"]["mul3PenultimateWraps"],
                "admitted": pt["dagEvaluation"]["admitted"],
                "reconstructed64": str(pt["dagEvaluation"]["reconstructed64"]),
                "uniqueAcross2Pow66": pt["uniquenessAcrossAll2Pow66Tuples"]["unique"],
            }
        )

    mut_cond = build_missing_interior_bundle(bundle, LOST_INTERIOR_X, mode="forbid_condition")
    mut_out = build_missing_interior_bundle(bundle, LOST_INTERIOR_X, mode="remap_output_lsb")
    ctrl_lost_conf = verify_whole_graph_compositional(mut_cond, check_alternatives=True)
    ctrl_lost_out_conf = verify_whole_graph_compositional(mut_out, check_alternatives=True)
    ctrl_lost_unconf = verify_whole_graph_compositional(mut_cond, check_alternatives=False)
    ctrl_wrong_order = verify_whole_graph_compositional(
        build_whole_graph_bundle(units=[(86400, 0), (1000, 0)])
    )
    stale_b = copy.deepcopy(bundle)
    stale_b["attribution"]["requestedShape"]["offset"] = 0
    ctrl_stale = verify_whole_graph_compositional(refresh_bundle_digests(stale_b))
    stale_eff_b = copy.deepcopy(bundle)
    stale_eff_b["attribution"]["effectiveShape"]["effectiveOffset"] = 42
    ctrl_stale_eff = verify_whole_graph_compositional(refresh_bundle_digests(stale_eff_b))
    stale_sfw_b = copy.deepcopy(bundle)
    stale_sfw_b["sumFitsWidth"] = 64
    ctrl_stale_sfw = verify_whole_graph_compositional(refresh_bundle_digests(stale_sfw_b))
    null_gate_b = copy.deepcopy(bundle)
    null_gate_b["gates"][10] = None
    ctrl_null_gate = verify_whole_graph_compositional(refresh_bundle_digests(null_gate_b))
    ctrl_inconc_bdd = verify_whole_graph_compositional(bundle, max_bdd_nodes=16)
    ctrl_inconc_sat = verify_whole_graph_compositional(mut_cond, max_sat_conflicts=5)
    ctrl_restored = verify_whole_graph_compositional(build_commuted_restored_bundle(bundle))

    rust_probe_res = (
        run_scoped_dev_rust_probe()
        if run_rust_probe
        else {
            "executed": False,
            "status": "not_requested_or_no_4g_systemd_scope",
            "reason": systemd_4g_scope_available()[1],
            "prescribedCommand": (
                "systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 "
                "choom -n 500 -- timeout 300 python3 "
                "verification/experiments/whole-coverage/check_whole_coverage.py "
                "--run-scoped-rust-probe --update-results"
            ),
        }
    )

    results = {
        "schema": "whole-coverage/v1",
        "question": "Q181",
        "handoff": "java/whole-coverage",
        "verdict": "VERIFIED_ALL_2_POW_64_MODEL_AND_5744_GATE_GRAPH",
        "quantifiedClaim": (
            "For every signed 64-bit millisecond timestamp x in [-2^63, 2^63 - 1], the two-unit "
            "Blaster::cycled representation selected by Whole.upToTwelve (width=64, size=35, "
            "units=[(1000,0), (86400,0)], requested offset=-106751991168 falling back via "
            "origin=-9223372036915200000 < -2^63 to effective offset=0) admits a unique "
            "(c : i33, p : u6, s : u17, m : u10) assignment across all 2^66 part-bit combinations "
            "that satisfies all six emitted conditions (including 65-bit Blaster::sum_fits) and "
            "reconstructs x = 1000*(86400*(35*c + p) + s) + m without net 64-bit wrap (accounting "
            "for the transient -192 modular borrow in mul64(w2, 1000) across [I64_MIN, I64_MIN + 807] "
            "cancelled by adding m in 192..999)."
        ),
        "pinsAndCallerAttribution": pins,
        "graphArtifact": {
            "path": "verification/experiments/whole-coverage/whole_cycled_graph.json",
            "fileSha256": sha256_file(GRAPH_PATH),
            "graphSha256": bundle["graphSha256"],
            "bundleSha256": bundle["bundleSha256"],
            "defsCount": bundle["defsCount"],
            "totalInputBits": bundle["totalInputBits"],
            "partFreshBits": bundle["partFreshBits"],
            "condLits": bundle["condLits"],
            "q114CrossValidation803GatesExact": True,
        },
        "leanKernelProof": {
            "recipePath": "verification/experiments/whole-coverage/whole-coverage.lean-recipe.json",
            "recipeSha256": sha256_file(RECIPE_PATH),
            "modulePath": "verification/experiments/whole-coverage/WholeCoverage.lean",
            "moduleSha256": sha256_file(WHOLE_LEAN_PATH),
            **lean_res,
            "trustNegativeControls": lean_trust,
        },
        "compositionalGraphVerification": {
            **comp_res,
            "wallSeconds": comp_wall,
        },
        "q117OriginalReaderRefusal": q117_refusal,
        "boundaryAndQ118Points": point_summaries,
        "distinguishingControls": {
            "missingInteriorConditionExclusionConfirmed": ctrl_lost_conf,
            "missingInteriorOutputRemapConfirmed": ctrl_lost_out_conf,
            "missingInteriorWithoutAltSearchUnconfirmed": ctrl_lost_unconf,
            "wrongUnitOrder86400Then1000": ctrl_wrong_order,
            "staleShapeAttribution": ctrl_stale,
            "staleEffectiveOffset42": ctrl_stale_eff,
            "staleTopLevelSumFitsWidth64": ctrl_stale_sfw,
            "malformedNullGateEntry": ctrl_null_gate,
            "inconclusiveBddBudget": ctrl_inconc_bdd,
            "inconclusiveSatBudget": ctrl_inconc_sat,
            "restoredCommutedReversedGraph": ctrl_restored,
        },
        "liveScopedDevRustProbe": rust_probe_res,
        "correspondenceSeparation": {
            "kernelProvedInLean4_36_0": [
                "Two-unit Blaster::cycled Frame-0 scaled-origin fallback (-9223372036915200000 < -2^63 -> offset 0) and exact emitted parameters (33/6/17/10 part bits, 65-bit sum_fits)",
                "Universal 2^64 all-input coverage and 2^66 soundness + uniqueness bijection for WholeConditionsHold and WholeReconstruct64",
                "Exact stage-by-stage intermediate wrap characterization including transient mul64(w2, 1000) modular borrow on [I64_MIN, I64_MIN + 807] and Blaster::fit 39-bit / 55-bit sign extensions",
                "Unguarded scaled-origin mutant losing all timestamps < 9223372036794351616 while keeping [9223372036794351616, I64_MAX]",
                "Wrong unit order [86400, 1000] sharing product 3024000000 while reversing unit widths and linear coefficients",
            ],
            "checkedByZeroHintCompositionalConsumer": [
                "All 2^66 part-bit assignments on the 5,744-entry, 6-condition Boolean gate DAG whole_cycled_graph.json agree with WholeConditionsHold and WholeReconstruct64",
            ],
            "sourceToGraphAndCallerBridge": (
                "live 4 GiB-scoped dev Rust probe executed and matched whole_cycled_graph.json byte-for-byte"
                if rust_probe_res["executed"]
                else "Pinned Rust/Java sources match Q118 byte-for-byte, Whole.class matches Q118 when javac is present, and BlasterMirror matches all 803 gates of Q114's landed Rust export byte-for-byte (plus reviewer lc-r-2's live 4 GiB-scoped dev observation of 5,744 defs and 6 conditions on base 80ac408df481); run --run-scoped-rust-probe in a host shell with user D-Bus to re-execute live Rust caller + DAG export directly."
            ),
            "firstGap": (
                "Whole.upToTwelve's downstream Java property verdict (0 <= part <= 12) and full Rust source-to-Lean AST extraction remain outside the kernel-proved input-encoding theorem."
            ),
        },
        "reopenConditions": [
            "Any SHA-256 change to Whole.java, lib/src/bmc/cycles.rs, lib/src/bmc/bits/cycles.rs, lib/src/bmc/bits/bounds.rs, lib/src/bmc/bits.rs, lib/src/bmc/sums.rs, or lib/src/bmc/quotients.rs",
            "Any change to lib/lean/toolchain.json, lib/lean/foundational-v1.json, lib/python/lean_kernel.py, or compiled Whole.class",
            "Any change to WholeCoverage.lean, whole-coverage.lean-recipe.json, whole_cycled_graph.json, or check_whole_coverage.py",
        ],
    }
    RESULTS_PATH.write_text(json.dumps(results, indent=2) + "\n")
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generate", action="store_true", help="Generate graph, recipe, and results.json")
    parser.add_argument("--verify", action="store_true", help="Run full verification unittest suite")
    parser.add_argument("--point", type=int, default=None, help="Check a single signed 64-bit timestamp x")
    parser.add_argument(
        "--run-scoped-rust-probe",
        action="store_true",
        help="Run disposable dev-profile Rust caller + DAG probe if 4 GiB systemd user scope is available",
    )
    parser.add_argument(
        "--update-results",
        action="store_true",
        help="Update results.json with live --run-scoped-rust-probe output",
    )
    args, remaining = parser.parse_known_args(argv)

    if args.point is not None:
        rep = inspect_timestamp_point(args.point)
        print(json.dumps(rep, indent=2))
        return 0

    if args.generate:
        res = generate_all(run_rust_probe=args.run_scoped_rust_probe)
        print(
            json.dumps(
                {
                    "verdict": res["verdict"],
                    "defsCount": res["graphArtifact"]["defsCount"],
                    "leanWallSeconds": res["leanKernelProof"]["wallSeconds"],
                    "leanPeakKiB": res["leanKernelProof"]["peakKiB"],
                    "compositionalElapsedMs": res["compositionalGraphVerification"]["elapsedMs"],
                },
                indent=2,
            )
        )
        return 0

    if args.run_scoped_rust_probe:
        probe_res = run_scoped_dev_rust_probe()
        if args.update_results and RESULTS_PATH.is_file():
            cur = json.loads(RESULTS_PATH.read_text())
            cur["liveScopedDevRustProbe"] = probe_res
            if probe_res["executed"]:
                cur["correspondenceSeparation"]["sourceToGraphAndCallerBridge"] = (
                    "live 4 GiB-scoped dev Rust probe executed and matched whole_cycled_graph.json byte-for-byte"
                )
            RESULTS_PATH.write_text(json.dumps(cur, indent=2) + "\n")
        print(json.dumps(probe_res, indent=2))
        return 0 if probe_res["executed"] else 2

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(WholeCoverageChecks)
    verbosity = 2 if ("-v" in remaining or "--verbose" in remaining or args.verify) else 1
    runner = unittest.TextTestRunner(verbosity=verbosity)
    result = runner.run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
