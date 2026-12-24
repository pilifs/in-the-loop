//! One checkout's history, asked for single records. Opening it takes the same
//! few small reads at any age: [super::rows] say where each record is, and the
//! journal says what it holds. Each row that is read has the right digest, so
//! a missing one is noticed and never taken for "not recorded".
//!
//! Opening checks the last group that the rows know and all that follow. What
//! came before was checked when its rows were made. A full read, a snapshot
//! and a backup check all of it again.
use super::{
    commit, payload::{self, ChangedPayload, Digest, Payloads}, rows::{self, Layers, Line, Listing, Pair, Trouble},
    Access, Captured, Ends, Known, Part, Result, Store, Tip,
};
use itl_engine::{journal::{segments::Group, tail::{self, Groups}, Head}, Event};
use itl_standard::{apply, Agent, Archive, Decision, Fact, Id, Invocation, Oid, Outcome, Present, Record, Source};
use serde::{de::DeserializeOwned, Deserialize, Serialize};
use serde_json::value::{to_raw_value, RawValue};
use std::{
    borrow::Cow, cell::{Cell, RefCell}, collections::{BTreeMap, HashMap, HashSet}, fs, io::{self, BufReader, Read}, os::unix::fs::MetadataExt,
    path::{Path, PathBuf}, rc::Rc,
    time::Duration,
};

/// Raise it when the rows are made in another way. Each version of itl keeps
/// those of its own number, and ignores all others.
const ROWS: u32 = 1;

pub(super) fn made(dir: &Path) -> PathBuf { dir.join(format!("rows-{ROWS}")) }

/// Every command reads the whole log, so move it to a table before it is long.
const LINES: usize = if cfg!(test) { 12 } else { 512 };
const BYTES: u64 = 128 * 1024;

/// What became of a record. Most questions need no more.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
enum Kind {
    /// Kept as evidence, but it changed nothing.
    #[serde(rename = "-")] Seen,
    #[serde(rename = "x")] Extension,
    #[serde(rename = "c")] Commit,
    #[serde(rename = "s")] Session,
    #[serde(rename = "i")] Start,
    #[serde(rename = "f")] Finish,
    #[serde(rename = "g")] Gap,
    #[serde(rename = "l")] Link,
    #[serde(rename = "w")] Withdrawal,
}

/// The byte where the first delivery's group begins.
#[derive(Clone, Copy, Debug, Serialize, Deserialize)]
struct Place(u64, Kind);

/// How an invocation ended, and whether something about it is missing.
#[derive(Clone, Copy, Debug, Default, Serialize, Deserialize)]
struct State(Option<Outcome>, bool);

/// The offset and the byte where a group ends. The last part says that some
/// of its extensions are repeated or lack their cause, so ask for each.
#[derive(Clone, Copy, Debug, Serialize, Deserialize)]
struct Boundary(u64, u64, bool);

/// Rows hold places and never a second copy of what the journal says.
mod keys {
    use super::{Id, Oid};
    pub fn record(id: Id) -> String { format!("r{id}") }
    pub fn state(invocation: Id) -> String { format!("i{invocation}") }
    pub fn commit(id: &Oid) -> String { format!("c{id}") }
    pub fn agent(id: Id) -> String { format!("a{id}") }
    pub fn withdrawn(assertion: Id) -> String { format!("w{assertion}") }
    pub fn launch(session: Id) -> String { format!("l{session}") }
    /// The second format's payloads: the byte where each begins, and how far they are known.
    pub fn payload(digest: [u8; 32]) -> String { format!("d{}", itl_engine::digest_hex(digest)) }
    pub const PAYLOADS: &str = "p";
    /// Half of the digest finds it. The rest is compared in the journal.
    pub fn head(sha256: &str) -> Option<String> { Some(format!("h{}", sha256.get(..32)?)) }
}

/// What the last table covers.
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Base { head: Head, from: u64, end: u64, tables: Vec<Listing> }

/// The hook launches of one group: only those arrive together with events of
/// their session. The last one is the current launch of its session.
pub fn hook_launches(group: &[Event<Record>]) -> Vec<(Id, Id)> {
    let (mut starts, mut sessions) = (Vec::new(), Vec::new());
    for row in group {
        match row.input.fact {
            Fact::Started { session, .. } => starts.push((session, row.input.id)),
            Fact::Extension { topic: payload::APPLICATION, cause, .. } if !starts.is_empty() => sessions.push(cause),
            _ => {}
        }
    }
    starts.retain(|(session, _)| sessions.contains(session));
    starts
}

type Changed = BTreeMap<String, Box<RawValue>>;

fn put(rows: &mut Changed, key: String, cell: &impl Serialize) {
    rows.insert(key, to_raw_value(cell).expect("a row always encodes"));
}

fn parse<T: DeserializeOwned>(cell: &RawValue) -> rows::Result<T> {
    serde_json::from_str(cell.get()).map_err(|e| Trouble::Rows(e.to_string()))
}

/// The rows, and the journal that they are about, up to one head.
pub(super) struct Past {
    pub dir: PathBuf,
    stream: String,
    layers: RefCell<Layers>,
    journal: Option<Rc<Captured>>,
    payloads: Rc<Payloads>,
    pub head: Head,
    /// The last group's place in the journal.
    from: u64,
    end: u64,
    /// Where the log begins. None if the files do not have these rows.
    base: Cell<Option<u64>>,
    /// Which file was the tip of the rows then.
    tip: Option<(u64, u64)>,
    lines: usize,
    logged: u64,
    late: Vec<Line>,
    read: RefCell<HashMap<u64, Rc<Group<Record>>>>,
}

impl Past {
    /// Before the first group.
    fn new(dir: &Path, stream: &str, journal: Option<Rc<Captured>>, payloads: Rc<Payloads>) -> rows::Result<Self> {
        let (header, head) = tail::beginning(Archive::identity(stream), &Archive)?;
        Ok(Self {
            dir: dir.to_owned(), stream: stream.to_owned(), layers: RefCell::new(Layers::open(&made(dir), &[])?),
            journal, payloads, head, from: 0, end: header.len() as u64,
            base: Cell::new(None), tip: None, lines: 0, logged: 0, late: vec![], read: RefCell::default(),
        })
    }

    /// The rows as the last command left them. Whatever is wrong with them, a
    /// full read tells whether they or the journal are damaged.
    fn load(dir: &Path, stream: &str, journal: Rc<Captured>, payloads: Rc<Payloads>) -> rows::Result<Self> {
        let folder = made(dir);
        if !super::private(&folder, true)? { return Err(Trouble::Rows("none yet".into())); }
        // A folder can be copied to another name, rows and all. Its journal still says whose it is.
        let (header, _) = tail::beginning(Archive::identity(stream), &Archive)?;
        let mut begins = vec![0; header.len()];
        journal.reader_at(0).read_exact(&mut begins)?;
        if begins != header { return Err(Trouble::Rows("they are about another checkout".into())); }
        let Base { head, from, end, tables } = rows::load(&folder.join("tip"))?;
        let log = match rows::read_file(folder.join(log(end))) {
            Err(e) if e.kind() == io::ErrorKind::NotFound => vec![],
            log => log?,
        };
        let mut past = Self {
            dir: dir.to_owned(), stream: stream.to_owned(), layers: RefCell::new(Layers::open(&folder, &tables)?),
            journal: Some(journal), payloads, head, from, end,
            base: Cell::new(Some(end)), tip: which(&folder), lines: 0, logged: 0, late: vec![], read: RefCell::default(),
        };
        for (line, length) in Line::follow(&log, end) {
            past.absorb(line);
            past.logged += length;
        }
        Ok(past)
    }

    /// Go on to the end of the journal, since another version of itl can have
    /// written to it.
    fn follow(mut self) -> rows::Result<Self> {
        let journal = self.journal.clone().expect("rows have a journal");
        // The digest alone could stand after bytes that are damaged.
        let last = self.group(self.from)?;
        if (&last.head, last.end) != (&self.head, self.end) { return Err(Trouble::Rows("they are about another history".into())); }
        let mut groups = Groups::after(self.head.clone(), self.end, Archive, BufReader::new(journal.reader_at(self.end)));
        let mut brought = self.brought(self.cell(keys::PAYLOADS)?)?;
        while self.head != journal.head {
            let group = groups.next().ok_or_else(|| Trouble::Rows("they go on after the journal's end".into()))??;
            // Payloads only arrive with groups. Which one brought them makes no difference.
            let mut rows = std::mem::take(&mut brought);
            self.enter(&mut rows, self.end, &group.events)?;
            self.end_group(&mut rows, &group.events, &group.head, group.end)?;
            let line = Line { from: self.end, end: group.end, head: group.head, rows: pairs(rows) };
            self.late.push(line.clone());
            self.absorb(line);
        }
        if self.end != journal.length { return Err(Trouble::Journal("it goes on after its head".into())); }
        // Some of them had files of their own until now, see [Lookup::adopt].
        if !brought.is_empty() { self.learn(brought); }
        Ok(self)
    }

    /// Take in rows that no group brought.
    fn learn(&mut self, rows: Changed) {
        let line = Line { from: self.end, end: self.end, head: self.head.clone(), rows: pairs(rows) };
        self.late.push(line.clone());
        self.absorb(line);
    }

    /// Where the payloads are that the rows do not know yet.
    fn brought(&self, known: Option<u64>) -> rows::Result<Changed> {
        let mut rows = Changed::new();
        let Some(file) = self.payloads.file.as_ref().filter(|file| known != Some(file.length)) else { return Ok(rows) };
        if known.is_some_and(|known| known > file.length) { return Err(Trouble::Rows("they go on after the payloads' end".into())); }
        for (digest, at) in self.payloads.places(&self.stream, known)? { put(&mut rows, keys::payload(digest), &at); }
        if !rows.is_empty() { put(&mut rows, keys::PAYLOADS.into(), &file.length); }
        Ok(rows)
    }

    /// Read and check the whole journal.
    fn replay(dir: &Path, stream: &str, journal: Rc<Captured>, payloads: Rc<Payloads>) -> rows::Result<Self> {
        let mut past = Self::new(dir, stream, Some(journal.clone()), payloads)?;
        let mut rows = past.brought(None)?;
        let mut groups = Groups::all(Archive::identity(stream), Archive, BufReader::new(journal.reader_at(0)))?;
        while past.head != journal.head {
            let group = groups.next().ok_or_else(|| Trouble::Journal("history does not reach the exact pinned head".into()))??;
            past.enter(&mut rows, past.end, &group.events)?;
            past.end_group(&mut rows, &group.events, &group.head, group.end)?;
            (past.from, past.end, past.head) = (past.end, group.end, group.head);
        }
        if past.end != journal.length { return Err(Trouble::Journal("journal continues past the expected head".into())); }
        past.layers.get_mut().add(pairs(rows));
        Ok(past)
    }

    fn absorb(&mut self, line: Line) {
        self.layers.get_mut().add(line.rows);
        self.lines += 1;
        if line.end > line.from { (self.from, self.end, self.head) = (line.from, line.end, line.head); }
    }

    fn cell<T: DeserializeOwned>(&self, key: &str) -> rows::Result<Option<T>> {
        let found = self.layers.borrow().get(key);
        let found = match (found, &self.journal) {
            // Only what is read gets checked, so damage can show this late. Read the journal instead.
            (Err(Trouble::Rows(_)), Some(journal)) if self.end >= journal.length => {
                self.mend(journal.clone())?;
                self.layers.borrow().get(key)
            }
            (found, _) => found,
        };
        found?.map(|cell| parse(&cell)).transpose()
    }

    /// Take all rows from the journal again.
    fn mend(&self, journal: Rc<Captured>) -> rows::Result<()> {
        let end = journal.length;
        let mut layers = Self::replay(&self.dir, &self.stream, journal, self.payloads.clone())?.layers.into_inner();
        // Those of groups that are not written yet.
        for line in self.late.iter().filter(|line| line.from >= end) { layers.add(line.rows.clone()); }
        *self.layers.borrow_mut() = layers;
        self.base.set(None);
        // A reader cannot save them. Without a tip the next writer does.
        let _ = fs::remove_file(made(&self.dir).join("tip"));
        Ok(())
    }

    fn group(&self, at: u64) -> rows::Result<Rc<Group<Record>>> {
        if let Some(group) = self.read.borrow().get(&at) { return Ok(group.clone()); }
        let journal = self.journal.as_ref().ok_or_else(|| Trouble::Rows("no journal".into()))?;
        let group = Rc::new(tail::group(&mut journal.reader_at(at), at)?);
        self.read.borrow_mut().insert(at, group.clone());
        Ok(group)
    }

    /// Judge the records of a group that begins at `at`, over the rows that
    /// earlier groups changed.
    fn enter(&self, rows: &mut Changed, at: u64, group: &[Event<Record>]) -> rows::Result<Vec<Decision>> {
        let mut draft = Draft { past: self, rows, at, group, new: false };
        group.iter().map(|Event { input: record, .. }| {
            let decision = apply(&mut draft, record)?;
            if std::mem::take(&mut draft.new) {
                let kind = match (decision, &record.fact) {
                    (Decision::Opaque, _) => Kind::Extension,
                    (Decision::Applied, fact) => match fact {
                        Fact::Observed { .. } => Kind::Commit,
                        Fact::Session { .. } => Kind::Session,
                        Fact::Started { .. } => Kind::Start,
                        Fact::Finished { .. } => Kind::Finish,
                        Fact::Gap { .. } => Kind::Gap,
                        Fact::Linked { .. } => Kind::Link,
                        Fact::Withdrawn { .. } => Kind::Withdrawal,
                        Fact::Extension { .. } => Kind::Extension,
                    },
                    _ => Kind::Seen,
                };
                put(draft.rows, keys::record(record.id), &Place(at, kind));
            }
            Ok(decision)
        }).collect()
    }

    /// The rows about the group itself.
    fn end_group(&self, rows: &mut Changed, group: &[Event<Record>], head: &Head, end: u64) -> rows::Result<()> {
        for (session, launch) in hook_launches(group) { put(rows, keys::launch(session), &launch); }
        let mut mixed = false;
        let mut ids = HashSet::new();
        for Event { input: record, .. } in group {
            if !matches!(record.fact, Fact::Extension { .. }) { continue; }
            let place: Option<Place> = match rows.get(&keys::record(record.id)) {
                Some(cell) => Some(parse(cell)?),
                None => None,
            };
            mixed |= !ids.insert(record.id) || !place.is_some_and(|Place(at, kind)| at == self.end && kind == Kind::Extension);
        }
        put(rows, keys::head(&head.sha256).expect("a full digest"), &Boundary(head.next, end, mixed));
        Ok(())
    }

    /// Whether the files still hold these rows. Others can have replaced them.
    fn current(&self) -> bool { self.base.get().is_some() && self.late.is_empty() && self.tip.is_some() && self.tip == which(&made(&self.dir)) }

    /// Whether the files lack so many of the rows that the next command had better find them there.
    fn behind(&self) -> bool { self.base.get().is_none() || self.late.len() > LINES / 8 }

    /// Leave the rows for the next command. Nothing depends on this, so a
    /// failure only makes that one slower.
    fn settle(&mut self) -> rows::Result<()> {
        if self.head.next == 0 { return Ok(()); }
        let folder = made(&self.dir);
        match self.base.get() {
            Some(base) if self.lines < LINES && self.logged < BYTES => {
                if self.late.is_empty() { return Ok(()); }
                self.logged = Line::write(&folder.join(log(base)), self.logged, &self.late)?;
            }
            _ => {
                super::folder(&folder)?;
                let compact = self.layers.get_mut().compact();
                let tables = match (compact, &self.journal) {
                    (Err(Trouble::Rows(_)), Some(journal)) => {
                        self.mend(journal.clone())?;
                        self.layers.get_mut().compact()?
                    }
                    (tables, _) => tables?,
                };
                let base = Base { head: self.head.clone(), from: self.from, end: self.end, tables };
                // One with this name is left from before the journal was put back to an earlier state.
                let _ = fs::remove_file(folder.join(log(base.end)));
                rows::save(&folder, &base)?;
                rows::sweep(&folder, Some((&log(base.end), &base.tables)))?;
                *self.layers.get_mut() = Layers::open(&folder, &base.tables)?;
                self.base.set(Some(base.end));
                (self.tip, self.lines, self.logged) = (which(&folder), 0, 0);
            }
        }
        self.late.clear();
        Ok(())
    }
}

fn log(base: u64) -> String { format!("{base:016x}.log") }

/// Each new tip of the rows is a new file.
fn which(rows: &Path) -> Option<(u64, u64)> { rows.join("tip").symlink_metadata().ok().map(|meta| (meta.dev(), meta.ino())) }

fn pairs(rows: Changed) -> Vec<Pair> { rows.into_iter().map(|(key, cell)| (key, Some(cell))).collect() }

/// The present as of the record that is judged next.
struct Draft<'a> {
    past: &'a Past,
    rows: &'a mut Changed,
    at: u64,
    group: &'a [Event<Record>],
    /// The record was not delivered before.
    new: bool,
}

impl Draft<'_> {
    fn cell<T: DeserializeOwned>(&self, key: &str) -> rows::Result<Option<T>> {
        match self.rows.get(key) {
            Some(cell) => parse(cell).map(Some),
            None => self.past.cell(key),
        }
    }

    /// The first record of a group for which `pick` has an answer.
    fn find<T>(&self, at: u64, mut pick: impl FnMut(&Record) -> Option<T>) -> rows::Result<T> {
        let found = if at == self.at {
            self.group.iter().find_map(|event| pick(&event.input))
        } else {
            self.past.group(at)?.events.iter().find_map(|event| pick(&event.input))
        };
        found.ok_or_else(|| Trouble::Rows(format!("the group at {at} is another one")))
    }

    fn kind(&self, id: Id) -> rows::Result<Option<Kind>> {
        Ok(self.cell::<Place>(&keys::record(id))?.map(|Place(_, kind)| kind))
    }
}

impl Present for Draft<'_> {
    type Error = Trouble;

    fn deliver(&mut self, row: &Record) -> rows::Result<Option<Record>> {
        let Some(Place(at, _)) = self.cell(&keys::record(row.id))? else {
            self.new = true;
            return Ok(None);
        };
        self.find(at, |record| (record.id == row.id).then(|| record.clone())).map(Some)
    }

    fn applied(&self, id: Id) -> rows::Result<bool> {
        Ok(self.kind(id)?.is_some_and(|kind| !matches!(kind, Kind::Seen | Kind::Extension)))
    }

    fn parents(&self, commit: &Oid) -> rows::Result<Option<Cow<'_, [Oid]>>> {
        let Some(at) = self.cell(&keys::commit(commit))? else { return Ok(None) };
        self.find(at, |record| parents_in(record, commit)).map(|parents| Some(Cow::Owned(parents)))
    }

    fn agent(&self, id: Id) -> rows::Result<Option<Agent>> {
        let Some(at) = self.cell(&keys::agent(id))? else { return Ok(None) };
        self.find(at, |record| match record.fact { Fact::Session { agent } if agent.id == id => Some(agent), _ => None }).map(Some)
    }

    fn session(&self, id: Id) -> rows::Result<bool> { Ok(self.kind(id)? == Some(Kind::Session)) }

    fn outcome(&self, invocation: Id) -> rows::Result<Option<Option<Outcome>>> {
        if self.kind(invocation)? != Some(Kind::Start) { return Ok(None); }
        Ok(Some(self.cell::<State>(&keys::state(invocation))?.unwrap_or_default().0))
    }

    fn claim(&self, assertion: Id) -> rows::Result<Option<(Source, bool)>> {
        let Some(Place(at, Kind::Link)) = self.cell(&keys::record(assertion))? else { return Ok(None) };
        let source = self.find(at, |record| (record.id == assertion).then_some(record.source))?;
        Ok(Some((source, self.cell::<bool>(&keys::withdrawn(assertion))?.unwrap_or(false))))
    }

    fn accept(&mut self, row: &Record) -> rows::Result<()> {
        match &row.fact {
            // The first record of a commit already says all that later ones can.
            Fact::Observed { commit, .. } => {
                let key = keys::commit(commit);
                if self.cell::<u64>(&key)?.is_none() { put(self.rows, key, &self.at); }
            }
            Fact::Session { agent } => {
                let key = keys::agent(agent.id);
                if self.cell::<u64>(&key)?.is_none() { put(self.rows, key, &self.at); }
            }
            Fact::Finished { invocation, .. } | Fact::Gap { invocation } => {
                let key = keys::state(*invocation);
                let mut state = self.cell::<State>(&key)?.unwrap_or_default();
                match row.fact {
                    Fact::Finished { outcome, .. } => state.0 = Some(outcome),
                    _ => state.1 = true,
                }
                put(self.rows, key, &state);
            }
            Fact::Withdrawn { assertion } => put(self.rows, keys::withdrawn(*assertion), &true),
            Fact::Started { .. } | Fact::Linked { .. } | Fact::Extension { .. } => {}
        }
        Ok(())
    }
}

fn parents_in(record: &Record, id: &Oid) -> Option<Vec<Oid>> {
    match &record.fact { Fact::Observed { commit, parents } if commit == id => Some(parents.clone()), _ => None }
}

/// The history as of one head. A writer keeps all others out until it is
/// dropped or has appended.
pub struct Lookup {
    /// The lock of a writer.
    lock: Option<fs::File>,
    pub(super) past: Past,
    /// How far the files are confirmed, in the second format.
    pub(super) ends: Option<Ends>,
    ready: Vec<Ready>,
}

/// A group that was judged. The history as this handle sees it has it already.
struct Ready { from: u64, before: Head, group: Rc<Group<Record>>, frame: Vec<u8>, payloads: Vec<u8> }

/// The last head that the rows know, if they can be read.
pub(super) fn known(dir: &Path) -> Option<Head> {
    let Base { head, end, .. } = rows::load(&made(dir).join("tip")).ok()?;
    let log = rows::read_file(made(dir).join(log(end))).unwrap_or_default();
    Some(Line::follow(&log, end).last().map_or(head, |(line, _)| line.head))
}

/// The groups of a history that this process may write to.
fn journal(dir: &Path, ends: Option<&Ends>, head: Head) -> Result<Captured> {
    match ends { Some(ends) => ends.part(dir, Part::Events), None => Captured::open(&dir.join("events"), head) }
}

/// Remove the rows. The next command makes them again.
pub(super) fn forget(dir: &Path) -> Result<()> {
    match fs::remove_dir_all(made(dir)) {
        Err(e) if e.kind() != io::ErrorKind::NotFound => Err(e.into()),
        _ => Ok(()),
    }
}

impl Lookup {
    /// Open the history to add to it. This also finishes a write that was
    /// interrupted.
    pub fn writer(root: &Path) -> Result<Self> { Self::add_to(super::location(root, true)?, super::BRIEF) }

    /// The same for what cannot be recorded later. It waits longer for others.
    pub fn patient_writer(root: &Path) -> Result<Self> { Self::add_to(super::location(root, true)?, super::PATIENT) }

    pub(super) fn add_to(dir: PathBuf, wait: Duration) -> Result<Self> { Self::adding(Store::open(dir, true, wait)?, None) }

    /// Go on from what this process knows if nobody else has written since.
    pub(super) fn adding(store: Store, kept: Option<Self>) -> Result<Self> {
        let Store { dir, stream, lock, access, payloads, .. } = store;
        let Access::Writer { head, ends } = access else { return Err("no writer".into()) };
        if let Some(kept) = kept.filter(|kept| head.as_ref() == Some(&kept.past.head) && kept.ends == ends && kept.past.current()) {
            return Ok(Self { lock, ends, ..kept });
        }
        let payloads = Rc::new(payloads);
        let past = match head {
            Some(head) => {
                let journal = Rc::new(journal(&dir, ends.as_ref(), head)?);
                Past::load(&dir, &stream, journal.clone(), payloads.clone()).and_then(Past::follow)
                    .or_else(|_| Past::replay(&dir, &stream, journal, payloads))?
            }
            None => Past::new(&dir, &stream, None, payloads)?,
        };
        let mut open = Self { lock, past, ends, ready: vec![] };
        // Also if this command then adds nothing, the next one should not have to do the same work.
        if open.past.behind() { open.settle(); }
        Ok(open)
    }

    pub(super) fn without_lock(mut self) -> Self {
        self.lock = None;
        self.past.read.get_mut().clear();
        self.past.payloads.clear();
        self
    }

    /// Open the history of a checkout to read it. None if nothing is recorded.
    pub fn reader(root: &Path) -> Result<Option<Self>> {
        let dir = super::location(root, false)?;
        let Some(lookup) = Self::read(Store::live(dir.clone())?)? else { return Ok(None) };
        // The rows that this read had to make spare the next one the work. But never wait for that, and never
        // mind if this command may not write there.
        if lookup.past.behind() { let _ = Self::add_to(dir, Duration::ZERO); }
        Ok(Some(lookup))
    }

    /// Whether the rows say what follows from the history. Wrong ones are removed.
    pub(super) fn rows_agree(dir: &Path) -> Result<bool> {
        let Store { stream, lock, access: Access::Reader(journal), payloads, .. } = Store::live(dir.to_owned())? else { return Ok(true) };
        let (journal, payloads) = (Rc::new(journal), Rc::new(payloads));
        let found = Past::load(dir, &stream, journal.clone(), payloads.clone());
        drop(lock);
        // Where there are none yet, none can be wrong.
        if !made(dir).join("tip").exists() { return Ok(true); }
        let all = |past: Past| -> Result<Vec<(String, String)>> {
            let layers = past.layers.into_inner();
            let rows = layers.all()?.map(|row| row.map(|(key, cell)| (key, cell.map_or(String::new(), |cell| cell.get().to_owned())))).collect::<rows::Result<_>>()?;
            Ok(rows)
        };
        let agree = match found.and_then(Past::follow).map_err(Into::into).and_then(all) {
            Ok(rows) => rows == all(Past::replay(dir, &stream, journal, payloads)?)?,
            Err(_) => false,
        };
        if !agree { let _ = fs::remove_file(made(dir).join("tip")); }
        Ok(agree)
    }

    /// Open a private copy, without its rows. This checks all of it.
    pub fn offline(dir: PathBuf) -> Result<Self> {
        let Store { dir, stream, access, payloads, .. } = Store::lock_copy(dir)?;
        let Access::Reader(journal) = access else { return Err("missing journal".into()) };
        Ok(Self { past: Past::replay(&dir, &stream, Rc::new(journal), Rc::new(payloads))?, lock: None, ends: None, ready: vec![] })
    }

    /// Read a history that was opened under its lock.
    fn read(store: Store) -> Result<Option<Self>> {
        let Store { dir, stream, lock, access: Access::Reader(journal), payloads, .. } = store else { return Ok(None) };
        let (journal, payloads) = (Rc::new(journal), Rc::new(payloads));
        // The next writer may replace the tables, so open them under the lock. All else can be read later.
        let past = Past::load(&dir, &stream, journal.clone(), payloads.clone());
        drop(lock);
        let past = past.and_then(Past::follow).or_else(|_| Past::replay(&dir, &stream, journal, payloads))?;
        Ok(Some(Self { lock: None, past, ends: None, ready: vec![] }))
    }

    /// Judge records and add them as a group to what the next [Self::confirm] writes. If they do not fit, nothing
    /// changes. This handle answers as if they were recorded.
    pub fn prepare(&mut self, records: Vec<Record>) -> Result<Head> {
        if self.lock.is_none() { return Err("read-only store".into()); }
        let past = &self.past;
        let pending = super::group_of(records)?;
        let mut rows = Changed::new();
        if !past.enter(&mut rows, past.end, &pending)?.into_iter().all(super::sound) {
            return Err("conflicting or unsupported observation".into());
        }
        let (before, from) = (past.head.clone(), past.end);
        let (frame, head) = tail::frame(Archive::identity(&past.stream), Archive, &before, &pending)?;
        let end = from + frame.len() as u64;
        past.end_group(&mut rows, &pending, &head, end)?;
        let confirmed = self.ends.as_ref().map_or(0, |ends| ends.payloads);
        let place = confirmed + self.ready.iter().map(|ready| ready.payloads.len() as u64).sum::<u64>();
        let (payloads, places) = past.payloads.take(&pending, place, |digest| match past.cell(&keys::payload(digest))? {
            // One that waits to be written too.
            Some(at) if at >= confirmed => Ok(true),
            place => past.payloads.sound(place, digest),
        })?;
        for (digest, at) in places { put(&mut rows, keys::payload(digest), &at); }
        if !payloads.is_empty() { put(&mut rows, keys::PAYLOADS.into(), &(place + payloads.len() as u64)); }

        let line = Line { from, end, head: head.clone(), rows: pairs(rows) };
        let group = Rc::new(Group { parent: before.sha256.clone(), first: before.next, events: pending, head: head.clone(), end });
        self.past.read.get_mut().insert(from, group.clone());
        self.past.late.push(line.clone());
        self.past.absorb(line);
        self.ready.push(Ready { from, before, group, frame, payloads });
        Ok(head)
    }

    /// Move payloads that still have files of their own to the file for all of them. The files stay.
    pub(super) fn adopt(&mut self, digests: &[Digest]) -> Result<()> {
        let (past, Some(ends)) = (&self.past, &self.ends) else { return Err("this history has no file for all payloads".into()) };
        let (mut bytes, mut rows) = (Vec::new(), Changed::new());
        for digest in digests {
            let key = keys::payload(*digest);
            if past.cell::<u64>(&key)?.is_some() { continue; }
            put(&mut rows, key, &(ends.payloads + bytes.len() as u64));
            bytes.extend(tail::sealed(&payload::load(&past.dir, *digest)?)?);
        }
        if rows.is_empty() { return Ok(()); }
        let ends = ends.commit(&past.dir, &[], &bytes, &past.head)?;
        put(&mut rows, keys::PAYLOADS.into(), &ends.payloads);
        self.past.payloads = Rc::new(Payloads::second(&self.past.dir, &ends)?);
        self.ends = Some(ends);
        self.past.learn(rows);
        self.settle();
        Ok(())
    }

    /// Write all groups that are prepared. Drop the handle if this fails, since the next writer has to look what is there.
    pub fn confirm(&mut self) -> Result<()> {
        let ready = std::mem::take(&mut self.ready);
        let (Some(last), Some(lock)) = (ready.last(), &self.lock) else { return Ok(()) };
        let (dir, head) = (&self.past.dir, &last.group.head);
        match &mut self.ends {
            None => for Ready { from, before, group, frame, .. } in &ready {
                // The first group brings the file with it.
                if before.next == 0 { super::begin(dir, &self.past.stream)?; }
                commit(dir, lock, &Tip { head: before.clone(), pending: group.events.clone() }, *from, frame, &group.head)?;
            },
            Some(ends) => {
                let join = |part: fn(&Ready) -> &[u8]| ready.iter().map(part).collect::<Vec<_>>().concat();
                *ends = ends.commit(dir, &join(|ready| &ready.frame), &join(|ready| &ready.payloads), head)?;
                self.past.payloads = Rc::new(Payloads::second(dir, ends)?);
            }
        }
        self.past.journal = Some(Rc::new(journal(dir, self.ends.as_ref(), head.clone())?));
        self.settle();
        Ok(())
    }

    /// Leave the rows for the next command. Nothing depends on this, so a failure only makes that one slower.
    fn settle(&mut self) { let _ = self.past.settle(); }

    pub fn count(&self) -> u64 { self.past.head.next }

    /// None before the first group.
    pub fn head(&self) -> Option<&Head> { (self.past.head.next > 0).then_some(&self.past.head) }

    fn place(&self, id: Id) -> rows::Result<Option<Place>> { self.past.cell(&keys::record(id)) }

    fn state(&self, id: Id) -> rows::Result<State> { Ok(self.past.cell(&keys::state(id))?.unwrap_or_default()) }

    /// Find the first record of a group for which `pick` has an answer.
    fn find<T>(&self, at: u64, pick: impl FnMut(&Record) -> Option<T>) -> rows::Result<T> {
        Draft { past: &self.past, rows: &mut Changed::new(), at: u64::MAX, group: &[], new: false }.find(at, pick)
    }

    /// The launch that a session's hooks reported last.
    pub fn launch(&self, session: Id) -> Result<Option<Id>> { Ok(self.past.cell(&keys::launch(session))?) }

    /// The offset of a record, and the head of the group that brought it.
    pub fn position(&self, id: Id) -> Result<Option<(u64, Head)>> {
        let Some(Place(at, _)) = self.place(id)? else { return Ok(None) };
        let group = self.past.group(at)?;
        let n = group.events.iter().position(|event| event.input.id == id)
            .ok_or_else(|| Trouble::Rows(format!("the group at {at} is another one")))?;
        Ok(Some((group.first + n as u64, group.head.clone())))
    }

    fn boundary(&self, sha256: &str) -> Result<Option<(Head, Boundary)>> {
        let Some(key) = keys::head(sha256) else { return Ok(None) };
        let Some(found) = self.past.cell::<Boundary>(&key)? else { return Ok(None) };
        let journal = self.past.journal.as_ref().ok_or("no journal")?;
        let mut digest = String::new();
        journal.reader_at(found.1.saturating_sub(64)).take(64).read_to_string(&mut digest)?;
        Ok((digest == sha256).then_some((Head { next: found.0, sha256: digest }, found)))
    }

    /// The full head of a recorded group, by its digest.
    pub fn revision(&self, sha256: &str) -> Result<Option<Head>> { Ok(self.boundary(sha256)?.map(|(head, _)| head)) }

    /// The groups after a head, or all of them. Each gets the checks of a full read.
    pub fn groups(&self, after: Option<&Head>) -> Result<impl Iterator<Item = Result<Added>> + '_> {
        let (id, journal) = (Archive::identity(&self.past.stream), self.past.journal.as_ref().ok_or("no recorded history")?);
        let groups = match after {
            None => Groups::all(id, Archive, BufReader::new(journal.reader_at(0)))?,
            Some(head) => {
                let (_, Boundary(_, end, _)) = self.boundary(&head.sha256)?.ok_or("unknown journal revision")?;
                Groups::after(head.clone(), end, Archive, BufReader::new(journal.reader_at(end)))
            }
        };
        let mut left = self.past.head.next - after.map_or(0, |head| head.next);
        Ok(groups.take_while(move |group| {
            let more = left > 0;
            if let Ok(group) = group { left = left.saturating_sub(group.events.len() as u64); }
            more
        }).map(|group| self.added(group?)))
    }

    /// The attachments that one group brought.
    fn added(&self, group: Group<Record>) -> Result<Added> {
        let (_, Boundary(_, end, mixed)) = self.boundary(&group.head.sha256)?.ok_or_else(|| Trouble::Rows("a group is missing".into()))?;
        if end != group.end { return Err(Trouble::Rows("a group ends elsewhere".into()).into()); }
        let mut attachments = Vec::new();
        let mut ids = HashSet::new();
        for (offset, Event { input: record, .. }) in (group.first..).zip(&group.events) {
            let Fact::Extension { topic, cause, sha256 } = record.fact else { continue };
            // Only the first delivery counts, and only if its cause was there.
            if mixed {
                let first = ids.insert(record.id) && self.position(record.id)?.is_some_and(|(at, _)| at == offset);
                if !first || !self.place(record.id)?.is_some_and(|Place(_, kind)| kind == Kind::Extension) { continue; }
            }
            attachments.push(Attachment { offset, topic, id: record.id, cause, sha256 });
        }
        Ok(Added { head: group.head, attachments })
    }

    /// One attachment by its ID, if it counts.
    pub fn attachment(&self, id: Id) -> Result<Option<Attachment>> {
        if !self.place(id)?.is_some_and(|Place(_, kind)| kind == Kind::Extension) { return Ok(None); }
        let (Some((offset, _)), Some(record)) = (self.position(id)?, self.record(id)?) else { return Ok(None) };
        let Fact::Extension { topic, cause, sha256 } = record.fact else { return Ok(None) };
        Ok(Some(Attachment { offset, topic, id, cause, sha256 }))
    }
}

/// A record that names a private payload.
#[derive(Clone, Debug, PartialEq)]
pub struct Attachment { pub offset: u64, pub topic: u32, pub id: Id, pub cause: Id, pub sha256: [u8; 32] }

/// One group after a head that the caller knows.
#[derive(Clone, Debug, PartialEq)]
pub struct Added { pub head: Head, pub attachments: Vec<Attachment> }

impl Known for Lookup {
    fn path(&self) -> &Path { &self.past.dir }

    fn writable(&self) -> bool { self.lock.is_some() }

    fn knows(&self, id: Id) -> Result<bool> { Ok(self.place(id)?.is_some()) }

    fn record(&self, id: Id) -> Result<Option<Record>> {
        let Some(Place(at, _)) = self.place(id)? else { return Ok(None) };
        Ok(Some(self.find(at, |record| (record.id == id).then(|| record.clone()))?))
    }

    fn session(&self, id: Id) -> Result<Option<Agent>> {
        let Some(Place(at, Kind::Session)) = self.place(id)? else { return Ok(None) };
        Ok(Some(self.find(at, |record| match record.fact { Fact::Session { agent } if record.id == id => Some(agent), _ => None })?))
    }

    fn parents(&self, commit: &Oid) -> Result<Option<Vec<Oid>>> {
        let Some(at) = self.past.cell(&keys::commit(commit))? else { return Ok(None) };
        Ok(Some(self.find(at, |record| parents_in(record, commit))?))
    }

    fn invocation(&self, id: Id) -> Result<Option<Invocation>> {
        let Some(Place(at, Kind::Start)) = self.place(id)? else { return Ok(None) };
        let State(outcome, gap) = self.state(id)?;
        Ok(Some(self.find(at, |record| match &record.fact {
            Fact::Started { session, at_ms, base, instructions } if record.id == id => Some(Invocation {
                id, session: *session, at_ms: *at_ms, base: base.clone(), instructions: *instructions, outcome, gap,
            }),
            _ => None,
        })?))
    }

    fn payload(&self, digest: [u8; 32]) -> Result<Vec<u8>> {
        let payloads = &self.past.payloads;
        if let Some(bytes) = payloads.staged(digest) { return Ok(bytes); }
        // The first format has a file for each. Rows about others can be left from a change of the format.
        let place = || if payloads.file.is_some() { self.past.cell(&keys::payload(digest)) } else { Ok(None) };
        match (payloads.load_from(place()?, digest), &self.past.journal) {
            (Err(error), Some(journal)) if payloads.file.is_some() && error.is::<ChangedPayload>() => {
                self.past.mend(journal.clone())?;
                payloads.load_from(place()?, digest)
            }
            (found, _) => found,
        }
    }

    fn stage_attachment(&self, topic: u32, bytes: &[u8]) -> Result<impl Fn(Id, Id) -> Record + use<>> {
        if !self.writable() { return Err("read-only store".into()); }
        self.past.payloads.stage(topic, bytes)
    }

    fn append_with_head(mut self, records: Vec<Record>) -> Result<Head> {
        let head = self.prepare(records)?;
        self.confirm()?;
        Ok(head)
    }
}

#[cfg(test)]
pub(crate) mod tests;
