//! Reference group commit. A frame contains the ordered inputs, decisions,
//! requests and observed state. Cold storage is separate from decoded replay.
use super::{At, Event, Owner, Rule};
use serde::{de::DeserializeOwned, Serialize};
use std::collections::BTreeSet;
use std::fs::File;
use std::io::{self, ErrorKind, Read, Seek, Write};
use std::path::Path;

mod snapshot;
pub use snapshot::{recover_from_snapshot, SnapshotPin};

// Share the repository's offline SHA-256 without linking the JVM verifier.
#[path = "../../lib/src/digest.rs"]
#[allow(dead_code)]
mod digest;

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
        Effect: Serialize + Clone,
        State: Serialize,
    >
{
}

impl<R> JournalRule for R
where
    R: Rule + Serialize,
    R::Input: Serialize + DeserializeOwned + PartialEq,
    R::Decision: Serialize,
    R::Effect: Serialize + Clone,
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

impl Local {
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

/// Receipts retain their own head even after the writer advances.
pub struct Committed<R: Rule> {
    pub head: Head,
    pub receipts: Vec<Receipt<R>>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub struct EffectId<'a> {
    pub batch: &'a str,
    pub offset: u64,
    pub ordinal: usize,
}

impl<R: Rule> Committed<R> {
    pub fn requests(&self) -> impl Iterator<Item = (EffectId<'_>, &R::Effect)> {
        self.receipts.iter().flat_map(|r| {
            r.effects.iter().enumerate().map(|(ordinal, request)| {
                let key = EffectId {
                    batch: &self.head.sha256,
                    offset: r.at.offset,
                    ordinal,
                };
                (key, request)
            })
        })
    }
}

type Group<R> = (Vec<Event<<R as Rule>::Input>>, Committed<R>);

/// A verified, decoded history for repeated offline review.
pub struct History<R: Rule> {
    owner: Owner<R>,
    groups: Vec<Group<R>>,
}

impl<R: Rule> History<R> {
    pub fn owner(&self) -> &Owner<R> {
        &self.owner
    }

    pub fn groups(&self) -> impl Iterator<Item = (&[Event<R::Input>], &Committed<R>)> {
        self.groups.iter().map(|(inputs, batch)| (inputs.as_slice(), batch))
    }

    /// Rebuild the prefix before offset. Keep the returned owner as a warm
    /// snapshot and call fork() on it for each proposed suffix.
    pub fn prefix(&self, offset: u64) -> io::Result<Owner<R>>
    where
        R: Clone,
    {
        if offset > self.owner.next_offset() {
            return Err(invalid("fork point past verified history"));
        }
        let mut owner = Owner::new(self.owner.rule.clone(), self.owner.states.len());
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

pub struct Journal<R: Rule, S = Local> {
    owner: Owner<R>,
    head: Head,
    header_sha256: String,
    end: u64,
    store: S,
}

// Little-endian length, canonical payload, then its SHA-256. Every group
// starts with the previous hash, so removing or swapping groups breaks it.
fn frame(payload: &[u8]) -> io::Result<(Vec<u8>, String)> {
    if payload.len() > MAX_BYTES {
        return Err(invalid("journal frame exceeds 16 MiB"));
    }
    let hash = digest::sha256_hex(payload);
    let mut bytes = Vec::with_capacity(4 + payload.len() + HASH_BYTES);
    bytes.extend_from_slice(&(payload.len() as u32).to_le_bytes());
    bytes.extend_from_slice(payload);
    bytes.extend_from_slice(hash.as_bytes());
    Ok((bytes, hash))
}

fn read_frame(reader: &mut impl Read) -> io::Result<Option<(Vec<u8>, String)>> {
    let mut len = [0; 4];
    if reader.read(&mut len[..1])? == 0 {
        return Ok(None);
    }
    reader.read_exact(&mut len[1..])?;
    let n = u32::from_le_bytes(len) as usize;
    if n > MAX_BYTES {
        return Err(invalid("invalid frame length"));
    }
    let mut payload = vec![0; n];
    reader.read_exact(&mut payload)?;
    let mut hash = [0; HASH_BYTES];
    reader.read_exact(&mut hash)?;
    let actual = digest::sha256_hex(&payload);
    if hash != actual.as_bytes() {
        return Err(invalid("corrupt journal frame"));
    }
    Ok(Some((payload, actual)))
}

// Bound memory while encoding, including for large states. Avoid building
// an oversized uncommittable frame before discovering the length limit.
struct Payload(Vec<u8>);

impl Write for Payload {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        if bytes.len() > MAX_BYTES - self.0.len() {
            return Err(invalid("journal frame exceeds 16 MiB"));
        }
        self.0.extend_from_slice(bytes);
        Ok(bytes.len())
    }

    fn flush(&mut self) -> io::Result<()> {
        Ok(())
    }
}

impl Payload {
    fn line(&mut self, value: &impl Serialize) -> io::Result<()> {
        if !self.0.is_empty() {
            self.write_all(b"\n")?;
        }
        serde_json::to_writer(self, value)?;
        Ok(())
    }
}

fn header(id: Identity, rule: &impl Serialize) -> io::Result<Vec<u8>> {
    if id.stream.is_empty() || id.revision.is_empty() || id.slots == 0 {
        return Err(invalid("missing stream, revision or slots"));
    }
    let mut out = Payload(Vec::new());
    out.line(&(FORMAT, id, rule))?;
    Ok(out.0)
}

impl<R: Rule, S> Journal<R, S> {
    pub fn owner(&self) -> &Owner<R> {
        &self.owner
    }

    pub fn head(&self) -> &Head {
        &self.head
    }
}

impl<R: JournalRule, S: Store> Journal<R, S> {
    /// The store must be empty and positioned at its start.
    pub fn create(mut store: S, id: Identity, rule: R) -> io::Result<Self> {
        let (bytes, sha256) = frame(&header(id, &rule)?)?;
        store.persist(&bytes)?;
        Ok(Self {
            owner: Owner::new(rule, id.slots as usize),
            header_sha256: sha256.clone(),
            end: bytes.len() as u64,
            head: Head { next: 0, sha256 },
            store,
        })
    }

    /// Consumes the writer. On any error discard speculative state and
    /// recover before admitting more work. No receipt escapes on failure.
    pub fn commit(
        mut self,
        first: u64,
        events: &[Event<R::Input>],
    ) -> io::Result<(Self, Committed<R>)> {
        let mut staged = Vec::new();
        let body = batch(&mut self.owner, &self.head.sha256, first, events, |at, decision, effects| {
            staged.push(Receipt { at, decision, effects: effects.to_vec() });
        })?;
        let (bytes, sha256) = frame(&body)?;
        self.end = self.end.checked_add(bytes.len() as u64).ok_or_else(|| invalid("journal length overflow"))?;
        self.store.persist(&bytes)?;
        self.head = Head { next: self.owner.next_offset(), sha256 };
        let committed = Committed { head: self.head.clone(), receipts: staged };
        Ok((self, committed))
    }
}

fn batch<R: JournalRule>(
    owner: &mut Owner<R>,
    parent: &str,
    first: u64,
    events: &[Event<R::Input>],
    mut stage: impl FnMut(At, R::Decision, &[R::Effect]),
) -> io::Result<Vec<u8>> {
    if events.is_empty() {
        return Err(invalid("empty journal batch"));
    }
    let mut out = Payload(Vec::new());
    out.line(&(parent, first, events))?;
    // A lossy serializer could create a journal its own writer cannot read.
    let (_, _, decoded): (&str, u64, Vec<Event<R::Input>>) = serde_json::from_slice(&out.0)?;
    if decoded != events {
        return Err(invalid("input does not round trip"));
    }
    let mut written = Ok(());
    owner.replay(first, events, |at, decision, effects| {
        if written.is_ok() {
            written = out.line(&(&decision, effects));
            stage(at, decision, effects);
        }
    }).map_err(|e| invalid(e.to_string()))?;
    written?;

    // A growing state written at each event would make a group quadratic.
    // Compare each touched slot once, after the entire group.
    for slot in events.iter().map(|e| e.run).collect::<BTreeSet<_>>() {
        out.line(&(slot, owner.state(slot).unwrap()))?;
    }
    Ok(out.0)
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
    let (owner, _) = scan(reader, id, rule, Some(pin), Some(&mut groups))?;
    Ok(History { owner, groups })
}

fn scan<R: JournalRule>(
    mut reader: impl Read,
    id: Identity,
    rule: R,
    pin: Option<&Head>,
    groups: Option<&mut Vec<Group<R>>>,
) -> io::Result<(Owner<R>, Head)> {
    let parent = check_header(&mut reader, id, &rule)?;
    scan_tail(reader, Owner::new(rule, id.slots as usize), parent, pin, groups)
}

fn check_header(reader: &mut impl Read, id: Identity, rule: &impl Serialize) -> io::Result<String> {
    let (metadata, parent) = read_frame(reader)?.ok_or_else(|| invalid("missing header"))?;
    if metadata != header(id, rule)? {
        return Err(invalid("unexpected history, configuration or rule revision"));
    }
    Ok(parent)
}

fn scan_tail<R: JournalRule>(
    mut reader: impl Read,
    mut owner: Owner<R>,
    mut parent: String,
    pin: Option<&Head>,
    mut groups: Option<&mut Vec<Group<R>>>,
) -> io::Result<(Owner<R>, Head)> {
    while let Some((payload, hash)) = read_frame(&mut reader)? {
        let line = payload.split(|b| *b == b'\n').next().unwrap();
        let (previous, first, events): (&str, u64, Vec<Event<R::Input>>) = serde_json::from_slice(line)?;
        if previous != parent {
            return Err(invalid("broken parent link"));
        }
        let mut receipts = Vec::new();
        let expected = batch(&mut owner, &parent, first, &events, |at, decision, effects| {
            if groups.is_some() {
                receipts.push(Receipt { at, decision, effects: effects.to_vec() });
            }
        })?;
        if expected != payload {
            let line = expected.split(|b| *b == b'\n')
                .zip(payload.split(|b| *b == b'\n'))
                .position(|(a, b)| a != b);
            let detail = match line {
                Some(0) => format!("input encoding differs at offset {first}"),
                Some(n) if n <= events.len() => format!("outcome differs at offset {}", first + n as u64 - 1),
                _ => format!("state differs after batch at offset {first}"),
            };
            return Err(invalid(detail));
        }
        if let Some(kept) = &mut groups {
            let head = Head { next: owner.next_offset(), sha256: hash.clone() };
            kept.push((events, Committed { head, receipts }));
        }
        parent = hash;
    }
    let head = Head { next: owner.next_offset(), sha256: parent };
    if pin.is_some_and(|p| *p != head) {
        return Err(invalid("history does not reach the exact pinned head"));
    }
    Ok((owner, head))
}

impl<R: JournalRule> Journal<R, Local> {
    /// Resume only a fully checked history at an externally known head.
    /// Never truncate a tail or resubmit effects during recovery.
    pub fn resume(path: impl AsRef<Path>, id: Identity, rule: R, pin: &Head) -> io::Result<Self> {
        let mut file = File::options().read(true).append(true).open(path)?;
        file.try_lock()?;
        let header_sha256 = check_header(&mut file, id, &rule)?;
        let start = Owner::new(rule, id.slots as usize);
        let (owner, head) = scan_tail(&mut file, start, header_sha256.clone(), Some(pin), None)?;
        let end = file.stream_position()?;
        file.sync_data()?;
        Ok(Self { owner, head, header_sha256, end, store: Local(file) })
    }
}
