//! Private content that records name by its digest. In the first format of a
//! history each has a file, written before the journal names it. In the second
//! one they follow each other in `payloads`, and [super::ends] says how far.
//! What an interrupted write left is never read, replayed or exported.
use super::{fresh, private, Captured, Ends, Part, Result, Store};
use itl_engine::{digest_hex, journal::tail, sha256, Event};
use itl_standard::{Fact, Id, Record, Source, View};
use std::{
    collections::{HashMap, HashSet}, fs::{self, File}, io::{self, BufReader, Read, Write},
    os::unix::fs::OpenOptionsExt, path::{Path, PathBuf}, sync::{Mutex, OnceLock},
};

pub const DETAIL: u32 = 0x49544c09;
pub const APPLICATION: u32 = 0x49544c0a;
pub const PAYLOAD_LIMIT: usize = 1024 * 1024;

pub(super) type Digest = [u8; 32];

/// The journal names a private payload that is absent from this copy.
/// Permission, format and digest failures are separate errors.
#[derive(Debug)]
pub struct MissingPayload(Digest);

impl std::fmt::Display for MissingPayload {
    fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
        write!(f, "missing extension payload data-{}", digest_hex(self.0))
    }
}

impl std::error::Error for MissingPayload {}

/// The payload is there, but not with the content that the journal names.
#[derive(Debug)]
pub(super) struct ChangedPayload;

impl std::fmt::Display for ChangedPayload {
    fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result { f.write_str("extension payload does not match journal") }
}

impl std::error::Error for ChangedPayload {}

/// The name of the file that a payload has in the first format.
pub(super) fn own(dir: &Path, digest: Digest) -> PathBuf { dir.join(format!("data-{}", digest_hex(digest))) }

pub(super) fn load(dir: &Path, digest: Digest) -> Result<Vec<u8>> {
    let path = own(dir, digest);
    if !private(&path, false)? { return Err(MissingPayload(digest).into()); }
    let mut bytes = Vec::new();
    File::open(path)?.take((PAYLOAD_LIMIT + 1) as u64).read_to_end(&mut bytes)?;
    if bytes.len() > PAYLOAD_LIMIT || sha256(&bytes) != digest { return Err(ChangedPayload.into()); }
    Ok(bytes)
}

pub(super) fn save(dir: &Path, bytes: &[u8]) -> Result<Digest> {
    let digest = sha256(bytes);
    let path = own(dir, digest);
    if private(&path, false)? {
        load(dir, digest)?;
    } else {
        let temp = dir.join(format!("new-{}", fresh()?));
        install(&temp, &path, |file| file.write_all(bytes))?;
    }
    Ok(digest)
}

pub(super) fn install(temp: &Path, path: &Path, write: impl FnOnce(&mut File) -> io::Result<()>) -> io::Result<()> {
    let mut file = File::options().write(true).create_new(true).mode(0o600).open(temp)?;
    write(&mut file)
        .and_then(|()| file.sync_all())
        .and_then(|()| fs::rename(temp, path))
        .inspect_err(|_| { let _ = fs::remove_file(temp); })
}

/// How the file for all payloads begins.
pub(super) fn header(stream: &str) -> Result<Vec<u8>> {
    Ok(tail::sealed(&serde_json::to_vec(&("itl-payloads/v1", stream))?)?)
}

/// The payloads that these records name, each once and in order.
pub(super) fn named(group: &[Event<Record>]) -> impl Iterator<Item = Digest> + '_ {
    let mut seen = HashSet::new();
    group.iter().filter_map(move |event| match event.input.fact {
        Fact::Extension { topic: DETAIL | APPLICATION, sha256, .. } if seen.insert(sha256) => Some(sha256),
        _ => None,
    })
}

/// The payloads of a history as they were when it was opened, and those that
/// wait to be written with their groups.
pub(super) struct Payloads {
    dir: PathBuf,
    /// The file for all of them, in the second format.
    pub file: Option<Captured>,
    /// Where each of them is in there. A full read looks once.
    places: OnceLock<HashMap<Digest, u64>>,
    /// Whether some still have files of their own, from the first format. In the second one none gets any.
    apart: OnceLock<bool>,
    /// The newer file that took in separate payloads while this reader was open.
    moved: Mutex<Option<Box<Self>>>,
    staged: Mutex<HashMap<Digest, Vec<u8>>>,
}

impl Payloads {
    pub fn first(dir: &Path) -> Self {
        Self { dir: dir.to_owned(), file: None, places: OnceLock::new(), apart: OnceLock::new(), moved: Mutex::default(), staged: Mutex::default() }
    }

    /// Call with a lock on the folder.
    pub fn second(dir: &Path, ends: &Ends) -> Result<Self> {
        Ok(Self { file: Some(ends.part(dir, Part::Payloads)?), ..Self::first(dir) })
    }

    /// The same payloads after a write.
    pub fn after(&self, ends: &Ends) -> Result<Self> { Ok(Self { apart: self.apart.clone(), ..Self::second(&self.dir, ends)? }) }

    pub fn apart(&self) -> Result<bool> {
        if let Some(apart) = self.apart.get() { return Ok(*apart); }
        let mut apart = false;
        for file in fs::read_dir(&self.dir)? { if file?.file_name().as_encoded_bytes().starts_with(b"data-") { apart = true; break; } }
        Ok(*self.apart.get_or_init(|| apart))
    }

    /// Forget those that wait. They are written now, or were refused.
    pub fn clear(&self) { self.staged.lock().unwrap().clear(); }

    /// The payload whose frame begins at this byte.
    pub fn at(&self, at: u64, digest: Digest) -> Result<Vec<u8>> {
        let file = self.file.as_ref().ok_or("this history has no file for all payloads")?;
        match tail::unsealed(&mut file.reader_at(at)) {
            Ok(Some((bytes, sha256))) if sha256 == digest_hex(digest) => Ok(bytes),
            Err(e) if !matches!(e.kind(), io::ErrorKind::InvalidData | io::ErrorKind::UnexpectedEof) => Err(e.into()),
            _ => Err(ChangedPayload.into()),
        }
    }

    /// Every payload in the file from this byte on, by its place. This reads
    /// only where each of them ends, so it does not check their content.
    pub fn places(&self, stream: &str, from: Option<u64>) -> Result<Vec<(Digest, u64)>> {
        let Some(file) = &self.file else { return Ok(vec![]) };
        let header = header(stream)?;
        let mut begins = vec![0; header.len()];
        file.reader_at(0).read_exact(&mut begins)?;
        if begins != header { return Err("the payloads belong to another history".into()); }
        let (mut at, mut found) = (from.unwrap_or(header.len() as u64), Vec::new());
        let mut reader = BufReader::with_capacity(64 * 1024, file.reader_at(at));
        while at < file.length {
            let (mut length, mut sha256) = ([0; 4], [0; 64]);
            reader.read_exact(&mut length)?;
            let length = u32::from_le_bytes(length);
            reader.seek_relative(length.into())?;
            reader.read_exact(&mut sha256)?;
            found.push((parse(&sha256).ok_or(ChangedPayload)?, at));
            at += tail::AROUND + u64::from(length);
        }
        Ok(found)
    }

    pub fn place(&self, digest: Digest) -> Result<Option<u64>> {
        if self.file.is_none() { return Ok(None); }
        if self.places.get().is_none() {
            let stream = self.dir.file_name().and_then(|name| name.to_str()).ok_or("missing stream ID")?;
            let _ = self.places.set(self.places(stream, None)?.into_iter().collect());
        }
        Ok(self.places.get().and_then(|places| places.get(&digest)).copied())
    }

    /// A payload that only this process knows so far.
    pub fn staged(&self, digest: Digest) -> Option<Vec<u8>> { self.staged.lock().unwrap().get(&digest).cloned() }

    /// One in the file for all of them, or in a file of its own.
    fn here(&self, place: Option<u64>, digest: Digest) -> Result<Vec<u8>> {
        match place {
            Some(at) => self.at(at, digest),
            None if self.file.is_some() && !self.apart()? => Err(MissingPayload(digest).into()),
            None => load(&self.dir, digest),
        }
    }

    /// A reader can outlive the first pack --free, which removes the separate
    /// files. Look up a missing one by its original digest in the newer file.
    /// Keep the journal and its head pinned, and check the bytes on every read.
    pub fn load_from(&self, place: Option<u64>, digest: Digest) -> Result<Vec<u8>> {
        let missing = match self.here(place, digest) {
            Err(e) if place.is_none() && (e.is::<MissingPayload>()
                || e.downcast_ref::<io::Error>().is_some_and(|e| e.kind() == io::ErrorKind::NotFound)) => e,
            found => return found,
        };
        let mut moved = self.moved.lock().unwrap();
        if let Some(later) = moved.as_ref() {
            if let Some(at) = later.place(digest)? { return later.at(at, digest); }
        }
        let super::Found::Second(ends) = super::Found::load(&self.dir, super::past::stream(&self.dir)?)? else { return Err(missing) };
        if self.file.as_ref().is_some_and(|file| file.length >= ends.payloads) { return Err(missing); }
        let later = Self::second(&self.dir, &ends)?;
        let Some(at) = later.place(digest)? else { return Err(missing) };
        let bytes = later.at(at, digest)?;
        *moved = Some(Box::new(later));
        Ok(bytes)
    }

    pub fn load(&self, digest: Digest) -> Result<Vec<u8>> {
        match self.staged(digest) { Some(bytes) => Ok(bytes), None => self.load_from(self.place(digest)?, digest) }
    }

    /// Whether the history has this payload in one piece. One that got damaged is worth writing again.
    pub fn sound(&self, place: Option<u64>, digest: Digest) -> Result<bool> {
        match self.here(place, digest) {
            Ok(_) => Ok(true),
            Err(error) if error.is::<MissingPayload>() || error.is::<ChangedPayload>() => Ok(false),
            Err(error) => Err(error),
        }
    }

    /// Whether a payload with this name was written, in any state.
    pub fn holds(&self, digest: Digest) -> Result<bool> {
        Ok(self.place(digest)?.is_some() || private(&own(&self.dir, digest), false)?)
    }

    /// Take the bytes of a payload for the next group. Returns what makes a
    /// record of an ID and its cause. Several records can share the bytes.
    pub fn stage(&self, topic: u32, bytes: Vec<u8>) -> Result<impl Fn(Id, Id) -> Record + use<>> {
        if !matches!(topic, DETAIL | APPLICATION) { return Err("unknown payload topic".into()); }
        if bytes.len() > PAYLOAD_LIMIT { return Err("extension payload exceeds 1 MiB".into()); }
        let digest = if self.file.is_none() { save(&self.dir, &bytes)? } else {
            let digest = sha256(&bytes);
            self.staged.lock().unwrap().insert(digest, bytes);
            digest
        };
        Ok(move |id, cause| Record::new(id, Source::Extension, Fact::Extension { topic, cause, sha256: digest }))
    }

    /// The staged payloads that a group names, as they go into the file from
    /// this byte on, and where each will be. `has` knows the others.
    pub fn take(&self, group: &[Event<Record>], from: u64, has: impl Fn(Digest) -> Result<bool>) -> Result<(Vec<u8>, Vec<(Digest, u64)>)> {
        if self.file.is_none() { return Ok((vec![], vec![])); }
        let (staged, mut new, mut places) = (self.staged.lock().unwrap(), Vec::new(), Vec::new());
        for digest in named(group) {
            if !has(digest)? { new.push((digest, staged.get(&digest).ok_or(MissingPayload(digest))?)); }
        }
        let mut bytes = Vec::with_capacity(new.iter().map(|(_, content)| content.len() + tail::AROUND as usize).sum());
        for (digest, content) in new {
            places.push((digest, from + bytes.len() as u64));
            tail::seal_into(&mut bytes, content, digest)?;
        }
        Ok((bytes, places))
    }
}

pub(super) fn parse(hex: &[u8]) -> Option<Digest> {
    let mut digest = [0; 32];
    for (byte, pair) in digest.iter_mut().zip(hex.chunks(2)) {
        *byte = u8::from_str_radix(std::str::from_utf8(pair).ok()?, 16).ok()?;
    }
    (digest_hex(digest).as_bytes() == hex).then_some(digest)
}

impl Store {
    /// Stage a payload under the writer lock. Include the returned commitment
    /// in the next append.
    pub fn attachment(&self, topic: u32, id: Id, cause: Id, bytes: &[u8]) -> Result<Record> {
        Ok(self.stage_attachment(topic, bytes.to_vec())?(id, cause))
    }

    /// Stage shared bytes once. Each record in this group has its own ID
    /// and cause, even when it shares the payload with another record.
    pub fn stage_attachment(&self, topic: u32, bytes: Vec<u8>) -> Result<impl Fn(Id, Id) -> Record + use<>> {
        if !self.writable() { return Err("read-only store".into()); }
        self.payloads.stage(topic, bytes)
    }

    pub fn payload(&self, digest: Digest) -> Result<Vec<u8>> { self.payloads.load(digest) }

    /// Visit committed private extensions in journal order.
    pub fn attachments(&self, topic: u32) -> impl DoubleEndedIterator<Item = (u64, Id, Id, Digest)> + '_ {
        self.attachments_in(topic, 0..self.count())
    }

    /// Visit just the selected offsets in the ordered extension index.
    pub fn attachments_in(&self, topic: u32, offsets: std::ops::Range<u64>)
        -> impl DoubleEndedIterator<Item = (u64, Id, Id, Digest)> + '_
    {
        attachments_in(self.view(), topic, offsets)
    }
}

pub(super) fn attachments_in(view: &View, topic: u32, offsets: std::ops::Range<u64>)
    -> impl DoubleEndedIterator<Item = (u64, Id, Id, [u8; 32])> + '_
{
    let issues = view.issues();
    let start = issues.partition_point(|&(offset, ..)| offset < offsets.start);
    // Bound the slice at both ends so a reader can start at the newest attachment.
    let rest = &issues[start..];
    let end = rest.partition_point(|&(offset, ..)| offset < offsets.end);
    rest[..end].iter().filter_map(move |&(offset, id, decision)| {
        if decision != itl_standard::Decision::Opaque { return None; }
        match view.record(id)?.fact {
            Fact::Extension { topic: t, cause, sha256 } if t == topic => Some((offset, id, cause, sha256)),
            _ => None,
        }
    })
}

#[test]
fn failed_payload_installation_removes_only_the_new_staging_file() {
    let dir = std::env::temp_dir().join(format!("itl-test-{}", fresh().unwrap()));
    super::folder(&dir).unwrap();
    let temp = dir.join("new");
    let path = dir.join("data");
    fs::write(&temp, b"existing").unwrap();
    assert!(install(&temp, &path, |_| Ok(())).is_err());
    assert_eq!(fs::read(&temp).unwrap(), b"existing");
    fs::remove_file(&temp).unwrap();

    let error = install(&temp, &path, |file| {
        file.write_all(b"partial")?;
        Err(std::io::Error::other("write failed"))
    }).unwrap_err();
    assert_eq!(error.to_string(), "write failed");
    assert!(!temp.exists() && !path.exists());

    // A socket cannot be synced. Leave the staging name in place so
    // only the sync failure prevents publication.
    assert!(install(&temp, &path, |file| {
        let (socket, _peer) = std::os::unix::net::UnixStream::pair()?;
        *file = File::from(std::os::fd::OwnedFd::from(socket));
        Ok(())
    }).is_err());
    assert!(!temp.exists() && !path.exists());

    // A directory refuses replacement after the file has been synced.
    fs::create_dir(&path).unwrap();
    assert!(install(&temp, &path, |file| file.write_all(b"whole")).is_err());
    assert!(!temp.exists() && path.is_dir());
    fs::remove_dir_all(dir).unwrap();
}
