//! A journal with the rows that follow from it. Opening one takes the same
//! few small reads at any age: [super::rows] say where everything is, and the
//! journal says what it holds. Each row that is read has the right digest, so
//! a missing one is noticed and never taken for "not recorded".
//!
//! Opening checks the last group that the rows know and all that follow. What
//! came before was checked when its rows were made. A full read, a snapshot
//! and a backup check all of it again.
//!
//! The history of a checkout is kept like this, and so is the journal that all
//! checkouts share. A [Subject] says what is different about each.

// Other crates use these types for the two kinds of journals. None can add a kind.
#![allow(private_bounds)]

use super::{
    ends::{self, Ends}, payload::Digest, private, reached, rows::{self, Layers, Line, Listing, Pair, Trouble}, upkeep::at_once, Captured, Part, Result,
};
use itl_engine::{journal::{segments::Group, tail::{self, Groups}, Head, Identity, JournalRule}, Event, Rule};
use serde::{de::DeserializeOwned, Deserialize, Serialize};
use serde_json::value::RawValue;
use std::{
    cell::{Cell, RefCell}, collections::HashMap, fs::{self, File}, io::{self, BufReader, Read}, os::unix::fs::MetadataExt, path::{Path, PathBuf},
    rc::Rc, sync::mpsc, time::Duration,
};

/// What a journal is about, and which rows follow from it.
pub(crate) trait Subject: JournalRule + Rule<State = (), Input: Send + Sync> + Copy + 'static {
    const RULE: Self;
    /// Raise it when the rows are made in another way. Each version of itl
    /// keeps those of its own number, and ignores all others.
    const ROWS: u32;
    /// Whether an earlier copy can come back in its place. Otherwise rows that
    /// know more than the journal show that something is missing.
    const RETURNS: bool;
    /// What it takes to read one besides its groups.
    type Beside: Clone;
    /// What a group says.
    type Said: Send;

    fn identity(stream: &str) -> Identity<'_>;
    /// The confirmed ends. None if the journal is in the first format.
    fn ends(dir: &Path) -> Result<Option<Ends>>;
    /// Open a journal to add to it, once its lock is there.
    fn writer(dir: &Path, lock: File, kept: Option<Open<Self>>) -> Result<Open<Self>>;
    /// Write what a journal waits to add. Drop it if this fails, since the next writer has to look what is there.
    fn confirm(open: &mut Open<Self>) -> Result<()> { open.write() }
    fn beside(dir: &Path, ends: Option<&Ends>) -> Result<Self::Beside>;
    /// The same after a write.
    fn after(beside: &Self::Beside, ends: &Ends) -> Result<Self::Beside>;
    /// Forget what was read, since the journal stays open for a long time.
    fn forget(beside: &Self::Beside);
    fn said(at: u64, group: Group<Self::Input>) -> rows::Result<Self::Said>;
    /// The rows that change with some groups. `all` calls what it gets with each of them and its place.
    fn rows(past: &Past<Self>, all: impl FnOnce(&mut Each<Self>) -> rows::Result<()>) -> rows::Result<Vec<Pair>>;
    /// Rows that no group brings.
    fn others(_: &Past<Self>) -> rows::Result<Vec<Pair>> { Ok(vec![]) }
    /// The payloads that a group needs.
    fn named(_: &[Event<Self::Input>]) -> Vec<Digest> { vec![] }
}

pub(super) type Each<'a, S> = dyn FnMut(u64, &<S as Subject>::Said) -> rows::Result<()> + 'a;

pub(super) fn made<S: Subject>(dir: &Path) -> PathBuf { dir.join(format!("rows-{}", S::ROWS)) }

/// The name of a journal's folder is part of its header.
pub(super) fn stream(dir: &Path) -> Result<&str> { Ok(dir.file_name().and_then(|name| name.to_str()).ok_or("missing stream ID")?) }

/// Every command reads the whole log, so move it to a table before it is long.
pub(super) const LINES: usize = if cfg!(test) { 12 } else { 512 };
const BYTES: u64 = 128 * 1024;
/// So many rows can stay in memory although a table has them too.
const MANY: usize = if cfg!(test) { 60 } else { 50_000 };
/// How many bytes of a journal one thread reads before it hands them to the other.
const SOME: u64 = if cfg!(test) { 512 } else { 256 * 1024 };

/// What the last table covers.
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Base { head: Head, from: u64, end: u64, tables: Vec<Listing> }

/// The rows, and the journal that they are about, up to one head.
pub struct Past<S: Subject> {
    pub(super) dir: PathBuf,
    pub(super) stream: String,
    pub(super) layers: RefCell<Layers>,
    pub(super) journal: Option<Rc<Captured>>,
    pub(super) beside: S::Beside,
    pub(super) head: Head,
    /// The last group's place in the journal.
    from: u64,
    pub(super) end: u64,
    /// Where the log begins. None if the files do not have these rows.
    pub(super) base: Cell<Option<u64>>,
    /// Which file was the tip of the rows then.
    tip: Option<Which>,
    pub(super) lines: usize,
    logged: u64,
    /// The lines that the log does not have yet.
    late: Vec<u8>,
    #[allow(clippy::type_complexity)]
    read: RefCell<HashMap<u64, Rc<Group<S::Input>>>>,
    /// Why the rows had to be made again.
    pub(super) mended: RefCell<Option<String>>,
}

impl<S: Subject> Past<S> {
    /// Before the first group.
    fn new(dir: &Path, journal: Option<Rc<Captured>>, beside: S::Beside) -> rows::Result<Self> {
        let stream = stream(dir)?.to_owned();
        let (header, head) = tail::beginning(S::identity(&stream), &S::RULE)?;
        Ok(Self {
            dir: dir.to_owned(), stream, layers: RefCell::new(Layers::open(&made::<S>(dir), &[])?),
            journal, beside, head, from: 0, end: header.len() as u64,
            base: Cell::new(None), tip: None, lines: 0, logged: 0, late: vec![], read: RefCell::default(), mended: RefCell::default(),
        })
    }

    /// The rows as the last command left them. Whatever is wrong with them, a
    /// full read tells whether they or the journal are damaged.
    fn load(dir: &Path, journal: Rc<Captured>, beside: S::Beside) -> rows::Result<Self> {
        let folder = made::<S>(dir);
        if !private(&folder, true)? { return Err(Trouble::Rows("none yet".into())); }
        // A folder can be copied to another name, rows and all. Its journal still says whose it is.
        let mut past = Self::new(dir, Some(journal.clone()), beside)?;
        let (header, _) = tail::beginning(S::identity(&past.stream), &S::RULE)?;
        let mut begins = vec![0; header.len()];
        journal.reader_at(0).read_exact(&mut begins)?;
        if begins != header { return Err(Trouble::Rows("they are about another journal".into())); }
        past.files()?;
        if !S::RETURNS && past.head.next > journal.head.next { return Err(Trouble::Missing); }
        Ok(past)
    }

    /// Take the rows from their files.
    fn files(&mut self) -> rows::Result<()> {
        let folder = made::<S>(&self.dir);
        let Base { head, from, end, tables } = rows::load(&folder.join("tip"))?;
        let log = match rows::read_file(folder.join(log(end))) {
            Err(e) if e.kind() == io::ErrorKind::NotFound => vec![],
            log => log?,
        };
        (self.head, self.from, self.end, self.base, self.tip) = (head, from, end, Cell::new(Some(end)), which(&folder));
        *self.layers.get_mut() = Layers::open(&folder, &tables)?;
        for (line, length) in Line::follow(&log, end) {
            self.absorb(line);
            self.logged += length;
        }
        Ok(())
    }

    /// Go on to the end of the journal, since another version of itl can have
    /// written to it.
    fn follow(mut self) -> rows::Result<Self> {
        let journal = self.journal.clone().expect("rows have a journal");
        // The digest alone could stand after bytes that are damaged.
        if self.head.next > 0 {
            let last = self.group(self.from)?;
            if (&last.head, last.end) != (&self.head, self.end) { return Err(Trouble::Rows("they are about another history".into())); }
        }
        let others = S::others(&self)?;
        if !others.is_empty() { self.learn(others); }
        let mut groups = Groups::after(self.head.clone(), self.end, S::RULE, BufReader::new(journal.reader_at(self.end)));
        while self.head != journal.head {
            let group = groups.next().ok_or_else(|| Trouble::Rows("they go on after the journal's end".into()))??;
            let (from, end, head) = (self.end, group.end, group.head.clone());
            let line = Line { from, end, head, rows: S::rows(&self, |each| each(from, &S::said(from, group)?))? };
            line.put(&mut self.late);
            self.absorb(line);
        }
        if self.end != journal.length { return Err(Trouble::Journal("it goes on after its head".into())); }
        Ok(self)
    }

    /// Take in rows that no group brought.
    pub(super) fn learn(&mut self, rows: Vec<Pair>) {
        let line = Line { from: self.end, end: self.end, head: self.head.clone(), rows };
        line.put(&mut self.late);
        self.absorb(line);
    }

    /// Read and check the whole journal.
    fn replay(dir: &Path, journal: Rc<Captured>, beside: S::Beside) -> rows::Result<Self> {
        let mut past = Self::new(dir, Some(journal.clone()), beside)?;
        let others = S::others(&past)?;
        // Reading and checking a group takes about as long as what follows from it, so that is for another thread.
        let (rows, read) = std::thread::scope(|scope| {
            let ((send, receive), (send_back, returned)) = (mpsc::sync_channel(4), mpsc::channel());
            let (journal, stream) = (&*journal, &*past.stream);
            let reader = scope.spawn(move || read_all::<S>(journal, stream, |groups| {
                // Two threads that give back each other's memory all the time take twice as long.
                returned.try_iter().for_each(drop);
                send.send(groups).is_ok()
            }));
            // If this stops early, one of the two says why.
            let rows = S::rows(&past, move |each| {
                for groups in receive {
                    for (at, said) in &groups { each(*at, said)?; }
                    let _ = send_back.send(groups);
                }
                Ok(())
            });
            (rows, reader.join().expect("reading a journal does not panic"))
        });
        let ((from, head, end), rows) = (read?, rows?);
        if end != journal.length { return Err(Trouble::Journal("journal continues past the expected head".into())); }
        (past.from, past.end, past.head) = (from, end, head);
        past.layers.get_mut().add(others.into_iter().chain(rows));
        Ok(past)
    }

    /// The rows as they are, or new ones if they are of no use.
    fn open(dir: &Path, journal: Captured, beside: S::Beside) -> rows::Result<Self> {
        let journal = Rc::new(journal);
        Self::load(dir, journal.clone(), beside.clone()).or_new(dir, journal, beside)
    }

    fn absorb(&mut self, line: Line) {
        self.layers.get_mut().add(line.rows);
        self.lines += 1;
        if line.end > line.from { (self.from, self.end, self.head) = (line.from, line.end, line.head); }
    }

    /// Ask the rows. Only what is read gets checked, so damage can show this
    /// late. Then read the journal instead.
    pub(super) fn rows<T>(&self, ask: impl Fn(&Layers) -> rows::Result<T>) -> rows::Result<T> {
        let found = ask(&self.layers.borrow());
        match (found, &self.journal) {
            (Err(Trouble::Rows(why)), Some(journal)) if self.end >= journal.length => {
                self.mend(journal.clone(), why)?;
                ask(&self.layers.borrow())
            }
            (found, _) => found,
        }
    }

    pub(super) fn cell<T: DeserializeOwned>(&self, key: &str) -> rows::Result<Option<T>> {
        self.rows(|layers| layers.get(key))?.map(|cell| parse(&cell)).transpose()
    }

    /// Take all rows from the journal again.
    pub(super) fn mend(&self, journal: Rc<Captured>, why: String) -> rows::Result<()> {
        let end = journal.length;
        let mut layers = Self::replay(&self.dir, journal, self.beside.clone())?.layers.into_inner();
        // Those of groups that are not written yet.
        for line in self.late.split_inclusive(|byte| *byte == b'\n').filter_map(Line::read).filter(|line| line.from >= end) { layers.add(line.rows); }
        *self.layers.borrow_mut() = layers;
        self.base.set(None);
        self.mended.replace(Some(why));
        // A reader cannot save them. Without a tip the next writer does.
        let _ = fs::remove_file(made::<S>(&self.dir).join("tip"));
        Ok(())
    }

    pub(super) fn group(&self, at: u64) -> rows::Result<Rc<Group<S::Input>>> {
        if let Some(group) = self.read.borrow().get(&at) { return Ok(group.clone()); }
        let journal = self.journal.as_ref().ok_or_else(|| Trouble::Rows("no journal".into()))?;
        let group = Rc::new(tail::group(&mut journal.reader_at(at), at)?);
        self.read.borrow_mut().insert(at, group.clone());
        Ok(group)
    }

    /// Whether a group with this head ends here. Every frame ends with its own digest.
    pub(super) fn ends(&self, head: &Head, at: u64) -> io::Result<bool> {
        let (Some(journal), Some(from)) = (&self.journal, at.checked_sub(64)) else { return Ok(false) };
        if at > journal.length { return Ok(false); }
        let mut digest = [0; 64];
        journal.reader_at(from).read_exact(&mut digest)?;
        Ok(digest == *head.sha256.as_bytes())
    }

    /// Whether the files still hold these rows. Others can have replaced them.
    fn current(&self) -> bool { self.base.get().is_some() && self.late.is_empty() && self.tip.is_some() && self.tip == which(&made::<S>(&self.dir)) }

    /// Whether the files lack so many of the rows that the next command had better find them there.
    fn behind(&self) -> bool { self.base.get().is_none() || self.late.iter().filter(|byte| **byte == b'\n').count() > LINES / 8 }

    /// Leave the rows for the next command, while others are kept out.
    fn settle(&mut self) -> rows::Result<()> {
        if self.journal.is_none() { return Ok(()); }
        let folder = made::<S>(&self.dir);
        if let Some(base) = self.base.get() {
            if !self.late.is_empty() { self.logged = Line::write(&folder.join(log(base)), self.logged, &self.late)?; }
            self.late.clear();
            reached("logged")?;
            return self.switch(base);
        }
        super::folder(&folder)?;
        // Nobody may make a table meanwhile. Whoever does it never waits for the journal.
        let tables = rows::lock(&folder)?;
        tables.lock()?;
        let compact = self.layers.get_mut().compact();
        let tables = match (compact, &self.journal) {
            (Err(Trouble::Rows(why)), Some(journal)) => {
                self.mend(journal.clone(), why)?;
                self.layers.get_mut().compact()?
            }
            (tables, _) => tables?,
        };
        let base = self.base(tables);
        // One with this name is left from before the journal was put back to an earlier state.
        let _ = fs::remove_file(folder.join(log(base.end)));
        let _ = fs::remove_file(folder.join(NEXT));
        rows::save(&folder, "tip", &base)?;
        rows::sweep(&folder, Some((&log(base.end), &base.tables)))?;
        *self.layers.get_mut() = Layers::open(&folder, &base.tables)?;
        self.base.set(Some(base.end));
        (self.tip, self.lines, self.logged) = (which(&folder), 0, 0);
        self.late.clear();
        Ok(())
    }

    fn base(&self, tables: Vec<Listing>) -> Base { Base { head: self.head.clone(), from: self.from, end: self.end, tables } }

    /// Whether the log is so long that it should go to a table, or even much longer. If others have written since, that
    /// is for them to see.
    pub(super) fn long(&self, much: bool) -> bool {
        let times = if much { 16 } else { 1 };
        (self.lines >= times * LINES || self.logged >= times as u64 * BYTES) && self.current()
    }

    /// Make a table of the log. This can take a while with many rows, so
    /// others go on meanwhile. It never waits for them either: the next one
    /// who writes goes on from the new table, see [Self::switch]. Until then
    /// a tip and its files stay, and only whoever holds this lock removes any.
    pub(super) fn merge(dir: &Path) -> rows::Result<()> {
        let folder = made::<S>(dir);
        let lock = rows::lock(&folder)?;
        // Somebody else does it, or has done it.
        if lock.try_lock().is_err() || folder.join(NEXT).exists() { return Ok(()); }
        let mut past = Self::new(dir, None, S::beside(dir, None)?)?;
        past.files()?;
        let layers = past.layers.get_mut();
        // What the last switch left can go once its new tip is on the disk.
        File::open(&folder)?.sync_all()?;
        let tables: Vec<_> = layers.tables.iter().map(|table| table.listing().clone()).collect();
        rows::sweep(&folder, Some((&log(past.base.get().expect("read from files")), &tables)))?;
        let tables = layers.compact().inspect_err(|error| {
            // Nobody has asked for the damaged part so far. Without a tip the next writer makes all rows again.
            if let Trouble::Rows(_) = error { let _ = fs::remove_file(folder.join("tip")); }
        })?;
        reached("compacted")?;
        rows::save(&folder, NEXT, &past.base(tables))
    }

    /// Go on from the table that somebody made of the log, whose newest lines
    /// begin a new one. Only for a writer. It has the lock anyway.
    fn switch(&mut self, old: u64) -> rows::Result<()> {
        let folder = made::<S>(&self.dir);
        let next = folder.join(NEXT);
        let text = match rows::read_file(&next) {
            Err(e) if e.kind() == io::ErrorKind::NotFound => return Ok(()),
            text => text?,
        };
        let fits = rows::unseal::<Base>(&text).ok().filter(|base| base.end >= old && base.tables.iter().all(|table| folder.join(&table.name).exists()));
        // Otherwise all rows have been made again since, perhaps by an older itl.
        let Some(base) = fits.filter(|base| self.ends(&base.head, base.end).unwrap_or(false)) else { return Ok(fs::remove_file(next)?) };
        let lines = rows::read_file(folder.join(log(old))).unwrap_or_default();
        let lines = &lines[Line::since(&lines, base.end)..];
        let logged = Line::write(&folder.join(log(base.end)), 0, lines)?;
        fs::rename(next, folder.join("tip"))?;
        let count = lines.iter().filter(|byte| **byte == b'\n').count();
        (self.base, self.tip, self.lines, self.logged) = (Cell::new(Some(base.end)), None, count, logged);
        // Go on from the new table too. Its rows stay in memory as well, which does no harm. Once there are too many,
        // this handle is not current any more, and the next write starts with what the files have.
        let layers = self.layers.get_mut();
        if layers.recent.len() <= MANY {
            layers.go_on(&base.tables)?;
            self.tip = which(&folder);
        }
        reached("switched")
    }

    /// Replay the journal, and find the first row that differs from what
    /// follows from that. Returns the new rows as well.
    fn compare(self) -> rows::Result<(Self, Option<String>)> {
        let journal = self.journal.clone().ok_or_else(|| Trouble::Journal("there is none".into()))?;
        let again = Self::replay(&self.dir, journal, self.beside.clone())?;
        let differs = self.layers.borrow().differs(&again.layers.borrow())?;
        Ok((again, differs))
    }

    /// What to tell somebody who had to wait for new rows.
    pub(super) fn warning(&self) -> Option<String> { self.mended.take().map(|why| format!("made the rows again from the journal ({why})")) }

    /// How many rows there are.
    pub(super) fn size(&self) -> rows::Result<u64> { self.layers.borrow().all()?.try_fold(0, |n, row| row.map(|_| n + 1)) }
}

/// Read a journal from its start to its head and hand on the groups with their places, some at a time.
/// Returns the place of the last one, the head and where it ends.
fn read_all<S: Subject>(journal: &Captured, stream: &str, hand_on: impl Fn(Vec<(u64, S::Said)>) -> bool) -> rows::Result<(u64, Head, u64)> {
    let mut groups = Groups::all(S::identity(stream), S::RULE, BufReader::with_capacity(1 << 16, journal.reader_at(0)))?;
    let (mut from, mut some, mut since) = (0, vec![], 0);
    while *groups.reached().0 != journal.head {
        from = groups.reached().1;
        let group = groups.next().ok_or_else(|| Trouble::Journal("history does not reach the exact pinned head".into()))??;
        some.push((from, S::said(from, group)?));
        if groups.reached().1 - since >= SOME {
            if !hand_on(std::mem::take(&mut some)) { break; }
            since = groups.reached().1;
        }
    }
    hand_on(some);
    let (head, end) = groups.reached();
    Ok((from, head.clone(), end))
}

trait OrNew<S: Subject> { fn or_new(self, dir: &Path, journal: Rc<Captured>, beside: S::Beside) -> rows::Result<Past<S>>; }

impl<S: Subject> OrNew<S> for rows::Result<Past<S>> {
    /// Go on from these rows, or make new ones if they are of no use.
    fn or_new(self, dir: &Path, journal: Rc<Captured>, beside: S::Beside) -> rows::Result<Past<S>> {
        self.and_then(Past::follow).or_else(|why| {
            if let Trouble::Missing = why { return Err(why); }
            let past = Past::replay(dir, journal, beside)?;
            past.mended.replace(Some(why.to_string()));
            Ok(past)
        })
    }
}

fn log(base: u64) -> String { format!("{base:016x}.log") }

/// What the tip will be once somebody goes on from a new table.
const NEXT: &str = "next";

/// Each new tip of the rows is a new file. It can get the number of one that was removed.
fn which(rows: &Path) -> Option<Which> { rows.join("tip").symlink_metadata().ok().map(|meta| (meta.dev(), meta.ino(), meta.mtime(), meta.mtime_nsec())) }

type Which = (u64, u64, i64, i64);

pub(super) fn parse<T: DeserializeOwned>(cell: &RawValue) -> rows::Result<T> {
    serde_json::from_str(cell.get()).map_err(|e| Trouble::Rows(e.to_string()))
}

/// A journal as of one head. A writer keeps all others out until it is dropped
/// or has added what it had to add.
pub struct Open<S: Subject> {
    /// The lock of a writer.
    pub(super) lock: Option<File>,
    pub(super) past: Past<S>,
    /// How far the files are confirmed, in the second format.
    pub(super) ends: Option<Ends>,
    pub(super) ready: Vec<Ready<S>>,
    /// Upkeep that failed. The next command tries it again.
    pub(super) warning: Option<String>,
}

/// A group that was judged. The history as this handle sees it has it already.
pub(super) struct Ready<S: Subject> { pub from: u64, pub before: Head, pub group: Rc<Group<S::Input>>, pub frame: Vec<u8>, pub payloads: Vec<u8> }

/// The last head that the rows know, if they can be read.
pub(super) fn known<S: Subject>(dir: &Path) -> Option<Head> {
    let Base { head, end, .. } = rows::load(&made::<S>(dir).join("tip")).ok()?;
    let log = rows::read_file(made::<S>(dir).join(log(end))).unwrap_or_default();
    Some(Line::follow(&log, end).last().map_or(head, |(line, _)| line.head))
}

/// The groups of a journal that this process may write to.
fn journal(dir: &Path, ends: Option<&Ends>, head: Head) -> Result<Captured> {
    match ends { Some(ends) => ends.part(dir, Part::Events), None => Captured::open(&dir.join("events"), head) }
}

/// Remove the rows, also those of an older itl. The next command makes them again.
pub(super) fn forget<S: Subject>(dir: &Path) -> Result<()> {
    for n in 1..=S::ROWS {
        match fs::remove_dir_all(dir.join(format!("rows-{n}"))) { Err(e) if e.kind() != io::ErrorKind::NotFound => return Err(e.into()), _ => {} }
    }
    Ok(())
}

impl<S: Subject> Open<S> {
    pub(super) fn add_to(dir: &Path, wait: Duration) -> Result<Self> { S::writer(dir, super::busy_lock(dir, true, wait)?, None) }

    /// Go on from what this process knows if nobody else has written since.
    pub(super) fn on(dir: &Path, lock: Option<File>, head: Option<Head>, ends: Option<Ends>, beside: S::Beside, kept: Option<Self>) -> Result<Self> {
        if let Some(kept) = kept.filter(|kept| head.as_ref() == Some(&kept.past.head) && kept.ends == ends && kept.past.current()) {
            return Ok(Self { lock, ends, ..kept });
        }
        let past = match head {
            Some(head) => Past::open(dir, journal(dir, ends.as_ref(), head)?, beside)?,
            None => Past::new(dir, None, beside)?,
        };
        let mut open = Self { lock, past, ends, ready: vec![], warning: None };
        // Also if this command then adds nothing, the next one should not have to do the same work.
        if open.past.behind() { open.settle(); }
        Ok(open)
    }

    /// Give the lock back.
    pub(super) fn without_lock(mut self) -> Self {
        self.lock = None;
        self.past.read.get_mut().clear();
        S::forget(&self.past.beside);
        self
    }

    /// With many rows since the last table, make a new one now that others can go on.
    pub(super) fn upkeep(&mut self) {
        if self.lock.is_some() || !self.past.long(false) { return; }
        if let Err(error) = Past::<S>::merge(&self.past.dir) { self.warning = Some(error.to_string()); }
    }

    /// Read a journal that was opened under its lock.
    pub(super) fn read(dir: &Path, lock: Option<File>, journal: Captured, beside: S::Beside) -> Result<Self> {
        let journal = Rc::new(journal);
        // The next writer may replace the tables, so open them under the lock. All else can be read later.
        let past = Past::load(dir, journal.clone(), beside.clone());
        drop(lock);
        let past = past.or_new(dir, journal, beside)?;
        Ok(Self { lock: None, past, ends: None, ready: vec![], warning: None })
    }

    /// The rows that this read had to make spare the next one the work. But never wait for that, and never mind if
    /// this command may not write there.
    pub(super) fn leave_rows(&self) { if self.past.behind() { let _ = Self::add_to(&self.past.dir, Duration::ZERO); } }

    /// Make all rows again.
    pub(super) fn renew(dir: &Path, lock: Option<File>, journal: Captured, beside: S::Beside) -> rows::Result<()> {
        let mut past = Past::<S>::replay(dir, Rc::new(journal), beside)?;
        past.settle()?;
        drop(lock);
        Ok(())
    }

    /// Open a journal without its rows. This checks all of it.
    pub(super) fn replayed(dir: &Path, journal: Captured, beside: S::Beside) -> Result<Self> {
        Ok(Self { past: Past::replay(dir, Rc::new(journal), beside)?, lock: None, ends: None, ready: vec![], warning: None })
    }

    /// Replay a journal and compare its rows with what follows from that. Returns the first one that differs.
    pub(super) fn audit(dir: &Path, lock: Option<File>, journal: Captured, beside: S::Beside) -> rows::Result<(Past<S>, Option<String>)> {
        let journal = Rc::new(journal);
        let past = Past::load(dir, journal.clone(), beside.clone());
        drop(lock);
        // If the journal is damaged as well, that is what somebody has to know.
        past.and_then(Past::follow).or_else(|why| Past::<S>::replay(dir, journal, beside).and(Err(why)))?.compare()
    }

    /// Whether the rows are those that follow from the journal. An error is always about the journal.
    pub(super) fn agree(dir: &Path, lock: Option<File>, journal: Captured, beside: S::Beside) -> rows::Result<bool> {
        let journal = Rc::new(journal);
        let kept = Past::<S>::load(dir, journal.clone(), beside.clone());
        drop(lock);
        let kept = kept.and_then(Past::follow);
        // This one read tells whether the journal is sound. If it is, all that went wrong before was about the rows: they can
        // name a wrong place, and reading there fails as if the journal was damaged.
        let again = Past::<S>::replay(dir, journal, beside)?;
        let Ok(kept) = kept else { return Ok(false) };
        // Those that had to be made again on the way would be compared with themselves.
        if kept.mended.borrow().is_some() { return Ok(false); }
        let differs = kept.layers.borrow().differs(&again.layers.borrow());
        Ok(matches!(differs, Ok(None)))
    }

    /// The bytes that add these events, and the head they make. See [Self::check].
    pub(super) fn frame(&self, events: &[Event<S::Input>]) -> io::Result<(Vec<u8>, Head)> {
        tail::draft(S::identity(&self.past.stream), S::RULE, &self.past.head, events)
    }

    /// Before any group is written, make sure that a reader will get the same. Several threads share this if it is a lot.
    pub(super) fn check(&self) -> Result<()> {
        let ready: Vec<_> = self.ready.iter().map(|ready| (&ready.frame[..], &ready.before, &ready.group.events[..])).collect();
        let size: usize = ready.iter().map(|(frame, ..)| frame.len()).sum();
        at_once((1 + size / (64 << 10)).min(8), &ready, |(frame, before, events)| Ok(tail::check(frame, before, events)?))
    }

    /// Take a group into what the next [Self::confirm] writes, with the rows that it changes. This handle answers as if it was written.
    pub(super) fn add(&mut self, events: Vec<Event<S::Input>>, (frame, head): (Vec<u8>, Head), payloads: Vec<u8>, rows: Vec<Pair>) {
        let (before, from) = (self.past.head.clone(), self.past.end);
        let end = from + frame.len() as u64;
        let line = Line { from, end, head: head.clone(), rows };
        let group = Rc::new(Group { parent: before.sha256.clone(), first: before.next, events, head, end });
        self.past.read.get_mut().insert(from, group.clone());
        line.put(&mut self.past.late);
        self.past.absorb(line);
        self.ready.push(Ready { from, before, group, frame, payloads });
    }

    /// Write all groups that wait, in the second format.
    pub(super) fn write(&mut self) -> Result<()> {
        self.check()?;
        let ready = std::mem::take(&mut self.ready);
        let (Some(last), Some(ends)) = (ready.last(), &mut self.ends) else { return Ok(()) };
        let all = |part: fn(&Ready<S>) -> &[u8]| ready.iter().map(part).collect::<Vec<_>>();
        *ends = ends.commit(&self.past.dir, &all(|ready| &ready.frame), &all(|ready| &ready.payloads), &last.group.head)?;
        self.past.beside = S::after(&self.past.beside, ends)?;
        self.written(last.group.head.clone())
    }

    /// See the journal as it is after a write.
    pub(super) fn written(&mut self, head: Head) -> Result<()> {
        self.past.journal = Some(Rc::new(journal(&self.past.dir, self.ends.as_ref(), head)?));
        self.settle();
        Ok(())
    }

    /// Leave the rows for the next command. Nothing depends on this, so a failure only makes that one slower.
    pub(super) fn settle(&mut self) {
        if let Err(error) = self.past.settle() { self.warning = Some(error.to_string()); }
    }

    /// Whether what somebody was going to be told has become true.
    pub(super) fn confirmed(&self, head: &Head, end: u64) -> Result<bool> { Ok(self.past.journal.is_none() && head.next == 0 || self.past.ends(head, end)?) }
}

/// A read must return Unfinished if a confirmed group might follow the visible head, even after a recovery attempt.
/// Upkeep is optional and can wait for the next writer. The lock is still held.
pub(super) fn live<T>(open: impl Fn(bool) -> Result<T>, upkeep: impl FnOnce(&T) -> Result<bool>) -> Result<T> {
    let found = open(false);
    let unfinished = match &found {
        Err(error) => error.is::<super::Unfinished>(),
        Ok(found) => upkeep(found)?,
    };
    if !unfinished { return found; }
    drop(found);
    // This also gives its lock back before the journal is opened again.
    let settled = open(true).map(drop);
    if settled.as_ref().is_err_and(|error| error.is::<ends::Missing>()) { settled?; }
    open(false)
}
