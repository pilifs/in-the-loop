//! The second format of a journal. `payloads` holds what the first format of
//! a checkout's history keeps in a file for each payload, and the small file
//! `ends` says how far that and `events` are confirmed. A write adds to both
//! and waits until they are on the disk. Then it fills one of the two slots in
//! `ends`. The journal that all checkouts share has no payloads.
//!
//! **Each write waits for the disk once.** It does not wait for its own slot.
//! The next write syncs that together with its content, before it fills the
//! other one. So one of the two is on the disk at any time, and leads to
//! everything that was confirmed. Zeros are written ahead, so that a small
//! write changes no size and the file system has nothing else to save.
//!
//! What lies behind the ends was never confirmed, or a power cut took its
//! slot. The next writer keeps all whole groups there, and cuts the rest.
use super::{pack::{self, Pack, Packs, Part, PARTS}, past::{known, stream, Subject}, payload::Payloads, private, reached, rows, Captured, Result};
use itl_engine::journal::{tail::{self, Groups}, Head};
use serde::{Deserialize, Serialize};
use std::{collections::HashMap, fs::{self, File}, io::{self, BufReader, Read}, os::unix::fs::{FileExt, OpenOptionsExt}, path::Path};

/// Slots are blocks of their own, so that a torn write of one cannot reach the
/// other.
const SLOT: usize = 4096;

/// How many zeros to write ahead, which grows with the file. A large write
/// does without, since it would only take longer.
const AHEAD: std::ops::RangeInclusive<u64> = if cfg!(test) { 1000..=1000 } else { 64 << 10..=1 << 20 };
const SMALL: usize = 16 << 10;
/// Parts that are not so large are written together.
const LARGE: usize = 128 << 10;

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
        let (all, end) = (self.all(dir, part)?, self.end(part));
        if all.length < end { return Err(Missing.into()); }
        // Everything ends with a digest, so a zero there is one that was written ahead.
        let mut last = [1];
        if end > self.begin_of(part) { all.file.read_exact_at(&mut last, end - self.begin_of(part) - 1)?; }
        if last == [0] { return Err(Missing.into()); }
        Ok(Captured { length: end, ..all })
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
        next.save(self, dir)?;
        reached("half")?;
        next.again(dir)
    }

    /// Say the same in the other slot too. From then on nothing needs what an earlier one named.
    pub fn again(&self, dir: &Path) -> Result<Self> {
        let next = Self { turn: self.turn + 1, ..self.clone() };
        next.save(self, dir)?;
        reached("confirmed")?;
        Ok(next)
    }

    fn slot(&self) -> Result<Vec<u8>> {
        let mut slot = rows::seal(self)?;
        if slot.len() > SLOT { return Err("the confirmed ends do not fit in their slot".into()); }
        slot.resize(SLOT, 0);
        Ok(slot)
    }

    /// Fill the slot of this turn. The other one has to be on the disk, so sync the file first.
    fn put(&self, ends: &File) -> Result<()> { Ok(ends.write_all_at(&self.slot()?, SLOT as u64 * (self.turn % 2))?) }

    /// Fill the slot of this turn once more, for the next sync. If an earlier one failed, Linux has told only whoever
    /// waited for it, and takes the slot for saved. Beside a damaged one it came from the disk, and is the only one there.
    fn keep(&self, ends: &File) -> Result<()> { if self.torn { Ok(()) } else { self.put(ends) } }

    /// Let this count from now on, instead of the ends `before`.
    fn save(&self, before: &Self, dir: &Path) -> Result<()> {
        let ends = open(dir, "ends")?;
        before.keep(&ends)?;
        ends.sync_data()?;
        self.put(&ends)?;
        Ok(ends.sync_data()?)
    }

    /// Add groups and the payloads that they brought. They are confirmed once
    /// this returns.
    pub fn commit(&self, dir: &Path, groups: &[&[u8]], payloads: &[&[u8]], head: &Head) -> Result<Self> {
        let next = Self {
            turn: self.turn + 1, head: head.clone(), torn: false, packs: self.packs.clone(),
            events: self.events + size(groups), payloads: self.payloads + size(payloads),
        };
        let ends = open(dir, "ends")?;
        self.keep(&ends)?;
        let mut others = vec![&ends];
        let files = [(Part::Payloads, payloads), (Part::Events, groups)].into_iter().filter(|(_, all)| size(all) > 0)
            .map(|(part, all)| self.write(dir, part, all)).collect::<Result<Vec<_>>>()?;
        others.extend(&files);
        // The slot of the write before goes with them. Several syncs at the same time take little longer than one.
        std::thread::scope(|scope| {
            let last = others.pop();
            let others: Vec<_> = others.into_iter().map(|file| scope.spawn(|| file.sync_data())).collect();
            let last = last.map_or(Ok(()), File::sync_data);
            others.into_iter().map(|other| other.join().expect("a sync does not panic")).fold(last, io::Result::and)
        })?;
        reached("written")?;
        next.put(&ends)?;
        reached("confirmed")?;
        Ok(next)
    }

    /// Write all of this behind the end of one of the two, without a sync.
    fn write(&self, dir: &Path, part: Part, all: &[&[u8]]) -> Result<File> {
        let (file, mut at) = (open(dir, &self.file(part))?, self.end(part) - self.begin_of(part));
        let (size, mut some) = (size(all), Vec::new());
        let ahead = if size <= SMALL as u64 && at + size > file.metadata()?.len() { (at / 8).clamp(*AHEAD.start(), *AHEAD.end()) } else { 0 };
        for bytes in all {
            if some.len() + bytes.len() > LARGE {
                file.write_all_at(&some, at)?;
                at += some.len() as u64;
                some.clear();
            }
            if bytes.len() > LARGE { file.write_all_at(bytes, at)?; at += bytes.len() as u64; } else { some.extend_from_slice(bytes); }
        }
        let content = some.len();
        some.resize(content + ahead as usize, 0);
        // On a full disk there can be room for the content and not for the zeros.
        file.write_all_at(&some, at).or_else(|error| if ahead > 0 { file.write_all_at(&some[..content], at) } else { Err(error) })?;
        Ok(file)
    }

    /// Whether there is more in the files than was confirmed.
    pub fn unsettled(&self, dir: &Path) -> Result<bool> {
        let mut more = false;
        for &part in self.parts() { more |= self.part(dir, part)?.goes_on()?; }
        Ok(more)
    }

    /// The same for a writer, who first settles what one that has stopped left behind the ends. A damaged slot gets
    /// replaced too, and then the rows have to agree that nothing is missing.
    pub fn settled<S: Subject>(self, dir: &Path) -> Result<Self> {
        // If the old tip came back after a power cut, what this one writes would look like damage. So save the new name first.
        if self.turn == 0 { File::open(dir)?.sync_all()?; }
        if self.torn || self.unsettled(dir)? { self.settle::<S>(dir) } else { Ok(self) }
    }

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
        reached("written")?;
        if kept.events == self.events && !self.torn { return Ok(self); }
        kept.save(&self, dir)?;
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

fn size(all: &[&[u8]]) -> u64 { all.iter().map(|bytes| bytes.len() as u64).sum() }

/// None for what a stopped writer or a power cut can leave. A disk that fails
/// is another matter and must not make anyone cut the history.
fn whole<T>(read: io::Result<T>) -> io::Result<Option<T>> {
    match read {
        Err(e) if matches!(e.kind(), io::ErrorKind::InvalidData | io::ErrorKind::UnexpectedEof) => Ok(None),
        read => read.map(Some),
    }
}

#[cfg(test)]
pub(crate) mod tests;
