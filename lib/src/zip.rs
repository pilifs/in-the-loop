//! Single-disk ZIP and ZIP64 central directories, stored and deflated members.
//! All offsets are checked against the loaded archive before use.

use std::collections::BTreeMap;
use std::io::Read;
use std::sync::{Arc, Mutex, OnceLock};
use std::path::Path;

use crate::Error;

#[derive(Debug, Clone, Copy)]
struct Entry {
    flags: u16,
    crc: u32,
    method: u16,
    compressed_size: usize,
    uncompressed_size: usize,
    local_header_offset: usize,
}

/// A zip archive held in memory.
#[derive(Clone)]
pub struct ZipArchive {
    data: Arc<Vec<u8>>,
    entries: Arc<BTreeMap<String, Entry>>,
    digest: Arc<OnceLock<String>>,
    pub(crate) duplicate_names: bool,
}

const EOCD: u32 = 0x0605_4b50;
const CENTRAL: u32 = 0x0201_4b50;
const LOCAL: u32 = 0x0403_4b50;

fn u16_at(data: &[u8], at: usize) -> Result<u16, Error> {
    data.get(at..at + 2)
        .map(|b| u16::from_le_bytes([b[0], b[1]]))
        .ok_or_else(|| Error::new("zip: truncated archive"))
}

fn u32_at(data: &[u8], at: usize) -> Result<u32, Error> {
    data.get(at..at + 4)
        .map(|b| u32::from_le_bytes([b[0], b[1], b[2], b[3]]))
        .ok_or_else(|| Error::new("zip: truncated archive"))
}

const ZIP64_END: u32 = 0x0606_4b50;
const ZIP64_LOCATOR: u32 = 0x0706_4b50;

fn u64_at(bytes: &[u8], at: usize) -> Result<usize, Error> {
    let b = bytes.get(at..).and_then(|s| s.get(..8)).ok_or_else(|| Error::new("zip64: truncated integer"))?;
    usize::try_from(u64::from_le_bytes(b.try_into().unwrap())).map_err(|_| Error::new("zip64: offset out of range"))
}

fn directory(data: &[u8], end: usize) -> Result<(usize, usize, usize), Error> {
    if u32_at(data, end + 4)? != 0 { return Err(Error::new("zip: multiple disks")); }
    let count = u16_at(data, end + 10)? as usize;
    let size = u32_at(data, end + 12)? as usize;
    let offset = u32_at(data, end + 16)? as usize;
    let (count, size, offset, limit) = if end >= 20 && u32_at(data, end - 20)? == ZIP64_LOCATOR {
        let loc = end - 20;
        let at = u64_at(data, loc + 8)?;
        if u32_at(data, loc + 4)? != 0 || u32_at(data, loc + 16)? != 1
            || at.checked_add(56).is_none_or(|v| v > loc) || u32_at(data, at)? != ZIP64_END
            || u64_at(data, at + 4)? != loc - at - 12 || u64_at(data, at + 16)? != 0 {
            return Err(Error::new("zip64: invalid end record or multiple disks"));
        }
        let (n, size64, off64) = (u64_at(data, at + 32)?, u64_at(data, at + 40)?, u64_at(data, at + 48)?);
        if u64_at(data, at + 24)? != n || (count != 65535 && count != n)
            || (size != u32::MAX as usize && size != size64) || (offset != u32::MAX as usize && offset != off64) {
            return Err(Error::new("zip64: inconsistent directory"));
        }
        (n, size64, off64, at)
    } else {
        if u16_at(data, end + 8)? as usize != count { return Err(Error::new("zip: inconsistent entry count")); }
        (count, size, offset, end)
    };
    if count > size / 46 || offset.checked_add(size) != Some(limit) {
        return Err(Error::new("zip: invalid central directory bounds"));
    }
    Ok((offset, count, limit))
}

// ZIP64 stores *only* fields that have sentinel values, in size, compressed
// size, offset, disk order. A 65535-entry archive can still be ordinary ZIP.
fn sizes(mut extra: &[u8], size: u32, compressed: u32, offset: u32, disk: u16) -> Result<(usize, usize, usize), Error> {
    if disk == 0 && ![size, compressed, offset].contains(&u32::MAX) {
        return Ok((size as usize, compressed as usize, offset as usize));
    }
    while extra.len() >= 4 {
        let id = u16_at(extra, 0)?;
        let len = u16_at(extra, 2)? as usize;
        let field = extra.get(4..4 + len).ok_or_else(|| Error::new("zip64: truncated extra field"))?;
        if id == 1 {
            let mut at = 0;
            let mut value = |short: u32| -> Result<usize, Error> {
                if short != u32::MAX { return Ok(short as usize); }
                let n = u64_at(field, at)?;
                at += 8;
                Ok(n)
            };
            let result = (value(size)?, value(compressed)?, value(offset)?);
            if disk != 0 && (disk != u16::MAX || u32_at(field, at)? != 0) {
                return Err(Error::new("zip64: multiple disks"));
            }
            return Ok(result);
        }
        extra = &extra[4 + len..];
    }
    Err(Error::new("zip64: missing member dimensions or multiple disks"))
}

impl ZipArchive {
    pub(crate) fn sha256(&self) -> String {
        self.digest.get_or_init(|| crate::digest::sha256_hex(&self.data)).clone()
    }

    pub fn open(path: &Path) -> Result<ZipArchive, Error> {
        let mut file = std::fs::File::open(path).map_err(|e| Error::new(format!("cannot read {}: {e}", path.display())))?;
        let key = crate::file_cache::Key::of(&file, path);
        static ARCHIVES: Mutex<Vec<(crate::file_cache::Key, ZipArchive)>> = Mutex::new(Vec::new());
        if let Some(key) = &key {
            let held = ARCHIVES.lock().unwrap_or_else(|e| e.into_inner());
            if let Some((_, hit)) = held.iter().find(|(k, _)| k == key) { return Ok(hit.clone()); }
        }
        let mut data = Vec::new();
        file.read_to_end(&mut data)?;
        let archive = Self::from_bytes(data).map_err(|e| Error::new(format!("{}: {e}", path.display())))?;
        if let Some(key) = key {
            if Some(&key) != crate::file_cache::Key::of(&file, path).as_ref() {
                return Err(Error::new(format!("archive changed during read: {}", path.display())));
            }
            let mut held = ARCHIVES.lock().unwrap_or_else(|e| e.into_inner());
            let size = |a: &ZipArchive| a.data.len().saturating_add(a.entries.len() * 128);
            let mut bytes = size(&archive);
            const LIMIT: usize = 256 << 20;
            if bytes <= LIMIT {
                held.retain(|(k, a)| {
                    if *k == key || bytes + size(a) > LIMIT { return false; }
                    bytes += size(a);
                    true
                });
                held.insert(0, (key, archive.clone()));
                held.truncate(256);
            }
        }
        Ok(archive)
    }

    pub fn from_bytes(data: Vec<u8>) -> Result<ZipArchive, Error> {
        let len = data.len();
        if len < 22 {
            return Err(Error::new("zip: too short"));
        }
        let search_from = len.saturating_sub(22 + 65_535);
        let mut eocd = None;
        let mut at = len - 22;
        loop {
            if u32_at(&data, at)? == EOCD && at + 22 + u16_at(&data, at + 20)? as usize == len {
                eocd = Some(at);
                break;
            }
            if at == search_from {
                break;
            }
            at -= 1;
        }
        let eocd = eocd.ok_or_else(|| Error::new("zip: no end of central directory record"))?;
        let (mut pos, total, limit) = directory(&data, eocd)?;
        let mut entries = BTreeMap::new();
        let mut duplicate_names = false;
        for _ in 0..total {
            if pos + 46 > limit || u32_at(&data, pos)? != CENTRAL {
                return Err(Error::new("zip: bad central directory entry"));
            }
            let method = u16_at(&data, pos + 10)?;
            let compressed_size = u32_at(&data, pos + 20)?;
            let uncompressed_size = u32_at(&data, pos + 24)?;
            let name_len = u16_at(&data, pos + 28)? as usize;
            let extra_len = u16_at(&data, pos + 30)? as usize;
            let comment_len = u16_at(&data, pos + 32)? as usize;
            let local_header_offset = u32_at(&data, pos + 42)?;
            let extra = pos + 46 + name_len;
            if extra + extra_len + comment_len > limit { return Err(Error::new("zip: truncated central record")); }
            let (uncompressed_size, compressed_size, local_header_offset) = sizes(
                &data[extra..extra + extra_len], uncompressed_size, compressed_size, local_header_offset, u16_at(&data, pos + 34)?)?;
            if local_header_offset.checked_add(30).is_none_or(|v| v > data.len()) {
                return Err(Error::new("zip: bad member offset"));
            }
            let name = data
                .get(pos + 46..pos + 46 + name_len)
                .ok_or_else(|| Error::new("zip: truncated entry name"))?;
            let name = std::str::from_utf8(name).map_err(|_| Error::new("zip: non-UTF-8 member name"))?.to_owned();
            let flags = u16_at(&data, pos + 8)?;
            let crc = u32_at(&data, pos + 16)?;
            duplicate_names |= entries.insert(name, Entry { flags, crc, method, compressed_size, uncompressed_size, local_header_offset }).is_some();
            pos += 46 + name_len + extra_len + comment_len;
        }
        if pos != limit { return Err(Error::new("zip: directory size mismatch")); }
        Ok(ZipArchive { data: Arc::new(data), entries: Arc::new(entries), duplicate_names, digest: Arc::default() })
    }

    /// Entry names, sorted.
    pub fn names(&self) -> impl Iterator<Item = &str> {
        self.entries.keys().map(String::as_str)
    }

    pub fn contains(&self, name: &str) -> bool {
        self.entries.contains_key(name)
    }

    fn payload(&self, name: &str, entry: &Entry) -> Result<&[u8], Error> {
        let at = entry.local_header_offset;
        if u32_at(&self.data, at)? != LOCAL {
            return Err(Error::new(format!("zip: bad local header for {name}")));
        }
        let name_len = u16_at(&self.data, at + 26)? as usize;
        let extra_len = u16_at(&self.data, at + 28)? as usize;
        let start = at + 30 + name_len + extra_len;
        let end = start.checked_add(entry.compressed_size).ok_or_else(|| Error::new("zip: bad member size"))?;
        if self.data.get(at + 30..at + 30 + name_len) != Some(name.as_bytes()) || u16_at(&self.data, at + 8)? != entry.method {
            return Err(Error::new(format!("zip: local header differs for {name}")));
        }
        self.data.get(start..end).ok_or_else(|| Error::new(format!("zip: truncated data for {name}")))
    }

    pub(crate) fn byte_len(&self) -> usize { self.data.len() }

    /// Feed decompressed bytes to both digests in one pass. Stop at the
    /// declared size plus a byte so corrupt dimensions cannot hide extra data.
    pub(crate) fn member_digest(&self, name: &str) -> Result<String, Error> {
        let entry = &self.entries[name];
        if entry.flags & 1 != 0 || name.contains('\0') || (entry.flags & 0x800 == 0 && !name.is_ascii()) {
            return Err(Error::new("zip: encrypted entry or ambiguous file name"));
        }
        struct Checked<R> { inner: R, crc: flate2::Crc, count: u64 }
        impl<R: Read> Read for Checked<R> {
            fn read(&mut self, buf: &mut [u8]) -> std::io::Result<usize> {
                let n = self.inner.read(buf)?;
                self.count += n as u64;
                self.crc.update(&buf[..n]);
                Ok(n)
            }
        }
        let raw = self.payload(name, entry)?;
        let mut decoder;
        let mut stored;
        let input: &mut dyn Read = match entry.method {
            0 => { stored = raw; &mut stored }
            8 => { decoder = flate2::read::DeflateDecoder::new(raw); &mut decoder }
            _ => return Err(Error::new(format!("zip: unsupported compression for {name}"))),
        };
        let mut reader = Checked { inner: input.take((entry.uncompressed_size as u64).saturating_add(1)), count: 0, crc: flate2::Crc::new() };
        let digest = crate::digest::sha256_reader(&mut reader)?;
        if reader.count != entry.uncompressed_size as u64 || reader.crc.sum() != entry.crc {
            return Err(Error::new(format!("zip: size or CRC mismatch for {name}")));
        }
        Ok(digest)
    }

    /// Small class-loader resources must have unambiguous, unencrypted bytes. Limit the
    /// inflation itself and validate the central-directory size and CRC before using them.
    pub(crate) fn checked_resource(&self, name: &str, limit: usize) -> Option<Vec<u8>> {
        let entry = self.entries.get(name)?;
        if entry.flags & 1 != 0 || entry.uncompressed_size > limit || self.duplicate_names { return None; }
        let raw = self.payload(name, entry).ok()?;
        let data = match entry.method {
            0 if raw.len() <= limit => raw.to_vec(),
            8 => {
                let mut out = Vec::new();
                flate2::read::DeflateDecoder::new(raw).take(limit as u64 + 1).read_to_end(&mut out).ok()?;
                out
            }
            _ => return None,
        };
        let mut crc = flate2::Crc::new();
        crc.update(&data);
        (entry.uncompressed_size == data.len() && crc.sum() == entry.crc).then_some(data)
    }

    /// The uncompressed content of an entry, or `None` if there is no such entry.
    pub fn read(&self, name: &str) -> Result<Option<Vec<u8>>, Error> {
        let Some(entry) = self.entries.get(name) else {
            return Ok(None);
        };
        let raw = self.payload(name, entry)?;
        match entry.method {
            0 => Ok(Some(raw.to_vec())),
            8 => {
                let mut out = Vec::with_capacity(entry.uncompressed_size.min(1 << 20));
                flate2::read::DeflateDecoder::new(raw)
                    .read_to_end(&mut out)
                    .map_err(|e| Error::new(format!("zip: cannot inflate {name}: {e}")))?;
                Ok(Some(out))
            }
            other => Err(Error::new(format!("zip: unsupported compression method {other} for {name}"))),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Write;

    /// Builds a stored-entries zip by hand, to test the reader without a writer dependency.
    fn stored_zip(files: &[(&str, &[u8])]) -> Vec<u8> {
        let mut out = Vec::new();
        let mut central = Vec::new();
        for (name, content) in files {
            let offset = out.len() as u32;
            let crc = crc32(content);
            out.extend(LOCAL.to_le_bytes());
            out.extend([20, 0, 0, 0, 0, 0, 0, 0, 0, 0]); // version, flags, method 0, time, date
            out.extend(crc.to_le_bytes());
            out.extend((content.len() as u32).to_le_bytes());
            out.extend((content.len() as u32).to_le_bytes());
            out.extend((name.len() as u16).to_le_bytes());
            out.extend(0u16.to_le_bytes());
            out.extend(name.as_bytes());
            out.extend(*content);
            central.extend(CENTRAL.to_le_bytes());
            central.extend([20, 0, 20, 0, 0, 0, 0, 0, 0, 0, 0, 0]);
            central.extend(crc.to_le_bytes());
            central.extend((content.len() as u32).to_le_bytes());
            central.extend((content.len() as u32).to_le_bytes());
            central.extend((name.len() as u16).to_le_bytes());
            central.extend([0u8; 12]);
            central.extend(offset.to_le_bytes());
            central.extend(name.as_bytes());
        }
        let cd_offset = out.len() as u32;
        out.extend_from_slice(&central);
        out.extend(EOCD.to_le_bytes());
        out.extend([0, 0, 0, 0]);
        out.extend((files.len() as u16).to_le_bytes());
        out.extend((files.len() as u16).to_le_bytes());
        out.extend((central.len() as u32).to_le_bytes());
        out.extend(cd_offset.to_le_bytes());
        out.extend(0u16.to_le_bytes());
        out
    }

    fn crc32(data: &[u8]) -> u32 {
        let mut crc = 0xFFFF_FFFFu32;
        for &b in data {
            crc ^= u32::from(b);
            for _ in 0..8 {
                crc = if crc & 1 != 0 { (crc >> 1) ^ 0xEDB8_8320 } else { crc >> 1 };
            }
        }
        !crc
    }

    #[test]
    fn classpath_resources_require_bounded_unique_checked_bytes() {
        let mut data = stored_zip(&[("resource", &[0, 254])]);
        let zip = ZipArchive::from_bytes(data.clone()).unwrap();
        assert_eq!(zip.checked_resource("resource", 2), Some(vec![0, 254]));
        assert_eq!(zip.checked_resource("resource", 1), None);
        data[30 + "resource".len()] ^= 1;
        assert_eq!(ZipArchive::from_bytes(data).unwrap().checked_resource("resource", 2), None);
        let repeated = stored_zip(&[("resource", &[1]), ("resource", &[2])]);
        assert_eq!(ZipArchive::from_bytes(repeated).unwrap().checked_resource("resource", 2), None);
    }

    #[test]
    fn replacing_an_archive_preserving_size_and_mtime_invalidates_the_directory() {
        let dir = tempfile::tempdir().unwrap();
        let file = dir.path().join("deployment.jar");
        std::fs::write(&file, stored_zip(&[("v", b"one")])).unwrap();
        let mtime = file.metadata().unwrap().modified().unwrap();
        let first = ZipArchive::open(&file).unwrap();
        let again = ZipArchive::open(&file).unwrap();
        #[cfg(unix)]
        assert!(Arc::ptr_eq(&first.entries, &again.entries));
        assert_eq!(first.sha256(), again.sha256());
        let next = dir.path().join("next");
        std::fs::write(&next, stored_zip(&[("v", b"two")])).unwrap();
        std::fs::File::options().write(true).open(&next).unwrap().set_modified(mtime).unwrap();
        std::fs::rename(next, &file).unwrap();
        let second = ZipArchive::open(&file).unwrap();
        assert_ne!(first.sha256(), second.sha256());
        assert_eq!(first.read("v").unwrap().unwrap(), b"one");
        assert_eq!(second.read("v").unwrap().unwrap(), b"two");
    }

    #[test]
    fn reads_stored_entries() {
        let zip = stored_zip(&[("a/B.class", b"hello"), ("META-INF/MANIFEST.MF", b"Manifest-Version: 1.0\n")]);
        let archive = ZipArchive::from_bytes(zip).unwrap();
        assert_eq!(archive.names().collect::<Vec<_>>(), vec!["META-INF/MANIFEST.MF", "a/B.class"]);
        assert_eq!(archive.read("a/B.class").unwrap().unwrap(), b"hello");
        assert!(archive.read("missing").unwrap().is_none());
    }

    #[test]
    fn reads_deflated_entries() {
        let mut encoder = flate2::write::DeflateEncoder::new(Vec::new(), flate2::Compression::default());
        encoder.write_all(b"deflated content, deflated content").unwrap();
        let compressed = encoder.finish().unwrap();
        let mut zip = stored_zip(&[("x", &compressed)]);
        // Patch the method fields (local header at 8, central entry at 10) to 8 = deflate.
        zip[8] = 8;
        let cd_offset = u32::from_le_bytes([zip[zip.len() - 6], zip[zip.len() - 5], zip[zip.len() - 4], zip[zip.len() - 3]]) as usize;
        zip[cd_offset + 10] = 8;
        let archive = ZipArchive::from_bytes(zip).unwrap();
        assert_eq!(archive.read("x").unwrap().unwrap(), b"deflated content, deflated content");
    }

    #[test]
    fn zip64_counts_offsets_and_member_dimensions_are_checked() {
        let names: Vec<_> = (0..65536).map(|n| format!("{n:05}")).collect();
        let files: Vec<_> = names.iter().map(|n| (n.as_str(), b"x".as_slice())).collect();
        let mut data = stored_zip(&files);
        let at = data.len() - 22;
        let mut end = data.split_off(at);
        let size = u32_at(&end, 12).unwrap() as u64;
        let offset = u32_at(&end, 16).unwrap() as u64;
        end[8..20].fill(255);
        data.extend(ZIP64_END.to_le_bytes());
        data.extend(44u64.to_le_bytes());
        data.extend([45, 0, 45, 0]);
        data.extend([0; 8]);
        for n in [65536u64, 65536, size, offset] { data.extend(n.to_le_bytes()); }
        data.extend(ZIP64_LOCATOR.to_le_bytes());
        data.extend(0u32.to_le_bytes());
        data.extend((at as u64).to_le_bytes());
        data.extend(1u32.to_le_bytes());
        data.extend(end);
        let mut bad = data.clone();
        bad[at + 64..at + 72].fill(255);
        assert!(ZipArchive::from_bytes(bad).is_err());
        let archive = ZipArchive::from_bytes(data).unwrap();
        assert_eq!(archive.names().count(), 65536);
        assert_eq!(archive.member_digest("65535").unwrap(), crate::digest::sha256_hex(b"x"));
        let mut extra = vec![1,0,16,0];
        extra.extend(32u64.to_le_bytes());
        extra.extend(128u64.to_le_bytes());
        assert_eq!(sizes(&extra, u32::MAX, 1, u32::MAX, 0).unwrap(), (32,1,128));
        assert!(sizes(&extra, u32::MAX, u32::MAX, u32::MAX, 0).is_err());
    }

    #[test]
    fn archive_identity_refuses_corruption_and_duplicate_names() {
        let mut data = stored_zip(&[("a", b"text")]);
        data[31] ^= 1;
        let archive = ZipArchive::from_bytes(data).unwrap();
        assert!(archive.member_digest("a").is_err());
        let file = tempfile::NamedTempFile::new().unwrap();
        std::fs::write(file.path(), stored_zip(&[("a", b"text"),("a", b"text")])).unwrap();
        assert!(crate::archive_id::identity(file.path(), false, 2).is_err());
    }

}
