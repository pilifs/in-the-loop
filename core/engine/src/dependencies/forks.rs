//! Sparse forks of an immutable observation graph. Mark independent changes
//! and absent evidence separately. A bytes-only observation may be supplied
//! by a different, unaffected producer. Context edges bypass that observation.
use super::{Error, Graph};
use serde::{Deserialize, Serialize};
use std::collections::BTreeSet;
mod allocation;
mod grounding;
use grounding::Grounding;
pub use allocation::{AllocationError, AllocationRequest, MatchAllocation, SupplyAllocation};
mod returns;
pub use returns::{ReturnStatus, Returns};
mod singles;
pub use singles::SingleMatches;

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
/// ordinary trial visits only reachable edges. Dependent substitutions
/// and automatic selection offers require a full readiness pass.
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

    /// Digest of a byte-only observation. A selection using this value
    /// must also account for its dependencies and any evidence gaps.
    pub fn artifact(&self, id: u32) -> Option<[u8; 32]> {
        self.bytes.get(id as usize).copied().flatten()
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

    /// Which values can be justified from complete inputs? Replace each
    /// matching output's incoming edges with its source, plus the inputs
    /// needed to decide its selection again. A circular chain has no first
    /// witness, so none of its members can become ready.
    fn supported(&self, matches: &[(u32, u32)], guards: &[(u32, u32)], offers: &[(u32, u32)]) -> Vec<bool> {
        self.resolve(matches, guards, offers, |_| {})
    }

    fn resolve(&self, matches: &[(u32, u32)], guards: &[(u32, u32)], offers: &[(u32, u32)],
               mut chosen: impl FnMut((u32, u32))) -> Vec<bool> {
        let n = self.children.len();
        let mut replaced = vec![false; n];
        for &(old, _) in matches { replaced[old as usize] = true; }

        let mut degree: Vec<usize> = self.marks.iter()
            .map(|mask| usize::from(mask & (BASE | GAP | EDIT) != 0)).collect();
        let mut extra = vec![Vec::new(); n];
        for &(old, new) in matches {
            extra[new as usize].push(old as usize);
            degree[old as usize] += 1;
        }
        // One internal vertex per decision. It becomes ready when every
        // selection input is ready, even though the decision itself changed.
        // Do not materialize inputs × outputs edges for wide choices.
        let mut guard = vec![None; n];
        for &(choice, old) in guards {
            let gate = *guard[choice as usize].get_or_insert_with(|| {
                extra.push(Vec::new());
                degree.push(0);
                degree.len() - 1
            });
            degree[old as usize] += 1;
            extra[gate].push(old as usize);
        }
        for (i, children) in self.children.iter().enumerate() {
            for &child in children {
                if !replaced[child as usize] { degree[child as usize] += 1; }
                if let Some(gate) = guard[child as usize] {
                    degree[gate] += 1;
                    extra[i].push(gate);
                }
            }
        }
        // Optional offers are OR edges. The caller has checked both
        // endpoints and only supplies complete, unedited, equal bytes.
        let mut alternatives = vec![];
        if !offers.is_empty() {
            alternatives.resize_with(n, Vec::new);
            for &(old, new) in offers { alternatives[new as usize].push(old); }
        }
        let mut queue: Vec<_> = (0..degree.len()).filter(|&i| degree[i] == 0).collect();
        let mut pos = 0;
        while pos < queue.len() {
            let i = queue[pos];
            pos += 1;
            let ordinary = self.children.get(i).into_iter().flatten()
                .map(|&k| k as usize).filter(|&k| !replaced[k]);
            for k in ordinary.chain(extra[i].iter().copied()) {
                if degree[k] == 0 { continue; }
                degree[k] -= 1;
                if degree[k] == 0 { queue.push(k); }
            }
            if let Some(ids) = alternatives.get(i) {
                for &id in ids {
                    let k = id as usize;
                    if degree[k] != 0 {
                        chosen((id, i as u32));
                        degree[k] = 0;
                        queue.push(k);
                    }
                }
            }
        }
        degree.into_iter().take(n).map(|d| d == 0).collect()
    }

    /// Reconsider each changed selection as earlier byte matches restore
    /// its prerequisites. Offers are (decision, original bytes, new bytes).
    /// Each distinct target must be a direct output of the edited decision.
    pub fn choices(&mut self, changed: &[u32], withheld: &[u32], offers: &[(u32, u32, u32)])
        -> Result<Impact, Invalid>
    {
        let mut edit = Edit { changed: changed.to_vec(), withheld: withheld.to_vec(), replacements: vec![] };
        let initial = self.analyze(&edit)?;
        if offers.is_empty() { return Ok(initial); }
        let n = self.children.len();
        let mut offered = vec![false; n];
        let mut target = vec![None; n];
        let mut matches = vec![];
        let mut guards = vec![];
        for &(choice, old, new) in offers {
            for id in [choice, old, new] {
                if id as usize >= n { return Err(Invalid::Graph(Error::Unknown(id))); }
            }
            offered[choice as usize] = true;
            if target[old as usize].replace(choice).is_some() { return Err(Invalid::Duplicate(old)); }
            if self.marks[choice as usize] & EDIT == 0 {
                return Err(Invalid::Unsupported(choice));
            }
            for id in [old, new] {
                if self.bytes[id as usize].is_none() { return Err(Invalid::NotBytes(id)); }
            }
            if self.marks[old as usize] & (EDIT | GAP | BASE) != 0 { continue; }
            if self.bytes[old as usize] == self.bytes[new as usize] {
                matches.push((old, new));
                guards.push((choice, old));
            }
        }
        for (choice, children) in self.children.iter().enumerate() {
            if !offered[choice] { continue; }
            for &id in children {
                let source = &mut target[id as usize];
                if *source == Some(choice as u32) { *source = None; }
            }
        }
        if let Some(choice) = target.into_iter().flatten().next() {
            return Err(Invalid::Unsupported(choice));
        }
        let ready = self.supported(&matches, &guards, &[]);
        for (i, children) in self.children.iter().enumerate() {
            if !ready[i] {
                for &id in children { offered[id as usize] = false; }
            }
        }
        for &(choice, old, new) in offers {
            if offered[choice as usize] && ready[new as usize] && self.marks[old as usize] & (EDIT | GAP | BASE) == 0 {
                edit.replacements.push((old, new));
            }
        }
        if edit.replacements.is_empty() { return Ok(initial); }
        self.analyze(&edit)
    }

    /// Reassess an explicit set of permitted byte equalities under a
    /// different intervention. Several suppliers can compete for one file.
    /// Capture just the edge that first grounded each value. Its source was
    /// ready strictly earlier, so these choices cannot form a cycle. The
    /// ordinary offer check can then discard any unnecessary witnesses.
    pub fn reuse(&mut self, edit: &Edit) -> Result<Impact, Invalid> {
        let mut chosen = Edit { changed: edit.changed.clone(), withheld: edit.withheld.clone(), replacements: vec![] };
        let initial = self.analyze(&chosen)?;
        let pin = |id: u32| self.bytes.get(id as usize).ok_or(Invalid::Graph(Error::Unknown(id)))?
            .ok_or(Invalid::NotBytes(id));
        let mut pairs = edit.replacements.clone();
        pairs.sort_unstable();
        for (i, &(old, new)) in pairs.iter().enumerate() {
            if pin(old)? != pin(new)? || old == new { return Err(Invalid::Unsupported(old)); }
            if i > 0 && pairs[i - 1] == (old, new) { return Err(Invalid::Duplicate(old)); }
        }
        let valid = |id: u32| self.marks[id as usize] & (BASE | GAP | EDIT) == 0;
        pairs.retain(|&(old, new)| valid(old) && valid(new) && self.marks[old as usize] & INHERITED != 0);
        if pairs.is_empty() { return Ok(initial); }
        let ready = self.resolve(&[], &[], &pairs, |pair| chosen.replacements.push(pair));
        if chosen.replacements.is_empty() { return Ok(initial); }
        // The first supplier of each value suffices to realize this same
        // closure. Removing unused alternatives cannot change readiness.
        let equal = chosen.replacements.clone();
        self.prune(chosen, equal, &ready)
    }

    /// Offer several later observations together. Keep the original
    /// prerequisites whenever they become sufficient. A match can also
    /// restore a prerequisite of a different experiment. Neither a gap nor
    /// a circular set of matches is a starting point for this propagation.
    pub fn offers(&mut self, edit: &Edit) -> Result<Impact, Invalid> {
        let mut accepted = Edit { changed: edit.changed.clone(), withheld: edit.withheld.clone(), replacements: vec![] };
        let initial = self.analyze(&accepted)?;
        let mut seen = BTreeSet::new();
        let mut pairs = vec![];
        let mut equal = vec![];
        for &(old, new) in &edit.replacements {
            if !seen.insert(old) { return Err(Invalid::Duplicate(old)); }
            for id in [old, new] {
                let bytes = self.bytes.get(id as usize).ok_or(Invalid::Graph(Error::Unknown(id)))?;
                if bytes.is_none() { return Err(Invalid::NotBytes(id)); }
            }
            let valid = |id: u32| self.marks[id as usize] & (BASE | GAP | EDIT) == 0;
            if !valid(old) || !valid(new) || self.marks[old as usize] & INHERITED == 0 { continue; }
            pairs.push((old, new));
            if self.bytes[old as usize] == self.bytes[new as usize] { equal.push((old, new)); }
        }
        if pairs.is_empty() { return Ok(initial); }
        let ready = self.supported(&[], &[], &equal);
        accepted.replacements = pairs;
        self.prune(accepted, equal, &ready)
    }

    fn prune(&mut self, mut accepted: Edit, equal: Vec<(u32, u32)>, ready: &[bool]) -> Result<Impact, Invalid> {
        let mut hit = vec![false; ready.len()];
        for (i, children) in self.children.iter().enumerate() {
            if !ready[i] {
                for &child in children { hit[child as usize] = true; }
            }
        }
        accepted.replacements.retain(|&(old, new)| hit[old as usize] && ready[new as usize]);
        // A downstream match can be the only reason an earlier source
        // became available. Dropping every apparently redundant match at
        // once would then leave circular evidence. Only in that case,
        // remove optional equalities individually in inventory order.
        // Availability is monotone in the set of optional equalities.
        let mut grounded: Vec<_> = equal.into_iter().filter(|&(_, b)| ready[b as usize]).collect();
        let live: Vec<_> = grounded.iter().copied().filter(|&(a, _)| hit[a as usize]).collect();
        if grounded.len() > live.len() && live.iter().any(|&(_, b)| self.marks[b as usize] & INHERITED != 0) {
            let direct = self.supported(&live, &[], &[]);
            if live.iter().any(|&(_, b)| !direct[b as usize]) {
                grounded.sort_unstable();
                let mut check = Grounding::new(self, &grounded);
                for (old, new) in grounded {
                    if !hit[old as usize] && !check.without(old, true) {
                        accepted.replacements.push((old, new));
                    }
                }
            }
        }
        self.analyze(&accepted)
    }

    pub fn analyze(&mut self, edit: &Edit) -> Result<Impact, Invalid> {
        self.reset();
        self.spread(&edit.withheld, GAP, GAP)?;
        self.spread(&edit.changed, EDIT, INHERITED)?;
        let mut transferred = vec![];
        let mut different = vec![];
        let mut targets = BTreeSet::new();
        // The fast path uses independent evidence. Only a source that
        // itself needs a match requires the full dependency check.
        for &(old, new) in &edit.replacements {
            if !targets.insert(old) {
                return Err(Invalid::Duplicate(old));
            }
            let pin = |id: u32| -> Result<[u8; 32], Invalid> {
                let value = self.bytes.get(id as usize).ok_or(Invalid::Graph(Error::Unknown(id)))?;
                let marks = self.marks[id as usize];
                if marks & (GAP | BASE | EDIT) != 0 {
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
        if edit.replacements.iter().any(|&(_, new)| self.marks[new as usize] & INHERITED != 0) {
            let ready = self.supported(&transferred, &[], &[]);
            for &(_, new) in &edit.replacements {
                if !ready[new as usize] { return Err(Invalid::Unsupported(new)); }
            }
        }
        if !transferred.is_empty() {
            self.reset();
            self.spread(&edit.withheld, GAP, GAP)?;
            for &(id, _) in &transferred {
                self.mark(id, MATCH)?;
            }
            self.spread(&edit.changed, EDIT, INHERITED)?;
            // A match must intercept a live path or be indispensable
            // evidence for a source that would otherwise be circular.
            let mut check = None;
            for (id, _) in &edit.replacements {
                if self.marks[*id as usize] & (HIT | INHERITED) == 0 {
                    if self.marks[*id as usize] & MATCH != 0 {
                        let check = check.get_or_insert_with(|| Grounding::new(self, &transferred));
                        if !check.without(*id, false) { continue; }
                    }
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
        self.plan_after(query, &[])
    }

    /// Price *additional* independent evidence. Recheck the whole branch
    /// before crediting any transfer. An unequal observation earns nothing.
    /// A price on that output offers another, independently supplied file.
    pub fn plan_after(
        &mut self, query: &MatchRequest, replacements: &[(u32, u32)],
    ) -> Result<Option<MatchPlan>, Invalid> {
        if replacements.is_empty() {
            self.reset();
            self.spread(&query.withheld, GAP, GAP)?;
            self.spread(&query.changed, EDIT, INHERITED)?;
        } else {
            self.analyze(&Edit {
                changed: query.changed.clone(), withheld: query.withheld.clone(),
                replacements: replacements.to_vec(),
            })?;
        }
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
        // Every verified equality already stops the edit for all file
        // consumers. Zero capacity also excludes those paths from the
        // lower-bound flow, including when their source needed a transfer.
        for &id in &self.touched {
            if self.marks[id as usize] & MATCH != 0 { prices[id as usize] = Some(0); }
        }
        Ok(super::closure::least_cost(&self.children, &query.changed, &query.protect, &prices))
    }
}
