//! Take a private copy while cooperating writers continue to append.
//! Only a complete, verified copy gets the stream name.
use super::{fresh, location, payload::{self, Payloads}, private, Access, Captured, Ends, Result, Store, Tip};
use itl_engine::journal::{self, Head};
use itl_standard::{project, Archive, Index};
use std::{
    collections::HashSet, ffi::CString, fs::{self, DirBuilder, File}, io::{self, BufReader, Write},
    os::unix::{ffi::OsStrExt, fs::{DirBuilderExt, OpenOptionsExt}},
    path::{Path, PathBuf},
};

/// The files of a journal in the second format, as of one moment. Others can
/// go on, and put packs together as soon as the lock is free.
pub(super) struct Taken { pub ends: Ends, parts: Vec<(String, Captured)>, packs: Vec<(String, File)> }

impl Taken {
    /// Call this while nobody can write.
    pub fn new(dir: &Path, ends: Ends) -> Result<Self> {
        let parts = ends.parts().iter().map(|part| Ok((ends.file(*part), Captured { older: None, ..ends.part(dir, *part)? }))).collect::<Result<_>>()?;
        let packs = ends.packs.iter().map(|pack| -> Result<_> {
            let file = File::options().read(true).custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK).open(dir.join(pack.name()))?;
            super::check_private(&file.metadata()?, false)?;
            Ok((pack.name(), file))
        }).collect::<Result<_>>()?;
        Ok(Self { ends, parts, packs })
    }

    /// Copy them to a folder that has none of them.
    pub fn copy(&self, to: &Path) -> Result<()> {
        let new = |name: &str, from: &mut dyn io::Read| -> io::Result<()> {
            let mut file = File::options().write(true).create_new(true).mode(0o600).open(to.join(name))?;
            io::copy(from, &mut file)?;
            file.sync_all()
        };
        for (name, file) in &self.packs { new(name, &mut &*file)?; }
        for ((name, file), part) in self.parts.iter().zip(self.ends.parts()) {
            let begin = self.ends.begin_of(*part);
            new(name, &mut Captured { length: file.length - begin, head: file.head.clone(), file: file.file.try_clone()?, older: None }.reader())?;
        }
        self.ends.copy(to)
    }
}

// The journal only grows and writers never replace committed payloads.
// Capture the physical end under the same lock as the clean tip. A tail
// already present at capture must fail verification, even if a subsequent
// append would have made that tail valid.
struct SnapshotSource {
    stream: String,
    journal: Captured,
    payloads: Payloads,
    /// All files of the second format.
    taken: Option<Taken>,
}

impl SnapshotSource {
    fn capture(dir: PathBuf, expected: Option<&str>) -> Result<Self> {
        let source = Store::live(dir, super::PATIENT)?;
        let Access::Reader(journal) = source.access else { return Err("no recorded history".into()); };
        if expected.is_some_and(|pin| pin != journal.head.sha256) {
            return Err("snapshot requires the current head, see itl impact --head".into());
        }
        let taken = if source.payloads.file.is_none() { None } else { Some(Taken::new(&source.dir, Ends::load(&source.dir)?)?) };
        Ok(Self { stream: source.stream, journal, payloads: source.payloads, taken })
    }

    /// Copy the history to an empty folder with the name of its stream, and check the copy.
    fn stage(self, dir: &Path) -> Result<Head> {
        let new = |name: &str| File::options().write(true).create_new(true).mode(0o600).open(dir.join(name));
        if let Some(taken) = &self.taken {
            taken.copy(dir)?;
            let mut tip = new("tip")?;
            tip.write_all(&serde_json::to_vec(&super::Fence { head: taken.ends.head.clone(), pending: vec![], format: 2 })?)?;
            tip.sync_all()?;
        } else {
            let mut events = new("events")?;
            io::copy(&mut self.journal.reader(), &mut events)?;
            events.sync_all()?;
        }
        let archive = journal::history(BufReader::new(self.journal.reader()), Archive::identity(&self.stream), Archive, &self.journal.head)?;
        let index = project(&archive, Index)?;
        drop(archive);
        let mut copied = HashSet::new();
        for topic in [payload::DETAIL, payload::APPLICATION] {
            for (_, _, _, digest) in payload::attachments_in(index.state(0).unwrap(), topic, 0..self.journal.head.next) {
                if copied.insert(digest) && self.payloads.place(digest)?.is_none() {
                    payload::save(dir, &self.payloads.load(digest)?)?;
                }
            }
        }
        if self.taken.is_none() { finish_copy(dir, &self.journal.head)?; }
        File::open(dir)?.sync_all()?;
        super::upkeep::check_copy(dir.to_owned())?;
        Ok(self.journal.head)
    }
}

fn finish_copy(dir: &Path, head: &Head) -> Result<()> {
    let mut tip = File::options().write(true).create_new(true).mode(0o600).open(dir.join("tip"))?;
    tip.write_all(&serde_json::to_vec(&Tip { head: head.clone(), pending: vec![] })?)?;
    tip.sync_all()?;
    File::open(dir)?.sync_all()?;
    Ok(())
}

/// Rename without replacing anything. Even an empty directory at the target
/// must survive a race.
pub(super) fn rename_new(from: &Path, to: &Path) -> io::Result<()> {
    let from = CString::new(from.as_os_str().as_bytes())?;
    let to = CString::new(to.as_os_str().as_bytes())?;
    // SAFETY: both paths are live, NUL-terminated strings.
    match unsafe { libc::renameat2(libc::AT_FDCWD, from.as_ptr(), libc::AT_FDCWD, to.as_ptr(), libc::RENAME_NOREPLACE) } {
        0 => Ok(()),
        _ => Err(io::Error::last_os_error()),
    }
}

impl Store {
    /// Export a synthetic recording for offline replay. The new directory's
    /// name must match the stream. Use a trusted parent. No existing store
    /// is opened for writing, even if an earlier export was interrupted.
    pub fn save_simulation(dir: &Path, recording: &journal::Journal<Archive, journal::simulation::Memory>) -> Result<()> {
        let stream = dir.file_name().and_then(|p| p.to_str()).ok_or("missing stream ID")?;
        let head = recording.head();
        journal::recover(recording.bytes(), Archive::identity(stream), Archive, Some(head))?;
        DirBuilder::new().mode(0o700).create(dir)?;
        let mut file = File::options().write(true).create_new(true).mode(0o600).open(dir.join("events"))?;
        file.write_all(recording.bytes())?;
        file.sync_all()?;
        finish_copy(dir, head)
    }

    /// Copy the entire current stream into an existing trusted, owner-only
    /// directory. An expected head guards against later observations.
    /// The returned directory is ready for Store::offline.
    pub fn snapshot(root: &Path, destination: &Path, expected: Option<&str>) -> Result<(PathBuf, Head)> {
        let root = root.canonicalize()?;
        let dir = location(&root, false)?;
        let path = std::path::absolute(destination)?;
        // Check from the root down, before resolving any parent components.
        let mut checked = PathBuf::new();
        for part in path.components() {
            checked.push(part);
            if !checked.symlink_metadata()?.is_dir() {
                return Err("expected a snapshot directory without symlinks".into());
            }
        }
        let path = path.canonicalize()?;
        if path.starts_with(&root) || path.starts_with(dir.parent().unwrap()) || !private(&path, true)? {
            return Err("choose a private directory outside the worktree and local state".into());
        }
        let parent = File::open(&path)?;
        let source = SnapshotSource::capture(dir, expected)?;
        let target = path.join(&source.stream);
        let staging = path.join(format!(".itl-snapshot-{}", fresh()?));
        DirBuilder::new().mode(0o700).create(&staging)?;
        let publish = || -> Result<Head> {
            let copy = staging.join(target.file_name().ok_or("missing stream ID")?);
            DirBuilder::new().mode(0o700).create(&copy)?;
            let head = source.stage(&copy)?;
            rename_new(&copy, &target)?;
            Ok(head)
        };
        let head = publish();
        let _ = fs::remove_dir_all(&staging);
        let head = head?;
        parent.sync_all()?;
        Ok((target, head))
    }
}

#[test]
fn snapshot_keeps_the_captured_prefix_while_a_writer_adds_payloads() {
    use itl_standard::{Agent, Client, Fact, Id, Record, Source};

    let root = std::env::temp_dir().join(format!("itl-test-{}", fresh().unwrap()));
    let folder = |name| {
        let dir = root.join(name);
        DirBuilder::new().recursive(true).mode(0o700).create(&dir).unwrap();
        dir
    };
    let live = folder("live/stream");
    let writer = || Store::lock(live.clone(), true).unwrap().indexed().unwrap().0;
    let store = writer();
    let session = Record::new(Id(2), Source::Harness, Fact::Session {
        agent: Agent { id: Id(1), client: Client::Other },
    });
    let detail = store.attachment(payload::DETAIL, Id(3), Id(2), b"label").unwrap();
    let first = store.attachment(payload::APPLICATION, Id(4), Id(2), b"shared").unwrap();
    let second = store.attachment(payload::APPLICATION, Id(5), Id(2), b"shared").unwrap();
    let head = store.append_with_head(vec![session, detail, first, second]).unwrap();
    let capture = || SnapshotSource::capture(live.clone(), None).unwrap();
    let source = capture();
    let expected = fs::read(live.join("events")).unwrap();

    // Interleave an entire append before the first byte is copied.
    File::open(&live).unwrap().try_lock().unwrap();
    let store = writer();
    let later = store.attachment(payload::APPLICATION, Id(6), Id(2), b"later").unwrap();
    store.append(vec![later]).unwrap();
    assert!(SnapshotSource::capture(live.clone(), Some(&head.sha256)).is_err());
    let copy = folder("copy/stream");
    assert_eq!(source.stage(&copy).unwrap(), head);
    assert_eq!(fs::read(copy.join("events")).unwrap(), expected);
    assert_eq!(fs::read_dir(&copy).unwrap().count(), 4);
    let saved = Store::offline(copy).unwrap();
    assert_eq!(saved.history().unwrap().head(), &head);
    assert!(saved.view().record(Id(6)).is_none());
    // Reading backwards respects the same half-open offset range and topic.
    let ids = |range| saved.attachments_in(payload::APPLICATION, range).rev().map(|(_, id, ..)| id).collect::<Vec<_>>();
    assert_eq!(ids(1..4), [Id(5), Id(4)]);
    assert_eq!(ids(2..3), [Id(4)]);
    assert_eq!(ids(3..u64::MAX), [Id(5)]);
    assert!(ids(3..3).is_empty());
    for bytes in [b"label".as_slice(), b"shared"] {
        assert_eq!(saved.payload(itl_engine::sha256(bytes)).unwrap(), bytes);
    }

    // A tail present at capture time is damage, even if removed before copying.
    let mut file = File::options().append(true).open(live.join("events")).unwrap();
    let clean = file.metadata().unwrap().len();
    file.write_all(b"?").unwrap();
    assert!(capture().stage(&folder("tail")).is_err());
    let damaged = capture();
    file.set_len(clean).unwrap();
    assert!(damaged.stage(&folder("short")).is_err());

    let source = capture();
    let digest = journal::sha256_hex(b"shared");
    fs::write(live.join(format!("data-{digest}")), b"changed").unwrap();
    let partial = folder("partial");
    assert!(source.stage(&partial).is_err());
    assert!(!partial.join("tip").exists());
    fs::remove_dir_all(root).unwrap();
}
