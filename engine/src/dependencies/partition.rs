//! Reassign one ordered context chain to independent groups. Only a
//! declared predecessor can be replaced. Never erase other dependencies.
//! This computes exposure on a proposed topology, never reusable evidence.
use super::Graph;
use std::collections::HashMap;

#[derive(serde::Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Request {
    /// Distinct occurrences in the original chain and their proposed groups.
    pub turns: Vec<(u32, u32)>,
    /// Consumers that also require the old predecessor in another role.
    pub keep: Vec<u32>,
    /// Independent scenarios. Changes within a scenario travel together.
    pub edits: Vec<Vec<u32>>,
    pub claims: Vec<Vec<u32>>,
}

#[derive(Debug, Eq, PartialEq, serde::Serialize)]
pub struct Exposure {
    /// Consumer, previous context, proposed context in chain order.
    pub boundaries: Vec<(u32, u32, Option<u32>)>,
    /// Claim masks in blocks of 64 scenarios. Each block has one word
    /// per claim. A set bit means at least one input depends on the edit.
    pub before: Vec<u64>,
    pub after: Vec<u64>,
}

#[derive(Debug, Eq, PartialEq)]
pub enum Error {
    Graph(super::Error),
    Repeated(u32),
    InvalidPredecessor(u32),
    InvalidReceipt(u32),
    InvalidKeep(u32),
    Empty,
    TooLarge,
}

impl Graph {
    pub fn partition(&self, request: &Request) -> Result<Exposure, Error> {
        self.partition_with_receipts(request, &[])
    }

    /// A choice may have seen a start before the result arrived. In that
    /// case the next turn reads the completion, not just the start. Keep
    /// these two vertices distinct even when a new predecessor is chosen.
    pub fn partition_with_receipts(
        &self, request: &Request, receipts: &[(u32, u32)],
    ) -> Result<Exposure, Error> {
        let Request { turns, keep, edits, claims } = request;
        if turns.is_empty() || edits.is_empty() { return Err(Error::Empty); }
        // Bound both result matrices, including when the input is sparse.
        let words = edits.len().div_ceil(64).checked_mul(claims.len())
            .filter(|&n| n <= 1 << 20).ok_or(Error::TooLarge)?;
        for &id in edits.iter().flatten().chain(claims.iter().flatten()) {
            self.index(id).map_err(Error::Graph)?;
        }
        let mut positions = vec![None; self.order.len()];
        let mut previous = HashMap::new();
        let mut boundaries = Vec::new();
        let mut replace = Vec::with_capacity(turns.len());
        for (i, &(id, group)) in turns.iter().enumerate() {
            let slot = self.index(id).map_err(Error::Graph)?;
            if positions[slot].replace(i).is_some() { return Err(Error::Repeated(id)); }
            let same = previous.insert(group, id);
            replace.push(same);
            if i > 0 && same != Some(turns[i - 1].0) {
                boundaries.push((id, turns[i - 1].0, same));
            }
        }
        let mut retain = vec![false; turns.len()];
        for &id in keep {
            let pos = positions[self.index(id).map_err(Error::Graph)?]
                .filter(|&i| i > 0 && !retain[i]).ok_or(Error::InvalidKeep(id))?;
            retain[pos] = true;
        }
        let mut completed = HashMap::new();
        let mut owners = HashMap::new();
        for &(turn, receipt) in receipts {
            if positions[self.index(turn).map_err(Error::Graph)?].is_none()
                || positions[self.index(receipt).map_err(Error::Graph)?].is_some()
                || completed.insert(turn, receipt).is_some()
                || owners.insert(receipt, turn).is_some()
            {
                return Err(Error::InvalidReceipt(receipt));
            }
        }
        let result = |turn| completed.get(&turn).copied().unwrap_or(turn);

        // All new parents precede the consumer on the checked original
        // chain. The same topological order is therefore valid in both.
        let mut split = Graph {
            order: self.order.clone(), offsets: vec![0],
            parents: Vec::with_capacity(self.parents.len()),
        };
        for (id, parents) in self.rows() {
            if let Some(pos) = positions[id].filter(|&i| i > 0) {
                let old = result(turns[pos - 1].0);
                if parents.iter().filter(|&&p| p == old).count() != 1 {
                    return Err(Error::InvalidPredecessor(id as u32));
                }
                split.parents.extend(parents.iter().copied().filter(|&p| p != old || retain[pos]));
                if let Some(new) = replace[pos].map(result) {
                    if new == old && !retain[pos] || new != old && !parents.contains(&new) {
                        split.parents.push(new);
                    }
                }
            } else {
                if let Some(&turn) = owners.get(&(id as u32)) {
                    if parents != [turn] { return Err(Error::InvalidReceipt(id as u32)); }
                }
                split.parents.extend_from_slice(parents);
            }
            split.offsets.push(split.parents.len());
        }
        let mut masks = vec![0; self.order.len()];
        let mut project = |graph: &Graph| {
            let mut result = Vec::with_capacity(words);
            for edits in edits.chunks(64) {
                graph.spread(edits, &mut masks, |_| {});
                result.extend(claims.iter().map(|inputs| {
                    inputs.iter().fold(0, |m, &id| m | masks[id as usize])
                }));
            }
            result
        };
        Ok(Exposure { boundaries, before: project(self), after: project(&split) })
    }
}
