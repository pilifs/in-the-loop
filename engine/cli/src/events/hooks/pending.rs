//! A complete queued start can explain why a shared request has no
//! inspectable call yet. Reading it neither writes nor acknowledges it.
use super::{client, Queued, FORMAT, FULL, MOST};
use crate::Result;
use itl_adapters::git;
use itl_local::{agents::{checkout, Place, Queue}, provenance};
use itl_standard::Id;
use std::{collections::{BTreeSet, HashMap, HashSet}, fs, io, path::{Path, PathBuf}};

#[derive(Default)]
pub(crate) struct Pending {
    /// Session, start and source stream. Two streams may have the same start.
    pub calls: BTreeSet<(Id, Id, String)>,
    pub partial: bool,
}

#[derive(Default)]
pub(crate) struct Queues {
    dirs: BTreeSet<PathBuf>,
    partial: bool,
}

impl Queues {
    /// A pinned set of registered streams, including retired worktrees.
    pub fn registered(root: &Path, streams: &[String]) -> Self {
        let mut result = Self::default();
        for stream in streams {
            match Queue::registered(root, stream) {
                Ok(dir) => { result.dirs.insert(dir); }
                Err(_) => result.partial = true,
            }
        }
        result
    }

    /// Older installations lack registrations. Limit discovery to verified
    /// worktrees of the Git store selected by the user.
    pub fn discover(root: &Path) -> Self {
        let mut result = match provenance::sources(root) {
            Ok(streams) => Self::registered(root, &streams),
            Err(_) => Self { partial: true, ..Self::default() },
        };
        let mut add = || -> Result<()> {
            let (here, common) = checkout(root)?;
            for at in git::worktrees(&here)? {
                if !checkout(&at).is_ok_and(|(actual, git)| actual == at && git == common) { continue; }
                match Queue::of(&at) {
                    Ok(queue) => { result.dirs.insert(queue.path().to_owned()); }
                    Err(_) => result.partial = true,
                }
            }
            Ok(())
        };
        if add().is_err() { result.partial = true; }
        result
    }

    pub fn journals(&self) -> impl Iterator<Item = PathBuf> + '_ {
        self.dirs.iter().filter_map(|dir| dir.parent().map(Path::to_owned))
    }

    /// Bound directory entries across the whole query. Filter by owner
    /// before opening any payload, with one ordinary batch for all matches.
    pub fn pending(&self, wanted: &HashMap<Id, (&str, HashSet<Id>)>) -> Pending {
        if wanted.is_empty() { return Pending::default(); }
        let mut found = Pending { partial: self.partial, ..Pending::default() };
        let (mut names, mut reads) = (MOST, 4 * FULL);
        for dir in &self.dirs {
            let files = match fs::read_dir(dir) {
                Ok(files) => files,
                Err(e) if e.kind() == io::ErrorKind::NotFound => continue,
                Err(_) => { found.partial = true; continue; }
            };
            let entries: Vec<_> = files.take(names + 1).collect();
            // A truncated directory iteration has no deterministic order.
            if entries.len() > names { found.partial = true; break; }
            names -= entries.len();
            let mut files: Vec<_> = entries.into_iter().filter_map(|entry| {
                if entry.is_err() { found.partial = true; }
                entry.ok().map(|file| file.path())
            }).collect();
            files.sort_unstable();
            for file in files {
                let Some(place) = Place::of(&file) else { found.partial = true; continue };
                let Some((name, id)) = place.owner.split_once('-') else { continue };
                let Ok(session) = id.parse::<Id>() else { continue };
                let Some((expected, calls)) = wanted.get(&session) else { continue };
                if name != *expected { continue; }
                if reads == 0 { found.partial = true; return found; }
                reads -= 1;
                if place.lost { found.partial = true; continue; }
                match start(&file, name, session) {
                    Ok(Some(id)) if calls.contains(&id) => {
                        let Some(stream) = dir.parent().and_then(Path::file_name).and_then(|s| s.to_str()) else {
                            found.partial = true;
                            continue;
                        };
                        found.calls.insert((session, id, stream.to_owned()));
                    }
                    Err(_) => found.partial = true,
                    _ => (),
                }
            }
        }
        found
    }
}

// Incomplete writes, unsupported formats and damaged files are gaps. In
// particular, never manufacture a lost-event observation from a read.
fn start(file: &Path, name: &str, session: Id) -> Result<Option<Id>> {
    let bytes = crate::capture::read_bounded(file, 16 * 1024)?;
    let queued: Queued = serde_json::from_slice(&bytes)?;
    let event = queued.event;
    if !matches!(queued.format, 1 | FORMAT) || queued.session != session || event.version != 1
        || !client(&event.source).is_some_and(|one| one.name == name) || !event.inputs.is_empty() {
        return Err("unconfirmed queued hook".into());
    }
    if event.kind != "ToolStarted" { return Ok(None); }
    Ok(Some(event.id()?))
}
