//! A growing DAG of representations, in observation order. Only relationships
//! selected by the caller for refresh enter this index. Merely being available
//! in a store or selected by a tool does not make a request depend on an item.
use std::collections::HashSet;

/// A boundary says what would be needed to refresh an observation. Nothing
/// here invokes a transformation or predicts a replacement value.
#[derive(Clone, Copy, Debug, PartialEq, Eq, serde::Deserialize, serde::Serialize)]
#[serde(rename_all = "lowercase")]
pub enum Boundary {
    /// A known calculation, such as slicing a preserved span.
    Derived,
    /// Needs another observation, e.g. a model decision or measurement.
    External,
    /// The transformation is unavailable.
    Opaque,
    /// A required observation was missing at this revision.
    Gap,
}

#[derive(Default, Debug, PartialEq, Eq, serde::Serialize)]
pub struct Plan {
    /// Reachable calculations, in input order. A route through an unresolved
    /// parent still needs that parent's return before it can be evaluated.
    pub refresh: Vec<u32>,
    /// First unsupported step on each path, coalesced at joins.
    pub stops: Vec<(u32, Boundary)>,
    /// Reached but cut by the caller's deliberate stale-input assumption.
    pub held: Vec<u32>,
}

const END: u32 = u32::MAX;

/// Dense observation handles. A head is the exclusive count of visible
/// observations. Append never copies a prefix or changes an earlier answer.
#[derive(Default)]
pub struct Lineage {
    modes: Vec<Boundary>,
    first: Vec<u32>,
    // Intrusive lists of children keep appends allocation-free per parent.
    children: Vec<(u32, u32)>,
}

impl Lineage {
    pub fn head(&self) -> u32 { self.modes.len() as u32 }

    /// Parents must precede the new observation. Parallel routes are legal.
    pub fn append(&mut self, mode: Boundary, parents: &[u32]) -> Result<u32, &'static str> {
        let id = self.head();
        if id == END || parents.len() > END as usize - self.children.len() {
            return Err("lineage capacity exceeded");
        }
        if parents.iter().any(|&p| p >= id) {
            return Err("a dependency must already exist");
        }
        self.modes.push(mode);
        self.first.push(END);
        for &parent in parents {
            let prev = &mut self.first[parent as usize];
            self.children.push((id, *prev));
            *prev = (self.children.len() - 1) as u32;
        }
        Ok(id)
    }

    /// Treat the edits as supplied replacements. Follow each path only to
    /// its first boundary. A held item is a counterfactual, never a renewal.
    /// Work space depends on reached items, not the whole inventory.
    pub fn plan(&self, head: u32, edits: &[u32], hold: &[u32]) -> Result<Plan, &'static str> {
        let fixed: HashSet<_> = hold.iter().copied().collect();
        let mut seen: HashSet<_> = edits.iter().copied().collect();
        if head > self.head() || edits.is_empty() || seen.len() != edits.len()
            || fixed.len() != hold.len() || !fixed.is_disjoint(&seen)
            || edits.iter().chain(hold).any(|&id| id >= head)
        {
            return Err("expected distinct edits and held inputs at the given head");
        }
        if hold.iter().any(|&id| self.modes[id as usize] == Boundary::Gap) {
            return Err("cannot hold a missing observation");
        }
        let mut pending = edits.to_vec();
        let mut result = Plan::default();
        while let Some(node) = pending.pop() {
            let mut edge = self.first[node as usize];
            while edge != END {
                let (child, next) = self.children[edge as usize];
                edge = next;
                if child >= head || !seen.insert(child) { continue; }
                let mode = self.modes[child as usize];
                if fixed.contains(&child) {
                    result.held.push(child);
                } else if mode == Boundary::Derived {
                    result.refresh.push(child);
                    pending.push(child);
                } else {
                    result.stops.push((child, mode));
                }
            }
        }
        result.refresh.sort_unstable();
        result.stops.sort_unstable_by_key(|s| s.0);
        result.held.sort_unstable();
        Ok(result)
    }
}
