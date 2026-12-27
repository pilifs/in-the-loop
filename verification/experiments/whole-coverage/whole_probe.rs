//! Disposable `dev`-profile probe module for Q181 (`verification/experiments/whole-coverage`).
//!
//! Mounted ONLY inside a throwaway scratch copy of `lib/` under
//! `~/.cache/in-the-loop/whole-coverage-q181/` as `src/bmc/bits/whole_probe.rs` (invoked from a
//! disposable `src/bin/whole_probe.rs`), built strictly with `CARGO_PROFILE_DEV_DEBUG=0` and
//! `CARGO_BUILD_JOBS=2` inside a 4 GiB `systemd-run --user --scope` (never `--profile test-fast`
//! and never unscoped). Production `lib/` in the repository checkout is never modified.

use std::cell::RefCell;
use std::collections::{HashMap, HashSet};
use std::fs;
use std::path::PathBuf;
use std::time::Instant;

use serde_json::{json, Value};

use super::bounds::all;
use super::{is_const, own, Bits, Blaster, Def, Lit, Shape, Unit};
use crate::{property, Engine};

#[derive(Clone, Debug)]
pub struct CycledCallTrace {
    pub width: usize,
    pub size: i64,
    pub offset: i64,
    pub unit_sizes: Vec<i64>,
    pub unit_constants: Vec<i64>,
    pub unit_word_counts: Vec<usize>,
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
                "unit_word_counts": e.unit_word_counts,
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

fn parse_csv_i64(raw: &str) -> Vec<i64> {
    raw.split(',')
        .filter(|s| !s.trim().is_empty())
        .map(|s| s.trim().parse::<i64>().unwrap())
        .collect()
}

fn export_dag(flags: &HashMap<String, String>) {
    let started = Instant::now();
    let width: usize = flags.get("width").map_or(64, |v| v.parse().unwrap());
    let size: i64 = flags.get("size").map_or(35, |v| v.parse().unwrap());
    let offset: i64 = flags
        .get("offset")
        .map_or(-106_751_991_168, |v| v.parse().unwrap());
    let unit_sizes: Vec<i64> = flags
        .get("unit-sizes")
        .map_or_else(|| vec![1000, 86400], |s| parse_csv_i64(s));
    let unit_consts: Vec<i64> = flags
        .get("unit-consts")
        .map_or_else(|| vec![0; unit_sizes.len()], |s| parse_csv_i64(s));
    assert_eq!(unit_sizes.len(), unit_consts.len());

    let b_plain = Blaster::new();
    let has_room_without_transcript = b_plain.has_room_for(size);
    let has_room_with_transcript = if let Some(tp) = flags.get("transcript-file") {
        let tr = crate::bmc::transcript::Transcript::create(
            &PathBuf::from(tp),
            &[String::from("whole_probe transcript bypass check")],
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
    let units: Vec<Unit<Bits>> = unit_sizes
        .iter()
        .zip(&unit_consts)
        .map(|(&sz, &cst)| Unit {
            size: sz,
            constant: cst,
            words: Vec::new(),
        })
        .collect();
    let shape = Shape {
        units,
        size,
        offset,
    };
    let range = all(width);
    let (word, conditions) = b.cycled(width, &shape, range);
    let trace_entries = take_cycled_trace();

    let parts = b.parts_of(&word);
    let part_fresh_bits: Vec<usize> = parts.iter().map(|p| fresh_input_bit_count(&b, p)).collect();
    let part_signed_places: Vec<usize> = parts.iter().map(|p| own(p)).collect();

    let sum = b.sums.of(&word);
    let sum_constant = sum.constant();
    let sum_terms: Vec<i128> = sum.terms().iter().map(|t| t.1).collect();
    let sum_fits_statically = b.sums.fits(&sum, width);

    let total_defs = (b.variables() + 1) as usize;
    let mut gates_json: Vec<Value> = Vec::with_capacity(total_defs);
    gates_json.push(json!(["unused"]));
    gates_json.push(json!(["constTrue"]));
    let mut input_ord = 0usize;
    for v in 2..total_defs {
        match b.def(v) {
            Def::Input => {
                input_ord += 1;
                gates_json.push(json!(["input", input_ord]));
            }
            Def::And(x, y) => gates_json.push(json!(["and", x, y])),
            Def::Xor(x, y) => gates_json.push(json!(["xor", x, y])),
            Def::Ite(c, x, y) => gates_json.push(json!(["ite", c, x, y])),
            _ => panic!("unexpected non-gate Def at variable {v}"),
        }
    }

    let word_lits: Vec<Lit> = word.clone();
    let cond_lits: Vec<Lit> = conditions.clone();
    let elapsed_ms = started.elapsed().as_secs_f64() * 1000.0;

    let payload = json!({
        "schema": "whole-cycled-graph/v1",
        "origin": "rust_blaster_cycled_direct",
        "solver": b.solver_signature(),
        "request": {
            "width": width,
            "least": range.0.to_string(),
            "most": range.1.to_string(),
            "size": size,
            "offset": offset,
            "unitSizes": unit_sizes,
            "unitConstants": unit_consts,
        },
        "hasRoomWithoutTranscript": has_room_without_transcript,
        "hasRoomWithTranscript": has_room_with_transcript,
        "partFreshBits": part_fresh_bits,
        "partSignedPlaces": part_signed_places,
        "totalInputBits": input_ord,
        "defsCount": total_defs,
        "sumConstant": sum_constant.to_string(),
        "sumTerms": sum_terms.iter().map(|t| t.to_string()).collect::<Vec<_>>(),
        "sumFitsStatically": sum_fits_statically,
        "gates": gates_json,
        "wordLits": word_lits,
        "condLits": cond_lits,
        "cycledTrace": trace_to_json(&trace_entries),
        "elapsedMs": (elapsed_ms * 1000.0).round() / 1000.0,
    });
    fs::write(
        &flags["out-json"],
        serde_json::to_string_pretty(&payload).unwrap() + "\n",
    )
    .unwrap();
}

fn run_caller(flags: &HashMap<String, String>) {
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

    let out = json!({
        "target": target,
        "assume": outcome.assume,
        "assert": outcome.assert,
        "verdict": outcome.verdict,
        "vacuous": outcome.vacuous,
        "refused": outcome.refused,
        "problem": outcome.problem,
        "native": native,
        "elapsedMs": (elapsed_ms * 1000.0).round() / 1000.0,
        "cycledTrace": trace_to_json(&trace_entries),
    });
    fs::write(
        &flags["out-json"],
        serde_json::to_string_pretty(&out).unwrap() + "\n",
    )
    .unwrap();
}

pub fn main_cli() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    assert!(!args.is_empty(), "expected subcommand: export-dag | caller");
    let mode = args[0].as_str();
    let flags = parse_flags(&args[1..]);
    match mode {
        "export-dag" => export_dag(&flags),
        "caller" => run_caller(&flags),
        other => panic!("unknown subcommand: {other}"),
    }
}
