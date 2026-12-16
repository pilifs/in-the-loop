//! Recover outstanding effects without retaining all past inputs or requests.
use super::{invalid, requests, At, EffectId, Group, Head, Identity, Journal, JournalRule, Owner, Projection, Reopen};
use std::collections::BTreeMap;
use std::io;
use std::path::Path;

/// A slot issues at most one group of effects at a time. One subsequent
/// decision settles that entire group. Refusals must never count as a
/// settlement. The rule validates the observation against the request.
pub trait SingleFlight: JournalRule {
    fn settles(input: &Self::Input, decision: &Self::Decision) -> bool;
}

struct Issued<E> {
    batch: String,
    at: At,
    effects: Vec<E>,
}

pub(super) struct Pending<E>(BTreeMap<u32, Issued<E>>);

impl<E> Default for Pending<E> {
    fn default() -> Self {
        Self(BTreeMap::new())
    }
}

impl<R: SingleFlight> Projection<R> for Pending<R::Effect> {
    fn retain(&mut self, (events, group): Group<R>) -> io::Result<()> {
        for (event, receipt) in events.into_iter().zip(group.receipts) {
            let at = receipt.at;
            if R::settles(&event.input, &receipt.decision) && self.0.remove(&at.run).is_none() {
                return Err(invalid(format!("unmatched settlement at offset {}", at.offset)));
            }
            if !receipt.effects.is_empty() {
                let issued = Issued { batch: group.head.sha256.clone(), at, effects: receipt.effects };
                if self.0.insert(at.run, issued).is_some() {
                    return Err(invalid(format!("overlapping requests at offset {}", at.offset)));
                }
            }
        }
        Ok(())
    }
}

/// The writer stays at the verified head for as long as the view exists.
/// No effects are dispatched. Even an unsettled effect may have reached
/// its sink. Check the independent inventory before deciding what to do.
pub struct Recovered<R: SingleFlight, W = Journal<R>> {
    writer: W,
    pending: Pending<R::Effect>,
}

impl<R: SingleFlight, W: AsRef<Owner<R>>> Recovered<R, W> {
    pub(super) fn new(writer: W, pending: Pending<R::Effect>) -> Self {
        Self { writer, pending }
    }

    pub fn owner(&self) -> &Owner<R> {
        self.writer.as_ref()
    }

    /// Slots with outstanding effects in ascending slot order.
    pub fn slots(&self) -> impl ExactSizeIterator<Item = u32> + '_ {
        self.pending.0.keys().copied()
    }

    /// Original committed positions, including ordinals of visible outputs.
    pub fn requests(&self, run: u32) -> impl Iterator<Item = (EffectId<'_>, &R::Effect)> {
        self.pending.0.get(&run).into_iter()
            .flat_map(|row| requests(&row.batch, row.at, &row.effects))
    }

    /// Consume the view before admitting more inputs.
    pub fn into_writer(self) -> W {
        self.writer
    }
}

impl<R: JournalRule, S> AsRef<Owner<R>> for Journal<R, S> {
    fn as_ref(&self) -> &Owner<R> {
        self.owner()
    }
}

impl<R: SingleFlight> Journal<R> {
    /// Resume a locked local journal and recover unsettled requests in
    /// the same pass. Snapshots lack the issuing frame's effect IDs.
    pub fn resume_pending(
        path: impl AsRef<Path>, id: Identity, rule: R, pin: &Head,
    ) -> io::Result<Recovered<R>> {
        let mut pending = Pending::default();
        let (writer, _) = Self::reopen(path, id, rule, pin, Reopen::Project(&mut pending))?;
        Ok(Recovered::new(writer, pending))
    }
}
