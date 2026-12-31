//! A Git commit needs two observations from the same live Git process.
//! A ref transaction alone is not a commit, and post-commit carries no OID.
use super::{hooks, observations, origin};
use crate::Result;
use itl_engine::journal::sha256_hex;
use itl_local::{agents::{checkout, Switch}, provenance, Store};
use serde_json::json;
use std::{
    collections::HashSet, env, ffi::OsStr, fs::{self, File}, io::{self, Read, Seek, Write},
    os::unix::{ffi::OsStrExt, fs::{MetadataExt, OpenOptionsExt}}, path::{Path, PathBuf},
};

/// Match only a fixed vocabulary. Never accumulate command arguments or read
/// past the subcommand into message text, filenames or revision arguments.
fn word<'a>(bytes: &mut impl Iterator<Item = io::Result<u8>>, choices: &[&'a [u8]]) -> Result<Option<&'a [u8]>> {
    let mut possible = choices.to_vec();
    for (i, byte) in bytes.by_ref().enumerate() {
        let byte = byte?;
        if byte == 0 { return Ok(possible.into_iter().find(|s| s.len() == i)); }
        possible.retain(|s| s.get(i) == Some(&byte));
    }
    Err("missing Git command".into())
}

// A buffer would hold the message text after the subcommand.
#[allow(clippy::unbuffered_bytes)]
fn command(input: impl Read) -> Result<&'static str> {
    let mut bytes = input.take(64 * 1024).bytes();
    word(&mut bytes, &[])?; // argv[0]
    loop {
        match word(&mut bytes, &[b"commit", b"rebase", b"-c", b"-C", b"--no-pager", b"--no-optional-locks",
            b"--no-replace-objects", b"--no-lazy-fetch", b"--literal-pathspecs"])? {
            Some(b"commit") => return Ok("commit"),
            Some(b"rebase") => return Ok("rebase"),
            Some(b"-c" | b"-C") => { word(&mut bytes, &[])?; }
            Some(_) => (),
            None => return Err("not a supported Git command".into()),
        }
    }
}

// Linux stat field 2 (in parentheses) can itself contain a closing parenthesis.
fn process(id: &str) -> Result<(u32, u64)> {
    let bytes = fs::read(format!("/proc/{id}/stat"))?;
    let tail = bytes.rsplit(|b| *b == b')').next().ok_or("missing process")?;
    let mut fields = std::str::from_utf8(tail)?.split_ascii_whitespace();
    let parent = fields.nth(1).ok_or("missing parent")?.parse()?;
    let started = fields.nth(17).ok_or("missing process start")?.parse()?;
    Ok((parent, started))
}

fn executable(pid: u32, file: &Path) -> Result<bool> {
    let (actual, expected) = (fs::metadata(format!("/proc/{pid}/exe"))?, file.metadata()?);
    Ok(actual.dev() == expected.dev() && actual.ino() == expected.ino())
}

/// The installed wrapper runs in one /bin/sh directly under Git. Do not
/// search further up the tree for any Git that happens to be running.
// As in `command`, nothing past the script is read.
#[allow(clippy::unbuffered_bytes)]
fn git_process(root: &Path, common: &Path, hook: &str, action: &str) -> Result<(u32, u64)> {
    let shell = process("self")?.0;
    if !executable(shell, Path::new("/bin/sh"))? { return Err("unknown hook parent".into()); }
    // Another hook of the same Git process must not stand in for this one.
    // Linked worktrees receive the absolute path of the common hook.
    let script = common.join("hooks").join(hook);
    let relative = script.strip_prefix(root).unwrap_or(&script);
    let mut args = File::open(format!("/proc/{shell}/cmdline"))?.take(8192).bytes();
    word(&mut args, &[])?;
    if word(&mut args, &[script.as_os_str().as_bytes(), relative.as_os_str().as_bytes()])?.is_none() {
        return Err("unknown hook script".into());
    }
    let pid = process(&shell.to_string())?.0;
    let started = process(&pid.to_string())?.1;
    // Git prepends its own exec-path to the hook's PATH. That directory
    // may contain a different copy of Git from the one invoking this hook.
    let path = env::var_os("PATH").ok_or("missing PATH")?;
    let git = env::split_paths(&path).filter(|dir| dir.is_absolute()).any(|dir| {
        dir.join("git").canonicalize().is_ok_and(|exe| !exe.starts_with(root) && executable(pid, &exe).unwrap_or(false))
    });
    if !git || command(File::open(format!("/proc/{pid}/cmdline"))?)? != action
        || checkout(&fs::read_link(format!("/proc/{pid}/cwd"))?)?.0 != root {
        return Err("unconfirmed Git operation".into());
    }
    Ok((pid, started))
}

fn matches_checkout(root: &Path, common: &Path) -> Result<bool> {
    for (name, expected) in [("GIT_COMMON_DIR", common), ("GIT_WORK_TREE", root)] {
        if let Some(path) = env::var_os(name) {
            if root.join(path).canonicalize()? != expected { return Ok(false); }
        }
    }
    if let Some(path) = env::var_os("GIT_DIR") {
        let mut admin = root.join(".git");
        if !admin.is_dir() {
            let link = crate::capture::read_bounded(&admin, 8192)?;
            let target = link.strip_prefix(b"gitdir: ").ok_or("unknown Git link")?;
            let end = target.iter().rposition(|b| !matches!(b, b'\r' | b'\n')).ok_or("empty Git link")?;
            admin = root.join(OsStr::from_bytes(&target[..=end]));
        }
        if root.join(path).canonicalize()? != admin.canonicalize()? { return Ok(false); }
    }
    Ok(env::var_os("GIT_OBJECT_DIRECTORY").is_none() && env::var_os("GIT_NAMESPACE").is_none())
}

fn oid(bytes: &[u8]) -> Option<&str> {
    if !matches!(bytes.len(), 40 | 64) || !bytes.iter().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f')) { return None; }
    std::str::from_utf8(bytes).ok()
}

fn nonzero(value: &str) -> bool { value.bytes().any(|b| b != b'0') }

/// Detached HEAD, a branch, or both aliases for the very same update.
/// Git also clears AUTO_MERGE in a separate transaction before post-commit.
fn transaction(raw: &[u8]) -> Result<Option<(&str, &str)>> {
    let mut selected = None;
    let (mut head, mut branch) = (false, false);
    for line in raw.strip_suffix(b"\n").ok_or("incomplete update")?.split(|b| *b == b'\n') {
        let mut fields = line.split(|b| *b == b' ');
        let old = fields.next().and_then(oid).ok_or("invalid old object")?;
        let new = fields.next().and_then(oid).ok_or("invalid new object")?;
        let name = fields.next().ok_or("missing reference")?;
        if fields.next().is_some() || old.len() != new.len() { return Err("invalid update".into()); }
        if name != b"HEAD" && !name.starts_with(b"refs/heads/") { continue; }
        if name == b"HEAD" && !head { head = true; }
        else if name.starts_with(b"refs/heads/") && name.len() > b"refs/heads/".len() && !branch { branch = true; }
        else { return Err("ambiguous update".into()); }
        // An amend can reproduce its input byte-for-byte. The separate
        // post-commit notification still establishes a new occurrence.
        if !nonzero(new) || selected.is_some_and(|prior| prior != (old, new)) {
            return Err("no unique target".into());
        }
        selected = Some((old, new));
    }
    Ok(selected)
}

// Give each concurrent Git process its own slot. Reusing its PID reuses
// any abandoned slot, but the boot and start time inside must match too.
struct Slot { file: File, path: PathBuf, key: String }

impl Slot {
    fn open(root: &Path, process: (u32, u64), create: bool) -> Result<Self> {
        let dir = provenance::directory(root, create)?;
        let boot = fs::read("/proc/sys/kernel/random/boot_id")?;
        let namespace = fs::metadata("/proc/self/ns/pid")?.ino();
        let path = Store::location(root)?;
        let stream = path.file_name().and_then(OsStr::to_str).ok_or("unknown recording")?;
        let caller = hooks::caller(root).ok();
        let key = sha256_hex(&serde_json::to_vec(&(boot, namespace, process, stream, caller))?);
        let slot = sha256_hex(&serde_json::to_vec(&(namespace, process.0))?);
        let path = dir.join(format!("git-stage-{slot}"));
        let file = File::options().read(true).write(true).create(create).mode(0o600)
            .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK).open(&path)?;
        let meta = file.metadata()?;
        if !meta.is_file() || meta.mode() & 0o077 != 0 || meta.nlink() != 1 || meta.uid() != dir.metadata()?.uid() {
            return Err("unsafe operation slot".into());
        }
        file.try_lock()?;
        Ok(Self { file, path, key })
    }

    fn read(&self) -> Result<String> {
        let mut text = String::new();
        (&self.file).take(256).read_to_string(&mut text)?;
        if text.len() == 256 { return Err("oversized operation slot".into()); }
        Ok(text)
    }

    fn save(mut self, update: Option<(&str, &str)>) -> Result<()> {
        let previous = self.read()?;
        let pair = update.map_or(String::new(), |(old, new)| format!(" {old} {new}"));
        let mut next = format!("{}{pair}\n", self.key);
        if previous == next { return Ok(()); }
        if previous.starts_with(&self.key) { next = format!("{}\n", self.key); }
        self.file.set_len(0)?;
        self.file.rewind()?;
        self.file.write_all(next.as_bytes())?;
        Ok(())
    }

    fn consume(self) -> Result<String> {
        let text = self.read()?;
        let record = text.strip_prefix(&self.key).ok_or("different Git operation")?;
        fs::remove_file(self.path)?;
        let pair = record.strip_suffix('\n').and_then(|s| s.strip_prefix(' ')).and_then(|s| s.split_once(' '));
        let (_, candidate) = pair.ok_or("ambiguous Git operation")?;
        Ok(oid(candidate.as_bytes()).filter(|id| nonzero(id)).ok_or("invalid candidate")?.into())
    }
}

fn rewritten(raw: &[u8]) -> Result<Vec<(String, String)>> {
    let mut seen = HashSet::new();
    let mut pairs = Vec::new();
    let mut width = None;
    for line in raw.strip_suffix(b"\n").ok_or("incomplete rewrite")?.split(|b| *b == b'\n') {
        // Trailing metadata belongs to Git. Never copy or interpret it.
        let mut fields = line.splitn(3, |b| *b == b' ');
        let old = fields.next().and_then(oid).ok_or("invalid old object")?;
        let new = fields.next().and_then(oid).ok_or("invalid new object")?;
        if !nonzero(old) || !nonzero(new) || old.len() != new.len() || width.is_some_and(|n| n != old.len()) {
            return Err("invalid rewrite mapping".into());
        }
        width = Some(new.len());
        if old != new && seen.insert((old, new)) { pairs.push((old.to_owned(), new.to_owned())); }
    }
    Ok(pairs)
}

/// A failed observer must never hold up Git, including when Git still
/// has input to write and recording is off.
pub(crate) fn run(args: &[&str]) -> Result<()> {
    let mut input = io::stdin().lock();
    let result = observe(args, &mut input);
    if args != ["post-commit"] { let _ = io::copy(&mut input, &mut io::sink()); }
    result
}

fn observe(args: &[&str], input: &mut impl Read) -> Result<()> {
    if hooks::switched_off() || env::var_os("ITL_WRITER_SERVICE").is_some() { return Ok(()); }
    let action = match args {
        ["reference-transaction", "committed"] | ["post-commit"] | ["post-rewrite", "amend"] => "commit",
        ["post-rewrite", "rebase"] => "rebase",
        _ => return Ok(()),
    };
    let (root, git) = checkout(&env::current_dir()?)?;
    if !crate::agents::git::enabled(&root)? || !matches_checkout(&root, &git)? { return Ok(()); }
    let process = git_process(&root, &git, args[0], action)?;
    if args == ["post-commit"] {
        let candidate = Slot::open(&root, process, false)?.consume()?;
        let caller = super::worker::capture().ok().or_else(||
            Switch::of(&root, &git).is_ok_and(|s| s.is_on()).then(origin::capture).and_then(Result::ok))
            .unwrap_or_else(|| json!({"version":1,"basis":"unavailable","gap":"unavailable"}));
        return observations::commit(&root, &candidate, caller);
    }
    const LIMIT: u64 = 1024 * 1024;
    let mut raw = Vec::new();
    input.take(LIMIT + 1).read_to_end(&mut raw)?;
    let complete = raw.len() as u64 <= LIMIT;
    if let ["post-rewrite", kind] = args {
        if !complete { return Err("oversized rewrite".into()); }
        let pairs = rewritten(&raw)?;
        if pairs.is_empty() || *kind == "amend" && pairs.len() != 1 { return Ok(()); }
        return observations::rewrite(&root, kind, &pairs);
    }
    let update = match complete.then(|| transaction(&raw)) {
        Some(Ok(None)) => return Ok(()),
        Some(Ok(pair)) => pair,
        _ => None,
    };
    Slot::open(&root, process, true)?.save(update)
}

#[test]
fn callbacks_require_the_actual_git_command() {
    assert_eq!(command(&b"git\0-C\0tree\0-c\0user.name=A\0-c\0user.email=a@example.invalid\0commit\0--amend\0"[..]).unwrap(), "commit");
    assert_eq!(command(&b"git\0--no-pager\0rebase\0--continue\0"[..]).unwrap(), "rebase");
    for verb in ["branch", "tag", "reset", "update-ref", "hook", "alias"] {
        assert!(command(format!("git\0{verb}\0run\0post-rewrite\0rebase\0").as_bytes()).is_err());
    }
    assert!(command(&b"git\0-c\0commit\0"[..]).is_err());
}

#[test]
fn a_commit_update_is_unambiguous_and_rewrite_pairs_stay_distinct() {
    for width in [40, 64] {
        let (zero, old, new, other) = ("0".repeat(width), "a".repeat(width), "b".repeat(width), "c".repeat(width));
        let update = |text: String| transaction(text.as_bytes()).ok().flatten().map(|(_, id)| id.to_owned());
        assert_eq!(transaction(format!("{zero} {zero} AUTO_MERGE\n").as_bytes()).unwrap(), None);
        assert_eq!(update(format!("{zero} {new} refs/heads/main\n")).as_ref(), Some(&new));
        assert_eq!(update(format!("{old} {new} HEAD\n")).as_ref(), Some(&new));
        assert_eq!(update(format!("{new} {new} HEAD\n")).as_ref(), Some(&new));
        let branch = format!("{old} {new} refs/heads/main\n");
        assert_eq!(update(format!("{branch}{old} {new} HEAD\n")).as_ref(), Some(&new));
        for bad in [format!("{branch}{old} {other} HEAD\n"), format!("{old} {zero} HEAD\n"),
                    format!("{old} {new} refs/tags/tag\n"), format!("{old} {new} HEAD"),
                    format!("{old} short HEAD\n"), format!("{old} {new} HEAD extra\n")] {
            assert!(update(bad).is_none());
        }
        let mappings = format!("{old} {new} optional details\n{old} {new}\n{other} {new}\n{new} {new}\n");
        assert_eq!(rewritten(mappings.as_bytes()).unwrap(), [(old.clone(), new.clone()), (other, new.clone())]);
        assert!(rewritten(format!("{new} {zero}\n").as_bytes()).is_err());
        assert!(rewritten(format!("{old} {new}\n{new} short\n").as_bytes()).is_err());
    }
}
