#!/usr/bin/env python3
"""End-to-end trial runner, cost meter, and control suite for Q117 (`lean-trial-certificate`).

Modes:
  - `python3 verification/experiments/lean-trial-certificate/run_trial.py --generate`
      Stages disposable Rust producer builds outside the checkout, verifies byte-for-byte CNF
      equivalence between unmodified `cycles.rs` and the branch-trace build, emits the narrow
      certificates under `certificates/`, measures producer and 3x fresh consumer subprocess
      wall time and peak RSS, runs all positive and negative controls, and writes
      `results/summary.json`.
  - `python3 verification/experiments/lean-trial-certificate/run_trial.py --check`
      Re-verifies all committed certificates and control scenarios using only the pure-Python
      independent consumer (`verify_certificate.py`) without invoking Cargo, asserting that
      every verdict and first failed check matches `results/summary.json`.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import produce_certificate as producer
import verify_certificate as consumer

REQ_ZERO = HERE / "requests" / "offset-zero.json"
REQ_MAX = HERE / "requests" / "offset-i64-max.json"
CERT_DIR = HERE / "certificates"
RESULTS_DIR = HERE / "results"
SUMMARY_JSON = RESULTS_DIR / "summary.json"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def write_compact_math_core(path: Path, mc: dict[str, Any]) -> None:
    """Write human-readable JSON with one gate per line to keep narrow certificates compact."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(mc, indent=2) + "\n"
    # Compact inner gate tuples `[id, "op", a, b]` onto single lines for readability and small size
    lines_out: list[str] = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        stripped = lines[i].strip()
        if stripped == "[" and i + 5 < len(lines) and lines[i + 2].strip().startswith('"'):
            # Collect tuple until closing `]` or `],`
            j = i + 1
            parts = []
            while j < len(lines) and not lines[j].strip().startswith("]"):
                parts.append(lines[j].strip().rstrip(","))
                j += 1
            if j < len(lines) and len(parts) in (4, 5):
                indent = lines[i][: len(lines[i]) - len(lines[i].lstrip())]
                tail = "," if lines[j].strip().endswith(",") else ""
                lines_out.append(f"{indent}[{', '.join(parts)}]{tail}")
                i = j + 1
                continue
        lines_out.append(lines[i])
        i += 1
    path.write_text("\n".join(lines_out) + "\n", encoding="utf-8")


def measure_fresh_consumer_processes(
    req_path: Path,
    cert_path: Path,
    *,
    repeats: int = 3,
    extra_args: list[str] | None = None,
) -> dict[str, Any]:
    """Measure independent consumer across `repeats` fresh Python subprocesses (`wait4` wall time + peak RSS)."""
    runs: list[dict[str, Any]] = []
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    for _ in range(repeats):
        cmd = [
            sys.executable,
            "-B",
            str(HERE / "verify_certificate.py"),
            "--request",
            str(req_path),
            "--certificate",
            str(cert_path),
            "--json",
            *(extra_args or []),
        ]
        m = producer.run_measured_subprocess(cmd, cwd=HERE, env={**env, " _ALLOW_FAIL": "0"}) if False else None
        # Allow non-zero exit codes for negative controls while still capturing wait4 rusage:
        m = _run_consumer_wait4(cmd, env=env)
        verdict = json.loads(m["stdout"])
        runs.append(
            {
                "exitCode": m["exitCode"],
                "wallMs": m["wallMs"],
                "peakRssKiB": m["peakRssKiB"],
                "inProcessElapsedMs": verdict["elapsedMs"],
                "verdict": verdict,
            }
        )
    wall_times = sorted(r["wallMs"] for r in runs)
    rss_values = sorted(r["peakRssKiB"] for r in runs)
    in_proc = sorted(r["inProcessElapsedMs"] for r in runs)
    return {
        "repeats": repeats,
        "medianWallMs": wall_times[len(wall_times) // 2],
        "minWallMs": wall_times[0],
        "maxWallMs": wall_times[-1],
        "medianInProcessMs": in_proc[len(in_proc) // 2],
        "medianPeakRssKiB": rss_values[len(rss_values) // 2],
        "maxPeakRssKiB": rss_values[-1],
        "verdict": runs[0]["verdict"],
        "exitCode": runs[0]["exitCode"],
    }


def _run_consumer_wait4(cmd: list[str], *, env: dict[str, str]) -> dict[str, Any]:
    import selectors
    import time

    t0 = time.perf_counter()
    proc = subprocess.Popen(
        cmd,
        cwd=HERE,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    assert proc.stdout is not None and proc.stderr is not None
    sel = selectors.DefaultSelector()
    sel.register(proc.stdout, selectors.EVENT_READ)
    sel.register(proc.stderr, selectors.EVENT_READ)
    out_chunks: list[str] = []
    err_chunks: list[str] = []
    while sel.get_map():
        for key, _ in sel.select():
            chunk = key.fileobj.read(65536)
            if not chunk:
                sel.unregister(key.fileobj)
            elif key.fileobj is proc.stdout:
                out_chunks.append(chunk)
            else:
                err_chunks.append(chunk)
    _, status, rusage = os.wait4(proc.pid, 0)
    exit_code = os.waitstatus_to_exitcode(status)
    proc.stdout.close()
    proc.stderr.close()
    return {
        "exitCode": exit_code,
        "stdout": "".join(out_chunks),
        "stderr": "".join(err_chunks),
        "wallMs": round((time.perf_counter() - t0) * 1000.0, 3),
        "peakRssKiB": int(rusage.ru_maxrss),
    }


def append_exclude_constant_to_math_core(mc_orig: dict[str, Any], excluded_value: int) -> dict[str, Any]:
    """Build a valid Tseitin-consistent circuit copy adding `word != excluded_value` to `conditions`."""
    mc = copy.deepcopy(mc_orig)
    circ = mc["circuit"]
    next_var = int(circ["maxVar"]) + 1
    gates: list[list[Any]] = list(circ["gates"])
    word_lits: list[int] = list(circ["word"])

    # Build `all_match = AND_{i=0..63} (word[i] if bit_i == 1 else -word[i])`
    acc_lit = 1  # TRUE
    for i, wlit in enumerate(word_lits):
        bit_set = ((excluded_value >> i) & 1) == 1
        target_lit = wlit if bit_set else -wlit
        if acc_lit == 1:
            acc_lit = target_lit
        else:
            gvar = next_var
            next_var += 1
            gates.append([gvar, "and", acc_lit, target_lit])
            acc_lit = gvar

    circ["maxVar"] = next_var - 1
    circ["gates"] = gates
    circ["conditions"] = [*circ["conditions"], -acc_lit]

    # Recompute exact Tseitin clauseCount and emittedCnfSha256
    clause_lines = ["1 0\n"]
    gate_map = {int(row[0]): row for row in gates}
    for v in range(2, circ["maxVar"] + 1):
        row = gate_map.get(v)
        if row is None:
            continue
        op = row[1]
        if op == "and":
            a, b = int(row[2]), int(row[3])
            clause_lines.extend([f"{-v} {a} 0\n", f"{-v} {b} 0\n", f"{v} {-a} {-b} 0\n"])
        elif op == "xor":
            x, y = int(row[2]), int(row[3])
            clause_lines.extend([f"{-v} {x} {y} 0\n", f"{-v} {-x} {-y} 0\n", f"{v} {-x} {y} 0\n", f"{v} {x} {-y} 0\n"])
        elif op == "ite":
            c, a, b = int(row[2]), int(row[3]), int(row[4])
            clause_lines.extend([f"{-c} {-a} {v} 0\n", f"{-c} {a} {-v} 0\n", f"{c} {-b} {v} 0\n", f"{c} {b} {-v} 0\n"])
    for cl in circ.get("extraClauses", []):
        clause_lines.append((" ".join(str(l) for l in cl) + " 0\n") if cl else "0\n")

    circ["clauseCount"] = len(clause_lines)
    circ["emittedCnfSha256"] = sha256_bytes("".join(clause_lines).encode("utf-8"))
    return mc


def run_negative_controls(
    cert_zero: dict[str, Any],
    cert_max: dict[str, Any],
    shared_mc: dict[str, Any],
    fault_no_guard_cert: dict[str, Any],
    fault_excl_m1_cert: dict[str, Any],
    fault_no_fits_cert: dict[str, Any],
    scratch_tmp: Path,
) -> list[dict[str, Any]]:
    """Execute all distinguishing, faulty-producer, semantic, malformed, and stale-change controls."""
    scratch_tmp.mkdir(parents=True, exist_ok=True)
    controls: list[dict[str, Any]] = []

    def record_control(
        name: str,
        category: str,
        req_obj_or_path: Path | dict[str, Any],
        cert_raw_or_obj: bytes | dict[str, Any],
        *,
        allow_unpinned_source: bool = False,
        expected_kind: str,
        expected_first_check: str,
    ) -> None:
        cdir = scratch_tmp / f"ctrl-{name}"
        cdir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(CERT_DIR / "shared-math-core.json", cdir / "shared-math-core.json")
        if isinstance(req_obj_or_path, Path):
            rpath = req_obj_or_path
        else:
            rpath = cdir / "request.json"
            rpath.write_text(json.dumps(req_obj_or_path, indent=2) + "\n", encoding="utf-8")
        cpath = cdir / "certificate.json"
        if isinstance(cert_raw_or_obj, bytes):
            cpath.write_bytes(cert_raw_or_obj)
        else:
            cpath.write_text(json.dumps(cert_raw_or_obj, indent=2) + "\n", encoding="utf-8")

        res = consumer.verify(rpath, cpath, allow_unpinned_source=allow_unpinned_source)
        if res["status"] != "rejected":
            raise AssertionError(f"control {name} unexpectedly ACCEPTED: {res}")
        if res["rejectionKind"] != expected_kind or res["firstFailedCheck"] != expected_first_check:
            raise AssertionError(
                f"control {name} mismatch: got ({res['rejectionKind']}, {res['firstFailedCheck']}), "
                f"expected ({expected_kind}, {expected_first_check}); full={res}"
            )
        controls.append(
            {
                "id": name,
                "category": category,
                "allowUnpinnedSource": allow_unpinned_source,
                "status": res["status"],
                "rejectionKind": res["rejectionKind"],
                "firstFailedCheck": res["firstFailedCheck"],
                "reason": res["reason"],
                "details": res.get("details", {}),
                "elapsedMs": res["elapsedMs"],
            }
        )

    import shutil

    # 1. Remove a necessary obligation (`whole-domain-coverage`), leaving only the 5 point witnesses
    c_missing_ob = copy.deepcopy(cert_zero)
    c_missing_ob["claimedObligations"] = [
        ob for ob in c_missing_ob["claimedObligations"] if ob != "whole-domain-coverage"
    ]
    record_control(
        "remove-whole-domain-obligation",
        "incomplete_obligations",
        REQ_ZERO,
        c_missing_ob,
        expected_kind="incomplete_obligations",
        expected_first_check="obligation-inventory:whole-domain-coverage",
    )

    # 2. Exchange evidence between the two requests (offset=0 cert supplied for offset=i64::MAX, and vice versa)
    record_control(
        "exchange-offset0-cert-for-i64max-request",
        "request_exchange",
        REQ_MAX,
        cert_zero,
        expected_kind="provenance_or_attribution_failure",
        expected_first_check="request-binding",
    )
    record_control(
        "exchange-i64max-cert-for-offset0-request",
        "request_exchange",
        REQ_ZERO,
        cert_max,
        expected_kind="provenance_or_attribution_failure",
        expected_first_check="request-binding",
    )

    # 3. Re-wrap reused identical mathCore under offset=i64::MAX requestSha256, but misattribute branchTrace from offset=0
    c_wrong_branch = copy.deepcopy(cert_max)
    c_wrong_branch.pop("mathCore", None)
    c_wrong_branch["mathCorePath"] = "shared-math-core.json"
    c_wrong_branch["branchTrace"] = copy.deepcopy(cert_zero["branchTrace"])
    record_control(
        "reused-math-with-misattributed-direct-branch",
        "branch_attribution",
        REQ_MAX,
        c_wrong_branch,
        expected_kind="provenance_or_attribution_failure",
        expected_first_check="branch-trace",
    )

    # 4a. Isolated faulty producer (`no-origin-guard` on offset=i64::MAX) against production-pinned request:
    # Detected first as a changed source digest (`source-binding`), separated cleanly from semantic checking!
    record_control(
        "faulty-producer-no-origin-guard-pinned-digest",
        "provenance_vs_semantic",
        REQ_MAX,
        fault_no_guard_cert,
        allow_unpinned_source=False,
        expected_kind="provenance_or_attribution_failure",
        expected_first_check="source-binding",
    )

    # 4b. Isolated faulty producer (`no-origin-guard` on offset=i64::MAX) with `--allow-unpinned-source`:
    # Isolates pure semantic & branch failure from changed digest: took `emit_direct` with out-of-range scaled origin,
    # and OBDD semantic diagnosis proves 0 of 2^64 inputs survive (every alternative encoding ruled out!).
    record_control(
        "faulty-producer-no-origin-guard-semantic",
        "faulty_producer_semantic",
        REQ_MAX,
        fault_no_guard_cert,
        allow_unpinned_source=True,
        expected_kind="semantic_failure",
        expected_first_check="branch-trace",
    )
    diag = controls[-1]["details"]["semanticDiagnosis"]
    assert diag["coveredDomainCount"] == 0 and diag["rawAdmittedCount"] == 0, diag

    # 4c. Faulty producer (`no-origin-guard`) that ALSO forges a 2-frame fallback branchTrace + effectiveShape:
    # Its 63-bit `cycles` input width contradicts the 62-bit width derived from `effectiveShape` (`input-bit-widths`),
    # and if evaluated with its own 63-bit `effectiveShape` under `--allow-unpinned-source` (Control 4d), fails `anchor-witness` with 0/2^64 coverage!
    c_forged_trace_mutant = copy.deepcopy(fault_no_guard_cert)
    c_forged_trace_mutant["branchTrace"] = copy.deepcopy(cert_max["branchTrace"])
    c_forged_trace_mutant["mathCore"]["effectiveShape"] = copy.deepcopy(shared_mc["effectiveShape"])
    c_forged_trace_mutant["mathCoreSha256"] = sha256_bytes(canonical_json_bytes(c_forged_trace_mutant["mathCore"]))
    record_control(
        "faulty-producer-no-origin-guard-forged-fallback-trace",
        "faulty_producer_semantic",
        REQ_MAX,
        c_forged_trace_mutant,
        allow_unpinned_source=True,
        expected_kind="malformed_evidence",
        expected_first_check="input-bit-widths",
    )

    # 5a. Semantic control: exclude -1 from the actual encoding while claiming full coverage
    record_control(
        "semantic-exclude-minus-one",
        "semantic_control",
        REQ_ZERO,
        fault_excl_m1_cert,
        allow_unpinned_source=True,
        expected_kind="semantic_failure",
        expected_first_check="anchor-witness:-1",
    )
    assert controls[-1]["details"]["lossConfirmed"] is True
    assert controls[-1]["details"]["alternativeEncodingsExist"] is False

    # 5b. Semantic control: exclude a non-anchor interior input (x = 42) so ALL FIVE anchors pass!
    # Proves whole-domain OBDD coverage catches any single lost interior input among 2^64 values.
    def sync_instrumentation_to_circuit(c_obj: dict[str, Any]) -> None:
        circ_obj = c_obj["mathCore"]["circuit"]
        cnf_sha = circ_obj["emittedCnfSha256"]
        comp_sha = sha256_bytes(canonical_json_bytes(circ_obj))
        ins = c_obj["sourceProvenance"]["instrumentation"]
        ins["instrumentedCnfSha256"] = cnf_sha
        ins["instrumentedCompleteCircuitSha256"] = comp_sha
        ins["cnfByteForByteIdentical"] = ins.get("unmodifiedCnfSha256") == cnf_sha
        ins["completeCircuitByteForByteIdentical"] = ins.get("unmodifiedCompleteCircuitSha256") == comp_sha

    mc_no_42 = append_exclude_constant_to_math_core(shared_mc, 42)
    c_no_42 = copy.deepcopy(cert_zero)
    c_no_42["mathCore"] = mc_no_42
    c_no_42["mathCoreSha256"] = sha256_bytes(canonical_json_bytes(mc_no_42))
    sync_instrumentation_to_circuit(c_no_42)
    record_control(
        "semantic-exclude-interior-point-42",
        "semantic_control",
        REQ_ZERO,
        c_no_42,
        allow_unpinned_source=True,
        expected_kind="semantic_failure",
        expected_first_check="whole-domain-coverage",
    )
    assert controls[-1]["details"]["firstMissingInput"] == "42"
    assert controls[-1]["details"]["missingDomainCount"] == "1"
    assert controls[-1]["details"]["lossConfirmed"] is True

    # 6. Semantic control: missing `sum_fits` allows 8 boundary tuples to wrap modulo 2^64
    record_control(
        "semantic-missing-sum-fits-unintended-wrap",
        "semantic_control",
        REQ_ZERO,
        fault_no_fits_cert,
        allow_unpinned_source=True,
        expected_kind="semantic_failure",
        expected_first_check="no-unintended-wrap",
    )

    # 7. Forged producer-controlled metadata check
    c_bad_meta = copy.deepcopy(cert_zero)
    c_bad_meta.pop("mathCore", None)
    c_bad_meta["mathCorePath"] = "shared-math-core.json"
    c_bad_meta["producerMetadata"]["claimedAdmittedCount"] = "18446744073709551624"
    record_control(
        "forged-producer-metadata-count",
        "metadata_recomputation",
        REQ_ZERO,
        c_bad_meta,
        expected_kind="provenance_or_attribution_failure",
        expected_first_check="metadata-consistency",
    )

    # 8a. Malformed evidence: tampered gate definition disagreeing with emitted CNF SHA-256
    mc_tampered = copy.deepcopy(shared_mc)
    mc_tampered["circuit"]["gates"][0][1] = "and" if mc_tampered["circuit"]["gates"][0][1] != "and" else "xor"
    if mc_tampered["circuit"]["gates"][0][1] == "xor":
        mc_tampered["circuit"]["gates"][0][2] = abs(int(mc_tampered["circuit"]["gates"][0][2]))
        mc_tampered["circuit"]["gates"][0][3] = abs(int(mc_tampered["circuit"]["gates"][0][3]))
    c_tampered = copy.deepcopy(cert_zero)
    c_tampered["mathCore"] = mc_tampered
    c_tampered["mathCoreSha256"] = sha256_bytes(canonical_json_bytes(mc_tampered))
    record_control(
        "malformed-tampered-gate-vs-cnf",
        "malformed_evidence",
        REQ_ZERO,
        c_tampered,
        expected_kind="malformed_evidence",
        expected_first_check="circuit-cnf-integrity",
    )

    # 8b. Malformed evidence: truncated JSON bytes
    record_control(
        "malformed-truncated-json",
        "malformed_evidence",
        REQ_ZERO,
        b'{"schema": "cycle-coverage-certificate/v1", "requestId": ',
        expected_kind="malformed_evidence",
        expected_first_check="certificate-json-parse",
    )

    # 9. Stale evidence after a relevant source change (new `cycles.rs` digest in caller request invalidates old cert)
    req_updated_source = json.loads(REQ_ZERO.read_text(encoding="utf-8"))
    req_updated_source["sourceBinding"]["lib/src/bmc/bits/cycles.rs"]["sha256"] = "0" * 64
    c_rebound_req_only = copy.deepcopy(cert_zero)
    c_rebound_req_only.pop("mathCore", None)
    c_rebound_req_only["mathCorePath"] = "shared-math-core.json"
    record_control(
        "stale-certificate-after-request-update",
        "stale_evidence",
        req_updated_source,
        c_rebound_req_only,
        expected_kind="provenance_or_attribution_failure",
        expected_first_check="request-binding",
    )
    req_updated_bytes = (json.dumps(req_updated_source, indent=2) + "\n").encode("utf-8")
    c_rebound_req_only["requestSha256"] = sha256_bytes(req_updated_bytes)
    record_control(
        "stale-certificate-rebound-without-recheck-after-source-change",
        "stale_evidence",
        req_updated_source,
        c_rebound_req_only,
        expected_kind="provenance_or_attribution_failure",
        expected_first_check="source-binding",
    )

    # 10. Adversarial provenance forgery: lie about executedCyclesRsSha256 while claiming cnfByteForByteIdentical=true
    c_forged_exec_sha = copy.deepcopy(cert_zero)
    c_forged_exec_sha.pop("mathCore", None)
    c_forged_exec_sha["mathCorePath"] = "shared-math-core.json"
    c_forged_exec_sha["sourceProvenance"]["executedCyclesRsSha256"] = "f" * 64
    record_control(
        "forged-executed-cycles-sha256-despite-valid-cnf",
        "provenance_vs_semantic",
        REQ_ZERO,
        c_forged_exec_sha,
        expected_kind="provenance_or_attribution_failure",
        expected_first_check="source-binding",
    )

    # 11. Drop individual cycle lower-bound guard (`sle(first, cycles)`) from `conditions` (required by `Blaster::bounds`)
    mc_drop_clow = copy.deepcopy(shared_mc)
    mc_drop_clow["circuit"]["conditions"] = mc_drop_clow["circuit"]["conditions"][1:]
    c_drop_clow = copy.deepcopy(cert_zero)
    c_drop_clow["mathCore"] = mc_drop_clow
    c_drop_clow["mathCoreSha256"] = sha256_bytes(canonical_json_bytes(mc_drop_clow))
    sync_instrumentation_to_circuit(c_drop_clow)
    record_control(
        "drop-individual-cycle-lower-bound-condition",
        "semantic_control",
        REQ_ZERO,
        c_drop_clow,
        allow_unpinned_source=True,
        expected_kind="semantic_failure",
        expected_first_check="part-domain-bounds",
    )

    # 12. Reviewer scenario (q117-binding): delete the extra `-1` exclusion condition from `fault-exclude-minus-one`
    # while leaving its gates/CNF intact, forging `executedCyclesRsSha256` + instrumentation digests to match:
    # Rejected at `source-binding` against the caller-owned `baselineCapture.completeCircuitSha256` in the request!
    c_deleted_cond = copy.deepcopy(fault_excl_m1_cert)
    c_deleted_cond["sourceProvenance"]["executedCyclesRsSha256"] = cert_zero["sourceProvenance"]["executedCyclesRsSha256"]
    c_deleted_cond["mathCore"]["circuit"]["conditions"] = c_deleted_cond["mathCore"]["circuit"]["conditions"][:-1]
    forged_cnf = c_deleted_cond["mathCore"]["circuit"]["emittedCnfSha256"]
    forged_circ = sha256_bytes(canonical_json_bytes(c_deleted_cond["mathCore"]["circuit"]))
    c_deleted_cond["sourceProvenance"]["instrumentation"].update(
        {
            "ordinaryBlasterMatchesRecorded": True,
            "unmodifiedCnfSha256": forged_cnf,
            "instrumentedCnfSha256": forged_cnf,
            "cnfByteForByteIdentical": True,
            "unmodifiedCompleteCircuitSha256": forged_circ,
            "instrumentedCompleteCircuitSha256": forged_circ,
            "completeCircuitByteForByteIdentical": True,
        }
    )
    c_deleted_cond["mathCoreSha256"] = sha256_bytes(canonical_json_bytes(c_deleted_cond["mathCore"]))
    record_control(
        "delete-mutant-condition-with-forged-issuer-digests",
        "provenance_vs_semantic",
        REQ_ZERO,
        c_deleted_cond,
        allow_unpinned_source=False,
        expected_kind="provenance_or_attribution_failure",
        expected_first_check="source-binding",
    )

    # 13. Reviewer scenario (q117-width): widen `inputs.cycles` beyond the 62-bit width derived from `first`/`last`:
    mc_wide_c = copy.deepcopy(shared_mc)
    extra_c_var = int(mc_wide_c["circuit"]["maxVar"]) + 1
    mc_wide_c["circuit"]["maxVar"] = extra_c_var
    mc_wide_c["circuit"]["inputs"]["cycles"].append(extra_c_var)
    mc_wide_c["circuit"]["partsBits64"]["cycles"] = (
        mc_wide_c["circuit"]["inputs"]["cycles"] + [extra_c_var] * (64 - len(mc_wide_c["circuit"]["inputs"]["cycles"]))
    )
    c_wide_c = copy.deepcopy(cert_zero)
    c_wide_c["mathCore"] = mc_wide_c
    c_wide_c["mathCoreSha256"] = sha256_bytes(canonical_json_bytes(mc_wide_c))
    record_control(
        "wrong-free-input-cycle-bit-width",
        "malformed_evidence",
        REQ_ZERO,
        c_wide_c,
        allow_unpinned_source=True,
        expected_kind="malformed_evidence",
        expected_first_check="input-bit-widths",
    )

    # 14. Escape guard for esc-d59acd157d4a428c901da7865e878ed6 (same-width effectiveShape.size=4 contradiction, rehashed):
    c_size4 = copy.deepcopy(cert_max)
    c_size4["mathCore"]["effectiveShape"]["size"] = 4
    c_size4["mathCoreSha256"] = sha256_bytes(canonical_json_bytes(c_size4["mathCore"]))
    record_control(
        "effective-shape-same-width-size-4-contradiction",
        "branch_attribution",
        REQ_MAX,
        c_size4,
        allow_unpinned_source=False,
        expected_kind="provenance_or_attribution_failure",
        expected_first_check="branch-trace",
    )

    # 15. Escape guard for esc-d59acd157d4a428c901da7865e878ed6 (missing effectiveShape.least domain field, rehashed):
    c_no_least = copy.deepcopy(cert_max)
    del c_no_least["mathCore"]["effectiveShape"]["least"]
    c_no_least["mathCoreSha256"] = sha256_bytes(canonical_json_bytes(c_no_least["mathCore"]))
    record_control(
        "effective-shape-missing-domain-least",
        "malformed_evidence",
        REQ_MAX,
        c_no_least,
        allow_unpinned_source=False,
        expected_kind="malformed_evidence",
        expected_first_check="effective-shape-schema",
    )

    # 16. Escape guard for esc-4d4fef2c0ec7413a80ded0f65d343159 (forged workspaceGitObjects["lib/src"] = 40 zeroes):
    c_bad_git_obj = copy.deepcopy(cert_max)
    c_bad_git_obj.pop("mathCore", None)
    c_bad_git_obj["mathCorePath"] = "shared-math-core.json"
    c_bad_git_obj["sourceProvenance"]["workspaceGitObjects"]["lib/src"] = "0" * 40
    record_control(
        "forged-workspace-git-object-lib-src",
        "provenance_vs_semantic",
        REQ_MAX,
        c_bad_git_obj,
        allow_unpinned_source=False,
        expected_kind="provenance_or_attribution_failure",
        expected_first_check="source-binding",
    )

    # 17. Escape guard for esc-4d4fef2c0ec7413a80ded0f65d343159 (forged sourceProvenance.trialRevision = 40 zeroes):
    c_bad_trial_rev = copy.deepcopy(cert_max)
    c_bad_trial_rev.pop("mathCore", None)
    c_bad_trial_rev["mathCorePath"] = "shared-math-core.json"
    c_bad_trial_rev["sourceProvenance"]["trialRevision"] = "0" * 40
    record_control(
        "forged-source-provenance-trial-revision",
        "provenance_vs_semantic",
        REQ_MAX,
        c_bad_trial_rev,
        allow_unpinned_source=False,
        expected_kind="provenance_or_attribution_failure",
        expected_first_check="source-binding",
    )

    # 18. Escape guard for esc-4d4fef2c0ec7413a80ded0f65d343159 (inverted hasRoomForWithTranscript observation):
    c_bad_tmode = copy.deepcopy(cert_max)
    c_bad_tmode.pop("mathCore", None)
    c_bad_tmode["mathCorePath"] = "shared-math-core.json"
    c_bad_tmode["sourceProvenance"]["instrumentation"]["transcriptModeDisablesSelection"][
        "hasRoomForWithTranscript"
    ] = True
    record_control(
        "inverted-transcript-selection-observation",
        "provenance_vs_semantic",
        REQ_MAX,
        c_bad_tmode,
        allow_unpinned_source=False,
        expected_kind="provenance_or_attribution_failure",
        expected_first_check="source-binding",
    )

    # 19. Escape guard for esc-4d4fef2c0ec7413a80ded0f65d343159 (conflicting unmodifiedCnfSha256 metadata):
    c_bad_unmod_cnf = copy.deepcopy(cert_max)
    c_bad_unmod_cnf.pop("mathCore", None)
    c_bad_unmod_cnf["mathCorePath"] = "shared-math-core.json"
    c_bad_unmod_cnf["sourceProvenance"]["instrumentation"]["unmodifiedCnfSha256"] = "0" * 64
    record_control(
        "conflicting-unmodified-cnf-digest-metadata",
        "provenance_vs_semantic",
        REQ_MAX,
        c_bad_unmod_cnf,
        allow_unpinned_source=False,
        expected_kind="provenance_or_attribution_failure",
        expected_first_check="source-binding",
    )

    return controls


def generate_all() -> dict[str, Any]:
    pool = producer.DisposableProducerPool()
    ws_info = producer.inspect_workspace_sources()

    req_zero_obj = json.loads(REQ_ZERO.read_text(encoding="utf-8"))
    req_max_obj = json.loads(REQ_MAX.read_text(encoding="utf-8"))

    # Step 1: Unmodified 0-byte-edited `cycles.rs` baseline check on both requests
    unmod_zero, unmod_zero_exec = pool.run_exporter("unmodified-baseline", req_zero_obj)
    unmod_max, unmod_max_exec = pool.run_exporter("unmodified-baseline", req_max_obj)
    cnf_zero_sha = unmod_zero["circuit"]["emittedCnfSha256"]
    cnf_max_sha = unmod_max["circuit"]["emittedCnfSha256"]
    circ_zero_sha = sha256_bytes(canonical_json_bytes(unmod_zero["circuit"]))
    circ_max_sha = sha256_bytes(canonical_json_bytes(unmod_max["circuit"]))
    if cnf_zero_sha != cnf_max_sha or circ_zero_sha != circ_max_sha:
        raise RuntimeError("expected offset=0 and offset=i64::MAX unmodified circuits/CNFs to be identical after fallback")

    # Step 2: Emit valid narrow certificates from instrumented disposable build
    cert_zero, mc_zero, prod_zero_exec = producer.build_certificate(
        REQ_ZERO,
        pool=pool,
        variant="production-instrumented",
        unmodified_cnf_sha256=cnf_zero_sha,
        unmodified_complete_circuit_sha256=circ_zero_sha,
    )
    cert_max, mc_max, prod_max_exec = producer.build_certificate(
        REQ_MAX,
        pool=pool,
        variant="production-instrumented",
        unmodified_cnf_sha256=cnf_max_sha,
        unmodified_complete_circuit_sha256=circ_max_sha,
    )
    if cert_zero["mathCoreSha256"] != cert_max["mathCoreSha256"]:
        raise RuntimeError("expected identical mathCoreSha256 across direct and zero-origin-fallback paths")

    cert_max_reused, _, _ = producer.build_certificate(
        REQ_MAX,
        pool=pool,
        variant="production-instrumented",
        unmodified_cnf_sha256=cnf_max_sha,
        unmodified_complete_circuit_sha256=circ_max_sha,
        shared_math_core_relpath="shared-math-core.json",
    )

    CERT_DIR.mkdir(parents=True, exist_ok=True)
    shared_mc_path = CERT_DIR / "shared-math-core.json"
    cert_zero_path = CERT_DIR / "offset-zero.cert.json"
    cert_max_path = CERT_DIR / "offset-i64-max.cert.json"
    cert_max_reused_path = CERT_DIR / "offset-i64-max-reused-math.cert.json"

    write_compact_math_core(shared_mc_path, mc_zero)
    write_compact_math_core(cert_zero_path, cert_zero)
    write_compact_math_core(cert_max_path, cert_max)
    cert_max_reused_path.write_text(json.dumps(cert_max_reused, indent=2) + "\n", encoding="utf-8")

    # Step 3: Measure independent consumer across 3 fresh processes for each positive certificate
    cons_zero = measure_fresh_consumer_processes(REQ_ZERO, cert_zero_path, repeats=3)
    cons_max = measure_fresh_consumer_processes(REQ_MAX, cert_max_path, repeats=3)
    cons_reused = measure_fresh_consumer_processes(REQ_MAX, cert_max_reused_path, repeats=3)
    for label, cm in [("offset-zero", cons_zero), ("offset-i64-max", cons_max), ("reused-math", cons_reused)]:
        if cm["verdict"]["status"] != "accepted" or cm["exitCode"] != 0:
            raise RuntimeError(f"positive certificate {label} rejected: {cm}")

    # Step 4: Emit disposable mutant certificates (outside the repository, never committed to lib/)
    fault_no_guard_cert, _, fault_no_guard_exec = producer.build_certificate(
        REQ_MAX,
        pool=pool,
        variant="fault-no-origin-guard",
    )
    fault_excl_m1_cert, _, fault_excl_m1_exec = producer.build_certificate(
        REQ_ZERO,
        pool=pool,
        variant="fault-exclude-minus-one",
    )
    fault_no_fits_cert, _, fault_no_fits_exec = producer.build_certificate(
        REQ_ZERO,
        pool=pool,
        variant="fault-missing-sum-fits",
    )

    # Also save compact faulty-producer certificates in scratch & keep key negative control fixtures in `certificates/controls/`
    # so `--check` can run every single negative control offline without invoking Cargo!
    ctrl_fixtures_dir = CERT_DIR / "controls"
    ctrl_fixtures_dir.mkdir(parents=True, exist_ok=True)
    write_compact_math_core(ctrl_fixtures_dir / "fault-no-origin-guard.cert.json", fault_no_guard_cert)
    write_compact_math_core(ctrl_fixtures_dir / "fault-exclude-minus-one.cert.json", fault_excl_m1_cert)
    write_compact_math_core(ctrl_fixtures_dir / "fault-missing-sum-fits.cert.json", fault_no_fits_cert)

    controls = run_negative_controls(
        cert_zero,
        cert_max,
        mc_zero,
        fault_no_guard_cert,
        fault_excl_m1_cert,
        fault_no_fits_cert,
        pool.tmp_dir / "controls",
    )

    prev_cold_builds: dict[str, Any] = {}
    if SUMMARY_JSON.is_file():
        try:
            old_summary = json.loads(SUMMARY_JSON.read_text(encoding="utf-8"))
            old_costs = old_summary.get("costs", {})
            prev_cold_builds = old_costs.get("initialColdProducerBuilds") or old_costs.get("producerBuilds") or {}
        except Exception:
            prev_cold_builds = {}
    cold_builds = pool.build_metrics if pool.build_metrics else prev_cold_builds
    rustc_ver = subprocess.check_output(["rustc", "--version"], text=True).strip()
    cargo_ver = subprocess.check_output(["cargo", "--version"], text=True).strip()

    trial_rev = "3452baff566016cbe55e4701094d2ba9606e7d02"
    trial_git_objects: dict[str, str] = {}
    for rel in producer.TRACKED_GIT_OBJECTS:
        trial_git_objects[rel] = subprocess.check_output(
            ["git", "rev-parse", f"{trial_rev}:{rel}"],
            cwd=producer.REPO_ROOT,
            text=True,
        ).strip()
    req_zero_git_pins = {
        rel: spec["gitObject"]
        for rel, spec in req_zero_obj["sourceBinding"].items()
        if isinstance(spec, dict) and "gitObject" in spec
    }
    req_max_git_pins = {
        rel: spec["gitObject"]
        for rel, spec in req_max_obj["sourceBinding"].items()
        if isinstance(spec, dict) and "gitObject" in spec
    }
    git_objects_match = (
        ws_info["gitObjects"] == trial_git_objects
        and req_zero_git_pins == trial_git_objects
        and req_max_git_pins == trial_git_objects
    )

    summary = {
        "schema": "q117-trial-certificate-summary/v1",
        "trial": "Q117 · lean/trial-certificate · Edition 1",
        "pair": {"team": "lc-4", "round": "lc-4-q117", "worker": "L-C-4", "reviewer": "lc-r-4"},
        "revisions": {
            "trialRevision": trial_rev,
            "workspaceBaseRevision": ws_info["workspaceBaseRevision"],
            "trackedGitObjectsMatchTrialRevision": git_objects_match,
            "trialRevisionGitObjects": trial_git_objects,
            "trackedGitObjects": ws_info["gitObjects"],
            "trackedSourceSha256": ws_info["sourceSha256"],
        },
        "environment": {
            "python": sys.version.split()[0],
            "rustc": rustc_ver,
            "cargo": cargo_ver,
            "solverSignature": cert_zero["sourceProvenance"]["solverSignature"],
            "platform": platform.platform(),
            "cargoProfile": "test-fast (opt-level=1, cadical opt-level=3)",
        },
        "unmodifiedBaselineEquivalence": {
            "offsetZeroCompleteCircuitSha256": circ_zero_sha,
            "offsetI64MaxCompleteCircuitSha256": circ_max_sha,
            "offsetZeroCnfSha256": cnf_zero_sha,
            "offsetI64MaxCnfSha256": cnf_max_sha,
            "bothPathsYieldIdenticalCircuitAndCnf": (cnf_zero_sha == cnf_max_sha and circ_zero_sha == circ_max_sha),
            "ordinaryBlasterMatchesRecorded": (
                unmod_zero["ordinaryBlasterMatchesRecorded"] and unmod_max["ordinaryBlasterMatchesRecorded"]
            ),
            "instrumentedBuildMatchesUnmodifiedCircuitAndCnfByteForByte": (
                cert_zero["sourceProvenance"]["instrumentation"]["cnfByteForByteIdentical"]
                and cert_max["sourceProvenance"]["instrumentation"]["cnfByteForByteIdentical"]
                and cert_zero["sourceProvenance"]["instrumentation"]["completeCircuitByteForByteIdentical"]
                and cert_max["sourceProvenance"]["instrumentation"]["completeCircuitByteForByteIdentical"]
            ),
            "hasRoomForSize3WithoutTranscript": unmod_zero["hasRoomForWithoutTranscript"],
            "hasRoomForSize3WithTranscript": unmod_zero["hasRoomForWithTranscript"],
        },
        "evidenceSizesBytes": {
            "requestOffsetZeroBytes": REQ_ZERO.stat().st_size,
            "requestOffsetI64MaxBytes": REQ_MAX.stat().st_size,
            "sharedMathCoreBytes": shared_mc_path.stat().st_size,
            "certificateOffsetZeroStandaloneBytes": cert_zero_path.stat().st_size,
            "certificateOffsetI64MaxStandaloneBytes": cert_max_path.stat().st_size,
            "certificateOffsetI64MaxReusedEnvelopeBytes": cert_max_reused_path.stat().st_size,
        },
        "costs": {
            "initialColdProducerBuilds": cold_builds,
            "currentRunRebuiltVariants": list(pool.build_metrics.keys()),
            "producerExecutions": {
                "unmodifiedOffsetZero": unmod_zero_exec,
                "unmodifiedOffsetI64Max": unmod_max_exec,
                "instrumentedOffsetZero": prod_zero_exec,
                "instrumentedOffsetI64Max": prod_max_exec,
                "faultNoOriginGuard": fault_no_guard_exec,
                "faultExcludeMinusOne": fault_excl_m1_exec,
                "faultMissingSumFits": fault_no_fits_exec,
            },
            "independentConsumer3xFreshProcess": {
                "offsetZeroStandalone": {k: v for k, v in cons_zero.items() if k != "verdict"},
                "offsetI64MaxStandalone": {k: v for k, v in cons_max.items() if k != "verdict"},
                "offsetI64MaxReusedMath": {k: v for k, v in cons_reused.items() if k != "verdict"},
            },
        },
        "positiveVerdicts": {
            "offsetZero": cons_zero["verdict"],
            "offsetI64Max": cons_max["verdict"],
            "offsetI64MaxReusedMath": cons_reused["verdict"],
        },
        "distinguishingAndFaultControls": controls,
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    SUMMARY_JSON.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def check_saved() -> None:
    """Fast zero-Cargo replay of all committed positive certificates and negative controls."""
    saved = json.loads(SUMMARY_JSON.read_text(encoding="utf-8"))
    cert_zero = json.loads((CERT_DIR / "offset-zero.cert.json").read_text(encoding="utf-8"))
    cert_max = json.loads((CERT_DIR / "offset-i64-max.cert.json").read_text(encoding="utf-8"))
    shared_mc = json.loads((CERT_DIR / "shared-math-core.json").read_text(encoding="utf-8"))
    ctrl_dir = CERT_DIR / "controls"
    fault_no_guard = json.loads((ctrl_dir / "fault-no-origin-guard.cert.json").read_text(encoding="utf-8"))
    fault_excl_m1 = json.loads((ctrl_dir / "fault-exclude-minus-one.cert.json").read_text(encoding="utf-8"))
    fault_no_fits = json.loads((ctrl_dir / "fault-missing-sum-fits.cert.json").read_text(encoding="utf-8"))

    v_zero = consumer.verify(REQ_ZERO, CERT_DIR / "offset-zero.cert.json")
    v_max = consumer.verify(REQ_MAX, CERT_DIR / "offset-i64-max.cert.json")
    v_reused = consumer.verify(REQ_MAX, CERT_DIR / "offset-i64-max-reused-math.cert.json")
    assert v_zero["status"] == "accepted" and v_zero["verifiedBranch"] == "direct", v_zero
    assert v_max["status"] == "accepted" and v_max["verifiedBranch"] == "zero_origin_fallback", v_max
    assert v_reused["status"] == "accepted" and v_reused["mathCoreSharedViaPath"] is True, v_reused

    scratch_base = producer.default_scratch_root() / "recheck-tmp"
    scratch_base.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch_base) as tmp:
        controls = run_negative_controls(
            cert_zero,
            cert_max,
            shared_mc,
            fault_no_guard,
            fault_excl_m1,
            fault_no_fits,
            Path(tmp),
        )
    saved_map = {c["id"]: (c["rejectionKind"], c["firstFailedCheck"]) for c in saved["distinguishingAndFaultControls"]}
    got_map = {c["id"]: (c["rejectionKind"], c["firstFailedCheck"]) for c in controls}
    if saved_map != got_map:
        raise AssertionError(f"saved control table differs from fresh consumer check:\nsaved={saved_map}\ngot={got_map}")
    print(
        f"CHECK PASSED · 3/3 positive certificates accepted (2^64 coverage + 72-bit no-wrap) "
        f"· {len(controls)}/{len(controls)} negative controls rejected at expected firstFailedCheck"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run or verify Q117 independent cycle-certificate trial.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--generate", action="store_true", help="Run disposable Rust builds, emit certs, write summary.")
    group.add_argument("--check", action="store_true", help="Fast zero-Cargo consumer verification of saved artifacts.")
    args = parser.parse_args(argv)

    if args.generate:
        summary = generate_all()
        print(
            f"GENERATED Q117 · positive=3 accepted · controls={len(summary['distinguishingAndFaultControls'])} rejected "
            f"· sharedMathCore={summary['evidenceSizesBytes']['sharedMathCoreBytes']} B "
            f"· reusedEnvelope={summary['evidenceSizesBytes']['certificateOffsetI64MaxReusedEnvelopeBytes']} B"
        )
    else:
        check_saved()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
