//! A minimal reader for zip archives (jars): the central directory, stored and deflated entries. It covers what a
//! jar built by any JVM tool contains; zip64 archives (over 4 GB or 65,535 entries) are rejected.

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
    compressed_size: u32,
    uncompressed_size: u32,
    local_header_offset: u32,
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
            if u32_at(&data, at)? == EOCD {
                eocd = Some(at);
                break;
            }
            if at == search_from {
                break;
            }
            at -= 1;
        }
        let eocd = eocd.ok_or_else(|| Error::new("zip: no end of central directory record"))?;
        let total = u16_at(&data, eocd + 10)?;
        let cd_size = u32_at(&data, eocd + 12)?;
        let cd_offset = u32_at(&data, eocd + 16)?;
        if total == 0xFFFF || cd_size == 0xFFFF_FFFF || cd_offset == 0xFFFF_FFFF {
            return Err(Error::new("zip: zip64 archives are not supported"));
        }
        let mut entries = BTreeMap::new();
        let mut duplicate_names = false;
        let mut pos = cd_offset as usize;
        for _ in 0..total {
            if u32_at(&data, pos)? != CENTRAL {
                return Err(Error::new("zip: bad central directory entry"));
            }
            let method = u16_at(&data, pos + 10)?;
            let compressed_size = u32_at(&data, pos + 20)?;
            let uncompressed_size = u32_at(&data, pos + 24)?;
            let name_len = u16_at(&data, pos + 28)? as usize;
            let extra_len = u16_at(&data, pos + 30)? as usize;
            let comment_len = u16_at(&data, pos + 32)? as usize;
            let local_header_offset = u32_at(&data, pos + 42)?;
            let name = data
                .get(pos + 46..pos + 46 + name_len)
                .ok_or_else(|| Error::new("zip: truncated entry name"))?;
            let name = String::from_utf8_lossy(name).into_owned();
            let flags = u16_at(&data, pos + 8)?;
            let crc = u32_at(&data, pos + 16)?;
            duplicate_names |= entries.insert(name, Entry { flags, crc, method, compressed_size, uncompressed_size, local_header_offset }).is_some();
            pos += 46 + name_len + extra_len + comment_len;
        }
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
        let at = entry.local_header_offset as usize;
        if u32_at(&self.data, at)? != LOCAL {
            return Err(Error::new(format!("zip: bad local header for {name}")));
        }
        let name_len = u16_at(&self.data, at + 26)? as usize;
        let extra_len = u16_at(&self.data, at + 28)? as usize;
        let start = at + 30 + name_len + extra_len;
        let end = start + entry.compressed_size as usize;
        self.data.get(start..end).ok_or_else(|| Error::new(format!("zip: truncated data for {name}")))
    }

    /// Small class-loader resources must have unambiguous, unencrypted bytes. Limit the
    /// inflation itself and validate the central-directory size and CRC before using them.
    pub(crate) fn checked_resource(&self, name: &str, limit: usize) -> Option<Vec<u8>> {
        let entry = self.entries.get(name)?;
        if entry.flags & 1 != 0 || entry.uncompressed_size as usize > limit || self.duplicate_names { return None; }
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
        (entry.uncompressed_size as usize == data.len() && crc.sum() == entry.crc).then_some(data)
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
                let mut out = Vec::with_capacity(entry.uncompressed_size as usize);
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
}
