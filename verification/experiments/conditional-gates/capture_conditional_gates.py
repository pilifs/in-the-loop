#!/usr/bin/env python3
"""Disposable Rust capture producer and read-only replay check for conditional gate graphs (Q202).

Stages an isolated per-invocation copy of `lib/` under `${TMPDIR}/conditional-gates-q202/stage-*` or
`~/.cache/in-the-loop/conditional-gates-q202/stage-*` (always off `/tmp`, outside the checkout, and
never deleting preexisting scratch directories), verifies every staged `lib/` file byte-for-byte
against the pinned commit's `git ls-tree` before applying the read-only exporter harness, never
modifies repository files under `lib/` or prior experiment folders, and exports two genuinely
different non-cycle conditional circuits emitted by the actual Rust `Blaster` Boolean route
(`words == false`, `deferred.is_none()`):

  1. `cond-update-32` (`captures/cond-update-32.json` + `captures/cond-update-32.dimacs`):
     32-bit conditional arithmetic update (`if (en && !freeze) then x.wrapping_add(delta) else x`)
     with 66 input bits (`en : 1`, `x : 32`, `freeze : 1`, `delta : 32`) at noncontiguous solver
     variable IDs (`[2, 3..34, 35, 37..68]`, separated by gate `36 = and(2, -35)`), 32 live `Ite`
     gates reaching all 32 observable outputs, caller-selected signed guard vector
     `[en, -freeze, x[31]]`, and `Blaster` folding telemetry.

  2. `neg-guard-select-16` (`captures/neg-guard-select-16.json` + `captures/neg-guard-select-16.dimacs`):
     16-bit conditional selection with a negated guard (`neg_guard = -and(sel, -inhibit)`) and
     shared subexpressions (`shared = (a ^ b) & mask` feeding both `a ^ shared` and
     `shared | ~mask`), with 50 input bits (`a : 16`, `sel : 1`, `inhibit : 1`, `b : 16`,
     `mask : 16`) at three noncontiguous variable ranges (`2..19`, `21..36`, `53..68` interleaved
     with gates `20` and `37..52`), signed negative operands to `And`, `Xor`/`Or`, and `Ite`,
     16 live `Ite` gates reaching all 16 observable outputs, and caller-selected signed guard
     vector `[neg_guard, -b[15]]`.

Modes:
  - Default (`python3 capture_conditional_gates.py`): writes captures into `--output-dir`
    (default `verification/experiments/conditional-gates/captures`, or an external directory).
  - Read-only replay (`python3 capture_conditional_gates.py --replay-check`): exports into a
    per-invocation scratch directory outside the checkout, writes nothing inside the checkout,
    and verifies exact circuit JSON, raw `.dimacs` byte identity (`.read_bytes()`), and raw `.icnf`
    transcript digest parity against `--compare-dir` (default landed `captures/`).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
import threading
import time
import tomllib
from typing import Any

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
LIB_DIR = REPO_ROOT / "lib"
DEFAULT_CAPTURES_DIR = HERE / "captures"

CASE_IDS = ("cond-update-32", "neg-guard-select-16")
STAGED_SUBTREES = ("src", "models", "solvers")
STAGED_TOP_FILES = ("Cargo.toml", "Cargo.lock")
TRACKED_GIT_OBJECTS = (
    "lib",
    "lib/Cargo.toml",
    "lib/Cargo.lock",
    "lib/src",
    "lib/models",
    "lib/solvers",
)
TRACKED_KEY_SOURCE_FILES = (
    "lib/Cargo.toml",
    "lib/Cargo.lock",
    "lib/src/bmc/mod.rs",
    "lib/src/bmc/bits.rs",
    "lib/src/bmc/sums.rs",
    "lib/src/bmc/sat.rs",
    "lib/src/bmc/transcript.rs",
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def git_blob_sha1_bytes(raw: bytes) -> str:
    return hashlib.sha1(f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()


def git_blob_sha1(path: Path) -> str:
    st = os.lstat(path)
    if not stat.S_ISREG(st.st_mode):
        raise RuntimeError(f"expected regular file: {path}")
    return git_blob_sha1_bytes(path.read_bytes())


def canonical_json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def scratch_root(explicit: Path | None = None) -> Path:
    if explicit is not None:
        out = explicit.resolve()
    else:
        env_tmp = os.environ.get("TMPDIR", "").strip()
        if env_tmp:
            p = Path(env_tmp).resolve()
            if not p.is_relative_to(Path("/tmp")) and not p.is_relative_to(REPO_ROOT):
                out = p if p.name == "conditional-gates-q202" else (p / "conditional-gates-q202")
            else:
                out = Path.home() / ".cache/in-the-loop/conditional-gates-q202"
        else:
            out = Path.home() / ".cache/in-the-loop/conditional-gates-q202"
    if out.is_relative_to(Path("/tmp")) or out.is_relative_to(REPO_ROOT):
        raise ValueError(f"scratch root {out} must stay off /tmp and outside {REPO_ROOT}")
    out.mkdir(parents=True, exist_ok=True)
    return out


def collect_lib_tree_manifest(lib_root: Path) -> tuple[list[dict[str, Any]], str, int]:
    """Enumerate every regular file in the staged `lib/` subset and compute a deterministic manifest digest."""
    rows: list[dict[str, Any]] = []
    total_bytes = 0
    rel_paths: list[Path] = [Path(fn) for fn in STAGED_TOP_FILES]
    for sub in STAGED_SUBTREES:
        base = lib_root / sub
        if not base.is_dir():
            raise RuntimeError(f"missing expected library subtree: {base}")
        for root_d, dirs, files in os.walk(base):
            dirs[:] = sorted(d for d in dirs if d != "__pycache__")
            for fn in sorted(files):
                if fn.endswith(".pyc"):
                    continue
                p = Path(root_d) / fn
                rel_paths.append(p.relative_to(lib_root))
    rel_paths.sort(key=lambda p: p.as_posix())
    for rel in rel_paths:
        full = lib_root / rel
        st = os.lstat(full)
        if not stat.S_ISREG(st.st_mode):
            raise RuntimeError(f"non-regular file in library tree: {full}")
        raw = full.read_bytes()
        total_bytes += len(raw)
        rows.append({
            "path": f"lib/{rel.as_posix()}",
            "bytes": len(raw),
            "sha256": sha256_bytes(raw),
            "gitBlobSha1": git_blob_sha1_bytes(raw),
        })
    manifest_sha = sha256_bytes(canonical_json_bytes(rows))
    return rows, manifest_sha, total_bytes


def verify_lib_against_git_commit(pinned_commit: str, lib_rows: list[dict[str, Any]]) -> dict[str, str]:
    """Verify every file in the staged `lib/` subset matches `git ls-tree -r <pinned_commit>`."""
    ls_out = subprocess.check_output(
        ["git", "-C", str(REPO_ROOT), "ls-tree", "-r", pinned_commit, "--",
         *(f"lib/{fn}" for fn in STAGED_TOP_FILES),
         *(f"lib/{sub}" for sub in STAGED_SUBTREES)],
        text=True,
    )
    expected_blobs: dict[str, str] = {}
    for line in ls_out.splitlines():
        if not line.strip():
            continue
        meta, path_str = line.split("\t", 1)
        _mode, obj_type, oid = meta.split(" ")
        if obj_type == "blob":
            expected_blobs[path_str] = oid
    observed_blobs = {row["path"]: row["gitBlobSha1"] for row in lib_rows}
    if observed_blobs != expected_blobs:
        missing = sorted(set(expected_blobs) - set(observed_blobs))
        extra = sorted(set(observed_blobs) - set(expected_blobs))
        changed = sorted(
            k for k in (set(expected_blobs) & set(observed_blobs))
            if expected_blobs[k] != observed_blobs[k]
        )
        raise RuntimeError(
            f"staged lib/ differs from {pinned_commit}: missing={missing[:5]} extra={extra[:5]} changed={changed[:5]}"
        )
    git_objects: dict[str, str] = {}
    for rel in TRACKED_GIT_OBJECTS:
        git_objects[rel] = subprocess.check_output(
            ["git", "-C", str(REPO_ROOT), "rev-parse", f"{pinned_commit}:{rel}"],
            text=True,
        ).strip()
    return git_objects


def run_measured(argv: list[str], *, cwd: Path, env: dict[str, str], timeout: int = 300) -> dict[str, Any]:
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
    rc = (
        os.WEXITSTATUS(status)
        if os.WIFEXITED(status)
        else (-os.WTERMSIG(status) if os.WIFSIGNALED(status) else 1)
    )
    if rc != 0:
        raise RuntimeError(
            f"command {argv!r} exited with {rc}:\nSTDOUT:\n{''.join(out_chunks)}\nSTDERR:\n{''.join(err_chunks)}"
        )
    return {
        "exit": rc,
        "wallSeconds": round(wall, 4),
        "peakKiB": int(rusage.ru_maxrss),
        "stdout": "".join(out_chunks),
        "stderr": "".join(err_chunks),
    }


COND_PROBE_RS = r'''//! Disposable read-only conditional-gate exporter inside `bmc::bits` (Q202).
use std::path::Path;
use serde_json::{json, Value};

use super::{Bits, Blaster, Def, Lit, FALSE, TRUE};
use crate::bmc::transcript::Transcript;
use crate::digest::sha256_hex;

pub const EXPORTER_BUNDLE_SHA256: &str = "__EXPORTER_BUNDLE_SHA256__";
pub const COMPILED_BITS_RS_BYTES: &[u8] = include_bytes!("../bits.rs");

struct BuiltCase {
    input_groups: Vec<(&'static str, Bits)>,
    ordered_inputs: Vec<Lit>,
    outputs: Bits,
    guards: Vec<Lit>,
    folding: Value,
}

fn build_cond_update_32(b: &mut Blaster) -> BuiltCase {
    // Noncontiguous input allocation: `active` gate (var 36) is built before `delta` (vars 37..68)
    let en = b.var();
    let x = b.fresh(32);
    let freeze = b.var();
    let active = b.and(en, b.not(freeze));
    let delta = b.fresh(32);

    let sum32 = b.add(&x, &delta);

    // Measure folding invariants directly on `b` (must allocate 0 variables and 0 clauses)
    let vars_before_folds = b.variables();
    let clauses_before_folds = b.clauses;
    let fold_true = b.ite_bits(TRUE, &sum32, &x);
    let fold_false = b.ite_bits(FALSE, &sum32, &x);
    let fold_equal = b.ite_bits(active, &x, &x);
    let fold_id = b.ite(active, TRUE, FALSE);
    let fold_neg = b.ite(active, FALSE, TRUE);
    let sum32_again = b.add(&x, &delta);
    assert_eq!(fold_true, sum32);
    assert_eq!(fold_false, x);
    assert_eq!(fold_equal, x);
    assert_eq!(fold_id, active);
    assert_eq!(fold_neg, -active);
    assert_eq!(sum32_again, sum32);
    let vars_after_folds = b.variables();
    let clauses_after_folds = b.clauses;
    assert_eq!(vars_before_folds, vars_after_folds);
    assert_eq!(clauses_before_folds, clauses_after_folds);

    let out32 = b.ite_bits(active, &sum32, &x);
    let vars_before_repeat_ite = b.variables();
    let clauses_before_repeat_ite = b.clauses;
    let out32_again = b.ite_bits(active, &sum32, &x);
    assert_eq!(out32_again, out32);
    assert_eq!(b.variables(), vars_before_repeat_ite);
    assert_eq!(b.clauses, clauses_before_repeat_ite);

    let guards = vec![en, b.not(freeze), b.negative(&x)];

    let mut ordered_inputs = Vec::with_capacity(66);
    ordered_inputs.extend_from_slice(&x);
    ordered_inputs.extend_from_slice(&delta);
    ordered_inputs.push(en);
    ordered_inputs.push(freeze);

    let folding = json!({
        "constantTrueSelectorFoldedToThen": fold_true == sum32,
        "constantFalseSelectorFoldedToElse": fold_false == x,
        "equalBranchesFoldedToArm": fold_equal == x,
        "booleanIdentityIteFolded": fold_id == active,
        "booleanNegationIteFolded": fold_neg == -active,
        "repeatedAdderHashConsed": sum32_again == sum32,
        "repeatedIteBitsHashConsed": out32_again == out32,
        "extraVariablesFromFolds": 0,
        "extraClausesFromFolds": 0,
    });

    BuiltCase {
        input_groups: vec![
            ("x", x),
            ("delta", delta),
            ("en", vec![en]),
            ("freeze", vec![freeze]),
        ],
        ordered_inputs,
        outputs: out32,
        guards,
        folding,
    }
}

fn build_neg_guard_select_16(b: &mut Blaster) -> BuiltCase {
    // Three noncontiguous input ranges separated by gate 20 (`raw_guard`) and gates 37..52 (`diff_ab`)
    let a = b.fresh(16);
    let sel = b.var();
    let inhibit = b.var();
    let raw_guard = b.and(sel, b.not(inhibit));
    let neg_guard = b.not(raw_guard);
    assert!(neg_guard < 0, "expected negative guard literal");

    let b_in = b.fresh(16);
    let diff_ab = b.xor_bits(&a, &b_in);
    let mask = b.fresh(16);

    let shared = b.and_bits(&diff_ab, &mask);

    // Verify repeated subexpression hash-consing + folding invariants
    let vars_before_folds = b.variables();
    let clauses_before_folds = b.clauses;
    let diff_again = b.xor_bits(&a, &b_in);
    let shared_again = b.and_bits(&diff_again, &mask);
    let eq_branch_fold = b.ite_bits(neg_guard, &shared, &shared);
    let const_sel_fold = b.ite_bits(FALSE, &a, &shared);
    assert_eq!(diff_again, diff_ab);
    assert_eq!(shared_again, shared);
    assert_eq!(eq_branch_fold, shared);
    assert_eq!(const_sel_fold, shared);
    assert_eq!(b.variables(), vars_before_folds);
    assert_eq!(b.clauses, clauses_before_folds);

    let arm_then = b.xor_bits(&a, &shared);
    let not_mask = b.not_bits(&mask);
    let arm_else = b.or_bits(&shared, &not_mask);
    assert!(arm_else.iter().all(|&l| l < 0), "expected negative OR literals via De Morgan");

    let out16 = b.ite_bits(neg_guard, &arm_then, &arm_else);
    let vars_before_repeat_ite = b.variables();
    let clauses_before_repeat_ite = b.clauses;
    let out16_again = b.ite_bits(neg_guard, &arm_then, &arm_else);
    assert_eq!(out16_again, out16);
    assert_eq!(b.variables(), vars_before_repeat_ite);
    assert_eq!(b.clauses, clauses_before_repeat_ite);

    let guards = vec![neg_guard, b.not(b.negative(&b_in))];

    let mut ordered_inputs = Vec::with_capacity(50);
    ordered_inputs.extend_from_slice(&a);
    ordered_inputs.extend_from_slice(&b_in);
    ordered_inputs.extend_from_slice(&mask);
    ordered_inputs.push(sel);
    ordered_inputs.push(inhibit);

    let folding = json!({
        "sharedXorSubexpressionHashConsed": diff_again == diff_ab,
        "sharedAndSubexpressionHashConsed": shared_again == shared,
        "equalBranchesWithNegatedGuardFolded": eq_branch_fold == shared,
        "constantFalseSelectorFolded": const_sel_fold == shared,
        "repeatedNegatedGuardIteHashConsed": out16_again == out16,
        "extraVariablesFromFolds": 0,
        "extraClausesFromFolds": 0,
    });

    BuiltCase {
        input_groups: vec![
            ("a", a),
            ("b", b_in),
            ("mask", mask),
            ("sel", vec![sel]),
            ("inhibit", vec![inhibit]),
        ],
        ordered_inputs,
        outputs: out16,
        guards,
        folding,
    }
}

fn serialize_defs(b: &Blaster) -> (Vec<Value>, usize, usize, usize, usize) {
    let max_var = b.variables() as usize;
    let mut gates_json = Vec::new();
    let mut n_in = 0usize;
    let mut n_and = 0usize;
    let mut n_xor = 0usize;
    let mut n_ite = 0usize;
    for v in 2..=max_var {
        match b.def(v) {
            Def::Input => n_in += 1,
            Def::And(x, y) => {
                n_and += 1;
                gates_json.push(json!([v, "and", x, y]));
            }
            Def::Xor(x, y) => {
                n_xor += 1;
                gates_json.push(json!([v, "xor", x, y]));
            }
            Def::Ite(c, x, y) => {
                n_ite += 1;
                gates_json.push(json!([v, "ite", c, x, y]));
            }
            _ => panic!("unexpected non-Boolean gate variant at var {v}"),
        }
    }
    (gates_json, n_in, n_and, n_xor, n_ite)
}

pub fn export_case(case_id: &str, icnf_path: &Path, raw_dimacs_out: &Path) -> Value {
    assert!(!icnf_path.exists() || std::fs::remove_file(icnf_path).is_ok());

    // 1. Unmodified baseline `Blaster::new()` (no transcript, Boolean eager mode)
    let mut b_plain = Blaster::new();
    assert!(!b_plain.takes_terms(), "expected Boolean route, not word-solver mode");
    let plain_built = match case_id {
        "cond-update-32" => build_cond_update_32(&mut b_plain),
        "neg-guard-select-16" => build_neg_guard_select_16(&mut b_plain),
        other => panic!("unknown case_id {other}"),
    };
    let (plain_gates, plain_in, plain_and, plain_xor, plain_ite) = serialize_defs(&b_plain);

    // 2. Transcript-recorded `Blaster::recorded(Some(t))` to capture raw emitted clause stream
    let t = Transcript::create(icnf_path, &[]).expect("create transcript");
    let mut b_rec = Blaster::recorded(Some(t));
    assert!(!b_rec.takes_terms(), "expected Boolean route, not word-solver mode");
    let rec_built = match case_id {
        "cond-update-32" => build_cond_update_32(&mut b_rec),
        "neg-guard-select-16" => build_neg_guard_select_16(&mut b_rec),
        other => panic!("unknown case_id {other}"),
    };
    b_rec
        .finish_transcript("export-complete")
        .expect("transcript present")
        .expect("flush transcript");

    let (rec_gates, rec_in, rec_and, rec_xor, rec_ite) = serialize_defs(&b_rec);
    assert_eq!(plain_gates, rec_gates, "plain vs recorded gate list differed");
    assert_eq!(plain_built.ordered_inputs, rec_built.ordered_inputs);
    assert_eq!(plain_built.outputs, rec_built.outputs);
    assert_eq!(plain_built.guards, rec_built.guards);
    assert_eq!(b_plain.variables(), b_rec.variables());
    assert_eq!(b_plain.clauses, b_rec.clauses);
    assert_eq!((plain_in, plain_and, plain_xor, plain_ite), (rec_in, rec_and, rec_xor, rec_ite));

    // Read raw .icnf bytes without lossy line normalization
    let raw_icnf_bytes = std::fs::read(icnf_path).expect("read raw icnf bytes");
    let raw_icnf_sha256 = sha256_hex(&raw_icnf_bytes);
    let raw_icnf = std::str::from_utf8(&raw_icnf_bytes).expect("utf-8 icnf");
    let expected_header = "p inccnf\n";
    let expected_footer = format!("c end: {} clauses, 0 calls; export-complete\n", b_plain.clauses);
    assert!(raw_icnf.starts_with(expected_header), "expected `p inccnf\\n` header");
    assert!(
        raw_icnf.ends_with(&expected_footer),
        "expected closing comment `{expected_footer:?}`, got tail `{:?}`",
        &raw_icnf[raw_icnf.len().saturating_sub(80)..]
    );
    let body_slice = &raw_icnf[expected_header.len()..raw_icnf.len() - expected_footer.len()];
    assert_eq!(
        expected_header.len() + body_slice.len() + expected_footer.len(),
        raw_icnf_bytes.len()
    );
    let clause_line_count = body_slice.bytes().filter(|&b| b == b'\n').count();
    assert_eq!(clause_line_count as u64, b_plain.clauses);
    for line in body_slice.split_terminator('\n') {
        assert!(!line.is_empty() && !line.starts_with('c') && !line.starts_with('p'));
        assert!(line.ends_with(" 0"), "expected DIMACS 0 terminator on `{line}`");
    }
    std::fs::write(raw_dimacs_out, body_slice.as_bytes()).expect("write raw dimacs body");
    let _ = std::fs::remove_file(icnf_path);

    let mut groups_obj = serde_json::Map::new();
    for (gname, glits) in &plain_built.input_groups {
        groups_obj.insert((*gname).to_string(), json!(glits));
    }

    json!({
        "caseId": case_id,
        "exporterBundleSha256": EXPORTER_BUNDLE_SHA256,
        "compiledBitsRsSha256": sha256_hex(COMPILED_BITS_RS_BYTES),
        "solverSignature": b_plain.solver_signature(),
        "takesTerms": b_plain.takes_terms(),
        "plainMatchesRecorded": true,
        "maxVar": b_plain.variables(),
        "trueLit": TRUE,
        "inputBitCount": plain_in,
        "outputBitWidth": plain_built.outputs.len(),
        "guardCount": plain_built.guards.len(),
        "gateCounts": {
            "and": plain_and,
            "xor": plain_xor,
            "ite": plain_ite,
            "totalGates": plain_and + plain_xor + plain_ite,
        },
        "inputGroups": groups_obj,
        "orderedInputVars": plain_built.ordered_inputs,
        "gates": plain_gates,
        "outputs": plain_built.outputs,
        "guards": plain_built.guards,
        "foldingTelemetry": plain_built.folding,
        "rawTranscriptByteCount": raw_icnf_bytes.len(),
        "rawTranscriptSha256": raw_icnf_sha256,
        "emittedClauseCount": clause_line_count,
        "emittedDimacsByteCount": body_slice.len(),
        "emittedDimacsSha256": sha256_hex(body_slice.as_bytes()),
    })
}
'''

EXPORT_BIN_RS = r'''use std::env;
use std::path::PathBuf;

fn main() {
    let args: Vec<String> = env::args().collect();
    assert_eq!(args.len(), 4, "usage: cond_gates_export <case-id> <tmp-icnf-path> <raw-dimacs-out>");
    let payload = jvmcontract::bmc::bits::cond_probe::export_case(
        &args[1],
        &PathBuf::from(&args[2]),
        &PathBuf::from(&args[3]),
    );
    println!("{}", serde_json::to_string_pretty(&payload).expect("serialize JSON"));
}
'''


def stage_and_export(
    *,
    output_dir: Path,
    sroot: Path,
    pinned_commit: str | None = None,
    keep_scratch: bool = False,
    rebuild_binary: bool = False,
) -> dict[str, Any]:
    """Stage `lib/` in a fresh per-invocation directory, verify tree identity, build/cache, and export."""
    head_rev = (
        pinned_commit
        or subprocess.check_output(["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"], text=True).strip()
    )
    checkout_rows, checkout_manifest_sha, checkout_total_bytes = collect_lib_tree_manifest(LIB_DIR)
    git_objects = verify_lib_against_git_commit(head_rev, checkout_rows)

    cargo_toml_data = tomllib.loads((LIB_DIR / "Cargo.toml").read_text(encoding="utf-8"))
    test_fast_profile = cargo_toml_data.get("profile", {}).get("test-fast", {})

    # Create a fresh per-invocation directory without removing any preexisting scratch folders
    inv_dir = Path(tempfile.mkdtemp(prefix=f"stage-{os.getpid()}-", dir=sroot))
    work_dir = inv_dir / "work-lib"
    tmp_dir = inv_dir / "tmp"
    target_dir = sroot / "cargo-target"
    bin_cache_dir = sroot / "bins"
    for d in (work_dir, tmp_dir, target_dir, bin_cache_dir, output_dir):
        d.mkdir(parents=True, exist_ok=True)

    try:
        for fn in STAGED_TOP_FILES:
            shutil.copy2(LIB_DIR / fn, work_dir / fn)
        for sub in STAGED_SUBTREES:
            shutil.copytree(
                LIB_DIR / sub,
                work_dir / sub,
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
            )

        # Verify staged library bytes match the pinned commit BEFORE any harness modification
        staged_rows, staged_manifest_sha, staged_total_bytes = collect_lib_tree_manifest(work_dir)
        if staged_rows != checkout_rows or staged_manifest_sha != checkout_manifest_sha:
            raise RuntimeError("staged library tree bytes differed from pinned checkout tree before harness patch")

        rustc_ver = subprocess.check_output(["rustc", "--version"], text=True).strip()
        cargo_ver = subprocess.check_output(["cargo", "--version"], text=True).strip()
        cargo_argv = [
            "cargo",
            "build",
            "--offline",
            "--profile",
            "test-fast",
            "--bin",
            "cond_gates_export",
        ]

        orig_bits_bytes = (work_dir / "src/bmc/bits.rs").read_bytes()
        orig_mod_bytes = (work_dir / "src/bmc/mod.rs").read_bytes()

        bits_src = orig_bits_bytes.decode("utf-8")
        if "mod cycles;\n" not in bits_src:
            raise RuntimeError("expected `mod cycles;` in lib/src/bmc/bits.rs")
        patched_bits_src = bits_src.replace("mod cycles;\n", "mod cycles;\npub mod cond_probe;\n", 1)
        patched_bits_sha = sha256_bytes(patched_bits_src.encode("utf-8"))

        bundle_sha = sha256_bytes(canonical_json_bytes({
            "stagedLibManifestSha256": staged_manifest_sha,
            "patchedBitsRsSha256": patched_bits_sha,
            "condProbeTemplateSha256": sha256_bytes(COND_PROBE_RS.encode("utf-8")),
            "exportBinSha256": sha256_bytes(EXPORT_BIN_RS.encode("utf-8")),
            "rustcVersion": rustc_ver,
            "cargoVersion": cargo_ver,
            "cargoCommand": cargo_argv,
        }))
        rendered_probe_rs = COND_PROBE_RS.replace("__EXPORTER_BUNDLE_SHA256__", bundle_sha)
        rendered_probe_sha = sha256_bytes(rendered_probe_rs.encode("utf-8"))

        key_source_pins: dict[str, dict[str, str]] = {}
        for rel in TRACKED_KEY_SOURCE_FILES:
            p = REPO_ROOT / rel
            key_source_pins[rel] = {"sha256": sha256_file(p), "gitBlobSha1": git_blob_sha1(p)}

        env = {**os.environ, "CARGO_TARGET_DIR": str(target_dir), "TMPDIR": str(tmp_dir)}
        cached_exe = bin_cache_dir / f"cond_gates_export-{bundle_sha[:16]}"
        if cached_exe.is_file() and not rebuild_binary:
            exe = cached_exe
            build_res = {"wallSeconds": 0.0, "peakKiB": 0, "reusedCachedBinary": True}
        else:
            mod_path = work_dir / "src/bmc/mod.rs"
            mod_text = orig_mod_bytes.decode("utf-8")
            if "pub mod bits;" not in mod_text:
                if "mod bits;\n" not in mod_text:
                    raise RuntimeError("expected `mod bits;` in lib/src/bmc/mod.rs")
                mod_path.write_text(mod_text.replace("mod bits;\n", "pub mod bits;\n", 1), encoding="utf-8")
            (work_dir / "src/bmc/bits.rs").write_text(patched_bits_src, encoding="utf-8")
            (work_dir / "src/bmc/bits/cond_probe.rs").write_text(rendered_probe_rs, encoding="utf-8")
            (work_dir / "src/bin").mkdir(parents=True, exist_ok=True)
            (work_dir / "src/bin/cond_gates_export.rs").write_text(EXPORT_BIN_RS, encoding="utf-8")

            # Touch all copied sources per operating-notes.md#a-library-built-apart-from-the-checkout
            stamp = time.time() + 2.0
            for sub in STAGED_SUBTREES:
                for root_d, _, files in os.walk(work_dir / sub):
                    for fn in files:
                        os.utime(Path(root_d) / fn, (stamp, stamp))

            measured = run_measured(cargo_argv, cwd=work_dir, env=env, timeout=300)
            built_exe = target_dir / "test-fast/cond_gates_export"
            if not built_exe.is_file():
                raise RuntimeError(f"missing built exporter at {built_exe}")
            tmp_exe = bin_cache_dir / f".tmp-{os.getpid()}-{time.time_ns()}"
            shutil.copy2(built_exe, tmp_exe)
            os.replace(tmp_exe, cached_exe)
            exe = cached_exe
            build_res = {
                "wallSeconds": measured["wallSeconds"],
                "peakKiB": measured["peakKiB"],
                "reusedCachedBinary": False,
            }

        summary_cases: dict[str, Any] = {}
        for case_id in CASE_IDS:
            icnf_tmp = tmp_dir / f"{case_id}.icnf"
            dimacs_out = output_dir / f"{case_id}.dimacs"
            run_res = run_measured(
                [str(exe), case_id, str(icnf_tmp), str(dimacs_out)],
                cwd=inv_dir,
                env=env,
                timeout=60,
            )
            exported = json.loads(run_res["stdout"])
            compiled_bits_sha = exported.pop("compiledBitsRsSha256")
            observed_bundle_sha = exported.pop("exporterBundleSha256")
            if compiled_bits_sha != patched_bits_sha or observed_bundle_sha != bundle_sha:
                raise RuntimeError(
                    f"compiled binary digest mismatch: bits={compiled_bits_sha} (expected {patched_bits_sha}), "
                    f"bundle={observed_bundle_sha} (expected {bundle_sha})"
                )
            raw_dimacs_bytes = dimacs_out.read_bytes()
            if (
                len(raw_dimacs_bytes) != exported["emittedDimacsByteCount"]
                or sha256_bytes(raw_dimacs_bytes) != exported["emittedDimacsSha256"]
            ):
                raise RuntimeError(f"raw DIMACS byte mismatch on {dimacs_out}")

            record = {
                "schema": "q202-conditional-gate-capture/v1",
                "caseId": case_id,
                "provenance": {
                    "workspaceBaseRevision": head_rev,
                    "rustcVersion": rustc_ver,
                    "cargoVersion": cargo_ver,
                    "solverSignature": exported["solverSignature"],
                    "buildConfig": {
                        "cargoCommand": cargo_argv,
                        "profile": "test-fast",
                        "offline": True,
                        "profileSettings": test_fast_profile,
                    },
                    "gitObjects": git_objects,
                    "stagedLibTree": {
                        "verifiedBeforeHarnessPatch": True,
                        "fileCount": len(staged_rows),
                        "totalBytes": staged_total_bytes,
                        "manifestSha256": staged_manifest_sha,
                    },
                    "unmodifiedSourcePins": key_source_pins,
                    "harnessPatch": {
                        "exporterBundleSha256": bundle_sha,
                        "exporterProbeSha256": rendered_probe_sha,
                        "exportBinSha256": sha256_bytes(EXPORT_BIN_RS.encode("utf-8")),
                        "patchedBitsRsSha256": patched_bits_sha,
                    },
                    "buildWallSeconds": build_res["wallSeconds"],
                    "buildPeakKiB": build_res["peakKiB"],
                    "exportWallSeconds": run_res["wallSeconds"],
                    "exportPeakKiB": run_res["peakKiB"],
                },
                "circuit": exported,
                "rawDimacsFile": f"{case_id}.dimacs",
                "emittedDimacsLines": raw_dimacs_bytes.decode("utf-8").split("\n")[:-1],
            }
            out_path = output_dir / f"{case_id}.json"
            out_path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            summary_cases[case_id] = {
                "jsonPath": str(out_path.relative_to(REPO_ROOT)) if out_path.is_relative_to(REPO_ROOT) else str(out_path),
                "jsonSha256": sha256_file(out_path),
                "dimacsPath": str(dimacs_out.relative_to(REPO_ROOT)) if dimacs_out.is_relative_to(REPO_ROOT) else str(dimacs_out),
                "dimacsSha256": exported["emittedDimacsSha256"],
                "dimacsBytes": exported["emittedDimacsByteCount"],
                "rawTranscriptSha256": exported["rawTranscriptSha256"],
                "rawTranscriptBytes": exported["rawTranscriptByteCount"],
                "maxVar": exported["maxVar"],
                "inputBitCount": exported["inputBitCount"],
                "outputBitWidth": exported["outputBitWidth"],
                "gateCounts": exported["gateCounts"],
                "emittedClauseCount": exported["emittedClauseCount"],
            }

        return {
            "status": "ok",
            "mode": "export",
            "invocationScratchDir": str(inv_dir),
            "keptScratch": keep_scratch,
            "stagedLibTree": {
                "fileCount": len(staged_rows),
                "totalBytes": staged_total_bytes,
                "manifestSha256": staged_manifest_sha,
            },
            "buildWallSeconds": build_res["wallSeconds"],
            "buildPeakKiB": build_res["peakKiB"],
            "captures": summary_cases,
        }
    finally:
        if not keep_scratch and inv_dir.exists():
            shutil.rmtree(inv_dir)


def replay_check(
    *,
    compare_dir: Path,
    sroot: Path,
    pinned_commit: str | None = None,
    keep_scratch: bool = False,
    rebuild_binary: bool = False,
) -> dict[str, Any]:
    """Export into a scratch output folder outside the checkout and compare byte-for-byte with `compare_dir`."""
    replay_out = Path(tempfile.mkdtemp(prefix=f"replay-out-{os.getpid()}-", dir=sroot))
    try:
        exported_res = stage_and_export(
            output_dir=replay_out,
            sroot=sroot,
            pinned_commit=pinned_commit,
            keep_scratch=keep_scratch,
            rebuild_binary=rebuild_binary,
        )
        comparisons: dict[str, Any] = {}
        for case_id in CASE_IDS:
            landed_json_path = compare_dir / f"{case_id}.json"
            landed_dimacs_path = compare_dir / f"{case_id}.dimacs"
            fresh_json_path = replay_out / f"{case_id}.json"
            fresh_dimacs_path = replay_out / f"{case_id}.dimacs"

            landed_rec = json.loads(landed_json_path.read_bytes())
            fresh_rec = json.loads(fresh_json_path.read_bytes())
            landed_dimacs_raw = landed_dimacs_path.read_bytes()
            fresh_dimacs_raw = fresh_dimacs_path.read_bytes()

            if landed_dimacs_raw != fresh_dimacs_raw:
                raise RuntimeError(f"{case_id}: raw .dimacs bytes differed between replay and {landed_dimacs_path}")
            if landed_rec["circuit"] != fresh_rec["circuit"]:
                raise RuntimeError(f"{case_id}: circuit structure differed between replay and {landed_json_path}")
            if landed_rec["emittedDimacsLines"] != fresh_rec["emittedDimacsLines"]:
                raise RuntimeError(f"{case_id}: emittedDimacsLines differed between replay and {landed_json_path}")
            for key in ("gitObjects", "stagedLibTree", "unmodifiedSourcePins", "harnessPatch"):
                if landed_rec["provenance"].get(key) != fresh_rec["provenance"].get(key):
                    raise RuntimeError(f"{case_id}: provenance.{key} differed between replay and {landed_json_path}")
            if landed_rec["provenance"]["buildConfig"] != fresh_rec["provenance"]["buildConfig"]:
                raise RuntimeError(f"{case_id}: provenance.buildConfig differed")

            comparisons[case_id] = {
                "circuitIdentical": True,
                "rawDimacsBytesIdentical": True,
                "rawDimacsByteCount": len(fresh_dimacs_raw),
                "rawDimacsSha256": sha256_bytes(fresh_dimacs_raw),
                "rawTranscriptSha256": fresh_rec["circuit"]["rawTranscriptSha256"],
                "provenancePinsIdentical": True,
            }
        return {
            "status": "ok",
            "mode": "replay-check",
            "compareDir": str(compare_dir),
            "stagedLibTree": exported_res["stagedLibTree"],
            "buildWallSeconds": exported_res["buildWallSeconds"],
            "buildPeakKiB": exported_res["buildPeakKiB"],
            "comparisons": comparisons,
        }
    finally:
        if not keep_scratch and replay_out.exists():
            shutil.rmtree(replay_out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_CAPTURES_DIR,
        help="Destination directory for exported captures (may be outside the checkout).",
    )
    ap.add_argument(
        "--replay-check",
        action="store_true",
        help="Read-only replay: export into scratch outside the checkout and compare against --compare-dir.",
    )
    ap.add_argument(
        "--compare-dir",
        type=Path,
        default=DEFAULT_CAPTURES_DIR,
        help="Directory of landed captures to compare against in --replay-check mode.",
    )
    ap.add_argument(
        "--scratch-root",
        type=Path,
        default=None,
        help="Optional scratch root outside /tmp and outside the checkout.",
    )
    ap.add_argument(
        "--pinned-commit",
        type=str,
        default=None,
        help="Git commit to verify staged lib/ tree against (defaults to HEAD).",
    )
    ap.add_argument(
        "--keep-scratch",
        action="store_true",
        help="Keep per-invocation staging folder under scratch root for inspection.",
    )
    ap.add_argument(
        "--rebuild-binary",
        action="store_true",
        help="Force a fresh Cargo build instead of reusing a bundle-hash-verified cached binary.",
    )
    args = ap.parse_args()
    sroot = scratch_root(args.scratch_root)
    if args.replay_check:
        res = replay_check(
            compare_dir=args.compare_dir.resolve(),
            sroot=sroot,
            pinned_commit=args.pinned_commit,
            keep_scratch=args.keep_scratch,
            rebuild_binary=args.rebuild_binary,
        )
    else:
        res = stage_and_export(
            output_dir=args.output_dir.resolve(),
            sroot=sroot,
            pinned_commit=args.pinned_commit,
            keep_scratch=args.keep_scratch,
            rebuild_binary=args.rebuild_binary,
        )
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
