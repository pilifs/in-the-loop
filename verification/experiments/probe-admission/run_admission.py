#!/usr/bin/env python3
"""Opt-in Q141 diagnostic runner (`verification/experiments/probe-admission/run_admission.py`).

Checks whether a native `property::run` proof's actual deciding pass admitted the raw typed
non-vacuity witness produced by its separate `equivalence::vacuity` reachability probe.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any

EXPERIMENT_DIR = Path(__file__).resolve().parent
REPO_ROOT = EXPERIMENT_DIR.parents[2]
if str(EXPERIMENT_DIR) not in sys.path:
    sys.path.insert(0, str(EXPERIMENT_DIR))

import admission_core  # noqa: E402

WHOLE_JAVA = REPO_ROOT / "lib/tests/fixtures/arithmetic/Whole.java"
GUARD_ORACLE_JAVA = EXPERIMENT_DIR / "GuardOracle.java"
PROBE_DRIVER_RS = EXPERIMENT_DIR / "probe_driver.rs"

EXPECTED_WHOLE_CLASS_SHA256_REL8 = (
    "9a82d2450ebea96766c87d15d60ad8cf85ba941ba7563bda96085f5089f6ef71"
)

BROAD_GUARD = "millis >= -62167219200000L && millis <= 253402300799999L"
NEGATIVE_NON_I32_GUARD = "millis >= -62167219200000L && millis <= -4294967297L"
DISJOINT_TWO_BRANCH_GUARD = "millis <= -8640000000L || millis >= 8640000000L"
NARROW_BYPASS_GUARD = "millis >= 0L && millis < 100L"
VACUOUS_GUARD = "millis > 0L && millis < 0L"

REQUIRED_CAPPED_INVOCATION = (
    "systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 "
    "choom -n 500 -- timeout 300 "
    "python3 verification/experiments/probe-admission/run_admission.py --mode live"
)


def default_cache_root() -> Path:
    env_tmp = os.environ.get("TMPDIR", "").strip()
    if env_tmp and not env_tmp.startswith("/tmp"):
        base = Path(env_tmp).expanduser().resolve()
    else:
        base = (Path.home() / ".cache/in-the-loop").resolve()
    root = base / "probe-admission-q141"
    root.mkdir(parents=True, exist_ok=True)
    return root


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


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
    """Strictly require a 4 GiB no-swap cgroup + choom 500 cap (enclosing or via systemd-run).

    Never falls back to an uncapped Cargo/SAT probe when the systemd user bus is unavailable.
    """
    enclosing = inspect_enclosing_cgroup_4g()
    if enclosing.get("active"):
        return True, [], {
            "enforced": True,
            "mode": "enclosing-systemd-cgroup-4G-choom-500",
            "enclosing_cgroup": enclosing,
            "per_command_timeout_seconds": 180,
            "cargo_build_jobs": 3,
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
            "required_invocation": REQUIRED_CAPPED_INVOCATION,
        }
    return False, [], {
        "enforced": False,
        "mode": "unavailable-4g-cgroup-scope",
        "enclosing_cgroup": enclosing,
        "systemd_run_stderr": probe.stderr.strip(),
        "required_invocation": REQUIRED_CAPPED_INVOCATION,
    }


def compile_java_fixtures(classes_dir: Path) -> dict[str, Any]:
    """Compile `Whole.java` (`--release 8 -g -parameters`) and `GuardOracle.java` into scratch."""
    classes_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["javac", "--release", "8", "-g", "-parameters", "-d", str(classes_dir), str(WHOLE_JAVA)],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    whole_class = classes_dir / "Whole.class"
    whole_sha = sha256_file(whole_class)
    oracle_dir = classes_dir.parent / "oracle_classes"
    oracle_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "javac",
            "--release",
            "8",
            "-cp",
            str(classes_dir),
            "-d",
            str(oracle_dir),
            str(GUARD_ORACLE_JAVA),
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    return {
        "whole_java_sha256": sha256_file(WHOLE_JAVA),
        "whole_class_sha256": whole_sha,
        "matches_expected_rel8_whole_class_sha256": whole_sha == EXPECTED_WHOLE_CLASS_SHA256_REL8,
        "classes_dir": str(classes_dir),
        "oracle_dir": str(oracle_dir),
    }


def run_jvm_guard_oracle(
    classes_dir: Path, oracle_dir: Path, guard_id: str, raw_decimal: str
) -> dict[str, Any]:
    cp = f"{classes_dir}{os.pathsep}{oracle_dir}"
    proc = subprocess.run(
        ["java", "-Xmx256m", "-cp", cp, "GuardOracle", guard_id, str(raw_decimal)],
        check=True,
        capture_output=True,
        text=True,
        timeout=20,
    )
    parsed = json.loads(proc.stdout)
    parsed["oracle_output_sha256"] = sha256_text(proc.stdout)
    return parsed


# Exact disposable anchors against `lib/src/` on base 58a24de09c8eb18f73ef9492093ab665c92de599.
BMC_MOD_ANCHOR = "pub mod lrat;\n"
BMC_MOD_REPL = "pub mod lrat;\npub mod probe_admission;\n"

BMC_CHECK_TARGET = """pub fn check(cp: &ClassPath, class: &str, method: &str, options: &Options) -> Result<Outcome, Error> {
    let started = Instant::now();
    let (given, mut options) = (options.timeout, options.clone());
    let first = cycles::check(&mut options, |options| check_once(cp, class, method, options))?;
    let first = one_by_one::in_parts(first, |part| {
        cycles::check(&mut Options { part, timeout: given.saturating_sub(started.elapsed()), ..options.clone() }, |options| check_once(cp, class, method, options))
    })?;
    let options = &options;
    if first.verdict != Verdict::Unverifiable || first.calls_as_one_function == 0 {
        return Ok(first);
    }
    let left = given.saturating_sub(started.elapsed());
    // With no time left the second run would end at once, and its account would hide the first's.
    if left < Duration::from_secs(1) {
        return Ok(first);
    }
    let mut as_written = Options { calls_as_one_function: false, timeout: left, ..options.clone() };
    let mut second = cycles::check(&mut as_written, |options| check_once(cp, class, method, options))?;
    second.calls_as_written = true;
    Ok(second)
}"""

BMC_CHECK_REPL = """pub fn check(cp: &ClassPath, class: &str, method: &str, options: &Options) -> Result<Outcome, Error> {
    let _adm_check = probe_admission::begin_bmc_check(class, method);
    let _adm_res = (|| -> Result<Outcome, Error> {
        let started = Instant::now();
        let (given, mut options) = (options.timeout, options.clone());
        let first = cycles::check(&mut options, |options| check_once(cp, class, method, options))?;
        let first = one_by_one::in_parts(first, |part| {
            cycles::check(&mut Options { part, timeout: given.saturating_sub(started.elapsed()), ..options.clone() }, |options| check_once(cp, class, method, options))
        })?;
        let options = &options;
        if first.verdict != Verdict::Unverifiable || first.calls_as_one_function == 0 {
            return Ok(first);
        }
        let left = given.saturating_sub(started.elapsed());
        // With no time left the second run would end at once, and its account would hide the first's.
        if left < Duration::from_secs(1) {
            return Ok(first);
        }
        let mut as_written = Options { calls_as_one_function: false, timeout: left, ..options.clone() };
        let mut second = cycles::check(&mut as_written, |options| check_once(cp, class, method, options))?;
        second.calls_as_written = true;
        Ok(second)
    })();
    if let Ok(ref out) = _adm_res {
        probe_admission::finish_bmc_check(_adm_check, out);
    }
    _adm_res
}"""

CHECK_ONCE_ENTRY_TARGET = """    let m = harness.method_by_name(method).ok_or_else(|| Error::new(format!("no method {method} in {class}")))?.clone();
    let descriptor = MethodDescriptor::parse(&m.descriptor)?;"""

CHECK_ONCE_ENTRY_REPL = """    let m = harness.method_by_name(method).ok_or_else(|| Error::new(format!("no method {method} in {class}")))?.clone();
    let descriptor = MethodDescriptor::parse(&m.descriptor)?;
    let _adm_pass = probe_admission::begin_pass(class, method, &m, options.calls_as_one_function);"""

CHECK_ONCE_SETUP_TARGET = """        let mut first = Path { frames: vec![Frame::new(harness.clone(), m.name.clone(), code, locals)],"""

CHECK_ONCE_SETUP_REPL = """        probe_admission::record_pass_setup(_adm_pass, &engine, &harness, &code, &cond, options.part != one_by_one::Part::default());
        let mut first = Path { frames: vec![Frame::new(harness.clone(), m.name.clone(), code, locals)],"""

CHECK_ONCE_EXIT_TARGET = """        if let Some(written) = engine.b.finish_transcript(&last.replace('\\n', " ")) {
            let path = out.transcript.clone().unwrap_or_default();
            written.map_err(|e| Error::new(format!("cannot write the transcript {}: {e}", path.display())))?;
        }
    }
    result"""

CHECK_ONCE_EXIT_REPL = """        if let Some(written) = engine.b.finish_transcript(&last.replace('\\n', " ")) {
            let path = out.transcript.clone().unwrap_or_default();
            written.map_err(|e| Error::new(format!("cannot write the transcript {}: {e}", path.display())))?;
        }
        probe_admission::finish_pass(_adm_pass, &engine.b, out);
    }
    result"""

RUN_FOR_PROOF_TARGET = """    let cp = crate::witness::classpath(entries.iter().chain(&gaps.class_dir).map(std::path::PathBuf::as_path))?.with_models(models).with_previous(gaps.previous.clone());
    let paired = gaps.previous.as_ref().filter(|p| p.fresh_states).cloned();"""

RUN_FOR_PROOF_REPL = """    let cp = crate::witness::classpath(entries.iter().chain(&gaps.class_dir).map(std::path::PathBuf::as_path))?.with_models(models).with_previous(gaps.previous.clone());
    let paired = gaps.previous.as_ref().filter(|p| p.fresh_states).cloned();
    let _adm_h_sha = entries.iter().find_map(|d| std::fs::read(d.join(format!("{class}.class"))).ok()).map(|b| crate::digest::sha256_hex(&b));
    probe_admission::set_next_harness_sha256(_adm_h_sha);"""

INVOKE_SITE_TARGET = """            Insn::InvokeStatic(index) => {
                let member = class.pool.member(index).map_err(|e| Stop::Unsupported(e.to_string()))?;
                return self.invoke_static(path, &class.name, &member);
            }
            Insn::InvokeSpecial(index) | Insn::InvokeVirtual(index) | Insn::InvokeInterface(index) => {
                let member = class.pool.member(index).map_err(|e| Stop::Unsupported(e.to_string()))?;
                return self.invoke_instance(path, &class.name, matches!(insn, Insn::InvokeSpecial(_)), &member);
            }"""

INVOKE_SITE_REPL = """            Insn::InvokeStatic(index) => {
                let member = class.pool.member(index).map_err(|e| Stop::Unsupported(e.to_string()))?;
                probe_admission::observe_call_site(path, self.guided.is_some(), &class.name, &member.owner, &member.name, &member.descriptor);
                return self.invoke_static(path, &class.name, &member);
            }
            Insn::InvokeSpecial(index) | Insn::InvokeVirtual(index) | Insn::InvokeInterface(index) => {
                let member = class.pool.member(index).map_err(|e| Stop::Unsupported(e.to_string()))?;
                probe_admission::observe_call_site(path, self.guided.is_some(), &class.name, &member.owner, &member.name, &member.descriptor);
                return self.invoke_instance(path, &class.name, matches!(insn, Insn::InvokeSpecial(_)), &member);
            }"""

CYCLES_BOUNDS_TARGET = """        let [first, last, from] = [first as i64, last as i64, shape.offset].map(|n| self.constant(n, width));"""

CYCLES_BOUNDS_REPL = """        let (_adm_eff_first, _adm_eff_last, _adm_mut): (i128, i128, Option<String>) =
            if let Some(m) = crate::bmc::probe_admission::should_apply_main_only_mutation() {
                (first.max(1), last, Some(m))
            } else {
                (first, last, None)
            };
        let [first, last, from] = [_adm_eff_first as i64, _adm_eff_last as i64, shape.offset].map(|n| self.constant(n, width));"""

CYCLES_PUSH_TARGET = """        self.cycled.push(Cycled { word: word.clone(), parts });
        let sum = self.sums.of(&word);"""

CYCLES_PUSH_REPL = """        let _adm_parts = parts.clone();
        let _adm_fresh: Vec<usize> = _adm_parts
            .iter()
            .map(|pb| {
                pb.iter()
                    .filter(|&&l| !is_const(l))
                    .map(|l| l.unsigned_abs() as usize)
                    .filter(|&v| matches!(self.def(v), Def::Input))
                    .collect::<HashSet<_>>()
                    .len()
            })
            .collect();
        self.cycled.push(Cycled { word: word.clone(), parts });
        let sum = self.sums.of(&word);
        crate::bmc::probe_admission::record_cycled_invocation(
            width,
            if shape.offset == 0 && shape.units.iter().all(|u| u.constant == 0 && u.words.is_empty()) {
                "ordinary_direct"
            } else {
                "nonzero_offset_direct"
            },
            shape.size,
            shape.offset,
            shape.units.iter().map(|u| (u.size, u.constant, u.words.len())).collect(),
            _adm_eff_first,
            _adm_eff_last,
            origin,
            &word,
            &_adm_parts,
            _adm_fresh,
            sum.constant(),
            sum.terms().iter().map(|t| t.1).collect(),
            _adm_mut,
        );"""

PROPERTY_CTX_TARGET = """    std::fs::write(harness_dir.join(format!("{}.class", harness::PROPERTY_CLASS)), &harness.bytes)?;"""

PROPERTY_CTX_REPL = """    crate::bmc::probe_admission::record_property_context(&options.classes, &class_internal, &method_name, &method.descriptor, &entry_types, &params, &options.assume, &harness.assertion_text, harness.assume.as_ref(), &harness.bytes, &harness.probe, over_objects, !layout.setup.is_empty());
    std::fs::write(harness_dir.join(format!("{}.class", harness::PROPERTY_CLASS)), &harness.bytes)?;"""

EQUIV_VACUITY_TARGET = """    let probe_dir = work.join("probe");
    std::fs::create_dir_all(&probe_dir)?;
    std::fs::write(probe_dir.join(format!("{class}.class")), probe)?;
    let mut probe_entries = vec![probe_dir.clone()];
    probe_entries.extend(entries.iter().cloned());
    let result = crate::bmc::run_for_proof(&probe_entries, models, class, harness::METHOD, unwind, max_array_length, timeout, gaps, parameters, &probe_dir)?;"""

EQUIV_VACUITY_REPL = """    let _adm_probe_scope = crate::bmc::probe_admission::enter_vacuity_probe();
    let probe_dir = work.join("probe");
    std::fs::create_dir_all(&probe_dir)?;
    std::fs::write(probe_dir.join(format!("{class}.class")), probe)?;
    let mut probe_entries = vec![probe_dir.clone()];
    probe_entries.extend(entries.iter().cloned());
    let result = crate::bmc::run_for_proof(&probe_entries, models, class, harness::METHOD, unwind, max_array_length, timeout, gaps, parameters, &probe_dir)?;
    crate::bmc::probe_admission::record_vacuity_probe(probe, &result);"""

BASELINE_BIN_SOURCE = """//! Uninstrumented baseline runner for Q141 (links against 100% unmodified `jvmcontract` lib).
use std::collections::HashMap;
use std::fs;
use std::path::PathBuf;
use std::time::Instant;

use jvmcontract::{property, Engine};
use serde_json::{json, Value};

fn parse_flags(args: &[String]) -> HashMap<String, String> {
    let mut map = HashMap::new();
    let mut i = 0;
    while i < args.len() {
        let key = args[i].strip_prefix("--").expect("expected --flag");
        if i + 1 < args.len() && !args[i + 1].starts_with("--") {
            map.insert(key.to_string(), args[i + 1].clone());
            i += 2;
        } else {
            map.insert(key.to_string(), String::from("true"));
            i += 1;
        }
    }
    map
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let flags = parse_flags(&args);
    let classes = PathBuf::from(&flags["classes"]);
    let target = &flags["target"];
    let base_work = PathBuf::from(&flags["work"]);
    let repeats: usize = flags.get("repeats").map_or(1, |v| v.parse().unwrap());
    let timeout_seconds: u64 = flags.get("timeout").map_or(30, |v| v.parse().unwrap());

    let make_opts = |sub: &str| {
        let mut opts = property::Options::new(std::slice::from_ref(&classes), target);
        opts.engine = Engine::Native;
        opts.jbmc = String::from("/nonexistent/jbmc");
        opts.timeout_seconds = timeout_seconds;
        opts.assume = flags.get("assume").cloned();
        opts.assert = flags.get("assert").cloned();
        opts.work = Some(base_work.join(sub));
        opts
    };

    if repeats > 1 {
        let _ = property::run(&make_opts("warmup")).unwrap();
    }

    let mut timings_ms = Vec::with_capacity(repeats);
    let mut last_outcome = None;
    for r in 0..repeats {
        let t0 = Instant::now();
        let outcome = property::run(&make_opts(&format!("iter-{r}"))).unwrap();
        timings_ms.push((t0.elapsed().as_secs_f64() * 1_000_000.0).round() / 1_000.0);
        last_outcome = Some(outcome);
    }

    let outcome = last_outcome.unwrap();
    let raw = serde_json::to_value(&outcome).unwrap();
    let native = raw.get("search").and_then(|s| s.get("native")).cloned().unwrap_or(Value::Null);
    let vacuity = raw.get("stated").and_then(|s| s.get("vacuity")).cloned().unwrap_or(Value::Null);
    let mut sorted = timings_ms.clone();
    sorted.sort_by(|a, b| a.partial_cmp(b).unwrap());
    let median_ms = sorted[sorted.len() / 2];

    let out = json!({
        "mode": "true_uninstrumented_lib_baseline",
        "target": target,
        "assume": outcome.assume,
        "assert": outcome.assert,
        "verdict": outcome.verdict,
        "vacuous": outcome.vacuous,
        "vacuity": vacuity,
        "native": native,
        "output": outcome.output,
        "repeats": repeats,
        "timings_ms": timings_ms,
        "median_run_ms": median_ms,
    });
    fs::write(&flags["out-json"], serde_json::to_string_pretty(&out).unwrap() + "\\n").unwrap();
}
"""


def replace_exact_once(text: str, target: str, replacement: str, label: str) -> str:
    count = text.count(target)
    if count != 1:
        raise RuntimeError(f"expected anchor {label!r} exactly once, found {count}")
    return text.replace(target, replacement, 1)


def sync_tree_exact(src_root: Path, dst_root: Path) -> int:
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


def stage_disposable_lib(work_lib: Path, *, instrumented: bool) -> dict[str, Any]:
    """Stage either an unmodified `lib/` copy (plus `src/bin/probe_baseline.rs`) or the disposable
    instrumented `lib/` copy into `work_lib` (under `~/.cache/in-the-loop/`).
    """
    src_lib = REPO_ROOT / "lib"
    synced_count = sync_tree_exact(src_lib, work_lib)
    now = time.time() + 1.0

    if not instrumented:
        for src_p in (src_lib / "src").rglob("*.rs"):
            rel = src_p.relative_to(src_lib)
            assert sha256_file(src_p) == sha256_file(work_lib / rel), (
                f"uninstrumented {rel} differed from checkout"
            )
        bin_dir = work_lib / "src/bin"
        bin_dir.mkdir(parents=True, exist_ok=True)
        baseline_bin = bin_dir / "probe_baseline.rs"
        baseline_bin.write_text(BASELINE_BIN_SOURCE, encoding="utf-8")
        os.utime(baseline_bin, (now, now))
        return {
            "variant": "uninstrumented_baseline",
            "synced_files": synced_count,
            "lib_src_modified": False,
        }

    bmc_mod = (src_lib / "src/bmc/mod.rs").read_text(encoding="utf-8")
    bmc_mod = replace_exact_once(bmc_mod, BMC_MOD_ANCHOR, BMC_MOD_REPL, "bmc_mod_decl")
    bmc_mod = replace_exact_once(bmc_mod, BMC_CHECK_TARGET, BMC_CHECK_REPL, "bmc_check_wrap")
    bmc_mod = replace_exact_once(
        bmc_mod, CHECK_ONCE_ENTRY_TARGET, CHECK_ONCE_ENTRY_REPL, "check_once_entry"
    )
    bmc_mod = replace_exact_once(
        bmc_mod, CHECK_ONCE_SETUP_TARGET, CHECK_ONCE_SETUP_REPL, "check_once_setup"
    )
    bmc_mod = replace_exact_once(
        bmc_mod, CHECK_ONCE_EXIT_TARGET, CHECK_ONCE_EXIT_REPL, "check_once_exit"
    )
    bmc_mod = replace_exact_once(
        bmc_mod, RUN_FOR_PROOF_TARGET, RUN_FOR_PROOF_REPL, "run_for_proof_with"
    )
    bmc_mod = replace_exact_once(bmc_mod, INVOKE_SITE_TARGET, INVOKE_SITE_REPL, "invoke_site")

    cycles_rs = (src_lib / "src/bmc/bits/cycles.rs").read_text(encoding="utf-8")
    cycles_rs = replace_exact_once(
        cycles_rs, CYCLES_BOUNDS_TARGET, CYCLES_BOUNDS_REPL, "cycles_bounds"
    )
    cycles_rs = replace_exact_once(cycles_rs, CYCLES_PUSH_TARGET, CYCLES_PUSH_REPL, "cycles_push")

    prop_rs = (src_lib / "src/property.rs").read_text(encoding="utf-8")
    prop_rs = replace_exact_once(prop_rs, PROPERTY_CTX_TARGET, PROPERTY_CTX_REPL, "property_ctx")

    equiv_rs = (src_lib / "src/equivalence.rs").read_text(encoding="utf-8")
    equiv_rs = replace_exact_once(
        equiv_rs, EQUIV_VACUITY_TARGET, EQUIV_VACUITY_REPL, "equiv_vacuity"
    )

    writes = {
        work_lib / "src/bmc/mod.rs": bmc_mod,
        work_lib / "src/bmc/bits/cycles.rs": cycles_rs,
        work_lib / "src/property.rs": prop_rs,
        work_lib / "src/equivalence.rs": equiv_rs,
        work_lib / "src/bmc/probe_admission.rs": PROBE_DRIVER_RS.read_text(encoding="utf-8"),
        work_lib / "src/bin/probe_admission.rs": (
            "fn main() {\n    jvmcontract::bmc::probe_admission::main_cli();\n}\n"
        ),
    }
    for dst, content in writes.items():
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.exists() or dst.read_text(encoding="utf-8") != content:
            dst.write_text(content, encoding="utf-8")
            os.utime(dst, (now, now))

    return {
        "variant": "instrumented_probe_admission",
        "synced_files": synced_count,
        "lib_src_modified_in_scratch_only": True,
    }


def run_capped(
    cmd: list[str],
    *,
    cap_prefix: list[str],
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    timeout: int = 180,
) -> subprocess.CompletedProcess[str]:
    full = [*cap_prefix, "timeout", str(timeout), *cmd]
    proc = subprocess.run(
        full,
        cwd=cwd,
        env=env,
        text=True,
        capture_output=True,
        timeout=timeout + 15,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"command failed (exit {proc.returncode}): {' '.join(full)}\n"
            f"stdout:\n{proc.stdout[-2000:]}\nstderr:\n{proc.stderr[-2000:]}"
        )
    return proc


def build_bound_jvm_receipt(
    target_method: str, assume_text: str, whole_class_sha256: str, jvm_ref: dict[str, Any]
) -> dict[str, Any]:
    ref_val = (
        jvm_ref["refuting_jvm_witness_twelve_is_later"]
        if target_method == "twelveIsLater"
        else jvm_ref["refuting_jvm_witness_up_to_twelve"]
    )
    return {
        "target_class": "Whole",
        "target_method": target_method,
        "target_descriptor": "(J)Z",
        "target_class_sha256": whole_class_sha256,
        "assume_text": assume_text,
        "refuting_input_i64": int(ref_val),
        "guard_holds_on_jvm": True,
        "target_returned_false_on_jvm": True,
        "java_runtime_version": jvm_ref["java_runtime_version"],
        "oracle_output_sha256": jvm_ref["oracle_output_sha256"],
    }


def run_captured_controls(work_root: Path) -> dict[str, Any]:
    """Run real-JVM `GuardOracle` + full 64-bit labeled captured-relation controls (< 2s)."""
    java_dir = work_root / "java_fixtures"
    fixture_info = compile_java_fixtures(java_dir / "classes")
    classes_dir = Path(fixture_info["classes_dir"])
    oracle_dir = Path(fixture_info["oracle_dir"])

    # 1. Positive cyclic case (broad signed long guard)
    broad_oracle_15 = run_jvm_guard_oracle(classes_dir, oracle_dir, "broad_calendar_range", "15")
    pkt_pos = admission_core.build_captured_cycled_packet(
        target_method="upToTwelve",
        assume_text=BROAD_GUARD,
        probe_witness_i64=15,
        engage_cycles=True,
    )
    res_pos = admission_core.evaluate_packet_in_python(pkt_pos, jvm_guard_oracle=broad_oracle_15)
    assert res_pos["category"] == "ADMITTED_BY_DECIDING_PASS", res_pos

    # 2. Positive cyclic case outside i32 (negative 64-bit two's-complement polarity check)
    neg_witness = -35_184_372_188_832
    neg_oracle = run_jvm_guard_oracle(
        classes_dir, oracle_dir, "negative_non_i32_range", str(neg_witness)
    )
    pkt_neg_i64 = admission_core.build_captured_cycled_packet(
        target_method="upToTwelve",
        assume_text=NEGATIVE_NON_I32_GUARD,
        probe_witness_i64=neg_witness,
        engage_cycles=True,
    )
    res_neg_i64 = admission_core.evaluate_packet_in_python(
        pkt_neg_i64, jvm_guard_oracle=neg_oracle
    )
    assert res_neg_i64["category"] == "ADMITTED_BY_DECIDING_PASS", res_neg_i64

    # 3. Multi-path disjunctive guard (`millis <= -8640000000L || millis >= 8640000000L`)
    disj_witness = 8_640_000_015
    disj_oracle = run_jvm_guard_oracle(
        classes_dir, oracle_dir, "disjoint_two_branch_range", str(disj_witness)
    )
    pkt_disj = admission_core.build_captured_cycled_packet(
        target_method="upToTwelve",
        assume_text=DISJOINT_TWO_BRANCH_GUARD,
        probe_witness_i64=disj_witness,
        engage_cycles=True,
    )
    res_disj = admission_core.evaluate_packet_in_python(pkt_disj, jvm_guard_oracle=disj_oracle)
    assert res_disj["category"] == "ADMITTED_BY_DECIDING_PASS", res_disj

    # 4. Alternative-decomposition existential control (rejecting 1 decomposition != lost input!)
    pkt_alt_one_dropped = admission_core.build_captured_cycled_packet(
        target_method="upToTwelve",
        assume_text=BROAD_GUARD,
        probe_witness_i64=15,
        alternative_two_encodings=True,
        drop_first_alternative_for_witness=15,
    )
    res_alt_admitted = admission_core.evaluate_packet_in_python(
        pkt_alt_one_dropped, jvm_guard_oracle=broad_oracle_15
    )
    assert res_alt_admitted["category"] == "ADMITTED_BY_DECIDING_PASS", res_alt_admitted

    pkt_alt_both_excluded = admission_core.build_captured_cycled_packet(
        target_method="upToTwelve",
        assume_text=BROAD_GUARD,
        probe_witness_i64=15,
        alternative_two_encodings=True,
        drop_first_alternative_for_witness=15,
        exclude_word_value=15,
    )
    res_alt_excluded = admission_core.evaluate_packet_in_python(
        pkt_alt_both_excluded, jvm_guard_oracle=broad_oracle_15
    )
    assert res_alt_excluded["category"] == "SURPRISING_LOST_INPUT", res_alt_excluded
    assert res_alt_excluded["control_only"] is True

    # 5. Ordinary cycle-bypass control (`effective_shapes == []`)
    narrow_oracle = run_jvm_guard_oracle(classes_dir, oracle_dir, "narrow_non_cyclic_range", "15")
    pkt_bypass = admission_core.build_captured_cycled_packet(
        target_method="upToTwelve",
        assume_text=NARROW_BYPASS_GUARD,
        probe_witness_i64=15,
        engage_cycles=False,
    )
    res_bypass = admission_core.evaluate_packet_in_python(pkt_bypass, jvm_guard_oracle=narrow_oracle)
    assert res_bypass["category"] == "ORDINARY_BYPASS_NO_CYCLES", res_bypass

    # 6. Isolated negative control (`drop_nonpositive_cycles`): labeled control-only lost input;
    #    confirming `CONFIRMED_FALSE_PRODUCTION_VERDICT` is explicitly refused on disposable/synthetic evidence!
    pkt_lost = admission_core.build_captured_cycled_packet(
        target_method="twelveIsLater",
        assume_text=BROAD_GUARD,
        probe_witness_i64=15,
        engage_cycles=True,
        mutation_drop_nonpositive_cycles=True,
    )
    res_lost = admission_core.evaluate_packet_in_python(
        pkt_lost,
        jvm_guard_oracle=broad_oracle_15,
    )
    assert (res_lost["category"], res_lost["subkind"], res_lost["control_only"]) == (
        "SURPRISING_LOST_INPUT",
        "disposable_mutation_lost_probe_witness",
        True,
    ), res_lost

    receipt = build_bound_jvm_receipt(
        "twelveIsLater", BROAD_GUARD, fixture_info["whole_class_sha256"], broad_oracle_15
    )
    res_refuse_false_prod_on_disposable = admission_core.evaluate_packet_in_python(
        pkt_lost,
        jvm_guard_oracle=broad_oracle_15,
        bound_jvm_refutation=receipt,
    )
    assert (
        res_refuse_false_prod_on_disposable["category"],
        res_refuse_false_prod_on_disposable["subkind"],
    ) == (
        "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
        "confirmed_false_production_verdict_withheld_requires_external_jvm_harness_replay",
    ), res_refuse_false_prod_on_disposable

    # 7. Control-only sign-bit flip (`flip_polarity_bit=63`) and neighbor override
    res_flip_msb = admission_core.evaluate_packet_in_python(
        pkt_pos, flip_polarity_bit=63
    )
    assert (res_flip_msb["category"], res_flip_msb["subkind"], res_flip_msb["control_only"]) == (
        "CONTROL_QUERY_ONLY",
        "control_query_outside_guard",
        True,
    ), res_flip_msb

    res_flip_lsb = admission_core.evaluate_packet_in_python(
        pkt_pos, flip_polarity_bit=0
    )
    assert (res_flip_lsb["category"], res_flip_lsb["subkind"], res_flip_lsb["control_only"]) == (
        "CONTROL_QUERY_ONLY",
        "control_query_sat",
        True,
    ), res_flip_lsb

    # 8. Edge & unconditional packet-integrity controls
    pkt_empty = admission_core.build_captured_cycled_packet(assume_text=None, probe_witness_i64=None)
    res_empty = admission_core.evaluate_packet_in_python(pkt_empty)
    assert (res_empty["category"], res_empty["subkind"]) == (
        "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
        "empty_guard_no_probe",
    )

    pkt_vac = admission_core.build_captured_cycled_packet(
        assume_text=VACUOUS_GUARD, probe_witness_i64=None, probe_verdict="Verified"
    )
    res_vac = admission_core.evaluate_packet_in_python(pkt_vac)
    assert (res_vac["category"], res_vac["subkind"]) == (
        "PROBE_FAILURE_OR_VACUOUS",
        "vacuous_guard",
    )

    res_missing_probe = admission_core.evaluate_packet_in_python(pkt_pos, drop_probe=True)
    assert (res_missing_probe["category"], res_missing_probe["subkind"]) == (
        "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
        "missing_probe_result",
    )

    res_missing_slot0 = admission_core.evaluate_packet_in_python(pkt_pos, drop_raw_slot0=True)
    assert (res_missing_slot0["category"], res_missing_slot0["subkind"]) == (
        "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
        "missing_raw_input_slot",
    )

    res_wrong_pass = admission_core.evaluate_packet_in_python(
        pkt_pos, expected_pass_id="check-1-pass-1"
    )
    assert (res_wrong_pass["category"], res_wrong_pass["subkind"]) == (
        "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
        "wrong_pass_identity",
    )

    res_bad_sha = admission_core.evaluate_packet_in_python(
        pkt_pos, expected_harness_sha256="0" * 64
    )
    assert (res_bad_sha["category"], res_bad_sha["subkind"]) == (
        "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
        "harness_digest_mismatch",
    )

    pkt_32bit_slot = copy.deepcopy(pkt_pos)
    pkt_32bit_slot["passes"][1]["input_slots"][0]["param_lits"] = pkt_32bit_slot["passes"][1][
        "input_slots"
    ][0]["param_lits"][:32]
    res_32bit_slot = admission_core.evaluate_packet_in_python(pkt_32bit_slot)
    assert (res_32bit_slot["category"], res_32bit_slot["subkind"]) == (
        "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
        "invalid_slot_binding",
    )

    pkt_lazy = admission_core.build_captured_cycled_packet(
        assume_text=BROAD_GUARD, probe_witness_i64=15, inject_unsupported_lazy_gate=True
    )
    res_lazy = admission_core.evaluate_packet_in_python(pkt_lazy, jvm_guard_oracle=broad_oracle_15)
    assert (res_lazy["category"], res_lazy["subkind"]) == (
        "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
        "unsupported_gate_kind_in_input_cone",
    )

    res_inconclusive = admission_core.evaluate_packet_in_python(
        pkt_pos, jvm_guard_oracle=broad_oracle_15, conflict_budget=0
    )
    assert (res_inconclusive["category"], res_inconclusive["subkind"]) == (
        "INCONCLUSIVE_SOLVER_OR_SCOPE",
        "inconclusive_solver_response",
    )

    return {
        "java_fixtures": fixture_info,
        "controls": {
            "positive_broad_cyclic": res_pos,
            "positive_negative_non_i32_cyclic": res_neg_i64,
            "positive_disjoint_multi_path_cyclic": res_disj,
            "alternative_decomposition_one_dropped_still_sat": res_alt_admitted,
            "alternative_decomposition_all_excluded_unsat": res_alt_excluded,
            "ordinary_bypass_no_cycles": res_bypass,
            "isolated_negative_disposable_lost_input": res_lost,
            "refuse_false_production_verdict_on_disposable_evidence": res_refuse_false_prod_on_disposable,
            "control_only_sign_bit_flip_outside_guard": res_flip_msb,
            "control_only_lsb_flip_sat": res_flip_lsb,
            "edge_empty_guard": res_empty,
            "edge_vacuous_guard": res_vac,
            "edge_missing_probe": res_missing_probe,
            "edge_missing_raw_slot0": res_missing_slot0,
            "edge_wrong_pass_identity": res_wrong_pass,
            "edge_harness_digest_mismatch": res_bad_sha,
            "edge_truncated_32bit_slot_refused": res_32bit_slot,
            "edge_unsupported_lazy_gate": res_lazy,
            "edge_inconclusive_solver_budget_zero": res_inconclusive,
        },
    }


def compare_baseline_and_observed(
    baseline: dict[str, Any], observed: dict[str, Any]
) -> dict[str, Any]:
    """Compare uninstrumented `lib/` vs observed `lib/` on the exact same positive case."""
    b_nat = baseline.get("native") or {}
    o_nat = observed.get("native") or {}
    tracked_keys = [
        "paths",
        "merges",
        "cycles",
        "parts",
        "variables",
        "clauses",
        "solver_calls",
        "conflicts",
        "inputs_tried",
        "calls_tried",
        "calls_drawn",
        "calls_mended",
        "arithmetic_answers",
        "gates_evaluated",
        "divisions",
        "divisions_built",
        "multiplications",
        "multiplications_built",
        "quotients",
        "calls_as_written",
    ]
    exact_matches: dict[str, Any] = {}
    differences: dict[str, Any] = {}
    for k in tracked_keys:
        if k in b_nat or k in o_nat:
            if b_nat.get(k) == o_nat.get(k):
                exact_matches[k] = b_nat.get(k)
            else:
                differences[k] = {"uninstrumented": b_nat.get(k), "observed": o_nat.get(k)}

    verdict_match = baseline.get("verdict") == observed.get("verdict")
    vacuity_match = baseline.get("vacuity") == observed.get("vacuity")
    return {
        "verdict_matched": verdict_match,
        "vacuity_matched": vacuity_match,
        "all_deterministic_engine_counters_matched": (
            verdict_match and vacuity_match and len(differences) == 0
        ),
        "matched_counters": exact_matches,
        "counter_differences": differences,
        "instrumentation_only_differences": [
            "read-only thread-local cloning of `engine.params`, `Blaster::cycled` shape metadata, target call-entry `path.cond`, `Blaster::def` gate cone, and pre-render `vacuity` `JbmcResult`",
            "wall-clock elapsed time (`capture_overhead_ms` during proof + separate `admission_query_ms` on an independent fresh `Cadical` instance after `property::run` finishes)",
        ],
    }


def run_live_scoped_suite(work_root: Path, cap_prefix: list[str]) -> dict[str, Any]:
    """Build and execute the full live scratch native suite inside the verified 4 GiB scope."""
    java_dir = work_root / "java_fixtures"
    fixture_info = compile_java_fixtures(java_dir / "classes")
    classes_dir = Path(fixture_info["classes_dir"])
    oracle_dir = Path(fixture_info["oracle_dir"])

    scratch_lib = work_root / "scratch_lib"
    runs_dir = work_root / "live_runs"
    if runs_dir.exists():
        shutil.rmtree(runs_dir)
    runs_dir.mkdir(parents=True, exist_ok=True)

    base_env = os.environ.copy()
    base_env["CARGO_BUILD_JOBS"] = "3"
    base_env.pop("PROBE_ADMISSION_MUTATION", None)
    base_env.pop("JVMCONTRACT_TRANSCRIPTS", None)

    # Phase 1: True uninstrumented `lib/` build + baseline run (3 repeats + 1 warmup)
    stage_disposable_lib(scratch_lib, instrumented=False)
    t_build_base = time.monotonic()
    run_capped(
        [
            "cargo",
            "build",
            "--locked",
            "--offline",
            "--profile",
            "test-fast",
            "--bin",
            "probe_baseline",
        ],
        cap_prefix=cap_prefix,
        cwd=scratch_lib,
        env=base_env,
        timeout=180,
    )
    baseline_build_ms = round((time.monotonic() - t_build_base) * 1000.0, 3)
    baseline_bin = scratch_lib / "target/test-fast/probe_baseline"
    baseline_json_path = runs_dir / "baseline_broad.json"
    run_capped(
        [
            str(baseline_bin),
            "--classes",
            str(classes_dir),
            "--target",
            "Whole#upToTwelve",
            "--assume",
            BROAD_GUARD,
            "--repeats",
            "3",
            "--work",
            str(runs_dir / "work_baseline"),
            "--out-json",
            str(baseline_json_path),
        ],
        cap_prefix=cap_prefix,
        env=base_env,
        timeout=120,
    )
    baseline_doc = json.loads(baseline_json_path.read_text(encoding="utf-8"))

    # Phase 2: Instrumented production `lib/` build
    stage_disposable_lib(scratch_lib, instrumented=True)
    t_build_inst = time.monotonic()
    run_capped(
        [
            "cargo",
            "build",
            "--locked",
            "--offline",
            "--profile",
            "test-fast",
            "--bin",
            "probe_admission",
        ],
        cap_prefix=cap_prefix,
        cwd=scratch_lib,
        env=base_env,
        timeout=180,
    )
    instrumented_build_ms = round((time.monotonic() - t_build_inst) * 1000.0, 3)
    probe_bin = scratch_lib / "target/test-fast/probe_admission"

    # 2a. Positive broad cyclic case
    pos_broad_pkt_path = runs_dir / "packet_pos_broad.json"
    pos_broad_cnf_path = runs_dir / "packet_pos_broad.cnf"
    pos_broad_rep_path = runs_dir / "report_pos_broad.json"
    run_capped(
        [
            str(probe_bin),
            "capture-and-check",
            "--classes",
            str(classes_dir),
            "--target",
            "Whole#upToTwelve",
            "--assume",
            BROAD_GUARD,
            "--repeats",
            "3",
            "--work",
            str(runs_dir / "work_pos_broad"),
            "--out-packet",
            str(pos_broad_pkt_path),
            "--out-cnf",
            str(pos_broad_cnf_path),
            "--out-report",
            str(pos_broad_rep_path),
        ],
        cap_prefix=cap_prefix,
        env=base_env,
        timeout=120,
    )
    pos_broad_rep = json.loads(pos_broad_rep_path.read_text(encoding="utf-8"))
    pos_broad_pkt = json.loads(pos_broad_pkt_path.read_text(encoding="utf-8"))
    if pos_broad_rep["admission"]["category"] in (
        "SURPRISING_LOST_INPUT",
        "CONFIRMED_FALSE_PRODUCTION_VERDICT",
    ):
        raise RuntimeError(
            "HOLD_REQUIRED: unmodified production checker lost its vacuity witness on Whole#upToTwelve; "
            "stop before repair or broader rechecks per CLAUDE.md hold rules."
        )
    assert pos_broad_rep["admission"]["category"] == "ADMITTED_BY_DECIDING_PASS", pos_broad_rep
    assert pos_broad_rep["admission"]["control_only"] is False, pos_broad_rep

    raw_w_broad = pos_broad_rep["admission"]["details"]["raw_slot0_decimal"]
    jvm_broad = run_jvm_guard_oracle(classes_dir, oracle_dir, "broad_calendar_range", raw_w_broad)
    assert jvm_broad["guard_holds"] is True and jvm_broad["up_to_twelve"] is True, jvm_broad

    parity = compare_baseline_and_observed(baseline_doc, pos_broad_rep)
    assert parity["all_deterministic_engine_counters_matched"], parity

    # 2b. Positive negative-only non-i32 cyclic case
    pos_neg_pkt_path = runs_dir / "packet_pos_neg_i64.json"
    pos_neg_rep_path = runs_dir / "report_pos_neg_i64.json"
    run_capped(
        [
            str(probe_bin),
            "capture-and-check",
            "--classes",
            str(classes_dir),
            "--target",
            "Whole#upToTwelve",
            "--assume",
            NEGATIVE_NON_I32_GUARD,
            "--work",
            str(runs_dir / "work_pos_neg_i64"),
            "--out-packet",
            str(pos_neg_pkt_path),
            "--out-report",
            str(pos_neg_rep_path),
        ],
        cap_prefix=cap_prefix,
        env=base_env,
        timeout=120,
    )
    pos_neg_rep = json.loads(pos_neg_rep_path.read_text(encoding="utf-8"))
    assert pos_neg_rep["admission"]["category"] == "ADMITTED_BY_DECIDING_PASS", pos_neg_rep
    raw_w_neg = pos_neg_rep["admission"]["details"]["raw_slot0_decimal"]
    jvm_neg = run_jvm_guard_oracle(classes_dir, oracle_dir, "negative_non_i32_range", raw_w_neg)
    assert int(raw_w_neg) < -(1 << 31), f"expected witness outside i32, got {raw_w_neg}"
    assert jvm_neg["guard_holds"] is True and jvm_neg["up_to_twelve"] is True, jvm_neg

    # 2c. Positive disjunctive `||` guard case (merged at expression join when `merge_after = 0` in live cyclic pass)
    pos_disj_pkt_path = runs_dir / "packet_pos_disjoint.json"
    pos_disj_rep_path = runs_dir / "report_pos_disjoint.json"
    run_capped(
        [
            str(probe_bin),
            "capture-and-check",
            "--classes",
            str(classes_dir),
            "--target",
            "Whole#upToTwelve",
            "--assume",
            DISJOINT_TWO_BRANCH_GUARD,
            "--work",
            str(runs_dir / "work_pos_disjoint"),
            "--out-packet",
            str(pos_disj_pkt_path),
            "--out-report",
            str(pos_disj_rep_path),
        ],
        cap_prefix=cap_prefix,
        env=base_env,
        timeout=120,
    )
    pos_disj_rep = json.loads(pos_disj_rep_path.read_text(encoding="utf-8"))
    assert pos_disj_rep["admission"]["category"] == "ADMITTED_BY_DECIDING_PASS", pos_disj_rep

    # 2d. Ordinary bypass
    bypass_rep_path = runs_dir / "report_ordinary_bypass.json"
    run_capped(
        [
            str(probe_bin),
            "capture-and-check",
            "--classes",
            str(classes_dir),
            "--target",
            "Whole#upToTwelve",
            "--assume",
            NARROW_BYPASS_GUARD,
            "--work",
            str(runs_dir / "work_bypass"),
            "--out-report",
            str(bypass_rep_path),
        ],
        cap_prefix=cap_prefix,
        env=base_env,
        timeout=120,
    )
    bypass_rep = json.loads(bypass_rep_path.read_text(encoding="utf-8"))
    assert bypass_rep["admission"]["category"] == "ORDINARY_BYPASS_NO_CYCLES", bypass_rep

    # 2e. Empty guard control
    empty_rep_path = runs_dir / "report_empty_guard.json"
    run_capped(
        [
            str(probe_bin),
            "capture-and-check",
            "--classes",
            str(classes_dir),
            "--target",
            "Whole#upToTwelve",
            "--work",
            str(runs_dir / "work_empty"),
            "--out-report",
            str(empty_rep_path),
        ],
        cap_prefix=cap_prefix,
        env=base_env,
        timeout=120,
    )
    empty_rep = json.loads(empty_rep_path.read_text(encoding="utf-8"))
    assert (
        empty_rep["admission"]["category"] == "UNSUPPORTED_OR_MISMATCHED_EVIDENCE"
        and empty_rep["admission"]["subkind"] == "empty_guard_no_probe"
    ), empty_rep

    # 2f. Vacuous guard control
    vac_rep_path = runs_dir / "report_vacuous_guard.json"
    run_capped(
        [
            str(probe_bin),
            "capture-and-check",
            "--classes",
            str(classes_dir),
            "--target",
            "Whole#upToTwelve",
            "--assume",
            VACUOUS_GUARD,
            "--work",
            str(runs_dir / "work_vacuous"),
            "--out-report",
            str(vac_rep_path),
        ],
        cap_prefix=cap_prefix,
        env=base_env,
        timeout=120,
    )
    vac_rep = json.loads(vac_rep_path.read_text(encoding="utf-8"))
    assert (
        vac_rep["admission"]["category"] == "PROBE_FAILURE_OR_VACUOUS"
        and vac_rep["admission"]["subkind"] == "vacuous_guard"
    ), vac_rep

    # 2g. Packet-level edge & polarity controls via `recheck-packet`
    edge_reports: dict[str, Any] = {}
    pre_restart_pass_id = next(
        (
            p["pass_id"]
            for p in pos_broad_pkt["passes"]
            if not p["is_vacuity_probe_check"] and not p["is_deciding_pass"]
        ),
        "check-1-pass-1",
    )
    edge_specs = [
        ("missing_probe", ["--drop-probe"], "UNSUPPORTED_OR_MISMATCHED_EVIDENCE", "missing_probe_result"),
        ("missing_raw_slot0", ["--drop-raw-slot0"], "UNSUPPORTED_OR_MISMATCHED_EVIDENCE", "missing_raw_input_slot"),
        (
            "wrong_pass_pre_restart",
            ["--expected-pass-id", pre_restart_pass_id],
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "wrong_pass_identity",
        ),
        (
            "wrong_harness_sha256",
            ["--expected-harness-sha256", "0" * 64],
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "harness_digest_mismatch",
        ),
        (
            "inconclusive_solver",
            ["--simulate-inconclusive-solver"],
            "INCONCLUSIVE_SOLVER_OR_SCOPE",
            "inconclusive_solver_response",
        ),
        (
            "control_flip_sign_bit_63",
            ["--flip-polarity-bit", "63"],
            "CONTROL_QUERY_ONLY",
            "control_query_outside_guard",
        ),
    ]
    for name, extra_flags, exp_cat, exp_sub in edge_specs:
        out_p = runs_dir / f"recheck_{name}.json"
        run_capped(
            [
                str(probe_bin),
                "recheck-packet",
                "--packet",
                str(pos_broad_pkt_path),
                "--out-report",
                str(out_p),
                *extra_flags,
            ],
            cap_prefix=cap_prefix,
            env=base_env,
            timeout=60,
        )
        doc = json.loads(out_p.read_text(encoding="utf-8"))
        assert (doc["category"], doc["subkind"]) == (exp_cat, exp_sub), (name, doc)
        edge_reports[name] = doc

    # Phase 3: Isolated disposable negative controls (`PROBE_ADMISSION_MUTATION=drop_nonpositive_cycles`)
    mut_env = base_env.copy()
    mut_env["PROBE_ADMISSION_MUTATION"] = "drop_nonpositive_cycles"

    # 3a. `Whole#upToTwelve` -> native reports `Verified` + `not vacuous`, admission catches lost witness
    neg_lost_pkt_path = runs_dir / "packet_neg_lost_input.json"
    neg_lost_rep_path = runs_dir / "report_neg_lost_input.json"
    run_capped(
        [
            str(probe_bin),
            "capture-and-check",
            "--classes",
            str(classes_dir),
            "--target",
            "Whole#upToTwelve",
            "--assume",
            BROAD_GUARD,
            "--work",
            str(runs_dir / "work_neg_lost"),
            "--out-packet",
            str(neg_lost_pkt_path),
            "--out-report",
            str(neg_lost_rep_path),
        ],
        cap_prefix=cap_prefix,
        env=mut_env,
        timeout=120,
    )
    neg_lost_rep = json.loads(neg_lost_rep_path.read_text(encoding="utf-8"))
    neg_lost_pkt = json.loads(neg_lost_pkt_path.read_text(encoding="utf-8"))
    assert neg_lost_rep["verdict"] == "verified", neg_lost_rep
    assert neg_lost_rep["vacuous"] is None, neg_lost_rep
    # Confirm main-only mutation preserved the exact same guard, probe class SHA-256, and raw probe witness!
    assert (
        neg_lost_pkt["property_context"]["assume_text"]
        == pos_broad_pkt["property_context"]["assume_text"]
        == BROAD_GUARD
    )
    assert (
        neg_lost_pkt["vacuity_probe"]["probe_harness_sha256"]
        == pos_broad_pkt["vacuity_probe"]["probe_harness_sha256"]
    )
    assert (
        neg_lost_pkt["vacuity_probe"]["raw_inputs"]
        == pos_broad_pkt["vacuity_probe"]["raw_inputs"]
    )
    assert all(
        all(sh.get("mutation_applied") is None for sh in p.get("effective_shapes", []))
        for p in neg_lost_pkt["passes"]
        if p.get("is_vacuity_probe_check")
    )
    assert (
        neg_lost_rep["admission"]["category"],
        neg_lost_rep["admission"]["subkind"],
        neg_lost_rep["admission"]["control_only"],
    ) == ("SURPRISING_LOST_INPUT", "disposable_mutation_lost_probe_witness", True), neg_lost_rep

    # 3b. `Whole#twelveIsLater` -> mutated main pass falsely reports `Verified` + `not vacuous`,
    #     admission catches lost witness as disposable control, and explicitly refuses promoting
    #     disposable evidence to `CONFIRMED_FALSE_PRODUCTION_VERDICT`!
    neg_false_pkt_path = runs_dir / "packet_neg_false_verdict_control.json"
    neg_false_rep_path = runs_dir / "report_neg_false_verdict_control.json"
    run_capped(
        [
            str(probe_bin),
            "capture-and-check",
            "--classes",
            str(classes_dir),
            "--target",
            "Whole#twelveIsLater",
            "--assume",
            BROAD_GUARD,
            "--work",
            str(runs_dir / "work_neg_false"),
            "--out-packet",
            str(neg_false_pkt_path),
            "--out-report",
            str(neg_false_rep_path),
        ],
        cap_prefix=cap_prefix,
        env=mut_env,
        timeout=120,
    )
    neg_false_rep = json.loads(neg_false_rep_path.read_text(encoding="utf-8"))
    neg_false_pkt = json.loads(neg_false_pkt_path.read_text(encoding="utf-8"))
    assert neg_false_rep["verdict"] == "verified", neg_false_rep
    assert neg_false_rep["vacuous"] is None, neg_false_rep
    assert (
        neg_false_pkt["property_context"]["assume_text"]
        == pos_broad_pkt["property_context"]["assume_text"]
        == BROAD_GUARD
    )
    assert "0" in neg_false_pkt["vacuity_probe"]["raw_inputs"]
    assert all(
        all(sh.get("mutation_applied") is None for sh in p.get("effective_shapes", []))
        for p in neg_false_pkt["passes"]
        if p.get("is_vacuity_probe_check")
    )
    assert (
        neg_false_rep["admission"]["category"],
        neg_false_rep["admission"]["subkind"],
        neg_false_rep["admission"]["control_only"],
    ) == ("SURPRISING_LOST_INPUT", "disposable_mutation_lost_probe_witness", True), neg_false_rep

    receipt_path = runs_dir / "jvm_receipt_twelve_is_later.json"
    receipt_doc = build_bound_jvm_receipt(
        "twelveIsLater", BROAD_GUARD, fixture_info["whole_class_sha256"], jvm_broad
    )
    receipt_path.write_text(json.dumps(receipt_doc, indent=2) + "\n", encoding="utf-8")
    refuse_false_prod_path = runs_dir / "recheck_refuse_false_prod_on_disposable.json"
    run_capped(
        [
            str(probe_bin),
            "recheck-packet",
            "--packet",
            str(neg_false_pkt_path),
            "--bound-jvm-refutation-json",
            str(receipt_path),
            "--out-report",
            str(refuse_false_prod_path),
        ],
        cap_prefix=cap_prefix,
        env=base_env,
        timeout=60,
    )
    refuse_false_prod_rep = json.loads(refuse_false_prod_path.read_text(encoding="utf-8"))
    assert (
        refuse_false_prod_rep["category"],
        refuse_false_prod_rep["subkind"],
    ) == (
        "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
        "confirmed_false_production_verdict_withheld_requires_external_jvm_harness_replay",
    ), refuse_false_prod_rep

    overhead_breakdown = {
        "uninstrumented_build_ms": baseline_build_ms,
        "instrumented_incremental_build_ms": instrumented_build_ms,
        "uninstrumented_baseline_median_run_ms": baseline_doc["median_run_ms"],
        "observed_median_run_ms": pos_broad_rep["median_observed_run_ms"],
        "in_pass_capture_hook_ms": pos_broad_rep["capture_overhead_ms"],
        "standalone_admission_query_ms": pos_broad_rep["admission"]["admission_query_ms"],
        "net_end_to_end_delta_ms": round(
            pos_broad_rep["median_observed_run_ms"]
            + pos_broad_rep["admission"]["admission_query_ms"]
            - baseline_doc["median_run_ms"],
            3,
        ),
    }

    return {
        "java_fixtures": fixture_info,
        "overhead_breakdown_ms": overhead_breakdown,
        "baseline_vs_observed_parity": parity,
        "exported_artifacts": {
            "positive_broad_packet_json": str(pos_broad_pkt_path),
            "positive_broad_dimacs_cnf": str(pos_broad_cnf_path),
            "negative_non_i32_packet_json": str(pos_neg_pkt_path),
            "disjoint_multi_path_packet_json": str(pos_disj_pkt_path),
            "isolated_negative_lost_input_packet_json": str(neg_lost_pkt_path),
            "isolated_negative_false_claim_control_packet_json": str(neg_false_pkt_path),
        },
        "live_results": {
            "positive_broad_cyclic": {
                "report": pos_broad_rep,
                "jvm_guard_oracle": jvm_broad,
            },
            "positive_negative_non_i32_cyclic": {
                "report": pos_neg_rep,
                "jvm_guard_oracle": jvm_neg,
            },
            "positive_disjoint_multi_path_cyclic": pos_disj_rep,
            "ordinary_bypass_no_cycles": bypass_rep,
            "edge_empty_guard": empty_rep,
            "edge_vacuous_guard": vac_rep,
            "packet_edge_controls": edge_reports,
            "isolated_negative_surprising_lost_input": neg_lost_rep,
            "isolated_negative_disposable_false_claim_control": neg_false_rep,
            "refuse_false_production_verdict_on_disposable": refuse_false_prod_rep,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mode",
        choices=("auto", "live", "captured-controls"),
        default="auto",
        help="Execution mode (default: auto)",
    )
    parser.add_argument(
        "--work-dir",
        type=Path,
        default=None,
        help="Scratch work directory outside the checkout (default: ~/.cache/in-the-loop/probe-admission-q141)",
    )
    parser.add_argument(
        "--out-json",
        type=Path,
        default=None,
        help="Optional path to write full JSON diagnostic summary",
    )
    parser.add_argument(
        "--recheck-packet",
        type=Path,
        default=None,
        help="Offline pure-Python recheck of a saved `q141-probe-admission-packet/v1` JSON file",
    )
    parser.add_argument("--witness-i64", type=int, default=None)
    parser.add_argument("--flip-polarity-bit", type=int, default=None)
    parser.add_argument("--expected-pass-id", type=str, default=None)
    parser.add_argument("--expected-harness-sha256", type=str, default=None)
    parser.add_argument("--drop-probe", action="store_true")
    parser.add_argument("--drop-raw-slot0", action="store_true")
    parser.add_argument("--conflict-budget", type=int, default=None)
    parser.add_argument("--bound-jvm-refutation-json", type=Path, default=None)
    args = parser.parse_args(argv)

    if args.recheck_packet is not None:
        pkt = json.loads(args.recheck_packet.read_text(encoding="utf-8"))
        receipt = (
            json.loads(args.bound_jvm_refutation_json.read_text(encoding="utf-8"))
            if args.bound_jvm_refutation_json is not None
            else None
        )
        res = admission_core.evaluate_packet_in_python(
            pkt,
            expected_pass_id=args.expected_pass_id,
            expected_harness_sha256=args.expected_harness_sha256,
            drop_probe=args.drop_probe,
            drop_raw_slot0=args.drop_raw_slot0,
            witness_override_i64=args.witness_i64,
            flip_polarity_bit=args.flip_polarity_bit,
            conflict_budget=args.conflict_budget,
            bound_jvm_refutation=receipt,
        )
        rendered = json.dumps(res, indent=2) + "\n"
        if args.out_json is not None:
            args.out_json.parent.mkdir(parents=True, exist_ok=True)
            args.out_json.write_text(rendered, encoding="utf-8")
        sys.stdout.write(rendered)
        return 0

    work_root = (args.work_dir or default_cache_root()).expanduser().resolve()
    if REPO_ROOT in work_root.parents or work_root == REPO_ROOT:
        raise ValueError(f"work_root must be outside the repository checkout: {work_root}")
    if str(work_root).startswith("/tmp"):
        raise ValueError(f"work_root must not be under /tmp: {work_root}")
    work_root.mkdir(parents=True, exist_ok=True)

    if args.mode == "captured-controls":
        controls = run_captured_controls(work_root)
        summary = {
            "schema": "q141-probe-admission-run/v1",
            "mode_executed": "captured-controls",
            "live_native_probe_status": "SKIPPED_BY_MODE",
            "captured_controls": controls,
        }
        rendered = json.dumps(summary, indent=2) + "\n"
        if args.out_json is not None:
            args.out_json.parent.mkdir(parents=True, exist_ok=True)
            args.out_json.write_text(rendered, encoding="utf-8")
        sys.stdout.write(rendered)
        return 0

    cap_ok, cap_prefix, cap_meta = detect_execution_cap()
    if not cap_ok:
        if args.mode == "live":
            err_doc = {
                "schema": "q141-probe-admission-run/v1",
                "category": "INCONCLUSIVE_SOLVER_OR_SCOPE",
                "subkind": "unavailable_4g_cgroup_scope",
                "live_native_probe_status": "OPEN_UNAVAILABLE_4G_CGROUP_SCOPE",
                "execution_cap": cap_meta,
                "reason": (
                    "Refusing to run an uncapped Cargo/SAT probe without the required 4 GiB / 0-swap / "
                    "choom-500 systemd scope."
                ),
            }
            rendered = json.dumps(err_doc, indent=2) + "\n"
            if args.out_json is not None:
                args.out_json.parent.mkdir(parents=True, exist_ok=True)
                args.out_json.write_text(rendered, encoding="utf-8")
            sys.stdout.write(rendered)
            return 3

        with tempfile.TemporaryDirectory(dir=work_root, prefix="controls-") as td:
            controls = run_captured_controls(Path(td))
        summary = {
            "schema": "q141-probe-admission-run/v1",
            "mode_executed": "captured_controls_with_live_open",
            "live_native_probe_status": "OPEN_UNAVAILABLE_4G_CGROUP_SCOPE",
            "execution_cap": cap_meta,
            "open_live_step_instructions": {
                "command": REQUIRED_CAPPED_INVOCATION,
                "resources": "MemoryMax=4G, MemorySwapMax=0, choom -n 500, timeout 300s, CARGO_BUILD_JOBS=3",
                "expected_observation": (
                    "Uninstrumented baseline and observed positive cases match on all deterministic engine "
                    "counters and report ADMITTED_BY_DECIDING_PASS; narrow non-cyclic guard reports "
                    "ORDINARY_BYPASS_NO_CYCLES; isolated scratch mutation reports SURPRISING_LOST_INPUT "
                    "(`control_only: true`) and refuses false-production-verdict promotion on disposable evidence."
                ),
            },
            "captured_controls": controls,
        }
        rendered = json.dumps(summary, indent=2) + "\n"
        if args.out_json is not None:
            args.out_json.parent.mkdir(parents=True, exist_ok=True)
            args.out_json.write_text(rendered, encoding="utf-8")
        sys.stdout.write(rendered)
        return 0

    controls = run_captured_controls(work_root / "controls_check")
    live = run_live_scoped_suite(work_root, cap_prefix)
    summary = {
        "schema": "q141-probe-admission-run/v1",
        "mode_executed": "live_4g_scoped_and_captured_controls",
        "live_native_probe_status": "COMPLETED_IN_4G_SCOPE",
        "execution_cap": cap_meta,
        "live_suite": live,
        "captured_controls": controls,
    }
    rendered = json.dumps(summary, indent=2) + "\n"
    if args.out_json is not None:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(rendered, encoding="utf-8")
    sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
