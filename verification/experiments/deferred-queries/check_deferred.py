#!/usr/bin/env python3
"""End-to-end generator and offline control suite for deferred SAT solver queries (Q179).

Modes:
  - `--generate`: Stages a private disposable copy of `lib/` outside the checkout under
    `${TMPDIR}/lc-4-q179/` or `~/.cache/in-the-loop/lc-4-q179/`, compiles `unmodified-baseline`
    and `instrumented-capture` once (sequentially, one probe at a time), generates the 4
    committed deferred captures under `captures/` (both `offset = 0` and `offset = i64::MAX`
    across reviewer `lc-r-4`'s independent 8-query schedule and the 9-query worker schedule),
    executes the full offline positive/renumbering/fault/dependency-change control suite under
    a runtime zero-subprocess guard, verifies repository immutability, and writes
    `results/summary.json`.
  - `--check` (default when `--generate` is omitted): Runs 100% offline under a runtime
    zero-subprocess guard (`forbid_subprocess_execution`), verifying all 4 committed positive
    captures, the valid consistent bijective renumbering positive control, 12 disposable stream
    fault controls (keeping producer-controlled metadata consistent and checking concrete
    semantic counterexamples or explicit structural refusals), and 4 isolated disposable
    dependency-change / missing-pin controls.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from typing import Any

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import verify_deferred as vd  # noqa: E402

SCHEDULES_DIR = HERE / "schedules"
CAPTURES_DIR = HERE / "captures"
RESULTS_DIR = HERE / "results"
SUMMARY_PATH = RESULTS_DIR / "summary.json"

COMMITTED_CAPTURE_SPECS = (
    {
        "scheduleFile": "reviewer-q179-order.json",
        "requestId": "cycled-w64-s3-u2-offset-0",
        "captureFile": "reviewer-q179-order--offset-0.capture.json",
        "expectedBranch": "direct",
        "expectedFrames": 1,
        "expectedDemandAdditions": [38, 1753, 0, 0, 0, 0, 38, 1753],
        "expectedAnswers": ["sat", "sat", "sat", "unsat", "sat", "unsat", "sat", "sat"],
        "expectedSolverFreeSteps": [4],
    },
    {
        "scheduleFile": "reviewer-q179-order.json",
        "requestId": "cycled-w64-s3-u2-offset-i64-max",
        "captureFile": "reviewer-q179-order--offset-i64-max.capture.json",
        "expectedBranch": "zero_origin_fallback",
        "expectedFrames": 2,
        "expectedDemandAdditions": [38, 1753, 0, 0, 0, 0, 38, 1753],
        "expectedAnswers": ["sat", "sat", "sat", "unsat", "sat", "unsat", "sat", "sat"],
        "expectedSolverFreeSteps": [4],
    },
    {
        "scheduleFile": "worker-comprehensive.json",
        "requestId": "cycled-w64-s3-u2-offset-0",
        "captureFile": "worker-comprehensive--offset-0.capture.json",
        "expectedBranch": "direct",
        "expectedFrames": 1,
        "expectedDemandAdditions": None,
        "expectedAnswers": ["sat", "sat", "sat", "unsat", "sat", "unsat", "sat", "sat", "sat"],
        "expectedSolverFreeSteps": [4],
    },
    {
        "scheduleFile": "worker-comprehensive.json",
        "requestId": "cycled-w64-s3-u2-offset-i64-max",
        "captureFile": "worker-comprehensive--offset-i64-max.capture.json",
        "expectedBranch": "zero_origin_fallback",
        "expectedFrames": 2,
        "expectedDemandAdditions": None,
        "expectedAnswers": ["sat", "sat", "sat", "unsat", "sat", "unsat", "sat", "sat", "sat"],
        "expectedSolverFreeSteps": [4],
    },
)

UNTOUCHED_PRIOR_EXPERIMENTS = (
    "verification/experiments/lean-trial-lean/results.json",
    "verification/experiments/lean-trial-lean/ExportedBridge.lean",
    "verification/experiments/lean-trial-certificate/certificates/shared-math-core.json",
    "verification/experiments/lean-trial-certificate/certificates/offset-zero.certificate.json",
    "verification/experiments/lean-trial-certificate/certificates/offset-i64-max.certificate.json",
    "verification/experiments/lean-trial-jvm/results.json",
    "verification/experiments/cycle-graph/results.json",
    "verification/experiments/evidence-recheck/results/worked-comparison.json",
)


def sha256_file(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def default_scratch_root() -> Path:
    env_tmp = os.environ.get("TMPDIR", "").strip()
    if env_tmp:
        p = Path(env_tmp).resolve()
        if not str(p).startswith("/tmp") and not p.is_relative_to(REPO_ROOT):
            return p / "lc-4-q179"
    return Path.home() / ".cache" / "in-the-loop" / "lc-4-q179"


@contextmanager
def forbid_subprocess_execution():
    """Guard guaranteeing offline verification & controls invoke zero subprocesses."""
    orig_popen = subprocess.Popen
    orig_run = subprocess.run
    orig_check_output = subprocess.check_output
    orig_check_call = subprocess.check_call
    orig_system = os.system

    def _blocked(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError(f"offline Q179 check attempted forbidden subprocess execution: {args!r}")

    subprocess.Popen = _blocked  # type: ignore[assignment]
    subprocess.run = _blocked  # type: ignore[assignment]
    subprocess.check_output = _blocked  # type: ignore[assignment]
    subprocess.check_call = _blocked  # type: ignore[assignment]
    os.system = _blocked  # type: ignore[assignment]
    try:
        yield
    finally:
        subprocess.Popen = orig_popen  # type: ignore[assignment]
        subprocess.run = orig_run  # type: ignore[assignment]
        subprocess.check_output = orig_check_output  # type: ignore[assignment]
        subprocess.check_call = orig_check_call  # type: ignore[assignment]
        os.system = orig_system  # type: ignore[assignment]


def snapshot_untouched_digests(repo_root: Path) -> dict[str, str]:
    digests: dict[str, str] = {}
    for rel in (*vd.REQUIRED_CORE_PINS, *UNTOUCHED_PRIOR_EXPERIMENTS):
        p = repo_root / rel
        if p.is_file():
            digests[rel] = sha256_file(p)
    return digests


def refresh_consistent_producer_metadata(capture: dict[str, Any], ref_gates_set: set[int]) -> None:
    """Recompute per-step counters and `producerSummary` consistently on a disposable mutated stream.

    This ensures every negative control tests the verifier's semantic or structural check directly
    rather than failing trivially on a stale producer clause or SAT/UNSAT counter.
    """
    sat_count = 0
    unsat_count = 0
    solver_free_count = 0
    generations_seen: set[int] = set()
    demand_by_step: list[int] = []
    emitted_gates_by_gen: dict[int, set[int]] = {}
    active_count_by_gen: dict[int, int] = {}
    max_svar_by_gen: dict[int, int] = {}
    max_obs_by_gen: dict[int, int] = {}
    total_clauses_counter = 1  # initial unit clause [1] from Blaster::over
    solves_counter = 0
    prior_gens_var_sum = 0
    cur_gen_tracked: int | None = None
    last_numbers_in_gen = 1

    first_boot_counted = False
    for st in capture["steps"]:
        obs = st["postSolveObservation"]
        solves_counter += 1
        obs["solvesCounter"] = solves_counter
        if obs["answer"] == "sat":
            sat_count += 1
        elif obs["answer"] == "unsat":
            unsat_count += 1
        if st["dispatchKind"] == "solver_free_false_assumption":
            solver_free_count += 1
            demand_by_step.append(0)
            obs["totalClausesCounter"] = total_clauses_counter
            obs["solverGeneration"] = cur_gen_tracked if cur_gen_tracked is not None else 1
            obs["numbersInGeneration"] = last_numbers_in_gen
            obs["emittedVariablesCounter"] = prior_gens_var_sum + last_numbers_in_gen
            continue

        cap = st["preSolveCapture"]
        gen = int(cap["solverGeneration"])
        if cur_gen_tracked is None:
            cur_gen_tracked = gen
        elif gen != cur_gen_tracked:
            prior_gens_var_sum += last_numbers_in_gen
            cur_gen_tracked = gen
            last_numbers_in_gen = 1

        generations_seen.add(gen)
        boot_len = len(cap["generationBootstrapClauses"])
        dem_len = len(cap["demandAddedClauses"])
        demand_by_step.append(dem_len)

        if gen not in active_count_by_gen:
            active_count_by_gen[gen] = boot_len + dem_len
            max_svar_by_gen[gen] = 1
            max_obs_by_gen[gen] = 1
            if not first_boot_counted:
                total_clauses_counter = boot_len + dem_len
                first_boot_counted = True
            else:
                total_clauses_counter += boot_len + dem_len
        else:
            active_count_by_gen[gen] += boot_len + dem_len
            total_clauses_counter += boot_len + dem_len

        cap["activeClauseCount"] = active_count_by_gen[gen]
        obs["totalClausesCounter"] = total_clauses_counter

        max_obs_lit = max_obs_by_gen[gen]
        for cl in cap["generationBootstrapClauses"]:
            for l in cl:
                max_obs_lit = max(max_obs_lit, abs(int(l)))
        for cl in cap["demandAddedClauses"]:
            for l in cl:
                max_obs_lit = max(max_obs_lit, abs(int(l)))
        for l in (cap.get("signedSolverAssumptions") or []):
            max_obs_lit = max(max_obs_lit, abs(int(l)))
        max_obs_by_gen[gen] = max_obs_lit

        max_svar = max(max_svar_by_gen[gen], max_obs_lit)
        for _, sv in cap["newlyMappedVariables"]:
            max_svar = max(max_svar, abs(int(sv)))
        max_svar_by_gen[gen] = max_svar
        last_numbers_in_gen = max_svar

        cap["maxSolverVariable"] = max_svar
        cap["maxObservedClauseOrAssumptionVar"] = max_obs_lit
        obs["solverGeneration"] = gen
        obs["numbersInGeneration"] = max_svar
        obs["emittedVariablesCounter"] = prior_gens_var_sum + max_svar

        g_set = emitted_gates_by_gen.setdefault(gen, set())
        for gv, _ in cap["newlyMappedVariables"]:
            if int(gv) in ref_gates_set:
                g_set.add(int(gv))

    capture["producerSummary"] = {
        "totalSteps": len(capture["steps"]),
        "satCount": sat_count,
        "unsatCount": unsat_count,
        "solverFreeCount": solver_free_count,
        "generationCount": len(generations_seen),
        "demandAddedClausesByStep": demand_by_step,
        "totalGraphBooleanGates": len(ref_gates_set),
        "perGenerationGateCoverage": {
            str(g): {
                "emittedGateCount": len(gs),
                "omittedIrrelevantGateCount": len(ref_gates_set) - len(gs),
            }
            for g, gs in sorted(emitted_gates_by_gen.items())
        },
    }


def build_valid_renumbered_stream(capture: dict[str, Any], ref_gates_set: set[int]) -> dict[str, Any]:
    """Construct a valid consistent non-identity bijective renumbering across generations 1 and 2."""
    mut = copy.deepcopy(capture)
    mut["captureId"] = f"{capture['captureId']}--bijective-renumbered"

    max_sv_by_gen: dict[int, int] = {}
    for st in mut["steps"]:
        if st["dispatchKind"] != "solver_call":
            continue
        cap = st["preSolveCapture"]
        gen = int(cap["solverGeneration"])
        max_sv_by_gen[gen] = max(max_sv_by_gen.get(gen, 1), int(cap["maxSolverVariable"]))

    def permute_svar(gen: int, sv: int) -> int:
        if sv == 1:
            return 1
        n = max_sv_by_gen[gen]
        span = n - 1  # solver vars 2..n
        if span <= 1:
            return sv
        idx = sv - 2
        if gen % 2 == 1:
            # Order-reversing involution on {2..n}: 2 <-> n, 3 <-> n-1, ...
            new_idx = (span - 1) - idx
        else:
            # Coprime affine shift on {2..n}: idx -> (idx + 17) mod span
            new_idx = (idx + 17) % span
        return 2 + new_idx

    def permute_slit(gen: int, slit: int) -> int:
        psv = permute_svar(gen, abs(int(slit)))
        return psv if int(slit) > 0 else -psv

    for st in mut["steps"]:
        if st["dispatchKind"] != "solver_call":
            continue
        cap = st["preSolveCapture"]
        gen = int(cap["solverGeneration"])
        cap["generationBootstrapClauses"] = [
            [permute_slit(gen, l) for l in cl] for cl in cap["generationBootstrapClauses"]
        ]
        cap["demandAddedClauses"] = [
            [permute_slit(gen, l) for l in cl] for cl in cap["demandAddedClauses"]
        ]
        cap["signedSolverAssumptions"] = [
            permute_slit(gen, l) for l in cap["signedSolverAssumptions"]
        ]
        cap["newlyMappedVariables"] = sorted(
            [[int(gv), permute_svar(gen, int(sv))] for gv, sv in cap["newlyMappedVariables"]],
            key=lambda pair: pair[1],
        )

    refresh_consistent_producer_metadata(mut, ref_gates_set)
    return mut


def gen_map_at_step(capture: dict[str, Any], target_step_idx: int) -> dict[int, int]:
    cur_gen: int | None = None
    vmap: dict[int, int] = {1: 1}
    for st in capture["steps"]:
        if st["dispatchKind"] == "solver_call":
            cap = st["preSolveCapture"]
            gen = int(cap["solverGeneration"])
            if gen != cur_gen:
                cur_gen = gen
                vmap = {1: 1}
            for gv, sv in cap["newlyMappedVariables"]:
                vmap[int(gv)] = int(sv)
        if st["stepIndex"] == target_step_idx:
            return dict(vmap)
    raise KeyError(f"stepIndex {target_step_idx} not found")


def expect_rejection(
    case_id: str,
    schedule: dict[str, Any],
    capture: dict[str, Any],
    *,
    repo_root: Path,
    expected_kind: str,
    expected_check: str,
    require_semantic_diff: bool,
    verify_workspace_pins: bool = False,
    reference_math_core_override: Path | None = None,
) -> dict[str, Any]:
    try:
        vd.verify_capture(
            schedule,
            capture,
            repo_root=repo_root,
            verify_workspace_pins=verify_workspace_pins,
            reference_math_core_override=reference_math_core_override,
        )
    except vd.DiagnosticRejection as exc:
        if exc.kind != expected_kind or exc.check != expected_check:
            raise AssertionError(
                f"{case_id}: expected ({expected_kind}, {expected_check}), "
                f"got ({exc.kind}, {exc.check}): {exc.reason}"
            ) from exc
        if require_semantic_diff and not exc.semantic_difference:
            raise AssertionError(
                f"{case_id}: expected concrete semanticDifference counterexample, got None"
            ) from exc
        return {
            "caseId": case_id,
            "outcome": "rejected_as_expected",
            "kind": exc.kind,
            "check": exc.check,
            "reason": exc.reason,
            "hasConcreteSemanticDifference": exc.semantic_difference is not None,
            "semanticDifference": exc.semantic_difference,
        }
    raise AssertionError(f"{case_id}: faulty capture unexpectedly PASSED verification!")


def run_isolated_workspace_controls(
    base_schedule: dict[str, Any],
    base_capture: dict[str, Any],
    *,
    scratch_root: Path,
) -> list[dict[str, Any]]:
    """Test changed dependencies and missing identities on an isolated disposable fixture outside checkout."""
    fixture_root = scratch_root / "isolated-pin-fixture"
    if fixture_root.exists():
        shutil.rmtree(fixture_root)
    (fixture_root / "lib").mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO_ROOT / "lib/Cargo.toml", fixture_root / "lib/Cargo.toml")
    shutil.copy2(REPO_ROOT / "lib/Cargo.lock", fixture_root / "lib/Cargo.lock")
    shutil.copytree(REPO_ROOT / "lib/src", fixture_root / "lib/src")
    shutil.copytree(REPO_ROOT / "lib/models", fixture_root / "lib/models")
    shutil.copytree(REPO_ROOT / "lib/solvers", fixture_root / "lib/solvers")

    refs_bind = base_capture["provenance"]["referenceBindings"]
    for ref_rel in (
        refs_bind["q117SharedMathCore"]["path"],
        refs_bind["q140CycleGraph"]["resultsPath"],
        refs_bind["q140CycleGraph"]["exportedBridgePath"],
        base_capture["provenance"]["captureChanges"]["producerScriptPath"],
    ):
        dst = fixture_root / ref_rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / ref_rel, dst)

    results: list[dict[str, Any]] = []

    # Baseline sanity on untouched isolated fixture:
    clean_verdict = vd.verify_capture(
        base_schedule,
        base_capture,
        repo_root=fixture_root,
        verify_workspace_pins=True,
    )
    if clean_verdict["status"] != "accepted" or clean_verdict["workspacePinsVerified"] is not True:
        raise AssertionError("untouched isolated pin fixture failed baseline verification")

    # 1. Mutate `lib/src/bmc/bits.rs` (core deferred-numbering dependency):
    bits_path = fixture_root / "lib/src/bmc/bits.rs"
    orig_bits = bits_path.read_bytes()
    try:
        bits_path.write_bytes(orig_bits + b"\n// disposable Q179 dependency-reopening probe\n")
        res1 = expect_rejection(
            "fault-changed-dependency-bits-rs",
            base_schedule,
            base_capture,
            repo_root=fixture_root,
            expected_kind="provenance_or_pin_refusal",
            expected_check="reopened-by-dependency-change",
            require_semantic_diff=False,
            verify_workspace_pins=True,
        )
        results.append(res1)
    finally:
        bits_path.write_bytes(orig_bits)

    # Confirm restoration returns fixture to clean pass:
    vd.verify_capture(base_schedule, base_capture, repo_root=fixture_root, verify_workspace_pins=True)

    # 2. Mutate an `include_bytes!` embedded model `.class` outside `lib/src/bmc/`:
    model_path = fixture_root / "lib/models/classes/java/lang/Long$LongCache.class"
    orig_model = model_path.read_bytes()
    try:
        flipped = bytearray(orig_model)
        flipped[-1] ^= 0x01
        model_path.write_bytes(bytes(flipped))
        res2 = expect_rejection(
            "fault-changed-dependency-embedded-model",
            base_schedule,
            base_capture,
            repo_root=fixture_root,
            expected_kind="provenance_or_pin_refusal",
            expected_check="reopened-by-dependency-change",
            require_semantic_diff=False,
            verify_workspace_pins=True,
        )
        results.append(res2)
    finally:
        model_path.write_bytes(orig_model)

    vd.verify_capture(base_schedule, base_capture, repo_root=fixture_root, verify_workspace_pins=True)

    # 3. Missing tool identity (`rustcVersion: ""`) while `repo_root` has real checkout/fixture available:
    missing_tool_cap = copy.deepcopy(base_capture)
    missing_tool_cap["provenance"]["toolIdentities"]["rustcVersion"] = ""
    results.append(
        expect_rejection(
            "fault-missing-tool-identity-not-inferred",
            base_schedule,
            missing_tool_cap,
            repo_root=fixture_root,
            expected_kind="provenance_or_pin_refusal",
            expected_check="missing-required-identity",
            require_semantic_diff=False,
            verify_workspace_pins=True,
        )
    )

    # 4. Missing core source pin (`lib/src/bmc/sat.rs` omitted) while `fixture_root` has `sat.rs` on disk:
    missing_pin_cap = copy.deepcopy(base_capture)
    del missing_pin_cap["provenance"]["coreSourcePins"]["lib/src/bmc/sat.rs"]
    results.append(
        expect_rejection(
            "fault-missing-source-pin-not-inferred",
            base_schedule,
            missing_pin_cap,
            repo_root=fixture_root,
            expected_kind="provenance_or_pin_refusal",
            expected_check="missing-required-identity",
            require_semantic_diff=False,
            verify_workspace_pins=True,
        )
    )

    shutil.rmtree(fixture_root, ignore_errors=True)
    return results


def run_offline_verification_and_controls(*, scratch_root: Path) -> dict[str, Any]:
    """Execute all positive, bijective-renumbering, fault, and dependency-change checks offline."""
    t0 = time.perf_counter()

    q117_mc = json.loads(
        (REPO_ROOT / "verification/experiments/lean-trial-certificate/certificates/shared-math-core.json").read_text(
            encoding="utf-8"
        )
    )
    ref_gates_map: dict[int, tuple[Any, ...]] = {
        int(g[0]): (str(g[1]), *[int(x) for x in g[2:]]) for g in q117_mc["circuit"]["gates"]
    }
    ref_gates_set = set(ref_gates_map)

    loaded_schedules: dict[str, dict[str, Any]] = {}
    loaded_captures: dict[str, dict[str, Any]] = {}
    positive_verdicts: list[dict[str, Any]] = []

    with forbid_subprocess_execution():
        for spec in COMMITTED_CAPTURE_SPECS:
            sched_path = SCHEDULES_DIR / str(spec["scheduleFile"])
            cap_path = CAPTURES_DIR / str(spec["captureFile"])
            if not cap_path.is_file():
                raise FileNotFoundError(f"missing committed capture {cap_path}; run with --generate first")
            sched = loaded_schedules.setdefault(
                str(spec["scheduleFile"]),
                json.loads(sched_path.read_text(encoding="utf-8")),
            )
            cap = json.loads(cap_path.read_text(encoding="utf-8"))
            loaded_captures[str(spec["captureFile"])] = cap

            verdict = vd.verify_capture(
                sched,
                cap,
                repo_root=REPO_ROOT,
                verify_workspace_pins=True,
                schedule_file_sha256=sha256_file(sched_path),
            )
            if verdict["entryBranch"] != spec["expectedBranch"]:
                raise AssertionError(f"{cap_path.name}: branch {verdict['entryBranch']} != {spec['expectedBranch']}")
            if len(cap["branchTrace"]["frames"]) != spec["expectedFrames"]:
                raise AssertionError(f"{cap_path.name}: frame count mismatch")
            if verdict["matchesNativeLifoNumbering"] is not True:
                raise AssertionError(f"{cap_path.name}: expected native LIFO numbering match on live Blaster capture")
            if verdict["irrelevantGatesStayedAbsent"] is not True:
                raise AssertionError(f"{cap_path.name}: expected irrelevant gates to remain absent")

            actual_answers = [s["answer"] for s in verdict["steps"]]
            if actual_answers != spec["expectedAnswers"]:
                raise AssertionError(f"{cap_path.name}: answers {actual_answers} != {spec['expectedAnswers']}")
            actual_sf = [s["stepIndex"] for s in verdict["steps"] if s["dispatchKind"] == "solver_free_false_assumption"]
            if actual_sf != spec["expectedSolverFreeSteps"]:
                raise AssertionError(f"{cap_path.name}: solver-free steps {actual_sf} != {spec['expectedSolverFreeSteps']}")
            if spec["expectedDemandAdditions"] is not None:
                act_dem = verdict["recomputedSummary"]["demandAddedClausesByStep"]
                if act_dem != spec["expectedDemandAdditions"]:
                    raise AssertionError(
                        f"{cap_path.name}: demand clause additions {act_dem} != reviewer prediction {spec['expectedDemandAdditions']}"
                    )

            positive_verdicts.append(
                {
                    "captureFile": spec["captureFile"],
                    "captureSha256": sha256_file(cap_path),
                    "captureId": verdict["captureId"],
                    "entryBranch": verdict["entryBranch"],
                    "frameCount": len(cap["branchTrace"]["frames"]),
                    "matchesNativeLifoNumbering": verdict["matchesNativeLifoNumbering"],
                    "irrelevantGatesStayedAbsent": verdict["irrelevantGatesStayedAbsent"],
                    "demandAddedClausesByStep": verdict["recomputedSummary"]["demandAddedClausesByStep"],
                    "perGenerationGateCoverage": verdict["recomputedSummary"]["perGenerationGateCoverage"],
                    "verifyWallMs": verdict["verifyWallMs"],
                }
            )

        rev_sched = loaded_schedules["reviewer-q179-order.json"]
        rev_cap_0 = loaded_captures["reviewer-q179-order--offset-0.capture.json"]
        worker_sched = loaded_schedules["worker-comprehensive.json"]
        worker_cap_0 = loaded_captures["worker-comprehensive--offset-0.capture.json"]

        # Confirm step 1 vs step 7 (post-renewal permuted root order) assigned distinct solver numbers in live capture:
        gen1_step1_map = gen_map_at_step(rev_cap_0, 1)
        gen2_step7_map = gen_map_at_step(rev_cap_0, 7)
        if gen1_step1_map == gen2_step7_map:
            raise AssertionError("expected step 7 permuted roots after renewal to assign distinct dense solver IDs from step 1")

        # Positive Control: Valid consistent bijective renumbering across generations 1 and 2
        renumbered_cap = build_valid_renumbered_stream(rev_cap_0, ref_gates_set)
        renum_verdict = vd.verify_capture(
            rev_sched,
            renumbered_cap,
            repo_root=REPO_ROOT,
            verify_workspace_pins=False,
        )
        if (
            renum_verdict["status"] != "accepted"
            or renum_verdict["irrelevantGatesStayedAbsent"] is not True
            or renum_verdict["matchesNativeLifoNumbering"] is not False
        ):
            raise AssertionError(f"bijective renumbering positive control unexpected verdict: {renum_verdict}")

        positive_controls = [
            {
                "caseId": "pos-valid-consistent-bijective-renumbering",
                "outcome": "accepted_as_expected",
                "irrelevantGatesStayedAbsent": renum_verdict["irrelevantGatesStayedAbsent"],
                "matchesNativeLifoNumbering": renum_verdict["matchesNativeLifoNumbering"],
                "verifyWallMs": renum_verdict["verifyWallMs"],
            }
        ]

        negative_controls: list[dict[str, Any]] = []

        # Fault 1: Stale assumption persists from step 2 (-677) into step 3 (+677)
        f_stale = copy.deepcopy(rev_cap_0)
        vmap_s3 = gen_map_at_step(f_stale, 3)
        sv_677 = vmap_s3[677]
        f_stale["steps"][2]["preSolveCapture"]["signedSolverAssumptions"].append(-sv_677)
        f_stale["steps"][2]["postSolveObservation"]["answer"] = "unsat"
        f_stale["steps"][2]["postSolveObservation"]["observedDecodedWitness"] = None
        refresh_consistent_producer_metadata(f_stale, ref_gates_set)
        negative_controls.append(
            expect_rejection(
                "fault-stale-assumption-persists",
                rev_sched,
                f_stale,
                repo_root=REPO_ROOT,
                expected_kind="semantic_mismatch",
                expected_check="stale-or-mismatched-assumptions",
                require_semantic_diff=True,
            )
        )

        # Fault 2: Wrong assumption sign in step 1 (-677 flipped to +677)
        f_sign = copy.deepcopy(rev_cap_0)
        vmap_s1 = gen_map_at_step(f_sign, 1)
        sv1_677 = vmap_s1[677]
        s1_assumps = f_sign["steps"][0]["preSolveCapture"]["signedSolverAssumptions"]
        f_sign["steps"][0]["preSolveCapture"]["signedSolverAssumptions"] = [
            sv1_677 if l == -sv1_677 else l for l in s1_assumps
        ]
        refresh_consistent_producer_metadata(f_sign, ref_gates_set)
        res_sign = expect_rejection(
            "fault-wrong-assumption-sign",
            rev_sched,
            f_sign,
            repo_root=REPO_ROOT,
            expected_kind="semantic_mismatch",
            expected_check="stale-or-mismatched-assumptions",
            require_semantic_diff=True,
        )
        sd_sign = res_sign["semanticDifference"] or {}
        if "validAssignmentExcludedBySolver" not in sd_sign or "invalidAssignmentAdmittedBySolver" not in sd_sign:
            raise AssertionError("expected wrong-sign assumption fault to produce witnesses in BOTH directions")
        negative_controls.append(res_sign)

        # Fault 3: Consequential missing newly-demanded top-level gate definition (gate 797 = word[63]) in step 2
        f_miss_top = copy.deepcopy(rev_cap_0)
        vmap_s2 = gen_map_at_step(f_miss_top, 2)
        sv_797 = vmap_s2[797]
        g797_clauses = vd.expected_tseitin_clauses_for_gate(
            ref_gates_map[797],
            sv_797,
            lambda gl: (vmap_s2[abs(gl)] if gl > 0 else -vmap_s2[abs(gl)]),
        )
        f_miss_top["steps"][1]["preSolveCapture"]["demandAddedClauses"] = [
            cl
            for cl in f_miss_top["steps"][1]["preSolveCapture"]["demandAddedClauses"]
            if vd.canonical_clause(cl) not in g797_clauses
        ]
        refresh_consistent_producer_metadata(f_miss_top, ref_gates_set)
        negative_controls.append(
            expect_rejection(
                "fault-missing-definition-on-expand-top-gate",
                rev_sched,
                f_miss_top,
                repo_root=REPO_ROOT,
                expected_kind="semantic_mismatch",
                expected_check="missing-needed-gate-definition",
                require_semantic_diff=True,
            )
        )

        # Fault 4: Consequential missing newly-demanded intermediate carry gate (gate 796 feeding word[63]) in step 2
        f_miss_mid = copy.deepcopy(rev_cap_0)
        vmap_mid = gen_map_at_step(f_miss_mid, 2)
        sv_796 = vmap_mid[796]
        g796_clauses = vd.expected_tseitin_clauses_for_gate(
            ref_gates_map[796],
            sv_796,
            lambda gl: (vmap_mid[abs(gl)] if gl > 0 else -vmap_mid[abs(gl)]),
        )
        f_miss_mid["steps"][1]["preSolveCapture"]["demandAddedClauses"] = [
            cl
            for cl in f_miss_mid["steps"][1]["preSolveCapture"]["demandAddedClauses"]
            if vd.canonical_clause(cl) not in g796_clauses
        ]
        refresh_consistent_producer_metadata(f_miss_mid, ref_gates_set)
        negative_controls.append(
            expect_rejection(
                "fault-missing-definition-on-expand-intermediate-gate",
                rev_sched,
                f_miss_mid,
                repo_root=REPO_ROOT,
                expected_kind="semantic_mismatch",
                expected_check="missing-needed-gate-definition",
                require_semantic_diff=True,
            )
        )

        # Fault 4b: Missing gate 802 (sumFits65) in step 2 where -677 (word[3]==1) masks all 4 overflowing tuples
        # (2^63..2^63+3 have word[3]==0) on step 2 itself, caught immediately via gate-wise inventory refusal!
        f_miss_masked = copy.deepcopy(rev_cap_0)
        sv_802 = vmap_s2[802]
        g802_clauses = vd.expected_tseitin_clauses_for_gate(
            ref_gates_map[802],
            sv_802,
            lambda gl: (vmap_s2[abs(gl)] if gl > 0 else -vmap_s2[abs(gl)]),
        )
        f_miss_masked["steps"][1]["preSolveCapture"]["demandAddedClauses"] = [
            cl
            for cl in f_miss_masked["steps"][1]["preSolveCapture"]["demandAddedClauses"]
            if vd.canonical_clause(cl) not in g802_clauses
        ]
        refresh_consistent_producer_metadata(f_miss_masked, ref_gates_set)
        negative_controls.append(
            expect_rejection(
                "fault-missing-definition-masked-on-step2-caught-by-inventory",
                rev_sched,
                f_miss_masked,
                repo_root=REPO_ROOT,
                expected_kind="structural_refusal",
                expected_check="missing-needed-gate-definition",
                require_semantic_diff=False,
            )
        )

        # Fault 5: Extra persistent restriction clause in step 1 excluding valid odd positions (`p[0] = 0`)
        f_extra = copy.deepcopy(rev_cap_0)
        sv_p0 = gen_map_at_step(f_extra, 1)[365]
        f_extra["steps"][0]["preSolveCapture"]["demandAddedClauses"].append([-sv_p0])
        refresh_consistent_producer_metadata(f_extra, ref_gates_set)
        negative_controls.append(
            expect_rejection(
                "fault-extra-restriction-excludes-valid",
                rev_sched,
                f_extra,
                repo_root=REPO_ROOT,
                expected_kind="semantic_mismatch",
                expected_check="extra-unaccounted-persistent-clause",
                require_semantic_diff=True,
            )
        )

        # Fault 6: Fresh solver at step 7 renewal inherits prior generation's clause count (1,791 leaked clauses)
        f_gen_leak = copy.deepcopy(rev_cap_0)
        f_gen_leak["steps"][6]["preSolveCapture"]["activeClauseCount"] += 1791
        negative_controls.append(
            expect_rejection(
                "fault-fresh-solver-inherits-prior-gen-clauses",
                rev_sched,
                f_gen_leak,
                repo_root=REPO_ROOT,
                expected_kind="structural_refusal",
                expected_check="generation-boundary-violation",
                require_semantic_diff=False,
            )
        )

        # Fault 7: Fresh solver in generation 2 omits re-emitting gate 802 in step 8 (relying on discarded gen 1)
        f_gen2_omit = copy.deepcopy(rev_cap_0)
        vmap_s8 = gen_map_at_step(f_gen2_omit, 8)
        sv2_802 = vmap_s8[802]
        g802_gen2_clauses = vd.expected_tseitin_clauses_for_gate(
            ref_gates_map[802],
            sv2_802,
            lambda gl: (vmap_s8[abs(gl)] if gl > 0 else -vmap_s8[abs(gl)]),
        )
        f_gen2_omit["steps"][7]["preSolveCapture"]["demandAddedClauses"] = [
            cl
            for cl in f_gen2_omit["steps"][7]["preSolveCapture"]["demandAddedClauses"]
            if vd.canonical_clause(cl) not in g802_gen2_clauses
        ]
        refresh_consistent_producer_metadata(f_gen2_omit, ref_gates_set)
        negative_controls.append(
            expect_rejection(
                "fault-fresh-solver-omits-reemission-relying-on-gen1",
                rev_sched,
                f_gen2_omit,
                repo_root=REPO_ROOT,
                expected_kind="semantic_mismatch",
                expected_check="missing-needed-gate-definition",
                require_semantic_diff=True,
            )
        )

        # Fault 8: Non-injective variable mapping collision (distinct needed inputs p[0]=365 and p[1]=366 mapped to same solver var)
        f_collide = copy.deepcopy(worker_cap_0)
        vmap_w1 = gen_map_at_step(f_collide, 1)
        sv_w365 = vmap_w1[365]
        sv_w366 = vmap_w1[366]
        for st in f_collide["steps"]:
            if st["dispatchKind"] != "solver_call":
                continue
            cap = st["preSolveCapture"]
            if int(cap["solverGeneration"]) != 1:
                continue
            cap["newlyMappedVariables"] = [
                [int(gv), sv_w365 if int(gv) == 366 else int(sv)]
                for gv, sv in cap["newlyMappedVariables"]
            ]
            cap["demandAddedClauses"] = [
                [(sv_w365 if l == sv_w366 else (-sv_w365 if l == -sv_w366 else l)) for l in cl]
                for cl in cap["demandAddedClauses"]
            ]
            cap["signedSolverAssumptions"] = [
                (sv_w365 if l == sv_w366 else (-sv_w365 if l == -sv_w366 else l))
                for l in cap["signedSolverAssumptions"]
            ]
        refresh_consistent_producer_metadata(f_collide, ref_gates_set)
        negative_controls.append(
            expect_rejection(
                "fault-colliding-variable-mapping",
                worker_sched,
                f_collide,
                repo_root=REPO_ROOT,
                expected_kind="semantic_mismatch",
                expected_check="non-injective-variable-mapping",
                require_semantic_diff=True,
            )
        )

        # Fault 9: Solver-free FALSE (-1) query misclassified as invoking Sat::solve
        f_sf = copy.deepcopy(rev_cap_0)
        f_sf["steps"][3]["dispatchKind"] = "solver_call"
        f_sf["steps"][3]["postSolveObservation"]["solverInvoked"] = True
        negative_controls.append(
            expect_rejection(
                "fault-solver-free-misclassified",
                rev_sched,
                f_sf,
                repo_root=REPO_ROOT,
                expected_kind="structural_refusal",
                expected_check="solver-free-boundary-mismatch",
                require_semantic_diff=False,
            )
        )

        # Fault 10: Capture recorded after solver answer instead of before solver answer
        f_phase = copy.deepcopy(rev_cap_0)
        f_phase["steps"][0]["preSolveCapture"]["capturePhase"] = "after_solver_answer"
        negative_controls.append(
            expect_rejection(
                "fault-capture-after-solver-answer",
                rev_sched,
                f_phase,
                repo_root=REPO_ROOT,
                expected_kind="structural_refusal",
                expected_check="capture-phase-mismatch",
                require_semantic_diff=False,
            )
        )

        # Fault 11: Producer summary metadata out of sync with actual clause stream
        f_meta = copy.deepcopy(rev_cap_0)
        f_meta["producerSummary"]["demandAddedClausesByStep"][1] = 2514
        negative_controls.append(
            expect_rejection(
                "fault-inconsistent-producer-metadata",
                rev_sched,
                f_meta,
                repo_root=REPO_ROOT,
                expected_kind="structural_refusal",
                expected_check="producer-metadata-inconsistency",
                require_semantic_diff=False,
            )
        )

        # Fault 12: Pre-numbering graph differs from reviewed reference (disposable modified reference JSON)
        ctrl_dir = scratch_root / "controls"
        ctrl_dir.mkdir(parents=True, exist_ok=True)
        bad_mc_path = ctrl_dir / "modified-math-core.json"
        bad_mc = copy.deepcopy(q117_mc)
        bad_mc["circuit"]["word"][3] = 677  # flip -677 -> +677
        bad_mc_path.write_text(json.dumps(bad_mc), encoding="utf-8")
        try:
            res_gdiff = expect_rejection(
                "fault-pre-numbering-graph-diff",
                rev_sched,
                rev_cap_0,
                repo_root=REPO_ROOT,
                expected_kind="structural_refusal",
                expected_check="pre-numbering-graph-mismatch",
                require_semantic_diff=False,
                reference_math_core_override=bad_mc_path,
            )
            if "word[3]: observed -677 != reference 677" not in res_gdiff["reason"]:
                raise AssertionError(f"expected exact word[3] diff in reason, got {res_gdiff['reason']!r}")
            negative_controls.append(res_gdiff)
        finally:
            bad_mc_path.unlink(missing_ok=True)

        # Fault 12b: Recorded observation inconsistency on solver-free step #4 (`postSolveObservation.solverGeneration`)
        f_obs_sf = copy.deepcopy(rev_cap_0)
        f_obs_sf["steps"][3]["postSolveObservation"]["solverGeneration"] = 2
        negative_controls.append(
            expect_rejection(
                "fault-post-obs-generation-on-solver-free",
                rev_sched,
                f_obs_sf,
                repo_root=REPO_ROOT,
                expected_kind="structural_refusal",
                expected_check="post-observation-inconsistency",
                require_semantic_diff=False,
            )
        )

        # Fault 12c: Recorded observation inconsistency on renewed call #7 (`postSolveObservation.solverGeneration`)
        f_obs_ren = copy.deepcopy(rev_cap_0)
        f_obs_ren["steps"][6]["postSolveObservation"]["solverGeneration"] = 1
        negative_controls.append(
            expect_rejection(
                "fault-post-obs-generation-on-renewed-call",
                rev_sched,
                f_obs_ren,
                repo_root=REPO_ROOT,
                expected_kind="structural_refusal",
                expected_check="post-observation-inconsistency",
                require_semantic_diff=False,
            )
        )

        # Fault 12d: Recorded `schedule.request` object disagrees with external schedule (digest untouched)
        f_req_obj = copy.deepcopy(rev_cap_0)
        f_req_obj["schedule"]["request"]["shape"]["offset"] = "1"
        negative_controls.append(
            expect_rejection(
                "fault-recorded-request-object-mismatch",
                rev_sched,
                f_req_obj,
                repo_root=REPO_ROOT,
                expected_kind="structural_refusal",
                expected_check="schedule-binding",
                require_semantic_diff=False,
            )
        )

        # Fault 12e: Duplicate `newlyMappedVariables` entry in step 1 (`[801, sv_801]` listed twice)
        f_dup_map = copy.deepcopy(rev_cap_0)
        sv1_801 = gen_map_at_step(f_dup_map, 1)[801]
        f_dup_map["steps"][0]["preSolveCapture"]["newlyMappedVariables"].append([801, sv1_801])
        negative_controls.append(
            expect_rejection(
                "fault-duplicate-newly-mapped-variable",
                rev_sched,
                f_dup_map,
                repo_root=REPO_ROOT,
                expected_kind="structural_refusal",
                expected_check="duplicate-or-remapped-variable",
                require_semantic_diff=False,
            )
        )

        # Fault 12f: Missing `signedSolverAssumptions` on a call whose filtered assumptions are empty (`rawQueryLiterals: [1]`)
        empty_sched = copy.deepcopy(rev_sched)
        empty_sched["queries"] = [
            {
                "stepIndex": 1,
                "label": "empty_after_true_filter",
                "renewBefore": False,
                "rawQueryLiterals": [1],
                "intent": "Empty assumption slice after filtering TRUE (1).",
            }
        ]
        f_empty_no_assump = copy.deepcopy(rev_cap_0)
        f_empty_no_assump["schedule"]["queriesCanonicalSha256"] = vd.sha256_bytes(
            vd.canonical_json_bytes(empty_sched["queries"])
        )
        f_empty_no_assump["steps"] = [
            {
                "stepIndex": 1,
                "label": "empty_after_true_filter",
                "renewBefore": False,
                "rawQueryLiterals": [1],
                "dispatchKind": "solver_call",
                "preSolveCapture": {
                    "capturePhase": "before_solver_answer",
                    "mapperReadPhase": vd.EXPECTED_MAPPER_READ_PHASE,
                    "renewalTriggered": False,
                    "solverGeneration": 1,
                    "callIndexInGeneration": 1,
                    "generationBootstrapClauses": [[1]],
                    "demandAddedClauses": [],
                    "activeClauseCount": 1,
                    "maxSolverVariable": 1,
                    "maxObservedClauseOrAssumptionVar": 1,
                    # `signedSolverAssumptions` intentionally omitted!
                    "newlyMappedVariables": [],
                },
                "postSolveObservation": {
                    "solverInvoked": True,
                    "answer": "sat",
                    "solvesCounter": 1,
                    "totalClausesCounter": 1,
                    "emittedVariablesCounter": 1,
                    "solverGeneration": 1,
                    "numbersInGeneration": 1,
                    "workBefore": 0,
                    "workAfter": 0,
                    "workDelta": 0,
                    "observedDecodedWitness": rev_cap_0["steps"][0]["postSolveObservation"]["observedDecodedWitness"],
                },
            }
        ]
        refresh_consistent_producer_metadata(f_empty_no_assump, ref_gates_set)
        negative_controls.append(
            expect_rejection(
                "fault-missing-signed-assumptions-on-empty-query",
                empty_sched,
                f_empty_no_assump,
                repo_root=REPO_ROOT,
                expected_kind="structural_refusal",
                expected_check="assumptions-schema-missing",
                require_semantic_diff=False,
            )
        )

        # Fault 12g: Changed query order (steps 3 and 5 swapped in capture against external schedule)
        f_order = copy.deepcopy(rev_cap_0)
        f_order["steps"][2], f_order["steps"][4] = f_order["steps"][4], f_order["steps"][2]
        refresh_consistent_producer_metadata(f_order, ref_gates_set)
        negative_controls.append(
            expect_rejection(
                "fault-swapped-query-order",
                rev_sched,
                f_order,
                repo_root=REPO_ROOT,
                expected_kind="structural_refusal",
                expected_check="query-order-mismatch",
                require_semantic_diff=False,
            )
        )

        # Fault 12h: Wrong generation on non-renewal step (step 2 jumps to generation 2 without renewBefore)
        f_wrong_gen = copy.deepcopy(rev_cap_0)
        f_wrong_gen["steps"][1]["preSolveCapture"]["solverGeneration"] = 2
        refresh_consistent_producer_metadata(f_wrong_gen, ref_gates_set)
        negative_controls.append(
            expect_rejection(
                "fault-wrong-generation-without-renewal",
                rev_sched,
                f_wrong_gen,
                repo_root=REPO_ROOT,
                expected_kind="structural_refusal",
                expected_check="generation-boundary-violation",
                require_semantic_diff=False,
            )
        )

        # Fault 12i: Linked CaDiCaL checksum set to 64 zeroes (`linkedSolver.cargoLock.checksum`)
        f_cadical_zero = copy.deepcopy(rev_cap_0)
        f_cadical_zero["provenance"]["linkedSolver"]["cargoLock"]["checksum"] = "0" * 64
        negative_controls.append(
            expect_rejection(
                "fault-cadical-checksum-zeroed",
                rev_sched,
                f_cadical_zero,
                repo_root=REPO_ROOT,
                expected_kind="provenance_or_pin_refusal",
                expected_check="linked-solver-lock-mismatch",
                require_semantic_diff=False,
            )
        )

        # Fault 12j: Tampered Cargo profile settings (`offline: false`)
        f_prof = copy.deepcopy(rev_cap_0)
        f_prof["provenance"]["toolIdentities"]["cargoProfile"]["offline"] = False
        negative_controls.append(
            expect_rejection(
                "fault-cargo-profile-mismatch",
                rev_sched,
                f_prof,
                repo_root=REPO_ROOT,
                expected_kind="provenance_or_pin_refusal",
                expected_check="cargo-profile-mismatch",
                require_semantic_diff=False,
            )
        )

        # Fault 12k: Tampered Q140 reference `resultsSha256` pin
        f_q140_pin = copy.deepcopy(rev_cap_0)
        f_q140_pin["provenance"]["referenceBindings"]["q140CycleGraph"]["resultsSha256"] = "0" * 64
        negative_controls.append(
            expect_rejection(
                "fault-q140-reference-hash-tampered",
                rev_sched,
                f_q140_pin,
                repo_root=REPO_ROOT,
                expected_kind="provenance_or_pin_refusal",
                expected_check="reference-graph-pin-mismatch",
                require_semantic_diff=False,
            )
        )

        # Fault 12l: Tampered disposable variant `generatedBitsRsSha256` digest
        f_bits_art = copy.deepcopy(rev_cap_0)
        f_bits_art["provenance"]["captureChanges"]["disposableVariantArtifacts"]["instrumentedCapture"][
            "generatedBitsRsSha256"
        ] = "0" * 64
        negative_controls.append(
            expect_rejection(
                "fault-disposable-variant-bits-digest-tampered",
                rev_sched,
                f_bits_art,
                repo_root=REPO_ROOT,
                expected_kind="provenance_or_pin_refusal",
                expected_check="capture-artifact-pin-mismatch",
                require_semantic_diff=False,
            )
        )

        # Fault 12m: Inconclusive solver timeout/budget answer (`postSolveObservation.answer = 'unknown'`) on step #6
        f_unk = copy.deepcopy(rev_cap_0)
        f_unk["steps"][5]["postSolveObservation"]["answer"] = "unknown"
        refresh_consistent_producer_metadata(f_unk, ref_gates_set)
        negative_controls.append(
            expect_rejection(
                "fault-solver-answer-unknown-inconclusive",
                rev_sched,
                f_unk,
                repo_root=REPO_ROOT,
                expected_kind="structural_refusal",
                expected_check="inconclusive-solver-unknown",
                require_semantic_diff=False,
            )
        )

        # Fault 12n: Duplicate redundant Tseitin clause emitted with updated counters (`duplicate-emitted-clause`)
        f_dup_cl = copy.deepcopy(rev_cap_0)
        first_cl = list(f_dup_cl["steps"][0]["preSolveCapture"]["demandAddedClauses"][0])
        f_dup_cl["steps"][0]["preSolveCapture"]["demandAddedClauses"].append(first_cl)
        refresh_consistent_producer_metadata(f_dup_cl, ref_gates_set)
        negative_controls.append(
            expect_rejection(
                "fault-duplicate-redundant-clause",
                rev_sched,
                f_dup_cl,
                repo_root=REPO_ROOT,
                expected_kind="structural_refusal",
                expected_check="duplicate-emitted-clause",
                require_semantic_diff=False,
            )
        )

        # Faults 13-16: Isolated disposable dependency-change & missing-identity controls
        negative_controls.extend(
            run_isolated_workspace_controls(
                rev_sched,
                rev_cap_0,
                scratch_root=scratch_root,
            )
        )

    total_wall_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    return {
        "offlineZeroSubprocessGuard": True,
        "positiveCapturesVerified": len(positive_verdicts),
        "positiveControlsVerified": len(positive_controls),
        "negativeControlsRejectedAsExpected": len(negative_controls),
        "reviewerQ179OrderPredictionConfirmed": {
            "adviceId": "efe1f897dfadef24a1e906f1331e01e6e9a326b30d75ee4630a93aa07f0b2ee0",
            "topic": "q179-review-order",
            "predictedDemandClauseAdditions": [38, 1753, 0, 0, 0, 0, 38, 1753],
            "observedOffset0DemandClauseAdditions": loaded_captures[
                "reviewer-q179-order--offset-0.capture.json"
            ]["producerSummary"]["demandAddedClausesByStep"],
            "observedOffsetI64MaxDemandClauseAdditions": loaded_captures[
                "reviewer-q179-order--offset-i64-max.capture.json"
            ]["producerSummary"]["demandAddedClausesByStep"],
            "step4SolverFreeConfirmed": True,
            "step6SolverUnsatConfirmed": True,
            "otherStepsSatConfirmed": True,
            "step7RenewalDistinctDenseNumberingConfirmed": True,
        },
        "offlineSuiteWallMs": total_wall_ms,
        "positiveCaptures": positive_verdicts,
        "positiveControls": positive_controls,
        "negativeControls": negative_controls,
    }


def run_generate(*, scratch_root: Path) -> dict[str, Any]:
    import capture_deferred as cd  # noqa: PLC0415

    before_digests = snapshot_untouched_digests(REPO_ROOT)
    t0 = time.perf_counter()
    pool = cd.DisposableDeferredPool(scratch_root=scratch_root, repo_root=REPO_ROOT)

    CAPTURES_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    capture_exec_metrics: dict[str, Any] = {}
    for spec in COMMITTED_CAPTURE_SPECS:
        sched_path = SCHEDULES_DIR / str(spec["scheduleFile"])
        out_path = CAPTURES_DIR / str(spec["captureFile"])
        cap_doc, exec_m = cd.capture_for_schedule_request(
            sched_path,
            str(spec["requestId"]),
            pool=pool,
        )
        out_path.write_text(json.dumps(cap_doc, indent=2) + "\n", encoding="utf-8")
        capture_exec_metrics[str(spec["captureFile"])] = exec_m

    gen_wall_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    offline_report = run_offline_verification_and_controls(scratch_root=scratch_root)

    after_digests = snapshot_untouched_digests(REPO_ROOT)
    if before_digests != after_digests:
        raise AssertionError("repository files outside deferred-queries changed during --generate!")

    summary_doc = {
        "schema": "deferred-queries-summary/v1",
        "workItem": "Q179",
        "handoff": "java/deferred-queries · Edition 1",
        "workspaceBaseRevision": pool.ws_info["workspaceBaseRevision"],
        "repositoryUntouchedFilesVerified": len(after_digests),
        "disposableBuildMetrics": pool.build_metrics,
        "captureExecutionMetrics": capture_exec_metrics,
        "generateTotalWallMs": gen_wall_ms,
        "verificationAndControls": offline_report,
    }
    SUMMARY_PATH.write_text(json.dumps(summary_doc, indent=2) + "\n", encoding="utf-8")
    return summary_doc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--generate",
        action="store_true",
        help="Run disposable Rust probes sequentially to regenerate `captures/*.json` and `results/summary.json`.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Run 100%% offline verification and positive/negative control suite (zero subprocesses).",
    )
    parser.add_argument(
        "--scratch-dir",
        type=Path,
        default=None,
        help="Scratch directory outside the checkout and off `/tmp`.",
    )
    args = parser.parse_args(argv)
    scratch_root = (args.scratch_dir or default_scratch_root()).resolve()
    if str(scratch_root).startswith("/tmp") or scratch_root.is_relative_to(REPO_ROOT):
        raise ValueError(f"scratch_root {scratch_root} must stay off /tmp and outside checkout")
    scratch_root.mkdir(parents=True, exist_ok=True)

    if args.generate:
        summary = run_generate(scratch_root=scratch_root)
        vc = summary["verificationAndControls"]
        print(
            json.dumps(
                {
                    "mode": "generate+check",
                    "status": "ok",
                    "workspaceBaseRevision": summary["workspaceBaseRevision"],
                    "positiveCapturesVerified": vc["positiveCapturesVerified"],
                    "positiveControlsVerified": vc["positiveControlsVerified"],
                    "negativeControlsRejectedAsExpected": vc["negativeControlsRejectedAsExpected"],
                    "reviewerPredictionConfirmed": vc["reviewerQ179OrderPredictionConfirmed"][
                        "observedOffset0DemandClauseAdditions"
                    ],
                    "generateTotalWallMs": summary["generateTotalWallMs"],
                    "offlineSuiteWallMs": vc["offlineSuiteWallMs"],
                },
                indent=2,
            )
        )
        return 0

    before_digests = snapshot_untouched_digests(REPO_ROOT)
    vc = run_offline_verification_and_controls(scratch_root=scratch_root)
    after_digests = snapshot_untouched_digests(REPO_ROOT)
    if before_digests != after_digests:
        raise AssertionError("repository files changed during offline --check!")

    if not SUMMARY_PATH.is_file():
        raise FileNotFoundError(f"missing committed {SUMMARY_PATH}")
    saved_summary = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    saved_vc = saved_summary.get("verificationAndControls") or {}
    if (
        saved_vc.get("positiveCapturesVerified") != vc["positiveCapturesVerified"]
        or saved_vc.get("positiveControlsVerified") != vc["positiveControlsVerified"]
        or saved_vc.get("negativeControlsRejectedAsExpected") != vc["negativeControlsRejectedAsExpected"]
    ):
        raise AssertionError("committed results/summary.json counts out of sync with live --check")
    saved_digests = {c["captureFile"]: c["captureSha256"] for c in saved_vc.get("positiveCaptures", [])}
    live_digests = {c["captureFile"]: c["captureSha256"] for c in vc["positiveCaptures"]}
    if saved_digests != live_digests:
        raise AssertionError("committed results/summary.json capture SHA-256 digests out of sync with captures/")

    print(
        json.dumps(
            {
                "mode": "check",
                "status": "ok",
                "offlineZeroSubprocessGuard": vc["offlineZeroSubprocessGuard"],
                "positiveCapturesVerified": vc["positiveCapturesVerified"],
                "positiveControlsVerified": vc["positiveControlsVerified"],
                "negativeControlsRejectedAsExpected": vc["negativeControlsRejectedAsExpected"],
                "reviewerPredictionConfirmed": vc["reviewerQ179OrderPredictionConfirmed"][
                    "observedOffset0DemandClauseAdditions"
                ],
                "offlineSuiteWallMs": vc["offlineSuiteWallMs"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
