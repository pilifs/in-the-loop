//! Backups hold the journal and a label. Everything else follows from those.
use super::{certain, chain, repository::{setup, Home, Site}, walk, Audited, Result, Shared, Trouble, View};
use crate::{fresh, private, snapshot::rename_new};
use itl_engine::journal::{self, segments, Head};
use itl_work::{Actor, Ask, Draft, Entries, Memory, Request};
use serde::{Deserialize, Serialize};
use std::{
    fs::{self, DirBuilder, File}, io::{self, BufReader, Write}, os::unix::fs::DirBuilderExt, path::{Path, PathBuf},
};

/// Which journal was copied, and up to where. The journal itself says what
/// it takes to read it.
#[derive(Serialize, Deserialize)]
struct Label { id: String, head: Head, end: u64 }

impl Label {
    fn read(backup: &Path) -> Result<Self> {
        let bytes = fs::read(backup.join("backup.json")).map_err(|e| setup(format!("no backup in {}: {e}", backup.display())))?;
        serde_json::from_slice(&bytes).map_err(|e| Trouble::Journal(format!("the backup's label: {e}")))
    }
}

/// A backup that was made, or was already there.
#[derive(Debug, Serialize)]
pub struct Copied { pub path: PathBuf, pub new: bool, #[serde(flatten)] pub audited: Audited }

fn folder(path: &Path) -> io::Result<()> { DirBuilder::new().mode(0o700).create(path) }

/// Check a backup completely without changing it. Compare the head with one
/// that was kept elsewhere, since a backup cannot vouch for itself.
pub fn verify(backup: &Path) -> Result<Audited> {
    let label = Label::read(backup)?;
    let journal = backup.join("journal");
    let segments = chain(&journal)?;
    let mut draft = Draft::new(Memory);
    let head = walk(&journal, &segments, label.end, |at, entry| draft.enter(at, entry).map_err(certain))?;
    if head != label.head { return Err(Trouble::Journal("the backup does not end at the head on its label".into())); }
    // The engine reads the same bytes in its own way, up to the last one.
    let active = &segments[segments.len() - 1].1;
    let id = Entries::identity(&label.id);
    let bytes = BufReader::with_capacity(1 << 16, segments::reader(&journal, active)?);
    journal::recover(bytes, id, Entries, Some(&head))?;
    segments::check_snapshots(&journal, id, Entries, active, &head)?;
    let rows = draft.changed().values().flatten().count() as u64;
    Ok(Audited { head: head.sha256, entries: head.next, segments: segments.len(), rows })
}

impl Shared {
    /// Copy the journal into a private folder and check the copy. Writers can
    /// go on meanwhile.
    pub fn backup(&self, into: &Path) -> Result<Copied> {
        let into = into.canonicalize().map_err(|e| setup(format!("cannot use {}: {e}", into.display())))?;
        if into.starts_with(self.dir.parent().unwrap_or(&self.dir)) || !private(&into, true)? {
            return Err(setup("choose a private folder outside ITL's own"));
        }
        let lock = self.lock(false)?;
        let view = View::load(&self.dir)?;
        drop(lock);
        let path = into.join(format!("{}-{}", self.id, &view.head.sha256[..16]));
        if path.symlink_metadata().is_ok() {
            let audited = verify(&path)?;
            if audited.head != view.head.sha256 {
                return Err(setup(format!("{} holds a backup of another head", path.display())));
            }
            // Whoever made it may have been killed before this.
            File::open(&into)?.sync_all()?;
            return Ok(Copied { audited, path, new: false });
        }
        let staging = into.join(format!(".new-{}", fresh()?));
        folder(&staging)?;
        let make = || -> Result<Audited> {
            segments::export(self.dir.join("journal"), &view.tip.active().1, view.end, staging.join("journal"))?;
            let label = Label { id: self.id.clone(), head: view.head.clone(), end: view.end };
            let mut file = File::create_new(staging.join("backup.json"))?;
            file.write_all(&serde_json::to_vec(&label).map_err(io::Error::from)?)?;
            file.sync_all()?;
            File::open(&staging)?.sync_all()?;
            let audited = verify(&staging)?;
            rename_new(&staging, &path)?;
            File::open(&into)?.sync_all()?;
            Ok(audited)
        };
        let audited = make().inspect_err(|_| { let _ = fs::remove_dir_all(&staging); })?;
        Ok(Copied { path, new: true, audited })
    }

    /// Give a repository without a journal the one in a backup. It starts
    /// paused, so that nobody works on it before a person has looked, and no
    /// earlier claim can finish work in it.
    pub fn restore(start: &Path, backup: &Path, by: Actor, itl: Option<String>, now: u64) -> Result<(Self, Audited)> {
        let site = Site::new(start)?;
        let label = Label::read(backup)?;
        if !super::repository::valid_id(&label.id) {
            return Err(setup("the backup has an invalid repository ID"));
        }
        if let Some(id) = site.id()?.filter(|id| *id != label.id) {
            return Err(setup(format!("this repository uses another journal, {id}")));
        }
        let dir = site.journals.join(&label.id);
        if dir.symlink_metadata().is_ok() {
            return Err(setup(format!("the journal is already at {}. A restore never replaces one. `itl work init` finds it", dir.display())));
        }
        let audited = verify(backup)?;
        site.prepare()?;
        let staging = site.journals.join(format!(".new-{}", fresh()?));
        // The folder's name is the journal's ID, also while it is prepared.
        let inner = staging.join(&label.id);
        folder(&staging)?;
        let id = format!("restore-{}", fresh()?);
        let make = || -> Result<()> {
            folder(&inner)?;
            folder(&super::made(&inner))?;
            let journal = backup.join("journal");
            segments::export(&journal, &segments::active(&journal)?, label.end, inner.join("journal"))?;
            Home::of(&site.git)?.save(&inner)?;
            let shared = Shared::open(inner.clone())?;
            shared.rebuild()?;
            let pause = Request { id, by: Some(by), code: None, call: None, itl, expect: None, changes: vec![Ask::Pause {}] };
            shared.apply(&pause, now).map_err(|failed| Trouble::from(failed.fault))?;
            // Put it in place without rows. If this is killed before the place
            // is saved, the next command has to make them, which does it.
            fs::remove_dir_all(super::made(&inner))?;
            rename_new(&inner, &dir)?;
            Shared::open(dir.clone())?.rebuild()
        };
        let made = make();
        let _ = fs::remove_dir_all(&staging);
        made?;
        if site.id()?.is_none() { site.point(&label.id, false)?; }
        let shared = Self::find(start)?;
        if shared.id() != label.id {
            return Err(setup("another journal was created meanwhile"));
        }
        Ok((shared, audited))
    }
}
