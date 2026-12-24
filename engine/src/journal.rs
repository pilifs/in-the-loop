//! Reference group commit. A frame contains the ordered inputs, decisions,
//! requests and observed state. Cold storage is separate from decoded replay.
use super::{branch::Overlay, replay, At, Event, Owner, ReplayIndex, Rule, Slots};
use serde::{de::DeserializeOwned, Serialize};
use std::fs::File;
use std::io::{self, ErrorKind, Read, Seek, Write};
use std::path::Path;

mod comparison;
pub use comparison::Comparison;
mod conditional;
pub mod copies;
#[cfg(feature = "series")]
pub mod timeline;
pub use conditional::{Conditional, Recovery};
mod feed;
pub use feed::{Feed, Link};
pub mod grouped;
pub mod handoff;
mod pending;
pub use pending::{Recovered, SingleFlight};
pub mod segments;
pub mod sequence;
pub mod simulation;
mod snapshot;
pub mod tail;
pub use snapshot::{history_from_snapshot, history_from_tail, recover_from_snapshot, Replica, SnapshotPin};

use super::digest;
pub use digest::sha256_hex;

const FORMAT: &str = "itl-journal/v1";
const MAX_BYTES: usize = 16 * 1024 * 1024;
const HASH_BYTES: usize = 64; // lowercase ASCII SHA-256

fn invalid(message: impl Into<String>) -> io::Error {
    io::Error::new(ErrorKind::InvalidData, message.into())
}

/// Rules opt in by supplying stable, lossless JSON representations for the
/// pinned revision. Keep maps sorted and reject nonfinite numbers.
pub trait JournalRule:
    Serialize + Rule<
        Input: Serialize + DeserializeOwned + PartialEq,
        Decision: Serialize,
        Effect: Serialize,
        State: Serialize,
    >
{
}

impl<R> JournalRule for R
where
    R: Rule + Serialize,
    R::Input: Serialize + DeserializeOwned + PartialEq,
    R::Decision: Serialize,
    R::Effect: Serialize,
    R::State: Serialize,
{
}

/// Give each partition lineage a unique name. Revision pins both the
/// transition code and its encoding. Include the slot mapping in the pin.
#[derive(Clone, Copy, Serialize)]
pub struct Identity<'a> {
    pub stream: &'a str,
    pub revision: &'a str,
    pub slots: u32,
}

/// Retain this independently to detect rollback to an older complete frame.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, serde::Deserialize)]
pub struct Head {
    pub next: u64,
    pub sha256: String,
}

/// The caller must hold exclusive write ownership. Success means the
/// complete frame is committed. An error may leave the outcome unknown.
pub trait Store {
    fn persist(&mut self, frame: &[u8]) -> io::Result<()>;
}

/// Local, single-file implementation for cooperating writers on Unix.
pub struct Local(File);

/// A single use of the state verified while reading a local history.
/// Keep the expected head independently, as for [Journal::resume].
/// This holds no lock. Opening a writer still checks every frame on disk.
pub struct LocalResume<R: Rule> {
    checked: Checked<R>,
    hashes: Vec<String>,
}

impl<R: JournalRule> LocalResume<R> {
    /// Verify and decode once for a caller that needs both the original
    /// groups and a possible later append. The returned history gets an
    /// independent fork. Only the original owner can become the writer.
    pub fn prepare(
        path: impl AsRef<Path>, id: Identity, rule: R, pin: &Head,
    ) -> io::Result<(History<R>, Self)>
    where
        R: Clone,
        R::State: Clone,
    {
        let mut groups = Vec::new();
        let reader = io::BufReader::new(File::open(path)?);
        let (checked, _) = Checked::read(reader, id, rule, pin, Reopen::Project(&mut groups, None))?;
        let hashes = groups.iter().map(|(_, group)| group.head.sha256.clone()).collect();
        let history = History {
            start: (), head: checked.head.clone(), owner: checked.owner.fork(), groups,
        };
        Ok((history, Self { checked, hashes }))
    }

    /// Lock the file and match the complete sequence of verified frames.
    /// Recompute each checksum, including the header. Comparing just the
    /// last frame would overlook a change earlier in the file.
    pub fn resume(self, path: impl AsRef<Path>) -> io::Result<Journal<R>> {
        let mut file = Local::lock(path)?;
        let mut reader = io::BufReader::new(&mut file.0);
        let mut payload = Vec::new();
        for expected in std::iter::once(&self.checked.header_sha256).chain(&self.hashes) {
            if read_frame(&mut reader, &mut payload)?.as_ref() != Some(expected) {
                return Err(invalid("journal changed after verification"));
            }
        }
        require_end(&mut reader)?;
        file.resume(self.checked)
    }
}

impl Local {
    fn lock(path: impl AsRef<Path>) -> io::Result<Self> {
        let file = File::options().read(true).append(true).open(path)?;
        file.try_lock()?;
        Ok(Self(file))
    }

    fn resume<R: JournalRule>(self, checked: Checked<R>) -> io::Result<Journal<R>> {
        self.0.sync_data()?;
        Ok(checked.attach(self))
    }

    pub fn create(path: impl AsRef<Path>) -> io::Result<Self> {
        let path = path.as_ref();
        let mut options = File::options();
        options.write(true).create_new(true);
        #[cfg(unix)]
        {
            use std::os::unix::fs::OpenOptionsExt;
            options.mode(0o600);
        }
        let file = options.open(path)?;
        file.try_lock()?;
        let parent = path.parent().filter(|p| !p.as_os_str().is_empty()).unwrap_or(Path::new("."));
        File::open(parent)?.sync_all()?;
        Ok(Self(file))
    }
}

impl Store for Local {
    fn persist(&mut self, frame: &[u8]) -> io::Result<()> {
        self.0.write_all(frame)?;
        self.0.sync_data()
    }
}

/// A request's stable key is (batch head digest, partition offset, ordinal).
/// A receipt says which requests were committed. Delivery is a separate fact.
pub struct Receipt<R: Rule> {
    pub at: At,
    pub decision: R::Decision,
    pub effects: Vec<R::Effect>,
}

/// Keep the head, offsets and effects together behind shared references.
/// A caller holding a batch cannot rebind an effect to another position
/// or change its payload under a committed key. Rules must produce stable
/// values without interior mutation.
///
/// ```compile_fail,E0616
/// use itl_engine::{journal::Committed, Rule};
/// fn rewrite<R: Rule>(mut group: Committed<R>) {
///     group.receipts[0].effects.clear();
/// }
/// ```
///
/// ```compile_fail,E0616
/// use itl_engine::{journal::Committed, Rule};
/// fn rebind<R: Rule>(mut group: Committed<R>) {
///     group.head.sha256.clear();
/// }
/// ```
pub struct Committed<R: Rule> {
    head: Head,
    receipts: Vec<Receipt<R>>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub struct EffectId<'a> {
    pub batch: &'a str,
    pub offset: u64,
    pub ordinal: usize,
}

impl<R: Rule> Committed<R> {
    /// The original batch head, even after the writer advances.
    pub fn head(&self) -> &Head {
        &self.head
    }

    pub fn receipts(&self) -> &[Receipt<R>] {
        &self.receipts
    }

    pub fn requests(&self) -> impl Iterator<Item = (EffectId<'_>, &R::Effect)> {
        self.receipts.iter().flat_map(|r| requests(&self.head.sha256, r.at, &r.effects))
    }
}

fn requests<'a, E>(batch: &'a str, at: At, effects: &'a [E])
    -> impl ExactSizeIterator<Item = (EffectId<'a>, &'a E)>
{
    effects.iter().enumerate().map(move |(ordinal, request)| {
        (EffectId { batch, offset: at.offset, ordinal }, request)
    })
}

type Group<R> = (Vec<Event<<R as Rule>::Input>>, Committed<R>);

// Internal only. Never let a callback see an intermediate group before
// the final pin, EOF and (for a writer) storage sync have been checked.
trait Projection<R: Rule> {
    fn retain(&mut self, group: Group<R>) -> io::Result<()>;
}

impl<R: Rule> Projection<R> for Vec<Group<R>> {
    fn retain(&mut self, group: Group<R>) -> io::Result<()> {
        self.push(group);
        Ok(())
    }
}

/// A verified, decoded history for repeated offline review. A full history
/// starts with default state. [history_from_snapshot] retains the verified
/// starting state and only the groups after that cut.
pub struct History<R: Rule, Start = ()> {
    start: Start,
    head: Head,
    owner: Owner<R>,
    groups: Vec<Group<R>>,
}

impl<R: Rule, Start> History<R, Start> {
    /// Exact verified boundary, including when the history has no groups.
    pub fn head(&self) -> &Head {
        &self.head
    }

    /// Verified state after the final committed group.
    pub fn owner(&self) -> &Owner<R> {
        &self.owner
    }

    /// Earliest available fork point, in original partition coordinates.
    pub fn first_offset(&self) -> u64 {
        self.groups.first().map_or(self.owner.next_offset(), |(_, group)| group.receipts[0].at.offset)
    }

    pub fn groups(&self) -> impl ExactSizeIterator<Item = (&[Event<R::Input>], &Committed<R>)> {
        self.groups.iter().map(|(inputs, batch)| (inputs.as_slice(), batch))
    }

    fn check_offset(&self, offset: u64) -> io::Result<()> {
        if offset < self.first_offset() || offset > self.owner.next_offset() {
            return Err(invalid("fork point outside verified history"));
        }
        Ok(())
    }

    /// Borrow the original inputs, receipts and enclosing batch heads from
    /// offset onward. An interior cut never renumbers or splits a commitment.
    pub fn suffix(&self, offset: u64) -> io::Result<
        impl Iterator<Item = (&Event<R::Input>, &Receipt<R>, &Head)>
    > {
        self.check_offset(offset)?;
        let first = self.groups.partition_point(|(_, group)| group.head.next <= offset);
        Ok(self.groups[first..].iter().flat_map(move |(inputs, group)| {
            let start = group.head.next - inputs.len() as u64;
            let skip = offset.saturating_sub(start) as usize;
            inputs[skip..].iter().zip(&group.receipts[skip..])
                .map(move |(input, receipt)| (input, receipt, &group.head))
        }))
    }

    fn replay_to(&self, offset: u64, mut owner: Owner<R>) -> io::Result<Owner<R>> {
        for (inputs, _) in self.groups() {
            let first = owner.next_offset();
            if first == offset {
                break;
            }
            let n = (offset - first).min(inputs.len() as u64) as usize;
            owner.replay(first, &inputs[..n], |_, _, _| {}).map_err(|e| invalid(e.to_string()))?;
        }
        Ok(owner)
    }
}

impl<R: JournalRule, Start> History<R, Start>
where
    R::State: Clone,
{
    /// Advance a trusted in-memory history by whole successor frames only.
    /// The reader starts immediately after self.head() and ends at the new,
    /// independently supplied pin. Empty input requires the unchanged pin.
    ///
    /// All checks, including EOF, finish before any state or receipt changes.
    /// Each touched slot is cloned once. As for [Owner::branch], clones must
    /// preserve values and be independent. This never checks the old bytes
    /// again, opens a writer or gives a candidate branch commit authority.
    pub fn extend(&mut self, mut suffix: impl Read, expected: &Head) -> io::Result<()> {
        let mut groups = Vec::new();
        let mut overlay = Overlay::new(&self.owner.states);
        let mut next = self.head.next;
        let mut work = Playback {
            rule: &self.owner.rule, states: &mut overlay, next: &mut next, scratch: &mut Vec::new(),
        };
        let head = scan_prefix(&mut suffix, &mut work, self.head.sha256.clone(),
                               Some(expected), Some(&mut groups))?;
        require_end(&mut suffix)?;

        for (slot, state) in overlay.changes() {
            self.owner.states[slot as usize] = state;
        }
        self.owner.next = next;
        self.groups.append(&mut groups);
        self.head = head;
        Ok(())
    }
}

impl<R: Rule> History<R> {
    /// Index verified inputs without copying the rule, receipts or events.
    pub fn index(&self) -> ReplayIndex<'_, R> {
        ReplayIndex::build(&self.owner, None, 0, self.groups().flat_map(|(events, _)| events))
    }
}

impl<R: Rule> History<R, Owner<R>> {
    /// Preserve the snapshot state and the original offsets of the tail.
    pub fn index(&self) -> ReplayIndex<'_, R> {
        ReplayIndex::build(&self.owner, Some(&self.start.states), self.first_offset(),
                           self.groups().flat_map(|(events, _)| events))
    }
}

impl<R: Rule + Clone> History<R> {
    /// Retain an exact committed revision of a verified full history. Move
    /// the original groups and receipts, rebuilding only the rule state.
    /// The returned history can be extended from the selected boundary.
    pub fn into_revision(mut self, revision: &str) -> io::Result<Self> {
        if self.head.sha256 == revision { return Ok(self); }
        let index = self.groups.iter().position(|(_, group)| group.head.sha256 == revision)
            .ok_or_else(|| invalid("unknown journal revision"))?;
        self.head = self.groups[index].1.head.clone();
        self.groups.truncate(index + 1);
        self.owner = self.prefix(self.head.next)?;
        Ok(self)
    }

    /// Rebuild the prefix before offset. Keep the returned owner as a warm
    /// snapshot. Use [Owner::branch] for sparse edits or [Owner::fork]
    /// for a fully detached copy of every slot.
    pub fn prefix(&self, offset: u64) -> io::Result<Owner<R>> {
        self.check_offset(offset)?;
        self.replay_to(offset, Owner::new(self.owner.rule.clone(), self.owner.states.len()))
    }
}

impl<R: Rule + Clone> History<R, Owner<R>>
where
    R::State: Clone,
{
    /// Rebuild the prefix from the pinned snapshot, including when the
    /// proposed edit falls inside a committed group.
    pub fn prefix(&self, offset: u64) -> io::Result<Owner<R>> {
        self.check_offset(offset)?;
        self.replay_to(offset, self.start.fork())
    }
}

pub struct Journal<R: Rule, S = Local> {
    owner: Owner<R>,
    head: Head,
    header_sha256: String,
    end: u64,
    store: S,
    batch: Batch,
}

fn read_frame(reader: &mut impl Read, payload: &mut Vec<u8>) -> io::Result<Option<String>> {
    let mut len = [0; 4];
    if reader.read(&mut len[..1])? == 0 {
        return Ok(None);
    }
    reader.read_exact(&mut len[1..])?;
    let n = frame_len(len)?;
    payload.resize(n, 0);
    reader.read_exact(payload)?;
    let mut hash = [0; HASH_BYTES];
    reader.read_exact(&mut hash)?;
    checksum(payload, &hash).map(Some)
}

fn frame_len(len: [u8; 4]) -> io::Result<usize> {
    let n = u32::from_le_bytes(len) as usize;
    if n > MAX_BYTES {
        return Err(invalid("invalid frame length"));
    }
    Ok(n)
}

fn checksum(payload: &[u8], hash: &[u8]) -> io::Result<String> {
    let actual = digest::sha256_hex(payload);
    if hash != actual.as_bytes() {
        return Err(invalid("corrupt journal frame"));
    }
    Ok(actual)
}

// Bound memory while encoding, including for large states. Avoid building
// an oversized uncommittable frame before discovering the length limit.
// Journal frames reserve space for the length before encoding. Snapshot
// pages have no prefix. In both cases the bound covers the payload alone.
struct Payload<const PREFIX: usize>(Vec<u8>);

impl<const PREFIX: usize> Default for Payload<PREFIX> {
    fn default() -> Self {
        Self(vec![0; PREFIX])
    }
}

impl<const PREFIX: usize> Write for Payload<PREFIX> {
    #[inline]
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        self.write_all(bytes).map(|()| bytes.len())
    }

    // The encoder hands over a few bytes at a time, a hundred times for one
    // record, and every recovery encodes every record again. Keep what it
    // calls small enough to be compiled into the encoder itself.
    #[inline]
    fn write_all(&mut self, bytes: &[u8]) -> io::Result<()> {
        #[cold]
        fn too_long() -> io::Error {
            invalid("journal frame exceeds 16 MiB")
        }
        if bytes.len() > MAX_BYTES + PREFIX - self.0.len() {
            return Err(too_long());
        }
        self.0.extend_from_slice(bytes);
        Ok(())
    }

    fn flush(&mut self) -> io::Result<()> {
        Ok(())
    }
}

impl<const PREFIX: usize> Payload<PREFIX> {
    fn line(&mut self, value: &impl Serialize) -> io::Result<()> {
        if self.0.len() > PREFIX {
            self.write_all(b"\n")?;
        }
        // Raw JSON fragments may carry literal LF. Check every row here,
        // including outputs that are compared as bytes and never decoded.
        let start = self.0.len();
        serde_json::to_writer(&mut *self, value)?;
        if self.0[start..].contains(&b'\n') {
            return Err(invalid("embedded line break in journal record"));
        }
        Ok(())
    }
}

type Frame = Payload<4>;

// A decoder can change the spelling of an equal value (e.g. -0.0 to
// 0.0). Check the same bytes recovery will expect, without allocating
// another frame. A skipped field can instead change the value without
// changing any bytes, so writers must also check value equality.
fn check_encoding(bytes: &[u8], value: &impl Serialize) -> io::Result<()> {
    struct Compare<'a>(&'a [u8]);

    impl Write for Compare<'_> {
        fn write(&mut self, part: &[u8]) -> io::Result<usize> {
            self.0 = self.0.strip_prefix(part).ok_or_else(|| invalid("encoding differs"))?;
            Ok(part.len())
        }

        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }

    let mut remaining = Compare(bytes);
    serde_json::to_writer(&mut remaining, value)?;
    if !remaining.0.is_empty() {
        return Err(invalid("encoding shortened"));
    }
    Ok(())
}

impl Frame {
    fn body(&self) -> &[u8] {
        &self.0[4..]
    }

    // Seal once immediately before persistence. The next batch resets
    // the buffer before reusing it. The hash excludes the length and itself.
    fn seal(&mut self) -> String {
        let len = self.body().len() as u32;
        let hash = digest::sha256_hex(self.body());
        self.0[..4].copy_from_slice(&len.to_le_bytes());
        self.0.extend_from_slice(hash.as_bytes());
        hash
    }
}

fn header(id: Identity, rule: &impl Serialize) -> io::Result<Frame> {
    if id.stream.is_empty() || id.revision.is_empty() || id.slots == 0 {
        return Err(invalid("missing stream, revision or slots"));
    }
    let mut out = Frame::default();
    out.line(&(FORMAT, id, rule))?;
    Ok(out)
}

impl<R: Rule, S> Journal<R, S> {
    pub fn owner(&self) -> &Owner<R> {
        &self.owner
    }

    /// Byte count through the current committed head, including the header.
    /// Use consecutive boundaries to select the frames for [History::extend].
    pub fn committed_bytes(&self) -> u64 {
        self.end
    }

    pub fn head(&self) -> &Head {
        &self.head
    }
}

impl<R: JournalRule, S> Journal<R, S> {
    fn initialize(id: Identity, rule: R, init: impl FnOnce(&[u8]) -> io::Result<S>) -> io::Result<Self> {
        let mut frame = header(id, &rule)?;
        let sha256 = frame.seal();
        let store = init(&frame.0)?;
        Ok(Self {
            owner: Owner::new(rule, id.slots as usize),
            header_sha256: sha256.clone(),
            end: frame.0.len() as u64,
            batch: Batch { frame, ..Batch::default() },
            head: Head { next: 0, sha256 },
            store,
        })
    }
}

impl<R: JournalRule, S: Store> Journal<R, S> {
    /// The store must be empty and positioned at its start.
    pub fn create(mut store: S, id: Identity, rule: R) -> io::Result<Self> {
        Self::initialize(id, rule, |bytes| {
            store.persist(bytes)?;
            Ok(store)
        })
    }

    /// Consumes the writer. On any error discard speculative state and
    /// recover before admitting more work. No receipt escapes on failure.
    /// For a local file, retain the current head and proposed batch
    /// independently before the call so [Journal::resolve] can check it.
    pub fn commit(
        self,
        first: u64,
        events: &[Event<R::Input>],
    ) -> io::Result<(Self, Committed<R>)> {
        self.commit_with(first, events, Ok)
    }

    // Internal projections can consume the exact staged effects and reject
    // a broken contract before persist. Nothing escapes until it succeeds.
    fn commit_with<T>(
        mut self,
        first: u64,
        events: &[Event<R::Input>],
        project: impl FnOnce(Committed<R>) -> io::Result<T>,
    ) -> io::Result<(Self, T)> {
        let (group, end) = self.batch.build(
            &mut self.owner.playback(), &self.head.sha256, self.end, first, events,
        )?;
        self.head = group.head.clone();
        self.end = end;
        let committed = project(group)?;
        self.store.persist(&self.batch.frame.0)?;
        Ok((self, committed))
    }
}

// Common target for a writer, full recovery and a staged extension. Only
// journal verification may move the serialized effects out of scratch.
struct Playback<'a, R: Rule, S> {
    rule: &'a R,
    states: &'a mut S,
    next: &'a mut u64,
    scratch: &'a mut Vec<R::Effect>,
}

impl<R: Rule> Owner<R> {
    fn playback(&mut self) -> Playback<'_, R, Box<[R::State]>> {
        Playback { rule: &self.rule, states: &mut self.states, next: &mut self.next, scratch: &mut self.scratch }
    }
}

// Reuse both allocations across groups. Commit and recovery share the
// canonical encoding for inputs, decisions, requests and sorted slot states.
#[derive(Default)]
struct Batch {
    frame: Frame,
    slots: Vec<u32>,
    /// The caller does the check of the inputs later, see [tail::check].
    later: bool,
}

// A lossy serializer could create a journal its own writer cannot read.
// So decode the first row of a frame, with its inputs, and compare.
fn round_trip<I: Serialize + DeserializeOwned + PartialEq>(row: &[u8], parent: &str, first: u64, events: &[Event<I>]) -> io::Result<()> {
    let (_, _, decoded): (&str, u64, Vec<Event<I>>) = serde_json::from_slice(row)?;
    if decoded != events {
        return Err(invalid("input does not round trip"));
    }
    check_encoding(row, &(parent, first, &decoded))
}

impl Batch {
    // The synchronous store and the externally confirmed writer must
    // produce exactly the same bytes, checks and effect identities.
    fn build<R: JournalRule>(
        &mut self, owner: &mut Playback<'_, R, impl Slots<R::State>>, parent: &str,
        start: u64, first: u64, events: &[Event<R::Input>],
    ) -> io::Result<(Committed<R>, u64)> {
        self.inputs(parent, first, events)?;
        if !self.later { round_trip(self.frame.body(), parent, first, events)?; }
        let receipts = self.outcomes(owner, first, events, true)?;
        let head = Head { next: *owner.next, sha256: self.frame.seal() };
        let end = start.checked_add(self.frame.0.len() as u64).ok_or_else(|| invalid("journal length overflow"))?;
        Ok((Committed { head, receipts }, end))
    }

    fn inputs<I: Serialize>(&mut self, parent: &str, first: u64, events: &[Event<I>]) -> io::Result<()> {
        if events.is_empty() {
            return Err(invalid("empty journal batch"));
        }
        self.frame.0.truncate(4);
        self.frame.line(&(parent, first, events))
    }

    fn outcomes<R: JournalRule>(
        &mut self,
        owner: &mut Playback<'_, R, impl Slots<R::State>>,
        first: u64,
        events: &[Event<R::Input>],
        retain: bool,
    ) -> io::Result<Vec<Receipt<R>>> {
        let mut staged = Vec::with_capacity(if retain { events.len() } else { 0 });
        let mut written = Ok(());
        replay(owner.rule, owner.states, owner.next, owner.scratch, first, events, |at, decision, effects| {
            if written.is_ok() {
                written = self.frame.line(&(&decision, &*effects));
                if retain && written.is_ok() {
                    // Move the exact serialized values. A rule's Clone
                    // implementation must never get to rewrite a request.
                    // Keep any excess scratch capacity for the next event.
                    let requests = Vec::from_iter(effects.drain(..));
                    staged.push(Receipt { at, decision, effects: requests });
                }
            }
        }).map_err(|e| invalid(e.to_string()))?;
        written?;

        // Compare each touched slot once, after the entire group.
        self.slots.clear();
        self.slots.extend(events.iter().map(|e| e.run));
        self.slots.sort_unstable();
        self.slots.dedup();
        for &slot in &self.slots {
            self.frame.line(&(slot, &*owner.states.slot(slot)))?;
        }
        Ok(staged)
    }
}

/// Verify the entire chain, including the original rule and every outcome,
/// without a writable store or a dispatch callback. An absent pin allows
/// inspection of an unanchored prefix only.
pub fn recover<R: JournalRule>(
    reader: impl Read,
    id: Identity,
    rule: R,
    pin: Option<&Head>,
) -> io::Result<(Owner<R>, Head)> {
    scan(reader, id, rule, pin, None)
}

/// Retain the decoded inputs and committed requests for comparison and
/// reconciliation. Release nothing until the complete pin matches.
pub fn history<R: JournalRule>(
    reader: impl Read,
    id: Identity,
    rule: R,
    pin: &Head,
) -> io::Result<History<R>> {
    let mut groups = Vec::new();
    let (owner, head) = scan(reader, id, rule, Some(pin), Some(&mut groups))?;
    Ok(History { start: (), head, owner, groups })
}

fn scan<R: JournalRule>(
    mut reader: impl Read,
    id: Identity,
    rule: R,
    pin: Option<&Head>,
    projection: Option<&mut dyn Projection<R>>,
) -> io::Result<(Owner<R>, Head)> {
    let parent = check_header(&mut reader, id, &rule)?;
    scan_tail(reader, Owner::new(rule, id.slots as usize), parent, pin, projection)
}

fn check_header(reader: &mut impl Read, id: Identity, rule: &impl Serialize) -> io::Result<String> {
    let mut metadata = Vec::new();
    let parent = read_frame(reader, &mut metadata)?.ok_or_else(|| invalid("missing header"))?;
    if metadata != header(id, rule)?.body() {
        return Err(invalid("unexpected history, configuration or rule revision"));
    }
    Ok(parent)
}

fn scan_tail<R: JournalRule>(
    mut reader: impl Read,
    mut owner: Owner<R>,
    parent: String,
    pin: Option<&Head>,
    projection: Option<&mut dyn Projection<R>>,
) -> io::Result<(Owner<R>, Head)> {
    let head = scan_prefix(&mut reader, &mut owner.playback(), parent, pin, projection)?;
    if pin.is_some() {
        require_end(&mut reader)?;
    }
    Ok((owner, head))
}

fn require_end(reader: &mut impl Read) -> io::Result<()> {
    if reader.read(&mut [0])? != 0 {
        return Err(invalid("journal continues past the expected head"));
    }
    Ok(())
}

// Leave the cursor immediately after the pinned frame. Only resolution
// can accept a successor, and it must verify that frame before returning.
fn scan_prefix<R: JournalRule>(
    reader: &mut impl Read,
    owner: &mut Playback<'_, R, impl Slots<R::State>>,
    parent: String,
    pin: Option<&Head>,
    projection: Option<&mut dyn Projection<R>>,
) -> io::Result<Head> {
    scan_frames(reader, owner, parent, pin, projection, |_| {})
}

fn scan_frames<R: JournalRule, T: Read>(
    reader: &mut T,
    owner: &mut Playback<'_, R, impl Slots<R::State>>,
    mut parent: String,
    pin: Option<&Head>,
    mut projection: Option<&mut dyn Projection<R>>,
    mut boundary: impl FnMut(&T),
) -> io::Result<Head> {
    let mut payload = Vec::new();
    let mut batch = Batch::default();
    while pin.is_none_or(|p| *owner.next < p.next) {
        let Some(hash) = read_frame(reader, &mut payload)? else { break };
        batch.project(owner, &parent, &payload, &hash, &mut projection)?;
        parent = hash;
        boundary(reader);
    }
    let head = Head { next: *owner.next, sha256: parent };
    if pin.is_some_and(|p| *p != head) {
        return Err(invalid("history does not reach the exact pinned head"));
    }
    Ok(head)
}

impl Batch {
    fn project<R: JournalRule>(
        &mut self, owner: &mut Playback<'_, R, impl Slots<R::State>>,
        parent: &str, payload: &[u8], hash: &str, projection: &mut Option<&mut dyn Projection<R>>,
    ) -> io::Result<()> {
        let (events, receipts) = self.verify(owner, parent, payload, projection.is_some())?;
        if let Some(kept) = projection {
            let head = Head { next: *owner.next, sha256: hash.to_owned() };
            kept.retain((events, Committed { head, receipts }))?;
        }
        Ok(())
    }

    fn verify<R: JournalRule>(
        &mut self,
        owner: &mut Playback<'_, R, impl Slots<R::State>>,
        parent: &str,
        payload: &[u8],
        retain: bool,
    ) -> io::Result<(Vec<Event<R::Input>>, Vec<Receipt<R>>)> {
        // A rule that reads its own inputs is asked first, and believed only
        // when the encoder writes the bytes on record from what it read. The
        // line is then exactly those bytes: an encoded line holds no line
        // break, and the template ends at one or at the end of the payload.
        let quick = template::<R>(parent, payload).filter(|(first, events, end)| {
            self.inputs(parent, *first, events).is_ok() && self.frame.body() == &payload[..*end]
        });
        let (first, events, start) = match quick {
            Some(read) => read,
            // The general decoder reads everything else and words every refusal.
            None => {
                let line = payload.split(|b| *b == b'\n').next().unwrap();
                let (previous, first, events): (&str, u64, Vec<Event<R::Input>>) = serde_json::from_slice(line)?;
                if previous != parent {
                    return Err(invalid("broken parent link"));
                }
                // The existing bytes are the round-trip witness. Require exact
                // canonical re-encoding before applying any input to the owner.
                self.inputs(parent, first, &events)?;
                if self.frame.body() != line {
                    return Err(invalid(format!("input encoding differs at offset {first}")));
                }
                (first, events, line.len())
            }
        };
        let receipts = self.outcomes(owner, first, &events, retain)?;
        let expected = &self.frame.body()[start..];
        let recorded = &payload[start..];
        if expected != recorded {
            let mut rows = recorded.split(|b| *b == b'\n').skip(1);
            let line = expected.split(|b| *b == b'\n').skip(1)
                .position(|row| Some(row) != rows.next());
            let detail = match line {
                Some(n) if n < events.len() => format!("outcome differs at offset {}", first + n as u64),
                _ => format!("state differs after batch at offset {first}"),
            };
            return Err(invalid(detail));
        }
        Ok((events, receipts))
    }
}

// The input line as [Batch::inputs] writes it, read by its shape and not by
// the general decoder: `["PARENT",FIRST,[{"run":RUN,"input":INPUT},...]]`,
// each input by [Rule::read_input]. Returns the first offset, the events and
// the line's length, or None for a rule that reads no inputs and for a byte
// that is not where the encoder puts it. The caller checks the encoding.
fn template<R: Rule>(parent: &str, payload: &[u8]) -> Option<(u64, Vec<Event<R::Input>>, usize)> {
    fn literal(payload: &[u8], at: &mut usize, expected: &[u8]) -> Option<()> {
        payload.get(*at..)?.starts_with(expected).then(|| *at += expected.len())
    }
    fn unsigned(payload: &[u8], at: &mut usize) -> Option<u64> {
        let start = *at;
        let mut n = 0u64;
        while let Some(digit) = payload.get(*at).map(|b| b.wrapping_sub(b'0')).filter(|d| *d < 10) {
            n = n.checked_mul(10)?.checked_add(digit.into())?;
            *at += 1;
        }
        (*at > start).then_some(n)
    }

    let at = &mut 0;
    literal(payload, at, b"[\"")?;
    literal(payload, at, parent.as_bytes())?;
    literal(payload, at, b"\",")?;
    let first = unsigned(payload, at)?;
    literal(payload, at, b",[")?;
    let mut events = Vec::new();
    loop {
        literal(payload, at, b"{\"run\":")?;
        let run = u32::try_from(unsigned(payload, at)?).ok()?;
        literal(payload, at, b",\"input\":")?;
        let (input, read) = R::read_input(&payload[*at..])?;
        *at = at.checked_add(read)?;
        literal(payload, at, b"}")?;
        events.push(Event { run, input });
        if literal(payload, at, b",").is_none() {
            break;
        }
    }
    literal(payload, at, b"]]")?;
    matches!(payload.get(*at), None | Some(b'\n')).then_some((first, events, *at))
}

impl<R: JournalRule> Journal<R, Local> {
    /// Resume only a fully checked history at an externally known head.
    /// Never truncate a tail or resubmit effects during recovery.
    pub fn resume(path: impl AsRef<Path>, id: Identity, rule: R, pin: &Head) -> io::Result<Self> {
        Self::reopen(path, id, rule, pin, Reopen::Resume).map(|(writer, _)| writer)
    }

    /// Resolve one uncertain local append under the writer lock. Supply
    /// the independently retained head immediately before [Journal::commit]
    /// and the exact ordered inputs offered there, including slot IDs.
    ///
    /// `None` means the verified file ends at that head. `Some` recovers
    /// the single matching batch and its original effect IDs. Both outcomes
    /// return a synced writer holding the same lock. No frame is written,
    /// truncated or retried. Any other tail fails without returning a writer.
    ///
    /// This assumes cooperating writers and an intact local store. It cannot
    /// distinguish lost storage from an absent append or establish whether
    /// a committed request reached its sink. Reconcile external effects
    /// separately, including after repeated resolution of the same batch.
    pub fn resolve(
        path: impl AsRef<Path>,
        id: Identity,
        rule: R,
        previous: &Head,
        attempted: &[Event<R::Input>],
    ) -> io::Result<(Self, Option<Committed<R>>)> {
        Self::reopen(path, id, rule, previous, Reopen::Resolve(attempted))
    }

    fn reopen(
        path: impl AsRef<Path>,
        id: Identity,
        rule: R,
        pin: &Head,
        mode: Reopen<'_, R>,
    ) -> io::Result<(Self, Option<Committed<R>>)> {
        let mut file = Local::lock(path)?;
        let (checked, resolved) = Checked::read(io::BufReader::new(&mut file.0), id, rule, pin, mode)?;
        Ok((file.resume(checked)?, resolved))
    }
}

// A projection covers the entire prefix, optionally seeded at a trusted
// cut. Resolution returns a matching successor separately for projection.
enum Reopen<'a, R: Rule> {
    Resume,
    Project(&'a mut dyn Projection<R>, Option<&'a [Event<R::Input>]>),
    Resolve(&'a [Event<R::Input>]),
}

// An exact prefix and at most one verified successor. Both the locked file
// and the simulated store must pass the same checks before writing again.
struct Checked<R: Rule> {
    owner: Owner<R>,
    head: Head,
    header_sha256: String,
    end: u64,
    batch: Batch,
}

impl<R: JournalRule> Checked<R> {
    fn read(
        mut reader: impl Read + Seek,
        id: Identity,
        rule: R,
        pin: &Head,
        mode: Reopen<'_, R>,
    ) -> io::Result<(Self, Option<Committed<R>>)> {
        let header_sha256 = check_header(&mut reader, id, &rule)?;
        let owner = Owner::new(rule, id.slots as usize);
        Self::finish(reader, header_sha256.clone(), owner, header_sha256, pin, mode)
    }

    fn finish(
        mut reader: impl Read + Seek,
        header_sha256: String,
        mut owner: Owner<R>,
        parent: String,
        pin: &Head,
        mode: Reopen<'_, R>,
    ) -> io::Result<(Self, Option<Committed<R>>)> {
        let (attempted, projection) = match mode {
            Reopen::Resume => (None, None),
            Reopen::Project(view, inputs) => (inputs, Some(view)),
            Reopen::Resolve(inputs) => (Some(inputs), None),
        };
        let mut head = scan_prefix(
            &mut reader, &mut owner.playback(), parent, Some(pin), projection,
        )?;
        let mut batch = Batch::default();
        let mut resolved = None;
        if let Some(inputs) = attempted {
            if inputs.iter().any(|event| event.run as usize >= owner.states.len())
                || pin.next.checked_add(inputs.len() as u64).is_none()
            {
                return Err(invalid("invalid attempted batch"));
            }
            batch.inputs(&pin.sha256, pin.next, inputs)?;
            let mut payload = Vec::new();
            if let Some(sha256) = read_frame(&mut reader, &mut payload)? {
                // PartialEq alone can equate distinct encodings like 0.0
                // and -0.0. A lossy codec can also hide unequal inputs.
                if payload.split(|b| *b == b'\n').next() != Some(batch.frame.body()) {
                    return Err(invalid("journal differs from attempted batch"));
                }
                let (events, receipts) = batch.verify(&mut owner.playback(), &pin.sha256, &payload, true)?;
                if events != inputs {
                    return Err(invalid("attempted batch does not round trip"));
                }
                head = Head { next: owner.next_offset(), sha256 };
                resolved = Some(Committed { head: head.clone(), receipts });
            }
        }
        require_end(&mut reader)?;
        let end = reader.stream_position()?;
        Ok((Self { owner, head, header_sha256, end, batch }, resolved))
    }

    fn attach<S>(self, store: S) -> Journal<R, S> {
        let Self { owner, head, header_sha256, end, batch } = self;
        Journal { owner, head, header_sha256, end, batch, store }
    }
}
