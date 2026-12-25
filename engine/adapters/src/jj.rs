//! Resolve saved jj revisions and check ownership of secondary workspaces.
#![forbid(unsafe_code)]

mod workspace;
pub use workspace::{predecessors, workspace, Workspace};

use crate::{git, Commit};
use std::env;
use std::fs;
use std::io::{self, Error, ErrorKind};
use std::path::{Path, PathBuf};

fn explicit(rev: &str) -> bool {
    matches!(rev, "@" | "@-")
        || ((4..=64).contains(&rev.len())
            && (rev.bytes().all(|b| b.is_ascii_hexdigit())
                || rev.bytes().all(|b| (b'k'..=b'z').contains(&b))))
}

/// Resolve `@`, `@-`, or an unambiguous commit/change ID prefix. The saved
/// working-copy revision may lag the files on disk. Never snapshot either.
pub fn resolve(cwd: &Path, revision: &str) -> io::Result<Commit> {
    if !explicit(revision) {
        return Err(Error::new(
            ErrorKind::InvalidInput,
            "expected @, @- or a jj ID of at least four characters",
        ));
    }
    if revision == "@-" {
        if let Some(ws) = workspace(cwd)? { return git::resolve(&ws.git_dir, &ws.parent); }
    }
    let root = git::root(cwd)?;
    let repo = root.join(".jj/repo");
    if revision == "@-" && root.join(".git").is_file() && repo.is_file() {
        let ws = workspace::verified(&root, true)?;
        return git::resolve(&root, &ws.parent);
    }
    let store = repo.join("store");
    let target = fs::read_to_string(store.join("git_target"))?;
    if store.join(target.trim_end()).canonicalize()? != root.join(".git").canonicalize()? {
        return Err(Error::new(ErrorKind::InvalidInput, "expected colocated jj and Git"));
    }

    // Even a read can cause jj to register a repo in a fresh home. Require
    // the existing registration on versions with per-repo config IDs.
    let home = env::var_os("HOME").map(PathBuf::from).filter(|p| p.is_absolute())
        .ok_or_else(|| Error::new(ErrorKind::NotFound, "jj home unavailable"))?;
    let config = env::var_os("XDG_CONFIG_HOME").map(PathBuf::from).filter(|p| p.is_absolute())
        .unwrap_or_else(|| home.join(".config"));
    if repo.join("config-id").try_exists()? {
        let id = fs::read_to_string(repo.join("config-id"))?;
        if id.is_empty() || !id.bytes().all(|b| b.is_ascii_hexdigit())
            || !config.join("jj/repos").join(id).join("metadata.binpb").is_file()
        {
            return Err(Error::new(ErrorKind::NotFound, "jj repository is not registered locally"));
        }
    }

    // Pin the operation selector too: jj normally merges divergent operations
    // when opening a workspace. Two rows suffice to detect an ambiguous result.
    let output = git::reader("jj", &root)
        .env("HOME", home)
        .env("XDG_CONFIG_HOME", config)
        .env("JJ_CONFIG", "")
        .args([
            "--no-pager", "--quiet", "--color", "never", "--ignore-working-copy",
            "--at-operation=@", "log", "--no-graph", "--limit", "2",
            "-r", revision, "-T", r#"self.commit_id() ++ " " ++ self.change_id() ++ "\n""#,
        ])
        .output()?;
    let invalid = || Error::new(ErrorKind::NotFound, "expected exactly one saved jj commit");
    let line = std::str::from_utf8(&output.stdout).map_err(|_| invalid())?.trim_end();
    let (id, change) = line.split_once(' ').ok_or_else(invalid)?;
    if !output.status.success() || !git::full_id(id) || change.contains('\n')
        || !(revision.starts_with('@') || id.starts_with(revision) || change.starts_with(revision))
    {
        return Err(invalid());
    }
    git::resolve(&root, id)
}
