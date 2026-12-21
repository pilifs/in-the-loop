//! Split a tracked v1 append at the durability boundary. A remote store
//! performs conditional append and fenced reads. It must preserve each
//! frame verbatim and authenticate both the previous and resulting cuts.
use super::{checksum, frame_len, invalid, pending::{Change, Pending}, snapshot, Checked,
            Event, Head, Identity, Journal, Overlay, Playback, Recovered, Reopen,
            SingleFlight, SnapshotPin, HASH_BYTES};
use serde::de::DeserializeOwned;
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

/// Recover one fenced read of an external store, one complete record at
/// a time. No state, requests or write interface until [Recovery::finish].
/// An error consumes the reconstruction. Discard it on transport failure.
pub struct Recovery<R: SingleFlight>(Partition<R>);

impl<R: SingleFlight> Recovery<R> {
    /// Start before the first batch. The caller verifies the store's
    /// registration of this exact stream, revision, rule and slot mapping.
    pub fn new(id: Identity, rule: R) -> io::Result<Self> {
        Conditional::new(id, rule).map(Self)
    }

    /// The registration derived from the supplied identity and rule.
    /// It is independent of all incoming records.
    pub fn header(&self) -> &[u8] {
        self.0.header()
    }

    /// Skip earlier records under an independent pending snapshot pin.
    /// The store must verify the exact base at the start of its fenced
    /// read, even when there are no successors. This checks the snapshot
    /// against that cut. It cannot audit the skipped bytes.
    pub fn from_snapshot(
        id: Identity, rule: R, snapshot: impl Read + Seek, pin: &SnapshotPin, base: &Head,
    ) -> io::Result<Self>
    where
        R::State: DeserializeOwned,
        R::Effect: DeserializeOwned,
    {
        let mut pending = Pending::default();
        let (restored, header) = snapshot::pending_base(id, rule, snapshot, pin, base, &mut pending)?;
        if restored.owner.next_offset() != base.next || restored.parent != base.sha256 {
            return Err(invalid("snapshot differs from conditional read boundary"));
        }
        let writer = Journal {
            owner: restored.owner, header_sha256: restored.header, end: restored.end,
            head: base.clone(), batch: Default::default(), store: Conditional { header, stage: None },
        };
        Ok(Self(Recovered::new(writer, pending)))
    }

    /// Borrow exactly one successor frame. A record may contain a batch
    /// of events. Neither a split frame nor adjacent frames are accepted.
    pub fn push(mut self, frame: &[u8]) -> io::Result<Self> {
        let (len, body) = frame.split_first_chunk::<4>().ok_or_else(|| invalid("missing frame length"))?;
        let n = frame_len(*len)?;
        if body.len() != n + HASH_BYTES {
            return Err(invalid("expected exactly one journal frame"));
        }
        let (payload, digest) = body.split_at(n);
        let hash = checksum(payload, digest)?;
        let writer = &mut self.0.writer;
        writer.end = writer.end.checked_add(frame.len() as u64)
            .ok_or_else(|| invalid("journal length overflow"))?;
        writer.batch.project(
            &mut writer.owner.playback(), &writer.head.sha256, payload, &hash, &mut Some(&mut self.0.pending),
        )?;
        writer.head = Head { next: writer.owner.next_offset(), sha256: hash };
        Ok(self)
    }

    /// Supply the authenticated end of the complete read. As for
    /// [Conditional::open], fence out earlier writers and resolve prior
    /// submissions before continuing. Check external effects separately.
    pub fn finish(self, expected: &Head) -> io::Result<Partition<R>> {
        if self.0.head() != expected {
            return Err(invalid("history does not reach the exact pinned head"));
        }
        Ok(self.0)
    }
}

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
