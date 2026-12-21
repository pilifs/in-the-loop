//! Exact finite-domain queries over reduced word-level decision diagrams, either standalone
//! (`JVMCONTRACT_SOLVER=finite-words`), with bit-blasted CaDiCaL query reconstruction on diagram
//! limits (`JVMCONTRACT_SOLVER=cadical-finite`), or in front of Bitwuzla
//! (`JVMCONTRACT_SOLVER=bitwuzla-finite`).
//!
//! Each diagram node branches on a free Boolean input in a fixed variable order; its leaves are
//! machine words. Applying an operation to nodes splits on the earliest input until the operands
//! are concrete, while interning equal subtrees shares single-input arithmetic and repeated
//! comparisons across paths.
//!
//! In diagram-only mode (`finite-words`), reaching the configured input-bit or node limit stops
//! with an explicit unresolved reason rather than misreporting a timeout or dropping constraints.
//! In reconstructed CaDiCaL mode (`cadical-finite`), every input, `Gate`, `WordOp` and permanent
//! clause is retained; if a diagram limit is reached, the complete query is reconstructed from the
//! original inputs and definitions into bit-blasted clauses under the remaining deadline.

use std::collections::HashMap;
use std::time::{Duration, Instant};

use super::bits::{word_value, Blaster, Bits, Lit};
pub(super) use super::sat::DiagramLimits;
use super::sat::{Cadical, FiniteQueries, Gate, Sat, Terms, WordOp, ENV};

type Id = u32;
const ZERO: Id = 0;
const ONE: Id = 1;
pub(super) const MAX_INPUTS: usize = 18;
pub(super) const MAX_NODES: usize = 750_000;
pub(super) const MAX_CACHE: usize = 500_000;

pub(super) const DEFAULT_LIMITS: DiagramLimits = DiagramLimits {
    max_inputs: MAX_INPUTS,
    max_nodes: MAX_NODES,
    max_cache: MAX_CACHE,
};

pub(super) fn split_limits(base: &str, options: Option<&str>) -> Result<(DiagramLimits, String), crate::Error> {
    let mut limits = DEFAULT_LIMITS;
    let mut seen_inputs = false;
    let mut seen_nodes = false;
    let mut seen_cache = false;
    let mut rest = Vec::new();
    let Some(raw) = options.filter(|s| !s.is_empty()) else {
        return Ok((limits, String::new()));
    };
    for part in raw.split(',') {
        let part = part.trim();
        if part.is_empty() {
            return Err(crate::Error::new(format!("{ENV}: empty option in {base}:{raw}")));
        }
        let Some((key, value)) = part.split_once('=') else {
            rest.push(part);
            continue;
        };
        let key = key.trim();
        let value = value.trim();
        match key {
            "inputs" => {
                if std::mem::replace(&mut seen_inputs, true) {
                    return Err(crate::Error::new(format!("{ENV}: duplicate `inputs` option in {base}:{raw}")));
                }
                let n: usize = value.parse().map_err(|_| {
                    crate::Error::new(format!("{ENV}: `{part}` in {base} must be an integer from 0 to 64"))
                })?;
                if n > 64 {
                    return Err(crate::Error::new(format!("{ENV}: `inputs={n}` in {base} exceeds 64 bits")));
                }
                limits.max_inputs = n;
            }
            "nodes" => {
                if std::mem::replace(&mut seen_nodes, true) {
                    return Err(crate::Error::new(format!("{ENV}: duplicate `nodes` option in {base}:{raw}")));
                }
                let n: usize = value.parse().map_err(|_| {
                    crate::Error::new(format!("{ENV}: `{part}` in {base} must be an integer >= 2"))
                })?;
                if !(2..=50_000_000).contains(&n) {
                    return Err(crate::Error::new(format!(
                        "{ENV}: `nodes={n}` in {base} must be between 2 and 50000000"
                    )));
                }
                limits.max_nodes = n;
            }
            "cache" => {
                if std::mem::replace(&mut seen_cache, true) {
                    return Err(crate::Error::new(format!("{ENV}: duplicate `cache` option in {base}:{raw}")));
                }
                let n: usize = value.parse().map_err(|_| {
                    crate::Error::new(format!("{ENV}: `{part}` in {base} must be an integer >= 1"))
                })?;
                if !(1..=50_000_000).contains(&n) {
                    return Err(crate::Error::new(format!(
                        "{ENV}: `cache={n}` in {base} must be between 1 and 50000000"
                    )));
                }
                limits.max_cache = n;
            }
            _ => rest.push(part),
        }
    }
    Ok((limits, rest.join(",")))
}

pub(super) fn parse_limits(base: &str, options: Option<&str>) -> Result<DiagramLimits, crate::Error> {
    let (limits, rest) = split_limits(base, options)?;
    if !rest.is_empty() {
        return Err(crate::Error::new(format!(
            "{ENV}: unknown option `{rest}` for {base} (supported options: inputs=N, nodes=M, cache=K)"
        )));
    }
    Ok(limits)
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum LimitKind {
    Inputs,
    Nodes,
}

impl LimitKind {
    fn name(self) -> &'static str {
        match self {
            Self::Inputs => "inputs",
            Self::Nodes => "nodes",
        }
    }

    fn describe(self, limits: DiagramLimits) -> String {
        match self {
            Self::Inputs => format!("{}-input-bit", limits.max_inputs),
            Self::Nodes => format!("{}-node", limits.max_nodes),
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum StopWhy {
    Limit(LimitKind),
    Timeout,
}

#[derive(Clone, Copy, Hash, PartialEq, Eq)]
enum Node {
    Value(u64),
    Branch(Lit, Id, Id),
}

#[derive(Clone, Copy, Hash, PartialEq, Eq)]
enum Op {
    Word(WordOp, u8),
    Bit(u8),
    Insert(u8),
}

impl Op {
    fn value(self, x: [u64; 3]) -> u64 {
        match self {
            Self::Bit(k) => (x[0] >> k) & 1,
            Self::Insert(k) => x[0] | (x[1] << k),
            Self::Word(op, width) => {
                let result = word_value(op, width.into(), &x.map(|v| v as i64)) as u64;
                result & (u64::MAX >> (64 - width))
            }
        }
    }
}

#[derive(Clone, Copy)]
struct Bit {
    word: Id,
    index: u8,
}

struct Diagrams {
    limits: DiagramLimits,
    nodes: Vec<Node>,
    unique: HashMap<Node, Id>,
    cache: HashMap<(Op, [Id; 3]), Id>,
    // A literal can refer to one bit of a word without materializing the other bit diagrams.
    bits: HashMap<Lit, Bit>,
    words: HashMap<Vec<Lit>, Id>,
    inputs: usize,
    asserted: Id,
    model: HashMap<Lit, bool>,
    deadline: Option<Instant>,
    steps: u64,
}

impl Diagrams {
    fn new(limits: DiagramLimits) -> Self {
        let mut s = Self {
            limits,
            nodes: Vec::new(),
            unique: HashMap::new(),
            cache: HashMap::new(),
            bits: HashMap::new(),
            words: HashMap::new(),
            inputs: 0,
            asserted: ONE,
            model: HashMap::new(),
            deadline: None,
            steps: 0,
        };
        s.intern(Node::Value(0)).expect("at least two diagram nodes");
        s.intern(Node::Value(1)).expect("at least two diagram nodes");
        s
    }

    fn intern(&mut self, node: Node) -> Result<Id, StopWhy> {
        if let Node::Branch(_, low, high) = node {
            if low == high {
                return Ok(low);
            }
        }
        if let Some(&id) = self.unique.get(&node) {
            return Ok(id);
        }
        if self.nodes.len() >= self.limits.max_nodes {
            return Err(StopWhy::Limit(LimitKind::Nodes));
        }
        let id = self.nodes.len() as Id;
        self.nodes.push(node);
        self.unique.insert(node, id);
        Ok(id)
    }

    fn apply(&mut self, op: Op, args: [Id; 3]) -> Result<Id, StopWhy> {
        match (op, args) {
            (Op::Word(WordOp::And, 1), [ZERO, _, _] | [_, ZERO, _]) => return Ok(ZERO),
            (Op::Word(WordOp::And, 1), [ONE, a, _] | [a, ONE, _]) => return Ok(a),
            (Op::Word(WordOp::Or, 1), [ONE, _, _] | [_, ONE, _]) => return Ok(ONE),
            (Op::Word(WordOp::Or, 1), [ZERO, a, _] | [a, ZERO, _]) => return Ok(a),
            (Op::Word(WordOp::Ite, _), [ZERO, _, b]) => return Ok(b),
            (Op::Word(WordOp::Ite, _), [ONE, a, _]) => return Ok(a),
            (Op::Word(WordOp::Ite, _), [_, a, b]) if a == b => return Ok(a),
            (Op::Insert(_), [a, ZERO, _]) => return Ok(a),
            _ => {}
        }
        if let Some(&id) = self.cache.get(&(op, args)) {
            return Ok(id);
        }
        self.steps = self.steps.wrapping_add(1);
        if self.steps & 0xfff == 0 && self.deadline.is_some_and(|d| Instant::now() >= d) {
            return Err(StopWhy::Timeout);
        }
        let nodes = args.map(|a| self.nodes[a as usize]);
        let var = nodes.iter().filter_map(|n| match n { Node::Branch(v, ..) => Some(*v), _ => None }).min();
        let id = if let Some(var) = var {
            let branch = |high| {
                std::array::from_fn(|i| match nodes[i] {
                    Node::Branch(v, l, h) if v == var => if high { h } else { l },
                    _ => args[i],
                })
            };
            let low = self.apply(op, branch(false))?;
            let high = self.apply(op, branch(true))?;
            self.intern(Node::Branch(var, low, high))?
        } else {
            let x = nodes.map(|n| match n {
                Node::Value(x) => x,
                _ => unreachable!(),
            });
            self.intern(Node::Value(op.value(x)))?
        };
        if self.cache.len() >= self.limits.max_cache {
            self.cache.clear();
        }
        self.cache.insert((op, args), id);
        Ok(id)
    }

    fn literal(&mut self, lit: Lit) -> Result<Id, StopWhy> {
        let v = lit.abs();
        let bit = if let Some(&bit) = self.bits.get(&v) {
            bit
        } else {
            if self.inputs >= self.limits.max_inputs {
                return Err(StopWhy::Limit(LimitKind::Inputs));
            }
            self.inputs += 1;
            let bit = Bit { word: self.intern(Node::Branch(v, ZERO, ONE))?, index: 0 };
            self.bits.insert(v, bit);
            bit
        };
        let value = self.apply(Op::Bit(bit.index), [bit.word, ZERO, ZERO])?;
        if lit > 0 {
            Ok(value)
        } else {
            self.apply(Op::Word(WordOp::Xor, 1), [value, ONE, ZERO])
        }
    }

    fn operand(&mut self, bits: &[Lit]) -> Result<Id, StopWhy> {
        if let Some(&id) = self.words.get(bits) {
            return Ok(id);
        }
        let mut value = ZERO;
        for (k, &lit) in bits.iter().enumerate() {
            let bit = self.literal(lit)?;
            value = self.apply(Op::Insert(k as u8), [value, bit, ZERO])?;
        }
        self.words.insert(bits.to_vec(), value);
        Ok(value)
    }

    fn word(&mut self, outs: &[Lit], op: WordOp, operands: &[&[Lit]]) -> Result<(), StopWhy> {
        let mut args = [ZERO; 3];
        for (i, operand) in operands.iter().enumerate() {
            args[i] = self.operand(operand)?;
        }
        let width = operands.last().expect("word operand").len() as u8;
        let word = self.apply(Op::Word(op, width), args)?;
        self.words.insert(outs.to_vec(), word);
        for (k, &out) in outs.iter().enumerate() {
            self.bits.insert(out, Bit { word, index: k as u8 });
        }
        Ok(())
    }

    fn gate(&mut self, out: Lit, gate: Gate) -> Result<(), StopWhy> {
        let (op, a, b, c) = match gate {
            Gate::And(a, b) => (WordOp::And, a, b, None),
            Gate::Xor(a, b) => (WordOp::Xor, a, b, None),
            Gate::Ite(c, a, b) => (WordOp::Ite, c, a, Some(b)),
        };
        let args = [
            self.literal(a)?,
            self.literal(b)?,
            if let Some(c) = c { self.literal(c)? } else { ZERO },
        ];
        let word = self.apply(Op::Word(op, 1), args)?;
        self.bits.insert(out, Bit { word, index: 0 });
        Ok(())
    }

    fn clause(&mut self, lits: &[Lit]) -> Result<(), StopWhy> {
        // A first use as a permanent unit fixes that variable for all future queries.
        if let &[lit] = lits {
            if let std::collections::hash_map::Entry::Vacant(e) = self.bits.entry(lit.abs()) {
                e.insert(Bit { word: if lit > 0 { ONE } else { ZERO }, index: 0 });
                return Ok(());
            }
        }
        let mut clause = ZERO;
        for &lit in lits {
            let term = self.literal(lit)?;
            clause = self.apply(Op::Word(WordOp::Or, 1), [clause, term, ZERO])?;
        }
        self.asserted = self.apply(Op::Word(WordOp::And, 1), [self.asserted, clause, ZERO])?;
        Ok(())
    }

    fn solve_until(&mut self, assumptions: &[Lit], deadline: Option<Instant>) -> Result<bool, StopWhy> {
        self.deadline = deadline;
        self.steps = 0;
        let res = self.solve_inner(assumptions);
        self.deadline = None;
        res
    }

    fn solve_inner(&mut self, assumptions: &[Lit]) -> Result<bool, StopWhy> {
        self.model.clear();
        let mut root = self.asserted;
        for &lit in assumptions {
            let term = self.literal(lit)?;
            root = self.apply(Op::Word(WordOp::And, 1), [root, term, ZERO])?;
            if root == ZERO {
                return Ok(false);
            }
        }
        while let Node::Branch(var, low, high) = self.nodes[root as usize] {
            let choose_high = low == ZERO;
            self.model.insert(var, choose_high);
            root = if choose_high { high } else { low };
        }
        Ok(root == ONE)
    }

    fn value(&self, lit: Lit) -> bool {
        let Some(bit) = self.bits.get(&lit.abs()) else { return lit < 0 };
        let mut node = self.nodes[bit.word as usize];
        loop {
            match node {
                Node::Value(v) => return ((v >> bit.index) & 1 != 0) == (lit > 0),
                Node::Branch(var, low, high) => {
                    node = self.nodes[if self.model.get(&var) == Some(&true) { high } else { low } as usize];
                }
            }
        }
    }
}

enum TermDef {
    Gate(Lit, Gate),
    Word { outs: Vec<Lit>, op: WordOp, operands: Vec<Bits> },
}

struct BuiltCadical {
    inner: Blaster,
    outer_to_inner: Vec<Lit>,
    clause_lits: Vec<Lit>,
}

impl BuiltCadical {
    fn new() -> Self {
        let mut inner = Blaster::new();
        inner.defer();
        Self { inner, outer_to_inner: vec![0, 0], clause_lits: Vec::new() }
    }

    fn map_lit(&mut self, lit: Lit) -> Lit {
        let v = lit.unsigned_abs() as usize;
        if v >= self.outer_to_inner.len() {
            self.outer_to_inner.resize(v + 1, 0);
        }
        if self.outer_to_inner[v] == 0 {
            self.outer_to_inner[v] = self.inner.var();
        }
        let mapped = self.outer_to_inner[v];
        if lit > 0 { mapped } else { -mapped }
    }

    fn bind_out(&mut self, out: Lit, built: Lit) {
        debug_assert!(out > 0);
        let v = out as usize;
        if v >= self.outer_to_inner.len() {
            self.outer_to_inner.resize(v + 1, 0);
        }
        let prev = self.outer_to_inner[v];
        if prev == 0 {
            self.outer_to_inner[v] = built;
        } else if prev != built {
            self.inner.clause(&[-prev, built]);
            self.inner.clause(&[prev, -built]);
            for x in [prev.abs(), built.abs()] {
                if x > 1 {
                    self.clause_lits.push(x);
                }
            }
        }
    }

    fn apply_def(&mut self, def: &TermDef) {
        match def {
            TermDef::Gate(out, gate) => {
                let g = match *gate {
                    Gate::And(a, b) => {
                        let (ma, mb) = (self.map_lit(a), self.map_lit(b));
                        self.inner.and(ma, mb)
                    }
                    Gate::Xor(a, b) => {
                        let (ma, mb) = (self.map_lit(a), self.map_lit(b));
                        self.inner.xor(ma, mb)
                    }
                    Gate::Ite(c, a, b) => {
                        let (mc, ma, mb) = (self.map_lit(c), self.map_lit(a), self.map_lit(b));
                        self.inner.ite(mc, ma, mb)
                    }
                };
                self.bind_out(*out, g);
            }
            TermDef::Word { outs, op, operands } => {
                let mapped_ops: Vec<Bits> = operands
                    .iter()
                    .map(|bits| bits.iter().map(|&l| self.map_lit(l)).collect())
                    .collect();
                let built_bits = self.inner.word_circuit(*op, &mapped_ops);
                for (&out, &b) in outs.iter().zip(&built_bits) {
                    self.bind_out(out, b);
                }
            }
        }
    }

    fn apply_clause(&mut self, lits: &[Lit]) {
        let mapped: Vec<Lit> = lits.iter().map(|&l| self.map_lit(l)).collect();
        self.clause_lits.extend(mapped.iter().map(|l| l.abs()).filter(|&v| v > 1));
        self.inner.clause(&mapped);
    }
}

struct ReconstructedCadical {
    cadical_signature: String,
    cadical_record: crate::statement::Sat,
    max_var: i32,
    defined: Vec<bool>,
    defs: Vec<TermDef>,
    clauses: Vec<Vec<Lit>>,
    built: Option<BuiltCadical>,
    values: Vec<bool>,
}

impl ReconstructedCadical {
    fn new() -> Self {
        let probe = Cadical::new();
        Self {
            cadical_signature: probe.signature(),
            cadical_record: probe.record(),
            max_var: 0,
            defined: vec![false, false],
            defs: Vec::new(),
            clauses: Vec::new(),
            built: None,
            values: Vec::new(),
        }
    }

    fn note_lit(&mut self, lit: Lit) {
        self.max_var = self.max_var.max(lit.abs());
    }

    fn note_lits(&mut self, lits: &[Lit]) {
        for &l in lits {
            self.note_lit(l);
        }
    }

    fn mark_defined(&mut self, out: Lit) {
        self.note_lit(out);
        let v = out.unsigned_abs() as usize;
        if v >= self.defined.len() {
            self.defined.resize(v + 1, false);
        }
        self.defined[v] = true;
    }

    fn is_defined(&self, v: usize) -> bool {
        self.defined.get(v).copied().unwrap_or(false)
    }

    fn gate(&mut self, out: Lit, gate: Gate) {
        match gate {
            Gate::And(a, b) | Gate::Xor(a, b) => self.note_lits(&[a, b]),
            Gate::Ite(c, a, b) => self.note_lits(&[c, a, b]),
        }
        self.mark_defined(out);
        let def = TermDef::Gate(out, gate);
        if let Some(built) = &mut self.built {
            built.apply_def(&def);
        }
        self.defs.push(def);
    }

    fn word(&mut self, outs: &[Lit], op: WordOp, operands: &[&[Lit]]) {
        for operand in operands {
            self.note_lits(operand);
        }
        for &out in outs {
            self.mark_defined(out);
        }
        let def = TermDef::Word {
            outs: outs.to_vec(),
            op,
            operands: operands.iter().map(|b| b.to_vec()).collect(),
        };
        if let Some(built) = &mut self.built {
            built.apply_def(&def);
        }
        self.defs.push(def);
    }

    fn add_clause(&mut self, lits: &[Lit]) {
        self.note_lits(lits);
        if let Some(built) = &mut self.built {
            built.apply_clause(lits);
        }
        self.clauses.push(lits.to_vec());
    }

    fn ensure_built(&mut self, deadline: Option<Instant>) -> bool {
        if self.built.is_some() {
            return true;
        }
        let mut built = BuiltCadical::new();
        // Blaster starts with [1] so its constant can fold through the rebuilt circuits.
        // A direct Sat caller may instead use variable 1 as an input or a term output.
        if !self.is_defined(1) && self.clauses.first().is_some_and(|c| c == &[1]) {
            built.outer_to_inner[1] = 1;
        }
        for (idx, def) in self.defs.iter().enumerate() {
            if idx & 0x3f == 0 && deadline.is_some_and(|d| Instant::now() >= d) {
                return false;
            }
            built.apply_def(def);
        }
        for (idx, clause) in self.clauses.iter().enumerate() {
            if idx & 0x7f == 0 && deadline.is_some_and(|d| Instant::now() >= d) {
                return false;
            }
            built.apply_clause(clause);
        }
        self.built = Some(built);
        true
    }

    fn solve(&mut self, assumptions: &[Lit], deadline: Option<Instant>) -> Option<bool> {
        self.note_lits(assumptions);
        if !self.ensure_built(deadline) {
            return None;
        }
        let answer = {
            let built = self.built.as_mut().expect("built");
            let mapped_assumptions: Vec<Lit> = assumptions.iter().map(|&l| built.map_lit(l)).collect();
            loop {
                if let Some(d) = deadline {
                    let now = Instant::now();
                    if now >= d {
                        break None;
                    }
                    built.inner.set_timeout((d - now).as_secs_f32());
                } else {
                    built.inner.set_timeout_opt(None);
                }
                let Some(sat) = built.inner.solve_with(&mapped_assumptions) else {
                    break None;
                };
                if !sat {
                    break Some(false);
                }
                let mut roots = built.clause_lits.clone();
                roots.extend(mapped_assumptions.iter().map(|l| l.abs()).filter(|&v| v > 1));
                let among = built.inner.operations_under(&roots);
                if let Some((i, j, swapped)) = built.inner.inconsistent_pair(&among) {
                    built.inner.add_congruence(i, j, swapped);
                    continue;
                }
                if let Some(i) = built.inner.wrong_word_operation(&among) {
                    built.inner.refine_operation(i);
                    continue;
                }
                break Some(true);
            }
        }?;
        if answer {
            self.evaluate_model(assumptions);
        }
        Some(answer)
    }

    fn evaluate_model(&mut self, assumptions: &[Lit]) {
        let len = (self.max_var.max(1) as usize) + 1;
        self.values.clear();
        self.values.resize(len, false);
        if let Some(built) = &self.built {
            for v in 1..len {
                if !self.is_defined(v) {
                    if let Some(&m) = built.outer_to_inner.get(v).filter(|&&m| m != 0) {
                        self.values[v] = built.inner.value(m);
                    }
                }
            }
        }
        let eval_lit = |vals: &[bool], l: Lit| -> bool {
            let b = vals.get(l.unsigned_abs() as usize).copied().unwrap_or(false);
            if l > 0 { b } else { !b }
        };
        let eval_word = |vals: &[bool], bits: &[Lit]| -> i64 {
            let mut v = 0u64;
            for (i, &l) in bits.iter().enumerate() {
                if eval_lit(vals, l) {
                    v |= 1u64 << i;
                }
            }
            let width = bits.len();
            if width < 64 && (v >> (width - 1)) & 1 == 1 {
                v |= u64::MAX << width;
            }
            v as i64
        };
        for def in &self.defs {
            match def {
                TermDef::Gate(out, gate) => {
                    let b = match *gate {
                        Gate::And(a, b) => eval_lit(&self.values, a) && eval_lit(&self.values, b),
                        Gate::Xor(a, b) => eval_lit(&self.values, a) ^ eval_lit(&self.values, b),
                        Gate::Ite(c, a, b) => {
                            if eval_lit(&self.values, c) {
                                eval_lit(&self.values, a)
                            } else {
                                eval_lit(&self.values, b)
                            }
                        }
                    };
                    self.values[*out as usize] = b;
                }
                TermDef::Word { outs, op, operands } => {
                    let width = operands.last().expect("word operand").len();
                    let args: Vec<i64> = operands.iter().map(|b| eval_word(&self.values, b)).collect();
                    let res = word_value(*op, width, &args) as u64;
                    for (k, &out) in outs.iter().enumerate() {
                        self.values[out as usize] = (res >> k) & 1 != 0;
                    }
                }
            }
        }
        debug_assert!(
            self.clauses.iter().all(|c| c.iter().any(|&l| eval_lit(&self.values, l))),
            "reconstructed CaDiCaL model must satisfy every permanent clause"
        );
        debug_assert!(
            assumptions.iter().all(|&l| eval_lit(&self.values, l)),
            "reconstructed CaDiCaL model must satisfy every assumption"
        );
    }

    fn value(&self, lit: Lit) -> Option<bool> {
        let b = self.values.get(lit.unsigned_abs() as usize).copied().unwrap_or(false);
        Some(if lit > 0 { b } else { !b })
    }
}

enum Backing {
    None { max_var: i32 },
    Reconstructed(ReconstructedCadical),
    Bitwuzla(Box<dyn Sat>),
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum ModelSource {
    Diagrams,
    Reconstructed,
    Bitwuzla,
}

pub(super) struct Solver {
    limits: DiagramLimits,
    diagrams: Option<Diagrams>,
    backing: Backing,
    last_model: Option<ModelSource>,
    limit: Option<Duration>,
    max_assumption: Lit,
    diagram_queries: u64,
    backing_queries: u64,
    limit_reached: Option<LimitKind>,
    stop_reason: Option<String>,
}

impl Solver {
    pub(super) fn diagram_only(limits: DiagramLimits) -> Self {
        Self {
            limits,
            diagrams: Some(Diagrams::new(limits)),
            backing: Backing::None { max_var: 0 },
            last_model: None,
            limit: None,
            max_assumption: 0,
            diagram_queries: 0,
            backing_queries: 0,
            limit_reached: None,
            stop_reason: None,
        }
    }

    pub(super) fn with_cadical(limits: DiagramLimits) -> Self {
        Self {
            limits,
            diagrams: Some(Diagrams::new(limits)),
            backing: Backing::Reconstructed(ReconstructedCadical::new()),
            last_model: None,
            limit: None,
            max_assumption: 0,
            diagram_queries: 0,
            backing_queries: 0,
            limit_reached: None,
            stop_reason: None,
        }
    }

    pub(super) fn with_bitwuzla(backing: Box<dyn Sat>, limits: DiagramLimits) -> Self {
        Self {
            limits,
            diagrams: Some(Diagrams::new(limits)),
            backing: Backing::Bitwuzla(backing),
            last_model: None,
            limit: None,
            max_assumption: 0,
            diagram_queries: 0,
            backing_queries: 0,
            limit_reached: None,
            stop_reason: None,
        }
    }

    #[cfg(test)]
    pub(super) fn new(backing: Box<dyn Sat>) -> Self {
        Self::with_bitwuzla(backing, DEFAULT_LIMITS)
    }

    fn update(&mut self, f: impl FnOnce(&mut Diagrams) -> Result<(), StopWhy>) {
        if let Some(d) = self.diagrams.as_mut() {
            if let Err(why) = f(d) {
                if let StopWhy::Limit(kind) = why {
                    self.limit_reached = Some(kind);
                }
                self.diagrams = None;
                if self.last_model == Some(ModelSource::Diagrams) {
                    self.last_model = None;
                }
            }
        }
    }

    fn limits_summary(&self) -> String {
        format!(
            "inputs<={}, nodes<={}, cache<={}",
            self.limits.max_inputs, self.limits.max_nodes, self.limits.max_cache
        )
    }
}

impl Terms for Solver {
    fn gate(&mut self, out: Lit, gate: Gate) {
        match &mut self.backing {
            Backing::None { max_var } => {
                *max_var = (*max_var).max(out.abs());
                match gate {
                    Gate::And(a, b) | Gate::Xor(a, b) => *max_var = (*max_var).max(a.abs()).max(b.abs()),
                    Gate::Ite(c, a, b) => *max_var = (*max_var).max(c.abs()).max(a.abs()).max(b.abs()),
                }
            }
            Backing::Reconstructed(recon) => recon.gate(out, gate),
            Backing::Bitwuzla(b) => b.terms().expect("term solver").gate(out, gate),
        }
        self.update(|d| d.gate(out, gate));
    }

    fn word(&mut self, outs: &[Lit], op: WordOp, operands: &[&[Lit]]) {
        match &mut self.backing {
            Backing::None { max_var } => {
                for &out in outs {
                    *max_var = (*max_var).max(out.abs());
                }
                for operand in operands {
                    for &l in *operand {
                        *max_var = (*max_var).max(l.abs());
                    }
                }
            }
            Backing::Reconstructed(recon) => recon.word(outs, op, operands),
            Backing::Bitwuzla(b) => b.terms().expect("term solver").word(outs, op, operands),
        }
        self.update(|d| d.word(outs, op, operands));
    }
}

impl Sat for Solver {
    fn signature(&self) -> String {
        match &self.backing {
            Backing::None { .. } => {
                format!("finite-words (exact reduced word diagrams, {}; no fallback solver)", self.limits_summary())
            }
            Backing::Reconstructed(recon) => format!(
                "cadical-finite (exact reduced word diagrams, {}; reconstructed {} fallback)",
                self.limits_summary(),
                recon.cadical_signature
            ),
            Backing::Bitwuzla(b) => {
                if self.limits == DEFAULT_LIMITS {
                    format!("{} with finite word diagrams", b.signature())
                } else {
                    format!("{} with finite word diagrams ({})", b.signature(), self.limits_summary())
                }
            }
        }
    }

    fn record(&self) -> crate::statement::Sat {
        match &self.backing {
            Backing::None { .. } => crate::statement::Sat {
                solver: "finite-words".into(),
                version: Some(env!("CARGO_PKG_VERSION").into()),
                source: "built into jvmcontract (lib/src/bmc/finite_words.rs)".into(),
                configuration: vec![
                    "strategy: finite-words (diagram-only, no external or backing solver)".into(),
                    format!(
                        "exact reduced word diagrams up to {} input bits, {} nodes and {} cached operations",
                        self.limits.max_inputs, self.limits.max_nodes, self.limits.max_cache
                    ),
                    "stops unresolved with an explicit limit refusal when the input-bit or node limit is reached".into(),
                ],
            },
            Backing::Reconstructed(recon) => crate::statement::Sat {
                solver: "cadical-finite".into(),
                version: recon.cadical_record.version.clone(),
                source: format!(
                    "built-in finite word diagrams (lib/src/bmc/finite_words.rs) with reconstructed query fallback on CaDiCaL ({})",
                    recon.cadical_record.source
                ),
                configuration: vec![
                    "strategy: cadical-finite (bounded word diagrams, then full query reconstruction into bit-blasted CaDiCaL)".into(),
                    format!(
                        "exact reduced word diagrams up to {} input bits, {} nodes and {} cached operations",
                        self.limits.max_inputs, self.limits.max_nodes, self.limits.max_cache
                    ),
                    "on diagram limit, reconstructs the complete formula from original inputs, gate and word definitions, permanent assertions and assumptions under the remaining per-call deadline".into(),
                ],
            },
            Backing::Bitwuzla(b) => {
                let mut record = b.record();
                let mut line = format!(
                    "exact reduced word diagrams up to {} input bits and {} nodes",
                    self.limits.max_inputs, self.limits.max_nodes
                );
                if self.limits.max_cache != MAX_CACHE {
                    line.push_str(&format!(" ({} cached operations)", self.limits.max_cache));
                }
                line.push_str(", then the full Bitwuzla formula");
                record.configuration.push(line);
                record
            }
        }
    }

    fn terms(&mut self) -> Option<&mut dyn Terms> {
        Some(self)
    }

    fn add_clause(&mut self, lits: &[Lit]) {
        match &mut self.backing {
            Backing::None { max_var } => {
                for &l in lits {
                    *max_var = (*max_var).max(l.abs());
                }
            }
            Backing::Reconstructed(recon) => recon.add_clause(lits),
            Backing::Bitwuzla(b) => b.add_clause(lits),
        }
        self.update(|d| d.clause(lits));
        self.last_model = None;
    }

    fn set_limit(&mut self, seconds: Option<f32>) {
        self.limit = seconds.map(|s| Duration::from_secs_f32(s.max(0.0)));
        if let Backing::Bitwuzla(b) = &mut self.backing {
            b.set_limit(seconds);
        }
    }

    fn solve(&mut self, assumptions: &[Lit]) -> Option<bool> {
        let started = Instant::now();
        self.last_model = None;
        self.stop_reason = None;
        for &lit in assumptions {
            self.max_assumption = self.max_assumption.max(lit.abs());
        }
        let deadline = self.limit.map(|limit| started + limit);
        if let Some(d) = self.diagrams.as_mut() {
            match d.solve_until(assumptions, deadline) {
                Ok(answer) => {
                    self.diagram_queries += 1;
                    if self.limit.is_some_and(|limit| started.elapsed() >= limit) {
                        return None;
                    }
                    if answer {
                        self.last_model = Some(ModelSource::Diagrams);
                    }
                    return Some(answer);
                }
                Err(StopWhy::Timeout) => return None,
                Err(StopWhy::Limit(kind)) => {
                    self.limit_reached = Some(kind);
                    self.diagrams = None;
                }
            }
        }
        match &mut self.backing {
            Backing::None { .. } => {
                let kind = self.limit_reached.unwrap_or(LimitKind::Inputs);
                self.stop_reason = Some(format!(
                    "finite word diagrams reached the {} limit without a fallback solver",
                    kind.describe(self.limits)
                ));
                None
            }
            Backing::Reconstructed(recon) => {
                self.backing_queries += 1;
                if self.limit.is_some_and(|limit| started.elapsed() >= limit) {
                    return None;
                }
                let ans = recon.solve(assumptions, deadline);
                if ans == Some(true) {
                    self.last_model = Some(ModelSource::Reconstructed);
                }
                ans
            }
            Backing::Bitwuzla(b) => {
                self.backing_queries += 1;
                b.set_limit(self.limit.map(|limit| limit.saturating_sub(started.elapsed()).as_secs_f32()));
                let ans = b.solve(assumptions);
                if ans == Some(true) {
                    self.last_model = Some(ModelSource::Bitwuzla);
                }
                ans
            }
        }
    }

    fn stop_reason(&self) -> Option<String> {
        self.stop_reason.clone()
    }

    fn value(&self, lit: Lit) -> Option<bool> {
        match self.last_model? {
            ModelSource::Diagrams => Some(self.diagrams.as_ref()?.value(lit)),
            ModelSource::Reconstructed => match &self.backing {
                Backing::Reconstructed(recon) => recon.value(lit),
                _ => None,
            },
            ModelSource::Bitwuzla => match &self.backing {
                Backing::Bitwuzla(b) => b.value(lit),
                _ => None,
            },
        }
    }

    fn variables(&self) -> i32 {
        match &self.backing {
            Backing::None { max_var } => *max_var,
            Backing::Reconstructed(recon) => recon.max_var,
            Backing::Bitwuzla(b) => b.variables(),
        }.max(self.max_assumption)
    }

    fn finite_queries(&self) -> Option<FiniteQueries> {
        let (strategy, fallback, bitwuzla) = match &self.backing {
            Backing::None { .. } => ("finite-words", None, None),
            Backing::Reconstructed(_) => ("cadical-finite", Some("cadical"), None),
            Backing::Bitwuzla(_) => ("bitwuzla-finite", Some("bitwuzla"), Some(self.backing_queries)),
        };
        Some(FiniteQueries {
            strategy,
            limits: self.limits,
            diagrams: self.diagram_queries,
            backing: self.backing_queries,
            bitwuzla,
            fallback,
            fallback_used: self.backing_queries > 0,
            limit_reached: self.limit_reached.map(LimitKind::name),
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn signed3(x: u64) -> i64 {
        ((x << 61) as i64) >> 61
    }

    fn check_three_bit_operations_on(mut solver: Box<dyn Sat>) {
        use WordOp::*;
        let operations = [Add, Sub, Mul, Div, Rem, Shl, Shr, Ushr, And, Or, Xor, Ult, Slt, Eq, Ite];
        let a = [2, 3, 4];
        let b = [5, 6, 7];
        let condition = [-2];
        solver.add_clause(&[1]);
        let mut next = 8;
        for op in operations {
            let inputs: Vec<&[Lit]> = if op == Ite { vec![&condition, &a, &b] } else { vec![&a, &b] };
            let count = if op.compares() { 1 } else { 3 };
            let outs: Vec<_> = (next..next + count).collect();
            next += count;
            solver.terms().unwrap().word(&outs, op, &inputs);
            for x in 0u64..8 {
                for y in 0u64..8 {
                    let expected = match op {
                        Add => x + y,
                        Sub => x.wrapping_sub(y),
                        Mul => x * y,
                        Div if y == 0 => if signed3(x) < 0 { 1 } else { 7 },
                        Rem if y == 0 => x,
                        Div => (signed3(x) / signed3(y)) as u64,
                        Rem => (signed3(x) % signed3(y)) as u64,
                        Shl => x << y,
                        Shr => (signed3(x) >> y) as u64,
                        Ushr => x >> y,
                        And => x & y,
                        Or => x | y,
                        Xor => x ^ y,
                        Ult => u64::from(x < y),
                        Slt => u64::from(signed3(x) < signed3(y)),
                        Eq => u64::from(x == y),
                        Ite => if x & 1 == 0 { x } else { y },
                    } & 7;
                    let fixed = [(&a, x), (&b, y)]
                        .into_iter()
                        .flat_map(|(bits, word)| {
                            bits.iter().enumerate().map(move |(k, &l)| if word >> k & 1 == 1 { l } else { -l })
                        })
                        .collect::<Vec<_>>();
                    assert_eq!(solver.solve(&fixed), Some(true));
                    for (k, &lit) in outs.iter().enumerate() {
                        let bit = expected >> k & 1 == 1;
                        assert_eq!(solver.value(lit), Some(bit), "{op:?}({x}, {y}) bit {k}");
                        let mut impossible = fixed.clone();
                        impossible.push(if bit { -lit } else { lit });
                        assert_eq!(solver.solve(&impossible), Some(false), "{op:?}({x}, {y}) bit {k}");
                        assert_eq!(solver.solve(&fixed), Some(true));
                    }
                }
            }
        }
        // Read a model of an output constraint alone, without prescribing all of its inputs.
        solver.terms().unwrap().gate(next, Gate::And(-a[0], b[1]));
        solver.terms().unwrap().gate(next + 1, Gate::Xor(next, a[2]));
        solver.terms().unwrap().gate(next + 2, Gate::Ite(a[1], next, next + 1));
        assert_eq!(solver.solve(&[next + 2]), Some(true));
        let selected = !solver.value(a[0]).unwrap() && solver.value(b[1]).unwrap();
        assert!(if solver.value(a[1]).unwrap() { selected } else { selected ^ solver.value(a[2]).unwrap() });
        solver.add_clause(&[-(next + 2)]);
        assert_eq!(solver.solve(&[next + 2]), Some(false));
        assert_eq!(solver.solve(&[]), Some(true));
    }

    #[test]
    fn finite_word_queries_and_witnesses_agree_with_every_three_bit_input() {
        check_three_bit_operations_on(Box::new(Solver::diagram_only(DEFAULT_LIMITS)));
        // Force input-limit and node-limit fallback onto reconstructed CaDiCaL on the exact same 3-bit suite.
        let mut by_inputs = Box::new(Solver::with_cadical(DiagramLimits { max_inputs: 2, max_nodes: 1000, max_cache: 512 }));
        check_three_bit_operations_on(by_inputs.clone_empty());
        let mut by_nodes = Box::new(Solver::with_cadical(DiagramLimits { max_inputs: 18, max_nodes: 12, max_cache: 16 }));
        check_three_bit_operations_on(by_nodes.clone_empty());
        let _ = (&mut by_inputs, &mut by_nodes);
    }

    impl Solver {
        fn clone_empty(&self) -> Box<dyn Sat> {
            match &self.backing {
                Backing::None { .. } => Box::new(Self::diagram_only(self.limits)),
                Backing::Reconstructed(_) => Box::new(Self::with_cadical(self.limits)),
                Backing::Bitwuzla(_) => unreachable!("test helper is for portable solvers"),
            }
        }
    }

    #[test]
    fn word_diagrams_preserve_signed_long_overflow_and_wide_shift_distances() {
        use WordOp::*;
        let bits = |v: u64| (0..64).map(|k| if v >> k & 1 == 1 { 1 } else { -1 }).collect::<Vec<_>>();
        let min = i64::MIN as u64;
        for make in [
            || Box::new(Solver::diagram_only(DEFAULT_LIMITS)) as Box<dyn Sat>,
            || Box::new(Solver::with_cadical(DiagramLimits { max_inputs: 0, max_nodes: 16, max_cache: 16 })) as Box<dyn Sat>,
        ] {
            for (op, a, b, expected) in [
                (Div, min, u64::MAX, min),
                (Rem, min, u64::MAX, 0),
                (Div, min, 0, 1),
                (Div, 0, 0, u64::MAX),
                (Rem, min, 0, min),
                (Mul, min + 1, 2, 2),
                (Ushr, min, 63, 1),
                (Ushr, min, 64, 0),
                (Shl, 1, 64, 0),
                (Shr, min, 127, u64::MAX),
            ] {
                let outs = (2..66).collect::<Vec<Lit>>();
                let mut run = make();
                run.add_clause(&[1]);
                // Add a free input literal when testing reconstructed fallback so `inputs=0` forces reconstruction.
                run.add_clause(&[200, -200]);
                if run.signature().starts_with("finite-words") {
                    // `200` consumes 1 input bit, still well within 18.
                }
                run.terms().unwrap().word(&outs, op, &[&bits(a), &bits(b)]);
                assert_eq!(run.solve(&[]), Some(true));
                let value = outs
                    .iter()
                    .enumerate()
                    .fold(0u64, |v, (k, &l)| v | (u64::from(run.value(l).unwrap()) << k));
                assert_eq!(value, expected, "{} {op:?}({a}, {b})", run.signature());
            }
        }
    }

    #[test]
    fn reconstruction_preserves_dimacs_one_and_assumption_only_inputs() {
        for name in ["cadical-finite:inputs=0", "finite-words", "cadical-finite"] {
            let make = super::super::sat::named(name).unwrap();
            let mut s = make();
            s.add_clause(&[1, 2]);
            assert_eq!(s.solve(&[-1, 7]), Some(true), "{name}");
            assert_eq!(s.value(1), Some(false));
            assert_eq!(s.value(2), Some(true));
            assert_eq!(s.variables(), 7);
            assert_eq!(s.solve(&[1, -2]), Some(true));
            s.add_clause(&[-1]);
            assert_eq!(s.solve(&[-2]), Some(false));

            let mut s = make();
            s.terms().unwrap().gate(1, Gate::And(2, 3));
            assert_eq!(s.solve(&[-1, 2, 3]), Some(false));
            assert_eq!(s.solve(&[-1, 2, -3]), Some(true));
            assert_eq!(s.value(1), Some(false));
        }
    }

    #[test]
    fn diagram_only_reports_explicit_input_and_node_limit_refusals_while_cadical_finite_reconstructs() {
        // Input-limit refusal on diagram-only vs full reconstruction on cadical-finite.
        let mut only = Solver::diagram_only(DiagramLimits { max_inputs: 3, max_nodes: 1024, max_cache: 512 });
        let mut recon = Solver::with_cadical(DiagramLimits { max_inputs: 3, max_nodes: 1024, max_cache: 512 });
        for s in [&mut only as &mut dyn Sat, &mut recon as &mut dyn Sat] {
            s.add_clause(&[1]);
            s.terms().unwrap().gate(100, Gate::Xor(2, 3));
            s.add_clause(&[-100]);
            assert_eq!(s.solve(&[2, -3]), Some(false));
            assert_eq!(s.solve(&[-2, -3]), Some(true));
            // Touching 5 distinct input variables exceeds `max_inputs = 3`.
            s.add_clause(&[2, 3, 4, 5, 6]);
        }
        assert_eq!(only.solve(&[-2, -3]), None);
        assert_eq!(
            only.stop_reason().as_deref(),
            Some("finite word diagrams reached the 3-input-bit limit without a fallback solver")
        );
        assert_eq!(
            only.finite_queries().unwrap(),
            FiniteQueries {
                strategy: "finite-words",
                limits: DiagramLimits { max_inputs: 3, max_nodes: 1024, max_cache: 512 },
                diagrams: 2,
                backing: 0,
                bitwuzla: None,
                fallback: None,
                fallback_used: false,
                limit_reached: Some("inputs"),
            }
        );

        assert_eq!(recon.solve(&[2, -3]), Some(false));
        assert_eq!(recon.solve(&[-2, -3]), Some(true));
        assert_eq!(recon.value(100), Some(false));
        assert!([4, 5, 6].into_iter().any(|v| recon.value(v) == Some(true)));
        assert_eq!(
            recon.finite_queries().unwrap(),
            FiniteQueries {
                strategy: "cadical-finite",
                limits: DiagramLimits { max_inputs: 3, max_nodes: 1024, max_cache: 512 },
                diagrams: 2,
                backing: 2,
                bitwuzla: None,
                fallback: Some("cadical"),
                fallback_used: true,
                limit_reached: Some("inputs"),
            }
        );

        // Node-limit refusal on diagram-only vs full reconstruction on cadical-finite.
        let mut node_only = Solver::diagram_only(DiagramLimits { max_inputs: 18, max_nodes: 6, max_cache: 64 });
        let mut node_recon = Solver::with_cadical(DiagramLimits { max_inputs: 18, max_nodes: 6, max_cache: 64 });
        for s in [&mut node_only as &mut dyn Sat, &mut node_recon as &mut dyn Sat] {
            s.add_clause(&[1]);
            s.terms().unwrap().word(&[20, 21, 22], WordOp::Add, &[&[2, 3, 4], &[5, 6, 7]]);
        }
        assert_eq!(node_only.solve(&[20]), None);
        assert_eq!(
            node_only.stop_reason().as_deref(),
            Some("finite word diagrams reached the 6-node limit without a fallback solver")
        );
        assert_eq!(node_only.finite_queries().unwrap().limit_reached, Some("nodes"));

        assert_eq!(node_recon.solve(&[20, -2, -5]), Some(false));
        assert_eq!(node_recon.solve(&[20, 2, -5]), Some(true));
        assert_eq!(node_recon.finite_queries().unwrap().limit_reached, Some("nodes"));
        assert!(node_recon.finite_queries().unwrap().fallback_used);
    }

    #[test]
    fn solver_records_distinguish_strategies_and_limits_and_refuse_clause_transcripts() {
        let cadical = super::super::sat::named("cadical").unwrap()();
        let fw_default = super::super::sat::named("finite-words").unwrap()();
        let fw_small = super::super::sat::named("finite-words:inputs=12,nodes=4096").unwrap()();
        let cf_default = super::super::sat::named("cadical-finite").unwrap()();
        let records = [cadical.record(), fw_default.record(), fw_small.record(), cf_default.record()];
        for i in 0..records.len() {
            for j in (i + 1)..records.len() {
                assert_ne!(records[i], records[j], "solver identity {i} and {j} must differ for proof caching");
            }
        }
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("sample.icnf");
        std::fs::write(&path, "p inccnf\n1 0\na 1 0\nc answer sat 0.000001\n").unwrap();
        for name in ["finite-words", "cadical-finite"] {
            let mut s = super::super::sat::named(name).unwrap()();
            let err = super::super::transcript::replay_on(&mut *s, &path, None).unwrap_err().0;
            assert!(err.contains("it records clauses"), "{name}: {err}");
        }
    }

    #[test]
    fn falling_back_at_the_input_limit_retains_all_clauses_and_terms() {
        let Ok(backing) = super::super::bitwuzla::Bitwuzla::configured(&[], true) else { return };
        let mut solver = Solver::new(Box::new(backing));
        solver.add_clause(&[1]);
        solver.gate(100, Gate::Xor(2, 3));
        solver.add_clause(&[-100]);
        assert_eq!(solver.solve(&[2, -3]), Some(false));
        assert_eq!(solver.solve(&[-2, -3]), Some(true));
        let many: Vec<_> = (2..(MAX_INPUTS as i32 + 5)).collect();
        solver.add_clause(&many);
        assert!(solver.diagrams.is_none());
        assert_eq!(solver.solve(&[2, -3]), Some(false));
        assert_eq!(solver.solve(&[-2, -3]), Some(true));
        assert_eq!(solver.value(100), Some(false));
        assert!(many.iter().any(|&v| solver.value(v) == Some(true)));
        assert_eq!(
            solver.finite_queries().unwrap(),
            FiniteQueries {
                strategy: "bitwuzla-finite",
                limits: DEFAULT_LIMITS,
                diagrams: 2,
                backing: 2,
                bitwuzla: Some(2),
                fallback: Some("bitwuzla"),
                fallback_used: true,
                limit_reached: Some("inputs"),
            }
        );
    }
}
