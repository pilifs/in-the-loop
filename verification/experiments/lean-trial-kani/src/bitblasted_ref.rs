//! Unabstracted 11-file bit-blasted `Blaster` (`std::vec::Vec<Lit>`, `std::collections::HashMap`,
//! `Model`, 803 `defs` entries = 2 reserved + 65 input bits + 736 Tseitin gates, emitting 2,515 CNF
//! clauses on width 64) compiled under `#[cfg(not(kani))]` to cross-check our Kani-verifiable
//! word-level slice against the full circuit compiler.

#![allow(dead_code, unused_imports, private_interfaces)]

pub(crate) fn checks_steps() -> bool {
    false
}

pub mod lookups {
    #[derive(Default)]
    pub(super) struct Lookups;
}

pub mod transcript {
    use std::path::{Path, PathBuf};

    pub struct Transcript {
        path: PathBuf,
    }

    impl Transcript {
        pub fn dummy() -> Self {
            Transcript {
                path: PathBuf::new(),
            }
        }
        pub fn path(&self) -> &Path {
            &self.path
        }
        pub fn clause(&mut self, _lits: &[i32]) {}
        pub fn call(
            &mut self,
            _assumptions: &[i32],
            _limit: Option<f32>,
            _work_limit: Option<u64>,
            _answer: Option<bool>,
            _took: std::time::Duration,
        ) {
        }
        pub fn model(&mut self, _solver: &dyn super::sat::Sat) {}
        pub fn finish(self, _last: &str) -> std::io::Result<PathBuf> {
            Ok(self.path)
        }
    }
}

pub mod sat {
    use super::bits::Lit;

    #[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
    pub struct FiniteQueries;

    pub trait Sat {
        fn finite_queries(&self) -> Option<FiniteQueries> {
            None
        }
        fn stop_reason(&self) -> Option<String> {
            None
        }
        fn signature(&self) -> String;
        fn add_clause(&mut self, lits: &[Lit]);
        fn set_limit(&mut self, seconds: Option<f32>);
        fn set_work_limit(&mut self, _conflicts: Option<u64>) -> bool {
            false
        }
        fn work(&self) -> u64 {
            0
        }
        fn solve(&mut self, assumptions: &[Lit]) -> Option<bool>;
        fn value(&self, lit: Lit) -> Option<bool>;
        fn variables(&self) -> i32;
        fn fresh(&self) -> Option<Box<dyn Sat>> {
            None
        }
        fn terms(&mut self) -> Option<&mut dyn Terms> {
            None
        }
    }

    #[derive(Clone, Copy, Debug, PartialEq, Eq)]
    pub enum Gate {
        And(Lit, Lit),
        Xor(Lit, Lit),
        Ite(Lit, Lit, Lit),
    }

    #[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, PartialOrd, Ord)]
    pub enum WordOp {
        Add,
        Sub,
        Mul,
        Div,
        Rem,
        Shl,
        Shr,
        Ushr,
        And,
        Or,
        Xor,
        Ite,
        Ult,
        Slt,
        Eq,
    }

    impl WordOp {
        pub fn commutes(self) -> bool {
            matches!(
                self,
                WordOp::Add | WordOp::Mul | WordOp::And | WordOp::Or | WordOp::Xor | WordOp::Eq
            )
        }
        pub fn compares(self) -> bool {
            matches!(self, WordOp::Ult | WordOp::Slt | WordOp::Eq)
        }
    }

    pub trait Terms {
        fn gate(&mut self, out: Lit, gate: Gate);
        fn word(&mut self, outs: &[Lit], op: WordOp, operands: &[&[Lit]]);
    }
}

pub struct ClauseRecorder {
    pub clause_count: u64,
    pub max_var: i32,
}

impl Default for ClauseRecorder {
    fn default() -> Self {
        Self::new()
    }
}

impl ClauseRecorder {
    pub fn new() -> Self {
        ClauseRecorder {
            clause_count: 0,
            max_var: 0,
        }
    }
}

impl sat::Sat for ClauseRecorder {
    fn signature(&self) -> String {
        "ClauseRecorder (pure-Rust bit-blasted reference)".to_string()
    }
    fn add_clause(&mut self, lits: &[i32]) {
        for &l in lits {
            let v = l.unsigned_abs() as i32;
            if v > self.max_var {
                self.max_var = v;
            }
        }
        self.clause_count += 1;
    }
    fn set_limit(&mut self, _seconds: Option<f32>) {}
    fn solve(&mut self, _assumptions: &[i32]) -> Option<bool> {
        None
    }
    fn value(&self, _lit: i32) -> Option<bool> {
        None
    }
    fn variables(&self) -> i32 {
        self.max_var
    }
}

include!(concat!(env!("OUT_DIR"), "/bitblasted_entry.rs"));

pub use bits::{Bits, Blaster, Lit, Model, FALSE, TRUE};
use bits::{Shape, Unit};

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct BitblastedEval {
    pub defs_len: usize,
    pub clauses: u64,
    pub cycled_count: usize,
    pub positions_count: usize,
    pub fresh_widths: [usize; 3],
    pub condition_count: usize,
    pub sum_constant: i128,
    pub sum_coeffs: [i128; 3],
    pub all_conditions_hold: bool,
    pub reconstructed: i64,
}

pub fn run_bitblasted_at_witness(
    width: usize,
    offset: i64,
    candidate_parts: [i64; 3],
) -> BitblastedEval {
    let mut b = Blaster::new();
    let end = 1i128 << (width - 1);
    let shape = Shape {
        units: vec![Unit {
            size: 2,
            constant: 0,
            words: Vec::new(),
        }],
        size: 3,
        offset,
    };
    let (word, conditions) = b.cycled(width, &shape, (-end, end - 1));
    let parts = b.inspect_parts_of(&word);
    assert_eq!(parts.len(), 3);
    // For fresh inputs: `cycles` is sign-extended (`own(&parts[0]) == places`),
    // while `p` and `r` are zero-extended (`own - 1` own non-zero bits).
    let fresh_widths = [
        Blaster::inspect_own_bits(&parts[0]),
        Blaster::inspect_own_bits(&parts[1]) - 1,
        Blaster::inspect_own_bits(&parts[2]) - 1,
    ];
    let sum_constant = b.inspect_sum_constant(&word);
    let terms = b.inspect_sum_terms(&word);
    assert_eq!(terms.len(), 3);
    let sum_coeffs = [terms[0].1, terms[1].1, terms[2].1];

    let bindings = [
        (parts[0].clone(), candidate_parts[0]),
        (parts[1].clone(), candidate_parts[1]),
        (parts[2].clone(), candidate_parts[2]),
    ];
    let mut model = b.inspect_moved(&Model::default(), &bindings);
    b.preevaluate_all_in_order(&mut model);
    let all_conditions_hold = conditions.iter().all(|&c| b.holds(&mut model, c));
    let reconstructed = b.inspect_model_value(&mut model, &word);

    BitblastedEval {
        defs_len: b.inspect_defs_len(),
        clauses: b.clauses,
        cycled_count: b.inspect_cycled_count(),
        positions_count: b.inspect_positions_count(),
        fresh_widths,
        condition_count: conditions.len(),
        sum_constant,
        sum_coeffs,
        all_conditions_hold,
        reconstructed,
    }
}

pub fn check_bitblasted_has_room_for() -> (bool, bool) {
    let normal = Blaster::new().has_room_for(3);
    let with_tx = Blaster::recorded(Some(transcript::Transcript::dummy())).has_room_for(3);
    (normal, with_tx)
}
