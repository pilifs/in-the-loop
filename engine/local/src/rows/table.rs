//! Sorted rows in a file that never changes. Blocks of links lead to the
//! blocks of rows, and each link holds the digest of its block. A reader
//! checks just the few blocks it needs.
//!
//! Most questions are about something new, which no table has. So each has a
//! filter as well: a few bits for every key, in blocks of their own. If one of
//! the bits for a key is missing, the table does not have the key.
use super::{Result, Trouble};
use itl_engine::{digest_hex, sha256};
use serde::{de::DeserializeOwned, Deserialize, Serialize};
use serde_json::value::RawValue;
use std::{
    cell::RefCell, collections::HashMap, fs::File, io::{BufWriter, Write},
    os::unix::fs::{FileExt, OpenOptionsExt}, path::Path, rc::Rc,
};

/// A row's JSON, or none to hide the same row of an older table.
pub(crate) type Cell = Option<Box<RawValue>>;
pub(crate) type Pair = (String, Cell);

/// Bytes of rows in a block, and links in one above it.
const BLOCK: usize = 8192;
const LINKS: usize = 64;
/// With these the filter wrongly expects one key in a hundred.
const BITS: usize = 10;
const MARKS: u64 = 7;

/// A block's first key, its place in the file and its digest.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
struct Link(String, u64, usize, String);

/// What a table's owner keeps to find and check it.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Listing { pub name: String, pub rows: u64, depth: u8, top: Link, filter: Filter }

/// Blocks of bits, and behind them the digest of each. The last part is the digest of those.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
struct Filter(u64, usize, usize, String);

/// The same number for a key in any version of itl that reads the same rows.
fn number(key: &str) -> u64 {
    let n = key.bytes().fold(0xcbf2_9ce4_8422_2325, |n: u64, byte| (n ^ u64::from(byte)).wrapping_mul(0x100_0000_01b3));
    let n = (n ^ (n >> 32)).wrapping_mul(0xd6e8_feb8_6659_fd93);
    n ^ (n >> 32)
}

impl Filter {
    /// Write the filter for keys with these numbers.
    fn put(file: &mut impl Write, offset: u64, keys: &[u64]) -> Result<Self> {
        let count = (keys.len() * BITS / 8).div_ceil(BLOCK).max(1);
        let size = (keys.len() * BITS / 8).div_ceil(count).max(8);
        let mut bits = vec![0; count * size];
        let mut filter = Self(offset, count, size, String::new());
        for key in keys {
            let block = filter.block(*key) * size;
            for bit in filter.bits(*key) { bits[block + bit / 8] |= 1 << (bit % 8); }
        }
        let digests = bits.chunks(size).map(sha256).collect::<Vec<_>>().concat();
        filter.3 = digest_hex(sha256(&digests));
        file.write_all(&bits)?;
        file.write_all(&digests)?;
        Ok(filter)
    }

    fn block(&self, key: u64) -> usize { (((key >> 32) * self.1 as u64) >> 32) as usize }

    /// The bits of a key in its block.
    fn bits(&self, key: u64) -> impl Iterator<Item = usize> + use<> {
        let (first, step, all) = (key & 0xffff_ffff, (key.rotate_left(23) & 0xffff_ffff) | 1, 8 * self.2 as u64);
        (0..MARKS).map(move |n| ((first + n * step) % all) as usize)
    }
}

fn put<T: Serialize>(file: &mut impl Write, offset: &mut u64, first: String, items: &[T]) -> Result<Link> {
    let bytes = serde_json::to_vec(items).map_err(std::io::Error::from)?;
    file.write_all(&bytes)?;
    let link = Link(first, *offset, bytes.len(), digest_hex(sha256(&bytes)));
    *offset += bytes.len() as u64;
    Ok(link)
}

/// Save rows in key order. Without any there is no table and no file.
pub(super) fn write(dir: &Path, name: String, rows: impl Iterator<Item = Result<Pair>>) -> Result<Option<Listing>> {
    let mut rows = rows.peekable();
    if rows.peek().is_none() { return Ok(None); }
    let file = File::options().write(true).create_new(true).mode(0o600).open(dir.join(&name))?;
    let (mut file, mut offset) = (BufWriter::new(file), 0);
    let (mut links, mut keys, mut block, mut size) = (Vec::new(), Vec::new(), Vec::new(), 0);
    while let Some(row) = rows.next() {
        let row: Pair = row?;
        size += row.0.len() + row.1.as_ref().map_or(4, |cell| cell.get().len()) + 6;
        keys.push(number(&row.0));
        block.push(row);
        if size >= BLOCK || rows.peek().is_none() {
            links.push(put(&mut file, &mut offset, block[0].0.clone(), &block)?);
            (block, size) = (Vec::new(), 0);
        }
    }
    let mut depth = 0;
    while links.len() > 1 {
        links = links.chunks(LINKS).map(|part| put(&mut file, &mut offset, part[0].0.clone(), part)).collect::<Result<_>>()?;
        depth += 1;
    }
    let filter = Filter::put(&mut file, offset, &keys)?;
    file.into_inner().map_err(|e| e.into_error())?.sync_all()?;
    Ok(links.pop().map(|top| Listing { name, rows: keys.len() as u64, depth, top, filter }))
}

type Kept<T> = RefCell<HashMap<u64, Rc<Vec<T>>>>;

pub(crate) struct Table { file: File, listing: Listing, rows: Kept<Pair>, links: Kept<Link>, bits: Kept<u8> }

impl Table {
    /// Later removal of the file does not affect an open table.
    pub fn open(dir: &Path, listing: &Listing) -> Result<Self> {
        let file = super::open(&dir.join(&listing.name), false)
            .map_err(|e| Trouble::Rows(format!("cannot open table {}: {e}", listing.name)))?;
        Ok(Self { file, listing: listing.clone(), rows: Kept::default(), links: Kept::default(), bits: Kept::default() })
    }

    pub fn listing(&self) -> &Listing { &self.listing }

    pub fn len(&self) -> u64 { self.listing.rows }

    fn bad(&self, offset: u64, why: impl std::fmt::Display) -> Trouble { Trouble::Rows(format!("table {} at byte {offset}: {why}", self.listing.name)) }

    /// Bytes with the right digest.
    fn bytes(&self, offset: u64, length: usize, right: impl FnOnce([u8; 32]) -> bool) -> Result<Vec<u8>> {
        let mut bytes = vec![0; length];
        self.file.read_exact_at(&mut bytes, offset).map_err(|e| self.bad(offset, e))?;
        if right(sha256(&bytes)) { Ok(bytes) } else { Err(self.bad(offset, "wrong digest")) }
    }

    fn fetch<T: DeserializeOwned>(&self, Link(_, offset, length, digest): &Link) -> Result<Vec<T>> {
        let bytes = self.bytes(*offset, *length, |sha256| digest_hex(sha256) == *digest)?;
        serde_json::from_slice(&bytes).map_err(|e| self.bad(*offset, e))
    }

    // A process asks for the same few blocks again and again.
    fn once<T>(kept: &Kept<T>, offset: u64, fetch: impl FnOnce() -> Result<Vec<T>>) -> Result<Rc<Vec<T>>> {
        if let Some(block) = kept.borrow().get(&offset) { return Ok(block.clone()); }
        let block = Rc::new(fetch()?);
        kept.borrow_mut().insert(offset, block.clone());
        Ok(block)
    }

    fn keep<T: DeserializeOwned>(&self, kept: &Kept<T>, link: &Link) -> Result<Rc<Vec<T>>> { Self::once(kept, link.1, || self.fetch(link)) }

    /// Whether this table can have a key at all.
    fn expects(&self, key: &str) -> Result<bool> {
        let (filter, key) = (&self.listing.filter, number(key));
        let Filter(offset, count, size, digest) = filter;
        let block = filter.block(key);
        let bits = Self::once(&self.bits, offset + (block * size) as u64, || {
            let end = offset + (count * size) as u64;
            let digests = Self::once(&self.bits, end, || self.bytes(end, 32 * count, |sha256| digest_hex(sha256) == *digest))?;
            self.bytes(offset + (block * size) as u64, *size, |sha256| digests[32 * block..][..32] == sha256)
        })?;
        Ok(filter.bits(key).all(|bit| bits[bit / 8] & 1 << (bit % 8) != 0))
    }

    pub fn get(&self, key: &str) -> Result<Option<Cell>> {
        if !self.expects(key)? { return Ok(None); }
        let mut link = self.listing.top.clone();
        for _ in 0..self.listing.depth {
            let links = self.keep(&self.links, &link)?;
            let Some(i) = links.partition_point(|l| l.0.as_str() <= key).checked_sub(1) else { return Ok(None) };
            link = links[i].clone();
        }
        let rows = self.keep(&self.rows, &link)?;
        Ok(rows.binary_search_by(|(k, _)| k.as_str().cmp(key)).ok().map(|i| rows[i].1.clone()))
    }

    /// The nearest row after a key, or before it.
    pub fn next(&self, from: &str, forward: bool) -> Result<Option<Pair>> {
        self.nearest(&self.listing.top, self.listing.depth, from, forward)
    }

    fn nearest(&self, link: &Link, depth: u8, from: &str, forward: bool) -> Result<Option<Pair>> {
        // The first position whose key lies beyond, or not before.
        let beyond = |key: &str| if forward { key <= from } else { key < from };
        if depth == 0 {
            let rows = self.keep(&self.rows, link)?;
            let i = rows.partition_point(|(key, _)| beyond(key));
            return Ok(if forward { rows.get(i) } else { i.checked_sub(1).map(|i| &rows[i]) }.cloned());
        }
        let links = self.keep(&self.links, link)?;
        let i = links.partition_point(|l| beyond(&l.0));
        if !forward {
            return i.checked_sub(1).map_or(Ok(None), |i| self.nearest(&links[i], depth - 1, from, forward));
        }
        // The key's own block may end before the next row.
        for link in &links[i.saturating_sub(1)..] {
            if let Some(found) = self.nearest(link, depth - 1, from, forward)? { return Ok(Some(found)); }
        }
        Ok(None)
    }

    /// Every row in order. Blocks are read as they are needed and not kept.
    pub fn scan(&self) -> Result<impl Iterator<Item = Result<Pair>> + '_> {
        let mut links = vec![self.listing.top.clone()];
        for _ in 0..self.listing.depth {
            links = links.iter().map(|link| self.fetch(link)).collect::<Result<Vec<_>>>()?.concat();
        }
        Ok(links.into_iter().flat_map(|link| match self.fetch(&link) {
            Ok(rows) => rows.into_iter().map(Ok).collect(),
            Err(e) => vec![Err(e)],
        }))
    }
}

/// Merge sorted sources, newest first. A newer row hides older ones.
pub(super) fn merge<'a>(sources: Vec<Box<dyn Iterator<Item = Result<Pair>> + 'a>>) -> impl Iterator<Item = Result<Pair>> + 'a {
    let mut sources: Vec<_> = sources.into_iter().map(Iterator::peekable).collect();
    std::iter::from_fn(move || {
        let mut least: Option<(usize, String)> = None;
        for (i, source) in sources.iter_mut().enumerate() {
            match source.peek() {
                Some(Err(_)) => return source.next(),
                Some(Ok((key, _))) if least.as_ref().is_none_or(|(_, other)| key < other) => least = Some((i, key.clone())),
                _ => {}
            }
        }
        let (i, key) = least?;
        for older in &mut sources[i + 1..] { older.next_if(|row| matches!(row, Ok((other, _)) if *other == key)); }
        sources[i].next()
    })
}

#[test]
fn a_table_answers_like_a_sorted_map_and_notices_damage() {
    use std::{collections::BTreeMap, ops::Bound};
    let dir = std::env::temp_dir().join(format!("itl-table-{}", crate::fresh().unwrap()));
    std::fs::create_dir(&dir).unwrap();
    let cell = |n: usize| (!n.is_multiple_of(7)).then(|| serde_json::value::to_raw_value(&vec![n; n % 90]).unwrap());
    let text = |cell: &Cell| cell.as_ref().map(|cell| cell.get().to_owned());
    // Enough rows for two levels of links, with keys that need escapes.
    let map: BTreeMap<String, Cell> = (0..12_000).map(|n| (format!("k\t{:05}é", n * 2), cell(n))).collect();
    let listing = write(&dir, "t".into(), map.clone().into_iter().map(Ok)).unwrap().unwrap();
    assert_eq!((listing.rows, listing.depth), (12_000, 2));
    let table = Table::open(&dir, &listing).unwrap();
    for n in (0..24_010).step_by(97).chain([0, 1, 23_998, 23_999]) {
        let key = format!("k\t{n:05}é");
        assert_eq!(table.get(&key).unwrap().map(|c| text(&c)), map.get(&key).map(text));
        let near = |found: Option<Pair>| found.map(|(key, cell)| (key, text(&cell)));
        let after = map.range::<str, _>((Bound::Excluded(key.as_str()), Bound::Unbounded)).next();
        assert_eq!(near(table.next(&key, true).unwrap()), after.map(|(k, c)| (k.clone(), text(c))));
        let before = map.range::<str, _>((Bound::Unbounded, Bound::Excluded(key.as_str()))).next_back();
        assert_eq!(near(table.next(&key, false).unwrap()), before.map(|(k, c)| (k.clone(), text(c))));
    }
    // A newer source hides rows of an older one, even with an empty cell.
    let newer: Vec<Pair> = vec![("a".into(), cell(1)), ("k\t00002é".into(), None), ("k\t00003é".into(), cell(2))];
    let merged: Vec<_> = merge(vec![Box::new(newer.clone().into_iter().map(Ok)), Box::new(table.scan().unwrap())])
        .map(|row| row.map(|(key, cell)| (key, text(&cell)))).collect::<Result<_>>().unwrap();
    let mut expected = map.clone();
    expected.extend(newer);
    assert!(merged.into_iter().eq(expected.iter().map(|(k, c)| (k.clone(), text(c)))));

    // The filter spares nearly all reads for keys that are not there, and never denies one that is.
    assert!(map.keys().all(|key| table.expects(key).unwrap()));
    let wrong = (0..10_000).filter(|n| table.expects(&format!("k\t{:05}é", n * 2 + 1)).unwrap()).count();
    assert!((20..250).contains(&wrong), "{wrong} of 10,000");

    let path = dir.join("t");
    let bytes = std::fs::read(&path).unwrap();
    // Change one value. The block is still well-formed, but not what was saved.
    let at = bytes.windows(5).position(|w| w == b"[2,2]").unwrap();
    let mut damaged = bytes.clone();
    damaged[at + 1] = b'3';
    std::fs::write(&path, damaged).unwrap();
    let table = Table::open(&dir, &listing).unwrap();
    assert!(matches!(table.get("k\t00000é"), Err(Trouble::Rows(_))));
    assert!(table.get("k\t23998é").unwrap().is_some());
    std::fs::write(&path, &bytes[..bytes.len() / 2]).unwrap();
    assert!(matches!(Table::open(&dir, &listing).unwrap().get("k\t00000é"), Err(Trouble::Rows(_))));
    std::fs::remove_dir_all(dir).unwrap();
}
