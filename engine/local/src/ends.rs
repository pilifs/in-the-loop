//! The second format of a checkout's history. `payloads` holds what the first
//! format keeps in a file for each payload, and the small file `ends` says how
//! far that and `events` are confirmed. A write adds to both, syncs them at
//! the same time, and then writes and syncs one of the two slots in `ends`.
//!
//! What lies behind the ends was never confirmed. A writer stopped before it
//! came that far, or a power cut took its slot. The next writer keeps all
//! whole groups there, since only the slot can be missing, and cuts the rest.
use super::{payload::{self, Payloads}, private, reached, rows, Captured, Result};
use itl_engine::journal::{tail::{self, Groups}, Head};
use itl_standard::Archive;
use serde::{Deserialize, Serialize};
use std::{collections::HashMap, fs::{self, File}, io::{self, BufReader, Read}, os::unix::fs::{FileExt, OpenOptionsExt}, path::Path};

/// Slots are blocks of their own, so that a torn write of one cannot reach the
/// other.
const SLOT: usize = 4096;

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Ends {
    /// Goes up with each write. Even and odd ones have a slot each. At 0
    /// nobody knows if the name of the tip that began this format is synced.
    turn: u64,
    pub head: Head,
    pub events: u64,
    pub payloads: u64,
    /// The other slot is damaged. Mostly this is a write that nobody was told
    /// of, but only the content behind the ends can say what it was.
    #[serde(skip)]
    pub torn: bool,
}

/// Something was confirmed and is not there. Nothing may be written before a
/// person has seen that.
#[derive(Debug)]
pub(super) struct Missing;

impl std::fmt::Display for Missing {
    fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result { f.write_str("recorded events are missing at the end of this history") }
}

impl std::error::Error for Missing {}

fn open(dir: &Path, name: &str) -> Result<File> {
    let file = File::options().read(true).write(true).custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK).open(dir.join(name))?;
    super::check_private(&file.metadata()?, false)?;
    Ok(file)
}

impl Ends {
    pub fn load(dir: &Path) -> Result<Self> {
        let path = dir.join("ends");
        if !private(&path, false)? { return Err("missing file of confirmed ends".into()); }
        let (bytes, mut torn) = (fs::read(path)?, false);
        let newest = bytes.chunks(SLOT).filter_map(|slot| {
            // One that was never used is empty.
            let end = slot.iter().rposition(|byte| *byte != 0)? + 1;
            let ends = rows::unseal::<Self>(&slot[..end]).ok();
            torn |= ends.is_none();
            ends
        }).max_by_key(|ends| ends.turn);
        Ok(Self { torn, ..newest.ok_or("damaged file of confirmed ends")? })
    }

    /// Begin the second format at the end of a history. Nothing uses the new
    /// files before the tip says so.
    pub fn begin(dir: &Path, stream: &str, head: Head, events: u64) -> Result<Self> {
        let header = payload::header(stream)?;
        let ends = Self { turn: 0, head, events, payloads: header.len() as u64, torn: false };
        for (name, content) in [("payloads", header), ("ends", vec![0; 2 * SLOT])] {
            let path = dir.join(name);
            // Left by one that was interrupted, or by a history that went back to the first format.
            if private(&path, false)? { fs::remove_file(&path)?; }
            let file = File::options().write(true).create_new(true).mode(0o600).open(&path)?;
            file.write_all_at(&content, 0)?;
            file.sync_all()?;
        }
        ends.save(dir)?;
        Ok(ends)
    }

    #[cfg(test)]
    pub fn turns(&self) -> u64 { self.turn }

    fn save(&self, dir: &Path) -> Result<()> {
        let mut slot = rows::seal(self)?;
        if slot.len() > SLOT { return Err("the confirmed ends do not fit in their slot".into()); }
        slot.resize(SLOT, 0);
        let file = open(dir, "ends")?;
        file.write_all_at(&slot, SLOT as u64 * (self.turn % 2))?;
        Ok(file.sync_data()?)
    }

    /// Add groups and the payloads that they brought. They are confirmed once
    /// this returns.
    pub fn commit(&self, dir: &Path, groups: &[u8], payloads: &[u8], head: &Head) -> Result<Self> {
        let next = Self {
            turn: self.turn + 1, head: head.clone(), torn: false,
            events: self.events + groups.len() as u64, payloads: self.payloads + payloads.len() as u64,
        };
        self.write(dir, groups, payloads)?;
        if self.turn == 0 { File::open(dir)?.sync_all()?; }
        reached("written")?;
        next.save(dir)?;
        reached("confirmed")?;
        Ok(next)
    }

    fn write(&self, dir: &Path, groups: &[u8], payloads: &[u8]) -> Result<()> {
        let (one, other) = (open(dir, "events")?, open(dir, "payloads")?);
        other.write_all_at(payloads, self.payloads)?;
        one.write_all_at(groups, self.events)?;
        // Two syncs at the same time take little longer than one.
        std::thread::scope(|scope| {
            let other = (!payloads.is_empty()).then(|| scope.spawn(|| other.sync_data()));
            let one = one.sync_data();
            other.map_or(Ok(()), |other| other.join().expect("a sync does not panic")).and(one)
        })?;
        Ok(())
    }

    /// Whether there is more in the files than was confirmed.
    pub fn unsettled(&self, dir: &Path) -> Result<bool> {
        let size = |name| Ok::<_, std::io::Error>(dir.join(name).symlink_metadata()?.len());
        let (events, payloads) = (size("events")?, size("payloads")?);
        if events < self.events || payloads < self.payloads { return Err(Missing.into()); }
        Ok((events, payloads) != (self.events, self.payloads))
    }

    /// Settle what a writer left that has stopped. `known` is the last head
    /// that the rows have seen, which was confirmed.
    pub fn settle(self, dir: &Path, known: Option<Head>) -> Result<Self> {
        let journal = Captured::open(&dir.join("events"), self.head.clone())?;
        let payloads = Captured::open(&dir.join("payloads"), self.head.clone())?;
        let held = Payloads::second(dir, &self)?;
        // The payloads behind the end, and where each of them ends.
        let (mut blobs, mut at) = (HashMap::new(), self.payloads);
        let mut rest = BufReader::new(payloads.reader_at(at));
        while let Some((bytes, sha256)) = whole(tail::unsealed(&mut rest))?.flatten() {
            at += tail::AROUND + bytes.len() as u64;
            blobs.insert(sha256, at);
        }
        let mut kept = Self { turn: self.turn + 1, torn: false, ..self.clone() };
        'groups: for group in Groups::after(self.head.clone(), self.events, Archive, BufReader::new(journal.reader_at(self.events))) {
            let Some(group) = whole(group)? else { break };
            let mut end = kept.payloads;
            for digest in payload::named(&group.events) {
                match blobs.get(&itl_engine::digest_hex(digest)) {
                    Some(at) => end = end.max(*at),
                    None if held.holds(digest)? => {}
                    None => break 'groups,
                }
            }
            (kept.head, kept.events, kept.payloads) = (group.head, group.end, end);
        }
        if known.is_some_and(|known| known.next > kept.head.next) { return Err(Missing.into()); }
        // Write it again. If a sync failed, Linux has told only the first writer, and takes the data for saved.
        for (name, file, from, to) in [("payloads", payloads, self.payloads, kept.payloads), ("events", journal, self.events, kept.events)] {
            let mut bytes = vec![0; (to - from) as usize];
            file.reader_at(from).read_exact(&mut bytes)?;
            let file = open(dir, name)?;
            file.set_len(to)?;
            file.write_all_at(&bytes, from)?;
            file.sync_all()?;
        }
        if self.turn == 0 { File::open(dir)?.sync_all()?; }
        reached("written")?;
        if kept.events == self.events { return Ok(self); }
        kept.save(dir)?;
        reached("confirmed")?;
        Ok(kept)
    }
}

/// None for what a stopped writer or a power cut can leave. A disk that fails
/// is another matter and must not make anyone cut the history.
fn whole<T>(read: io::Result<T>) -> io::Result<Option<T>> {
    match read {
        Err(e) if matches!(e.kind(), io::ErrorKind::InvalidData | io::ErrorKind::UnexpectedEof) => Ok(None),
        read => read.map(Some),
    }
}

#[cfg(test)]
mod tests;
