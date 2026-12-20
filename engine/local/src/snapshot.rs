//! Take a private copy while cooperating writers can still use the source
//! between invocations. Only a complete, verified copy gets the stream name.
use super::{fresh, location, private, Result, Store, Tip};
use itl_engine::journal::{self, Head};
use itl_standard::Archive;
use std::{
    ffi::CString, fs::{self, DirBuilder, File}, io::{self, BufReader, Write},
    os::unix::{ffi::OsStrExt, fs::{DirBuilderExt, OpenOptionsExt}},
    path::{Path, PathBuf},
};

fn finish_copy(dir: &Path, head: &Head) -> Result<()> {
    let mut tip = File::options().write(true).create_new(true).mode(0o600).open(dir.join("tip"))?;
    tip.write_all(&serde_json::to_vec(&Tip { head: head.clone(), pending: vec![] })?)?;
    tip.sync_all()?;
    File::open(dir)?.sync_all()?;
    Ok(())
}

impl Store {
    /// Export a synthetic recording for offline replay. The new directory's
    /// name must match the stream. Use a trusted parent. No existing store
    /// is opened for writing, even if an earlier export was interrupted.
    pub fn save_simulation(dir: &Path, recording: &journal::Journal<Archive, journal::simulation::Memory>) -> Result<()> {
        let stream = dir.file_name().and_then(|p| p.to_str()).ok_or("missing stream ID")?;
        let head = recording.head();
        journal::recover(recording.bytes(), Archive::identity(stream), Archive, Some(head))?;
        DirBuilder::new().mode(0o700).create(dir)?;
        let mut file = File::options().write(true).create_new(true).mode(0o600).open(dir.join("events"))?;
        file.write_all(recording.bytes())?;
        file.sync_all()?;
        finish_copy(dir, head)
    }

    /// Copy the entire current stream into an existing trusted, owner-only
    /// directory. An expected head guards against later observations.
    /// The returned directory is ready for Store::offline.
    pub fn snapshot(root: &Path, destination: &Path, expected: Option<&str>) -> Result<(PathBuf, Head)> {
        let root = root.canonicalize()?;
        let dir = location(&root, false)?;
        let path = std::path::absolute(destination)?;
        // Check from the root down, before resolving any parent components.
        let mut checked = PathBuf::new();
        for part in path.components() {
            checked.push(part);
            if !checked.symlink_metadata()?.is_dir() {
                return Err("expected a snapshot directory without symlinks".into());
            }
        }
        let path = path.canonicalize()?;
        if path.starts_with(&root) || path.starts_with(dir.parent().unwrap()) || !private(&path, true)? {
            return Err("choose a private directory outside the worktree and local state".into());
        }
        let parent = File::open(&path)?;
        let source = Self::lock(dir, false)?.indexed()?.0;
        let head = source.head.clone().ok_or("no recorded history")?;
        if expected.is_some_and(|pin| pin != head.sha256) {
            return Err("snapshot requires the current head, see itl impact --head".into());
        }
        let stream = source.stream.clone();
        let target = path.join(&stream);
        let staging = path.join(format!(".itl-snapshot-{}", fresh()?));
        DirBuilder::new().mode(0o700).create(&staging)?;
        let publish = || -> Result<()> {
            let mut events = File::options().write(true).create_new(true)
                .mode(0o600).open(staging.join("events"))?;
            let id = Archive::identity(&stream);
            io::copy(&mut File::open(source.dir.join("events"))?, &mut events)?;
            let mut copied = std::collections::HashSet::new();
            for topic in [super::DETAIL, super::APPLICATION] {
                for (_, _, _, digest) in source.attachments(topic) {
                    if copied.insert(digest) {
                        super::payload::save(&staging, &source.payload(digest)?)?;
                    }
                }
            }
            // The captured head is now fixed. Release the live directory
            // before syncing and verifying the private files.
            drop(source);
            events.sync_all()?;
            journal::recover(BufReader::new(File::open(staging.join("events"))?), id, Archive, Some(&head))?;
            finish_copy(&staging, &head)?;
            let from = CString::new(staging.as_os_str().as_bytes())?;
            let to = CString::new(target.as_os_str().as_bytes())?;
            // SAFETY: both paths are live, NUL-terminated strings.
            // Even an empty directory at the target must survive a race.
            if unsafe { libc::renameat2(libc::AT_FDCWD, from.as_ptr(), libc::AT_FDCWD,
                                       to.as_ptr(), libc::RENAME_NOREPLACE) } != 0 {
                return Err(io::Error::last_os_error().into());
            }
            Ok(())
        };
        if let Err(error) = publish() {
            let _ = fs::remove_dir_all(&staging);
            return Err(error);
        }
        parent.sync_all()?;
        Ok((target, head))
    }
}
