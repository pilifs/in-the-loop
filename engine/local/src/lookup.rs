//! One checkout's history, asked for single records. Opening it takes the same
//! few small reads at any age: [super::rows] say where each record is, and the
//! journal says what it holds. Each row that is read has the right digest, so
//! a missing one is noticed and never taken for "not recorded".
//!
//! Opening checks the last group that the rows know and all that follow. What
//! came before was checked when its rows were made. A full read, a snapshot
//! and a backup check all of it again.
use super::{commit, payload, rows::{self, Layers, Line, Listing, Pair, Trouble}, Access, Captured, Known, Result, Store, Tip};
use itl_engine::{journal::{segments::Group, tail::{self, Groups}, Head}, Event};
use itl_standard::{apply, Agent, Archive, Decision, Fact, Id, Invocation, Oid, Outcome, Present, Record, Source};
use serde::{de::DeserializeOwned, Deserialize, Serialize};
use serde_json::value::{to_raw_value, RawValue};
use std::{
    borrow::Cow, cell::{Cell, RefCell}, collections::{BTreeMap, HashMap, HashSet}, fs, io::{self, BufReader, Read}, path::{Path, PathBuf}, rc::Rc,
    time::Duration,
};

/// Raise it when the rows are made in another way. Each version of itl keeps
/// those of its own number, and ignores all others.
const ROWS: u32 = 1;

fn made(dir: &Path) -> PathBuf { dir.join(format!("rows-{ROWS}")) }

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
struct Past {
    dir: PathBuf,
    stream: String,
    layers: RefCell<Layers>,
    journal: Option<Rc<Captured>>,
    head: Head,
    /// The last group's place in the journal.
    from: u64,
    end: u64,
    /// Where the log begins. None if the files do not have these rows.
    base: Cell<Option<u64>>,
    lines: usize,
    logged: u64,
    late: Vec<Line>,
    read: RefCell<HashMap<u64, Rc<Group<Record>>>>,
}

impl Past {
    /// Before the first group.
    fn new(dir: &Path, stream: &str, journal: Option<Rc<Captured>>) -> rows::Result<Self> {
        let (header, head) = tail::beginning(Archive::identity(stream), &Archive)?;
        Ok(Self {
            dir: dir.to_owned(), stream: stream.to_owned(), layers: RefCell::new(Layers::open(&made(dir), &[])?),
            journal, head, from: 0, end: header.len() as u64,
            base: Cell::new(None), lines: 0, logged: 0, late: vec![], read: RefCell::default(),
        })
    }

    /// The rows as the last command left them. Whatever is wrong with them, a
    /// full read tells whether they or the journal are damaged.
    fn load(dir: &Path, stream: &str, journal: Rc<Captured>) -> rows::Result<Self> {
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
            journal: Some(journal), head, from, end,
            base: Cell::new(Some(end)), lines: 0, logged: 0, late: vec![], read: RefCell::default(),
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
        while self.head != journal.head {
            let group = groups.next().ok_or_else(|| Trouble::Rows("they go on after the journal's end".into()))??;
            let mut rows = Changed::new();
            self.enter(&mut rows, self.end, &group.events)?;
            self.end_group(&mut rows, &group.events, &group.head, group.end)?;
            let line = Line { from: self.end, end: group.end, head: group.head, rows: pairs(rows) };
            self.late.push(line.clone());
            self.absorb(line);
        }
        if self.end != journal.length { return Err(Trouble::Journal("it goes on after its head".into())); }
        Ok(self)
    }

    /// Read and check the whole journal.
    fn replay(dir: &Path, stream: &str, journal: Rc<Captured>) -> rows::Result<Self> {
        let mut past = Self::new(dir, stream, Some(journal.clone()))?;
        let mut rows = Changed::new();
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
        (self.from, self.end, self.head) = (line.from, line.end, line.head);
    }

    fn cell<T: DeserializeOwned>(&self, key: &str) -> rows::Result<Option<T>> {
        let found = self.layers.borrow().get(key);
        let found = match (found, &self.journal) {
            // Only what is read gets checked, so damage can show this late. Read the journal instead.
            (Err(Trouble::Rows(_)), Some(journal)) if self.head == journal.head => {
                self.mend(journal.clone())?;
                self.layers.borrow().get(key)
            }
            (found, _) => found,
        };
        found?.map(|cell| parse(&cell)).transpose()
    }

    /// Take all rows from the journal again.
    fn mend(&self, journal: Rc<Captured>) -> rows::Result<()> {
        *self.layers.borrow_mut() = Self::replay(&self.dir, &self.stream, journal)?.layers.into_inner();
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
                (self.lines, self.logged) = (0, 0);
            }
        }
        self.late.clear();
        Ok(())
    }
}

fn log(base: u64) -> String { format!("{base:016x}.log") }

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
    past: Past,
}

impl Lookup {
    /// Open the history to add to it. This also finishes a write that was
    /// interrupted.
    pub fn writer(root: &Path) -> Result<Self> { Self::add_to(super::location(root, true)?, super::BRIEF) }

    /// The same for what cannot be recorded later. It waits longer for others.
    pub fn patient_writer(root: &Path) -> Result<Self> { Self::add_to(super::location(root, true)?, super::PATIENT) }

    fn add_to(dir: PathBuf, wait: Duration) -> Result<Self> {
        let Store { dir, stream, access, .. } = Store::lock_within(dir, true, wait)?;
        let Access::Writer { lock, head } = access else { return Err("no writer".into()) };
        let past = match head {
            Some(head) => {
                let journal = Rc::new(Captured::open(&dir.join("events"), head)?);
                Past::load(&dir, &stream, journal.clone()).and_then(Past::follow).or_else(|_| Past::replay(&dir, &stream, journal))?
            }
            None => Past::new(&dir, &stream, None)?,
        };
        Ok(Self { lock: Some(lock), past })
    }

    /// Open the history of a checkout to read it. None if nothing is recorded.
    pub fn reader(root: &Path) -> Result<Option<Self>> {
        let dir = super::location(root, false)?;
        let lookup = match Self::read(dir.clone()) {
            Err(error) if error.is::<super::Unfinished>() => {
                if Self::add_to(dir.clone(), super::BRIEF).is_err() { return Err(error); }
                Self::read(dir.clone())?
            }
            lookup => lookup?,
        };
        let Some(lookup) = lookup else { return Ok(None) };
        // The rows that this read had to make spare the next one the work. But never wait for that, and never
        // mind if this command may not write there.
        if lookup.past.base.get().is_none() || lookup.past.late.len() > LINES / 8 {
            let _ = Self::add_to(dir, Duration::ZERO).map(|mut writer| writer.settle());
        }
        Ok(Some(lookup))
    }

    /// Open a private copy, without its rows. This checks all of it.
    pub fn offline(dir: PathBuf) -> Result<Self> {
        let Store { dir, stream, access, .. } = Store::lock_copy(dir)?;
        let Access::Reader(journal) = access else { return Err("missing journal".into()) };
        Ok(Self { past: Past::replay(&dir, &stream, Rc::new(journal))?, lock: None })
    }

    fn read(dir: PathBuf) -> Result<Option<Self>> {
        let stream = dir.file_name().and_then(|p| p.to_str()).ok_or("missing stream ID")?.to_owned();
        if !super::private(&dir, true)? { return Ok(None); }
        let lock = super::busy_lock(&dir, false, super::BRIEF)?;
        let Some(tip) = Tip::load(&dir, &stream)? else { return Ok(None) };
        if !tip.pending.is_empty() { return Err(super::Unfinished.into()); }
        let journal = Rc::new(Captured::open(&dir.join("events"), tip.head)?);
        // The next writer may replace the tables, so open them under the lock. All else can be read later.
        let past = Past::load(&dir, &stream, journal.clone());
        drop(lock);
        let past = past.and_then(Past::follow).or_else(|_| Past::replay(&dir, &stream, journal))?;
        Ok(Some(Self { lock: None, past }))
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

    fn append_with_head(mut self, records: Vec<Record>) -> Result<Head> {
        let lock = self.lock.as_ref().ok_or("read-only store")?;
        let pending = super::group_of(records)?;
        let mut rows = Changed::new();
        if !self.past.enter(&mut rows, self.past.end, &pending)?.into_iter().all(super::sound) {
            return Err("conflicting or unsupported observation".into());
        }
        // The first group brings the file with it.
        if self.past.head.next == 0 { super::begin(&self.past.dir, &self.past.stream)?; }
        let (before, from) = (self.past.head.clone(), self.past.end);
        let (frame, head) = tail::frame(Archive::identity(&self.past.stream), Archive, &before, &pending)?;
        let end = from + frame.len() as u64;
        self.past.end_group(&mut rows, &pending, &head, end)?;
        let intent = Tip { head: before, pending };
        commit(&self.past.dir, lock, &intent, from, &frame, &head)?;
        let line = Line { from, end, head: head.clone(), rows: pairs(rows) };
        self.past.late.push(line.clone());
        self.past.absorb(line);
        self.past.journal = Some(Rc::new(Captured::open(&self.past.dir.join("events"), head.clone())?));
        self.settle();
        Ok(head)
    }
}

#[cfg(test)]
mod tests;
