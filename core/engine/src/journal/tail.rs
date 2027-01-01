//! The end of a long history. A program that keeps checked notes about the
//! groups before it can go on from there without reading them again. Use
//! [super::history] or [super::recover] to check a history from its start.
use super::{header, invalid, read_frame, segments::Group, Batch, Head, Identity, Journal, JournalRule, Store, HASH_BYTES};
use crate::{Event, Owner, Rule};
use serde::{de::DeserializeOwned, Serialize};
use std::io::{self, Read};

/// The groups that follow a known head. They get the checks of a full read:
/// digests, links, encoding and the rule. Only for a rule without a state,
/// since nothing before the head is replayed.
pub struct Groups<T, R: Rule> {
    reader: T,
    owner: Owner<R>,
    head: Head,
    at: u64,
    payload: Vec<u8>,
    batch: Batch,
    done: bool,
}

impl<T: Read, R: JournalRule + Rule<State = ()>> Groups<T, R> {
    /// Resume a single-slot stream. The reader stands at byte `at`, where the
    /// group with this head ends.
    pub fn after(head: Head, at: u64, rule: R, reader: T) -> Self {
        Self::with_slots(head, at, rule, reader, 1)
    }

    fn with_slots(head: Head, at: u64, rule: R, reader: T, slots: u32) -> Self {
        let mut owner = Owner::new(rule, slots as usize);
        owner.next = head.next;
        Self { reader, owner, head, at, payload: Vec::new(), batch: Batch::default(), done: false }
    }

    /// Read a journal from its start, header included.
    pub fn all(id: Identity, rule: R, mut reader: T) -> io::Result<Self> {
        let sha256 = super::check_header(&mut reader, id, &rule)?;
        let at = header(id, &rule)?.0.len() as u64 + HASH_BYTES as u64;
        Ok(Self::with_slots(Head { next: 0, sha256 }, at, rule, reader, id.slots))
    }

    /// The last verified boundary. An error ends iteration and leaves this unchanged.
    pub fn reached(&self) -> (&Head, u64) { (&self.head, self.at) }

    fn read(&mut self) -> io::Result<Option<Group<R::Input>>> {
        let Some(sha256) = read_frame(&mut self.reader, &mut self.payload)? else { return Ok(None) };
        let end = self.at.checked_add((4 + self.payload.len() + HASH_BYTES) as u64)
            .ok_or_else(|| invalid("journal length overflow"))?;
        let (events, _) = self.batch.verify(&mut self.owner.playback(), &self.head.sha256, &self.payload, false)?;
        let head = Head { next: self.owner.next, sha256 };
        let Head { next: first, sha256: parent } = std::mem::replace(&mut self.head, head.clone());
        self.at = end;
        Ok(Some(Group { parent, first, events, head, end: self.at }))
    }
}

impl<T: Read, R: JournalRule + Rule<State = ()>> Iterator for Groups<T, R> {
    type Item = io::Result<Group<R::Input>>;
    fn next(&mut self) -> Option<Self::Item> {
        if self.done { return None; }
        // A failed read can consume bytes or replay events. Never skip ahead
        // or resume from partially verified state after reporting an error.
        let item = self.read();
        self.done = !matches!(item, Ok(Some(_)));
        item.transpose()
    }
}

/// The one group that begins at byte `at`, where the reader stands. Its own
/// digest shows damage. That it belongs to the history has to be known.
pub fn group<I: DeserializeOwned>(reader: &mut impl Read, at: u64) -> io::Result<Group<I>> {
    let mut payload = Vec::new();
    let sha256 = read_frame(reader, &mut payload)?.ok_or_else(|| invalid("no group begins there"))?;
    Group::decode(&payload, sha256, at)
}

/// The next frame that [sealed] made, with its digest. None at the end.
pub fn unsealed(reader: &mut impl Read) -> io::Result<Option<(Vec<u8>, String)>> {
    let mut bytes = Vec::new();
    Ok(read_frame(reader, &mut bytes)?.map(|sha256| (bytes, sha256)))
}

/// Any bytes in a frame of their own, for files beside a journal.
pub fn sealed(bytes: &[u8]) -> io::Result<Vec<u8>> {
    let mut frame = Vec::with_capacity(bytes.len() + AROUND as usize);
    seal_into(&mut frame, bytes, crate::sha256(bytes))?;
    Ok(frame)
}

/// Add the same to others, with a digest that the caller has already.
pub fn seal_into(frames: &mut Vec<u8>, bytes: &[u8], sha256: [u8; 32]) -> io::Result<()> {
    if bytes.len() > super::MAX_BYTES { return Err(io::Error::other("journal batch exceeds 16 MiB")); }
    for part in [&(bytes.len() as u32).to_le_bytes()[..], bytes, crate::digest_hex(sha256).as_bytes()] { frames.extend_from_slice(part); }
    Ok(())
}

/// What a frame adds to its content: the length in front and the digest behind.
pub const AROUND: u64 = 4 + HASH_BYTES as u64;

struct Kept(Vec<u8>);

impl Store for Kept {
    fn persist(&mut self, frame: &[u8]) -> io::Result<()> {
        self.0.extend_from_slice(frame);
        Ok(())
    }
}

/// The exact bytes that these events add to a history with this head, and the
/// head they make. A host that saved both beforehand can finish a write that
/// was interrupted anywhere.
pub fn frame<R: JournalRule + Rule<State = ()>>(
    id: Identity, rule: R, head: &Head, events: &[Event<R::Input>],
) -> io::Result<(Vec<u8>, Head)> {
    let made = draft(id, rule, head, events)?;
    check(&made.0, head, events)?;
    Ok(made)
}

/// The same for a host that [checks](check) the bytes later, before it writes
/// them. It can do that for several groups at the same time, though each one
/// builds on the head of the last.
pub fn draft<R: JournalRule + Rule<State = ()>>(
    id: Identity, rule: R, head: &Head, events: &[Event<R::Input>],
) -> io::Result<(Vec<u8>, Head)> {
    let header_sha256 = header(id, &rule)?.seal();
    let mut owner = Owner::new(rule, id.slots as usize);
    owner.next = head.next;
    let batch = Batch { later: true, ..Batch::default() };
    let journal = Journal { owner, head: head.clone(), header_sha256, end: 0, store: Kept(Vec::new()), batch };
    let (journal, _) = journal.commit(head.next, events)?;
    Ok((journal.store.0, journal.head))
}

/// Check that a reader of these bytes gets the same events.
pub fn check<I: Serialize + DeserializeOwned + PartialEq>(frame: &[u8], head: &Head, events: &[Event<I>]) -> io::Result<()> {
    let body = frame.get(4..).ok_or_else(|| invalid("no frame"))?;
    // A row cannot hold a line feed.
    super::round_trip(body.split(|byte| *byte == b'\n').next().unwrap_or_default(), &head.sha256, head.next, events)
}

/// The exact bytes that begin a journal, and the head they make.
pub fn beginning<R: JournalRule>(id: Identity, rule: &R) -> io::Result<(Vec<u8>, Head)> {
    let mut frame = header(id, rule)?;
    let sha256 = frame.seal();
    Ok((frame.0, Head { next: 0, sha256 }))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{journal::simulation::Memory, At};

    #[derive(Clone, serde::Serialize)]
    struct Even;
    impl Rule for Even {
        type Input = u64;
        type State = ();
        type Decision = bool;
        type Effect = ();
        fn transition(&self, _: &mut (), _: At, input: &u64, _: &mut Vec<()>) -> bool { input.is_multiple_of(2) }
    }

    const ID: Identity<'static> = Identity { stream: "s", revision: "even", slots: 1 };
    fn events(range: std::ops::Range<u64>) -> Vec<Event<u64>> { range.map(|input| Event { run: 0, input }).collect() }

    #[test]
    fn going_on_from_any_boundary_gives_the_journal_that_one_writer_makes() -> io::Result<()> {
        let mut writer = Journal::create(Memory::default(), ID, Even)?;
        let mut bounds = vec![(writer.head().clone(), writer.committed_bytes())];
        for n in 0..6 {
            writer = writer.commit(n * 3, &events(n * 3..n * 3 + 3))?.0;
            bounds.push((writer.head().clone(), writer.committed_bytes()));
        }
        let bytes = writer.bytes();
        assert_eq!(beginning(ID, &Even)?, (bytes[..bounds[0].1 as usize].to_vec(), bounds[0].0.clone()));
        for (i, (head, end)) in bounds.iter().enumerate() {
            let rest = &bytes[*end as usize..];
            let mut groups = Groups::after(head.clone(), *end, Even, rest);
            let read = groups.by_ref().collect::<io::Result<Vec<_>>>()?;
            assert_eq!(groups.reached(), (&bounds[6].0, bounds[6].1));
            assert!(read.iter().map(|g| (&g.parent, g.first, &g.head, g.end))
                .eq(bounds.windows(2).skip(i).map(|b| (&b[0].0.sha256, b[0].0.next, &b[1].0, b[1].1))));
            if i == 0 { assert_eq!(Groups::all(ID, Even, bytes)?.collect::<io::Result<Vec<_>>>()?.len(), 6); }
            let Some(next) = read.first() else { continue };
            assert_eq!(*next, group(&mut &rest[..], *end)?);
            assert_eq!(frame(ID, Even, head, &next.events)?, (bytes[*end as usize..next.end as usize].to_vec(), next.head.clone()));
            // Neither another start nor another parent fits.
            for wrong in [Head { next: head.next + 1, sha256: head.sha256.clone() }, Head { next: head.next, sha256: "0".repeat(64) }] {
                assert!(Groups::after(wrong, *end, Even, rest).next().unwrap().is_err());
            }
        }
        // A decision that the rule did not make is refused, though its digest is right.
        let first = &bytes[bounds[0].1 as usize..bounds[1].1 as usize];
        let text = String::from_utf8(first[4..first.len() - 64].to_vec()).unwrap().replacen("[true,[]]", "[false,[]]", 1);
        let forged = [&(text.len() as u32).to_le_bytes()[..], text.as_bytes(), super::super::sha256_hex(text.as_bytes()).as_bytes()].concat();
        assert!(Groups::after(bounds[0].0.clone(), bounds[0].1, Even, &forged[..]).next().unwrap().is_err());
        // Other content gets the same protection.
        let other = [sealed(b"a\nb")?, sealed(b"")?].concat();
        let mut reader = &other[..];
        assert_eq!(unsealed(&mut reader)?.unwrap(), (b"a\nb".to_vec(), super::super::sha256_hex(b"a\nb")));
        assert_eq!(unsealed(&mut reader)?.unwrap().0, b"");
        assert!(unsealed(&mut reader)?.is_none() && unsealed(&mut &other[..9]).is_err());
        assert_eq!(other.len() as u64, 3 + 2 * AROUND);
        // A changed byte, a missing end and a length beyond any frame.
        for damaged in [[&first[..20], b"x", &first[21..]].concat(), first[..first.len() - 1].to_vec(), vec![255; 8]] {
            assert!(group::<u64>(&mut &damaged[..], 0).is_err());
        }
        Ok(())
    }

    #[test]
    fn a_frame_whose_reader_would_get_something_else_is_refused() -> io::Result<()> {
        // Its text leaves a field out, as a serializer with a mistake could.
        #[derive(Clone, Debug, PartialEq, Serialize, serde::Deserialize)]
        struct Note { number: u64, #[serde(skip)] lost: bool }
        #[derive(Clone, Serialize)]
        struct Any;
        impl Rule for Any {
            type Input = Note;
            type State = ();
            type Decision = u64;
            type Effect = ();
            fn transition(&self, _: &mut (), _: At, input: &Note, _: &mut Vec<()>) -> u64 { input.number }
        }
        let (_, head) = beginning(ID, &Any)?;
        let notes = |lost| [1, 2].map(|number| Event { run: 0, input: Note { number, lost } });
        let made = draft(ID, Any, &head, &notes(false))?;
        assert_eq!(frame(ID, Any, &head, &notes(false))?, made);
        check(&made.0, &head, &notes(false))?;
        let other = Head { next: 1, ..head.clone() };
        assert!(check(&made.0, &other, &notes(false)).is_err() && check(&made.0, &head, &notes(false)[..1]).is_err());
        assert!(check(&made.0[..3], &head, &notes(false)).is_err());
        assert_eq!(draft(ID, Any, &head, &notes(true))?, made);
        assert!(check(&made.0, &head, &notes(true)).is_err() && frame(ID, Any, &head, &notes(true)).is_err());
        Ok(())
    }

    #[test]
    fn a_reader_uses_every_registered_slot_and_stops_at_the_first_error() -> io::Result<()> {
        let id = Identity { slots: 2, ..ID };
        let writer = Journal::create(Memory::default(), id, Even)?;
        let (writer, _) = writer.commit(0, &[Event { run: 1, input: 5 }])?;
        let mut groups = Groups::all(id, Even, writer.bytes())?;
        let group = groups.next().unwrap()?;
        assert_eq!(group.head, *writer.head());
        assert_eq!(group.end, writer.committed_bytes());
        assert!(groups.next().is_none());

        let (start, head) = beginning(ID, &Even)?;
        let (valid, _) = frame(ID, Even, &head, &events(0..1))?;
        let mut damaged = valid.clone();
        *damaged.last_mut().unwrap() ^= 1;
        damaged.extend_from_slice(&valid);
        let at = start.len() as u64;
        let mut reader = Groups::after(head.clone(), at, Even, damaged.as_slice());
        assert!(reader.next().unwrap().is_err());
        assert!(reader.next().is_none());
        assert_eq!(reader.reached(), (&head, at));

        assert!(super::group::<u64>(&mut valid.as_slice(), u64::MAX).is_err());
        let mut reader = Groups::after(head.clone(), u64::MAX, Even, valid.as_slice());
        assert!(reader.next().unwrap().is_err());
        assert_eq!(reader.reached(), (&head, u64::MAX));
        Ok(())
    }
}
