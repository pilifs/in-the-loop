#!/usr/bin/env python3
"""Reproducible runner for Q115 (`verification/experiments/lean-trial-kani`).

Executes:
1. `cargo test --locked` equivalence cross-checks against the full 11-file bit-blasted `Blaster`.
2. Delivered Kani 0.69.0 (CBMC 6.11.0) proof harnesses sequentially (one at a time, within the
   5-minute / 4 GB inline probe budget), measuring isolated wall time and peak RSS (initial & repeat).
3. Disposable throwaway controls strictly outside the repository checkout:
   - Branch-instrumented Kani proof (`offset = 0` -> `(1, 0)` vs `offset = i64::MAX` -> `(2, 1)`).
   - Evidence invalidation / changed-digest refusal when `lib/src/bmc/bits/cycles.rs` changes.
   - Safeguard-removal mutation (`|| !within((origin, origin), all(width))` removed): semantic Kani
     failure, concrete counterexample extraction + independent integer verification, universal proof
     ruling out all `2^66` alternative `(c, p, r)` encodings, and `offset = 0` survival check.
   - Deliberate `-1` exclusion fault detection (`x = -1` extracted) and hidden-assumption `cover!` check.
   - Minimal blocker reproducers (`RandomState` `HashMap` `rustc` ICE, `Instant::now` `clock_gettime`
     unsupported C FFI) and failed-build classification control.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

INLINE_TIMEOUT_SECONDS = 300
INLINE_MAX_RSS_MIB = 4096.0
REQUIRED_SYSTEMD_WRAPPER = [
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
    "timeout",
]
FALLBACK_CHOOM_WRAPPER = [
    "choom",
    "-n",
    "500",
    "--",
    "timeout",
]
_ACTIVE_WRAPPER_PREFIX: list[str] | None = None
VALID_STAGES = frozenset({1, 2, 3, 4, 5, 6})
SAFEGUARD_SUBSTRING = " || !within((origin, origin), all(width))"
SUMS_WRAP_NEEDLE = "pub(super) fn wrap(v: i128, width: usize) -> i128 {"

MEASURED_RUNNER_CODE = r"""
import json, os, resource, subprocess, sys, time
payload = json.loads(sys.argv[1])
t0 = time.monotonic()
timed_out = False
try:
    p = subprocess.run(
        payload["cmd"],
        cwd=payload["cwd"],
        env={**os.environ, **payload.get("env", {})},
        capture_output=True,
        text=True,
        timeout=payload["timeout"] + 15,
    )
    rc = p.returncode
    if rc == 124 and payload.get("uses_timeout_bin", False):
        timed_out = True
    stdout = p.stdout
    stderr = p.stderr
except subprocess.TimeoutExpired as exc:
    timed_out = True
    rc = -9
    stdout = exc.stdout.decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
    stderr = exc.stderr.decode("utf-8", "replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
elapsed = time.monotonic() - t0
peak_rss_kib = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
print(json.dumps({
    "rc": rc,
    "timed_out": timed_out,
    "elapsed_s": round(elapsed, 3),
    "peak_rss_mib": round(peak_rss_kib / 1024.0, 2),
    "stdout": stdout,
    "stderr": stderr,
}))
"""


def detect_probe_wrapper(require_systemd_scope: bool = False) -> list[str]:
    """Selects the CLAUDE.md inline probe wrapper (`systemd-run --user --scope ... choom ... timeout`),
    falling back to `choom -n 500 -- timeout` only when user D-Bus is absent (e.g. unmounted sandbox)
    unless `require_systemd_scope` is requested.
    """
    global _ACTIVE_WRAPPER_PREFIX
    if _ACTIVE_WRAPPER_PREFIX is not None:
        return _ACTIVE_WRAPPER_PREFIX
    probe = subprocess.run(
        [*REQUIRED_SYSTEMD_WRAPPER, "5", "true"],
        capture_output=True,
        text=True,
    )
    if probe.returncode == 0:
        _ACTIVE_WRAPPER_PREFIX = list(REQUIRED_SYSTEMD_WRAPPER)
        return _ACTIVE_WRAPPER_PREFIX
    if require_systemd_scope:
        raise SystemExit(
            f"--require-systemd-scope failed: {' '.join(REQUIRED_SYSTEMD_WRAPPER)} returned "
            f"{probe.returncode}: {probe.stderr.strip()}"
        )
    fallback_probe = subprocess.run(
        [*FALLBACK_CHOOM_WRAPPER, "5", "true"],
        capture_output=True,
        text=True,
    )
    if fallback_probe.returncode == 0:
        _ACTIVE_WRAPPER_PREFIX = list(FALLBACK_CHOOM_WRAPPER)
        return _ACTIVE_WRAPPER_PREFIX
    _ACTIVE_WRAPPER_PREFIX = []
    return _ACTIVE_WRAPPER_PREFIX


def run_measured(
    cmd: list[str],
    cwd: Path,
    env: dict[str, str] | None = None,
    timeout: int = INLINE_TIMEOUT_SECONDS,
) -> dict:
    """Runs `cmd` under the active probe wrapper in an isolated child so `RUSAGE_CHILDREN` peak RSS is exact."""
    wrapper = detect_probe_wrapper()
    wrapped_cmd = [*wrapper, str(timeout), *cmd] if wrapper else cmd
    payload = json.dumps({
        "cmd": wrapped_cmd,
        "uses_timeout_bin": bool(wrapper),
        "cwd": str(cwd),
        "env": env or {},
        "timeout": timeout,
    })
    outer = subprocess.run(
        [sys.executable, "-c", MEASURED_RUNNER_CODE, payload],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(outer.stdout)


def assert_within_inline_budget(label: str, r: dict) -> None:
    if r["timed_out"]:
        raise SystemExit(f"{label} exceeded {INLINE_TIMEOUT_SECONDS}s inline timeout")
    if r["peak_rss_mib"] > INLINE_MAX_RSS_MIB:
        raise SystemExit(
            f"{label} peak RSS {r['peak_rss_mib']} MiB exceeded {INLINE_MAX_RSS_MIB} MiB (4 GiB) inline cap"
        )


def parse_kani_summary(stdout: str, stderr: str, rc: int, timed_out: bool) -> dict:
    failed_descriptions = [m.strip() for m in re.findall(r"Failed Checks:\s*([^\n]+)", stdout)]
    failed_desc = failed_descriptions[0] if failed_descriptions else ""

    if timed_out:
        classification = "timeout"
    elif (
        "internal compiler error" in stdout
        or "internal compiler error" in stderr
        or "Kani unexpectedly panicked" in stdout
        or "Kani unexpectedly panicked" in stderr
    ):
        classification = "compiler_ice"
    elif "VERIFICATION:- SUCCESSFUL" in stdout and rc == 0:
        classification = "verification_successful"
    elif "VERIFICATION:- FAILED" in stdout:
        if "CBMC failed with status" in stdout or "Usage error!" in stderr:
            classification = "cbmc_invocation_error"
        elif any("stale evidence:" in d for d in failed_descriptions):
            classification = "changed_source_digest"
        elif any("unwinding assertion" in d for d in failed_descriptions):
            classification = "unwinding_failure"
        elif any("is not currently supported by Kani" in d for d in failed_descriptions):
            classification = "unsupported_feature"
        else:
            classification = "semantic_verification_failed"
    elif "stale evidence:" in stdout or "stale evidence:" in stderr:
        classification = "changed_source_digest"
    elif "Failed to execute cargo" in stdout or "could not compile" in stderr:
        classification = "failed_build"
    else:
        classification = f"other_rc_{rc}"

    verif_time_m = re.search(r"Verification Time:\s*([0-9.]+)s", stdout)
    summary_m = re.search(r"\*\*\s*([0-9]+)\s+of\s+([0-9]+)\s+failed([^\n]*)", stdout)

    covers_satisfied = len(re.findall(r"Status:\s*SATISFIED", stdout))
    covers_unsatisfiable = len(re.findall(r"Status:\s*UNSATISFIABLE", stdout))

    return {
        "classification": classification,
        "kani_verification_time_s": float(verif_time_m.group(1)) if verif_time_m else None,
        "failed_checks": int(summary_m.group(1)) if summary_m else None,
        "total_checks": int(summary_m.group(2)) if summary_m else None,
        "failed_descriptions": failed_descriptions,
        "summary_note": summary_m.group(3).strip() if summary_m else "",
        "covers_satisfied": covers_satisfied,
        "covers_unsatisfiable": covers_unsatisfiable,
    }


def extract_playback_i64(stdout: str) -> int | None:
    """Extracts the first 8-byte little-endian `i64` counterexample from Kani `--concrete-playback=print`."""
    # Kani prints `vec![b0, b1, b2, b3, b4, b5, b6, b7]` inside `concrete_vals`.
    m = re.search(r"vec!\[((?:\s*\d+\s*,){7}\s*\d+\s*)\]", stdout)
    if not m:
        return None
    raw_bytes = bytes(int(tok.strip()) for tok in m.group(1).split(","))
    return int.from_bytes(raw_bytes, byteorder="little", signed=True)


def verify_counterexample_independently(x: int) -> dict:
    """Independent Python integer arithmetic check on the safeguard-removed `offset = i64::MAX` encoder."""
    i64_min = -(1 << 63)
    i64_max = (1 << 63) - 1
    assert i64_min <= x <= i64_max

    # Independent Euclidean decomposition `x = 2(3c + p) + r`:
    q2, r = divmod(x, 2)
    c, p = divmod(q2, 3)
    assert 0 <= p < 3 and 0 <= r < 2
    assert 2 * (3 * c + p) + r == x

    # Safeguard-removed encoder bounds on `offset = i64::MAX`:
    ends_low = i64_min // 2
    ends_high = i64_max // 2
    first = (ends_low - i64_max) // 3  # -4611686018427387904 = -2^62
    last = (ends_high - i64_max) // 3  # -1537228672809129302
    origin = 2 * i64_max               # 2^64 - 2 (wraps mod 2^64 to -2!)
    wrapped_const = ((origin + (1 << 63)) % (1 << 64)) - (1 << 63)
    assert wrapped_const == -2

    # Note how `moved` truncates `c` into 63 signed bits (`[-2^62, 2^62 - 1]`):
    c_63 = ((c & ((1 << 62) - 1)) | (((c >> 63) & 1) << 62))
    if c_63 >= (1 << 62):
        c_63 -= 1 << 63

    in_cycle_bounds = first <= c_63 <= last
    integer_sum = wrapped_const + 6 * c_63 + 2 * p + r
    fits_i64 = i64_min <= integer_sum <= i64_max
    reconstructed_64 = ((integer_sum + (1 << 63)) % (1 << 64)) - (1 << 63)
    all_conditions_hold = in_cycle_bounds and fits_i64
    reconstructs_x = reconstructed_64 == x
    target_claim_holds = all_conditions_hold and reconstructs_x
    max_possible_sum_over_all_cpr = wrapped_const + 6 * last + 2 * 2 + 1

    return {
        "x": x,
        "witness_c": c,
        "witness_p": p,
        "witness_r": r,
        "moved_c_63bit": c_63,
        "mutated_first_bound": first,
        "mutated_last_bound": last,
        "witness_in_mutated_cycle_bounds": in_cycle_bounds,
        "mutated_sum_at_moved_witness": integer_sum,
        "mutated_sum_fits_i64": fits_i64,
        "mutated_reconstructed_i64": reconstructed_64,
        "all_conditions_hold_at_witness": all_conditions_hold,
        "reconstructs_x": reconstructs_x,
        "target_claim_holds_at_witness": target_claim_holds,
        "max_sum_over_entire_allowed_domain": max_possible_sum_over_all_cpr,
        "i64_min": i64_min,
        "confirmed_no_alternative_exists": max_possible_sum_over_all_cpr < i64_min,
    }


def copy_crate_to(src_crate: Path, dst_crate: Path) -> None:
    dst_crate.mkdir(parents=True, exist_ok=True)
    for rel in ["Cargo.toml", "Cargo.lock", "build.rs"]:
        shutil.copy2(src_crate / rel, dst_crate / rel)
    shutil.copytree(src_crate / "src", dst_crate / "src", dirs_exist_ok=True)
    shutil.copytree(src_crate / "tests", dst_crate / "tests", dirs_exist_ok=True)


def default_scratch_base() -> Path:
    tmpdir = os.environ.get("TMPDIR", "").strip()
    if tmpdir and not tmpdir.startswith("/tmp"):
        base = Path(tmpdir)
    else:
        base = Path.home() / ".cache" / "in-the-loop"
    base.mkdir(parents=True, exist_ok=True)
    return base


def parse_stages_arg(raw: str, parser: argparse.ArgumentParser) -> set[int]:
    tokens = [tok.strip() for tok in raw.split(",")]
    if not raw.strip() or any(not tok for tok in tokens):
        parser.error("--stages requires a non-empty comma-separated list of integers in 1..6")
    stages: set[int] = set()
    for tok in tokens:
        try:
            val = int(tok)
        except ValueError:
            parser.error(f"invalid stage {tok!r}: expected integer in 1..6")
        if val not in VALID_STAGES:
            parser.error(f"stage {val} out of range: expected integer in 1..6")
        stages.add(val)
    return stages


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional JSON path to write structured trial evidence",
    )
    parser.add_argument(
        "--quick-only",
        action="store_true",
        help="Run only `cargo test --locked` without invoking Kani",
    )
    parser.add_argument(
        "--stages",
        type=str,
        default="1,2,3,4,5,6",
        help="Comma-separated stages to execute (default: 1,2,3,4,5,6)",
    )
    parser.add_argument(
        "--require-systemd-scope",
        action="store_true",
        help="Require systemd-run --user --scope MemoryMax=4G cgroup wrapper (fail if user D-Bus is absent)",
    )
    args = parser.parse_args()
    active_stages = {1} if args.quick_only else parse_stages_arg(args.stages, parser)
    active_wrapper = detect_probe_wrapper(require_systemd_scope=args.require_systemd_scope)

    crate_dir = Path(__file__).resolve().parent
    repo_root = crate_dir.parents[2]
    prod_bmc_dir = repo_root / "lib" / "src" / "bmc"
    kani_bin = str(Path.home() / ".cargo" / "bin" / "kani")

    scratch_base = default_scratch_base()
    results: dict = {
        "trial": "Q115 (lean/trial-kani)",
        "reference_commit": "3452baff566016cbe55e4701094d2ba9606e7d02",
        "workspace_head": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repo_root, text=True
        ).strip(),
        "inline_probe_budget": {
            "timeout_seconds": INLINE_TIMEOUT_SECONDS,
            "max_rss_mib": INLINE_MAX_RSS_MIB,
            "required_wrapper": " ".join([*REQUIRED_SYSTEMD_WRAPPER, str(INLINE_TIMEOUT_SECONDS)]),
            "active_wrapper": " ".join([*active_wrapper, str(INLINE_TIMEOUT_SECONDS)]) if active_wrapper else "none",
        },
        "tools": {
            "cargo_kani": subprocess.check_output(
                ["cargo", "kani", "--version"], cwd=crate_dir, text=True
            ).strip(),
            "project_rustc": subprocess.check_output(
                ["rustc", "--version"], cwd=crate_dir, text=True
            ).strip(),
            "kani_rustc": subprocess.check_output(
                [str(Path.home() / ".kani" / "kani-0.69.0" / "toolchain" / "bin" / "rustc"), "--version"],
                cwd=crate_dir,
                text=True,
            ).strip(),
        },
        "checks": {},
        "controls": {},
        "blocker_reproducers": {},
    }

    if 1 in active_stages:
        print("[1/6] Running cargo test --locked (digest checks & 803-gate bit-blasted cross-check)...")
        ct = run_measured(["cargo", "test", "--locked"], cwd=crate_dir)
        assert_within_inline_budget("cargo_test_crosscheck", ct)
        if ct["rc"] != 0:
            print(ct["stdout"], ct["stderr"], file=sys.stderr)
            raise SystemExit("cargo test --locked failed")
        results["checks"]["cargo_test_crosscheck"] = {
            "status": "passed",
            "elapsed_s": ct["elapsed_s"],
            "peak_rss_mib": ct["peak_rss_mib"],
        }
        print(f"      ok ({ct['elapsed_s']}s, {ct['peak_rss_mib']} MiB)")

    if args.quick_only or not (active_stages & {2, 3, 4, 5, 6}):
        if args.output:
            args.output.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
            print(f"Wrote structured trial evidence to {args.output}")
        return 0

    with tempfile.TemporaryDirectory(prefix="lean-trial-kani-run-", dir=scratch_base) as tmp_str:
        tmp_root = Path(tmp_str)

        # Give delivered proofs a clean isolated copy so initial (cold) vs repeat (warm)
        # compilation + CBMC costs are measured cleanly without colliding with any concurrent folder.
        if 2 in active_stages:
            delivered_copy = tmp_root / "delivered"
            copy_crate_to(crate_dir, delivered_copy)
            base_env = {"LEAN_TRIAL_KANI_REPO_ROOT": str(repo_root)}

            print("[2/6] Running delivered Kani proof harnesses (sequential, zero kani::assume)...")
            delivered_harnesses = [
                ("prove_explicit_endpoints_and_transcript_gate", 0),
                ("prove_smaller_width_8_ordinary_and_fallback", 5),
                ("prove_ordinary_offset_zero", 8),
                ("prove_fallback_offset_i64_max", 8),
            ]
            for idx, (hname, expected_covers) in enumerate(delivered_harnesses):
                phase_label = "cold_first_build_and_solve" if idx == 0 else "incremental_solve"
                r = run_measured(["cargo", "kani", "--harness", hname], cwd=delivered_copy, env=base_env)
                assert_within_inline_budget(hname, r)
                meta = parse_kani_summary(r["stdout"], r["stderr"], r["rc"], r["timed_out"])
                if meta["classification"] != "verification_successful":
                    print(r["stdout"], r["stderr"], file=sys.stderr)
                    raise SystemExit(f"Delivered harness {hname} failed: {meta}")
                if meta["covers_satisfied"] != expected_covers or meta["covers_unsatisfiable"] != 0:
                    print(r["stdout"], file=sys.stderr)
                    raise SystemExit(
                        f"Cover mismatch on {hname}: got {meta['covers_satisfied']} satisfied "
                        f"(expected {expected_covers}), {meta['covers_unsatisfiable']} unsatisfiable"
                    )
                results["checks"][hname] = {
                    "phase": phase_label,
                    "elapsed_s": r["elapsed_s"],
                    "peak_rss_mib": r["peak_rss_mib"],
                    **meta,
                }
                print(
                    f"      {hname}: SUCCESSFUL ({r['elapsed_s']}s, {r['peak_rss_mib']} MiB, "
                    f"covers={meta['covers_satisfied']}/{expected_covers})"
                )

            for hname in ["prove_explicit_endpoints_and_transcript_gate", "prove_ordinary_offset_zero"]:
                r_rep = run_measured(["cargo", "kani", "--harness", hname], cwd=delivered_copy, env=base_env)
                assert_within_inline_budget(f"{hname}_warm_repeat", r_rep)
                meta_rep = parse_kani_summary(r_rep["stdout"], r_rep["stderr"], r_rep["rc"], r_rep["timed_out"])
                assert meta_rep["classification"] == "verification_successful"
                results["checks"][f"{hname}_warm_repeat"] = {
                    "phase": "warm_repeat",
                    "elapsed_s": r_rep["elapsed_s"],
                    "peak_rss_mib": r_rep["peak_rss_mib"],
                    **meta_rep,
                }
                print(f"      {hname} (warm repeat): {r_rep['elapsed_s']}s, {r_rep['peak_rss_mib']} MiB")

        if 3 in active_stages:
            print("[3/6] Running disposable branch-instrumented build in scratch...")
            branch_copy = tmp_root / "disposable-branch"
            copy_crate_to(crate_dir, branch_copy)
            r_br = run_measured(
                ["cargo", "kani", "--harness", "disposable_prove_branch_taken"],
                cwd=branch_copy,
                env={
                    "LEAN_TRIAL_KANI_REPO_ROOT": str(repo_root),
                    "LEAN_TRIAL_KANI_INSTRUMENT_BRANCH": "1",
                    "LEAN_TRIAL_KANI_ALLOW_CHANGED_DIGEST": "1",
                    "LEAN_TRIAL_KANI_DISPOSABLE_MODE": "branch",
                },
            )
            assert_within_inline_budget("disposable_prove_branch_taken", r_br)
            meta_br = parse_kani_summary(r_br["stdout"], r_br["stderr"], r_br["rc"], r_br["timed_out"])
            if meta_br["classification"] != "verification_successful":
                print(r_br["stdout"], r_br["stderr"], file=sys.stderr)
                raise SystemExit(f"Disposable branch check failed: {meta_br}")
            results["controls"]["disposable_branch_identification"] = {
                "ordinary_offset_0_counters": {"entries": 1, "fallbacks": 0},
                "fallback_offset_i64_max_counters": {"entries": 2, "fallbacks": 1},
                "elapsed_s": r_br["elapsed_s"],
                "peak_rss_mib": r_br["peak_rss_mib"],
                **meta_br,
            }
            print(f"      disposable_prove_branch_taken: SUCCESSFUL ({r_br['elapsed_s']}s, {r_br['peak_rss_mib']} MiB)")

        if 4 in active_stages:
            print("[4/6] Running isolated safeguard-removal mutation & stale-digest controls in scratch...")
            mut_bmc = tmp_root / "mutated-bmc"
            shutil.copytree(prod_bmc_dir, mut_bmc)
            mut_cycles_file = mut_bmc / "bits" / "cycles.rs"
            orig_cycles_text = mut_cycles_file.read_text(encoding="utf-8")
            assert orig_cycles_text.count(SAFEGUARD_SUBSTRING) == 1, "expected unique safeguard clause"
            mut_cycles_text = orig_cycles_text.replace(SAFEGUARD_SUBSTRING, "", 1)
            mut_cycles_file.write_text(mut_cycles_text, encoding="utf-8")
            mut_sha256 = hashlib.sha256(mut_cycles_text.encode("utf-8")).hexdigest()

            mut_copy = tmp_root / "disposable-mutation"
            copy_crate_to(crate_dir, mut_copy)

            # 4a. Without ALLOW_CHANGED_DIGEST=1, pinned digest check MUST reject mutated `cycles.rs`
            # AND mutated `sums.rs` (`wrap`).
            r_stale = run_measured(
                ["cargo", "test", "--locked", "pinned_trial_reference_digests_match"],
                cwd=mut_copy,
                env={
                    "LEAN_TRIAL_KANI_REPO_ROOT": str(repo_root),
                    "LEAN_TRIAL_KANI_BMC_ROOT": str(mut_bmc),
                },
            )
            assert_within_inline_budget("changed_digest_invalidation_cycles", r_stale)
            meta_stale = parse_kani_summary(r_stale["stdout"], r_stale["stderr"], r_stale["rc"], r_stale["timed_out"])
            assert r_stale["rc"] != 0 and meta_stale["classification"] == "changed_source_digest", meta_stale

            mut_sums_bmc = tmp_root / "mutated-sums-bmc"
            shutil.copytree(prod_bmc_dir, mut_sums_bmc)
            mut_sums_file = mut_sums_bmc / "sums.rs"
            orig_sums_text = mut_sums_file.read_text(encoding="utf-8")
            assert SUMS_WRAP_NEEDLE in orig_sums_text, "expected sums.rs wrap definition"
            mut_sums_file.write_text(
                orig_sums_text.replace(
                    SUMS_WRAP_NEEDLE,
                    f"{SUMS_WRAP_NEEDLE}\n    // scratch stale-digest probe comment",
                    1,
                ),
                encoding="utf-8",
            )
            mut_sums_copy = tmp_root / "disposable-sums-digest"
            copy_crate_to(crate_dir, mut_sums_copy)
            r_stale_sums = run_measured(
                ["cargo", "test", "--locked", "pinned_trial_reference_digests_match"],
                cwd=mut_sums_copy,
                env={
                    "LEAN_TRIAL_KANI_REPO_ROOT": str(repo_root),
                    "LEAN_TRIAL_KANI_BMC_ROOT": str(mut_sums_bmc),
                },
            )
            assert_within_inline_budget("changed_digest_invalidation_sums", r_stale_sums)
            meta_stale_sums = parse_kani_summary(
                r_stale_sums["stdout"], r_stale_sums["stderr"], r_stale_sums["rc"], r_stale_sums["timed_out"]
            )
            assert (
                r_stale_sums["rc"] != 0
                and meta_stale_sums["classification"] == "changed_source_digest"
                and "lib/src/bmc/sums.rs Git blob changed" in (r_stale_sums["stdout"] + r_stale_sums["stderr"])
            ), meta_stale_sums

            results["controls"]["changed_digest_invalidation"] = {
                "mutated_cycles_sha256": mut_sha256,
                "elapsed_s": r_stale["elapsed_s"],
                "peak_rss_mib": r_stale["peak_rss_mib"],
                "sums_wrap_change_detected": True,
                "sums_wrap_check_elapsed_s": r_stale_sums["elapsed_s"],
                "sums_wrap_check_peak_rss_mib": r_stale_sums["peak_rss_mib"],
                **meta_stale,
            }
            print(
                f"      changed_digest_invalidation: detected stale cycles.rs ({r_stale['elapsed_s']}s) "
                f"and sums.rs ({r_stale_sums['elapsed_s']}s)"
            )

            # 4b. Semantic Kani check on mutated `cycles.rs` (`offset = i64::MAX`) + concrete playback extraction.
            # `--cbmc-args --slice-formula` re-enables CBMC formula slicing under concrete-playback so peak RSS stays ~1 GiB (< 4 GiB).
            mut_env = {
                "LEAN_TRIAL_KANI_REPO_ROOT": str(repo_root),
                "LEAN_TRIAL_KANI_BMC_ROOT": str(mut_bmc),
                "LEAN_TRIAL_KANI_ALLOW_CHANGED_DIGEST": "1",
                "LEAN_TRIAL_KANI_DISPOSABLE_MODE": "mutation",
            }
            r_mut_fail = run_measured(
                [
                    "cargo",
                    "kani",
                    "--harness",
                    "disposable_mutation_target_fails",
                    "--no-assertion-reach-checks",
                    "-Z",
                    "concrete-playback",
                    "--concrete-playback=print",
                    "-Z",
                    "unstable-options",
                    "--cbmc-args",
                    "--slice-formula",
                ],
                cwd=mut_copy,
                env=mut_env,
            )
            assert_within_inline_budget("disposable_mutation_target_fails", r_mut_fail)
            meta_mut_fail = parse_kani_summary(
                r_mut_fail["stdout"], r_mut_fail["stderr"], r_mut_fail["rc"], r_mut_fail["timed_out"]
            )
            if (
                meta_mut_fail["classification"] != "semantic_verification_failed"
                or meta_mut_fail["failed_checks"] != 1
                or not any(
                    "target_claim: safeguard-removed cycled lost input" in d
                    for d in meta_mut_fail["failed_descriptions"]
                )
            ):
                print(r_mut_fail["stdout"], r_mut_fail["stderr"], file=sys.stderr)
                raise SystemExit(f"Expected single target_claim semantic failure on mutated safeguard, got {meta_mut_fail}")
            x_cex = extract_playback_i64(r_mut_fail["stdout"])
            if x_cex is None:
                print(r_mut_fail["stdout"][-2000:], file=sys.stderr)
                raise SystemExit("Failed to extract concrete counterexample x from Kani concrete playback")
            indep = verify_counterexample_independently(x_cex)
            indep_zero = verify_counterexample_independently(0)
            indep_min = verify_counterexample_independently(-(1 << 63))
            assert not indep["target_claim_holds_at_witness"] and indep["confirmed_no_alternative_exists"], indep
            assert (
                not indep_zero["target_claim_holds_at_witness"]
                and not indep_zero["witness_in_mutated_cycle_bounds"]
                and indep_zero["mutated_sum_fits_i64"]
                and indep_zero["confirmed_no_alternative_exists"]
            ), indep_zero
            assert (
                not indep_min["target_claim_holds_at_witness"]
                and indep_min["witness_in_mutated_cycle_bounds"]
                and not indep_min["mutated_sum_fits_i64"]
                and indep_min["confirmed_no_alternative_exists"]
            ), indep_min
            results["controls"]["safeguard_removed_target_fails"] = {
                "elapsed_s": r_mut_fail["elapsed_s"],
                "peak_rss_mib": r_mut_fail["peak_rss_mib"],
                "extracted_counterexample_x": x_cex,
                "independent_arithmetic_check": indep,
                "independent_cause_checks": {
                    "x_eq_0_cycle_bound_violation": indep_zero,
                    "x_eq_i64_min_sum_fits_overflow": indep_min,
                },
                **meta_mut_fail,
            }
            print(
                f"      disposable_mutation_target_fails: FAILED semantically on target_claim as expected "
                f"({r_mut_fail['elapsed_s']}s, {r_mut_fail['peak_rss_mib']} MiB), concrete failing x = {x_cex}"
            )

            # 4c. Universal Kani proof ruling out ALL alternative `(raw_c, raw_p, raw_r)` encodings!
            r_mut_no_alt = run_measured(
                ["cargo", "kani", "--harness", "disposable_mutation_rules_out_all_alternatives"],
                cwd=mut_copy,
                env=mut_env,
            )
            assert_within_inline_budget("disposable_mutation_rules_out_all_alternatives", r_mut_no_alt)
            meta_no_alt = parse_kani_summary(
                r_mut_no_alt["stdout"], r_mut_no_alt["stderr"], r_mut_no_alt["rc"], r_mut_no_alt["timed_out"]
            )
            if meta_no_alt["classification"] != "verification_successful":
                print(r_mut_no_alt["stdout"], r_mut_no_alt["stderr"], file=sys.stderr)
                raise SystemExit(f"Expected universal no-alternative proof to succeed, got {meta_no_alt}")
            results["controls"]["safeguard_removed_no_alternative_encoding"] = {
                "elapsed_s": r_mut_no_alt["elapsed_s"],
                "peak_rss_mib": r_mut_no_alt["peak_rss_mib"],
                "domain_loss_status": "confirmed (all 2^66 raw solver triples unsatisfied)",
                **meta_no_alt,
            }
            print(
                f"      disposable_mutation_rules_out_all_alternatives: SUCCESSFUL — domain loss CONFIRMED "
                f"({r_mut_no_alt['elapsed_s']}s, {r_mut_no_alt['peak_rss_mib']} MiB)"
            )

            # 4d. Ordinary `offset = 0` path still passes on the safeguard-removed copy.
            r_mut_ord = run_measured(
                ["cargo", "kani", "--harness", "disposable_mutation_ordinary_offset_zero_still_passes"],
                cwd=mut_copy,
                env=mut_env,
            )
            assert_within_inline_budget("disposable_mutation_ordinary_offset_zero_still_passes", r_mut_ord)
            meta_mut_ord = parse_kani_summary(
                r_mut_ord["stdout"], r_mut_ord["stderr"], r_mut_ord["rc"], r_mut_ord["timed_out"]
            )
            assert meta_mut_ord["classification"] == "verification_successful", meta_mut_ord
            results["controls"]["safeguard_removed_offset_zero_survives"] = {
                "elapsed_s": r_mut_ord["elapsed_s"],
                "peak_rss_mib": r_mut_ord["peak_rss_mib"],
                **meta_mut_ord,
            }
            print(
                f"      disposable_mutation_ordinary_offset_zero_still_passes: SUCCESSFUL "
                f"({r_mut_ord['elapsed_s']}s, {r_mut_ord['peak_rss_mib']} MiB)"
            )

        if 5 in active_stages:
            print("[5/6] Running deliberate `-1` exclusion & hidden-assumption cover controls in scratch...")
            m1_copy = tmp_root / "disposable-minus-one"
            copy_crate_to(crate_dir, m1_copy)
            m1_env = {
                "LEAN_TRIAL_KANI_REPO_ROOT": str(repo_root),
                "LEAN_TRIAL_KANI_DISPOSABLE_MODE": "minus_one",
            }
            r_m1 = run_measured(
                [
                    "cargo",
                    "kani",
                    "--harness",
                    "disposable_minus_one_exclusion_detected",
                    "--no-assertion-reach-checks",
                    "-Z",
                    "concrete-playback",
                    "--concrete-playback=print",
                    "-Z",
                    "unstable-options",
                    "--cbmc-args",
                    "--slice-formula",
                ],
                cwd=m1_copy,
                env=m1_env,
            )
            assert_within_inline_budget("disposable_minus_one_exclusion_detected", r_m1)
            meta_m1 = parse_kani_summary(r_m1["stdout"], r_m1["stderr"], r_m1["rc"], r_m1["timed_out"])
            x_m1 = extract_playback_i64(r_m1["stdout"])
            assert (
                meta_m1["classification"] == "semantic_verification_failed"
                and meta_m1["failed_checks"] == 1
                and any(
                    "target_claim: minus-one exclusion lost input" in d
                    for d in meta_m1["failed_descriptions"]
                )
                and x_m1 == -1
            ), (meta_m1, x_m1)
            results["controls"]["deliberate_minus_one_exclusion"] = {
                "elapsed_s": r_m1["elapsed_s"],
                "peak_rss_mib": r_m1["peak_rss_mib"],
                "extracted_counterexample_x": x_m1,
                **meta_m1,
            }
            print(
                f"      disposable_minus_one_exclusion_detected: FAILED with exact x = {x_m1} "
                f"({r_m1['elapsed_s']}s, {r_m1['peak_rss_mib']} MiB)"
            )

            r_cov = run_measured(
                ["cargo", "kani", "--harness", "disposable_hidden_assume_caught_by_cover"],
                cwd=m1_copy,
                env=m1_env,
            )
            assert_within_inline_budget("disposable_hidden_assume_caught_by_cover", r_cov)
            meta_cov = parse_kani_summary(r_cov["stdout"], r_cov["stderr"], r_cov["rc"], r_cov["timed_out"])
            assert meta_cov["covers_unsatisfiable"] == 2, meta_cov
            results["controls"]["hidden_assume_caught_by_cover"] = {
                "elapsed_s": r_cov["elapsed_s"],
                "peak_rss_mib": r_cov["peak_rss_mib"],
                **meta_cov,
            }
            print(
                f"      disposable_hidden_assume_caught_by_cover: caught {meta_cov['covers_unsatisfiable']} "
                f"UNSATISFIABLE endpoint covers ({r_cov['elapsed_s']}s)"
            )

        if 6 in active_stages:
            print("[6/6] Running minimal blocker reproducers & failed-build classification control in scratch...")
            repro_dir = tmp_root / "reproducers"
            repro_dir.mkdir(parents=True, exist_ok=True)

            # 6a. RandomState HashMap ICE in Kani's rustc 1.102.0-beta.1
            ice_rs = repro_dir / "repro_hashmap_ice.rs"
            ice_rs.write_text(
                "fn main() {}\n"
                "#[kani::proof]\n"
                "fn repro_hashmap_ice() {\n"
                "    let mut m = std::collections::HashMap::<i32, i32>::new();\n"
                "    m.insert(1, 2);\n"
                "    assert_eq!(m.get(&1), Some(&2));\n"
                "}\n",
                encoding="utf-8",
            )
            r_ice = run_measured([kani_bin, str(ice_rs)], cwd=repro_dir)
            assert_within_inline_budget("hashmap_random_state_rustc_ice", r_ice)
            meta_ice = parse_kani_summary(r_ice["stdout"], r_ice["stderr"], r_ice["rc"], r_ice["timed_out"])
            assert meta_ice["classification"] == "compiler_ice", (meta_ice, r_ice["stdout"], r_ice["stderr"])
            results["blocker_reproducers"]["hashmap_random_state_rustc_ice"] = {
                "elapsed_s": r_ice["elapsed_s"],
                "peak_rss_mib": r_ice["peak_rss_mib"],
                **meta_ice,
            }

            # 6b. Instant::now clock_gettime unsupported C FFI
            ffi_rs = repro_dir / "repro_instant_ffi.rs"
            ffi_rs.write_text(
                "fn main() {}\n"
                "#[kani::proof]\n"
                "fn repro_instant_ffi() {\n"
                "    let t = std::time::Instant::now();\n"
                "    assert!(t.elapsed() >= std::time::Duration::ZERO);\n"
                "}\n",
                encoding="utf-8",
            )
            r_ffi = run_measured([kani_bin, str(ffi_rs)], cwd=repro_dir)
            assert_within_inline_budget("instant_now_clock_gettime_ffi", r_ffi)
            meta_ffi = parse_kani_summary(r_ffi["stdout"], r_ffi["stderr"], r_ffi["rc"], r_ffi["timed_out"])
            assert meta_ffi["classification"] == "unsupported_feature", meta_ffi
            results["blocker_reproducers"]["instant_now_clock_gettime_ffi"] = {
                "elapsed_s": r_ffi["elapsed_s"],
                "peak_rss_mib": r_ffi["peak_rss_mib"],
                **meta_ffi,
            }

            # 6c. Failed-build control (compile error before CBMC)
            bad_copy = tmp_root / "failed-build"
            copy_crate_to(crate_dir, bad_copy)
            (bad_copy / "src" / "lib.rs").write_text("pub fn broken() -> i32 { \"not_an_i32\" }\n", encoding="utf-8")
            r_bad = run_measured(
                ["cargo", "kani"],
                cwd=bad_copy,
                env={"LEAN_TRIAL_KANI_REPO_ROOT": str(repo_root)},
            )
            assert_within_inline_budget("failed_build_classification", r_bad)
            meta_bad = parse_kani_summary(r_bad["stdout"], r_bad["stderr"], r_bad["rc"], r_bad["timed_out"])
            assert meta_bad["classification"] == "failed_build", meta_bad
            results["controls"]["failed_build_classification"] = {
                "elapsed_s": r_bad["elapsed_s"],
                "peak_rss_mib": r_bad["peak_rss_mib"],
                **meta_bad,
            }
            print(
                f"      reproducers & build control classified cleanly: "
                f"ICE={meta_ice['classification']}, FFI={meta_ffi['classification']}, build={meta_bad['classification']}"
            )

    if args.output:
        args.output.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote structured trial evidence to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
