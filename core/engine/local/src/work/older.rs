//! How an older itl kept this journal: in the folder `journal`, with a
//! segment for each 512 entries. The entries are the same, byte for byte and
//! with the same heads. As long as that folder is there, it is what counts.
use super::{super::{ends::Ends, rows::{self, Line}, PATIENT}, busy_lock, repository::Site, setup, Result, Trouble};
use itl_engine::journal::{segments, tail::Groups, Head};
use itl_work::{Entries, Json};
use std::{fs::{self, File}, io::{self, BufReader, Read}, os::unix::fs::OpenOptionsExt, path::Path};

pub(super) fn is(dir: &Path) -> bool { dir.join("journal").symlink_metadata().is_ok() }

/// Copy the entries to the present format, in a folder that has no file of it.
/// An older backup says where they end. `rows` are those of the older itl.
pub(super) fn copy(journal: &Path, id: &str, end: Option<u64>, rows: Option<&Path>, to: &Path) -> Result<()> {
    let active = segments::active(journal)?;
    let part = segments::part(journal, &active)?;
    let mut groups = Groups::all(Entries::identity(id), Entries, BufReader::with_capacity(1 << 16, segments::reader(journal, &active)?))?;
    while groups.next().transpose().ok().flatten().is_some() { if end == Some(groups.reached().1) { break; } }
    let (head, at): (Head, u64) = (groups.reached().0.clone(), groups.reached().1);
    if let Some(end) = end { if at != end { return Err(Trouble::Journal("it does not go up to the end on its label".into())); } }
    // Only a last write that never finished may follow. This tells it from damage.
    else if part.group::<Json>(at)?.is_some() { return Err(Trouble::Journal("a group does not follow the last".into())); }
    let start = part.start()?.1;
    let log = rows.and_then(|rows| rows::read_file(rows.join(format!("{start:016x}.log"))).ok()).unwrap_or_default();
    if Line::follow(&log, start).last().is_some_and(|(line, _)| line.end > at) { return Err(Trouble::Journal("entries that were recorded are missing at its end".into())); }
    let mut events = File::options().write(true).create_new(true).mode(0o600).open(to.join("events"))?;
    io::copy(&mut segments::reader(journal, &active)?.take(at), &mut events)?;
    events.sync_all()?;
    Ok(Ends::begin(to, head, at, None).map(drop)?)
}

impl super::Shared {
    /// Move the journal from the format of an older itl to the present one.
    /// What that itl had stays in `journal-1`. Returns whether there was
    /// anything to do. After this no older itl can use the journal.
    pub fn upgrade(start: &Path) -> Result<(Self, bool)> {
        let site = Site::new(start)?;
        let id = site.id()?.ok_or_else(|| setup("this repository names no shared journal"))?;
        let dir = site.own(&id)?;
        let lock = busy_lock(&dir, true, PATIENT)?;
        let new = is(&dir);
        if new {
            // Left by one that was interrupted. They never counted.
            for name in ["events", "ends"] {
                match fs::remove_file(dir.join(name)) { Err(e) if e.kind() != io::ErrorKind::NotFound => return Err(e.into()), _ => {} }
            }
            copy(&dir.join("journal"), &id, None, Some(&dir.join("rows-2")), &dir)?;
            File::open(&dir)?.sync_all()?;
            crate::reached("prepared")?;
            // A cut in the middle of this can leave both names on some file systems.
            let aside = (1..).map(|n| dir.join(format!("journal-{n}"))).find(|path| path.symlink_metadata().is_err()).expect("a free name");
            super::super::snapshot::rename_new(&dir.join("journal"), &aside)?;
            crate::reached("switched")?;
        }
        drop(lock);
        // This also syncs the folder. The one who changed it may have been stopped before that.
        let shared = Self::open(dir)?;
        shared.rebuild()?;
        Ok((shared, new))
    }
}
