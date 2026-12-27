//! Disposable probe module for Q118 (`verification/experiments/lean-trial-jvm`).
//!
//! Mounted ONLY inside a throwaway scratch copy of `lib/` under `~/.cache/in-the-loop/`
//! as `src/bmc/bits/trial_jvm_probe.rs` (invoked from a disposable `src/bin/trial_jvm_probe.rs`).
//! Production `lib/` in the repository checkout is never modified.

use std::cell::RefCell;
use std::collections::{HashMap, HashSet};
use std::fs;
use std::io::Write as _;
use std::path::PathBuf;
use std::time::Instant;

use serde_json::{json, Value};

use super::bounds::all;
use super::{is_const, own, Bits, Blaster, Def, Lit, Model, Shape, Unit};
use crate::{property, witness, Engine};

#[derive(Clone, Debug)]
pub struct CycledCallTrace {
    pub width: usize,
    pub size: i64,
    pub offset: i64,
    pub unit_sizes: Vec<i64>,
    pub unit_constants: Vec<i64>,
    pub least: i128,
    pub most: i128,
    pub first: i128,
    pub last: i128,
    pub origin: i128,
    pub terms: usize,
    pub first_last_fits: bool,
    pub origin_fits: bool,
    pub terms_fits: bool,
    pub branch: &'static str,
}

thread_local! {
    static CYCLED_TRACE: RefCell<Vec<CycledCallTrace>> = const { RefCell::new(Vec::new()) };
}

pub fn clear_cycled_trace() {
    CYCLED_TRACE.with(|t| t.borrow_mut().clear());
}

pub fn record_cycled_trace(entry: CycledCallTrace) {
    CYCLED_TRACE.with(|t| t.borrow_mut().push(entry));
}

pub fn take_cycled_trace() -> Vec<CycledCallTrace> {
    CYCLED_TRACE.with(|t| std::mem::take(&mut *t.borrow_mut()))
}

fn trace_to_json(entries: &[CycledCallTrace]) -> Vec<Value> {
    entries
        .iter()
        .map(|e| {
            json!({
                "width": e.width,
                "size": e.size,
                "offset": e.offset,
                "unit_sizes": e.unit_sizes,
                "unit_constants": e.unit_constants,
                "least": e.least.to_string(),
                "most": e.most.to_string(),
                "first": e.first.to_string(),
                "last": e.last.to_string(),
                "origin": e.origin.to_string(),
                "terms": e.terms,
                "first_last_fits": e.first_last_fits,
                "origin_fits": e.origin_fits,
                "terms_fits": e.terms_fits,
                "branch": e.branch,
            })
        })
        .collect()
}

fn fresh_input_bit_count(b: &Blaster, bits: &Bits) -> usize {
    bits.iter()
        .filter(|&&l| !is_const(l))
        .map(|l| l.unsigned_abs() as usize)
        .filter(|&v| matches!(b.def(v), Def::Input))
        .collect::<HashSet<_>>()
        .len()
}

fn extract_typed_args(inputs: &[witness::Typed]) -> Vec<String> {
    inputs
        .iter()
        .map(|inp| {
            inp.value
                .as_ref()
                .and_then(|val| {
                    val.as_i64()
                        .map(|n| n.to_string())
                        .or_else(|| val.as_str().map(str::to_string))
                })
                .unwrap_or_else(|| "null".to_string())
        })
        .collect()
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
            map.insert(key.to_string(), "true".to_string());
            i += 1;
        }
    }
    map
}

fn run_direct(flags: &HashMap<String, String>) {
    let started = Instant::now();
    let width: usize = flags.get("width").map_or(64, |v| v.parse().unwrap());
    let size: i64 = flags["size"].parse().unwrap();
    let unit_size: i64 = flags["unit-size"].parse().unwrap();
    let unit_const: i64 = flags.get("unit-const").map_or(0, |v| v.parse().unwrap());
    let offset: i64 = flags["offset"].parse().unwrap();
    let check_uniqueness = flags.get("check-uniqueness").is_some_and(|v| v == "true");
    let candidate_only = flags.get("candidate-only").is_some_and(|v| v == "true");
    let conflict_budget: Option<u64> = flags.get("conflict-budget").map(|v| v.parse().unwrap());
    let exclude_point: Option<i64> = flags.get("exclude-point").map(|v| v.parse().unwrap());
    let transcript_path: Option<PathBuf> = flags.get("transcript-file").map(PathBuf::from);

    let b_plain = Blaster::new();
    let has_room_without_transcript = b_plain.has_room_for(size);
    let has_room_with_transcript = if let Some(ref tp) = transcript_path {
        let tr = crate::bmc::transcript::Transcript::create(
            tp,
            &[String::from("trial_jvm_probe transcript control")],
        )
        .unwrap();
        let mut b_tr = Blaster::recorded(Some(tr));
        let room = b_tr.has_room_for(size);
        let _ = b_tr.finish_transcript("done");
        room
    } else {
        false
    };

    clear_cycled_trace();
    let mut b = Blaster::new();
    let shape = Shape {
        units: vec![Unit {
            size: unit_size,
            constant: unit_const,
            words: Vec::new(),
        }],
        size,
        offset,
    };
    let range = all(width);
    let (word, mut conditions) = b.cycled(width, &shape, range);
    let trace_entries = take_cycled_trace();

    if let Some(ex) = exclude_point {
        let ex_bits = b.constant(ex, width);
        let is_ex = b.eq(&word, &ex_bits);
        conditions.push(-is_ex);
    }

    let parts = b.parts_of(&word);
    assert_eq!(parts.len(), 3, "expected [cycles, position, unit_part]");
    let cycles_bits = &parts[0];
    let p_bits = &parts[1];
    let r_bits = &parts[2];

    // Distinguish `own()` signed places (which count the extra constant zero sign bit on zero-extended
    // unsigned parts `p` and `r`, giving 3 and 2) from the actual fresh input bit counts (62/63, 2, and 1).
    let cycles_signed_places = own(cycles_bits);
    let p_signed_places = own(p_bits);
    let r_signed_places = own(r_bits);
    let cycles_fresh_bits = fresh_input_bit_count(&b, cycles_bits);
    let p_fresh_bits = fresh_input_bit_count(&b, p_bits);
    let r_fresh_bits = fresh_input_bit_count(&b, r_bits);
    let first_cycle_var = cycles_bits[0].unsigned_abs();

    let sum = b.sums.of(&word);
    let sum_constant = sum.constant();
    let sum_terms: Vec<String> = sum.terms().iter().map(|t| t.1.to_string()).collect();
    let sum_fits_statically = b.sums.fits(&sum, width);

    let bounds = b.bounds(&conditions);
    let (eff_first, eff_last) = b.limits_under(&bounds, cycles_bits);
    let (p_low, p_high) = b.limits_under(&bounds, p_bits);
    let (r_low, r_high) = b.limits_under(&bounds, r_bits);

    let zero_ends = (
        range.0.div_euclid(i128::from(unit_size)),
        range.1.div_euclid(i128::from(unit_size)),
    );
    let zero_first = zero_ends.0.div_euclid(i128::from(size));
    let zero_last = zero_ends.1.div_euclid(i128::from(size));
    let fell_back_to_zero = (offset != 0 || unit_const != 0)
        && eff_first == zero_first
        && eff_last == zero_last
        && sum_constant == 0;
    let observed_branch = if !trace_entries.is_empty() {
        if trace_entries.iter().any(|e| e.branch == "fallback_zero_origin") {
            "fallback_zero_origin"
        } else {
            "ordinary_direct"
        }
    } else if fell_back_to_zero {
        "fallback_zero_origin"
    } else {
        "ordinary_direct"
    };
    let eff_offset: i128 = if fell_back_to_zero { 0 } else { i128::from(offset) };
    let eff_unit_const: i128 = if fell_back_to_zero { 0 } else { i128::from(unit_const) };

    if let Some(budget) = conflict_budget {
        b.set_work_limit(Some(budget));
    }
    let any_admitted = b.solve_with(&conditions);

    let candidates_text = fs::read_to_string(&flags["candidates-file"]).unwrap();
    let mut tsv_out = fs::File::create(&flags["out-tsv"]).unwrap();

    let mut total_inputs = 0usize;
    let mut cand_ok_count = 0usize;
    let mut sat_count = 0usize;
    let mut unsat_count = 0usize;
    let mut unknown_count = 0usize;
    let mut unique_count = 0usize;

    for line in candidates_text.lines() {
        let trimmed = line.trim();
        if trimmed.is_empty() || trimmed.starts_with('#') {
            continue;
        }
        total_inputs += 1;
        let cols: Vec<&str> = trimmed.split('\t').collect();
        let x: i64 = cols[0].parse().unwrap();
        let ref_c: i64 = cols[1].parse().unwrap();
        let ref_p: i64 = cols[2].parse().unwrap();
        let ref_r: i64 = cols[3].parse().unwrap();

        let mut model = b.moved(
            &Model::default(),
            &[
                (cycles_bits.clone(), ref_c),
                (p_bits.clone(), ref_p),
                (r_bits.clone(), ref_r),
            ],
        );
        let repr_c = b.model_value(&mut model, cycles_bits);
        let repr_p = b.model_value(&mut model, p_bits);
        let repr_r = b.model_value(&mut model, r_bits);
        let cand_word = b.model_value(&mut model, &word);
        let conds_hold = conditions.iter().all(|&lit| b.holds(&mut model, lit));
        let cand_ok =
            repr_c == ref_c && repr_p == ref_p && repr_r == ref_r && conds_hold && cand_word == x;
        if cand_ok {
            cand_ok_count += 1;
        }

        let (sat_status, sat_c, sat_p, sat_r, sat_word, unique_status) = if candidate_only {
            if cand_ok {
                sat_count += 1;
                ("SAT", ref_c, ref_p, ref_r, cand_word, "NOT_CHECKED")
            } else {
                ("CANDIDATE_ONLY_FAIL", 0, 0, 0, 0, "NOT_CHECKED")
            }
        } else {
            let x_bits = b.constant(x, width);
            let eq_x = b.eq(&word, &x_bits);
            let mut query: Vec<Lit> = conditions.clone();
            query.push(eq_x);
            match b.solve_with(&query) {
                Some(true) => {
                    sat_count += 1;
                    let sc = b.eval(cycles_bits);
                    let sp = b.eval(p_bits);
                    let sr = b.eval(r_bits);
                    let sw = b.eval(&word);
                    let uniq = if check_uniqueness {
                        let sc_bits = b.constant(sc, width);
                        let sp_bits = b.constant(sp, width);
                        let sr_bits = b.constant(sr, width);
                        let dc = -b.eq(cycles_bits, &sc_bits);
                        let dp = -b.eq(p_bits, &sp_bits);
                        let dr = -b.eq(r_bits, &sr_bits);
                        let diff_pr = b.or(dp, dr);
                        let any_diff = b.or(dc, diff_pr);
                        query.push(any_diff);
                        match b.solve_with(&query) {
                            Some(false) => {
                                unique_count += 1;
                                "UNIQUE"
                            }
                            Some(true) => "MULTIPLE",
                            None => "UNKNOWN",
                        }
                    } else {
                        "NOT_CHECKED"
                    };
                    ("SAT", sc, sp, sr, sw, uniq)
                }
                Some(false) => {
                    unsat_count += 1;
                    ("UNSAT", 0, 0, 0, 0, "NOT_APPLICABLE")
                }
                None => {
                    unknown_count += 1;
                    ("UNKNOWN", 0, 0, 0, 0, "UNKNOWN")
                }
            }
        };

        writeln!(
            tsv_out,
            "{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
            x,
            u8::from(cand_ok),
            cand_word,
            sat_status,
            sat_c,
            sat_p,
            sat_r,
            sat_word,
            unique_status,
            eff_offset,
            eff_unit_const,
            eff_first,
            eff_last
        )
        .unwrap();
    }

    let elapsed_ms = started.elapsed().as_secs_f64() * 1000.0;
    let any_admitted_str = match any_admitted {
        Some(true) => "SAT",
        Some(false) => "UNSAT",
        None => "UNKNOWN",
    };
    let meta = json!({
        "solver": b.solver_signature(),
        "has_room_without_transcript": has_room_without_transcript,
        "has_room_with_transcript": has_room_with_transcript,
        "observed_branch": observed_branch,
        "fell_back_to_zero": fell_back_to_zero,
        "cycles_fresh_bits": cycles_fresh_bits,
        "p_fresh_bits": p_fresh_bits,
        "r_fresh_bits": r_fresh_bits,
        "cycles_signed_places": cycles_signed_places,
        "p_signed_places": p_signed_places,
        "r_signed_places": r_signed_places,
        "first_cycle_var": first_cycle_var,
        "conditions_emitted": conditions.len(),
        "sum_constant": sum_constant.to_string(),
        "sum_terms": sum_terms,
        "sum_fits_statically": sum_fits_statically,
        "eff_first": eff_first.to_string(),
        "eff_last": eff_last.to_string(),
        "p_bounds": [p_low.to_string(), p_high.to_string()],
        "r_bounds": [r_low.to_string(), r_high.to_string()],
        "any_input_admitted": any_admitted_str,
        "variables": b.variables(),
        "clauses": b.clauses,
        "solver_calls": b.solves,
        "conflicts": b.work(),
        "total_inputs": total_inputs,
        "cand_ok_count": cand_ok_count,
        "sat_count": sat_count,
        "unsat_count": unsat_count,
        "unknown_count": unknown_count,
        "unique_count": unique_count,
        "elapsed_ms": (elapsed_ms * 1000.0).round() / 1000.0,
        "cycled_trace": trace_to_json(&trace_entries),
    });
    fs::write(
        &flags["out-meta"],
        serde_json::to_string_pretty(&meta).unwrap() + "\n",
    )
    .unwrap();
}

fn run_caller_claim(flags: &HashMap<String, String>) {
    let classes = PathBuf::from(&flags["classes"]);
    let target = &flags["target"];
    let assume = flags.get("assume").cloned();
    let assert_expr = flags.get("assert").cloned();
    let work_dir = PathBuf::from(&flags["work"]);
    let timeout_seconds: u64 = flags.get("timeout").map_or(20, |v| v.parse().unwrap());

    clear_cycled_trace();
    let started = Instant::now();
    let mut opts = property::Options::new(std::slice::from_ref(&classes), target);
    opts.engine = Engine::Native;
    opts.jbmc = "/nonexistent/jbmc".into();
    opts.timeout_seconds = timeout_seconds;
    opts.assume = assume;
    opts.assert = assert_expr;
    opts.work = Some(work_dir);
    if let Some(jh) = flags.get("java-home") {
        opts.java_home = Some(PathBuf::from(jh));
    }

    let outcome = property::run(&opts).unwrap();
    let elapsed_ms = started.elapsed().as_secs_f64() * 1000.0;
    let trace_entries = take_cycled_trace();

    let raw = serde_json::to_value(&outcome).unwrap();
    let native = raw
        .get("search")
        .and_then(|s| s.get("native"))
        .cloned()
        .unwrap_or(Value::Null);
    let witness_args: Vec<String> = outcome
        .counterexample
        .as_ref()
        .map(|ce| extract_typed_args(&ce.inputs))
        .unwrap_or_default();
    let found_witness_args: Vec<String> = outcome
        .counterexample
        .as_ref()
        .and_then(|ce| ce.found_inputs.as_ref())
        .map(|fi| extract_typed_args(fi))
        .unwrap_or_default();

    let out = json!({
        "target": target,
        "assume": outcome.assume,
        "assert": outcome.assert,
        "verdict": outcome.verdict,
        "vacuous": outcome.vacuous,
        "refused": outcome.refused,
        "problem": outcome.problem,
        "native": native,
        "witness_args": witness_args,
        "found_witness_args": found_witness_args,
        "witness_input": outcome.counterexample.as_ref().map(|c| &c.input),
        "witness_found": outcome.counterexample.as_ref().and_then(|c| c.found.as_ref()),
        "witness_outcome": outcome.counterexample.as_ref().map(|c| &c.outcome),
        "shrink_runs": outcome.counterexample.as_ref().map(|c| c.shrink_runs),
        "interpreter_replay": raw.get("replay").cloned().unwrap_or(Value::Null),
        "elapsed_ms": (elapsed_ms * 1000.0).round() / 1000.0,
        "cycled_trace": trace_to_json(&trace_entries),
    });
    fs::write(
        &flags["out-json"],
        serde_json::to_string_pretty(&out).unwrap() + "\n",
    )
    .unwrap();
}

pub fn main_cli() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    assert!(!args.is_empty(), "expected subcommand: direct | caller");
    let mode = args[0].as_str();
    let flags = parse_flags(&args[1..]);
    match mode {
        "direct" => run_direct(&flags),
        "caller" => run_caller_claim(&flags),
        other => panic!("unknown subcommand: {other}"),
    }
}
