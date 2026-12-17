//! Small edits to a verified prefix. A branch borrows its rule and
//! untouched slots. Only explicit materialization copies the whole table.
use super::{replay, At, Event, Owner, ReplayError, Rule, Slots};
use std::collections::BTreeMap;

pub(super) struct Overlay<'a, S> {
    base: &'a [S],
    touched: BTreeMap<u32, S>,
}

impl<'a, S> Overlay<'a, S> {
    pub(super) fn new(base: &'a [S]) -> Self {
        Self { base, touched: BTreeMap::new() }
    }

    #[cfg(feature = "journal")]
    pub(super) fn changes(self) -> BTreeMap<u32, S> {
        self.touched
    }
}

impl<S: Clone> Slots<S> for Overlay<'_, S> {
    fn len(&self) -> usize { self.base.len() }

    fn slot(&mut self, run: u32) -> &mut S {
        self.touched.entry(run).or_insert_with(|| self.base[run as usize].clone())
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ComparisonError {
    DifferentParent,
    DifferentOffset,
}

impl std::fmt::Display for ComparisonError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::DifferentParent => f.write_str("branches require a shared parent"),
            Self::DifferentOffset => f.write_str("branches end at different offsets"),
        }
    }
}

impl std::error::Error for ComparisonError {}

/// Offline fork of one immutable prefix. Creating or inspecting it clones
/// no state. Replay costs one lookup per event, logarithmic in the number
/// of distinct slots reached by this branch. Clones must be independent.
pub struct Branch<'a, R: Rule> {
    parent: &'a Owner<R>,
    states: Overlay<'a, R::State>,
    next: u64,
    scratch: Vec<R::Effect>,
}

impl<R: Rule> Owner<R> {
    /// Keep this prefix available for other proposals. The first event
    /// on each slot clones just that state. The rule stays pinned.
    pub fn branch(&self) -> Branch<'_, R>
    where
        R::State: Clone,
    {
        Branch {
            parent: self,
            states: Overlay::new(&self.states),
            next: self.next,
            scratch: Vec::new(),
        }
    }
}

impl<R: Rule> Branch<'_, R> {
    pub fn next_offset(&self) -> u64 {
        self.next
    }

    pub fn state(&self, run: u32) -> Option<&R::State> {
        self.states.touched.get(&run).or_else(|| self.states.base.get(run as usize))
    }

    /// Count distinct slots, including those which returned to their old value.
    pub fn touched(&self) -> usize {
        self.states.touched.len()
    }

    /// Compare the final states against the original prefix in slot order.
    /// The caller decides which state fields are observable.
    pub fn touched_states(&self) -> impl ExactSizeIterator<Item = (u32, &R::State, &R::State)> {
        self.states.touched.iter().map(|(&id, state)| (id, &self.states.base[id as usize], state))
    }

    /// Compare final states from two replays of the same length on the
    /// same parent. Visit the sorted union of touched slots, even those
    /// reached only on one side. Missing entries inherit the prefix.
    /// The caller defines state equality and checks inputs and effects
    /// separately. No unrelated state is scanned or copied.
    pub fn compare(
        &self,
        other: &Self,
        mut visit: impl FnMut(u32, &R::State, &R::State),
    ) -> Result<(), ComparisonError> {
        if !std::ptr::eq(self.parent, other.parent) {
            return Err(ComparisonError::DifferentParent);
        }
        if self.next != other.next {
            return Err(ComparisonError::DifferentOffset);
        }
        let mut left = self.states.touched.iter().peekable();
        let mut right = other.states.touched.iter().peekable();
        let base = self.states.base;
        loop {
            let id = match (left.peek(), right.peek()) {
                (Some((&a, _)), Some((&b, _))) => a.min(b),
                (Some((&id, _)), None) | (None, Some((&id, _))) => id,
                (None, None) => break,
            };
            let original = &base[id as usize];
            let a = left.next_if(|(&key, _)| key == id).map_or(original, |(_, state)| state);
            let b = right.next_if(|(&key, _)| key == id).map_or(original, |(_, state)| state);
            visit(id, a, b);
        }
        Ok(())
    }

    /// Use the same offset and whole-batch validation as [Owner::replay].
    /// Observed requests are proposals and carry no commitment to dispatch.
    pub fn replay(
        &mut self,
        first: u64,
        events: &[Event<R::Input>],
        mut observe: impl FnMut(At, R::Decision, &[R::Effect]),
    ) -> Result<(), ReplayError>
    where
        R::State: Clone,
    {
        replay(&self.parent.rule, &mut self.states, &mut self.next, &mut self.scratch,
               first, events, |at, decision, effects| observe(at, decision, effects))
    }

    /// Detach a long-lived candidate, moving touched states and cloning
    /// all remaining slots once. The new owner has no journal or writer.
    pub fn into_owner(self) -> Owner<R>
    where
        R: Clone,
        R::State: Clone,
    {
        let mut touched = self.states.touched.into_iter().peekable();
        let states = self.states.base.iter().enumerate().map(|(i, original)| {
            touched.next_if(|(id, _)| *id as usize == i)
                .map_or_else(|| original.clone(), |(_, state)| state)
        }).collect();
        Owner { rule: self.parent.rule.clone(), states, next: self.next, scratch: self.scratch }
    }
}
