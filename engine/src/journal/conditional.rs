//! Split a tracked v1 append at the durability boundary. A remote store
//! performs conditional append and fenced reads. It must preserve each
//! frame verbatim and authenticate both the previous and resulting cuts.
use super::{invalid, pending::{Change, Pending}, Checked, Event, Head, Identity, Journal,
            Overlay, Playback, Recovered, Reopen, SingleFlight};
use std::{collections::BTreeMap, io::{self, Read, Seek}};

/// One candidate in flight. This intentionally does not implement
/// [super::Store]. Success requires a separate acknowledgement.
pub struct Conditional<R: SingleFlight> {
    header: Vec<u8>,
    stage: Option<Stage<R>>,
}

struct Stage<R: SingleFlight> {
    head: Head,
    end: u64,
    states: BTreeMap<u32, R::State>,
    decisions: Vec<R::Decision>,
    changes: Vec<Change<R::Effect>>,
}

type Partition<R> = Recovered<R, Journal<R, Conditional<R>>>;

impl<R: SingleFlight> Conditional<R> {
    /// Prepare an empty partition. The host must establish the exact
    /// header at the store before submitting any successor there.
    pub fn new(id: Identity, rule: R) -> io::Result<Partition<R>> {
        Journal::initialize(id, rule, |bytes| {
            Ok(Self { header: bytes.to_vec(), stage: None })
        })?.track_pending()
    }

    /// Rebuild a committed partition, including unresolved requests, from
    /// a complete fenced read. No previous proposal is assumed absent.
    /// Before writing, the host must exclude any competing writer and
    /// resolve or fence any outstanding append from a previous instance.
    pub fn open(
        mut reader: impl Read + Seek, id: Identity, rule: R, pin: &Head,
    ) -> io::Result<Partition<R>> {
        reader.rewind()?;
        let mut pending = Pending::default();
        let (checked, _) = Checked::read(reader, id, rule, pin, Reopen::Project(&mut pending, None))?;
        let mut header = super::header(id, &checked.owner.rule)?;
        if header.seal() != checked.header_sha256 {
            return Err(invalid("conditional journal header changed during recovery"));
        }
        let writer = checked.attach(Self { header: header.0, stage: None });
        Ok(Recovered::new(writer, pending))
    }
}

impl<R: SingleFlight> Partition<R> {
    /// The sealed header frame. Concatenate it with committed proposal
    /// frames in order for ordinary journal replay and offline forks.
    pub fn header(&self) -> &[u8] {
        &self.writer.store.header
    }

    /// Only confirmed groups contribute to the head and snapshot.
    pub fn head(&self) -> &Head {
        self.writer.head()
    }

    /// Build a single atomic group on independent copies of touched slots.
    /// As in [Journal::commit], a rule refusal is a recordable decision.
    /// A failure leaves all committed and staged observations intact.
    pub fn stage(&mut self, first: u64, events: &[Event<R::Input>]) -> io::Result<()>
    where
        R::State: Clone,
    {
        let writer = &mut self.writer;
        if writer.store.stage.is_some() {
            return Err(invalid("unresolved journal proposal"));
        }
        let owner = &mut writer.owner;
        let mut states = Overlay::new(&owner.states);
        let mut next = owner.next;
        let mut work = Playback {
            rule: &owner.rule, states: &mut states, next: &mut next, scratch: &mut owner.scratch,
        };
        let (group, end) = writer.batch.build(&mut work, &writer.head.sha256, writer.end, first, events)?;
        let head = group.head.clone();
        let (decisions, changes) = self.pending.stage(events, group)?;
        writer.store.stage = Some(Stage { head, end, states: states.changes(), decisions, changes });
        Ok(())
    }

    /// Exact bytes for the conditional store only. Even a fully encoded
    /// decision carries no dispatch authority before confirmation.
    pub fn proposal(&self) -> Option<(&Head, &[u8])> {
        let stage = self.writer.store.stage.as_ref()?;
        Some((&stage.head, &self.writer.batch.frame.0))
    }

    fn take(&mut self, expected: &Head) -> io::Result<Stage<R>> {
        let stage = &mut self.writer.store.stage;
        if stage.as_ref().map(|s| &s.head) != Some(expected) {
            return Err(invalid("expected the exact journal proposal"));
        }
        Ok(stage.take().expect("checked proposal"))
    }

    /// Install only after the host establishes durable acceptance of
    /// these exact bytes after the committed parent. No re-execution.
    pub fn confirm(&mut self, accepted: &Head) -> io::Result<Vec<R::Decision>> {
        let Stage { head, end, states, decisions, changes } = self.take(accepted)?;
        let writer = &mut self.writer;
        for (run, state) in states {
            writer.owner.states[run as usize] = state;
        }
        for change in changes {
            self.pending.install(Some(change));
        }
        writer.owner.next = head.next;
        writer.head = head;
        writer.end = end;
        Ok(decisions)
    }

    /// Reconcile an uncertain append against the entire suffix of a
    /// fenced read. An empty read may race a still-pending append. Keep
    /// its exact bytes available for a later check or idempotent retry.
    pub fn resolve(&mut self, suffix: &[u8], end: &Head) -> io::Result<Option<Vec<R::Decision>>> {
        if suffix.is_empty() && end == self.head() {
            return Ok(None);
        }
        if self.proposal() != Some((end, suffix)) {
            return Err(invalid("unexpected conditional journal suffix"));
        }
        self.confirm(end).map(Some)
    }

    /// Only for an unsubmitted proposal or after definitively fencing
    /// it out. A timeout or empty read alone does not establish absence.
    pub fn cancel(&mut self, excluded: &Head) -> io::Result<()> {
        self.take(excluded).map(drop)
    }
}
