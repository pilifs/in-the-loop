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

/// Write beside the folder, then rename into it, so that nobody sees a switch that was not installed. An
/// ordinary rename also works on NFS.
fn publish(temp: &Path, path: &Path, bytes: &[u8]) -> io::Result<()> {
    let mut file = File::options().write(true).create_new(true).mode(0o600).open(temp)?;
    file.write_all(bytes).and_then(|()| fs::rename(temp, path)).inspect_err(|_| { let _ = fs::remove_file(temp); })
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
        // Only its name counts. The text tells a person which repository this is.
        Ok(publish(&base.join(format!("new-agent-{}", fresh()?)), &self.file, self.git.as_os_str().as_bytes())?)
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
            if !private(&file, false).ok()? { return None; }
            let git = PathBuf::from(OsString::from_vec(fs::read(&file).ok()?));
            // One that was deleted or moved no longer counts.
            Self::name(&git).is_ok_and(|name| file.ends_with(name)).then_some(git)
        }).collect())
    }
}

/// Events of one worktree that its journal does not have yet: one small file each, oldest first.
pub struct Queue { root: PathBuf, dir: PathBuf }

/// What the name of a file in the queue says about its event: when it came, an ID of its own, whose it is,
/// and whether its hook gave it up.
pub struct Place<'a> { pub at_ms: u64, pub id: &'a str, pub owner: &'a str, pub lost: bool }

impl<'a> Place<'a> {
    pub fn of(file: &'a Path) -> Option<Self> {
        let name = file.file_name()?.to_str()?;
        let place = name.strip_suffix(".lost");
        let mut parts = place.unwrap_or(name).splitn(3, '-');
        let stamp = parts.next()?;
        if stamp.len() != 20 || !stamp.bytes().all(|b| b.is_ascii_digit()) { return None; }
        let at = stamp.parse::<u128>().ok()?;
        // A lost event takes its key from here. Never copy arbitrary filename text into history.
        let id = parts.next()?;
        id.parse::<itl_standard::Id>().ok()?;
        Some(Self { at_ms: (at / 1_000_000).try_into().ok()?, id, owner: parts.next()?, lost: place.is_some() })
    }
}

impl Queue {
    /// Locate the queue of a retained recording without granting a handle
    /// that can create new places in it. The queue may not exist yet.
    pub fn registered(root: &Path, stream: &str) -> Result<PathBuf> {
        let dir = crate::provenance::registered(root, stream)?.join("queue");
        private(&dir, true)?;
        Ok(dir)
    }

    pub fn of(root: &Path) -> Result<Self> {
        let stream = location(root, false)?;
        private(&stream, true)?;
        let dir = stream.join("queue");
        private(&dir, true)?;
        Ok(Self { root: root.to_owned(), dir })
    }

    /// Take a place for an event before anything can go wrong with it. The caller then writes the event into
    /// the file. If that never happens, whatever the reason, the name still says what is missing. An empty
    /// file mostly fits even on a full disk.
    ///
    /// Nothing is synced, because an agent waits for this. The event survives the end of the agent and of
    /// itl. A power loss can take the last ones.
    pub fn place(&self, owner: &str) -> Result<(PathBuf, File)> {
        if !private(&self.dir, true)? {
            location(&self.root, true)?;
            folder(&self.dir)?;
        }
        let now = SystemTime::now().duration_since(UNIX_EPOCH)?.as_nanos();
        let path = self.dir.join(format!("{now:020}-{}-{owner}", fresh()?));
        let file = File::options().write(true).create_new(true).mode(0o600).open(&path)?;
        Ok((path, file))
    }

    /// Say in the name of a place that its event will not come. The losses of an owner in a row share one, so
    /// that a full queue stops growing. An empty place without that word can still have a writer.
    pub fn give_up(&self, own: &Path) -> Result<()> {
        let owner = Place::of(own).map(|place| place.owner);
        let before = fs::read_dir(&self.dir)?.filter_map(|entry| Some(entry.ok()?.path()))
            .filter(|file| file.as_path() < own && Place::of(file).map(|place| place.owner) == owner).max();
        let marked = before.is_some_and(|file| Place::of(&file).is_some_and(|place| place.lost));
        Ok(if marked { fs::remove_file(own) } else { fs::rename(own, own.with_extension("lost")) }?)
    }

    /// Each hook call asks for this, so it sorts nothing.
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
