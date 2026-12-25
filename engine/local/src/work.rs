//! A journal that every checkout of a repository shares. Each request that
//! changes something has an entry of its own. [super::past] keeps the journal
//! with its rows, and requests that arrive at the same time are written
//! together, see [super::waiting].
use super::{
    busy_lock, ends::Ends, past::{live, made, Each, Open, Past, Subject}, private, rows::{self, Pair}, upkeep, waiting::{Asked, Together}, Part, Unfinished, PATIENT,
};
pub use super::rows::{Result, Trouble};
use itl_engine::{journal::{segments::Group, tail, Head, Identity}, Event};
use itl_work::{Call, Draft, Entries, Entry, Failed, Fault, Json, Request, Row, Rows};
use serde::{Deserialize, Serialize};
use serde_json::value::{to_raw_value, RawValue};
use std::{
    cell::RefCell, collections::HashMap, fs::{DirBuilder, File}, io, os::unix::fs::DirBuilderExt, path::{Path, PathBuf}, rc::Rc,
};

mod copies;
pub use copies::{verify, Copied};
mod older;
mod repository;
use repository::setup;
pub(crate) use repository::locate;
pub use repository::Start;

impl From<Fault<Trouble>> for Trouble {
    // Only for entries already in the journal, where nothing else can happen.
    fn from(fault: Fault<Trouble>) -> Self {
        match fault {
            Fault::Storage(e) => e,
            Fault::Damaged(why) | Fault::Invalid(why) | Fault::Conflict(why) | Fault::Refused(_, why) => Self::Journal(why),
        }
    }
}

impl Subject for Entries {
    const RULE: Self = Entries;
    /// What entries hold has a number of its own, [itl_work::FORMAT].
    const ROWS: u32 = 3;
    const RETURNS: bool = false;
    /// Entries that were read. One can hold thousands of events.
    type Beside = Rc<RefCell<HashMap<u64, Rc<Entry>>>>;
    type Said = Entry;

    fn identity(stream: &str) -> Identity<'_> { Entries::identity(stream) }

    fn ends(dir: &Path) -> super::Result<Option<Ends>> { Ends::load(dir).map(Some) }

    fn writer(dir: &Path, lock: File, kept: Option<Open<Self>>) -> super::Result<Open<Self>> {
        // Without rows nothing tells what a killed command has synced. It may
        // just have put a backup in place.
        if !has_rows(dir) { for path in [dir.parent().unwrap_or(dir), dir] { File::open(path)?.sync_all()?; } }
        let ends = Ends::load(dir)?.settled::<Self>(dir)?;
        Open::on(dir, Some(lock), Some(ends.head.clone()), Some(ends), Rc::default(), kept)
    }

    fn beside(_: &Path, _: Option<&Ends>) -> super::Result<Self::Beside> { Ok(Rc::default()) }

    fn after(read: &Self::Beside, _: &Ends) -> super::Result<Self::Beside> { Ok(read.clone()) }

    fn forget(read: &Self::Beside) { read.borrow_mut().clear() }

    fn said(at: u64, group: Group<Json>) -> rows::Result<Entry> { only(at, &group.events) }

    fn rows(past: &Past<Self>, all: impl FnOnce(&mut Each<Self>) -> rows::Result<()>) -> rows::Result<Vec<Pair>> {
        let mut draft = Draft::new(past);
        all(&mut |at, entry| Ok(draft.enter(at, entry)?))?;
        Ok(changed(&draft))
    }
}

fn has_rows(dir: &Path) -> bool { made::<Entries>(dir).join("tip").exists() }

/// The present of the journal, as of one head. It stays readable while
/// writers go on.
pub type View = Past<Entries>;

impl View {
    /// The digest of the last entry. A caller can require it unchanged.
    pub fn head(&self) -> &str { &self.head.sha256 }

    /// How many entries were recorded.
    pub fn count(&self) -> u64 { self.head.next }

    /// A byte offset in the logical journal, unchanged by packing.
    pub fn end(&self) -> u64 { self.end }

    /// Verify a previously saved boundary, including when a pack now covers it.
    pub fn contains(&self, head: &Head, end: u64) -> Result<bool> {
        if head.next == self.count() { return Ok(head.sha256 == self.head() && end == self.end); }
        if head.next > self.count() || end >= self.end { return Ok(false); }
        if head.next == 0 {
            let (header, first) = tail::beginning(Entries::identity(&self.stream), &Entries)?;
            return Ok(*head == first && end == header.len() as u64);
        }
        Ok(self.ends(head, end)?)
    }

    fn nearest(&self, prefix: &str, from: &str, forward: bool) -> Result<Option<(String, Row)>> {
        self.rows(|layers| layers.nearest(prefix, from, forward))?.map(|(key, cell)| Ok((key, super::past::parse(&cell)?))).transpose()
    }
}

impl Rows for View {
    type Error = Trouble;

    fn row(&self, key: &str) -> Result<Option<Row>> { self.cell(key) }

    fn after(&self, prefix: &str, from: &str) -> Result<Option<(String, Row)>> { self.nearest(prefix, from, true) }

    fn before(&self, prefix: &str, upto: &str) -> Result<Option<(String, Row)>> { self.nearest(prefix, upto, false) }

    fn entry(&self, at: u64) -> Result<Rc<Entry>> {
        if let Some(entry) = self.beside.borrow().get(&at) { return Ok(entry.clone()); }
        let entry = Rc::new(only(at, &self.group(at)?.events)?);
        self.beside.borrow_mut().insert(at, entry.clone());
        Ok(entry)
    }
}

/// The rows that a draft changes. None marks one that is gone.
fn changed<S: Rows>(draft: &Draft<S>) -> Vec<Pair> {
    let cell = |row: &Row| to_raw_value(row).expect("a row always encodes");
    draft.changed().iter().map(|(key, row)| (key.clone(), row.as_ref().map(cell))).collect()
}

/// Every group holds the entry of one request.
fn only(at: u64, events: &[Event<Json>]) -> Result<Entry> {
    let [Event { run: 0, input }] = events else { return Err(Trouble::Journal("a group must hold one entry".into())) };
    // Its digest was right, so these are the bytes that some itl wrote.
    serde_json::from_str(input.text()).map_err(|e| {
        let writer = input.value()["itl"].as_str().map_or(String::new(), |itl| format!(", {itl},"));
        Trouble::Setup(format!("this itl cannot go on from what was recorded at {at}. Another version{writer} wrote it, so use that or a newer one ({e})"))
    })
}

/// What came of a request. Once this exists, the request is on disk.
#[derive(Debug, Serialize, Deserialize)]
pub struct Applied {
    pub replies: Box<RawValue>,
    /// The same request was recorded before.
    pub repeated: bool,
    /// The head this request left behind, also when it is repeated later. Then
    /// a caller who expects it next is refused if anything came in between.
    pub head: String,
    /// Upkeep that failed. The next request tries it again.
    #[serde(skip)]
    pub warning: Option<String>,
}

/// What an audit went through.
#[derive(Debug, PartialEq, Serialize)]
pub struct Audited { pub head: String, pub entries: u64, pub packs: usize, pub rows: u64 }

/// What it took to compress the older part.
#[derive(Debug, PartialEq, Serialize)]
pub struct Packed {
    pub head: String,
    pub packs: usize,
    /// What the journal takes on the disk, without its rows.
    pub bytes: u64,
    /// What the files had that are gone now.
    pub freed: u64,
}

/// What one entry can hold. A frame of the engine is a little larger.
const LARGEST: usize = 15 << 20;

type Answer<T> = std::result::Result<T, Failed<Trouble>>;

/// Decide a request, and take its entry into what is written next.
fn decide(open: &mut Open<Entries>, request: &Request, now: impl Fn() -> u64) -> Answer<Applied> {
    let decision = loop {
        let base = open.past.base.get();
        let decision = Draft::new(&open.past).decide(request, open.past.head(), now());
        // If damaged rows had to be made again, that took a while and a lease may have run out.
        if open.past.base.get() == base { break decision?; }
    };
    let head = match (decision.entry, decision.repeated) {
        (None, None) => open.past.head.sha256.clone(),
        (None, Some(at)) => open.past.group(at).map_err(Fault::Storage)?.head.sha256.clone(),
        (Some(entry), _) => {
            let text = Json::of(&entry);
            if text.text().len() > LARGEST { return Err(Fault::Invalid("this makes more than 15 MiB to record. Use several requests".into()).into()); }
            let rows = {
                let mut draft = Draft::new(&open.past);
                draft.enter(open.past.end, &entry)?;
                changed(&draft)
            };
            let events = vec![Event { run: 0, input: text }];
            let frame = open.frame(&events).map_err(|e| Fault::Storage(e.into()))?;
            open.add(events, frame, vec![], rows);
            open.past.head.sha256.clone()
        }
    };
    let replies = to_raw_value(&decision.replies).expect("a reply always encodes");
    Ok(Applied { replies, repeated: decision.repeated.is_some(), head, warning: None })
}

/// A request on its way to whoever writes it: the version of itl that asks,
/// what only that one can know, a digest of the changes and all of the rest.
type Posted = (Option<String>, Option<Call>, String, Request);

fn posted(request: &Request) -> Vec<u8> {
    let text = RawValue::from_string(request.text()).expect("a request is JSON");
    serde_json::to_vec(&(&request.itl, &request.call, request.digest(), text)).expect("a request always encodes")
}

/// One program with requests for the journal. Between two writes it keeps
/// what it knows, and never the lock.
pub struct Writer { together: Together<Entries> }

impl Writer {
    /// Carry out requests, in this order and with as few writes as possible.
    /// Returns the answers to the first ones, at least one. `now` reads the
    /// clock in Unix milliseconds once the lock is there and the rows are
    /// loaded, since a lease may expire during either. After an I/O error
    /// repeat the requests with the same IDs.
    pub fn apply(&mut self, requests: &[Request], now: impl Fn() -> u64) -> Result<Vec<Answer<Applied>>> {
        let Some(Request { itl, .. }) = requests.first() else { return Ok(vec![]) };
        let mut trouble = None;
        let said = self.together.add(requests, posted, |open, asked| {
            let other;
            let request = match asked {
                Asked::Own(request) => request,
                Asked::Other(asked) => {
                    let (version, call, digest, request): Posted = serde_json::from_slice(asked).ok()?;
                    // Another version can decide by other rules. That one does it itself, once it has the lock.
                    if version != *itl || request.digest() != digest { return None; }
                    other = Request { itl: version, call, ..request };
                    &other
                }
            };
            match decide(open, request, &now) {
                Err(Failed { fault: fault @ (Fault::Storage(_) | Fault::Damaged(_)), .. }) => { trouble = Some(fault); None }
                answer => Some(answer),
            }
        });
        let mut answers = match (said, trouble) {
            (Err(_), Some(fault)) => return Err(fault.into()),
            (said, _) => said?,
        };
        if let Some(Ok(first)) = answers.first_mut() { first.warning = self.together.warning(); }
        Ok(answers)
    }

    /// The same for one request.
    pub fn one(&mut self, request: &Request, now: impl Fn() -> u64) -> Answer<Applied> {
        self.apply(std::slice::from_ref(request), now).map_err(Fault::Storage)?.remove(0)
    }

    /// See [Together::upkeep]. Returns why it failed.
    pub fn upkeep(&mut self) -> Option<String> {
        self.together.upkeep();
        self.together.warning()
    }

    /// See [Together::upkeep_aside]. Returns why the one before failed.
    pub fn upkeep_aside(&mut self) -> Option<String> {
        self.together.upkeep_aside();
        self.together.warning()
    }
}

/// A repository's journal, in a private folder named by the repository's ID.
#[derive(Debug)]
pub struct Shared { dir: PathBuf, id: String }

impl Shared {
    /// Start an empty journal in a folder that does not exist yet.
    pub fn create(dir: &Path) -> Result<Self> {
        DirBuilder::new().mode(0o700).create(dir)?;
        let (header, head) = tail::beginning(Entries::identity(super::past::stream(dir)?), &Entries)?;
        super::ends::new(dir, "events", &header)?;
        Ends::begin(dir, head, header.len() as u64, None)?;
        let shared = Self::open(dir.to_owned())?;
        shared.rebuild()?;
        Ok(shared)
    }

    pub fn open(dir: PathBuf) -> Result<Self> {
        if !private(&dir, true)? { return Err(Trouble::Setup(format!("no journal in {}", dir.display()))); }
        if older::is(&dir) {
            return Err(Trouble::Setup("this journal is still in the format of an older itl. `itl work upgrade` moves it to the present one, and after that no older itl can use it".into()));
        }
        Ok(Self { id: super::past::stream(&dir)?.to_owned(), dir })
    }

    pub fn id(&self) -> &str { &self.id }
    pub fn path(&self) -> &Path { &self.dir }

    /// The journal as far as it is confirmed, with the lock of a reader. If its
    /// last write was interrupted, or it has no rows, somebody who may write
    /// has to look first.
    fn captured(&self) -> Result<(Option<File>, Ends, Option<String>)> {
        let (dir, warning) = (&self.dir, RefCell::new(None));
        let found = live(|write| {
            let lock = busy_lock(dir, write, PATIENT)?;
            if write {
                let open = Entries::writer(dir, lock, None)?;
                warning.replace(open.past.warning());
                return Ok((open.lock, open.ends.ok_or("no confirmed ends")?));
            }
            let ends = Ends::load(dir)?;
            // The last slot can be entirely lost, leaving two sound but older ones.
            if ends.unsettled(dir)? { return Err(Unfinished.into()); }
            Ok((Some(lock), ends))
        }, |(_, ends)| Ok(ends.torn || !has_rows(dir)));
        let (lock, ends) = found.map_err(|error| if error.is::<Unfinished>() {
            Trouble::Unsure("the last write was interrupted, and only somebody with write access can finish it".into())
        } else { error.into() })?;
        Ok((lock, ends, warning.take()))
    }

    /// Ask about the present.
    pub fn read<T>(&self, ask: impl FnOnce(&Draft<&View>, &View) -> std::result::Result<T, Fault<Trouble>>) -> Answer<(T, Option<String>)> {
        let open = || -> Result<(Open<Entries>, Option<String>)> {
            let (lock, ends, warning) = self.captured()?;
            Ok((Open::read(&self.dir, lock, ends.part(&self.dir, Part::Events)?, Rc::default())?, warning))
        };
        let (open, warning) = open().map_err(Fault::Storage)?;
        open.leave_rows();
        let told = ask(&Draft::new(&open.past), &open.past)?;
        Ok((told, warning.or(open.past.warning())))
    }

    /// Carry out a request at a supplied time, for tests and imports.
    pub fn apply(&self, request: &Request, now: u64) -> Answer<Applied> { self.apply_with_clock(request, || now) }

    /// See [Writer::apply]. This does the upkeep too.
    pub fn apply_with_clock(&self, request: &Request, now: impl Fn() -> u64) -> Answer<Applied> {
        let mut writer = self.writer();
        let applied = writer.one(request, now)?;
        Ok(Applied { warning: writer.upkeep().or(applied.warning), ..applied })
    }

    pub fn writer(&self) -> Writer { Writer { together: Together::of(self.dir.clone(), PATIENT) } }

    /// Make everything but the journal again, from the journal alone.
    pub fn rebuild(&self) -> Result<()> {
        let lock = busy_lock(&self.dir, true, PATIENT)?;
        // It may just have been put in place, see [Subject::writer].
        for path in [self.dir.parent().unwrap_or(&self.dir), &self.dir] { File::open(path)?.sync_all()?; }
        let ends = Ends::load(&self.dir)?.settled::<Entries>(&self.dir)?;
        let journal = ends.part(&self.dir, Part::Events)?;
        Ok(Open::<Entries>::renew(&self.dir, Some(lock), journal, Rc::default())?)
    }

    /// Read the whole history, check it and compare the rows with a replay.
    /// Writers can go on meanwhile.
    pub fn audit(&self) -> Result<Audited> {
        let (lock, ends, _) = self.captured()?;
        let (past, differs) = Open::<Entries>::audit(&self.dir, lock, ends.part(&self.dir, Part::Events)?, Rc::default())?;
        match differs { Some(key) => Err(Trouble::Rows(format!("{key:?} differs from a replay"))), None => audited(&past, ends.packs.len()) }
    }

    /// Compress all but the newest part of the journal. Others can go on
    /// meanwhile. `free` also removes the files whose content is compressed
    /// then, once that is checked.
    pub fn pack(&self, free: bool) -> Result<Packed> {
        upkeep::pack_only::<Entries>(&self.dir)?;
        let freed = if free { upkeep::remove::<Entries>(&self.dir, |_| Ok(vec![]))? } else { 0 };
        let ends = Ends::load(&self.dir)?;
        let mut bytes = 0;
        for file in self.dir.read_dir()? {
            let meta = file?.metadata()?;
            if meta.is_file() { bytes += meta.len(); }
        }
        Ok(Packed { head: ends.head.sha256, packs: ends.packs.len(), bytes, freed })
    }
}

fn audited(past: &View, packs: usize) -> Result<Audited> {
    let Head { next, sha256 } = &past.head;
    Ok(Audited { head: sha256.clone(), entries: *next, packs, rows: past.size()? })
}

impl From<serde_json::Error> for Trouble {
    fn from(e: serde_json::Error) -> Self { io::Error::from(e).into() }
}

#[cfg(test)]
mod tests;
