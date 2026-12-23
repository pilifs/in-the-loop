//! Which repositories record their agents, and the events that wait to be written.
//! Both are private files outside every project. Nothing here opens a journal.
use crate::{folder, fresh, location, private, state, work, Result};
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
    /// For the shared Git folder that [checkout] returns.
    pub fn of(git: &Path) -> Result<Self> {
        let (home, base) = state(git)?;
        let meta = git.metadata()?;
        let scope = [git.as_os_str().as_bytes(), &meta.dev().to_le_bytes(), &meta.ino().to_le_bytes()].concat();
        Ok(Self { home, file: base.join("agents").join(sha256_hex(&scope)), git: git.to_owned() })
    }

    pub fn is_on(&self) -> bool { private(&self.file, false).unwrap_or(false) }

    pub fn turn_on(&self) -> Result<()> {
        let dir = self.file.parent().expect("inside itl's folder");
        DirBuilder::new().recursive(true).mode(0o700).create(&self.home)?;
        folder(dir.parent().expect("itl's folder"))?;
        folder(dir)?;
        match File::options().write(true).create_new(true).mode(0o600).open(&self.file) {
            Err(e) if e.kind() == ErrorKind::AlreadyExists => Ok(()),
            // Only its name counts. The text tells a person which repository this is.
            file => Ok(file?.write_all(self.git.as_os_str().as_bytes())?),
        }
    }

    pub fn turn_off(&self) -> Result<()> {
        match fs::remove_file(&self.file) {
            Err(e) if e.kind() != ErrorKind::NotFound => Err(e.into()),
            _ => Ok(()),
        }
    }

    /// The shared Git folders of the other repositories that are on.
    pub fn others(&self) -> Result<Vec<PathBuf>> {
        let files = list(self.file.parent().expect("inside itl's folder"))?;
        Ok(files.into_iter().filter(|file| *file != self.file).filter_map(|file| {
            let git = PathBuf::from(OsString::from_vec(fs::read(&file).ok()?));
            // One that was deleted or moved no longer counts.
            Self::of(&git).is_ok_and(|switch| switch.file == file).then_some(git)
        }).collect())
    }
}

/// Events of one worktree that its journal does not have yet: one small file each, oldest first.
pub struct Queue { root: PathBuf, dir: PathBuf }

impl Queue {
    pub fn of(root: &Path) -> Result<Self> {
        Ok(Self { root: root.to_owned(), dir: location(root, false)?.join("queue") })
    }

    /// Without a sync, because an agent waits for this. The event survives the end of the agent and of
    /// itl. A power loss can take the last ones.
    pub fn add(&self, event: &[u8]) -> Result<()> {
        if !private(&self.dir, true)? {
            location(&self.root, true)?;
            folder(&self.dir)?;
        }
        let now = SystemTime::now().duration_since(UNIX_EPOCH)?.as_nanos();
        let mut file = File::options().write(true).create_new(true).mode(0o600)
            .open(self.dir.join(format!("{now:020}-{}", fresh()?)))?;
        Ok(file.write_all(event)?)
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
