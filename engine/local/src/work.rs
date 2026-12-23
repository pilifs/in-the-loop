//! A journal that every checkout of a repository shares. `journal/` is the
//! only truth and gets the only sync of a request. The tip, the tables and the
//! log of recent rows follow from it. A writer that stops at any point leaves
//! at most those behind, and the next one catches up.
use super::{directory_lock, folder, fresh, payload, private};
use itl_engine::{digest_hex, journal::{segments::{self, Group, Part, Pin}, Head}, sha256, Event};
use itl_work::{Draft, Entries, Entry, Failed, Fault, Json, Memory, Reply, Request, Row, Rows};
use serde::{Deserialize, Serialize};
use serde_json::value::{to_raw_value, RawValue};
use std::{
    cell::RefCell, collections::{BTreeMap, HashMap, VecDeque}, fs::{self, DirBuilder, File, TryLockError},
    io::{self, Seek, Write}, ops::Bound, os::unix::fs::{DirBuilderExt, OpenOptionsExt},
    path::{Path, PathBuf}, rc::Rc, time::Duration,
};

mod copies;
pub use copies::{verify, Copied};
mod repository;
pub(crate) use repository::locate;
pub use repository::Start;
mod table;
use table::{Cell, Listing, Pair, Table};

/// Why the journal could not be used.
#[derive(Debug)]
pub enum Trouble {
    /// A person has to set something up or make a choice.
    Setup(String),
    /// Other processes held the lock for too long.
    Busy,
    /// Something that follows from the journal is damaged. It can be made again.
    Rows(String),
    /// The history itself is damaged or incomplete.
    Journal(String),
    Io(io::Error),
}

pub type Result<T> = std::result::Result<T, Trouble>;

impl std::fmt::Display for Trouble {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::Setup(why) => f.write_str(why),
            Self::Busy => f.write_str("other processes kept the journal busy"),
            Self::Rows(why) => write!(f, "damaged rows: {why}"),
            Self::Journal(why) => write!(f, "damaged journal: {why}"),
            Self::Io(e) => e.fmt(f),
        }
    }
}

impl std::error::Error for Trouble {}

impl From<io::Error> for Trouble {
    // The engine reports a digest, link or format that does not fit this way.
    // Files of the journal are never removed, so a missing one is damage too.
    fn from(e: io::Error) -> Self {
        match e.kind() {
            io::ErrorKind::InvalidData | io::ErrorKind::UnexpectedEof | io::ErrorKind::NotFound => Self::Journal(e.to_string()),
            _ => Self::Io(e),
        }
    }
}

impl From<Box<dyn std::error::Error>> for Trouble {
    fn from(e: Box<dyn std::error::Error>) -> Self {
        match e.downcast::<TryLockError>().map(|e| *e) {
            Ok(TryLockError::WouldBlock) => Self::Busy,
            Ok(TryLockError::Error(e)) => Self::Io(e),
            Err(e) => match e.downcast::<io::Error>() { Ok(e) => (*e).into(), Err(e) => Self::Setup(e.to_string()) },
        }
    }
}

impl From<Fault<Trouble>> for Trouble {
    // Only for entries already in the journal, where nothing else can happen.
    fn from(fault: Fault<Trouble>) -> Self {
        match fault {
            Fault::Storage(e) => e,
            Fault::Damaged(why) | Fault::Invalid(why) | Fault::Conflict(why) | Fault::Refused(_, why) => Self::Journal(why),
        }
    }
}

/// Tests look at the files or fail a writer at each of these points. In use
/// they do nothing.
fn reached(_point: &str) -> Result<()> {
    #[cfg(test)]
    tests::STOP.with_borrow_mut(|stop| stop.as_mut().map_or(Ok(()), |stop| stop(_point)))?;
    Ok(())
}

/// Raise it when the rows, the tables or the tip are made in another way. Each
/// version of itl keeps those of its own number, so none stands in the way of
/// another. What entries hold has a number of its own, [itl_work::FORMAT].
const ROWS: u32 = 2;

/// Everything that this version made from the journal.
fn made(dir: &Path) -> PathBuf { dir.join(format!("rows-{ROWS}")) }

/// A tip in its file.
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Sealed {
    /// Covers the tip. A part that got lost would hide recorded work.
    sha256: String,
    tip: Box<RawValue>,
}

impl Sealed {
    fn digest(&self) -> String { digest_hex(sha256(self.tip.get().as_bytes())) }
}

/// Everything about the past that the active segment does not hold.
#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Tip {
    /// Every segment and where its groups begin, oldest first.
    segments: Vec<(u64, Pin)>,
    /// The head where the active segment begins.
    head: Head,
    /// Rows before the active segment, oldest first.
    tables: Vec<Listing>,
    /// The next segment, if a writer prepared one. It may have stopped before
    /// or after activating it.
    next: Option<Box<Tip>>,
}

impl Tip {
    fn load(dir: &Path) -> Result<Self> {
        let bad = |why: String| Trouble::Rows(format!("cannot read the tip: {why}"));
        let text = fs::read(made(dir).join("tip")).map_err(|e| bad(e.to_string()))?;
        let sealed: Sealed = serde_json::from_slice(&text).map_err(|e| bad(e.to_string()))?;
        if sealed.digest() != sealed.sha256 { return Err(bad("wrong digest".into())); }
        let tip: Self = serde_json::from_str(sealed.tip.get()).map_err(|e| bad(e.to_string()))?;
        let active = segments::active(dir.join("journal"))?;
        let fits = |tip: &Self| tip.segments.last().is_some_and(|(_, pin)| *pin == active);
        let tip = if fits(&tip) { tip } else {
            let next = tip.next.map(|next| *next).filter(fits).ok_or_else(|| Trouble::Rows("the tip is for another segment".into()))?;
            // Whoever began this segment was killed before it was done. Until
            // the folder is synced, a power cut can bring back the last one.
            File::open(dir.join("journal"))?.sync_all()?;
            next
        };
        // Rotation seals at least one request. Its ID must remain in a
        // table forever, even if all the work it created is finished.
        let initial = tip.segments.len() == 1;
        if tip.tables.is_empty() != initial || (tip.head.next == 0) != initial {
            return Err(Trouble::Rows("the tables do not match the sealed history".into()));
        }
        Ok(tip)
    }

    fn save(&self, dir: &Path) -> Result<()> {
        let mut sealed = Sealed { sha256: String::new(), tip: to_raw_value(self).map_err(io::Error::from)? };
        sealed.sha256 = sealed.digest();
        let (text, rows) = (serde_json::to_vec(&sealed).map_err(io::Error::from)?, made(dir));
        payload::install(&rows.join(format!("new-{}", fresh()?)), &rows.join("tip"), |file| file.write_all(&text))?;
        Ok(File::open(rows)?.sync_all()?)
    }

    fn active(&self) -> &(u64, Pin) { self.segments.last().expect("a tip lists its active segment") }

    fn log(&self) -> String { format!("{:016x}.log", self.active().0) }
}

/// The rows one entry changed, as the log keeps them.
#[derive(Clone, Serialize, Deserialize)]
struct Line { from: u64, end: u64, head: Head, rows: Vec<Pair> }

impl Line {
    fn text(&self) -> String {
        let body = serde_json::to_string(self).expect("rows always encode");
        format!("{} {body}\n", digest_hex(sha256(body.as_bytes())))
    }

    fn read(text: &[u8]) -> Option<Self> {
        let (digest, body) = text.strip_suffix(b"\n")?.split_at_checked(65)?;
        (digest.strip_suffix(b" ")? == digest_hex(sha256(body)).as_bytes()).then(|| serde_json::from_slice(body).ok())?
    }
}

/// The present of a journal, as of one head. It stays readable while writers
/// go on.
pub struct View {
    dir: PathBuf,
    tip: Tip,
    tables: Vec<Table>,
    /// Rows changed in the active segment.
    recent: BTreeMap<String, Cell>,
    entries: usize,
    head: Head,
    end: u64,
    /// Bytes of the log in use, and rows it does not have yet.
    logged: u64,
    late: Vec<Line>,
    parts: RefCell<HashMap<usize, Rc<Part>>>,
    read: RefCell<HashMap<u64, Rc<Entry>>>,
}

impl View {
    /// Call with a lock on the folder.
    fn load(dir: &Path) -> Result<Self> { Self::load_after(dir, None) }

    /// The same after this process has saved everything up to a head.
    fn load_after(dir: &Path, saved: Option<&Head>) -> Result<Self> {
        Self::from_tip(dir, Tip::load(dir)?, false, saved)
    }

    fn from_tip(dir: &Path, tip: Tip, rebuild: bool, saved: Option<&Head>) -> Result<Self> {
        let rows = made(dir);
        if !private(&rows, true)? { return Err(Trouble::Rows("missing rows folder".into())); }
        let tables = tip.tables.iter().map(|listing| Table::open(&rows, listing)).collect::<Result<_>>()?;
        let log = match fs::read(rows.join(tip.log())) {
            Err(e) if e.kind() == io::ErrorKind::NotFound => vec![],
            log => log?,
        };
        let mut view = Self {
            dir: dir.to_owned(), head: tip.head.clone(), end: tip.active().0, tip, tables, recent: BTreeMap::new(),
            entries: 0, logged: 0, late: vec![], parts: RefCell::default(), read: RefCell::default(),
        };
        // Even when rebuilding all rows from the journal, the last intact
        // log line is evidence of how far the journal once reached.
        let (mut end, mut logged_head) = (view.end, None);
        for text in log.split_inclusive(|b| *b == b'\n') {
            let Some(line) = Line::read(text).filter(|line| line.from == end) else { break };
            end = line.end;
            if rebuild {
                logged_head = Some(line.head);
            } else {
                view.absorb(line);
                view.logged += text.len() as u64;
            }
        }
        let active = view.tip.segments.len() - 1;
        let part = view.part(active)?;
        if part.previous() != active.checked_sub(1).map(|i| &view.tip.segments[i].1) {
            return Err(Trouble::Rows("the tip skips a segment".into()));
        }
        if !part.ends(logged_head.as_ref().unwrap_or(&view.head), end)? {
            return Err(Trouble::Journal("entries that were recorded are missing at its end".into()));
        }
        while let Some(group) = part.group::<Json>(view.end)? {
            if group.parent != view.head.sha256 || group.first != view.head.next {
                return Err(Trouble::Journal("a group does not follow the last".into()));
            }
            let line = Line { rows: view.derive(&only(view.end, group.events)?)?, from: view.end, end: group.end, head: group.head };
            view.late.push(line.clone());
            view.absorb(line);
        }
        if view.end < end { return Err(Trouble::Journal("entries that were recorded are missing".into())); }
        // Every writer syncs before it adds to the log. So a last line with
        // this head shows that all of it is saved, even if another line is
        // damaged. Otherwise the last writer may have been killed before that,
        // or its sync failed. Nobody may rely on an entry, or hear that it is
        // recorded, while a power cut can still take it away.
        if view.end > end && saved != Some(&view.head) {
            let last = log.split_inclusive(|b| *b == b'\n').next_back().and_then(Line::read);
            if last.is_none_or(|line| line.head != view.head) { part.save(end, view.end)?; }
        }
        Ok(view)
    }

    /// The rows that an entry changes when it is recorded next.
    fn derive(&self, entry: &Entry) -> std::result::Result<Vec<Pair>, Fault<Trouble>> {
        let mut draft = Draft::new(self);
        draft.enter(self.end, entry)?;
        Ok(draft.changed().iter().map(|(key, row)| (key.clone(), row.as_ref().map(cell))).collect())
    }

    fn absorb(&mut self, line: Line) {
        self.recent.extend(line.rows);
        self.entries += 1;
        (self.head, self.end) = (line.head, line.end);
    }

    /// Write down the rows the log lacks. Never synced, since the journal can
    /// give them again.
    fn log(&mut self) -> Result<()> {
        let path = made(&self.dir).join(self.tip.log());
        let mut file = File::options().write(true).create(true).truncate(false).mode(0o600).open(path)?;
        file.set_len(self.logged)?;
        file.seek(io::SeekFrom::End(0))?;
        let text: String = self.late.iter().map(Line::text).collect();
        file.write_all(text.as_bytes())?;
        self.logged += text.len() as u64;
        self.late.clear();
        Ok(())
    }

    fn part(&self, number: usize) -> Result<Rc<Part>> {
        if let Some(part) = self.parts.borrow().get(&number) { return Ok(part.clone()); }
        let part = Rc::new(segments::part(self.dir.join("journal"), &self.tip.segments[number].1)?);
        self.parts.borrow_mut().insert(number, part.clone());
        Ok(part)
    }

    /// What was recorded at a position.
    fn group(&self, at: u64) -> Result<Group<Json>> {
        let missing = || Trouble::Rows(format!("no entry at {at}"));
        let number = self.tip.segments.partition_point(|(start, _)| *start <= at).checked_sub(1).ok_or_else(missing)?;
        self.part(number)?.group(at)?.ok_or_else(missing)
    }

    /// The digest of the last entry. A caller can require it unchanged.
    pub fn head(&self) -> &str { &self.head.sha256 }

    /// How many entries were recorded.
    pub fn count(&self) -> u64 { self.head.next }

    /// All rows in order, the newest version of each.
    fn rows(&self) -> Result<impl Iterator<Item = Result<Pair>> + '_> {
        Ok(table::merge(self.sources(0)?).filter(|row| !matches!(row, Ok((_, None)))))
    }

    /// The recent rows and those of the tables from `first`, newest first.
    fn sources(&self, first: usize) -> Result<Vec<Box<dyn Iterator<Item = Result<Pair>> + '_>>> {
        let recent = self.recent.iter().map(|(key, cell)| Ok((key.clone(), cell.clone())));
        let mut sources: Vec<Box<dyn Iterator<Item = _>>> = vec![Box::new(recent)];
        for table in self.tables[first..].iter().rev() { sources.push(Box::new(table.scan()?)); }
        Ok(sources)
    }

    /// Move the recent rows to a new table, with each older table that is not
    /// much larger. The number of tables grows with the logarithm of the rows.
    fn compact(&self) -> Result<Vec<Listing>> {
        let (mut kept, mut size) = (self.tables.len(), self.recent.len() as u64);
        while kept > 0 && self.tables[kept - 1].len() <= 3 * size {
            kept -= 1;
            size += self.tables[kept].len();
        }
        // An empty cell matters only while an older table has the row.
        let hides = |key: &str| -> Result<bool> {
            for table in self.tables[..kept].iter().rev() {
                if let Some(cell) = table.get(key)? { return Ok(cell.is_some()); }
            }
            Ok(false)
        };
        let rows = table::merge(self.sources(kept)?).filter_map(|row| match row {
            Ok((key, None)) => hides(&key).map(|hides| hides.then_some((key, None))).transpose(),
            row => Some(row),
        });
        let new = table::write(&made(&self.dir), format!("{}.table", fresh()?), rows)?;
        Ok(self.tip.tables[..kept].iter().cloned().chain(new).collect())
    }
}

fn cell(row: &Row) -> Box<RawValue> { to_raw_value(row).expect("a row always encodes") }

fn parse(cell: &RawValue) -> Result<Row> {
    serde_json::from_str(cell.get()).map_err(|e| Trouble::Rows(e.to_string()))
}

/// Every group holds the entry of one request.
fn only(at: u64, events: Vec<Event<Json>>) -> Result<Entry> {
    let Ok([Event { run: 0, input }]) = <[_; 1]>::try_from(events) else {
        return Err(Trouble::Journal("a group must hold one entry".into()));
    };
    // Its digest was right, so these are the bytes that some itl wrote.
    serde_json::from_str(input.text()).map_err(|e| {
        let writer = input.value()["itl"].as_str().map_or(String::new(), |itl| format!(", {itl},"));
        Trouble::Setup(format!("this itl cannot go on from what was recorded at {at}. Another version{writer} wrote it, so use that or a newer one ({e})"))
    })
}

impl View {
    fn nearest(&self, prefix: &str, from: &str, forward: bool) -> Result<Option<(String, Row)>> {
        let mut from = from.to_owned();
        loop {
            let recent = if forward {
                self.recent.range::<str, _>((Bound::Excluded(from.as_str()), Bound::Unbounded)).next()
            } else {
                self.recent.range::<str, _>((Bound::Unbounded, Bound::Excluded(from.as_str()))).next_back()
            };
            let mut found = recent.map(|(key, cell)| (key.clone(), cell.clone()));
            for table in self.tables.iter().rev() {
                let Some(other) = table.next(&from, forward)? else { continue };
                // On equal keys the newer source, found first, stays.
                if found.as_ref().is_none_or(|(key, _)| if forward { other.0 < *key } else { other.0 > *key }) { found = Some(other); }
            }
            match found.filter(|(key, _)| key.starts_with(prefix)) {
                None => return Ok(None),
                Some((key, Some(cell))) => return Ok(Some((key, parse(&cell)?))),
                Some((key, None)) => from = key,
            }
        }
    }
}

impl Rows for View {
    type Error = Trouble;

    fn row(&self, key: &str) -> Result<Option<Row>> {
        let mut found = self.recent.get(key).cloned();
        for table in self.tables.iter().rev() {
            if found.is_some() { break; }
            found = table.get(key)?;
        }
        found.flatten().map(|cell| parse(&cell)).transpose()
    }

    fn after(&self, prefix: &str, from: &str) -> Result<Option<(String, Row)>> { self.nearest(prefix, from, true) }

    fn before(&self, prefix: &str, upto: &str) -> Result<Option<(String, Row)>> { self.nearest(prefix, upto, false) }

    fn entry(&self, at: u64) -> Result<Rc<Entry>> {
        if let Some(entry) = self.read.borrow().get(&at) { return Ok(entry.clone()); }
        let entry = Rc::new(only(at, self.group(at)?.events)?);
        self.read.borrow_mut().insert(at, entry.clone());
        Ok(entry)
    }
}

/// What came of a request. Once this exists, the request is on disk.
#[derive(Debug)]
pub struct Applied {
    pub replies: Vec<Reply>,
    /// The same request was recorded before.
    pub repeated: bool,
    /// The head this request left behind, also when it is repeated later. Then
    /// a caller who expects it next is refused if anything came in between.
    pub head: String,
    /// Upkeep that failed. The next request tries it again.
    pub warning: Option<String>,
}

/// What an audit went through.
#[derive(Debug, PartialEq, Serialize)]
pub struct Audited { pub head: String, pub entries: u64, pub segments: usize, pub rows: u64 }

/// What one entry can hold. A frame of the engine is a little larger.
const LARGEST: usize = 15 << 20;

/// How much the active segment may hold. Every request reads all of it.
#[derive(Clone, Copy, Debug)]
pub struct Limits { pub entries: usize, pub bytes: u64 }

impl Default for Limits {
    fn default() -> Self { Self { entries: 512, bytes: 512 * 1024 } }
}

/// A repository's journal, in a private folder named by the repository's ID.
#[derive(Debug)]
pub struct Shared { dir: PathBuf, id: String, limits: Limits }

type Answer<T> = std::result::Result<T, Failed<Trouble>>;

impl Shared {
    /// Start an empty journal in a folder that does not exist yet.
    pub fn create(dir: &Path) -> Result<Self> {
        let id = dir.file_name().and_then(|name| name.to_str()).ok_or_else(|| Trouble::Setup("missing repository ID".into()))?;
        DirBuilder::new().mode(0o700).create(dir)?;
        DirBuilder::new().mode(0o700).create(made(dir))?;
        let writer = segments::create(dir.join("journal"), Entries::identity(id), Entries)?;
        let segments = vec![(writer.committed_bytes(), writer.generation().clone())];
        Tip { segments, head: writer.head().clone(), tables: vec![], next: None }.save(dir)?;
        Self::open(dir.to_owned())
    }

    pub fn open(dir: PathBuf) -> Result<Self> {
        if !private(&dir, true)? { return Err(Trouble::Setup(format!("no journal in {}", dir.display()))); }
        let id = dir.file_name().and_then(|name| name.to_str()).ok_or_else(|| Trouble::Setup("missing repository ID".into()))?.to_owned();
        Ok(Self { dir, id, limits: Limits::default() })
    }

    pub fn limited(self, limits: Limits) -> Self { Self { limits, ..self } }

    pub fn id(&self) -> &str { &self.id }
    pub fn path(&self) -> &Path { &self.dir }

    fn lock(&self, write: bool) -> Result<File> { Ok(directory_lock(&self.dir, write, Duration::from_secs(30))?) }

    // Make damaged rows again and repeat. The journal is never repaired.
    fn mended<T>(&self, act: impl Fn() -> Answer<T>) -> Answer<(T, Option<String>)> {
        match act() {
            Err(Failed { fault: Fault::Storage(Trouble::Rows(why)), .. }) => {
                self.rebuild().map_err(Fault::Storage)?;
                Ok((act()?, Some(format!("made the rows again from the journal ({why})"))))
            }
            answer => Ok((answer?, None)),
        }
    }

    /// Ask about the present. The question can be put twice.
    pub fn read<T>(&self, ask: impl Fn(&Draft<&View>, &View) -> std::result::Result<T, Fault<Trouble>>) -> Answer<(T, Option<String>)> {
        self.mended(|| {
            let lock = self.lock(false).map_err(Fault::Storage)?;
            let view = View::load(&self.dir).map_err(Fault::Storage)?;
            drop(lock);
            if !view.late.is_empty() { self.catch_up(&view.head); }
            Ok(ask(&Draft::new(&view), &view)?)
        })
    }

    /// Leave the rows that a question had to make for the next one. Otherwise
    /// each would save the same entries again, if this version of itl only
    /// reads and another one writes. Never wait for this.
    fn catch_up(&self, saved: &Head) {
        let Ok(_lock) = directory_lock(&self.dir, true, std::time::Duration::ZERO) else { return };
        let _ = View::load_after(&self.dir, Some(saved)).and_then(|mut view| view.log());
    }

    /// Carry out a request at a supplied time, for tests and imports.
    pub fn apply(&self, request: &Request, now: u64) -> Answer<Applied> {
        self.apply_with_clock(request, || now)
    }

    /// Read the clock in Unix milliseconds after waiting for the writer lock
    /// and loading the rows. A lease may expire during either, or during a
    /// rebuild. After an I/O error repeat the request with the same ID.
    pub fn apply_with_clock(&self, request: &Request, now: impl Fn() -> u64) -> Answer<Applied> {
        let (mut applied, mended) = self.mended(|| {
            let mut session = self.session().map_err(Fault::Storage)?;
            session.apply(request, now())
        })?;
        applied.warning = mended.or(applied.warning);
        Ok(applied)
    }

    /// Keep the lock for many requests, such as an import. Others wait.
    pub fn session(&self) -> Result<Session<'_>> {
        let lock = self.lock(true)?;
        Ok(Session { shared: self, view: View::load(&self.dir)?, stale: false, writer: None, _lock: lock })
    }

    /// Seal the active segment and move its rows to a table.
    fn rotate(&self, view: &View, writer: segments::Writer<Entries>) -> Result<segments::Writer<Entries>> {
        // The larger file first. If the disk is full, nothing is staged yet.
        let tables = view.compact()?;
        reached("compacted")?;
        let stage = writer.stage()?;
        reached("staged")?;
        let mut segments = view.tip.segments.clone();
        segments.push((view.end, stage.generation().clone()));
        let next = Tip { segments, head: view.head.clone(), tables, next: None };
        Tip { next: Some(Box::new(next.clone())), ..view.tip.clone() }.save(&self.dir)?;
        reached("prepared")?;
        let writer = stage.activate()?;
        reached("activated")?;
        next.save(&self.dir)?;
        reached("switched")?;
        self.sweep(&next)?;
        Ok(writer)
    }

    /// Remove what this version made from the journal and no longer uses. Only
    /// names that this module makes, so nothing a person left here is lost.
    fn sweep(&self, tip: &Tip) -> Result<()> {
        let hex = |part: Option<&str>, size| part.is_some_and(|part| {
            part.len() == size && part.bytes().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f'))
        });
        let log = tip.log();
        for (dir, rows) in [(made(&self.dir), true), (self.dir.clone(), false)] {
            for file in fs::read_dir(dir)? {
                let file = file?;
                let name = file.file_name().to_string_lossy().into_owned();
                let used = name == log || tip.tables.iter().any(|listing| listing.name == name);
                let ours = hex(name.strip_prefix("new-"), 32) || rows && (hex(name.strip_suffix(".log"), 16) || hex(name.strip_suffix(".table"), 32));
                if ours && !used { fs::remove_file(file.path())?; }
            }
        }
        Ok(())
    }

    /// Make everything but the journal again, from the journal alone.
    pub fn rebuild(&self) -> Result<()> {
        let _lock = self.lock(true)?;
        let journal = self.dir.join("journal");
        // Without rows nothing tells what a killed command has synced. It may
        // just have put a backup in place, or have begun a segment.
        for path in [self.dir.parent().expect("inside the folder of journals"), &self.dir, &journal] { File::open(path)?.sync_all()?; }
        let segments = chain(&journal)?;
        let mut draft = Draft::new(Memory);
        // Replay the sealed segments. Loading the view replays the active one.
        let head = walk(&journal, &segments, segments[segments.len() - 1].0, |at, entry| draft.enter(at, entry).map_err(certain))?;
        let rows = made(&self.dir);
        folder(&rows)?;
        let table = table::write(&rows, format!("{}.table", fresh()?), present(&draft).map(Ok))?;
        let staged = table.as_ref().map(|table| rows.join(&table.name));
        let tip = Tip { segments, head, tables: table.into_iter().collect(), next: None };
        let mut view = View::from_tip(&self.dir, tip, true, None).inspect_err(|_| {
            if let Some(path) = staged { let _ = fs::remove_file(path); }
        })?;
        match fs::remove_file(rows.join(view.tip.log())) {
            Err(e) if e.kind() != io::ErrorKind::NotFound => return Err(e.into()),
            _ => {}
        }
        view.tip.save(&self.dir)?;
        self.sweep(&view.tip)?;
        view.log()
    }

    /// Read the whole history, check it and compare the rows with a replay.
    /// Writers can go on meanwhile.
    pub fn audit(&self) -> Result<Audited> {
        let lock = self.lock(false)?;
        let view = View::load(&self.dir)?;
        drop(lock);
        let mut draft = Draft::new(Memory);
        let (journal, segments) = (self.dir.join("journal"), &view.tip.segments);
        let head = walk(&journal, segments, view.end, |at, entry| draft.enter(at, entry).map_err(certain))?;
        if head != view.head { return Err(Trouble::Journal("it does not end at the recorded head".into())); }
        let (mut expected, mut rows) = (present(&draft), 0);
        for row in view.rows()? {
            let ((key, cell), other) = (row?, expected.next());
            let same = other.as_ref().is_some_and(|(k, c)| *k == key && c.as_ref().map(|c| c.get()) == cell.as_ref().map(|c| c.get()));
            if !same { return Err(Trouble::Rows(format!("{key:?} differs from a replay"))); }
            rows += 1;
        }
        if let Some((key, _)) = expected.next() { return Err(Trouble::Rows(format!("{key:?} is missing"))); }
        Ok(Audited { head: head.sha256, entries: head.next, segments: segments.len(), rows })
    }
}

/// Every segment from the oldest, by the links between them.
fn chain(journal: &Path) -> Result<Vec<(u64, Pin)>> {
    let (mut segments, mut next) = (vec![], Some(segments::active(journal)?));
    while let Some(pin) = next {
        let part = segments::part(journal, &pin)?;
        segments.push((part.start()?.1, pin));
        next = part.previous().cloned();
    }
    segments.reverse();
    Ok(segments)
}

/// The entries of one segment with their positions, as one unbroken history.
struct Read { parent: String, first: u64, entries: Vec<(u64, Entry)>, last: Head }

fn read(journal: &Path, (start, pin): &(u64, Pin), end: u64) -> Result<Read> {
    let broken = |why: String| Trouble::Journal(why);
    let part = segments::part(journal, pin)?;
    let (parent, mut at) = part.start()?;
    if at != *start { return Err(broken(format!("the segment does not start at {start}"))); }
    let (mut entries, mut first, mut last) = (Vec::new(), None, Head { next: 0, sha256: parent.to_owned() });
    while at < end {
        let group = part.group::<Json>(at)?.ok_or_else(|| broken(format!("the history stops at {at}")))?;
        let next = *first.get_or_insert(group.first) + entries.len() as u64;
        if (&group.parent, group.first) != (&last.sha256, next) { return Err(broken(format!("the group at {at} does not follow the last"))); }
        entries.push((at, only(at, group.events)?));
        (last, at) = (group.head, group.end);
    }
    if at != end { return Err(broken(format!("nothing ends at {end}"))); }
    Ok(Read { parent: parent.to_owned(), first: first.unwrap_or(0), entries, last })
}

/// Segments that other threads read ahead. More hardly help, since applying
/// the entries in order takes longer than reading them.
const AHEAD: usize = 2;

/// Visit each entry up to `end`, a boundary in the last segment. Check that
/// the groups form one unbroken history and return its head.
fn walk(journal: &Path, segments: &[(u64, Pin)], end: u64, mut visit: impl FnMut(u64, &Entry) -> Result<()>) -> Result<Head> {
    let ends = |i: usize| segments.get(i + 1).map_or(end, |(next, _)| *next);
    std::thread::scope(|scope| {
        let mut waiting = segments.iter().enumerate().map(|(i, segment)| scope.spawn(move || read(journal, segment, ends(i))));
        let mut ahead: VecDeque<_> = waiting.by_ref().take(AHEAD).collect();
        let mut head: Option<Head> = None;
        while let Some(segment) = ahead.pop_front() {
            ahead.extend(waiting.next());
            let Read { parent, first, entries, last } = segment.join().expect("reading a segment does not panic")?;
            let follows = match &head {
                Some(head) => head.sha256 == parent && (entries.is_empty() || head.next == first),
                None => first == 0,
            };
            if !follows { return Err(Trouble::Journal("a segment does not follow the last".into())); }
            for (at, entry) in &entries { visit(*at, entry)?; }
            // An empty segment only repeats where the last one ended.
            head = if entries.is_empty() && head.is_some() { head } else { Some(last) };
        }
        head.ok_or_else(|| Trouble::Journal("it has no segments".into()))
    })
}

/// One writer at work. After an error, start another.
pub struct Session<'a> {
    shared: &'a Shared,
    view: View,
    /// Upkeep stopped halfway, so look at the files again.
    stale: bool,
    // Opened by the first request that has something to record.
    writer: Option<segments::Writer<Entries>>,
    _lock: File,
}

impl Session<'_> {
    pub fn apply(&mut self, request: &Request, now: u64) -> Answer<Applied> {
        if self.stale {
            (self.writer, self.view) = (None, View::load(&self.shared.dir).map_err(Fault::Storage)?);
            self.stale = false;
        }
        let decision = Draft::new(&self.view).decide(request, self.view.head(), now)?;
        let replies = decision.replies;
        let Some(entry) = decision.entry else {
            let head = match decision.repeated {
                Some(at) => self.view.group(at).map_err(Fault::Storage)?.head.sha256,
                None => self.view.head().to_owned(),
            };
            return Ok(Applied { replies, repeated: decision.repeated.is_some(), head, warning: None });
        };
        let text = Json::of(&entry);
        if text.text().len() > LARGEST { return Err(Fault::Invalid("this makes more than 15 MiB to record. Use several requests".into()).into()); }
        let rows = self.view.derive(&entry)?;
        reached("decided").map_err(Fault::Storage)?;
        // If this fails, only the journal can tell what became of it.
        self.commit(text, rows).inspect_err(|_| self.stale = true).map_err(Fault::Storage)?;
        reached("committed").map_err(Fault::Storage)?;
        // The request is done. Nothing below can undo it or change the answer.
        let head = self.view.head().to_owned();
        let warning = self.upkeep().err().map(|e| e.to_string());
        self.stale = warning.is_some();
        Ok(Applied { replies, repeated: false, head, warning })
    }

    fn commit(&mut self, entry: Json, rows: Vec<Pair>) -> Result<()> {
        let view = &mut self.view;
        let writer = match self.writer.take() {
            Some(writer) => writer,
            None => {
                let (journal, id) = (self.shared.dir.join("journal"), Entries::identity(&self.shared.id));
                let (writer, later) = segments::follow(journal, id, Entries, &view.tip.active().1, &view.head, view.end)?;
                if !later.is_empty() { return Err(Trouble::Journal("another program writes to it".into())); }
                writer
            }
        };
        let (writer, _) = writer.commit(view.head.next, &[Event { run: 0, input: entry }])?;
        let line = Line { from: view.end, end: writer.committed_bytes(), head: writer.head().clone(), rows };
        self.writer = Some(writer);
        view.late.push(line.clone());
        view.absorb(line);
        Ok(())
    }

    fn upkeep(&mut self) -> Result<()> {
        self.view.log()?;
        reached("logged")?;
        let (view, limits) = (&self.view, self.shared.limits);
        if view.entries < limits.entries && view.end - view.tip.active().0 < limits.bytes { return Ok(()); }
        let writer = self.writer.take().expect("a commit leaves its writer");
        self.writer = Some(self.shared.rotate(view, writer)?);
        self.view = View::load(&self.shared.dir)?;
        Ok(())
    }
}

fn certain(fault: Fault<std::convert::Infallible>) -> Trouble {
    match fault {
        Fault::Storage(never) => match never {},
        Fault::Damaged(why) | Fault::Invalid(why) | Fault::Conflict(why) | Fault::Refused(_, why) => Trouble::Journal(why),
    }
}

fn present(draft: &Draft<Memory>) -> impl Iterator<Item = Pair> + '_ {
    draft.changed().iter().filter_map(|(key, row)| row.as_ref().map(|row| (key.clone(), Some(cell(row)))))
}

#[cfg(test)]
mod tests;
