//! Which repositories record their agents, and the events that wait to be written.
//! Both are private files outside every project. Nothing here opens a journal.
use crate::{folder, fresh, location, private, snapshot::rename_new, state, work, Result};
use itl_engine::journal::sha256_hex;
use std::{
    ffi::OsString, fs::{self, DirBuilder, File}, io::{self, ErrorKind, Write},
    os::unix::{ffi::{OsStrExt, OsStringExt}, fs::{DirBuilderExt, MetadataExt, OpenOptionsExt}},
    path::{Path, PathBuf}, time::{SystemTime, UNIX_EPOCH},
};

/// The checkout around a folder, and the Git folder that all its worktrees share. Starts no program.
pub fn checkout(start: &Path) -> Result<(PathBuf, PathBuf)> {
    let (root, git) = work::locate(start)?;
    // Git passes over an empty folder of that name.
    git.join("HEAD").symlink_metadata().map_err(|_| "not in a Git repository")?;
    Ok((root, git))
}

/// Stage outside the queue and switch list. A concurrent reader never sees a partial event
/// or a switch that failed to install. A crash can leave an unused staging file.
fn publish(temp: &Path, path: &Path, bytes: &[u8]) -> io::Result<()> {
    let mut file = File::options().write(true).create_new(true).mode(0o600).open(temp)?;
    file.write_all(bytes).and_then(|()| rename_new(temp, path))
        .inspect_err(|_| { let _ = fs::remove_file(temp); })
}

fn list(dir: &Path) -> Result<Vec<PathBuf>> {
    let mut files = match fs::read_dir(dir) {
        Err(e) if e.kind() == ErrorKind::NotFound => return Ok(vec![]),
        entries => entries?.map(|entry| Ok(entry?.path())).collect::<io::Result<Vec<_>>>()?,
    };
    files.sort();
    Ok(files)
}

/// One private file per repository says that its agents are recorded. All its worktrees share the
/// file. A clone, a copy or a repository that moved starts without one.
pub struct Switch { home: PathBuf, file: PathBuf, git: PathBuf }

impl Switch {
    /// For the worktree and shared Git folder that [checkout] returns.
    pub fn of(root: &Path, git: &Path) -> Result<Self> {
        let (home, base) = state(git)?;
        if base.starts_with(root) { return Err("state must be outside the worktree".into()); }
        private(&base, true)?;
        private(&base.join("agents"), true)?;
        let file = base.join("agents").join(Self::name(git)?);
        private(&file, false)?;
        Ok(Self { home, file, git: git.to_owned() })
    }

    fn name(git: &Path) -> Result<String> {
        let meta = git.metadata()?;
        let scope = [git.as_os_str().as_bytes(), &meta.dev().to_le_bytes(), &meta.ino().to_le_bytes()].concat();
        Ok(sha256_hex(&scope))
    }

    pub fn is_on(&self) -> bool { private(&self.file, false).unwrap_or(false) }

    pub fn turn_on(&self) -> Result<()> {
        let dir = self.file.parent().expect("inside itl's folder");
        DirBuilder::new().recursive(true).mode(0o700).create(&self.home)?;
        let base = dir.parent().expect("itl's folder");
        folder(base)?;
        folder(dir)?;
        if private(&self.file, false)? { return Ok(()); }
        // Another concurrent enable can win the rename.
        let temp = base.join(format!("new-agent-{}", fresh()?));
        match publish(&temp, &self.file, self.git.as_os_str().as_bytes()) {
            Err(e) if e.kind() == ErrorKind::AlreadyExists && private(&self.file, false)? => Ok(()),
            result => Ok(result?),
        }
    }

    pub fn turn_off(&self) -> Result<()> {
        if !private(&self.file, false)? { return Ok(()); }
        match fs::remove_file(&self.file) {
            Err(e) if e.kind() != ErrorKind::NotFound => Err(e.into()),
            _ => Ok(()),
        }
    }

    /// The shared Git folders of the other repositories that are on.
    pub fn others(&self) -> Result<Vec<PathBuf>> {
        let files = list(self.file.parent().expect("inside itl's folder"))?;
        Ok(files.into_iter().filter(|file| *file != self.file).filter_map(|file| {
            if !private(&file, false).ok()? { return None; }
            let git = PathBuf::from(OsString::from_vec(fs::read(&file).ok()?));
            // One that was deleted or moved no longer counts.
            Self::name(&git).is_ok_and(|name| file.ends_with(name)).then_some(git)
        }).collect())
    }
}

/// Events of one worktree that its journal does not have yet: one small file each, oldest first.
pub struct Queue { root: PathBuf, dir: PathBuf }

impl Queue {
    pub fn of(root: &Path) -> Result<Self> {
        let stream = location(root, false)?;
        private(&stream, true)?;
        let dir = stream.join("queue");
        private(&dir, true)?;
        Ok(Self { root: root.to_owned(), dir })
    }

    /// Without a sync, because an agent waits for this. The event survives the end of the agent and of
    /// itl. A power loss can take the last ones.
    pub fn add(&self, event: &[u8]) -> Result<()> {
        if !private(&self.dir, true)? {
            location(&self.root, true)?;
            folder(&self.dir)?;
        }
        let now = SystemTime::now().duration_since(UNIX_EPOCH)?.as_nanos();
        let id = fresh()?;
        let temp = self.dir.parent().expect("worktree history").join(format!("new-event-{id}"));
        Ok(publish(&temp, &self.dir.join(format!("{now:020}-{id}")), event)?)
    }

    /// Check the queue size on each hook without allocating or sorting paths.
    pub fn count_up_to(&self, limit: usize) -> Result<usize> {
        let entries = match fs::read_dir(&self.dir) {
            Err(e) if e.kind() == ErrorKind::NotFound => return Ok(0),
            entries => entries?,
        };
        Ok(entries.take(limit).try_fold(0, |n, entry| entry.map(|_| n + 1))?)
    }

    pub fn path(&self) -> &Path { &self.dir }

    pub fn files(&self) -> Result<Vec<PathBuf>> { list(&self.dir) }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::env;

    /// A repository with one linked worktree, made of the files that say so. No Git runs here.
    fn repository(dir: &Path) -> (PathBuf, PathBuf) {
        let (main, linked) = (dir.join("main"), dir.join("linked"));
        fs::create_dir_all(main.join(".git/worktrees/linked")).unwrap();
        fs::create_dir_all(linked.join("src")).unwrap();
        fs::write(main.join(".git/HEAD"), "ref: refs/heads/main\n").unwrap();
        fs::write(main.join(".git/worktrees/linked/commondir"), "../..\n").unwrap();
        fs::write(linked.join(".git"), "gitdir: ../main/.git/worktrees/linked\n").unwrap();
        (main, linked)
    }

    #[test]
    fn worktrees_share_the_switch_and_a_nested_repository_does_not() {
        let dir = env::temp_dir().join(format!("itl-test-{}", fresh().unwrap()));
        let (main, linked) = repository(&dir);
        fs::create_dir_all(main.join("vendor/other/.git")).unwrap();
        assert!(checkout(&main.join("vendor/other")).is_err());
        fs::write(main.join("vendor/other/.git/HEAD"), "").unwrap();
        let shared = |start: &Path| checkout(start).unwrap().1;
        assert_eq!(shared(&main), shared(&linked.join("src")));
        assert_ne!(shared(&main), shared(&main.join("vendor/other")));
        assert_eq!(checkout(&linked.join("src")).unwrap().0, linked.canonicalize().unwrap());
        fs::remove_dir_all(dir).unwrap();
    }
}
