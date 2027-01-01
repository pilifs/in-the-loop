//! One owner per ordered partition. Live inputs, recorded observations and
//! candidate histories all use the same transition. No dispatcher lives here.
#![forbid(unsafe_code)]

mod branch;
mod indexed;
pub use indexed::{Edited, ReplayIndex};
pub use branch::{Branch, ComparisonError};

#[cfg(feature = "analysis")]
pub mod bindings;
#[cfg(feature = "analysis")]
pub mod budget;
#[cfg(feature = "analysis")]
pub mod canonical;
#[cfg(feature = "analysis")]
pub mod causal;
#[cfg(feature = "analysis")]
pub mod conditional;
#[cfg(feature = "analysis")]
pub mod continuity;
#[cfg(feature = "analysis")]
pub mod cover;
#[cfg(feature = "delivery")]
pub mod delivery;
#[cfg(feature = "graph")]
pub mod dependencies;
#[cfg(feature = "graph")]
pub mod inference;
#[cfg(any(feature = "graph", feature = "journal"))]
pub mod selection;
#[cfg(feature = "analysis")]
pub mod evidence;
#[cfg(feature = "analysis")]
pub mod exchange;
#[cfg(feature = "journal")]
pub mod journal;
#[cfg(feature = "analysis")]
pub mod precedence;
#[cfg(feature = "analysis")]
pub mod resources;
#[cfg(feature = "analysis")]
pub mod revisions;
#[cfg(feature = "series")]
pub mod series;
#[cfg(feature = "analysis")]
pub mod stream;
#[cfg(feature = "factory")]
pub mod timeout;
#[cfg(feature = "factory")]
pub mod turns;

#[cfg(feature = "journal")]
mod digest;
#[cfg(feature = "journal")]
pub use digest::sha256;

#[cfg(feature = "journal")]
/// Encode an existing commitment without hashing it again.
pub fn digest_hex(bytes: [u8; 32]) -> String {
    digest::hex(bytes)
}

/// A slot is a dense, partition-local index. Resolve external names once,
/// before replay, and preserve that mapping with the inputs.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[cfg_attr(feature = "journal", derive(serde::Serialize, serde::Deserialize))]
pub struct Event<I> {
    pub run: u32,
    pub input: I,
}

/// Zero-based offset in the partition, including decisions to do nothing.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct At {
    pub offset: u64,
    pub run: u32,
}

/// A rule owns immutable configuration. All mutable business data belongs
/// in State. Time, randomness, configuration edits and results are inputs.
/// Append requests for outside work to the empty scratch buffer. Never
/// perform them here. The ordinal in the buffer identifies the request
/// within this decision.
pub trait Rule {
    type State: Default;
    type Input;
    type Decision;
    type Effect;

    fn transition(
        &self,
        state: &mut Self::State,
        at: At,
        input: &Self::Input,
        effects: &mut Vec<Self::Effect>,
    ) -> Self::Decision;

    /// Optional. Read one input from the front of the compact JSON its
    /// encoder writes, and say how many bytes that was. A journal asks this
    /// before its general decoder, which reads a history about three times
    /// slower. It encodes what comes back and takes it only when that gives
    /// the bytes on record, and otherwise decodes the line as before: a
    /// reader may return `None` for anything, and a spelling it lets through
    /// that the encoder would not write is caught there. What it must never
    /// return is a value the general decoder refuses from that value's own
    /// encoding: build each field as the decoder does, with the same checks.
    fn read_input(_json: &[u8]) -> Option<(Self::Input, usize)> {
        None
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ReplayError {
    Discontinuity { expected: u64, found: u64 },
    OffsetOverflow,
    UnknownRun(At),
}

impl std::fmt::Display for ReplayError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "invalid event batch: {self:?}")
    }
}

impl std::error::Error for ReplayError {}

/// One sequential writer. There are no queues, locks, allocations per event
/// or dynamic dispatch in the loop itself. State and effect size are up to R.
pub struct Owner<R: Rule> {
    rule: R,
    states: Box<[R::State]>,
    next: u64,
    scratch: Vec<R::Effect>,
}

impl<R: Rule> Owner<R> {
    pub fn new(rule: R, runs: usize) -> Self {
        Self {
            rule,
            states: std::iter::repeat_with(R::State::default).take(runs).collect(),
            next: 0,
            scratch: Vec::with_capacity(1),
        }
    }

    pub fn next_offset(&self) -> u64 {
        self.next
    }

    pub fn state(&self, run: u32) -> Option<&R::State> {
        self.states.get(run as usize)
    }

    /// An in-memory snapshot at a batch boundary. Copy the dense table
    /// once per fork. State clones must be independent. Rules stay pinned.
    /// Model a policy edit at the branch point with an explicit input.
    pub fn fork(&self) -> Self
    where
        R: Clone,
        R::State: Clone,
    {
        Self {
            rule: self.rule.clone(),
            states: self.states.clone(),
            next: self.next,
            scratch: Vec::with_capacity(self.scratch.capacity()),
        }
    }

    /// Apply a contiguous slice. Structural errors leave the owner and
    /// observer untouched. Domain refusals are ordinary decisions.
    /// The observer sees proposed effects for comparison only.
    pub fn replay(
        &mut self,
        first: u64,
        events: &[Event<R::Input>],
        mut observe: impl FnMut(At, R::Decision, &[R::Effect]),
    ) -> Result<(), ReplayError> {
        replay(&self.rule, &mut self.states, &mut self.next, &mut self.scratch,
               first, events, |at, decision, effects| observe(at, decision, effects))
    }
}

// The dense owner and a sparse review differ only in slot access. Keep
// validation, partition order and observable effects on the same path.
trait Slots<S> {
    fn len(&self) -> usize;
    fn slot(&mut self, run: u32) -> &mut S;
}

impl<S> Slots<S> for Box<[S]> {
    fn len(&self) -> usize { self.as_ref().len() }
    fn slot(&mut self, run: u32) -> &mut S { &mut self[run as usize] }
}

#[inline]
fn replay<R: Rule>(
    rule: &R,
    states: &mut impl Slots<R::State>,
    next: &mut u64,
    scratch: &mut Vec<R::Effect>,
    first: u64,
    events: &[Event<R::Input>],
    mut observe: impl FnMut(At, R::Decision, &mut Vec<R::Effect>),
) -> Result<(), ReplayError> {
    validate(*next, states.len(), first, events)?;
    for event in events {
        let at = At { run: event.run, offset: *next };
        let state = states.slot(event.run);
        scratch.clear();
        let decision = rule.transition(state, at, &event.input, scratch);
        *next += 1;
        observe(at, decision, scratch);
    }
    Ok(())
}

#[inline]
fn validate<I>(next: u64, slots: usize, first: u64, events: &[Event<I>]) -> Result<(), ReplayError> {
    if first != next {
        return Err(ReplayError::Discontinuity { expected: next, found: first });
    }
    first.checked_add(events.len() as u64).ok_or(ReplayError::OffsetOverflow)?;
    if let Some(i) = events.iter().position(|e| e.run as usize >= slots) {
        return Err(ReplayError::UnknownRun(At { offset: first + i as u64, run: events[i].run }));
    }
    Ok(())
}
