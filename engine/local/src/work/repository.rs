//! Which journal a checkout uses. The Git folder that all worktrees share
//! holds a random ID, so each of them finds the same journal, and moving the
//! repository keeps it. The journal remembers that Git folder, so a copy of
//! the repository cannot quietly write to the original's history.
use super::{Result, Shared, Trouble};
use crate::{busy_lock, folder, fresh, payload, private, state, PATIENT};
use serde::{Deserialize, Serialize};
use std::{
    fs::{self, DirBuilder, File}, io::{self, Read, Write}, os::unix::fs::{DirBuilderExt, MetadataExt, OpenOptionsExt}, path::{Path, PathBuf},
    time::UNIX_EPOCH,
};

pub(super) fn setup(why: impl Into<String>) -> Trouble { Trouble::Setup(why.into()) }

/// Read a short text file, or none if it does not exist.
fn text(path: &Path) -> Result<Option<String>> {
    let mut text = String::new();
    // Agent hooks can run in an unfamiliar checkout. Never wait on a pipe.
    let file = match File::options().read(true).custom_flags(libc::O_NONBLOCK).open(path) {
        Err(e) if e.kind() == io::ErrorKind::NotFound => return Ok(None),
        file => file?,
    };
    let invalid = || setup(format!("cannot read {}", path.display()));
    if !file.metadata()?.is_file() { return Err(invalid()); }
    file.take(8193).read_to_string(&mut text).map_err(|_| invalid())?;
    if text.len() > 8192 { return Err(invalid()); }
    Ok(Some(text))
}

/// The checkout around a folder, and the Git folder its worktrees share.
pub(crate) fn locate(start: &Path) -> Result<(PathBuf, PathBuf)> {
    let start = start.canonicalize()?;
    let root = start.ancestors().find(|dir| dir.join(".git").symlink_metadata().is_ok())
        .ok_or_else(|| setup("not in a Git repository"))?;
    let mut git = root.join(".git");
    // A linked worktree has a file here. It names a folder that in turn names
    // the shared one. Relative names start from the file's own folder.
    if !git.is_dir() {
        let link = text(&git)?.unwrap_or_default();
        let target = link.strip_prefix("gitdir: ").ok_or_else(|| setup(format!("cannot read {}", git.display())))?;
        git = root.join(target.trim_end_matches(['\r', '\n']));
    }
    if let Some(shared) = text(&git.join("commondir"))? { git = git.join(shared.trim_end_matches(['\r', '\n'])); }
    let git = git.canonicalize().map_err(|_| setup(format!("missing Git folder {}", git.display())))?;
    Ok((root.to_owned(), git))
}

/// The Git folder a journal belongs to. Its path survives a restore of the
/// disk, and the rest survives a move. All versions of itl share this file, and
/// skip what they do not know in it.
#[derive(Serialize, Deserialize)]
pub(super) struct Home {
    path: String, device: u64, inode: u64,
    /// When the folder was made, in nanoseconds, if the file system says it.
    /// The next folder often gets the inode of one that was deleted.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    born: Option<u64>,
}

impl Home {
    pub fn of(git: &Path) -> Result<Self> {
        let meta = git.metadata()?;
        let born = meta.created().ok().and_then(|made| made.duration_since(UNIX_EPOCH).ok()).and_then(|age| age.as_nanos().try_into().ok());
        Ok(Self { path: git.to_string_lossy().into_owned(), device: meta.dev(), inode: meta.ino(), born })
    }

    pub fn save(&self, dir: &Path) -> Result<()> {
        let bytes = serde_json::to_vec(self).map_err(io::Error::from)?;
        payload::install(&dir.join(format!("new-{}", fresh()?)), &dir.join("home"), |file| file.write_all(&bytes))?;
        Ok(File::open(dir)?.sync_all()?)
    }

    fn read(dir: &Path) -> Result<Self> {
        text(&dir.join("home"))?.and_then(|text| serde_json::from_str(&text).ok())
            .ok_or_else(|| setup(format!("cannot read whose journal {} is. If it is this repository's, run `itl work init --take-over`", dir.display())))
    }

    /// Whether both have the same path, and whether both are the same folder.
    fn matches(&self, other: &Self) -> (bool, bool) {
        (self.path == other.path, (self.device, self.inode, self.born) == (other.device, other.inode, other.born))
    }

    fn belongs_to(&self, git: &Path) -> Result<bool> {
        Ok(self.matches(&Self::of(git)?) != (false, false))
    }

    fn check(git: &Path, dir: &Path) -> Result<()> {
        let kept = Self::read(dir)?;
        if kept.belongs_to(git)? { return Ok(()); }
        Err(setup(format!(
            "this journal belongs to {}. If this repository replaces it, run `itl work init --take-over`. \
             If this is a separate copy, run `itl work init --separate`", kept.path,
        )))
    }
}

/// How to start, when a repository may already have a journal.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Start {
    /// Find the one there is, or start one if there is none.
    Fresh,
    /// Move the journal of the repository that this one replaces.
    TakeOver,
    /// Leave the journal of another repository alone and start an empty one.
    Separate,
}

pub(super) struct Site { pub git: PathBuf, home: PathBuf, pub journals: PathBuf }

pub(super) fn valid_id(id: &str) -> bool {
    id.len() == 32 && id.bytes().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f'))
}

impl Site {
    pub fn new(start: &Path) -> Result<Self> {
        let (root, git) = locate(start)?;
        // Neither the checkout nor the shared Git folder may hold the journal.
        state(&git)?;
        let (home, base) = state(&root)?;
        Ok(Self { git, home, journals: base.join("repositories") })
    }

    fn pointer(&self) -> PathBuf { self.git.join("itl/repository") }

    pub fn id(&self) -> Result<Option<String>> {
        let Some(id) = text(&self.pointer())? else { return Ok(None) };
        let id = id.trim_end_matches('\n');
        if !valid_id(id) {
            return Err(setup(format!("{} does not hold an ID", self.pointer().display())));
        }
        Ok(Some(id.to_owned()))
    }

    fn open(&self, id: &str) -> Result<Shared> { Shared::open(self.own(id)?) }

    /// The folder of the journal with this ID, once it is sure that it is this repository's.
    pub fn own(&self, id: &str) -> Result<PathBuf> {
        let dir = self.here(id)?;
        Home::check(&self.git, &dir)?;
        Ok(dir)
    }

    /// The folder of the journal with this ID. If it is missing, somebody who
    /// uses another state folder may still have it. So never suggest an empty
    /// one, which would take everybody else away from it.
    fn here(&self, id: &str) -> Result<PathBuf> {
        let dir = self.journals.join(id);
        if private(&dir, true)? { return Ok(dir); }
        Err(setup(format!(
            "this repository's journal {id} is not in {}. Another state folder may have it, as XDG_STATE_HOME decides. \
             If it is lost, restore a backup with `itl work restore`. Without a backup, a person can remove {} and run `itl work init`",
            self.journals.display(), self.pointer().display(),
        )))
    }

    /// The journals here of a Git folder that was at this path or that this one
    /// may be, and whether it surely is. A clone can take the place of another,
    /// and get its inode too. So that takes all of what a journal remembers.
    fn named(&self) -> Result<Vec<(String, Home, bool)>> {
        let own = Home::of(&self.git)?;
        let mut found = Vec::new();
        for file in match fs::read_dir(&self.journals) { Err(e) if e.kind() == io::ErrorKind::NotFound => return Ok(found), files => files? } {
            let id = file?.file_name().to_string_lossy().into_owned();
            // One that cannot be read is another repository's trouble, or gone already.
            let home = if valid_id(&id) { Home::read(&self.journals.join(&id)).ok() } else { None };
            let Some(home) = home else { continue };
            let how = own.matches(&home);
            // An earlier owner record lacks a creation time. A matching
            // inode still calls for a choice when the repository has moved.
            let possible = (own.born.is_none() || home.born.is_none()) && (own.device, own.inode) == (home.device, home.inode);
            if how != (false, false) || possible {
                found.push((id, home, how == (true, true) && own.born.is_some()));
            }
        }
        Ok(found)
    }

    /// Create what is missing above the journals. A power cut must not take
    /// away a folder once there is confirmed work in it.
    pub fn prepare(&self) -> Result<()> {
        let itl = self.journals.parent().expect("inside ITL's folder");
        let missing = self.home.ancestors().take_while(|path| !path.exists()).count();
        DirBuilder::new().recursive(true).mode(0o700).create(&self.home)?;
        folder(itl)?;
        folder(&self.journals)?;
        // Whoever made one that was there may have been killed before it was
        // synced. Those further up may be closed to us, but are mostly old.
        for (up, path) in self.journals.ancestors().skip(1).enumerate() {
            let synced = File::open(path).and_then(|folder| folder.sync_all());
            if up < 2 + missing { synced?; }
        }
        Ok(())
    }

    /// Save the folders with a journal, its owner and what names it. Whoever
    /// made them may have been killed before it could.
    fn save(&self, id: &str) -> Result<()> {
        for path in [self.journals.join(id), self.journals.clone(), self.git.join("itl"), self.git.clone()] { File::open(path)?.sync_all()?; }
        Ok(())
    }

    /// Give the repository an ID. Without `replace`, whoever comes first wins.
    pub fn point(&self, id: &str, replace: bool) -> Result<bool> {
        let (pointer, dir) = (self.pointer(), self.git.join("itl"));
        // It must never name a journal that a power cut can still take away.
        fs::create_dir_all(&dir)?;
        self.save(id)?;
        let temp = dir.join(format!("new-{}", fresh()?));
        let mut file = File::create_new(&temp)?;
        file.write_all(format!("{id}\n").as_bytes())?;
        file.sync_all()?;
        let done = if replace { fs::rename(&temp, &pointer) } else { fs::hard_link(&temp, &pointer) };
        let _ = fs::remove_file(&temp);
        match done {
            Err(e) if e.kind() == io::ErrorKind::AlreadyExists => return Ok(false),
            done => done?,
        }
        File::open(&dir)?.sync_all()?;
        Ok(true)
    }
}

impl Shared {
    /// The journal of the repository around a folder. Whose it is gets checked
    /// here and not again, so find it anew for each piece of work.
    pub fn find(start: &Path) -> Result<Self> {
        let site = Site::new(start)?;
        let id = site.id()?.ok_or_else(|| setup("this repository names no shared journal. `itl work init` finds or creates it"))?;
        site.open(&id)
    }

    /// Find it or set it up. Returns whether it is new.
    pub fn init(start: &Path, how: Start) -> Result<(Self, bool)> {
        let site = Site::new(start)?;
        let take = |id: &str| -> Result<(Self, bool)> {
            let dir = site.here(id)?;
            // Wait for whoever writes to it. The upkeep also clears away
            // unfinished files, such as the one this is about to make.
            let _lock = busy_lock(&dir, true, PATIENT)?;
            Home::of(&site.git)?.save(&dir)?;
            Ok((site.open(id)?, false))
        };
        let own = |dir: &Path| Err(setup(format!("this repository already has a journal of its own at {}", dir.display())));
        match (site.id()?, how) {
            (Some(id), Start::Fresh) => {
                let shared = site.open(&id)?;
                site.save(&id)?;
                return Ok((shared, false));
            }
            (Some(id), Start::TakeOver) => return take(&id),
            (Some(id), Start::Separate) => {
                let dir = site.here(&id)?;
                // An unreadable home is no evidence that the journal belongs to another copy.
                if Home::read(&dir)?.belongs_to(&site.git)? { return own(&dir); }
                // It had one before, but the other repository was copied over it again.
                let named = site.named()?;
                match named.iter().filter(|(.., same)| *same).map(|(id, ..)| id).collect::<Vec<_>>().as_slice() {
                    [] => {}
                    [id] => {
                        site.point(id, true)?;
                        return Ok((Self::find(start)?, false));
                    }
                    ids => return Err(setup(format!(
                        "several journals belong to this repository, {}. Write the ID of the right one, the name of its folder, to {}",
                        ids.iter().map(|id| site.journals.join(id).display().to_string()).collect::<Vec<_>>().join(" and "),
                        site.pointer().display(),
                    ))),
                }
            }
            // The ID can get lost, or a restore can stop just before it writes it.
            (None, how) => {
                let named = site.named()?;
                let same: Vec<_> = named.iter().filter(|(.., same)| *same).map(|(id, ..)| id).collect();
                match (how, same.as_slice(), named.as_slice()) {
                    (Start::Separate, [id, ..], _) => return own(&site.journals.join(id)),
                    (_, [id], _) => { site.point(id, false)?; return Ok((Self::find(start)?, false)); }
                    (Start::TakeOver, [], [(id, ..)]) => { site.point(id, false)?; return take(id); }
                    (Start::TakeOver, [], []) => return Err(setup("there is no journal here that this repository could take over")),
                    (Start::Separate, ..) | (Start::Fresh, [], []) => {}
                    (Start::Fresh, [], [(id, home, _)]) => return Err(setup(format!(
                        "the repository of {} has a journal, {}. If it was moved here or this one replaces it, run `itl work init --take-over`. \
                         If not, run `itl work init --separate`", home.path, site.journals.join(id).display(),
                    ))),
                    _ => return Err(setup(format!(
                        "several journals can belong to this repository, {}. If it continues one of them, write that ID, the name of its folder, \
                         to {}. If not, run `itl work init --separate`",
                        named.iter().map(|(id, ..)| site.journals.join(id).display().to_string()).collect::<Vec<_>>().join(" and "),
                        site.pointer().display(),
                    ))),
                }
            }
        }
        site.prepare()?;
        let id = fresh()?.to_string();
        let dir = site.journals.join(&id);
        let shared = Shared::create(&dir)?;
        Home::of(&site.git)?.save(&dir)?;
        // The pointer comes last, so it never names an unfinished journal.
        if site.point(&id, how == Start::Separate)? { return Ok((shared, true)); }
        // Another process was first, with one of its own or with this one.
        if site.id()?.as_ref() != Some(&id) { fs::remove_dir_all(&dir)?; }
        Ok((Self::find(start)?, false))
    }
}
