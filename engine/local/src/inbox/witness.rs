//! Private append-only pins under the recorder's exclusive directory lock.
//! Each digest covers the previous digest followed by the canonical JSON
//! delta. The first link binds the format and stream. Recovery also needs
//! the journal's exact length and verified head. An incomplete tail stops it.
use super::{
    lanes::{Position, CAP},
    LANES,
};
use itl_engine::{journal::Head, sha256};
use serde::{Deserialize, Serialize};
use std::{
    fs::File,
    io::{self, BufRead, BufReader, Read, Write},
    os::unix::fs::{FileExt, OpenOptionsExt},
    path::Path,
};

const NAME: &str = "witness-v1";
pub(super) const MAX_DELTA: usize = 8192;
type Digest = [u8; 32];
type Positions = [Position; LANES];
const EMPTY: Positions = [(0, [0; 32]); LANES];

#[derive(Serialize, Deserialize)]
struct Delta(Head, u64, Vec<(usize, u64, Digest)>);

// The same encoding is used for the tentative boundary and its final pin.
// The digest binds it to exactly one stream and preceding witness.
pub(super) struct Proposal {
    delta: Delta,
    link: Digest,
    pub(super) frame: Vec<u8>,
}

impl Proposal {
    pub(super) fn boundary(&self) -> (&Head, u64) {
        (&self.delta.0, self.delta.1)
    }
}

pub(super) struct Witness {
    length: u64,
    file: File,
    link: Digest,
    poisoned: bool,
    pub(super) head: Head,
    pub(super) end: u64,
    pub(super) positions: Positions,
}

fn bad() -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, "invalid inbox witness")
}

impl Witness {
    fn start(dir: &Path, stream: &str, create: bool) -> io::Result<Self> {
        if stream.is_empty() {
            return Err(bad());
        }
        crate::check_private(&dir.symlink_metadata()?, true).map_err(|_| bad())?;
        let file = File::options()
            .read(true)
            .append(true)
            .create_new(create)
            .mode(0o600)
            .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
            .open(dir.join(NAME))?;
        crate::check_private(&file.metadata()?, false).map_err(|_| bad())?;
        Ok(Self {
            file,
            length: 0,
            link: sha256(&[b"itl-inbox-witness/v1\0".as_slice(), stream.as_bytes()].concat()),
            poisoned: false,
            head: Head {
                next: 0,
                sha256: String::new(),
            },
            end: 0,
            positions: EMPTY,
        })
    }

    pub(super) fn create(dir: &Path, stream: &str, head: &Head, end: u64) -> io::Result<Self> {
        let mut writer = Self::start(dir, stream, true)?;
        writer.advance(head, end, &EMPTY)?;
        File::open(dir)?.sync_all()?;
        Ok(writer)
    }

    pub(super) fn open(dir: &Path, stream: &str) -> io::Result<Self> {
        let mut writer = Self::start(dir, stream, false)?;
        let mut reader = BufReader::new(writer.file.try_clone()?);
        while !reader.fill_buf()?.is_empty() {
            let proposal = writer.decode(&mut reader)?;
            writer.apply(proposal);
        }
        if writer.end == 0 {
            return Err(bad());
        }
        Ok(writer)
    }

    pub(super) fn decode(&self, reader: &mut impl Read) -> io::Result<Proposal> {
        let mut len = [0; 4];
        reader.read_exact(&mut len)?;
        let n = u32::from_le_bytes(len) as usize;
        if n > MAX_DELTA {
            return Err(bad());
        }
        let mut body = vec![0; n];
        let mut link = [0; 32];
        reader.read_exact(&mut body)?;
        reader.read_exact(&mut link)?;
        if link != self.digest(&body) {
            return Err(bad());
        }
        let delta: Delta = serde_json::from_slice(&body)?;
        let proposal = self.encode(delta)?;
        if proposal.frame.len() != n + 36 || proposal.frame[4..4 + n] != body {
            return Err(bad());
        }
        Ok(proposal)
    }

    pub(super) fn check_tail(&self) -> io::Result<()> {
        let meta = self.file.metadata()?;
        crate::check_private(&meta, false).map_err(|_| bad())?;
        if meta.len() != self.length {
            return Err(bad());
        }
        if self.length > 0 {
            let mut link = [0; 32];
            self.file.read_exact_at(&mut link, self.length - 32)?;
            if link != self.link {
                return Err(bad());
            }
        }
        Ok(())
    }

    /// A killed writer or a failed sync can leave a complete pin readable
    /// only from cache. Only the already-synced body can have a pin. After
    /// verifying the pair, publish the same chain on a NEW inode before
    /// using it as proof. Syncing the old inode again is insufficient.
    /// The cold copy is a deliberate cost of the single-segment pilot.
    pub(super) fn republish(&mut self, dir: &Path) -> crate::Result<()> {
        use std::io::Seek;
        self.check_tail()?;
        let path = dir.join(format!("repin-{}", crate::fresh()?));
        let mut copy = File::options()
            .read(true)
            .append(true)
            .create_new(true)
            .mode(0o600)
            .open(&path)?;
        (|| -> crate::Result<()> {
            self.file.rewind()?;
            let mut buf = [0; 16384];
            loop {
                let n = self.file.read(&mut buf)?;
                if n == 0 {
                    break;
                }
                copy.write_all(&buf[..n])?;
            }
            if copy.metadata()?.len() != self.file.metadata()?.len() {
                return Err(bad().into());
            }
            copy.sync_all()?;
            std::fs::rename(&path, dir.join(NAME))?;
            Ok(())
        })()
        .inspect_err(|_| {
            let _ = std::fs::remove_file(&path);
        })?;
        File::open(dir)?.sync_all()?;
        self.file = copy;
        Ok(())
    }

    fn digest(&self, body: &[u8]) -> Digest {
        sha256(&[self.link.as_slice(), body].concat())
    }

    fn check(&self, Delta(head, end, changes): &Delta) -> io::Result<()> {
        if head.sha256.len() != 64 || !head.sha256.bytes().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f')) {
            return Err(bad());
        }
        if self.end == 0 {
            if *end == 0 || head.next != 0 || !changes.is_empty() {
                return Err(bad());
            }
        } else if head == &self.head {
            // A retry of a recorded event can advance only the lane cursor.
            if *end != self.end || changes.is_empty() {
                return Err(bad());
            }
        } else if head.next <= self.head.next || *end <= self.end || head.sha256 == self.head.sha256 {
            return Err(bad());
        }
        let mut next = 0;
        for &(lane, offset, _) in changes {
            if lane < next || lane >= LANES || offset > CAP || offset <= self.positions[lane].0 {
                return Err(bad());
            }
            next = lane + 1;
        }
        Ok(())
    }

    fn apply(&mut self, proposal: Proposal) {
        let Delta(head, end, changes) = proposal.delta;
        self.length += proposal.frame.len() as u64;
        for (lane, offset, digest) in changes {
            self.positions[lane] = (offset, digest);
        }
        self.head = head;
        self.end = end;
        self.link = proposal.link;
    }

    /// Called after journal sync. Never publish cursors or reuse this writer
    /// if the write or sync fails. An error leaves the on-disk outcome unknown.
    pub(super) fn advance(&mut self, head: &Head, end: u64, positions: &Positions) -> io::Result<()> {
        let proposal = self.prepare(head, end, positions)?;
        self.publish(proposal)
    }

    pub(super) fn prepare(&self, head: &Head, end: u64, positions: &Positions) -> io::Result<Proposal> {
        if self.poisoned {
            return Err(io::Error::other("inbox witness needs recovery"));
        }
        let changes = positions
            .iter()
            .enumerate()
            .filter_map(|(lane, &(offset, digest))| {
                (self.positions[lane] != (offset, digest)).then_some((lane, offset, digest))
            })
            .collect();
        self.encode(Delta(head.clone(), end, changes))
    }

    fn encode(&self, delta: Delta) -> io::Result<Proposal> {
        self.check(&delta)?;
        let body = serde_json::to_vec(&delta)?;
        if body.len() > MAX_DELTA {
            return Err(bad());
        }
        let link = self.digest(&body);
        let mut frame = Vec::with_capacity(4 + body.len() + link.len());
        frame.extend_from_slice(&(body.len() as u32).to_le_bytes());
        frame.extend_from_slice(&body);
        frame.extend_from_slice(&link);
        Ok(Proposal { delta, link, frame })
    }

    pub(super) fn publish(&mut self, proposal: Proposal) -> io::Result<()> {
        self.check_tail()?;
        self.poisoned = true;
        self.file.write_all(&proposal.frame)?;
        self.file.sync_data()?;
        self.apply(proposal);
        self.poisoned = false;
        Ok(())
    }
}

#[test]
fn pins_replay_in_order_and_fail_closed() -> crate::Result<()> {
    use std::{env, fs, os::unix::fs::FileExt};
    let dir = env::temp_dir().join(format!("itl-witness-{}", crate::fresh()?));
    crate::folder(&dir)?;
    let initial = Head {
        next: 0,
        sha256: "a".repeat(64),
    };
    let head = Head {
        next: 3,
        sha256: "b".repeat(64),
    };
    let mut writer = Witness::create(&dir, "checkout", &initial, 100)?;
    let mut lanes = writer.positions;
    lanes[0] = (300, [9; 32]);
    writer.advance(&head, 600, &lanes)?;
    lanes[LANES - 1] = (99, [8; 32]);
    writer.advance(&head, 600, &lanes)?;
    assert!(writer.advance(&head, 600, &lanes).is_err());
    assert!(writer.advance(&initial, 100, &lanes).is_err());
    drop(writer);
    assert!(Witness::open(&dir, "other").is_err());
    let path = dir.join(NAME);
    let alias = dir.join("alias");
    fs::hard_link(&path, &alias)?;
    assert!(Witness::open(&dir, "checkout").is_err());
    fs::remove_file(alias)?;
    let mut writer = Witness::open(&dir, "checkout")?;
    assert_eq!(
        (writer.head.clone(), writer.end, writer.positions),
        (head.clone(), 600, lanes)
    );
    lanes[0].0 -= 1;
    assert!(writer.advance(&head, 600, &lanes).is_err());
    drop(writer);
    let file = File::options().write(true).open(&path)?;
    let length = file.metadata()?.len();
    file.set_len(length - 1)?;
    assert!(Witness::open(&dir, "checkout").is_err());
    assert_eq!(file.metadata()?.len(), length - 1);
    file.write_all_at(&[0xff], 4)?;
    assert_eq!(
        Witness::open(&dir, "checkout").err().unwrap().kind(),
        io::ErrorKind::InvalidData
    );
    fs::remove_dir_all(dir)?;
    Ok(())
}
