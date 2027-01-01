//! Local objects through fixed Git plumbing commands. No shell or path patterns.
#![forbid(unsafe_code)]

mod changed;
pub use changed::{changed_files, ChangedFile};
mod nearest;
mod ranges;
pub use ranges::{objects, outside, ranges};

use crate::Commit;
use std::env;
use std::ffi::OsString;
use std::io::{self, Error, ErrorKind, Read};
use std::os::unix::ffi::OsStringExt;
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};

/// Keep inherited repository overrides, trace destinations, and injected
/// configuration out of both history readers. Trust binaries on PATH.
pub(crate) fn reader(tool: &str, cwd: &Path) -> Command {
    let mut cmd = Command::new(tool);
    let path = env::var_os("PATH").unwrap_or_default();
    // A relative PATH entry would search the inspected worktree for tools.
    let dirs = env::split_paths(&path).filter(|p| p.is_absolute());
    let path = env::join_paths(dirs).ok().filter(|p| !p.is_empty())
        .unwrap_or_else(|| "/usr/bin:/bin".into());
    cmd.current_dir(cwd)
        .env_clear()
        .env("PATH", path)
        .env("LC_ALL", "C")
        .env("GIT_CONFIG_NOSYSTEM", "1")
        .env("GIT_CONFIG_GLOBAL", "/dev/null")
        .env("GIT_ALLOW_PROTOCOL", "")
        .env("GIT_TERMINAL_PROMPT", "0")
        .env("GIT_OPTIONAL_LOCKS", "0")
        .env("GIT_NO_LAZY_FETCH", "1")
        .env("GIT_NO_REPLACE_OBJECTS", "1")
        .env("GIT_GRAFT_FILE", "/dev/null")
        .stdin(Stdio::null())
        .stderr(Stdio::null());
    cmd
}

fn git(cwd: &Path) -> Command {
    let mut cmd = reader("git", cwd);
    // The option --no-lazy-fetch needs Git 2.45. GIT_NO_LAZY_FETCH does the
    // same, but an older Git may ignore it and start a fetch for a missing
    // object. The empty protocol list refuses that fetch, though only after
    // Git has read a configured bundle address. Clear that address too.
    cmd.args([
        "--no-pager",
        "--no-optional-locks",
        "--no-replace-objects",
        "-c", "core.hooksPath=/dev/null",
        "-c", "core.fsmonitor=false",
        "-c", "log.showSignature=false",
        "-c", "fetch.bundleURI=",
    ]);
    cmd
}

// Close both pipes before waiting so Git can exit after a limit or
// protocol error. Never return partial results from a failed command.
fn read_git<T>(cmd: &mut Command, read: impl FnOnce(&mut Child) -> io::Result<T>) -> io::Result<T> {
    let mut child = cmd.stdout(Stdio::piped()).spawn()?;
    let result = read(&mut child);
    drop(child.stdin.take());
    drop(child.stdout.take());
    let status = child.wait()?;
    let value = result?;
    if !status.success() {
        return Err(Error::new(ErrorKind::NotFound, "Git requires local commits, parents and blobs"));
    }
    Ok(value)
}

/// Discover a non-bare Git worktree. This starts Git only where its answer is not certain.
pub fn root(cwd: &Path) -> io::Result<PathBuf> { nearest::worktree(cwd).map_or_else(|| ask(cwd), Ok) }

/// Worktree registrations are only leads. Callers must check the owning Git
/// directory before using one, since a path can have changed hands.
pub fn worktrees(cwd: &Path) -> io::Result<Vec<PathBuf>> {
    const BYTES: u64 = 1 << 20;
    let invalid = || Error::new(ErrorKind::InvalidData, "invalid or oversized Git worktree list");
    let raw = read_git(git(cwd).args(["worktree", "list", "--porcelain", "-z"]), |child| {
        let mut raw = Vec::new();
        child.stdout.take().unwrap().take(BYTES + 1).read_to_end(&mut raw)?;
        if raw.len() as u64 > BYTES || !raw.ends_with(b"\0\0") { return Err(invalid()); }
        Ok(raw)
    })?;
    let mut roots = Vec::new();
    for field in raw.split(|&b| b == 0) {
        let Some(path) = field.strip_prefix(b"worktree ") else { continue };
        let root = PathBuf::from(OsString::from_vec(path.to_vec()));
        if !root.is_absolute() || roots.len() == 1024 { return Err(invalid()); }
        roots.push(root);
    }
    Ok(roots)
}

// Preserve non-UTF-8 paths and embedded newlines.
fn ask(cwd: &Path) -> io::Result<PathBuf> {
    let mut result = git(cwd).args(["rev-parse", "--show-toplevel"]).output()?;
    if !result.status.success() || result.stdout.pop() != Some(b'\n') {
        return Err(Error::new(ErrorKind::NotFound, "no readable Git worktree"));
    }
    let path = PathBuf::from(OsString::from_vec(result.stdout));
    if !path.is_absolute() {
        return Err(Error::new(ErrorKind::InvalidData, "invalid Git worktree"));
    }
    Ok(path)
}

/// Name the checked-out branch. None if HEAD is detached.
pub fn branch(cwd: &Path) -> io::Result<Option<String>> {
    let result = git(cwd).args(["symbolic-ref", "--quiet", "--short", "HEAD"]).output()?;
    match result.status.code() {
        Some(0) => Ok(Some(String::from_utf8_lossy(&result.stdout).trim_end().to_owned())),
        Some(1) => Ok(None),
        _ => Err(Error::new(ErrorKind::InvalidData, "unreadable Git HEAD")),
    }
}

pub(crate) fn full_id(id: &str) -> bool {
    matches!(id.len(), 40 | 64) && id.bytes().all(|b| b.is_ascii_hexdigit())
}

/// A whole ID or its start, which is what Git, jj and most tools print.
fn begins_id(id: &str) -> bool { (7..=64).contains(&id.len()) && id.bytes().all(|b| b.is_ascii_hexdigit()) }

// Deliberately exclude arbitrary revision expressions (including file lookups,
// reflog selectors, ranges and option-like arguments).
fn valid(revision: &str) -> bool {
    if revision == "HEAD" || begins_id(revision) {
        return true;
    }
    revision
        .strip_prefix("HEAD~")
        .or_else(|| revision.strip_prefix("HEAD^"))
        .is_some_and(|n| n.bytes().all(|b| b.is_ascii_digit()) && n.parse::<u32>().is_ok())
}

/// Resolve HEAD, HEAD~N, HEAD^N or a commit ID, of which the first seven or more digits are enough.
pub fn resolve(cwd: &Path, revision: &str) -> io::Result<Commit> {
    read(cwd, revision, None, 1)?
        .pop()
        .ok_or_else(|| Error::new(ErrorKind::NotFound, "no local commit"))
}

/// The tree of a particular local commit. Reject abbreviated IDs even
/// when they would happen to be unambiguous in this object store.
pub fn tree(cwd: &Path, commit: &str) -> io::Result<String> {
    if !full_id(commit) { return Err(Error::new(ErrorKind::InvalidInput, "expected a full commit ID")); }
    let result = git(cwd).args(["rev-list", "--no-walk", "--no-commit-header", "--format=%H %T", commit, "--"]).output()?;
    let absent = || Error::new(ErrorKind::NotFound, "commit tree unavailable locally");
    let line = std::str::from_utf8(&result.stdout).map_err(|_| absent())?;
    let (id, tree) = line.trim_end().split_once(' ').ok_or_else(absent)?;
    if !result.status.success() || !id.eq_ignore_ascii_case(commit) || !full_id(tree) || tree.len() != id.len() {
        return Err(absent());
    }
    Ok(tree.to_owned())
}

/// Read one literal, repository-relative regular file from a resolved commit.
/// Check mode and size on the tree entry before requesting raw blob bytes.
pub fn file(cwd: &Path, commit: &str, path: &str, limit: u64) -> io::Result<Vec<u8>> {
    if !full_id(commit) || path.split('/').any(|part| matches!(part, "" | "." | "..")) {
        return Err(Error::new(ErrorKind::InvalidInput, "expected a full commit ID and repository-relative file"));
    }
    let result = git(cwd).args(["--literal-pathspecs", "ls-tree", "--full-tree", "-zl", commit, "--", path]).output()?;
    let unavailable = || Error::new(ErrorKind::NotFound, "expected a regular file available in that local commit");
    if !result.status.success() { return Err(unavailable()); }
    let mut entry = result.stdout.splitn(2, |&b| b == b'\t');
    let header = std::str::from_utf8(entry.next().unwrap()).map_err(|_| unavailable())?;
    let fields: Vec<_> = header.split_ascii_whitespace().collect();
    let ["100644" | "100755", "blob", oid, size] = fields.as_slice() else { return Err(unavailable()); };
    if !full_id(oid) || entry.next().and_then(|name| name.strip_suffix(&[0])) != Some(path.as_bytes()) {
        return Err(unavailable());
    }
    let size = size.parse::<u64>().map_err(|_| unavailable())?;
    if size > limit {
        return Err(Error::new(ErrorKind::InvalidData, format!("committed file exceeds {limit} bytes")));
    }
    let blob = git(cwd).args(["cat-file", "blob", oid]).output()?;
    if !blob.status.success() || blob.stdout.len() as u64 != size { return Err(unavailable()); }
    Ok(blob.stdout)
}

/// Read up to `limit` reachable commits, starting with the requested tip.
/// A shallow boundary retains the actual parent IDs, even if absent locally.
pub fn log(cwd: &Path, revision: &str, limit: usize) -> io::Result<Vec<Commit>> {
    let mut commits = read(cwd, revision, None, limit)?;
    if limit > 1 {
        // A shallow boundary looks like a root during traversal. Never turn
        // that local absence into a permanent claim that the commit is a root.
        for item in commits.iter_mut().filter(|item| item.parents.is_empty()) {
            *item = resolve(cwd, &item.id)?;
        }
    }
    Ok(commits)
}

/// A commit and, if it merges others, those that it brings in, up to `limit` and the newest first.
pub fn merged(cwd: &Path, commit: &Commit, limit: usize) -> Vec<Commit> {
    let own = || vec![commit.clone()];
    let [first, _, ..] = commit.parents.as_slice() else { return own() };
    // A shallow clone can lack the parents.
    read(cwd, &commit.id, Some(first), limit).unwrap_or_else(|_| own())
}

/// A commit's message and when it was made, in seconds since 1970. Whoever wrote the message can have said anything.
pub struct Message {
    pub id: String,
    pub seconds: u64,
    pub text: String,
}

fn writer_head(cwd: &Path, name: &str) -> io::Result<Option<String>> {
    let invalid = || Error::new(ErrorKind::InvalidData, "invalid Git writer ref");
    // Pin the exact ref before walking. A branch with the same spelling
    // must not supply evidence in a repository without a writer.
    let tip = git(cwd).args(["show-ref", "--verify", "--hash", name]).output()?;
    if !tip.status.success() {
        // --quiet distinguishes absence (1) from a broken object (128).
        let status = git(cwd).args(["show-ref", "--verify", "--quiet", name]).status()?;
        return if status.code() == Some(1) { Ok(None) } else { Err(invalid()) };
    }
    let tip = std::str::from_utf8(&tip.stdout).map_err(|_| invalid())?.trim_end();
    if !full_id(tip) { return Err(invalid()); }
    Ok(Some(tip.to_owned()))
}

/// Pin the private landing record separately from the descriptor journal.
pub fn landing_head(cwd: &Path) -> io::Result<Option<String>> { writer_head(cwd, "refs/itl/writer/v1/record") }

/// Pin the descriptor journal of the canonical line.
pub fn descriptor_head(cwd: &Path) -> io::Result<Option<String>> { writer_head(cwd, "refs/itl/writer/v1/journal") }

/// The private authority refs relevant to line replacements. Do not
/// follow symbolic aliases, or accept a branch with a similar spelling.
pub fn writer_refs(cwd: &Path) -> io::Result<std::collections::BTreeMap<String, String>> {
    let mut cmd = git(cwd);
    cmd.args(["for-each-ref", "--format=%(refname:strip=4) %(objectname) %(symref)", "--count=69"]);
    cmd.args(["base", "line", "control", "journal", "retained/"].map(|name| format!("refs/itl/writer/v1/{name}")));
    let mut refs = std::collections::BTreeMap::new();
    let result = cmd.output()?;
    if !result.status.success() { return Err(invalid_record()); }
    for row in std::str::from_utf8(&result.stdout).map_err(|_| invalid_record())?.lines() {
        let (name, oid) = row.strip_suffix(' ').and_then(|line| line.split_once(' ')).ok_or_else(invalid_record)?;
        if refs.len() >= 68 || !full_id(oid) || !(matches!(name, "base" | "line" | "control" | "journal")
            || name.strip_prefix("retained/").is_some_and(full_id)) { return Err(invalid_record()); }
        refs.insert(name.to_owned(), oid.to_owned());
    }
    Ok(refs)
}

/// The ordered IDs in the descriptor chain. Never open the messages of
/// the commits on the line itself or walk beyond the initialized journal.
pub fn writer_chain(cwd: &Path, base: &str, head: &str) -> io::Result<Vec<String>> {
    if !full_id(base) || !full_id(head) || head.len() != base.len() { return Err(invalid_record()); }
    let mut cmd = git(cwd);
    cmd.env("GIT_SHALLOW_FILE", "").args(["-c", "core.commitGraph=false", "rev-list", "--parents",
        "--first-parent", "--max-count=65536", head, &format!("^{base}"), "--"]);
    let data = read_git(&mut cmd, |child| {
        let mut bytes = Vec::new();
        child.stdout.take().unwrap().take((9 << 20) + 1).read_to_end(&mut bytes)?;
        if bytes.len() > 9 << 20 { return Err(invalid_record()); }
        Ok(bytes)
    })?;
    let mut ids = vec![head.to_owned()];
    for line in std::str::from_utf8(&data).map_err(|_| invalid_record())?.lines() {
        let (id, parent) = line.split_once(' ').ok_or_else(invalid_record)?;
        if ids.last().unwrap() != id || !full_id(parent) || parent.len() != id.len() { return Err(invalid_record()); }
        ids.push(parent.to_owned());
    }
    if ids.last().unwrap() != base { return Err(invalid_record()); }
    ids.reverse();
    Ok(ids)
}

const RECORD_LIMIT: usize = 4096;

fn invalid_record() -> Error { Error::new(ErrorKind::InvalidData, "invalid Git landing record") }

fn record_messages(cmd: &mut Command) -> io::Result<Vec<(Message, String)>> {
    const BYTES: u64 = 16 << 20;
    let raw = read_git(cmd, |child| {
        let mut raw = Vec::new();
        child.stdout.take().unwrap().take(BYTES + 1).read_to_end(&mut raw)?;
        if raw.len() as u64 > BYTES { return Err(Error::new(ErrorKind::InvalidData, "landing record exceeds 16 MiB")); }
        Ok(raw)
    })?;
    let text = std::str::from_utf8(&raw).map_err(|_| invalid_record())?;
    let mut records = Vec::new();
    for entry in text.strip_suffix("\0\n").ok_or_else(invalid_record)?.split("\0\n") {
        let mut fields = entry.split('\0');
        let (Some(id), Some(parent), Some(seconds), Some(body), None) =
            (fields.next(), fields.next(), fields.next(), fields.next(), fields.next()) else { return Err(invalid_record()); };
        if !full_id(id) || records.len() >= RECORD_LIMIT
            || !parent.is_empty() && (parent.len() != id.len() || !full_id(parent)) {
            return Err(invalid_record());
        }
        let seconds = seconds.parse().map_err(|_| invalid_record())?;
        records.push((Message { id: id.to_owned(), seconds, text: body.to_owned() }, parent.to_owned()));
    }
    Ok(records)
}

fn record_command(cwd: &Path) -> Command {
    let mut cmd = git(cwd);
    cmd.env("GIT_SHALLOW_FILE", "").args(["rev-list", "--no-commit-header", "--format=%H%x00%P%x00%ct%x00%B%x00"]);
    cmd
}

/// Read a bounded page of a pinned chain, newest first, and return the
/// first omitted parent. A rewind or fork cannot extend a saved checkpoint.
pub fn landing_suffix(cwd: &Path, tip: &str, after: Option<&str>) -> io::Result<(Vec<Message>, Option<String>)> {
    if !full_id(tip) || after.is_some_and(|id| id.len() != tip.len() || !full_id(id)) { return Err(invalid_record()); }
    if Some(tip) == after { return Ok((vec![], Some(tip.to_owned()))); }
    let mut cmd = record_command(cwd);
    cmd.args(["--first-parent", &format!("--max-count={RECORD_LIMIT}"), tip]).args(after.map(|id| format!("^{id}"))).arg("--");
    let mut records = Vec::new();
    let mut expected = tip.to_owned();
    for (record, parent) in record_messages(&mut cmd)? {
        if record.id != expected { return Err(invalid_record()); }
        records.push(record);
        expected = parent;
    }
    let parent = (!expected.is_empty()).then_some(expected);
    if parent.as_deref() != after && (records.len() != RECORD_LIMIT || parent.is_none()) { return Err(invalid_record()); }
    Ok((records, parent))
}

/// Read just the immutable records selected by a local index, in the
/// requested order. Detect missing objects even on a warm lookup.
pub fn landing_messages(cwd: &Path, ids: &[String]) -> io::Result<Vec<Message>> {
    if ids.is_empty() { return Ok(vec![]); }
    if ids.len() > RECORD_LIMIT || !ids.iter().all(|id| full_id(id)) { return Err(invalid_record()); }
    let rows = record_messages(record_command(cwd).arg("--no-walk=unsorted").args(ids).arg("--"))?;
    if !rows.iter().map(|(m, _)| &m.id).eq(ids) { return Err(invalid_record()); }
    Ok(rows.into_iter().map(|(message, _)| message).collect())
}

/// A bounded suffix of the private landing record, newest first. The flag
/// says that older records were omitted. Only a missing ref gives no rows.
pub fn landing_records(cwd: &Path) -> io::Result<(Vec<Message>, bool)> {
    let Some(tip) = landing_head(cwd)? else { return Ok((Vec::new(), false)); };
    let (records, parent) = landing_suffix(cwd, &tip, None)?;
    Ok((records, parent.is_some()))
}

/// The messages of these commits, in their order.
pub fn messages(cwd: &Path, commits: &[Commit]) -> io::Result<Vec<Message>> {
    if commits.is_empty() { return Ok(vec![]); }
    if commits.iter().any(|commit| !full_id(&commit.id)) { return Err(Error::new(ErrorKind::InvalidInput, "expected full commit IDs")); }
    let output = git(cwd).args(["rev-list", "--no-walk=unsorted", "--no-commit-header", "--format=%H%x00%ct%x00%B%x00"])
        .args(commits.iter().map(|commit| &commit.id)).arg("--").output()?;
    if !output.status.success() { return Err(Error::new(ErrorKind::NotFound, "Git commit messages unavailable locally")); }
    let text = String::from_utf8_lossy(&output.stdout);
    let mut fields = text.split('\0');
    let mut found = Vec::new();
    while let (Some(id), Some(seconds), Some(text)) = (fields.next(), fields.next(), fields.next()) {
        found.push(Message { id: id.trim_start().to_owned(), seconds: seconds.parse().unwrap_or(0), text: text.to_owned() });
    }
    Ok(found)
}

fn read(cwd: &Path, revision: &str, without: Option<&str>, limit: usize) -> io::Result<Vec<Commit>> {
    if !valid(revision) || !(1..=100_000).contains(&limit) {
        return Err(Error::new(
            ErrorKind::InvalidInput,
            "expected HEAD, HEAD~N, HEAD^N or a commit ID and a limit of 1..=100000",
        ));
    }
    let mut cmd = git(cwd);
    cmd.args(["rev-list", "--parents", &format!("--max-count={limit}")]);
    if limit == 1 {
        // Read the object's parent list without trying to visit its parents.
        cmd.env("GIT_SHALLOW_FILE", "").arg("--no-walk");
    }
    let output = cmd.arg(revision).args(without.map(|id| format!("^{id}"))).arg("--").output()?;
    if !output.status.success() || output.stdout.is_empty() {
        return Err(Error::new(ErrorKind::NotFound, "Git commit history unavailable locally"));
    }
    let invalid = || Error::new(ErrorKind::InvalidData, "invalid Git ancestry");
    let text = std::str::from_utf8(&output.stdout).map_err(|_| invalid())?;
    let mut commits = Vec::new();
    for row in text.lines() {
        let mut fields = row.split(' ');
        let id = fields.next().ok_or_else(invalid)?;
        if !full_id(id) || fields.clone().any(|p| p.len() != id.len() || !full_id(p)) {
            return Err(invalid());
        }
        commits.push(Commit { id: id.to_owned(), parents: fields.map(str::to_owned).collect() });
    }
    let tip = commits.first().ok_or_else(invalid)?;
    // A branch can have a name that reads like an ID.
    if commits.len() > limit || (begins_id(revision) && !tip.id.starts_with(&revision.to_ascii_lowercase())) {
        return Err(invalid());
    }
    Ok(commits)
}
