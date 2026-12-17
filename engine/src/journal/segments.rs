//! A local, single-writer partition with sealed generations. Rotation
//! preserves every v1 frame and the global byte and event coordinates.
//! A pinned checkpoint vouches for earlier state and pending requests.
//! Use [reader] with [super::history] to audit the archived bytes too.
//!
//! Requires a private, stable directory on a filesystem supporting exclusive
//! directory locks, atomic rename and directory sync. All writers cooperate.
//! Neither file replacement by third parties nor remote fencing is supported.
use super::{
    invalid, pending::Pending, read_frame, snapshot, Checked, Event, Frame, Head,
    Identity, Journal, Recovered, Reopen, SingleFlight, SnapshotPin, Store,
};
use serde::{de::DeserializeOwned, Deserialize, Serialize};
use std::fs::{self, File};
use std::io::{self, Read, Seek, Write};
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

/// Start a new partition in a new directory. The parent must already exist.
pub fn create<R: SingleFlight>(
    path: impl AsRef<Path>, id: Identity, rule: R,
) -> io::Result<Writer<R>> {
    let header = super::header(id, &rule)?.seal();
    let path = path.as_ref();
    let mut options = fs::DirBuilder::new();
    #[cfg(unix)]
    {
        use std::os::unix::fs::DirBuilderExt;
        options.mode(0o700);
    }
    options.create(path)?;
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
    reopen(path.as_ref(), id, rule, generation, expected, None).map(|(writer, _)| writer)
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
    reopen(path.as_ref(), id, rule, generation, previous, Some(attempted))
}

fn reopen<R: SingleFlight>(
    path: &Path, id: Identity, rule: R, generation: &Pin, expected: &Head,
    attempted: Option<&[Event<R::Input>]>,
) -> io::Result<(Writer<R>, Option<Vec<R::Decision>>)>
where
    R::State: DeserializeOwned,
    R::Effect: DeserializeOwned,
{
    let dir = Directory::lock(path)?;
    if active(&dir.root)? != *generation {
        return Err(invalid("stale segment generation"));
    }
    let (mut file, base) = open(&dir.root, generation, true)?;
    let offset = file.stream_position()?;
    let reader = io::BufReader::new(&mut file);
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
    checked.end = checked.end.checked_sub(offset).and_then(|n| base.start.checked_add(n))
        .ok_or_else(|| invalid("invalid logical journal length"))?;
    let decisions = match (attempted, resolved) {
        (Some(events), Some(group)) => Some(pending.advance(events, group)?),
        _ => None,
    };
    file.sync_data()?;
    dir.lock.sync_all()?;
    let current = Segment { pin: generation.clone(), file, start: base.start };
    let writer = checked.attach(Segments { dir, current });
    Ok((Recovered::new(writer, pending), decisions))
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
