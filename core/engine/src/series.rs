//! Lossless transfer of related byte streams. Every complete entry is an
//! immutable cut. A run addresses only literal blocks, so restoring a late
//! entry never involves expanding or trusting a preceding member.
//!
//! Keep the SHA-256 of the entire series independently. [Series::open]
//! checks that pin and all framing. [Series::restore] also checks the
//! requested member. [Series::audit] checks every recorded digest under
//! an explicit work budget. None of these checks authenticates an issuer.
use super::{digest::Sha256, sha256};
use std::collections::HashMap;

const MAGIC: &[u8] = b"ITLSER01";
const RUN: u32 = 1 << 31;
const MIN: usize = 512;
const MAX: usize = 8192;
pub const MAX_ENTRIES: usize = 65_536;
pub const MAX_BYTES: usize = 256 << 20;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Error {
    Pin,
    Format,
    Limit,
    Missing,
    Member(usize),
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Entry {
    pub sha256: [u8; 32],
    pub bytes: usize,
    /// Exclusive end of this cut in the series, including its header.
    pub end: usize,
}

#[derive(Clone, Copy, Debug)]
struct Run {
    first: u32,
    count: u32,
}

impl Run {
    fn write(self, out: &mut Vec<u8>) {
        out.extend((self.count | RUN).to_le_bytes());
        out.extend(self.first.to_le_bytes());
    }

    fn end(self) -> u32 {
        // A validated dictionary has at most 2^31 - 1 entries.
        self.first + self.count
    }
}

fn add(runs: &mut Vec<Run>, run: Run) {
    if let Some(prior) = runs.last_mut() {
        if prior.end() == run.first {
            prior.count += run.count;
            return;
        }
    }
    runs.push(run);
}

// Content-defined cuts let a later member resynchronise after an insert.
// The rolling value forgets a byte after 32 shifts. It is only a boundary
// hint. The dictionary compares complete bytes, even on hash collisions.
const GEAR: [u32; 256] = {
    let mut table = [0; 256];
    let mut x = 0x739a_d325u32;
    let mut i = 0;
    while i < 256 {
        x ^= x << 13;
        x ^= x >> 17;
        x ^= x << 5;
        table[i] = x;
        i += 1;
    }
    table
};

fn cut(bytes: &[u8]) -> usize {
    let n = bytes.len().min(MAX);
    if n <= MIN {
        return n;
    }
    let mut rolling = 0u32;
    for (i, &byte) in bytes[MIN - 32..n].iter().enumerate() {
        rolling = (rolling << 1).wrapping_add(GEAR[byte as usize]);
        if i >= 31 && rolling & 2047 == 0 {
            return MIN - 31 + i;
        }
    }
    n
}

/// Append whole versions or advance the most recent version by one
/// suffix. Store the returned fragments in order. The first includes
/// the magic. If a fragment is lost, resume from the last pinned series.
#[derive(Default)]
pub struct Writer {
    ids: HashMap<Box<[u8]>, u32>,
    blocks: u32,
    count: usize,
    offset: usize,
    runs: Vec<Run>,
    length: usize,
    hash: Sha256,
}

impl Writer {
    /// Encode a new version. No ancestry is asserted.
    pub fn push(&mut self, bytes: &[u8]) -> Result<(Entry, Vec<u8>), Error> {
        self.write(bytes, false)
    }

    /// Record the last version followed by these exact new bytes. The
    /// first version starts empty. Process only the suffix and the earlier
    /// run descriptors, preserving the original whole-file SHA-256.
    pub fn advance(&mut self, suffix: &[u8]) -> Result<(Entry, Vec<u8>), Error> {
        self.write(suffix, true)
    }

    fn write(&mut self, mut bytes: &[u8], extend: bool) -> Result<(Entry, Vec<u8>), Error> {
        let prior = if extend { self.length } else { 0 };
        // Bound all counters before installing the first new block.
        if self.count == MAX_ENTRIES || bytes.len() > MAX_BYTES - prior
            || self.blocks >= RUN - bytes.len().div_ceil(MIN) as u32
            || self.offset.checked_add(48 + (prior + bytes.len()) * 8).is_none()
        {
            return Err(Error::Limit);
        }
        if !extend {
            self.hash = Sha256::default();
            self.runs.clear();
        }
        self.length = prior + bytes.len();
        self.hash.update(bytes);
        let pin = self.hash.finish();
        let mut out = Vec::new();
        if self.count == 0 {
            out.extend(MAGIC);
        }
        out.extend(pin);
        out.extend((self.length as u64).to_le_bytes());

        // Earlier literals now form runs of references. Write a run only
        // when it can no longer grow, or a literal must follow it.
        let mut emitted = 0;
        while !bytes.is_empty() {
            let (piece, rest) = bytes.split_at(cut(bytes));
            bytes = rest;
            let known = self.ids.get(piece).copied();
            // A stream stores its new bytes once, even for identical
            // events. Consecutive IDs keep all earlier appends in one
            // run. A reference per repeated event at every cut would
            // otherwise give quadratic storage for a stream of ticks.
            if let Some(first) = known.filter(|_| !extend) {
                // The last emitted literal always has the highest ID,
                // so a reference cannot coalesce with an emitted run.
                add(&mut self.runs, Run { first, count: 1 });
            } else {
                for run in &self.runs[emitted..] {
                    run.write(&mut out);
                }
                out.extend((piece.len() as u32).to_le_bytes());
                out.extend_from_slice(piece);
                if known.is_none() {
                    self.ids.insert(piece.into(), self.blocks);
                }
                add(&mut self.runs, Run { first: self.blocks, count: 1 });
                self.blocks += 1;
                emitted = self.runs.len();
            }
        }
        for run in &self.runs[emitted..] {
            run.write(&mut out);
        }
        self.offset += out.len();
        self.count += 1;
        Ok((Entry { sha256: pin, bytes: self.length, end: self.offset }, out))
    }
}

struct Block<'a> {
    raw: &'a [u8],
    end: usize,
}

/// A borrowed directory. No member is materialized during indexing.
pub struct Series<'a> {
    blocks: Vec<Block<'a>>,
    entries: Vec<Entry>,
    runs: Vec<Vec<Run>>,
}

fn take<'a>(raw: &mut &'a [u8], n: usize) -> Result<&'a [u8], Error> {
    let (value, tail) = raw.split_at_checked(n).ok_or(Error::Format)?;
    *raw = tail;
    Ok(value)
}

fn word(raw: &mut &[u8]) -> Result<u32, Error> {
    Ok(u32::from_le_bytes(take(raw, 4)?.try_into().unwrap()))
}

impl<'a> Series<'a> {
    pub fn open(mut raw: &'a [u8], expected: [u8; 32]) -> Result<Self, Error> {
        if sha256(raw) != expected {
            return Err(Error::Pin);
        }
        let size = raw.len();
        if take(&mut raw, MAGIC.len())? != MAGIC || raw.is_empty() {
            return Err(Error::Format);
        }
        let mut series = Self { blocks: Vec::new(), entries: Vec::new(), runs: Vec::new() };
        while !raw.is_empty() {
            if series.entries.len() == MAX_ENTRIES {
                return Err(Error::Limit);
            }
            let pin = take(&mut raw, 32)?.try_into().unwrap();
            let len = u64::from_le_bytes(take(&mut raw, 8)?.try_into().unwrap());
            if len > MAX_BYTES as u64 {
                return Err(Error::Limit);
            }
            let mut remaining = len as usize;
            let mut runs = Vec::new();
            while remaining != 0 {
                let (run, n) = series.instruction(&mut raw, remaining)?;
                remaining = remaining.checked_sub(n).ok_or(Error::Format)?;
                add(&mut runs, run);
            }
            series.entries.push(Entry { sha256: pin, bytes: len as usize, end: size - raw.len() });
            series.runs.push(runs);
        }
        Ok(series)
    }

    fn instruction(&mut self, raw: &mut &'a [u8], left: usize) -> Result<(Run, usize), Error> {
        let tag = word(raw)?;
        if tag & RUN != 0 {
            let count = tag ^ RUN;
            let first = word(raw)?;
            let end = first.checked_add(count).ok_or(Error::Format)? as usize;
            if count == 0 || end > self.blocks.len() {
                return Err(Error::Format);
            }
            // Prefix sums keep indexing linear in encoded bytes, even if
            // the file references the same long interval many times.
            let start = if first == 0 { 0 } else { self.blocks[first as usize - 1].end };
            return Ok((Run { first, count }, self.blocks[end - 1].end - start));
        }
        let n = tag as usize;
        if n == 0 || n > MAX || n < MIN && n != left {
            return Err(Error::Format);
        }
        let first = self.blocks.len() as u32;
        if first == RUN - 1 {
            return Err(Error::Limit);
        }
        let end = self.blocks.last().map_or(0, |b| b.end) + n;
        self.blocks.push(Block { raw: take(raw, n)?, end });
        Ok((Run { first, count: 1 }, n))
    }

    pub fn entries(&self) -> &[Entry] {
        &self.entries
    }

    pub(crate) fn pieces(&self, index: usize, mut skip: u32) -> impl Iterator<Item = &'a [u8]> + '_ {
        self.runs[index].iter().flat_map(move |run| {
            let n = skip.min(run.count);
            skip -= n;
            &self.blocks[(run.first + n) as usize..run.end() as usize]
        }).map(|b| b.raw)
    }

    // Count only a common prefix of exact literal identities. Even a
    // reorder of equal-sized blocks ends reuse. At most MAX_BYTES blocks
    // can occur in one member since every literal is nonempty.
    fn shared(&self, index: usize) -> u32 {
        let Some(next) = self.runs.get(index + 1) else { return 0 };
        let mut n = 0;
        for (a, b) in self.runs[index].iter().zip(next) {
            if a.first != b.first { break; }
            n += a.count.min(b.count);
            if a.count != b.count { break; }
        }
        n
    }

    /// Check both pins before releasing the bytes. The caller chooses
    /// the position, digest and maximum size independently of the file.
    pub fn restore(&self, index: usize, expected: [u8; 32], limit: usize) -> Result<Vec<u8>, Error> {
        let entry = self.entries.get(index).ok_or(Error::Missing)?;
        if entry.bytes > limit {
            return Err(Error::Limit);
        }
        if entry.sha256 != expected {
            return Err(Error::Member(index));
        }
        let mut bytes = Vec::with_capacity(entry.bytes);
        for piece in self.pieces(index, 0) {
            bytes.extend_from_slice(piece);
        }
        if sha256(&bytes) != expected {
            return Err(Error::Member(index));
        }
        Ok(bytes)
    }

    fn check(
        &self, index: usize, mut hash: Sha256, suffix: impl Iterator<Item = &'a [u8]>,
    ) -> Result<Sha256, Error> {
        for piece in suffix {
            hash.update(piece);
        }
        if hash.finish() != self.entries[index].sha256 {
            return Err(Error::Member(index));
        }
        Ok(hash)
    }

    /// Verify all versions in order without allocating their expanded bytes.
    pub fn audit(&self, mut budget: u64) -> Result<(), Error> {
        let mut prefix = Sha256::default();
        let mut retained = 0;
        for (i, entry) in self.entries.iter().enumerate() {
            budget = budget.checked_sub(entry.bytes as u64).ok_or(Error::Limit)?;
            let common = self.shared(i);
            let mut pieces = self.pieces(i, retained);
            // Look ahead one member. Keep the digest state at the split,
            // then finish this file on a copy (including its partial block).
            for piece in pieces.by_ref().take(common.saturating_sub(retained) as usize) {
                prefix.update(piece);
            }
            self.check(i, prefix.clone(), pieces)?;
            // A shorter common prefix would require rewinding the hash.
            // Instead hash that next member from its first literal.
            if common < retained {
                prefix = Sha256::default();
                retained = 0;
            } else {
                retained = common;
            }
        }
        Ok(())
    }

    /// Resume a pinned series at its last member. Authenticate that member
    /// again and rebuild the literal dictionary. Use [Self::audit] if
    /// verification of every earlier member is also required.
    pub fn resume(&self) -> Result<Writer, Error> {
        let index = self.entries.len() - 1;
        let entry = self.entries[index];
        let hash = self.check(index, Sha256::default(), self.pieces(index, 0))?;
        let mut ids = HashMap::with_capacity(self.blocks.len());
        for (i, block) in self.blocks.iter().enumerate() {
            if !ids.contains_key(block.raw) {
                ids.insert(Box::<[u8]>::from(block.raw), i as u32);
            }
        }
        Ok(Writer {
            ids, blocks: self.blocks.len() as u32, count: index + 1, offset: entry.end,
            runs: self.runs[index].clone(), length: entry.bytes, hash,
        })
    }
}
