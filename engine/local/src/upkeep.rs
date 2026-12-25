//! Change how a journal is stored. Its groups, heads and payloads
//! stay the same. The tip decides which format is in use, so its new name is
//! the moment of that change, and an interruption leaves one of the two. The
//! confirmed ends decide which part is packed, in the same way.
//!
//! All of this takes the folder of a history, see [Store::location]. So it
//! also works for a checkout that is gone.
mod verify;

use super::{
    busy_lock, pack, past::{self, stream, Subject}, payload::{self, Digest, Payloads}, private, reached, rows, Access, Ends, Fence, Head, Lookup, Part,
    Pause, Result, Store, Tip, PARTS, PATIENT,
};
use itl_engine::journal::tail;
use itl_standard::Archive;
use serde::Serialize;
use std::{
    collections::HashSet, fs::{self, File, TryLockError}, io::{self, Write}, os::unix::fs::OpenOptionsExt, path::{Path, PathBuf},
    sync::atomic::{AtomicUsize, Ordering}, time::Instant,
};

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
    /// What of that only repeats what the packs or the file for all payloads have.
    pub spare: u64,
    pub packs: usize,
    pub rows: u64,
}

/// Only one command at a time changes how a history is kept. This keeps the
/// others out, but nobody who reads or writes.
fn alone(dir: &Path) -> Result<File> {
    if !private(dir, true)? { return Err("nothing is recorded here yet".into()); }
    let file = File::options().write(true).create(true).truncate(false).mode(0o600).custom_flags(libc::O_NOFOLLOW).open(dir.join("upkeep.lock"))?;
    let (mut pause, deadline) = (Pause::new(), Instant::now() + PATIENT);
    loop {
        match file.try_lock() {
            Ok(()) => return Ok(file),
            Err(TryLockError::WouldBlock) if Instant::now() < deadline => pause.rest(deadline),
            Err(TryLockError::WouldBlock) => return Err("another command is still changing how this history is kept".into()),
            Err(TryLockError::Error(error)) => return Err(error.into()),
        }
    }
}

/// Look at a history without checking its content.
pub fn state(dir: &Path) -> Result<State> {
    let store = Store::live(dir.to_owned(), PATIENT)?;
    let (format, head) = match &store.access {
        Access::Reader(journal) => (Some(if store.payloads.file.is_some() { 2 } else { 1 }), Some(&journal.head)),
        _ => (None, None),
    };
    // The lock still keeps writers out, so that these belong together.
    let (mut files, mut bytes, mut rows, mut spare, mut packs) = (0, 0, 0, 0, 0);
    if format == Some(2) {
        let ends = Ends::load(dir)?;
        packs = ends.packs.len();
        for path in unused::<Archive>(dir, &ends)?.into_iter().chain(repeated(dir, &store.payloads)?.into_iter().map(|digest| payload::own(dir, digest))) {
            spare += path.metadata()?.len();
        }
    }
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
    Ok(State { format, records: head.map_or(0, |head| head.next), head: head.map(|head| head.sha256.clone()), files, bytes, spare, packs, rows })
}

/// The files of a journal in the second format that its ends do not name any more.
fn unused<S: Subject>(dir: &Path, ends: &Ends) -> Result<Vec<PathBuf>> {
    let used: HashSet<_> = PARTS.iter().map(|part| ends.file(*part)).chain(ends.packs.iter().map(pack::Pack::name)).collect();
    let mut found = Vec::new();
    for file in fs::read_dir(dir)? {
        let file = file?;
        let name = file.file_name().to_string_lossy().into_owned();
        let ours = name.split_once('-').map_or(name.as_str(), |(kind, _)| kind);
        // An older itl still looks for the first one, so a short one with the header stays.
        if !matches!(ours, "events" | "payloads" | "pack") || used.contains(&name) || name == "events" && file.metadata()?.len() <= first::<S>(dir)?.len() as u64 { continue; }
        found.push(file.path());
    }
    found.sort();
    Ok(found)
}

/// The payloads with a file of their own that the file for all of them has too, in the order of that.
fn repeated(dir: &Path, payloads: &Payloads) -> Result<Vec<Digest>> {
    let mut found = Vec::new();
    for file in fs::read_dir(dir)? {
        let Some(digest) = file?.file_name().to_str().and_then(|name| payload::parse(name.strip_prefix("data-")?.as_bytes())) else { continue };
        if let Some(at) = payloads.place(digest)? { found.push((at, digest)); }
    }
    found.sort();
    Ok(found.into_iter().map(|(_, digest)| digest).collect())
}

/// How `events` begins.
fn first<S: Subject>(dir: &Path) -> Result<Vec<u8>> { Ok(tail::beginning(S::identity(stream(dir)?), &S::RULE)?.0) }

/// Each payload that the history names, in the order in which it does. Thousands of events can share one.
fn named(store: &Store) -> Vec<Digest> {
    let mut rows: Vec<_> = [payload::DETAIL, payload::APPLICATION].iter()
        .flat_map(|topic| store.attachments(*topic).map(|(offset, _, _, digest)| (offset, digest))).collect();
    rows.sort_unstable();
    let mut seen = HashSet::new();
    rows.into_iter().filter_map(|(_, digest)| seen.insert(digest).then_some(digest)).collect()
}

/// Do the same with each of these, several at a time. They begin in this order.
pub(super) fn at_once<T: Sync>(threads: usize, items: &[T], work: impl Fn(&T) -> Result<()> + Sync) -> Result<()> {
    let next = AtomicUsize::new(0);
    let some = || {
        while let Some(item) = items.get(next.fetch_add(1, Ordering::Relaxed)) { work(item).map_err(|error| error.to_string())?; }
        Ok::<_, String>(())
    };
    Ok(std::thread::scope(|scope| {
        let others: Vec<_> = (1..threads.min(items.len())).map(|_| scope.spawn(some)).collect();
        others.into_iter().fold(some(), |done, other| done.and(other.join().expect("a thread does not panic")))
    })?)
}

/// What a full check has read.
#[derive(Debug, PartialEq, Serialize)]
pub struct Checked { pub records: u64, pub groups: usize, pub payloads: usize, pub packs: usize, pub rows: bool }

/// Read and check all of a history, and the rows that were made from it. If
/// those are wrong they are removed, and the next command makes them again.
pub fn check(dir: &Path) -> Result<Checked> {
    // So that no pack goes away meanwhile.
    let _alone = alone(dir)?;
    let checked = check_all(Store::live(dir.to_owned(), PATIENT)?)?;
    Ok(Checked { rows: Lookup::rows_agree(dir)?, ..checked })
}

/// Check a private copy. This does not look at rows.
pub fn check_copy(dir: PathBuf) -> Result<Checked> { check_all(Store::lock_copy(dir)?) }

fn check_all(store: Store) -> Result<Checked> {
    let ends = if store.payloads.file.is_some() { Some(Ends::load(&store.dir)?) } else { None };
    let Store { dir, stream, access: Access::Reader(journal), payloads, .. } = store.released()
        else { return Err("no recorded history".into()) };
    let records = journal.head.next;
    let (groups, named) = verify::scan(&stream, &journal)?;
    drop(journal);

    let packs = ends.map_or(vec![], |ends| ends.packs);
    // Build the table of last payload locations once, before sharing it.
    // Nearby payloads often occupy the same 4 MiB block. Limit concurrent
    // decompressions while still allowing checksums to run in parallel.
    if let Some(first) = named.first() { payloads.place(*first)?; }
    let threads = if pack::blocks(packs.last(), Part::Payloads) > 0 { 2 } else { 8 };
    at_once(threads, &named, |digest| payloads.load(*digest).map(drop))?;
    let checked = Checked { records, groups, payloads: named.len(), packs: packs.len(), rows: true };
    drop((named, payloads));
    pack::check(&dir, &stream, &packs, 0)?;
    Ok(checked)
}

/// What a switch found, once it has checked every group and every payload.
struct Whole { store: Store, head: Head, events: u64 }

impl Whole {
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
        at_once(8, &named(&store), |digest| store.payload(*digest).map(drop))?;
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
        past::forget::<Archive>(dir)?;
        File::open(dir)?.sync_all()?;
        reached("prepared")?;
        let (temp, text) = (dir.join(format!("tip-{}", super::fresh()?)), serde_json::to_vec(tip)?);
        payload::install(&temp, &dir.join("tip"), |file| std::io::Write::write_all(file, &text))?;
        File::open(dir)?.sync_all()?;
        reached("switched")?;
        Ok(self.head)
    }
}

/// Keep all payloads in one file from now on, and confirm each write with a
/// small second sync. An older itl refuses the history after this. Returns
/// its head, which does not change. Doing it again changes nothing.
pub fn upgrade(dir: &Path) -> Result<Head> {
    let _alone = alone(dir)?;
    let checked = Whole::open(dir)?;
    if checked.store.payloads.file.is_some() { return checked.again(dir); }
    // Whoever went back to the first format can have stopped before that was synced. Then the files of the second one still count.
    File::open(dir)?.sync_all()?;
    clear(dir)?;
    Ends::begin(dir, checked.head.clone(), checked.events, Some(payload::header(&checked.store.stream)?))?;
    let fence = Fence { head: checked.head.clone(), pending: vec![], format: 2 };
    checked.switch(dir, &fence)
}

/// Give each payload a file of its own again, for an older itl.
pub fn downgrade(dir: &Path) -> Result<Head> {
    let _alone = alone(dir)?;
    let checked = Whole::open(dir)?;
    if checked.store.payloads.file.is_none() {
        let head = checked.again(dir)?;
        clear(dir)?;
        return Ok(head);
    }
    // Each file has its own sync. Many at a time take hardly longer than one.
    let (payloads, places) = (&checked.store.payloads, checked.store.payloads.places(&checked.store.stream, None)?);
    at_once(32, &places, |(digest, _)| payload::save(dir, &payloads.load(*digest)?).map(drop))?;
    let Access::Writer { ends: Some(ends), .. } = &checked.store.access else { return Err("no writer".into()) };
    if ends.file(Part::Events) != "events" { write_new(dir, "events", |file| io::copy(&mut ends.part(dir, Part::Events).map_err(other)?.reader(), file).map(drop))?; }
    // The first format has no zeros behind its end.
    let events = File::options().write(true).custom_flags(libc::O_NOFOLLOW).open(dir.join("events"))?;
    events.set_len(ends.events)?;
    events.sync_all()?;
    let tip = Tip { head: checked.head.clone(), pending: vec![] };
    let head = checked.switch(dir, &tip)?;
    clear(dir)?;
    Ok(head)
}

/// Remove what only the second format has.
fn clear(dir: &Path) -> Result<()> {
    for file in fs::read_dir(dir)? {
        let path = file?.path();
        let name = path.file_name().map_or(String::new(), |name| name.to_string_lossy().into_owned());
        if name == "ends" || name == "payloads" || ["events-", "payloads-", "pack-"].iter().any(|kind| name.starts_with(kind)) { fs::remove_file(path)?; }
    }
    Ok(())
}

fn other(error: Box<dyn std::error::Error>) -> io::Error { io::Error::other(error.to_string()) }

fn write_new(dir: &Path, name: &str, write: impl FnOnce(&mut File) -> io::Result<()>) -> Result<()> {
    Ok(payload::install(&dir.join(format!("new-{}", super::fresh()?)), &dir.join(name), write)?)
}

/// The confirmed ends as they are now. Until the lock is dropped, nobody else can change them.
fn held<S: Subject>(dir: &Path) -> Result<(File, Ends)> {
    let lock = busy_lock(dir, true, PATIENT)?;
    let ends = S::ends(dir)?.ok_or("only a history in the second format can be compressed, see itl history upgrade")?;
    Ok((lock, ends.settled::<S>(dir)?))
}

/// Compress all but the newest part of a history in the second format. What
/// this repeats stays where it is until [free]. Others can go on meanwhile.
pub fn pack(dir: &Path) -> Result<Head> {
    let _alone = alone(dir)?;
    adopt(dir)?;
    compress::<Archive>(dir)
}

/// The same for any journal, without what its first format left. One at a time.
pub(super) fn pack_only<S: Subject>(dir: &Path) -> Result<Head> {
    let _alone = alone(dir)?;
    compress::<S>(dir)
}

fn compress<S: Subject>(dir: &Path) -> Result<Head> {
    let (lock, ends) = held::<S>(dir)?;
    let parts = ends.parts().iter().map(|part| ends.part(dir, *part)).collect::<Result<Vec<_>>>()?;
    drop(lock);
    let Some(packs) = pack::compress(dir, stream(dir)?, &ends.packs, &parts)? else { return Ok(ends.head) };
    reached("compressed")?;
    // Only now nobody else may write, for as long as it takes to begin two new files.
    let (_lock, now) = held::<S>(dir)?;
    if now.packs != ends.packs { return Err("the compressed parts changed meanwhile".into()); }
    Ok(now.lay_out(dir, packs)?.head)
}

/// Move the payloads that were recorded in the first format to the file for all of them, in the order of the history.
fn adopt(dir: &Path) -> Result<()> {
    drop(held::<Archive>(dir)?);
    if !fs::read_dir(dir)?.any(|file| file.is_ok_and(|file| file.file_name().to_string_lossy().starts_with("data-"))) { return Ok(()); }
    let store = Store::lock_live(dir.to_owned(), PATIENT)?.indexed()?.0;
    let (mut size, mut next) = (0, Vec::new());
    for digest in named(&store) {
        if store.payloads.place(digest)?.is_some() { continue; }
        size += payload::own(dir, digest).metadata()?.len();
        next.push(digest);
        // Others wait while this is written.
        if size >= 16 << 20 || next.len() == 2000 {
            Lookup::add_to(dir, PATIENT)?.adopt(&next)?;
            (size, next) = (0, vec![]);
        }
    }
    Lookup::add_to(dir, PATIENT)?.adopt(&next)
}

/// Remove the files whose content the packs or the file for all payloads have
/// too, once that is checked. Returns how many bytes they had.
pub fn free(dir: &Path) -> Result<u64> {
    remove::<Archive>(dir, |ends| {
        let payloads = Payloads::second(dir, ends)?;
        let repeated = repeated(dir, &payloads)?;
        at_once(8, &repeated, |digest| payloads.load(*digest).map(drop))?;
        Ok(repeated.into_iter().map(|digest| payload::own(dir, digest)).collect())
    })
}

/// The same for any journal, with `others` that it does not need.
pub(super) fn remove<S: Subject>(dir: &Path, others: impl FnOnce(&Ends) -> Result<Vec<PathBuf>>) -> Result<u64> {
    let _alone = alone(dir)?;
    // Check first, since this takes longer. What is confirmed cannot change.
    let (lock, ends) = held::<S>(dir)?;
    drop(lock);
    pack::check(dir, stream(dir)?, &ends.packs, 0)?;
    let others = others(&ends)?;

    let (_lock, now) = held::<S>(dir)?;
    if now.packs != ends.packs { return Err("the compressed parts changed meanwhile".into()); }
    // A power cut can take the last write of the ends back, and with it what they name.
    let ends = now.again(dir)?;
    let mut freed = 0;
    for path in unused::<S>(dir, &ends)?.into_iter().chain(others) {
        freed += path.metadata()?.len();
        if path.ends_with("events") { write_new(dir, "events", |file| file.write_all(&first::<S>(dir).map_err(other)?))?; } else { fs::remove_file(path)?; }
    }
    // With both locks nobody else is making one of these.
    rows::sweep(dir, None)?;
    File::open(dir)?.sync_all()?;
    Ok(freed)
}
