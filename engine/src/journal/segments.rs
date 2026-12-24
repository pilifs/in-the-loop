//! A local, single-writer partition with sealed generations. Rotation
//! preserves every v1 frame and the global byte and event coordinates.
//! A pinned checkpoint vouches for earlier state and pending requests.
//! Use [reader] with [super::history] to audit the archived bytes too.
//!
//! Requires a private, stable directory on a filesystem supporting exclusive
//! directory locks, atomic rename and directory sync. All writers cooperate.
//! Neither file replacement by third parties nor remote fencing is supported.
use super::{
    checksum, frame_len, invalid, pending::Pending, read_frame, snapshot, Checked, Event, Frame, Head,
    Identity, Journal, Recovered, Reopen, SingleFlight, SnapshotPin, Store, HASH_BYTES,
};
use serde::{de::DeserializeOwned, Deserialize, Serialize};
use std::cell::Cell;
use std::fs::{self, File};
use std::io::{self, Read, Seek, Write};
use std::marker::PhantomData;
use std::path::{Path, PathBuf};

// Invalid v1 frame length. A plain Local writer cannot reopen even the
// first generation through a different lock.
const MAGIC: &[u8] = b"ITLSEG01";
const CURRENT: &str = "CURRENT";

/// Retain independently of the directory, alongside the latest [Head].
/// A rotation changes this pin even though the event head stays the same.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Pin {
    number: u64,
    sha256: String,
}

#[derive(Serialize, Deserialize)]
struct Base {
    parent: String,
    start: u64,
    checkpoint: Option<(Pin, SnapshotPin)>,
}

struct Directory {
    root: PathBuf,
    lock: File,
}

impl Directory {
    fn lock(path: &Path) -> io::Result<Self> {
        let root = path.canonicalize()?;
        let lock = File::open(&root)?;
        lock.try_lock()?;
        Ok(Self { root, lock })
    }

    // A crash can leave an entire staged generation behind. Never
    // overwrite it, infer authority from its number or reuse its bytes.
    fn allocate(&self, mut number: u64) -> io::Result<(u64, PathBuf)> {
        loop {
            let path = folder(&self.root, number);
            match fs::create_dir(&path) {
                Ok(()) => return Ok((number, path)),
                Err(e) if e.kind() == io::ErrorKind::AlreadyExists => number = successor(number)?,
                Err(e) => return Err(e),
            }
        }
    }
}

fn successor(n: u64) -> io::Result<u64> {
    n.checked_add(1).ok_or_else(|| invalid("generation overflow"))
}

fn folder(root: &Path, number: u64) -> PathBuf {
    root.join(format!("{number:016x}"))
}

struct Segment {
    pin: Pin,
    file: File,
    start: u64,
}

impl Segment {
    fn create(path: &Path, number: u64, base: Base) -> io::Result<Self> {
        let mut frame = Frame::default();
        frame.line(&(number, &base))?;
        let pin = Pin { number, sha256: frame.seal() };
        let mut file = File::options().read(true).append(true).create_new(true).open(path.join("events"))?;
        file.write_all(MAGIC)?;
        file.write_all(&frame.0)?;
        file.sync_all()?;
        File::open(path)?.sync_all()?;
        Ok(Self { pin, file, start: base.start })
    }

    // Check the segment being sealed while it is still authoritative.
    // Later writable restarts may never read this file again.
    fn check(&self, dir: &Directory, end: u64, head: &Head) -> io::Result<()> {
        let (mut file, base) = open(&dir.root, &self.pin, false)?;
        let start = file.stream_position()?;
        if base.checkpoint.is_none() && read_frame(&mut file, &mut Vec::new())?.as_ref() != Some(&base.parent) {
            return Err(invalid("invalid initial segment header"));
        }
        let skipped = file.stream_position()? - start;
        let length = end.checked_sub(base.start).and_then(|n| n.checked_sub(skipped))
            .ok_or_else(|| invalid("short active segment"))?;
        let mut reader = io::BufReader::new(file);
        if !snapshot::authenticate(&mut reader, length, base.parent, &head.sha256)? {
            return Err(invalid("active segment differs from the committed head"));
        }
        super::require_end(&mut reader)
    }

    fn publish(&self, dir: &Directory) -> io::Result<()> {
        let path = folder(&dir.root, self.pin.number);
        let staged = path.join("prepared");
        let mut marker = File::create_new(&staged)?;
        marker.write_all(&serde_json::to_vec(&self.pin)?)?;
        marker.sync_all()?;
        let source = File::open(path)?;
        source.sync_all()?;
        dir.lock.sync_all()?;
        fs::rename(staged, dir.root.join(CURRENT))?;
        dir.lock.sync_all()?;
        source.sync_all()
    }
}

fn open(root: &Path, pin: &Pin, append: bool) -> io::Result<(File, Base)> {
    let path = folder(root, pin.number).join("events");
    let mut file = File::options().read(true).append(append).open(path)?;
    let mut tag = [0; MAGIC.len()];
    file.read_exact(&mut tag)?;
    let mut payload = Vec::new();
    if tag != MAGIC || read_frame(&mut file, &mut payload)?.as_ref() != Some(&pin.sha256) {
        return Err(invalid("wrong segment prologue or generation pin"));
    }
    let (number, base): (u64, Base) = serde_json::from_slice(&payload)?;
    let valid = match &base.checkpoint {
        None => number == 0 && base.start == 0,
        Some((prior, _)) => prior.number < number && base.start > 0,
    };
    if pin.number != number || !valid {
        return Err(invalid("inconsistent segment boundary"));
    }
    Ok((file, base))
}

/// Observe the current selector, e.g. after losing an activation response.
/// Compare against a separately retained candidate or predecessor pin.
/// Reading this file alone cannot authenticate a checkpoint.
pub fn active(path: impl AsRef<Path>) -> io::Result<Pin> {
    let mut bytes = Vec::new();
    File::open(path.as_ref().join(CURRENT))?.take(257).read_to_end(&mut bytes)?;
    let pin: Pin = serde_json::from_slice(&bytes)?;
    if bytes.len() > 256 || serde_json::to_vec(&pin)? != bytes {
        return Err(invalid("invalid segment selector"));
    }
    Ok(pin)
}

/// The lock belongs to the partition and survives changes of active file.
pub struct Segments {
    dir: Directory,
    current: Segment,
}

impl Store for Segments {
    fn persist(&mut self, frame: &[u8]) -> io::Result<()> {
        self.current.file.write_all(frame)?;
        self.current.file.sync_data()
    }
}

pub type Writer<R> = Recovered<R, Journal<R, Segments>>;

fn new_private(path: &Path) -> io::Result<()> {
    let mut options = fs::DirBuilder::new();
    #[cfg(unix)]
    {
        use std::os::unix::fs::DirBuilderExt;
        options.mode(0o700);
    }
    options.create(path)
}

/// Start a new partition in a new directory. The parent must already exist.
pub fn create<R: SingleFlight>(
    path: impl AsRef<Path>, id: Identity, rule: R,
) -> io::Result<Writer<R>> {
    let header = super::header(id, &rule)?.seal();
    let path = path.as_ref();
    new_private(path)?;
    let dir = Directory::lock(path)?;
    File::open(dir.root.parent().ok_or_else(|| invalid("missing partition parent"))?)?.sync_all()?;
    let (number, folder) = dir.allocate(0)?;
    let current = Segment::create(&folder, number, Base { parent: header, start: 0, checkpoint: None })?;
    let writer = Journal::create(Segments { dir, current }, id, rule)?;
    writer.store.current.publish(&writer.store.dir)?;
    writer.track_pending()
}

/// No appends are possible between staging the checkpoint and switching
/// the selector. Dropping the stage leaves the predecessor authoritative.
pub struct Rotation<R: SingleFlight> {
    writer: Writer<R>,
    next: Segment,
}

impl<R: SingleFlight> Rotation<R> {
    pub fn generation(&self) -> &Pin {
        &self.next.pin
    }

    /// Retain both pins before calling. An I/O error can leave either
    /// selector durable. Inspect [active] and reopen under the lock.
    pub fn activate(mut self) -> io::Result<Writer<R>> {
        let store = &mut self.writer.writer.store;
        self.next.publish(&store.dir)?;
        store.current = self.next;
        Ok(self.writer)
    }
}

impl<R: SingleFlight> Writer<R> {
    pub fn generation(&self) -> &Pin {
        &self.writer.store.current.pin
    }

    /// Seal a nonempty group prefix without changing its head or effect IDs.
    pub fn stage(self) -> io::Result<Rotation<R>>
    where
        R::State: DeserializeOwned + PartialEq,
        R::Effect: DeserializeOwned + PartialEq,
    {
        let store = &self.writer.store;
        let start = self.committed_bytes();
        if self.head().next == 0 || start <= store.current.start {
            return Err(invalid("no new commits to rotate"));
        }
        store.current.check(&store.dir, start, self.head())?;
        let (number, path) = store.dir.allocate(successor(self.generation().number)?)?;
        let mut snapshot = File::create_new(path.join("snapshot"))?;
        let pin = self.snapshot(io::BufWriter::new(&mut snapshot))?;
        snapshot.sync_all()?;
        let base = Base {
            parent: self.head().sha256.clone(), start,
            checkpoint: Some((self.generation().clone(), pin)),
        };
        let next = Segment::create(&path, number, base)?;
        store.dir.lock.sync_all()?;
        Ok(Rotation { writer: self, next })
    }
}

/// Check the exact active generation, tracked snapshot and tail under lock.
pub fn resume<R: SingleFlight>(
    path: impl AsRef<Path>, id: Identity, rule: R, generation: &Pin, expected: &Head,
) -> io::Result<Writer<R>>
where
    R::State: DeserializeOwned,
    R::Effect: DeserializeOwned,
{
    reopen(Directory::lock(path.as_ref())?, id, rule, generation, expected, Tail::Exact).map(|(writer, _)| writer)
}

/// Reopen from the last head the caller saved and the byte where it ended.
/// A writer can stop between a commit and the save. Under the lock, each
/// complete group after that head is one it finished, so return those too.
/// Remove a final write that never completed. For inputs that identify their
/// own request. Otherwise retain the batch and use [resolve].
///
/// This syncs only what it changes or returns. If the writer of what the
/// caller saw may not have synced it, the caller saves that with [Part::save],
/// and the partition's folder if that writer may have begun this generation.
pub fn follow<R: SingleFlight>(
    path: impl AsRef<Path>, id: Identity, rule: R, generation: &Pin, seen: &Head, end: u64,
) -> io::Result<(Writer<R>, Vec<Group<R::Input>>)>
where
    R::State: DeserializeOwned,
    R::Effect: DeserializeOwned,
{
    let dir = Directory::lock(path.as_ref())?;
    let part = part(&dir.root, generation)?;
    // Never cut the file at a position that was not a boundary.
    if !part.ends(seen, end)? {
        return Err(invalid("the last seen head does not end there"));
    }
    let mut later: Vec<Group<R::Input>> = Vec::new();
    let mut last = (seen.clone(), end);
    while let Some(group) = part.group(last.1)? {
        if (&group.parent, group.first) != (&last.0.sha256, last.0.next) {
            return Err(invalid("a later group does not follow the last seen head"));
        }
        last = (group.head.clone(), group.end);
        later.push(group);
    }
    if !later.is_empty() { part.save(end, last.1)?; }
    reopen(dir, id, rule, generation, &last.0, Tail::Follow(last.1)).map(|(writer, _)| (writer, later))
}

/// Whether a group begins here, as far as these bytes go. Its length comes
/// first, and the last byte of that is too low to be in any text.
fn begins(bytes: &[u8]) -> bool {
    bytes.len() > 4 && bytes[3] <= 1 && bytes[4..].iter().zip(b"[\"").all(|(byte, start)| byte == start)
        && bytes.iter().skip(6).take(HASH_BYTES).all(u8::is_ascii_hexdigit)
}

/// One committed group and its place in the logical journal.
#[derive(Clone, Debug, PartialEq)]
pub struct Group<I> {
    pub parent: String,
    pub first: u64,
    pub events: Vec<Event<I>>,
    pub head: Head,
    /// Where the next group begins.
    pub end: u64,
}

impl<I: DeserializeOwned> Group<I> {
    /// Read a frame that begins at `at` and has the right digest.
    pub(super) fn decode(payload: &[u8], sha256: String, at: u64) -> io::Result<Self> {
        let line = payload.split(|b| *b == b'\n').next().unwrap();
        let (parent, first, events): (String, u64, Vec<Event<I>>) = serde_json::from_slice(line)?;
        let next = first.checked_add(events.len() as u64).ok_or_else(|| invalid("offset overflow"))?;
        let end = at.checked_add((4 + payload.len() + HASH_BYTES) as u64)
            .ok_or_else(|| invalid("journal length overflow"))?;
        Ok(Self { parent, first, events, head: Head { next, sha256 }, end })
    }
}

/// A segment opened to read one group at a time. Digests inside the file
/// expose damage. Only an audit proves that a group belongs to the history.
pub struct Part {
    path: PathBuf,
    file: File,
    base: Base,
    offset: u64,
    // Every read moves the file's one position, so each thread needs its own.
    unshared: PhantomData<Cell<()>>,
}

/// Open a segment by its pin, whether sealed or active. Needs no lock.
pub fn part(path: impl AsRef<Path>, generation: &Pin) -> io::Result<Part> {
    let (mut file, base) = open(path.as_ref(), generation, false)?;
    let offset = file.stream_position()?;
    Ok(Part { path: folder(path.as_ref(), generation.number).join("events"), file, base, offset, unshared: PhantomData })
}

impl Part {
    /// The segment before this one.
    pub fn previous(&self) -> Option<&Pin> {
        self.base.checkpoint.as_ref().map(|(pin, _)| pin)
    }

    /// Write the groups between two boundaries once more, and sync them. Their
    /// writer may have been killed before the sync. Or the sync failed, which
    /// Linux tells only once. It then takes the data for saved, and later syncs
    /// do nothing.
    pub fn save(&self, from: u64, to: u64) -> io::Result<()> {
        let mut left = to.checked_sub(from).ok_or_else(|| invalid("boundaries out of order"))?;
        let offset = self.seek(from)?;
        let len = self.file.metadata()?.len();
        if offset > len || left > len - offset { return Err(invalid("save beyond the segment")); }
        match File::options().write(true).open(&self.path) {
            Ok(mut file) => {
                file.seek(io::SeekFrom::Start(offset))?;
                // Catching up may span many groups. Keep memory bounded and
                // actually write each byte again, even on the same file.
                let mut bytes = vec![0; left.min(64 * 1024) as usize];
                while left > 0 {
                    let n = left.min(bytes.len() as u64) as usize;
                    (&self.file).read_exact(&mut bytes[..n])?;
                    file.write_all(&bytes[..n])?;
                    left -= n as u64;
                }
                file.sync_data()
            }
            // Only another sync could still say yes to a write that is lost.
            Err(e) if matches!(e.kind(), io::ErrorKind::PermissionDenied | io::ErrorKind::ReadOnlyFilesystem) => Err(io::Error::new(
                e.kind(), format!("the last entries may not be on the disk yet, and only somebody with write access can save them ({e})"),
            )),
            Err(e) => Err(e),
        }
    }

    fn seek(&self, at: u64) -> io::Result<u64> {
        let offset = at.checked_sub(self.base.start).and_then(|n| n.checked_add(self.offset))
            .ok_or_else(|| invalid("position before the segment"))?;
        (&self.file).seek(io::SeekFrom::Start(offset))?;
        Ok(offset)
    }

    /// The digest before this segment's groups, and where the first begins.
    /// Only the first segment has a header between the two.
    pub fn start(&self) -> io::Result<(&str, u64)> {
        let mut first = self.base.start;
        if self.previous().is_none() {
            self.seek(first)?;
            let mut header = Vec::new();
            if read_frame(&mut &self.file, &mut header)?.as_ref() != Some(&self.base.parent) {
                return Err(invalid("invalid initial segment header"));
            }
            first += (4 + header.len() + HASH_BYTES) as u64;
        }
        Ok((&self.base.parent, first))
    }

    /// Whether the group that made this head ends at `at`. Every frame ends
    /// with its own digest, including the initial header.
    pub fn ends(&self, head: &Head, at: u64) -> io::Result<bool> {
        if at == self.base.start && self.previous().is_some() {
            return Ok(head.sha256 == self.base.parent);
        }
        let mut hash = [0; HASH_BYTES];
        let Some(before) = at.checked_sub(HASH_BYTES as u64) else { return Ok(false) };
        if self.seek(before)? + HASH_BYTES as u64 > self.file.metadata()?.len() { return Ok(false); }
        (&self.file).read_exact(&mut hash)?;
        Ok(hash == head.sha256.as_bytes())
    }

    /// Whether everything from `at` on can be one write that never finished.
    /// Anything else was complete once, so it is damage. After a power cut, a
    /// file system can have a file's new length and give zeros for lost blocks.
    fn unfinished(&self, at: u64, size: u64, left: u64) -> io::Result<bool> {
        // Even a completely blank tail must fit in one frame. Bound the
        // read before allocating space for a potentially damaged file.
        if left > (4 + super::MAX_BYTES + HASH_BYTES) as u64 { return Ok(false); }
        self.seek(at)?;
        let mut rest = vec![0; left as usize];
        (&self.file).read_exact(&mut rest)?;
        let zeros = |bytes: &[u8]| bytes.iter().all(|byte| *byte == 0);
        let Some((length, text)) = rest.split_at_checked(4) else { return Ok(true) };
        if zeros(text) { return Ok(true); }
        // The next write starts only once this one is saved.
        if (1..rest.len()).any(|next| begins(&rest[next..])) { return Ok(false); }
        let (payload, hash) = text.split_at(text.len().saturating_sub(HASH_BYTES));
        if checksum(payload, hash).is_ok() { return Ok(false); }
        // A lost block leaves zeros up to the end, or many of them. A single
        // one can be a space with a flipped bit.
        let lost = text.ends_with(&[0]) || text.windows(2).any(|two| two == [0, 0]);
        Ok(zeros(length) || left < size || (left == size && lost))
    }

    /// The group that begins at `at`, or none if it is the last write and never
    /// finished.
    pub fn group<I: DeserializeOwned>(&self, at: u64) -> io::Result<Option<Group<I>>> {
        let left = self.file.metadata()?.len().saturating_sub(self.seek(at)?);
        let mut len = [0; 4];
        if left < len.len() as u64 { return Ok(None); }
        (&self.file).read_exact(&mut len)?;
        let size = (len.len() + frame_len(len)? + HASH_BYTES) as u64;
        let mut payload = Vec::new();
        self.seek(at)?;
        let read = if left < size { None } else {
            match read_frame(&mut &self.file, &mut payload) {
                Err(e) if e.kind() == io::ErrorKind::InvalidData => None,
                read => read?,
            }
        };
        let Some(sha256) = read else {
            return if self.unfinished(at, size, left)? { Ok(None) } else { Err(invalid("corrupt journal frame")) };
        };
        Group::decode(&payload, sha256, at).map(Some)
    }
}

/// Resolve one uncertain commit within the active segment, never across
/// a change of generation. Includes the decisions only if it survived.
pub fn resolve<R: SingleFlight>(
    path: impl AsRef<Path>, id: Identity, rule: R, generation: &Pin, previous: &Head,
    attempted: &[Event<R::Input>],
) -> io::Result<(Writer<R>, Option<Vec<R::Decision>>)>
where
    R::State: DeserializeOwned,
    R::Effect: DeserializeOwned,
{
    reopen(Directory::lock(path.as_ref())?, id, rule, generation, previous, Tail::Resolve(attempted))
}

enum Tail<'a, I> {
    Exact,
    Resolve(&'a [Event<I>]),
    Follow(u64),
}

fn reopen<R: SingleFlight>(
    dir: Directory, id: Identity, rule: R, generation: &Pin, expected: &Head,
    tail: Tail<'_, R::Input>,
) -> io::Result<(Writer<R>, Option<Vec<R::Decision>>)>
where
    R::State: DeserializeOwned,
    R::Effect: DeserializeOwned,
{
    if active(&dir.root)? != *generation {
        return Err(invalid("stale segment generation"));
    }
    let (mut file, base) = open(&dir.root, generation, true)?;
    let offset = file.stream_position()?;
    // Only follow may stop at the last complete group. Check that prefix
    // against the active generation, snapshot and rule before trimming.
    let (length, attempted) = match tail {
        Tail::Exact => (u64::MAX, None),
        Tail::Resolve(events) => (u64::MAX, Some(events)),
        Tail::Follow(end) => (end.checked_sub(base.start).ok_or_else(|| invalid("position before the segment"))?, None),
    };
    let reader = io::BufReader::new((&mut file).take(length));
    let mut pending = Pending::default();
    let (mut checked, resolved) = if let Some((_, pin)) = base.checkpoint {
        let snapshot = File::open(folder(&dir.root, generation.number).join("snapshot"))?;
        let (snapshot::Restored { owner, parent, header, end }, _) = snapshot::pending_base(
            id, rule, io::BufReader::new(snapshot), &pin, expected, &mut pending,
        )?;
        if parent != base.parent || end != base.start {
            return Err(invalid("snapshot differs from segment boundary"));
        }
        Checked::finish(reader, header, owner, parent, expected, Reopen::Project(&mut pending, attempted))?
    } else {
        Checked::read(reader, id, rule, expected, Reopen::Project(&mut pending, attempted))?
    };
    if base.start == 0 && checked.header_sha256 != base.parent {
        return Err(invalid("wrong partition header"));
    }
    // Take reports positions relative to the start of the segment body.
    checked.end = base.start.checked_add(checked.end)
        .ok_or_else(|| invalid("invalid logical journal length"))?;
    let decisions = match (attempted, resolved) {
        (Some(events), Some(group)) => Some(pending.advance(events, group)?),
        _ => None,
    };
    if let Tail::Follow(end) = tail {
        if checked.end != end { return Err(invalid("wrong end of the last complete group")); }
        let physical = offset.checked_add(length).ok_or_else(|| invalid("segment size overflow"))?;
        if file.metadata()?.len() > physical {
            file.set_len(physical)?;
            file.sync_all()?;
        }
    }
    if !matches!(tail, Tail::Follow(_)) {
        file.sync_data()?;
        dir.lock.sync_all()?;
    }
    let current = Segment { pin: generation.clone(), file, start: base.start };
    let writer = checked.attach(Segments { dir, current });
    Ok((Recovered::new(writer, pending), decisions))
}

/// Copy a partition up to `end`, a boundary in the given generation, into a
/// new directory. Its writer may go on. The copy resumes with the same pins.
pub fn export(path: impl AsRef<Path>, generation: &Pin, end: u64, target: impl AsRef<Path>) -> io::Result<()> {
    let (root, target) = (path.as_ref(), target.as_ref());
    new_private(target)?;
    let copy = |from: &mut dyn Read, to: PathBuf| -> io::Result<u64> {
        let mut file = File::create_new(to)?;
        let size = io::copy(from, &mut file)?;
        file.sync_all()?;
        Ok(size)
    };
    let mut next = Some((generation.clone(), end));
    while let Some((pin, end)) = next {
        let part = part(root, &pin)?;
        let (from, to) = (folder(root, pin.number), folder(target, pin.number));
        fs::create_dir(&to)?;
        let size = part.seek(end)?;
        (&part.file).seek(io::SeekFrom::Start(0))?;
        if copy(&mut (&part.file).take(size), to.join("events"))? != size {
            return Err(invalid("a segment stops before its boundary"));
        }
        if part.previous().is_some() { copy(&mut File::open(from.join("snapshot"))?, to.join("snapshot"))?; }
        File::open(&to)?.sync_all()?;
        next = part.previous().map(|previous| (previous.clone(), part.base.start));
    }
    copy(&mut serde_json::to_vec(generation)?.as_slice(), target.join(CURRENT))?;
    File::open(target)?.sync_all()
}

/// Check the snapshots needed to copy a partition and resume its writer.
/// An archive reader only needs the events, so it can still audit them
/// independently if one of these snapshots is lost.
pub fn check_snapshots<R: SingleFlight + Clone>(
    path: impl AsRef<Path>, id: Identity, rule: R, generation: &Pin, expected: &Head,
) -> io::Result<()>
where
    R::State: DeserializeOwned,
    R::Effect: DeserializeOwned,
{
    let root = path.as_ref();
    let mut current = generation.clone();
    loop {
        let (_, base) = open(root, &current, false)?;
        let Some((previous, pin)) = base.checkpoint else { return Ok(()) };
        let snapshot = File::open(folder(root, current.number).join("snapshot"))?;
        let (restored, _) = snapshot::pending_base(
            id, rule.clone(), io::BufReader::new(snapshot), &pin, expected, &mut Pending::default(),
        )?;
        if restored.parent != base.parent || restored.end != base.start {
            return Err(invalid("snapshot differs from segment boundary"));
        }
        current = previous;
    }
}

/// Stream the original v1 journal through the selected generation,
/// independent of the checkpoints. Use a pinned history reader to check
/// the payload, rule, head and EOF. Concurrent appends can invalidate EOF.
pub fn reader(path: impl AsRef<Path>, generation: &Pin) -> io::Result<impl Read> {
    let root = path.as_ref().canonicalize()?;
    let mut parts = Vec::new();
    let mut pin = generation.clone();
    let mut end = None;
    loop {
        let (mut file, base) = open(&root, &pin, false)?;
        let offset = file.stream_position()?;
        let n = file.metadata()?.len().checked_sub(offset).ok_or_else(|| invalid("missing segment"))?;
        if end.is_some_and(|e| base.start.checked_add(n) != Some(e)) {
            return Err(invalid("wrong sealed segment size"));
        }
        parts.push((pin, offset));
        let Some((previous, _)) = base.checkpoint else { break };
        pin = previous;
        end = Some(base.start);
    }
    Ok(Archive { root, parts, file: None })
}

struct Archive {
    root: PathBuf,
    parts: Vec<(Pin, u64)>,
    file: Option<File>,
}

impl Read for Archive {
    fn read(&mut self, buf: &mut [u8]) -> io::Result<usize> {
        if buf.is_empty() {
            return Ok(0);
        }
        loop {
            if let Some(file) = &mut self.file {
                let n = file.read(buf)?;
                if n > 0 { return Ok(n); }
            }
            let Some((pin, offset)) = self.parts.pop() else { return Ok(0) };
            let mut file = File::open(folder(&self.root, pin.number).join("events"))?;
            file.seek(io::SeekFrom::Start(offset))?;
            self.file = Some(file);
        }
    }
}
