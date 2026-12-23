//! The present, derived from the entries. Every row can be rebuilt, so rows
//! hold positions in the journal and never a second copy of what it says.
use crate::model::{is_zero, Change, Entry, Kind};
use serde::{Deserialize, Serialize};
use std::{cell::RefCell, collections::{BTreeMap, HashMap}, convert::Infallible, ops::Bound, rc::Rc};

/// Where an entry is recorded, then a change in it.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Place(pub u64, pub usize);

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum State { Pending, Leased, Retry, Blocked, Waiting, Done }

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct Meta {
    pub events: u64,
    pub at: u64,
    /// Goes up at each pause and each return to work.
    pub generation: u64,
    pub paused: bool,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Known { pub seq: u64, pub place: Place }

/// Where one version of a kind was declared last.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Declared { pub place: Place }

// Most rows are about finished work, so leave out what no longer applies.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Delivery {
    pub seq: u64,
    pub state: State,
    pub tries: u64,
    pub created: u64,
    #[serde(default, skip_serializing_if = "is_zero")]
    pub due: u64,
    /// The latest claim, kept after it ends to recognize its retries.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub claim: Option<String>,
    #[serde(default, skip_serializing_if = "is_zero")]
    pub until: u64,
    /// The generation it was claimed in.
    #[serde(default, skip_serializing_if = "is_zero")]
    pub under: u64,
    /// The number of the event that says what came of it, or zero.
    #[serde(default, skip_serializing_if = "is_zero")]
    pub note: u64,
}

/// A consumer's work: how much is open, and its first open and last event.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct Tally { pub open: u64, pub first: u64, pub last: u64 }

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Command {
    pub generation: u64,
    pub state: String,
    /// The number of the event that answers it, or zero.
    #[serde(default, skip_serializing_if = "is_zero")]
    pub answer: u64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Selection { pub generation: u64, pub command: String }

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Latest { pub seq: u64, pub generation: u64, pub event: String }

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Named { pub generation: u64, pub place: Place }

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Asked { pub entry: u64, pub digest: String }

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum Row {
    Meta(Meta),
    Known(Known),
    Declared(Declared),
    Id(String),
    Mark,
    Delivery(Delivery),
    Tally(Tally),
    Command(Command),
    Selection(Selection),
    Latest(Latest),
    Named(Named),
    Asked(Asked),
}

macro_rules! rows { ($($name:ident)*) => { $(
    impl From<$name> for Row { fn from(row: $name) -> Self { Row::$name(row) } }
    impl TryFrom<Row> for $name {
        type Error = ();
        fn try_from(row: Row) -> Result<Self, ()> { if let Row::$name(row) = row { Ok(row) } else { Err(()) } }
    }
)* } }
rows!(Meta Known Declared Delivery Tally Command Selection Latest Named Asked);

/// Keys sort by their parts. A tab sorts before anything a name may hold.
pub mod keys {
    use crate::{Input, There};
    pub const META: &str = "m";
    /// Numbers of one width sort as numbers.
    pub fn number(n: u64) -> String { format!("{n:016x}") }
    pub fn known(id: &str) -> String { format!("e\t{id}") }
    pub fn versions(kind: &str) -> String { format!("t\t{kind}\t") }
    pub fn declared(kind: &str, version: u32) -> String { format!("t\t{kind}\t{version:08x}") }
    pub fn seq(n: u64) -> String { format!("s\t{n:016x}") }
    pub fn index(name: &str, value: &str) -> String { format!("k\t{name}\t{value}\t") }
    /// The events based on this one. No declared key has a space, so an event
    /// of another journal is never taken for one of this.
    pub fn input(input: &Input) -> String {
        match input {
            Input::Here(id) => index("input", id),
            Input::There(There { journal, id }) => index(&format!("input {journal}"), id),
        }
    }
    pub fn deliveries(id: &str) -> String { format!("d\t{id}\t") }
    pub fn delivery(id: &str, consumer: &str) -> String { format!("d\t{id}\t{consumer}") }
    /// All of a consumer's work, and the part that is not done.
    pub fn every(consumer: &str) -> String { format!("w\t{consumer}\t") }
    pub fn open(consumer: &str) -> String { format!("o\t{consumer}\t") }
    pub fn tally(consumer: &str) -> String { format!("n\t{consumer}") }
    pub fn command(id: &str) -> String { format!("c\t{id}") }
    pub fn selection(item: &str) -> String { format!("i\t{item}") }
    pub fn latest(item: &str) -> String { format!("l\t{item}") }
    pub fn named(name: &str) -> String { format!("p\t{name}") }
    pub fn asked(request: &str) -> String { format!("r\t{request}") }
    /// The number at the end of an index key.
    pub fn trailing(key: &str) -> Option<u64> { u64::from_str_radix(key.rsplit('\t').next()?, 16).ok() }
    /// Just past every key that starts with `prefix`, which ends with a tab.
    pub fn end(prefix: &str) -> String { format!("{}\n", prefix.trim_end_matches('\t')) }
}

/// Sorted rows and the entries behind them, wherever they are kept.
pub trait Rows {
    type Error;
    fn row(&self, key: &str) -> Result<Option<Row>, Self::Error>;
    /// The nearest row after `from` that starts with `prefix`.
    fn after(&self, prefix: &str, from: &str) -> Result<Option<(String, Row)>, Self::Error>;
    /// The nearest row before `upto` that starts with `prefix`.
    fn before(&self, prefix: &str, upto: &str) -> Result<Option<(String, Row)>, Self::Error>;
    /// The entry recorded at a [Place].
    fn entry(&self, at: u64) -> Result<Rc<Entry>, Self::Error>;
}

impl<S: Rows> Rows for &S {
    type Error = S::Error;
    fn row(&self, key: &str) -> Result<Option<Row>, S::Error> { (**self).row(key) }
    fn after(&self, prefix: &str, from: &str) -> Result<Option<(String, Row)>, S::Error> { (**self).after(prefix, from) }
    fn before(&self, prefix: &str, upto: &str) -> Result<Option<(String, Row)>, S::Error> { (**self).before(prefix, upto) }
    fn entry(&self, at: u64) -> Result<Rc<Entry>, S::Error> { (**self).entry(at) }
}

/// Nothing recorded yet. A [Draft] over it keeps a whole history in memory.
#[derive(Clone, Copy, Debug, Default)]
pub struct Memory;

impl Rows for Memory {
    type Error = Infallible;
    fn row(&self, _: &str) -> Result<Option<Row>, Infallible> { Ok(None) }
    fn after(&self, _: &str, _: &str) -> Result<Option<(String, Row)>, Infallible> { Ok(None) }
    fn before(&self, _: &str, _: &str) -> Result<Option<(String, Row)>, Infallible> { Ok(None) }
    fn entry(&self, at: u64) -> Result<Rc<Entry>, Infallible> { panic!("nothing was recorded at {at}") }
}

/// Rows changed since a fixed base, and the entries that changed them.
pub struct Draft<S> {
    base: S,
    pub(crate) rows: BTreeMap<String, Option<Row>>,
    entries: BTreeMap<u64, Rc<Entry>>,
    /// Declarations by name and version, since every event needs one.
    pub(crate) kinds: RefCell<HashMap<String, BTreeMap<u32, Rc<Kind>>>>,
    /// Changes of the entry being decided, which is recorded nowhere yet.
    pub(crate) current: Vec<Option<Change>>,
}

/// Stands for the entry being decided. No journal grows this long.
pub(crate) const HERE: u64 = u64::MAX;

impl<S: Rows> Draft<S> {
    pub fn new(base: S) -> Self {
        Self { base, rows: BTreeMap::new(), entries: BTreeMap::new(), kinds: RefCell::default(), current: Vec::new() }
    }

    /// The changed rows in key order. None marks a row that is gone.
    pub fn changed(&self) -> &BTreeMap<String, Option<Row>> { &self.rows }

    pub(crate) fn put(&mut self, key: String, row: impl Into<Row>) { self.rows.insert(key, Some(row.into())); }

    pub(crate) fn remove(&mut self, key: String) { self.rows.insert(key, None); }

    /// Keep an entry that the base cannot read, so that answers can quote it.
    pub fn keep(&mut self, at: u64, entry: Rc<Entry>) { self.entries.insert(at, entry); }
}

impl<S: Rows> Rows for Draft<S> {
    type Error = S::Error;

    fn row(&self, key: &str) -> Result<Option<Row>, S::Error> {
        match self.rows.get(key) {
            Some(row) => Ok(row.clone()),
            None => self.base.row(key),
        }
    }

    fn after(&self, prefix: &str, from: &str) -> Result<Option<(String, Row)>, S::Error> {
        let mut from = from.to_owned();
        loop {
            let above = self.rows.range::<str, _>((Bound::Excluded(from.as_str()), Bound::Unbounded))
                .next().filter(|(key, _)| key.starts_with(prefix));
            let below = self.base.after(prefix, &from)?;
            let Some((key, row)) = above else { return Ok(below) };
            if below.as_ref().is_some_and(|(other, _)| other < key) { return Ok(below); }
            if let Some(row) = row { return Ok(Some((key.clone(), row.clone()))); }
            // A removed row hides the one below it. Look past both.
            from = key.clone();
        }
    }

    fn before(&self, prefix: &str, upto: &str) -> Result<Option<(String, Row)>, S::Error> {
        let mut upto = upto.to_owned();
        loop {
            let above = self.rows.range::<str, _>((Bound::Unbounded, Bound::Excluded(upto.as_str())))
                .next_back().filter(|(key, _)| key.starts_with(prefix));
            let below = self.base.before(prefix, &upto)?;
            let Some((key, row)) = above else { return Ok(below) };
            if below.as_ref().is_some_and(|(other, _)| other > key) { return Ok(below); }
            if let Some(row) = row { return Ok(Some((key.clone(), row.clone()))); }
            upto = key.clone();
        }
    }

    fn entry(&self, at: u64) -> Result<Rc<Entry>, S::Error> {
        match self.entries.get(&at) {
            Some(entry) => Ok(entry.clone()),
            None => self.base.entry(at),
        }
    }
}
