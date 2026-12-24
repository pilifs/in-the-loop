//! Find the worktree without starting Git, but only where its answer is
//! certain. Looking for a program and starting it takes longer than all else
//! that a short command does.
use std::{fs, io::ErrorKind, os::unix::fs::MetadataExt, path::{Path, PathBuf}};

/// The folder that `git rev-parse --show-toplevel` prints. None if there is
/// none, or if something there is for Git to judge: an owner, a setting that
/// can move the worktree, or anything that is not as Git makes it.
pub(super) fn worktree(start: &Path) -> Option<PathBuf> {
    let start = start.canonicalize().ok()?;
    // Git asks for safe.directory if any of these belongs to somebody else.
    let me = fs::metadata("/proc/self").ok()?.uid();
    let own = |path: &Path| path.symlink_metadata().ok().filter(|meta| meta.uid() == me);
    let device = start.metadata().ok()?.dev();
    for folder in start.ancestors() {
        // It can be the inside of a repository, and Git stops at the border of a file system.
        if folder.join("HEAD").symlink_metadata().is_ok() || folder.metadata().ok()?.dev() != device { return None; }
        let entry = folder.join(".git");
        if entry.symlink_metadata().is_err_and(|e| e.kind() == ErrorKind::NotFound) { continue; }
        own(folder)?;
        let regular = |path: &Path| path.symlink_metadata().ok().filter(|meta| meta.is_file()).and_then(|_| fs::read_to_string(path).ok());
        let git = if own(&entry)?.is_dir() { entry } else {
            // A linked worktree. A submodule looks the same, but has a setting that names its folder.
            let text = regular(&entry)?;
            folder.join(text.strip_prefix("gitdir: ")?.trim_end_matches(['\r', '\n']))
        };
        let commondir = git.join("commondir");
        let common = match commondir.symlink_metadata() {
            Ok(meta) if meta.is_file() => git.join(fs::read_to_string(&commondir).ok()?.trim_end_matches(['\r', '\n'])),
            Err(e) if e.kind() == ErrorKind::NotFound => git.clone(),
            _ => return None,
        };
        let head = regular(&git.join("HEAD"))?;
        let fine = own(&git)?.is_dir() && own(&common)?.is_dir()
            && (head.starts_with("ref: refs/") || super::full_id(head.trim_end()))
            && common.join("objects").is_dir() && common.join("refs").is_dir()
            && plain(&regular(&common.join("config"))?);
        return fine.then(|| folder.to_owned());
    }
    None
}

/// Whether no setting of the repository can change where its worktree is or if this Git may read it.
fn plain(config: &str) -> bool {
    let mut section = String::new();
    config.lines().all(|line| {
        let line = line.trim();
        if line.ends_with('\\') { return false; }
        if let Some(name) = line.strip_prefix('[') {
            let Some((name, rest)) = name.split_once(']') else { return false };
            section = name.to_ascii_lowercase();
            return rest.trim().is_empty() && !section.starts_with("include");
        }
        let (key, value) = line.split_once('=').map_or((line, "true"), |(key, value)| (key.trim(), value.trim()));
        match (section.as_str(), key.to_ascii_lowercase().as_str()) {
            (_, "") => true,
            ("core", "bare") => value == "false",
            ("core", "worktree") => false,
            ("core", "repositoryformatversion") => matches!(value, "0" | "1"),
            ("extensions", known) => matches!(known, "relativeworktrees" | "objectformat" | "refstorage" | "partialclone" | "preciousobjects" | "noop"),
            _ => true,
        }
    })
}

#[test]
fn a_worktree_found_here_is_the_one_that_git_finds() {
    if std::env::var("TEST_COST").as_deref() == Ok("unit") { return; }
    use std::process::Command;
    let base = std::env::temp_dir().join(format!("itl-nearest-{}", std::process::id()));
    let _ = fs::remove_dir_all(&base);
    fs::create_dir_all(&base).unwrap();
    let git = |at: &Path, words: &str| {
        let done = Command::new("git").current_dir(at).env("GIT_CONFIG_GLOBAL", "/dev/null").env("GIT_CONFIG_NOSYSTEM", "1")
            .args(["-c", "user.name=a", "-c", "user.email=a@example.com", "-c", "protocol.file.allow=always"]).args(words.split(' ')).output().unwrap();
        assert!(done.status.success(), "{words}: {}", String::from_utf8_lossy(&done.stderr));
    };
    let new = |name: &str| {
        let at = base.join(name);
        fs::create_dir_all(at.join("a/b")).unwrap();
        git(&at, "init -q");
        git(&at, "commit -q --allow-empty -m x");
        at
    };
    let setting = |at: &Path, text: &str| {
        let path = at.join(".git/config");
        fs::write(&path, format!("{}{text}\n", fs::read_to_string(&path).unwrap())).unwrap();
    };
    // Each folder to ask from, and whether that needs no Git.
    let mut cases = vec![];
    let plain = new("plain");
    cases.extend([(plain.clone(), true), (plain.join("a/b"), true), (plain.join(".git"), false), (plain.join(".git/refs"), false), (base.clone(), false)]);
    git(&plain, "worktree add -q ../linked");
    fs::create_dir(base.join("linked/c")).unwrap();
    cases.push((base.join("linked/c"), true));
    let relative = new("relative");
    git(&relative, "worktree add -q ../far");
    fs::write(base.join("far/.git"), "gitdir: ../relative/.git/worktrees/far\n").unwrap();
    setting(&relative, "[core]\n\trepositoryformatversion = 1\n[extensions]\n\trelativeWorktrees = true");
    cases.extend([(relative, true), (base.join("far"), true)]);
    git(&plain, "checkout -q --detach");
    std::os::unix::fs::symlink(plain.join("a"), base.join("link")).unwrap();
    cases.push((base.join("link/b"), true));
    let with = new("submodule");
    git(&with, "submodule --quiet add ../plain inner");
    cases.extend([(with.clone(), true), (with.join("inner"), false)]);
    let (empty, broken, moved, bare, stranger, included) = (new("empty"), new("broken"), new("moved"), new("bare"), new("stranger"), new("included"));
    fs::create_dir(empty.join("a/.git")).unwrap();
    fs::write(broken.join(".git/HEAD"), "nothing\n").unwrap();
    setting(&moved, "[core]\n\tworktree = ../../plain");
    setting(&bare, "[core]\n\tbare = true");
    setting(&stranger, "[extensions]\n\tsomethingNew = true\n[core]\n\trepositoryformatversion = 1");
    fs::write(base.join("more"), "[core]\n\tworktree = ../../plain\n").unwrap();
    setting(&included, "[include]\n\tpath = ../../more");
    cases.extend([(empty.join("a/b"), false), (broken, false), (moved, false), (bare, false), (stranger, false), (included, false)]);
    for (at, certain) in cases {
        let (found, asked) = (worktree(&at), super::ask(&at).ok());
        assert_eq!(found.is_some(), certain, "{}", at.display());
        if certain { assert_eq!(found, asked, "{}", at.display()); }
        assert_eq!(super::root(&at).ok(), asked);
    }
    // Non-regular metadata files (such as a FIFO or symlink) must never block or be trusted here.
    let special = base.join("special");
    fs::create_dir(&special).unwrap();
    assert!(Command::new("mkfifo").arg(special.join(".git")).status().unwrap().success());
    assert_eq!(worktree(&special), None);
    let non_regular = new("non-regular");
    fs::remove_file(non_regular.join(".git/config")).unwrap();
    std::os::unix::fs::symlink(base.join("more"), non_regular.join(".git/config")).unwrap();
    assert_eq!(worktree(&non_regular), None);
    fs::remove_dir_all(base).unwrap();
}
