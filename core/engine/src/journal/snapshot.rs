//! A writer authenticates every frame, even when a trusted snapshot
//! replaces earlier transitions. Offline readers can accept just that
//! snapshot and later frames under independent pins.
use super::{
    check_encoding, check_header, digest::sha256_hex, invalid, read_frame, scan_tail, Checked,
    Committed, Event, Head, History, Identity, Journal, JournalRule, Local, Owner, Payload,
    pending::{Pending, RestorePending}, Recovered, Reopen, SingleFlight, HASH_BYTES, MAX_BYTES,
};
use serde::{de::DeserializeOwned, Deserialize, Serialize};
use std::io::{self, Read, Seek, SeekFrom, Write};
use std::path::Path;

const PENDING: &str = "itl-pending-snapshot/v1";
const FORMAT: &str = "itl-snapshot/v1";
// Page boundaries never split a state. An individual state can exceed this
// target, subject to the same hard limit as a journal frame.
const PAGE_BYTES: usize = 1024 * 1024;

/// Store separately from the snapshot. The digest covers the trailing index,
/// including every ordered page digest, the rule and the journal position.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct SnapshotPin {
    pub index_offset: u64,
    pub sha256: String,
}

#[derive(Clone, Serialize, Deserialize)]
struct Index {
    format: String,
    header_sha256: String,
    head: Head,
    journal_end: u64,
    pages: Vec<(u32, String)>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    state_pages: Option<usize>,
}

struct Pages<W> {
    out: W,
    index: Index,
    page: Payload<0>,
    row: Payload<0>,
}

impl<W: Write> Pages<W> {
    fn push<T: Serialize + DeserializeOwned + PartialEq>(&mut self, value: &T) -> io::Result<()> {
        self.row.0.clear();
        self.row.line(value)?;
        let decoded: T = serde_json::from_slice(&self.row.0)?;
        if decoded != *value {
            return Err(invalid("snapshot value does not round trip"));
        }
        check_encoding(&self.row.0, &decoded)?;
        if self.page.0.len() + 1 + self.row.0.len() > PAGE_BYTES {
            self.flush_page()?;
        }
        if !self.page.0.is_empty() {
            self.page.write_all(b"\n")?;
        }
        self.page.write_all(&self.row.0)
    }

    fn flush_page(&mut self) -> io::Result<()> {
        let bytes = &mut self.page.0;
        if bytes.is_empty() {
            return Ok(());
        }
        // Bound the index before growing the page table. Its encoded length
        // is checked again by Payload, including the fixed header.
        if self.index.pages.len() >= MAX_BYTES / HASH_BYTES {
            return Err(invalid("too many snapshot pages"));
        }
        self.index.pages.push((bytes.len() as u32, sha256_hex(bytes)));
        self.out.write_all(bytes)?;
        bytes.clear();
        Ok(())
    }

    fn finish(mut self) -> io::Result<SnapshotPin> {
        self.flush_page()?;
        let index_offset = self.index.pages.iter().map(|(n, _)| u64::from(*n)).sum();
        self.page.line(&self.index)?;
        self.out.write_all(&self.page.0)?;
        self.out.flush()?;
        Ok(SnapshotPin { index_offset, sha256: sha256_hex(&self.page.0) })
    }
}

impl<R: JournalRule, S> Journal<R, S> {
    /// Write a separate snapshot of a committed boundary, starting at byte
    /// zero of an empty output. Publish the returned pin independently only
    /// after storing the snapshot durably. Failure leaves the writer usable.
    pub fn snapshot(&self, out: impl Write) -> io::Result<SnapshotPin>
    where
        R::State: DeserializeOwned + PartialEq,
    {
        self.snapshot_with(out, None::<std::iter::Empty<&()>>)
    }

    pub(super) fn snapshot_with<'a, T>(
        &self, out: impl Write, pending: Option<impl Iterator<Item = &'a T>>,
    ) -> io::Result<SnapshotPin>
    where
        R::State: DeserializeOwned + PartialEq,
        T: Serialize + DeserializeOwned + PartialEq + 'a,
    {
        let index = Index {
            format: FORMAT.into(),
            header_sha256: self.header_sha256.clone(),
            head: self.head.clone(),
            journal_end: self.end,
            pages: Vec::new(),
            state_pages: None,
        };
        let mut pages = Pages { out, index, page: Payload::default(), row: Payload::default() };
        for state in &self.owner.states {
            pages.push(state)?;
        }
        if let Some(groups) = pending {
            pages.flush_page()?;
            pages.index.format = PENDING.into();
            pages.index.state_pages = Some(pages.index.pages.len());
            for group in groups {
                pages.push(group)?;
            }
        }
        pages.finish()
    }
}

/// Restore from an independently trusted snapshot pin and verify all later
/// frames through the exact requested head. Both readers cover whole files.
/// Only the journal header and the cut's digest are read before the tail.
/// This checks state at the pin, not the integrity of skipped journal bytes.
/// Use full recovery to audit those bytes, or to try a different revision.
pub fn recover_from_snapshot<R: JournalRule>(
    mut journal: impl Read + Seek,
    id: Identity,
    rule: R,
    snapshot: impl Read + Seek,
    pin: &SnapshotPin,
    expected: &Head,
) -> io::Result<(Owner<R>, Head)>
where
    R::State: DeserializeOwned,
{
    let Restored { owner, parent, .. } = restore(&mut journal, id, rule, snapshot, pin, expected, Prefix::Skip)?;
    scan_tail(journal, owner, parent, Some(expected), None)
}

/// Retain the snapshot state and the verified tail for repeated offline
/// forks. Both pins are required, as for [recover_from_snapshot]. Earlier
/// events and effect IDs remain unavailable. Use [super::history] for those.
pub fn history_from_snapshot<R: JournalRule + Clone>(
    mut journal: impl Read + Seek,
    id: Identity,
    rule: R,
    snapshot: impl Read + Seek,
    pin: &SnapshotPin,
    expected: &Head,
) -> io::Result<History<R, Owner<R>>>
where
    R::State: DeserializeOwned + Clone,
{
    let restored = restore(&mut journal, id, rule, snapshot, pin, expected, Prefix::Skip)?;
    restored.history(journal, expected)
}

impl<R: JournalRule> Journal<R>
where
    R::State: DeserializeOwned,
{
    /// Lock an existing local file, authenticate its entire frame chain
    /// and replay only the tail. Both pins must come from independent
    /// trusted storage. The snapshot vouches for the earlier transitions
    /// and their revision. For an audit use [Journal::resume] instead.
    pub fn resume_from_snapshot(
        path: impl AsRef<Path>,
        id: Identity,
        rule: R,
        snapshot: impl Read + Seek,
        pin: &SnapshotPin,
        expected: &Head,
    ) -> io::Result<Self> {
        Self::reopen_at(path, id, rule, snapshot, pin, expected, Reopen::Resume).map(|(w, _)| w)
    }

    /// Resolve one uncertain append after the last known head. The cut
    /// must be at or before that head. As for [Journal::resolve], success
    /// establishes persistence only, never execution of an effect.
    pub fn resolve_from_snapshot(
        path: impl AsRef<Path>,
        id: Identity,
        rule: R,
        snapshot: impl Read + Seek,
        pin: &SnapshotPin,
        previous: &Head,
        attempted: &[Event<R::Input>],
    ) -> io::Result<(Self, Option<Committed<R>>)> {
        Self::reopen_at(path, id, rule, snapshot, pin, previous, Reopen::Resolve(attempted))
    }

    fn reopen_at(
        path: impl AsRef<Path>,
        id: Identity,
        rule: R,
        snapshot: impl Read + Seek,
        pin: &SnapshotPin,
        expected: &Head,
        mode: Reopen<'_, R>,
    ) -> io::Result<(Self, Option<Committed<R>>)> {
        let mut file = Local::lock(path)?;
        let mut reader = io::BufReader::new(&mut file.0);
        let Restored { owner, parent, header, .. } =
            restore(&mut reader, id, rule, snapshot, pin, expected, Prefix::Authenticate)?;
        let (checked, resolved) = Checked::finish(reader, header, owner, parent, expected, mode)?;
        Ok((file.resume(checked)?, resolved))
    }
}

impl<R: SingleFlight> Journal<R>
where
    R::State: DeserializeOwned,
    R::Effect: DeserializeOwned,
{
    /// Authenticate the prefix under lock, restore the trusted pending
    /// snapshot and advance both state and outstanding groups to EOF.
    pub fn resume_pending_from_snapshot(
        path: impl AsRef<Path>, id: Identity, rule: R, snapshot: impl Read + Seek,
        pin: &SnapshotPin, expected: &Head,
    ) -> io::Result<Recovered<R>> {
        Self::pending_at(path, id, rule, snapshot, pin, expected, None).map(|(writer, _)| writer)
    }

    /// As for [Self::resolve_from_snapshot], including one matching
    /// successor in the projection only if its complete frame survived.
    /// Returns its decisions, or None if the verified file ends at previous.
    pub fn resolve_pending_from_snapshot(
        path: impl AsRef<Path>, id: Identity, rule: R, snapshot: impl Read + Seek,
        pin: &SnapshotPin, previous: &Head, attempted: &[Event<R::Input>],
    ) -> io::Result<(Recovered<R>, Option<Vec<R::Decision>>)> {
        Self::pending_at(path, id, rule, snapshot, pin, previous, Some(attempted))
    }

    fn pending_at(
        path: impl AsRef<Path>, id: Identity, rule: R, snapshot: impl Read + Seek,
        pin: &SnapshotPin, expected: &Head, attempted: Option<&[Event<R::Input>]>,
    ) -> io::Result<(Recovered<R>, Option<Vec<R::Decision>>)> {
        let mut file = Local::lock(path)?;
        let mut reader = io::BufReader::new(&mut file.0);
        let mut pending = Pending::default();
        let Restored { owner, parent, header, .. } =
            restore(&mut reader, id, rule, snapshot, pin, expected, Prefix::Pending(&mut pending))?;
        let mode = Reopen::Project(&mut pending, attempted);
        let (checked, resolved) = Checked::finish(reader, header, owner, parent, expected, mode)?;
        let decisions = match (attempted, resolved) {
            (Some(events), Some(group)) => Some(pending.advance(events, group)?),
            _ => None,
        };
        Ok((Recovered::new(file.resume(checked)?, pending), decisions))
    }
}

enum Prefix<'a> {
    Skip,
    Authenticate,
    Pending(&'a mut dyn RestorePending),
}

pub(super) struct Restored<R: JournalRule> {
    pub(super) end: u64,
    pub(super) owner: Owner<R>,
    pub(super) parent: String,
    pub(super) header: String,
}

fn restore<R: JournalRule>(
    journal: &mut (impl Read + Seek),
    id: Identity,
    rule: R,
    mut snapshot: impl Read + Seek,
    pin: &SnapshotPin,
    expected: &Head,
    prefix: Prefix<'_>,
) -> io::Result<Restored<R>>
where
    R::State: DeserializeOwned,
{
    journal.rewind()?;
    let header = check_header(journal, id, &rule)?;
    let start = journal.stream_position()?;
    let index = read_index(&mut snapshot, pin, expected, &header, start, &prefix)?;
    let matches = match &prefix {
        Prefix::Skip => {
            journal.seek(SeekFrom::Start(index.journal_end - HASH_BYTES as u64))?;
            let mut parent = [0; HASH_BYTES];
            journal.read_exact(&mut parent)?;
            parent == index.head.sha256.as_bytes()
        }
        Prefix::Authenticate | Prefix::Pending(_) => {
            authenticate(journal, index.journal_end - start, header.clone(), &index.head.sha256)?
        }
    };
    if !matches {
        return Err(invalid("journal differs at snapshot boundary"));
    }

    decode(snapshot, pin, index, id.slots, rule, prefix)
}

pub(super) fn authenticate(
    journal: impl Read, length: u64, mut parent: String, expected: &str,
) -> io::Result<bool> {
    // A valid final digest alone cannot detect damage to an
    // earlier frame. Verify every payload and v1 parent link up
    // to the pinned byte boundary, without decoding event data.
    let mut bytes = Vec::new();
    let mut frames = journal.take(length);
    while let Some(hash) = read_frame(&mut frames, &mut bytes)? {
        if !bytes.strip_prefix(b"[\"").and_then(|s| s.strip_prefix(parent.as_bytes()))
            .is_some_and(|s| s.starts_with(b"\","))
        {
            return Err(invalid("broken parent link before snapshot"));
        }
        parent = hash;
    }
    Ok(frames.limit() == 0 && parent == expected)
}

fn read_index(
    snapshot: &mut (impl Read + Seek), pin: &SnapshotPin, expected: &Head,
    header: &str, start: u64, prefix: &Prefix<'_>,
) -> io::Result<Index> {
    let mut bytes = Vec::new();
    snapshot.seek(SeekFrom::Start(pin.index_offset))?;
    snapshot.take(MAX_BYTES as u64 + 1).read_to_end(&mut bytes)?;
    if bytes.len() > MAX_BYTES || sha256_hex(&bytes) != pin.sha256 {
        return Err(invalid("snapshot index differs from pin"));
    }
    let index: Index = serde_json::from_slice(&bytes)?;
    let format = match (prefix, index.state_pages) {
        (Prefix::Pending(_), Some(n)) if n > 0 && n <= index.pages.len() => PENDING,
        (Prefix::Skip | Prefix::Authenticate, None) => FORMAT,
        _ => return Err(invalid("wrong snapshot projection")),
    };
    if index.format != format || index.header_sha256 != header {
        return Err(invalid("incompatible snapshot or journal"));
    }
    if index.head.next > expected.next
        || index.head.sha256.len() != HASH_BYTES
        || !index.head.sha256.bytes().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f'))
        || index.journal_end < start
        || (index.head.next == 0) != (index.journal_end == start)
        || (index.head.next == 0) != (index.head.sha256 == header)
    {
        return Err(invalid("snapshot outside requested history"));
    }
    Ok(index)
}

fn decode<R: JournalRule>(
    mut snapshot: impl Read + Seek, pin: &SnapshotPin, index: Index, slots: u32, rule: R,
    mut prefix: Prefix<'_>,
) -> io::Result<Restored<R>>
where
    R::State: DeserializeOwned,
{
    let state_pages = index.state_pages.unwrap_or(index.pages.len());
    let mut bytes = Vec::new();
    snapshot.rewind()?;
    let mut states = Vec::new();
    for (page, (size, digest)) in index.pages.into_iter().enumerate() {
        if size == 0 || size as usize > MAX_BYTES {
            return Err(invalid("invalid snapshot page length"));
        }
        bytes.resize(size as usize, 0);
        snapshot.read_exact(&mut bytes)?;
        if sha256_hex(&bytes) != digest {
            return Err(invalid("corrupt snapshot page"));
        }
        for line in bytes.split(|b| *b == b'\n') {
            if page >= state_pages {
                let Prefix::Pending(view) = &mut prefix else { unreachable!() };
                view.row(line, slots, index.head.next)?;
                continue;
            }
            if states.len() >= slots as usize {
                return Err(invalid("extra snapshot state"));
            }
            let state: R::State = serde_json::from_slice(line)?;
            check_encoding(line, &state)?;
            states.push(state);
        }
    }
    if states.len() != slots as usize || snapshot.stream_position()? != pin.index_offset {
        return Err(invalid("snapshot does not cover exactly the declared slots and bytes"));
    }
    let owner = Owner {
        rule,
        states: states.into_boxed_slice(),
        next: index.head.next,
        scratch: Vec::with_capacity(1),
    };
    Ok(Restored { owner, parent: index.head.sha256, header: index.header_sha256, end: index.journal_end })
}

// Frozen locally from a tracked writer. The private image keeps the
// decoded index with its pages, so a simulation need never regenerate a
// potentially large header. There is no external import through this path.
pub(super) struct Image {
    bytes: Vec<u8>,
    pin: SnapshotPin,
    index: Index,
}

impl Image {
    pub(super) fn capture<R: SingleFlight, S>(
        writer: &Journal<R, S>, pending: &Pending<R::Effect>,
    ) -> io::Result<Self>
    where
        R::State: DeserializeOwned + PartialEq,
        R::Effect: DeserializeOwned + PartialEq,
    {
        let mut bytes = Vec::new();
        let pin = pending.snapshot(writer, &mut bytes)?;
        let index = serde_json::from_slice(&bytes[pin.index_offset as usize..])?;
        Ok(Self { bytes, pin, index })
    }

    pub(super) fn head(&self) -> &Head {
        &self.index.head
    }

    pub(super) fn restore<R: SingleFlight>(
        &self, rule: R, slots: u32, pending: &mut Pending<R::Effect>,
    ) -> io::Result<Restored<R>>
    where
        R::State: DeserializeOwned,
        R::Effect: DeserializeOwned,
    {
        decode(io::Cursor::new(&self.bytes), &self.pin, self.index.clone(), slots, rule,
               Prefix::Pending(pending))
    }
}

/// Validate the checkpoint against the requested stream and rule without
/// needing a copy of the earlier journal. Only an independently trusted
/// pin vouches for those earlier events and their projection.
fn detached<R: JournalRule>(
    id: Identity, rule: R, mut snapshot: impl Read + Seek, pin: &SnapshotPin,
    expected: &Head, prefix: Prefix<'_>,
) -> io::Result<(Restored<R>, Vec<u8>)>
where
    R::State: DeserializeOwned,
{
    let mut frame = super::header(id, &rule)?;
    let header = frame.seal();
    let index = read_index(&mut snapshot, pin, expected, &header, frame.0.len() as u64, &prefix)?;
    let restored = decode(snapshot, pin, index, id.slots, rule, prefix)?;
    Ok((restored, frame.0))
}

// Both kinds of writer continue at the checkpoint's logical byte boundary.
pub(super) fn pending_base<R: SingleFlight>(
    id: Identity, rule: R, snapshot: impl Read + Seek, pin: &SnapshotPin, expected: &Head,
    pending: &mut Pending<R::Effect>,
) -> io::Result<(Restored<R>, Vec<u8>)>
where
    R::State: DeserializeOwned,
    R::Effect: DeserializeOwned,
{
    detached(id, rule, snapshot, pin, expected, Prefix::Pending(pending))
}

/// Fork a state-only checkpoint with only the successor frames available.
/// Supply the complete snapshot, its independent pin, the frames starting
/// immediately after the cut (no header), and an independent final head.
/// No earlier events, publication evidence or write authority are recovered.
pub fn history_from_tail<R: JournalRule + Clone>(
    id: Identity, rule: R, snapshot: impl Read + Seek, pin: &SnapshotPin,
    suffix: impl Read, expected: &Head,
) -> io::Result<History<R, Owner<R>>>
where
    R::State: DeserializeOwned + Clone,
{
    let (restored, _) = detached(id, rule, snapshot, pin, expected, Prefix::Skip)?;
    restored.history(suffix, expected)
}

impl<R: JournalRule + Clone> Restored<R>
where
    R::State: Clone,
{
    fn history(self, suffix: impl Read, expected: &Head) -> io::Result<History<R, Owner<R>>> {
        let start = self.owner.fork();
        let mut groups = Vec::new();
        let (owner, head) = scan_tail(suffix, self.owner, self.parent, Some(expected), Some(&mut groups))?;
        Ok(History { start, head, owner, groups })
    }
}

/// A read-only copy of a tracked writer's committed state. Retains only
/// current slot states and pending effects. No local lock or dispatcher.
pub struct Replica<R: SingleFlight> {
    owner: Owner<R>,
    head: Head,
}

impl<R: SingleFlight> AsRef<Owner<R>> for Replica<R> {
    fn as_ref(&self) -> &Owner<R> {
        &self.owner
    }
}

impl<R: SingleFlight> Replica<R>
where
    R::State: DeserializeOwned,
    R::Effect: DeserializeOwned,
{
    /// Start at a tracked writer's checkpoint and check the exact suffix.
    /// Both pins must be trusted independently. The suffix begins with
    /// the next frame, or is empty if the checkpoint is the requested tip.
    pub fn open(
        id: Identity, rule: R, snapshot: impl Read + Seek, pin: &SnapshotPin,
        suffix: impl Read, expected: &Head,
    ) -> io::Result<Recovered<R, Self>> {
        let mut pending = Pending::default();
        let (Restored { owner, parent, .. }, _) =
            pending_base(id, rule, snapshot, pin, expected, &mut pending)?;
        let head = Head { next: owner.next_offset(), sha256: parent };
        Recovered::new(Self { owner, head }, pending).advance(suffix, expected)
    }
}

impl<R: SingleFlight> Recovered<R, Replica<R>> {
    pub fn head(&self) -> &Head {
        &self.writer.head
    }

    /// Consume only complete successor frames. Failure consumes the view
    /// without exposing any partially verified state or pending effects.
    pub fn advance(self, suffix: impl Read, expected: &Head) -> io::Result<Self> {
        let Self { writer, mut pending } = self;
        let (owner, head) = scan_tail(
            suffix, writer.owner, writer.head.sha256, Some(expected), Some(&mut pending),
        )?;
        Ok(Self::new(Replica { owner, head }, pending))
    }
}
