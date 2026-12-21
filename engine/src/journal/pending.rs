//! Recover outstanding effects without retaining all past inputs or requests.
use super::{
    invalid, requests, At, Committed, EffectId, Event, Group, Head, Identity, Journal,
    JournalRule, Owner, Projection, Reopen, Store,
};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use std::io;
use std::path::Path;

/// A slot issues at most one group of effects at a time. One subsequent
/// decision settles that entire group. Refusals must never count as a
/// settlement. The rule validates the observation against the request.
pub trait SingleFlight: JournalRule {
    fn settles(input: &Self::Input, decision: &Self::Decision) -> bool;
}

#[derive(Serialize, Deserialize, PartialEq)]
struct Issued<E> {
    batch: String,
    run: u32,
    offset: u64,
    effects: Vec<E>,
}

// An empty change retains any existing request. A settlement can also
// issue the next group, replacing the old one under its new identity.
pub(super) struct Change<E> {
    run: u32,
    issued: Option<Issued<E>>,
}

impl<E> Issued<E> {
    fn requests(&self) -> impl Iterator<Item = (EffectId<'_>, &E)> {
        requests(&self.batch, At { run: self.run, offset: self.offset }, &self.effects)
    }
}

#[cfg(feature = "series")]
impl<E> Change<E> {
    pub(super) fn open(&self) -> bool {
        self.issued.is_some()
    }

    pub(super) fn requests(&self) -> impl Iterator<Item = (EffectId<'_>, &E)> {
        self.issued.iter().flat_map(Issued::requests)
    }
}

pub(super) struct Pending<E>(BTreeMap<u32, Issued<E>>);

impl<E> Default for Pending<E> {
    fn default() -> Self {
        Self(BTreeMap::new())
    }
}

impl<R: SingleFlight> Projection<R> for Pending<R::Effect> {
    fn retain(&mut self, (events, group): Group<R>) -> io::Result<()> {
        self.apply(&events, group, |_| {})
    }
}

impl<E> Pending<E> {
    pub(super) fn observe<R: SingleFlight<Effect = E>>(
        &mut self, input: &R::Input, receipt: super::Receipt<R>, batch: impl FnOnce() -> String,
    ) -> io::Result<R::Decision> {
        let (decision, change) = self.prepare::<R>(input, receipt, batch)?;
        self.install(change);
        Ok(decision)
    }

    pub(super) fn prepare<R: SingleFlight<Effect = E>>(
        &self, input: &R::Input, receipt: super::Receipt<R>, batch: impl FnOnce() -> String,
    ) -> io::Result<(R::Decision, Option<Change<E>>)> {
        Self::change::<R>(input, receipt, batch, |run| self.0.contains_key(&run))
    }

    pub(super) fn change<R: SingleFlight<Effect = E>>(
        input: &R::Input, receipt: super::Receipt<R>, batch: impl FnOnce() -> String,
        outstanding: impl FnOnce(u32) -> bool,
    ) -> io::Result<(R::Decision, Option<Change<E>>)> {
        let super::Receipt { at, decision, effects } = receipt;
        let settles = R::settles(input, &decision);
        if !settles && effects.is_empty() {
            return Ok((decision, None));
        }
        if outstanding(at.run) != settles {
            let why = if settles { "unmatched settlement" } else { "overlapping requests" };
            return Err(invalid(format!("{why} at offset {}", at.offset)));
        }
        let issued = (!effects.is_empty()).then(|| Issued {
            batch: batch(), run: at.run, offset: at.offset, effects,
        });
        Ok((decision, Some(Change { run: at.run, issued })))
    }

    // A later event on a touched slot observes earlier changes within
    // this batch, including removals. Keep only the final change per slot.
    pub(super) fn stage<R: SingleFlight<Effect = E>>(
        &self, events: &[Event<R::Input>], group: Committed<R>,
    ) -> io::Result<(Vec<R::Decision>, Vec<Change<E>>)> {
        let mut decisions = Vec::with_capacity(events.len());
        let mut changes = BTreeMap::<u32, Change<E>>::new();
        for (event, receipt) in events.iter().zip(group.receipts) {
            let (decision, change) = Self::change::<R>(
                &event.input, receipt, || group.head.sha256.clone(), |run| match changes.get(&run) {
                    Some(change) => change.issued.is_some(),
                    None => self.0.contains_key(&run),
                },
            )?;
            if let Some(change) = change {
                changes.insert(change.run, change);
            }
            decisions.push(decision);
        }
        Ok((decisions, changes.into_values().collect()))
    }

    pub(super) fn install(&mut self, change: Option<Change<E>>) {
        if let Some(Change { run, issued }) = change {
            if let Some(row) = issued {
                self.0.insert(run, row);
            } else {
                self.0.remove(&run);
            }
        }
    }

    fn apply<R: SingleFlight<Effect = E>>(
        &mut self, events: &[Event<R::Input>], group: Committed<R>, mut record: impl FnMut(R::Decision),
    ) -> io::Result<()> {
        for (event, receipt) in events.iter().zip(group.receipts) {
            record(self.observe::<R>(&event.input, receipt, || group.head.sha256.clone())?);
        }
        Ok(())
    }

    pub(super) fn advance<R: SingleFlight<Effect = E>>(
        &mut self, events: &[Event<R::Input>], group: Committed<R>,
    ) -> io::Result<Vec<R::Decision>> {
        let mut decisions = Vec::with_capacity(events.len());
        self.apply(events, group, |decision| decisions.push(decision))?;
        Ok(decisions)
    }
}

/// A local writer stays locked while this view exists. External feeds and
/// simulations are projections and have no such lock.
/// No effects are dispatched. Even an unsettled effect may have reached
/// its sink. Check the independent inventory before deciding what to do.
pub struct Recovered<R: SingleFlight, W = Journal<R>> {
    pub(super) writer: W,
    pub(super) pending: Pending<R::Effect>,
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
        self.pending.0.get(&run).into_iter().flat_map(Issued::requests)
    }

    /// Stop tracking requests and recover the underlying writer or feed.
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
    /// the same pass without trusting a snapshot.
    pub fn resume_pending(
        path: impl AsRef<Path>, id: Identity, rule: R, pin: &Head,
    ) -> io::Result<Recovered<R>> {
        let mut pending = Pending::default();
        let (writer, _) = Self::reopen(path, id, rule, pin, Reopen::Project(&mut pending, None))?;
        Ok(Recovered::new(writer, pending))
    }

    /// Resolve at most one uncertain group while rebuilding outstanding
    /// requests in the same pass. As in [Self::resolve], the caller must
    /// supply the prior commitment and the exact attempted inputs. Only
    /// unsettled effects survive. The returned writer holds the file lock.
    pub fn resolve_pending(
        path: impl AsRef<Path>, id: Identity, rule: R, previous: &Head, attempted: &[Event<R::Input>],
    ) -> io::Result<(Recovered<R>, Option<Vec<R::Decision>>)> {
        let mut pending = Pending::default();
        let mode = Reopen::Project(&mut pending, Some(attempted));
        let (writer, group) = Self::reopen(path, id, rule, previous, mode)?;
        let decisions = group.map(|g| pending.advance(attempted, g)).transpose()?;
        Ok((Recovered::new(writer, pending), decisions))
    }
}

impl<R: SingleFlight, S> Journal<R, S> {
    /// Start tracking before the first input. For a nonempty journal
    /// recover the original issues with [Journal::resume_pending].
    pub fn track_pending(self) -> io::Result<Recovered<R, Self>> {
        if self.head.next != 0 {
            return Err(invalid("cannot start tracking after the first input"));
        }
        Ok(Recovered::new(self, Pending::default()))
    }
}

impl<R: SingleFlight, S: Store> Recovered<R, Journal<R, S>> {
    pub fn head(&self) -> &Head {
        self.writer.head()
    }

    /// Commit and advance the projection in input order. Only unsettled
    /// effects survive the group. Use [Self::requests] for those effects,
    /// including their original IDs. A failure consumes the writer.
    pub fn commit(
        self, first: u64, events: &[Event<R::Input>],
    ) -> io::Result<(Self, Vec<R::Decision>)> {
        let Self { writer, mut pending } = self;
        let (writer, decisions) = writer.commit_with(first, events, |group| pending.advance(events, group))?;
        Ok((Self::new(writer, pending), decisions))
    }
}

impl<R: SingleFlight, S> Recovered<R, Journal<R, S>> {
    /// The next complete suffix starts at this byte in the journal.
    pub fn committed_bytes(&self) -> u64 {
        self.writer.committed_bytes()
    }

    /// Pin the states and all unsettled groups at the very same cut.
    /// An empty projection is explicit. A plain state snapshot cannot
    /// establish that the writer has nothing outstanding.
    pub fn snapshot(&self, out: impl io::Write) -> io::Result<super::SnapshotPin>
    where
        R::State: serde::de::DeserializeOwned + PartialEq,
        R::Effect: serde::de::DeserializeOwned + PartialEq,
    {
        self.pending.snapshot(&self.writer, out)
    }
}

impl<E: Serialize + serde::de::DeserializeOwned + PartialEq> Pending<E> {
    pub(super) fn snapshot<R: SingleFlight<Effect = E>, S>(
        &self, writer: &Journal<R, S>, out: impl io::Write,
    ) -> io::Result<super::SnapshotPin>
    where
        R::State: serde::de::DeserializeOwned + PartialEq,
    {
        writer.snapshot_with(out, Some(self.0.values()))
    }
}

// State-only readers do not require a decoder for effects.
pub(super) trait RestorePending {
    fn row(&mut self, line: &[u8], slots: u32, next: u64) -> io::Result<()>;
}

impl<E: Serialize + serde::de::DeserializeOwned> RestorePending for Pending<E> {
    fn row(&mut self, line: &[u8], slots: u32, next: u64) -> io::Result<()> {
        let row: Issued<E> = serde_json::from_slice(line)?;
        super::check_encoding(line, &row)?;
        if row.run >= slots || row.offset >= next || row.effects.is_empty()
            || self.0.last_key_value().is_some_and(|(&run, _)| run >= row.run)
            || row.batch.len() != super::HASH_BYTES
            || !row.batch.bytes().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f'))
        {
            return Err(invalid("invalid outstanding effect group"));
        }
        self.0.insert(row.run, row);
        Ok(())
    }
}
