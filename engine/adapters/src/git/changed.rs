//! Local raw tree comparisons. Each path stays paired with its own base,
//! including when the same result tree is compared to multiple parents.
use super::{full_id, git, Commit};
use std::collections::BTreeMap;
use std::ffi::OsString;
use std::io::{self, BufRead, BufReader, Error, ErrorKind, Read, Write};
use std::os::unix::ffi::OsStringExt;
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};

/// A regular file added or changed relative to one immediate parent.
/// An oversized blob has no fingerprint.
pub struct ChangedFile<T> {
    pub parent: String,
    pub path: PathBuf,
    pub fingerprint: Option<T>,
}

fn too_large() -> Error {
    Error::new(ErrorKind::InvalidData, "change exceeds the local comparison budget, select one file instead")
}

fn invalid() -> Error {
    Error::new(ErrorKind::InvalidData, "invalid Git tree comparison")
}

// Closing both pipes before waiting also lets Git exit after a limit or
// protocol error. Never return a partial result on a failed Git command.
fn read_git<T>(cmd: &mut Command, read: impl FnOnce(&mut Child) -> io::Result<T>) -> io::Result<T> {
    let mut child = cmd.stdout(Stdio::piped()).spawn()?;
    let result = read(&mut child);
    drop(child.stdin.take());
    drop(child.stdout.take());
    let status = child.wait()?;
    let value = result?;
    if !status.success() {
        return Err(Error::new(ErrorKind::NotFound, "Git comparison requires local commits, parents and blobs"));
    }
    Ok(value)
}

fn header(reader: &mut impl BufRead, oid: &str) -> io::Result<u64> {
    let mut line = String::new();
    reader.take(128).read_line(&mut line)?;
    line.strip_suffix('\n').and_then(|s| s.strip_prefix(oid))
        .and_then(|s| s.strip_prefix(" blob ")).and_then(|s| s.parse().ok())
        .ok_or_else(|| Error::new(ErrorKind::InvalidData, "expected a regular blob available locally"))
}

/// Fingerprint each distinct changed blob once, without using checkout
/// filters. Compare at most 16 parents, 2 MiB of raw diff metadata, 4096
/// distinct blobs and 32 MiB of content. Skip blobs larger than `limit`.
pub fn changed_files<T: Copy>(cwd: &Path, commit: &Commit, limit: u64,
    mut fingerprint: impl FnMut(&[u8]) -> T) -> io::Result<Vec<ChangedFile<T>>>
{
    if commit.parents.len() > 16 { return Err(too_large()); }
    if !full_id(&commit.id) || commit.parents.iter().any(|p| !full_id(p) || p.len() != commit.id.len()) {
        return Err(invalid());
    }
    let mut metadata = 2 << 20;
    let mut paths = BTreeMap::<String, Vec<_>>::new();
    for parent in &commit.parents {
        let mut cmd = git(cwd);
        cmd.args(["diff-tree", "--raw", "--no-abbrev", "--no-commit-id", "--no-color", "-r", "-z",
                  "--no-renames", "--no-ext-diff", "--no-textconv", "--diff-filter=AMT", parent, &commit.id, "--"]);
        let raw = read_git(&mut cmd, |child| {
            let mut raw = Vec::new();
            child.stdout.take().unwrap().take(metadata + 1).read_to_end(&mut raw)?;
            metadata = metadata.checked_sub(raw.len() as u64).ok_or_else(too_large)?;
            Ok(raw)
        })?;
        if raw.is_empty() { continue; }
        let mut fields = raw.strip_suffix(&[0]).ok_or_else(invalid)?.split(|&b| b == 0);
        while let Some(entry) = fields.next() {
            let path = fields.next().filter(|s| !s.is_empty()).ok_or_else(invalid)?;
            let info = std::str::from_utf8(entry).map_err(|_| invalid())?.split(' ').collect::<Vec<_>>();
            let &[old_mode, mode, old, oid, "A" | "M" | "T"] = info.as_slice() else { return Err(invalid()); };
            if !old_mode.starts_with(':') || !full_id(old) || !full_id(oid)
                || oid.len() != parent.len() || old.len() != parent.len() { return Err(invalid()); }
            if !matches!(mode, "100644" | "100755") || old == oid { continue; }
            let path = PathBuf::from(OsString::from_vec(path.to_vec()));
            paths.entry(oid.to_owned()).or_default().push((parent.clone(), path));
            if paths.len() > 4096 { return Err(too_large()); }
        }
    }
    if paths.is_empty() { return Ok(Vec::new()); }

    // Request one header at a time. Git sends content only for approved
    // sizes, so a single very large file cannot fill the response pipe.
    let mut cmd = git(cwd);
    cmd.args(["cat-file", "--batch-command"]).stdin(Stdio::piped());
    read_git(&mut cmd, |child| {
        let mut output = BufReader::new(child.stdout.take().unwrap());
        let mut input = child.stdin.take().unwrap();
        let mut remaining: u64 = 32 << 20;
        let mut bytes = Vec::new();
        let mut files = Vec::new();
        for (oid, entries) in paths {
            writeln!(input, "info {oid}")?;
            let size = header(&mut output, &oid)?;
            let pin = if size > limit { None } else {
                remaining = remaining.checked_sub(size).ok_or_else(too_large)?;
                writeln!(input, "contents {oid}")?;
                if header(&mut output, &oid)? != size { return Err(invalid()); }
                bytes.resize(size as usize + 1, 0);
                output.read_exact(&mut bytes)?;
                if bytes.pop() != Some(b'\n') { return Err(invalid()); }
                Some(fingerprint(&bytes))
            };
            for (parent, path) in entries {
                files.push(ChangedFile { parent, path, fingerprint: pin });
            }
        }
        Ok(files)
    })
}
