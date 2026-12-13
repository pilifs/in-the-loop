//! Identity for cached immutable inputs. Check the open descriptor
//! before and after reading. Replacing a file or restoring its mtime must
//! invalidate a hit. On systems without inode change time, read the bytes.

#[derive(Debug, Clone, Eq, PartialEq, serde::Serialize)]
pub(crate) struct Key {
    path: std::path::PathBuf,
    device: u64,
    inode: u64,
    size: u64,
    modified: std::time::SystemTime,
    changed: (i64, i64),
}

impl Key {
    #[cfg(unix)]
    pub(crate) fn of(file: &std::fs::File, path: &std::path::Path) -> Option<Self> {
        use std::os::unix::fs::MetadataExt;
        let m = file.metadata().ok()?;
        if !m.is_file() { return None; }
        Some(Self {
            path: std::path::absolute(path).ok()?,
            device: m.dev(),
            inode: m.ino(),
            size: m.len(),
            modified: m.modified().ok()?,
            changed: (m.ctime(), m.ctime_nsec()),
        })
    }

    #[cfg(not(unix))]
    pub(crate) fn of(_: &std::fs::File, _: &std::path::Path) -> Option<Self> {
        None
    }
}

/// One optional hint on the caller's existing proof-cache directory. Readers
/// enumerate every file in that directory as a claim, so the hint must never
/// become a file. It has the same local trust boundary as the proof records.
/// A process using another cache cannot see the hint. A filesystem without
/// user attributes falls back to the process-local digest.
#[cfg(target_os = "linux")]
const DIGEST_ATTR: &str = "user.jvmcontract.checker-v1";

#[cfg(target_os = "linux")]
pub(crate) fn cached_sha256(path: &std::path::Path, root: &std::path::Path) -> Option<String> {
    use crate::digest::{sha256_hex, sha256_reader};
    use rustix::fs::{fgetxattr, fsetxattr, XattrFlags};
    let folder = std::fs::File::open(root).ok()?;
    if !folder.metadata().ok()?.is_dir() { return None; }
    let file = std::fs::File::open(path).ok()?;
    let key = Key::of(&file, path)?;
    let id = sha256_hex(&serde_json::to_vec(&key).ok()?);
    let stamp = |value: &str| sha256_hex(format!("{id} {value}").as_bytes());
    let mut buffer = [0u8; 129];
    if let Ok(129) = fgetxattr(&folder, DIGEST_ATTR, &mut buffer[..]) {
        if let Some((value, check)) = std::str::from_utf8(&buffer).ok().and_then(|s| s.split_once(' ')) {
            if value.len() == 64 && value.bytes().all(|b| b.is_ascii_hexdigit())
                && check == stamp(value) && Key::of(&file, path).as_ref() == Some(&key) {
                return Some(value.to_owned());
            }
        }
    }
    let digest = sha256_reader(&file).ok()?;
    if Key::of(&file, path).as_ref() != Some(&key) { return None; }
    let data = format!("{digest} {}", stamp(&digest));
    let _ = fsetxattr(&folder, DIGEST_ATTR, data.as_bytes(), XattrFlags::empty());
    Some(digest)
}

#[cfg(not(target_os = "linux"))]
pub(crate) fn cached_sha256(_: &std::path::Path, _: &std::path::Path) -> Option<String> { None }

#[cfg(all(test, target_os = "linux"))]
mod tests {
    use super::*;
    use crate::digest::sha256_hex;

    #[test]
    fn executable_digest_index_detects_corruption_and_same_time_replacement() {
        let tmp=tempfile::tempdir().unwrap();
        let exe=tmp.path().join("binary");
        let root=tmp.path().join("cache");
        std::fs::create_dir(&root).unwrap();
        std::fs::write(&exe,b"first").unwrap();
        let timestamp=std::fs::metadata(&exe).unwrap().modified().unwrap();
        let check=|value:&[u8]|assert_eq!(cached_sha256(&exe,&root).unwrap(),sha256_hex(value));
        check(b"first");
        assert_eq!(std::fs::read_dir(&root).unwrap().count(),0);
        let dir = std::fs::File::open(&root).unwrap();
        let _ = rustix::fs::fsetxattr(&dir, DIGEST_ATTR, &[b'0';129], rustix::fs::XattrFlags::empty());
        check(b"first");
        let other=tmp.path().join("replacement");
        std::fs::write(&other,b"other").unwrap();
        std::fs::File::open(&other).unwrap().set_modified(timestamp).unwrap();
        std::fs::rename(other,&exe).unwrap();
        check(b"other");
        check(b"other");
    }
}
