//! The one valid sequence for a fixed plan with all-or-nothing acknowledgements.
//! Keep the expected bytes and the state at each cut for repeated prefix checks.
//! This is a comparison index. Nothing here authorizes execution.
use super::{Error, Input, Inventory, Plan, State, Status};
use crate::{journal::sha256_hex, At, Rule};
use serde::Serialize;
use std::ops::Range;

/// A trusted adapter supplies the canonical encoding. Request ranges
/// address the ordered input used to construct the plan.
pub enum Record<'a> {
    Issue(Range<usize>),
    Acknowledge(&'a Inventory),
}

struct Entry {
    bytes: Vec<u8>,
    head: String,
    state: State,
}

pub struct Chain {
    plan: Plan,
    initial: String,
    entries: Vec<Entry>,
}

#[derive(Debug, PartialEq, Eq, Serialize)]
pub enum Mismatch {
    Position(usize),
    Head,
    Outputs,
}

impl Chain {
    /// Reproduce each accepted proposal under the same rule that checks
    /// live decisions. The encoder binds position, predecessor and payload.
    /// Each digest covers exactly the bytes returned by the encoder.
    pub fn new(
        plan: Plan,
        header: &[u8],
        mut encode: impl FnMut(usize, &str, Record<'_>) -> Option<Vec<u8>>,
    ) -> Result<Self, Error> {
        let initial = sha256_hex(header);
        let mut entries = Vec::<Entry>::new();
        let mut state = State::default();
        let mut effects = Vec::new();
        while state.acknowledged < plan.items.len() {
            let offset = entries.len();
            let input = plan.next_input(&state)?;
            let row = match &input {
                Input::Issue(items) => Record::Issue(state.issued..state.issued + items.len()),
                Input::Acknowledge(outputs) => Record::Acknowledge(outputs),
            };
            let parent = entries.last().map_or(&initial, |e| &e.head);
            let bytes = encode(offset + 1, parent, row).filter(|b| !b.is_empty()).ok_or(Error::InvalidPlan)?;
            effects.clear();
            plan.transition(&mut state, At { offset: offset as u64, run: 0 }, &input, &mut effects)?;
            entries.push(Entry { head: sha256_hex(&bytes), bytes, state: state.clone() });
        }
        Ok(Self { plan, initial, entries })
    }

    /// Check every supplied record against the unique canonical prefix
    /// before trusting the cut or reconciling any reported output.
    pub fn check<'a>(
        &self, records: impl IntoIterator<Item = &'a [u8]>, head: &str, outputs: &Inventory,
    ) -> Result<Vec<Status>, Mismatch> {
        let start = State::default();
        let (mut expected, mut state) = (&self.initial, &start);
        for (i, raw) in records.into_iter().enumerate() {
            let entry = self.entries.get(i).filter(|e| e.bytes == raw).ok_or(Mismatch::Position(i + 1))?;
            (expected, state) = (&entry.head, &entry.state);
        }
        if expected != head {
            return Err(Mismatch::Head);
        }
        self.plan.reconcile(state, outputs).map_err(|_| Mismatch::Outputs)
    }
}
