//! Disposable probe-admission diagnostic module for Q141 (`verification/experiments/probe-admission`).
//!
//! Mounted ONLY inside a throwaway scratch copy of `lib/` under `~/.cache/in-the-loop/`
//! as `src/bmc/probe_admission.rs` (invoked from a disposable `src/bin/probe_admission.rs`).
//! Production `lib/` in the repository checkout is never modified.

use std::cell::RefCell;
use std::collections::{BTreeMap, BTreeSet, HashMap, HashSet, VecDeque};
use std::fs;
use std::io::Write as _;
use std::path::PathBuf;
use std::time::{Duration, Instant};

use serde::{Deserialize, Serialize};
use serde_json::{json, Value as JsonValue};

use super::bits::{Bits, Blaster, Def, Lit, FALSE, TRUE};
use super::sat::{Cadical, Sat};
use super::{Engine as BmcEngine, Outcome as BmcOutcome, Path as BmcPath};
use crate::classfile::{Insn, Method, Type};
use crate::digest::sha256_hex;
use crate::harness::{self, Param};
use crate::interp::Value as InterpValue;
use crate::jbmc::{Argument, JbmcResult};
use crate::{property, Engine as ProofEngine, Verdict};

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct ParamInfo {
    pub name: String,
    pub descriptor: String,
    pub java_type: String,
    pub slot: u16,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct PropertyContextRecord {
    pub target_class: String,
    pub target_method: String,
    pub target_descriptor: String,
    pub entry_type_descriptors: Vec<String>,
    pub params: Vec<ParamInfo>,
    pub assume_text: Option<String>,
    pub assume_has_call: bool,
    pub assume_is_compiled: bool,
    pub over_objects: bool,
    pub has_setup: bool,
    pub main_harness_sha256: String,
    pub probe_harness_sha256: Option<String>,
    pub probe_bytes_empty: bool,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct CycledUnitRecord {
    pub size: i64,
    pub constant: i64,
    pub word_terms_count: usize,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct CycledTraceRecord {
    pub width: usize,
    pub effective_branch: String,
    pub size: i64,
    pub offset: i64,
    pub units: Vec<CycledUnitRecord>,
    pub first_bound: String,
    pub last_bound: String,
    pub origin: String,
    pub word_lits: Vec<i32>,
    pub part_lits: Vec<Vec<i32>>,
    pub part_fresh_bits: Vec<usize>,
    pub sum_constant: String,
    pub sum_terms: Vec<String>,
    pub mutation_applied: Option<String>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct SlotBindingRecord {
    pub slot: u32,
    pub descriptor: String,
    pub java_type: String,
    pub bit_width: usize,
    pub param_lits: Vec<i32>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct CallEntryPathRecord {
    pub path_index: usize,
    pub pc: u32,
    pub cond: Vec<i32>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct GateNodeRecord {
    pub var: usize,
    pub kind: String,
    pub args: Vec<i32>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct UnsupportedGateRecord {
    pub var: usize,
    pub kind: String,
    pub index: u32,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct GateConeRecord {
    pub total_blaster_variables: usize,
    pub cone_variable_count: usize,
    pub free_input_vars: Vec<usize>,
    pub gates: Vec<GateNodeRecord>,
    pub unsupported_defs: Vec<UnsupportedGateRecord>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct PassRecord {
    pub pass_id: String,
    pub check_id: u64,
    pub pass_seq_in_check: u64,
    pub is_vacuity_probe_check: bool,
    pub is_deciding_pass: bool,
    pub is_partitioned_part: bool,
    pub calls_as_one_function: bool,
    pub harness_class: String,
    pub harness_method: String,
    pub harness_descriptor: String,
    pub harness_file_sha256: Option<String>,
    pub method_bytecode_sha256: Option<String>,
    pub target_call_pc: Option<u32>,
    pub complete_path_coverage: bool,
    pub unaccounted_paths: u64,
    pub input_slots: Vec<SlotBindingRecord>,
    pub effective_shapes: Vec<CycledTraceRecord>,
    pub initial_conditions: Vec<i32>,
    pub call_entry_paths: Vec<CallEntryPathRecord>,
    pub gate_cone: GateConeRecord,
    pub pass_verdict: String,
    pub wanted_restart: Option<String>,
    pub paths: u64,
    pub merges: u64,
    pub variables: i32,
    pub clauses: u64,
    pub solves: u64,
    pub conflicts: u64,
    pub inputs_tried: u64,
    pub arithmetic_answers: u64,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct BmcCheckRecord {
    pub check_id: u64,
    pub is_vacuity_probe_check: bool,
    pub harness_class: String,
    pub harness_method: String,
    pub harness_file_sha256: Option<String>,
    pub final_verdict: String,
    pub calls_as_written: bool,
    pub parts_count: u64,
    pub deciding_pass_ids: Vec<String>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct VacuityProbeRecord {
    pub probe_check_id: Option<u64>,
    pub probe_harness_sha256: String,
    pub verdict: String,
    pub out_of_time: bool,
    pub problem: Option<String>,
    pub raw_inputs: BTreeMap<u32, String>,
    pub has_raw_arrays: bool,
    pub has_raw_same: bool,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct BoundJvmRefutationReceipt {
    pub target_class: String,
    pub target_method: String,
    pub target_descriptor: String,
    pub target_class_sha256: String,
    pub assume_text: String,
    pub refuting_input_i64: i64,
    pub guard_holds_on_jvm: bool,
    pub target_returned_false_on_jvm: bool,
    pub java_runtime_version: String,
    pub oracle_output_sha256: String,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct CapturedPacket {
    pub schema_version: String,
    pub evidence_source: String,
    pub disposable_mutation: Option<String>,
    pub property_context: PropertyContextRecord,
    pub main_proof_verdict: String,
    pub main_proof_vacuous: Option<String>,
    pub main_proof_output: String,
    pub deciding_check_id: Option<u64>,
    pub deciding_pass_ids: Vec<String>,
    pub checks: Vec<BmcCheckRecord>,
    pub passes: Vec<PassRecord>,
    pub vacuity_probe: Option<VacuityProbeRecord>,
    pub capture_overhead_ms: f64,
}

#[derive(Default)]
struct ActiveCaptureState {
    enabled: bool,
    overhead: Duration,
    next_check_id: u64,
    active_check_id: Option<u64>,
    active_pass_seq: u64,
    active_pass_index: Option<usize>,
    in_vacuity_probe: bool,
    pending_harness_sha256: Option<String>,
    pending_cycled: Vec<CycledTraceRecord>,
    property_context: Option<PropertyContextRecord>,
    checks: Vec<BmcCheckRecord>,
    passes: Vec<PassRecord>,
    vacuity_probe: Option<VacuityProbeRecord>,
}

thread_local! {
    static STATE: RefCell<ActiveCaptureState> = RefCell::new(ActiveCaptureState::default());
}

pub struct VacuityScopeGuard;

impl Drop for VacuityScopeGuard {
    fn drop(&mut self) {
        STATE.with(|s| {
            s.borrow_mut().in_vacuity_probe = false;
        });
    }
}

pub fn reset_capture(enabled: bool) {
    STATE.with(|s| {
        *s.borrow_mut() = ActiveCaptureState {
            enabled,
            ..ActiveCaptureState::default()
        };
    });
}

pub fn enter_vacuity_probe() -> VacuityScopeGuard {
    STATE.with(|s| {
        let mut st = s.borrow_mut();
        if st.enabled {
            st.in_vacuity_probe = true;
        }
    });
    VacuityScopeGuard
}

/// Returns `Some("drop_nonpositive_cycles")` ONLY during the main proof (`!in_vacuity_probe`),
/// never during `equivalence::vacuity`, even if a probe harness ever triggered cycle rewriting.
pub fn should_apply_main_only_mutation() -> Option<String> {
    let in_probe = STATE.with(|s| s.borrow().in_vacuity_probe);
    if in_probe {
        return None;
    }
    match std::env::var("PROBE_ADMISSION_MUTATION").ok().as_deref() {
        Some("drop_nonpositive_cycles") => Some(String::from("drop_nonpositive_cycles")),
        _ => None,
    }
}

#[allow(clippy::too_many_arguments)]
pub fn record_property_context(
    target_class: &str,
    target_method: &str,
    target_descriptor: &str,
    entry_types: &[Type],
    params: &[Param],
    assume_text: &Option<String>,
    assume_expr: Option<&harness::expr::Expr>,
    harness_bytes: &[u8],
    probe_bytes: &[u8],
    over_objects: bool,
    has_setup: bool,
) {
    STATE.with(|s| {
        let mut st = s.borrow_mut();
        if !st.enabled {
            return;
        }
        let t0 = Instant::now();
        let main_sha = sha256_hex(harness_bytes);
        let probe_sha = (!probe_bytes.is_empty()).then(|| sha256_hex(probe_bytes));
        st.property_context = Some(PropertyContextRecord {
            target_class: target_class.to_string(),
            target_method: target_method.to_string(),
            target_descriptor: target_descriptor.to_string(),
            entry_type_descriptors: entry_types.iter().map(Type::descriptor).collect(),
            params: params
                .iter()
                .map(|p| ParamInfo {
                    name: p.name.clone(),
                    descriptor: p.ty.descriptor(),
                    java_type: p.ty.java_name(),
                    slot: p.slot,
                })
                .collect(),
            assume_text: assume_text.clone(),
            assume_has_call: assume_expr.is_some_and(harness::expr::Expr::has_call),
            assume_is_compiled: assume_expr.is_some_and(harness::expr::Expr::is_compiled),
            over_objects,
            has_setup,
            main_harness_sha256: main_sha,
            probe_harness_sha256: probe_sha,
            probe_bytes_empty: probe_bytes.is_empty(),
        });
        st.overhead += t0.elapsed();
    });
}

pub fn set_next_harness_sha256(sha: Option<String>) {
    STATE.with(|s| {
        let mut st = s.borrow_mut();
        if st.enabled {
            st.pending_harness_sha256 = sha;
        }
    });
}

pub fn begin_bmc_check(class: &str, method: &str) -> u64 {
    STATE.with(|s| {
        let mut st = s.borrow_mut();
        if !st.enabled {
            return 0;
        }
        let t0 = Instant::now();
        st.next_check_id += 1;
        let cid = st.next_check_id;
        st.active_check_id = Some(cid);
        st.active_pass_seq = 0;
        let sha = st.pending_harness_sha256.take();
        let is_probe = st.in_vacuity_probe;
        st.checks.push(BmcCheckRecord {
            check_id: cid,
            is_vacuity_probe_check: is_probe,
            harness_class: class.to_string(),
            harness_method: method.to_string(),
            harness_file_sha256: sha,
            final_verdict: String::from("Pending"),
            calls_as_written: false,
            parts_count: 0,
            deciding_pass_ids: Vec::new(),
        });
        st.overhead += t0.elapsed();
        cid
    })
}

pub fn finish_bmc_check(check_id: u64, out: &BmcOutcome) {
    if check_id == 0 {
        return;
    }
    STATE.with(|s| {
        let mut st = s.borrow_mut();
        if !st.enabled {
            return;
        }
        let t0 = Instant::now();
        let deciding_indices: Vec<usize> = if out.calls_as_written {
            st.passes
                .iter()
                .enumerate()
                .rev()
                .find(|(_, p)| {
                    p.check_id == check_id && !p.calls_as_one_function && p.wanted_restart.is_none()
                })
                .map(|(i, _)| vec![i])
                .unwrap_or_default()
        } else if out.parts == 0 {
            st.passes
                .iter()
                .enumerate()
                .rev()
                .find(|(_, p)| p.check_id == check_id && p.wanted_restart.is_none())
                .map(|(i, _)| vec![i])
                .unwrap_or_default()
        } else if out.verdict == Verdict::Verified {
            st.passes
                .iter()
                .enumerate()
                .filter(|(_, p)| {
                    p.check_id == check_id
                        && p.is_partitioned_part
                        && p.wanted_restart.is_none()
                        && p.pass_verdict == "Verified"
                })
                .map(|(i, _)| i)
                .collect()
        } else {
            Vec::new()
        };

        let mut deciding_ids = Vec::new();
        for idx in deciding_indices {
            st.passes[idx].is_deciding_pass = true;
            deciding_ids.push(st.passes[idx].pass_id.clone());
        }
        if let Some(chk) = st.checks.iter_mut().find(|c| c.check_id == check_id) {
            chk.final_verdict = format!("{:?}", out.verdict);
            chk.calls_as_written = out.calls_as_written;
            chk.parts_count = out.parts;
            chk.deciding_pass_ids = deciding_ids;
        }
        if st.active_check_id == Some(check_id) {
            st.active_check_id = None;
        }
        st.overhead += t0.elapsed();
    });
}

pub fn begin_pass(
    class: &str,
    method: &str,
    m: &Method,
    calls_as_one_function: bool,
) -> Option<usize> {
    STATE.with(|s| {
        let mut st = s.borrow_mut();
        if !st.enabled {
            return None;
        }
        let t0 = Instant::now();
        let cid = st.active_check_id.unwrap_or(0);
        st.active_pass_seq += 1;
        let seq = st.active_pass_seq;
        let pass_id = format!("check-{cid}-pass-{seq}");
        let harness_sha = st
            .checks
            .iter()
            .find(|c| c.check_id == cid)
            .and_then(|c| c.harness_file_sha256.clone());
        let bytecode_sha = m.code.as_ref().map(|c| sha256_hex(&c.bytes));
        st.pending_cycled.clear();
        let is_probe = st.in_vacuity_probe;
        let idx = st.passes.len();
        st.passes.push(PassRecord {
            pass_id,
            check_id: cid,
            pass_seq_in_check: seq,
            is_vacuity_probe_check: is_probe,
            is_deciding_pass: false,
            is_partitioned_part: false,
            calls_as_one_function,
            harness_class: class.to_string(),
            harness_method: method.to_string(),
            harness_descriptor: m.descriptor.clone(),
            harness_file_sha256: harness_sha,
            method_bytecode_sha256: bytecode_sha,
            target_call_pc: None,
            complete_path_coverage: false,
            unaccounted_paths: 0,
            input_slots: Vec::new(),
            effective_shapes: Vec::new(),
            initial_conditions: Vec::new(),
            call_entry_paths: Vec::new(),
            gate_cone: GateConeRecord {
                total_blaster_variables: 0,
                cone_variable_count: 0,
                free_input_vars: Vec::new(),
                gates: Vec::new(),
                unsupported_defs: Vec::new(),
            },
            pass_verdict: String::from("Running"),
            wanted_restart: None,
            paths: 0,
            merges: 0,
            variables: 0,
            clauses: 0,
            solves: 0,
            conflicts: 0,
            inputs_tried: 0,
            arithmetic_answers: 0,
        });
        st.active_pass_index = Some(idx);
        st.overhead += t0.elapsed();
        Some(idx)
    })
}

#[allow(clippy::too_many_arguments)]
pub fn record_cycled_invocation(
    width: usize,
    effective_branch: &str,
    size: i64,
    offset: i64,
    units: Vec<(i64, i64, usize)>,
    first_bound: i128,
    last_bound: i128,
    origin: i128,
    word_lits: &Bits,
    part_lits: &[Bits],
    part_fresh_bits: Vec<usize>,
    sum_constant: i128,
    sum_terms: Vec<i128>,
    mutation_applied: Option<String>,
) {
    STATE.with(|s| {
        let mut st = s.borrow_mut();
        if !st.enabled {
            return;
        }
        let t0 = Instant::now();
        st.pending_cycled.push(CycledTraceRecord {
            width,
            effective_branch: effective_branch.to_string(),
            size,
            offset,
            units: units
                .into_iter()
                .map(|(sz, c, wc)| CycledUnitRecord {
                    size: sz,
                    constant: c,
                    word_terms_count: wc,
                })
                .collect(),
            first_bound: first_bound.to_string(),
            last_bound: last_bound.to_string(),
            origin: origin.to_string(),
            word_lits: word_lits.clone(),
            part_lits: part_lits.to_vec(),
            part_fresh_bits,
            sum_constant: sum_constant.to_string(),
            sum_terms: sum_terms.into_iter().map(|t| t.to_string()).collect(),
            mutation_applied,
        });
        st.overhead += t0.elapsed();
    });
}

fn find_first_target_call_pc(
    harness: &crate::classfile::ClassFile,
    code: &super::Decoded,
    target_class: &str,
    target_method: &str,
    target_descriptor: &str,
) -> Option<u32> {
    for (i, insn) in code.insns.iter().enumerate() {
        let index = match insn {
            Insn::InvokeStatic(idx)
            | Insn::InvokeSpecial(idx)
            | Insn::InvokeVirtual(idx)
            | Insn::InvokeInterface(idx) => *idx,
            _ => continue,
        };
        if let Ok(member) = harness.pool.member(index) {
            if member.owner == target_class
                && member.name == target_method
                && member.descriptor == target_descriptor
            {
                return Some(code.pcs[i]);
            }
        }
    }
    None
}

pub fn record_pass_setup(
    pass_idx: Option<usize>,
    engine: &BmcEngine<'_>,
    harness: &crate::classfile::ClassFile,
    code: &super::Decoded,
    initial_cond: &[Lit],
    is_partitioned_part: bool,
) {
    let Some(idx) = pass_idx else { return };
    STATE.with(|s| {
        let mut st = s.borrow_mut();
        if !st.enabled {
            return;
        }
        let t0 = Instant::now();
        let target_pc = st.property_context.as_ref().and_then(|ctx| {
            if st.in_vacuity_probe {
                None
            } else {
                find_first_target_call_pc(
                    harness,
                    code,
                    &ctx.target_class,
                    &ctx.target_method,
                    &ctx.target_descriptor,
                )
            }
        });
        let slots: Vec<SlotBindingRecord> = engine
            .params
            .iter()
            .map(|(slot, ty, bits)| SlotBindingRecord {
                slot: *slot,
                descriptor: ty.descriptor(),
                java_type: ty.java_name(),
                bit_width: bits.len(),
                param_lits: bits.clone(),
            })
            .collect();
        let cycled = std::mem::take(&mut st.pending_cycled);
        if let Some(p) = st.passes.get_mut(idx) {
            p.is_partitioned_part = is_partitioned_part;
            p.target_call_pc = target_pc;
            p.input_slots = slots;
            p.effective_shapes = cycled;
            p.initial_conditions = initial_cond.to_vec();
        }
        st.overhead += t0.elapsed();
    });
}

pub fn observe_call_site(
    path: &BmcPath,
    is_guided: bool,
    caller_class: &str,
    member_owner: &str,
    member_name: &str,
    member_descriptor: &str,
) {
    STATE.with(|s| {
        let mut st = s.borrow_mut();
        if !st.enabled || st.in_vacuity_probe {
            return;
        }
        let Some(idx) = st.active_pass_index else { return };
        let Some(ctx) = st.property_context.as_ref() else { return };
        if member_owner != ctx.target_class
            || member_name != ctx.target_method
            || member_descriptor != ctx.target_descriptor
        {
            return;
        }
        let t0 = Instant::now();
        let Some(top_frame) = path.frames.last() else {
            return;
        };
        let pc = top_frame.code.pcs[top_frame.at];
        if let Some(p) = st.passes.get_mut(idx) {
            if caller_class == p.harness_class && p.target_call_pc == Some(pc) {
                if is_guided || path.probing.is_some() || path.frames.len() != 1 {
                    p.unaccounted_paths += 1;
                } else {
                    let path_index = p.call_entry_paths.len();
                    p.call_entry_paths.push(CallEntryPathRecord {
                        path_index,
                        pc,
                        cond: path.cond.clone(),
                    });
                }
            }
        }
        st.overhead += t0.elapsed();
    });
}

fn extract_gate_cone(b: &Blaster, pass: &PassRecord) -> GateConeRecord {
    let max_var = usize::try_from(b.variables().max(1)).unwrap_or(1);
    let mut visited: BTreeSet<usize> = BTreeSet::new();
    let mut queue: VecDeque<usize> = VecDeque::new();

    let enqueue_lit = |lit: Lit, visited: &mut BTreeSet<usize>, queue: &mut VecDeque<usize>| {
        let v = lit.unsigned_abs() as usize;
        if v >= 2 && v <= max_var && visited.insert(v) {
            queue.push_back(v);
        }
    };

    for slot in &pass.input_slots {
        for &l in &slot.param_lits {
            enqueue_lit(l, &mut visited, &mut queue);
        }
    }
    for shape in &pass.effective_shapes {
        for &l in &shape.word_lits {
            enqueue_lit(l, &mut visited, &mut queue);
        }
        for part in &shape.part_lits {
            for &l in part {
                enqueue_lit(l, &mut visited, &mut queue);
            }
        }
    }
    for &l in &pass.initial_conditions {
        enqueue_lit(l, &mut visited, &mut queue);
    }
    for cep in &pass.call_entry_paths {
        for &l in &cep.cond {
            enqueue_lit(l, &mut visited, &mut queue);
        }
    }

    while let Some(v) = queue.pop_front() {
        match b.def(v) {
            Def::Input | Def::Lazy(_) | Def::Word(_) | Def::Read(_) => {}
            Def::And(a, x) | Def::Xor(a, x) => {
                enqueue_lit(a, &mut visited, &mut queue);
                enqueue_lit(x, &mut visited, &mut queue);
            }
            Def::Ite(c, a, x) => {
                enqueue_lit(c, &mut visited, &mut queue);
                enqueue_lit(a, &mut visited, &mut queue);
                enqueue_lit(x, &mut visited, &mut queue);
            }
        }
    }

    let mut free_input_vars = Vec::new();
    let mut gates = Vec::new();
    let mut unsupported_defs = Vec::new();

    for &v in &visited {
        match b.def(v) {
            Def::Input => free_input_vars.push(v),
            Def::And(a, x) => gates.push(GateNodeRecord {
                var: v,
                kind: String::from("And"),
                args: vec![a, x],
            }),
            Def::Xor(a, x) => gates.push(GateNodeRecord {
                var: v,
                kind: String::from("Xor"),
                args: vec![a, x],
            }),
            Def::Ite(c, a, x) => gates.push(GateNodeRecord {
                var: v,
                kind: String::from("Ite"),
                args: vec![c, a, x],
            }),
            Def::Lazy(idx) => unsupported_defs.push(UnsupportedGateRecord {
                var: v,
                kind: String::from("Lazy"),
                index: idx,
            }),
            Def::Word(idx) => unsupported_defs.push(UnsupportedGateRecord {
                var: v,
                kind: String::from("Word"),
                index: idx,
            }),
            Def::Read(idx) => unsupported_defs.push(UnsupportedGateRecord {
                var: v,
                kind: String::from("Read"),
                index: idx,
            }),
        }
    }

    GateConeRecord {
        total_blaster_variables: max_var,
        cone_variable_count: visited.len(),
        free_input_vars,
        gates,
        unsupported_defs,
    }
}

pub fn finish_pass(pass_idx: Option<usize>, b: &Blaster, out: &BmcOutcome) {
    let Some(idx) = pass_idx else { return };
    STATE.with(|s| {
        let mut st = s.borrow_mut();
        if !st.enabled {
            return;
        }
        let t0 = Instant::now();
        if let Some(p) = st.passes.get_mut(idx) {
            p.pass_verdict = format!("{:?}", out.verdict);
            p.wanted_restart = out.wanted.as_ref().map(ToString::to_string);
            p.paths = out.paths;
            p.merges = out.merges;
            p.variables = out.variables;
            p.clauses = out.clauses;
            p.solves = out.solves;
            p.conflicts = out.conflicts;
            p.inputs_tried = out.inputs_tried;
            p.arithmetic_answers = out.arithmetic_answers;
            if !p.is_vacuity_probe_check {
                p.complete_path_coverage = out.verdict == Verdict::Verified
                    && out.wanted.is_none()
                    && p.target_call_pc.is_some()
                    && p.unaccounted_paths == 0;
                let cone = extract_gate_cone(b, p);
                p.gate_cone = cone;
            }
        }
        if st.active_pass_index == Some(idx) {
            st.active_pass_index = None;
        }
        st.overhead += t0.elapsed();
    });
}

pub fn record_vacuity_probe(probe_bytes: &[u8], result: &JbmcResult) {
    STATE.with(|s| {
        let mut st = s.borrow_mut();
        if !st.enabled {
            return;
        }
        let t0 = Instant::now();
        let probe_check_id = st
            .checks
            .iter()
            .rev()
            .find(|c| c.is_vacuity_probe_check)
            .map(|c| c.check_id);
        st.vacuity_probe = Some(VacuityProbeRecord {
            probe_check_id,
            probe_harness_sha256: sha256_hex(probe_bytes),
            verdict: format!("{:?}", result.verdict),
            out_of_time: result.out_of_time(),
            problem: result.problem.clone(),
            raw_inputs: result.raw_inputs.clone(),
            has_raw_arrays: !result.raw_arrays.is_empty(),
            has_raw_same: !result.raw_same.is_empty(),
        });
        st.overhead += t0.elapsed();
    });
}

fn take_captured_packet(
    outcome: &property::Outcome,
    disposable_mutation: Option<String>,
) -> CapturedPacket {
    STATE.with(|s| {
        let mut st = s.borrow_mut();
        let ctx = st
            .property_context
            .take()
            .expect("property_context recorded during property::run");
        let deciding_chk = st
            .checks
            .iter()
            .rev()
            .find(|c| !c.is_vacuity_probe_check && c.final_verdict == "Verified")
            .cloned();
        let deciding_check_id = deciding_chk.as_ref().map(|c| c.check_id);
        let deciding_pass_ids = deciding_chk
            .as_ref()
            .map(|c| c.deciding_pass_ids.clone())
            .unwrap_or_default();
        let overhead_ms = (st.overhead.as_secs_f64() * 1_000_000.0).round() / 1_000.0;
        let evidence_source = if disposable_mutation.is_some() {
            String::from("live_native_disposable_mutation_control")
        } else {
            String::from("live_native_unmodified_production")
        };
        CapturedPacket {
            schema_version: String::from("q141-probe-admission-packet/v1"),
            evidence_source,
            disposable_mutation,
            property_context: ctx,
            main_proof_verdict: format!("{:?}", outcome.verdict),
            main_proof_vacuous: outcome.vacuous.clone(),
            main_proof_output: outcome.output.clone(),
            deciding_check_id,
            deciding_pass_ids,
            checks: std::mem::take(&mut st.checks),
            passes: std::mem::take(&mut st.passes),
            vacuity_probe: st.vacuity_probe.take(),
            capture_overhead_ms: overhead_ms,
        }
    })
}

/// Stand-in solver that deterministically returns `None` (`UNKNOWN`) on `solve` to test
/// inconclusive solver handling without guessing wall-clock races.
struct ExhaustedSat {
    max_var: i32,
}

impl ExhaustedSat {
    fn new() -> Self {
        Self { max_var: 1 }
    }
}

impl Sat for ExhaustedSat {
    fn signature(&self) -> String {
        String::from("ExhaustedSat (0-budget inconclusive control)")
    }

    fn record(&self) -> crate::statement::Sat {
        Cadical::new().record()
    }

    fn add_clause(&mut self, lits: &[Lit]) {
        for &l in lits {
            self.max_var = self.max_var.max(l.abs());
        }
    }

    fn set_limit(&mut self, _seconds: Option<f32>) {}

    fn set_work_limit(&mut self, _conflicts: Option<u64>) -> bool {
        true
    }

    fn solve(&mut self, assumptions: &[Lit]) -> Option<bool> {
        for &l in assumptions {
            self.max_var = self.max_var.max(l.abs());
        }
        None
    }

    fn value(&self, _lit: Lit) -> Option<bool> {
        None
    }

    fn variables(&self) -> i32 {
        self.max_var
    }
}

struct CompactConeSolver {
    solver: Box<dyn Sat>,
    orig_to_compact: HashMap<usize, Lit>,
    clauses_emitted: usize,
}

impl CompactConeSolver {
    fn build(cone: &GateConeRecord, simulate_inconclusive: bool) -> Self {
        let mut solver: Box<dyn Sat> = if simulate_inconclusive {
            Box::new(ExhaustedSat::new())
        } else {
            Box::new(Cadical::new())
        };
        let mut orig_to_compact: HashMap<usize, Lit> = HashMap::new();
        let mut next_compact: Lit = 2;
        let mut all_vars: BTreeSet<usize> = BTreeSet::new();
        for &v in &cone.free_input_vars {
            all_vars.insert(v);
        }
        for g in &cone.gates {
            all_vars.insert(g.var);
            for &arg in &g.args {
                let av = arg.unsigned_abs() as usize;
                if av >= 2 {
                    all_vars.insert(av);
                }
            }
        }
        for v in all_vars {
            orig_to_compact.insert(v, next_compact);
            next_compact += 1;
        }

        let map_lit = |orig: Lit, table: &HashMap<usize, Lit>| -> Lit {
            if orig == TRUE {
                return TRUE;
            }
            if orig == FALSE {
                return FALSE;
            }
            let cv = table[&(orig.unsigned_abs() as usize)];
            if orig < 0 { -cv } else { cv }
        };

        let mut clauses_emitted = 0usize;
        solver.add_clause(&[TRUE]);
        clauses_emitted += 1;

        for g in &cone.gates {
            let o = map_lit(g.var as Lit, &orig_to_compact);
            match g.kind.as_str() {
                "And" => {
                    let a = map_lit(g.args[0], &orig_to_compact);
                    let b = map_lit(g.args[1], &orig_to_compact);
                    solver.add_clause(&[-o, a]);
                    solver.add_clause(&[-o, b]);
                    solver.add_clause(&[o, -a, -b]);
                    clauses_emitted += 3;
                }
                "Xor" => {
                    let x = map_lit(g.args[0], &orig_to_compact);
                    let y = map_lit(g.args[1], &orig_to_compact);
                    solver.add_clause(&[-o, x, y]);
                    solver.add_clause(&[-o, -x, -y]);
                    solver.add_clause(&[o, -x, y]);
                    solver.add_clause(&[o, x, -y]);
                    clauses_emitted += 4;
                }
                "Ite" => {
                    let c = map_lit(g.args[0], &orig_to_compact);
                    let a = map_lit(g.args[1], &orig_to_compact);
                    let b = map_lit(g.args[2], &orig_to_compact);
                    solver.add_clause(&[-c, -a, o]);
                    solver.add_clause(&[-c, a, -o]);
                    solver.add_clause(&[c, -b, o]);
                    solver.add_clause(&[c, b, -o]);
                    clauses_emitted += 4;
                }
                other => panic!("unexpected gate kind in validated cone: {other}"),
            }
        }

        Self {
            solver,
            orig_to_compact,
            clauses_emitted,
        }
    }

    fn map_lit(&self, orig: Lit) -> Lit {
        if orig == TRUE {
            return TRUE;
        }
        if orig == FALSE {
            return FALSE;
        }
        let cv = self.orig_to_compact[&(orig.unsigned_abs() as usize)];
        if orig < 0 { -cv } else { cv }
    }

    fn eval_cone_from_inputs(&self, cone: &GateConeRecord) -> HashMap<usize, bool> {
        let mut vals: HashMap<usize, bool> = HashMap::new();
        vals.insert(1, true);
        for &v in &cone.free_input_vars {
            let cv = self.orig_to_compact[&v];
            let bit = self.solver.value(cv).unwrap_or(false);
            vals.insert(v, bit);
        }
        let lit_val = |l: Lit, table: &HashMap<usize, bool>| -> bool {
            let v = l.unsigned_abs() as usize;
            let raw = *table.get(&v).unwrap_or(&false);
            if l < 0 { !raw } else { raw }
        };
        for g in &cone.gates {
            let out = match g.kind.as_str() {
                "And" => lit_val(g.args[0], &vals) && lit_val(g.args[1], &vals),
                "Xor" => lit_val(g.args[0], &vals) ^ lit_val(g.args[1], &vals),
                "Ite" => {
                    if lit_val(g.args[0], &vals) {
                        lit_val(g.args[1], &vals)
                    } else {
                        lit_val(g.args[2], &vals)
                    }
                }
                _ => false,
            };
            vals.insert(g.var, out);
        }
        vals
    }
}

fn eval_word_i64(word_lits: &[Lit], vals: &HashMap<usize, bool>) -> i64 {
    let mut acc: u64 = 0;
    for (k, &l) in word_lits.iter().enumerate().take(64) {
        let v = l.unsigned_abs() as usize;
        let raw = *vals.get(&v).unwrap_or(&false);
        let bit = if l < 0 { !raw } else { raw };
        if bit {
            acc |= 1u64 << k;
        }
    }
    if word_lits.len() < 64 && !word_lits.is_empty() {
        let sign_lit = *word_lits.last().unwrap();
        let sv = sign_lit.unsigned_abs() as usize;
        let sraw = *vals.get(&sv).unwrap_or(&false);
        let sbit = if sign_lit < 0 { !sraw } else { sraw };
        if sbit {
            acc |= !((1u64 << word_lits.len()) - 1);
        }
    }
    acc as i64
}

fn write_dimacs_cnf(path: &PathBuf, pass: &PassRecord, eq_lits: &[Lit], witness: i64) {
    let mut orig_to_compact: BTreeMap<usize, i32> = BTreeMap::new();
    let mut next_v: i32 = 2;
    let register = |v: usize, map: &mut BTreeMap<usize, i32>, next: &mut i32| {
        if v >= 2 && !map.contains_key(&v) {
            map.insert(v, *next);
            *next += 1;
        }
    };
    for &v in &pass.gate_cone.free_input_vars {
        register(v, &mut orig_to_compact, &mut next_v);
    }
    for g in &pass.gate_cone.gates {
        register(g.var, &mut orig_to_compact, &mut next_v);
        for &a in &g.args {
            register(a.unsigned_abs() as usize, &mut orig_to_compact, &mut next_v);
        }
    }
    let map_l = |l: Lit| -> i32 {
        if l == TRUE {
            1
        } else if l == FALSE {
            -1
        } else {
            let cv = orig_to_compact[&(l.unsigned_abs() as usize)];
            if l < 0 { -cv } else { cv }
        }
    };
    let mut clauses: Vec<Vec<i32>> = vec![vec![1]];
    for g in &pass.gate_cone.gates {
        let o = map_l(g.var as Lit);
        match g.kind.as_str() {
            "And" => {
                let (a, b) = (map_l(g.args[0]), map_l(g.args[1]));
                clauses.push(vec![-o, a]);
                clauses.push(vec![-o, b]);
                clauses.push(vec![o, -a, -b]);
            }
            "Xor" => {
                let (x, y) = (map_l(g.args[0]), map_l(g.args[1]));
                clauses.push(vec![-o, x, y]);
                clauses.push(vec![-o, -x, -y]);
                clauses.push(vec![o, -x, y]);
                clauses.push(vec![o, x, -y]);
            }
            "Ite" => {
                let (c, a, b) = (map_l(g.args[0]), map_l(g.args[1]), map_l(g.args[2]));
                clauses.push(vec![-c, -a, o]);
                clauses.push(vec![-c, a, -o]);
                clauses.push(vec![c, -b, o]);
                clauses.push(vec![c, b, -o]);
            }
            _ => {}
        }
    }
    for &l in &pass.initial_conditions {
        clauses.push(vec![map_l(l)]);
    }
    if pass.call_entry_paths.len() == 1 {
        for &l in &pass.call_entry_paths[0].cond {
            clauses.push(vec![map_l(l)]);
        }
    } else if !pass.call_entry_paths.is_empty() {
        let mut selectors = Vec::new();
        for cep in &pass.call_entry_paths {
            let sel = next_v;
            next_v += 1;
            selectors.push(sel);
            for &l in &cep.cond {
                clauses.push(vec![-sel, map_l(l)]);
            }
        }
        clauses.push(selectors);
    }
    for &l in eq_lits {
        clauses.push(vec![map_l(l)]);
    }

    let mut f = fs::File::create(path).expect("create DIMACS CNF");
    writeln!(
        f,
        "c Q141 preserved deciding-pass input relation for pass {} at witness {} (0x{:016x})",
        pass.pass_id, witness, witness as u64
    )
    .unwrap();
    writeln!(f, "p cnf {} {}", next_v - 1, clauses.len()).unwrap();
    for cl in clauses {
        for lit in cl {
            write!(f, "{lit} ").unwrap();
        }
        writeln!(f, "0").unwrap();
    }
}

pub struct AdmissionCheckOptions {
    pub expected_pass_id: Option<String>,
    pub expected_harness_sha256: Option<String>,
    pub drop_probe: bool,
    pub drop_raw_slot0: bool,
    pub witness_override_i64: Option<i64>,
    pub flip_polarity_bit: Option<usize>,
    pub simulate_inconclusive_solver: bool,
    pub bound_jvm_refutation: Option<BoundJvmRefutationReceipt>,
    pub out_cnf: Option<PathBuf>,
}

fn covered_preconditions_manifest() -> Vec<&'static str> {
    vec![
        "single static method over a signed 64-bit long parameter in slot 0 (descriptor `(J)...`)",
        "non-empty `--assume` guard expressed in the tool's parameter expression language (no target self-call, not externally javac-compiled, no object receiver/setup preconditions)",
        "main proof finished with Verdict::Verified and identified complete deciding pass(es) matching main PropertyHarness.class SHA-256 with zero unaccounted paths",
        "deciding-pass input-relation gate cone contains only well-formed propositional Input / And / Xor / Ite definitions covering every parameter and path literal",
        "at least one feasible call-entry path reached the target invocation PC in PropertyHarness.check before entering the callee (excluding target-body and failed-assertion literals)",
        "vacuity probe finished on a distinct linked check with matching probe PropertyHarness.class SHA-256, Verdict::Violation, and explicitly populated `raw_inputs[0]` before string rendering",
    ]
}

fn is_valid_sha256_hex(s: &str) -> bool {
    s.len() == 64 && s.bytes().all(|b| b.is_ascii_hexdigit())
}

fn evaluate_guard_in_rust(ctx: &PropertyContextRecord, witness_i64: i64) -> Result<bool, String> {
    let Some(ref src) = ctx.assume_text else {
        return Err(String::from("no --assume expression"));
    };
    let params = vec![Param {
        name: ctx
            .params
            .first()
            .map(|p| p.name.clone())
            .unwrap_or_else(|| String::from("millis")),
        ty: Type::Long,
        slot: 0,
    }];
    let expr = harness::expr::parse(src, &params).map_err(|e| e.to_string())?;
    let val = harness::expr::eval_with(
        &expr,
        &[InterpValue::Long(witness_i64), InterpValue::Int(0)],
        &[],
    )
    .map_err(|e| e.to_string())?;
    Ok(val == InterpValue::Int(1))
}

fn validate_pass_cone_and_slots(dp: &PassRecord) -> Result<&SlotBindingRecord, (&'static str, String)> {
    if !dp.gate_cone.unsupported_defs.is_empty() {
        return Err((
            "unsupported_gate_kind_in_input_cone",
            format!(
                "Deciding pass `{}` input relation depends on non-propositional gate defs ({:?}); withholding loss conclusion.",
                dp.pass_id, dp.gate_cone.unsupported_defs
            ),
        ));
    }
    if dp.input_slots.len() != 1 {
        return Err((
            "invalid_slot_binding",
            format!(
                "Deciding pass `{}` has {} input slots; expected exactly 1 64-bit `long` slot 0.",
                dp.pass_id,
                dp.input_slots.len()
            ),
        ));
    }
    let slot0 = &dp.input_slots[0];
    if slot0.slot != 0
        || slot0.descriptor != "J"
        || slot0.java_type != "long"
        || slot0.bit_width != 64
        || slot0.param_lits.len() != 64
        || slot0.param_lits.contains(&0)
    {
        return Err((
            "invalid_slot_binding",
            format!(
                "Deciding pass `{}` slot 0 binding is invalid (slot={}, descriptor={}, java_type={}, bit_width={}, lits_len={}); expected 64-bit `J`/`long` with 64 non-zero literals.",
                dp.pass_id,
                slot0.slot,
                slot0.descriptor,
                slot0.java_type,
                slot0.bit_width,
                slot0.param_lits.len()
            ),
        ));
    }

    let mut defined_vars: HashSet<usize> = HashSet::new();
    for &v in &dp.gate_cone.free_input_vars {
        if v < 2 || !defined_vars.insert(v) {
            return Err((
                "malformed_gate_cone",
                format!("Deciding pass `{}` has invalid or duplicate free input var {v}.", dp.pass_id),
            ));
        }
    }
    for g in &dp.gate_cone.gates {
        let expected_arity = match g.kind.as_str() {
            "And" | "Xor" => 2,
            "Ite" => 3,
            other => {
                return Err((
                    "malformed_gate_cone",
                    format!("Deciding pass `{}` has unknown gate kind `{other}`.", dp.pass_id),
                ))
            }
        };
        if g.var < 2 || g.args.len() != expected_arity || !defined_vars.insert(g.var) {
            return Err((
                "malformed_gate_cone",
                format!(
                    "Deciding pass `{}` gate var {} (`{}`) is duplicate or has wrong arity {}.",
                    dp.pass_id,
                    g.var,
                    g.kind,
                    g.args.len()
                ),
            ));
        }
        for &a in &g.args {
            if a == 0 {
                return Err((
                    "malformed_gate_cone",
                    format!("Deciding pass `{}` gate {} has literal 0.", dp.pass_id, g.var),
                ));
            }
            let av = a.unsigned_abs() as usize;
            if av >= 2 && (av >= g.var || !defined_vars.contains(&av)) {
                return Err((
                    "malformed_gate_cone",
                    format!(
                        "Deciding pass `{}` gate {} references undefined or non-topological var {av}.",
                        dp.pass_id, g.var
                    ),
                ));
            }
        }
    }

    let check_lit = |l: Lit, what: &str| -> Result<(), (&'static str, String)> {
        if l == 0 {
            return Err((
                "malformed_gate_cone",
                format!("Deciding pass `{}` has zero literal in {what}.", dp.pass_id),
            ));
        }
        let v = l.unsigned_abs() as usize;
        if v >= 2 && !defined_vars.contains(&v) {
            return Err((
                "malformed_gate_cone",
                format!(
                    "Deciding pass `{}` literal {l} in {what} is missing from gate_cone.",
                    dp.pass_id
                ),
            ));
        }
        Ok(())
    };

    for &l in &slot0.param_lits {
        check_lit(l, "slot0.param_lits")?;
    }
    for &l in &dp.initial_conditions {
        check_lit(l, "initial_conditions")?;
    }
    for cep in &dp.call_entry_paths {
        for &l in &cep.cond {
            check_lit(l, "call_entry_paths.cond")?;
        }
    }
    for sh in &dp.effective_shapes {
        for &l in &sh.word_lits {
            check_lit(l, "effective_shapes.word_lits")?;
        }
        for pl in &sh.part_lits {
            for &l in pl {
                check_lit(l, "effective_shapes.part_lits")?;
            }
        }
    }

    Ok(slot0)
}

pub fn evaluate_admission_on_packet(
    packet: &CapturedPacket,
    opts: &AdmissionCheckOptions,
) -> JsonValue {
    let query_started = Instant::now();
    let ctx = &packet.property_context;
    let preconditions = covered_preconditions_manifest();
    let is_control_query = opts.witness_override_i64.is_some() || opts.flip_polarity_bit.is_some();

    let finish_early =
        |category: &str, subkind: &str, control_only: bool, reason: String, extra: JsonValue| -> JsonValue {
            let query_ms = (query_started.elapsed().as_secs_f64() * 1_000_000.0).round() / 1_000.0;
            json!({
                "category": category,
                "subkind": subkind,
                "control_only": control_only,
                "reason": reason,
                "covered_preconditions": preconditions,
                "coverage_note": "Admitting one probe witness checks only that this typed witness is representable in the deciding pass; it never establishes full domain coverage.",
                "evidence_source": packet.evidence_source,
                "disposable_mutation": packet.disposable_mutation,
                "capture_overhead_ms": packet.capture_overhead_ms,
                "admission_query_ms": query_ms,
                "details": extra,
            })
        };

    if let Some(bit_k) = opts.flip_polarity_bit {
        if bit_k >= 64 {
            return finish_early(
                "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
                "invalid_polarity_bit_index",
                true,
                format!("Polarity bit index {bit_k} is outside 64-bit range 0..64."),
                json!({ "flip_polarity_bit": bit_k }),
            );
        }
    }

    // 1. Guard & scalar precondition validation
    if ctx.assume_text.is_none() || ctx.probe_bytes_empty {
        return finish_early(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "empty_guard_no_probe",
            is_control_query,
            String::from("No `--assume` guard was supplied (`harness.probe` is empty), so no separate non-vacuity witness exists to check."),
            json!({ "assume": ctx.assume_text, "probe_bytes_empty": ctx.probe_bytes_empty }),
        );
    }

    let valid_single_long_param = ctx.params.len() == 1
        && ctx.params[0].slot == 0
        && ctx.params[0].descriptor == "J"
        && ctx.params[0].java_type == "long";
    if ctx.over_objects
        || ctx.has_setup
        || ctx.assume_has_call
        || ctx.assume_is_compiled
        || ctx.entry_type_descriptors != vec![String::from("J")]
        || !valid_single_long_param
    {
        return finish_early(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "unsupported_precondition_shape",
            is_control_query,
            String::from("Claim uses object/setup construction, a self-call or javac-compiled `--assume`, or non-(long slot 0) entry parameters outside covered scalar preconditions."),
            json!({
                "entry_type_descriptors": ctx.entry_type_descriptors,
                "params_len": ctx.params.len(),
                "over_objects": ctx.over_objects,
                "has_setup": ctx.has_setup,
                "assume_has_call": ctx.assume_has_call,
                "assume_is_compiled": ctx.assume_is_compiled,
            }),
        );
    }

    let Some(ref ctx_probe_sha) = ctx.probe_harness_sha256 else {
        return finish_early(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "probe_harness_digest_mismatch",
            is_control_query,
            String::from("Guarded property context is missing `probe_harness_sha256`."),
            json!({ "main_harness_sha256": ctx.main_harness_sha256 }),
        );
    };
    if !is_valid_sha256_hex(&ctx.main_harness_sha256)
        || !is_valid_sha256_hex(ctx_probe_sha)
        || &ctx.main_harness_sha256 == ctx_probe_sha
    {
        return finish_early(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "harness_digest_mismatch",
            is_control_query,
            String::from("Main and vacuity-probe harness SHA-256 digests must be valid distinct 64-hex digests."),
            json!({
                "main_harness_sha256": ctx.main_harness_sha256,
                "probe_harness_sha256": ctx_probe_sha,
            }),
        );
    }

    // 2. Main check & complete deciding-pass linkage (unconditional!)
    let Some(dcid) = packet.deciding_check_id.filter(|&id| id > 0) else {
        return finish_early(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "main_proof_not_verified",
            is_control_query,
            String::from("Packet has no valid `deciding_check_id`."),
            json!({ "deciding_check_id": packet.deciding_check_id }),
        );
    };
    if packet.main_proof_verdict != "Verified" || packet.deciding_pass_ids.is_empty() {
        return finish_early(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "main_proof_not_verified",
            is_control_query,
            format!(
                "Main proof did not finish with Verified deciding pass(es) (verdict={}).",
                packet.main_proof_verdict
            ),
            json!({
                "main_proof_verdict": packet.main_proof_verdict,
                "deciding_pass_ids": packet.deciding_pass_ids,
            }),
        );
    }

    let matching_main_checks: Vec<&BmcCheckRecord> = packet
        .checks
        .iter()
        .filter(|c| c.check_id == dcid)
        .collect();
    if matching_main_checks.len() != 1 {
        return finish_early(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "wrong_pass_identity",
            is_control_query,
            format!(
                "Expected uniquely 1 BmcCheckRecord for deciding_check_id={dcid}, found {}.",
                matching_main_checks.len()
            ),
            json!({ "deciding_check_id": dcid }),
        );
    }
    let main_check = matching_main_checks[0];
    let unique_deciding_set: HashSet<&String> = packet.deciding_pass_ids.iter().collect();
    if main_check.is_vacuity_probe_check
        || main_check.final_verdict != "Verified"
        || main_check.harness_class != "PropertyHarness"
        || main_check.harness_method != "check"
        || main_check.deciding_pass_ids != packet.deciding_pass_ids
        || unique_deciding_set.len() != packet.deciding_pass_ids.len()
    {
        return finish_early(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "wrong_pass_identity",
            is_control_query,
            format!(
                "Main check `{dcid}` linkage is inconsistent with `deciding_pass_ids` or Marked as probe/non-Verified."
            ),
            json!({
                "check_id": dcid,
                "is_vacuity_probe_check": main_check.is_vacuity_probe_check,
                "final_verdict": main_check.final_verdict,
                "check_deciding_pass_ids": main_check.deciding_pass_ids,
                "packet_deciding_pass_ids": packet.deciding_pass_ids,
            }),
        );
    }
    if main_check.harness_file_sha256.as_deref() != Some(ctx.main_harness_sha256.as_str()) {
        return finish_early(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "harness_digest_mismatch",
            is_control_query,
            String::from("Main BmcCheckRecord harness SHA-256 does not match `property_context.main_harness_sha256`."),
            json!({
                "check_harness_sha256": main_check.harness_file_sha256,
                "main_harness_sha256": ctx.main_harness_sha256,
            }),
        );
    }
    if main_check.parts_count == 0 && packet.deciding_pass_ids.len() != 1 {
        return finish_early(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "wrong_pass_identity",
            is_control_query,
            format!(
                "Unpartitioned main check (parts_count=0) must have exactly 1 deciding pass, got {}.",
                packet.deciding_pass_ids.len()
            ),
            json!({ "deciding_pass_ids": packet.deciding_pass_ids }),
        );
    }

    // Verify the complete deciding-pass ID list matches all passes flagged `is_deciding_pass`
    // and (when partitioned) covers every settled Verified partitioned pass of `dcid`.
    let passes_in_dcid: Vec<&PassRecord> = packet
        .passes
        .iter()
        .filter(|p| p.check_id == dcid)
        .collect();
    let flagged_in_dcid: Vec<String> = passes_in_dcid
        .iter()
        .filter(|p| p.is_deciding_pass)
        .map(|p| p.pass_id.clone())
        .collect();
    if flagged_in_dcid != packet.deciding_pass_ids {
        return finish_early(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "wrong_pass_identity",
            is_control_query,
            format!(
                "Passes marked `is_deciding_pass` in check {dcid} ({flagged_in_dcid:?}) do not match `deciding_pass_ids` ({:?}).",
                packet.deciding_pass_ids
            ),
            json!({
                "flagged_in_check": flagged_in_dcid,
                "deciding_pass_ids": packet.deciding_pass_ids,
            }),
        );
    }
    if main_check.parts_count > 0 {
        let settled_parts: Vec<String> = passes_in_dcid
            .iter()
            .filter(|p| {
                p.is_partitioned_part && p.wanted_restart.is_none() && p.pass_verdict == "Verified"
            })
            .map(|p| p.pass_id.clone())
            .collect();
        if settled_parts != packet.deciding_pass_ids {
            return finish_early(
                "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
                "incomplete_partition_deciding_passes",
                is_control_query,
                format!(
                    "Partitioned main check deciding_pass_ids ({:?}) omits or mismatches settled leaf passes ({settled_parts:?}).",
                    packet.deciding_pass_ids
                ),
                json!({
                    "settled_leaf_passes": settled_parts,
                    "deciding_pass_ids": packet.deciding_pass_ids,
                }),
            );
        }
    }

    if let Some(ref exp_pass) = opts.expected_pass_id {
        if packet.deciding_pass_ids != vec![exp_pass.clone()] {
            return finish_early(
                "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
                "wrong_pass_identity",
                is_control_query,
                format!(
                    "Requested expected_pass_id `{exp_pass}` does not match actual deciding_pass_ids {:?}.",
                    packet.deciding_pass_ids
                ),
                json!({
                    "expected_pass_id": exp_pass,
                    "actual_deciding_pass_ids": packet.deciding_pass_ids,
                }),
            );
        }
    }

    let expected_sha = opts
        .expected_harness_sha256
        .as_deref()
        .unwrap_or(&ctx.main_harness_sha256);
    if expected_sha != ctx.main_harness_sha256 {
        return finish_early(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "harness_digest_mismatch",
            is_control_query,
            format!(
                "Expected harness SHA-256 `{expected_sha}` does not match main PropertyHarness.class SHA-256 `{}`.",
                ctx.main_harness_sha256
            ),
            json!({
                "expected_harness_sha256": expected_sha,
                "main_harness_sha256": ctx.main_harness_sha256,
            }),
        );
    }

    // 3. Vacuity probe linkage & verdict validation BEFORE requiring non-empty call-entry paths!
    // (On a contradictory vacuous guard, the main pass proves all paths infeasible before any
    // target call is reached, so `call_entry_paths` is legitimately empty while the probe proves
    // `Verified` -> `PROBE_FAILURE_OR_VACUOUS / vacuous_guard`.)
    if opts.drop_probe || packet.vacuity_probe.is_none() {
        return finish_early(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "missing_probe_result",
            is_control_query,
            String::from("No vacuity probe result was captured for this guarded property."),
            json!({ "drop_probe": opts.drop_probe }),
        );
    }
    let probe = packet.vacuity_probe.as_ref().unwrap();
    if &probe.probe_harness_sha256 != ctx_probe_sha
        || probe.probe_harness_sha256 == ctx.main_harness_sha256
    {
        return finish_early(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "probe_harness_digest_mismatch",
            is_control_query,
            format!(
                "Vacuity probe harness SHA-256 `{}` does not match property context probe SHA-256 `{ctx_probe_sha}`.",
                probe.probe_harness_sha256
            ),
            json!({
                "probe_harness_sha256": probe.probe_harness_sha256,
                "expected_probe_harness_sha256": ctx_probe_sha,
            }),
        );
    }
    let Some(pcid) = probe.probe_check_id.filter(|&id| id > 0 && id != dcid) else {
        return finish_early(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "invalid_probe_linkage",
            is_control_query,
            format!(
                "Vacuity probe `probe_check_id` ({:?}) must exist and differ from main `deciding_check_id` ({dcid}).",
                probe.probe_check_id
            ),
            json!({
                "probe_check_id": probe.probe_check_id,
                "deciding_check_id": dcid,
            }),
        );
    };
    let matching_probe_checks: Vec<&BmcCheckRecord> = packet
        .checks
        .iter()
        .filter(|c| c.check_id == pcid)
        .collect();
    if matching_probe_checks.len() != 1 {
        return finish_early(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "invalid_probe_linkage",
            is_control_query,
            format!(
                "Expected uniquely 1 BmcCheckRecord for probe_check_id={pcid}, found {}.",
                matching_probe_checks.len()
            ),
            json!({ "probe_check_id": pcid }),
        );
    }
    let probe_chk = matching_probe_checks[0];
    if !probe_chk.is_vacuity_probe_check
        || probe_chk.harness_class != "PropertyHarness"
        || probe_chk.harness_method != "check"
        || probe_chk.harness_file_sha256.as_deref() != Some(ctx_probe_sha.as_str())
        || probe_chk.final_verdict != probe.verdict
    {
        return finish_early(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "invalid_probe_linkage",
            is_control_query,
            format!("Vacuity probe BmcCheckRecord `{pcid}` metadata/digest/verdict does not match `vacuity_probe`."),
            json!({ "probe_check_id": pcid }),
        );
    }

    // Validate deciding-pass identity, harness digest, slot bindings, and gate cone unconditionally
    // even before checking probe verdict; require non-empty `call_entry_paths` once probe is Violation.
    let mut deciding_passes_raw: Vec<&PassRecord> = Vec::new();
    for pid in &packet.deciding_pass_ids {
        let matches: Vec<&PassRecord> = packet.passes.iter().filter(|p| &p.pass_id == pid).collect();
        if matches.len() != 1 {
            return finish_early(
                "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
                "missing_deciding_pass_record",
                is_control_query,
                format!("Deciding pass `{pid}` missing or duplicated in `packet.passes`."),
                json!({ "pass_id": pid }),
            );
        }
        let dp = matches[0];
        if dp.check_id != dcid
            || !dp.is_deciding_pass
            || dp.is_vacuity_probe_check
            || dp.wanted_restart.is_some()
            || dp.pass_verdict != "Verified"
            || dp.calls_as_one_function != !main_check.calls_as_written
            || dp.is_partitioned_part != (main_check.parts_count > 0)
        {
            return finish_early(
                "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
                "wrong_pass_identity",
                is_control_query,
                format!(
                    "Deciding pass `{}` failed unconditional identity/finality invariants (check_id={}, is_deciding={}, is_probe={}, wanted_restart={:?}, verdict={}).",
                    dp.pass_id,
                    dp.check_id,
                    dp.is_deciding_pass,
                    dp.is_vacuity_probe_check,
                    dp.wanted_restart,
                    dp.pass_verdict
                ),
                json!({ "pass_id": dp.pass_id }),
            );
        }
        if dp.harness_class != "PropertyHarness"
            || dp.harness_method != "check"
            || dp.harness_descriptor != "(J)V"
            || dp.harness_file_sha256.as_deref() != Some(ctx.main_harness_sha256.as_str())
        {
            return finish_early(
                "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
                "harness_digest_mismatch",
                is_control_query,
                format!(
                    "Deciding pass `{}` harness metadata or SHA-256 did not match main PropertyHarness.check(J)V.",
                    dp.pass_id
                ),
                json!({
                    "pass_id": dp.pass_id,
                    "harness_class": dp.harness_class,
                    "harness_descriptor": dp.harness_descriptor,
                    "harness_file_sha256": dp.harness_file_sha256,
                }),
            );
        }
        deciding_passes_raw.push(dp);
    }

    match probe.verdict.as_str() {
        "Verified" => {
            return finish_early(
                "PROBE_FAILURE_OR_VACUOUS",
                "vacuous_guard",
                is_control_query,
                String::from("Vacuity probe proved Verified: no input in the domain reaches the target call under `--assume`."),
                json!({ "probe_verdict": probe.verdict, "main_proof_vacuous": packet.main_proof_vacuous }),
            );
        }
        "Unverifiable" => {
            if probe.out_of_time {
                return finish_early(
                    "INCONCLUSIVE_SOLVER_OR_SCOPE",
                    "probe_timeout",
                    is_control_query,
                    format!(
                        "Vacuity probe timed out without producing a reachability witness ({:?}).",
                        probe.problem
                    ),
                    json!({ "probe_verdict": probe.verdict, "problem": probe.problem }),
                );
            }
            return finish_early(
                "PROBE_FAILURE_OR_VACUOUS",
                "probe_unverifiable",
                is_control_query,
                format!(
                    "Vacuity probe returned Unverifiable ({:?}), so no reachability witness is available.",
                    probe.problem
                ),
                json!({ "probe_verdict": probe.verdict, "problem": probe.problem }),
            );
        }
        "Violation" => {}
        other => {
            return finish_early(
                "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
                "invalid_probe_verdict",
                is_control_query,
                format!(
                    "Vacuity probe verdict `{other}` is invalid; expected Verified, Violation, or Unverifiable."
                ),
                json!({ "probe_verdict": other }),
            );
        }
    }

    // 4. Per-deciding-pass call-entry path coverage, slot binding, and gate-cone validation
    //    (now that we know the vacuity probe reported a reachable Violation witness!)
    let mut deciding_passes: Vec<(&PassRecord, &SlotBindingRecord)> = Vec::new();
    for dp in deciding_passes_raw {
        let Some(target_pc) = dp.target_call_pc else {
            return finish_early(
                "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
                "incomplete_call_entry_paths",
                is_control_query,
                format!("Deciding pass `{}` has no resolved `target_call_pc`.", dp.pass_id),
                json!({ "pass_id": dp.pass_id }),
            );
        };
        if !dp.complete_path_coverage
            || dp.unaccounted_paths > 0
            || dp.paths == 0
            || dp.call_entry_paths.is_empty()
            || dp.call_entry_paths.iter().any(|cep| cep.pc != target_pc)
        {
            return finish_early(
                "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
                "incomplete_call_entry_paths",
                is_control_query,
                format!(
                    "Deciding pass `{}` has incomplete or unaccounted call-entry path coverage (complete={}, unaccounted={}, paths={}, entry_paths={}).",
                    dp.pass_id,
                    dp.complete_path_coverage,
                    dp.unaccounted_paths,
                    dp.paths,
                    dp.call_entry_paths.len()
                ),
                json!({
                    "pass_id": dp.pass_id,
                    "complete_path_coverage": dp.complete_path_coverage,
                    "unaccounted_paths": dp.unaccounted_paths,
                }),
            );
        }
        let slot0 = match validate_pass_cone_and_slots(dp) {
            Ok(s) => s,
            Err((sub, msg)) => {
                return finish_early(
                    "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
                    sub,
                    is_control_query,
                    msg,
                    json!({ "pass_id": dp.pass_id }),
                );
            }
        };
        deciding_passes.push((dp, slot0));
    }

    if probe.has_raw_arrays || probe.has_raw_same {
        return finish_early(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "unexpected_non_scalar_probe_inputs",
            is_control_query,
            String::from("Vacuity probe recorded unexpected array or alias inputs on a scalar `(J)` signature."),
            json!({
                "has_raw_arrays": probe.has_raw_arrays,
                "has_raw_same": probe.has_raw_same,
            }),
        );
    }
    if opts.drop_raw_slot0 || !probe.raw_inputs.contains_key(&0) {
        return finish_early(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "missing_raw_input_slot",
            is_control_query,
            String::from("Vacuity probe returned Violation, but `raw_inputs` is missing slot 0 (`JbmcResult::arguments` would silently default missing slots to 0 at `lib/src/jbmc.rs:288`)."),
            json!({ "raw_inputs": probe.raw_inputs }),
        );
    }
    if probe.raw_inputs.len() != 1 {
        return finish_early(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "unexpected_extra_raw_input_slots",
            is_control_query,
            format!(
                "Vacuity probe recorded {} scalar slots; expected only slot 0.",
                probe.raw_inputs.len()
            ),
            json!({ "raw_inputs": probe.raw_inputs }),
        );
    }

    let raw_slot0 = &probe.raw_inputs[&0];
    let parsed_raw_i64: i64 = match raw_slot0.trim().parse::<i64>() {
        Ok(v) => v,
        Err(e) => {
            return finish_early(
                "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
                "malformed_raw_input_slot",
                is_control_query,
                format!("Slot 0 raw input `{raw_slot0}` could not be parsed as signed i64: {e}"),
                json!({ "raw_slot0": raw_slot0 }),
            );
        }
    };

    // Cross-check against `JbmcResult::arguments(&[Type::Long])` once slot presence is confirmed.
    let synthetic_jbmc = JbmcResult {
        verdict: Verdict::Violation,
        version: String::new(),
        properties: 0,
        raw_inputs: probe.raw_inputs.clone(),
        raw_arrays: BTreeMap::new(),
        raw_same: BTreeMap::new(),
        stage: None,
        problem: None,
        log: PathBuf::new(),
        seconds: 0.0,
        native: None,
        gaps: Vec::new(),
        gap_mode: None,
        ending: crate::jbmc::Ending::Counterexample,
        profile: crate::phases::Profile::default(),
        congruence: None,
    };
    let decoded_arg = synthetic_jbmc
        .arguments(&[Type::Long])
        .ok()
        .and_then(|mut v| v.pop());
    if decoded_arg != Some(Argument::Scalar(InterpValue::Long(parsed_raw_i64))) {
        return finish_early(
            "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
            "typed_argument_mismatch",
            is_control_query,
            format!(
                "Typed decoding {:?} disagreed with raw slot 0 i64 `{parsed_raw_i64}`.",
                decoded_arg
            ),
            json!({ "raw_slot0": raw_slot0 }),
        );
    }

    // 5. Always verify the recorded probe witness satisfies `--assume` independently.
    let probe_witness_guard_holds = match evaluate_guard_in_rust(ctx, parsed_raw_i64) {
        Ok(holds) => holds,
        Err(err) => {
            return finish_early(
                "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
                "guard_eval_unsupported",
                is_control_query,
                format!("Independent Rust guard evaluation failed: {err}"),
                json!({ "assume": ctx.assume_text, "witness_i64": parsed_raw_i64.to_string() }),
            );
        }
    };
    if !probe_witness_guard_holds {
        return finish_early(
            "PROBE_FAILURE_OR_VACUOUS",
            "probe_witness_failed_independent_guard",
            is_control_query,
            format!(
                "Recorded probe witness `{parsed_raw_i64}` (0x{:016x}) does not satisfy `--assume` (`{}`) under independent evaluation.",
                parsed_raw_i64 as u64,
                ctx.assume_text.as_deref().unwrap_or("")
            ),
            json!({
                "witness_i64": parsed_raw_i64.to_string(),
                "witness_u64_hex": format!("0x{:016x}", parsed_raw_i64 as u64),
            }),
        );
    }

    let base_witness = opts.witness_override_i64.unwrap_or(parsed_raw_i64);
    let effective_queried_i64 = if let Some(fk) = opts.flip_polarity_bit {
        ((base_witness as u64) ^ (1u64 << fk)) as i64
    } else {
        base_witness
    };
    let effective_query_guard_holds = evaluate_guard_in_rust(ctx, effective_queried_i64).unwrap_or(false);

    let lsb_bits: Vec<u8> = (0..64)
        .map(|k| (((effective_queried_i64 as u64) >> k) & 1) as u8)
        .collect();

    // 6. Fresh-solver existential SAT query across all deciding passes & call-entry paths
    let mut any_cycles_engaged = false;
    let mut path_outcomes: Vec<JsonValue> = Vec::new();
    let mut admitted_witness_detail: Option<JsonValue> = None;
    let mut saw_unknown = false;
    let mut total_cone_clauses = 0usize;
    let mut total_cone_vars = 0usize;
    let mut solver_sig = String::new();

    for &(dp, slot0) in &deciding_passes {
        if !dp.effective_shapes.is_empty() {
            any_cycles_engaged = true;
        }

        let mut eq_orig_lits: Vec<Lit> = Vec::with_capacity(64);
        for (k, &param_lit) in slot0.param_lits.iter().enumerate() {
            let want_one = (((effective_queried_i64 as u64) >> k) & 1) == 1;
            eq_orig_lits.push(if want_one { param_lit } else { -param_lit });
        }

        if let Some(ref cnf_path) = opts.out_cnf {
            write_dimacs_cnf(cnf_path, dp, &eq_orig_lits, effective_queried_i64);
        }

        let mut cone_solver =
            CompactConeSolver::build(&dp.gate_cone, opts.simulate_inconclusive_solver);
        solver_sig = cone_solver.solver.signature();
        total_cone_clauses += cone_solver.clauses_emitted;
        total_cone_vars += dp.gate_cone.cone_variable_count;

        for cep in &dp.call_entry_paths {
            let mut assumptions: Vec<Lit> = Vec::new();
            let mut trivial_false = false;
            for &orig_l in dp
                .initial_conditions
                .iter()
                .chain(cep.cond.iter())
                .chain(eq_orig_lits.iter())
            {
                let mapped = cone_solver.map_lit(orig_l);
                if mapped == FALSE {
                    trivial_false = true;
                } else if mapped != TRUE {
                    assumptions.push(mapped);
                }
            }
            let ans = if trivial_false {
                Some(false)
            } else {
                cone_solver.solver.solve(&assumptions)
            };
            match ans {
                Some(true) => {
                    let vals = cone_solver.eval_cone_from_inputs(&dp.gate_cone);
                    let reconstructed = eval_word_i64(&slot0.param_lits, &vals);
                    let conds_verified = dp
                        .initial_conditions
                        .iter()
                        .chain(cep.cond.iter())
                        .all(|&l| {
                            let v = l.unsigned_abs() as usize;
                            let raw = *vals.get(&v).unwrap_or(&false);
                            if l < 0 { !raw } else { raw }
                        });
                    assert_eq!(
                        reconstructed, effective_queried_i64,
                        "reconstructed 64-bit parameter word must equal queried value"
                    );
                    assert!(
                        conds_verified,
                        "all deciding-pass initial and call-entry path conditions must hold in model"
                    );

                    let internal_parts: Vec<Vec<String>> = dp
                        .effective_shapes
                        .iter()
                        .map(|sh| {
                            sh.part_lits
                                .iter()
                                .map(|pl| eval_word_i64(pl, &vals).to_string())
                                .collect()
                        })
                        .collect();

                    path_outcomes.push(json!({
                        "pass_id": dp.pass_id,
                        "path_index": cep.path_index,
                        "pc": cep.pc,
                        "status": "SAT",
                        "reconstructed_i64": reconstructed.to_string(),
                        "internal_cycled_parts": internal_parts,
                    }));

                    if admitted_witness_detail.is_none() {
                        admitted_witness_detail = Some(json!({
                            "admitting_pass_id": dp.pass_id,
                            "admitting_path_index": cep.path_index,
                            "admitting_call_pc": cep.pc,
                            "reconstructed_i64": reconstructed.to_string(),
                            "reconstructed_u64_hex": format!("0x{:016x}", reconstructed as u64),
                            "internal_cycled_parts": internal_parts,
                            "all_path_conditions_verified_on_dag": conds_verified,
                        }));
                    }
                }
                Some(false) => {
                    path_outcomes.push(json!({
                        "pass_id": dp.pass_id,
                        "path_index": cep.path_index,
                        "pc": cep.pc,
                        "status": "UNSAT",
                    }));
                }
                None => {
                    saw_unknown = true;
                    path_outcomes.push(json!({
                        "pass_id": dp.pass_id,
                        "path_index": cep.path_index,
                        "pc": cep.pc,
                        "status": "UNKNOWN",
                    }));
                }
            }
        }
    }

    let query_ms = (query_started.elapsed().as_secs_f64() * 1_000_000.0).round() / 1_000.0;
    let common_details = json!({
        "deciding_check_id": dcid,
        "deciding_pass_ids": packet.deciding_pass_ids,
        "main_harness_sha256": ctx.main_harness_sha256,
        "probe_harness_sha256": probe.probe_harness_sha256,
        "raw_slot0_decimal": raw_slot0,
        "recorded_probe_witness_i64": parsed_raw_i64.to_string(),
        "queried_witness_i64": effective_queried_i64.to_string(),
        "queried_witness_u64_hex": format!("0x{:016x}", effective_queried_i64 as u64),
        "lsb_first_bits": lsb_bits,
        "witness_override_i64": opts.witness_override_i64.map(|v| v.to_string()),
        "flipped_polarity_bit": opts.flip_polarity_bit,
        "recorded_probe_witness_guard_holds": probe_witness_guard_holds,
        "effective_query_guard_holds": effective_query_guard_holds,
        "cycles_engaged_in_deciding_pass": any_cycles_engaged,
        "fresh_solver_signature": solver_sig,
        "cone_variables": total_cone_vars,
        "cone_clauses": total_cone_clauses,
        "path_outcomes": path_outcomes,
        "admitted_witness_detail": admitted_witness_detail,
    });

    // 7. Control-only classification for polarity flips or witness overrides
    if is_control_query {
        let (subkind, reason) = if admitted_witness_detail.is_some() {
            (
                "control_query_sat",
                format!(
                    "Control-only query `{effective_queried_i64}` (0x{:016x}) is SAT in the preserved deciding-pass relation.",
                    effective_queried_i64 as u64
                ),
            )
        } else if saw_unknown {
            (
                "control_query_inconclusive",
                format!(
                    "Control-only query `{effective_queried_i64}` (0x{:016x}) ended inconclusively (UNKNOWN).",
                    effective_queried_i64 as u64
                ),
            )
        } else if !effective_query_guard_holds {
            (
                "control_query_outside_guard",
                format!(
                    "Control-only modified query `{effective_queried_i64}` (0x{:016x}) lies outside `--assume` and is rejected by the preserved call-entry guard.",
                    effective_queried_i64 as u64
                ),
            )
        } else {
            (
                "control_query_unsat_inside_guard",
                format!(
                    "Control-only query `{effective_queried_i64}` (0x{:016x}) satisfies `--assume` but is UNSAT in the preserved deciding-pass relation.",
                    effective_queried_i64 as u64
                ),
            )
        };
        return json!({
            "category": "CONTROL_QUERY_ONLY",
            "subkind": subkind,
            "control_only": true,
            "reason": reason,
            "covered_preconditions": preconditions,
            "coverage_note": "Control-only override/polarity query; never classified as an authentic probe witness outcome.",
            "evidence_source": packet.evidence_source,
            "disposable_mutation": packet.disposable_mutation,
            "capture_overhead_ms": packet.capture_overhead_ms,
            "admission_query_ms": query_ms,
            "details": common_details,
        });
    }

    // 8. Authentic recorded vacuity-probe witness classification
    let is_unmodified_prod = packet.evidence_source == "live_native_unmodified_production"
        && packet.disposable_mutation.is_none();

    if admitted_witness_detail.is_some() {
        if any_cycles_engaged {
            return json!({
                "category": "ADMITTED_BY_DECIDING_PASS",
                "subkind": "witness_admitted_with_cycles_engaged",
                "control_only": !is_unmodified_prod,
                "reason": format!(
                    "Typed probe witness `{parsed_raw_i64}` (0x{:016x}) satisfies `--assume` independently and is existentially SAT in the preserved deciding-pass cyclic input relation.",
                    parsed_raw_i64 as u64
                ),
                "covered_preconditions": preconditions,
                "coverage_note": "Admitting one probe witness checks only that this typed witness is representable in the deciding pass; it never establishes full domain coverage.",
                "evidence_source": packet.evidence_source,
                "disposable_mutation": packet.disposable_mutation,
                "capture_overhead_ms": packet.capture_overhead_ms,
                "admission_query_ms": query_ms,
                "details": common_details,
            });
        }
        return json!({
            "category": "ORDINARY_BYPASS_NO_CYCLES",
            "subkind": "witness_admitted_without_cycle_rewriting",
            "control_only": !is_unmodified_prod,
            "reason": format!(
                "Typed probe witness `{parsed_raw_i64}` (0x{:016x}) is admitted by the deciding pass, but `Blaster::cycled` was not engaged (`effective_shapes` empty); kept separate from cyclic admission.",
                parsed_raw_i64 as u64
            ),
            "covered_preconditions": preconditions,
            "coverage_note": "Admitting one probe witness checks only that this typed witness is representable in the deciding pass; it never establishes full domain coverage.",
            "evidence_source": packet.evidence_source,
            "disposable_mutation": packet.disposable_mutation,
            "capture_overhead_ms": packet.capture_overhead_ms,
            "admission_query_ms": query_ms,
            "details": common_details,
        });
    }

    if saw_unknown {
        return json!({
            "category": "INCONCLUSIVE_SOLVER_OR_SCOPE",
            "subkind": "inconclusive_solver_response",
            "control_only": !is_unmodified_prod,
            "reason": format!(
                "Fresh solver returned None (UNKNOWN) on at least one deciding-pass call-entry path for `{parsed_raw_i64}`; withholding lost-input conclusion."
            ),
            "covered_preconditions": preconditions,
            "coverage_note": "Admitting one probe witness checks only that this typed witness is representable in the deciding pass; it never establishes full domain coverage.",
            "evidence_source": packet.evidence_source,
            "disposable_mutation": packet.disposable_mutation,
            "capture_overhead_ms": packet.capture_overhead_ms,
            "admission_query_ms": query_ms,
            "details": common_details,
        });
    }

    // Exhaustively UNSAT across all decompositions & call-entry paths!
    if let Some(ref receipt) = opts.bound_jvm_refutation {
        if !is_unmodified_prod {
            return finish_early(
                "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
                "false_production_verdict_requires_unmodified_production_evidence",
                true,
                String::from("Refusing to classify CONFIRMED_FALSE_PRODUCTION_VERDICT from disposable mutation or synthetic control evidence; unmodified production evidence is required."),
                common_details,
            );
        }
        let receipt_guard_ok =
            evaluate_guard_in_rust(ctx, receipt.refuting_input_i64).unwrap_or(false);
        let binding_ok = receipt.target_class == ctx.target_class
            && receipt.target_method == ctx.target_method
            && receipt.target_descriptor == ctx.target_descriptor
            && Some(receipt.assume_text.as_str()) == ctx.assume_text.as_deref()
            && is_valid_sha256_hex(&receipt.target_class_sha256)
            && is_valid_sha256_hex(&receipt.oracle_output_sha256)
            && !receipt.java_runtime_version.trim().is_empty()
            && receipt.guard_holds_on_jvm
            && receipt_guard_ok
            && receipt.target_returned_false_on_jvm;
        if !binding_ok {
            return finish_early(
                "UNSUPPORTED_OR_MISMATCHED_EVIDENCE",
                "invalid_jvm_refutation_binding",
                false,
                String::from("Bound JVM refutation receipt failed target, guard, digest, or JVM counterexample verification."),
                common_details,
            );
        }
        return json!({
            "category": "CONFIRMED_FALSE_PRODUCTION_VERDICT",
            "subkind": "bound_production_lost_witness_and_jvm_refutation",
            "control_only": false,
            "reason": format!(
                "Unmodified production proof excluded legal probe witness `{parsed_raw_i64}` AND bound JVM receipt confirmed counterexample `{}` under `--assume`.",
                receipt.refuting_input_i64
            ),
            "covered_preconditions": preconditions,
            "coverage_note": "Stop immediately and follow CLAUDE.md private hold rules before repair or broader rechecks.",
            "evidence_source": packet.evidence_source,
            "disposable_mutation": packet.disposable_mutation,
            "capture_overhead_ms": packet.capture_overhead_ms,
            "admission_query_ms": query_ms,
            "details": common_details,
        });
    }

    let subkind = if packet.disposable_mutation.is_some() {
        "disposable_mutation_lost_probe_witness"
    } else if !is_unmodified_prod {
        "captured_control_lost_probe_witness"
    } else {
        "unmodified_production_lost_probe_witness"
    };

    json!({
        "category": "SURPRISING_LOST_INPUT",
        "subkind": subkind,
        "control_only": !is_unmodified_prod,
        "reason": format!(
            "Typed probe witness `{parsed_raw_i64}` (0x{:016x}) satisfies `--assume` independently and was reported by the vacuity probe, yet is exhaustively UNSAT across ALL internal decompositions and call-entry paths of the Verified deciding pass.",
            parsed_raw_i64 as u64
        ),
        "covered_preconditions": preconditions,
        "coverage_note": "Admitting one probe witness checks only that this typed witness is representable in the deciding pass; it never establishes full domain coverage.",
        "evidence_source": packet.evidence_source,
        "disposable_mutation": packet.disposable_mutation,
        "capture_overhead_ms": packet.capture_overhead_ms,
        "admission_query_ms": query_ms,
        "details": common_details,
    })
}

fn parse_flags(args: &[String]) -> HashMap<String, String> {
    let mut map = HashMap::new();
    let mut i = 0;
    while i < args.len() {
        let key = args[i]
            .strip_prefix("--")
            .unwrap_or_else(|| panic!("expected --flag, got {}", args[i]));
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

fn build_property_options(flags: &HashMap<String, String>, work_dir: PathBuf) -> property::Options {
    let classes = PathBuf::from(&flags["classes"]);
    let target = &flags["target"];
    let timeout_seconds: u64 = flags.get("timeout").map_or(30, |v| v.parse().unwrap());
    let mut opts = property::Options::new(std::slice::from_ref(&classes), target);
    opts.engine = ProofEngine::Native;
    opts.jbmc = String::from("/nonexistent/jbmc");
    opts.timeout_seconds = timeout_seconds;
    opts.assume = flags.get("assume").cloned();
    opts.assert = flags.get("assert").cloned();
    opts.work = Some(work_dir);
    if let Some(jh) = flags.get("java-home") {
        opts.java_home = Some(PathBuf::from(jh));
    }
    opts
}

fn load_bound_jvm_receipt(flags: &HashMap<String, String>) -> Option<BoundJvmRefutationReceipt> {
    flags.get("bound-jvm-refutation-json").map(|p| {
        let txt = fs::read_to_string(p).expect("read bound-jvm-refutation-json");
        serde_json::from_str(&txt).expect("parse BoundJvmRefutationReceipt")
    })
}

fn run_baseline(flags: &HashMap<String, String>) {
    let base_work = PathBuf::from(&flags["work"]);
    let repeats: usize = flags.get("repeats").map_or(1, |v| v.parse().unwrap());
    reset_capture(false);

    if repeats > 1 {
        let warm_opts = build_property_options(flags, base_work.join("warmup"));
        let _ = property::run(&warm_opts).unwrap();
    }

    let mut timings_ms = Vec::with_capacity(repeats);
    let mut last_outcome = None;
    for r in 0..repeats {
        let opts = build_property_options(flags, base_work.join(format!("iter-{r}")));
        let t0 = Instant::now();
        let outcome = property::run(&opts).unwrap();
        timings_ms.push((t0.elapsed().as_secs_f64() * 1_000_000.0).round() / 1_000.0);
        last_outcome = Some(outcome);
    }
    let outcome = last_outcome.expect("at least one run");
    let raw = serde_json::to_value(&outcome).unwrap();
    let native = raw
        .get("search")
        .and_then(|s| s.get("native"))
        .cloned()
        .unwrap_or(JsonValue::Null);
    let vacuity = raw
        .get("stated")
        .and_then(|s| s.get("vacuity"))
        .cloned()
        .unwrap_or(JsonValue::Null);

    let mut sorted = timings_ms.clone();
    sorted.sort_by(|a, b| a.partial_cmp(b).unwrap());
    let median_ms = sorted[sorted.len() / 2];

    let out = json!({
        "mode": "uninstrumented_baseline",
        "target": flags["target"],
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
    fs::write(
        &flags["out-json"],
        serde_json::to_string_pretty(&out).unwrap() + "\n",
    )
    .unwrap();
}

fn run_capture_and_check(flags: &HashMap<String, String>) {
    let base_work = PathBuf::from(&flags["work"]);
    let repeats: usize = flags.get("repeats").map_or(1, |v| v.parse().unwrap());
    let mutation_label = std::env::var("PROBE_ADMISSION_MUTATION")
        .ok()
        .filter(|s| !s.is_empty());

    if repeats > 1 {
        reset_capture(true);
        let warm_opts = build_property_options(flags, base_work.join("warmup"));
        let _ = property::run(&warm_opts).unwrap();
    }

    let mut timings_ms = Vec::with_capacity(repeats);
    let mut last_packet = None;
    let mut last_outcome = None;
    for r in 0..repeats {
        reset_capture(true);
        let opts = build_property_options(flags, base_work.join(format!("iter-{r}")));
        let t0 = Instant::now();
        let outcome = property::run(&opts).unwrap();
        let dt_ms = (t0.elapsed().as_secs_f64() * 1_000_000.0).round() / 1_000.0;
        timings_ms.push(dt_ms);
        let pkt = take_captured_packet(&outcome, mutation_label.clone());
        last_packet = Some(pkt);
        last_outcome = Some(outcome);
    }

    let packet = last_packet.expect("captured packet");
    let outcome = last_outcome.expect("outcome");
    if let Some(pkt_path) = flags.get("out-packet") {
        fs::write(
            pkt_path,
            serde_json::to_string_pretty(&packet).unwrap() + "\n",
        )
        .unwrap();
    }

    let check_opts = AdmissionCheckOptions {
        expected_pass_id: flags.get("expected-pass-id").cloned(),
        expected_harness_sha256: flags.get("expected-harness-sha256").cloned(),
        drop_probe: flags.get("drop-probe").is_some_and(|v| v == "true"),
        drop_raw_slot0: flags.get("drop-raw-slot0").is_some_and(|v| v == "true"),
        witness_override_i64: flags.get("witness-override-i64").map(|v| v.parse().unwrap()),
        flip_polarity_bit: flags.get("flip-polarity-bit").map(|v| v.parse().unwrap()),
        simulate_inconclusive_solver: flags
            .get("simulate-inconclusive-solver")
            .is_some_and(|v| v == "true"),
        bound_jvm_refutation: load_bound_jvm_receipt(flags),
        out_cnf: flags.get("out-cnf").map(PathBuf::from),
    };

    let admission = evaluate_admission_on_packet(&packet, &check_opts);
    let raw = serde_json::to_value(&outcome).unwrap();
    let native = raw
        .get("search")
        .and_then(|s| s.get("native"))
        .cloned()
        .unwrap_or(JsonValue::Null);
    let vacuity = raw
        .get("stated")
        .and_then(|s| s.get("vacuity"))
        .cloned()
        .unwrap_or(JsonValue::Null);

    let mut sorted = timings_ms.clone();
    sorted.sort_by(|a, b| a.partial_cmp(b).unwrap());
    let median_ms = sorted[sorted.len() / 2];

    let report = json!({
        "mode": "observed_capture_and_check",
        "target": flags["target"],
        "assume": outcome.assume,
        "assert": outcome.assert,
        "verdict": outcome.verdict,
        "vacuous": outcome.vacuous,
        "vacuity": vacuity,
        "native": native,
        "repeats": repeats,
        "timings_ms": timings_ms,
        "median_observed_run_ms": median_ms,
        "capture_overhead_ms": packet.capture_overhead_ms,
        "admission": admission,
    });
    fs::write(
        &flags["out-report"],
        serde_json::to_string_pretty(&report).unwrap() + "\n",
    )
    .unwrap();
}

fn run_recheck_packet(flags: &HashMap<String, String>) {
    let pkt_text = fs::read_to_string(&flags["packet"]).expect("read packet JSON");
    let packet: CapturedPacket = serde_json::from_str(&pkt_text).expect("parse CapturedPacket");
    let check_opts = AdmissionCheckOptions {
        expected_pass_id: flags.get("expected-pass-id").cloned(),
        expected_harness_sha256: flags.get("expected-harness-sha256").cloned(),
        drop_probe: flags.get("drop-probe").is_some_and(|v| v == "true"),
        drop_raw_slot0: flags.get("drop-raw-slot0").is_some_and(|v| v == "true"),
        witness_override_i64: flags.get("witness-override-i64").map(|v| v.parse().unwrap()),
        flip_polarity_bit: flags.get("flip-polarity-bit").map(|v| v.parse().unwrap()),
        simulate_inconclusive_solver: flags
            .get("simulate-inconclusive-solver")
            .is_some_and(|v| v == "true"),
        bound_jvm_refutation: load_bound_jvm_receipt(flags),
        out_cnf: flags.get("out-cnf").map(PathBuf::from),
    };
    let admission = evaluate_admission_on_packet(&packet, &check_opts);
    fs::write(
        &flags["out-report"],
        serde_json::to_string_pretty(&admission).unwrap() + "\n",
    )
    .unwrap();
}

pub fn main_cli() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    assert!(
        !args.is_empty(),
        "expected subcommand: baseline | capture-and-check | recheck-packet"
    );
    let mode = args[0].as_str();
    let flags = parse_flags(&args[1..]);
    match mode {
        "baseline" => run_baseline(&flags),
        "capture-and-check" => run_capture_and_check(&flags),
        "recheck-packet" => run_recheck_packet(&flags),
        other => panic!("unknown subcommand: {other}"),
    }
}
