//! A private directory per Git store. Its source registrations contain no
//! paths. A report or repository file cannot redirect a read to another store.
pub mod index;
use crate::{agents::checkout, folder, fresh, payload, private, state, Result};
use itl_engine::journal::sha256_hex;
use std::{fs::{self, DirBuilder}, os::unix::{ffi::OsStrExt, fs::{DirBuilderExt, MetadataExt}}, path::{Path, PathBuf}};

// A verified internal jj store needs only a report identity and receipts.
// Do not change the definition of a checkout for recording or discovery.
fn store(root: &Path) -> Result<(PathBuf, PathBuf)> {
    if root.ends_with(".jj/repo/store/git") && root.canonicalize()? == root {
        let owner = root.ancestors().nth(4).ok_or("missing workspace")?;
        if !owner.join(".git").try_exists()? && root.join("objects").symlink_metadata()?.is_dir() {
            return Ok((owner.to_owned(), root.to_owned()));
        }
    }
    checkout(root)
}

pub fn repository(root: &Path) -> Result<String> {
    let (_, git) = store(root)?;
    let meta = git.metadata()?;
    let born = meta.created().ok().and_then(|t| t.duration_since(std::time::UNIX_EPOCH).ok()).unwrap_or_default();
    Ok(sha256_hex(&[git.as_os_str().as_bytes(), &meta.dev().to_le_bytes(), &meta.ino().to_le_bytes(),
        &born.as_nanos().to_le_bytes()].concat()))
}

pub fn directory(root: &Path, create: bool) -> Result<PathBuf> {
    let (worktree, git) = store(root)?;
    let (home, base) = state(&worktree)?;
    if base.starts_with(git) { return Err("expected private state outside Git".into()); }
    let version = base.join("provenance-v2");
    let dir = version.join(repository(root)?);
    if create { DirBuilder::new().recursive(true).mode(0o700).create(home)?; }
    for path in [&base, &version, &dir] {
        if create { folder(path)?; } else { private(path, true)?; }
    }
    Ok(dir)
}

fn valid(stream: &str) -> bool {
    stream.len() == 64 && stream.bytes().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f'))
}

/// Only the actual checkout can introduce its private recording. Registration
/// survives removal of a worktree. Old installations can enroll on discovery.
pub fn register(root: &Path) -> Result<()> {
    let path = crate::location(root, false)?;
    if !private(&path, true)? { return Ok(()); }
    let stream = crate::past::stream(&path)?;
    let sources = directory(root, true)?.join("sources");
    folder(&sources)?;
    let marker = sources.join(stream);
    if !private(&marker, false)? {
        payload::install(&sources.join(format!("new-{}", fresh()?)), &marker, |_| Ok(()))?;
    }
    Ok(())
}

/// Sorted stream IDs in one repository. No machine-wide journal enumeration.
pub fn sources(root: &Path) -> Result<Vec<String>> {
    let sources = directory(root, false)?.join("sources");
    if !private(&sources, true)? { return Ok(Vec::new()); }
    let mut streams = Vec::new();
    for file in fs::read_dir(sources)? {
        let file = file?;
        let stream = file.file_name().into_string().map_err(|_| "invalid source name")?;
        if stream.starts_with("new-") { continue; }
        if !valid(&stream) || !private(&file.path(), false)? { return Err("invalid registration".into()); }
        streams.push(stream);
        if streams.len() > crate::MAX_RECORDS { return Err("too many provenance sources".into()); }
    }
    streams.sort();
    Ok(streams)
}

pub fn registered(root: &Path, stream: &str) -> Result<PathBuf> {
    let sources = directory(root, false)?.join("sources");
    if !valid(stream) || !private(&sources, true)? || !private(&sources.join(stream), false)? {
        return Err("unregistered history".into());
    }
    let path = state(root)?.1.join(stream);
    if !private(&path, true)? { return Err("missing registered history".into()); }
    Ok(path)
}

/// Keep only a receipt for a renderer input, never a second copy of private
/// evidence. The saved report supplies the checked bytes at replay time.
pub fn attest(root: &Path, bytes: &[u8], create: bool) -> Result<bool> {
    let reports = directory(root, create)?.join("reports");
    if create { folder(&reports)?; }
    if !private(&reports, true)? { return Ok(false); }
    let receipt = reports.join(sha256_hex(bytes));
    if private(&receipt, false)? { return Ok(true); }
    if !create { return Ok(false); }
    payload::install(&reports.join(format!("new-{}", fresh()?)), &receipt, |_| Ok(()))?;
    Ok(true)
}

/// The old client had no registry. A completed first walk enrolled all live
/// worktrees, and can be repeated safely after interruption.
pub fn discovered(root: &Path, finish: bool) -> Result<bool> {
    let dir = directory(root, finish)?;
    let marker = dir.join("discovered");
    if private(&marker, false)? { return Ok(true); }
    if !finish { return Ok(false); }
    payload::install(&dir.join(format!("new-{}", fresh()?)), &marker, |_| Ok(()))?;
    Ok(true)
}
