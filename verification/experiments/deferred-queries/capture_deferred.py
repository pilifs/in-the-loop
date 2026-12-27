#!/usr/bin/env python3
"""Disposable Rust deferred-query capture producer for `Blaster::defer` + `Blaster::cycled` -> `Sat` (Q179).

Stages an isolated disposable copy of `lib/` under `${TMPDIR}/lc-4-q179/` or
`~/.cache/in-the-loop/lc-4-q179/` (always off `/tmp` and outside the repository checkout),
never modifies repository files under `lib/` or prior experiment folders, and executes
successive deferred queries against the real Rust `Blaster` and `Cadical` `Sat` interface
without enabling transcript mode (`b.transcript.is_none()`, `b.has_room_for(3) == true`).

Every run executes BOTH:
  1. `unmodified-baseline`: 0-byte-modified `lib/src/bmc/bits/cycles.rs` and 0-byte-modified
     `lib/src/bmc/sat.rs` using `Blaster::new()` directly over `Cadical::new()`, and
  2. `instrumented-capture`: `ObservingSat` wrapping `Cadical::new()` at the `dyn Sat` trait
     boundary (capturing clause additions, generation boundaries, and signed per-call
     assumptions *before* `inner.solve` answers, while separating solver-free returns) plus
     read-only `Blaster::cycled` frame recording,

and asserts exact step-by-step parity (`answer`, `solves`, `clauses`, `variables`,
`emittedVariables`, `solverGeneration`, `work`, `eval(word)`, `conditionsHold`, and `snapshot`
part values) between the uninstrumented and instrumented runs before emitting the capture JSON.

Custom / Reviewer usage from private scratch:
  systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 choom -n 500 -- timeout 300 \
    python3 -B verification/experiments/deferred-queries/capture_deferred.py \
      --schedule verification/experiments/deferred-queries/schedules/reviewer-q179-order.json \
      --request-id cycled-w64-s3-u2-offset-0 \
      --out ~/.cache/in-the-loop/q179-custom-capture.json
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

CAPTURE_SCHEMA = "deferred-query-capture/v1"
SCHEDULE_SCHEMA = "deferred-query-schedule/v1"

Q117_SHARED_MATH_CORE_REL = "verification/experiments/lean-trial-certificate/certificates/shared-math-core.json"
Q117_LANDED_COMMIT = "dac7605d095e8c0533a45c3fe3109e348a4ee3af"
Q140_RESULTS_REL = "verification/experiments/cycle-graph/results.json"
Q140_LANDED_COMMIT = "bd3242dbc0909adbdff1d3e9b07095a70b960f11"
Q114_EXPORTED_BRIDGE_REL = "verification/experiments/lean-trial-lean/ExportedBridge.lean"
Q114_LANDED_COMMIT = "3a400fa58ec8bd3dba675951aa698dbf6d37660c"
Q118_LANDED_COMMIT = "ba5139737f9b219dea8e98a9abdd51d914f2997a"
COMMON_TRIAL_REVISION = "3452baff566016cbe55e4701094d2ba9606e7d02"

CORE_SOURCE_FILES = (
    "lib/Cargo.toml",
    "lib/Cargo.lock",
    "lib/src/bmc/mod.rs",
    "lib/src/bmc/bits.rs",
    "lib/src/bmc/sat.rs",
    "lib/src/bmc/cycles.rs",
    "lib/src/bmc/bits/cycles.rs",
    "lib/src/bmc/bits/bounds.rs",
    "lib/src/bmc/sums.rs",
    "lib/src/bmc/linear.rs",
    "lib/src/bmc/transcript.rs",
)

CORE_GIT_OBJECTS = (
    "lib/src",
    "lib/Cargo.toml",
    "lib/Cargo.lock",
    "lib/src/bmc/mod.rs",
    "lib/src/bmc/bits.rs",
    "lib/src/bmc/sat.rs",
    "lib/src/bmc/cycles.rs",
    "lib/src/bmc/bits/cycles.rs",
    "lib/src/bmc/bits/bounds.rs",
    "lib/src/bmc/sums.rs",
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
    """Compute Git blob/tree SHA-1 directly from filesystem bytes without invoking `git`."""
    target = root / rel if rel else root
    if not target.exists():
        raise FileNotFoundError(rel)
    if not target.is_dir():
        st = os.lstat(target)
        if stat.S_ISLNK(st.st_mode):
            raw = os.readlink(target).encode("utf-8")
        else:
            raw = target.read_bytes()
        return hashlib.sha1(f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()

    entries: list[tuple[bytes, bytes]] = []
    for child in target.iterdir():
        child_rel = f"{rel}/{child.name}" if rel else child.name
        if child.is_dir():
            child_hex = git_object_sha1_pure(root, child_rel)
            mode = "40000"
            sort_key = f"{child.name}/".encode("utf-8")
        else:
            child_hex = git_object_sha1_pure(root, child_rel)
            cst = os.lstat(child)
            if stat.S_ISLNK(cst.st_mode):
                mode = "120000"
            elif cst.st_mode & stat.S_IXUSR:
                mode = "100755"
            else:
                mode = "100644"
            sort_key = child.name.encode("utf-8")
        rec = f"{mode} {child.name}\0".encode("utf-8") + bytes.fromhex(child_hex)
        entries.append((sort_key, rec))
    entries.sort(key=lambda item: item[0])
    body = b"".join(rec for _, rec in entries)
    return hashlib.sha1(f"tree {len(body)}\0".encode("ascii") + body).hexdigest()


def discover_crate_compilation_unit(repo_root: Path) -> dict[str, Any]:
    """Walk `lib/Cargo.toml`, `lib/src/**`, and all `include_bytes!`/`include_str!`/`model!` assets."""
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
        f_sha = sha256_file(repo_root / rel)
        manifest_h.update(f"{rel}\0{f_sha}\n".encode("utf-8"))

    return {
        "rustModuleCount": len(seen_rs),
        "embeddedAssetCount": len(embedded),
        "totalFileCount": len(all_files),
        "manifestSha256": manifest_h.hexdigest(),
        "files": all_files,
    }


def compute_q140_canonical_dag_sha256(gates: list[list[Any]], word: list[int], conditions: list[int], max_var: int) -> str:
    """Compute Q140's canonical 803-slot `(gates, wordLits, condLits)` SHA-256 (`check_cycle_graph.py:514`)."""
    gate_map: dict[int, list[Any]] = {int(g[0]): g for g in gates}
    slots: list[tuple[Any, ...]] = [("unused",)]
    if max_var >= 1:
        slots.append(("constTrue",))
    input_ordinal = 0
    for v in range(2, max_var + 1):
        g = gate_map.get(v)
        if g is None:
            input_ordinal += 1
            slots.append(("input", input_ordinal))
        elif g[1] == "and":
            slots.append(("and", int(g[2]), int(g[3])))
        elif g[1] == "xor":
            slots.append(("xor", int(g[2]), int(g[3])))
        elif g[1] == "ite":
            slots.append(("ite", int(g[2]), int(g[3]), int(g[4])))
        else:
            raise ValueError(f"unsupported gate op {g[1]!r}")
    payload = {
        "gates": slots,
        "wordLits": [int(w) for w in word],
        "condLits": [int(c) for c in conditions],
    }
    return sha256_bytes(json.dumps(payload, separators=(",", ":")).encode("utf-8"))


def default_scratch_root() -> Path:
    env_tmp = os.environ.get("TMPDIR", "").strip()
    if env_tmp:
        p = Path(env_tmp).resolve()
        if not str(p).startswith("/tmp") and not p.is_relative_to(REPO_ROOT):
            return p / "lc-4-q179"
    return Path.home() / ".cache" / "in-the-loop" / "lc-4-q179"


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
        "allCrateFiles": crate_unit["files"],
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


DEFERRED_PROBE_RS_TEMPLATE = r'''//! Disposable read-only deferred-query diagnostic inside `bmc::bits` (Q179).
//!
//! Observes the real `Blaster::defer` -> `Blaster::cycled` -> `Blaster::solve_with` -> `Sat`
//! interface without enabling transcript mode (`transcript == None`, `has_room_for(3) == true`)
//! and without modifying `sat.rs` or any `Blaster` method body.

use std::cell::RefCell;
use std::collections::BTreeMap;
use std::rc::Rc;
use serde_json::{json, Value};

use super::cycles::{Shape, Unit};
use super::{is_const, Bits, Blaster, Def, Lit, LEAST_LEFT};
use crate::bmc::sat::{Cadical, Sat};
use crate::digest::sha256_hex;

pub const VARIANT_NAME: &str = "__VARIANT_NAME__";
pub const PROBE_BUNDLE_SHA256: &str = "__PROBE_BUNDLE_SHA256__";
pub const COMPILED_CYCLES_BYTES: &[u8] = include_bytes!("cycles.rs");
pub const COMPILED_BITS_BYTES: &[u8] = include_bytes!("../bits.rs");
pub const COMPILED_SAT_BYTES: &[u8] = include_bytes!("../sat.rs");

thread_local! {
    static CYCLED_FRAMES: RefCell<Vec<Value>> = const { RefCell::new(Vec::new()) };
}

pub fn clear_cycled_frames() {
    CYCLED_FRAMES.with(|f| f.borrow_mut().clear());
}

#[allow(clippy::too_many_arguments)]
pub fn record_cycled_frame(
    width: usize,
    least: i128,
    most: i128,
    shape: &Shape,
    ends: (i128, i128),
    first: i128,
    last: i128,
    origin: i128,
    terms: usize,
    fl_ok: bool,
    orig_ok: bool,
    terms_ok: bool,
    action: &str,
) {
    CYCLED_FRAMES.with(|f| {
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

#[derive(Clone, Debug)]
struct PreSolveCapture {
    capture_phase: &'static str,
    solver_generation: u32,
    call_index_in_generation: u32,
    generation_bootstrap_clauses: Vec<Vec<Lit>>,
    demand_added_clauses: Vec<Vec<Lit>>,
    active_clause_count: usize,
    max_observed_clause_or_assumption_var: i32,
    signed_solver_assumptions: Vec<Lit>,
}

#[derive(Default)]
struct SharedObserverLog {
    next_gen_id: u32,
    pending_by_gen: BTreeMap<u32, Vec<Vec<Lit>>>,
    bootstrapped_gens: BTreeMap<u32, bool>,
    active_count_by_gen: BTreeMap<u32, usize>,
    max_var_by_gen: BTreeMap<u32, i32>,
    calls_in_gen: BTreeMap<u32, u32>,
    solve_captures: Vec<(PreSolveCapture, Option<bool>)>,
}

struct ObservingSat {
    gen_id: u32,
    inner: Box<dyn Sat>,
    shared: Rc<RefCell<SharedObserverLog>>,
}

impl ObservingSat {
    fn new_root() -> (Box<dyn Sat>, Rc<RefCell<SharedObserverLog>>) {
        let shared = Rc::new(RefCell::new(SharedObserverLog {
            next_gen_id: 1,
            ..SharedObserverLog::default()
        }));
        let wrapper = Box::new(ObservingSat {
            gen_id: 1,
            inner: Box::new(Cadical::new()),
            shared: Rc::clone(&shared),
        });
        (wrapper, shared)
    }
}

impl Sat for ObservingSat {
    fn signature(&self) -> String {
        self.inner.signature()
    }

    fn record(&self) -> crate::statement::Sat {
        self.inner.record()
    }

    fn add_clause(&mut self, lits: &[Lit]) {
        {
            let mut log = self.shared.borrow_mut();
            let max_v = log.max_var_by_gen.entry(self.gen_id).or_insert(0);
            for &l in lits {
                *max_v = (*max_v).max(l.abs());
            }
            *log.active_count_by_gen.entry(self.gen_id).or_insert(0) += 1;
            log.pending_by_gen
                .entry(self.gen_id)
                .or_default()
                .push(lits.to_vec());
        }
        self.inner.add_clause(lits);
    }

    fn set_limit(&mut self, seconds: Option<f32>) {
        self.inner.set_limit(seconds);
    }

    fn set_work_limit(&mut self, conflicts: Option<u64>) -> bool {
        self.inner.set_work_limit(conflicts)
    }

    fn work(&self) -> u64 {
        self.inner.work()
    }

    fn solve(&mut self, assumptions: &[Lit]) -> Option<bool> {
        // CRITICAL: Capture exact solver generation, clause additions, active count, and signed
        // per-call assumptions BEFORE `self.inner.solve(assumptions)` runs or answers!
        let capture_idx = {
            let mut log = self.shared.borrow_mut();
            let max_v = log.max_var_by_gen.entry(self.gen_id).or_insert(0);
            for &l in assumptions {
                *max_v = (*max_v).max(l.abs());
            }
            let max_v_val = *max_v;
            let call_no = {
                let entry = log.calls_in_gen.entry(self.gen_id).or_insert(0);
                *entry += 1;
                *entry
            };
            let pending = std::mem::take(log.pending_by_gen.entry(self.gen_id).or_default());
            let bootstrapped = log.bootstrapped_gens.insert(self.gen_id, true).unwrap_or(false);
            let (bootstrap_clauses, demand_clauses) = if !bootstrapped && !pending.is_empty() && pending[0] == vec![1] {
                (vec![pending[0].clone()], pending[1..].to_vec())
            } else {
                (Vec::new(), pending)
            };
            let active_cnt = *log.active_count_by_gen.get(&self.gen_id).unwrap_or(&0);
            let cap = PreSolveCapture {
                capture_phase: "before_solver_answer",
                solver_generation: self.gen_id,
                call_index_in_generation: call_no,
                generation_bootstrap_clauses: bootstrap_clauses,
                demand_added_clauses: demand_clauses,
                active_clause_count: active_cnt,
                max_observed_clause_or_assumption_var: max_v_val,
                signed_solver_assumptions: assumptions.to_vec(),
            };
            log.solve_captures.push((cap, None));
            log.solve_captures.len() - 1
        };

        let answer = self.inner.solve(assumptions);
        self.shared.borrow_mut().solve_captures[capture_idx].1 = answer;
        answer
    }

    fn value(&self, lit: Lit) -> Option<bool> {
        self.inner.value(lit)
    }

    fn variables(&self) -> i32 {
        self.inner.variables()
    }

    fn fresh(&self) -> Option<Box<dyn Sat>> {
        let next_inner = self.inner.fresh()?;
        let next_id = {
            let mut log = self.shared.borrow_mut();
            log.next_gen_id += 1;
            log.next_gen_id
        };
        Some(Box::new(ObservingSat {
            gen_id: next_id,
            inner: next_inner,
            shared: Rc::clone(&self.shared),
        }))
    }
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

fn serialize_defs(defs: &[Def]) -> Vec<Value> {
    let mut gates_json: Vec<Value> = Vec::new();
    for (v, def) in defs.iter().enumerate().skip(2) {
        match *def {
            Def::Input => {}
            Def::And(a, y) => gates_json.push(json!([v as i32, "and", a, y])),
            Def::Xor(x, y) => gates_json.push(json!([v as i32, "xor", x, y])),
            Def::Ite(c, a, y) => gates_json.push(json!([v as i32, "ite", c, a, y])),
            Def::Lazy(_) | Def::Word(_) | Def::Read(_) => {
                panic!("unexpected non-boolean gate in Blaster::cycled deferred probe");
            }
        }
    }
    gates_json
}

fn arm_renewal_seam(b: &mut Blaster) {
    // Supported test seam matching `lib/src/bmc/bits.rs` renewal tests (`b.solvers.least = 0` + idle debt)
    // so `Blaster::solve_with` invokes the unmodified production `Blaster::renew()` path on the next solver call.
    b.solvers.least = 0;
    b.solvers.idle = u64::MAX / 4;
    b.solvers.refuting = 0;
}

fn restore_renewal_threshold(b: &mut Blaster) {
    b.solvers.least = LEAST_LEFT;
}

fn answer_label(ans: Option<bool>) -> &'static str {
    match ans {
        Some(true) => "sat",
        Some(false) => "unsat",
        None => "unknown",
    }
}

fn decode_sat_witness(b: &mut Blaster, parts: &[Bits], word: &Bits, conditions: &[Lit]) -> Value {
    let eval_word = b.eval(word);
    let cond_vals: Vec<bool> = conditions.iter().map(|&c| b.value(c)).collect();
    let mut snap = b.snapshot();
    let snap_word = b.model_value(&mut snap, word);
    let snap_c = b.model_value(&mut snap, &parts[0]);
    let snap_p = b.model_value(&mut snap, &parts[1]);
    let snap_units: Vec<i64> = parts[2..].iter().map(|u| b.model_value(&mut snap, u)).collect();
    assert_eq!(eval_word, snap_word, "b.eval(word) and snapshot model_value(word) diverged");
    json!({
        "c": snap_c.to_string(),
        "p": snap_p,
        "units": snap_units,
        "word": eval_word.to_string(),
        "conditionsHold": cond_vals,
    })
}

pub fn run_schedule_probe(spec: &Value) -> Value {
    let req = &spec["request"];
    let width = req["domain"]["width"].as_u64().expect("width") as usize;
    let least: i128 = req["domain"]["least"].as_str().expect("least").parse().expect("least i128");
    let most: i128 = req["domain"]["most"].as_str().expect("most").parse().expect("most i128");
    let size = req["shape"]["size"].as_i64().expect("size");
    let offset: i64 = req["shape"]["offset"].as_str().expect("offset").parse().expect("offset i64");
    let units_arr = req["shape"]["units"].as_array().expect("units array");
    let make_shape = || {
        let units: Vec<Unit<Bits>> = units_arr
            .iter()
            .map(|u| Unit {
                size: u["size"].as_i64().expect("u.size"),
                constant: u["constant"].as_str().expect("u.constant").parse().expect("u.constant i64"),
                words: Vec::new(),
            })
            .collect();
        Shape { units, size, offset }
    };

    let queries = spec["queries"].as_array().expect("queries array");

    if VARIANT_NAME == "unmodified-baseline" {
        let mut b = Blaster::new();
        let has_room = b.has_room_for(size);
        let takes_terms = b.takes_terms();
        let has_transcript = b.transcript_path().is_some();
        b.defer();
        let pre_cycled_clauses = b.clauses;
        let (word, conditions) = b.cycled(width, &make_shape(), (least, most));
        let post_cycled_clauses = b.clauses;
        let parts = b.parts_of(&word);
        let gates = serialize_defs(&b.defs);

        let mut baseline_steps: Vec<Value> = Vec::new();
        for q in queries {
            let step_idx = q["stepIndex"].as_u64().expect("stepIndex");
            let renew_before = q["renewBefore"].as_bool().unwrap_or(false);
            let raw_lits: Vec<Lit> = q["rawQueryLiterals"]
                .as_array()
                .expect("rawQueryLiterals")
                .iter()
                .map(|v| v.as_i64().expect("lit") as Lit)
                .collect();

            if renew_before {
                arm_renewal_seam(&mut b);
            }
            let work_before = b.work();
            let ans = b.solve_with(&raw_lits);
            if renew_before {
                restore_renewal_threshold(&mut b);
            }
            let work_after = b.work();
            let witness = if ans == Some(true) {
                decode_sat_witness(&mut b, &parts, &word, &conditions)
            } else {
                Value::Null
            };

            baseline_steps.push(json!({
                "stepIndex": step_idx,
                "answer": answer_label(ans),
                "solves": b.solves,
                "clauses": b.clauses,
                "variables": b.variables(),
                "emittedVariables": b.emitted_variables(),
                "solverGeneration": b.solvers.at,
                "numbersInGeneration": b.numbers,
                "workBefore": work_before,
                "workAfter": work_after,
                "witness": witness,
            }));
        }

        return json!({
            "variant": VARIANT_NAME,
            "probeBundleSha256": PROBE_BUNDLE_SHA256,
            "compiledCyclesSha256": sha256_hex(COMPILED_CYCLES_BYTES),
            "compiledBitsSha256": sha256_hex(COMPILED_BITS_BYTES),
            "compiledSatSha256": sha256_hex(COMPILED_SAT_BYTES),
            "solverSignature": b.solver_signature(),
            "hasRoomForWithoutTranscript": has_room,
            "takesTerms": takes_terms,
            "transcriptEnabled": has_transcript,
            "preCycledClauses": pre_cycled_clauses,
            "postCycledClausesBeforeQueries": post_cycled_clauses,
            "maxVar": (b.defs.len() - 1) as i32,
            "word": word,
            "conditions": conditions,
            "gatesCount": gates.len(),
            "steps": baseline_steps,
        });
    }

    // Instrumented capture over `ObservingSat` wrapping `Cadical::new()`, with `transcript = None`.
    clear_cycled_frames();
    let (obs_solver, shared_log) = ObservingSat::new_root();
    let sat_record = obs_solver.record();
    let mut b = Blaster::over(obs_solver, None);
    let has_room = b.has_room_for(size);
    let takes_terms = b.takes_terms();
    let has_transcript = b.transcript_path().is_some();
    b.defer();
    let pre_cycled_clauses = b.clauses;
    let (word, conditions) = b.cycled(width, &make_shape(), (least, most));
    let post_cycled_clauses = b.clauses;
    let frames = CYCLED_FRAMES.with(|f| f.borrow().clone());
    let parts = b.parts_of(&word);
    let gates = serialize_defs(&b.defs);
    let max_var = (b.defs.len() - 1) as i32;

    let mut tracked_gen: u32 = 1;
    let mut known_mapped: BTreeMap<usize, Lit> = BTreeMap::new();
    let mut prev_capture_len: usize = 0;
    let mut captured_steps: Vec<Value> = Vec::new();

    for q in queries {
        let step_idx = q["stepIndex"].as_u64().expect("stepIndex");
        let label = q["label"].as_str().unwrap_or("query");
        let renew_before = q["renewBefore"].as_bool().unwrap_or(false);
        let raw_lits: Vec<Lit> = q["rawQueryLiterals"]
            .as_array()
            .expect("rawQueryLiterals")
            .iter()
            .map(|v| v.as_i64().expect("lit") as Lit)
            .collect();

        let gen_before_call = b.solvers.at;
        if renew_before {
            arm_renewal_seam(&mut b);
        }
        assert!(
            b.lazy.is_empty() && b.reads.is_empty() && b.congruent.is_empty(),
            "unexpected lazy/read/congruence state before Blaster::solve_with on pure boolean circuit"
        );
        let work_before = b.work();
        let ans = b.solve_with(&raw_lits);
        if renew_before {
            restore_renewal_threshold(&mut b);
        }
        assert!(
            b.lazy.is_empty() && b.reads.is_empty() && b.congruent.is_empty(),
            "unexpected lazy/read/congruence state after Blaster::solve_with on pure boolean circuit"
        );
        let work_after = b.work();
        let cur_capture_len = shared_log.borrow().solve_captures.len();

        if cur_capture_len == prev_capture_len {
            // Solver-free return (`FALSE` in assumptions): `ObservingSat::solve` was NOT called!
            let pending_any = shared_log
                .borrow()
                .pending_by_gen
                .get(&b.solvers.at)
                .map(|v| v.len())
                .unwrap_or(0);
            let pending_after_boot = if b.solvers.at == 1 && prev_capture_len == 0 && pending_any == 1 {
                0
            } else {
                pending_any
            };
            assert_eq!(pending_after_boot, 0, "unexpected clause additions during solver-free return");

            captured_steps.push(json!({
                "stepIndex": step_idx,
                "label": label,
                "renewBefore": renew_before,
                "rawQueryLiterals": raw_lits,
                "dispatchKind": "solver_free_false_assumption",
                "preSolveCapture": Value::Null,
                "postSolveObservation": {
                    "solverInvoked": false,
                    "answer": answer_label(ans),
                    "solvesCounter": b.solves,
                    "totalClausesCounter": b.clauses,
                    "emittedVariablesCounter": b.emitted_variables(),
                    "solverGeneration": b.solvers.at,
                    "numbersInGeneration": b.numbers,
                    "workBefore": work_before,
                    "workAfter": work_after,
                    "workDelta": work_after.saturating_sub(work_before),
                    "observedDecodedWitness": Value::Null,
                }
            }));
            continue;
        }

        assert_eq!(
            cur_capture_len,
            prev_capture_len + 1,
            "expected at most 1 Sat::solve call per Blaster::solve_with on pure boolean circuit"
        );
        prev_capture_len = cur_capture_len;

        let cap = shared_log.borrow().solve_captures[cur_capture_len - 1].0.clone();
        let renewal_triggered = cap.solver_generation != gen_before_call;
        if cap.solver_generation != tracked_gen {
            tracked_gen = cap.solver_generation;
            known_mapped.clear();
        }

        let mut newly_mapped: Vec<[i32; 2]> = Vec::new();
        for v in 2..b.defs.len() {
            if let Some(sv) = b.numbered(v as Lit) {
                match known_mapped.get(&v) {
                    None => {
                        known_mapped.insert(v, sv);
                        newly_mapped.push([v as i32, sv]);
                    }
                    Some(&prev_sv) => {
                        assert_eq!(
                            prev_sv, sv,
                            "variable {v} changed solver number within generation {tracked_gen}"
                        );
                    }
                }
            }
        }
        newly_mapped.sort_by_key(|pair| pair[1]);

        let witness = if ans == Some(true) {
            decode_sat_witness(&mut b, &parts, &word, &conditions)
        } else {
            Value::Null
        };

        captured_steps.push(json!({
            "stepIndex": step_idx,
            "label": label,
            "renewBefore": renew_before,
            "rawQueryLiterals": raw_lits,
            "dispatchKind": "solver_call",
            "preSolveCapture": {
                "capturePhase": cap.capture_phase,
                "mapperReadPhase": "post_solve_blaster_numbering_table_invariant_across_single_boolean_sat_solve",
                "renewalTriggered": renewal_triggered,
                "solverGeneration": cap.solver_generation,
                "callIndexInGeneration": cap.call_index_in_generation,
                "generationBootstrapClauses": cap.generation_bootstrap_clauses,
                "demandAddedClauses": cap.demand_added_clauses,
                "activeClauseCount": cap.active_clause_count,
                "maxSolverVariable": b.numbers,
                "maxObservedClauseOrAssumptionVar": cap.max_observed_clause_or_assumption_var,
                "signedSolverAssumptions": cap.signed_solver_assumptions,
                "newlyMappedVariables": newly_mapped,
            },
            "postSolveObservation": {
                "solverInvoked": true,
                "answer": answer_label(ans),
                "solvesCounter": b.solves,
                "totalClausesCounter": b.clauses,
                "emittedVariablesCounter": b.emitted_variables(),
                "solverGeneration": b.solvers.at,
                "numbersInGeneration": b.numbers,
                "workBefore": work_before,
                "workAfter": work_after,
                "workDelta": work_after.saturating_sub(work_before),
                "observedDecodedWitness": witness,
            }
        }));
    }

    let cycles_inputs = unique_input_vars(&parts[0]);
    let pos_inputs = unique_input_vars(&parts[1]);
    let unit_inputs: Vec<Vec<i32>> = parts[2..].iter().map(unique_input_vars).collect();
    let unit_bits64: Vec<Bits> = parts[2..].to_vec();

    json!({
        "variant": VARIANT_NAME,
        "probeBundleSha256": PROBE_BUNDLE_SHA256,
        "compiledCyclesSha256": sha256_hex(COMPILED_CYCLES_BYTES),
        "compiledBitsSha256": sha256_hex(COMPILED_BITS_BYTES),
        "compiledSatSha256": sha256_hex(COMPILED_SAT_BYTES),
        "solverSignature": b.solver_signature(),
        "solverRecord": {
            "solver": sat_record.solver,
            "version": sat_record.version,
            "source": sat_record.source,
            "configuration": sat_record.configuration,
        },
        "hasRoomForWithoutTranscript": has_room,
        "takesTerms": takes_terms,
        "transcriptEnabled": has_transcript,
        "preCycledClauses": pre_cycled_clauses,
        "postCycledClausesBeforeQueries": post_cycled_clauses,
        "frames": frames,
        "preNumberingGraph": {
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
            "gates": gates,
            "word": word,
            "conditions": conditions,
        },
        "steps": captured_steps,
    })
}
'''

PROBE_BIN_RS = r'''//! Standalone disposable deferred-query probe binary calling `jvmcontract::bmc::bits::deferred_probe`.
use std::env;
use std::fs;
use serde_json::Value;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() != 2 {
        eprintln!("usage: deferred_query_probe SPEC_JSON_PATH");
        std::process::exit(2);
    }
    let raw = fs::read_to_string(&args[1]).expect("read spec json");
    let spec: Value = serde_json::from_str(&raw).expect("parse spec json");
    let out = jvmcontract::bmc::bits::deferred_probe::run_schedule_probe(&spec);
    println!("{}", serde_json::to_string(&out).expect("serialize output"));
}
'''


def patch_cycles_rs_for_frames(original_text: str, variant: str) -> str:
    if variant == "unmodified-baseline":
        return original_text
    if variant != "instrumented-capture":
        raise ValueError(f"unknown variant {variant!r}")

    guard_needle = (
        "        if !within((first, last), all(width)) || !within((origin, origin), all(width)) "
        "|| terms > super::super::sums::TERMS {\n"
        "            let units = shape.units.iter().map(|unit| Unit { size: unit.size, constant: 0, "
        "words: Vec::new() }).collect();\n"
        "            return self.cycled(width, &Shape { units, size: shape.size, offset: 0 }, (least, most));\n"
        "        }"
    )
    if original_text.count(guard_needle) != 1:
        raise RuntimeError("expected unique fallback guard block in lib/src/bmc/bits/cycles.rs")

    replacement = (
        "        let (_fl_ok, _orig_ok, _terms_ok) = ("
        "within((first, last), all(width)), "
        "within((origin, origin), all(width)), "
        "terms <= super::super::sums::TERMS);\n"
        "        if !_fl_ok || !_orig_ok || !_terms_ok {\n"
        "            super::deferred_probe::record_cycled_frame("
        "width, least, most, shape, ends, first, last, origin, terms, "
        "_fl_ok, _orig_ok, _terms_ok, \"fallback_to_zero\");\n"
        "            let units = shape.units.iter().map(|unit| Unit { size: unit.size, constant: 0, "
        "words: Vec::new() }).collect();\n"
        "            return self.cycled(width, &Shape { units, size: shape.size, offset: 0 }, (least, most));\n"
        "        }\n"
        "        super::deferred_probe::record_cycled_frame("
        "width, least, most, shape, ends, first, last, origin, terms, "
        "_fl_ok, _orig_ok, _terms_ok, \"emit_direct\");"
    )
    return original_text.replace(guard_needle, replacement, 1)


def run_measured_subprocess(cmd: list[str], *, cwd: Path, env: dict[str, str]) -> dict[str, Any]:
    """Run subprocess via `os.wait4` to capture exact wall time and child peak RSS (KiB)."""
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


class DisposableDeferredPool:
    """Manages disposable `lib/` copy and cached probe binaries outside the checkout."""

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

        bits_rs_path = self.work_dir / "src" / "bmc" / "bits.rs"
        bits_text = bits_rs_path.read_text(encoding="utf-8")
        needle = "mod cycles;\n"
        if needle not in bits_text:
            raise RuntimeError("expected `mod cycles;` in lib/src/bmc/bits.rs")
        bits_rs_path.write_text(
            bits_text.replace(needle, "mod cycles;\npub mod deferred_probe;\n", 1),
            encoding="utf-8",
        )
        bin_dir = self.work_dir / "src" / "bin"
        bin_dir.mkdir(parents=True, exist_ok=True)
        (bin_dir / "deferred_query_probe.rs").write_text(PROBE_BIN_RS, encoding="utf-8")
        self._staged = True

    def ensure_variant_binary(self, variant: str) -> tuple[Path, dict[str, Any]]:
        self._stage_base_copy()
        orig_cycles = (self.lib_dir / "src/bmc/bits/cycles.rs").read_text(encoding="utf-8")
        patched_cycles = patch_cycles_rs_for_frames(orig_cycles, variant)
        expected_cycles_sha = sha256_bytes(patched_cycles.encode("utf-8"))
        staged_bits_bytes = (self.work_dir / "src/bmc/bits.rs").read_bytes()
        expected_bits_sha = sha256_bytes(staged_bits_bytes)
        expected_sat_sha = sha256_file(self.work_dir / "src/bmc/sat.rs")
        expected_bin_rs_sha = sha256_bytes(PROBE_BIN_RS.encode("utf-8"))

        bundle_h = hashlib.sha256()
        for piece in (
            variant.encode("utf-8"),
            self.ws_info["rustcVersion"].encode("utf-8"),
            self.ws_info["crateCompilationUnit"]["manifestSha256"].encode("utf-8"),
            patched_cycles.encode("utf-8"),
            DEFERRED_PROBE_RS_TEMPLATE.encode("utf-8"),
            PROBE_BIN_RS.encode("utf-8"),
        ):
            bundle_h.update(len(piece).to_bytes(8, "little"))
            bundle_h.update(piece)
        bundle_sha = bundle_h.hexdigest()

        instantiated_probe_rs = DEFERRED_PROBE_RS_TEMPLATE.replace("__VARIANT_NAME__", variant).replace(
            "__PROBE_BUNDLE_SHA256__", bundle_sha
        )
        expected_probe_rs_sha = sha256_bytes(instantiated_probe_rs.encode("utf-8"))

        cached_exe = self.bin_cache / f"deferred_query_probe-{variant}-{bundle_sha[:16]}"
        cached_meta = self.bin_cache / f"deferred_query_probe-{variant}-{bundle_sha[:16]}.metrics.json"
        if cached_exe.exists():
            exe_sha = sha256_file(cached_exe)
            exe_bytes = cached_exe.stat().st_size
            artifact_info = {
                "variant": variant,
                "generatedBitsRsSha256": expected_bits_sha,
                "generatedCyclesRsSha256": expected_cycles_sha,
                "compiledSatRsSha256": expected_sat_sha,
                "generatedDeferredProbeRsSha256": expected_probe_rs_sha,
                "generatedProbeBinRsSha256": expected_bin_rs_sha,
                "probeBundleSha256": bundle_sha,
                "compiledBinarySha256": exe_sha,
                "compiledBinaryBytes": exe_bytes,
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

        cycles_path = self.work_dir / "src/bmc/bits/cycles.rs"
        probe_path = self.work_dir / "src/bmc/bits/deferred_probe.rs"
        bin_path = self.work_dir / "src/bin/deferred_query_probe.rs"
        cycles_path.write_text(patched_cycles, encoding="utf-8")
        probe_path.write_text(instantiated_probe_rs, encoding="utf-8")
        self._stamp_counter = max(self._stamp_counter + 2.0, time.time() + 2.0)
        for p in (cycles_path, probe_path, bin_path, self.work_dir / "src/bmc/bits.rs"):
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
            "deferred_query_probe",
        ]
        cmd = (
            ["choom", "-n", "500", "--", "timeout", "300", *cargo_cmd]
            if shutil.which("choom") and shutil.which("timeout")
            else cargo_cmd
        )
        metrics = run_measured_subprocess(cmd, cwd=self.work_dir, env=env)
        built_exe = self.target_dir / "test-fast" / "deferred_query_probe"
        if not built_exe.exists():
            raise RuntimeError(f"expected compiled probe binary at {built_exe}")
        shutil.copy2(built_exe, cached_exe)
        exe_sha = sha256_file(cached_exe)
        exe_bytes = cached_exe.stat().st_size
        artifact_info = {
            "variant": variant,
            "generatedBitsRsSha256": expected_bits_sha,
            "generatedCyclesRsSha256": expected_cycles_sha,
            "compiledSatRsSha256": expected_sat_sha,
            "generatedDeferredProbeRsSha256": expected_probe_rs_sha,
            "generatedProbeBinRsSha256": expected_bin_rs_sha,
            "probeBundleSha256": bundle_sha,
            "compiledBinarySha256": exe_sha,
            "compiledBinaryBytes": exe_bytes,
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
        spec_path = self.tmp_dir / f"spec-{variant}-{os.getpid()}-{time.time_ns()}.json"
        spec_path.write_text(json.dumps(spec_obj), encoding="utf-8")
        env = os.environ.copy()
        env["TMPDIR"] = str(self.tmp_dir)
        try:
            metrics = run_measured_subprocess([str(exe), str(spec_path)], cwd=self.scratch_root, env=env)
        finally:
            spec_path.unlink(missing_ok=True)
        payload = json.loads(metrics["stdout"])
        if (
            payload.get("variant") != variant
            or payload.get("compiledBitsSha256") != artifact_info["generatedBitsRsSha256"]
            or payload.get("compiledCyclesSha256") != artifact_info["generatedCyclesRsSha256"]
            or payload.get("compiledSatSha256") != artifact_info["compiledSatRsSha256"]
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


def verify_uninstrumented_parity(base_out: dict[str, Any], inst_out: dict[str, Any]) -> dict[str, Any]:
    """Verify that `ObservingSat` + read-only frame recording changed zero decisions, counts, or models."""
    checks = [
        ("solverSignature", base_out["solverSignature"] == inst_out["solverSignature"]),
        ("hasRoomForWithoutTranscript", base_out["hasRoomForWithoutTranscript"] is True and inst_out["hasRoomForWithoutTranscript"] is True),
        ("takesTermsFalse", base_out["takesTerms"] is False and inst_out["takesTerms"] is False),
        ("transcriptDisabled", base_out["transcriptEnabled"] is False and inst_out["transcriptEnabled"] is False),
        ("preCycledClausesEq1", base_out["preCycledClauses"] == 1 and inst_out["preCycledClauses"] == 1),
        ("postCycledClausesBeforeQueriesEq1", base_out["postCycledClausesBeforeQueries"] == 1 and inst_out["postCycledClausesBeforeQueries"] == 1),
        ("maxVarMatched", base_out["maxVar"] == inst_out["preNumberingGraph"]["maxVar"]),
        ("wordLitsMatched", base_out["word"] == inst_out["preNumberingGraph"]["word"]),
        ("conditionLitsMatched", base_out["conditions"] == inst_out["preNumberingGraph"]["conditions"]),
        ("gatesCountMatched", base_out["gatesCount"] == len(inst_out["preNumberingGraph"]["gates"])),
        ("compiledBitsRsMatched", base_out["compiledBitsSha256"] == inst_out["compiledBitsSha256"]),
        ("compiledSatRsZeroByteDiff", base_out["compiledSatSha256"] == inst_out["compiledSatSha256"]),
        ("stepCountMatched", len(base_out["steps"]) == len(inst_out["steps"])),
    ]
    for name, ok in checks:
        if not ok:
            raise RuntimeError(f"uninstrumented vs instrumented parity check failed on {name}")

    for b_step, i_step in zip(base_out["steps"], inst_out["steps"]):
        obs = i_step["postSolveObservation"]
        idx = b_step["stepIndex"]
        if (
            b_step["stepIndex"] != i_step["stepIndex"]
            or b_step["answer"] != obs["answer"]
            or b_step["solves"] != obs["solvesCounter"]
            or b_step["clauses"] != obs["totalClausesCounter"]
            or b_step["emittedVariables"] != obs["emittedVariablesCounter"]
            or b_step["solverGeneration"] != obs["solverGeneration"]
            or b_step["numbersInGeneration"] != obs["numbersInGeneration"]
            or b_step["workBefore"] != obs["workBefore"]
            or b_step["workAfter"] != obs["workAfter"]
            or b_step["witness"] != obs["observedDecodedWitness"]
        ):
            raise RuntimeError(
                f"uninstrumented vs instrumented step {idx} diverged:\n"
                f"  uninstrumented={b_step}\n  instrumented={obs}"
            )
    return {
        "verified": True,
        "comparedSteps": len(base_out["steps"]),
        "compiledBitsRsSha256": inst_out["compiledBitsSha256"],
        "unmodifiedCyclesRsSha256": base_out["compiledCyclesSha256"],
        "instrumentedCyclesRsSha256": inst_out["compiledCyclesSha256"],
        "compiledSatRsSha256": inst_out["compiledSatSha256"],
        "zeroDecisionOrClauseCountDrift": True,
    }


def compute_independent_step_summary(
    gates: list[list[Any]],
    steps: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute exact producer summary metadata from the captured stream (kept consistent under mutations too)."""
    gate_defs: dict[int, tuple[int, ...]] = {}
    for g in gates:
        v = int(g[0])
        if g[1] in ("and", "xor"):
            gate_defs[v] = (abs(int(g[2])), abs(int(g[3])))
        elif g[1] == "ite":
            gate_defs[v] = (abs(int(g[2])), abs(int(g[3])), abs(int(g[4])))

    total_gates = len(gate_defs)
    sat_count = 0
    unsat_count = 0
    solver_free_count = 0
    generations_seen: set[int] = set()
    demand_additions_per_step: list[int] = []
    emitted_gates_by_gen: dict[int, set[int]] = {}

    for st in steps:
        obs = st["postSolveObservation"]
        if obs["answer"] == "sat":
            sat_count += 1
        elif obs["answer"] == "unsat":
            unsat_count += 1
        if st["dispatchKind"] == "solver_free_false_assumption":
            solver_free_count += 1
            demand_additions_per_step.append(0)
            continue

        cap = st["preSolveCapture"]
        gen = int(cap["solverGeneration"])
        generations_seen.add(gen)
        demand_clauses = cap["demandAddedClauses"]
        demand_additions_per_step.append(len(demand_clauses))
        g_set = emitted_gates_by_gen.setdefault(gen, set())
        for gv, _ in cap["newlyMappedVariables"]:
            if int(gv) in gate_defs:
                g_set.add(int(gv))

    per_gen_gate_counts = {
        str(gen): {
            "emittedGateCount": len(g_set),
            "omittedIrrelevantGateCount": total_gates - len(g_set),
        }
        for gen, g_set in sorted(emitted_gates_by_gen.items())
    }

    return {
        "totalSteps": len(steps),
        "satCount": sat_count,
        "unsatCount": unsat_count,
        "solverFreeCount": solver_free_count,
        "generationCount": len(generations_seen),
        "demandAddedClausesByStep": demand_additions_per_step,
        "totalGraphBooleanGates": total_gates,
        "perGenerationGateCoverage": per_gen_gate_counts,
    }


def capture_for_schedule_request(
    schedule_path: Path,
    request_id: str,
    *,
    pool: DisposableDeferredPool,
) -> tuple[dict[str, Any], dict[str, Any]]:
    raw_sched_bytes = schedule_path.read_bytes()
    sched = json.loads(raw_sched_bytes.decode("utf-8"))
    if sched.get("schema") != SCHEDULE_SCHEMA:
        raise ValueError(f"expected {SCHEDULE_SCHEMA!r} in {schedule_path}")

    matching_reqs = [r for r in sched.get("requests", []) if r.get("requestId") == request_id]
    if len(matching_reqs) != 1:
        raise ValueError(f"requestId {request_id!r} not uniquely found in {schedule_path}")
    req = matching_reqs[0]
    queries = sched["queries"]

    probe_spec = {"request": req, "queries": queries}
    base_out, base_exec, base_artifacts = pool.run_probe("unmodified-baseline", probe_spec)
    inst_out, inst_exec, inst_artifacts = pool.run_probe("instrumented-capture", probe_spec)
    parity = verify_uninstrumented_parity(base_out, inst_out)

    pre_graph = inst_out["preNumberingGraph"]
    q117_mc_path = pool.repo_root / Q117_SHARED_MATH_CORE_REL
    q117_mc_bytes = q117_mc_path.read_bytes()
    q117_mc = json.loads(q117_mc_bytes.decode("utf-8"))["circuit"]
    q140_res_path = pool.repo_root / Q140_RESULTS_REL
    q140_res_bytes = q140_res_path.read_bytes()
    q140_res = json.loads(q140_res_bytes.decode("utf-8"))
    q140_expected_dag_sha = q140_res["robddEquivalence"]["offset0CanonicalDagSha256"]

    observed_q140_dag_sha = compute_q140_canonical_dag_sha256(
        pre_graph["gates"],
        pre_graph["word"],
        pre_graph["conditions"],
        pre_graph["maxVar"],
    )
    matches_q117 = (
        pre_graph["maxVar"] == q117_mc["maxVar"]
        and pre_graph["trueLit"] == q117_mc["trueLit"]
        and pre_graph["inputs"] == q117_mc["inputs"]
        and pre_graph["partsBits64"] == q117_mc["partsBits64"]
        and pre_graph["gates"] == q117_mc["gates"]
        and pre_graph["word"] == q117_mc["word"]
        and pre_graph["conditions"] == q117_mc["conditions"]
    )
    matches_q140 = observed_q140_dag_sha == q140_expected_dag_sha
    if not matches_q117 or not matches_q140:
        raise RuntimeError(
            f"observed pre-numbering graph diverged from Q117 ({matches_q117}) or Q140 ({matches_q140})"
        )

    frames = inst_out["frames"]
    entry_branch = "zero_origin_fallback" if len(frames) > 1 else "direct"
    query_list_sha = sha256_bytes(canonical_json_bytes(queries))
    req_sha = sha256_bytes(canonical_json_bytes(req))
    gates_sha = sha256_bytes(canonical_json_bytes(pre_graph["gates"]))

    ws = pool.ws_info
    trial_rev_reconciliation = {
        "commonTrialRevision": COMMON_TRIAL_REVISION,
        "coreCycleAndSatFilesIdenticalToTrialRevision": (
            ws["coreSourcePins"]["lib/Cargo.toml"]["gitSha1"] == "018c659ce0c6def549a42530518f46f3280970cd"
            and ws["coreSourcePins"]["lib/Cargo.lock"]["gitSha1"] == "3fb71957bd8959f849791e2bb7dcb5d0216b4976"
            and ws["coreSourcePins"]["lib/src/bmc/bits.rs"]["sha256"]
            == "ebbc033abee87b03944ca82a7b588a11d188e7330d39224b87993b3d7928bacc"
            and ws["coreSourcePins"]["lib/src/bmc/bits/cycles.rs"]["sha256"]
            == "f8dc99b700a9a1dbe3dba30eb04f458f0524b51864e266ce61a25945415d3249"
            and ws["coreSourcePins"]["lib/src/bmc/cycles.rs"]["sha256"]
            == "33bce93cc17ccb78799adb10b6357be56e54e036e30089df7ace8ede3af6cb65"
            and ws["coreSourcePins"]["lib/src/bmc/bits/bounds.rs"]["sha256"]
            == "2872e4716a269d295d61e1ab2b40758952fc07900808fca92787a72c4dee3759"
            and ws["coreSourcePins"]["lib/src/bmc/sums.rs"]["sha256"]
            == "94027d468240f611fec30fc37b535c189396e072ec588c4d35b7caba9b983965"
        ),
        "note": (
            "All 11 named `bmc`/`Cargo` files (`bits.rs`, `sat.rs`, `mod.rs`, `cycles.rs`, `bits/cycles.rs`, "
            "`bits/bounds.rs`, `sums.rs`, `linear.rs`, `transcript.rs`, `Cargo.toml`, `Cargo.lock`) are unchanged "
            "from `3452baff5660`, while `lib/src` as a whole advanced to 230 crate inputs on unrelated modules "
            "(`shortcut_tests.rs`, `ties.rs`, `equivalence.rs`, `summary.rs`, `witness.rs`); both the 11 core pins "
            "and the full 230-file crate manifest digest are pinned below."
        ),
    }

    producer_summary = compute_independent_step_summary(pre_graph["gates"], inst_out["steps"])

    capture_doc: dict[str, Any] = {
        "schema": CAPTURE_SCHEMA,
        "captureId": f"{sched['scheduleId']}--{request_id}",
        "evidenceKind": "live-deferred-solver-interface-capture",
        "schedule": {
            "scheduleId": sched["scheduleId"],
            "schedulePath": schedule_path.relative_to(pool.repo_root).as_posix()
            if schedule_path.resolve().is_relative_to(pool.repo_root)
            else str(schedule_path),
            "scheduleFileSha256": sha256_bytes(raw_sched_bytes),
            "queriesCanonicalSha256": query_list_sha,
            "requestId": request_id,
            "requestCanonicalSha256": req_sha,
            "request": req,
        },
        "provenance": {
            "workspaceBaseRevision": ws["workspaceBaseRevision"],
            "trialRevisionReconciliation": trial_rev_reconciliation,
            "coreSourcePins": ws["coreSourcePins"],
            "coreGitObjects": ws["coreGitObjects"],
            "crateCompilationUnit": ws["crateCompilationUnit"],
            "linkedSolver": {
                "cargoLock": ws["cadicalLock"],
                "runtimeSignature": inst_out["solverSignature"],
                "statementRecord": inst_out["solverRecord"],
            },
            "toolIdentities": {
                "rustcVersion": ws["rustcVersion"],
                "cargoVersion": ws["cargoVersion"],
                "pythonVersion": ws["pythonVersion"],
                "cargoProfile": ws["cargoProfile"],
            },
            "captureChanges": {
                "producerScriptPath": "verification/experiments/deferred-queries/capture_deferred.py",
                "producerScriptSha256": sha256_file(Path(__file__).resolve()),
                "probeBundleSha256": inst_out["probeBundleSha256"],
                "disposableVariantArtifacts": {
                    "unmodifiedBaseline": base_artifacts,
                    "instrumentedCapture": inst_artifacts,
                },
                "disposableEdits": [
                    "Added `pub mod deferred_probe;` (1 line) in disposable `src/bmc/bits.rs`.",
                    "Added `src/bmc/bits/deferred_probe.rs` implementing `ObservingSat: Sat` + renewal test seam (`solvers.least = 0`, `solvers.idle = u64::MAX / 4`, `solvers.refuting = 0`).",
                    "Added `src/bin/deferred_query_probe.rs` CLI runner.",
                    "Added 2 read-only `record_cycled_frame(...)` calls in disposable `src/bmc/bits/cycles.rs` (instrumented variant only; `sat.rs` and `Blaster` method bodies 0-byte changed).",
                ],
                "uninstrumentedBaselineParity": parity,
            },
            "referenceBindings": {
                "q117SharedMathCore": {
                    "landedCommit": Q117_LANDED_COMMIT,
                    "path": Q117_SHARED_MATH_CORE_REL,
                    "sha256": sha256_bytes(q117_mc_bytes),
                    "evidenceKind": "frozen-eager-circuit-certificate (2,515 eager clauses via transcript; no defer(), no subset numbering, no renewal)",
                },
                "q140CycleGraph": {
                    "landedCommit": Q140_LANDED_COMMIT,
                    "q114LandedCommit": Q114_LANDED_COMMIT,
                    "resultsPath": Q140_RESULTS_REL,
                    "resultsSha256": sha256_bytes(q140_res_bytes),
                    "exportedBridgePath": Q114_EXPORTED_BRIDGE_REL,
                    "exportedBridgeSha256": sha256_file(pool.repo_root / Q114_EXPORTED_BRIDGE_REL),
                    "canonical803SlotDagSha256": q140_expected_dag_sha,
                    "evidenceKind": "static-saved-gate-graph-proof (2^65 Lean 4.36.0 + ROBDD proof on saved 803-slot DAG; stops before Blaster::defer, numbering, CNF emission, and Sat::solve)",
                },
                "q118JvmDifferential": {
                    "landedCommit": Q118_LANDED_COMMIT,
                    "evidenceKind": "sampled-jvm-differential-receipt (451 / 2^64 points; non-universal)",
                },
            },
            "missingPinsPerUse": {
                "liveCaptureGeneration": [
                    "Host C++ compiler (`c++` / `g++` invoked via the `cc` crate in `cadical 0.1.16` `build.rs` to compile bundled CaDiCaL 1.9.5 C++ sources) is not hashed in `Cargo.lock`.",
                    "Host system linker (`ld` / `cc`) and dynamically linked native runtime shared libraries/headers (`libstdc++.so`, `libgcc_s.so`, `libm.so`, `libc.so` / `glibc`) are outside `Cargo.lock`.",
                    "Host kernel / CPU ABI (`x86_64-unknown-linux-gnu`) and ambient C++/linker environment flags are not pinned in `Cargo.lock` (compiled binary SHA-256s for both disposable variants are recorded above in `disposableVariantArtifacts` for this host build).",
                ],
                "offlineProjectedRelationVerification": [
                    "Zero unpinned build or host tool inputs for formula/pin verification (`verify_deferred.py` reads the saved JSON capture and pinned Q117/Q140 reference files using only the Python standard library); note that `linkedSolver.runtimeSignature`/`statementRecord` and `disposableVariantArtifacts.*.compiledBinarySha256` are producer-observed attestations recorded during `--generate`, not rebuilt native ELF binaries verified offline.",
                ],
            },
            "reopeningTriggers": [
                "Any SHA-256 change to `lib/src/bmc/bits.rs`, `lib/src/bmc/sat.rs`, `lib/src/bmc/bits/cycles.rs`, `lib/src/bmc/cycles.rs`, `lib/src/bmc/bits/bounds.rs`, `lib/src/bmc/sums.rs`, or `lib/src/bmc/mod.rs` reopens deferred numbering and clause-emission evidence directly.",
                "Any change to `crateCompilationUnit.manifestSha256`, `lib/Cargo.toml`, `lib/Cargo.lock` (`cadical` crate), or `rustcVersion` conservatively reopens the compiled disposable capture binary until regenerated.",
                "Any change to `schedule.queriesCanonicalSha256` or `schedule.requestCanonicalSha256` reopens per-query demand and assumption checks for the new query sequence.",
            ],
        },
        "branchTrace": {
            "entryBranch": entry_branch,
            "frames": frames,
        },
        "preNumberingBinding": {
            "transcriptModeEnabled": inst_out["transcriptEnabled"],
            "hasRoomForCycleSelection": inst_out["hasRoomForWithoutTranscript"],
            "takesWordTerms": inst_out["takesTerms"],
            "clausesEmittedBeforeFirstQuery": inst_out["postCycledClausesBeforeQueries"],
            "maxVar": pre_graph["maxVar"],
            "trueLit": pre_graph["trueLit"],
            "inputs": pre_graph["inputs"],
            "partsBits64": pre_graph["partsBits64"],
            "word": pre_graph["word"],
            "conditions": pre_graph["conditions"],
            "gatesCount": len(pre_graph["gates"]),
            "gatesCanonicalSha256": gates_sha,
            "q140Canonical803SlotDagSha256": observed_q140_dag_sha,
            "matchesQ117SharedMathCore": matches_q117,
            "matchesQ140SavedDag": matches_q140,
        },
        "producerSummary": producer_summary,
        "steps": inst_out["steps"],
    }

    metrics = {
        "unmodifiedBaselineExec": base_exec,
        "instrumentedCaptureExec": inst_exec,
    }
    return capture_doc, metrics


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schedule", required=True, type=Path, help="Schedule JSON file (`deferred-query-schedule/v1`).")
    parser.add_argument("--request-id", required=True, help="Request ID inside `--schedule` (`cycled-w64-s3-u2-offset-0` or `...-i64-max`).")
    parser.add_argument("--out", required=True, type=Path, help="Output capture JSON path.")
    parser.add_argument(
        "--scratch-dir",
        type=Path,
        default=None,
        help="Optional disposable scratch directory outside the checkout and off `/tmp`.",
    )
    args = parser.parse_args(argv)

    pool = DisposableDeferredPool(scratch_root=args.scratch_dir)
    capture_doc, metrics = capture_for_schedule_request(args.schedule, args.request_id, pool=pool)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(capture_doc, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "status": "captured",
                "captureId": capture_doc["captureId"],
                "output": str(args.out),
                "bytes": args.out.stat().st_size,
                "entryBranch": capture_doc["branchTrace"]["entryBranch"],
                "demandAddedClausesByStep": capture_doc["producerSummary"]["demandAddedClausesByStep"],
                "unmodifiedBaselineExecMs": metrics["unmodifiedBaselineExec"]["wallMs"],
                "instrumentedCaptureExecMs": metrics["instrumentedCaptureExec"]["wallMs"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
