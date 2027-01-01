//! Cooperating local processes lock the directory to capture a read boundary or append.
//! The child command never inherits the lock. An intent survives a lost reply.
use itl_engine::{journal::{self, tail::{self, Groups, AROUND}, Head, History, LocalResume}, Event, Owner};
use itl_standard::{project, Agent, Archive, Decision, Fact, Id, Index, Invocation, Oid, Record, View};
use serde::{Deserialize, Serialize};
use std::{
    collections::HashSet, env, ffi::CString, fs::{self, DirBuilder, File}, io::{self, BufReader, Read, Write},
    os::unix::{ffi::OsStrExt, fs::{DirBuilderExt, FileExt, MetadataExt, OpenOptionsExt}},
    path::{Component, Path, PathBuf}, time::{Duration, Instant},
};

pub mod agents;
pub mod provenance;
#[cfg(all(feature = "inbox-lab", target_os = "linux"))]
pub mod inbox;
mod ends;
use ends::Ends;
mod lookup;
pub use lookup::{hook_launches, Attachment, Lookup};
mod pack;
use pack::{Packs, Part, PARTS};
mod past;
mod rows;
mod snapshot;
pub use snapshot::rename_new;
pub mod work;
mod payload;
use payload::Payloads;
pub use payload::{DETAIL, APPLICATION, MissingPayload, PAYLOAD_LIMIT};
pub mod upkeep;
mod waiting;
pub use waiting::{Asked, Together};

pub type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

/// Maximum number of observations in a single local commit.
pub const MAX_RECORDS: usize = 4096;

/// Allocate a new record or participant ID. Keep it on transport retries.
pub fn fresh() -> Result<Id> {
    let mut bytes = [0; 16];
    getrandom::fill(&mut bytes).map_err(|_| "cannot create a random ID")?;
    Ok(Id(u128::from_be_bytes(bytes)))
}

/// How far the journal is known to reach. While a group is being written, also
/// what is in it.
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Tip {
    head: Head,
    pending: Vec<Event<Record>>,
}

/// The tip of a history in a later format. An older itl refuses it and prints this name in its error.
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Fence {
    head: Head,
    pending: Vec<()>,
    #[serde(rename = "this history needs a newer itl")]
    format: u32,
}

/// What a history's folder holds.
enum Found {
    Nothing,
    First(Tip),
    Second(Ends),
}

impl Found {
    fn load(dir: &Path, stream: &str) -> Result<Self> {
        let (journal, tip) = (private(&dir.join("events"), false)?, private(&dir.join("tip"), false)?);
        match (journal, tip) {
            (true, true) => {
                let text = fs::read(dir.join("tip"))?;
                match serde_json::from_slice(&text) {
                    Ok(tip) => Ok(Self::First(tip)),
                    Err(error) => match serde_json::from_slice(&text) {
                        Ok(Fence { format: 2, .. }) => Ok(Self::Second(Ends::load(dir)?)),
                        Ok(Fence { .. }) => Err("this history needs a newer itl".into()),
                        Err(_) => Err(error.into()),
                    }
                }
            }
            (false, false) => Ok(Self::Nothing),
            (false, true) => Err("missing journal".into()),
            (true, false) => {
                // The first writer can stop between the two. It has written at most the header by then.
                let (header, _) = tail::beginning(Archive::identity(stream), &Archive)?;
                let mut bytes = Vec::new();
                File::open(dir.join("events"))?.take(header.len() as u64 + 1).read_to_end(&mut bytes)?;
                if !torn(&bytes, &header) { return Err("missing journal head".into()); }
                Ok(Self::Nothing)
            }
        }
    }
}

impl Tip {
    /// Its content is synced, its name is not.
    fn save(&self, dir: &Path) -> Result<()> {
        let text = serde_json::to_vec(self)?;
        Ok(payload::install(&dir.join(format!("tip-{}", fresh()?)), &dir.join("tip"), |file| file.write_all(&text))?)
    }
}

/// Whether a write of these bytes could have left this, if it was interrupted anywhere. After a power cut, a
/// file system can give zeros for blocks that it lost.
fn torn(left: &[u8], sent: &[u8]) -> bool {
    left.len() <= sent.len() && left.iter().zip(sent).all(|(left, sent)| left == sent || *left == 0)
}

/// An intent is there, and nobody holds the lock.
#[derive(Debug)]
struct Unfinished;

impl std::fmt::Display for Unfinished {
    fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
        f.write_str("unfinished append, run this in the original worktree to reconcile it\n  echo '[]' | itl events append")
    }
}

impl std::error::Error for Unfinished {}

/// Tests look at the files or fail a writer at each of these points. In use they do nothing.
fn reached(_point: &str) -> rows::Result<()> {
    #[cfg(test)]
    STOP.with_borrow_mut(|stop| stop.as_mut().map_or(Ok(()), |stop| stop(_point)))?;
    Ok(())
}

#[cfg(test)]
thread_local! {
    #[allow(clippy::type_complexity)]
    static STOP: std::cell::RefCell<Option<Box<dyn FnMut(&str) -> rows::Result<()>>>> = const { std::cell::RefCell::new(None) };
}

/// Begin a journal. Returns the head before its first group, and the byte where that goes.
fn begin(dir: &Path, stream: &str) -> Result<(Head, u64)> {
    let (header, head) = tail::beginning(Archive::identity(stream), &Archive)?;
    let path = dir.join("events");
    // One that never got any further holds nothing, see [Tip::load].
    let mut file = File::options().write(true).create(true).truncate(true).mode(0o600).custom_flags(libc::O_NOFOLLOW).open(path)?;
    file.write_all(&header)?;
    file.sync_all()?;
    File::open(dir)?.sync_all()?;
    // The folders above can be as new, or come from a process that was killed before it got here.
    for folder in dir.ancestors().skip(1) {
        // SAFETY: geteuid has no arguments or preconditions.
        if folder.metadata()?.uid() != unsafe { libc::geteuid() } { break; }
        File::open(folder)?.sync_all()?;
    }
    reached("begun")?;
    Ok((head, header.len() as u64))
}

/// Record the group that these bytes add at byte `end`. The intent goes first, with the names of all payloads.
/// A writer that stops after that leaves everything it takes to finish.
fn commit(dir: &Path, lock: &File, intent: &Tip, end: u64, frame: &[u8], head: &Head) -> Result<()> {
    intent.save(dir)?;
    lock.sync_all()?;
    reached("announced")?;
    write_group(dir, end, frame)?;
    reached("written")?;
    // A power cut can take this name back. Then the intent is there again, and all of its group.
    Tip { head: head.clone(), pending: vec![] }.save(dir)?;
    Ok(reached("confirmed")?)
}

fn write_group(dir: &Path, end: u64, frame: &[u8]) -> Result<()> {
    let file = File::options().write(true).custom_flags(libc::O_NOFOLLOW).open(dir.join("events"))?;
    file.write_all_at(frame, end)?;
    Ok(file.sync_data()?)
}

/// Finish the write that an intent announces, now that its writer is gone. Nobody can have heard that it
/// succeeded unless all of the group is there. This checks the whole history before it.
fn reconcile(dir: &Path, stream: &str, lock: &File, tip: &mut Tip) -> Result<()> {
    let journal = Captured::open(&dir.join("events"), tip.head.clone())?;
    let id = Archive::identity(stream);
    let mut groups = Groups::all(id, Archive, BufReader::new(journal.reader_at(0)))?;
    while groups.reached().0 != &tip.head {
        groups.next().ok_or("the history does not reach the head before its unfinished append")??;
    }
    let end = groups.reached().1;
    let (frame, head) = tail::frame(id, Archive, &tip.head, &tip.pending)?;
    let mut left = Vec::new();
    journal.reader_at(end).take(frame.len() as u64 + 1).read_to_end(&mut left)?;
    if !torn(&left, &frame) { return Err("the journal changed after its unfinished append".into()); }
    let mut checked = HashSet::new();
    let lost = tip.pending.iter().find_map(|event| match event.input.fact {
        Fact::Extension { topic: DETAIL | APPLICATION, sha256, .. } if checked.insert(sha256) => payload::load(dir, sha256).err(),
        _ => None,
    });
    if let Some(error) = lost {
        // A group is written after its payloads have their names. If all of it is there, one was lost later.
        if left == frame || !error.is::<MissingPayload>() { return Err(error); }
        // So this never reached the disk. Keep what is known about it, and go on from the last group.
        let (temp, path) = (dir.join(format!("new-{}", fresh()?)), dir.join(format!("unfinished-{}", &head.sha256[..16])));
        let text = serde_json::to_vec(tip)?;
        payload::install(&temp, &path, |file| file.write_all(&text))?;
        let file = File::options().write(true).custom_flags(libc::O_NOFOLLOW).open(dir.join("events"))?;
        file.set_len(end)?;
        file.sync_all()?;
    } else {
        // A killed writer or a failed directory sync can leave the intent
        // and payload names visible only in cache. Make them durable before
        // a second crash can leave the new group under the old clean tip.
        lock.sync_all()?;
        // Write it again even if it is complete. If its sync failed, Linux has told only the first writer, takes
        // the data for saved, and would do nothing now.
        write_group(dir, end, &frame)?;
        tip.head = head;
    }
    tip.pending.clear();
    tip.save(dir)?;
    Ok(lock.sync_all()?)
}

/// What a command has to know about the history before it adds to it.
pub trait Known {
    fn path(&self) -> &Path;
    fn writable(&self) -> bool;
    /// Whether a record with this ID was delivered.
    fn knows(&self, id: Id) -> Result<bool>;
    fn record(&self, id: Id) -> Result<Option<Record>>;
    fn session(&self, id: Id) -> Result<Option<Agent>>;
    fn parents(&self, commit: &Oid) -> Result<Option<Vec<Oid>>>;
    fn invocation(&self, id: Id) -> Result<Option<Invocation>>;
    fn payload(&self, digest: [u8; 32]) -> Result<Vec<u8>>;
    /// Stage shared bytes once. Each record in this group has its own ID
    /// and cause, even when it shares the payload with another record.
    fn stage_attachment(&self, topic: u32, bytes: Vec<u8>) -> Result<impl Fn(Id, Id) -> Record + use<Self>>;
    /// Return the committed head. A speculative view never escapes, so this consumes the handle even on error.
    fn append_with_head(self, rows: Vec<Record>) -> Result<Head> where Self: Sized;
}

/// Every group has to fit in a frame. Check the product limit before persisting any intent. Half a v1
/// frame leaves ample room for offsets and up to 4096 unit receipts.
fn group_of(rows: Vec<Record>) -> Result<Vec<Event<Record>>> {
    const MOST: usize = 8 * 1024 * 1024;
    if rows.is_empty() { return Err("no observations to append".into()); }
    let events: Vec<_> = rows.into_iter().map(|input| Event { run: 0, input }).collect();
    // Only a commit with many parents can make a large record, so nearly no group has to be measured.
    let parents: usize = events.iter().map(|event| if let Fact::Observed { parents, .. } = &event.input.fact { parents.len() } else { 0 }).sum();
    if events.len() > MAX_RECORDS || events.len() * PLAIN + parents * 67 > MOST && serde_json::to_vec(&events)?.len() > MOST {
        return Err("batch exceeds 4096 observations or 8 MiB".into());
    }
    Ok(events)
}

/// No record takes more bytes in a group, apart from the parents of a commit.
const PLAIN: usize = 512;

// A reader keeps an open file until detached, even for an earlier revision.
enum Access {
    Empty,
    Reader(Captured),
    Detached,
    Writer { head: Option<Head>, ends: Option<Ends> },
}

/// A consistent view. Readers release the shared lock before verification.
/// Writers keep exclusive access until drop or append.
pub struct Store {
    dir: PathBuf,
    stream: String,
    /// Only a writer holds the lock beyond capture.
    lock: Option<File>,
    access: Access,
    payloads: Payloads,
    /// One of the slots with the confirmed ends is damaged.
    torn: bool,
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

// What a file of the history holds at this head. A writer may extend it
// after capture. Never reopen it by name or infer its physical end from a
// requested revision.
struct Captured {
    head: Head,
    file: File,
    length: u64,
    /// What the file no longer has, and where it begins now.
    older: Option<(Packs, u64)>,
}

impl Captured {
    fn open(path: &Path, head: Head) -> Result<Self> {
        let file = File::options().read(true).custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK).open(path)?;
        let meta = file.metadata()?;
        check_private(&meta, false)?;
        Ok(Self { head, file, length: meta.len(), older: None })
    }

    /// Whether somebody has begun to write behind this. That starts with its length, and zeros were only written ahead.
    fn goes_on(&self) -> io::Result<bool> {
        let (mut next, begin) = ([0; 4], self.older.as_ref().map_or(0, |(_, begin)| *begin));
        self.file.read_at(&mut next, self.length - begin)?;
        Ok(next != [0; 4])
    }

    fn reader(&self) -> Prefix<'_> { self.reader_at(0) }

    fn reader_at(&self, offset: u64) -> Prefix<'_> { Prefix { source: self, offset: offset.min(self.length) } }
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
        let n = match &self.source.older {
            Some((packs, begin)) if self.offset < *begin => packs.read_at(&mut buf[..limit], self.offset)?,
            older => self.source.file.read_at(&mut buf[..limit], self.offset - older.as_ref().map_or(0, |(_, begin)| *begin))?,
        };
        if n == 0 {
            return Err(io::Error::new(io::ErrorKind::UnexpectedEof, "journal truncated after capture"));
        }
        self.offset += n as u64;
        Ok(n)
    }
}

impl io::Seek for Prefix<'_> {
    fn seek(&mut self, to: io::SeekFrom) -> io::Result<u64> {
        let to = match to {
            io::SeekFrom::Start(at) => Some(at),
            io::SeekFrom::Current(by) => self.offset.checked_add_signed(by),
            io::SeekFrom::End(by) => self.source.length.checked_add_signed(by),
        };
        self.offset = to.filter(|at| *at <= self.source.length).ok_or(io::ErrorKind::InvalidInput)?;
        Ok(self.offset)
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

/// The user's state folder and ITL's part of it. Neither may lie in `root`.
fn state(root: &Path) -> Result<(PathBuf, PathBuf)> {
    let home = env::var_os("XDG_STATE_HOME").filter(|p| !p.is_empty()).map(PathBuf::from)
        .or_else(|| env::var_os("HOME").map(|p| PathBuf::from(p).join(".local/state")))
        .ok_or("no private state directory configured")?;
    let base = home.join("itl");
    if !home.is_absolute() || base.starts_with(root) || home.components().any(|c| c == Component::ParentDir) {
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
    Ok((home, base))
}

// Use the same diagnostic for the preflight and the writer. Codex can hide
// the rest of a failed command's output when it sees a system permission error.
fn require_access(dir: &Path, path: &Path, mode: libc::c_int) -> Result<()> {
    let path = CString::new(path.as_os_str().as_bytes())?;
    // SAFETY: The path ends with a zero byte and outlives the call.
    if unsafe { libc::access(path.as_ptr(), mode) } == 0 { return Ok(()); }
    Err(format!("this command may not write to {}", dir.parent().unwrap_or(dir).display()).into())
}

fn writable(dir: &Path) -> Result<()> {
    // Creating a child needs write and search. The directory lock also needs a reader.
    if private(dir, true)? { return require_access(dir, dir, libc::R_OK | libc::W_OK | libc::X_OK); }
    let parent = dir.ancestors().skip(1).find(|path| path.is_dir()).ok_or("no state directory")?;
    require_access(dir, parent, libc::W_OK | libc::X_OK)
}

fn location(root: &Path, create: bool) -> Result<PathBuf> {
    let root = root.canonicalize()?;
    let (home, base) = state(&root)?;
    let git = root.join(".git").symlink_metadata()?;
    let mut scope = root.as_os_str().as_bytes().to_vec();
    scope.extend_from_slice(&git.dev().to_le_bytes());
    scope.extend_from_slice(&git.ino().to_le_bytes());
    let dir = base.join(journal::sha256_hex(&scope));
    if dir.starts_with(&root) { return Err("state would enter the worktree".into()); }
    private(&base, true)?;
    if create {
        writable(&dir)?;
        DirBuilder::new().recursive(true).mode(0o700).create(home)?;
        folder(&base)?;
        folder(&dir)?;
        // Auxiliary discovery must never prevent recording a command.
        let _ = provenance::register(&root);
    }
    Ok(dir)
}

/// Look for a quoted ID, leaving full verification to the caller. Even an unrelated or damaged journal
/// can be large. Keep just enough of the previous block for an ID split across two reads.
fn mentions_any(mut input: impl Read, ids: &HashSet<Vec<u8>>) -> io::Result<bool> {
    const WIDTH: usize = 32;
    let mut block = [0; 64 * 1024];
    let mut kept = 0;
    loop {
        let n = match input.read(&mut block[kept..]) {
            Ok(0) => return Ok(false),
            Err(e) if e.kind() == io::ErrorKind::Interrupted => continue,
            result => result?,
        };
        let end = kept + n;
        if block[..end].split_inclusive(|b| *b == b'"').skip(1).any(|part|
            part.len() == WIDTH + 1 && part[WIDTH] == b'"' && ids.contains(&part[..WIDTH])) {
            return Ok(true);
        }
        kept = end.min(WIDTH + 1);
        block.copy_within(end - kept..end, 0);
    }
}

/// The folders with the histories of all checkouts. No name of one leads back to its checkout, and some are gone.
pub fn histories(root: &Path) -> Result<Vec<PathBuf>> {
    let mut found = Vec::new();
    for entry in fs::read_dir(state(&root.canonicalize()?)?.1)? {
        let dir = entry?.path();
        let named = dir.file_name().is_some_and(|name| name.len() == 64 && name.as_bytes().iter().all(u8::is_ascii_hexdigit));
        if named && private(&dir, true).unwrap_or(false) && private(&dir.join("events"), false).unwrap_or(false) { found.push(dir); }
    }
    found.sort();
    Ok(found)
}

/// Search the journals of all checkouts for some IDs. Returns how many there were and those with a hit, which can
/// also be a mere mention.
pub fn mentions(root: &Path, ids: &[Id]) -> Result<(usize, Vec<PathBuf>)> {
    mentions_in(histories(root)?, ids)
}

/// Search just the selected history directories. A repository can limit
/// discovery to its own checkouts before any journal contents are read.
pub fn mentions_in(dirs: impl IntoIterator<Item = PathBuf>, ids: &[Id]) -> Result<(usize, Vec<PathBuf>)> {
    let ids: HashSet<_> = ids.iter().map(|id| id.to_string().into_bytes()).collect();
    let (mut searched, mut found) = (0, Vec::new());
    // One that cannot be read is another checkout's trouble.
    for dir in dirs {
        let events = dir.join("events");
        if !private(&dir, true).unwrap_or(false) || !private(&events, false).unwrap_or(false) { continue; }
        let none = Head { next: 0, sha256: String::new() };
        let open = || match Ends::load(&dir) { Ok(ends) => ends.part(&dir, Part::Events), Err(_) => Captured::open(&events, none.clone()) };
        // Somebody can replace the files between the two looks.
        let Ok(journal) = open().or_else(|_| open()) else { continue };
        let Ok(hit) = mentions_any(journal.reader(), &ids) else { continue };
        searched += 1;
        if hit { found.push(dir); }
    }
    Ok((searched, found))
}

#[test]
fn a_group_is_measured_if_it_could_be_too_large() {
    let (id, longest) = (Id(u128::MAX), Oid::try_from("f".repeat(64)).unwrap());
    let seen = |parents| Fact::Observed { commit: longest.clone(), parents: vec![longest.clone(); parents] };
    let facts = [
        seen(0), Fact::Session { agent: itl_standard::Agent { id, client: itl_standard::Client::Claude } },
        Fact::Started { session: id, at_ms: u64::MAX, base: Some(longest.clone()), instructions: Some([255; 32]) },
        Fact::Finished { invocation: id, outcome: itl_standard::Outcome::Signal(i32::MIN) }, Fact::Linked { session: id, commit: longest.clone() },
        Fact::Withdrawn { assertion: id }, Fact::Gap { invocation: id }, Fact::Extension { topic: u32::MAX, cause: id, sha256: [255; 32] },
    ];
    let group = |facts: Vec<Fact>| group_of(facts.into_iter().map(|fact| Record::new(id, itl_standard::Source::Extension, fact)).collect());
    let size = |facts| serde_json::to_vec(&group(facts).unwrap()).unwrap().len();
    for fact in facts { assert!(size(vec![fact.clone(); 2]) - size(vec![fact.clone()]) <= PLAIN, "{fact:?}"); }
    assert_eq!(size(vec![seen(9)]) - size(vec![seen(8)]), 67);
    // The largest that fits, and one more parent.
    let most = (8 * 1024 * 1024 - size(vec![seen(0)]) + 1) / 67;
    assert!(group(vec![seen(most)]).is_ok() && group(vec![seen(most + 1)]).is_err());
    assert!(group(vec![Fact::Gap { invocation: id }; MAX_RECORDS]).is_ok() && group(vec![Fact::Gap { invocation: id }; MAX_RECORDS + 1]).is_err());
}

#[test]
fn a_quoted_id_can_cross_a_read_boundary() {
    let id = Id(123).to_string();
    let ids = HashSet::from([id.clone().into_bytes()]);
    // A chained reader ends its first read at the chosen split.
    let text = format!(r#"before"{id}"after"#);
    for i in 0..=text.len() {
        let (left, right) = text.as_bytes().split_at(i);
        assert!(mentions_any(left.chain(right), &ids).unwrap(), "split at {i}");
    }
    let wrong = format!(r#""0{id}" "{id}0" "{id}"#);
    assert!(!mentions_any(wrong.as_bytes(), &ids).unwrap());
}

/// How long to wait for others that use the history. Someone waits for a view or for the hook of an agent.
/// What a command does as it runs gets only one chance to be recorded, and a copy or a check may take its time.
const BRIEF: Duration = Duration::from_secs(2);
const PATIENT: Duration = Duration::from_secs(30);

/// A pause between two looks. It grows with the time that somebody has waited.
struct Pause(Duration);

impl Pause {
    fn new() -> Self { Self(Duration::from_micros(250)) }

    fn rest(&mut self, deadline: Instant) {
        std::thread::sleep(self.0.min(deadline.saturating_duration_since(Instant::now())));
        self.0 = (self.0 + self.0 / 8).min(Duration::from_millis(4));
    }
}

/// The way into a history. Whoever stands at the gate is next, and gives it
/// back once inside.
// The directory lock remains authoritative, including for older clients.
// The second lock lasts only through admission. Its inode must stay stable
// across tip replacements and must never be unlinked to signal completion.
struct Door { directory: File, gate: Option<File>, write: bool, next: bool }

impl Door {
    // Read-only copies and older histories may have no gate.
    fn open(dir: &Path, write: bool) -> Result<Self> {
        let directory = File::open(dir)?;
        let path = dir.join("writer.lock");
        let gate = if private(&path, false)? || write {
            Some(File::options().read(!write).write(write).create(write).truncate(false).mode(0o600)
                .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK).open(path)?)
        } else {
            None
        };
        Ok(Self { directory, gate, write, next: false })
    }

    /// Try once. A reader waiting behind an active writer keeps its shared
    /// place at the gate. Otherwise the next writer can take it between every
    /// look.
    fn enter(&mut self) -> Result<bool> {
        let free = |file: &File| match if self.write { file.try_lock() } else { file.try_lock_shared() } {
            Err(fs::TryLockError::WouldBlock) => Ok(false),
            result => result.map(|()| true),
        };
        if !self.next && !self.gate.as_ref().map_or(Ok(true), free)? { return Ok(false); }
        self.next = true;
        Ok(free(&self.directory)?)
    }

    fn lock(self) -> File { self.directory }
}

fn directory_lock(dir: &Path, write: bool, timeout: Duration) -> Result<File> {
    let (mut door, mut pause, deadline) = (Door::open(dir, write)?, Pause::new(), Instant::now() + timeout);
    while !door.enter()? {
        if Instant::now() >= deadline { return Err(fs::TryLockError::WouldBlock.into()); }
        pause.rest(deadline);
    }
    Ok(door.lock())
}

/// Others kept the lock for this long.
#[derive(Debug)]
struct Busy(Duration);

impl std::fmt::Display for Busy {
    fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result { write!(f, "other commands kept the history busy for {} seconds", self.0.as_secs()) }
}

impl std::error::Error for Busy {}

fn busy_lock(dir: &Path, write: bool, wait: Duration) -> Result<File> {
    directory_lock(dir, write, wait).map_err(|error| match error.downcast_ref() {
        Some(fs::TryLockError::WouldBlock) => Busy(wait).into(),
        _ => error,
    })
}

impl Store {
    /// Locate a stream without opening its files, even if replay fails.
    pub fn location(root: &Path) -> Result<PathBuf> { location(root, false) }

    /// The same, but make the folder if there is none yet.
    pub fn create_location(root: &Path) -> Result<PathBuf> { location(root, true) }

    /// Check the permissions a writer needs without creating or recovering a history.
    /// This cannot promise that the journal will verify or that a lock is available.
    pub fn may_write(root: &Path) -> Result<()> {
        let dir = location(root, false)?;
        writable(&dir)?;
        let growing = Ends::load(&dir).map_or(PARTS.map(|part| part.name().to_owned()), |ends| PARTS.map(|part| ends.file(part)));
        let files = [("writer.lock", libc::W_OK), ("tip", libc::R_OK), ("ends", libc::R_OK | libc::W_OK)];
        for (name, mode) in files.into_iter().chain(growing.iter().map(|name| (name.as_str(), libc::R_OK | libc::W_OK))) {
            let file = dir.join(name);
            if private(&file, false)? { require_access(&dir, &file, mode)?; }
        }
        Ok(())
    }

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
        Self::lock_live(location(root, false)?, BRIEF)?.indexed_at(revision)
    }

    /// Release the shared lock after capture, then verify the archive
    /// for a custom projection without building the default view.
    pub fn read_history(root: &Path) -> Result<History<Archive>> {
        Self::lock_live(location(root, false)?, BRIEF)?.history()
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

    /// As writer_with_history, for what cannot be recorded later. It waits longer for others that write.
    pub fn patient_writer(root: &Path) -> Result<(Self, Option<History<Archive>>)> {
        Self::lock_within(location(root, true)?, true, PATIENT)?.indexed()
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
        if matches!(store.access, Access::Empty) { return Err("missing journal".into()); }
        Ok(store)
    }

    pub fn path(&self) -> &Path { &self.dir }
    pub fn view(&self) -> &View { self.index.state(0).unwrap() }
    pub fn count(&self) -> u64 { self.index.next_offset() }

    /// Close a reader's journal file, retaining its verified index for streaming
    /// projections. Writers leave committed payloads in place. Each payload
    /// is still checked against its original digest when opened. Keep the
    /// directory in place until the reader finishes.
    pub fn detach(mut self) -> Result<Self> {
        if self.writable() { return Err("cannot detach a writer".into()); }
        self.access = Access::Detached;
        Ok(self)
    }

    fn writable(&self) -> bool { matches!(self.access, Access::Writer { .. }) }

    fn lock(dir: PathBuf, write: bool) -> Result<Self> { Self::lock_within(dir, write, BRIEF) }

    // Establish the physical boundary before releasing a reader's lock.
    // Only indexed_at or history can expose the verified observations.
    fn lock_within(dir: PathBuf, write: bool, wait: Duration) -> Result<Self> { Ok(Self::open(dir, write, wait)?.released()) }

    /// A reader has captured all that it needs.
    fn released(mut self) -> Self {
        if !self.writable() { self.lock = None; }
        self
    }

    /// Read a checkout's own history. If its last write was interrupted, finish that first. A copy stays as it
    /// is, and so does a history that this command may not write to. The lock is still held.
    fn live(dir: PathBuf, wait: Duration) -> Result<Self> {
        past::live(|write| {
            let store = Self::open(dir.clone(), write, wait)?;
            // A power cut can leave two intact older slots after a confirmed write.
            // Check on both opens, so a failed recovery cannot expose the earlier head.
            if let (Access::Reader(journal), Some(_)) = (&store.access, &store.payloads.file) {
                if journal.goes_on()? { return Err(Unfinished.into()); }
            }
            Ok(store)
        }, Self::needs_upkeep)
    }

    fn lock_live(dir: PathBuf, wait: Duration) -> Result<Self> { Ok(Self::live(dir, wait)?.released()) }

    /// Without more events the head is safe to read even if this cleanup has to wait.
    fn needs_upkeep(&self) -> Result<bool> {
        Ok(self.torn || match &self.payloads.file { Some(payloads) => payloads.goes_on()?, None => false })
    }

    /// Open a history under its lock.
    fn open(dir: PathBuf, write: bool, wait: Duration) -> Result<Self> {
        let lock = if private(&dir, true)? { Some(busy_lock(&dir, write, wait)?) } else { None };
        Self::under(dir, lock, write)
    }

    fn under(dir: PathBuf, lock: Option<File>, write: bool) -> Result<Self> {
        let stream = dir.file_name().and_then(|p| p.to_str()).ok_or("missing stream ID")?.to_owned();
        let (access, payloads, torn) = match &lock {
            Some(lock) => Self::access(&dir, &stream, write, lock)?,
            None => (Access::Empty, Payloads::first(&dir), false),
        };
        Ok(Self { dir, stream, lock, access, payloads, torn, resume: None, revision: None, index: Owner::new(Index, 1) })
    }

    fn access(dir: &Path, stream: &str, write: bool, lock: &File) -> Result<(Access, Payloads, bool)> {
        let path = dir.join("events");
        let first = Payloads::first(dir);
        match Found::load(dir, stream)? {
            Found::Nothing if write => Ok((Access::Writer { head: None, ends: None }, first, false)),
            Found::Nothing => Ok((Access::Empty, first, false)),
            Found::First(mut tip) => {
                if !write {
                    if !tip.pending.is_empty() { return Err(Unfinished.into()); }
                    return Ok((Access::Reader(Captured::open(&path, tip.head)?), first, false));
                }
                if !tip.pending.is_empty() { reconcile(dir, stream, lock, &mut tip)?; }
                Ok((Access::Writer { head: Some(tip.head), ends: None }, first, false))
            }
            Found::Second(mut ends) => {
                if write { ends = ends.settled::<Archive>(dir)?; }
                // Somebody could have been told of what is there.
                if ends.torn && !write && ends.unsettled(dir)? { return Err(Unfinished.into()); }
                let payloads = Payloads::second(dir, &ends)?;
                if !write { return Ok((Access::Reader(ends.part(dir, Part::Events)?), payloads, ends.torn)); }
                Ok((Access::Writer { head: Some(ends.head.clone()), ends: Some(ends) }, payloads, false))
            }
        }
    }

    fn indexed(self) -> Result<(Self, Option<History<Archive>>)> {
        self.indexed_at(None)
    }

    fn indexed_at(mut self, revision: Option<&str>) -> Result<(Self, Option<History<Archive>>)> {
        let history = match &self.access {
            Access::Empty | Access::Writer { head: None, .. } => {
                if revision.is_some() { return Err("unknown revision in empty history".into()); }
                return Ok((self, None));
            }
            Access::Writer { ends: Some(_), .. } => {
                if revision.is_some() { return Err("cannot write at an earlier revision".into()); }
                self.history()?
            }
            Access::Writer { head: Some(head), .. } => {
                if revision.is_some() { return Err("cannot write at an earlier revision".into()); }
                let (history, resume) = LocalResume::prepare(
                    self.dir.join("events"), Archive::identity(&self.stream), Archive, head,
                )?;
                self.resume = Some(resume);
                history
            }
            Access::Reader(_) | Access::Detached => {
                self.revision = revision.map(str::to_owned);
                self.history()?
            }
        };
        self.index = project(&history, Index)?;
        Ok((self, Some(history)))
    }

    /// Recheck through the physical end captured at open, then select the
    /// same revision. Open a new reader to include subsequent appends.
    pub fn history(&self) -> Result<History<Archive>> {
        let identity = Archive::identity(&self.stream);
        let read = |capture: &Captured| journal::history(BufReader::new(capture.reader()), identity, Archive, &capture.head);
        let history = match &self.access {
            Access::Reader(capture) => read(capture)?,
            Access::Writer { ends: Some(ends), .. } => read(&ends.part(&self.dir, Part::Events)?)?,
            Access::Writer { head: Some(head), .. } => {
                let file = BufReader::new(File::open(self.dir.join("events"))?);
                journal::history(file, identity, Archive, head)?
            }
            Access::Detached => return Err("cannot reopen the journal from a detached view".into()),
            _ => return Err("no recorded history".into()),
        };
        match &self.revision {
            Some(pin) => Ok(history.into_revision(pin)?),
            None => Ok(history),
        }
    }

    /// Consume the handle even on error. A speculative view never escapes.
    pub fn append(self, rows: Vec<Record>) -> Result<()> {
        self.append_with_head(rows).map(drop)
    }

    /// Return the committed group boundary only after clearing the intent.
    /// Keep it across external work to check the full prefix on return.
    pub fn append_with_head(mut self, rows: Vec<Record>) -> Result<Head> {
        let (Access::Writer { head, ends }, Some(lock)) = (&self.access, &self.lock) else { return Err("read-only store".into()); };
        let pending = group_of(rows)?;
        let first = self.count();
        let mut valid = true;
        self.index.replay(first, &pending, |_, decision, _| valid &= sound(decision))?;
        if !valid { return Err("conflicting or unsupported observation".into()); }
        let (before, end) = match (head, ends) {
            (None, _) => begin(&self.dir, &self.stream)?,
            (_, Some(ends)) => (ends.head.clone(), ends.events),
            _ => {
                let writer = self.resume.take().ok_or("missing verified writer")?.resume(self.dir.join("events"))?;
                (writer.head().clone(), writer.committed_bytes())
            }
        };
        let (frame, after) = tail::frame(Archive::identity(&self.stream), Archive, &before, &pending)?;
        match ends {
            None => commit(&self.dir, lock, &Tip { head: before, pending }, end, &frame, &after)?,
            Some(ends) => {
                let (payloads, _) = self.payloads.take(&pending, ends.payloads, |digest| self.payloads.sound(self.payloads.place(digest)?, digest))?;
                ends.commit(&self.dir, &[&frame], &[&payloads], &after)?;
            }
        }
        Ok(after)
    }
}

/// What a new record may be. Everything else would only be evidence of a mistake.
fn sound(decision: Decision) -> bool { matches!(decision, Decision::Applied | Decision::Duplicate | Decision::Opaque) }

impl Known for Store {
    fn path(&self) -> &Path { &self.dir }
    fn writable(&self) -> bool { Store::writable(self) }
    fn knows(&self, id: Id) -> Result<bool> { Ok(self.view().record(id).is_some()) }
    fn record(&self, id: Id) -> Result<Option<Record>> { Ok(self.view().record(id).cloned()) }
    fn session(&self, id: Id) -> Result<Option<Agent>> { Ok(self.view().session(id)) }
    fn parents(&self, commit: &Oid) -> Result<Option<Vec<Oid>>> { Ok(self.view().parents(commit).map(<[Oid]>::to_vec)) }
    fn invocation(&self, id: Id) -> Result<Option<Invocation>> { Ok(self.view().invocation(id).cloned()) }
    fn payload(&self, digest: [u8; 32]) -> Result<Vec<u8>> { Store::payload(self, digest) }
    fn stage_attachment(&self, topic: u32, bytes: Vec<u8>) -> Result<impl Fn(Id, Id) -> Record + use<>> { Store::stage_attachment(self, topic, bytes) }
    fn append_with_head(self, rows: Vec<Record>) -> Result<Head> { Store::append_with_head(self, rows) }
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
fn readers_pin_their_own_prefix_while_writers_continue() {
    use itl_standard::{Agent, Client, Fact, Source};
    use std::fs::TryLockError::WouldBlock;

    let dir = env::temp_dir().join(format!("itl-test-{}", fresh().unwrap()));
    DirBuilder::new().mode(0o700).create(&dir).unwrap();
    let open = || Store::lock(dir.clone(), true).unwrap().indexed().unwrap().0;
    let empty = Store::lock(dir.clone(), false).unwrap().indexed().unwrap().0;
    assert_eq!(empty.count(), 0);
    assert!(empty.stage_attachment(DETAIL, b"no writer".to_vec()).is_err());
    let probe = File::open(&dir).unwrap();
    probe.try_lock().unwrap();
    probe.unlock().unwrap();
    let writer = open();
    assert!(matches!(probe.try_lock_shared(), Err(WouldBlock)));
    let session = |id| Record::new(Id(id), Source::Harness, Fact::Session {
        agent: Agent { id: Id(1), client: Client::Other },
    });
    let first = writer.append_with_head(vec![session(2)]).unwrap();
    let second = open().append_with_head((3..260).map(session).collect()).unwrap();
    assert!(fs::metadata(dir.join("events")).unwrap().len() > 8192);

    // Stop after capture, before reading even the first frame. A full
    // writer transaction must fit here without waiting for either reader.
    let pending = Store::lock(dir.clone(), false).unwrap();
    let (earlier, _) = Store::offline_at(dir.clone(), Some(&first.sha256)).unwrap();
    probe.try_lock().unwrap();
    probe.unlock().unwrap();
    let last = open().append_with_head(vec![session(260)]).unwrap();
    let (reader, verified) = pending.indexed().unwrap();
    assert_eq!(verified.unwrap().head(), &second);
    assert!(reader.view().session(Id(259)).is_some());
    assert!(reader.view().session(Id(260)).is_none());
    assert!(earlier.view().session(Id(3)).is_none());
    assert_eq!(earlier.history().unwrap().head(), &first);
    assert_eq!(Store::offline_history(dir.clone()).unwrap().head(), &last);
    assert_eq!(empty.count(), 0);
    assert!(reader.stage_attachment(DETAIL, b"read only".to_vec()).is_err());
    assert!(reader.append(vec![session(261)]).is_err());
    let pinned = earlier.detach().unwrap().detach().unwrap();
    assert!(pinned.history().is_err());
    assert!(pinned.view().session(Id(2)).is_some());
    assert!(pinned.stage_attachment(DETAIL, b"detached".to_vec()).is_err());
    assert!(pinned.append(vec![session(4)]).is_err());
    assert!(open().detach().is_err());
    assert!(!fs::read_dir(&dir).unwrap().any(|p| p.unwrap().file_name().as_bytes().starts_with(b"data-")));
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

#[test]
fn rechecks_use_independent_positions_and_verify_beyond_the_selected_revision() {
    use itl_standard::{Agent, Client, Fact, Source};

    let dir = env::temp_dir().join(format!("itl-test-{}", fresh().unwrap()));
    DirBuilder::new().mode(0o700).create(&dir).unwrap();
    let writer = || Store::lock(dir.clone(), true).unwrap().indexed().unwrap().0;
    let session = |id| Record::new(Id(id), Source::Harness, Fact::Session {
        agent: Agent { id: Id(1), client: Client::Other },
    });
    let first = writer().append_with_head(vec![session(2)]).unwrap();
    let second = writer().append_with_head((3..300).map(session).collect()).unwrap();
    let path = dir.join("events");
    let bytes = fs::read(&path).unwrap();
    let (store, _) = Store::offline_at(dir.clone(), Some(&first.sha256)).unwrap();
    let Access::Reader(capture) = &store.access else { panic!("missing capture") };
    assert_eq!(capture.head, second);

    // Force interleaving across several buffers. A cloned descriptor with
    // a shared seek position would skip bytes in at least one cursor.
    let (mut a, mut b) = (capture.reader(), capture.reader());
    let mut block = [0; 8192];
    a.read_exact(&mut block).unwrap();
    assert_eq!(block, bytes[..block.len()]);
    assert_eq!(b.read(&mut []).unwrap(), 0);
    b.read_exact(&mut block).unwrap();
    assert_eq!(block, bytes[..block.len()]);
    writer().append(vec![session(300)]).unwrap();
    for mut cursor in [a, b] {
        let mut rest = Vec::new();
        cursor.read_to_end(&mut rest).unwrap();
        assert_eq!(rest, bytes[block.len()..]);
    }
    std::thread::scope(|scope| {
        let other = scope.spawn(|| assert_eq!(store.history().unwrap().head(), &first));
        assert_eq!(store.history().unwrap().head(), &first);
        other.join().unwrap();
    });

    // The later, already present group is checked even on a pinned recheck.
    let file = File::options().write(true).open(&path).unwrap();
    let end = bytes.len() - 1;
    file.write_all_at(&[bytes[end] ^ 1], end as u64).unwrap();
    assert!(store.history().is_err());
    assert!(Store::offline_at(dir.clone(), Some(&first.sha256)).is_err());
    fs::remove_dir_all(dir).unwrap();
}

#[test]
fn a_shortened_journal_cannot_hide_a_tail_present_at_capture() {
    use itl_standard::{Agent, Client, Fact, Source};
    let dir = env::temp_dir().join(format!("itl-test-{}", fresh().unwrap()));
    DirBuilder::new().mode(0o700).create(&dir).unwrap();
    let writer = Store::lock(dir.clone(), true).unwrap().indexed().unwrap().0;
    let session = Record::new(Id(2), Source::Harness, Fact::Session {
        agent: Agent { id: Id(1), client: Client::Other },
    });
    let head = writer.append_with_head(vec![session]).unwrap();
    let mut file = File::options().append(true).open(dir.join("events")).unwrap();
    let length = file.metadata().unwrap().len();
    file.write_all(b"?").unwrap();
    assert!(Store::offline_at(dir.clone(), Some(&head.sha256)).is_err());
    let damaged = Store::lock_copy(dir.clone()).unwrap();
    file.set_len(length).unwrap();
    assert!(damaged.history().is_err());
    assert_eq!(Store::offline_history(dir.clone()).unwrap().head(), &head);
    fs::remove_dir_all(dir).unwrap();
}
