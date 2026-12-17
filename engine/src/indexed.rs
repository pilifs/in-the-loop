//! Re-evaluate fixed-position inputs on an immutable tape. Every event
//! can read only its slot, the fixed rule and its original coordinates.
use super::{At, Event, Owner, ReplayError, Rule};
use std::borrow::Borrow;
use std::cmp::Reverse;
use std::collections::{BinaryHeap, HashSet};

struct Link<E> {
    event: E,
    next: usize,
}

#[derive(Clone, Copy)]
struct Chain {
    first: usize,
    len: usize,
}

// Sorted by (slot, next tape position). There is no per-event or
// per-slot storage cost when the caller declines to retain checkpoints.
struct Checkpoint<S> {
    run: u32,
    suffix: Chain,
    state: S,
}

/// Built in one reverse pass. The index borrows events from an owner or
/// verified journal by default. [ReplayIndex::from_events] takes ownership
/// of a decoded tape. Use a new index for changes to routing, rule or length.
pub struct ReplayIndex<'a, R: Rule, E = &'a Event<<R as Rule>::Input>> {
    rule: &'a R,
    start: Option<&'a [R::State]>,
    first: u64,
    rows: Vec<Link<E>>,
    slots: Vec<Chain>,
    checkpoints: Vec<Checkpoint<R::State>>,
}

/// The final state of one edited slot. Untouched slots retain their baseline
/// states. The count includes rebuilding this slot up to its first edit.
pub struct Edited<S> {
    pub run: u32,
    pub state: S,
    pub replayed: usize,
}

impl<R: Rule> Owner<R> {
    /// Index a proposed suffix after this prefix. Checks the full batch
    /// before indexing. The caller independently establishes its baseline.
    pub fn index<'a>(
        &'a self, first: u64, events: &'a [Event<R::Input>],
    ) -> Result<ReplayIndex<'a, R>, ReplayError> {
        super::validate(self.next, self.states.len(), first, events)?;
        Ok(ReplayIndex::build(self, Some(&self.states), first, events.iter()))
    }
}

impl<'a, R: Rule> ReplayIndex<'a, R> {
    // For verified histories, borrow the final owner's rule and slot count
    // but always seed from the original snapshot or the default state.
    pub(crate) fn build(
        owner: &'a Owner<R>,
        start: Option<&'a [R::State]>,
        first: u64,
        events: impl Iterator<Item = &'a Event<R::Input>>,
    ) -> Self {
        Self::link(&owner.rule, owner.states.len(), start, first, events)
    }
}

impl<'a, R: Rule> ReplayIndex<'a, R, Event<R::Input>> {
    /// Retain a full tape starting at offset zero with default initial states.
    /// Validates coordinates only. Establish the baseline before reusing it.
    pub fn from_events(
        rule: &'a R, slots: usize, events: Vec<Event<R::Input>>,
    ) -> Result<Self, ReplayError> {
        super::validate(0, slots, 0, &events)?;
        Ok(Self::link(rule, slots, None, 0, events.into_iter()))
    }
}

impl<'a, R: Rule, E: Borrow<Event<R::Input>>> ReplayIndex<'a, R, E> {
    fn link(
        rule: &'a R, count: usize, start: Option<&'a [R::State]>, first: u64,
        events: impl Iterator<Item = E>,
    ) -> Self {
        let mut rows: Vec<_> = events.map(|event| Link { event, next: 0 }).collect();
        let mut slots = vec![Chain { first: rows.len(), len: 0 }; count];
        for (i, row) in rows.iter_mut().enumerate().rev() {
            let chain = &mut slots[row.event.borrow().run as usize];
            row.next = chain.first;
            chain.first = i;
            chain.len += 1;
        }
        Self { rule, start, first, rows, slots, checkpoints: Vec::new() }
    }

    fn position(&self, offset: u64) -> Option<usize> {
        usize::try_from(offset.checked_sub(self.first)?).ok().filter(|&i| i < self.rows.len())
    }

    /// Original event at a partition offset, including its fixed routing.
    pub fn event(&self, offset: u64) -> Option<&Event<R::Input>> {
        Some(self.rows[self.position(offset)?].event.borrow())
    }

    /// Rebuild optional in-memory checkpoints on this exact tape. After
    /// every `stride` events of a slot, offer its state before the next
    /// event at that event's original coordinates. Zero clears the cache.
    /// Only slots longer than the stride run, in slot order. No effects
    /// are published. The result is the number of retained state clones.
    ///
    /// Use `keep` to limit memory, especially for growing states. Clones
    /// must be independent and replay deterministic, as for [Owner::fork].
    /// Declining a checkpoint never skips its intervening transitions.
    pub fn checkpoint_every(
        &mut self, stride: usize, mut keep: impl FnMut(At, &R::State) -> bool,
    ) -> usize
    where
        R::State: Clone,
    {
        self.checkpoints = Vec::new();
        if stride == 0 || self.rows.len() <= stride { return 0; }
        let mut effects = Vec::new();
        for (slot, chain) in self.slots.iter().enumerate() {
            if chain.len <= stride { continue; }
            let run = slot as u32;
            let mut state = self.start.map_or_else(R::State::default, |states| states[slot].clone());
            let mut suffix = *chain;
            while suffix.len > stride {
                for _ in 0..stride {
                    let row = &self.rows[suffix.first];
                    let at = At { run, offset: self.first + suffix.first as u64 };
                    effects.clear();
                    self.rule.transition(&mut state, at, &row.event.borrow().input, &mut effects);
                    suffix.first = row.next;
                }
                suffix.len -= stride;
                let next = At { run, offset: self.first + suffix.first as u64 };
                if keep(next, &state) {
                    self.checkpoints.push(Checkpoint { run, suffix, state: state.clone() });
                }
            }
        }
        self.checkpoints.len()
    }

    fn prefix(&self, run: u32, target: usize) -> (Chain, Option<&R::State>) {
        let n = self.checkpoints.partition_point(|p| (p.run, p.suffix.first) <= (run, target));
        if n != 0 {
            let p = &self.checkpoints[n - 1];
            if p.run == run { return (p.suffix, Some(&p.state)); }
        }
        let slot = run as usize;
        (self.slots[slot], self.start.map(|states| &states[slot]))
    }

    /// Exact transitions for a single edit. Constant time without checkpoints,
    /// otherwise logarithmic in the number retained.
    pub fn work(&self, offset: u64) -> Option<usize> {
        let target = self.position(offset)?;
        let run = self.rows[target].event.borrow().run;
        Some(self.prefix(run, target).0.len)
    }

    fn seed(&self, run: u32, target: usize) -> (usize, Edited<R::State>)
    where
        R::State: Clone,
    {
        let (chain, start) = self.prefix(run, target);
        let state = start.cloned().unwrap_or_default();
        (chain.first, Edited { run, state, replayed: chain.len })
    }

    /// Replace one input without changing its routing. Rebuild only this
    /// slot, in original partition order. Observe decisions and proposed
    /// requests on it from the edit through the end. An offset outside
    /// the tape returns None without invoking the rule or observer.
    ///
    /// The caller must ensure all shared context stays inside one slot,
    /// including under the proposed edit. Rebuild the baseline and routing
    /// if that contract changes. No result here is a committed request.
    pub fn edit(
        &self,
        offset: u64,
        replacement: &R::Input,
        mut observe: impl FnMut(At, R::Decision, &[R::Effect]),
    ) -> Option<Edited<R::State>>
    where
        R::State: Clone,
    {
        let target = self.position(offset)?;
        let run = self.rows[target].event.borrow().run;
        let (mut current, mut result) = self.seed(run, target);
        let mut effects = Vec::new();
        while let Some(row) = self.rows.get(current) {
            let at = At { offset: self.first + current as u64, run };
            let input = if current == target { replacement } else { &row.event.borrow().input };
            effects.clear();
            let decision = self.rule.transition(&mut result.state, at, input, &mut effects);
            if current >= target {
                observe(at, decision, &effects);
            }
            current = row.next;
        }
        Some(result)
    }

    /// Apply one coordinated proposal. Offsets must be strictly increasing,
    /// in range and nonempty. Reject the entire set before any transition.
    /// Rebuild each affected slot once and visit its decisions starting at
    /// its first edit, in global partition order. Return one state per slot
    /// in first-edit order. The routing contract of [Self::edit] applies.
    pub fn edits(
        &self,
        edits: &[(u64, &R::Input)],
        mut observe: impl FnMut(At, R::Decision, &[R::Effect]),
    ) -> Option<Vec<Edited<R::State>>>
    where
        R::State: Clone,
    {
        if let &[(offset, input)] = edits {
            return self.edit(offset, input, observe).map(|one| vec![one]);
        }
        self.position(edits.first()?.0)?;
        self.position(edits.last()?.0)?;
        if edits.windows(2).any(|pair| pair[0].0 >= pair[1].0) {
            return None;
        }

        let mut seen = HashSet::new();
        let mut states = Vec::new();
        let mut starts = Vec::new();
        let mut work = 0;
        for &(offset, _) in edits {
            let target = self.position(offset)?;
            let run = self.rows[target].event.borrow().run;
            if seen.insert(run) {
                let (first, state) = self.seed(run, target);
                work += state.replayed;
                states.push(state);
                starts.push((first, offset));
            }
        }
        let mut pending = edits.iter().peekable();
        let mut effects = Vec::new();
        let mut apply = |current: usize, slot: usize, state: &mut Edited<R::State>| {
            let row = &self.rows[current];
            let at = At { offset: self.first + current as u64, run: state.run };
            let input = pending.next_if(|e| e.0 == at.offset)
                .map_or_else(|| &row.event.borrow().input, |&(_, value)| value);
            effects.clear();
            let decision = self.rule.transition(&mut state.state, at, input, &mut effects);
            if at.offset >= starts[slot].1 {
                observe(at, decision, &effects);
            }
        };
        // For broad proposals a linear scan beats a heap merge. Keep the
        // routing table proportional to the touched set even on sparse tapes.
        if work >= self.rows.len().div_ceil(8) && states.len() >= self.slots.len().div_ceil(8) {
            let mut lookup = vec![usize::MAX; self.slots.len()];
            for (slot, state) in states.iter().enumerate() {
                lookup[state.run as usize] = slot;
            }
            let first = starts.iter().map(|&(first, _)| first).min()?;
            for (i, row) in self.rows.iter().enumerate().skip(first) {
                let slot = lookup[row.event.borrow().run as usize];
                if slot != usize::MAX && i >= starts[slot].0 {
                    apply(i, slot, &mut states[slot]);
                }
            }
        } else {
            // Merge one cursor per distinct slot without scanning unrelated rows.
            let mut cursors: BinaryHeap<_> = starts.iter().enumerate()
                .map(|(slot, &(first, _))| Reverse((first, slot))).collect();
            while let Some(mut top) = cursors.peek_mut() {
                let Reverse((current, slot)) = *top;
                apply(current, slot, &mut states[slot]);
                let next = self.rows[current].next;
                if next == self.rows.len() {
                    std::collections::binary_heap::PeekMut::pop(top);
                } else {
                    *top = Reverse((next, slot));
                }
            }
        }
        debug_assert!(pending.next().is_none());
        Some(states)
    }
}
