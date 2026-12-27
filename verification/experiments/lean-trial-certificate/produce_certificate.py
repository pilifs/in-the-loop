#!/usr/bin/env python3
"""Disposable Rust producer harness and certificate issuer for `Blaster::cycled` (Q117).

This script NEVER modifies `lib/` in the repository checkout. Instead, it stages an isolated
disposable copy of `lib/` under `${TMPDIR}/lc-4-q117/` (or `~/.cache/in-the-loop/lc-4-q117/`,
always outside the checkout and off `/tmp`), compiles a small read-only exporter binary
(`cycle_cert_export`) against the actual `jvmcontract` crate, and emits narrow certificates
(`cycle-coverage-certificate/v1`).

Supported isolated disposable producer variants:
  - `unmodified-baseline`: 0-byte-modified `lib/src/bmc/bits/cycles.rs` (verifies exact CNF
    clause stream SHA-256 and `has_room_for` transcript behavior without touching `cycles.rs`).
  - `production-instrumented`: adds only a read-only thread-local branch-trace recorder to
    `Blaster::cycled` and asserts byte-for-byte CNF identity with `unmodified-baseline`.
  - `fault-no-origin-guard`: removes ONLY `|| !within((origin, origin), all(width))` from
    `Blaster::cycled` in the disposable copy (keeping the request fixed).
  - `fault-exclude-minus-one`: adds `-self.eq(&word, &self.constant(-1, width))` to the
    emitted `conditions` in the disposable copy while claiming full coverage in metadata.
  - `fault-missing-sum-fits`: removes `conditions.push(self.sum_fits(&sum, width))` in the
    disposable copy so boundary tuples wrap modulo 2^64.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import time
from typing import Any

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
LIB_DIR = REPO_ROOT / "lib"

TRACKED_SOURCE_FILES = [
    "lib/src/bmc/bits/cycles.rs",
    "lib/src/bmc/cycles.rs",
    "lib/src/bmc/bits/bounds.rs",
    "lib/src/bmc/bits.rs",
    "lib/src/bmc/sums.rs",
]

TRACKED_GIT_OBJECTS = [
    "lib/src",
    "lib/Cargo.toml",
    "lib/Cargo.lock",
    "lib/src/bmc/bits/cycles.rs",
    "lib/src/bmc/cycles.rs",
    "lib/src/bmc/bits/bounds.rs",
    "lib/tests/fixtures/arithmetic/Whole.java",
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def default_scratch_root() -> Path:
    env_tmp = os.environ.get("TMPDIR", "").strip()
    if env_tmp:
        p = Path(env_tmp).resolve()
        if not str(p).startswith("/tmp") and not p.is_relative_to(REPO_ROOT):
            return p / "lc-4-q117"
    return Path.home() / ".cache" / "in-the-loop" / "lc-4-q117"


def inspect_workspace_sources() -> dict[str, Any]:
    head_rev = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, text=True
    ).strip()
    git_objects: dict[str, str] = {}
    for rel in TRACKED_GIT_OBJECTS:
        oid = subprocess.check_output(
            ["git", "rev-parse", f"HEAD:{rel}"], cwd=REPO_ROOT, text=True
        ).strip()
        git_objects[rel] = oid
    file_sha256: dict[str, str] = {}
    for rel in TRACKED_SOURCE_FILES:
        file_sha256[rel] = sha256_bytes((REPO_ROOT / rel).read_bytes())
    return {
        "workspaceBaseRevision": head_rev,
        "gitObjects": git_objects,
        "sourceSha256": file_sha256,
    }


CERT_PROBE_RS_TEMPLATE = r'''//! Disposable read-only certificate exporter inside `bmc::bits`.
use std::cell::RefCell;
use std::path::Path;
use serde_json::{json, Value};

use super::bounds::Range;
use super::cycles::{Shape, Unit};
use super::{is_const, Bits, Blaster, Def};
use crate::bmc::transcript::Transcript;
use crate::digest::sha256_hex;

pub const VARIANT_NAME: &str = "__VARIANT_NAME__";
pub const EXPORTER_BUNDLE_SHA256: &str = "__EXPORTER_BUNDLE_SHA256__";
pub const COMPILED_CYCLES_BYTES: &[u8] = include_bytes!("cycles.rs");

thread_local! {
    static TRACE_FRAMES: RefCell<Vec<Value>> = const { RefCell::new(Vec::new()) };
}

pub fn clear_trace() {
    TRACE_FRAMES.with(|f| f.borrow_mut().clear());
}

#[allow(clippy::too_many_arguments)]
pub fn record_cycled_frame(
    width: usize,
    least: i128,
    most: i128,
    shape: &Shape,
    ends: Range,
    first: i128,
    last: i128,
    origin: i128,
    terms: usize,
    fl_ok: bool,
    orig_ok: bool,
    terms_ok: bool,
    action: &str,
) {
    TRACE_FRAMES.with(|f| {
        let mut frames = f.borrow_mut();
        let depth = frames.len();
        let units_json: Vec<Value> = shape
            .units
            .iter()
            .map(|u| {
                json!({
                    "size": u.size,
                    "constant": u.constant.to_string(),
                    "wordCount": u.words.len(),
                })
            })
            .collect();
        frames.push(json!({
            "depth": depth,
            "width": width,
            "least": least.to_string(),
            "most": most.to_string(),
            "size": shape.size,
            "offset": shape.offset.to_string(),
            "units": units_json,
            "ends": [ends.0.to_string(), ends.1.to_string()],
            "first": first.to_string(),
            "last": last.to_string(),
            "origin": origin.to_string(),
            "terms": terms,
            "firstLastWithinWidth": fl_ok,
            "originWithinWidth": orig_ok,
            "termsWithinLimit": terms_ok,
            "action": action,
        }));
    });
}

fn unique_input_vars(bits: &Bits) -> Vec<i32> {
    let mut out = Vec::new();
    for &l in bits {
        if !is_const(l) {
            let v = l.abs();
            if !out.contains(&v) {
                out.push(v);
            }
        }
    }
    out
}

fn serialize_defs(defs: &[Def]) -> (Vec<Value>, usize) {
    let mut gates_json: Vec<Value> = Vec::new();
    let mut expected_tseitin_count: usize = 1; // unit clause `1 0`
    for (v, def) in defs.iter().enumerate().skip(2) {
        match *def {
            Def::Input => {}
            Def::And(a, y) => {
                gates_json.push(json!([v as i32, "and", a, y]));
                expected_tseitin_count += 3;
            }
            Def::Xor(x, y) => {
                gates_json.push(json!([v as i32, "xor", x, y]));
                expected_tseitin_count += 4;
            }
            Def::Ite(c, a, y) => {
                gates_json.push(json!([v as i32, "ite", c, a, y]));
                expected_tseitin_count += 4;
            }
            Def::Lazy(_) | Def::Word(_) | Def::Read(_) => {
                panic!("unexpected non-boolean gate in Blaster::cycled");
            }
        }
    }
    (gates_json, expected_tseitin_count)
}

pub fn export_for_request(
    width: usize,
    least: i128,
    most: i128,
    size: i64,
    offset: i64,
    units_spec: &[(i64, i64)],
    icnf_scratch: &Path,
) -> Value {
    let make_shape = || {
        let units: Vec<Unit<Bits>> = units_spec
            .iter()
            .map(|&(u_size, u_const)| Unit {
                size: u_size,
                constant: u_const,
                words: Vec::new(),
            })
            .collect();
        Shape { units, size, offset }
    };

    // 1. Run on ordinary production `Blaster::new()` (no transcript attached):
    clear_trace();
    let mut ordinary_b = Blaster::new();
    let room_without_transcript = ordinary_b.has_room_for(size);
    let (ordinary_word, ordinary_conditions) = ordinary_b.cycled(width, &make_shape(), (least, most));
    let ordinary_parts = ordinary_b.parts_of(&ordinary_word);
    let (ordinary_gates, _) = serialize_defs(&ordinary_b.defs);
    let ordinary_frames = TRACE_FRAMES.with(|f| f.borrow().clone());

    // 2. Run on `Blaster::recorded(Some(t))` to capture the exact emitted clause stream:
    let probe_icnf = icnf_scratch.with_extension("probe.icnf");
    let t_probe = Transcript::create(&probe_icnf, &["probe".to_string()]).expect("probe transcript");
    let rec_probe = Blaster::recorded(Some(t_probe));
    let room_with_transcript = rec_probe.has_room_for(size);
    let _ = std::fs::remove_file(&probe_icnf);

    clear_trace();
    let t = Transcript::create(icnf_scratch, &["cycle-cert-export".to_string()]).expect("create transcript");
    let mut b = Blaster::recorded(Some(t));
    let (word, conditions) = b.cycled(width, &make_shape(), (least, most));
    let parts = b.parts_of(&word);
    let finished_path = b
        .finish_transcript("Exported")
        .expect("transcript option")
        .expect("flush transcript");

    let raw_icnf = std::fs::read_to_string(&finished_path).expect("read transcript");
    let _ = std::fs::remove_file(&finished_path);

    let mut clause_stream = String::new();
    let mut clause_lines: Vec<Vec<i32>> = Vec::new();
    let mut in_body = false;
    for line in raw_icnf.lines() {
        let trimmed = line.trim();
        if trimmed == "p inccnf" {
            in_body = true;
            continue;
        }
        if !in_body || trimmed.is_empty() || trimmed.starts_with('c') {
            continue;
        }
        clause_stream.push_str(trimmed);
        clause_stream.push('\n');
        let lits: Vec<i32> = trimmed
            .split_whitespace()
            .take_while(|&tok| tok != "0")
            .map(|tok| tok.parse::<i32>().expect("lit"))
            .collect();
        clause_lines.push(lits);
    }

    let max_var = (b.defs.len() - 1) as i32;
    let (gates_json, expected_tseitin_count) = serialize_defs(&b.defs);
    let frames = TRACE_FRAMES.with(|f| f.borrow().clone());
    let ordinary_matches_recorded = ordinary_b.defs.len() == b.defs.len()
        && ordinary_gates == gates_json
        && ordinary_parts == parts
        && ordinary_word == word
        && ordinary_conditions == conditions
        && ordinary_frames == frames;
    assert!(
        ordinary_matches_recorded,
        "Blaster::new() and Blaster::recorded(Some(t)) diverged on Blaster::cycled"
    );

    let extra_clauses: Vec<Vec<i32>> = if clause_lines.len() > expected_tseitin_count {
        clause_lines[expected_tseitin_count..].to_vec()
    } else {
        Vec::new()
    };

    let cycles_inputs = unique_input_vars(&parts[0]);
    let pos_inputs = unique_input_vars(&parts[1]);
    let unit_inputs: Vec<Vec<i32>> = parts[2..].iter().map(unique_input_vars).collect();
    let unit_bits64: Vec<Bits> = parts[2..].to_vec();

    json!({
        "variant": VARIANT_NAME,
        "exporterBundleSha256": EXPORTER_BUNDLE_SHA256,
        "compiledCyclesSha256": sha256_hex(COMPILED_CYCLES_BYTES),
        "ordinaryBlasterMatchesRecorded": ordinary_matches_recorded,
        "solverSignature": b.solver_signature(),
        "hasRoomForWithoutTranscript": room_without_transcript,
        "hasRoomForWithTranscript": room_with_transcript,
        "frames": frames,
        "circuit": {
            "maxVar": max_var,
            "trueLit": 1,
            "inputs": {
                "cycles": cycles_inputs,
                "position": pos_inputs,
                "units": unit_inputs,
            },
            "partsBits64": {
                "cycles": parts[0],
                "position": parts[1],
                "units": unit_bits64,
            },
            "gates": gates_json,
            "extraClauses": extra_clauses,
            "clauseCount": clause_lines.len(),
            "emittedCnfSha256": sha256_hex(clause_stream.as_bytes()),
            "word": word,
            "conditions": conditions,
        }
    })
}
'''

EXPORT_BIN_RS = r'''//! Standalone disposable exporter binary calling `jvmcontract::bmc::bits::cert_probe`.
use std::env;
use std::path::PathBuf;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() != 8 {
        eprintln!("usage: cycle_cert_export WIDTH LEAST MOST SIZE OFFSET UNIT_SIZE:UNIT_CONST ICNF_TMP");
        std::process::exit(2);
    }
    let width: usize = args[1].parse().expect("width");
    let least: i128 = args[2].parse().expect("least");
    let most: i128 = args[3].parse().expect("most");
    let size: i64 = args[4].parse().expect("size");
    let offset: i64 = args[5].parse().expect("offset");
    let units: Vec<(i64, i64)> = if args[6] == "-" {
        Vec::new()
    } else {
        args[6]
            .split(',')
            .map(|pair| {
                let (s, c) = pair.split_once(':').expect("size:const");
                (s.parse().expect("usize"), c.parse().expect("uconst"))
            })
            .collect()
    };
    let icnf_tmp = PathBuf::from(&args[7]);
    let value = jvmcontract::bmc::bits::cert_probe::export_for_request(
        width, least, most, size, offset, &units, &icnf_tmp,
    );
    println!("{}", serde_json::to_string(&value).expect("serialize"));
}
'''


def patch_cycles_rs(original_text: str, variant: str) -> str:
    """Apply exact minimal instrumentation / fault mutation to a disposable copy of `cycles.rs`."""
    if variant == "unmodified-baseline":
        return original_text

    guard_needle = (
        "        if !within((first, last), all(width)) || !within((origin, origin), all(width)) "
        "|| terms > super::super::sums::TERMS {\n"
        "            let units = shape.units.iter().map(|unit| Unit { size: unit.size, constant: 0, "
        "words: Vec::new() }).collect();\n"
        "            return self.cycled(width, &Shape { units, size: shape.size, offset: 0 }, (least, most));\n"
        "        }"
    )
    if original_text.count(guard_needle) != 1:
        raise RuntimeError("expected unique fallback guard block in cycles.rs")

    if variant == "fault-no-origin-guard":
        cond_expr = "!within((first, last), all(width)) || terms > super::super::sums::TERMS"
    elif variant in ("production-instrumented", "fault-exclude-minus-one", "fault-missing-sum-fits"):
        cond_expr = (
            "!within((first, last), all(width)) || !within((origin, origin), all(width)) "
            "|| terms > super::super::sums::TERMS"
        )
    else:
        raise ValueError(f"unknown producer variant: {variant!r}")

    instrumented_guard = (
        "        let (_fl_ok, _orig_ok, _terms_ok) = ("
        "within((first, last), all(width)), "
        "within((origin, origin), all(width)), "
        "terms <= super::super::sums::TERMS);\n"
        f"        if {cond_expr} {{\n"
        "            super::cert_probe::record_cycled_frame("
        "width, least, most, shape, ends, first, last, origin, terms, "
        "_fl_ok, _orig_ok, _terms_ok, \"fallback_to_zero\");\n"
        "            let units = shape.units.iter().map(|unit| Unit { size: unit.size, constant: 0, "
        "words: Vec::new() }).collect();\n"
        "            return self.cycled(width, &Shape { units, size: shape.size, offset: 0 }, (least, most));\n"
        "        }\n"
        "        super::cert_probe::record_cycled_frame("
        "width, least, most, shape, ends, first, last, origin, terms, "
        "_fl_ok, _orig_ok, _terms_ok, \"emit_direct\");"
    )
    patched = original_text.replace(guard_needle, instrumented_guard, 1)

    if variant == "fault-exclude-minus-one":
        retain_needle = "        conditions.retain(|&c| c != TRUE);"
        if patched.count(retain_needle) != 1:
            raise RuntimeError("expected unique conditions.retain line in cycles.rs")
        patched = patched.replace(
            retain_needle,
            "        let _minus_one = self.constant(-1, width);\n"
            "        conditions.push(-self.eq(&word, &_minus_one));\n"
            + retain_needle,
            1,
        )
    elif variant == "fault-missing-sum-fits":
        fits_needle = (
            "        if !self.sums.fits(&sum, width) {\n"
            "            conditions.push(self.sum_fits(&sum, width));\n"
            "        }"
        )
        if patched.count(fits_needle) != 1:
            raise RuntimeError("expected unique sum_fits block in cycles.rs")
        patched = patched.replace(fits_needle, "        let _ = sum;", 1)

    return patched


def run_measured_subprocess(cmd: list[str], *, cwd: Path, env: dict[str, str]) -> dict[str, Any]:
    """Run subprocess via `wait4` to capture exact wall time and child peak RSS (KiB)."""
    t0 = time.perf_counter()
    proc = subprocess.Popen(
        cmd,
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    assert proc.stdout is not None and proc.stderr is not None
    # Read pipes concurrently via communicate? Note: Python's Popen.communicate calls wait(),
    # which reaps the child before wait4; reading pipes until EOF then calling os.wait4 preserves rusage!
    import selectors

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
    proc.returncode = os.waitstatus_to_exitcode(status)
    proc.stdout.close()
    proc.stderr.close()
    wall_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    if proc.returncode != 0:
        raise RuntimeError(
            f"command failed ({proc.returncode}): {' '.join(cmd)}\n"
            f"stdout:\n{''.join(out_chunks)}\nstderr:\n{''.join(err_chunks)}"
        )
    return {
        "stdout": "".join(out_chunks),
        "stderr": "".join(err_chunks),
        "wallMs": wall_ms,
        "peakRssKiB": int(rusage.ru_maxrss),
        "userCpuMs": round(rusage.ru_utime * 1000.0, 3),
        "sysCpuMs": round(rusage.ru_stime * 1000.0, 3),
    }


class DisposableProducerPool:
    """Manages disposable copies and compiled exporter binaries outside the repository checkout."""

    def __init__(self, scratch_root: Path | None = None) -> None:
        self.scratch_root = (scratch_root or default_scratch_root()).resolve()
        if str(self.scratch_root).startswith("/tmp") or self.scratch_root.is_relative_to(REPO_ROOT):
            raise ValueError(f"scratch_root {self.scratch_root} must stay off /tmp and outside checkout")
        self.work_dir = self.scratch_root / "work-lib"
        self.target_dir = self.scratch_root / "cargo-target"
        self.bin_cache = self.scratch_root / "bins"
        self.tmp_dir = self.scratch_root / "tmp"
        for d in (self.scratch_root, self.target_dir, self.bin_cache, self.tmp_dir):
            d.mkdir(parents=True, exist_ok=True)
        self._staged = False
        self._stamp_counter = time.time() + 2.0
        self.build_metrics: dict[str, dict[str, Any]] = {}

    def _stage_base_copy(self) -> None:
        if self._staged and (self.work_dir / "Cargo.toml").exists():
            return
        if self.work_dir.exists():
            shutil.rmtree(self.work_dir)
        self.work_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(LIB_DIR / "Cargo.toml", self.work_dir / "Cargo.toml")
        shutil.copy2(LIB_DIR / "Cargo.lock", self.work_dir / "Cargo.lock")
        shutil.copytree(LIB_DIR / "src", self.work_dir / "src")
        shutil.copytree(LIB_DIR / "models", self.work_dir / "models")
        shutil.copytree(LIB_DIR / "solvers", self.work_dir / "solvers")

        # Declare `pub mod cert_probe;` in disposable `src/bmc/bits.rs` and add exporter binary target
        bits_rs_path = self.work_dir / "src" / "bmc" / "bits.rs"
        bits_text = bits_rs_path.read_text(encoding="utf-8")
        needle = "mod cycles;\n"
        if needle not in bits_text:
            raise RuntimeError("expected `mod cycles;` in src/bmc/bits.rs")
        bits_rs_path.write_text(bits_text.replace(needle, "mod cycles;\npub mod cert_probe;\n", 1), encoding="utf-8")

        bin_dir = self.work_dir / "src" / "bin"
        bin_dir.mkdir(parents=True, exist_ok=True)
        (bin_dir / "cycle_cert_export.rs").write_text(EXPORT_BIN_RS, encoding="utf-8")
        self._staged = True

    def ensure_variant_binary(self, variant: str) -> tuple[Path, str, str]:
        """Compile (or reuse verified cached binary for) `variant`; return `(exe, cycles_sha, bundle_sha)`."""
        self._stage_base_copy()
        orig_cycles = (LIB_DIR / "src" / "bmc" / "bits" / "cycles.rs").read_text(encoding="utf-8")
        patched_cycles = patch_cycles_rs(orig_cycles, variant)
        expected_cycles_sha = sha256_bytes(patched_cycles.encode("utf-8"))

        # Key binary cache on ALL relevant crate/exporter inputs so edits to probe, bits.rs, sums.rs, etc. never go stale
        bundle_hasher = hashlib.sha256()
        for piece in (
            variant.encode("utf-8"),
            patched_cycles.encode("utf-8"),
            CERT_PROBE_RS_TEMPLATE.encode("utf-8"),
            EXPORT_BIN_RS.encode("utf-8"),
            (self.work_dir / "Cargo.toml").read_bytes(),
            (self.work_dir / "Cargo.lock").read_bytes(),
            (self.work_dir / "src" / "bmc" / "bits.rs").read_bytes(),
            (self.work_dir / "src" / "bmc" / "sums.rs").read_bytes(),
            (self.work_dir / "src" / "bmc" / "bits" / "bounds.rs").read_bytes(),
            (self.work_dir / "src" / "bmc" / "cycles.rs").read_bytes(),
        ):
            bundle_hasher.update(len(piece).to_bytes(8, "little"))
            bundle_hasher.update(piece)
        bundle_sha = bundle_hasher.hexdigest()

        cached_exe = self.bin_cache / f"cycle_cert_export-{variant}-{bundle_sha[:16]}"
        if cached_exe.exists():
            return cached_exe, expected_cycles_sha, bundle_sha

        cycles_path = self.work_dir / "src" / "bmc" / "bits" / "cycles.rs"
        probe_path = self.work_dir / "src" / "bmc" / "bits" / "cert_probe.rs"
        bin_path = self.work_dir / "src" / "bin" / "cycle_cert_export.rs"

        cycles_path.write_text(patched_cycles, encoding="utf-8")
        probe_path.write_text(
            CERT_PROBE_RS_TEMPLATE.replace("__VARIANT_NAME__", variant).replace(
                "__EXPORTER_BUNDLE_SHA256__", bundle_sha
            ),
            encoding="utf-8",
        )
        # Advance mtimes monotonically per operating-notes.md#a-library-built-apart-from-the-checkout
        self._stamp_counter = max(self._stamp_counter + 2.0, time.time() + 2.0)
        for p in (cycles_path, probe_path, bin_path, self.work_dir / "src" / "bmc" / "bits.rs"):
            os.utime(p, (self._stamp_counter, self._stamp_counter))

        env = os.environ.copy()
        env["CARGO_TARGET_DIR"] = str(self.target_dir)
        env["TMPDIR"] = str(self.tmp_dir)

        # Respect kill-order discipline (`choom -n 500 -- timeout 300 cargo ...`) when `choom` is available
        cargo_cmd = [
            "cargo",
            "build",
            "--offline",
            "--profile",
            "test-fast",
            "--bin",
            "cycle_cert_export",
        ]
        if shutil.which("choom") and shutil.which("timeout"):
            cmd = ["choom", "-n", "500", "--", "timeout", "300", *cargo_cmd]
        else:
            cmd = cargo_cmd

        metrics = run_measured_subprocess(cmd, cwd=self.work_dir, env=env)
        built_exe = self.target_dir / "test-fast" / "cycle_cert_export"
        if not built_exe.exists():
            raise RuntimeError(f"expected compiled binary at {built_exe}")
        shutil.copy2(built_exe, cached_exe)
        self.build_metrics[variant] = {
            "wallMs": metrics["wallMs"],
            "peakRssKiB": metrics["peakRssKiB"],
            "userCpuMs": metrics["userCpuMs"],
            "sysCpuMs": metrics["sysCpuMs"],
            "compiledCyclesSha256": expected_cycles_sha,
            "exporterBundleSha256": bundle_sha,
        }
        return cached_exe, expected_cycles_sha, bundle_sha

    def run_exporter(self, variant: str, req: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        exe, expected_sha, expected_bundle_sha = self.ensure_variant_binary(variant)
        dom = req["domain"]
        shape = req["shape"]
        units_arg = (
            ",".join(f"{int(u['size'])}:{int(u['constant'])}" for u in shape["units"])
            if shape["units"]
            else "-"
        )
        icnf_tmp = self.tmp_dir / f"export-{variant}-{os.getpid()}-{time.time_ns()}.icnf"
        env = os.environ.copy()
        env["TMPDIR"] = str(self.tmp_dir)
        metrics = run_measured_subprocess(
            [
                str(exe),
                str(dom["width"]),
                str(dom["least"]),
                str(dom["most"]),
                str(shape["size"]),
                str(shape["offset"]),
                units_arg,
                str(icnf_tmp),
            ],
            cwd=self.scratch_root,
            env=env,
        )
        payload = json.loads(metrics["stdout"])
        if (
            payload.get("compiledCyclesSha256") != expected_sha
            or payload.get("exporterBundleSha256") != expected_bundle_sha
            or payload.get("variant") != variant
            or payload.get("ordinaryBlasterMatchesRecorded") is not True
        ):
            raise RuntimeError(
                f"stale or inconsistent exporter output: got variant={payload.get('variant')} "
                f"cyclesSha={payload.get('compiledCyclesSha256')} bundleSha={payload.get('exporterBundleSha256')}"
            )
        exec_metrics = {
            "wallMs": metrics["wallMs"],
            "peakRssKiB": metrics["peakRssKiB"],
            "userCpuMs": metrics["userCpuMs"],
            "sysCpuMs": metrics["sysCpuMs"],
        }
        return payload, exec_metrics


def floor_witness(x: int, eff_size: int, eff_offset: int, eff_units: list[dict[str, Any]]) -> dict[str, Any]:
    rem_units: list[int] = []
    cur = x
    for u in eff_units:
        u_size = int(u["size"])
        u_const = int(u["constant"])
        shifted = cur + u_const
        rem_units.append(shifted % u_size)
        cur = shifted // u_size
    shifted = cur - eff_offset
    p = shifted % eff_size
    c = shifted // eff_size
    return {"c": str(c), "p": p, "units": rem_units}


def build_certificate(
    request_path: Path,
    *,
    pool: DisposableProducerPool,
    variant: str = "production-instrumented",
    unmodified_cnf_sha256: str | None = None,
    unmodified_complete_circuit_sha256: str | None = None,
    shared_math_core_relpath: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Run disposable Rust producer `variant` on `request_path` and assemble certificate + mathCore + metrics."""
    req_bytes = request_path.read_bytes()
    req = json.loads(req_bytes.decode("utf-8"))
    req_sha = sha256_bytes(req_bytes)
    ws_info = inspect_workspace_sources()

    if (unmodified_cnf_sha256 is None or unmodified_complete_circuit_sha256 is None) and variant == "production-instrumented":
        base_payload, _ = pool.run_exporter("unmodified-baseline", req)
        unmodified_cnf_sha256 = base_payload["circuit"]["emittedCnfSha256"]
        unmodified_complete_circuit_sha256 = sha256_bytes(canonical_json_bytes(base_payload["circuit"]))

    payload, exec_metrics = pool.run_exporter(variant, req)
    frames = payload["frames"]
    if not frames:
        raise RuntimeError(f"variant {variant} recorded no frames")

    entry_branch = "zero_origin_fallback" if len(frames) > 1 else "direct"
    eff_frame = frames[-1]
    eff_shape = {
        "width": eff_frame["width"],
        "least": eff_frame["least"],
        "most": eff_frame["most"],
        "size": eff_frame["size"],
        "offset": eff_frame["offset"],
        "units": eff_frame["units"],
        "first": eff_frame["first"],
        "last": eff_frame["last"],
    }

    anchors = [int(x) for x in req["domain"]["mandatoryAnchors"]]
    anchor_witnesses = {
        str(pt): floor_witness(pt, int(eff_shape["size"]), int(eff_shape["offset"]), eff_shape["units"])
        for pt in anchors
    }

    math_core = {
        "schema": "cycle-coverage-math-core/v1",
        "effectiveShape": eff_shape,
        "circuit": payload["circuit"],
        "anchorWitnesses": anchor_witnesses,
    }
    mc_sha = sha256_bytes(canonical_json_bytes(math_core))

    emitted_cnf_sha = payload["circuit"]["emittedCnfSha256"]
    complete_circuit_sha = sha256_bytes(canonical_json_bytes(payload["circuit"]))
    cnf_identical = (unmodified_cnf_sha256 == emitted_cnf_sha) if unmodified_cnf_sha256 is not None else False
    circuit_identical = (
        (unmodified_complete_circuit_sha256 == complete_circuit_sha)
        if unmodified_complete_circuit_sha256 is not None
        else False
    )

    obligations = [
        "request-binding",
        "source-binding",
        "branch-trace",
        "circuit-cnf-integrity",
        "part-domain-bounds",
        "no-unintended-wrap",
        *[f"anchor-witness:{pt}" for pt in anchors],
        "whole-domain-coverage",
    ]

    full_domain_str = str(1 << int(req["domain"]["width"]))
    cert: dict[str, Any] = {
        "schema": "cycle-coverage-certificate/v1",
        "requestId": req["requestId"],
        "requestSha256": req_sha,
        "sourceProvenance": {
            "workspaceBaseRevision": ws_info["workspaceBaseRevision"],
            "trialRevision": req["trialRevision"],
            "workspaceGitObjects": ws_info["gitObjects"],
            "producerVariant": variant,
            "unmodifiedSourceSha256": ws_info["sourceSha256"],
            "executedCyclesRsSha256": payload["compiledCyclesSha256"],
            "exporterBundleSha256": payload["exporterBundleSha256"],
            "solverSignature": payload["solverSignature"],
            "instrumentation": {
                "ordinaryBlasterMatchesRecorded": payload["ordinaryBlasterMatchesRecorded"],
                "unmodifiedCnfSha256": unmodified_cnf_sha256,
                "instrumentedCnfSha256": emitted_cnf_sha,
                "cnfByteForByteIdentical": cnf_identical,
                "unmodifiedCompleteCircuitSha256": unmodified_complete_circuit_sha256,
                "instrumentedCompleteCircuitSha256": complete_circuit_sha,
                "completeCircuitByteForByteIdentical": circuit_identical,
                "transcriptModeDisablesSelection": {
                    "hasRoomForWithoutTranscript": payload["hasRoomForWithoutTranscript"],
                    "hasRoomForWithTranscript": payload["hasRoomForWithTranscript"],
                },
            },
        },
        "branchTrace": {
            "entryBranch": entry_branch,
            "frames": frames,
        },
        "producerMetadata": {
            "claimedBranch": entry_branch,
            "claimedAdmittedCount": full_domain_str,
            "claimedCoveredCount": full_domain_str,
            "claimedMissingCount": "0",
            "claimedNoUnintendedWrap": True,
        },
        "claimedObligations": obligations,
        "mathCoreSha256": mc_sha,
    }
    if shared_math_core_relpath is not None:
        cert["mathCorePath"] = shared_math_core_relpath
    else:
        cert["mathCore"] = math_core

    return cert, math_core, exec_metrics


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Emit cycle-coverage certificate from disposable Rust producer.")
    parser.add_argument("--request", required=True, type=Path, help="External request JSON.")
    parser.add_argument("--output", required=True, type=Path, help="Destination certificate JSON.")
    parser.add_argument(
        "--variant",
        default="production-instrumented",
        choices=[
            "production-instrumented",
            "fault-no-origin-guard",
            "fault-exclude-minus-one",
            "fault-missing-sum-fits",
        ],
    )
    parser.add_argument("--write-shared-math-core", type=Path, default=None, help="Write shared mathCore JSON here.")
    parser.add_argument("--use-shared-math-core", type=str, default=None, help="Relative path to shared mathCore JSON.")
    args = parser.parse_args(argv)

    pool = DisposableProducerPool()
    cert, math_core, exec_metrics = build_certificate(
        args.request,
        pool=pool,
        variant=args.variant,
        shared_math_core_relpath=args.use_shared_math_core,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(cert, indent=2) + "\n", encoding="utf-8")
    if args.write_shared_math_core is not None:
        args.write_shared_math_core.parent.mkdir(parents=True, exist_ok=True)
        args.write_shared_math_core.write_text(json.dumps(math_core, indent=2) + "\n", encoding="utf-8")
    print(
        f"Emitted {args.output} ({args.output.stat().st_size} bytes) · variant={args.variant} "
        f"· mathCore={cert['mathCoreSha256'][:16]}… · exec={exec_metrics['wallMs']} ms"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
