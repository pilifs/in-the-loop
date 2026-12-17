//! Compile the original observations once. Only a requested commitment
//! can change, so an edit can never create a new edge between components.
use super::{Digest, Outcome, Review, Turn};
use crate::{dependencies::Graph, At, Event, Owner, ReplayIndex, Rule};
use std::collections::HashMap;

/// A verified projection of the importer's original turns. The importer
/// establishes signatures, context and request identity. The engine
/// establishes replay eligibility under the pinned rule.
pub struct Forks {
    pub(super) graph: Graph,
    pub(super) index: ReplayIndex<'static, Review, Event<Turn>>,
    pub(super) baseline: Vec<Outcome>,
}

impl Forks {
    /// Replay all baseline events in one slot, before using dependencies
    /// to partition the same observations for repeated fork comparisons.
    pub fn new(turns: Vec<Turn>) -> Option<Self> {
        u32::try_from(turns.len()).ok()?;
        let mut tape = Vec::with_capacity(turns.len());
        let mut parents = Vec::with_capacity(turns.len());
        let mut last = HashMap::new();
        for (i, input) in turns.into_iter().enumerate() {
            if input.before != input.requested { return None; }
            // A turn reads and updates both contexts. Preserve the latest
            // occurrence per key, including at joins and interruptions.
            let mut row = Vec::new();
            for key in std::iter::once(input.session).chain(input.launch) {
                if let Some(p) = last.insert(key, i as u32) {
                    if p != i as u32 && row.first() != Some(&p) {
                        row.push(p);
                    }
                }
            }
            parents.push(row);
            tape.push(Event { run: 0, input });
        }
        let mut baseline = Vec::with_capacity(tape.len());
        Owner::new(Review, 1).replay(0, &tape, |_, d, _| baseline.push(d)).ok()?;
        let graph = Graph::new(&parents).ok()?;
        let slots = graph.components();
        let runs = slots.iter().max().map_or(0, |id| *id as usize + 1);
        for (event, run) in tape.iter_mut().zip(slots) {
            event.run = run;
        }
        let mut index = ReplayIndex::from_events(&Review, runs, tape).ok()?;
        // Bound the cost of retaining blocked contexts on long components.
        // A larger state still replays from the last affordable checkpoint.
        index.checkpoint_every(256, |_, blocked| blocked.len() <= 32);
        Some(Self { graph, index, baseline })
    }

    pub fn baseline(&self) -> &[Outcome] {
        &self.baseline
    }

    pub(super) fn replacement(&self, offset: u64, requested: Digest) -> Option<Turn> {
        let original = self.index.event(offset)?.input;
        if original.gap || matches!(self.baseline[offset as usize], Outcome::Dependent(_)) {
            return None;
        }
        Some(Turn { requested, ..original })
    }

    /// Compare one or more request replacements, returning only decisions
    /// that changed, in partition order. All offsets are zero-based.
    /// Every target must have had its original context. A target blocked
    /// by another edit is dependent and cannot request work or reuse a reply.
    pub fn changes(&self, edits: &[(u64, Digest)]) -> Option<Vec<(u64, Outcome)>> {
        let mut inputs = Vec::with_capacity(edits.len());
        for &(offset, requested) in edits {
            inputs.push(self.replacement(offset, requested)?);
        }
        let edits: Vec<_> = edits.iter().zip(&inputs).map(|(&(i, _), input)| (i, input)).collect();
        let mut changed = Vec::new();
        self.index.edits(&edits, |at, d, _| {
            if self.baseline[at.offset as usize] != d {
                changed.push((at.offset, d));
            }
        })?;
        Some(changed)
    }

    /// Audit the ordered differences against one unpartitioned scan.
    /// Every proposed effect must correspond to a fresh request and only
    /// that request. No second import of the original tape is needed.
    pub fn checked_changes(&self, edits: &[(u64, Digest)]) -> Option<Vec<(u64, Outcome)>> {
        let changed = self.changes(edits)?;
        let mut differences = changed.iter().peekable();
        self.scan(edits, |offset, outcome| {
            let expected = differences.next_if(|d| d.0 == offset)
                .map_or(self.baseline[offset as usize], |d| d.1);
            (expected == outcome).then_some(())
        })?;
        if differences.next().is_some() { return None; }
        Some(changed)
    }

    // Replay a validated edit set, including no-ops and the unchanged arm.
    // Compare every proposed effect with the exact request at its occurrence.
    pub(super) fn scan(
        &self, edits: &[(u64, Digest)], mut visit: impl FnMut(u64, Outcome) -> Option<()>,
    ) -> Option<()> {
        let mut replacements = edits.iter().peekable();
        let mut state = Default::default();
        let mut effects = Vec::new();
        for i in 0..self.baseline.len() {
            let offset = i as u64;
            let mut input = self.index.event(offset)?.input;
            if let Some(&(_, key)) = replacements.next_if(|e| e.0 == offset) {
                input.requested = key;
            }
            effects.clear();
            let outcome = Review.transition(&mut state, At { offset, run: 0 }, &input, &mut effects);
            let request = (outcome == Outcome::Fresh).then_some(input.requested);
            if effects != request.as_slice() { return None; }
            visit(offset, outcome)?;
        }
        replacements.next().is_none().then_some(())
    }
}
