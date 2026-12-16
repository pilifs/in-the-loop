//! Re-evaluate one fixed-position input on an immutable tape. Every event
//! can read only its slot, the fixed rule and its original coordinates.
use super::{At, Event, Owner, ReplayError, Rule};

struct Link<'a, I> {
    event: &'a Event<I>,
    next: usize,
}

#[derive(Clone, Copy)]
struct Chain {
    first: usize,
    len: usize,
}

/// A borrowed index, built in one reverse pass. No input, decision or
/// state is copied at construction. Use a separate index for new routing,
/// a different rule, insertions or removals.
pub struct ReplayIndex<'a, R: Rule> {
    rule: &'a R,
    start: Option<&'a [R::State]>,
    first: u64,
    rows: Vec<Link<'a, R::Input>>,
    slots: Vec<Chain>,
}

/// The final state of the edited slot. Other slots retain their baseline
/// states. The count includes rebuilding this slot up to the edit.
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
        let mut rows: Vec<_> = events.map(|event| Link { event, next: 0 }).collect();
        let mut slots = vec![Chain { first: rows.len(), len: 0 }; owner.states.len()];
        for (i, row) in rows.iter_mut().enumerate().rev() {
            let chain = &mut slots[row.event.run as usize];
            row.next = chain.first;
            chain.first = i;
            chain.len += 1;
        }
        Self { rule: &owner.rule, start, first, rows, slots }
    }

    fn position(&self, offset: u64) -> Option<(usize, u32)> {
        let i = usize::try_from(offset.checked_sub(self.first)?).ok()?;
        Some((i, self.rows.get(i)?.event.run))
    }

    /// Exact number of transitions needed for this edit, in constant time.
    pub fn work(&self, offset: u64) -> Option<usize> {
        let (_, run) = self.position(offset)?;
        Some(self.slots[run as usize].len)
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
        let (target, run) = self.position(offset)?;
        let slot = run as usize;
        let mut state = self.start.map_or_else(R::State::default, |states| states[slot].clone());
        let chain = self.slots[slot];
        let mut current = chain.first;
        let mut effects = Vec::new();
        while let Some(row) = self.rows.get(current) {
            let at = At { offset: self.first + current as u64, run };
            let input = if current == target { replacement } else { &row.event.input };
            effects.clear();
            let decision = self.rule.transition(&mut state, at, input, &mut effects);
            if current >= target {
                observe(at, decision, &effects);
            }
            current = row.next;
        }
        Some(Edited { run, state, replayed: chain.len })
    }
}
