//! Delivery of a fixed ordered plan to a content-addressed sink. An issue
//! produces requests. A separate input confirms the batch. After a lost
//! acknowledgement, inspect the sink before deciding whether to retry.
pub mod chain;
pub mod experiment;

use crate::{At, Rule};
use crate::journal::{Conditional, Head, Identity, Journal, Recovered};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};
use std::ops::Range;
use std::sync::Arc;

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
    #[serde(serialize_with = "serialize_items")]
    items: Arc<[Item]>,
}

// Clones share the immutable plan. The wire format stays a flat array.
fn serialize_items<S: serde::Serializer>(items: &[Item], serializer: S) -> Result<S::Ok, S::Error> {
    items.serialize(serializer)
}

impl Plan {
    pub fn new(width: usize, items: Vec<Item>) -> Result<Self, Error> {
        let mut keys = BTreeSet::new();
        if width == 0 || items.is_empty() || items.iter().any(|Item(id, value)| {
            id.is_empty() || value.is_empty() || !keys.insert(id)
        }) {
            return Err(Error::InvalidPlan);
        }
        Ok(Self { width, items: items.into() })
    }

    fn check(&self, state: &State) -> Result<(), Error> {
        let end = state.acknowledged.saturating_add(self.width).min(self.items.len());
        if state.acknowledged > self.items.len()
            || (state.acknowledged != self.items.len() && !state.acknowledged.is_multiple_of(self.width))
            || (state.issued != state.acknowledged && state.issued != end)
        {
            return Err(Error::InvalidState);
        }
        Ok(())
    }

    /// Check only the issued prefix. An unsolicited output is detected
    /// by the count because plan keys and inventory keys are unique.
    /// A live follower needs no status vector for future requests.
    fn inventory(
        &self, state: &State, inventory: &Inventory, mut missing: impl FnMut(usize),
    ) -> Result<(), Error> {
        self.check(state)?;
        let mut seen = 0;
        for (i, Item(key, digest)) in self.items[..state.issued].iter().enumerate() {
            match inventory.get(key) {
                Some(found) if found == digest => seen += 1,
                None if i >= state.acknowledged => missing(i),
                _ => return Err(Error::MissingOrConflictingOutput),
            }
        }
        if inventory.len() != seen {
            return Err(Error::UnsolicitedOutput);
        }
        Ok(())
    }

    /// Require all acknowledged outputs and permit any matching subset of
    /// the outstanding batch. An absent output does not prove non-execution.
    fn reconcile(&self, state: &State, inventory: &Inventory) -> Result<Vec<Status>, Error> {
        let mut statuses = vec![Status::Visible; self.items.len()];
        self.inventory(state, inventory, |i| statuses[i] = Status::Pending)?;
        statuses[..state.acknowledged].fill(Status::Acknowledged);
        statuses[state.issued..].fill(Status::Unrequested);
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
                let range = self.issue(state)?;
                if batch != &self.items[range.clone()] {
                    return Err(Error::UnexpectedBatch);
                }
                effects.extend_from_slice(batch);
                state.issued = range.end;
            }
            Input::Acknowledge(outputs) => {
                self.acknowledge(state, outputs)?;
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

/// A proposed event still needs its own commit. A missing output is safe
/// to restore only for a deterministic, inspectable, idempotent sink.
#[derive(Debug, PartialEq, Eq)]
pub enum Action<'a> {
    Propose(Input),
    Missing(Vec<&'a Item>),
    Complete,
}

impl Plan {
    /// The imported v1 log contains only successful alternating events.
    /// Never use an unchecked event count in place of replay.
    fn prefix(&self, accepted: usize) -> Result<State, Error> {
        let batches = self.items.len().div_ceil(self.width);
        if accepted.div_ceil(2) > batches {
            return Err(Error::InvalidState);
        }
        let count = |n: usize| n.saturating_mul(self.width).min(self.items.len());
        Ok(State { acknowledged: count(accepted / 2), issued: count(accepted.div_ceil(2)) })
    }

    /// Check the next proposal for an already verified single-slot prefix.
    /// Return the next request range or None for an exact acknowledgement.
    pub fn proposal(&self, accepted: usize, observed: Option<&Inventory>) -> Result<Option<Range<usize>>, Error> {
        let state = self.prefix(accepted)?;
        match observed {
            Some(outputs) => self.acknowledge(&state, outputs).map(|()| None),
            None => self.issue(&state).map(Some),
        }
    }

    fn acknowledge(&self, state: &State, outputs: &Inventory) -> Result<(), Error> {
        let pending = &self.items[state.acknowledged..state.issued];
        if pending.is_empty() || outputs.len() != pending.len()
            || pending.iter().any(|Item(id, value)| outputs.get(id) != Some(value))
        {
            return Err(Error::UnexpectedAcknowledgement);
        }
        Ok(())
    }

    fn issue(&self, state: &State) -> Result<Range<usize>, Error> {
        if state.issued == self.items.len() || state.acknowledged != state.issued {
            return Err(Error::UnexpectedBatch);
        }
        let end = state.issued.saturating_add(self.width).min(self.items.len());
        Ok(state.issued..end)
    }

    // Construct the unique admissible proposal, assuming all outstanding
    // outputs are visible. Only next_action may assert that assumption
    // against an actual inventory.
    fn next_input(&self, state: &State) -> Result<Input, Error> {
        if state.acknowledged == state.issued {
            return Ok(Input::Issue(self.items[self.issue(state)?].to_vec()));
        }
        let items = &self.items[state.acknowledged..state.issued];
        let outputs = items.iter().map(|Item(k, v)| (k.clone(), v.clone())).collect();
        Ok(Input::Acknowledge(outputs))
    }

    pub fn inspect(&self, accepted: usize, inventory: &Inventory) -> Result<(), Error> {
        self.inventory(&self.prefix(accepted)?, inventory, |_| {})
    }
}

impl crate::Owner<Plan> {
    /// The v1 delivery projection has a single slot and admits exactly
    /// one successful transition per position. A refusal occupies an
    /// offset without increasing progress, so it cannot pass this check.
    pub fn delivery_position(&self, accepted: usize) -> Result<(usize, usize), Error> {
        let expected = self.rule.prefix(accepted)?;
        if self.states.len() != 1 || self.next_offset() != accepted as u64 || self.state(0) != Some(&expected) {
            return Err(Error::InvalidState);
        }
        Ok((expected.acknowledged, expected.issued))
    }

    /// Prepare the next delivery event. An acknowledgement must carry
    /// the actual observations of every output in the pending group.
    pub fn delivery_input(&self, run: u32, observed: Option<Inventory>) -> Result<Input, Error> {
        let state = self.state(run).ok_or(Error::InvalidState)?;
        self.rule.check(state)?;
        match observed {
            Some(outputs) => {
                self.rule.acknowledge(state, &outputs)?;
                Ok(Input::Acknowledge(outputs))
            }
            None => Ok(Input::Issue(self.rule.items[self.rule.issue(state)?].to_vec())),
        }
    }

    /// Check the complete inventory before proposing any new work.
    /// Use only with a committed owner when resolving delivery.
    pub fn next_action(&self, run: u32, inventory: &Inventory) -> Result<Action<'_>, Error> {
        let states = self.reconcile(run, inventory)?;
        let state = self.state(run).ok_or(Error::InvalidState)?;
        if state.acknowledged == self.rule.items.len() {
            return Ok(Action::Complete);
        }
        let scope = state.acknowledged..state.issued;
        let items = &self.rule.items[scope.clone()];
        let missing: Vec<_> = items.iter().zip(&states[scope])
            .filter_map(|(item, status)| (*status == Status::Pending).then_some(item)).collect();
        if missing.is_empty() {
            return self.rule.next_input(state).map(Action::Propose);
        }
        Ok(Action::Missing(missing))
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

impl crate::journal::SingleFlight for Plan {
    fn settles(input: &Input, decision: &Self::Decision) -> bool {
        matches!(input, Input::Acknowledge(_)) && decision.is_ok()
    }
}

impl<W: AsRef<crate::Owner<Plan>>> Recovered<Plan, W> {
    /// Return only the missing committed effects after checking every
    /// observed output. Each slot needs its own independent inventory.
    pub fn missing(&self, run: u32, inventory: &Inventory)
        -> Result<Vec<(crate::journal::EffectId<'_>, &Item)>, Error>
    {
        let owner = self.owner();
        let state = owner.state(run).ok_or(Error::InvalidState)?;
        owner.rule.inventory(state, inventory, |_| {})?;
        let range = state.acknowledged..state.issued;
        if !self.requests(run).map(|(_, item)| item).eq(&owner.rule.items[range]) {
            return Err(Error::InvalidState);
        }
        // Materialize only the holes. A small in-flight batch should
        // not allocate a status vector for the entire future plan.
        Ok(self.requests(run).filter(|(_, item)| !inventory.contains_key(&item.0))
            .collect())
    }
}

impl Recovered<Plan, Journal<Plan, Conditional<Plan>>> {
    /// Reproduce a committed one-event-per-frame prefix independently of
    /// any checkpoint used on restart. Verify the inventory and both the
    /// payload head and the transport's whole-frame head before returning
    /// the inputs. An in-flight proposal contributes nothing to this view.
    /// This checks the supplied commitments, not the availability of the
    /// original bytes. Audit those separately against the store.
    pub fn delivery_events(
        &self, id: Identity, remote: &Head, outputs: &Inventory,
    ) -> std::io::Result<Vec<crate::Event<Input>>> {
        use crate::journal::{sha256_hex, Store};
        use std::io::{self, ErrorKind};

        // Only the final transport checksum is needed. Earlier payloads
        // contribute through the normal frame links.
        struct Last<'a>(&'a mut Vec<u8>);
        impl Store for Last<'_> {
            fn persist(&mut self, frame: &[u8]) -> io::Result<()> {
                self.0.clear();
                self.0.extend_from_slice(frame);
                Ok(())
            }
        }

        let invalid = || io::Error::new(ErrorKind::InvalidData, "delivery projection differs");
        let count = usize::try_from(remote.next).map_err(|_| invalid())?;
        self.owner().delivery_position(count).map_err(|_| invalid())?;
        self.missing(0, outputs).map_err(|_| invalid())?;
        if id.slots != 1 { return Err(invalid()); }
        let mut last = Vec::new();
        let plan = &self.owner().rule;
        let mut log = Journal::create(Last(&mut last), id, plan.clone())?.track_pending()?;
        let mut events = Vec::with_capacity(count);
        for offset in 0..remote.next {
            let input = plan.next_input(log.owner().state(0).ok_or_else(invalid)?).map_err(|_| invalid())?;
            let event = crate::Event { run: 0, input };
            let (next, decisions) = log.commit(offset, std::slice::from_ref(&event))?;
            if decisions != [Ok(())] { return Err(invalid()); }
            log = next;
            events.push(event);
        }
        if self.head() != log.head() || self.committed_bytes() != log.committed_bytes()
            || !self.requests(0).eq(log.requests(0)) || sha256_hex(&last) != remote.sha256
        {
            return Err(invalid());
        }
        Ok(events)
    }
}
