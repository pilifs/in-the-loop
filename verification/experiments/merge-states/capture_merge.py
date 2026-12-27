#!/usr/bin/env python3
"""Disposable Rust path-merge capture producer for `Engine::merge` and `Engine::absorb` (Q203).

Stages an isolated disposable copy of `lib/` outside the checkout under `${TMPDIR}/lc-4-q203/`
or `~/.cache/in-the-loop/lc-4-q203/` (never on `/tmp` and never modifying `lib/` or any prior
experiment folder), compiles both:
  1. `unmodified-baseline`: 0-byte-modified `Engine::run`, `Engine::merge`, and `Engine::absorb`
     in `lib/src/bmc/mod.rs` (appending only `pub mod merge_probe;` so the standalone binary can
     invoke `bmc::check` and `Engine::merge` untouched), and
  2. `instrumented-capture`: adds read-only join-arrival and same-shape `absorb` observation hooks
     inside `Engine::run` and `Engine::merge` without changing any merge condition, gate, or
     solving decision,

verifies exact parity between `unmodified-baseline` and `instrumented-capture`, and emits a
compact, self-contained `merge-states-capture/v1` JSON artifact containing the shared symbolic
input map, full pre-numbering Boolean gate DAG (`Input`, `And`, `Xor`, `Ite`), predecessor and
merged successor `Path` conditions, `decided` sets, range-fact additions/omissions, and observed
value tuples (signed 32-bit `Val::I`, signed 64-bit `Val::J`, known primitive `int[]` length &
cells, heap object fields, and symbolic reference `Choice` options).

Custom / Reviewer usage from private scratch:
  systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 choom -n 500 -- timeout 300 \
    python3 -B verification/experiments/merge-states/capture_merge.py \
      --spec verification/experiments/merge-states/specs/direct-two-stage.json \
      --out ~/.cache/in-the-loop/lc-4-q203/custom-merge.capture.json
"""

from __future__ import annotations

import argparse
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

SPEC_SCHEMA = "merge-states-spec/v1"
CAPTURE_SCHEMA = "merge-states-capture/v1"

Q179_VERIFIER_REL = "verification/experiments/deferred-queries/verify_deferred.py"
Q179_LANDED_COMMIT = "a04e8f0210458910c18e57bddc6a3bb25ca85389"

CORE_SOURCE_FILES = (
    "lib/Cargo.toml",
    "lib/Cargo.lock",
    "lib/src/bmc/mod.rs",
    "lib/src/bmc/bits.rs",
    "lib/src/bmc/bits/choices.rs",
    "lib/src/bmc/bits/bounds.rs",
    "lib/src/bmc/bits/cycles.rs",
    "lib/src/bmc/cycles.rs",
    "lib/src/bmc/sat.rs",
    "lib/src/bmc/sums.rs",
    "lib/src/classfile/writer.rs",
)

CORE_GIT_OBJECTS = (
    "lib/src",
    "lib/Cargo.toml",
    "lib/Cargo.lock",
    "lib/src/bmc/mod.rs",
    "lib/src/bmc/bits.rs",
    "lib/src/bmc/bits/choices.rs",
    "lib/src/bmc/sat.rs",
    "lib/src/classfile/writer.rs",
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
            sort_key = f"{child.name}/".encode("utf-8")
        else:
            cst = os.lstat(child)
            mode = "120000" if stat.S_ISLNK(cst.st_mode) else ("100755" if (cst.st_mode & stat.S_IXUSR) else "100644")
            sort_key = child.name.encode("utf-8")
        entries.append((sort_key, f"{mode} {child.name}\0".encode("utf-8") + bytes.fromhex(child_hex)))
    entries.sort(key=lambda item: item[0])
    body = b"".join(rec for _, rec in entries)
    return hashlib.sha1(f"tree {len(body)}\0".encode("ascii") + body).hexdigest()


def discover_crate_compilation_unit(repo_root: Path) -> dict[str, Any]:
    if str(REPO_ROOT / "lib/tools") not in sys.path:
        sys.path.insert(0, str(REPO_ROOT / "lib/tools"))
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
        "files": all_files,
    }


def default_scratch_root() -> Path:
    env_tmp = os.environ.get("TMPDIR", "").strip()
    if env_tmp:
        p = Path(env_tmp).resolve()
        if not str(p).startswith("/tmp") and not p.is_relative_to(REPO_ROOT):
            return p / "lc-4-q203"
    return Path.home() / ".cache" / "in-the-loop" / "lc-4-q203"


def inspect_toolchain_and_workspace(repo_root: Path) -> dict[str, Any]:
    head_rev = subprocess.check_output(
        ["jj", "--no-pager", "--ignore-working-copy", "-R", str(repo_root), "log", "-r", "@-", "--no-graph", "-T", "commit_id"],
        text=True,
    ).strip()
    rustc_ver = subprocess.check_output(["rustc", "--version"], text=True).strip()
    cargo_ver = subprocess.check_output(["cargo", "--version"], text=True).strip()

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
        "coreSourcePins": core_pins,
        "coreGitObjects": git_objects,
        "crateCompilationUnit": {
            "rustModuleCount": crate_unit["rustModuleCount"],
            "embeddedAssetCount": crate_unit["embeddedAssetCount"],
            "totalFileCount": crate_unit["totalFileCount"],
            "manifestSha256": crate_unit["manifestSha256"],
        },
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


MERGE_BITS_INSPECT_RS = r'''//! Read-only inspector exposing `&Blaster.defs` and cycle-position emptiness to `bmc::merge_probe` (Q203).

use super::{Blaster, Def};

pub(in super::super) fn defs_of(b: &Blaster) -> &[Def] {
    &b.defs
}

pub(in super::super) fn has_positions_of(b: &Blaster) -> bool {
    !b.positions.is_empty()
}
'''

MERGE_PROBE_RS_TEMPLATE = r'''//! Disposable read-only path-merge probe inside `crate::bmc` (Q203).
//!
//! Exercises actual `Engine::merge` and `Engine::absorb` in ordinary Boolean mode (`transcript == None`,
//! `takes_terms == false`, `has_positions == false`) across:
//!   1. `direct_constructed_engine_merge` (including two successive joins + 3 real-Rust harmless variants),
//!   2. `separately_evidenced_same_shape_heap_merge` (shared `bytecode_new` object field + symbolic `Choice` ref),
//!   3. `compiled_bytecode_branch_fixture_merged_vs_unmerged` (real compiled JVM `.class` run with `merge_after = 0`
//!      and `merge_after = u64::MAX`, compared against an uninstrumented baseline).

use std::cell::RefCell;
use std::collections::{BTreeMap, HashMap};
use std::rc::Rc;
use std::time::{Duration, Instant};
use serde_json::{json, Value};

use super::*;
use super::bits::{merge_bits_inspect, Bits, Blaster, Def, Lit, TRUE};
use crate::classfile::writer::{ClassWriter, CodeBuilder, FieldWriter, MethodWriter};
use crate::classfile::{flags, Cond, Kind, Type};
use crate::classpath::ClassPath;
use crate::digest::sha256_hex;
use crate::Verdict;

pub const VARIANT_NAME: &str = "__VARIANT_NAME__";
pub const PROBE_BUNDLE_SHA256: &str = "__PROBE_BUNDLE_SHA256__";
pub const COMPILED_MOD_BYTES: &[u8] = include_bytes!("mod.rs");
pub const COMPILED_BITS_BYTES: &[u8] = include_bytes!("bits.rs");
pub const COMPILED_CHOICES_BYTES: &[u8] = include_bytes!("bits/choices.rs");

#[derive(Default)]
struct LiveMergeTrace {
    enabled: bool,
    capture_bytecode_paths: bool,
    input_vars: Vec<i32>,
    same_shape_absorb_count: u64,
    different_shape_align_count: u64,
    same_shape_events: Vec<Value>,
    join_arrivals: Vec<Value>,
    absorb_events: Vec<Value>,
}

thread_local! {
    static LIVE_TRACE: RefCell<LiveMergeTrace> = RefCell::new(LiveMergeTrace::default());
}

pub(super) fn recording_enabled() -> bool {
    LIVE_TRACE.with(|t| t.borrow().enabled)
}

fn reset_live_trace(enabled: bool, capture_bytecode_paths: bool, input_vars: Vec<i32>) {
    LIVE_TRACE.with(|t| {
        *t.borrow_mut() = LiveMergeTrace {
            enabled,
            capture_bytecode_paths,
            input_vars,
            ..LiveMergeTrace::default()
        };
    });
}

pub(super) fn observe_different_shape_align() {
    LIVE_TRACE.with(|t| {
        let mut tr = t.borrow_mut();
        if tr.enabled {
            tr.different_shape_align_count += 1;
        }
    });
}

fn extract_param_input_vars_and_meta(b: &Blaster, params: &[(u32, Type, Bits)]) -> (Vec<i32>, Vec<Value>) {
    let defs = merge_bits_inspect::defs_of(b);
    let mut all_vars: Vec<i32> = Vec::new();
    let mut meta: Vec<Value> = Vec::new();
    for (slot, ty, bits) in params {
        let low8: Vec<i32> = bits.iter().take(8).copied().collect();
        let all_def_input = low8.len() == 8
            && low8
                .iter()
                .all(|&v| v >= 2 && (v as usize) < defs.len() && matches!(defs[v as usize], Def::Input));
        let sext32_ok = bits.len() == 32 && bits[8..32].iter().all(|&l| l == bits[7]);
        all_vars.extend_from_slice(&low8);
        meta.push(json!({
            "slot": *slot,
            "javaType": format!("{ty:?}"),
            "wordWidth": bits.len(),
            "low8Vars": low8,
            "all8BitsAreDefInput": all_def_input,
            "signExtended32Verified": sext32_ok,
        }));
    }
    (all_vars, meta)
}

pub(super) fn observe_join_arrival(b: &mut Blaster, params: &[(u32, Type, Bits)], path: &Path, pc: u32) {
    LIVE_TRACE.with(|t| {
        let mut tr = t.borrow_mut();
        if !tr.enabled || !tr.capture_bytecode_paths {
            return;
        }
        let (param_vars, _) = extract_param_input_vars_and_meta(b, params);
        let active_vars = if param_vars.is_empty() { tr.input_vars.clone() } else { param_vars };
        let snap = serialize_bytecode_fixture_path(b, &active_vars, path);
        tr.join_arrivals.push(json!({
            "pc": pc,
            "pathSnapshot": snap,
        }));
    });
}

pub(super) fn observe_same_shape_absorb(
    b: &mut Blaster,
    params: &[(u32, Type, Bits)],
    into_before: &Path,
    other: &Path,
    into_after: &Path,
    merges_counter: u64,
) {
    LIVE_TRACE.with(|t| {
        let mut tr = t.borrow_mut();
        if !tr.enabled {
            return;
        }
        let ss = same_shape(into_before, other);
        tr.same_shape_absorb_count += 1;
        tr.same_shape_events.push(json!({
            "mergeOrdinal": merges_counter,
            "branchSelected": "same_shape_direct_absorb",
            "sameShapeVerified": ss,
            "frameCount": into_after.frames.len(),
            "objectCount": into_after.objects.len(),
        }));
        if !tr.capture_bytecode_paths {
            return;
        }
        let (param_vars, _) = extract_param_input_vars_and_meta(b, params);
        let active_vars = if param_vars.is_empty() { tr.input_vars.clone() } else { param_vars };
        let pc = into_after.frames.last().map(|f| f.pc()).unwrap_or(0);
        let added_decided: Vec<Lit> = into_after
            .decided
            .iter()
            .copied()
            .filter(|l| !into_before.decided.contains(l) && !other.decided.contains(l))
            .collect();
        let dropped_decided_into: Vec<Lit> = into_before
            .decided
            .iter()
            .copied()
            .filter(|l| !into_after.decided.contains(l))
            .collect();
        let dropped_decided_other: Vec<Lit> = other
            .decided
            .iter()
            .copied()
            .filter(|l| !into_after.decided.contains(l))
            .collect();
        let pred0 = serialize_bytecode_fixture_path(b, &active_vars, into_before);
        let pred1 = serialize_bytecode_fixture_path(b, &active_vars, other);
        let succ = serialize_bytecode_fixture_path(b, &active_vars, into_after);
        tr.absorb_events.push(json!({
            "mergeOrdinal": merges_counter,
            "pc": pc,
            "sameShapeVerified": ss,
            "predecessors": [pred0, pred1],
            "mergedSuccessor": succ,
            "rangeFactsAdded": added_decided,
            "decidedFactsDroppedFromInto": dropped_decided_into,
            "decidedFactsDroppedFromOther": dropped_decided_other,
        }));
    });
}

fn serialize_defs(b: &Blaster) -> (i32, Vec<Value>) {
    let defs = merge_bits_inspect::defs_of(b);
    let max_var = (defs.len() - 1) as i32;
    let mut gates_json: Vec<Value> = Vec::new();
    for (v, def) in defs.iter().enumerate().skip(2) {
        match *def {
            Def::Input => {}
            Def::And(a, y) => gates_json.push(json!([v as i32, "and", a, y])),
            Def::Xor(x, y) => gates_json.push(json!([v as i32, "xor", x, y])),
            Def::Ite(c, a, y) => gates_json.push(json!([v as i32, "ite", c, a, y])),
            Def::Lazy(_) | Def::Word(_) | Def::Read(_) => {
                panic!("unexpected non-boolean gate in Q203 merge-states probe");
            }
        }
    }
    (max_var, gates_json)
}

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

fn build_dummy_holder_cp(scratch_dir: &std::path::Path) -> ClassPath {
    let mut holder = ClassWriter::new("DirectHolder");
    holder.default_constructor();
    let mut code = CodeBuilder::new();
    code.max_locals = 8;
    code.max_stack = 4;
    code.return_(None);
    holder.methods.push(MethodWriter {
        access: flags::PUBLIC | flags::STATIC,
        name: " stub ".trim().into(),
        descriptor: "()V".into(),
        code: Some(code),
    });

    let mut box_cls = ClassWriter::new("Box");
    box_cls.default_constructor();
    box_cls.fields.push(FieldWriter {
        access: flags::PUBLIC,
        name: "value".into(),
        descriptor: "I".into(),
    });

    std::fs::create_dir_all(scratch_dir).expect("create dummy class dir");
    std::fs::write(scratch_dir.join("DirectHolder.class"), holder.to_bytes()).expect("write DirectHolder.class");
    std::fs::write(scratch_dir.join("Box.class"), box_cls.to_bytes()).expect("write Box.class");
    let mut cp = ClassPath::new();
    cp.add(scratch_dir).expect("add scratch_dir to ClassPath");
    cp
}

fn serialize_val_bits(v: &Val) -> Value {
    match v {
        Val::I(bits) => json!({"kind": "i32", "width": 32, "signed": true, "bits": bits}),
        Val::J(bits) => json!({"kind": "i64", "width": 64, "signed": true, "bits": bits}),
        Val::R(target) => json!({
            "kind": "ref",
            "options": [{"guard": TRUE, "target": target}],
        }),
        Val::C(ch) => json!({
            "kind": "ref",
            "options": ch.0.iter().map(|(g, t)| json!({"guard": *g, "target": *t})).collect::<Vec<Value>>(),
        }),
        _ => panic!("unsupported Val variant in Q203 merge capture"),
    }
}

fn roots_survive_collect(path: &Path) -> bool {
    let mut copy = path.clone();
    collect(&mut copy);
    copy.objects.len() == path.objects.len() && same_shape(path, &copy)
}

fn serialize_first_model_inputs(b: &mut Blaster, path: &Path, input_vars: &[i32]) -> Value {
    let Some(model) = path.models.first() else {
        return Value::Null;
    };
    let mut copy = model.clone();
    let mut m = serde_json::Map::new();
    for &v in input_vars {
        let bit = if b.holds(&mut copy, v) { 1 } else { 0 };
        m.insert(v.to_string(), json!(bit));
    }
    Value::Object(m)
}

fn val_shape_kind(v: &Val) -> &'static str {
    match v {
        Val::I(_) => "i32",
        Val::J(_) => "i64",
        Val::R(_) | Val::C(_) => "ref",
        Val::Unobserved(_) => "unobserved",
        Val::Handle(_) => "handle",
    }
}

fn serialize_shape_summary(path: &Path) -> Value {
    let mut root_targets: Vec<usize> = Vec::new();
    let mut push_val_targets = |v: &Val| match v {
        Val::R(Some(o)) => {
            if !root_targets.contains(o) {
                root_targets.push(*o);
            }
        }
        Val::C(c) => {
            for (_, t) in &c.0 {
                if let Some(o) = t {
                    if !root_targets.contains(o) {
                        root_targets.push(*o);
                    }
                }
            }
        }
        _ => {}
    };
    let mut local_kinds: Vec<Vec<&'static str>> = Vec::new();
    for frame in &path.frames {
        local_kinds.push(
            frame
                .locals
                .iter()
                .map(|slot| match slot {
                    None => "none",
                    Some(v) => {
                        push_val_targets(v);
                        val_shape_kind(v)
                    }
                })
                .collect(),
        );
        for sv in &frame.stack {
            push_val_targets(sv);
        }
    }
    let objs: Vec<Value> = path
        .objects
        .iter()
        .enumerate()
        .map(|(idx, o)| {
            let field_keys: Vec<String> = o.fields.keys().cloned().collect();
            let (arr_elem, arr_cells_len) = match &o.array {
                None => (Value::Null, Value::Null),
                Some(a) => (json!(format!("{:?}", a.element)), json!(a.cells.len())),
            };
            json!({
                "objectIndex": idx,
                "class": o.class,
                "made": o.made,
                "bytecodeNew": o.bytecode_new,
                "assumed": o.assumed,
                "given": o.given,
                "before": o.before,
                "unknown": o.unknown,
                "fieldKeys": field_keys,
                "arrayElement": arr_elem,
                "arrayCellsLen": arr_cells_len,
            })
        })
        .collect();
    json!({
        "frameCount": path.frames.len(),
        "localSlotKinds": local_kinds,
        "frameRootTargets": root_targets,
        "objects": objs,
    })
}

fn serialize_direct_path(b: &mut Blaster, input_vars: &[i32], label: &str, path: &Path) -> Value {
    let frame = &path.frames[0];
    let arr_obj = &path.objects[0];
    let arr = arr_obj.array.as_ref().expect("known primitive int[] array");
    assert!(!arr_obj.unknown, "array must be known (!unknown)");
    json!({
        "label": label,
        "cond": path.cond,
        "decided": path.decided,
        "hasSatisfyingModel": !path.models.is_empty(),
        "firstModelInputVars": serialize_first_model_inputs(b, path, input_vars),
        "liveRootsSurviveCollect": roots_survive_collect(path),
        "shapeSummary": serialize_shape_summary(path),
        "hasUnknownArrays": path.objects.iter().any(|o| o.unknown),
        "hasLoops": !frame.code.loops.is_empty(),
        "slots": {
            "local_review_i32": serialize_val_bits(frame.locals[0].as_ref().expect("local 0")),
            "local_sym_i32": serialize_val_bits(frame.locals[1].as_ref().expect("local 1")),
            "local_sym_i64": serialize_val_bits(frame.locals[2].as_ref().expect("local 2")),
            "array_ref": serialize_val_bits(frame.locals[3].as_ref().expect("local 3 array root ref")),
            "array_length_i32": {"kind": "i32", "width": 32, "signed": true, "bits": arr.length},
            "array_cell0_review_i32": {"kind": "i32", "width": 32, "signed": true, "bits": arr.cells[0]},
            "array_cell1_sym_i32": {"kind": "i32", "width": 32, "signed": true, "bits": arr.cells[1]},
        }
    })
}

fn serialize_heap_path(b: &mut Blaster, input_vars: &[i32], label: &str, path: &Path, field_key: &str) -> Value {
    let frame = &path.frames[0];
    let shared_val = &path.objects[0].fields[field_key];
    let sel_ref = frame.locals[4].as_ref().expect("local 4 selected_box ref");
    let heap_objects_meta: Vec<Value> = path
        .objects
        .iter()
        .enumerate()
        .map(|(idx, o)| {
            json!({
                "objectIndex": idx,
                "class": o.class,
                "made": o.made,
                "bytecodeNew": o.bytecode_new,
                "unknown": o.unknown,
                "boxValueField": serialize_val_bits(&o.fields[field_key]),
            })
        })
        .collect();
    json!({
        "label": label,
        "cond": path.cond,
        "decided": path.decided,
        "hasSatisfyingModel": !path.models.is_empty(),
        "firstModelInputVars": serialize_first_model_inputs(b, path, input_vars),
        "liveRootsSurviveCollect": roots_survive_collect(path),
        "shapeSummary": serialize_shape_summary(path),
        "hasUnknownArrays": path.objects.iter().any(|o| o.unknown),
        "hasLoops": !frame.code.loops.is_empty(),
        "heapObjects": heap_objects_meta,
        "slots": {
            "local_tag_i32": serialize_val_bits(frame.locals[0].as_ref().expect("local_tag")),
            "shared_box_ref": serialize_val_bits(frame.locals[1].as_ref().expect("shared_box root ref")),
            "shared_box_field_i32": serialize_val_bits(shared_val),
            "selected_box_ref": serialize_val_bits(sel_ref),
            "selected_box_deref_value_i32": {
                "kind": "deref_i32",
                "width": 32,
                "signed": true,
                "refSlot": "selected_box_ref",
                "field": "boxValueField",
            },
        }
    })
}

fn serialize_bytecode_fixture_path(b: &mut Blaster, input_vars: &[i32], path: &Path) -> Value {
    let frame = path.frames.last().expect("bytecode frame");
    let arr_obj = &path.objects[0];
    let arr = arr_obj.array.as_ref().expect("bytecode int[] array");
    json!({
        "pc": frame.pc(),
        "cond": path.cond,
        "decided": path.decided,
        "hasSatisfyingModel": !path.models.is_empty(),
        "firstModelInputVars": serialize_first_model_inputs(b, path, input_vars),
        "liveRootsSurviveCollect": roots_survive_collect(path),
        "shapeSummary": serialize_shape_summary(path),
        "hasUnknownArrays": path.objects.iter().any(|o| o.unknown),
        "hasLoops": !frame.code.loops.is_empty(),
        "slots": {
            "local_review_i32": serialize_val_bits(frame.locals[2].as_ref().expect("slot 2 local_review_i32")),
            "array_ref": serialize_val_bits(frame.locals[3].as_ref().expect("slot 3 int[] root ref")),
            "local_sym_i32": serialize_val_bits(frame.locals[4].as_ref().expect("slot 4 local_sym_i32")),
            "array_length_i32": {"kind": "i32", "width": 32, "signed": true, "bits": arr.length},
            "array_cell0_review_i32": {"kind": "i32", "width": 32, "signed": true, "bits": arr.cells[0]},
            "array_cell1_sym_i32": {"kind": "i32", "width": 32, "signed": true, "bits": arr.cells[1]},
        }
    })
}

fn verify_and_populate_valid_merge_inputs(b: &mut Blaster, arm_a: &mut Path, arm_b: &mut Path) {
    assert!(roots_survive_collect(arm_a), "Arm A observed objects must be rooted in live frame slots and survive collect()");
    assert!(roots_survive_collect(arm_b), "Arm B observed objects must be rooted in live frame slots and survive collect()");
    assert!(same_shape(arm_a, arm_b), "predecessors must have identical shape before Engine::merge");
    assert_eq!(b.solve_with(&arm_a.cond), Some(true), "Arm A predecessor must be satisfiable at merge entry");
    arm_a.models = vec![b.snapshot()];
    assert_eq!(b.solve_with(&arm_b.cond), Some(true), "Arm B predecessor must be satisfiable at merge entry");
    arm_b.models = vec![b.snapshot()];
    let mut both = arm_a.cond.clone();
    both.extend_from_slice(&arm_b.cond);
    assert_eq!(b.solve_with(&both), Some(false), "Arm A and Arm B must be disjoint at merge entry");
}

fn run_direct_two_stage(spec: &Value, scratch_dir: &std::path::Path) -> Value {
    let cp = build_dummy_holder_cp(scratch_dir);
    let options = Options { merge_after: 0, ..Options::default() };
    let mut engine = make_standalone_engine(&cp, &options);

    let holder_cf = cp.bytecode("DirectHolder").expect("load DirectHolder").expect("DirectHolder present");
    let decoded = engine.code(&holder_cf, "stub", "()V").expect("decode stub");

    // Allocate shared symbolic input variables in deterministic order: h, g, u, v, w (1-bit bools), x (8-bit signed i8):
    let h = engine.b.var();
    let g = engine.b.var();
    let u = engine.b.var();
    let v = engine.b.var();
    let w = engine.b.var();
    let x_raw = engine.b.fresh(8);
    let mut all_input_vars = vec![h, g, u, v, w];
    all_input_vars.extend_from_slice(&x_raw);
    reset_live_trace(true, false, all_input_vars.clone());
    let x_i32 = engine.b.sext(&x_raw, 32);
    let x_i64 = engine.b.sext(&x_raw, 64);

    let params = &spec["payloadParameters"];
    let a_loc_rev = params["armALocalReviewI32"].as_i64().unwrap_or(-17);
    let b_loc_rev = params["armBLocalReviewI32"].as_i64().unwrap_or(43);
    let a_cell0_rev = params["armAArrayCell0ReviewI32"].as_i64().unwrap_or(91);
    let b_cell0_rev = params["armBArrayCell0ReviewI32"].as_i64().unwrap_or(-101);

    let c32 = |b: &mut Blaster, n: i64| b.constant(n, 32);
    let c64 = |b: &mut Blaster, n: i64| b.constant(n, 64);

    // Arm A payloads:
    let a_rev_bits = c32(&mut engine.b, a_loc_rev);
    let two32 = c32(&mut engine.b, 2);
    let five32 = c32(&mut engine.b, 5);
    let a_sym32 = {
        let prod = engine.b.mul(&x_i32, &two32);
        engine.b.sub(&prod, &five32) // 2*x - 5
    };
    let sh33 = c64(&mut engine.b, 33);
    let seventeen64 = c64(&mut engine.b, 17);
    let a_sym64 = {
        let shifted = engine.b.shl(&x_i64, &sh33);
        engine.b.sub(&shifted, &seventeen64) // (i64(x) << 33) - 17
    };
    let len2 = c32(&mut engine.b, 2);
    let a_c0 = c32(&mut engine.b, a_cell0_rev);
    let mask_5a = c32(&mut engine.b, 0x5a);
    let a_c1 = engine.b.xor_bits(&x_i32, &mask_5a); // x ^ 0x5a

    // Arm B payloads:
    let b_rev_bits = c32(&mut engine.b, b_loc_rev);
    let minus_three32 = c32(&mut engine.b, -3);
    let eleven32 = c32(&mut engine.b, 11);
    let b_sym32 = {
        let prod = engine.b.mul(&x_i32, &minus_three32);
        engine.b.add(&prod, &eleven32) // -3*x + 11
    };
    let forty_three64 = c64(&mut engine.b, 43);
    let b_sym64 = {
        let shifted = engine.b.shl(&x_i64, &sh33);
        let neg_shift = engine.b.neg(&shifted);
        engine.b.add(&neg_shift, &forty_three64) // -(i64(x) << 33) + 43
    };
    let b_c0 = c32(&mut engine.b, b_cell0_rev);
    let nineteen32 = c32(&mut engine.b, 19);
    let b_c1 = engine.b.add(&x_i32, &nineteen32); // x + 19

    // Valid implied decided fact on Arm A: `d_a = (h || v)`, implied by `[h, g, u]`:
    let d_a = engine.b.or(h, v);

    let make_arr_path = |cond: Vec<Lit>, decided: Vec<Lit>, loc0: Bits, loc1: Bits, loc2_64: Bits, c0: Bits, c1: Bits| -> Path {
        let locals = vec![Some(Val::I(loc0)), Some(Val::I(loc1)), Some(Val::J(loc2_64)), Some(Val::R(Some(0)))];
        let frame = Frame::new(Rc::clone(&holder_cf), "stub".into(), Rc::clone(&decoded), locals);
        let mut arr_obj = Obj::new("[I");
        arr_obj.made = 1;
        arr_obj.bytecode_new = true;
        arr_obj.array = Some(Array {
            element: Type::Int,
            length: len2.clone(),
            cells: vec![c0, c1],
            refs: Vec::new(),
        });
        Path {
            frames: vec![frame],
            cond,
            models: Vec::new(),
            undecided: false,
            resumed: false,
            objects: vec![arr_obj],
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
            decided,
            returned: false,
        }
    };

    let mut arm_a = make_arr_path(
        vec![h, g, u, d_a],
        vec![d_a],
        a_rev_bits.clone(),
        a_sym32.clone(),
        a_sym64.clone(),
        a_c0.clone(),
        a_c1.clone(),
    );
    let mut arm_b = make_arr_path(
        vec![h, -g, v],
        Vec::new(),
        b_rev_bits.clone(),
        b_sym32.clone(),
        b_sym64.clone(),
        b_c0.clone(),
        b_c1.clone(),
    );
    verify_and_populate_valid_merge_inputs(&mut engine.b, &mut arm_a, &mut arm_b);

    let pred_a_snap = serialize_direct_path(&mut engine.b, &all_input_vars, "arm_a", &arm_a);
    let pred_b_snap = serialize_direct_path(&mut engine.b, &all_input_vars, "arm_b", &arm_b);

    let merges_before_1 = engine.merges;
    let merged_vec_1 = engine.merge(vec![arm_a.clone(), arm_b.clone()]);
    assert_eq!(merged_vec_1.len(), 1, "expected 1 merged path after join 1");
    assert_eq!(engine.merges, merges_before_1 + 1, "expected merges counter +1 after join 1");
    let joined_1 = merged_vec_1.into_iter().next().unwrap();
    let joined_1_snap = serialize_direct_path(&mut engine.b, &all_input_vars, "joined_1", &joined_1);

    let range_facts_added_1: Vec<Lit> = joined_1
        .decided
        .iter()
        .copied()
        .filter(|l| !arm_a.decided.contains(l) && !arm_b.decided.contains(l))
        .collect();
    let decided_dropped_1: Vec<Value> = arm_a
        .decided
        .iter()
        .copied()
        .filter(|l| !joined_1.decided.contains(l))
        .map(|l| json!({"predecessor": "arm_a", "literal": l}))
        .chain(
            arm_b
                .decided
                .iter()
                .copied()
                .filter(|l| !joined_1.decided.contains(l))
                .map(|l| json!({"predecessor": "arm_b", "literal": l})),
        )
        .collect();

    // Stage 2 (`join_2_nested_followup`): split `joined_1` on `w` vs `-w` and mutate 3 symbolic slots independently:
    let mut arm_w1 = joined_1.clone();
    arm_w1.cond.push(w);
    let mut arm_w0 = joined_1.clone();
    arm_w0.cond.push(-w);

    let seven32 = c32(&mut engine.b, 7);
    let nine32 = c32(&mut engine.b, 9);
    let three32 = c32(&mut engine.b, 3);
    let thirteen32 = c32(&mut engine.b, 13);
    let p1024_64 = c64(&mut engine.b, 1024);
    let m2048_64 = c64(&mut engine.b, 2048);

    {
        let Val::I( cur_s32 ) = arm_w1.frames[0].locals[1].clone().unwrap() else { panic!() };
        let x_plus_7 = engine.b.add(&x_i32, &seven32);
        arm_w1.frames[0].locals[1] = Some(Val::I(engine.b.add(&cur_s32, &x_plus_7)));
        let Val::J( cur_s64 ) = arm_w1.frames[0].locals[2].clone().unwrap() else { panic!() };
        arm_w1.frames[0].locals[2] = Some(Val::J(engine.b.add(&cur_s64, &p1024_64)));
        let cur_c1 = arm_w1.objects[0].array.as_ref().unwrap().cells[1].clone();
        arm_w1.objects[0].array.as_mut().unwrap().cells[1] = engine.b.sub(&cur_c1, &three32);
    }
    {
        let Val::I( cur_s32 ) = arm_w0.frames[0].locals[1].clone().unwrap() else { panic!() };
        arm_w0.frames[0].locals[1] = Some(Val::I(engine.b.sub(&cur_s32, &nine32)));
        let Val::J( cur_s64 ) = arm_w0.frames[0].locals[2].clone().unwrap() else { panic!() };
        arm_w0.frames[0].locals[2] = Some(Val::J(engine.b.sub(&cur_s64, &m2048_64)));
        let cur_c1 = arm_w0.objects[0].array.as_ref().unwrap().cells[1].clone();
        arm_w0.objects[0].array.as_mut().unwrap().cells[1] = engine.b.add(&cur_c1, &thirteen32);
    }
    verify_and_populate_valid_merge_inputs(&mut engine.b, &mut arm_w1, &mut arm_w0);

    let pred_w1_snap = serialize_direct_path(&mut engine.b, &all_input_vars, "arm_w1", &arm_w1);
    let pred_w0_snap = serialize_direct_path(&mut engine.b, &all_input_vars, "arm_w0", &arm_w0);

    let merges_before_2 = engine.merges;
    let merged_vec_2 = engine.merge(vec![arm_w1.clone(), arm_w0.clone()]);
    assert_eq!(merged_vec_2.len(), 1, "expected 1 merged path after join 2");
    assert_eq!(engine.merges, merges_before_2 + 1, "expected merges counter +1 after join 2");
    let joined_2 = merged_vec_2.into_iter().next().unwrap();
    let joined_2_snap = serialize_direct_path(&mut engine.b, &all_input_vars, "joined_2", &joined_2);

    // Execute the 3 real-Rust harmless variants on `Engine::merge`:
    // 1. Predecessor reordering `[arm_b, arm_a]`
    let reordered_vec = engine.merge(vec![arm_b.clone(), arm_a.clone()]);
    assert_eq!(reordered_vec.len(), 1);
    let reordered_joined_snap = serialize_direct_path(&mut engine.b, &all_input_vars, "harmless_reordered_ba_joined", &reordered_vec[0]);

    // 2. Reviewer lc-r-4's non-prefix common conjunct ordering `[u, h, g]` vs `[-g, v, h]`
    let mut np_a = make_arr_path(
        vec![u, h, g],
        Vec::new(),
        a_rev_bits.clone(),
        a_sym32.clone(),
        a_sym64.clone(),
        a_c0.clone(),
        a_c1.clone(),
    );
    let mut np_b = make_arr_path(
        vec![-g, v, h],
        Vec::new(),
        b_rev_bits.clone(),
        b_sym32.clone(),
        b_sym64.clone(),
        b_c0.clone(),
        b_c1.clone(),
    );
    verify_and_populate_valid_merge_inputs(&mut engine.b, &mut np_a, &mut np_b);
    let np_pred_a_snap = serialize_direct_path(&mut engine.b, &all_input_vars, "np_arm_a", &np_a);
    let np_pred_b_snap = serialize_direct_path(&mut engine.b, &all_input_vars, "np_arm_b", &np_b);
    let np_vec = engine.merge(vec![np_a, np_b]);
    assert_eq!(np_vec.len(), 1);
    let np_joined_snap = serialize_direct_path(&mut engine.b, &all_input_vars, "harmless_non_prefix_common_joined", &np_vec[0]);

    // 3. Redundant implied condition `(h || u)` kept as an ordinary non-decided conjunct on Arm A:
    let h_or_u = engine.b.or(h, u);
    let mut red_a = make_arr_path(
        vec![h, g, u, h_or_u],
        Vec::new(),
        a_rev_bits,
        a_sym32,
        a_sym64,
        a_c0,
        a_c1,
    );
    let mut red_b = arm_b.clone();
    verify_and_populate_valid_merge_inputs(&mut engine.b, &mut red_a, &mut red_b);
    let red_pred_a_snap = serialize_direct_path(&mut engine.b, &all_input_vars, "red_arm_a", &red_a);
    let red_pred_b_snap = serialize_direct_path(&mut engine.b, &all_input_vars, "red_arm_b", &red_b);
    let red_vec = engine.merge(vec![red_a, red_b]);
    assert_eq!(red_vec.len(), 1);
    let red_joined_snap = serialize_direct_path(&mut engine.b, &all_input_vars, "harmless_redundant_condition_joined", &red_vec[0]);

    let (max_var, gates) = serialize_defs(&engine.b);
    let (ss_cnt, align_cnt, ss_events) = LIVE_TRACE.with(|t| {
        let tr = t.borrow();
        (tr.same_shape_absorb_count, tr.different_shape_align_count, tr.same_shape_events.clone())
    });

    json!({
        "variant": VARIANT_NAME,
        "probeBundleSha256": PROBE_BUNDLE_SHA256,
        "compiledModSha256": sha256_hex(COMPILED_MOD_BYTES),
        "compiledBitsSha256": sha256_hex(COMPILED_BITS_BYTES),
        "compiledChoicesSha256": sha256_hex(COMPILED_CHOICES_BYTES),
        "solverSignature": engine.b.solver_signature(),
        "modeChecks": {
            "ordinaryBooleanMode": !engine.b.takes_terms() && engine.b.transcript_path().is_none(),
            "transcriptModeEnabled": engine.b.transcript_path().is_some(),
            "takesTerms": engine.b.takes_terms(),
            "hasCyclePositions": merge_bits_inspect::has_positions_of(&engine.b) || !engine.cycles.is_empty(),
            "sameShapeAbsorbSelectedCount": ss_cnt,
            "differentObjectShapesAlignedCount": align_cnt,
            "sameShapeSelectionEvents": ss_events,
            "hasLoops": false,
            "hasUnknownArrays": false,
        },
        "sharedInputMap": [
            {"name": "h", "kind": "bool", "signed": false, "vars": [h]},
            {"name": "g", "kind": "bool", "signed": false, "vars": [g]},
            {"name": "u", "kind": "bool", "signed": false, "vars": [u]},
            {"name": "v", "kind": "bool", "signed": false, "vars": [v]},
            {"name": "w", "kind": "bool", "signed": false, "vars": [w]},
            {"name": "x", "kind": "i8", "signed": true, "vars": x_raw},
        ],
        "gateGraph": {
            "maxVar": max_var,
            "trueLit": TRUE,
            "gates": gates,
        },
        "joins": [
            {
                "joinId": "join_1_primary_arms",
                "mergeOrdinal": 1,
                "sameShapeVerified": true,
                "predecessors": [pred_a_snap.clone(), pred_b_snap.clone()],
                "mergedSuccessor": joined_1_snap,
                "rangeFactsAdded": range_facts_added_1,
                "decidedFactsDropped": decided_dropped_1,
            },
            {
                "joinId": "join_2_nested_followup",
                "mergeOrdinal": 2,
                "sameShapeVerified": true,
                "predecessors": [pred_w1_snap, pred_w0_snap],
                "mergedSuccessor": joined_2_snap,
                "rangeFactsAdded": [],
                "decidedFactsDropped": [],
            }
        ],
        "harmlessControlRuns": [
            {
                "variantId": "harmless-predecessor-reordering",
                "sameShapeVerified": true,
                "predecessors": [pred_b_snap, pred_a_snap],
                "mergedSuccessor": reordered_joined_snap,
                "rangeFactsAdded": [],
                "decidedFactsDropped": [{"predecessor": "arm_a", "literal": d_a}],
            },
            {
                "variantId": "harmless-non-prefix-common-conjunct-order",
                "sameShapeVerified": true,
                "predecessors": [np_pred_a_snap, np_pred_b_snap],
                "mergedSuccessor": np_joined_snap,
                "rangeFactsAdded": [],
                "decidedFactsDropped": [],
            },
            {
                "variantId": "harmless-redundant-condition",
                "sameShapeVerified": true,
                "predecessors": [red_pred_a_snap, red_pred_b_snap],
                "mergedSuccessor": red_joined_snap,
                "rangeFactsAdded": [],
                "decidedFactsDropped": [],
            }
        ],
        "engineMergesTotal": engine.merges,
    })
}

fn run_heap_same_shape(_spec: &Value, scratch_dir: &std::path::Path) -> Value {
    let cp = build_dummy_holder_cp(scratch_dir);
    let options = Options { merge_after: 0, ..Options::default() };
    let mut engine = make_standalone_engine(&cp, &options);

    let holder_cf = cp.bytecode("DirectHolder").expect("load DirectHolder").expect("DirectHolder present");
    let decoded = engine.code(&holder_cf, "stub", "()V").expect("decode stub");
    let field_key = cp.field_key("Box", "Box", "value");

    let h = engine.b.var();
    let g = engine.b.var();
    let u = engine.b.var();
    let v = engine.b.var();
    let w = engine.b.var();
    let x_raw = engine.b.fresh(8);
    let mut all_input_vars = vec![h, g, u, v, w];
    all_input_vars.extend_from_slice(&x_raw);
    reset_live_trace(true, false, all_input_vars.clone());
    let x_i32 = engine.b.sext(&x_raw, 32);

    let c32 = |b: &mut Blaster, n: i64| b.constant(n, 32);

    let a_tag = c32(&mut engine.b, -17);
    let b_tag = c32(&mut engine.b, 43);
    let three32 = c32(&mut engine.b, 3);
    let minus_two32 = c32(&mut engine.b, -2);
    let a_shared_field = {
        let p = engine.b.mul(&x_i32, &three32);
        engine.b.add(&p, &a_tag) // 3*x - 17
    };
    let b_shared_field = {
        let p = engine.b.mul(&x_i32, &minus_two32);
        engine.b.add(&p, &b_tag) // -2*x + 43
    };
    let box1_val = c32(&mut engine.b, 91);
    let box2_val = c32(&mut engine.b, -101);

    let make_heap_path = |cond: Vec<Lit>, tag: Bits, shared_f: Bits, target_idx: usize| -> Path {
        // Locals 1, 2, 3 root objects 0 (shared Box), 1 (Box 1), and 2 (Box 2) in order so all 3 Box objects
        // are live roots surviving `collect()`; local 4 holds the branch-selected Box reference `target_idx`:
        let locals = vec![
            Some(Val::I(tag)),
            Some(Val::R(Some(0))),
            Some(Val::R(Some(1))),
            Some(Val::R(Some(2))),
            Some(Val::R(Some(target_idx))),
        ];
        let frame = Frame::new(Rc::clone(&holder_cf), "stub".into(), Rc::clone(&decoded), locals);
        let mk_box = |made_id: u64, fbits: Bits| -> Obj {
            let mut o = Obj::new("Box");
            o.made = made_id;
            o.bytecode_new = true;
            o.fields.insert(field_key.clone(), Val::I(fbits));
            o
        };
        let objects = vec![
            mk_box(10, shared_f),
            mk_box(11, box1_val.clone()),
            mk_box(12, box2_val.clone()),
        ];
        Path {
            frames: vec![frame],
            cond,
            models: Vec::new(),
            undecided: false,
            resumed: false,
            objects,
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
        }
    };

    let mut arm_a = make_heap_path(vec![h, g, u], a_tag, a_shared_field, 1);
    let mut arm_b = make_heap_path(vec![h, -g, v], b_tag, b_shared_field, 2);
    verify_and_populate_valid_merge_inputs(&mut engine.b, &mut arm_a, &mut arm_b);

    let pred_a_snap = serialize_heap_path(&mut engine.b, &all_input_vars, "heap_arm_a", &arm_a, &field_key);
    let pred_b_snap = serialize_heap_path(&mut engine.b, &all_input_vars, "heap_arm_b", &arm_b, &field_key);

    let merged_1 = engine.merge(vec![arm_a, arm_b]);
    assert_eq!(merged_1.len(), 1);
    assert_eq!(engine.merges, 1);
    let joined_1 = merged_1.into_iter().next().unwrap();
    assert!(
        matches!(joined_1.frames[0].locals[4], Some(Val::C(_))),
        "expected symbolic reference Val::C(Choice) in selected_box (local 4) after heap_join_1"
    );
    let joined_1_snap = serialize_heap_path(&mut engine.b, &all_input_vars, "heap_joined_1", &joined_1, &field_key);

    // Second join on `w` vs `-w`:
    let mut arm_w1 = joined_1.clone();
    arm_w1.cond.push(w);
    let mut arm_w0 = joined_1.clone();
    arm_w0.cond.push(-w);

    let five32 = c32(&mut engine.b, 5);
    let eleven32 = c32(&mut engine.b, 11);
    {
        let Val::I(cur) = arm_w1.objects[0].fields[&field_key].clone() else { panic!() };
        arm_w1.objects[0].fields.insert(field_key.clone(), Val::I(engine.b.add(&cur, &five32)));
    }
    {
        let Val::I(cur) = arm_w0.objects[0].fields[&field_key].clone() else { panic!() };
        arm_w0.objects[0].fields.insert(field_key.clone(), Val::I(engine.b.sub(&cur, &eleven32)));
    }
    verify_and_populate_valid_merge_inputs(&mut engine.b, &mut arm_w1, &mut arm_w0);

    let pred_w1_snap = serialize_heap_path(&mut engine.b, &all_input_vars, "heap_arm_w1", &arm_w1, &field_key);
    let pred_w0_snap = serialize_heap_path(&mut engine.b, &all_input_vars, "heap_arm_w0", &arm_w0, &field_key);

    let merged_2 = engine.merge(vec![arm_w1, arm_w0]);
    assert_eq!(merged_2.len(), 1);
    assert_eq!(engine.merges, 2);
    let joined_2 = merged_2.into_iter().next().unwrap();
    let joined_2_snap = serialize_heap_path(&mut engine.b, &all_input_vars, "heap_joined_2", &joined_2, &field_key);

    let (max_var, gates) = serialize_defs(&engine.b);
    let (ss_cnt, align_cnt, ss_events) = LIVE_TRACE.with(|t| {
        let tr = t.borrow();
        (tr.same_shape_absorb_count, tr.different_shape_align_count, tr.same_shape_events.clone())
    });

    json!({
        "variant": VARIANT_NAME,
        "probeBundleSha256": PROBE_BUNDLE_SHA256,
        "compiledModSha256": sha256_hex(COMPILED_MOD_BYTES),
        "compiledBitsSha256": sha256_hex(COMPILED_BITS_BYTES),
        "compiledChoicesSha256": sha256_hex(COMPILED_CHOICES_BYTES),
        "solverSignature": engine.b.solver_signature(),
        "modeChecks": {
            "ordinaryBooleanMode": !engine.b.takes_terms() && engine.b.transcript_path().is_none(),
            "transcriptModeEnabled": engine.b.transcript_path().is_some(),
            "takesTerms": engine.b.takes_terms(),
            "hasCyclePositions": merge_bits_inspect::has_positions_of(&engine.b) || !engine.cycles.is_empty(),
            "sameShapeAbsorbSelectedCount": ss_cnt,
            "differentObjectShapesAlignedCount": align_cnt,
            "sameShapeSelectionEvents": ss_events,
            "hasLoops": false,
            "hasUnknownArrays": false,
        },
        "sharedInputMap": [
            {"name": "h", "kind": "bool", "signed": false, "vars": [h]},
            {"name": "g", "kind": "bool", "signed": false, "vars": [g]},
            {"name": "u", "kind": "bool", "signed": false, "vars": [u]},
            {"name": "v", "kind": "bool", "signed": false, "vars": [v]},
            {"name": "w", "kind": "bool", "signed": false, "vars": [w]},
            {"name": "x", "kind": "i8", "signed": true, "vars": x_raw},
        ],
        "gateGraph": {
            "maxVar": max_var,
            "trueLit": TRUE,
            "gates": gates,
        },
        "joins": [
            {
                "joinId": "heap_join_1",
                "mergeOrdinal": 1,
                "sameShapeVerified": true,
                "predecessors": [pred_a_snap, pred_b_snap],
                "mergedSuccessor": joined_1_snap,
                "rangeFactsAdded": [],
                "decidedFactsDropped": [],
            },
            {
                "joinId": "heap_join_2",
                "mergeOrdinal": 2,
                "sameShapeVerified": true,
                "predecessors": [pred_w1_snap, pred_w0_snap],
                "mergedSuccessor": joined_2_snap,
                "rangeFactsAdded": [],
                "decidedFactsDropped": [],
            }
        ],
        "harmlessControlRuns": [],
        "engineMergesTotal": engine.merges,
    })
}

fn emit_merge_fixture_method(writer: &mut ClassWriter, method_name: &str, plant_assertion_violation: bool) -> (u32, u32) {
    let mut code = CodeBuilder::new();
    code.max_locals = 8;
    code.max_stack = 8;

    let early_return = code.label();
    let else_arm = code.label();
    let join_1 = code.label();
    let join2_else = code.label();
    let join_2 = code.label();
    let check_else_spec = code.label();
    let check_w_done = code.label();
    let fail = code.label();

    // Slots:
    // 0: byte a
    // 1: byte b
    // 2: int local_review_i32
    // 3: int[] arr = new int[2]
    // 4: int local_sym_i32
    // 5: int exp_sym
    // 6: int exp_c1
    code.iconst(0);
    code.store(Kind::Int, 2);
    code.iconst(2);
    code.op_u8(0xbc, 10); // newarray T_INT
    code.store(Kind::Ref, 3);
    code.iconst(0);
    code.store(Kind::Int, 4);

    // Prefix h: if (a < -64) return;
    code.load(Kind::Int, 0);
    code.iconst(-64);
    code.if_icmp(Cond::Lt, early_return);

    // Branch g: if ((a & 1) == 0) goto else_arm;
    code.load(Kind::Int, 0);
    code.iconst(1);
    code.op(0x7e); // iand
    code.if_zero(Cond::Eq, else_arm);

    // Arm A (g := (a & 1) != 0): residual u: if (b < 0) return;
    code.load(Kind::Int, 1);
    code.if_zero(Cond::Lt, early_return);
    // slot 2 = -17
    code.iconst(-17);
    code.store(Kind::Int, 2);
    // slot 4 = a * 3 - b * 2 + 5
    code.load(Kind::Int, 0);
    code.iconst(3);
    code.op(0x68); // imul
    code.load(Kind::Int, 1);
    code.iconst(2);
    code.op(0x68); // imul
    code.op(0x64); // isub
    code.iconst(5);
    code.op(0x60); // iadd
    code.store(Kind::Int, 4);
    // arr[0] = 91
    code.load(Kind::Ref, 3);
    code.iconst(0);
    code.iconst(91);
    code.op(0x4f); // iastore
    // arr[1] = (a ^ b) + 91
    code.load(Kind::Ref, 3);
    code.iconst(1);
    code.load(Kind::Int, 0);
    code.load(Kind::Int, 1);
    code.op(0x82); // ixor
    code.iconst(91);
    code.op(0x60); // iadd
    code.op(0x4f); // iastore
    code.goto(join_1);

    // Arm B (!g := (a & 1) == 0): residual v: if (b >= 32) return;
    code.bind(else_arm);
    code.load(Kind::Int, 1);
    code.iconst(32);
    code.if_icmp(Cond::Ge, early_return);
    // slot 2 = 43
    code.iconst(43);
    code.store(Kind::Int, 2);
    // slot 4 = b * 5 + a - 13
    code.load(Kind::Int, 1);
    code.iconst(5);
    code.op(0x68); // imul
    code.load(Kind::Int, 0);
    code.op(0x60); // iadd
    code.iconst(13);
    code.op(0x64); // isub
    code.store(Kind::Int, 4);
    // arr[0] = -101
    code.load(Kind::Ref, 3);
    code.iconst(0);
    code.iconst(-101);
    code.op(0x4f); // iastore
    // arr[1] = (a + b) - 101
    code.load(Kind::Ref, 3);
    code.iconst(1);
    code.load(Kind::Int, 0);
    code.load(Kind::Int, 1);
    code.op(0x60); // iadd
    code.iconst(101);
    code.op(0x64); // isub
    code.op(0x4f); // iastore

    // JOIN 1
    let join_1_pc = code.pc();
    code.bind(join_1);

    // Second branch w: if (b < -16) goto join2_else;
    code.load(Kind::Int, 1);
    code.iconst(-16);
    code.if_icmp(Cond::Lt, join2_else);

    // w holds (b >= -16): slot 4 += 7; arr[1] -= 3;
    code.iinc(4, 7);
    code.load(Kind::Ref, 3);
    code.iconst(1);
    code.load(Kind::Ref, 3);
    code.iconst(1);
    code.op(0x2e); // iaload
    code.iconst(3);
    code.op(0x64); // isub
    code.op(0x4f); // iastore
    code.goto(join_2);

    // !w holds (b < -16): slot 4 -= 9; arr[1] += 13;
    code.bind(join2_else);
    code.iinc(4, -9);
    code.load(Kind::Ref, 3);
    code.iconst(1);
    code.load(Kind::Ref, 3);
    code.iconst(1);
    code.op(0x2e); // iaload
    code.iconst(13);
    code.op(0x60); // iadd
    code.op(0x4f); // iastore

    // JOIN 2
    let join_2_pc = code.pc();
    code.bind(join_2);

    // Post-join joint specification check keeping slots 0, 1, 2, 3, 4 live across both joins!
    code.load(Kind::Int, 0);
    code.iconst(1);
    code.op(0x7e);
    code.if_zero(Cond::Eq, check_else_spec);

    // Expected Arm A base values: slot 2 == -17, arr[0] == 91
    code.load(Kind::Int, 2);
    code.iconst(-17);
    code.if_icmp(Cond::Ne, fail);
    code.load(Kind::Ref, 3);
    code.iconst(0);
    code.op(0x2e);
    code.iconst(91);
    code.if_icmp(Cond::Ne, fail);
    // exp_sym (slot 5) = a*3 - b*2 + 5; exp_c1 (slot 6) = (a ^ b) + 91
    code.load(Kind::Int, 0);
    code.iconst(3);
    code.op(0x68);
    code.load(Kind::Int, 1);
    code.iconst(2);
    code.op(0x68);
    code.op(0x64);
    code.iconst(5);
    code.op(0x60);
    code.store(Kind::Int, 5);
    code.load(Kind::Int, 0);
    code.load(Kind::Int, 1);
    code.op(0x82);
    code.iconst(91);
    code.op(0x60);
    code.store(Kind::Int, 6);
    code.goto(check_w_done);

    // Expected Arm B base values: slot 2 == 43, arr[0] == (91 if plant_assertion_violation else -101)
    code.bind(check_else_spec);
    code.load(Kind::Int, 2);
    code.iconst(43);
    code.if_icmp(Cond::Ne, fail);
    code.load(Kind::Ref, 3);
    code.iconst(0);
    code.op(0x2e);
    code.iconst(if plant_assertion_violation { 91 } else { -101 });
    code.if_icmp(Cond::Ne, fail);
    // exp_sym (slot 5) = b*5 + a - 13; exp_c1 (slot 6) = (a + b) - 101
    code.load(Kind::Int, 1);
    code.iconst(5);
    code.op(0x68);
    code.load(Kind::Int, 0);
    code.op(0x60);
    code.iconst(13);
    code.op(0x64);
    code.store(Kind::Int, 5);
    code.load(Kind::Int, 0);
    code.load(Kind::Int, 1);
    code.op(0x60);
    code.iconst(101);
    code.op(0x64);
    code.store(Kind::Int, 6);

    code.bind(check_w_done);
    let w_else_exp = code.label();
    let compare_final = code.label();
    code.load(Kind::Int, 1);
    code.iconst(-16);
    code.if_icmp(Cond::Lt, w_else_exp);
    code.iinc(5, 7);
    code.iinc(6, -3);
    code.goto(compare_final);
    code.bind(w_else_exp);
    code.iinc(5, -9);
    code.iinc(6, 13);

    code.bind(compare_final);
    code.load(Kind::Int, 4);
    code.load(Kind::Int, 5);
    code.if_icmp(Cond::Ne, fail);
    code.load(Kind::Ref, 3);
    code.iconst(1);
    code.op(0x2e);
    code.load(Kind::Int, 6);
    code.if_icmp(Cond::Ne, fail);

    code.bind(early_return);
    code.return_(None);

    code.bind(fail);
    let error = writer.pool.class("java/lang/AssertionError");
    let init = writer.pool.method_ref("java/lang/AssertionError", "<init>", "()V");
    code.op_u16(0xbb, error);
    code.op(0x59);
    code.op_u16(0xb7, init);
    code.op(0xbf);

    writer.methods.push(MethodWriter {
        access: flags::PUBLIC | flags::STATIC,
        name: method_name.into(),
        descriptor: "(BB)V".into(),
        code: Some(code),
    });
    (join_1_pc, join_2_pc)
}

fn outcome_summary_json(out: &Outcome) -> Value {
    let verdict_str = match out.verdict {
        Verdict::Verified => "Verified",
        Verdict::Violation => "Violation",
        Verdict::Unverifiable => "Unverifiable",
    };
    json!({
        "verdict": verdict_str,
        "paths": out.paths,
        "merges": out.merges,
        "solves": out.solves,
        "clauses": out.clauses,
        "variables": out.variables,
        "conflicts": out.conflicts,
        "rawInputs": out.raw_inputs,
        "problem": out.problem,
    })
}

fn run_engine_on_fixture_with_dag(
    cp: &ClassPath,
    method: &str,
    merge_after: u64,
    record_trace: bool,
) -> (Value, Vec<Value>, Vec<Value>, u64, u64, Vec<Value>) {
    let fixture_input_vars: Vec<i32> = (2..=17).collect();
    reset_live_trace(record_trace, record_trace, fixture_input_vars);
    let options = Options { merge_after, ..Options::default() };
    let out = check(cp, "MergeFixture", method, &options).expect("bmc::check MergeFixture");
    let out_json = outcome_summary_json(&out);

    let (arrivals, absorbs, ss_cnt, align_cnt, ss_events) = LIVE_TRACE.with(|t| {
        let tr = t.borrow();
        (
            tr.join_arrivals.clone(),
            tr.absorb_events.clone(),
            tr.same_shape_absorb_count,
            tr.different_shape_align_count,
            tr.same_shape_events.clone(),
        )
    });
    (out_json, arrivals, absorbs, ss_cnt, align_cnt, ss_events)
}

thread_local! {
    static LAST_GRAPH_SNAPSHOT: RefCell<Option<(i32, Vec<Value>, bool, bool, bool, Vec<Value>)>> = const { RefCell::new(None) };
}

pub(super) fn snapshot_blaster_graph(b: &Blaster, params: &[(u32, Type, Bits)]) {
    if !recording_enabled() {
        return;
    }
    let (max_var, gates) = serialize_defs(b);
    let has_pos = merge_bits_inspect::has_positions_of(b);
    let has_trans = b.transcript_path().is_some();
    let takes_t = b.takes_terms();
    let (_, param_meta) = extract_param_input_vars_and_meta(b, params);
    LAST_GRAPH_SNAPSHOT.with(|s| {
        *s.borrow_mut() = Some((max_var, gates, has_pos, has_trans, takes_t, param_meta));
    });
}

fn run_compiled_branch_fixture(_spec: &Value, scratch_dir: &std::path::Path) -> Value {
    let mut writer = ClassWriter::new("MergeFixture");
    writer.default_constructor();
    let (join_1_pc, join_2_pc) = emit_merge_fixture_method(&mut writer, "check", false);
    let _ = emit_merge_fixture_method(&mut writer, "violationCheck", true);
    let class_bytes = writer.to_bytes();
    let class_sha = sha256_hex(&class_bytes);

    std::fs::create_dir_all(scratch_dir).expect("create fixture class dir");
    std::fs::write(scratch_dir.join("MergeFixture.class"), &class_bytes).expect("write MergeFixture.class");
    let mut cp = ClassPath::new();
    cp.add(scratch_dir).expect("add fixture dir");

    if VARIANT_NAME == "unmodified-baseline" {
        let merged_out = outcome_summary_json(
            &check(&cp, "MergeFixture", "check", &Options { merge_after: 0, ..Options::default() }).expect("merged check"),
        );
        let unmerged_out = outcome_summary_json(
            &check(&cp, "MergeFixture", "check", &Options { merge_after: u64::MAX, ..Options::default() }).expect("unmerged check"),
        );
        let viol_merged = outcome_summary_json(
            &check(&cp, "MergeFixture", "violationCheck", &Options { merge_after: 0, ..Options::default() }).expect("viol merged"),
        );
        let viol_unmerged = outcome_summary_json(
            &check(&cp, "MergeFixture", "violationCheck", &Options { merge_after: u64::MAX, ..Options::default() }).expect("viol unmerged"),
        );
        return json!({
            "variant": VARIANT_NAME,
            "probeBundleSha256": PROBE_BUNDLE_SHA256,
            "compiledModSha256": sha256_hex(COMPILED_MOD_BYTES),
            "compiledBitsSha256": sha256_hex(COMPILED_BITS_BYTES),
            "compiledChoicesSha256": sha256_hex(COMPILED_CHOICES_BYTES),
            "compiledClassSha256": class_sha,
            "compiledClassBytes": class_bytes.len(),
            "joinPcs": [join_1_pc, join_2_pc],
            "mergedCheckOutcome": merged_out,
            "unmergedCheckOutcome": unmerged_out,
            "violationControlMergedOutcome": viol_merged,
            "violationControlUnmergedOutcome": viol_unmerged,
        });
    }

    // 1. Merged run (`merge_after = 0`):
    LAST_GRAPH_SNAPSHOT.with(|s| *s.borrow_mut() = None);
    let (merged_out, merged_arrivals, merged_absorbs, merged_ss_cnt, merged_align_cnt, merged_ss_events) =
        run_engine_on_fixture_with_dag(&cp, "check", 0, true);
    let (m_max_var, m_gates, m_has_pos, m_has_trans, m_takes_t, m_params_meta) = LAST_GRAPH_SNAPSHOT
        .with(|s| s.borrow_mut().take())
        .expect("captured Blaster graph during merged run");

    // 2. Unmerged run (`merge_after = u64::MAX`):
    LAST_GRAPH_SNAPSHOT.with(|s| *s.borrow_mut() = None);
    let (unmerged_out, unmerged_arrivals, unmerged_absorbs, unmerged_ss_cnt, unmerged_align_cnt, _) =
        run_engine_on_fixture_with_dag(&cp, "check", u64::MAX, true);
    let (u_max_var, u_gates, u_has_pos, u_has_trans, u_takes_t, u_params_meta) = LAST_GRAPH_SNAPSHOT
        .with(|s| s.borrow_mut().take())
        .expect("captured Blaster graph during unmerged run");
    assert!(unmerged_absorbs.is_empty() && unmerged_ss_cnt == 0, "unmerged run must execute 0 absorb calls");

    // 3. Violation control (`violationCheck(BB)V` where Arm B expected arr[0]==91 instead of -101):
    reset_live_trace(false, false, Vec::new());
    let viol_merged = outcome_summary_json(
        &check(&cp, "MergeFixture", "violationCheck", &Options { merge_after: 0, ..Options::default() }).expect("viol merged"),
    );
    let viol_unmerged = outcome_summary_json(
        &check(&cp, "MergeFixture", "violationCheck", &Options { merge_after: u64::MAX, ..Options::default() }).expect("viol unmerged"),
    );

    // Extract the actual constructed input variable IDs directly from `Engine.params` (no reliance on hardcoded 2..=17!):
    assert_eq!(m_params_meta.len(), 2, "expected 2 Engine.params entries for (BB)V");
    assert_eq!(u_params_meta.len(), 2, "expected 2 Engine.params entries for unmerged (BB)V");
    let m_a_vars: Vec<i32> = m_params_meta[0]["low8Vars"]
        .as_array()
        .expect("m_a low8Vars")
        .iter()
        .map(|v| v.as_i64().unwrap() as i32)
        .collect();
    let m_b_vars: Vec<i32> = m_params_meta[1]["low8Vars"]
        .as_array()
        .expect("m_b low8Vars")
        .iter()
        .map(|v| v.as_i64().unwrap() as i32)
        .collect();
    let u_a_vars: Vec<i32> = u_params_meta[0]["low8Vars"]
        .as_array()
        .expect("u_a low8Vars")
        .iter()
        .map(|v| v.as_i64().unwrap() as i32)
        .collect();
    let u_b_vars: Vec<i32> = u_params_meta[1]["low8Vars"]
        .as_array()
        .expect("u_b low8Vars")
        .iter()
        .map(|v| v.as_i64().unwrap() as i32)
        .collect();

    let joins_json: Vec<Value> = merged_absorbs
        .iter()
        .enumerate()
        .map(|(idx, ev)| {
            let mut dropped: Vec<Value> = Vec::new();
            if let Some(arr) = ev["decidedFactsDroppedFromInto"].as_array() {
                for l in arr {
                    dropped.push(json!({"predecessor": "into", "literal": l}));
                }
            }
            if let Some(arr) = ev["decidedFactsDroppedFromOther"].as_array() {
                for l in arr {
                    dropped.push(json!({"predecessor": "other", "literal": l}));
                }
            }
            json!({
                "joinId": format!("bytecode_join_{}", idx + 1),
                "mergeOrdinal": ev["mergeOrdinal"],
                "pc": ev["pc"],
                "sameShapeVerified": ev["sameShapeVerified"],
                "predecessors": ev["predecessors"],
                "mergedSuccessor": ev["mergedSuccessor"],
                "rangeFactsAdded": ev["rangeFactsAdded"],
                "decidedFactsDropped": dropped,
            })
        })
        .collect();

    json!({
        "variant": VARIANT_NAME,
        "probeBundleSha256": PROBE_BUNDLE_SHA256,
        "compiledModSha256": sha256_hex(COMPILED_MOD_BYTES),
        "compiledBitsSha256": sha256_hex(COMPILED_BITS_BYTES),
        "compiledChoicesSha256": sha256_hex(COMPILED_CHOICES_BYTES),
        "solverSignature": Blaster::new().solver_signature(),
        "compiledClassSha256": class_sha,
        "compiledClassBytes": class_bytes.len(),
        "joinPcs": [join_1_pc, join_2_pc],
        "modeChecks": {
            "ordinaryBooleanMode": !m_takes_t && !m_has_trans && !u_takes_t && !u_has_trans,
            "transcriptModeEnabled": m_has_trans || u_has_trans,
            "takesTerms": m_takes_t || u_takes_t,
            "hasCyclePositions": m_has_pos || u_has_pos,
            "sameShapeAbsorbSelectedCount": merged_ss_cnt,
            "differentObjectShapesAlignedCount": merged_align_cnt + unmerged_align_cnt,
            "sameShapeSelectionEvents": merged_ss_events,
            "hasLoops": false,
            "hasUnknownArrays": false,
        },
        "sharedInputMap": [
            {"name": "a", "kind": "i8", "signed": true, "vars": m_a_vars},
            {"name": "b", "kind": "i8", "signed": true, "vars": m_b_vars},
        ],
        "gateGraph": {
            "maxVar": m_max_var,
            "trueLit": TRUE,
            "gates": m_gates,
        },
        "joins": joins_json,
        "harmlessControlRuns": [],
        "mergedRun": {
            "mergeAfter": 0,
            "outcome": merged_out,
            "verifiedEngineParams": m_params_meta,
            "joinArrivalsCount": merged_arrivals.len(),
            "observedMergesCount": merged_absorbs.len(),
        },
        "unmergedRun": {
            "mergeAfter": "u64::MAX",
            "outcome": unmerged_out,
            "verifiedEngineParams": u_params_meta,
            "sharedInputMap": [
                {"name": "a", "kind": "i8", "signed": true, "vars": u_a_vars},
                {"name": "b", "kind": "i8", "signed": true, "vars": u_b_vars},
            ],
            "gateGraph": {
                "maxVar": u_max_var,
                "trueLit": TRUE,
                "gates": u_gates,
            },
            "joinArrivals": unmerged_arrivals,
            "observedMergesCount": unmerged_absorbs.len(),
        },
        "violationControl": {
            "mergedOutcome": viol_merged,
            "unmergedOutcome": viol_unmerged,
        },
        "engineMergesTotal": merged_absorbs.len(),
    })
}

pub fn run_merge_spec(spec: &Value, scratch_dir: &std::path::Path) -> Value {
    let mode = spec["evidenceMode"].as_str().expect("evidenceMode string");
    match mode {
        "direct_constructed_engine_merge" => run_direct_two_stage(spec, scratch_dir),
        "separately_evidenced_same_shape_heap_merge" => run_heap_same_shape(spec, scratch_dir),
        "compiled_bytecode_branch_fixture_merged_vs_unmerged" => run_compiled_branch_fixture(spec, scratch_dir),
        other => panic!("unsupported evidenceMode {other:?}"),
    }
}
'''

PROBE_BIN_RS = r'''//! Standalone disposable path-merge probe binary calling `jvmcontract::bmc::merge_probe`.
use std::env;
use std::fs;
use std::path::Path;
use serde_json::Value;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() != 3 {
        eprintln!("usage: merge_states_probe SPEC_JSON_PATH SCRATCH_CLASS_DIR");
        std::process::exit(2);
    }
    let raw = fs::read_to_string(&args[1]).expect("read spec json");
    let spec: Value = serde_json::from_str(&raw).expect("parse spec json");
    let out = jvmcontract::bmc::merge_probe::run_merge_spec(&spec, Path::new(&args[2]));
    println!("{}", serde_json::to_string(&out).expect("serialize output"));
}
'''


def patch_bmc_mod_rs(original_text: str, variant: str) -> str:
    if variant == "unmodified-baseline":
        return original_text + "\npub mod merge_probe;\n"
    if variant != "instrumented-capture":
        raise ValueError(f"unknown variant {variant!r}")

    run_needle = (
        "            if !path.resumed && path.due.is_none() && self.paths - self.aside > self.merge_after && self.guided.is_none() {\n"
        "                let frame = path.frames.last().expect(\"a frame\");"
    )
    if original_text.count(run_needle) != 1:
        raise RuntimeError("expected unique join-park block in lib/src/bmc/mod.rs")

    run_replacement = (
        "            if !path.resumed && path.due.is_none() && self.guided.is_none() {\n"
        "                if let Some(frame) = path.frames.last() {\n"
        "                    if frame.code.joins[frame.at] {\n"
        "                        let _pc = frame.pc();\n"
        "                        merge_probe::observe_join_arrival(&mut self.b, &self.params, &path, _pc);\n"
        "                        merge_probe::snapshot_blaster_graph(&self.b, &self.params);\n"
        "                    }\n"
        "                }\n"
        "            }\n"
        + run_needle
    )

    absorb_needle = (
        "            if let Some(into) = merged.iter_mut().find(|m| same_shape(m, &path)) {\n"
        "                Self::absorb(&mut self.b, into, &path);\n"
        "                self.merges += 1;\n"
        "                continue;\n"
        "            }"
    )
    if original_text.count(absorb_needle) != 1:
        raise RuntimeError("expected unique same_shape Self::absorb block in lib/src/bmc/mod.rs")

    absorb_replacement = (
        "            if let Some(into) = merged.iter_mut().find(|m| same_shape(m, &path)) {\n"
        "                let _before_into = if merge_probe::recording_enabled() { Some(into.clone()) } else { None };\n"
        "                Self::absorb(&mut self.b, into, &path);\n"
        "                self.merges += 1;\n"
        "                if let Some(ref prev_into) = _before_into {\n"
        "                    let _merges = self.merges;\n"
        "                    merge_probe::observe_same_shape_absorb(&mut self.b, &self.params, prev_into, &path, into, _merges);\n"
        "                    merge_probe::snapshot_blaster_graph(&self.b, &self.params);\n"
        "                }\n"
        "                continue;\n"
        "            }"
    )

    align_needle = (
        "            path.objects = theirs.into_iter().zip(&into.objects).map(|(obj, own)| obj.unwrap_or_else(|| own.clone())).collect();\n"
        "            Self::absorb(&mut self.b, into, &path);"
    )
    if original_text.count(align_needle) != 1:
        raise RuntimeError("expected unique multi-shape align absorb block in lib/src/bmc/mod.rs")

    align_replacement = (
        "            path.objects = theirs.into_iter().zip(&into.objects).map(|(obj, own)| obj.unwrap_or_else(|| own.clone())).collect();\n"
        "            merge_probe::observe_different_shape_align();\n"
        "            Self::absorb(&mut self.b, into, &path);"
    )

    patched = (
        original_text.replace(run_needle, run_replacement, 1)
        .replace(absorb_needle, absorb_replacement, 1)
        .replace(align_needle, align_replacement, 1)
    )
    return patched + "\npub mod merge_probe;\n"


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


class DisposableMergePool:
    """Manages disposable `lib/` copy and cached merge probe binaries outside the checkout."""

    def __init__(self, scratch_root: Path | None = None, repo_root: Path = REPO_ROOT) -> None:
        self.repo_root = repo_root.resolve()
        self.lib_dir = self.repo_root / "lib"
        self.scratch_root = (scratch_root or default_scratch_root()).resolve()
        if str(self.scratch_root).startswith("/tmp") or self.scratch_root.is_relative_to(self.repo_root):
            raise ValueError(f"scratch_root {self.scratch_root} must stay off /tmp and outside checkout")
        self.work_dir = self.scratch_root / "work-lib"
        self.target_dir = self.scratch_root / "cargo-target"
        self.bin_cache = self.scratch_root / "bins"
        self.tmp_dir = self.scratch_root / "tmp"
        for d in (self.scratch_root, self.target_dir, self.bin_cache, self.tmp_dir):
            d.mkdir(parents=True, exist_ok=True)
        self._staged = False
        self._stamp_counter = time.time() + 2.0
        self.ws_info = inspect_toolchain_and_workspace(self.repo_root)
        self.build_metrics: dict[str, dict[str, Any]] = {}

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

        bits_rs_path = self.work_dir / "src/bmc/bits.rs"
        bits_text = bits_rs_path.read_text(encoding="utf-8")
        needle = "mod cycles;\n"
        if needle not in bits_text:
            raise RuntimeError("expected `mod cycles;` in lib/src/bmc/bits.rs")
        bits_rs_path.write_text(
            bits_text.replace(needle, "mod cycles;\npub mod merge_bits_inspect;\n", 1),
            encoding="utf-8",
        )
        (self.work_dir / "src/bmc/bits/merge_bits_inspect.rs").write_text(
            MERGE_BITS_INSPECT_RS,
            encoding="utf-8",
        )
        bin_dir = self.work_dir / "src/bin"
        bin_dir.mkdir(parents=True, exist_ok=True)
        (bin_dir / "merge_states_probe.rs").write_text(PROBE_BIN_RS, encoding="utf-8")
        self._staged = True

    def ensure_variant_binary(self, variant: str) -> tuple[Path, dict[str, Any]]:
        self._stage_base_copy()
        orig_mod = (self.lib_dir / "src/bmc/mod.rs").read_text(encoding="utf-8")
        patched_mod = patch_bmc_mod_rs(orig_mod, variant)
        expected_mod_sha = sha256_bytes(patched_mod.encode("utf-8"))
        expected_bits_sha = sha256_file(self.work_dir / "src/bmc/bits.rs")
        expected_choices_sha = sha256_file(self.work_dir / "src/bmc/bits/choices.rs")
        expected_inspect_sha = sha256_bytes(MERGE_BITS_INSPECT_RS.encode("utf-8"))
        expected_bin_rs_sha = sha256_bytes(PROBE_BIN_RS.encode("utf-8"))

        bundle_h = hashlib.sha256()
        for piece in (
            variant.encode("utf-8"),
            self.ws_info["rustcVersion"].encode("utf-8"),
            self.ws_info["crateCompilationUnit"]["manifestSha256"].encode("utf-8"),
            patched_mod.encode("utf-8"),
            MERGE_BITS_INSPECT_RS.encode("utf-8"),
            MERGE_PROBE_RS_TEMPLATE.encode("utf-8"),
            PROBE_BIN_RS.encode("utf-8"),
        ):
            bundle_h.update(len(piece).to_bytes(8, "little"))
            bundle_h.update(piece)
        bundle_sha = bundle_h.hexdigest()

        instantiated_probe_rs = MERGE_PROBE_RS_TEMPLATE.replace("__VARIANT_NAME__", variant).replace(
            "__PROBE_BUNDLE_SHA256__", bundle_sha
        )
        expected_probe_rs_sha = sha256_bytes(instantiated_probe_rs.encode("utf-8"))

        cached_exe = self.bin_cache / f"merge_states_probe-{variant}-{bundle_sha[:16]}"
        cached_meta = self.bin_cache / f"merge_states_probe-{variant}-{bundle_sha[:16]}.metrics.json"
        if cached_exe.exists():
            artifact_info = {
                "variant": variant,
                "generatedModRsSha256": expected_mod_sha,
                "generatedBitsRsSha256": expected_bits_sha,
                "compiledChoicesRsSha256": expected_choices_sha,
                "generatedMergeBitsInspectRsSha256": expected_inspect_sha,
                "generatedMergeProbeRsSha256": expected_probe_rs_sha,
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
                self.build_metrics[variant] = {
                    **artifact_info,
                    "reusedCachedBinary": True,
                }
            return cached_exe, artifact_info

        mod_path = self.work_dir / "src/bmc/mod.rs"
        probe_path = self.work_dir / "src/bmc/merge_probe.rs"
        bin_path = self.work_dir / "src/bin/merge_states_probe.rs"
        mod_path.write_text(patched_mod, encoding="utf-8")
        probe_path.write_text(instantiated_probe_rs, encoding="utf-8")
        self._stamp_counter = max(self._stamp_counter + 2.0, time.time() + 2.0)
        for p in (
            mod_path,
            probe_path,
            bin_path,
            self.work_dir / "src/bmc/bits.rs",
            self.work_dir / "src/bmc/bits/merge_bits_inspect.rs",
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
            "merge_states_probe",
        ]
        cmd = (
            ["choom", "-n", "500", "--", "timeout", "300", *cargo_cmd]
            if shutil.which("choom") and shutil.which("timeout")
            else cargo_cmd
        )
        metrics = run_measured_subprocess(cmd, cwd=self.work_dir, env=env)
        built_exe = self.target_dir / "test-fast" / "merge_states_probe"
        if not built_exe.exists():
            raise RuntimeError(f"expected compiled probe binary at {built_exe}")
        shutil.copy2(built_exe, cached_exe)
        artifact_info = {
            "variant": variant,
            "generatedModRsSha256": expected_mod_sha,
            "generatedBitsRsSha256": expected_bits_sha,
            "compiledChoicesRsSha256": expected_choices_sha,
            "generatedMergeBitsInspectRsSha256": expected_inspect_sha,
            "generatedMergeProbeRsSha256": expected_probe_rs_sha,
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

    def run_probe(self, variant: str, spec_obj: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
        exe, artifact_info = self.ensure_variant_binary(variant)
        run_tag = f"{variant}-{os.getpid()}-{time.time_ns()}"
        spec_path = self.tmp_dir / f"spec-{run_tag}.json"
        cls_dir = self.tmp_dir / f"classes-{run_tag}"
        spec_path.write_text(json.dumps(spec_obj), encoding="utf-8")
        env = os.environ.copy()
        env["TMPDIR"] = str(self.tmp_dir)
        try:
            metrics = run_measured_subprocess([str(exe), str(spec_path), str(cls_dir)], cwd=self.scratch_root, env=env)
        finally:
            spec_path.unlink(missing_ok=True)
            shutil.rmtree(cls_dir, ignore_errors=True)
        payload = json.loads(metrics["stdout"])
        if (
            payload.get("variant") != variant
            or payload.get("compiledModSha256") != artifact_info["generatedModRsSha256"]
            or payload.get("compiledBitsSha256") != artifact_info["generatedBitsRsSha256"]
            or payload.get("compiledChoicesSha256") != artifact_info["compiledChoicesRsSha256"]
            or payload.get("probeBundleSha256") != artifact_info["probeBundleSha256"]
        ):
            raise RuntimeError(f"probe binary output mismatch for {variant}")
        exec_metrics = {
            "wallMs": metrics["wallMs"],
            "peakRssKiB": metrics["peakRssKiB"],
            "userCpuMs": metrics["userCpuMs"],
            "sysCpuMs": metrics["sysCpuMs"],
        }
        return payload, exec_metrics, artifact_info


def verify_uninstrumented_parity(mode: str, base_out: dict[str, Any], inst_out: dict[str, Any]) -> dict[str, Any]:
    if base_out["compiledBitsSha256"] != inst_out["compiledBitsSha256"] or base_out["compiledChoicesSha256"] != inst_out["compiledChoicesSha256"]:
        raise RuntimeError("compiled bits.rs or bits/choices.rs differed between baseline and instrumented")

    if mode == "compiled_bytecode_branch_fixture_merged_vs_unmerged":
        if (
            base_out["compiledClassSha256"] != inst_out["compiledClassSha256"]
            or base_out["joinPcs"] != inst_out["joinPcs"]
            or base_out["mergedCheckOutcome"] != inst_out["mergedRun"]["outcome"]
            or base_out["unmergedCheckOutcome"] != inst_out["unmergedRun"]["outcome"]
            or base_out["violationControlMergedOutcome"] != inst_out["violationControl"]["mergedOutcome"]
            or base_out["violationControlUnmergedOutcome"] != inst_out["violationControl"]["unmergedOutcome"]
        ):
            raise RuntimeError(
                f"uninstrumented vs instrumented bytecode check diverged:\n"
                f"  baseline={base_out}\n  instrumented={inst_out['mergedRun']}"
            )
    else:
        if (
            base_out["modeChecks"]["ordinaryBooleanMode"] != inst_out["modeChecks"]["ordinaryBooleanMode"]
            or base_out["sharedInputMap"] != inst_out["sharedInputMap"]
            or base_out["gateGraph"] != inst_out["gateGraph"]
            or base_out["joins"] != inst_out["joins"]
            or base_out["harmlessControlRuns"] != inst_out["harmlessControlRuns"]
            or base_out["engineMergesTotal"] != inst_out["engineMergesTotal"]
        ):
            raise RuntimeError("uninstrumented vs instrumented direct Engine::merge state diverged")

    return {
        "verified": True,
        "evidenceMode": mode,
        "unmodifiedModRsSha256": base_out["compiledModSha256"],
        "instrumentedModRsSha256": inst_out["compiledModSha256"],
        "compiledBitsRsSha256": inst_out["compiledBitsSha256"],
        "compiledChoicesRsSha256": inst_out["compiledChoicesSha256"],
        "zeroDecisionOrGraphDrift": True,
    }


def capture_for_spec(
    spec_path: Path,
    *,
    pool: DisposableMergePool,
) -> tuple[dict[str, Any], dict[str, Any]]:
    raw_spec_bytes = spec_path.read_bytes()
    spec = json.loads(raw_spec_bytes.decode("utf-8"))
    if spec.get("schema") != SPEC_SCHEMA:
        raise ValueError(f"expected {SPEC_SCHEMA!r} in {spec_path}")
    mode = str(spec["evidenceMode"])

    base_out, base_exec, base_artifacts = pool.run_probe("unmodified-baseline", spec)
    inst_out, inst_exec, inst_artifacts = pool.run_probe("instrumented-capture", spec)
    parity = verify_uninstrumented_parity(mode, base_out, inst_out)

    ws = pool.ws_info
    q179_verifier_path = pool.repo_root / Q179_VERIFIER_REL

    capture_doc: dict[str, Any] = {
        "schema": CAPTURE_SCHEMA,
        "captureId": f"q203--{spec['specId']}",
        "evidenceMode": mode,
        "spec": {
            "specId": spec["specId"],
            "specPath": spec_path.relative_to(pool.repo_root).as_posix()
            if spec_path.resolve().is_relative_to(pool.repo_root)
            else str(spec_path),
            "specFileSha256": sha256_bytes(raw_spec_bytes),
            "specCanonicalSha256": sha256_bytes(canonical_json_bytes(spec)),
            "definition": spec,
        },
        "provenance": {
            "workspaceBaseRevision": ws["workspaceBaseRevision"],
            "coreSourcePins": ws["coreSourcePins"],
            "coreGitObjects": ws["coreGitObjects"],
            "crateCompilationUnit": ws["crateCompilationUnit"],
            "linkedSolver": {
                "cargoLock": ws["cadicalLock"],
                "runtimeSignature": inst_out["solverSignature"],
            },
            "toolIdentities": {
                "rustcVersion": ws["rustcVersion"],
                "cargoVersion": ws["cargoVersion"],
                "pythonVersion": ws["pythonVersion"],
                "cargoProfile": ws["cargoProfile"],
            },
            "captureChanges": {
                "producerScriptPath": "verification/experiments/merge-states/capture_merge.py",
                "producerScriptSha256": sha256_file(Path(__file__).resolve()),
                "probeBundleSha256": inst_out["probeBundleSha256"],
                "disposableVariantArtifacts": {
                    "unmodifiedBaseline": base_artifacts,
                    "instrumentedCapture": inst_artifacts,
                },
                "disposableEdits": [
                    "Added `pub mod merge_bits_inspect;` (1 line) + `src/bmc/bits/merge_bits_inspect.rs` for read-only `&b.defs` inspection.",
                    "Added `pub mod merge_probe;` + `src/bmc/merge_probe.rs` + `src/bin/merge_states_probe.rs`.",
                    "Added read-only join-arrival and same-shape `absorb` observer hooks in `src/bmc/mod.rs` (`instrumented-capture` only; `unmodified-baseline` leaves `Engine::run`, `Engine::merge`, and `Engine::absorb` 0-byte changed).",
                ],
                "uninstrumentedBaselineParity": parity,
            },
            "referencePrecedents": {
                "q179DeferredQueriesVerifier": {
                    "landedCommit": Q179_LANDED_COMMIT,
                    "path": Q179_VERIFIER_REL,
                    "sha256": sha256_file(q179_verifier_path),
                }
            },
            "missingPinsPerUse": {
                "liveCaptureGeneration": [
                    "Host C++ compiler (`c++`/`g++` via `cc` crate in `cadical 0.1.16` `build.rs`), linker (`ld`), dynamically linked `libstdc++`/`libgcc_s`/`libm`/`libc`, and target kernel/CPU ABI are outside `Cargo.lock`.",
                ],
                "offlineMergeRelationVerification": [
                    "Zero unpinned build or host tool inputs for symbolic ROBDD and finite-domain merge relation verification (`verify_merge.py` uses only the Python standard library); `runtimeSignature` and `compiledBinarySha256` are producer-observed attestations.",
                ],
            },
            "reopeningTriggers": [
                "Any SHA-256 change to `lib/src/bmc/mod.rs` (`Engine::merge`, `Engine::absorb`, `same_shape`, `choose`), `lib/src/bmc/bits.rs` (`ite_bits`, `and`, `or`), `lib/src/bmc/bits/choices.rs`, or `lib/src/classfile/writer.rs` directly reopens merge-state evidence.",
                "Any change to `crateCompilationUnit.manifestSha256`, `lib/Cargo.toml`, `lib/Cargo.lock`, or `rustcVersion` conservatively reopens the compiled disposable capture binary until regenerated.",
                "Any change to `specs/*.json` reopens verification for the updated merge specification.",
            ],
        },
        "modeChecks": inst_out["modeChecks"],
        "sharedInputMap": inst_out["sharedInputMap"],
        "gateGraph": inst_out["gateGraph"],
        "joins": inst_out["joins"],
        "harmlessControlRuns": inst_out["harmlessControlRuns"],
        "engineMergesTotal": inst_out["engineMergesTotal"],
    }

    if mode == "compiled_bytecode_branch_fixture_merged_vs_unmerged":
        capture_doc["bytecodeFixtureEvidence"] = {
            "compiledClassSha256": inst_out["compiledClassSha256"],
            "compiledClassBytes": inst_out["compiledClassBytes"],
            "joinPcs": inst_out["joinPcs"],
            "mergedRun": inst_out["mergedRun"],
            "unmergedRun": inst_out["unmergedRun"],
            "violationControl": inst_out["violationControl"],
        }

    metrics = {
        "unmodifiedBaselineExec": base_exec,
        "instrumentedCaptureExec": inst_exec,
    }
    return capture_doc, metrics


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", required=True, type=Path, help="Merge specification JSON (`merge-states-spec/v1`).")
    parser.add_argument("--out", required=True, type=Path, help="Output capture JSON path.")
    parser.add_argument(
        "--scratch-dir",
        type=Path,
        default=None,
        help="Optional scratch directory outside the checkout and off `/tmp`.",
    )
    args = parser.parse_args(argv)

    pool = DisposableMergePool(scratch_root=args.scratch_dir)
    cap_doc, metrics = capture_for_spec(args.spec, pool=pool)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(cap_doc, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "status": "captured",
                "captureId": cap_doc["captureId"],
                "evidenceMode": cap_doc["evidenceMode"],
                "output": str(args.out),
                "bytes": args.out.stat().st_size,
                "joinsCaptured": len(cap_doc["joins"]),
                "harmlessControlsCaptured": len(cap_doc["harmlessControlRuns"]),
                "engineMergesTotal": cap_doc["engineMergesTotal"],
                "unmodifiedBaselineExecMs": metrics["unmodifiedBaselineExec"]["wallMs"],
                "instrumentedCaptureExecMs": metrics["instrumentedCaptureExec"]["wallMs"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
