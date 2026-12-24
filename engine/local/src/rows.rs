//! Rows that follow from a journal, so that a request reads a few of them and
//! not the whole history. Sorted tables hold most rows, and a log holds what
//! changed since the last table. All of it can be made again from the journal.
use super::fresh;
use itl_engine::{digest_hex, journal::Head, sha256};
use serde::{de::DeserializeOwned, Deserialize, Serialize};
use serde_json::value::{to_raw_value, RawValue};
use std::{
    collections::BTreeMap, fs::{self, File, TryLockError}, io::{self, Read, Seek, Write}, ops::Bound,
    os::unix::fs::OpenOptionsExt, path::{Path, PathBuf},
};

mod table;
pub(crate) use table::{Cell, Listing, Pair, Table};

/// Why the journal could not be used.
#[derive(Debug)]
pub enum Trouble {
    /// A person has to set something up or make a choice.
    Setup(String),
    /// Other processes held the lock for too long.
    Busy,
    /// Another process was going to do this and stopped, so nobody knows yet whether it is done.
    Unsure(String),
    /// Something that follows from the journal is damaged. It can be made again.
    Rows(String),
    /// The history itself is damaged or incomplete.
    Journal(String),
    /// Something was recorded, and now it is not there.
    Missing,
    Io(io::Error),
}

pub type Result<T> = std::result::Result<T, Trouble>;

impl std::fmt::Display for Trouble {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::Setup(why) => f.write_str(why),
            Self::Busy => f.write_str("other processes kept the journal busy"),
            Self::Unsure(why) => f.write_str(why),
            Self::Rows(why) => write!(f, "damaged rows: {why}"),
            Self::Journal(why) => write!(f, "damaged journal: {why}"),
            Self::Missing => write!(f, "damaged journal: {}", crate::ends::Missing),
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
        if e.is::<crate::Busy>() { return Self::Busy; }
        if e.is::<crate::waiting::Unsure>() || e.is::<crate::Unfinished>() { return Self::Unsure(e.to_string()); }
        if e.is::<crate::ends::Missing>() { return Self::Missing; }
        match e.downcast::<Self>().or_else(|e| e.downcast::<io::Error>().map(|e| Box::new((*e).into()))) {
            Ok(trouble) => *trouble,
            Err(e) => match e.downcast::<TryLockError>().map(|e| *e) {
                Ok(TryLockError::WouldBlock) => Self::Busy,
                Ok(TryLockError::Error(e)) => Self::Io(e),
                Err(e) => Self::Setup(e.to_string()),
            },
        }
    }
}

/// What a store has to know about its tables and its journal, in one file.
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

// The log is updated in place. Check the open file before changing its
// length, even when a reader already checked the name under the lock.
fn open(path: &Path, write: bool) -> io::Result<File> {
    let file = File::options().read(!write).write(write).create(write).truncate(false).mode(0o600)
        .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK).open(path)?;
    super::check_private(&file.metadata()?, false).map_err(|e| io::Error::other(e.to_string()))?;
    Ok(file)
}

pub(crate) fn read_file(path: impl AsRef<Path>) -> io::Result<Vec<u8>> {
    let mut bytes = Vec::new();
    open(path.as_ref(), false)?.read_to_end(&mut bytes)?;
    Ok(bytes)
}

/// One value as text with its digest, for a file of its own or a part of one.
pub(crate) fn seal(value: &impl Serialize) -> Result<Vec<u8>> {
    let mut sealed = Sealed { sha256: String::new(), tip: to_raw_value(value).map_err(io::Error::from)? };
    sealed.sha256 = sealed.digest();
    Ok(serde_json::to_vec(&sealed).map_err(io::Error::from)?)
}

pub(crate) fn unseal<T: DeserializeOwned>(text: &[u8]) -> Result<T> {
    let bad = |why: String| Trouble::Rows(format!("cannot read the tip: {why}"));
    let sealed: Sealed = serde_json::from_slice(text).map_err(|e| bad(e.to_string()))?;
    if sealed.digest() != sealed.sha256 { return Err(bad("wrong digest".into())); }
    serde_json::from_str(sealed.tip.get()).map_err(|e| bad(e.to_string()))
}

/// Read what [save] wrote.
pub(crate) fn load<T: DeserializeOwned>(path: &Path) -> Result<T> {
    unseal(&read_file(path).map_err(|e| Trouble::Rows(format!("cannot read the tip: {e}")))?)
}

/// Replace the tip in a folder of rows, or another small file there.
pub(crate) fn save(rows: &Path, name: &str, tip: &impl Serialize) -> Result<()> {
    let text = seal(tip)?;
    crate::payload::install(&rows.join(format!("new-{}", fresh()?)), &rows.join(name), |file| file.write_all(&text))?;
    Ok(File::open(rows)?.sync_all()?)
}

/// Whoever makes a table locks this file.
pub(crate) fn lock(rows: &Path) -> io::Result<File> { open(&rows.join("lock"), true) }

/// Save sorted rows as a new table.
pub(crate) fn table(rows: &Path, sorted: impl Iterator<Item = Result<Pair>>) -> Result<Option<Listing>> {
    table::write(rows, format!("{}.table", fresh()?), sorted)
}

/// The rows that one group of the journal changed, as the log keeps them.
#[derive(Clone, Serialize, Deserialize)]
pub(crate) struct Line { pub from: u64, pub end: u64, pub head: Head, pub rows: Vec<Pair> }

impl Line {
    /// Add this line to a text, with its digest in front.
    pub fn put(&self, text: &mut Vec<u8>) {
        let begin = text.len();
        text.resize(begin + 65, b' ');
        serde_json::to_writer(&mut *text, self).expect("rows always encode");
        let digest = digest_hex(sha256(&text[begin + 65..]));
        text[begin..begin + 64].copy_from_slice(digest.as_bytes());
        text.push(b'\n');
    }

    pub fn read(text: &[u8]) -> Option<Self> {
        let (digest, body) = text.strip_suffix(b"\n")?.split_at_checked(65)?;
        (digest.strip_suffix(b" ")? == digest_hex(sha256(body)).as_bytes()).then(|| serde_json::from_slice(body).ok())?
    }

    /// The unbroken lines of a log that go on from this byte of the journal,
    /// each with its length.
    pub fn follow(log: &[u8], mut from: u64) -> impl Iterator<Item = (Self, u64)> + '_ {
        log.split_inclusive(|b| *b == b'\n').map_while(move |text| {
            let line = Self::read(text).filter(|line| line.from == from)?;
            from = line.end;
            Some((line, text.len() as u64))
        })
    }

    /// Where the lines begin in a log that go on from this byte of the journal. Those before are not checked.
    pub fn since(log: &[u8], end: u64) -> usize {
        let from = |text: &[u8]| {
            let digits = text.get(65..)?.strip_prefix(b"{\"from\":")?.split(|b| *b == b',').next()?;
            std::str::from_utf8(digits).ok()?.parse::<u64>().ok()
        };
        log.split_inclusive(|b| *b == b'\n').take_while(|text| from(text).is_some_and(|from| from < end)).map(<[u8]>::len).sum()
    }

    /// Add lines after the first `used` bytes of a log and return its new
    /// length. Never synced, since the journal can give them again.
    pub fn write(path: &Path, used: u64, lines: &[u8]) -> Result<u64> {
        let mut file = open(path, true)?;
        file.set_len(used)?;
        file.seek(io::SeekFrom::End(0))?;
        file.write_all(lines)?;
        Ok(used + lines.len() as u64)
    }
}

/// The rows as of one moment, wherever the newest version of each is.
pub(crate) struct Layers {
    dir: PathBuf,
    /// Oldest first.
    pub tables: Vec<Table>,
    pub recent: BTreeMap<String, Cell>,
}

impl Layers {
    /// Tables stay readable when later upkeep removes their files.
    pub fn open(dir: &Path, tables: &[Listing]) -> Result<Self> {
        let tables = tables.iter().map(|listing| Table::open(dir, listing)).collect::<Result<_>>()?;
        Ok(Self { dir: dir.to_owned(), tables, recent: BTreeMap::new() })
    }

    pub fn add(&mut self, rows: impl IntoIterator<Item = Pair>) { self.recent.extend(rows); }

    /// Use these tables, which have some of the recent rows too. A table that stays keeps what was read from it.
    pub fn go_on(&mut self, tables: &[Listing]) -> Result<()> {
        let have = |listing: &Listing| self.tables.iter().position(|table| table.listing() == listing);
        let mut new = tables.iter().filter(|listing| have(listing).is_none()).map(|listing| Table::open(&self.dir, listing)).collect::<Result<Vec<_>>>()?;
        new.append(&mut self.tables);
        self.tables = tables.iter().filter_map(|listing| new.iter().position(|table| table.listing() == listing).map(|at| new.swap_remove(at))).collect();
        Ok(())
    }

    pub fn get(&self, key: &str) -> Result<Option<Box<RawValue>>> {
        if let Some(cell) = self.recent.get(key) { return Ok(cell.clone()); }
        for table in self.tables.iter().rev() {
            if let Some(cell) = table.get(key)? { return Ok(cell); }
        }
        Ok(None)
    }

    /// The nearest row after a key, or before it, whose key has this prefix.
    pub fn nearest(&self, prefix: &str, from: &str, forward: bool) -> Result<Option<(String, Box<RawValue>)>> {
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
                Some((key, Some(cell))) => return Ok(Some((key, cell))),
                Some((key, None)) => from = key,
            }
        }
    }

    /// All rows in order, the newest version of each.
    pub fn all(&self) -> Result<impl Iterator<Item = Result<Pair>> + '_> {
        Ok(table::merge(self.sources(0)?).filter(|row| !matches!(row, Ok((_, None)))))
    }

    /// The first row that is not the same in others.
    pub fn differs(&self, others: &Self) -> Result<Option<String>> {
        let mut others = others.all()?;
        for row in self.all()? {
            let (key, cell) = row?;
            let same = match others.next().transpose()? {
                Some((other, there)) => other == key && there.as_ref().map(|cell| cell.get()) == cell.as_ref().map(|cell| cell.get()),
                None => false,
            };
            if !same { return Ok(Some(key)); }
        }
        Ok(others.next().transpose()?.map(|(key, _)| key))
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
    pub fn compact(&self) -> Result<Vec<Listing>> {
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
        let new = table(&self.dir, rows)?;
        Ok(self.tables[..kept].iter().map(Table::listing).cloned().chain(new).collect())
    }
}

/// Remove files that were never finished and, in a folder of rows, each log and
/// table other than these. Only names that this module makes, so nothing a
/// person left there is lost.
pub(crate) fn sweep(dir: &Path, rows: Option<(&str, &[Listing])>) -> Result<()> {
    let hex = |part: Option<&str>, size| part.is_some_and(|part| {
        part.len() == size && part.bytes().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f'))
    });
    for file in fs::read_dir(dir)? {
        let file = file?;
        let name = file.file_name().to_string_lossy().into_owned();
        let unused = rows.is_some_and(|(log, tables)| name != log && tables.iter().all(|listing| listing.name != name)
            && (hex(name.strip_suffix(".log"), 16) || hex(name.strip_suffix(".table"), 32)));
        if unused || hex(name.strip_prefix("new-"), 32) { fs::remove_file(file.path())?; }
    }
    Ok(())
}

#[test]
fn an_aliased_log_cannot_truncate_another_file() -> Result<()> {
    use std::os::unix::fs::symlink;
    let dir = std::env::temp_dir().join(format!("itl-rows-{}", fresh()?));
    crate::folder(&dir)?;
    let file = dir.join("original");
    let log = dir.join("0000000000000000.log");
    File::options().create_new(true).write(true).mode(0o600).open(&file)?.write_all(b"keep")?;
    for alias in [symlink::<&Path, &Path>, fs::hard_link::<&Path, &Path>] {
        alias(&file, &log)?;
        assert!(read_file(&log).is_err());
        let written = Line::write(&log, 0, &[]);
        assert_eq!(fs::read(&file)?, b"keep");
        assert!(written.is_err());
        fs::remove_file(&log)?;
    }
    fs::remove_dir_all(dir)?;
    Ok(())
}
