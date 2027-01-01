//! A backup holds the journal's files, in a folder with its ID, and a label.
//! Everything else follows from those.
use super::{audited, older, repository::{setup, Home, Site}, Audited, Result, Shared, Trouble};
use crate::{ends::Ends, fresh, pack, past::{made, stream, Open}, private, snapshot::{rename_new, Taken}, Part};
use itl_engine::journal::Head;
use itl_work::{Actor, Ask, Entries, Request};
use serde::{Deserialize, Serialize};
use std::{
    fs::{self, DirBuilder, File}, io::{self, Write}, os::unix::fs::DirBuilderExt, path::{Component, Path, PathBuf}, rc::Rc,
};

/// Which journal was copied, and up to where. The journal itself says what
/// it takes to read it.
#[derive(Serialize, Deserialize)]
struct Label { id: String, head: Head, end: u64 }

impl Label {
    fn read(backup: &Path) -> Result<Self> {
        let bytes = fs::read(backup.join("backup.json")).map_err(|e| setup(format!("no backup in {}: {e}", backup.display())))?;
        let label: Self = serde_json::from_slice(&bytes).map_err(|e| Trouble::Journal(format!("the backup's label: {e}")))?;
        // It becomes part of a path.
        let one = Path::new(&label.id).components().collect::<Vec<_>>();
        if !matches!(one[..], [Component::Normal(name)] if name == label.id.as_str()) { return Err(setup("the backup has an invalid repository ID")); }
        Ok(label)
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
    let dir = backup.join(&label.id);
    if !older::is(backup) { return check(&dir, &label); }
    // One from an older itl. Look at what a restore would make of it.
    let temp = Temporary(std::env::temp_dir().join(format!("itl-backup-{}", fresh()?)));
    folder(&temp.0)?;
    let copy = temp.0.join(&label.id);
    folder(&copy)?;
    older::copy(&backup.join("journal"), &label.id, Some(label.end), None, &copy)?;
    check(&copy, &label)
}

fn check(dir: &Path, label: &Label) -> Result<Audited> {
    let ends = Ends::load(dir)?;
    if ends.unsettled(dir)? { return Err(Trouble::Journal("the backup goes on after its end".into())); }
    pack::check(dir, stream(dir)?, &ends.packs, 0)?;
    let open = Open::<Entries>::replayed(dir, ends.part(dir, Part::Events)?, Rc::default())?;
    if open.past.head != label.head { return Err(Trouble::Journal("the backup does not end at the head on its label".into())); }
    audited(&open.past, ends.packs.len())
}

struct Temporary(PathBuf);

impl Drop for Temporary {
    fn drop(&mut self) { let _ = fs::remove_dir_all(&self.0); }
}

impl Shared {
    /// Copy the journal into a private folder and check the copy. Writers can
    /// go on meanwhile.
    pub fn backup(&self, into: &Path) -> Result<Copied> {
        let into = into.canonicalize().map_err(|e| setup(format!("cannot use {}: {e}", into.display())))?;
        if into.starts_with(self.dir.parent().unwrap_or(&self.dir)) || !private(&into, true)? {
            return Err(setup("choose a private folder outside ITL's own"));
        }
        let (lock, ends, _) = self.captured()?;
        let taken = Taken::new(&self.dir, ends)?;
        drop(lock);
        let (head, end) = (taken.ends.head.clone(), taken.ends.events);
        let path = into.join(format!("{}-{}", self.id, &head.sha256[..16]));
        if path.symlink_metadata().is_ok() {
            let audited = verify(&path)?;
            if audited.head != head.sha256 {
                return Err(setup(format!("{} holds a backup of another head", path.display())));
            }
            // Whoever made it may have been killed before this.
            File::open(&into)?.sync_all()?;
            return Ok(Copied { audited, path, new: false });
        }
        let staging = into.join(format!(".new-{}", fresh()?));
        folder(&staging)?;
        let make = || -> Result<Audited> {
            let copy = staging.join(&self.id);
            folder(&copy)?;
            taken.copy(&copy)?;
            File::open(&copy)?.sync_all()?;
            let label = Label { id: self.id.clone(), head: head.clone(), end };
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
            if older::is(backup) {
                older::copy(&backup.join("journal"), &label.id, Some(label.end), None, &inner)?;
            } else {
                let from = backup.join(&label.id);
                Taken::new(&from, Ends::load(&from)?)?.copy(&inner)?;
            }
            Home::of(&site.git)?.save(&inner)?;
            let shared = Shared::open(inner.clone())?;
            shared.rebuild()?;
            let pause = Request { id, by: Some(by), code: None, call: None, itl, expect: None, changes: vec![Ask::Pause {}] };
            shared.apply(&pause, now).map_err(|failed| Trouble::from(failed.fault))?;
            // Put it in place without rows. If this is killed before the place
            // is saved, the next command has to make them, which does it.
            fs::remove_dir_all(made::<Entries>(&inner))?;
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
