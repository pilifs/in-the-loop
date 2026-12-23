//! Write private payloads before the journal intent. Unreferenced files
//! after interruption are never read, replayed or exported.
use super::{fresh, private, Result, Store};
use itl_engine::{digest_hex, sha256};
use itl_standard::{Fact, Id, Record, Source, View};
use std::{fs::{self, File}, io::{Read, Write}, os::unix::fs::OpenOptionsExt, path::Path};

pub const DETAIL: u32 = 0x49544c09;
pub const APPLICATION: u32 = 0x49544c0a;
pub const PAYLOAD_LIMIT: usize = 1024 * 1024;

/// The journal names a private payload that is absent from this copy.
/// Permission, format and digest failures are separate errors.
#[derive(Debug)]
pub struct MissingPayload([u8; 32]);

impl std::fmt::Display for MissingPayload {
    fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
        write!(f, "missing extension payload data-{}", digest_hex(self.0))
    }
}

impl std::error::Error for MissingPayload {}

pub(super) fn load(dir: &Path, digest: [u8; 32]) -> Result<Vec<u8>> {
    let path = dir.join(format!("data-{}", digest_hex(digest)));
    if !private(&path, false)? { return Err(MissingPayload(digest).into()); }
    let mut bytes = Vec::new();
    File::open(path)?.take((PAYLOAD_LIMIT + 1) as u64).read_to_end(&mut bytes)?;
    if bytes.len() > PAYLOAD_LIMIT || sha256(&bytes) != digest {
        return Err("extension payload does not match journal".into());
    }
    Ok(bytes)
}

pub(super) fn save(dir: &Path, bytes: &[u8]) -> Result<[u8; 32]> {
    if bytes.len() > PAYLOAD_LIMIT { return Err("extension payload exceeds 1 MiB".into()); }
    let digest = sha256(bytes);
    let path = dir.join(format!("data-{}", digest_hex(digest)));
    if private(&path, false)? {
        load(dir, digest)?;
    } else {
        let temp = dir.join(format!("new-{}", fresh()?));
        install(&temp, &path, |file| file.write_all(bytes))?;
    }
    Ok(digest)
}

pub(super) fn stage(dir: &Path, topic: u32, bytes: &[u8]) -> Result<impl Fn(Id, Id) -> Record + use<>> {
    if !matches!(topic, DETAIL | APPLICATION) { return Err("unknown payload topic".into()); }
    let digest = save(dir, bytes)?;
    Ok(move |id, cause| Record::new(id, Source::Extension, Fact::Extension { topic, cause, sha256: digest }))
}

pub(super) fn install(temp: &Path, path: &Path, write: impl FnOnce(&mut File) -> std::io::Result<()>) -> std::io::Result<()> {
    let mut file = File::options().write(true).create_new(true).mode(0o600).open(temp)?;
    write(&mut file)
        .and_then(|()| file.sync_all())
        .and_then(|()| fs::rename(temp, path))
        .inspect_err(|_| { let _ = fs::remove_file(temp); })
}

impl Store {
    /// Stage a payload under the writer lock. Include the returned commitment
    /// in the next append. The intent sync also syncs staged directory entries.
    pub fn attachment(&self, topic: u32, id: Id, cause: Id, bytes: &[u8]) -> Result<Record> {
        Ok(self.stage_attachment(topic, bytes)?(id, cause))
    }

    /// Stage shared bytes once. Each record in this group has its own ID
    /// and cause, even when it shares the payload with another record.
    pub fn stage_attachment(&self, topic: u32, bytes: &[u8]) -> Result<impl Fn(Id, Id) -> Record + '_> {
        if !self.writable() { return Err("read-only store".into()); }
        stage(self.path(), topic, bytes)
    }

    pub fn payload(&self, digest: [u8; 32]) -> Result<Vec<u8>> {
        load(self.path(), digest)
    }

    /// Visit committed private extensions in journal order.
    pub fn attachments(&self, topic: u32) -> impl DoubleEndedIterator<Item = (u64, Id, Id, [u8; 32])> + '_ {
        self.attachments_in(topic, 0..self.count())
    }

    /// Visit just the selected offsets in the ordered extension index.
    pub fn attachments_in(&self, topic: u32, offsets: std::ops::Range<u64>)
        -> impl DoubleEndedIterator<Item = (u64, Id, Id, [u8; 32])> + '_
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
