//! Delivery of a fixed ordered plan to a content-addressed sink. An issue
//! produces requests. A separate input confirms the batch. After a lost
//! acknowledgement, inspect the sink before deciding whether to retry.
use crate::{At, Rule};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};

/// Stable effect key and exact output commitment, independent of grouping.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Item(pub String, pub String);

pub type Inventory = BTreeMap<String, String>;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Input {
    Issue(Vec<Item>),
    Acknowledge(Inventory),
}

#[derive(Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct State {
    acknowledged: usize,
    issued: usize,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub enum Error {
    InvalidPlan,
    InvalidState,
    UnexpectedBatch,
    UnexpectedAcknowledgement,
    MissingOrConflictingOutput,
    UnsolicitedOutput,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub enum Status {
    Unrequested,
    Pending,
    Visible,
    Acknowledged,
}

#[derive(Clone, Serialize)]
pub struct Plan {
    width: usize,
    items: Vec<Item>,
}

impl Plan {
    pub fn new(width: usize, items: Vec<Item>) -> Result<Self, Error> {
        let mut keys = BTreeSet::new();
        if width == 0 || items.is_empty() || items.iter().any(|Item(id, value)| {
            id.is_empty() || value.is_empty() || !keys.insert(id)
        }) {
            return Err(Error::InvalidPlan);
        }
        Ok(Self { width, items })
    }

    fn check(&self, state: &State) -> Result<(), Error> {
        let end = state.acknowledged.saturating_add(self.width).min(self.items.len());
        if state.acknowledged > self.items.len()
            || (state.acknowledged != self.items.len() && state.acknowledged % self.width != 0)
            || (state.issued != state.acknowledged && state.issued != end)
        {
            return Err(Error::InvalidState);
        }
        Ok(())
    }

    /// Require all acknowledged outputs and permit any matching subset of
    /// the outstanding batch. An absent output does not prove non-execution.
    fn reconcile(&self, state: &State, inventory: &Inventory) -> Result<Vec<Status>, Error> {
        self.check(state)?;
        let mut seen = 0;
        let mut statuses = Vec::with_capacity(self.items.len());
        for (i, Item(key, digest)) in self.items.iter().enumerate() {
            statuses.push(if i >= state.issued {
                Status::Unrequested
            } else if let Some(found) = inventory.get(key) {
                if found != digest {
                    return Err(Error::MissingOrConflictingOutput);
                }
                seen += 1;
                if i < state.acknowledged { Status::Acknowledged } else { Status::Visible }
            } else if i < state.acknowledged {
                return Err(Error::MissingOrConflictingOutput);
            } else {
                Status::Pending
            });
        }
        if inventory.len() != seen {
            return Err(Error::UnsolicitedOutput);
        }
        Ok(statuses)
    }
}

impl Rule for Plan {
    type Input = Input;
    type Effect = Item;
    type State = State;
    type Decision = Result<(), Error>;

    fn transition(
        &self, state: &mut State, _: At, input: &Input, effects: &mut Vec<Item>,
    ) -> Self::Decision {
        self.check(state)?;
        match input {
            Input::Issue(batch) => {
                let end = state.issued.saturating_add(self.width).min(self.items.len());
                if state.acknowledged != state.issued || batch.is_empty()
                    || batch != &self.items[state.issued..end]
                {
                    return Err(Error::UnexpectedBatch);
                }
                effects.extend_from_slice(batch);
                state.issued = end;
            }
            Input::Acknowledge(outputs) => {
                let pending = &self.items[state.acknowledged..state.issued];
                if pending.is_empty() || outputs.len() != pending.len()
                    || pending.iter().any(|Item(id, value)| outputs.get(id) != Some(value))
                {
                    return Err(Error::UnexpectedAcknowledgement);
                }
                state.acknowledged = state.issued;
            }
        }
        Ok(())
    }
}

impl crate::Owner<Plan> {
    /// Look up both the ordered plan and the state on the same owner.
    /// Equal counts alone cannot bind a state to a different set of keys.
    pub fn reconcile(&self, run: u32, inventory: &Inventory) -> Result<Vec<Status>, Error> {
        self.rule.reconcile(self.state(run).ok_or(Error::InvalidState)?, inventory)
    }
}

/// Check a complete imported prefix before returning any statuses.
/// The importer verifies the original framing, order and chain. Stop on
/// the first invalid transition even if later events could repair it.
pub fn verify(plan: Plan, events: Vec<Input>, inventory: &Inventory) -> Result<Vec<Status>, Error> {
    let mut owner = crate::Owner::new(plan, 1);
    for input in events {
        let mut outcome = Ok(());
        owner.replay(owner.next_offset(), &[crate::Event { run: 0, input }], |_, d, _| {
            outcome = d;
        }).map_err(|_| Error::InvalidState)?;
        outcome?;
    }
    owner.reconcile(0, inventory)
}
