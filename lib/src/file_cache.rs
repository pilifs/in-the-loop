//! Identity for short-lived in-process caches. Check the open descriptor
//! before and after reading. Replacing a file or restoring its mtime must
//! invalidate a hit. On systems without inode change time, read the bytes.

#[derive(Debug, Clone, Eq, PartialEq)]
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
