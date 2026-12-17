//! Prepare the one valid sequence for a fixed plan with all-or-nothing
//! acknowledgements. Use it to audit historical prefixes or follow a
//! conditional append store. The host owns consensus and publication.
use super::{Error, Input, Inventory, Item, Plan, State, Status};
use crate::{journal::{sequence::{Cursor, Sequence}, Head}, At, Rule};
pub use crate::journal::sequence::Mismatch;
use std::ops::Range;

/// A trusted adapter supplies the canonical encoding. Request ranges
/// address the ordered input used to construct the plan.
pub enum Record<'a> {
    Issue(Range<usize>),
    Acknowledge(&'a Inventory),
}

pub struct Chain {
    plan: Plan,
    cursor: Cursor<State>,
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
        let mut state = State::default();
        let mut sequence = Sequence::new(header, state.clone());
        let mut effects = Vec::new();
        while state.acknowledged < plan.items.len() {
            let input = plan.next_input(&state)?;
            let row = match &input {
                Input::Issue(items) => Record::Issue(state.issued..state.issued + items.len()),
                Input::Acknowledge(outputs) => Record::Acknowledge(outputs),
            };
            let head = sequence.end();
            let offset = head.next;
            let bytes = encode(offset as usize + 1, &head.sha256, row)
                .filter(|b| !b.is_empty()).ok_or(Error::InvalidPlan)?;
            effects.clear();
            plan.transition(&mut state, At { offset, run: 0 }, &input, &mut effects)?;
            sequence.push(bytes, state.clone());
        }
        Ok(Self { plan, cursor: sequence.follow() })
    }

    /// An audit always begins at the header, regardless of the live cursor.
    pub fn check<'a>(
        &self, records: impl IntoIterator<Item = &'a [u8]>, head: &str, outputs: &Inventory,
    ) -> Result<Vec<Status>, Mismatch> {
        let state = self.cursor.check(records, head)?;
        self.plan.reconcile(state, outputs).map_err(|_| Mismatch::Outputs)
    }

    /// Send this proposal to the conditional store. Observations cover
    /// exactly the outstanding group and are mandatory for acknowledgement.
    pub fn propose(&self, observed: Option<&Inventory>) -> Result<&[u8], Error> {
        let state = self.cursor.state();
        match observed {
            Some(outputs) => self.plan.acknowledge(state, outputs)?,
            None => { self.plan.issue(state)?; }
        }
        self.cursor.preview().ok_or(Error::InvalidState)
    }

    pub fn accept<'a>(&mut self, committed: impl IntoIterator<Item = &'a [u8]>) -> Result<(), Mismatch> {
        self.cursor.accept(committed)
    }

    pub fn head(&self) -> &Head {
        self.cursor.head()
    }

    pub fn records(&self) -> impl ExactSizeIterator<Item = &[u8]> {
        self.cursor.records()
    }

    pub fn delivered(&self) -> &[Item] {
        &self.plan.items[..self.cursor.state().acknowledged]
    }

    pub fn pending(&self) -> &[Item] {
        let state = self.cursor.state();
        &self.plan.items[state.acknowledged..state.issued]
    }

    /// Indices in the original plan. A visible but unacknowledged item
    /// stays pending, yet requires no new publication.
    pub fn missing(&self, outputs: &Inventory) -> Result<Vec<usize>, Error> {
        let mut indices = Vec::new();
        self.plan.inventory(self.cursor.state(), outputs, |i| indices.push(i))?;
        Ok(indices)
    }

    /// Supply the exact proposal sent before the interruption, if any,
    /// and the entire inventory observed after the fenced read.
    pub fn resolve<'a>(
        &mut self, attempted: Option<&[u8]>, suffix: impl IntoIterator<Item = &'a [u8]>,
        end: &Head, outputs: &Inventory,
    ) -> Result<bool, Mismatch> {
        self.cursor.resolve(attempted, suffix, end, |s| self.plan.inventory(s, outputs, |_| {}).is_ok())
    }
}
