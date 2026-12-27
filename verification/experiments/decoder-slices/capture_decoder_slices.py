#!/usr/bin/env python3
"""Disposable Rust + pinned physical-JVM capture producer for Q207 (`java/decoder-slices`).

Stages an isolated copy of `lib/` outside the checkout under `~/.cache/in-the-loop/lc-4-q207/`
(never on `/tmp`, never modifying `lib/` or Q178..Q182), compiles `DecoderSliceOracle.java` once
with the pinned JDK, runs the batched physical-JVM oracle (`1,179,648` 2-byte records + 18 targeted
4-byte records), and compiles four disposable Rust `merge_or_decode` probe variants:
  1. `unmodified-baseline`: 0-byte-modified `lib/src/bmc/decode.rs` and `shift_cells`,
  2. `instrumented-capture`: read-only observation counters in `Blaster::shift_cells` and
     `decode::write` proving symbolic selection and symbolic cursor conditional writes were
     exercised during real `Engine::decode_bytes` execution on `DecoderSliceOracle.class`,
  3. `fault-overread-continuation`: disposable mutation in `decode.rs` omitting `active.get(at)`
     from `prefix`, consuming a continuation byte outside a truncated slice,
  4. `fault-ascii-latin1`: disposable mutation in `decode.rs` mapping `US_ASCII` bytes > 127 to
     Latin-1 `zext(v, 16)` instead of `U+FFFD`.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import selectors
import shutil
import stat
import subprocess
import sys
import time
import tomllib
from typing import Any

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
LIB_DIR = REPO_ROOT / "lib"

SPEC_SCHEMA = "decoder-slices-spec/v1"
CAPTURE_2BYTE_SCHEMA = "decoder-slices-2byte-capture/v1"
CAPTURE_4BYTE_SCHEMA = "decoder-slices-4byte-capture/v1"
CAPTURE_FAULT_SCHEMA = "decoder-slices-fault-capture/v1"

Q179_VERIFIER_REL = "verification/experiments/deferred-queries/verify_deferred.py"
Q179_LANDED_COMMIT = "a04e8f0210458910c18e57bddc6a3bb25ca85389"
Q118_README_REL = "verification/experiments/lean-trial-jvm/README.md"

CORE_SOURCE_FILES = (
    "lib/Cargo.toml",
    "lib/Cargo.lock",
    "lib/src/bmc/decode.rs",
    "lib/src/bmc/bytes.rs",
    "lib/src/bmc/bits.rs",
    "lib/src/bmc/mod.rs",
    "lib/src/bmc/strings.rs",
    "lib/src/bmc/throwables.rs",
    "lib/src/interp/natives.rs",
    "verification/experiments/decoder-slices/DecoderSliceOracle.java",
)

CORE_GIT_OBJECTS = (
    "lib/src",
    "lib/Cargo.toml",
    "lib/Cargo.lock",
    "lib/src/bmc/decode.rs",
    "lib/src/bmc/bytes.rs",
    "lib/src/bmc/bits.rs",
    "lib/src/bmc/mod.rs",
)

_DIRECT_INCLUDE_RE = re.compile(r'include_(?:bytes|str)!\(\s*"([^"]+)"\s*\)')
_MODEL_MACRO_RE = re.compile(
    r'\bmodel!\(\s*(?:(?:jbmc|checker)\s+)?"[^"]+"\s*,\s*"[^"]+"\s*,\s*"([^"]+)"'
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def canonical_json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def git_object_sha1_pure(root: Path, rel: str) -> str:
    target = root / rel if rel else root
    if not target.exists():
        raise FileNotFoundError(rel)
    if not target.is_dir():
        st = os.lstat(target)
        raw = os.readlink(target).encode("utf-8") if stat.S_ISLNK(st.st_mode) else target.read_bytes()
        return hashlib.sha1(f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()
    entries: list[tuple[bytes, bytes]] = []
    for child in target.iterdir():
        child_rel = f"{rel}/{child.name}" if rel else child.name
        child_hex = git_object_sha1_pure(root, child_rel)
        if child.is_dir():
            mode = "40000"
            skey = f"{child.name}/".encode("utf-8")
        else:
            cst = os.lstat(child)
            mode = "120000" if stat.S_ISLNK(cst.st_mode) else ("100755" if (cst.st_mode & stat.S_IXUSR) else "100644")
            skey = child.name.encode("utf-8")
        entries.append((skey, f"{mode} {child.name}\0".encode("utf-8") + bytes.fromhex(child_hex)))
    entries.sort(key=lambda item: item[0])
    body = b"".join(rec for _, rec in entries)
    return hashlib.sha1(f"tree {len(body)}\0".encode("ascii") + body).hexdigest()


def discover_crate_compilation_unit(repo_root: Path) -> dict[str, Any]:
    if str(repo_root / "lib/tools") not in sys.path:
        sys.path.insert(0, str(repo_root / "lib/tools"))
    import cost_inventory  # noqa: PLC0415

    cargo_toml = tomllib.loads((repo_root / "lib/Cargo.toml").read_text(encoding="utf-8"))
    lib_entry = "lib/" + cargo_toml.get("lib", {}).get("path", "src/lib.rs")
    bin_entries = ["lib/" + b["path"] for b in cargo_toml.get("bin", []) if "path" in b]

    seen_rs: set[str] = set()

    def resolve_child(parent_rel: str, inline_path: tuple[str, ...], mod_name: str) -> str:
        p = Path(parent_rel)
        base_dir = p.parent if p.name in ("lib.rs", "main.rs", "mod.rs") else p.parent / p.stem
        for seg in inline_path:
            base_dir = base_dir / seg
        for cand in ((base_dir / f"{mod_name}.rs").as_posix(), (base_dir / mod_name / "mod.rs").as_posix()):
            if (repo_root / cand).is_file():
                return cand
        raise FileNotFoundError(f"missing Rust module {mod_name} under {parent_rel}")

    def walk_mod(file_rel: str) -> None:
        if file_rel in seen_rs:
            return
        seen_rs.add(file_rel)
        src = (repo_root / file_rel).read_text(encoding="utf-8")
        for item in cost_inventory.rust_items(src):
            if "mod" in item:
                walk_mod(resolve_child(file_rel, tuple(item["path"]), item["mod"]))

    walk_mod(lib_entry)
    for b_rel in bin_entries:
        walk_mod(b_rel)

    embedded: set[str] = set()
    for rs_rel in sorted(seen_rs):
        no_comments = cost_inventory.blank((repo_root / rs_rel).read_text(encoding="utf-8"), strings=False)
        parent_parts = list(Path(rs_rel).parent.parts)
        for inc in _DIRECT_INCLUDE_RE.findall(no_comments):
            parts = list(parent_parts)
            for seg in Path(inc).parts:
                if seg in ("", "."):
                    continue
                if seg == "..":
                    parts.pop()
                else:
                    parts.append(seg)
            embedded.add("/".join(parts))
        if Path(rs_rel).name == "models.rs":
            for cls_rel in _MODEL_MACRO_RE.findall(no_comments):
                embedded.add(f"lib/models/classes/{cls_rel}")

    all_files = sorted(seen_rs | embedded | {"lib/Cargo.toml", "lib/Cargo.lock"})
    manifest_h = hashlib.sha256()
    for rel in all_files:
        manifest_h.update(f"{rel}\0{sha256_file(repo_root / rel)}\n".encode("utf-8"))

    return {
        "rustModuleCount": len(seen_rs),
        "embeddedAssetCount": len(embedded),
        "totalFileCount": len(all_files),
        "manifestSha256": manifest_h.hexdigest(),
    }


def default_scratch_root() -> Path:
    env_tmp = os.environ.get("TMPDIR", "").strip()
    if env_tmp:
        p = Path(env_tmp).resolve()
        if not str(p).startswith("/tmp") and not p.is_relative_to(REPO_ROOT):
            return p / "lc-4-q207"
    return Path.home() / ".cache" / "in-the-loop" / "lc-4-q207"


def resolve_pinned_jdk() -> tuple[Path, Path, str, dict[str, dict[str, Any]]]:
    java_bin = shutil.which("java")
    javac_bin = shutil.which("javac")
    if not java_bin or not javac_bin:
        raise RuntimeError("missing physical java or javac on PATH; refusing to substitute a non-JVM oracle")
    java_real = Path(java_bin).resolve()
    javac_real = Path(javac_bin).resolve()
    jdk_home = java_real.parent.parent
    javac_ver = subprocess.check_output([str(javac_real), "-version"], stderr=subprocess.STDOUT, text=True).strip()

    runtime_pins: dict[str, dict[str, Any]] = {}
    for key, path in (
        ("javaExecutable", java_real),
        ("javacExecutable", javac_real),
        ("libModulesImage", jdk_home / "lib" / "modules"),
        ("libjvmSo", jdk_home / "lib" / "server" / "libjvm.so"),
        ("releaseFile", jdk_home / "release"),
    ):
        if not path.is_file():
            raise RuntimeError(f"missing required physical JDK runtime file {key} at {path}")
        runtime_pins[key] = {
            "relativeToJavaHome": path.relative_to(jdk_home).as_posix() if path.is_relative_to(jdk_home) else str(path),
            "bytes": path.stat().st_size,
            "sha256": sha256_file(path),
        }
    return java_real, javac_real, javac_ver, runtime_pins


def inspect_toolchain_and_workspace(repo_root: Path) -> dict[str, Any]:
    head_rev = subprocess.check_output(
        ["jj", "--no-pager", "--ignore-working-copy", "-R", str(repo_root), "log", "-r", "@-", "--no-graph", "-T", "commit_id"],
        text=True,
    ).strip()
    rustc_ver = subprocess.check_output(["rustc", "--version"], text=True).strip()
    cargo_ver = subprocess.check_output(["cargo", "--version"], text=True).strip()
    java_real, javac_real, javac_ver, jdk_runtime_pins = resolve_pinned_jdk()

    core_pins: dict[str, dict[str, str]] = {}
    for rel in CORE_SOURCE_FILES:
        core_pins[rel] = {
            "sha256": sha256_file(repo_root / rel),
            "gitSha1": git_object_sha1_pure(repo_root, rel),
        }
    git_objects: dict[str, str] = {}
    for rel in CORE_GIT_OBJECTS:
        git_objects[rel] = git_object_sha1_pure(repo_root, rel)

    cargo_toml = tomllib.loads((repo_root / "lib/Cargo.toml").read_text(encoding="utf-8"))
    test_fast_profile = (cargo_toml.get("profile") or {}).get("test-fast") or {}
    cargo_lock = tomllib.loads((repo_root / "lib/Cargo.lock").read_text(encoding="utf-8"))
    cadical_entries = [p for p in cargo_lock.get("package", []) if p.get("name") == "cadical"]
    if len(cadical_entries) != 1:
        raise RuntimeError(f"expected unique cadical package in Cargo.lock, found {len(cadical_entries)}")
    cadical_pkg = cadical_entries[0]

    crate_unit = discover_crate_compilation_unit(repo_root)

    return {
        "workspaceBaseRevision": head_rev,
        "rustcVersion": rustc_ver,
        "cargoVersion": cargo_ver,
        "pythonVersion": f"Python {platform.python_version()}",
        "javacVersion": javac_ver,
        "javaExecutable": str(java_real),
        "javacExecutable": str(javac_real),
        "jdkRuntimeArtifactPins": jdk_runtime_pins,
        "coreSourcePins": core_pins,
        "coreGitObjects": git_objects,
        "crateCompilationUnit": crate_unit,
        "cadicalLock": {
            "name": cadical_pkg["name"],
            "version": cadical_pkg["version"],
            "source": cadical_pkg.get("source"),
            "checksum": cadical_pkg.get("checksum"),
            "dependencies": list(cadical_pkg.get("dependencies", [])),
        },
        "cargoProfile": {
            "name": "test-fast",
            "settings": test_fast_profile,
            "offline": True,
        },
    }


DECODE_BITS_INSPECT_RS = r'''//! Read-only inspector and symbolic selection/write trace counters for Q207 (`java/decoder-slices`).
#![allow(dead_code)]

use std::cell::RefCell;
use super::{is_const, Blaster, Def, Lit};

#[derive(Default, Clone)]
pub(in super::super) struct SymbolicDecodeCounters {
    pub enabled: bool,
    pub shift_cells_calls: u64,
    pub shift_cells_symbolic_bit_steps: u64,
    pub shift_cells_const_bit_steps: u64,
    pub shift_cells_ite_cell_updates: u64,
    pub write_constant_cursor_calls: u64,
    pub write_symbolic_cursor_calls: u64,
    pub write_symbolic_store_ite_cells: u64,
}

thread_local! {
    static COUNTERS: RefCell<SymbolicDecodeCounters> = RefCell::new(SymbolicDecodeCounters::default());
}

pub(in super::super) fn reset_counters(enabled: bool) {
    COUNTERS.with(|c| {
        *c.borrow_mut() = SymbolicDecodeCounters {
            enabled,
            ..SymbolicDecodeCounters::default()
        };
    });
}

pub(in super::super) fn take_counters() -> SymbolicDecodeCounters {
    COUNTERS.with(|c| c.borrow().clone())
}

pub(super) fn record_shift_cells_enter() {
    COUNTERS.with(|c| {
        let mut st = c.borrow_mut();
        if st.enabled {
            st.shift_cells_calls += 1;
        }
    });
}

pub(super) fn record_shift_cells_bit(bit: Lit, cell_count: usize) {
    COUNTERS.with(|c| {
        let mut st = c.borrow_mut();
        if !st.enabled {
            return;
        }
        if is_const(bit) {
            st.shift_cells_const_bit_steps += 1;
        } else {
            st.shift_cells_symbolic_bit_steps += 1;
            st.shift_cells_ite_cell_updates += cell_count as u64;
        }
    });
}

pub(in super::super) fn record_write_branch(is_symbolic_cursor: bool, cell_count: usize) {
    COUNTERS.with(|c| {
        let mut st = c.borrow_mut();
        if !st.enabled {
            return;
        }
        if is_symbolic_cursor {
            st.write_symbolic_cursor_calls += 1;
            st.write_symbolic_store_ite_cells += cell_count as u64;
        } else {
            st.write_constant_cursor_calls += 1;
        }
    });
}

pub(in super::super) fn defs_of(b: &Blaster) -> &[Def] {
    &b.defs
}
'''

DECODE_PROBE_RS_TEMPLATE = r'''//! Disposable symbolic slice-and-decode probe inside `crate::bmc` (Q207).
#![allow(unused_imports)]
//!
//! Executes the EXACT compiled `DecoderSliceOracle.class` methods (`slice2Utf8`, `slice2UsAscii`,
//! `slice2Iso88591`, `slice2Utf16`, `slice4Utf8`) through production `Engine` bytecode stepping
//! (`invokespecial java/lang/String.<init>([BIILjava/nio/charset/Charset;)V` -> `Engine::decode_bytes`
//! -> `Blaster::shift_cells` -> `decode::decode` -> `decode::write`) and exports the emitted Boolean
//! gate DAG, parameter-variable mapping, valid/exception branch conditions, and UTF-16 output `Array`.

use std::collections::{BTreeMap, HashMap};
use std::path::Path as FsPath;
use std::rc::Rc;
use std::time::{Duration, Instant};
use serde_json::{json, Value};

use super::*;
use super::bits::{decode_bits_inspect, Bits, Blaster, Def, Model, TRUE};
use crate::classfile::{MethodDescriptor, Type};
use crate::classpath::ClassPath;
use crate::digest::sha256_hex;
use crate::Verdict;

pub const VARIANT_NAME: &str = "__VARIANT_NAME__";
pub const PROBE_BUNDLE_SHA256: &str = "__PROBE_BUNDLE_SHA256__";
pub const COMPILED_DECODE_BYTES: &[u8] = include_bytes!("decode.rs");
pub const COMPILED_BITS_BYTES: &[u8] = include_bytes!("bits.rs");
pub const COMPILED_MOD_BYTES: &[u8] = include_bytes!("mod.rs");

fn make_standalone_engine<'a>(cp: &'a ClassPath, options: &Options) -> Engine<'a> {
    let started = Instant::now();
    let solver = (options.solver)();
    let mut b = Blaster::over(solver, None);
    b.defer();
    Engine {
        scope: options.scope.clone(),
        cp,
        b,
        codes: HashMap::new(),
        pending: Vec::new(),
        deferred: Vec::new(),
        waiting: BTreeMap::new(),
        merges: 0,
        merge_after: options.merge_after,
        merge_heaps_after: options.merge_heaps_after,
        aside: 0,
        invariants: options.invariants && !matches!(options.past, Past::GivenUp(_)),
        loops_at_once: options.invariants,
        past: options.past.clone(),
        unwind: options.unwind,
        started,
        deadline: started + Duration::from_secs(60),
        witness_budget: None,
        assertions: Vec::new(),
        awaiting: None,
        late: Default::default(),
        max_paths: options.max_paths,
        paths: 0,
        params: Vec::new(),
        arrays: Vec::new(),
        texts: Vec::new(),
        pieces: HashMap::new(),
        fronts: HashMap::new(),
        lays: HashMap::new(),
        searches: 0,
        laid: HashMap::new(),
        string_arrays: Vec::new(),
        object_arrays: Vec::new(),
        assumed: Default::default(),
        trig_brackets: HashMap::new(),
        reciprocals: 0,
        reciprocals_proved: 0,
        quotients: 0,
        common_divisors: 0,
        odd_parts: 0,
        by_few: HashMap::new(),
        one_of: HashMap::new(),
        rounds: Default::default(),
        read_backs: 0,
        read_backs_proved: 0,
        assumption_ids: Default::default(),
        loops: Default::default(),
        relations: Default::default(),
        large_arrays: Default::default(),
        exhausted: Default::default(),
        met_exactly: Default::default(),
        ended_past: false,
        known_loops: Default::default(),
        measured: Default::default(),
        field_handles: Vec::new(),
        ties: Default::default(),
        indexed: None,
        guided: None,
        leaving: None,
        differed: Vec::new(),
        compared: Vec::new(),
        choices: Vec::new(),
        max_array_length: if options.max_array_length > MOST_CELLS { FEW_CELLS } else { options.max_array_length },
        any_length: options.max_array_length > MOST_CELLS,
        stage_lits: vec![None; STAGES.len()],
        gap_mode: options.gaps,
        met: BTreeMap::new(),
        contracts: options.contracts.clone(),
        summaries: options.summaries.clone(),
        pure: options.pure.clone(),
        own_induction: options.own_induction,
        frame: options.frame.clone(),
        closed_frame: options.closed_frame,
        effects: options.effects.clone(),
        stand_ins: options.stand_ins.clone(),
        applied: BTreeMap::new(),
        hides: HashMap::new(),
        supers: HashMap::new(),
        runs: HashMap::new(),
        observed: options.observed.clone(),
        default_charset: None,
        default_encoder: None,
        previous: options.previous.clone(),
        calls_as_one_function: options.calls_as_one_function,
        cycles: options.cycles.clone(),
        repeats: options.repeats,
        dividends: Vec::new(),
        divided: Default::default(),
        part: options.part.clone(),
        small: Vec::new(),
        integer_cache: None,
        decoding: Duration::ZERO,
        witness: Duration::ZERO,
    }
}

fn serialize_defs(b: &Blaster) -> (i32, Vec<Value>) {
    let defs = decode_bits_inspect::defs_of(b);
    let max_var = (defs.len() - 1) as i32;
    let mut gates_json: Vec<Value> = Vec::new();
    for (v, def) in defs.iter().enumerate().skip(2) {
        match *def {
            Def::Input => {}
            Def::And(a, y) => gates_json.push(json!([v as i32, "and", a, y])),
            Def::Xor(x, y) => gates_json.push(json!([v as i32, "xor", x, y])),
            Def::Ite(c, a, y) => gates_json.push(json!([v as i32, "ite", c, a, y])),
            Def::Lazy(_) | Def::Word(_) | Def::Read(_) => {
                panic!("unexpected non-boolean gate in Q207 decoder-slices probe");
            }
        }
    }
    (max_var, gates_json)
}

fn run_symbolic_oracle_method(
    cp: &ClassPath,
    method_name: &str,
    descriptor_str: &str,
    param_names: &[&str],
) -> Result<Value, String> {
    decode_bits_inspect::reset_counters(true);
    let options = Options::default();
    let mut engine = make_standalone_engine(cp, &options);

    let oracle_cf = cp
        .bytecode("DecoderSliceOracle")
        .map_err(|e| format!("bytecode err: {e}"))?
        .ok_or_else(|| "missing DecoderSliceOracle on ClassPath".to_string())?;
    let parsed_desc = MethodDescriptor::parse(descriptor_str).map_err(|e| format!("bad desc: {e}"))?;
    assert_eq!(parsed_desc.params.len(), param_names.len());

    let mut locals: Vec<Option<Val>> = Vec::new();
    let mut input_map: Vec<Value> = Vec::new();
    let mut verified_params: Vec<Value> = Vec::new();

    for (slot_idx, (t, &pname)) in parsed_desc.params.iter().zip(param_names.iter()).enumerate() {
        let (raw_vars, word_bits, kind_str) = match t {
            Type::Byte => {
                let small = engine.b.fresh(8);
                let sext32 = engine.b.sext(&small, 32);
                (small, sext32, "u8_or_i8_byte")
            }
            Type::Int => {
                let full32 = engine.b.fresh(32);
                (full32.clone(), full32, "i32")
            }
            other => panic!("unexpected parameter type {other:?}"),
        };
        let defs = decode_bits_inspect::defs_of(&engine.b);
        let all_def_input = raw_vars
            .iter()
            .all(|&v| v >= 2 && (v as usize) < defs.len() && matches!(defs[v as usize], Def::Input));
        assert!(all_def_input, "expected Def::Input for all allocated parameter bits");

        engine.params.push((slot_idx as u32, t.clone(), word_bits.clone()));
        locals.push(Some(Val::I(word_bits.clone())));
        input_map.push(json!({
            "name": pname,
            "kind": kind_str,
            "bits": raw_vars.len(),
            "vars": raw_vars,
        }));
        verified_params.push(json!({
            "slot": slot_idx,
            "name": pname,
            "javaType": format!("{t:?}"),
            "rawVars": raw_vars,
            "wordWidth": word_bits.len(),
            "allBitsAreDefInput": all_def_input,
        }));
    }

    let decoded = engine
        .code(&oracle_cf, method_name, descriptor_str)
        .map_err(|s| stop_text(&s))?;
    locals.resize(decoded.max_locals.max(locals.len()), None);
    let frame = Frame::new(Rc::clone(&oracle_cf), method_name.into(), decoded, locals);
    let initial_path = Path {
        frames: vec![frame],
        cond: Vec::new(),
        models: vec![Model::default()],
        undecided: false,
        resumed: false,
        objects: Vec::new(),
        literals: BTreeMap::new(),
        classes: BTreeMap::new(),
        unheld_statics: Default::default(),
        statics: BTreeMap::new(),
        probing: None,
        due: None,
        loose: false,
        unbound_platform_value: None,
        summarized: Default::default(),
        calls: Default::default(),
        decided: Vec::new(),
        returned: false,
    };

    let mut worklist = vec![initial_path];
    let mut completed: Vec<(String, Path)> = Vec::new();
    while let Some(mut p) = worklist.pop() {
        loop {
            match engine.step(&mut p) {
                Ok(None) => {
                    while let Some(twin) = engine.pending.pop() {
                        worklist.push(twin);
                    }
                }
                Ok(Some(end)) => {
                    while let Some(twin) = engine.pending.pop() {
                        worklist.push(twin);
                    }
                    let tag = match end {
                        End::Returned => "Returned",
                        End::Infeasible => "Infeasible",
                        End::Violation(_, _) => "Violation",
                        End::Gap => "Gap",
                        End::Unwound(_) => "Unwound",
                        End::Parked | End::Back(_, _) | End::Left => "Other",
                    };
                    completed.push((tag.to_string(), p));
                    break;
                }
                Err(stop) => {
                    while let Some(twin) = engine.pending.pop() {
                        worklist.push(twin);
                    }
                    let msg = stop_text(&stop);
                    if msg.contains("StringIndexOutOfBoundsException") {
                        completed.push(("UncaughtSioobe".to_string(), p));
                        break;
                    }
                    return Err(msg);
                }
            }
        }
    }

    // Separate valid String-returning path from StringIndexOutOfBoundsException path:
    let mut valid_paths: Vec<&Path> = Vec::new();
    let mut sioobe_paths: Vec<&Path> = Vec::new();
    for (tag, p) in &completed {
        if tag == "Infeasible" {
            continue;
        }
        let has_sioobe = p
            .objects
            .iter()
            .any(|o| o.class == "java/lang/StringIndexOutOfBoundsException");
        let has_decoded_str = p
            .objects
            .iter()
            .any(|o| o.class == "java/lang/String" && o.array.is_some());
        if has_sioobe {
            sioobe_paths.push(p);
        } else if has_decoded_str && tag == "Returned" {
            valid_paths.push(p);
        } else {
            return Err(format!("unexpected completed path tag={tag}, objects={}", p.objects.len()));
        }
    }

    if valid_paths.len() != 1 || sioobe_paths.len() != 1 {
        return Err(format!(
            "expected exactly 1 valid String path and 1 SIOOBE path, got valid={} sioobe={}",
            valid_paths.len(),
            sioobe_paths.len()
        ));
    }

    let vp = valid_paths[0];
    let ep = sioobe_paths[0];
    let str_obj = vp
        .objects
        .iter()
        .find(|o| o.class == "java/lang/String" && o.array.is_some())
        .expect("decoded String object");
    let char_arr = str_obj.array.as_ref().expect("String char[] array");
    assert_eq!(char_arr.element, Type::Char);

    let counters = decode_bits_inspect::take_counters();
    let (max_var, gates) = serialize_defs(&engine.b);

    Ok(json!({
        "method": method_name,
        "descriptor": descriptor_str,
        "solverSignature": engine.b.solver_signature(),
        "inputMap": input_map,
        "verifiedEngineParams": verified_params,
        "validSliceCond": vp.cond,
        "sioobeCond": ep.cond,
        "decodedString": {
            "lengthBits": char_arr.length,
            "backingCellsCount": char_arr.cells.len(),
            "charCellsBits": char_arr.cells,
        },
        "symbolicExerciseCounters": {
            "shiftCellsCalls": counters.shift_cells_calls,
            "shiftCellsSymbolicBitSteps": counters.shift_cells_symbolic_bit_steps,
            "shiftCellsConstBitSteps": counters.shift_cells_const_bit_steps,
            "shiftCellsIteCellUpdates": counters.shift_cells_ite_cell_updates,
            "writeConstantCursorCalls": counters.write_constant_cursor_calls,
            "writeSymbolicCursorCalls": counters.write_symbolic_cursor_calls,
            "writeSymbolicStoreIteCells": counters.write_symbolic_store_ite_cells,
        },
        "gateGraph": {
            "maxVar": max_var,
            "trueLit": TRUE,
            "gates": gates,
        }
    }))
}

pub fn run_probe_command(mode: &str, class_dir: &FsPath) -> Value {
    let oracle_class_bytes = std::fs::read(class_dir.join("DecoderSliceOracle.class"))
        .expect("read compiled DecoderSliceOracle.class");
    let oracle_class_sha = sha256_hex(&oracle_class_bytes);

    let mut cp = ClassPath::new().with_default_jdk();
    cp.add(class_dir).expect("add class_dir to ClassPath");

    match mode {
        "two_byte_all" => {
            let mut by_charset = serde_json::Map::new();
            for (cs, mname) in [
                ("UTF_8", "slice2Utf8"),
                ("US_ASCII", "slice2UsAscii"),
                ("ISO_8859_1", "slice2Iso88591"),
            ] {
                let res = run_symbolic_oracle_method(
                    &cp,
                    mname,
                    "(BBII)Ljava/lang/String;",
                    &["b0", "b1", "off", "len"],
                )
                .unwrap_or_else(|e| panic!("failed {mname}: {e}"));
                by_charset.insert(cs.to_string(), res);
            }
            json!({
                "variant": VARIANT_NAME,
                "mode": mode,
                "probeBundleSha256": PROBE_BUNDLE_SHA256,
                "compiledDecodeSha256": sha256_hex(COMPILED_DECODE_BYTES),
                "compiledBitsSha256": sha256_hex(COMPILED_BITS_BYTES),
                "compiledModSha256": sha256_hex(COMPILED_MOD_BYTES),
                "oracleClassSha256": oracle_class_sha,
                "charsets": by_charset,
            })
        }
        "targeted_four_byte_and_boundary" => {
            let utf8_4 = run_symbolic_oracle_method(
                &cp,
                "slice4Utf8",
                "(BBBBII)Ljava/lang/String;",
                &["b0", "b1", "b2", "b3", "off", "len"],
            )
            .expect("slice4Utf8 symbolic run");

            let utf16_direct = run_symbolic_oracle_method(
                &cp,
                "slice2Utf16",
                "(BBII)Ljava/lang/String;",
                &["b0", "b1", "off", "len"],
            );
            let utf16_direct_err = match utf16_direct {
                Err(msg) => msg,
                Ok(v) => panic!("expected UTF_16 refusal, got {v}"),
            };

            let pub_out = check(&cp, "DecoderSliceOracle", "slice2Utf16", &Options::default())
                .expect("bmc::check slice2Utf16");
            let pub_verdict = match pub_out.verdict {
                Verdict::Verified => "Verified",
                Verdict::Violation => "Violation",
                Verdict::Unverifiable => "Unverifiable",
            };

            json!({
                "variant": VARIANT_NAME,
                "mode": mode,
                "probeBundleSha256": PROBE_BUNDLE_SHA256,
                "compiledDecodeSha256": sha256_hex(COMPILED_DECODE_BYTES),
                "compiledBitsSha256": sha256_hex(COMPILED_BITS_BYTES),
                "compiledModSha256": sha256_hex(COMPILED_MOD_BYTES),
                "oracleClassSha256": oracle_class_sha,
                "fourByteUtf8Symbolic": utf8_4,
                "utf16BoundaryRefusal": {
                    "directStepRefusal": utf16_direct_err,
                    "publicBmcCheckVerdict": pub_verdict,
                    "publicBmcCheckProblem": pub_out.problem,
                }
            })
        }
        "fault_utf8_only" => {
            let res = run_symbolic_oracle_method(
                &cp,
                "slice2Utf8",
                "(BBII)Ljava/lang/String;",
                &["b0", "b1", "off", "len"],
            )
            .expect("fault slice2Utf8");
            json!({
                "variant": VARIANT_NAME,
                "mode": mode,
                "probeBundleSha256": PROBE_BUNDLE_SHA256,
                "compiledDecodeSha256": sha256_hex(COMPILED_DECODE_BYTES),
                "compiledBitsSha256": sha256_hex(COMPILED_BITS_BYTES),
                "compiledModSha256": sha256_hex(COMPILED_MOD_BYTES),
                "oracleClassSha256": oracle_class_sha,
                "charset": "UTF_8",
                "symbolicCapture": res,
            })
        }
        "fault_ascii_only" => {
            let res = run_symbolic_oracle_method(
                &cp,
                "slice2UsAscii",
                "(BBII)Ljava/lang/String;",
                &["b0", "b1", "off", "len"],
            )
            .expect("fault slice2UsAscii");
            json!({
                "variant": VARIANT_NAME,
                "mode": mode,
                "probeBundleSha256": PROBE_BUNDLE_SHA256,
                "compiledDecodeSha256": sha256_hex(COMPILED_DECODE_BYTES),
                "compiledBitsSha256": sha256_hex(COMPILED_BITS_BYTES),
                "compiledModSha256": sha256_hex(COMPILED_MOD_BYTES),
                "oracleClassSha256": oracle_class_sha,
                "charset": "US_ASCII",
                "symbolicCapture": res,
            })
        }
        other => panic!("unknown probe mode {other:?}"),
    }
}
'''

PROBE_BIN_RS = r'''//! Standalone disposable Q207 decoder-slices probe binary.
use std::env;
use std::path::Path;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() != 3 {
        eprintln!("usage: decoder_slices_probe MODE CLASS_DIR");
        std::process::exit(2);
    }
    let out = jvmcontract::bmc::decode_probe::run_probe_command(&args[1], Path::new(&args[2]));
    println!("{}", serde_json::to_string(&out).expect("serialize probe output"));
}
'''


def patch_bits_rs(original_text: str, variant: str) -> str:
    mod_needle = "mod cycles;\n"
    if original_text.count(mod_needle) != 1:
        raise RuntimeError("expected unique `mod cycles;` in lib/src/bmc/bits.rs")
    base = original_text.replace(mod_needle, "mod cycles;\npub mod decode_bits_inspect;\n", 1)
    if variant != "instrumented-capture":
        return base

    shift_needle = (
        "    pub(super) fn shift_cells(&mut self, cells: &[Bits], amount: &Bits, read_right: bool, pad: &Bits) -> Vec<Bits> {\n"
        "        let n = cells.len();\n"
        "        let mut values = cells.to_vec();\n"
        "        for (k, &bit) in amount.iter().enumerate() {\n"
        "            if bit == FALSE { continue; }\n"
        "            let distance = 1usize << k;\n"
        "            if distance >= n { break; }"
    )
    if base.count(shift_needle) != 1:
        raise RuntimeError("expected unique shift_cells header in lib/src/bmc/bits.rs")
    shift_repl = (
        "    pub(super) fn shift_cells(&mut self, cells: &[Bits], amount: &Bits, read_right: bool, pad: &Bits) -> Vec<Bits> {\n"
        "        decode_bits_inspect::record_shift_cells_enter();\n"
        "        let n = cells.len();\n"
        "        let mut values = cells.to_vec();\n"
        "        for (k, &bit) in amount.iter().enumerate() {\n"
        "            if bit == FALSE { continue; }\n"
        "            let distance = 1usize << k;\n"
        "            if distance >= n { break; }\n"
        "            decode_bits_inspect::record_shift_cells_bit(bit, n);"
    )
    return base.replace(shift_needle, shift_repl, 1)


def patch_decode_rs(original_text: str, variant: str) -> str:
    if variant == "unmodified-baseline":
        return original_text
    if variant == "instrumented-capture":
        write_needle = (
            "fn write(b: &mut Blaster, out: &mut [Bits], cursor: &mut Bits, enabled: Lit, value: &Bits) {\n"
            "    if enabled == FALSE { return; }\n"
            "    if let Some(k) = b.constant_value(cursor) {\n"
            "        if let Some(cell) = out.get_mut(k as usize) {\n"
            "            *cell = b.ite_bits(enabled, value, cell);\n"
            "        }\n"
            "    } else {"
        )
        if original_text.count(write_needle) != 1:
            raise RuntimeError("expected unique write() branch in lib/src/bmc/decode.rs")
        write_repl = (
            "fn write(b: &mut Blaster, out: &mut [Bits], cursor: &mut Bits, enabled: Lit, value: &Bits) {\n"
            "    if enabled == FALSE { return; }\n"
            "    if let Some(k) = b.constant_value(cursor) {\n"
            "        super::bits::decode_bits_inspect::record_write_branch(false, 1);\n"
            "        if let Some(cell) = out.get_mut(k as usize) {\n"
            "            *cell = b.ite_bits(enabled, value, cell);\n"
            "        }\n"
            "    } else {\n"
            "        super::bits::decode_bits_inspect::record_write_branch(true, out.len());"
        )
        return original_text.replace(write_needle, write_repl, 1)
    if variant == "fault-overread-continuation":
        fault_needle = "prefix = b.all(&[prefix, v[7], -v[6], active.get(at).copied().unwrap_or(FALSE)]);"
        if original_text.count(fault_needle) != 1:
            raise RuntimeError("expected unique continuation prefix line in lib/src/bmc/decode.rs")
        # Planted fault 1: omit `active.get(at)` slice-end check whenever `at < bytes.len()`, consuming a
        # continuation byte from the backing array outside a truncated slice!
        fault_repl = (
            "let in_backing = if at < bytes.len() { TRUE } else { FALSE };\n"
            "            prefix = b.all(&[prefix, v[7], -v[6], in_backing]);"
        )
        return original_text.replace(fault_needle, fault_repl, 1)
    if variant == "fault-ascii-latin1":
        fault_needle = 'if charset == "US_ASCII" { b.ite_bits(v[7], &replacement, &unit) } else { unit }'
        if original_text.count(fault_needle) != 1:
            raise RuntimeError("expected unique US_ASCII replacement line in lib/src/bmc/decode.rs")
        # Planted fault 2: map bytes > 127 in US_ASCII to Latin-1 values instead of U+FFFD!
        return original_text.replace(fault_needle, "unit", 1)
    raise ValueError(f"unknown variant {variant!r}")


def run_measured_subprocess(cmd: list[str], *, cwd: Path, env: dict[str, str]) -> dict[str, Any]:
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


class DisposableDecoderPool:
    """Manages compiled `DecoderSliceOracle.class`, JVM oracle runs, and disposable Rust probe binaries."""

    def __init__(self, scratch_root: Path | None = None, repo_root: Path = REPO_ROOT) -> None:
        self.repo_root = repo_root.resolve()
        self.lib_dir = self.repo_root / "lib"
        self.scratch_root = (scratch_root or default_scratch_root()).resolve()
        if str(self.scratch_root).startswith("/tmp") or self.scratch_root.is_relative_to(self.repo_root):
            raise ValueError(f"scratch_root {self.scratch_root} must stay off /tmp and outside checkout")
        self.work_dir = self.scratch_root / "work-lib"
        self.target_dir = self.scratch_root / "cargo-target"
        self.bin_cache = self.scratch_root / "bins"
        self.java_dir = self.scratch_root / "oracle-classes"
        self.tmp_dir = self.scratch_root / "tmp"
        for d in (self.scratch_root, self.target_dir, self.bin_cache, self.java_dir, self.tmp_dir):
            d.mkdir(parents=True, exist_ok=True)
        self._staged = False
        self._stamp_counter = time.time() + 2.0
        self.ws_info = inspect_toolchain_and_workspace(self.repo_root)
        self.build_metrics: dict[str, dict[str, Any]] = {}
        self.oracle_class_sha256: str | None = None
        self.javac_metrics: dict[str, Any] | None = None

    def compile_oracle_class(self) -> tuple[Path, str]:
        if self.oracle_class_sha256 is not None and (self.java_dir / "DecoderSliceOracle.class").is_file():
            return self.java_dir, self.oracle_class_sha256
        for f in self.java_dir.glob("*.class"):
            f.unlink()
        java_src = self.repo_root / "verification/experiments/decoder-slices/DecoderSliceOracle.java"
        env = os.environ.copy()
        env["TMPDIR"] = str(self.tmp_dir)
        metrics = run_measured_subprocess(
            [self.ws_info["javacExecutable"], "-proc:none", "-g", "-d", str(self.java_dir), str(java_src)],
            cwd=self.scratch_root,
            env=env,
        )
        cls_path = self.java_dir / "DecoderSliceOracle.class"
        if not cls_path.is_file():
            raise RuntimeError("javac did not emit DecoderSliceOracle.class")
        self.oracle_class_sha256 = sha256_file(cls_path)
        self.javac_metrics = {
            "wallMs": metrics["wallMs"],
            "peakRssKiB": metrics["peakRssKiB"],
            "oracleClassSha256": self.oracle_class_sha256,
            "oracleClassBytes": cls_path.stat().st_size,
        }
        return self.java_dir, self.oracle_class_sha256

    def run_jvm_exhaustive2(self, gz_out_path: Path) -> dict[str, Any]:
        cls_dir, disk_cls_sha = self.compile_oracle_class()
        raw_bin = self.tmp_dir / "jvm-ref-2byte.bin"
        meta_json = self.tmp_dir / "jvm-ref-2byte.meta.json"
        env = os.environ.copy()
        env["TMPDIR"] = str(self.tmp_dir)
        metrics = run_measured_subprocess(
            [
                self.ws_info["javaExecutable"],
                "-Xmx256m",
                "-cp",
                str(cls_dir),
                "DecoderSliceOracle",
                "exhaustive2",
                str(raw_bin),
                str(meta_json),
            ],
            cwd=self.scratch_root,
            env=env,
        )
        meta = json.loads(meta_json.read_text(encoding="utf-8"))
        raw_bytes = raw_bin.read_bytes()
        raw_bin.unlink(missing_ok=True)
        meta_json.unlink(missing_ok=True)

        if meta.get("loadedClassSha256") != disk_cls_sha:
            raise RuntimeError(
                f"JVM loaded DecoderSliceOracle.class {meta.get('loadedClassSha256')} != disk {disk_cls_sha}"
            )
        if (
            len(raw_bytes) != 1179648 * 8
            or meta.get("totalRecords") != 1179648
            or meta.get("recordStrideBytes") != 8
            or meta.get("callSiteOrdinalsVerifiedUnique") != 1179648
        ):
            raise RuntimeError("incomplete physical-JVM 2-byte exhaustive output")

        raw_sha256 = sha256_bytes(raw_bytes)
        compressed = gzip.compress(raw_bytes, compresslevel=9, mtime=0)
        gz_out_path.parent.mkdir(parents=True, exist_ok=True)
        gz_out_path.write_bytes(compressed)
        gz_sha256 = sha256_bytes(compressed)

        return {
            "jvmMetadata": meta,
            "rawBinaryBytes": len(raw_bytes),
            "rawBinarySha256": raw_sha256,
            "gzipPath": gz_out_path.relative_to(self.repo_root).as_posix()
            if gz_out_path.resolve().is_relative_to(self.repo_root)
            else str(gz_out_path),
            "gzipBytes": len(compressed),
            "gzipSha256": gz_sha256,
            "execMetrics": {
                "wallMs": metrics["wallMs"],
                "peakRssKiB": metrics["peakRssKiB"],
                "userCpuMs": metrics["userCpuMs"],
                "sysCpuMs": metrics["sysCpuMs"],
            },
        }

    def run_jvm_targeted4(self, cases: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        cls_dir, disk_cls_sha = self.compile_oracle_class()
        in_tsv = self.tmp_dir / "targeted4-in.tsv"
        out_tsv = self.tmp_dir / "targeted4-out.tsv"
        lines = []
        for c in cases:
            b_csv = ",".join(str(int(x)) for x in c["buffer"])
            lines.append(f"{c['caseId']}\t{c['charset']}\t{b_csv}\t{int(c['offset'])}\t{int(c['length'])}")
        in_tsv.write_text("\n".join(lines) + "\n", encoding="utf-8")

        env = os.environ.copy()
        env["TMPDIR"] = str(self.tmp_dir)
        metrics = run_measured_subprocess(
            [
                self.ws_info["javaExecutable"],
                "-Xmx256m",
                "-cp",
                str(cls_dir),
                "DecoderSliceOracle",
                "targeted4",
                str(in_tsv),
                str(out_tsv),
            ],
            cwd=self.scratch_root,
            env=env,
        )
        raw_out = out_tsv.read_text(encoding="utf-8").splitlines()
        in_tsv.unlink(missing_ok=True)
        out_tsv.unlink(missing_ok=True)

        if not raw_out or raw_out[0].strip() != f"#loadedClassSha256={disk_cls_sha}":
            raise RuntimeError("JVM targeted4 missing matching #loadedClassSha256 header")

        results: list[dict[str, Any]] = []
        for row in raw_out[1:]:
            if not row.strip():
                continue
            parts = row.split("\t")
            cid, status, slen_str = parts[0], parts[1], parts[2]
            units_str = parts[3] if len(parts) > 3 else ""
            units = [int(u) for u in units_str.split(",") if u]
            results.append(
                {
                    "caseId": cid,
                    "status": status,
                    "jvmLength": int(slen_str),
                    "jvmUnits": units,
                }
            )
        if len(results) != len(cases):
            raise RuntimeError(f"incomplete JVM targeted4 output ({len(results)} != {len(cases)})")
        return results, {
            "wallMs": metrics["wallMs"],
            "peakRssKiB": metrics["peakRssKiB"],
            "userCpuMs": metrics["userCpuMs"],
            "sysCpuMs": metrics["sysCpuMs"],
        }

    def _stage_base_copy(self) -> None:
        if self._staged and (self.work_dir / "Cargo.toml").exists():
            return
        if self.work_dir.exists():
            shutil.rmtree(self.work_dir)
        self.work_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(self.lib_dir / "Cargo.toml", self.work_dir / "Cargo.toml")
        shutil.copy2(self.lib_dir / "Cargo.lock", self.work_dir / "Cargo.lock")
        shutil.copytree(self.lib_dir / "src", self.work_dir / "src")
        shutil.copytree(self.lib_dir / "models", self.work_dir / "models")
        shutil.copytree(self.lib_dir / "solvers", self.work_dir / "solvers")

        mod_path = self.work_dir / "src/bmc/mod.rs"
        mod_path.write_text(mod_path.read_text(encoding="utf-8") + "\npub mod decode_probe;\n", encoding="utf-8")
        (self.work_dir / "src/bmc/bits/decode_bits_inspect.rs").write_text(DECODE_BITS_INSPECT_RS, encoding="utf-8")
        bin_dir = self.work_dir / "src/bin"
        bin_dir.mkdir(parents=True, exist_ok=True)
        (bin_dir / "decoder_slices_probe.rs").write_text(PROBE_BIN_RS, encoding="utf-8")
        self._staged = True

    def ensure_variant_binary(self, variant: str) -> tuple[Path, dict[str, Any]]:
        self._stage_base_copy()
        orig_bits = (self.lib_dir / "src/bmc/bits.rs").read_text(encoding="utf-8")
        orig_decode = (self.lib_dir / "src/bmc/decode.rs").read_text(encoding="utf-8")
        patched_bits = patch_bits_rs(orig_bits, variant)
        patched_decode = patch_decode_rs(orig_decode, variant)

        expected_bits_sha = sha256_bytes(patched_bits.encode("utf-8"))
        expected_decode_sha = sha256_bytes(patched_decode.encode("utf-8"))
        expected_mod_sha = sha256_file(self.work_dir / "src/bmc/mod.rs")
        expected_inspect_sha = sha256_bytes(DECODE_BITS_INSPECT_RS.encode("utf-8"))
        expected_bin_rs_sha = sha256_bytes(PROBE_BIN_RS.encode("utf-8"))

        bundle_h = hashlib.sha256()
        for piece in (
            variant.encode("utf-8"),
            self.ws_info["rustcVersion"].encode("utf-8"),
            self.ws_info["crateCompilationUnit"]["manifestSha256"].encode("utf-8"),
            patched_bits.encode("utf-8"),
            patched_decode.encode("utf-8"),
            DECODE_BITS_INSPECT_RS.encode("utf-8"),
            DECODE_PROBE_RS_TEMPLATE.encode("utf-8"),
            PROBE_BIN_RS.encode("utf-8"),
        ):
            bundle_h.update(len(piece).to_bytes(8, "little"))
            bundle_h.update(piece)
        bundle_sha = bundle_h.hexdigest()

        instantiated_probe_rs = DECODE_PROBE_RS_TEMPLATE.replace("__VARIANT_NAME__", variant).replace(
            "__PROBE_BUNDLE_SHA256__", bundle_sha
        )
        expected_probe_rs_sha = sha256_bytes(instantiated_probe_rs.encode("utf-8"))

        cached_exe = self.bin_cache / f"decoder_slices_probe-{variant}-{bundle_sha[:16]}"
        cached_meta = self.bin_cache / f"decoder_slices_probe-{variant}-{bundle_sha[:16]}.metrics.json"
        if cached_exe.exists():
            artifact_info = {
                "variant": variant,
                "generatedDecodeRsSha256": expected_decode_sha,
                "generatedBitsRsSha256": expected_bits_sha,
                "generatedModRsSha256": expected_mod_sha,
                "generatedDecodeBitsInspectRsSha256": expected_inspect_sha,
                "generatedDecodeProbeRsSha256": expected_probe_rs_sha,
                "generatedProbeBinRsSha256": expected_bin_rs_sha,
                "probeBundleSha256": bundle_sha,
                "compiledBinarySha256": sha256_file(cached_exe),
                "compiledBinaryBytes": cached_exe.stat().st_size,
            }
            if cached_meta.is_file():
                self.build_metrics[variant] = {
                    **json.loads(cached_meta.read_text(encoding="utf-8")),
                    **artifact_info,
                    "reusedCachedBinary": True,
                }
            else:
                self.build_metrics[variant] = {**artifact_info, "reusedCachedBinary": True}
            return cached_exe, artifact_info

        bits_path = self.work_dir / "src/bmc/bits.rs"
        decode_path = self.work_dir / "src/bmc/decode.rs"
        probe_path = self.work_dir / "src/bmc/decode_probe.rs"
        bits_path.write_text(patched_bits, encoding="utf-8")
        decode_path.write_text(patched_decode, encoding="utf-8")
        probe_path.write_text(instantiated_probe_rs, encoding="utf-8")

        self._stamp_counter = max(self._stamp_counter + 2.0, time.time() + 2.0)
        for p in (
            bits_path,
            decode_path,
            probe_path,
            self.work_dir / "src/bmc/mod.rs",
            self.work_dir / "src/bmc/bits/decode_bits_inspect.rs",
            self.work_dir / "src/bin/decoder_slices_probe.rs",
        ):
            os.utime(p, (self._stamp_counter, self._stamp_counter))

        env = os.environ.copy()
        env["CARGO_TARGET_DIR"] = str(self.target_dir)
        env["TMPDIR"] = str(self.tmp_dir)
        cargo_cmd = [
            "cargo",
            "build",
            "--offline",
            "--profile",
            "test-fast",
            "--bin",
            "decoder_slices_probe",
        ]
        cmd = (
            ["choom", "-n", "500", "--", "timeout", "300", *cargo_cmd]
            if shutil.which("choom") and shutil.which("timeout")
            else cargo_cmd
        )
        metrics = run_measured_subprocess(cmd, cwd=self.work_dir, env=env)
        built_exe = self.target_dir / "test-fast" / "decoder_slices_probe"
        if not built_exe.exists():
            raise RuntimeError(f"expected compiled binary at {built_exe}")
        shutil.copy2(built_exe, cached_exe)

        artifact_info = {
            "variant": variant,
            "generatedDecodeRsSha256": expected_decode_sha,
            "generatedBitsRsSha256": expected_bits_sha,
            "generatedModRsSha256": expected_mod_sha,
            "generatedDecodeBitsInspectRsSha256": expected_inspect_sha,
            "generatedDecodeProbeRsSha256": expected_probe_rs_sha,
            "generatedProbeBinRsSha256": expected_bin_rs_sha,
            "probeBundleSha256": bundle_sha,
            "compiledBinarySha256": sha256_file(cached_exe),
            "compiledBinaryBytes": cached_exe.stat().st_size,
        }
        self.build_metrics[variant] = {
            "wallMs": metrics["wallMs"],
            "peakRssKiB": metrics["peakRssKiB"],
            "userCpuMs": metrics["userCpuMs"],
            "sysCpuMs": metrics["sysCpuMs"],
            **artifact_info,
        }
        cached_meta.write_text(json.dumps(self.build_metrics[variant], indent=2) + "\n", encoding="utf-8")
        return cached_exe, artifact_info

    def run_rust_probe(self, variant: str, mode: str) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
        cls_dir, disk_cls_sha = self.compile_oracle_class()
        exe, artifact_info = self.ensure_variant_binary(variant)
        env = os.environ.copy()
        env["TMPDIR"] = str(self.tmp_dir)
        metrics = run_measured_subprocess([str(exe), mode, str(cls_dir)], cwd=self.scratch_root, env=env)
        payload = json.loads(metrics["stdout"])
        if (
            payload.get("variant") != variant
            or payload.get("oracleClassSha256") != disk_cls_sha
            or payload.get("compiledDecodeSha256") != artifact_info["generatedDecodeRsSha256"]
            or payload.get("compiledBitsSha256") != artifact_info["generatedBitsRsSha256"]
            or payload.get("compiledModSha256") != artifact_info["generatedModRsSha256"]
        ):
            raise RuntimeError(f"probe binary digest mismatch for {variant} / {mode}")
        exec_metrics = {
            "wallMs": metrics["wallMs"],
            "peakRssKiB": metrics["peakRssKiB"],
            "userCpuMs": metrics["userCpuMs"],
            "sysCpuMs": metrics["sysCpuMs"],
        }
        return payload, exec_metrics, artifact_info


def _common_provenance(
    pool: DisposableDecoderPool,
    *,
    jvm_meta: dict[str, Any],
    base_art: dict[str, Any],
    inst_art: dict[str, Any],
    parity_ok: bool,
    solver_sig: str,
) -> dict[str, Any]:
    ws = pool.ws_info
    return {
        "workspaceBaseRevision": ws["workspaceBaseRevision"],
        "coreSourcePins": ws["coreSourcePins"],
        "coreGitObjects": ws["coreGitObjects"],
        "crateCompilationUnit": ws["crateCompilationUnit"],
        "linkedSolver": {
            "cargoLock": ws["cadicalLock"],
            "runtimeSignature": solver_sig,
        },
        "pinnedPhysicalJvm": {
            "javaExecutable": ws["javaExecutable"],
            "javacExecutable": ws["javacExecutable"],
            "javacVersion": ws["javacVersion"],
            "javaVersion": jvm_meta["javaVersion"],
            "javaRuntimeVersion": jvm_meta["javaRuntimeVersion"],
            "javaVmName": jvm_meta["javaVmName"],
            "javaVendor": jvm_meta["javaVendor"],
            "javaHome": jvm_meta["javaHome"],
            "oracleClassSha256": jvm_meta["loadedClassSha256"],
            "verifiedViaGetResourceAsStream": True,
            "runtimeArtifactPins": ws["jdkRuntimeArtifactPins"],
        },
        "toolIdentities": {
            "rustcVersion": ws["rustcVersion"],
            "cargoVersion": ws["cargoVersion"],
            "pythonVersion": ws["pythonVersion"],
            "cargoProfile": ws["cargoProfile"],
        },
        "captureChanges": {
            "producerScriptPath": "verification/experiments/decoder-slices/capture_decoder_slices.py",
            "producerScriptSha256": sha256_file(Path(__file__).resolve()),
            "disposableVariantArtifacts": {
                "unmodifiedBaseline": base_art,
                "instrumentedCapture": inst_art,
            },
            "uninstrumentedBaselineParity": {
                "verified": parity_ok,
                "unmodifiedDecodeRsSha256": base_art["generatedDecodeRsSha256"],
                "instrumentedDecodeRsSha256": inst_art["generatedDecodeRsSha256"],
                "zeroGateOrOutputDrift": parity_ok,
            },
        },
        "referencePrecedents": {
            "q179DeferredQueriesVerifier": {
                "landedCommit": Q179_LANDED_COMMIT,
                "path": Q179_VERIFIER_REL,
                "sha256": sha256_file(pool.repo_root / Q179_VERIFIER_REL),
            },
            "q118LeanTrialJvmReadme": {
                "path": Q118_README_REL,
                "sha256": sha256_file(pool.repo_root / Q118_README_REL),
            },
        },
        "reopeningTriggers": [
            "Any SHA-256 change to `lib/src/bmc/decode.rs`, `lib/src/bmc/bits.rs` (`shift_cells`), `lib/src/bmc/bytes.rs`, `lib/src/bmc/mod.rs`, or `DecoderSliceOracle.java` reopens the 1,179,648-case comparison.",
            "Any change to `crateCompilationUnit.manifestSha256`, `lib/Cargo.toml`, `lib/Cargo.lock`, `rustcVersion`, or the pinned physical JDK reopens capture generation.",
        ],
    }


def generate_all_artifacts(
    spec_path: Path,
    captures_dir: Path,
    *,
    pool: DisposableDecoderPool,
) -> dict[str, Any]:
    raw_spec_bytes = spec_path.read_bytes()
    spec = json.loads(raw_spec_bytes.decode("utf-8"))
    if spec.get("schema") != SPEC_SCHEMA:
        raise ValueError(f"expected {SPEC_SCHEMA!r}")

    captures_dir.mkdir(parents=True, exist_ok=True)
    gz_ref_path = captures_dir / "jvm-reference-2byte.bin.gz"
    jvm_2byte = pool.run_jvm_exhaustive2(gz_ref_path)
    jvm_4byte_rows, jvm_4byte_metrics = pool.run_jvm_targeted4(spec["targetedLongerFourByteCases"])

    # 1. Run 2-byte symbolic production capture on both `unmodified-baseline` and `instrumented-capture`:
    base_2, base_2_exec, base_art = pool.run_rust_probe("unmodified-baseline", "two_byte_all")
    inst_2, inst_2_exec, inst_art = pool.run_rust_probe("instrumented-capture", "two_byte_all")

    for cs in ("UTF_8", "US_ASCII", "ISO_8859_1"):
        b_cs = base_2["charsets"][cs]
        i_cs = inst_2["charsets"][cs]
        for k in ("inputMap", "verifiedEngineParams", "validSliceCond", "sioobeCond", "decodedString", "gateGraph"):
            if b_cs[k] != i_cs[k]:
                raise RuntimeError(f"uninstrumented vs instrumented 2-byte drift on {cs}.{k}")

    solver_sig = inst_2["charsets"]["UTF_8"]["solverSignature"]
    prov = _common_provenance(
        pool,
        jvm_meta=jvm_2byte["jvmMetadata"],
        base_art=base_art,
        inst_art=inst_art,
        parity_ok=True,
        solver_sig=solver_sig,
    )
    spec_binding = {
        "specId": spec["specId"],
        "specPath": spec_path.relative_to(pool.repo_root).as_posix()
        if spec_path.resolve().is_relative_to(pool.repo_root)
        else str(spec_path),
        "specFileSha256": sha256_bytes(raw_spec_bytes),
        "specCanonicalSha256": sha256_bytes(canonical_json_bytes(spec)),
    }

    prod_2byte_doc = {
        "schema": CAPTURE_2BYTE_SCHEMA,
        "captureId": "q207--production-2byte-exhaustive",
        "specBinding": spec_binding,
        "provenance": prov,
        "jvmReferenceTable": {
            "gzipPath": jvm_2byte["gzipPath"],
            "gzipSha256": jvm_2byte["gzipSha256"],
            "gzipBytes": jvm_2byte["gzipBytes"],
            "rawBinarySha256": jvm_2byte["rawBinarySha256"],
            "rawBinaryBytes": jvm_2byte["rawBinaryBytes"],
            "recordStrideBytes": 8,
            "callSiteOrdinalsVerifiedUnique": jvm_2byte["jvmMetadata"]["callSiteOrdinalsVerifiedUnique"],
            "totalRecords": 1179648,
            "perCharsetRecords": 393216,
            "illegalProbesThrewSioobe": jvm_2byte["jvmMetadata"]["illegalProbesThrewSioobe"],
        },
        "charsets": inst_2["charsets"],
    }
    prod_2byte_path = captures_dir / "production-2byte.capture.json"
    prod_2byte_path.write_text(json.dumps(prod_2byte_doc, indent=2) + "\n", encoding="utf-8")

    # 2. Run 4-byte targeted & UTF_16 engine-boundary refusal capture (parity-checked):
    base_4, base_4_exec, _ = pool.run_rust_probe("unmodified-baseline", "targeted_four_byte_and_boundary")
    inst_4, inst_4_exec, _ = pool.run_rust_probe("instrumented-capture", "targeted_four_byte_and_boundary")
    for k in ("inputMap", "verifiedEngineParams", "validSliceCond", "sioobeCond", "decodedString", "gateGraph"):
        if base_4["fourByteUtf8Symbolic"][k] != inst_4["fourByteUtf8Symbolic"][k]:
            raise RuntimeError(f"uninstrumented vs instrumented 4-byte drift on {k}")
    if base_4["utf16BoundaryRefusal"] != inst_4["utf16BoundaryRefusal"]:
        raise RuntimeError("uninstrumented vs instrumented UTF_16 boundary refusal drift")

    targeted_4byte_doc = {
        "schema": CAPTURE_4BYTE_SCHEMA,
        "captureId": "q207--targeted-4byte-and-boundary",
        "excludedFromTwoByteExhaustiveCount": True,
        "specBinding": spec_binding,
        "provenance": prov,
        "fourByteUtf8Symbolic": inst_4["fourByteUtf8Symbolic"],
        "jvmTargetedObservations": jvm_4byte_rows,
        "utf16BoundaryRefusal": inst_4["utf16BoundaryRefusal"],
    }
    targeted_4byte_path = captures_dir / "targeted-4byte-and-boundary.capture.json"
    targeted_4byte_path.write_text(json.dumps(targeted_4byte_doc, indent=2) + "\n", encoding="utf-8")

    # 3. Compile and run the two planted disposable Rust fault variants in scratch:
    fault_overread, fault_overread_exec, fault_overread_art = pool.run_rust_probe(
        "fault-overread-continuation", "fault_utf8_only"
    )
    fault_overread_doc = {
        "schema": CAPTURE_FAULT_SCHEMA,
        "captureId": "q207--fault-overread-continuation",
        "faultId": "overreadContinuationOutsideTruncatedSlice",
        "disposableOnly": True,
        "specBinding": spec_binding,
        "disposableArtifact": fault_overread_art,
        "oracleClassSha256": fault_overread["oracleClassSha256"],
        "charset": "UTF_8",
        "symbolicCapture": fault_overread["symbolicCapture"],
    }
    fault_overread_path = captures_dir / "fault-overread-continuation.capture.json"
    fault_overread_path.write_text(json.dumps(fault_overread_doc, indent=2) + "\n", encoding="utf-8")

    fault_ascii, fault_ascii_exec, fault_ascii_art = pool.run_rust_probe(
        "fault-ascii-latin1", "fault_ascii_only"
    )
    fault_ascii_doc = {
        "schema": CAPTURE_FAULT_SCHEMA,
        "captureId": "q207--fault-ascii-latin1",
        "faultId": "usAsciiHighBytesMappedToLatin1",
        "disposableOnly": True,
        "specBinding": spec_binding,
        "disposableArtifact": fault_ascii_art,
        "oracleClassSha256": fault_ascii["oracleClassSha256"],
        "charset": "US_ASCII",
        "symbolicCapture": fault_ascii["symbolicCapture"],
    }
    fault_ascii_path = captures_dir / "fault-ascii-latin1.capture.json"
    fault_ascii_path.write_text(json.dumps(fault_ascii_doc, indent=2) + "\n", encoding="utf-8")

    return {
        "javacMetrics": pool.javac_metrics,
        "jvmExhaustive2Metrics": jvm_2byte["execMetrics"],
        "jvmTargeted4Metrics": jvm_4byte_metrics,
        "rustProbeExecMetrics": {
            "twoByteBaseline": base_2_exec,
            "twoByteInstrumented": inst_2_exec,
            "fourByteBaseline": base_4_exec,
            "fourByteInstrumented": inst_4_exec,
            "faultOverreadContinuation": fault_overread_exec,
            "faultAsciiLatin1": fault_ascii_exec,
        },
        "disposableBuildMetrics": pool.build_metrics,
        "filesWritten": {
            "jvmReference2ByteGzip": str(gz_ref_path),
            "production2ByteCapture": str(prod_2byte_path),
            "targeted4ByteAndBoundaryCapture": str(targeted_4byte_path),
            "faultOverreadContinuationCapture": str(fault_overread_path),
            "faultAsciiLatin1Capture": str(fault_ascii_path),
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--spec",
        type=Path,
        default=HERE / "specs" / "decoder-slices-spec.json",
        help="Q207 specification JSON.",
    )
    parser.add_argument(
        "--captures-dir",
        type=Path,
        default=HERE / "captures",
        help="Directory to write capture artifacts.",
    )
    parser.add_argument("--scratch-dir", type=Path, default=None, help="Disposable scratch root off /tmp.")
    args = parser.parse_args(argv)

    pool = DisposableDecoderPool(scratch_root=args.scratch_dir)
    info = generate_all_artifacts(args.spec, args.captures_dir, pool=pool)
    print(json.dumps({"status": "captured", **info["filesWritten"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
