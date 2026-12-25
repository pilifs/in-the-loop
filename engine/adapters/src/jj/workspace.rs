//! Resolve from the owner's saved workspace list. The child's pointer
//! alone cannot select a different repository's private history.
use crate::{git, Commit};
use std::{
    env, fs::File, io::{self, Error, ErrorKind, Read},
    os::unix::{ffi::OsStrExt, fs::OpenOptionsExt},
    path::{Component, Path, PathBuf}, process::{Command, Stdio},
};

pub struct Workspace {
    /// The actual workspace, which has no Git HEAD of its own.
    pub root: PathBuf,
    /// The worktree containing the jj repository.
    pub owner: PathBuf,
    /// The owner's common .git directory or jj's private bare Git store.
    pub git_dir: PathBuf,
    pub internal: bool,
    width: usize,
    parent: Option<String>,
}

impl Workspace {
    pub(super) fn saved(&self) -> io::Result<Commit> {
        let id = self.parent.as_deref().ok_or_else(invalid)?;
        let commit = git::resolve(&self.git_dir, id)?;
        if commit.id != id { return Err(invalid()); }
        Ok(commit)
    }

    /// Never interpret a workspace-relative name against the owner's HEAD.
    pub fn revision<'a>(&'a self, rev: &'a str) -> io::Result<&'a str> {
        if matches!(rev, "HEAD" | "jj:@-") {
            self.saved()?;
            return self.parent.as_deref().ok_or_else(invalid);
        }
        if rev.len() == self.width && git::full_id(rev) && rev.bytes().any(|b| b != b'0') { return Ok(rev); }
        Err(Error::new(ErrorKind::InvalidInput, "expected jj:@- or a full Git commit ID in this jj workspace"))
    }
}

fn invalid() -> Error { Error::new(ErrorKind::InvalidData, "unverified jj workspace or ambiguous saved parent") }

fn exists(path: &Path) -> io::Result<bool> {
    match path.symlink_metadata() {
        Ok(_) => Ok(true),
        Err(e) if e.kind() == ErrorKind::NotFound => Ok(false),
        Err(e) => Err(e),
    }
}

fn text(path: &Path) -> io::Result<String> {
    let file = File::options().read(true).custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK).open(path)?;
    if !file.metadata()?.is_file() { return Err(invalid()); }
    let mut value = String::new();
    if file.take(8193).read_to_string(&mut value)? > 8192 { return Err(invalid()); }
    let value = value.trim_end_matches(['\r', '\n']);
    if value.is_empty() || value.contains(['\0', '\n', '\r']) { return Err(invalid()); }
    Ok(value.to_owned())
}

// jj writes relative paths from the folder containing each pointer.
// Resolve ".." components, but do not follow a substituted symlink.
fn target(path: &Path) -> io::Result<PathBuf> {
    let mut dest = PathBuf::new();
    for component in path.parent().ok_or_else(invalid)?.join(text(path)?).components() {
        match component {
            Component::ParentDir => { if !dest.pop() { return Err(invalid()); } }
            _ => {
                dest.push(component);
                if !dest.symlink_metadata()?.is_dir() { return Err(invalid()); }
            }
        }
    }
    Ok(dest)
}

fn output(mut command: Command) -> io::Result<Vec<u8>> {
    const LIMIT: u64 = 1 << 20;
    let mut child = command.stdout(Stdio::piped()).spawn()?;
    let mut bytes = Vec::new();
    let read = child.stdout.take().unwrap().take(LIMIT + 1).read_to_end(&mut bytes);
    let status = child.wait()?;
    if read? as u64 > LIMIT || !status.success() { return Err(invalid()); }
    Ok(bytes)
}

fn check_git(at: &Path, common: &Path, bare: bool) -> io::Result<usize> {
    let mut git = git::reader("git", at);
    git.args(["-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", "-c", "fetch.bundleURI=",
              "rev-parse", "--path-format=absolute", "--git-common-dir", "--is-bare-repository", "--show-object-format"]);
    let answer = output(git)?;
    let rest = answer.strip_prefix(common.as_os_str().as_bytes()).ok_or_else(invalid)?;
    let mode: &[u8] = if bare { b"\ntrue\n" } else { b"\nfalse\n" };
    match rest.strip_prefix(mode) {
        Some(b"sha1\n") => Ok(40),
        Some(b"sha256\n") => Ok(64),
        _ => Err(invalid()),
    }
}

// An existing per-repo config ID needs its local registration. A fresh
// repository can have neither. Reject project settings in either case.
fn reader(owner: &Path, root: &Path) -> io::Result<Command> {
    let home = env::var_os("HOME").map(PathBuf::from).filter(|p| p.is_absolute()).ok_or_else(invalid)?;
    let config = env::var_os("XDG_CONFIG_HOME").map(PathBuf::from).filter(|p| p.is_absolute())
        .unwrap_or_else(|| home.join(".config"));
    let repo = owner.join(".jj/repo");
    if exists(&repo.join("config.toml"))? || exists(&owner.join(".jj/config.toml"))? { return Err(invalid()); }
    if exists(&repo.join("config-id"))? {
        let id = text(&repo.join("config-id"))?;
        if id.len() > 128 || !id.bytes().all(|b| b.is_ascii_hexdigit()) { return Err(invalid()); }
        let registered = config.join("jj/repos").join(id).join("metadata.binpb");
        if registered.starts_with(owner) || registered.starts_with(root) || registered.canonicalize()? != registered
            || !registered.symlink_metadata()?.is_file() {
            return Err(invalid());
        }
    }
    let mut jj = git::reader("jj", owner);
    jj.env("HOME", home).env("XDG_CONFIG_HOME", config).env("JJ_CONFIG", "")
        .args(["--no-pager", "--quiet", "--color", "never", "--ignore-working-copy", "--at-operation=@"]);
    Ok(jj)
}

// Establish unique membership even when the workspace is at the empty
// root or between merge parents. Only a default lookup needs a parent.
fn membership(owner: &Path, root: &Path, width: usize) -> io::Result<Option<String>> {
    let mut jj = reader(owner, root)?;
    jj.args(["workspace", "list", "-T", r#"root ++ "\0" ++ target.parents().map(|p| p.commit_id()).join(" ") ++ "\0""#]);
    let list = output(jj)?;
    let mut fields = list.strip_suffix(b"\0").ok_or_else(invalid)?.split(|&b| b == 0);
    let mut selected = None;
    while let Some(path) = fields.next() {
        let parents = fields.next().ok_or_else(invalid)?;
        if path == root.as_os_str().as_bytes() && selected.replace(parents).is_some() { return Err(invalid()); }
    }
    let parents = std::str::from_utf8(selected.ok_or_else(invalid)?).map_err(|_| invalid())?;
    if parents.is_empty() { return Ok(None); }
    if !parents.split(' ').all(|p| p.len() == width && git::full_id(p)) { return Err(invalid()); }
    let single = !parents.contains(' ') && parents.bytes().any(|b| b != b'0');
    Ok(single.then(|| parents.to_owned()))
}

fn store(root: &Path, linked: bool) -> io::Result<(PathBuf, PathBuf, bool, usize)> {
    if !root.join(".jj").symlink_metadata()?.is_dir()
        || !root.join(".jj/working_copy").symlink_metadata()?.is_dir()
        || !root.join(".jj/working_copy/checkout").symlink_metadata()?.is_file() {
        return Err(invalid());
    }
    let pointer = root.join(".jj/repo");
    let repo = if pointer.symlink_metadata()?.is_dir() { pointer } else { target(&pointer)? };
    let owner = repo.parent().and_then(Path::parent).ok_or_else(invalid)?;
    if repo != owner.join(".jj/repo") || owner != root && !linked && exists(&root.join(".git"))? { return Err(invalid()); }
    let store = repo.join("store");
    if !store.symlink_metadata()?.is_dir() { return Err(invalid()); }
    let git_dir = target(&store.join("git_target"))?;
    let internal = git_dir == store.join("git");
    let width = if internal {
        if linked || exists(&owner.join(".git"))? { return Err(invalid()); }
        check_git(&git_dir, &git_dir, true)?
    } else {
        if git_dir != owner.join(".git") || git::root(owner)? != owner { return Err(invalid()); }
        let width = check_git(owner, &git_dir, false)?;
        if linked {
            if !root.join(".git").symlink_metadata()?.is_file() || !git::worktrees(owner)?.iter().any(|at| at == root) {
                return Err(invalid());
            }
            if check_git(root, &git_dir, false)? != width { return Err(invalid()); }
        }
        width
    };
    Ok((owner.to_owned(), git_dir, internal, width))
}

pub(super) fn verified(root: &Path, linked: bool) -> io::Result<Workspace> {
    let (owner, git_dir, internal, width) = store(root, linked)?;
    let parent = membership(&owner, root, width)?;
    Ok(Workspace { root: root.to_owned(), owner, git_dir, parent, internal, width })
}

/// Find a jj workspace lacking its own .git. An ordinary Git worktree
/// keeps its own revision semantics. Never bypass an unverified jj marker
/// to pick up an unrelated Git repository farther up the directory tree.
pub fn workspace(cwd: &Path) -> io::Result<Option<Workspace>> {
    let here = cwd.canonicalize()?;
    for root in here.ancestors() {
        if exists(&root.join(".git"))? { return Ok(None); }
        if exists(&root.join(".jj"))? { return verified(root, false).map(Some); }
    }
    Ok(None)
}

/// A recorded replacement of this precise commit. A change ID or matching
/// tree cannot supply a predecessor. A squash can have more than one.
pub fn predecessors(cwd: &Path, oid: &str) -> io::Result<Option<(String, Vec<String>)>> {
    let root = cwd.canonicalize()?;
    if !exists(&root.join(".jj/repo"))? { return Ok(None); }
    if !git::full_id(oid) { return Err(invalid()); }
    let (owner, git_dir, _, width) = store(&root, root.join(".git").is_file())?;
    if oid.len() != width { return Err(invalid()); }
    if owner != root { let _ = membership(&owner, &root, width)?; }
    if git::resolve(&git_dir, oid)?.id != oid { return Err(invalid()); }
    let mut jj = reader(&owner, &root)?;
    jj.args(["evolog", "-r", oid, "-n", "1", "--no-graph", "-T",
        r#"commit.commit_id() ++ " " ++ operation.id() ++ " " ++ predecessors.map(|c| c.commit_id()).join(" ")"#]);
    let bytes = output(jj)?;
    let line = std::str::from_utf8(&bytes).map_err(|_| invalid())?.trim_end();
    let mut fields = line.split(' ');
    if fields.next() != Some(oid) { return Err(invalid()); }
    let operation = fields.next().ok_or_else(invalid)?;
    let hex = |id: &str| id.bytes().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f')) && id.bytes().any(|b| b != b'0');
    if operation.len() != 128 || !hex(operation) { return Err(invalid()); }
    let mut prior = Vec::new();
    for id in fields {
        if prior.len() == 64 || id.len() != oid.len() || !hex(id) || id == oid || prior.iter().any(|p| p == id) {
            return Err(invalid());
        }
        prior.push(id.to_owned());
    }
    Ok((!prior.is_empty()).then(|| (operation.to_owned(), prior)))
}
