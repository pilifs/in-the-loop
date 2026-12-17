//! Sparse forks of an immutable observation graph. Mark independent changes
//! and absent evidence separately. A bytes-only observation may be supplied
//! by a different, unaffected producer. Context edges bypass that observation.
use super::{Error, Graph};
use serde::{Deserialize, Serialize};
use std::collections::BTreeSet;

/// Dense occurrence IDs belong to the parent inventory. A proposed transfer
/// names the old bytes-only observation and its replacement in that inventory.
#[derive(Debug, Default, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Edit {
    pub changed: Vec<u32>,
    pub withheld: Vec<u32>,
    pub replacements: Vec<(u32, u32)>,
}

/// All lists are sorted in inventory order. An occurrence may be both
/// affected and incomplete. First edits have no affected predecessor.
#[derive(Debug, PartialEq, Eq, Serialize)]
pub struct Impact {
    pub first: Vec<u32>,
    pub affected: Vec<u32>,
    pub incomplete: Vec<u32>,
    pub transferred: Vec<(u32, u32)>,
    pub different: Vec<(u32, u32)>,
}

#[derive(Debug, PartialEq, Eq)]
pub enum Invalid {
    Graph(Error),
    Duplicate(u32),
    NotBytes(u32),
    Unsupported(u32),
    Unaffected(u32),
}

/// One reverse adjacency list and reusable scratch per inventory. A new
/// trial visits only reachable edges, even when the prior trial failed.
pub struct Forks {
    children: Vec<Vec<u32>>,
    bytes: Vec<Option<[u8; 32]>>,
    baseline: Vec<u32>,
    marks: Vec<u8>,
    touched: Vec<u32>,
}

const EDIT: u8 = 1;
const INHERITED: u8 = 2;
const GAP: u8 = 4;
const MATCH: u8 = 8;
const BASE: u8 = 16;
const HIT: u8 = 32;
const CHANGE: u8 = EDIT | INHERITED;

impl Forks {
    /// Only supply a digest for an observation whose *entire* value to
    /// consumers consists of these bytes. Never mark a reply or a producer
    /// this way merely because it also mentions an artifact.
    pub fn new(
        graph: &Graph, missing: &[u32], artifacts: &[(u32, [u8; 32])],
    ) -> Result<Self, Invalid> {
        let n = graph.order.len();
        let mut bytes = vec![None; n];
        for &(id, pin) in artifacts {
            if bytes[graph.index(id).map_err(Invalid::Graph)?].replace(pin).is_some() {
                return Err(Invalid::Duplicate(id));
            }
        }
        let mut children = vec![Vec::new(); n];
        for (id, inputs) in graph.rows() {
            for &input in inputs {
                children[input as usize].push(id as u32);
            }
        }
        let mut result = Self {
            children, bytes, baseline: vec![], marks: vec![0; n], touched: vec![],
        };
        result.spread(missing, BASE, BASE)?;
        result.baseline = std::mem::take(&mut result.touched);
        result.baseline.sort_unstable();
        Ok(result)
    }

    fn mark(&mut self, id: u32, mask: u8) -> Result<bool, Invalid> {
        let entry = self.marks.get_mut(id as usize)
            .ok_or(Invalid::Graph(Error::Unknown(id)))?;
        let fresh = *entry & mask == 0;
        if *entry & !BASE == 0 && fresh {
            self.touched.push(id);
        }
        *entry |= mask;
        Ok(fresh)
    }

    fn spread(&mut self, seeds: &[u32], seed: u8, inherited: u8) -> Result<(), Invalid> {
        let mut queue = Vec::new();
        for &id in seeds {
            if self.mark(id, seed)? {
                queue.push(id);
            }
        }
        let mut i = 0;
        while i < queue.len() {
            let id = queue[i] as usize;
            i += 1;
            for j in 0..self.children[id].len() {
                let next = self.children[id][j];
                if inherited == INHERITED && self.marks[next as usize] & MATCH != 0 {
                    self.marks[next as usize] |= HIT;
                    continue;
                }
                if self.mark(next, inherited)? && self.marks[next as usize] & EDIT == 0 {
                    queue.push(next);
                }
            }
        }
        Ok(())
    }

    fn reset(&mut self) {
        for id in self.touched.drain(..) {
            self.marks[id as usize] &= BASE;
        }
    }

    pub fn analyze(&mut self, edit: &Edit) -> Result<Impact, Invalid> {
        self.reset();
        self.spread(&edit.withheld, GAP, GAP)?;
        self.spread(&edit.changed, EDIT, INHERITED)?;
        let mut transferred = vec![];
        let mut different = vec![];
        let mut targets = BTreeSet::new();
        // Validate against the uncut fork. Two affected outputs cannot
        // justify one another, even when all the proposed bytes agree.
        for &(old, new) in &edit.replacements {
            if !targets.insert(old) {
                return Err(Invalid::Duplicate(old));
            }
            let pin = |id: u32| -> Result<[u8; 32], Invalid> {
                let value = self.bytes.get(id as usize).ok_or(Invalid::Graph(Error::Unknown(id)))?;
                let marks = self.marks[id as usize];
                if marks & (GAP | BASE | EDIT) != 0 || id == new && marks & INHERITED != 0 {
                    return Err(Invalid::Unsupported(id));
                }
                value.ok_or(Invalid::NotBytes(id))
            };
            let equal = pin(old)? == pin(new)?;
            if self.marks[old as usize] & INHERITED == 0 {
                return Err(Invalid::Unaffected(old));
            }
            if equal {
                transferred.push((old, new));
            } else {
                different.push((old, new));
            }
        }
        if !transferred.is_empty() {
            self.reset();
            self.spread(&edit.withheld, GAP, GAP)?;
            for &(id, _) in &transferred {
                self.mark(id, MATCH)?;
            }
            self.spread(&edit.changed, EDIT, INHERITED)?;
            // An earlier match may make a later substitution irrelevant.
            // Never report a comparison we did not actually use.
            for (id, _) in &edit.replacements {
                if self.marks[*id as usize] & (HIT | INHERITED) == 0 {
                    return Err(Invalid::Unaffected(*id));
                }
            }
        }
        let mut first = vec![];
        let mut affected = vec![];
        let mut incomplete = self.baseline.clone();
        for &id in &self.touched {
            let mask = self.marks[id as usize];
            if mask & CHANGE == EDIT {
                first.push(id);
            }
            if mask & CHANGE != 0 {
                affected.push(id);
            }
            if mask & (GAP | BASE) == GAP {
                incomplete.push(id);
            }
        }
        first.sort_unstable();
        affected.sort_unstable();
        if incomplete.len() > self.baseline.len() { incomplete.sort_unstable(); }
        transferred.sort_unstable();
        different.sort_unstable();
        Ok(Impact { first, affected, incomplete, transferred, different })
    }
}


/// Experiments priced in caller-defined units. A price refers to one
/// opportunity to supply independently observed, matching bytes.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct MatchRequest {
    pub changed: Vec<u32>,
    pub withheld: Vec<u32>,
    pub costs: Vec<(u32, u32)>,
    pub protect: Vec<u32>,
}

/// A conditional minimum. No entry is evidence or permission to act.
/// Nonzero flow on original edges witnesses the lower bound.
#[derive(Debug, PartialEq, Eq, Serialize)]
pub struct MatchPlan {
    pub outputs: Vec<u32>,
    pub cost: u64,
    pub flow: Vec<(u32, u32, u64)>,
}

impl Forks {
    /// Cover every path from an edit to a protected observation. Failure
    /// to cover a path, or incomplete protected input, returns None.
    pub fn plan_matches(&mut self, query: &MatchRequest) -> Result<Option<MatchPlan>, Invalid> {
        self.reset();
        self.spread(&query.withheld, GAP, GAP)?;
        self.spread(&query.changed, EDIT, INHERITED)?;
        let mut prices = vec![None; self.children.len()];
        for &(id, cost) in &query.costs {
            let pin = self.bytes.get(id as usize).ok_or(Invalid::Graph(Error::Unknown(id)))?;
            if pin.is_none() { return Err(Invalid::NotBytes(id)); }
            if cost == 0 || self.marks[id as usize] & (BASE | GAP | EDIT) != 0 {
                return Err(Invalid::Unsupported(id));
            }
            if prices[id as usize].replace(cost).is_some() {
                return Err(Invalid::Duplicate(id));
            }
        }
        let mut missing = false;
        for &id in &query.protect {
            let mask = self.marks.get(id as usize).ok_or(Invalid::Graph(Error::Unknown(id)))?;
            missing |= mask & (BASE | GAP) != 0;
        }
        if missing { return Ok(None); }
        Ok(super::closure::least_cost(&self.children, &query.changed, &query.protect, &prices))
    }
}
