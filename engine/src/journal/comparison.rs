//! Reapply a single changed input in the complete verified context.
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
    fn replay_edit(
        &self,
        offset: u64,
        prefix: impl FnOnce(u64) -> io::Result<Owner<R>>,
        input: R::Input,
        mut observe: impl FnMut(Comparison<'_, R>),
    ) -> io::Result<Owner<R>> {
        if offset >= self.head.next {
            return Err(invalid("edit outside verified history"));
        }
        let mut owner = prefix(offset)?;
        let mut replacement = Some(input);
        for (event, recorded, head) in self.suffix(offset)? {
            let change = replacement.take().map(|input| Event { run: event.run, input });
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
        self.replay_edit(offset, |n| self.prefix(n), input, observe)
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
        self.replay_edit(offset, |n| self.prefix(n), input, observe)
    }
}
