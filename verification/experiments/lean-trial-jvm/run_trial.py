#!/usr/bin/env python3
"""Repeatable differential JVM comparison for Q118 (lean-trial-jvm).

Compares `jvmcontract`'s `Blaster::cycled` (direct rule and `Whole.java` /
`Cycles.java` callers) against an independent arbitrary-precision Java reference
(`CycleReference.java`) executed on a real JVM.

All builds, mutations, and temporary files run in disposable scratch folders
under `$TMPDIR` or `~/.cache/in-the-loop/` — never in `/tmp` and never mutating
`lib/` in the repository checkout.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import time
from typing import Any

EXPERIMENT_DIR = Path(__file__).resolve().parent
REPO_ROOT = EXPERIMENT_DIR.parents[2]
TRIAL_REVISION = "3452baff566016cbe55e4701094d2ba9606e7d02"
EXPECTED_GIT_OBJECTS = {
    "lib/src": "39443d9cc4caae9cd2a4cd493dd54285eeaa167e",
    "lib/Cargo.toml": "018c659ce0c6def549a42530518f46f3280970cd",
    "lib/Cargo.lock": "3fb71957bd8959f849791e2bb7dcb5d0216b4976",
    "lib/src/bmc/bits/cycles.rs": "666951a8ed545000db32a2091f1431af496fcd27",
    "lib/src/bmc/cycles.rs": "9206b8b8e98e3e494c3d071c2936f825e2f175f8",
    "lib/src/bmc/bits/bounds.rs": "ac6fa15ea1306ad924f63ad282125e7229248838",
    "lib/tests/fixtures/arithmetic/Whole.java": "cf485e12d3276e480865a0b9c714ed5219634756",
}

I64_MIN = -(1 << 63)
I64_MAX = (1 << 63) - 1
SAMPLE_SEED = 0x2026122700000118
SEEDED_RANDOM_COUNT = 256
UNSAMPLED_CONTROL_POINT = -1_234_567_890_123

TRACE_SNIPPET_TARGET = """        let origin = shape.units.iter().rev().fold(from, |n, unit| n * i128::from(unit.size) - i128::from(unit.constant));
        let terms = 2 + shape.units.iter().map(|unit| 1 + unit.words.len()).sum::<usize>();
        if !within((first, last), all(width)) || !within((origin, origin), all(width)) || terms > super::super::sums::TERMS {
            let units = shape.units.iter().map(|unit| Unit { size: unit.size, constant: 0, words: Vec::new() }).collect();
            return self.cycled(width, &Shape { units, size: shape.size, offset: 0 }, (least, most));
        }"""

TRACE_AND_CTRL_REPLACEMENT = """        let origin = shape.units.iter().rev().fold(from, |n, unit| n * i128::from(unit.size) - i128::from(unit.constant));
        let terms = 2 + shape.units.iter().map(|unit| 1 + unit.words.len()).sum::<usize>();
        let fl_fits = within((first, last), all(width));
        let orig_fits = within((origin, origin), all(width));
        let t_fits = terms <= super::super::sums::TERMS;
        if !fl_fits || !orig_fits || !t_fits {
            super::trial_jvm_probe::record_cycled_trace(super::trial_jvm_probe::CycledCallTrace {
                width, size: shape.size, offset: shape.offset,
                unit_sizes: shape.units.iter().map(|u| u.size).collect(),
                unit_constants: shape.units.iter().map(|u| u.constant).collect(),
                least, most, first, last, origin, terms,
                first_last_fits: fl_fits, origin_fits: orig_fits, terms_fits: t_fits,
                branch: "fallback_zero_origin",
            });
            let units = shape.units.iter().map(|unit| Unit { size: unit.size, constant: 0, words: Vec::new() }).collect();
            return self.cycled(width, &Shape { units, size: shape.size, offset: 0 }, (least, most));
        }
        super::trial_jvm_probe::record_cycled_trace(super::trial_jvm_probe::CycledCallTrace {
            width, size: shape.size, offset: shape.offset,
            unit_sizes: shape.units.iter().map(|u| u.size).collect(),
            unit_constants: shape.units.iter().map(|u| u.constant).collect(),
            least, most, first, last, origin, terms,
            first_last_fits: fl_fits, origin_fits: orig_fits, terms_fits: t_fits,
            branch: "ordinary_direct",
        });"""

MUTATION_GUARD_TARGET = (
    "if !within((first, last), all(width)) || !within((origin, origin), all(width)) "
    "|| terms > super::super::sums::TERMS {"
)
MUTATION_GUARD_REMOVED = (
    "if !within((first, last), all(width)) || terms > super::super::sums::TERMS {"
)


def scratch_base() -> Path:
    env_tmp = os.environ.get("TMPDIR")
    if env_tmp:
        p = Path(env_tmp).resolve()
        if not str(p).startswith("/tmp") and not p.is_relative_to(REPO_ROOT):
            return p / "lean-trial-jvm-lc5"
    return Path.home() / ".cache" / "in-the-loop" / "lean-trial-jvm-lc5"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def splitmix64(state: int) -> tuple[int, int]:
    state = (state + 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
    z = state
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & 0xFFFFFFFFFFFFFFFF
    z = (z ^ (z >> 31)) & 0xFFFFFFFFFFFFFFFF
    return state, z


def u64_to_i64(u: int) -> int:
    u &= 0xFFFFFFFFFFFFFFFF
    return u - (1 << 64) if u >= (1 << 63) else u


def build_deterministic_sample(
    seed: int = SAMPLE_SEED, random_count: int = SEEDED_RANDOM_COUNT
) -> dict[str, Any]:
    """Build deterministic input sample: shared points, cycle-boundary neighbours, and SplitMix64 draws.

    No artificial filtering is applied to the PRNG stream; uniqueness against earlier strata is the sole
    deduplication check.
    """
    ordered: list[int] = []
    seen: set[int] = set()
    strata_counts = {
        "shared_required": 0,
        "cycle_boundary_neighbours": 0,
        "deterministic_seeded": 0,
    }
    seeded_mode_counts = {"uniform_i64": 0, "power_of_two_neighbour": 0, "cycle_and_residue": 0}

    def add(val: int, stratum: str) -> bool:
        if I64_MIN <= val <= I64_MAX and val not in seen:
            seen.add(val)
            ordered.append(val)
            strata_counts[stratum] += 1
            return True
        return False

    # 1. Shared explicitly named points (Common comparison + Whole.java three-point check).
    for v in [I64_MIN, -2_400_001, -2_400_000, -1, 0, 1, I64_MAX]:
        add(v, "shared_required")

    # 2. Cycle-boundary neighbours (period = 2 * 3 = 6) near both signed limits, zero, and key anchors.
    for v in range(I64_MIN, I64_MIN + 19):
        add(v, "cycle_boundary_neighbours")
    for v in range(I64_MAX - 18, I64_MAX + 1):
        add(v, "cycle_boundary_neighbours")
    for v in range(-18, 19):
        add(v, "cycle_boundary_neighbours")
    anchors = [
        -(1 << 62),
        (1 << 62) - 1,
        -(1 << 31),
        (1 << 31) - 1,
        -62_167_219_200_000,
        -86_400_000,
        83_999_999,
        84_000_000,
        86_399_999,
        253_402_300_799_999,
    ]
    for a in anchors:
        for delta in range(-6, 7):
            add(a + delta, "cycle_boundary_neighbours")

    # 3. Deterministic SplitMix64 additional sample (mode selected by `raw % 3`, deduplicated).
    state = seed
    seeded_only: list[int] = []
    while strata_counts["deterministic_seeded"] < random_count:
        state, raw = splitmix64(state)
        mode = raw % 3
        state, draw = splitmix64(state)
        if mode == 0:
            candidate = u64_to_i64(draw)
            mode_name = "uniform_i64"
        elif mode == 1:
            shift = draw % 63
            sign = -1 if ((draw >> 8) & 1) else 1
            delta = int((draw >> 16) % 13) - 6
            candidate = max(I64_MIN, min(I64_MAX, sign * (1 << shift) + delta))
            mode_name = "power_of_two_neighbour"
        else:
            c_min = -1537228672809129302
            c_span = 1537228672809129301 - c_min + 1
            c = c_min + (draw % c_span)
            rem = (draw >> 9) % 6
            candidate = 6 * c + rem
            if not (I64_MIN <= candidate <= I64_MAX):
                continue
            mode_name = "cycle_and_residue"
        if add(candidate, "deterministic_seeded"):
            seeded_only.append(candidate)
            seeded_mode_counts[mode_name] += 1

    assert UNSAMPLED_CONTROL_POINT not in seen, "unsampled control point collided with sample"
    sample_text = "".join(f"{x}\n" for x in ordered)
    return {
        "seed_hex": f"0x{seed:016x}",
        "selection_rule": (
            "Stratum 1: 7 required points (i64::MIN, -2400001, -2400000, -1, 0, 1, i64::MAX). "
            "Stratum 2: 188 distinct cycle-boundary neighbours (+-3 full 6-value cycles at i64::MIN, "
            "0, i64::MAX and +-6 neighbours around +-2^62, i32 limits, and Whole.java day boundaries). "
            "Stratum 3: 256 deduplicated SplitMix64 draws choosing branch `raw % 3` across full-width "
            "i64 values, signed power-of-two neighbours, and in-range (cycle, residue) pairs."
        ),
        "strata_counts": strata_counts,
        "seeded_mode_counts": seeded_mode_counts,
        "total_unique_inputs": len(ordered),
        "inputs_sha256": sha256_bytes(sample_text.encode("utf-8")),
        "inputs": ordered,
        "seeded_only_inputs": seeded_only,
    }


def sampling_bounds(total_inputs: int, hypot_uniform_draws: int) -> dict[str, Any]:
    """Deterministic lower bound for the fixed sample, plus a clearly labeled hypothetical i.i.d. reference."""
    domain = 1 << 64
    covered_fraction = total_inputs / float(domain)
    # Exact threshold solving (1 - alpha)^M <= beta  <=>  alpha >= 1 - beta^(1/M) = -expm1(ln(beta)/M).
    alpha_95_exact = -math.expm1(math.log(0.05) / hypot_uniform_draws)
    alpha_99_exact = -math.expm1(math.log(0.01) / hypot_uniform_draws)
    return {
        "domain_size": str(domain),
        "tested_distinct_inputs": total_inputs,
        "covered_domain_fraction": covered_fraction,
        "deterministic_worst_case_lower_bound": {
            "guaranteed_min_lost_inputs_caught_adversarially": f"2^64 - {total_inputs} + 1",
            "explanation": (
                f"Because the {total_inputs}-point sample S is fixed and deterministic, its strict "
                f"worst-case guarantee over arbitrary input-loss sets L is 100% detection iff L "
                f"intersects S (guaranteed whenever |L| > 2^64 - {total_inputs}, which includes the "
                "scaled-origin mutation where |L| = 2^64, and for any fault affecting MIN, -2400001, "
                "-2400000, -1, 0, 1, MAX, or any of the 6 (p, r) residue classes at the tested cycles), "
                "and 0% detection on any fault whose lost set L is disjoint from S."
            ),
        },
        "hypothetical_iid_uniform_reference": {
            "note": (
                "Hypothetical reference only (NOT a probability claim for a fixed seed): if a "
                f"maintainer instead drew M = {hypot_uniform_draws} fresh independent uniform i64 "
                "samples against a fixed lost fraction alpha = |L| / 2^64, detection probability "
                "is 1 - (1 - alpha)^M, so miss rate <= beta requires exact alpha >= 1 - beta^(1/M)."
            ),
            "hypothetical_fresh_uniform_draws": hypot_uniform_draws,
            "exact_min_lost_fraction_for_95pct_catch": round(alpha_95_exact, 6),
            "exact_min_lost_fraction_for_99pct_catch": round(alpha_99_exact, 6),
            "catch_prob_one_residue_class_1_in_6": round(1.0 - (5.0 / 6.0) ** hypot_uniform_draws, 12),
            "catch_prob_40min_negative_window_1_in_72": round(
                1.0 - (71.0 / 72.0) ** hypot_uniform_draws, 6
            ),
            "catch_prob_single_arbitrary_input": hypot_uniform_draws / float(domain),
        },
        "non_extrapolation_notice": (
            f"Sampled agreement over {total_inputs} inputs covers {total_inputs} / 2^64 "
            f"(~{covered_fraction:.3e}) of the 64-bit domain and MUST NOT be extrapolated to an "
            "all-input proof."
        ),
    }


def classify_direct_run(
    *,
    expected_branch: str,
    rust_meta: dict[str, Any] | None,
    jvm_ref: dict[str, Any] | None,
    build_ok: bool = True,
    digest_ok: bool = True,
    expect_cycles_room: bool = True,
) -> dict[str, str]:
    """Classify a direct Blaster::cycled vs JVM reference run into the required outcomes.

    Strictly verifies row/input/admission counts so empty TSVs, partial comparisons, or
    evaluator-vs-solver contradictions can never pass as SAMPLE_AGREEMENT or clean loss.
    """
    if not digest_ok:
        return {
            "category": "INCONCLUSIVE_RUN",
            "subkind": "digest_mismatch",
            "reason": "Pinned source, bytecode, or tool digest changed; old evidence is stale.",
        }
    if not build_ok or rust_meta is None or jvm_ref is None:
        return {
            "category": "INCONCLUSIVE_RUN",
            "subkind": "build_or_invocation_failed",
            "reason": "Disposable Rust probe or JVM reference failed to build or execute.",
        }
    counts = jvm_ref.get("counts") or {}
    total = counts.get("sampled_inputs", 0)
    if (
        total <= 0
        or not counts.get("has_rust_tsv", False)
        or counts.get("rust_rows_verified") != total
        or rust_meta.get("total_inputs") != total
    ):
        return {
            "category": "INCONCLUSIVE_RUN",
            "subkind": "incomplete_comparison",
            "reason": (
                f"Expected non-empty verified Rust TSV matching all {total} inputs; got "
                f"has_rust_tsv={counts.get('has_rust_tsv')}, "
                f"rust_rows_verified={counts.get('rust_rows_verified')}, "
                f"rust_total={rust_meta.get('total_inputs')}."
            ),
        }
    if counts.get("internal_contradictions", 0) > 0:
        return {
            "category": "WRONG_RUST_ANSWER",
            "subkind": "evaluator_solver_contradiction",
            "reason": (
                f"{counts['internal_contradictions']} inputs satisfied Blaster::holds on the candidate "
                "witness yet returned UNSAT/fail from the solver path."
            ),
        }
    if counts.get("timeout_or_unknown", 0) > 0 or rust_meta.get("unknown_count", 0) > 0:
        return {
            "category": "INCONCLUSIVE_RUN",
            "subkind": "solver_timeout_or_budget",
            "reason": f"{counts['timeout_or_unknown']} sampled queries ended UNKNOWN under solver budget.",
        }
    if counts.get("confirmed_lost_inputs", 0) > 0:
        return {
            "category": "WRONG_RUST_ANSWER",
            "subkind": "confirmed_lost_input",
            "reason": (
                f"SAT proved {counts['confirmed_lost_inputs']}/{total} valid inputs have NO "
                "satisfying (c, p, r) encoding (all alternative encodings ruled out)."
            ),
        }
    if counts.get("wrong_reconstructions", 0) > 0:
        return {
            "category": "WRONG_RUST_ANSWER",
            "subkind": "wrong_reconstruction_or_wrap",
            "reason": f"{counts['wrong_reconstructions']} admitted witnesses wrapped or reconstructed wrong x.",
        }
    if counts.get("unconfirmed_witness_losses", 0) > 0:
        return {
            "category": "UNCONFIRMED_WITNESS_LOSS",
            "subkind": "candidate_failed_alternatives_unchecked",
            "reason": (
                f"{counts['unconfirmed_witness_losses']} canonical floor witnesses failed emitted "
                "conditions without an all-encoding SAT refutation."
            ),
        }
    if counts.get("cand_mismatches", 0) > 0:
        return {
            "category": "WRONG_RUST_ANSWER",
            "subkind": "candidate_evaluation_mismatch",
            "reason": (
                f"{counts['cand_mismatches']} canonical floor witnesses failed or reconstructed a "
                "wrong word on Blaster's circuit despite a SAT witness existing."
            ),
        }
    ref_adm = counts.get("ref_admitted", -1)
    if (
        ref_adm != total
        or counts.get("cand_accepted") != ref_adm
        or counts.get("cand_reconstructed") != total
        or counts.get("sat_admitted") != ref_adm
        or counts.get("sat_valid_no_wrap") != ref_adm
    ):
        return {
            "category": "INCONCLUSIVE_RUN",
            "subkind": "inconsistent_admission_counts",
            "reason": f"Admission/reconstruction counts did not match full sample ({counts}).",
        }
    if expect_cycles_room and not rust_meta.get("has_room_without_transcript", True):
        return {
            "category": "MISSED_OPTIMIZATION",
            "subkind": "cycles_disabled",
            "reason": "Blaster::has_room_for returned false; cycle encoding would not be selected.",
        }
    if rust_meta.get("observed_branch") != expected_branch:
        return {
            "category": "MISSED_OPTIMIZATION",
            "subkind": "unexpected_branch",
            "reason": (
                f"Inputs agreed on sample, but Blaster::cycled ran '{rust_meta.get('observed_branch')}' "
                f"instead of expected '{expected_branch}'."
            ),
        }
    return {
        "category": "SAMPLE_AGREEMENT",
        "subkind": "all_sampled_inputs_and_branch_matched",
        "reason": (
            f"All {total} sampled inputs admitted and reconstructed without wrap "
            f"on branch '{rust_meta['observed_branch']}', matching the JVM BigInteger reference."
        ),
    }


def classify_caller_run(
    *,
    expected_verdict: str,
    expect_cycles_engaged: bool,
    caller_result: dict[str, Any] | None,
    jvm_witness_refutes: bool | None = None,
    jvm_found_witness_refutes: bool | None = None,
    transcript_enabled: bool = False,
) -> dict[str, str]:
    """Classify a caller (`Whole` / `Cycles`) check against real-JVM ground truth.

    Requires complete real-JVM witness confirmation for every violation (both shrunk `inputs`
    and unshrunk `found_inputs` when present) and rejects vacuous proofs.
    """
    if caller_result is None:
        return {
            "category": "INCONCLUSIVE_RUN",
            "subkind": "invocation_failed",
            "reason": "Caller check produced no outcome.",
        }
    if caller_result.get("refused"):
        return {
            "category": "INCONCLUSIVE_RUN",
            "subkind": "refused",
            "reason": f"Native checker refused claim: {caller_result['refused']}",
        }
    verdict = caller_result["verdict"]
    native = caller_result.get("native") or {}
    cycles = native.get("cycles") or []

    if verdict == "unverifiable":
        return {
            "category": "INCONCLUSIVE_RUN",
            "subkind": "unverifiable_or_timeout",
            "reason": caller_result.get("problem") or "Native checker returned unverifiable.",
        }
    if verdict == "verified" and caller_result.get("vacuous"):
        return {
            "category": "WRONG_RUST_ANSWER",
            "subkind": "vacuous_proof",
            "reason": f"Native proof was vacuous (domain emptied): {caller_result['vacuous']}",
        }
    if verdict == "verified" and expected_verdict == "violation":
        return {
            "category": "WRONG_RUST_ANSWER",
            "subkind": "false_proof",
            "reason": "Native checker proved a claim that the real JVM refutes on identical .class bytes.",
        }
    if verdict == "violation":
        witness_args = caller_result.get("witness_args") or []
        found_args = caller_result.get("found_witness_args") or []
        if not witness_args or jvm_witness_refutes is None:
            return {
                "category": "INCONCLUSIVE_RUN",
                "subkind": "missing_real_jvm_witness_verification",
                "reason": "Violation lacked a complete witness or was not replayed on the real JVM.",
            }
        if found_args and jvm_found_witness_refutes is None:
            return {
                "category": "INCONCLUSIVE_RUN",
                "subkind": "missing_real_jvm_found_witness_verification",
                "reason": "Unshrunk `found_inputs` witness was present but not replayed on the real JVM.",
            }
        if not jvm_witness_refutes:
            return {
                "category": "WRONG_RUST_ANSWER",
                "subkind": "unconfirmed_on_real_jvm",
                "reason": "Shrunk native counterexample witness did NOT refute the full guard/assertion on the real JVM.",
            }
        if found_args and jvm_found_witness_refutes is False:
            return {
                "category": "WRONG_RUST_ANSWER",
                "subkind": "unshrunk_witness_unconfirmed_on_real_jvm",
                "reason": "Unshrunk `found_inputs` counterexample did NOT refute the full guard/assertion on the real JVM.",
            }
        if expected_verdict == "verified":
            return {
                "category": "INCONCLUSIVE_RUN",
                "subkind": "expectation_mismatch_jvm_confirmed_violation",
                "reason": (
                    "Native counterexample was CONFIRMED on the real JVM (Rust and JVM agree the "
                    "claim fails), so the test expectation 'verified' needs review rather than Rust."
                ),
            }
    if expect_cycles_engaged and not cycles:
        sub = "transcript_disabled_cycles" if transcript_enabled else "caller_bypassed_cycle_rule"
        return {
            "category": "MISSED_OPTIMIZATION",
            "subkind": sub,
            "reason": "Verdict agreed with JVM, but native.cycles was empty (cycle rule did not run).",
        }
    return {
        "category": "SAMPLE_AGREEMENT",
        "subkind": "caller_verdict_and_jvm_witness_matched",
        "reason": f"Native verdict '{verdict}' (cycles={cycles}) matched real-JVM execution.",
    }


def live_tool_versions() -> dict[str, str]:
    rustc_v = subprocess.run(
        ["rustc", "--version"], text=True, capture_output=True, check=True
    ).stdout.strip()
    java_prop = subprocess.run(
        ["java", "-XshowSettings:properties", "-version"],
        text=True,
        capture_output=True,
        check=True,
    )
    combined = java_prop.stderr + "\n" + java_prop.stdout
    runtime_v = ""
    for line in combined.splitlines():
        stripped = line.strip()
        if stripped.startswith("java.runtime.version ="):
            runtime_v = stripped.split("=", 1)[1].strip()
            break
    return {"rustc": rustc_v, "java_runtime_version": runtime_v}


def verify_evidence_freshness(
    results_doc: dict[str, Any],
    *,
    repo_root: Path = REPO_ROOT,
    file_overrides: dict[str, Path] | None = None,
    jdk_runtime_override: str | None = None,
    rustc_override: str | None = None,
    check_live_tools: bool = True,
) -> dict[str, Any]:
    """Check whether a saved evidence record is still fresh against sources and live tools."""
    lock = results_doc["evidence_lock"]
    stale_reasons: list[str] = []
    overrides = file_overrides or {}

    for rel_path, expected_sha in lock["source_sha256"].items():
        actual_path = overrides.get(rel_path, repo_root / rel_path)
        if not actual_path.exists():
            stale_reasons.append(f"missing:{rel_path}")
            continue
        actual_sha = sha256_file(actual_path)
        if actual_sha != expected_sha:
            stale_reasons.append(
                f"source_changed:{rel_path} (was {expected_sha[:12]}, now {actual_sha[:12]})"
            )

    live = live_tool_versions() if check_live_tools else {}
    actual_jdk = (
        jdk_runtime_override
        if jdk_runtime_override is not None
        else live.get("java_runtime_version")
    )
    if actual_jdk and actual_jdk != lock["tools"]["java_runtime_version"]:
        stale_reasons.append(
            f"jdk_changed:{lock['tools']['java_runtime_version']} -> {actual_jdk}"
        )

    actual_rustc = rustc_override if rustc_override is not None else live.get("rustc")
    if actual_rustc and actual_rustc != lock["tools"]["rustc"]:
        stale_reasons.append(f"rustc_changed:{lock['tools']['rustc']} -> {actual_rustc}")

    if stale_reasons:
        return {
            "status": "STALE_EVIDENCE",
            "classification": classify_direct_run(
                expected_branch="ordinary_direct",
                rust_meta=None,
                jvm_ref=None,
                digest_ok=False,
            ),
            "recheck_required": True,
            "triggers": stale_reasons,
        }
    return {
        "status": "FRESH",
        "recheck_required": False,
        "triggers": [],
    }


REQUIRED_CAPPED_INVOCATION = (
    "systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 "
    "choom -n 500 -- timeout 300 "
    "python3 verification/experiments/lean-trial-jvm/run_trial.py"
)


def inspect_enclosing_cgroup_4g() -> dict[str, Any]:
    """Check whether the current process is already inside a <=4 GiB, 0-swap, oom_score_adj>=500 cgroup."""
    try:
        oom_adj = int(Path("/proc/self/oom_score_adj").read_text(encoding="utf-8").strip())
        cg_lines = Path("/proc/self/cgroup").read_text(encoding="utf-8").splitlines()
        rel = ""
        for line in cg_lines:
            if line.startswith("0::"):
                rel = line.split("0::", 1)[1].strip().lstrip("/")
                break
        cg_root = Path("/sys/fs/cgroup")
        cur = (cg_root / rel).resolve() if rel else cg_root.resolve()
        min_mem_max: int | None = None
        min_swap_max: int | None = None
        observed_path = str(cur)
        while True:
            mem_file = cur / "memory.max"
            swap_file = cur / "memory.swap.max"
            if mem_file.is_file():
                raw_m = mem_file.read_text(encoding="utf-8").strip()
                if raw_m != "max":
                    val_m = int(raw_m)
                    min_mem_max = val_m if min_mem_max is None else min(min_mem_max, val_m)
            if swap_file.is_file():
                raw_s = swap_file.read_text(encoding="utf-8").strip()
                if raw_s != "max":
                    val_s = int(raw_s)
                    min_swap_max = val_s if min_swap_max is None else min(min_swap_max, val_s)
            if cur == cg_root.resolve() or cur.parent == cur:
                break
            cur = cur.parent
        ok = (
            min_mem_max is not None
            and min_mem_max <= 4 * (1024**3)
            and min_swap_max is not None
            and min_swap_max == 0
            and oom_adj >= 500
        )
        return {
            "active": ok,
            "cgroup_path": observed_path,
            "effective_memory_max_bytes": min_mem_max,
            "effective_memory_swap_max_bytes": min_swap_max,
            "oom_score_adj": oom_adj,
        }
    except OSError:
        return {"active": False}


def detect_execution_cap() -> tuple[bool, list[str], dict[str, Any]]:
    """Strictly require a 4 GiB no-swap cgroup + choom 500 cap (either enclosing or via systemd-run).

    Never falls back to an uncapped probe when the systemd user bus is unavailable.
    """
    enclosing = inspect_enclosing_cgroup_4g()
    if enclosing.get("active"):
        return True, [], {
            "enforced": True,
            "mode": "enclosing-systemd-cgroup-4G-choom-500",
            "enclosing_cgroup": enclosing,
            "per_command_timeout_seconds": 180,
            "cargo_build_jobs": 3,
            "cargo_profile": "dev (cadical opt-level=3, debug=0)",
            "java_max_heap": "-Xmx512m",
            "required_invocation": REQUIRED_CAPPED_INVOCATION,
        }
    systemd_prefix = [
        "systemd-run",
        "--user",
        "--scope",
        "-q",
        "-p",
        "MemoryMax=4G",
        "-p",
        "MemorySwapMax=0",
        "choom",
        "-n",
        "500",
        "--",
    ]
    probe = subprocess.run(
        [*systemd_prefix, "true"], capture_output=True, text=True, check=False
    )
    if probe.returncode == 0:
        return True, systemd_prefix, {
            "enforced": True,
            "mode": "per-command-systemd-run-user-4G-choom-500",
            "enclosing_cgroup": enclosing,
            "per_command_timeout_seconds": 180,
            "cargo_build_jobs": 3,
            "cargo_profile": "dev (cadical opt-level=3, debug=0)",
            "java_max_heap": "-Xmx512m",
            "required_invocation": REQUIRED_CAPPED_INVOCATION,
        }
    return False, [], {
        "enforced": False,
        "mode": "unavailable-4g-cgroup-scope",
        "enclosing_cgroup": enclosing,
        "systemd_run_stderr": probe.stderr.strip(),
        "required_invocation": REQUIRED_CAPPED_INVOCATION,
    }


CAP_PREFIX: list[str] = []


def run_cmd(
    cmd: list[str],
    *,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    allow_nonzero: bool = False,
    timeout: int = 180,
    capped: bool = True,
) -> subprocess.CompletedProcess[str]:
    if capped:
        full_cmd = [*CAP_PREFIX, "timeout", str(timeout), *cmd]
    else:
        full_cmd = ["timeout", str(timeout), *cmd]
    proc = subprocess.run(
        full_cmd,
        cwd=cwd,
        env=env,
        text=True,
        capture_output=True,
        timeout=timeout + 15,
        check=False,
    )
    if not allow_nonzero and proc.returncode != 0:
        raise RuntimeError(
            f"command failed (exit {proc.returncode}): {' '.join(full_cmd)}\n"
            f"stdout:\n{proc.stdout[-1500:]}\nstderr:\n{proc.stderr[-1500:]}"
        )
    return proc


def measure_command_peak_rss_mib(cmd: list[str], *, env: dict[str, str]) -> tuple[float, float]:
    """Run a single command in a helper Python process so RUSAGE_CHILDREN measures ONLY that command."""
    helper = (
        "import json, resource, subprocess, sys, time\n"
        "t0 = time.monotonic()\n"
        "p = subprocess.run(sys.argv[1:], capture_output=True)\n"
        "dt = time.monotonic() - t0\n"
        "if p.returncode != 0:\n"
        "    sys.stderr.write(p.stderr.decode('utf-8', 'replace'))\n"
        "    sys.exit(p.returncode)\n"
        "rss = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024.0\n"
        "print(json.dumps({'seconds': round(dt, 4), 'peak_rss_mib': round(rss, 2)}))\n"
    )
    out = run_cmd([sys.executable, "-c", helper, *cmd], env=env).stdout.strip()
    parsed = json.loads(out)
    return float(parsed["seconds"]), float(parsed["peak_rss_mib"])


def check_git_revision_equivalence(repo_root: Path) -> dict[str, Any]:
    head = run_cmd(["git", "rev-parse", "HEAD"], cwd=repo_root).stdout.strip()
    head_objects: dict[str, str] = {}
    trial_objects: dict[str, str] = {}
    differences: list[str] = []
    for rel, expected in EXPECTED_GIT_OBJECTS.items():
        h_obj = run_cmd(["git", "rev-parse", f"HEAD:{rel}"], cwd=repo_root).stdout.strip()
        t_obj = run_cmd(["git", "rev-parse", f"{TRIAL_REVISION}:{rel}"], cwd=repo_root).stdout.strip()
        head_objects[rel] = h_obj
        trial_objects[rel] = t_obj
        if h_obj != expected or t_obj != expected:
            differences.append(f"{rel}: head={h_obj}, trial={t_obj}, expected={expected}")
    return {
        "workspace_head": head,
        "common_trial_revision": TRIAL_REVISION,
        "all_inputs_identical_to_trial_revision": len(differences) == 0,
        "differences": differences,
        "git_objects_at_head": head_objects,
        "git_objects_at_trial_revision": trial_objects,
    }


def sync_tree_exact(src_root: Path, dst_root: Path) -> int:
    """Synchronize EVERY file from `src_root` into `dst_root` (ignoring `target/`),
    removing any stale files not in `src_root`, and updating+touching any file whose bytes differ.
    Returns total number of synced files.
    """
    dst_root.mkdir(parents=True, exist_ok=True)
    src_rel_files: set[Path] = set()
    now = time.time() + 1.0
    for src_path in src_root.rglob("*"):
        rel = src_path.relative_to(src_root)
        if rel.parts and rel.parts[0] == "target":
            continue
        if src_path.is_dir():
            (dst_root / rel).mkdir(parents=True, exist_ok=True)
            continue
        if src_path.is_file():
            src_rel_files.add(rel)
            dst_path = dst_root / rel
            dst_path.parent.mkdir(parents=True, exist_ok=True)
            src_bytes = src_path.read_bytes()
            if not dst_path.exists() or dst_path.read_bytes() != src_bytes:
                dst_path.write_bytes(src_bytes)
                os.utime(dst_path, (now, now))

    # Remove any extra non-target files in dst_root so no stale source file can ever survive!
    for dst_path in sorted(dst_root.rglob("*"), reverse=True):
        rel = dst_path.relative_to(dst_root)
        if rel.parts and rel.parts[0] == "target":
            continue
        if dst_path.is_file() and rel not in src_rel_files:
            dst_path.unlink()
        elif dst_path.is_dir() and not (src_root / rel).exists():
            try:
                dst_path.rmdir()
            except OSError:
                pass
    return len(src_rel_files)


def tree_manifest_sha256(root: Path) -> str:
    """Compute a deterministic SHA-256 over all relative paths and file contents under `root` (excluding `target`)."""
    h = hashlib.sha256()
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if rel.parts and rel.parts[0] == "target":
            continue
        if p.is_file():
            h.update(rel.as_posix().encode("utf-8") + b"\0")
            h.update(sha256_file(p).encode("ascii") + b"\n")
    return h.hexdigest()


def stage_disposable_lib(
    work_lib: Path,
    *,
    with_probe: bool,
    cycles_mode: str,
) -> dict[str, Any]:
    """Fully refresh `work_lib` against `REPO_ROOT/lib` and apply the requested disposable variant."""
    src_lib = REPO_ROOT / "lib"
    synced_files = sync_tree_exact(src_lib, work_lib)
    if not with_probe and cycles_mode == "unmodified":
        assert tree_manifest_sha256(src_lib) == tree_manifest_sha256(work_lib), (
            "staged unmodified work_lib differed from checkout lib/"
        )

    clean_bits_rs = (src_lib / "src/bmc/bits.rs").read_text(encoding="utf-8")
    clean_cycles_rs = (src_lib / "src/bmc/bits/cycles.rs").read_text(encoding="utf-8")

    probe_mod_path = work_lib / "src/bmc/bits/trial_jvm_probe.rs"
    probe_bin_path = work_lib / "src/bin/trial_jvm_probe.rs"
    now = time.time() + 1.0

    if with_probe:
        bits_text = clean_bits_rs.replace(
            "mod cycles;\n",
            "mod cycles;\npub mod trial_jvm_probe;\n",
            1,
        )
        assert "pub mod trial_jvm_probe;" in bits_text
        probe_source = (EXPERIMENT_DIR / "probe_driver.rs").read_text(encoding="utf-8")
        probe_mod_path.write_text(probe_source, encoding="utf-8")
        probe_bin_path.parent.mkdir(parents=True, exist_ok=True)
        probe_bin_path.write_text(
            "fn main() {\n    jvmcontract::bmc::bits::trial_jvm_probe::main_cli();\n}\n",
            encoding="utf-8",
        )
        os.utime(probe_mod_path, (now, now))
        os.utime(probe_bin_path, (now, now))
    else:
        bits_text = clean_bits_rs

    if cycles_mode == "unmodified":
        cycles_text = clean_cycles_rs
    elif cycles_mode == "traced_and_controls":
        assert TRACE_SNIPPET_TARGET in clean_cycles_rs, "trace target not found in cycles.rs"
        cycles_text = clean_cycles_rs.replace(TRACE_SNIPPET_TARGET, TRACE_AND_CTRL_REPLACEMENT, 1)
        tail_target = "        conditions.retain(|&c| c != TRUE);\n        (word, conditions)"
        tail_replacement = (
            "        if std::env::var_os(\"TRIAL_JVM_EXCLUDE_MINUS_ONE\").as_deref() == Some(std::ffi::OsStr::new(\"1\")) {\n"
            "            let minus_one = self.constant(-1, width);\n"
            "            let is_minus_one = self.eq(&word, &minus_one);\n"
            "            conditions.push(-is_minus_one);\n"
            "        }\n"
            "        conditions.retain(|&c| c != TRUE);\n"
            "        (word, conditions)"
        )
        assert tail_target in cycles_text
        cycles_text = cycles_text.replace(tail_target, tail_replacement, 1)
    elif cycles_mode == "mutated_no_origin_guard":
        assert MUTATION_GUARD_TARGET in clean_cycles_rs, "guard target not found in cycles.rs"
        cycles_text = clean_cycles_rs.replace(MUTATION_GUARD_TARGET, MUTATION_GUARD_REMOVED, 1)
        assert clean_cycles_rs.count("\n") == cycles_text.count("\n")
    else:
        raise ValueError(f"unknown cycles_mode: {cycles_mode}")

    dst_bits = work_lib / "src/bmc/bits.rs"
    dst_cycles = work_lib / "src/bmc/bits/cycles.rs"
    if dst_bits.read_text(encoding="utf-8") != bits_text:
        dst_bits.write_text(bits_text, encoding="utf-8")
        os.utime(dst_bits, (now, now))
    if dst_cycles.read_text(encoding="utf-8") != cycles_text:
        dst_cycles.write_text(cycles_text, encoding="utf-8")
        os.utime(dst_cycles, (now, now))

    return {
        "cycles_mode": cycles_mode,
        "synced_files": synced_files,
        "staged_tree_sha256": tree_manifest_sha256(work_lib),
        "cycles_rs_sha256": sha256_bytes(cycles_text.encode("utf-8")),
        "bits_rs_sha256": sha256_bytes(bits_text.encode("utf-8")),
    }


def cargo_build_bins(
    work_lib: Path, target_dir: Path, bin_names: list[str], env: dict[str, str]
) -> tuple[dict[str, Path], float]:
    t0 = time.monotonic()
    build_env = {**env, "CARGO_TARGET_DIR": str(target_dir)}
    bin_args: list[str] = []
    for name in bin_names:
        bin_args.extend(["--bin", name])
    run_cmd(
        [
            "cargo",
            "build",
            "--offline",
            "--locked",
            "-j",
            "3",
            "--config",
            "profile.dev.debug=0",
            *bin_args,
        ],
        cwd=work_lib,
        env=build_env,
        timeout=240,
    )
    elapsed = time.monotonic() - t0
    binaries = {name: target_dir / "debug" / name for name in bin_names}
    for name, p in binaries.items():
        assert p.exists(), f"missing compiled binary {name} at {p}"
    return binaries, round(elapsed, 3)


def run_direct_comparison(
    *,
    probe_bin: Path,
    classes_dir: Path,
    inputs_file: Path,
    scratch_dir: Path,
    tag: str,
    offset: int,
    expected_branch: str,
    env: dict[str, str],
    check_uniqueness: bool = True,
    candidate_only: bool = False,
    conflict_budget: int | None = None,
    exclude_point: int | None = None,
    with_transcript: bool = False,
) -> dict[str, Any]:
    tag_dir = scratch_dir / "runs" / tag
    tag_dir.mkdir(parents=True, exist_ok=True)
    candidates_tsv = tag_dir / "candidates.tsv"
    rust_tsv = tag_dir / "rust.tsv"
    rust_meta_path = tag_dir / "rust_meta.json"

    run_cmd(
        [
            "java",
            "-Xmx512m",
            "-cp",
            str(classes_dir),
            "CycleReference",
            "candidates",
            "--width",
            "64",
            "--size",
            "3",
            "--unit-size",
            "2",
            "--unit-const",
            "0",
            "--offset",
            str(offset),
            "--inputs-file",
            str(inputs_file),
            "--out-file",
            str(candidates_tsv),
        ],
        env=env,
    )

    probe_cmd = [
        str(probe_bin),
        "direct",
        "--width",
        "64",
        "--size",
        "3",
        "--unit-size",
        "2",
        "--unit-const",
        "0",
        "--offset",
        str(offset),
        "--candidates-file",
        str(candidates_tsv),
        "--out-tsv",
        str(rust_tsv),
        "--out-meta",
        str(rust_meta_path),
    ]
    if check_uniqueness:
        probe_cmd.append("--check-uniqueness")
    if candidate_only:
        probe_cmd.append("--candidate-only")
    if conflict_budget is not None:
        probe_cmd.extend(["--conflict-budget", str(conflict_budget)])
    if exclude_point is not None:
        probe_cmd.extend(["--exclude-point", str(exclude_point)])
    if with_transcript:
        probe_cmd.extend(["--transcript-file", str(tag_dir / "probe.icnf")])

    run_cmd(probe_cmd, env=env)
    rust_meta = json.loads(rust_meta_path.read_text(encoding="utf-8"))

    ref_proc = run_cmd(
        [
            "java",
            "-Xmx512m",
            "-cp",
            str(classes_dir),
            "CycleReference",
            "reference",
            "--width",
            "64",
            "--size",
            "3",
            "--unit-size",
            "2",
            "--unit-const",
            "0",
            "--offset",
            str(offset),
            "--inputs-file",
            str(inputs_file),
            "--rust-tsv",
            str(rust_tsv),
        ],
        env=env,
    )
    jvm_ref = json.loads(ref_proc.stdout)
    classification = classify_direct_run(
        expected_branch=expected_branch,
        rust_meta=rust_meta,
        jvm_ref=jvm_ref,
    )
    return {
        "tag": tag,
        "offset": str(offset),
        "expected_branch": expected_branch,
        "classification": classification,
        "rust_probe": rust_meta,
        "jvm_reference": jvm_ref,
    }


def run_probe_caller(
    *,
    probe_bin: Path,
    classes_dir: Path,
    scratch_dir: Path,
    label: str,
    target: str,
    assume: str,
    assert_expr: str,
    claim_spec: str,
    guard_id: str,
    expected_verdict: str,
    expect_cycles_engaged: bool,
    env: dict[str, str],
) -> dict[str, Any]:
    out_dir = scratch_dir / "caller" / label
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_json = out_dir / "outcome.json"
    work_dir = out_dir / "work"
    run_cmd(
        [
            str(probe_bin),
            "caller",
            "--classes",
            str(classes_dir),
            "--target",
            target,
            "--assume",
            assume,
            "--assert",
            assert_expr,
            "--work",
            str(work_dir),
            "--timeout",
            "20",
            "--out-json",
            str(out_json),
        ],
        env=env,
    )
    res = json.loads(out_json.read_text(encoding="utf-8"))
    res["label"] = label
    res["claim_spec"] = claim_spec
    res["guard_id"] = guard_id
    res["expected_verdict"] = expected_verdict
    res["expect_cycles_engaged"] = expect_cycles_engaged
    return res


def peak_rss_mib() -> float:
    self_kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    child_kb = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    return round(max(self_kb, child_kb) / 1024.0, 2)


def execute_full_trial(out_json_path: Path) -> dict[str, Any]:
    global CAP_PREFIX
    cap_enforced, CAP_PREFIX, cap_info = detect_execution_cap()
    overall_start = time.monotonic()
    base = scratch_base()
    run_scratch = base / "session"
    if run_scratch.exists():
        shutil.rmtree(run_scratch)
    run_scratch.mkdir(parents=True, exist_ok=True)
    tmp_env_dir = run_scratch / "tmp"
    tmp_env_dir.mkdir(parents=True, exist_ok=True)

    isolated_target_dir = base / "cargo-target"
    isolated_target_dir.mkdir(parents=True, exist_ok=True)

    env = dict(os.environ)
    env["TMPDIR"] = str(tmp_env_dir)
    env["CARGO_TARGET_DIR"] = str(isolated_target_dir)
    env.pop("JVMCONTRACT_TRANSCRIPTS", None)

    # 1. Verify workspace & common trial revision equivalence (read-only Git metadata).
    rev_check = check_git_revision_equivalence(REPO_ROOT)
    if not rev_check["all_inputs_identical_to_trial_revision"]:
        raise RuntimeError(f"trial revision mismatch: {rev_check['differences']}")

    # 2. Compile independent Java reference and existing fixtures (lightweight <1s unit/tool step).
    classes_dir = run_scratch / "classes"
    classes_dir.mkdir(parents=True, exist_ok=True)
    whole_java = REPO_ROOT / "lib/tests/fixtures/arithmetic/Whole.java"
    cycles_java = REPO_ROOT / "lib/tests/fixtures/arithmetic/Cycles.java"
    ref_java = EXPERIMENT_DIR / "CycleReference.java"

    t_javac = time.monotonic()
    run_cmd(
        [
            "javac",
            "-proc:none",
            "-parameters",
            "-g",
            "-d",
            str(classes_dir),
            str(ref_java),
            str(whole_java),
            str(cycles_java),
        ],
        env=env,
        capped=cap_enforced,
    )
    javac_seconds = round(time.monotonic() - t_javac, 3)

    selftest_out = json.loads(
        run_cmd(
            ["java", "-Xmx256m", "-cp", str(classes_dir), "CycleReference", "selftest"],
            env=env,
            capped=cap_enforced,
        ).stdout
    )
    rustc_version = run_cmd(["rustc", "--version"], env=env, capped=False).stdout.strip()
    javac_proc = run_cmd(["javac", "-version"], env=env, capped=False)
    javac_version = javac_proc.stdout.strip() or javac_proc.stderr.strip()

    # 3. Build deterministic input sample (451 inputs) + seeded-only subset (256 inputs).
    sample = build_deterministic_sample()
    inputs_file = run_scratch / "inputs_all.txt"
    inputs_file.write_text("".join(f"{x}\n" for x in sample["inputs"]), encoding="utf-8")
    seeded_only_file = run_scratch / "inputs_seeded_only.txt"
    seeded_only_file.write_text(
        "".join(f"{x}\n" for x in sample["seeded_only_inputs"]), encoding="utf-8"
    )

    # Always run lightweight JVM-only reference & Whole/Cycles direct bytecode observations (<0.3s).
    ref_only_off0 = json.loads(
        run_cmd(
            [
                "java",
                "-Xmx256m",
                "-cp",
                str(classes_dir),
                "CycleReference",
                "reference",
                "--width",
                "64",
                "--size",
                "3",
                "--unit-size",
                "2",
                "--unit-const",
                "0",
                "--offset",
                "0",
                "--inputs-file",
                str(inputs_file),
            ],
            env=env,
            capped=cap_enforced,
        ).stdout
    )
    ref_only_off_max = json.loads(
        run_cmd(
            [
                "java",
                "-Xmx256m",
                "-cp",
                str(classes_dir),
                "CycleReference",
                "reference",
                "--width",
                "64",
                "--size",
                "3",
                "--unit-size",
                "2",
                "--unit-const",
                "0",
                "--offset",
                str(I64_MAX),
                "--inputs-file",
                str(inputs_file),
            ],
            env=env,
            capped=cap_enforced,
        ).stdout
    )
    jvm_only_caller = json.loads(
        run_cmd(
            [
                "java",
                "-Xmx256m",
                "-cp",
                str(classes_dir),
                "CycleReference",
                "caller",
                "--whole-class",
                str(classes_dir / "Whole.class"),
                "--cycles-class",
                str(classes_dir / "Cycles.class"),
            ],
            env=env,
            capped=cap_enforced,
        ).stdout
    )

    tracked_sources = [
        "lib/src/bmc/bits/cycles.rs",
        "lib/src/bmc/cycles.rs",
        "lib/src/bmc/bits/bounds.rs",
        "lib/src/bmc/sums.rs",
        "lib/src/bmc/bits.rs",
        "lib/tests/fixtures/arithmetic/Whole.java",
        "lib/tests/fixtures/arithmetic/Cycles.java",
        "lib/Cargo.toml",
        "lib/Cargo.lock",
        "verification/experiments/lean-trial-jvm/CycleReference.java",
        "verification/experiments/lean-trial-jvm/probe_driver.rs",
        "verification/experiments/lean-trial-jvm/run_trial.py",
        "verification/experiments/lean-trial-jvm/check_trial.py",
    ]
    source_sha256 = {rel: sha256_file(REPO_ROOT / rel) for rel in tracked_sources}

    # STRICT CAP GATE: Never execute Cargo/SAT probes without an enforced 4 GiB no-swap cgroup cap!
    if not cap_enforced:
        clean_tree_sha = tree_manifest_sha256(REPO_ROOT / "lib")
        open_classification = {
            "category": "INCONCLUSIVE_RUN",
            "subkind": "unavailable_4g_cgroup_scope",
            "reason": (
                "Refused to run Cargo/SAT probe without an enforced 4 GiB no-swap cgroup cap "
                "(systemd user bus unavailable in this container sandbox and enclosing cgroup "
                "memory.max is unlimited). Run under REQUIRED_CAPPED_INVOCATION."
            ),
        }
        open_doc: dict[str, Any] = {
            "schema": "lean-trial-jvm/v2",
            "question": "Q118",
            "trial": "lean/trial-jvm",
            "probe_status": "OPEN_UNAVAILABLE_4G_CGROUP_SCOPE",
            "probe_classification": open_classification,
            "required_capped_invocation": REQUIRED_CAPPED_INVOCATION,
            "revision_equivalence": rev_check,
            "evidence_lock": {
                "common_trial_revision": TRIAL_REVISION,
                "workspace_base_revision": rev_check["workspace_head"],
                "checkout_lib_tree_sha256": clean_tree_sha,
                "source_sha256": source_sha256,
                "compiled_class_sha256": {
                    "Whole.class": jvm_only_caller["classes"]["Whole"]["loaded_sha256"],
                    "Cycles.class": jvm_only_caller["classes"]["Cycles"]["loaded_sha256"],
                    "CycleReference.class": sha256_file(classes_dir / "CycleReference.class"),
                },
                "tools": {
                    "rustc": rustc_version,
                    "javac": javac_version,
                    "jdk": selftest_out["jdk"],
                    "java_runtime_version": selftest_out["jdk"]["java_runtime_version"],
                    "sat_solver": "CaDiCaL 1.9.5 (bundled; probe deferred until 4G cgroup scope)",
                },
                "sample_sha256": sample["inputs_sha256"],
                "sample_seed": sample["seed_hex"],
            },
            "sample": {
                "seed_hex": sample["seed_hex"],
                "selection_rule": sample["selection_rule"],
                "strata_counts": sample["strata_counts"],
                "seeded_mode_counts": sample["seeded_mode_counts"],
                "total_unique_inputs": sample["total_unique_inputs"],
                "inputs_sha256": sample["inputs_sha256"],
                "sampling_bounds": sampling_bounds(
                    sample["total_unique_inputs"], SEEDED_RANDOM_COUNT
                ),
            },
            "jvm_reference_only": {
                "offset_0": ref_only_off0,
                "offset_i64_max": ref_only_off_max,
                "caller_observations": {
                    "jdk": jvm_only_caller["jdk"],
                    "classes": jvm_only_caller["classes"],
                    "whole_three_point_check": jvm_only_caller["whole_three_point_check"],
                    "cycles_guard_control": jvm_only_caller["cycles_guard_control"],
                },
            },
            "costs": {
                "execution_cap": cap_info,
                "total_suite_wall_seconds": round(time.monotonic() - overall_start, 3),
                "javac_seconds": javac_seconds,
                "peak_rss_mib": peak_rss_mib(),
            },
        }
        fresh_check = verify_evidence_freshness(open_doc)
        stale_after_jdk_change = verify_evidence_freshness(
            open_doc, jdk_runtime_override="21.0.13+9-LTS"
        )
        open_doc["evidence_lifecycle"] = {
            "on_current_checkout": fresh_check,
            "after_jdk_version_change": stale_after_jdk_change,
            "recheck_triggers": [
                "Any SHA-256 change to lib/src/bmc/bits/cycles.rs, lib/src/bmc/cycles.rs, lib/src/bmc/bits/bounds.rs, lib/src/bmc/sums.rs, or lib/src/bmc/bits.rs",
                "Any SHA-256 change to lib/Cargo.toml, lib/Cargo.lock, Whole.java, Cycles.java, CycleReference.java, probe_driver.rs, run_trial.py, or check_trial.py",
                "Any live change in JAVA_RUNTIME_VERSION, rustc --version, or compiled Whole.class / Cycles.class SHA-256",
            ],
        }
        out_json_path.parent.mkdir(parents=True, exist_ok=True)
        out_json_path.write_text(json.dumps(open_doc, indent=2) + "\n", encoding="utf-8")
        return open_doc

    work_lib = base / "work" / "lib"
    build_timings: dict[str, float] = {"javac_seconds": javac_seconds}

    # -------------------------------------------------------------------------
    # Build 1: Untouched `cycles.rs` (`cycles.rs` byte-for-byte production),
    # building both `jvmcontract` CLI and `trial_jvm_probe` in one Cargo pass.
    # -------------------------------------------------------------------------
    clean_tree_sha = tree_manifest_sha256(REPO_ROOT / "lib")
    stage1a_meta = stage_disposable_lib(work_lib, with_probe=True, cycles_mode="unmodified")
    assert stage1a_meta["cycles_rs_sha256"] == sha256_file(REPO_ROOT / "lib/src/bmc/bits/cycles.rs")
    b1_bins, b1a_sec = cargo_build_bins(
        work_lib, isolated_target_dir, ["jvmcontract", "trial_jvm_probe"], env
    )
    jvmcontract_bin = b1_bins["jvmcontract"]
    probe_bin = b1_bins["trial_jvm_probe"]
    build_timings["build1_untouched_cycles_cli_and_probe_seconds"] = b1a_sec
    unmodified_cli_sha256 = sha256_file(jvmcontract_bin)

    cli_up_out = json.loads(
        run_cmd(
            [
                str(jvmcontract_bin),
                "prove",
                "Whole#upToTwelve",
                "--classes",
                str(classes_dir),
                "--assume",
                "true",
                "--assert",
                "result",
                "--work",
                str(run_scratch / "cli-work-up"),
                "--engine",
                "native",
                "--gaps",
                "strict",
                "--timeout",
                "20",
                "--json",
            ],
            env=env,
        ).stdout
    )[0]

    tr_dir = run_scratch / "cli-transcripts"
    tr_dir.mkdir(parents=True, exist_ok=True)
    env_with_tr = {**env, "JVMCONTRACT_TRANSCRIPTS": str(tr_dir)}
    cli_up_tr_out = json.loads(
        run_cmd(
            [
                str(jvmcontract_bin),
                "prove",
                "Whole#upToTwelve",
                "--classes",
                str(classes_dir),
                "--assume",
                "true",
                "--assert",
                "result",
                "--work",
                str(run_scratch / "cli-work-up-tr"),
                "--engine",
                "native",
                "--gaps",
                "strict",
                "--timeout",
                "20",
                "--json",
            ],
            env=env_with_tr,
            allow_nonzero=True,
        ).stdout
    )[0]

    prod_untouched_off0 = run_direct_comparison(
        probe_bin=probe_bin,
        classes_dir=classes_dir,
        inputs_file=inputs_file,
        scratch_dir=run_scratch,
        tag="prod_untouched_offset_0",
        offset=0,
        expected_branch="ordinary_direct",
        env=env,
        with_transcript=True,
    )
    prod_untouched_off_max = run_direct_comparison(
        probe_bin=probe_bin,
        classes_dir=classes_dir,
        inputs_file=inputs_file,
        scratch_dir=run_scratch,
        tag="prod_untouched_offset_max",
        offset=I64_MAX,
        expected_branch="fallback_zero_origin",
        env=env,
        with_transcript=True,
    )

    # Measure isolated runtime & peak RSS of a warm repeat run (Rust probe + real JVM reference, no Cargo build).
    warm_dir = run_scratch / "runs" / "prod_untouched_offset_max"
    rust_probe_sec, rust_probe_rss_mib = measure_command_peak_rss_mib(
        [
            str(probe_bin),
            "direct",
            "--width",
            "64",
            "--size",
            "3",
            "--unit-size",
            "2",
            "--unit-const",
            "0",
            "--offset",
            str(I64_MAX),
            "--candidates-file",
            str(warm_dir / "candidates.tsv"),
            "--out-tsv",
            str(run_scratch / "warm_probe.tsv"),
            "--out-meta",
            str(run_scratch / "warm_meta.json"),
            "--check-uniqueness",
        ],
        env=env,
    )
    jvm_ref_sec, jvm_ref_rss_mib = measure_command_peak_rss_mib(
        [
            "java",
            "-cp",
            str(classes_dir),
            "CycleReference",
            "reference",
            "--width",
            "64",
            "--size",
            "3",
            "--unit-size",
            "2",
            "--unit-const",
            "0",
            "--offset",
            str(I64_MAX),
            "--inputs-file",
            str(inputs_file),
            "--rust-tsv",
            str(run_scratch / "warm_probe.tsv"),
        ],
        env=env,
    )

    t_repeat = time.monotonic()
    _ = run_direct_comparison(
        probe_bin=probe_bin,
        classes_dir=classes_dir,
        inputs_file=inputs_file,
        scratch_dir=run_scratch,
        tag="prod_warm_repeat_offset_0",
        offset=0,
        expected_branch="ordinary_direct",
        env=env,
    )
    _ = run_direct_comparison(
        probe_bin=probe_bin,
        classes_dir=classes_dir,
        inputs_file=inputs_file,
        scratch_dir=run_scratch,
        tag="prod_warm_repeat_offset_max",
        offset=I64_MAX,
        expected_branch="fallback_zero_origin",
        env=env,
    )
    warm_repeat_direct_seconds = round(time.monotonic() - t_repeat, 3)

    # Synthetic classifier & sparse-fault controls on untouched-cycles probe:
    ctrl_unconfirmed = run_direct_comparison(
        probe_bin=probe_bin,
        classes_dir=classes_dir,
        inputs_file=inputs_file,
        scratch_dir=run_scratch,
        tag="control_unconfirmed_candidate_only",
        offset=I64_MAX,
        expected_branch="fallback_zero_origin",
        env=env,
        check_uniqueness=False,
        candidate_only=True,
        exclude_point=-1,
    )
    ctrl_inconclusive = run_direct_comparison(
        probe_bin=probe_bin,
        classes_dir=classes_dir,
        inputs_file=inputs_file,
        scratch_dir=run_scratch,
        tag="control_inconclusive_zero_conflict_budget",
        offset=0,
        expected_branch="ordinary_direct",
        env=env,
        check_uniqueness=False,
        conflict_budget=0,
    )
    ctrl_unsampled = run_direct_comparison(
        probe_bin=probe_bin,
        classes_dir=classes_dir,
        inputs_file=inputs_file,
        scratch_dir=run_scratch,
        tag="control_exclude_unsampled_point",
        offset=I64_MAX,
        expected_branch="fallback_zero_origin",
        env=env,
        check_uniqueness=False,
        exclude_point=UNSAMPLED_CONTROL_POINT,
    )

    # Also test CycleReference's contradiction detector explicitly on a synthetic 1-row corrupted TSV
    # (`cand_ok=1, cand_word=-1, sat_status=UNSAT` at x=-1, off=0 — reviewer lc-r-5's exact case!).
    contra_dir = run_scratch / "runs" / "control_contradiction_cand_ok_sat_unsat"
    contra_dir.mkdir(parents=True, exist_ok=True)
    contra_inputs = contra_dir / "inputs.txt"
    contra_tsv = contra_dir / "rust.tsv"
    contra_inputs.write_text("-1\n", encoding="utf-8")
    contra_tsv.write_text(
        "-1\t1\t-1\tUNSAT\t0\t0\t0\t0\tNOT_CHECKED\t0\t0\t-1537228672809129302\t1537228672809129301\n",
        encoding="utf-8",
    )
    contra_jvm = json.loads(
        run_cmd(
            [
                "java",
                "-cp",
                str(classes_dir),
                "CycleReference",
                "reference",
                "--width",
                "64",
                "--size",
                "3",
                "--unit-size",
                "2",
                "--unit-const",
                "0",
                "--offset",
                "0",
                "--inputs-file",
                str(contra_inputs),
                "--rust-tsv",
                str(contra_tsv),
            ],
            env=env,
        ).stdout
    )
    ctrl_contradiction = {
        "tag": "control_contradiction_cand_ok_sat_unsat",
        "jvm_reference": contra_jvm,
        "classification": classify_direct_run(
            expected_branch="ordinary_direct",
            rust_meta={"total_inputs": 1, "unknown_count": 0, "observed_branch": "ordinary_direct"},
            jvm_ref=contra_jvm,
        ),
    }

    # -------------------------------------------------------------------------
    # Build 2: Branch-traced & control `cycles.rs` (`record_cycled_trace` hook +
    # opt-in `TRIAL_JVM_EXCLUDE_MINUS_ONE=1` control).
    # -------------------------------------------------------------------------
    stage1b_meta = stage_disposable_lib(
        work_lib, with_probe=True, cycles_mode="traced_and_controls"
    )
    b2_bins, b1b_sec = cargo_build_bins(work_lib, isolated_target_dir, ["trial_jvm_probe"], env)
    probe_traced_bin = b2_bins["trial_jvm_probe"]
    build_timings["build2_traced_and_controls_probe_seconds"] = b1b_sec

    prod_traced_off0 = run_direct_comparison(
        probe_bin=probe_traced_bin,
        classes_dir=classes_dir,
        inputs_file=inputs_file,
        scratch_dir=run_scratch,
        tag="prod_traced_offset_0",
        offset=0,
        expected_branch="ordinary_direct",
        env=env,
    )
    prod_traced_off_max = run_direct_comparison(
        probe_bin=probe_traced_bin,
        classes_dir=classes_dir,
        inputs_file=inputs_file,
        scratch_dir=run_scratch,
        tag="prod_traced_offset_max",
        offset=I64_MAX,
        expected_branch="fallback_zero_origin",
        env=env,
    )
    for u, tr in [
        (prod_untouched_off0["rust_probe"], prod_traced_off0["rust_probe"]),
        (prod_untouched_off_max["rust_probe"], prod_traced_off_max["rust_probe"]),
    ]:
        assert (u["variables"], u["clauses"], u["sat_count"], u["unsat_count"]) == (
            tr["variables"],
            tr["clauses"],
            tr["sat_count"],
            tr["unsat_count"],
        ), "branch trace instrumentation altered circuit or solver counts"

    whole_points = [
        (-2_400_001, "at_-2400001", True, True),
        (-2_400_000, "at_-2400000", True, False),
        (-1, "at_-1", True, False),
    ]
    prod_caller_checks: list[dict[str, Any]] = []
    prod_caller_checks.append(
        run_probe_caller(
            probe_bin=probe_traced_bin,
            classes_dir=classes_dir,
            scratch_dir=run_scratch,
            label="prod_whole_upToTwelve_all",
            target="Whole#upToTwelve",
            assume="true",
            assert_expr="result",
            claim_spec="result",
            guard_id="true",
            expected_verdict="verified",
            expect_cycles_engaged=True,
            env=env,
        )
    )
    prod_caller_checks.append(
        run_probe_caller(
            probe_bin=probe_traced_bin,
            classes_dir=classes_dir,
            scratch_dir=run_scratch,
            label="prod_whole_twelveIsLater_all",
            target="Whole#twelveIsLater",
            assume="true",
            assert_expr="result",
            claim_spec="result",
            guard_id="true",
            expected_verdict="violation",
            expect_cycles_engaged=True,
            env=env,
        )
    )
    prod_caller_checks.append(
        run_probe_caller(
            probe_bin=probe_traced_bin,
            classes_dir=classes_dir,
            scratch_dir=run_scratch,
            label="prod_whole_twelveIsLater_years_0_9999",
            target="Whole#twelveIsLater",
            assume="millis >= -62167219200000L && millis <= 253402300799999L",
            assert_expr="result",
            claim_spec="result",
            guard_id="years_0_to_9999",
            expected_verdict="violation",
            expect_cycles_engaged=True,
            env=env,
        )
    )

    for millis, gid, exp_up, exp_twelve in whole_points:
        for m_name, exp_val in [("upToTwelve", exp_up), ("twelveIsLater", exp_twelve)]:
            val_lit = "true" if exp_val else "false"
            prod_caller_checks.append(
                run_probe_caller(
                    probe_bin=probe_traced_bin,
                    classes_dir=classes_dir,
                    scratch_dir=run_scratch,
                    label=f"prod_{m_name}_matches_jvm_{gid}",
                    target=f"Whole#{m_name}",
                    assume="true",
                    assert_expr=f"millis != {millis}L || result == {val_lit}",
                    claim_spec=f"millis_ne_or_eq:{millis}:{val_lit}",
                    guard_id="true",
                    expected_verdict="verified",
                    expect_cycles_engaged=True,
                    env=env,
                )
            )
            prod_caller_checks.append(
                run_probe_caller(
                    probe_bin=probe_traced_bin,
                    classes_dir=classes_dir,
                    scratch_dir=run_scratch,
                    label=f"prod_{m_name}_reaches_jvm_{gid}",
                    target=f"Whole#{m_name}",
                    assume="true",
                    assert_expr=f"millis != {millis}L || result != {val_lit}",
                    claim_spec=f"millis_ne_or_ne:{millis}:{val_lit}",
                    guard_id="true",
                    expected_verdict="violation",
                    expect_cycles_engaged=True,
                    env=env,
                )
            )

    prod_caller_checks.append(
        run_probe_caller(
            probe_bin=probe_traced_bin,
            classes_dir=classes_dir,
            scratch_dir=run_scratch,
            label="prod_narrow_guard_bypasses_cycles_at_-2400000",
            target="Whole#twelveIsLater",
            assume="millis == -2400000L",
            assert_expr="result",
            claim_spec="result",
            guard_id="at_-2400000",
            expected_verdict="violation",
            expect_cycles_engaged=True,
            env=env,
        )
    )
    prod_caller_checks.append(
        run_probe_caller(
            probe_bin=probe_traced_bin,
            classes_dir=classes_dir,
            scratch_dir=run_scratch,
            label="prod_cycles_roundedLessOn_lt_1095",
            target="Cycles#roundedLessOn",
            assume="day >= 0 && day <= 2305843009213693951L && inCycle >= 0 && inCycle < 1095 && day % 1461 == inCycle",
            assert_expr="result",
            claim_spec="result",
            guard_id="lt_1095",
            expected_verdict="verified",
            expect_cycles_engaged=True,
            env=env,
        )
    )
    prod_caller_checks.append(
        run_probe_caller(
            probe_bin=probe_traced_bin,
            classes_dir=classes_dir,
            scratch_dir=run_scratch,
            label="prod_cycles_roundedLessOn_lt_1096",
            target="Cycles#roundedLessOn",
            assume="day >= 0 && day <= 2305843009213693951L && inCycle >= 0 && inCycle < 1096 && day % 1461 == inCycle",
            assert_expr="result",
            claim_spec="result",
            guard_id="lt_1096",
            expected_verdict="violation",
            expect_cycles_engaged=True,
            env=env,
        )
    )

    # Run the source-level `-1` exclusion controls on Build 2 before moving to Build 3,
    # avoiding an unnecessary 4th Cargo recompile while exercising the exact source-level
    # `-1` exclusion inside `Blaster::cycled` on both direct requests and `Whole.java`!
    env_minus_one = {**env, "TRIAL_JVM_EXCLUDE_MINUS_ONE": "1"}
    minus_one_full_sample = run_direct_comparison(
        probe_bin=probe_traced_bin,
        classes_dir=classes_dir,
        inputs_file=inputs_file,
        scratch_dir=run_scratch,
        tag="control_exclude_minus_one_full_sample",
        offset=I64_MAX,
        expected_branch="fallback_zero_origin",
        env=env_minus_one,
        check_uniqueness=False,
    )
    minus_one_seeded_only = run_direct_comparison(
        probe_bin=probe_traced_bin,
        classes_dir=classes_dir,
        inputs_file=seeded_only_file,
        scratch_dir=run_scratch,
        tag="control_exclude_minus_one_seeded_only",
        offset=I64_MAX,
        expected_branch="fallback_zero_origin",
        env=env_minus_one,
        check_uniqueness=False,
    )
    minus_one_whole_unpinned = run_probe_caller(
        probe_bin=probe_traced_bin,
        classes_dir=classes_dir,
        scratch_dir=run_scratch,
        label="minus_one_whole_twelveIsLater_unpinned",
        target="Whole#twelveIsLater",
        assume="true",
        assert_expr="result",
        claim_spec="result",
        guard_id="true",
        expected_verdict="violation",
        expect_cycles_engaged=True,
        env=env_minus_one,
    )
    minus_one_whole_pinned = run_probe_caller(
        probe_bin=probe_traced_bin,
        classes_dir=classes_dir,
        scratch_dir=run_scratch,
        label="minus_one_whole_twelveIsLater_pinned_at_-1",
        target="Whole#twelveIsLater",
        assume="true",
        assert_expr="millis != -1L || result != false",
        claim_spec="millis_ne_or_ne:-1:false",
        guard_id="true",
        expected_verdict="violation",
        expect_cycles_engaged=True,
        env=env_minus_one,
    )

    # -------------------------------------------------------------------------
    # Build 3: Isolated Primary Mutation — remove ONLY `|| !within((origin, origin), all(width))`
    # from `cycles.rs` (zero trace or control edits in `cycles.rs`).
    # -------------------------------------------------------------------------
    stage2_meta = stage_disposable_lib(
        work_lib, with_probe=True, cycles_mode="mutated_no_origin_guard"
    )
    mutated_cycles_copy = run_scratch / "mutated_no_origin_guard_cycles.rs"
    shutil.copyfile(work_lib / "src/bmc/bits/cycles.rs", mutated_cycles_copy)
    b3_bins, b2_sec = cargo_build_bins(work_lib, isolated_target_dir, ["trial_jvm_probe"], env)
    probe_mut_bin = b3_bins["trial_jvm_probe"]
    build_timings["build3_mutated_no_origin_guard_seconds"] = b2_sec

    mut_off0 = run_direct_comparison(
        probe_bin=probe_mut_bin,
        classes_dir=classes_dir,
        inputs_file=inputs_file,
        scratch_dir=run_scratch,
        tag="mutated_no_origin_guard_offset_0",
        offset=0,
        expected_branch="ordinary_direct",
        env=env,
    )
    mut_off_max = run_direct_comparison(
        probe_bin=probe_mut_bin,
        classes_dir=classes_dir,
        inputs_file=inputs_file,
        scratch_dir=run_scratch,
        tag="mutated_no_origin_guard_offset_max",
        offset=I64_MAX,
        expected_branch="fallback_zero_origin",
        env=env,
    )

    mut_caller_checks: list[dict[str, Any]] = []
    mut_caller_checks.append(
        run_probe_caller(
            probe_bin=probe_mut_bin,
            classes_dir=classes_dir,
            scratch_dir=run_scratch,
            label="mut_whole_upToTwelve_all",
            target="Whole#upToTwelve",
            assume="true",
            assert_expr="result",
            claim_spec="result",
            guard_id="true",
            expected_verdict="verified",
            expect_cycles_engaged=True,
            env=env,
        )
    )
    mut_caller_checks.append(
        run_probe_caller(
            probe_bin=probe_mut_bin,
            classes_dir=classes_dir,
            scratch_dir=run_scratch,
            label="mut_whole_twelveIsLater_all",
            target="Whole#twelveIsLater",
            assume="true",
            assert_expr="result",
            claim_spec="result",
            guard_id="true",
            expected_verdict="violation",
            expect_cycles_engaged=True,
            env=env,
        )
    )
    mut_caller_checks.append(
        run_probe_caller(
            probe_bin=probe_mut_bin,
            classes_dir=classes_dir,
            scratch_dir=run_scratch,
            label="mut_whole_twelveIsLater_years_0_9999",
            target="Whole#twelveIsLater",
            assume="millis >= -62167219200000L && millis <= 253402300799999L",
            assert_expr="result",
            claim_spec="result",
            guard_id="years_0_to_9999",
            expected_verdict="violation",
            expect_cycles_engaged=True,
            env=env,
        )
    )
    for millis, gid, exp_up, exp_twelve in whole_points:
        val_lit = "true" if exp_twelve else "false"
        mut_caller_checks.append(
            run_probe_caller(
                probe_bin=probe_mut_bin,
                classes_dir=classes_dir,
                scratch_dir=run_scratch,
                label=f"mut_twelveIsLater_reaches_jvm_{gid}",
                target="Whole#twelveIsLater",
                assume="true",
                assert_expr=f"millis != {millis}L || result != {val_lit}",
                claim_spec=f"millis_ne_or_ne:{millis}:{val_lit}",
                guard_id="true",
                expected_verdict="violation",
                expect_cycles_engaged=True,
                env=env,
            )
        )
    mut_caller_checks.append(
        run_probe_caller(
            probe_bin=probe_mut_bin,
            classes_dir=classes_dir,
            scratch_dir=run_scratch,
            label="mut_narrow_guard_bypasses_cycles_at_-2400000",
            target="Whole#twelveIsLater",
            assume="millis == -2400000L",
            assert_expr="result",
            claim_spec="result",
            guard_id="at_-2400000",
            expected_verdict="violation",
            expect_cycles_engaged=True,
            env=env,
        )
    )

    # Restore work_lib back to unmodified production afterwards so scratch stays clean.
    stage_disposable_lib(work_lib, with_probe=False, cycles_mode="unmodified")

    # -------------------------------------------------------------------------
    # Replay EVERY complete counterexample witness (BOTH shrunk `witness_args`
    # AND unshrunk `found_witness_args`) on the REAL JVM (`CycleReference caller`).
    # -------------------------------------------------------------------------
    witness_lines: list[str] = []
    all_caller_runs = prod_caller_checks + mut_caller_checks + [
        minus_one_whole_unpinned,
        minus_one_whole_pinned,
    ]
    for c in all_caller_runs:
        if c["verdict"] != "violation":
            continue
        cls_name, method_name = c["target"].split("#", 1)
        gid = c["guard_id"]
        cspec = c["claim_spec"]
        for role, args in [
            ("shrunk", c.get("witness_args") or []),
            ("found_unshrunk", c.get("found_witness_args") or []),
        ]:
            if not args:
                continue
            arg_cols = "\t".join(args)
            witness_lines.append(
                f"{c['label']}\t{role}\t{cls_name}\t{method_name}\t{gid}\t{cspec}\t{arg_cols}\n"
            )

    witnesses_file = run_scratch / "witnesses.tsv"
    witnesses_file.write_text("".join(witness_lines), encoding="utf-8")

    t_jvm_caller = time.monotonic()
    jvm_caller_out = json.loads(
        run_cmd(
            [
                "java",
                "-cp",
                str(classes_dir),
                "CycleReference",
                "caller",
                "--whole-class",
                str(classes_dir / "Whole.class"),
                "--cycles-class",
                str(classes_dir / "Cycles.class"),
                "--witnesses-file",
                str(witnesses_file),
            ],
            env=env,
        ).stdout
    )
    jvm_caller_seconds = round(time.monotonic() - t_jvm_caller, 3)

    jvm_replays: dict[tuple[str, str], dict[str, Any]] = {
        (r["label"], r["witness_role"]): r for r in jvm_caller_out["witness_replays"]
    }
    for c in all_caller_runs:
        rep_shrunk = jvm_replays.get((c["label"], "shrunk"))
        rep_found = jvm_replays.get((c["label"], "found_unshrunk"))
        c["real_jvm_replay"] = rep_shrunk
        c["real_jvm_found_replay"] = rep_found
        jvm_shrunk_refutes = (
            bool(rep_shrunk["jvm_refutes_full_claim"]) if rep_shrunk is not None else None
        )
        jvm_found_refutes = (
            bool(rep_found["jvm_refutes_full_claim"]) if rep_found is not None else None
        )
        c["classification"] = classify_caller_run(
            expected_verdict=c["expected_verdict"],
            expect_cycles_engaged=c["expect_cycles_engaged"],
            caller_result=c,
            jvm_witness_refutes=jvm_shrunk_refutes,
            jvm_found_witness_refutes=jvm_found_refutes,
        )

    cli_transcript_control = {
        "without_transcript_cycles": (cli_up_out.get("search") or {})
        .get("native", {})
        .get("cycles", []),
        "with_transcript_cycles": (cli_up_tr_out.get("search") or {})
        .get("native", {})
        .get("cycles", []),
        "without_transcript_verdict": cli_up_out["verdict"],
        "with_transcript_verdict": cli_up_tr_out["verdict"],
        "classification_with_transcript": classify_caller_run(
            expected_verdict="verified",
            expect_cycles_engaged=True,
            caller_result={
                "verdict": cli_up_tr_out["verdict"],
                "vacuous": cli_up_tr_out.get("vacuous"),
                "refused": cli_up_tr_out.get("refused"),
                "problem": cli_up_tr_out.get("problem"),
                "native": (cli_up_tr_out.get("search") or {}).get("native") or {},
            },
            transcript_enabled=True,
        ),
    }

    total_wall_seconds = round(time.monotonic() - overall_start, 3)
    build_and_suite_peak_rss_mib = peak_rss_mib()

    results_doc: dict[str, Any] = {
        "schema": "lean-trial-jvm/v2",
        "question": "Q118",
        "trial": "lean/trial-jvm",
        "probe_status": "COMPLETE",
        "revision_equivalence": rev_check,
        "evidence_lock": {
            "common_trial_revision": TRIAL_REVISION,
            "workspace_base_revision": rev_check["workspace_head"],
            "checkout_lib_tree_sha256": clean_tree_sha,
            "source_sha256": source_sha256,
            "compiled_class_sha256": {
                "Whole.class": jvm_caller_out["classes"]["Whole"]["loaded_sha256"],
                "Cycles.class": jvm_caller_out["classes"]["Cycles"]["loaded_sha256"],
                "CycleReference.class": sha256_file(classes_dir / "CycleReference.class"),
            },
            "disposable_build_sha256": {
                "jvmcontract_cli_with_untouched_cycles_rs": unmodified_cli_sha256,
                "build1_untouched_cycles_rs": stage1a_meta["cycles_rs_sha256"],
                "build2_traced_and_controls_cycles_rs": stage1b_meta["cycles_rs_sha256"],
                "build3_mutated_no_origin_guard_cycles_rs": stage2_meta["cycles_rs_sha256"],
            },
            "tools": {
                "rustc": rustc_version,
                "javac": javac_version,
                "jdk": selftest_out["jdk"],
                "java_runtime_version": selftest_out["jdk"]["java_runtime_version"],
                "sat_solver": prod_untouched_off0["rust_probe"]["solver"],
            },
            "sample_sha256": sample["inputs_sha256"],
            "sample_seed": sample["seed_hex"],
        },
        "sample": {
            "seed_hex": sample["seed_hex"],
            "selection_rule": sample["selection_rule"],
            "strata_counts": sample["strata_counts"],
            "seeded_mode_counts": sample["seeded_mode_counts"],
            "total_unique_inputs": sample["total_unique_inputs"],
            "inputs_sha256": sample["inputs_sha256"],
            "sampling_bounds": sampling_bounds(sample["total_unique_inputs"], SEEDED_RANDOM_COUNT),
        },
        "direct_comparison": {
            "production_untouched_cycles_rs": {
                "offset_0": prod_untouched_off0,
                "offset_i64_max": prod_untouched_off_max,
            },
            "production_traced_cycles_rs": {
                "offset_0": prod_traced_off0,
                "offset_i64_max": prod_traced_off_max,
            },
            "mutated_no_origin_guard": {
                "offset_0": mut_off0,
                "offset_i64_max": mut_off_max,
            },
        },
        "caller_comparison": {
            "jvm_direct_observations": {
                "jdk": jvm_caller_out["jdk"],
                "classes": jvm_caller_out["classes"],
                "whole_three_point_check": jvm_caller_out["whole_three_point_check"],
                "cycles_guard_control": jvm_caller_out["cycles_guard_control"],
            },
            "unmodified_cli_transcript_control": cli_transcript_control,
            "production_checks": prod_caller_checks,
            "mutated_no_origin_guard_checks": mut_caller_checks,
        },
        "distinguishing_controls": {
            "exclude_minus_one_full_sample": minus_one_full_sample,
            "exclude_minus_one_seeded_only_blind_spot": minus_one_seeded_only,
            "exclude_minus_one_whole_unpinned_survives": minus_one_whole_unpinned,
            "exclude_minus_one_whole_pinned_caught": minus_one_whole_pinned,
            "exclude_unsampled_point_blind_spot": ctrl_unsampled,
            "unconfirmed_candidate_only_loss": ctrl_unconfirmed,
            "inconclusive_zero_conflict_budget": ctrl_inconclusive,
            "contradiction_cand_ok_sat_unsat": ctrl_contradiction,
        },
        "costs": {
            "execution_cap": cap_info,
            "total_suite_wall_seconds": total_wall_seconds,
            "warm_repeat_direct_both_requests_seconds": warm_repeat_direct_seconds,
            "warm_single_request_rust_probe_seconds": rust_probe_sec,
            "warm_single_request_rust_probe_peak_rss_mib": rust_probe_rss_mib,
            "warm_single_request_jvm_reference_seconds": jvm_ref_sec,
            "warm_single_request_jvm_reference_peak_rss_mib": jvm_ref_rss_mib,
            "jvm_caller_and_witness_replay_seconds": jvm_caller_seconds,
            "build_and_link_peak_rss_mib": build_and_suite_peak_rss_mib,
            "builds": build_timings,
        },
    }

    fresh_check = verify_evidence_freshness(results_doc)
    stale_after_cycles_edit = verify_evidence_freshness(
        results_doc,
        file_overrides={"lib/src/bmc/bits/cycles.rs": mutated_cycles_copy},
    )
    stale_after_jdk_change = verify_evidence_freshness(
        results_doc,
        jdk_runtime_override="21.0.13+9-LTS",
    )
    assert fresh_check["status"] == "FRESH"
    assert stale_after_cycles_edit["status"] == "STALE_EVIDENCE"
    assert stale_after_jdk_change["status"] == "STALE_EVIDENCE"

    results_doc["evidence_lifecycle"] = {
        "on_current_checkout": fresh_check,
        "after_cycles_rs_change": stale_after_cycles_edit,
        "after_jdk_version_change": stale_after_jdk_change,
        "recheck_triggers": [
            "Any SHA-256 change to lib/src/bmc/bits/cycles.rs, lib/src/bmc/cycles.rs, lib/src/bmc/bits/bounds.rs, lib/src/bmc/sums.rs, or lib/src/bmc/bits.rs",
            "Any SHA-256 change to lib/Cargo.toml, lib/Cargo.lock, Whole.java, Cycles.java, CycleReference.java, probe_driver.rs, run_trial.py, or check_trial.py",
            "Any live change in JAVA_RUNTIME_VERSION, rustc --version, or compiled Whole.class / Cycles.class SHA-256",
        ],
    }

    lib_diff = run_cmd(["git", "status", "--porcelain", "--", "lib"], cwd=REPO_ROOT).stdout.strip()
    assert lib_diff == "", f"lib/ in checkout was unexpectedly modified:\n{lib_diff}"

    out_json_path.parent.mkdir(parents=True, exist_ok=True)
    out_json_path.write_text(json.dumps(results_doc, indent=2) + "\n", encoding="utf-8")
    return results_doc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        type=Path,
        default=EXPERIMENT_DIR / "results.json",
        help="Output JSON path (default: verification/experiments/lean-trial-jvm/results.json)",
    )
    parser.add_argument(
        "--verify-only",
        type=Path,
        help="Check freshness of an existing results.json against checkout sources and live JDK/rustc",
    )
    args = parser.parse_args(argv)

    if args.verify_only:
        doc = json.loads(args.verify_only.read_text(encoding="utf-8"))
        status = verify_evidence_freshness(doc, check_live_tools=True)
        print(json.dumps(status, indent=2))
        return 0 if status["status"] == "FRESH" else 1

    doc = execute_full_trial(args.out)
    if doc.get("probe_status") != "COMPLETE":
        cls = doc["probe_classification"]
        print(
            f"lean-trial-jvm stopped before Rust/SAT probe: {cls['category']} ({cls['subkind']})\n"
            f"  reason: {cls['reason']}\n"
            f"  run under 4G cap: {doc['required_capped_invocation']} --out {args.out}",
            file=sys.stderr,
        )
        return 3
    prod0 = doc["direct_comparison"]["production_untouched_cycles_rs"]["offset_0"]["classification"]
    prodm = doc["direct_comparison"]["production_untouched_cycles_rs"]["offset_i64_max"]["classification"]
    mutm = doc["direct_comparison"]["mutated_no_origin_guard"]["offset_i64_max"]["classification"]
    print(
        f"lean-trial-jvm complete in {doc['costs']['total_suite_wall_seconds']}s "
        f"(warm repeat {doc['costs']['warm_repeat_direct_both_requests_seconds']}s, "
        f"probe RSS {doc['costs']['warm_single_request_rust_probe_peak_rss_mib']} MiB, "
        f"JVM RSS {doc['costs']['warm_single_request_jvm_reference_peak_rss_mib']} MiB)"
    )
    print(f"  production offset=0       : {prod0['category']} ({prod0['subkind']})")
    print(f"  production offset=i64::MAX: {prodm['category']} ({prodm['subkind']})")
    print(f"  mutated    offset=i64::MAX: {mutm['category']} ({mutm['subkind']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
