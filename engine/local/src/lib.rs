//! Cooperating local processes take a directory lock for one read or append.
//! The child command never inherits the lock. An intent survives a lost reply.
use itl_engine::{journal::{self, Head, History, Journal, Local, LocalResume}, Event, Owner};
use itl_standard::{project, Archive, Decision, Id, Index, Record, View};
use serde::{Deserialize, Serialize};
use std::{
    env, fs::{self, DirBuilder, File}, io::{self, BufReader, Read, Write},
    os::unix::{ffi::OsStrExt, fs::{DirBuilderExt, FileExt, MetadataExt, OpenOptionsExt}},
    path::{Component, Path, PathBuf}, time::{Duration, Instant},
};

mod snapshot;
mod payload;
pub use payload::{DETAIL, APPLICATION, MissingPayload, PAYLOAD_LIMIT};

pub type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

/// Maximum number of observations in a single local commit.
pub const MAX_RECORDS: usize = 4096;

/// Allocate a new record or participant ID. Keep it on transport retries.
pub fn fresh() -> Result<Id> {
    let mut bytes = [0; 16];
    getrandom::fill(&mut bytes).map_err(|_| "cannot create a random ID")?;
    Ok(Id(u128::from_be_bytes(bytes)))
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Tip {
    head: Head,
    pending: Vec<Event<Record>>,
}

/// A consistent snapshot. Readers share the directory lock. A writable
/// handle holds it exclusively until drop or append. Drop the store or
/// detach a reader before doing any external work.
pub struct Store {
    writable: bool,
    dir: PathBuf,
    stream: String,
    lock: Option<File>,
    head: Option<Head>,
    resume: Option<LocalResume<Archive>>,
    revision: Option<String>,
    index: Owner<Index>,
}

fn private(path: &Path, directory: bool) -> Result<bool> {
    let meta = match path.symlink_metadata() {
        Ok(m) => m,
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => return Ok(false),
        Err(e) => return Err(e.into()),
    };
    check_private(&meta, directory)?;
    Ok(true)
}

fn check_private(meta: &fs::Metadata, directory: bool) -> Result<()> {
    // SAFETY: geteuid has no arguments or preconditions.
    if meta.uid() != unsafe { libc::geteuid() } || meta.mode() & 0o077 != 0
        || (directory && !meta.is_dir()) || (!directory && (!meta.is_file() || meta.nlink() != 1))
    {
        return Err("expected private, owner-only local state".into());
    }
    Ok(())
}

// A writer may extend this file after capture. Never reopen it by name
// or infer its physical end from a requested revision.
struct Captured {
    head: Head,
    file: File,
    length: u64,
}

impl Captured {
    fn open(path: &Path, head: Head) -> Result<Self> {
        let file = File::options().read(true).custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK).open(path)?;
        let meta = file.metadata()?;
        check_private(&meta, false)?;
        Ok(Self { head, file, length: meta.len() })
    }

    fn reader(&self) -> Prefix<'_> { Prefix { source: self, offset: 0 } }
}

// File::try_clone shares the seek position. Independent rechecks instead
// address each read by its own offset, even when sharing one capture.
struct Prefix<'a> {
    source: &'a Captured,
    offset: u64,
}

impl Read for Prefix<'_> {
    fn read(&mut self, buf: &mut [u8]) -> io::Result<usize> {
        let limit = (self.source.length - self.offset).min(buf.len() as u64) as usize;
        if limit == 0 { return Ok(0); }
        let n = self.source.file.read_at(&mut buf[..limit], self.offset)?;
        if n == 0 {
            return Err(io::Error::new(io::ErrorKind::UnexpectedEof, "journal truncated after capture"));
        }
        self.offset += n as u64;
        Ok(n)
    }
}

fn folder(path: &Path) -> Result<()> {
    match DirBuilder::new().mode(0o700).create(path) {
        Err(e) if e.kind() != std::io::ErrorKind::AlreadyExists => return Err(e.into()),
        _ => {}
    }
    if !private(path, true)? { return Err("private directory unavailable".into()); }
    Ok(())
}

fn location(root: &Path, create: bool) -> Result<PathBuf> {
    let home = env::var_os("XDG_STATE_HOME").filter(|p| !p.is_empty()).map(PathBuf::from)
        .or_else(|| env::var_os("HOME").map(|p| PathBuf::from(p).join(".local/state")))
        .ok_or("no private state directory configured")?;
    let root = root.canonicalize()?;
    let base = home.join("itl");
    if !home.is_absolute() || base.starts_with(&root) || home.components().any(|c| c == Component::ParentDir) {
        return Err("state must be an absolute path outside the worktree".into());
    }
    // Reject symlink redirection before creating even an intermediate directory.
    for parent in home.ancestors() {
        match parent.symlink_metadata() {
            Ok(m) if !m.is_dir() => return Err("unsafe state directory".into()),
            Err(e) if e.kind() != std::io::ErrorKind::NotFound => return Err(e.into()),
            _ => {}
        }
    }
    let git = root.join(".git").symlink_metadata()?;
    let mut scope = root.as_os_str().as_bytes().to_vec();
    scope.extend_from_slice(&git.dev().to_le_bytes());
    scope.extend_from_slice(&git.ino().to_le_bytes());
    let dir = base.join(journal::sha256_hex(&scope));
    if dir.starts_with(&root) { return Err("state would enter the worktree".into()); }
    if create {
        DirBuilder::new().recursive(true).mode(0o700).create(home)?;
        folder(&base)?;
        folder(&dir)?;
    } else {
        private(&base, true)?;
    }
    Ok(dir)
}

fn wait_until(deadline: Instant, attempt: impl Fn() -> std::result::Result<(), fs::TryLockError>) -> Result<()> {
    loop {
        match attempt() {
            Ok(()) => return Ok(()),
            Err(fs::TryLockError::WouldBlock) if Instant::now() < deadline =>
                std::thread::sleep(Duration::from_millis(5)),
            Err(e) => return Err(e.into()),
        }
    }
}

// The directory lock remains authoritative, including for older clients.
// The second lock lasts only through admission. Its inode must stay stable
// across tip replacements and must never be unlinked to signal completion.
fn directory_lock(dir: &Path, write: bool, timeout: Duration) -> Result<File> {
    let directory = File::open(dir)?;
    let path = dir.join("writer.lock");
    let exists = private(&path, false)?;
    let deadline = Instant::now() + timeout;
    let acquire = |file: &File| wait_until(deadline, || {
        if write { file.try_lock() } else { file.try_lock_shared() }
    });
    // A reader waiting behind an active writer keeps its shared place at
    // the gate. Otherwise the next writer can take it between every poll.
    // Read-only copies and older histories may have no gate.
    let gate = if write || exists {
        let file = File::options().read(!write).write(write).create(write).truncate(false).mode(0o600)
            .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK).open(path)?;
        acquire(&file)?;
        Some(file)
    } else {
        None
    };
    acquire(&directory)?;
    drop(gate);
    Ok(directory)
}

impl Store {
    /// Locate a stream without opening its files, even if replay fails.
    pub fn location(root: &Path) -> Result<PathBuf> { location(root, false) }

    /// Read the standard view without initializing storage.
    pub fn read(root: &Path) -> Result<Self> {
        Ok(Self::read_with_history(root)?.0)
    }

    /// Keep the verified group boundaries for a projection of part of the journal.
    pub fn read_with_history(root: &Path) -> Result<(Self, Option<History<Archive>>)> {
        Self::read_at(root, None)
    }

    /// Verify the complete worktree journal, then project through a selected
    /// group. None selects the current head. This handle is always read-only.
    pub fn read_at(root: &Path, revision: Option<&str>) -> Result<(Self, Option<History<Archive>>)> {
        Self::lock(location(root, false)?, false)?.indexed_at(revision)
    }

    /// Read a fully checked archive for a custom projection. Release the
    /// lock before returning and skip building the default view.
    pub fn read_history(root: &Path) -> Result<History<Archive>> {
        Self::lock(location(root, false)?, false)?.history()
    }

    /// Acquire exclusive access and reconcile any interrupted append.
    pub fn writer(root: &Path) -> Result<Self> {
        Ok(Self::writer_with_history(root)?.0)
    }

    /// The pinned groups used to construct the writer's view, if the
    /// stream already exists. Append still verifies the journal on disk.
    pub fn writer_with_history(root: &Path) -> Result<(Self, Option<History<Archive>>)> {
        Self::lock(location(root, true)?, true)?.indexed()
    }

    /// The directory name binds the stream. This also works on a private
    /// copy with the same name, without the original worktree or any VCS.
    pub fn offline(dir: PathBuf) -> Result<Self> {
        Ok(Self::offline_with_history(dir)?.0)
    }

    /// As read_with_history, using a private copy without a worktree.
    pub fn offline_with_history(dir: PathBuf) -> Result<(Self, Option<History<Archive>>)> {
        Self::offline_at(dir, None)
    }

    /// As read_at, using a private copy without a worktree.
    pub fn offline_at(dir: PathBuf, revision: Option<&str>) -> Result<(Self, Option<History<Archive>>)> {
        Self::lock_copy(dir)?.indexed_at(revision)
    }

    /// Verify a private archive without materializing the standard view.
    pub fn offline_history(dir: PathBuf) -> Result<History<Archive>> {
        Self::lock_copy(dir)?.history()
    }

    fn lock_copy(dir: PathBuf) -> Result<Self> {
        if !private(&dir, true)? { return Err("missing history directory".into()); }
        let store = Self::lock(dir, false)?;
        if store.head.is_none() { return Err("missing journal".into()); }
        Ok(store)
    }

    pub fn path(&self) -> &Path { &self.dir }
    pub fn view(&self) -> &View { self.index.state(0).unwrap() }
    pub fn count(&self) -> u64 { self.index.next_offset() }

    /// Release a reader's lock, retaining its verified index for streaming
    /// projections. Writers leave committed payloads in place. Each payload
    /// is still checked against its original digest when opened. Keep the
    /// directory in place until the reader finishes.
    pub fn detach(mut self) -> Result<Self> {
        if self.writable { return Err("cannot detach a writer".into()); }
        self.lock = None;
        Ok(self)
    }

    // Only establishes privacy, exclusion and the intended head. Never
    // expose this handle until history() has verified every frame.
    fn lock(dir: PathBuf, write: bool) -> Result<Self> {
        let stream = dir.file_name().and_then(|p| p.to_str()).ok_or("missing stream ID")?.to_owned();
        let mut store = Self { writable: write, dir, stream, lock: None, head: None, resume: None,
                               revision: None, index: Owner::new(Index, 1) };
        if !private(&store.dir, true)? { return Ok(store); }
        store.lock = Some(directory_lock(&store.dir, write, Duration::from_secs(2))?);
        let path = store.dir.join("events");
        let pin = store.dir.join("tip");
        if !private(&path, false)? {
            if private(&pin, false)? { return Err("missing journal".into()); }
            return Ok(store);
        }
        if !private(&pin, false)? { return Err("missing journal head".into()); }
        let mut tip: Tip = serde_json::from_reader(File::open(pin)?)?;
        let identity = Archive::identity(&store.stream);
        if !tip.pending.is_empty() {
            if !write {
                return Err("unfinished append, run this in the original worktree to reconcile it\n  echo '[]' | itl events append".into());
            }
            let (writer, committed) = Journal::resolve(&path, identity, Archive, &tip.head, &tip.pending)?;
            let writer = match committed {
                Some(_) => writer,
                None => writer.commit(tip.head.next, &tip.pending)?.0,
            };
            tip.head = writer.head().clone();
            tip.pending.clear();
            store.save(&tip)?;
        }
        store.head = Some(tip.head);
        Ok(store)
    }

    fn indexed(self) -> Result<(Self, Option<History<Archive>>)> {
        self.indexed_at(None)
    }

    fn indexed_at(mut self, revision: Option<&str>) -> Result<(Self, Option<History<Archive>>)> {
        let Some(head) = &self.head else {
            if revision.is_some() { return Err("unknown revision in empty history".into()); }
            return Ok((self, None));
        };
        self.revision = revision.map(str::to_owned);
        let history = if self.writable {
            if revision.is_some() { return Err("cannot write at an earlier revision".into()); }
            let (history, resume) = LocalResume::prepare(
                self.dir.join("events"), Archive::identity(&self.stream), Archive, head,
            )?;
            self.resume = Some(resume);
            history
        } else {
            self.history()?
        };
        self.index = project(&history, Index)?;
        Ok((self, Some(history)))
    }

    /// Recheck the full journal and return the same selected history.
    pub fn history(&self) -> Result<History<Archive>> {
        let head = self.head.as_ref().ok_or("no recorded history")?;
        if self.lock.is_none() { return Err("cannot reopen the journal from a detached view".into()); }
        let file = BufReader::new(File::open(self.dir.join("events"))?);
        // The physical head still guards the entire file, including its
        // tail. Only the in-memory view stops at the selected revision.
        let history = journal::history(file, Archive::identity(&self.stream), Archive, head)?;
        match &self.revision {
            Some(pin) => Ok(history.into_revision(pin)?),
            None => Ok(history),
        }
    }

    fn save(&self, tip: &Tip) -> Result<()> {
        let temp = self.dir.join(format!("tip-{}", crate::fresh()?));
        let mut file = File::options().create_new(true).write(true).mode(0o600).open(&temp)?;
        file.write_all(&serde_json::to_vec(tip)?)?;
        file.sync_all()?;
        fs::rename(temp, self.dir.join("tip"))?;
        self.lock.as_ref().ok_or("missing store lock")?.sync_all()?;
        Ok(())
    }

    /// Consume the handle even on error. A speculative view never escapes.
    pub fn append(self, rows: Vec<Record>) -> Result<()> {
        self.append_with_head(rows).map(drop)
    }

    /// Return the committed group boundary only after clearing the intent.
    /// Keep it across external work to check the full prefix on return.
    pub fn append_with_head(mut self, rows: Vec<Record>) -> Result<Head> {
        if !self.writable || self.lock.is_none() { return Err("read-only store".into()); }
        if rows.is_empty() { return Err("no observations to append".into()); }
        let events: Vec<_> = rows.into_iter().map(|input| Event { run: 0, input }).collect();
        // Check the product limit before persisting any intent. Half a v1
        // frame leaves ample room for offsets and up to 4096 unit receipts.
        if events.len() > MAX_RECORDS || serde_json::to_vec(&events)?.len() > 8 * 1024 * 1024 {
            return Err("batch exceeds 4096 observations or 8 MiB".into());
        }
        let first = self.count();
        let mut valid = true;
        self.index.replay(first, &events, |_, decision, _| {
            valid &= matches!(decision, Decision::Applied | Decision::Duplicate | Decision::Opaque);
        })?;
        if !valid { return Err("conflicting or unsupported observation".into()); }
        let path = self.dir.join("events");
        let writer = match self.head {
            None => Journal::create(Local::create(&path)?, Archive::identity(&self.stream), Archive)?,
            Some(_) => self.resume.take().ok_or("missing verified writer")?.resume(&path)?,
        };
        let intent = Tip { head: writer.head().clone(), pending: events };
        self.save(&intent)?;
        let (writer, _) = writer.commit(first, &intent.pending)?;
        let clean = Tip { head: writer.head().clone(), pending: vec![] };
        self.save(&clean)?;
        Ok(clean.head)
    }
}

#[test]
fn a_waiting_writer_defers_later_readers_until_it_enters_or_leaves() {
    use std::os::unix::fs::symlink;
    let dir = env::temp_dir().join(format!("itl-test-{}", fresh().unwrap()));
    DirBuilder::new().mode(0o700).create(&dir).unwrap();
    let path = dir.join("writer.lock");
    let enter = |write| directory_lock(&dir, write, Duration::ZERO);
    let early = enter(false).unwrap();
    assert!(!path.exists());
    assert!(enter(true).is_err());
    // Hold the same admission lock a writer takes while the first view
    // drains. Check both paths with a single try, independent of scheduling.
    let gate = File::open(&path).unwrap();
    gate.try_lock().unwrap();
    assert!(enter(false).is_err());
    drop(early);
    assert!(enter(false).is_err());
    assert!(enter(true).is_err());
    gate.unlock().unwrap();

    let writer = enter(true).unwrap();
    assert!(enter(false).is_err());
    gate.try_lock().unwrap(); // neither an active writer nor a refused reader keeps it
    drop(gate);
    drop(writer);
    let a = enter(false).unwrap();
    let b = enter(false).unwrap();
    drop((a, b));
    fs::remove_file(&path).unwrap();
    symlink(dir.join("target"), &path).unwrap();
    assert!(enter(true).is_err());
    assert!(enter(false).is_err());
    assert!(!dir.join("target").exists());
    fs::remove_dir_all(dir).unwrap();
}

#[test]
fn readers_wait_together_between_two_writers() {
    use fs::TryLockError::WouldBlock;
    let dir = env::temp_dir().join(format!("itl-test-{}", fresh().unwrap()));
    DirBuilder::new().mode(0o700).create(&dir).unwrap();
    let first = directory_lock(&dir, true, Duration::ZERO).unwrap();
    let gate = File::open(dir.join("writer.lock")).unwrap();
    let reader = std::thread::scope(|scope| {
        let next = scope.spawn(|| directory_lock(&dir, false, Duration::from_secs(2)).unwrap());
        // Wait for the shared gate, keeping the directory exclusively
        // locked. No guess about when the other thread will run is needed.
        let deadline = Instant::now() + Duration::from_secs(1);
        loop {
            match gate.try_lock() {
                Err(WouldBlock) => break,
                Err(error) => panic!("{error}"),
                Ok(()) => gate.unlock().unwrap(),
            }
            assert!(Instant::now() < deadline, "reader did not reserve its place");
            std::thread::sleep(Duration::from_millis(1));
        }
        gate.try_lock_shared().unwrap();
        gate.unlock().unwrap();
        assert!(matches!(gate.try_lock(), Err(WouldBlock)));
        drop(first);
        next.join().unwrap()
    });
    // A second writer can now queue, but cannot enter until the reader leaves.
    gate.try_lock().unwrap();
    let second = File::open(&dir).unwrap();
    assert!(matches!(second.try_lock(), Err(WouldBlock)));
    drop(reader);
    second.try_lock().unwrap();
    fs::remove_dir_all(dir).unwrap();
}

#[test]
fn simultaneous_readers_exclude_writers_until_the_last_view_closes() {
    use itl_standard::{Agent, Client, Fact, Source};
    use std::fs::TryLockError::WouldBlock;

    let dir = env::temp_dir().join(format!("itl-test-{}", fresh().unwrap()));
    DirBuilder::new().mode(0o700).create(&dir).unwrap();
    let open = || Store::lock(dir.clone(), true).unwrap().indexed().unwrap().0;
    let writer = open();
    let probe = File::open(&dir).unwrap();
    assert!(matches!(probe.try_lock_shared(), Err(WouldBlock)));
    let session = |id| Record::new(Id(id), Source::Harness, Fact::Session {
        agent: Agent { id: Id(1), client: Client::Other },
    });
    let head = writer.append_with_head(vec![session(2)]).unwrap();
    open().append(vec![session(3)]).unwrap();
    let latest = Store::offline(dir.clone()).unwrap();
    // Check nonblocking first so a regression doesn't wait for the timeout.
    probe.try_lock_shared().unwrap();
    probe.unlock().unwrap();
    let (earlier, _) = Store::offline_at(dir.clone(), Some(&head.sha256)).unwrap();
    assert!(earlier.view().session(Id(3)).is_none());
    assert!(latest.view().session(Id(3)).is_some());
    assert!(matches!(probe.try_lock(), Err(WouldBlock)));
    drop(latest);
    assert!(matches!(probe.try_lock(), Err(WouldBlock)));
    let pinned = earlier.detach().unwrap();
    probe.try_lock().unwrap();
    drop(probe);
    assert!(pinned.history().is_err());
    assert!(pinned.view().session(Id(2)).is_some());
    assert!(pinned.view().session(Id(3)).is_none());
    assert!(pinned.append(vec![session(4)]).is_err());
    assert!(open().detach().is_err());
    fs::remove_dir_all(dir).unwrap();
}

#[test]
fn a_verified_archive_cannot_authorize_a_write_after_the_file_changes() {
    use itl_standard::{Agent, Client, Fact, Source};
    let dir = env::temp_dir().join(format!("itl-test-{}", fresh().unwrap()));
    DirBuilder::new().mode(0o700).create(&dir).unwrap();
    let session = |id| Record::new(Id(id), Source::Harness, Fact::Session {
        agent: Agent { id: Id(1), client: Client::Other },
    });
    let open = || Store::lock(dir.clone(), true).unwrap().indexed().unwrap();
    let (writer, archive) = open();
    assert!(archive.is_none());
    let first = writer.append_with_head(vec![session(2)]).unwrap();
    open().0.append(vec![session(3)]).unwrap();
    let (earlier, history) = Store::offline_at(dir.clone(), Some(&first.sha256)).unwrap();
    assert_eq!(history.unwrap().head(), &first);
    assert_eq!(earlier.history().unwrap().head(), &first);
    assert_eq!(earlier.count(), first.next);
    assert!(earlier.view().session(Id(3)).is_none());
    assert!(earlier.append(vec![session(4)]).is_err());
    let (writer, archive) = open();
    let archive = archive.unwrap();
    assert_eq!(writer.count(), archive.head().next);
    assert_eq!(writer.view(), project(&archive, Index).unwrap().state(0).unwrap());
    let tip = fs::read(dir.join("tip")).unwrap();
    let events = dir.join("events");
    let mut bytes = fs::read(&events).unwrap();
    bytes.pop();
    fs::write(&events, &bytes).unwrap();
    assert!(writer.history().is_err());
    assert!(writer.append(vec![session(4)]).is_err());
    assert_eq!(archive.groups().len(), 2);
    assert!(Store::offline_at(dir.clone(), Some(&first.sha256)).is_err());
    assert_eq!(fs::read(&events).unwrap(), bytes);
    assert_eq!(fs::read(dir.join("tip")).unwrap(), tip);
    assert!(Store::offline_history(dir.clone()).is_err());
    fs::remove_dir_all(dir).unwrap();
}
