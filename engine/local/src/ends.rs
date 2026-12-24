//! The second format of a journal. `payloads` holds what the first format of
//! a checkout's history keeps in a file for each payload, and the small file
//! `ends` says how far that and `events` are confirmed. A write adds to both,
//! syncs them at the same time, and then writes and syncs one of the two slots
//! in `ends`. The journal that all checkouts share has no payloads.
//!
//! What lies behind the ends was never confirmed. A writer stopped before it
//! came that far, or a power cut took its slot. The next writer keeps all
//! whole groups there, since only the slot can be missing, and cuts the rest.
use super::{pack::{self, Pack, Packs, Part, PARTS}, past::{known, stream, Subject}, payload::Payloads, private, reached, rows, Captured, Result};
use itl_engine::journal::{tail::{self, Groups}, Head};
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
    /// None have a file if this is zero, since it begins with a header.
    #[serde(default, skip_serializing_if = "none")]
    pub payloads: u64,
    /// The older part of both files, compressed. The files go on where these end.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub packs: Vec<Pack>,
    /// The other slot is damaged. Mostly this is a write that nobody was told
    /// of, but only the content behind the ends can say what it was.
    #[serde(skip)]
    pub torn: bool,
}

fn none(n: &u64) -> bool { *n == 0 }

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

    /// Begin the second format at the end of `events`, with the header of the
    /// file for all payloads if there can be any.
    pub fn begin(dir: &Path, head: Head, events: u64, payloads: Option<Vec<u8>>) -> Result<Self> {
        let ends = Self { turn: 0, head, events, payloads: payloads.as_ref().map_or(0, |header| header.len() as u64), packs: vec![], torn: false };
        if let Some(header) = payloads { new(dir, "payloads", &header)?; }
        ends.place(dir)?;
        Ok(ends)
    }

    /// Put these into a folder that has none. Both slots say the same, so
    /// that one of them is whole whatever becomes of the next two writes.
    fn place(&self, dir: &Path) -> Result<()> { Ok(new(dir, "ends", &self.slot()?.repeat(2))?) }

    /// The files that this journal has.
    pub fn parts(&self) -> &'static [Part] { if self.payloads == 0 { &PARTS[..1] } else { &PARTS } }

    #[cfg(test)]
    pub fn turns(&self) -> u64 { self.turn }

    fn end(&self, part: Part) -> u64 { match part { Part::Events => self.events, Part::Payloads => self.payloads } }

    /// Where the file for the newer part of `events` or `payloads` begins.
    pub fn begin_of(&self, part: Part) -> u64 { pack::blocks(self.packs.last(), part) * part.block() }

    /// The name of that file.
    pub fn file(&self, part: Part) -> String {
        match self.begin_of(part) { 0 => part.name().into(), begin => format!("{}-{begin}", part.name()) }
    }

    /// One of the two, as far as the file goes.
    fn all(&self, dir: &Path, part: Part) -> Result<Captured> {
        let file = Captured::open(&dir.join(self.file(part)), self.head.clone())?;
        if self.packs.is_empty() { return Ok(file); }
        let (packs, begin) = (Packs::new(dir, stream(dir)?, part, &self.packs), self.begin_of(part));
        Ok(Captured { length: begin + file.length, older: Some((packs, begin)), ..file })
    }

    /// One of the two, as far as it is confirmed.
    pub fn part(&self, dir: &Path, part: Part) -> Result<Captured> {
        let all = self.all(dir, part)?;
        if all.length < self.end(part) { return Err(Missing.into()); }
        Ok(Captured { length: self.end(part), ..all })
    }

    /// Finish a copy of the journal whose other files are there already.
    pub fn copy(&self, dir: &Path) -> Result<()> {
        self.place(dir)?;
        if self.file(Part::Events) != "events" { new(dir, "events", &[])?; }
        Ok(())
    }

    /// Go on with these packs. The files that are no longer needed stay.
    pub fn lay_out(&self, dir: &Path, packs: Vec<Pack>) -> Result<Self> {
        let next = Self { turn: self.turn + 1, packs, torn: false, ..self.clone() };
        for &part in self.parts() {
            if next.file(part) == self.file(part) { continue; }
            let path = dir.join(next.file(part));
            // Left by one that was interrupted.
            if private(&path, false)? { fs::remove_file(&path)?; }
            let mut file = File::options().write(true).create_new(true).mode(0o600).open(&path)?;
            io::copy(&mut self.part(dir, part)?.reader_at(next.begin_of(part)), &mut file)?;
            file.sync_all()?;
        }
        File::open(dir)?.sync_all()?;
        reached("laid out")?;
        next.save(dir)?;
        reached("half")?;
        next.again(dir)
    }

    /// Say the same in the other slot too. From then on nothing needs what an earlier one named.
    pub fn again(&self, dir: &Path) -> Result<Self> {
        let next = Self { turn: self.turn + 1, ..self.clone() };
        next.save(dir)?;
        reached("confirmed")?;
        Ok(next)
    }

    fn slot(&self) -> Result<Vec<u8>> {
        let mut slot = rows::seal(self)?;
        if slot.len() > SLOT { return Err("the confirmed ends do not fit in their slot".into()); }
        slot.resize(SLOT, 0);
        Ok(slot)
    }

    fn save(&self, dir: &Path) -> Result<()> {
        let file = open(dir, "ends")?;
        file.write_all_at(&self.slot()?, SLOT as u64 * (self.turn % 2))?;
        Ok(file.sync_data()?)
    }

    /// Add groups and the payloads that they brought. They are confirmed once
    /// this returns.
    pub fn commit(&self, dir: &Path, groups: &[u8], payloads: &[u8], head: &Head) -> Result<Self> {
        let next = Self {
            turn: self.turn + 1, head: head.clone(), torn: false, packs: self.packs.clone(),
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
        let put = |part: Part, bytes: &[u8]| -> Result<File> {
            let file = open(dir, &self.file(part))?;
            file.write_all_at(bytes, self.end(part) - self.begin_of(part))?;
            Ok(file)
        };
        let other = if payloads.is_empty() { None } else { Some(put(Part::Payloads, payloads)?) };
        let one = put(Part::Events, groups)?;
        // Two syncs at the same time take little longer than one.
        std::thread::scope(|scope| {
            let other = other.as_ref().map(|other| scope.spawn(|| other.sync_data()));
            let one = one.sync_data();
            other.map_or(Ok(()), |other| other.join().expect("a sync does not panic")).and(one)
        })?;
        Ok(())
    }

    /// Whether there is more in the files than was confirmed.
    pub fn unsettled(&self, dir: &Path) -> Result<bool> {
        let mut more = false;
        for &part in self.parts() {
            let size = self.begin_of(part) + dir.join(self.file(part)).symlink_metadata()?.len();
            if size < self.end(part) { return Err(Missing.into()); }
            more |= size > self.end(part);
        }
        Ok(more)
    }

    /// The same for a writer, who first settles what one that has stopped left behind the ends.
    pub fn settled<S: Subject>(self, dir: &Path) -> Result<Self> { if self.unsettled(dir)? { self.settle::<S>(dir) } else { Ok(self) } }

    fn settle<S: Subject>(self, dir: &Path) -> Result<Self> {
        let files = self.parts().iter().map(|part| Ok((*part, self.all(dir, *part)?))).collect::<Result<Vec<_>>>()?;
        // The payloads behind the end, and where each of them ends.
        let (mut blobs, mut at, mut held) = (HashMap::new(), self.payloads, None);
        if let Some((_, payloads)) = files.get(Part::Payloads as usize) {
            let mut rest = BufReader::new(payloads.reader_at(at));
            while let Some((bytes, sha256)) = whole(tail::unsealed(&mut rest))?.flatten() {
                at += tail::AROUND + bytes.len() as u64;
                blobs.insert(sha256, at);
            }
            held = Some(Payloads::second(dir, &self)?);
        }
        let mut kept = Self { turn: self.turn + 1, torn: false, ..self.clone() };
        'groups: for group in Groups::after(self.head.clone(), self.events, S::RULE, BufReader::new(files[0].1.reader_at(self.events))) {
            let Some(group) = whole(group)? else { break };
            let mut end = kept.payloads;
            for digest in S::named(&group.events) {
                match (blobs.get(&itl_engine::digest_hex(digest)), &held) {
                    (Some(at), _) => end = end.max(*at),
                    (None, Some(held)) if held.holds(digest)? => {}
                    _ => break 'groups,
                }
            }
            (kept.head, kept.events, kept.payloads) = (group.head, group.end, end);
        }
        // The last head that the rows have seen was confirmed.
        if known::<S>(dir).is_some_and(|known| known.next > kept.head.next) { return Err(Missing.into()); }
        // Write it again. If a sync failed, Linux has told only the first writer, and takes the data for saved.
        for (part, file) in files.into_iter().rev() {
            let (from, to, begin) = (self.end(part), kept.end(part), self.begin_of(part));
            let mut bytes = vec![0; (to - from) as usize];
            file.reader_at(from).read_exact(&mut bytes)?;
            let file = open(dir, &self.file(part))?;
            file.set_len(to - begin)?;
            file.write_all_at(&bytes, from - begin)?;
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

/// A new file with this content.
pub(super) fn new(dir: &Path, name: &str, content: &[u8]) -> io::Result<()> {
    let file = File::options().write(true).create_new(true).mode(0o600).open(dir.join(name))?;
    file.write_all_at(content, 0)?;
    file.sync_all()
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
