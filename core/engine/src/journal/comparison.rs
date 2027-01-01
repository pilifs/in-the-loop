//! Reapply changed inputs in the complete verified context.
use super::{invalid, Event, Head, History, Owner, Receipt, Rule};
use std::io;

/// An original journal observation and one step on a hypothetical branch.
/// Only the recorded effects belong to the batch header and have effect IDs.
pub struct Comparison<'a, R: Rule> {
    pub head: &'a Head,
    pub recorded: &'a Receipt<R>,
    pub original: &'a R::Input,
    pub proposed: &'a R::Input,
    pub decision: R::Decision,
    pub effects: &'a [R::Effect],
}

impl<R: Rule, Start> History<R, Start> {
    fn replay_edits(
        &self,
        prefix: impl FnOnce(u64) -> io::Result<Owner<R>>,
        edits: Vec<(u64, R::Input)>,
        mut observe: impl FnMut(Comparison<'_, R>),
    ) -> io::Result<Owner<R>> {
        let offset = edits.first().ok_or_else(|| invalid("empty edit set"))?.0;
        if offset < self.first_offset() || edits.last().unwrap().0 >= self.head.next
            || edits.windows(2).any(|pair| pair[0].0 >= pair[1].0)
        {
            return Err(invalid("unordered edit or offset outside verified history"));
        }
        let mut owner = prefix(offset)?;
        let mut replacements = edits.into_iter().peekable();
        for (event, recorded, head) in self.suffix(offset)? {
            let change = replacements.next_if(|(at, _)| *at == recorded.at.offset)
                .map(|(_, input)| Event { run: event.run, input });
            let next = change.as_ref().unwrap_or(event);
            owner.replay(recorded.at.offset, std::slice::from_ref(next), |_, decision, effects| {
                observe(Comparison {
                    head, recorded, original: &event.input, proposed: &next.input, decision, effects,
                });
            }).map_err(|e| invalid(e.to_string()))?;
        }
        Ok(owner)
    }
}

impl<R: Rule + Clone> History<R> {
    /// Change one input at its original slot. Compare the entire suffix
    /// in partition order, including preserved decisions. Only the pinned
    /// rule runs. No replacement effect is committed or dispatched.
    pub fn compare_edit(
        &self, offset: u64, input: R::Input, observe: impl FnMut(Comparison<'_, R>),
    ) -> io::Result<Owner<R>> {
        self.compare_edits(vec![(offset, input)], observe)
    }

    /// Replace inputs at strictly increasing offsets, preserving routing.
    /// Check the nonempty edit set before evaluating the prefix. Visit
    /// every event from the earliest edit, including unaffected slots.
    pub fn compare_edits(
        &self, edits: Vec<(u64, R::Input)>, observe: impl FnMut(Comparison<'_, R>),
    ) -> io::Result<Owner<R>> {
        self.replay_edits(|n| self.prefix(n), edits, observe)
    }
}

impl<R: Rule + Clone> History<R, Owner<R>>
where
    R::State: Clone,
{
    /// Compare one input edit within the verified tail, using the original
    /// offsets and the pinned snapshot state. Earlier inputs are unavailable.
    pub fn compare_edit(
        &self, offset: u64, input: R::Input, observe: impl FnMut(Comparison<'_, R>),
    ) -> io::Result<Owner<R>> {
        self.compare_edits(vec![(offset, input)], observe)
    }

    /// Replay a nonempty set of strictly increasing replacements from the
    /// snapshot. All offsets must be in the verified tail. Visit the whole
    /// suffix from the first edit, preserving original batch identities.
    pub fn compare_edits(
        &self, edits: Vec<(u64, R::Input)>, observe: impl FnMut(Comparison<'_, R>),
    ) -> io::Result<Owner<R>> {
        self.replay_edits(|n| self.prefix(n), edits, observe)
    }
}
