//! The older part of a history in the second format, compressed. Blocks of a
//! fixed size are compressed one by one and stand in packs. The name of a
//! pack is a digest of what it holds. So nobody ever changes one, damage is
//! noticed, and any copy of it is as good.
//!
//! What was one file goes on in a new one that begins where the packs end.
//! All offsets stay the same, and [super::Captured] reads over the border.
use super::{fresh, Captured, Ends, Result};
use itl_engine::{digest_hex, journal::tail, sha256};
use serde::{Deserialize, Serialize};
use std::{
    collections::{HashMap, VecDeque}, fs::{self, File}, io::{self, BufWriter, Read, Write}, os::unix::fs::{FileExt, OpenOptionsExt},
    path::{Path, PathBuf}, sync::{Arc, Mutex},
};

/// The two files of a history that grow.
#[derive(Clone, Copy, Debug, PartialEq)]
pub(super) enum Part { Events, Payloads }

pub(super) const PARTS: [Part; 2] = [Part::Events, Part::Payloads];

impl Part {
    /// What is compressed at once. To read one byte takes the time of a block. Payloads repeat each other over long
    /// distances, and with blocks of 64 KB they would take more than twice the space.
    pub const fn block(self) -> u64 {
        match self {
            Part::Events => if cfg!(test) { 1 << 10 } else { 64 << 10 },
            Part::Payloads => if cfg!(test) { 2 << 10 } else { 4 << 20 },
        }
    }

    pub fn name(self) -> &'static str { match self { Part::Events => "events", Part::Payloads => "payloads" } }
}

/// A pack, as the confirmed ends name it.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Pack {
    sha256: String,
    pub bytes: u64,
    /// How many blocks of each part this one and all before it hold.
    events: u64,
    payloads: u64,
}

impl Pack {
    pub fn name(&self) -> String { format!("pack-{}", self.sha256) }

    pub fn blocks(&self, part: Part) -> u64 { match part { Part::Events => self.events, Part::Payloads => self.payloads } }

    /// How many blocks of each part are in this one.
    fn own(&self, before: Option<&Self>) -> [u64; 2] { PARTS.map(|part| self.blocks(part) - blocks(before, part)) }

    /// The bytes that it holds, once they are read.
    fn size(&self, before: Option<&Self>) -> u64 {
        let [events, payloads] = self.own(before);
        events * Part::Events.block() + payloads * Part::Payloads.block()
    }

    /// How it begins, so that one that lost its history can still be told.
    fn header(&self, stream: &str, before: Option<&Self>) -> io::Result<Vec<u8>> {
        let (from, to) = (PARTS.map(|part| blocks(before, part)), PARTS.map(|part| self.blocks(part)));
        tail::sealed(&serde_json::to_vec(&("itl-pack/v1", stream, PARTS.map(Part::block), from, to))?)
    }
}

/// How many blocks of a part there are up to the end of this pack.
pub(super) fn blocks(last: Option<&Pack>, part: Part) -> u64 { last.map_or(0, |pack| pack.blocks(part)) }

fn damaged(name: &str, why: impl std::fmt::Display) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, format!("a compressed part of this history is damaged: {name}, {why}"))
}

/// A pack ends with its table. That says of each block where it begins and what digest it has, and then where
/// the last one ends. The name is the digest of the header and the table.
struct Open { name: String, file: File, table: Vec<u8> }

const LINE: usize = 40;

impl Open {
    fn new(dir: &Path, stream: &str, pack: &Pack, before: Option<&Pack>) -> io::Result<Self> {
        let name = pack.name();
        let file = File::options().read(true).custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK).open(dir.join(&name))?;
        let meta = file.metadata()?;
        super::check_private(&meta, false).map_err(|error| io::Error::other(error.to_string()))?;
        if meta.len() != pack.bytes { return Err(damaged(&name, format!("it has {} bytes instead of {}", meta.len(), pack.bytes))); }
        let mut table = vec![0; pack.own(before).iter().sum::<u64>() as usize * LINE + 8];
        let place = pack.bytes.saturating_sub(table.len() as u64);
        file.read_exact_at(&mut table, place)?;
        if name_of(&pack.header(stream, before)?, &table) != pack.sha256 { return Err(damaged(&name, "its table changed")); }
        Ok(Self { name, file, table })
    }

    /// A block as it stands here, with the digest that it should have.
    fn read(&self, index: u64) -> io::Result<(Vec<u8>, [u8; 32])> {
        let line = &self.table[index as usize * LINE..][..LINE + 8];
        let place = |at: usize| u64::from_le_bytes(line[at..at + 8].try_into().unwrap());
        let mut packed = vec![0; (place(LINE) - place(0)) as usize];
        self.file.read_exact_at(&mut packed, place(0))?;
        Ok((packed, line[8..LINE].try_into().unwrap()))
    }

    fn checked(&self, index: u64) -> io::Result<Vec<u8>> {
        let (packed, digest) = self.read(index)?;
        if sha256(&packed) != digest { return Err(damaged(&self.name, format!("block {index} changed"))); }
        Ok(packed)
    }
}

fn name_of(header: &[u8], table: &[u8]) -> String { digest_hex(sha256(&[header, table].concat())) }

/// How many blocks a reader remembers.
const RECENT: usize = 4;

/// The packs of a history, for one of its parts. Nothing is opened before
/// somebody reads there.
pub(super) struct Packs {
    dir: PathBuf,
    stream: String,
    part: Part,
    #[allow(clippy::type_complexity)]
    open: Mutex<(Vec<Pack>, HashMap<String, Arc<Open>>)>,
    recent: Mutex<VecDeque<(u64, Arc<Vec<u8>>)>>,
}

impl Packs {
    pub fn new(dir: &Path, stream: &str, part: Part, packs: &[Pack]) -> Self {
        Self { dir: dir.to_owned(), stream: stream.to_owned(), part, open: Mutex::new((packs.to_vec(), HashMap::new())), recent: Mutex::default() }
    }

    pub fn read_at(&self, buf: &mut [u8], offset: u64) -> io::Result<usize> {
        let (block, from) = (self.block(offset / self.part.block())?, (offset % self.part.block()) as usize);
        let n = buf.len().min(block.len() - from);
        buf[..n].copy_from_slice(&block[from..from + n]);
        Ok(n)
    }

    fn block(&self, number: u64) -> io::Result<Arc<Vec<u8>>> {
        if let Some((_, block)) = self.recent.lock().unwrap().iter().find(|(n, _)| *n == number) { return Ok(block.clone()); }
        let (pack, index) = self.find(number)?;
        // Each block also has a checksum of its content, which takes less time than the digest.
        let block = zstd::bulk::decompress(&pack.read(index)?.0, self.part.block() as usize)
            .map_err(|error| damaged(&pack.name, format!("block {index}: {error}")))?;
        if block.len() as u64 != self.part.block() { return Err(damaged(&pack.name, format!("block {index} is too short"))); }
        let block = Arc::new(block);
        let mut recent = self.recent.lock().unwrap();
        recent.push_back((number, block.clone()));
        if recent.len() > RECENT { recent.pop_front(); }
        Ok(block)
    }

    /// The pack that has a block, and which one it is there.
    fn find(&self, number: u64) -> io::Result<(Arc<Open>, u64)> {
        let mut open = self.open.lock().unwrap();
        let (packs, files) = &mut *open;
        for again in [true, false] {
            let at = packs.partition_point(|pack| pack.blocks(self.part) <= number);
            let Some(pack) = packs.get(at) else { break };
            let before = at.checked_sub(1).map(|at| &packs[at]);
            let index = number - blocks(before, self.part) + if self.part == Part::Payloads { pack.own(before)[0] } else { 0 };
            if let Some(file) = files.get(&pack.sha256) { return Ok((file.clone(), index)); }
            match Open::new(&self.dir, &self.stream, pack, before) {
                Ok(file) => return Ok((files.entry(pack.sha256.clone()).or_insert(Arc::new(file)).clone(), index)),
                // When packs were put together since, another one has the same block.
                Err(error) if again && error.kind() == io::ErrorKind::NotFound =>
                    *packs = Ends::load(&self.dir).map_err(|error| io::Error::other(error.to_string()))?.packs,
                Err(error) if error.kind() == io::ErrorKind::NotFound => return Err(damaged(&pack.name(), "it is not there")),
                Err(error) => return Err(error),
            }
        }
        Err(damaged("the packs", format!("none has block {number} of the {}", self.part.name())))
    }
}

/// Several threads make things that are then taken one by one, in order.
fn in_order<T: Send>(count: u64, make: impl Fn(u64) -> io::Result<T> + Sync, mut take: impl FnMut(T) -> io::Result<()>) -> io::Result<()> {
    let threads = std::thread::available_parallelism().map_or(4, |n| n.get().min(8)) as u64;
    for first in (0..count).step_by(threads as usize) {
        let made: Vec<_> = std::thread::scope(|scope| {
            let make = &make;
            let threads: Vec<_> = (first..count.min(first + threads)).map(|n| scope.spawn(move || make(n))).collect();
            threads.into_iter().map(|thread| thread.join().expect("a thread does not panic")).collect()
        });
        for one in made { take(one?)?; }
    }
    Ok(())
}

/// Read all of the packs from the one at `first` on, and see that nothing in them changed.
pub(super) fn check(dir: &Path, stream: &str, packs: &[Pack], first: usize) -> Result<()> {
    for (at, pack) in packs.iter().enumerate().skip(first) {
        let before = at.checked_sub(1).map(|at| &packs[at]);
        let open = Open::new(dir, stream, pack, before)?;
        in_order(pack.own(before).iter().sum(), |index| open.checked(index).map(drop), Ok)?;
        let (header, mut begins) = (pack.header(stream, before)?, vec![]);
        (&open.file).take(header.len() as u64).read_to_end(&mut begins)?;
        if begins != header { return Err(damaged(&open.name, "its header changed").into()); }
    }
    Ok(())
}

/// Pack all whole blocks of a history that no pack has yet. Returns the packs
/// that it has then, or none if there is nothing to do. This needs no lock:
/// what is confirmed never changes, and nobody uses a pack before the ends
/// name it.
pub(super) fn compress(dir: &Path, stream: &str, packs: &[Pack], parts: &[Captured]) -> Result<Option<Vec<Pack>>> {
    let have = PARTS.map(|part| blocks(packs.last(), part));
    let to = PARTS.map(|part| parts.get(part as usize).map_or(0, |file| file.length / part.block()));
    if to == have { return Ok(None); }
    let mut new = Pack { sha256: String::new(), bytes: 0, events: to[0], payloads: to[1] };
    // Take in those before that are not much larger. So there are never many, and a block is copied only a few times.
    let mut kept = packs.to_vec();
    while let Some((last, before)) = kept.split_last() {
        if last.size(before.last()) > 3 * new.size(Some(last)) { break; }
        kept.pop();
    }
    let from = PARTS.map(|part| blocks(kept.last(), part));

    let (temp, header) = (dir.join(format!("new-{}", fresh()?)), new.header(stream, kept.last())?);
    let write = |file: File| -> io::Result<(String, u64)> {
        let (mut file, mut end, mut table) = (BufWriter::with_capacity(1 << 20, file), header.len() as u64, vec![]);
        file.write_all(&header)?;
        for part in PARTS {
            let (i, older) = (part as usize, Packs::new(dir, stream, part, packs));
            let make = |n| {
                let number = from[i] + n;
                let packed = if number < have[i] {
                    let (pack, index) = older.find(number)?;
                    pack.checked(index)?
                } else {
                    let mut compressor = zstd::bulk::Compressor::new(3)?;
                    compressor.include_checksum(true)?;
                    compressor.window_log(part.block().ilog2())?;
                    compressor.compress(&raw(&parts[i], part, number)?)?
                };
                let digest = sha256(&packed);
                Ok((packed, digest))
            };
            in_order(to[i] - from[i], make, |(packed, digest)| {
                table.extend(end.to_le_bytes());
                table.extend(digest);
                end += packed.len() as u64;
                file.write_all(&packed)
            })?;
        }
        table.extend(end.to_le_bytes());
        file.write_all(&table)?;
        file.into_inner().map_err(|error| error.into_error())?.sync_all()?;
        Ok((name_of(&header, &table), end + table.len() as u64))
    };
    let written = File::options().write(true).create_new(true).mode(0o600).open(&temp).and_then(write);
    let _remove = Temporary(&temp);
    (new.sha256, new.bytes) = written?;
    fs::rename(&temp, dir.join(new.name()))?;
    kept.push(new);
    // Now read it as everybody will, and compare.
    check(dir, stream, &kept, kept.len() - 1)?;
    for part in PARTS {
        let (i, packs) = (part as usize, Packs::new(dir, stream, part, &kept));
        let same = |n| {
            let number = from[i] + n;
            if *packs.block(number)? == raw(&parts[i], part, number)? { Ok(()) } else { Err(damaged("the new pack", "it differs from the history")) }
        };
        in_order(to[i] - from[i], same, Ok)?;
    }
    Ok(Some(kept))
}

struct Temporary<'a>(&'a Path);

impl Drop for Temporary<'_> {
    fn drop(&mut self) { let _ = fs::remove_file(self.0); }
}

fn raw(source: &Captured, part: Part, number: u64) -> io::Result<Vec<u8>> {
    let mut block = vec![0; part.block() as usize];
    source.reader_at(number * part.block()).read_exact(&mut block)?;
    Ok(block)
}

#[cfg(test)]
mod tests;
