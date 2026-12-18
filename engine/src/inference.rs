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

    fn inputs(&self, head: u32, edits: &[u32], hold: &[u32])
        -> Result<(HashSet<u32>, HashSet<u32>), &'static str>
    {
        let fixed: HashSet<_> = hold.iter().copied().collect();
        let seen: HashSet<_> = edits.iter().copied().collect();
        if head > self.head() || edits.is_empty() || seen.len() != edits.len()
            || fixed.len() != hold.len() || !fixed.is_disjoint(&seen)
            || edits.iter().chain(hold).any(|&id| id >= head)
        {
            return Err("expected distinct edits and held inputs at the given head");
        }
        if hold.iter().any(|&id| self.modes[id as usize] == Boundary::Gap) {
            return Err("cannot hold a missing observation");
        }
        Ok((seen, fixed))
    }

    fn children_of(&self, node: u32) -> impl Iterator<Item = u32> + '_ {
        let mut edge = self.first[node as usize];
        std::iter::from_fn(move || {
            if edge == END { return None; }
            let (child, next) = self.children[edge as usize];
            edge = next;
            Some(child)
        })
    }

    /// Treat the edits as supplied replacements. Follow each path only to
    /// its first boundary. A held item is a counterfactual, never a renewal.
    /// Work space depends on reached items, not the whole inventory.
    pub fn plan(&self, head: u32, edits: &[u32], hold: &[u32]) -> Result<Plan, &'static str> {
        let (mut seen, fixed) = self.inputs(head, edits, hold)?;
        let mut pending = edits.to_vec();
        let mut result = Plan::default();
        while let Some(node) = pending.pop() {
            for child in self.children_of(node) {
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

    /// One shortest refresh path, including the edit and target, or empty if
    /// unreachable. Equal lengths prefer the earlier edit in the query, then
    /// the more recently appended child at the first differing step.
    pub fn explain(&self, head: u32, edits: &[u32], hold: &[u32], target: u32)
        -> Result<Vec<u32>, &'static str>
    {
        let (mut seen, fixed) = self.inputs(head, edits, hold)?;
        if target >= head { return Err("target must exist at the given head"); }
        if seen.contains(&target) { return Ok(vec![target]); }
        // In observation order every hop increases the ID. The breadth-first
        // queue doubles as a predecessor table, one slot per visited input.
        let mut queue: Vec<_> = edits.iter().filter(|&&id| id < target).map(|&id| (id, END)).collect();
        let mut cursor = 0;
        while cursor < queue.len() {
            for child in self.children_of(queue[cursor].0) {
                // The last hop may itself lead to a hold or a stop.
                if child == target {
                    let mut path = vec![target];
                    let mut slot = cursor as u32;
                    while slot != END {
                        let (id, previous) = queue[slot as usize];
                        path.push(id);
                        slot = previous;
                    }
                    path.reverse();
                    return Ok(path);
                }
                if child < target && self.modes[child as usize] == Boundary::Derived
                    && !fixed.contains(&child) && seen.insert(child)
                {
                    queue.push((child, cursor as u32));
                }
            }
            cursor += 1;
        }
        Ok(vec![])
    }
}
