//! Which journal a checkout uses. The Git folder that all worktrees share
//! holds a random ID, so each of them finds the same journal, and moving the
//! repository keeps it. The journal remembers that Git folder, so a copy of
//! the repository cannot quietly write to the original's history.
use super::{Result, Shared, Trouble};
use crate::{folder, fresh, payload, private, state};
use serde::{Deserialize, Serialize};
use std::{
    fs::{self, DirBuilder, File}, io::{self, Read, Write}, os::unix::fs::{DirBuilderExt, MetadataExt, OpenOptionsExt}, path::{Path, PathBuf},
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
/// disk, and its device and inode survive a move.
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Home { path: String, device: u64, inode: u64 }

impl Home {
    pub fn of(git: &Path) -> Result<Self> {
        let meta = git.metadata()?;
        Ok(Self { path: git.to_string_lossy().into_owned(), device: meta.dev(), inode: meta.ino() })
    }

    pub fn save(&self, dir: &Path) -> Result<()> {
        let bytes = serde_json::to_vec(self).map_err(io::Error::from)?;
        payload::install(&dir.join(format!("new-{}", fresh()?)), &dir.join("home"), |file| file.write_all(&bytes))?;
        Ok(File::open(dir)?.sync_all()?)
    }

    fn check(git: &Path, dir: &Path) -> Result<()> {
        let kept: Self = text(&dir.join("home"))?.and_then(|text| serde_json::from_str(&text).ok())
            .ok_or_else(|| setup(format!("cannot read whose journal {} is", dir.display())))?;
        let own = Self::of(git)?;
        if own.path == kept.path || (own.device, own.inode) == (kept.device, kept.inode) { return Ok(()); }
        Err(setup(format!(
            "this journal belongs to {}. If this repository replaces it, run `itl work init --take-over`. \
             If this is a separate copy, run `itl work init --separate`", kept.path,
        )))
    }
}

/// How to start, when a repository may already have a journal.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Start {
    /// Keep the one there is.
    Fresh,
    /// Move the journal of the repository this one was copied from.
    TakeOver,
    /// Leave that journal alone and start an empty one.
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

    fn open(&self, id: &str) -> Result<Shared> {
        let dir = self.journals.join(id);
        if !private(&dir, true)? {
            return Err(setup(format!(
                "this repository's journal is missing at {}. Restore a backup with `itl work restore`, \
                 or start an empty one with `itl work init --separate`", dir.display(),
            )));
        }
        Home::check(&self.git, &dir)?;
        Shared::open(dir)
    }

    /// Create what is missing above the journals. A power cut must not take
    /// away a folder once there is confirmed work in it.
    pub fn prepare(&self) -> Result<()> {
        let itl = self.journals.parent().expect("inside ITL's folder");
        let above: Vec<_> = self.home.ancestors().take_while(|path| !path.exists()).filter_map(Path::parent).collect();
        DirBuilder::new().recursive(true).mode(0o700).create(&self.home)?;
        folder(itl)?;
        folder(&self.journals)?;
        // Another process may have created the last two only just now.
        for path in above.into_iter().chain([self.home.as_path(), itl]) { File::open(path)?.sync_all()?; }
        Ok(())
    }

    /// Give the repository an ID. Without `replace`, whoever comes first wins.
    pub fn point(&self, id: &str, replace: bool) -> Result<bool> {
        let (pointer, dir) = (self.pointer(), self.git.join("itl"));
        // It must never name a journal that a power cut can still take away.
        File::open(&self.journals)?.sync_all()?;
        fs::create_dir_all(&dir)?;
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
        File::open(&self.git)?.sync_all()?;
        Ok(true)
    }
}

impl Shared {
    /// The journal of the repository around a folder. Whose it is gets checked
    /// here and not again, so find it anew for each piece of work.
    pub fn find(start: &Path) -> Result<Self> {
        let site = Site::new(start)?;
        let id = site.id()?.ok_or_else(|| setup("this repository has no shared journal. Create one with `itl work init`"))?;
        site.open(&id)
    }

    /// Find it or set it up. Returns whether it is new.
    pub fn init(start: &Path, how: Start) -> Result<(Self, bool)> {
        let site = Site::new(start)?;
        match (site.id()?, how) {
            (Some(id), Start::Fresh) => return Ok((site.open(&id)?, false)),
            (Some(id), Start::TakeOver) => {
                let dir = site.journals.join(&id);
                // Wait for whoever writes to it. A writer also clears away
                // unfinished files, such as the one this is about to make.
                let shared = Shared::open(dir.clone())?;
                let _lock = shared.lock(true)?;
                Home::of(&site.git)?.save(&dir)?;
                return Ok((site.open(&id)?, false));
            }
            (None, Start::TakeOver) => return Err(setup("this repository names no journal to take over")),
            (_, Start::Separate) | (None, Start::Fresh) => {}
        }
        site.prepare()?;
        let id = fresh()?.to_string();
        let dir = site.journals.join(&id);
        let shared = Shared::create(&dir)?;
        Home::of(&site.git)?.save(&dir)?;
        // The pointer comes last, so it never names an unfinished journal.
        if site.point(&id, how == Start::Separate)? { return Ok((shared, true)); }
        // Another process was first. Nobody has seen this one.
        fs::remove_dir_all(&dir)?;
        Ok((Self::find(start)?, false))
    }
}
