//! A snapshot is a cache of state for replay. A writer must authenticate
//! every frame, even when a trusted snapshot replaces earlier transitions.
use super::{
    check_encoding, check_header, digest::sha256_hex, invalid, read_frame, scan_tail, Checked,
    Committed, Event, Head, History, Identity, Journal, JournalRule, Local, Owner, Payload,
    Reopen, HASH_BYTES, MAX_BYTES,
};
use serde::{de::DeserializeOwned, Deserialize, Serialize};
use std::io::{self, Read, Seek, SeekFrom, Write};
use std::path::Path;

const FORMAT: &str = "itl-snapshot/v1";
// Page boundaries never split a state. An individual state can exceed this
// target, subject to the same hard limit as a journal frame.
const PAGE_BYTES: usize = 1024 * 1024;

/// Store separately from the snapshot. The digest covers the trailing index,
/// including every ordered page digest, the rule and the journal position.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct SnapshotPin {
    pub index_offset: u64,
    pub sha256: String,
}

#[derive(Serialize, Deserialize)]
struct Index {
    format: String,
    header_sha256: String,
    head: Head,
    journal_end: u64,
    pages: Vec<(u32, String)>,
}

impl Index {
    fn page(&mut self, out: &mut impl Write, bytes: &[u8]) -> io::Result<()> {
        // Bound the index before growing the page table. Its encoded length
        // is checked again by Payload, including the fixed header.
        if self.pages.len() >= MAX_BYTES / HASH_BYTES {
            return Err(invalid("too many snapshot pages"));
        }
        self.pages.push((bytes.len() as u32, sha256_hex(bytes)));
        out.write_all(bytes)
    }
}

impl<R: JournalRule, S> Journal<R, S> {
    /// Write a separate snapshot of a committed boundary, starting at byte
    /// zero of an empty output. Publish the returned pin independently only
    /// after storing the snapshot durably. Failure leaves the writer usable.
    pub fn snapshot(&self, mut out: impl Write) -> io::Result<SnapshotPin>
    where
        R::State: DeserializeOwned + PartialEq,
    {
        let mut index = Index {
            format: FORMAT.into(),
            header_sha256: self.header_sha256.clone(),
            head: self.head.clone(),
            journal_end: self.end,
            pages: Vec::new(),
        };
        let mut page = Payload::<0>::default();
        let mut row = Payload::<0>::default();
        for state in &self.owner.states {
            row.0.clear();
            row.line(state)?;
            let decoded: R::State = serde_json::from_slice(&row.0)?;
            if decoded != *state {
                return Err(invalid("snapshot state does not round trip"));
            }
            check_encoding(&row.0, &decoded)?;
            if !page.0.is_empty() && page.0.len() + 1 + row.0.len() > PAGE_BYTES {
                index.page(&mut out, &page.0)?;
                page.0.clear();
            }
            if !page.0.is_empty() {
                page.write_all(b"\n")?;
            }
            page.write_all(&row.0)?;
        }
        index.page(&mut out, &page.0)?;
        let index_offset = index.pages.iter().map(|(n, _)| u64::from(*n)).sum();
        page.0.clear();
        page.line(&index)?;
        out.write_all(&page.0)?;
        out.flush()?;
        Ok(SnapshotPin { index_offset, sha256: sha256_hex(&page.0) })
    }
}

/// Restore from an independently trusted snapshot pin and verify all later
/// frames through the exact requested head. Both readers cover whole files.
/// Only the journal header and the cut's digest are read before the tail.
/// This checks state at the pin, not the integrity of skipped journal bytes.
/// Use full recovery to audit those bytes, or to try a different revision.
pub fn recover_from_snapshot<R: JournalRule>(
    mut journal: impl Read + Seek,
    id: Identity,
    rule: R,
    snapshot: impl Read + Seek,
    pin: &SnapshotPin,
    expected: &Head,
) -> io::Result<(Owner<R>, Head)>
where
    R::State: DeserializeOwned,
{
    let Restored { owner, parent, .. } = restore(&mut journal, id, rule, snapshot, pin, expected, Prefix::Skip)?;
    scan_tail(journal, owner, parent, Some(expected), None)
}

/// Retain the snapshot state and the verified tail for repeated offline
/// forks. Both pins are required, as for [recover_from_snapshot]. Earlier
/// events and effect IDs remain unavailable. Use [super::history] for those.
pub fn history_from_snapshot<R: JournalRule + Clone>(
    mut journal: impl Read + Seek,
    id: Identity,
    rule: R,
    snapshot: impl Read + Seek,
    pin: &SnapshotPin,
    expected: &Head,
) -> io::Result<History<R, Owner<R>>>
where
    R::State: DeserializeOwned + Clone,
{
    let Restored { owner, parent, .. } = restore(&mut journal, id, rule, snapshot, pin, expected, Prefix::Skip)?;
    let start = owner.fork();
    let mut groups = Vec::new();
    let (owner, head) = scan_tail(journal, owner, parent, Some(expected), Some(&mut groups))?;
    Ok(History { start, head, owner, groups })
}

impl<R: JournalRule> Journal<R>
where
    R::State: DeserializeOwned,
{
    /// Lock an existing local file, authenticate its entire frame chain
    /// and replay only the tail. Both pins must come from independent
    /// trusted storage. The snapshot vouches for the earlier transitions
    /// and their revision. For an audit use [Journal::resume] instead.
    pub fn resume_from_snapshot(
        path: impl AsRef<Path>,
        id: Identity,
        rule: R,
        snapshot: impl Read + Seek,
        pin: &SnapshotPin,
        expected: &Head,
    ) -> io::Result<Self> {
        Self::reopen_at(path, id, rule, snapshot, pin, expected, Reopen::Resume).map(|(w, _)| w)
    }

    /// Resolve one uncertain append after the last known head. The cut
    /// must be at or before that head. As for [Journal::resolve], success
    /// establishes persistence only, never execution of an effect.
    pub fn resolve_from_snapshot(
        path: impl AsRef<Path>,
        id: Identity,
        rule: R,
        snapshot: impl Read + Seek,
        pin: &SnapshotPin,
        previous: &Head,
        attempted: &[Event<R::Input>],
    ) -> io::Result<(Self, Option<Committed<R>>)> {
        Self::reopen_at(path, id, rule, snapshot, pin, previous, Reopen::Resolve(attempted))
    }

    fn reopen_at(
        path: impl AsRef<Path>,
        id: Identity,
        rule: R,
        snapshot: impl Read + Seek,
        pin: &SnapshotPin,
        expected: &Head,
        mode: Reopen<'_, R>,
    ) -> io::Result<(Self, Option<Committed<R>>)> {
        let mut file = Local::lock(path)?;
        let mut reader = io::BufReader::new(&mut file.0);
        let Restored { owner, parent, header } =
            restore(&mut reader, id, rule, snapshot, pin, expected, Prefix::Authenticate)?;
        let (checked, resolved) = Checked::finish(reader, header, owner, parent, expected, mode)?;
        Ok((file.resume(checked)?, resolved))
    }
}

enum Prefix {
    Skip,
    Authenticate,
}

struct Restored<R: JournalRule> {
    owner: Owner<R>,
    parent: String,
    header: String,
}

fn restore<R: JournalRule>(
    journal: &mut (impl Read + Seek),
    id: Identity,
    rule: R,
    mut snapshot: impl Read + Seek,
    pin: &SnapshotPin,
    expected: &Head,
    prefix: Prefix,
) -> io::Result<Restored<R>>
where
    R::State: DeserializeOwned,
{
    journal.rewind()?;
    let header = check_header(journal, id, &rule)?;
    let mut bytes = Vec::new();
    snapshot.seek(SeekFrom::Start(pin.index_offset))?;
    (&mut snapshot).take(MAX_BYTES as u64 + 1).read_to_end(&mut bytes)?;
    if bytes.len() > MAX_BYTES || sha256_hex(&bytes) != pin.sha256 {
        return Err(invalid("snapshot index differs from pin"));
    }
    let index: Index = serde_json::from_slice(&bytes)?;
    if index.format != FORMAT || index.header_sha256 != header {
        return Err(invalid("incompatible snapshot or journal"));
    }
    let start = journal.stream_position()?;
    if index.head.next > expected.next || index.journal_end < start {
        return Err(invalid("snapshot outside requested history"));
    }
    let matches = match prefix {
        Prefix::Skip => {
            journal.seek(SeekFrom::Start(index.journal_end - HASH_BYTES as u64))?;
            let mut parent = [0; HASH_BYTES];
            journal.read_exact(&mut parent)?;
            parent == index.head.sha256.as_bytes()
        }
        Prefix::Authenticate => {
            // A valid final digest alone cannot detect damage to an
            // earlier frame. Verify every payload and v1 parent link up
            // to the pinned byte boundary, without decoding event data.
            let mut frames = journal.take(index.journal_end - start);
            let mut parent = header.clone();
            while let Some(hash) = read_frame(&mut frames, &mut bytes)? {
                if !bytes.strip_prefix(b"[\"").and_then(|s| s.strip_prefix(parent.as_bytes()))
                    .is_some_and(|s| s.starts_with(b"\","))
                {
                    return Err(invalid("broken parent link before snapshot"));
                }
                parent = hash;
            }
            frames.limit() == 0 && parent == index.head.sha256
        }
    };
    if !matches {
        return Err(invalid("journal differs at snapshot boundary"));
    }

    snapshot.rewind()?;
    let mut states = Vec::new();
    for (size, digest) in index.pages {
        if size == 0 || size as usize > MAX_BYTES {
            return Err(invalid("invalid snapshot page length"));
        }
        bytes.resize(size as usize, 0);
        snapshot.read_exact(&mut bytes)?;
        if sha256_hex(&bytes) != digest {
            return Err(invalid("corrupt snapshot page"));
        }
        for line in bytes.split(|b| *b == b'\n') {
            if states.len() >= id.slots as usize {
                return Err(invalid("extra snapshot state"));
            }
            let state: R::State = serde_json::from_slice(line)?;
            check_encoding(line, &state)?;
            states.push(state);
        }
    }
    if states.len() != id.slots as usize || snapshot.stream_position()? != pin.index_offset {
        return Err(invalid("snapshot does not cover exactly the declared slots and bytes"));
    }
    let owner = Owner {
        rule,
        states: states.into_boxed_slice(),
        next: index.head.next,
        scratch: Vec::with_capacity(1),
    };
    Ok(Restored { owner, parent: index.head.sha256, header })
}
