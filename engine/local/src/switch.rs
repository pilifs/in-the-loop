//! Change a checkout's history from one format to the other. Its groups, heads
//! and payloads stay the same. The tip decides which format is in use, so its
//! new name is the moment of the change, and an interruption leaves one of
//! the two.
use super::{location, payload, private, reached, Access, Ends, Fence, Head, Result, Store, Tip, PATIENT};
use serde::Serialize;
use std::{collections::HashSet, fs::{self, File}, path::Path, sync::atomic::{AtomicUsize, Ordering}};

/// The format of a history and what it takes on the disk.
#[derive(Debug, PartialEq, Serialize)]
pub struct State {
    /// None if nothing is recorded.
    pub format: Option<u32>,
    pub head: Option<String>,
    pub records: u64,
    pub files: usize,
    /// Without what follows from the history and can be made again.
    pub bytes: u64,
    pub rows: u64,
}

pub(super) fn state_of(dir: &Path) -> Result<State> {
    let store = Store::live(dir.to_owned())?;
    let (format, head) = match &store.access {
        Access::Reader(journal) => (Some(if store.payloads.file.is_some() { 2 } else { 1 }), Some(&journal.head)),
        _ => (None, None),
    };
    // The lock still keeps writers out, so that these belong together.
    let (mut files, mut bytes, mut rows) = (0, 0, 0);
    if private(dir, true)? {
        for file in fs::read_dir(dir)? {
            let file = file?;
            if file.file_type()?.is_file() {
                files += 1;
                bytes += file.metadata()?.len();
            } else if file.file_name().to_string_lossy().starts_with("rows-") {
                for file in fs::read_dir(file.path())? { rows += file?.metadata()?.len(); }
            }
        }
    }
    Ok(State { format, records: head.map_or(0, |head| head.next), head: head.map(|head| head.sha256.clone()), files, bytes, rows })
}

/// What a switch found, once it has checked every group and every payload.
struct Checked { store: Store, head: Head, events: u64 }

impl Checked {
    fn open(dir: &Path) -> Result<Self> {
        // An interrupted write is settled here, by the rules of the format that it began in.
        let store = Store::lock_within(dir.to_owned(), true, PATIENT)?;
        if matches!(store.access, Access::Writer { head: None, .. }) {
            // Give an empty history a tip, so that there is something to switch.
            let (head, _) = super::begin(&store.dir, &store.stream)?;
            Tip { head, pending: vec![] }.save(dir)?;
            drop(store);
            return Self::open(dir);
        }
        let (store, history) = store.indexed()?;
        let head = history.ok_or("no recorded history")?.head().clone();
        // Thousands of events can share one payload.
        let named: HashSet<_> = [payload::DETAIL, payload::APPLICATION].iter()
            .flat_map(|topic| store.attachments(*topic).map(|(_, _, _, digest)| digest)).collect();
        for digest in named { store.payload(digest)?; }
        let events = match &store.access {
            Access::Writer { ends: Some(ends), .. } => ends.events,
            _ => fs::metadata(dir.join("events"))?.len(),
        };
        Ok(Self { store, head, events })
    }

    /// It has the wanted format already. The one who switched can have stopped
    /// before the name of the new tip was synced.
    fn again(self, dir: &Path) -> Result<Head> {
        File::open(dir)?.sync_all()?;
        Ok(self.head)
    }

    /// Everything is there for the other format. This tip makes it count.
    fn switch(self, dir: &Path, tip: &impl Serialize) -> Result<Head> {
        // The rows say where the payloads are, so none may be left for the other format.
        super::lookup::forget(dir)?;
        File::open(dir)?.sync_all()?;
        reached("prepared")?;
        let (temp, text) = (dir.join(format!("tip-{}", super::fresh()?)), serde_json::to_vec(tip)?);
        payload::install(&temp, &dir.join("tip"), |file| std::io::Write::write_all(file, &text))?;
        File::open(dir)?.sync_all()?;
        reached("switched")?;
        Ok(self.head)
    }
}

impl Store {
    /// Keep all payloads in one file from now on, and confirm each write with a
    /// small second sync. An older itl refuses the history after this. Returns
    /// its head, which does not change. Doing it again changes nothing.
    pub fn upgrade(root: &Path) -> Result<Head> { upgrade(&location(root, true)?) }

    /// Give each payload a file of its own again, for an older itl.
    pub fn downgrade(root: &Path) -> Result<Head> { downgrade(&location(root, false)?) }

    /// Look at a history's folder without checking its content.
    pub fn state(root: &Path) -> Result<State> { state_of(&location(root, false)?) }
}

pub(super) fn upgrade(dir: &Path) -> Result<Head> {
    let checked = Checked::open(dir)?;
    if checked.store.payloads.file.is_some() { return checked.again(dir); }
    Ends::begin(dir, &checked.store.stream, checked.head.clone(), checked.events)?;
    let fence = Fence { head: checked.head.clone(), pending: vec![], format: 2 };
    checked.switch(dir, &fence)
}

pub(super) fn downgrade(dir: &Path) -> Result<Head> {
    let checked = Checked::open(dir)?;
    if checked.store.payloads.file.is_none() { return checked.again(dir); }
    // Each file has its own sync. Many at a time take hardly longer than one.
    let (payloads, places) = (&checked.store.payloads, checked.store.payloads.places(&checked.store.stream, None)?);
    let next = AtomicUsize::new(0);
    let save = || -> Result<()> {
        while let Some((digest, _)) = places.get(next.fetch_add(1, Ordering::Relaxed)) { payload::save(dir, &payloads.load(*digest)?)?; }
        Ok(())
    };
    std::thread::scope(|scope| {
        let writers: Vec<_> = (0..32).map(|_| scope.spawn(|| save().map_err(|error| error.to_string()))).collect();
        writers.into_iter().try_for_each(|writer| writer.join().expect("a writer does not panic"))
    })?;
    let tip = Tip { head: checked.head.clone(), pending: vec![] };
    let head = checked.switch(dir, &tip)?;
    for name in ["payloads", "ends"] { fs::remove_file(dir.join(name))?; }
    Ok(head)
}
