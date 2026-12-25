//! Ordinary Git recording is opt-in per user and Git store. The private
//! manifest binds each hook to both its contents and its original inode.
use crate::Result;
use itl_engine::journal::sha256_hex;
use itl_local::{agents::checkout, fresh, provenance};
use std::{
    env, fs::{self, DirBuilder, File, Metadata}, io::{ErrorKind, Read, Write},
    os::{fd::AsRawFd, unix::{ffi::OsStrExt, fs::{DirBuilderExt, MetadataExt, OpenOptionsExt, PermissionsExt}}},
    path::{Path, PathBuf}, process::{Command, Stdio},
};

const HOOKS: [&str; 3] = ["reference-transaction", "post-commit", "post-rewrite"];
const SWITCH: &str = "git-hooks-v1";
const LIMIT: u64 = 8192;
type Manifest = [String; HOOKS.len()];

fn uid() -> Result<u32> { Ok(fs::metadata("/proc/self")?.uid()) }

// Keep the directory open throughout a change. Never follow a redirected
// hooks folder, including when a concurrent edit replaces the directory.
fn directory(at: &Path) -> Result<File> {
    let dir = File::options().read(true).custom_flags(libc::O_DIRECTORY | libc::O_NOFOLLOW).open(at)?;
    let meta = dir.metadata()?;
    let owner = uid()?;
    let enclosed = || fs::read_link(path(&dir)).is_ok_and(|real| real.ancestors().skip(1).any(|p|
        p.symlink_metadata().is_ok_and(|m| m.is_dir() && m.uid() == owner && m.mode() & 0o077 == 0)));
    if meta.uid() != owner || meta.mode() & 0o002 != 0 || meta.mode() & 0o020 != 0 && !enclosed() {
        return Err("unsafe Git directory ownership or write permissions".into());
    }
    Ok(dir)
}

fn path(dir: &File) -> PathBuf { PathBuf::from(format!("/proc/self/fd/{}", dir.as_raw_fd())) }

fn hooks(git: &Path, create: bool) -> Result<File> {
    let common = directory(git)?;
    let folder = path(&common).join("hooks");
    if create {
        match DirBuilder::new().mode(0o700).create(&folder) {
            Err(e) if e.kind() == ErrorKind::AlreadyExists => (),
            other => other?,
        }
    }
    directory(&folder)
}

fn owner(root: &Path) -> Result<PathBuf> {
    let dot = root.join(".git").symlink_metadata()?;
    if dot.uid() != uid()? || !(dot.is_dir() || dot.is_file() && dot.nlink() == 1)
        || ["GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_CONFIG"].iter().any(|key| env::var_os(key).is_some()) {
        return Err("expected an ordinary Git checkout without directory overrides".into());
    }
    let program = super::on_path("git", None).ok_or("no Git on PATH")?;
    if program.starts_with(root) || program.canonicalize()?.starts_with(root) {
        return Err("Git must be outside this checkout".into());
    }
    // A gitdir pointer alone cannot authorize a change to somebody else's hooks.
    if !itl_adapters::git::worktrees(root)?.iter().any(|at| at == root) {
        return Err("this checkout is not a registered Git worktree".into());
    }
    Ok(program)
}

// Use the user's effective configuration, including conditional includes,
// global settings and command-line configuration passed through the environment.
fn defaults(root: &Path, git: &Path) -> Result<()> {
    directory(git)?;
    for name in ["config", "config.worktree"] {
        match git.join(name).symlink_metadata() {
            Ok(meta) if !meta.is_file() || meta.uid() != uid()? || meta.mode() & 0o002 != 0 =>
                return Err("unsafe Git configuration file".into()),
            Err(e) if e.kind() != ErrorKind::NotFound => return Err(e.into()),
            _ => (),
        }
    }
    let program = owner(root)?;
    let run = |args: &[&str]| Command::new(&program).current_dir(root).stdin(Stdio::null()).stderr(Stdio::null())
        .args(["--no-pager", "--no-optional-locks"]).args(args).output();
    for (pattern, values) in [(r"^core\.hookspath$", ""), (r"^hook\..*\.event$", "^(reference-transaction|post-commit|post-rewrite)$")] {
        let mut args = vec!["config", "--includes", "--name-only", "--get-regexp", pattern];
        if !values.is_empty() { args.push(values); }
        match run(&args)?.status.code() {
            Some(1) => (),
            Some(0) => return Err("custom core.hooksPath or configured Git hook in use".into()),
            _ => return Err("cannot verify Git hook settings".into()),
        }
    }
    let answer = run(&["rev-parse", "--path-format=absolute", "--git-common-dir", "--git-path", "hooks"])?;
    let expected = [git.as_os_str().as_bytes(), b"\n", git.as_os_str().as_bytes(), b"/hooks\n"].concat();
    if !answer.status.success() || answer.stdout != expected {
        return Err("cannot verify the default hooks directory of this Git worktree".into());
    }
    Ok(())
}

fn read(file: &Path, mode: u32) -> Result<Option<(Metadata, Vec<u8>)>> {
    let input = match File::options().read(true).custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK).open(file) {
        Err(e) if e.kind() == ErrorKind::NotFound => return Ok(None),
        other => other?,
    };
    let meta = input.metadata()?;
    if !meta.is_file() || meta.nlink() != 1 || meta.uid() != uid()? || meta.mode() & 0o7777 != mode || meta.len() > LIMIT {
        return Err("unsafe or changed Git hook file".into());
    }
    let mut bytes = Vec::new();
    input.take(LIMIT + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 != meta.len() { return Err("Git hook file changed during inspection".into()); }
    Ok(Some((meta, bytes)))
}

fn identity(meta: &Metadata, bytes: &[u8]) -> String {
    sha256_hex(&[&meta.dev().to_le_bytes()[..], &meta.ino().to_le_bytes()[..], bytes].concat())
}

fn manifest(root: &Path) -> Result<Option<Manifest>> {
    let file = provenance::directory(root, false)?.join(SWITCH);
    read(&file, 0o600)?.map(|(_, bytes)| Ok(serde_json::from_slice(&bytes)?)).transpose()
}

pub(crate) fn enabled(root: &Path) -> Result<bool> {
    let Some(saved) = manifest(root)? else { return Ok(false) };
    let (_, git) = checkout(root)?;
    let folder = hooks(&git, false)?;
    for (name, id) in HOOKS.iter().zip(saved) {
        if !read(&path(&folder).join(name), 0o700)?.is_some_and(|(meta, bytes)| identity(&meta, &bytes) == id) {
            return Err("an installed Git hook is missing or changed".into());
        }
    }
    Ok(true)
}

// Publish a complete executable without replacing anything, even if a new
// hook appeared after preflight. The private switch goes in last.
fn create(target: &Path, bytes: &[u8], mode: u32) -> Result<String> {
    if bytes.len() as u64 > LIMIT { return Err("Git hook path too long".into()); }
    let temp = target.with_file_name(format!(".itl-{}", fresh()?));
    let mut file = File::options().create_new(true).write(true).mode(0o600).open(&temp)?;
    let result = (|| -> Result<String> {
        file.write_all(bytes)?;
        file.set_permissions(fs::Permissions::from_mode(mode))?;
        file.sync_all()?;
        let id = identity(&file.metadata()?, bytes);
        drop(file);
        fs::hard_link(&temp, target)?;
        Ok(id)
    })();
    fs::remove_file(temp)?;
    result
}

fn remove_owned(folder: &File, ids: &[String]) -> Result<bool> {
    let mut changed = false;
    for (name, id) in HOOKS.iter().zip(ids) {
        let file = path(folder).join(name);
        match read(&file, 0o700) {
            Ok(None) => (),
            Ok(Some((meta, bytes))) if identity(&meta, &bytes) == *id => fs::remove_file(file)?,
            _ => changed = true,
        }
    }
    Ok(changed)
}

fn on(root: &Path, git: &Path) -> Result<()> {
    defaults(root, git)?;
    let program = super::installed(root)?;
    let program = program.to_str().filter(|s| !s.contains(char::is_control)).ok_or("expected a plain itl path")?.replace('\'', "'\\''");
    let folder = hooks(git, true)?;
    folder.try_lock()?;
    if enabled(root)? { return Ok(()); }
    for name in HOOKS {
        if !path(&folder).join(name).symlink_metadata().is_err_and(|e| e.kind() == ErrorKind::NotFound) {
            return Err(format!("Git hook {name} already exists. Left all hooks unchanged").into());
        }
    }
    let switch = provenance::directory(root, true)?.join(SWITCH);
    let mut ids = Vec::new();
    let install = (|| -> Result<()> {
        for name in HOOKS {
            let stage = if name == "reference-transaction" { "[ \"$1\" = committed ] || exit 0\n" } else { "" };
            let args = if name == "post-commit" { "" } else { " \"$@\"" };
            let bytes = format!("#!/bin/sh\n{stage}'{program}' hook git {name}{args} >/dev/null 2>&1 || :\nexit 0\n");
            ids.push(create(&path(&folder).join(name), bytes.as_bytes(), 0o700)?);
        }
        create(&switch, &serde_json::to_vec(&ids)?, 0o600)?;
        Ok(())
    })();
    if install.is_err() { remove_owned(&folder, &ids)?; }
    install
}

pub(super) fn off(root: &Path, git: &Path, out: &mut dyn Write) -> Result<()> {
    if manifest(root)?.is_none() { return Ok(()); }
    owner(root)?;
    let folder = hooks(git, false);
    if let Ok(dir) = &folder { dir.try_lock()?; }
    let Some(ids) = manifest(root)? else { return Ok(()) };
    fs::remove_file(provenance::directory(root, false)?.join(SWITCH))?;
    match folder {
        Ok(dir) if remove_owned(&dir, &ids)? => writeln!(out, "Left changed Git hooks in place.")?,
        Err(e) if !e.downcast_ref::<std::io::Error>().is_some_and(|e| e.kind() == ErrorKind::NotFound) => return Err(e),
        _ => (),
    }
    Ok(())
}

pub(super) fn status(root: &Path, git: &Path, out: &mut dyn Write) -> Result<()> {
    let result = enabled(root).and_then(|on| { if on { defaults(root, git)?; } Ok(on) });
    match result {
        Ok(true) => writeln!(out, "Git commits  On for this user in this repository and its linked worktrees.")?,
        Ok(false) => writeln!(out, "Git commits  Off. Use itl agents git on to record commits and rewrites.")?,
        Err(error) => writeln!(out, "Git commits  Unavailable ({error}).")?,
    }
    Ok(())
}

pub(super) fn run(root: &Path, git: &Path, args: &[&str], out: &mut dyn Write) -> Result<()> {
    match args {
        [] => (),
        ["on"] => on(root, git)?,
        ["off"] => off(root, git, out)?,
        _ => return Err("expected itl agents git [on | off]".into()),
    }
    status(root, git, out)
}
